"""Notebook asset management, content-addressed artifact caching, and plot style.

Provides standardized `assets/{figures,tables}` export with PNG-first defaults,
plain-text captions, SHA-256 manifests, atomic content-addressed caching,
central data-root resolution, and publication plot styling.
"""

# =============================================================================
# METADATA
# =============================================================================
from __future__ import annotations

__author__ = "Yeremia Gunawan Adhisantoso"
__email__ = "yeremiag@gmail.com"
__license__ = "Clear BSD"

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================
import contextlib
import csv
import datetime
import hashlib
import html
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import typing as t
from bisect import bisect_right
from urllib.parse import quote

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from .hashing import content_hash
from .serialization import canonical_json

__all__ = [
    "ArtifactCache",
    "NotebookAssets",
    "apply_plot_style",
    "autolink_terms",
    "display_figure_card",
    "display_run_info",
    "display_table",
    "file_fingerprint",
    "find_terms_markdown",
    "parse_terms_markdown",
    "render_with_glossary",
    "resolve_data_root",
    "run_notebook",
    "summarize_caption",
    "sync_term_tooltips",
]

_TERMS_CANDIDATES: tuple[str, ...] = (
    "docs/design/experiments/terms_and_metrics.md",
    "docs/terms_and_metrics.md",
    "terms_and_metrics.md",
)

_TERM_ROW_RE = re.compile(
    r'^\|\s*<a\s+id="(term-[^"]+)"></a>\s*`?([^`|*]+?)`?\s*\|\s*([^|]+?)\s*\|',
    re.MULTILINE,
)
_TERM_LINK_RE = re.compile(
    r'\[([^\]]+)\]\(([^)\s]+#(term-[a-zA-Z0-9_-]+))(?:\s+"[^"]*")?\)'
)

_VALID_CODECS = frozenset({"json", "npz", "npz+json", "csv", "parquet"})
_FILE_MODE = 0o644
_DIR_MODE = 0o755


def _sha256_file(
    path: pathlib.Path,
) -> str:
    """Compute SHA-256 hex digest of a file in 1 MiB chunks."""
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _ensure_dir(
    path: pathlib.Path,
) -> pathlib.Path:
    """Create directory with readable permissions."""
    path.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        path.chmod(_DIR_MODE)
    return path


def _atomic_write_text(
    path: pathlib.Path,
    text: str,
) -> pathlib.Path:
    """Atomically write UTF-8 text with 0644 permissions via temp file."""
    _ensure_dir(path.parent)
    tmp = path.parent / f".{path.name}.tmp.{os.getpid()}"
    tmp.write_text(text, encoding="utf-8")
    with contextlib.suppress(OSError):
        tmp.chmod(_FILE_MODE)
    os.replace(tmp, path)
    return path


def _atomic_write_json(
    path: pathlib.Path,
    payload: t.Any,
) -> pathlib.Path:
    """Atomically serialize JSON with 0644 permissions."""
    return _atomic_write_text(
        path,
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
    )


def file_fingerprint(
    path: str | pathlib.Path,
    *,
    mode: str = "stat",
) -> str:
    """Return a stable content or metadata fingerprint for a file.

    Parameters
    ----------
    path : str | pathlib.Path
        Target file path.
    mode : str, optional
        Either ``"stat"`` (fast ``path:size:mtime_ns``) or ``"sha256"``
        (full file digest), by default ``"stat"``.
    """
    target = pathlib.Path(path)
    if mode == "sha256":
        return _sha256_file(target)
    if mode == "stat":
        stat = target.stat()
        return f"{target.resolve()}:{stat.st_size}:{stat.st_mtime_ns}"
    raise ValueError(f"Unsupported fingerprint mode: {mode!r}")


def resolve_data_root(
    candidates: t.Sequence[str | pathlib.Path],
    *,
    env_var: str | None = None,
    required: bool = True,
) -> pathlib.Path | None:
    """Return the first existing data directory from env var or candidate list.

    Parameters
    ----------
    candidates : Sequence[str | pathlib.Path]
        Ordered fallback paths (for example, shared cluster storage first,
        then a local prototype assets folder).
    env_var : str | None, optional
        Optional environment variable checked ahead of ``candidates``.
    required : bool, optional
        If True, raise ``FileNotFoundError`` when no candidate exists.
    """
    checked: list[str] = []
    if env_var:
        override = os.environ.get(env_var)
        if override:
            candidate = pathlib.Path(override).expanduser()
            checked.append(f"${env_var}={candidate}")
            if candidate.exists():
                return candidate

    for raw in candidates:
        candidate = pathlib.Path(raw).expanduser()
        checked.append(str(candidate))
        if candidate.exists():
            return candidate

    if required:
        joined = ", ".join(checked) if checked else "<none>"
        raise FileNotFoundError(
            f"No existing data root found. Checked: {joined}"
        )
    return None


def apply_plot_style(
    preset: str = "paper",
    *,
    dpi: int = 120,
    savefig_dpi: int = 220,
    fmt: str = "png",
) -> dict[str, t.Any]:
    """Apply consistent matplotlib defaults with PNG-first figure exports.

    Parameters
    ----------
    preset : str, optional
        Style preset name (``"paper"`` or ``"notebook"``), by default ``"paper"``.
    dpi : int, optional
        Interactive display DPI, by default 120.
    savefig_dpi : int, optional
        Saved figure DPI, by default 220.
    fmt : str, optional
        Default output format (``"png"`` recommended), by default ``"png"``.
    """
    import matplotlib.pyplot as plt

    base_font = 10.0 if preset == "paper" else 11.0
    params: dict[str, t.Any] = {
        "figure.dpi": dpi,
        "savefig.dpi": savefig_dpi,
        "savefig.format": fmt,
        "savefig.bbox": "tight",
        "font.size": base_font,
        "axes.titlesize": base_font + 1.0,
        "axes.labelsize": base_font,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "legend.frameon": True,
    }
    plt.rcParams.update(params)
    return params


class NotebookAssets:
    """Manage standardized ``assets/{figures,tables}`` outputs for a notebook.

    Writes PNG figures (default) with matching ``.txt`` captions, CSV and
    Markdown tables, and keeps ``assets/tables/figure-manifest.json`` in sync
    with SHA-256 digests.
    """

    def __init__(self,
        root: str | pathlib.Path,
        *,
        assets_dirname: str = "assets",
    ) -> None:
        self.root = pathlib.Path(root)
        self.assets_dir = self.root / assets_dirname
        self.figures_dir = self.assets_dir / "figures"
        self.tables_dir = self.assets_dir / "tables"
        self.manifest_path = self.tables_dir / "figure-manifest.json"

    def _read_manifest(
        self,
    ) -> dict[str, t.Any]:
        if self.manifest_path.exists():
            return json.loads(self.manifest_path.read_text(encoding="utf-8"))
        return {
            "folder": str(self.root),
            "figures": [],
            "tables": [],
        }

    def _upsert_manifest_item(self,
        section: str,
        key: str,
        entry: dict[str, t.Any],
    ) -> None:
        manifest = self._read_manifest()
        items = [
            item for item in manifest.get(section, []) if item.get("name") != key
        ]
        items.append(entry)
        items.sort(key=lambda item: str(item.get("name", "")))
        manifest[section] = items
        _atomic_write_json(self.manifest_path, manifest)

    def save_figure(self,
        fig: t.Any,
        name: str,
        caption: str,
        *,
        dpi: int = 220,
        formats: t.Sequence[str] = ("png",),
        close: bool = True,
        bbox_inches: str = "tight",
    ) -> dict[str, pathlib.Path]:
        """Save a matplotlib figure (PNG by default), write caption, update manifest."""
        _ensure_dir(self.figures_dir)
        saved: dict[str, pathlib.Path] = {}
        entry: dict[str, t.Any] = {"name": name}

        for ext in formats:
            clean_ext = ext.lstrip(".").lower()
            out_path = self.figures_dir / f"{name}.{clean_ext}"
            tmp = self.figures_dir / f".{name}.tmp.{os.getpid()}.{clean_ext}"
            fig.savefig(tmp, dpi=dpi, bbox_inches=bbox_inches)
            with contextlib.suppress(OSError):
                tmp.chmod(_FILE_MODE)
            os.replace(tmp, out_path)
            saved[clean_ext] = out_path
            entry[clean_ext] = f"assets/figures/{out_path.name}"
            entry[f"{clean_ext}_sha256"] = _sha256_file(out_path)

        txt_path = _atomic_write_text(
            self.figures_dir / f"{name}.txt",
            caption.strip() + "\n",
        )
        saved["txt"] = txt_path
        entry["caption_file"] = f"assets/figures/{txt_path.name}"
        entry["caption"] = caption.strip()

        self._upsert_manifest_item("figures", name, entry)

        if close:
            import matplotlib.pyplot as plt

            plt.close(fig)
        return saved

    def save_table(self,
        data: t.Any,
        name: str,
        *,
        formats: t.Sequence[str] = ("csv", "md"),
        title: str | None = None,
    ) -> dict[str, pathlib.Path]:
        """Save a DataFrame or list of row dicts to CSV and/or Markdown."""
        _ensure_dir(self.tables_dir)
        if hasattr(data, "to_dict") and hasattr(data, "columns"):
            columns = [str(c) for c in data.columns]
            rows = data.to_dict(orient="records")
        else:
            rows = list(data)
            columns = list(rows[0].keys()) if rows else []

        saved: dict[str, pathlib.Path] = {}
        for ext in formats:
            clean_ext = ext.lstrip(".").lower()
            if clean_ext == "csv":
                csv_path = self.tables_dir / f"{name}.csv"
                tmp = self.tables_dir / f".{name}.tmp.{os.getpid()}.csv"
                with tmp.open("w", newline="", encoding="utf-8") as handle:
                    writer = csv.DictWriter(handle, fieldnames=columns)
                    writer.writeheader()
                    writer.writerows(rows)
                with contextlib.suppress(OSError):
                    tmp.chmod(_FILE_MODE)
                os.replace(tmp, csv_path)
                saved["csv"] = csv_path
                self._upsert_manifest_item(
                    "tables",
                    csv_path.name,
                    {
                        "name": csv_path.name,
                        "path": f"assets/tables/{csv_path.name}",
                        "sha256": _sha256_file(csv_path),
                    },
                )
            elif clean_ext == "md":
                md_path = self.tables_dir / f"{name}.md"
                lines: list[str] = []
                if title:
                    lines.extend([f"# {title}", ""])
                if columns:
                    lines.append("| " + " | ".join(columns) + " |")
                    lines.append("| " + " | ".join(":---" for _ in columns) + " |")
                    for row in rows:
                        vals = [str(row.get(col, "")) for col in columns]
                        lines.append("| " + " | ".join(vals) + " |")
                _atomic_write_text(md_path, "\n".join(lines) + "\n")
                saved["md"] = md_path
                self._upsert_manifest_item(
                    "tables",
                    md_path.name,
                    {
                        "name": md_path.name,
                        "path": f"assets/tables/{md_path.name}",
                        "sha256": _sha256_file(md_path),
                    },
                )
            else:
                raise ValueError(f"Unsupported table format: {ext!r}")
        return saved

    def load_table(self,
        name: str,
        *,
        as_dataframe: bool = True,
    ) -> t.Any:
        """Load a CSV or JSON table from ``assets/tables/``."""
        csv_path = self.tables_dir / (name if name.endswith(".csv") else f"{name}.csv")
        if csv_path.exists():
            if as_dataframe:
                import pandas as pd

                return pd.read_csv(csv_path)
            with csv_path.open("r", newline="", encoding="utf-8") as handle:
                return list(csv.DictReader(handle))

        json_path = self.tables_dir / (
            name if name.endswith(".json") else f"{name}.json"
        )
        if json_path.exists():
            return json.loads(json_path.read_text(encoding="utf-8"))

        raise FileNotFoundError(
            f"Table {name!r} not found under {self.tables_dir}"
        )

    def show_figure(self,
        name: str,
        *,
        show_caption: bool = True,
    ) -> pathlib.Path:
        """Display a PNG figure and its caption in IPython, returning the PNG path."""
        png_path = self.figures_dir / (name if name.endswith(".png") else f"{name}.png")
        if not png_path.exists():
            raise FileNotFoundError(f"Figure not found: {png_path}")
        txt_path = png_path.with_suffix(".txt")
        try:
            from IPython.display import Image, display

            display(Image(filename=str(png_path)))
            if show_caption and txt_path.exists():
                print(txt_path.read_text(encoding="utf-8").strip())
        except ImportError:
            pass
        return png_path


class ArtifactCache:
    """Content-addressed, atomic disk cache for long-running notebook/script steps.

    Supports ``json``, ``npz``, ``npz+json``, ``csv``, and ``parquet`` codecs.
    Every write uses a temp file and ``os.replace`` so interrupted runs never
    leave corrupt entries.
    """

    def __init__(self,
        root: str | pathlib.Path,
    ) -> None:
        self.root = pathlib.Path(root)
        self.stats: dict[str, int] = {"hits": 0, "misses": 0}

    @staticmethod
    def make_key(
        key_inputs: t.Any,
    ) -> str:
        """Hash canonical JSON representation of ``key_inputs`` to a 24-char key."""
        return content_hash(canonical_json(key_inputs).encode("utf-8"))[:24]

    def _entry_paths(self,
        namespace: str,
        key: str,
        codec: str,
    ) -> tuple[pathlib.Path, pathlib.Path | None]:
        ns_dir = self.root / namespace
        if codec == "json":
            return ns_dir / f"{key}.json", None
        if codec == "npz":
            return ns_dir / f"{key}.npz", None
        if codec == "npz+json":
            return ns_dir / f"{key}.npz", ns_dir / f"{key}.json"
        if codec == "csv":
            return ns_dir / f"{key}.csv", None
        if codec == "parquet":
            return ns_dir / f"{key}.parquet", None
        raise ValueError(
            f"Unsupported codec {codec!r}; expected one of {sorted(_VALID_CODECS)}"
        )

    def _load(self,
        primary: pathlib.Path,
        secondary: pathlib.Path | None,
        codec: str,
    ) -> t.Any:
        if codec == "json":
            return json.loads(primary.read_text(encoding="utf-8"))
        if codec == "npz":
            import numpy as np

            with np.load(primary) as data:
                return {k: data[k] for k in data.files}
        if codec == "npz+json":
            import numpy as np

            if secondary is None:
                raise ValueError("npz+json codec requires a secondary metadata path")
            meta = json.loads(secondary.read_text(encoding="utf-8"))
            with np.load(primary) as data:
                arrays = {k: data[k] for k in data.files}
            return meta, arrays
        if codec == "csv":
            import pandas as pd

            return pd.read_csv(primary)
        if codec == "parquet":
            import pandas as pd

            return pd.read_parquet(primary)
        raise ValueError(f"Unsupported codec: {codec!r}")

    def _save(self,
        primary: pathlib.Path,
        secondary: pathlib.Path | None,
        codec: str,
        value: t.Any,
    ) -> None:
        _ensure_dir(primary.parent)
        if codec == "json":
            _atomic_write_json(primary, value)
            return
        if codec == "npz":
            import numpy as np

            tmp = primary.parent / f".{primary.stem}.tmp.{os.getpid()}.npz"
            np.savez_compressed(tmp, **value)
            with contextlib.suppress(OSError):
                tmp.chmod(_FILE_MODE)
            os.replace(tmp, primary)
            return
        if codec == "npz+json":
            import numpy as np

            if secondary is None:
                raise ValueError("npz+json codec requires a secondary metadata path")
            meta, arrays = value
            tmp = primary.parent / f".{primary.stem}.tmp.{os.getpid()}.npz"
            np.savez_compressed(tmp, **arrays)
            with contextlib.suppress(OSError):
                tmp.chmod(_FILE_MODE)
            os.replace(tmp, primary)
            _atomic_write_json(secondary, meta)
            return
        if codec == "csv":
            tmp = primary.parent / f".{primary.stem}.tmp.{os.getpid()}.csv"
            value.to_csv(tmp, index=False)
            with contextlib.suppress(OSError):
                tmp.chmod(_FILE_MODE)
            os.replace(tmp, primary)
            return
        if codec == "parquet":
            tmp = primary.parent / f".{primary.stem}.tmp.{os.getpid()}.parquet"
            value.to_parquet(tmp, index=False)
            with contextlib.suppress(OSError):
                tmp.chmod(_FILE_MODE)
            os.replace(tmp, primary)
            return
        raise ValueError(f"Unsupported codec: {codec!r}")

    def get_or_compute(self,
        namespace: str,
        key_inputs: t.Any,
        compute_fn: t.Callable[[], t.Any],
        *,
        codec: str = "json",
        force: bool = False,
    ) -> t.Any:
        """Load a cached artifact by content key, or compute and store it."""
        key = self.make_key(key_inputs)
        primary, secondary = self._entry_paths(namespace, key, codec)
        exists = primary.exists() and (secondary is None or secondary.exists())
        if exists and not force:
            self.stats["hits"] += 1
            return self._load(primary, secondary, codec)

        self.stats["misses"] += 1
        value = compute_fn()
        self._save(primary, secondary, codec, value)
        return value

    def invalidate(self,
        namespace: str | None = None,
    ) -> None:
        """Remove one cached namespace or the entire cache directory."""
        target = self.root / namespace if namespace else self.root
        if target.exists():
            shutil.rmtree(target)


def find_terms_markdown(
    start_dir: str | pathlib.Path = ".",
) -> pathlib.Path | None:
    """Walk upward from ``start_dir`` to repo root looking for ``terms_and_metrics.md``.

    Checks ``docs/design/experiments/terms_and_metrics.md``,
    ``docs/terms_and_metrics.md``, and ``terms_and_metrics.md`` at each level,
    stopping at the directory that contains ``.git``.
    """
    start = pathlib.Path(start_dir).resolve()
    if start.is_file():
        start = start.parent
    for cur in (start, *start.parents):
        for rel in _TERMS_CANDIDATES:
            cand = cur / rel
            if cand.is_file():
                return cand
        if (cur / ".git").exists():
            break
    return None


def _resolve_terms_path(
    terms_md: str | pathlib.Path | None,
    start: pathlib.Path,
) -> pathlib.Path:
    """Return an explicit glossary path or auto-discover one from ``start``."""
    if terms_md is not None:
        return pathlib.Path(terms_md)
    found = find_terms_markdown(start)
    if found is None:
        raise FileNotFoundError(
            f"Could not find terms_and_metrics.md above {start}"
        )
    return found


def parse_terms_markdown(
    terms_md: str | pathlib.Path,
) -> dict[str, str]:
    """Parse ``<a id="term-..."></a>`` rows from a Markdown glossary table."""
    text = pathlib.Path(terms_md).read_text(encoding="utf-8")
    defs: dict[str, str] = {}
    for match in _TERM_ROW_RE.finditer(text):
        slug = match.group(1).strip()
        meaning = match.group(3).strip().replace('"', "'")
        defs[slug] = meaning
    return defs


def _parse_term_labels(
    terms_md: str | pathlib.Path,
) -> dict[str, tuple[str, str]]:
    """Map display terms (including slash-separated aliases) to (slug, meaning)."""
    text = pathlib.Path(terms_md).read_text(encoding="utf-8")
    mapping: dict[str, tuple[str, str]] = {}
    for match in _TERM_ROW_RE.finditer(text):
        slug = match.group(1).strip()
        raw_label = match.group(2).strip().strip("*` ")
        meaning = match.group(3).strip().replace('"', "'")
        aliases = [raw_label]
        if "/" in raw_label:
            aliases.extend(
                part.strip() for part in raw_label.split("/") if part.strip()
            )
        for alias in aliases:
            if alias:
                mapping[alias] = (slug, meaning)
    return mapping


def render_with_glossary(
    text: str,
    terms_md: str | pathlib.Path | None = None,
    *,
    terms_href: str | None = None,
    display_in_notebook: bool = True,
) -> str:
    """Render plain text or HTML with live ``<abbr title="...">`` glossary hovers.

    Reads definitions at runtime from ``terms_md`` (auto-discovered from the
    current working directory when omitted), wraps matched terms in
    dotted-underline ``<abbr>`` elements (optionally linked to
    ``terms_href#slug``), displays via ``IPython.display.HTML`` when inside
    Jupyter, and returns the rendered HTML string.
    """
    resolved_terms = _resolve_terms_path(terms_md, pathlib.Path.cwd())
    term_map = _parse_term_labels(resolved_terms)
    escaped = html.escape(text)
    if term_map:
        #? Match longest labels first to prefer 'GENCODE v17' over shorter substrings.
        ordered = sorted(term_map.keys(), key=len, reverse=True)
        pattern = re.compile(
            r"(?<![A-Za-z0-9_])("
            + "|".join(re.escape(html.escape(k)) for k in ordered)
            + r")(?![A-Za-z0-9_])"
        )
        lookup = {html.escape(k): v for k, v in term_map.items()}

        def _wrap(
            match: re.Match[str],
        ) -> str:
            token = match.group(1)
            slug, meaning = lookup[token]
            tip = html.escape(meaning, quote=True)
            abbr = (
                f'<abbr title="{tip}" '
                'style="text-decoration: underline dotted; cursor: help;">'
                f"{token}</abbr>"
            )
            if terms_href:
                href = html.escape(terms_href, quote=True)
                return (
                    f'<a href="{href}#{slug}" '
                    f'style="color: inherit; text-decoration: none;">{abbr}</a>'
                )
            return abbr

        rendered = pattern.sub(_wrap, escaped)
    else:
        rendered = escaped

    body = rendered.replace("\n", "<br/>")
    rendered_html = f'<div style="line-height: 1.5;">{body}</div>'
    if display_in_notebook:
        try:
            from IPython.display import HTML, display

            display(HTML(rendered_html))
        except ImportError:
            pass
    return rendered_html


def sync_term_tooltips(
    target: str | pathlib.Path,
    terms_md: str | pathlib.Path | None = None,
    *,
    apply: bool = True,
) -> int:
    """Populate or refresh Markdown hover ``"tooltip"`` titles on ``#term-...`` links.

    Works on both ``.md`` files and Markdown cells inside ``.ipynb`` notebooks.
    Auto-discovers ``terms_and_metrics.md`` from ``target`` when ``terms_md`` is
    omitted. Returns the number of links whose tooltip text changed.
    """
    path = pathlib.Path(target)
    resolved_terms = _resolve_terms_path(terms_md, path)
    defs = parse_terms_markdown(resolved_terms)
    count = 0

    def _replace(
        match: re.Match[str],
    ) -> str:
        nonlocal count
        label, url, slug = match.group(1), match.group(2), match.group(3)
        meaning = defs.get(slug)
        if not meaning:
            return match.group(0)
        replacement = f'[{label}]({url} "{meaning}")'
        if replacement == match.group(0):
            return replacement
        count += 1
        return replacement

    if path.suffix == ".ipynb":
        nb = json.loads(path.read_text(encoding="utf-8"))
        for cell in nb.get("cells", []):
            if cell.get("cell_type") != "markdown":
                continue
            src = "".join(cell.get("source", []))
            updated = _TERM_LINK_RE.sub(_replace, src)
            lines = [line + "\n" for line in updated.splitlines()]
            if lines:
                lines[-1] = lines[-1].rstrip("\n")
            cell["source"] = lines
        if apply and count > 0:
            _atomic_write_text(path, json.dumps(nb, indent=1) + "\n")
    else:
        src = path.read_text(encoding="utf-8")
        updated = _TERM_LINK_RE.sub(_replace, src)
        if apply and count > 0:
            _atomic_write_text(path, updated)
    return count


_PROTECTED_MD_RE = re.compile(
    r'(```[\s\S]*?```|`[^`\n]+`|\[[^\]]+\]\((?:[^()"]|"[^"]*")+\)|<[^>]+>)'
)


def _markdown_math_spans(
    text: str,
) -> list[tuple[int, int]]:
    """Locate mathematical spans outside existing Markdown code and links.

    Parameters
    ----------
    text : str
        A Markdown document or notebook Markdown cell.

    Returns
    -------
    list[tuple[int, int]]
        Ordered half-open character ranges. An unmatched mathematical opener
        protects the remainder of the block rather than risking a rewrite.
    """
    protected = [match.span() for match in _PROTECTED_MD_RE.finditer(text)]
    fence_start: int | None = None
    fence_character = ""
    fence_width = 0
    offset = 0
    for line in text.splitlines(keepends=True):
        fence = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", line.rstrip("\r\n"))
        if fence:
            token, suffix = fence.groups()
            if fence_start is None:
                fence_start = offset
                fence_character, fence_width = token[0], len(token)
            elif (
                token[0] == fence_character
                and len(token) >= fence_width
                and not suffix.strip()
            ):
                protected.append((fence_start, offset + len(line)))
                fence_start = None
        offset += len(line)
    if fence_start is not None:
        protected.append((fence_start, len(text)))
    protected.sort()

    def escaped(
        position: int,
    ) -> bool:
        preceding = position - 1
        while preceding >= 0 and text[preceding] == "\\":
            preceding -= 1
        return (position - preceding - 1) % 2 == 1

    spans: list[tuple[int, int]] = []
    cursor = 0
    protected_index = 0
    while cursor < len(text):
        while (
            protected_index < len(protected) and protected[protected_index][1] <= cursor
        ):
            protected_index += 1
        if protected_index < len(protected):
            start, end = protected[protected_index]
            if start <= cursor < end:
                cursor = end
                continue
        closing = ""
        width = 0
        if text[cursor] == "$" and not escaped(cursor):
            width = 2 if text.startswith("$$", cursor) else 1
            closing = "$" * width
        elif text.startswith(("\\(", "\\["), cursor) and not escaped(cursor):
            width = 2
            closing = "\\)" if text[cursor + 1] == "(" else "\\]"
        if not closing:
            cursor += 1
            continue
        end = text.find(closing, cursor + width)
        while end >= 0 and escaped(end):
            end = text.find(closing, end + len(closing))
        stop = len(text) if end < 0 else end + len(closing)
        spans.append((cursor, stop))
        cursor = stop
    return spans


def autolink_terms(
    target: str | pathlib.Path,
    terms_md: str | pathlib.Path | None = None,
    *,
    terms_href: str | None = None,
    first_only_per_block: bool = True,
    include_tooltips: bool = True,
    apply: bool = True,
) -> int:
    """Auto-replace plain glossary terms with clickable links and hover tooltips.

    Auto-discovers ``terms_and_metrics.md`` when ``terms_md`` is omitted and
    computes ``terms_href`` via ``os.path.relpath`` when omitted. Skips
    Markdown headings, existing ``[...](...)`` links, inline code, fenced code
    blocks, HTML tags and mathematical notation so repeated runs are idempotent.
    Dollar and backslash delimiters are recognized across lines. An unmatched
    mathematical opener protects the rest of the Markdown block. Works on both
    ``.md`` files and Markdown cells inside ``.ipynb`` notebooks.
    """
    path = pathlib.Path(target)
    resolved_terms = _resolve_terms_path(terms_md, path)
    if path.resolve() == resolved_terms.resolve():
        return 0
    href = (
        terms_href
        if terms_href is not None
        else os.path.relpath(resolved_terms.resolve(), path.resolve().parent).replace(
            "\\", "/"
        )
    )
    term_map = _parse_term_labels(resolved_terms)
    if not term_map:
        return 0
    ordered = sorted(term_map.keys(), key=len, reverse=True)
    term_re = re.compile(
        r"(?<![A-Za-z0-9_])("
        + "|".join(re.escape(k) for k in ordered)
        + r")(?![A-Za-z0-9_])"
    )
    count = 0

    def _link_block(
        block: str,
    ) -> str:
        nonlocal count
        seen: set[str] = set(re.findall(r"#(term-[a-zA-Z0-9_-]+)", block))
        out_lines: list[str] = []
        in_fence = False
        math_spans = _markdown_math_spans(block)
        math_starts = [start for start, _ in math_spans]
        line_offset = 0
        for raw_line in block.splitlines(keepends=True):
            line_start = line_offset
            line_offset += len(raw_line)
            line = raw_line.rstrip("\r\n")
            stripped = line.lstrip()
            if stripped.startswith(("```", "~~~")):
                in_fence = not in_fence
                out_lines.append(line)
                continue
            #? Skip fenced code, headings, table separator/rows, and HTML lines.
            if in_fence or stripped.startswith(("#", "|", "<")):
                out_lines.append(line)
                continue
            parts = _PROTECTED_MD_RE.split(line)
            part_start = line_start
            for idx, seg in enumerate(parts):
                segment_start = part_start
                part_start += len(seg)
                if idx % 2 or not seg:
                    continue

                def _sub(
                    match: re.Match[str],
                    segment_start: int = segment_start,
                ) -> str:
                    nonlocal count
                    token = match.group(1)
                    position = segment_start + match.start()
                    math_index = bisect_right(math_starts, position) - 1
                    if math_index >= 0 and position < math_spans[math_index][1]:
                        return token
                    slug, meaning = term_map[token]
                    if first_only_per_block and slug in seen:
                        return token
                    seen.add(slug)
                    count += 1
                    if include_tooltips and meaning:
                        return f'[{token}]({href}#{slug} "{meaning}")'
                    return f"[{token}]({href}#{slug})"

                parts[idx] = term_re.sub(_sub, seg)
            out_lines.append("".join(parts))
        return "\n".join(out_lines)

    if path.suffix == ".ipynb":
        nb = json.loads(path.read_text(encoding="utf-8"))
        for cell in nb.get("cells", []):
            if cell.get("cell_type") != "markdown":
                continue
            src = "".join(cell.get("source", []))
            updated = _link_block(src)
            lines = [ln + "\n" for ln in updated.splitlines()]
            if lines:
                lines[-1] = lines[-1].rstrip("\n")
            cell["source"] = lines
        if apply and count > 0:
            _atomic_write_text(path, json.dumps(nb, indent=1) + "\n")
    else:
        src = path.read_text(encoding="utf-8")
        updated = _link_block(src)
        if apply and count > 0:
            _atomic_write_text(path, updated + ("\n" if src.endswith("\n") else ""))
    return count


_CAPTION_BOILERPLATE_PREFIXES: tuple[str, ...] = (
    "native uchimata",
    "model panels:",
    "glyph radius",
    "full provenance:",
    "numerical summaries match",
    "shared display multiplier",
    "no smoothing or coordinate change",
    "only figure styling changed",
    "model panels are raster",
)


def summarize_caption(
    caption: str,
    *,
    max_chars: int = 240,
) -> tuple[str, bool]:
    """Return ``(short_summary, was_trimmed)`` with 1-2 lead sentences up front."""
    compact = re.sub(r"\s+", " ", caption).strip()
    if len(compact) <= max_chars:
        return compact, False
    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", compact)
        if s.strip()
    ]
    kept = [
        s
        for s in sentences
        if not s.lower().startswith(_CAPTION_BOILERPLATE_PREFIXES)
    ] or sentences
    chosen: list[str] = []
    total = 0
    for sent in kept:
        if chosen and (len(chosen) >= 2 or total + len(sent) + 1 > max_chars):
            break
        chosen.append(sent)
        total += len(sent) + 1
    summary = " ".join(chosen)
    return summary, len(summary) < len(compact)


def _display_html_if_notebook(
    rendered_html: str,
    *,
    display_in_notebook: bool,
) -> None:
    if not display_in_notebook:
        return
    try:
        from IPython.display import HTML, display

        display(HTML(rendered_html))
    except ImportError:
        pass


def display_figure_card(
    image_path: str | pathlib.Path,
    caption: str = "",
    *,
    title: str | None = None,
    width: int = 1000,
    records: t.Sequence[tuple[str, str | pathlib.Path]] = (),
    base_dir: str | pathlib.Path | None = None,
    terms_md: str | pathlib.Path | None = None,
    terms_href: str | None = None,
    max_summary_chars: int = 240,
    display_in_notebook: bool = True,
) -> str:
    """Render a figure card with short takeaway and collapsible full caption.

    Displays the image (in Jupyter when ``display_in_notebook`` is True), shows
    1-2 lead sentences right underneath (with optional glossary hover tooltips),
    and tucks the full verbatim caption plus record links into a ``<details>``
    dropdown. Returns the rendered HTML summary block.
    """
    img = pathlib.Path(image_path)
    caption_text = caption
    if not caption_text:
        sidecar = img.with_suffix(".txt")
        if sidecar.is_file():
            caption_text = sidecar.read_text(encoding="utf-8").strip()

    summary, was_trimmed = summarize_caption(
        caption_text, max_chars=max_summary_chars
    )
    resolved_terms: pathlib.Path | None = None
    if terms_md is not None:
        resolved_terms = pathlib.Path(terms_md)
    else:
        resolved_terms = find_terms_markdown(img)

    if resolved_terms is not None and resolved_terms.is_file() and summary:
        summary_html = render_with_glossary(
            summary,
            resolved_terms,
            terms_href=terms_href,
            display_in_notebook=False,
        )
    else:
        summary_html = f"<p>{html.escape(summary)}</p>" if summary else ""

    anchor_base = pathlib.Path(base_dir).resolve() if base_dir else pathlib.Path.cwd()
    link_items: list[str] = []
    for label, target in records:
        rel = os.path.relpath(pathlib.Path(target).resolve(), anchor_base).replace(
            "\\", "/"
        )
        href = quote(rel, safe="/")
        link_items.append(
            f'<a href="{html.escape(href, quote=True)}">{html.escape(label)}</a>'
        )
    links_html = f"<p>Records: {', '.join(link_items)}</p>" if link_items else ""

    parts: list[str] = []
    if title:
        parts.append(f"<h3>{html.escape(title)}</h3>")
    if summary_html:
        parts.append(summary_html)
    if was_trimmed or links_html:
        details_label = (
            "Full saved caption &amp; records"
            if was_trimmed
            else "Caption source &amp; records"
        )
        full_body = (
            f"<p>{html.escape(caption_text)}</p>" if was_trimmed else ""
        )
        parts.append(
            f"<details><summary>{details_label}</summary>"
            f"{full_body}{links_html}</details>"
        )

    card_html = "\n".join(parts)
    if display_in_notebook:
        try:
            from IPython.display import HTML, Image, display

            if title:
                display(HTML(f"<h3>{html.escape(title)}</h3>"))
            if img.is_file():
                display(Image(filename=str(img), width=width))
            body_html = "\n".join(parts[1:] if title else parts)
            if body_html:
                display(HTML(body_html))
        except ImportError:
            pass
    return card_html


def _format_cell_value(
    value: t.Any,
    precision: int,
) -> str:
    if isinstance(value, bool) or value is None:
        return "" if value is None else str(value)
    if isinstance(value, float):
        return f"{value:.{precision}f}"
    return str(value)


def display_table(
    data: t.Any,
    *,
    caption: str | None = None,
    precision: int = 3,
    terms_md: str | pathlib.Path | None = None,
    terms_href: str | None = None,
    display_in_notebook: bool = True,
) -> str:
    """Render a DataFrame or sequence of dicts as HTML with glossary header hovers.

    Matches column headers against ``terms_and_metrics.md`` (auto-discovered
    when ``terms_md`` is omitted) and wraps matched headers in ``<abbr>``
    hover tooltips.
    """
    if hasattr(data, "to_dict") and hasattr(data, "columns"):
        columns = [str(c) for c in list(data.columns)]
        rows = data.to_dict(orient="records")
    elif isinstance(data, t.Sequence) and data and isinstance(data[0], t.Mapping):
        columns = [str(k) for k in data[0].keys()]
        rows = list(data)
    else:
        columns = []
        rows = []

    resolved_terms = (
        pathlib.Path(terms_md)
        if terms_md is not None
        else find_terms_markdown(pathlib.Path.cwd())
    )
    term_map = (
        _parse_term_labels(resolved_terms)
        if resolved_terms is not None and resolved_terms.is_file()
        else {}
    )

    def _render_header(
        col: str,
    ) -> str:
        entry = term_map.get(col)
        if entry is None:
            return html.escape(col)
        slug, meaning = entry
        tip = html.escape(meaning, quote=True)
        abbr = (
            f'<abbr title="{tip}" '
            'style="text-decoration: underline dotted; cursor: help;">'
            f"{html.escape(col)}</abbr>"
        )
        if terms_href:
            href = html.escape(terms_href, quote=True)
            return (
                f'<a href="{href}#{slug}" '
                f'style="color: inherit; text-decoration: none;">{abbr}</a>'
            )
        return abbr

    thead = "".join(f"<th>{_render_header(c)}</th>" for c in columns)
    tbody_rows: list[str] = []
    for row in rows:
        tds = "".join(
            f"<td>{html.escape(_format_cell_value(row.get(c), precision))}</td>"
            for c in columns
        )
        tbody_rows.append(f"<tr>{tds}</tr>")
    cap_html = f"<caption>{html.escape(caption)}</caption>" if caption else ""
    table_html = (
        f"<table>{cap_html}"
        f"<thead><tr>{thead}</tr></thead>"
        f"<tbody>{''.join(tbody_rows)}</tbody></table>"
    )
    _display_html_if_notebook(
        table_html, display_in_notebook=display_in_notebook
    )
    return table_html


def _git_summary(
    cwd: pathlib.Path,
) -> tuple[str, str]:
    """Return ``(branch, short_commit_with_dirty)`` or ``('unknown', 'unknown')``."""
    try:
        branch = subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=str(cwd),
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        commit = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(cwd),
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        dirty = bool(
            subprocess.check_output(
                ["git", "status", "--porcelain"],
                cwd=str(cwd),
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
        )
        return branch, f"{commit}{'-dirty' if dirty else ''}"
    except Exception:
        return "unknown", "unknown"


def display_run_info(
    *,
    extra: t.Mapping[str, t.Any] | None = None,
    input_files: t.Sequence[str | pathlib.Path] = (),
    cwd: str | pathlib.Path | None = None,
    display_in_notebook: bool = True,
) -> str:
    """Render a compact collapsible run-environment stamp for notebooks."""
    work_dir = pathlib.Path(cwd) if cwd is not None else pathlib.Path.cwd()
    branch, commit = _git_summary(work_dir)
    env_name = os.environ.get("CONDA_DEFAULT_ENV") or pathlib.Path(sys.prefix).name
    py_ver = (
        f"{sys.version_info.major}.{sys.version_info.minor}"
        f".{sys.version_info.micro}"
    )
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M UTC")

    items: list[str] = [
        f"<li><strong>Timestamp:</strong> {html.escape(stamp)}</li>",
        f"<li><strong>Env:</strong> <code>{html.escape(env_name)}</code> "
        f"(Python {html.escape(py_ver)})</li>",
        f"<li><strong>Git:</strong> <code>{html.escape(branch)}</code> @ "
        f"<code>{html.escape(commit)}</code></li>",
    ]
    if extra:
        for key, val in extra.items():
            items.append(
                f"<li><strong>{html.escape(str(key))}:</strong> "
                f"{html.escape(str(val))}</li>"
            )
    for fp in input_files:
        p = pathlib.Path(fp)
        digest = (
            file_fingerprint(p, mode="sha256")[:12] if p.is_file() else "missing"
        )
        items.append(
            f"<li><strong>Input:</strong> <code>{html.escape(p.name)}</code> "
            f"(sha256:{html.escape(digest)})</li>"
        )

    info_html = (
        f"<details><summary>Run info ({html.escape(env_name)} | "
        f"{html.escape(commit)} | {html.escape(stamp)})</summary>"
        f"<ul>{''.join(items)}</ul></details>"
    )
    _display_html_if_notebook(
        info_html, display_in_notebook=display_in_notebook
    )
    return info_html


def run_notebook(
    path: str | pathlib.Path,
    *,
    timeout: int = 600,
    cwd: str | pathlib.Path | None = None,
    allow_errors: bool = False,
    save_in_place: bool = False,
) -> dict[str, t.Any]:
    """Execute a Jupyter notebook headlessly via ``nbclient`` with cell timings.

    Returns a dictionary containing ``ok``, ``path``, ``elapsed_s``,
    ``cell_count``, and ``error`` (if any). Raises ``ImportError`` with install
    guidance if ``nbformat`` / ``nbclient`` are not installed.
    """
    try:
        import nbclient
        import nbformat
    except ImportError as exc:
        raise ImportError(
            "run_notebook requires 'nbformat' and 'nbclient' "
            "(install them in the active environment)."
        ) from exc

    nb_path = pathlib.Path(path).resolve()
    run_cwd = str(pathlib.Path(cwd).resolve()) if cwd else str(nb_path.parent)
    nb = nbformat.read(str(nb_path), as_version=4)
    client = nbclient.NotebookClient(
        nb,
        timeout=timeout,
        allow_errors=allow_errors,
        resources={"metadata": {"path": run_cwd}},
    )
    t0 = time.monotonic()
    error_msg: str | None = None
    try:
        client.execute()
    except Exception as exc:
        error_msg = str(exc)
        if not allow_errors:
            raise
    elapsed = round(time.monotonic() - t0, 3)
    if save_in_place and error_msg is None:
        nbformat.write(nb, str(nb_path))
    return {
        "ok": error_msg is None,
        "path": str(nb_path),
        "elapsed_s": elapsed,
        "cell_count": len(nb.cells),
        "error": error_msg,
    }
