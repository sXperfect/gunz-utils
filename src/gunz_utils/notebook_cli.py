"""CLI utilities for scaffolding, auditing, and stripping Jupyter notebooks."""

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
import argparse
import json
import os
import pathlib
import re
import sys
import typing as t

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from .notebook_assets import _atomic_write_text, find_terms_markdown

__all__ = [
    "audit_notebook",
    "main",
    "scaffold_notebook",
    "strip_notebook_outputs",
]

_MD_LINK_RE = re.compile(r"\]\(([^)\s\"#]+)(?:#[^)\s\"]*)?(?:\s+\"[^\"]*\")?\)")


def _iter_notebooks(
    target: pathlib.Path,
) -> list[pathlib.Path]:
    """Return sorted ``.ipynb`` files under ``target`` skipping checkpoints."""
    if target.is_file():
        return [target] if target.suffix.lower() == ".ipynb" else []
    return sorted(
        p
        for p in target.rglob("*.ipynb")
        if p.is_file()
        and ".ipynb_checkpoints" not in p.parts
        and ".git" not in p.parts
    )


def _make_cell(
    cell_type: str,
    text: str,
) -> dict[str, t.Any]:
    lines = [ln + "\n" for ln in text.splitlines()]
    if lines:
        lines[-1] = lines[-1].rstrip("\n")
    cell: dict[str, t.Any] = {
        "cell_type": cell_type,
        "metadata": {},
        "source": lines,
    }
    if cell_type == "code":
        cell["execution_count"] = None
        cell["outputs"] = []
    return cell


def scaffold_notebook(
    destination: str | pathlib.Path,
    *,
    title: str | None = None,
    expected_env: str | None = None,
    overwrite: bool = False,
) -> pathlib.Path:
    """Create a notebook pre-wired with the 5 standard setup cells."""
    dest = pathlib.Path(destination)
    if dest.exists() and not overwrite:
        raise FileExistsError(f"Notebook already exists: {dest}")

    nb_title = title or dest.stem.replace("_", " ").replace("-", " ").title()
    terms = find_terms_markdown(dest.parent)
    terms_line = ""
    if terms is not None:
        rel_terms = os.path.relpath(terms, dest.resolve().parent).replace("\\", "/")
        terms_line = f"\n\nTerms and metrics glossary: [{terms.name}]({rel_terms})"

    env_arg = f'expected_env="{expected_env}", ' if expected_env else ""
    cells = [
        _make_cell(
            "markdown",
            f"# {nb_title}\n\nShort summary of what this notebook checks.{terms_line}",
        ),
        _make_cell(
            "code",
            "# Global Imports\n"
            "from __future__ import annotations\n\n"
            "import json\n"
            "import pathlib\n",
        ),
        _make_cell(
            "code",
            "# Third-Party Imports & Environment Check\n"
            "import matplotlib.pyplot as plt\n"
            "import numpy as np\n"
            "import pandas as pd\n"
            "from gunz_utils import (\n"
            "    ArtifactCache,\n"
            "    NotebookAssets,\n"
            "    apply_plot_style,\n"
            "    display_run_info,\n"
            "    setup_notebook,\n"
            ")\n\n"
            f"PROJECT_ROOT = setup_notebook({env_arg}verbose=True)\n"
            "display_run_info()\n",
        ),
        _make_cell(
            "code",
            "# Local Imports\n"
            "# from <package> import ...\n",
        ),
        _make_cell(
            "code",
            "# Constants & Paths\n"
            "NOTEBOOK_DIR = pathlib.Path.cwd()\n"
            "ASSETS = NotebookAssets(NOTEBOOK_DIR)\n"
            "CACHE = ArtifactCache(NOTEBOOK_DIR / '.cache')\n",
        ),
        _make_cell(
            "code",
            "# Plot Style (PNG-first)\n"
            'apply_plot_style(preset="paper", fmt="png")\n',
        ),
    ]
    payload: dict[str, t.Any] = {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": f"Python ({expected_env or 'default'})",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python", "version": "3.12"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    _atomic_write_text(dest, json.dumps(payload, indent=1) + "\n")
    return dest


def audit_notebook(
    path: str | pathlib.Path,
    *,
    max_mb: float = 5.0,
) -> dict[str, t.Any]:
    """Audit one notebook for size, errors, execution order, and broken links."""
    nb_path = pathlib.Path(path)
    size_bytes = nb_path.stat().st_size
    size_mb = round(size_bytes / (1024 * 1024), 3)
    issues: list[str] = []

    if size_mb > max_mb:
        issues.append(f"size {size_mb:.2f} MB exceeds {max_mb:.2f} MB limit")

    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    cells = nb.get("cells", [])
    exec_counts: list[int] = []
    image_bytes = 0
    error_cells: list[int] = []
    broken_links: list[str] = []

    for idx, cell in enumerate(cells):
        ctype = cell.get("cell_type")
        if ctype == "code":
            ec = cell.get("execution_count")
            if isinstance(ec, int):
                exec_counts.append(ec)
            for out in cell.get("outputs", []):
                if out.get("output_type") == "error":
                    error_cells.append(idx)
                data = out.get("data", {})
                for mime in ("image/png", "image/jpeg", "image/svg+xml"):
                    raw_img = data.get(mime)
                    if isinstance(raw_img, str):
                        image_bytes += len(raw_img)
                    elif isinstance(raw_img, list):
                        image_bytes += sum(len(s) for s in raw_img)
        elif ctype == "markdown":
            src = "".join(cell.get("source", []))
            for match in _MD_LINK_RE.finditer(src):
                href = match.group(1)
                if href.startswith(("http://", "https://", "mailto:", "file://", "#")):
                    continue
                if not (nb_path.parent / href).exists():
                    broken_links.append(href)

    if exec_counts and exec_counts != sorted(exec_counts):
        issues.append(f"out-of-order execution counts: {exec_counts}")
    if error_cells:
        issues.append(f"error traceback in cell(s): {error_cells}")
    if broken_links:
        issues.append(f"broken relative link(s): {sorted(set(broken_links))}")

    manifest_path = nb_path.parent / "assets" / "tables" / "figure-manifest.json"
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for row in manifest.get("figures", []):
                png_rel = row.get("png")
                if png_rel and not (nb_path.parent / png_rel).exists():
                    issues.append(f"manifest missing png: {png_rel}")
        except ValueError:
            issues.append("invalid JSON in assets/tables/figure-manifest.json")

    return {
        "path": str(nb_path),
        "size_mb": size_mb,
        "embedded_image_mb": round(image_bytes / (1024 * 1024), 3),
        "cell_count": len(cells),
        "issues": issues,
    }


def strip_notebook_outputs(
    path: str | pathlib.Path,
    *,
    apply: bool = False,
) -> int:
    """Strip cell outputs and execution counts from a notebook.

    Returns the number of code cells that had outputs or execution counts.
    """
    nb_path = pathlib.Path(path)
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    cleared = 0
    for cell in nb.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        had_data = bool(cell.get("outputs")) or cell.get("execution_count") is not None
        if had_data:
            cleared += 1
            cell["outputs"] = []
            cell["execution_count"] = None
    if apply and cleared > 0:
        _atomic_write_text(nb_path, json.dumps(nb, indent=1) + "\n")
    return cleared


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gunz-nb",
        description="Scaffold, audit, and strip Jupyter notebooks.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_new = sub.add_parser("new", help="Create a standard 5-cell notebook")
    p_new.add_argument("path", help="Destination .ipynb path")
    p_new.add_argument("--env", default=None, help="Expected mamba/conda env name")
    p_new.add_argument("--title", default=None, help="Notebook H1 title")
    p_new.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite if destination exists",
    )

    p_aud = sub.add_parser("audit", help="Audit notebook size, links, and outputs")
    p_aud.add_argument("target", help="Notebook file or directory")
    p_aud.add_argument(
        "--max-mb",
        type=float,
        default=5.0,
        help="Warn if notebook exceeds this size in MB (default: 5.0)",
    )
    p_aud.add_argument(
        "--check",
        action="store_true",
        help="Exit 1 if any notebook has issues",
    )
    p_aud.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="Emit JSON summary",
    )

    p_str = sub.add_parser("strip", help="Strip saved outputs and execution counts")
    p_str.add_argument("target", help="Notebook file or directory")
    p_str.add_argument(
        "--apply",
        action="store_true",
        help="Write stripped notebooks in place (dry-run by default)",
    )
    return parser


def main(
    argv: t.Sequence[str] | None = None,
) -> int:
    """CLI entry point for ``gunz-nb``."""
    args = _build_parser().parse_args(argv)
    if args.command == "new":
        created = scaffold_notebook(
            args.path,
            title=args.title,
            expected_env=args.env,
            overwrite=args.overwrite,
        )
        print(f"[created] {created}")
        return 0

    if args.command == "audit":
        nbs = _iter_notebooks(pathlib.Path(args.target))
        results = [audit_notebook(nb, max_mb=args.max_mb) for nb in nbs]
        if args.as_json:
            print(json.dumps(results, indent=2))
        else:
            for res in results:
                status = "WARN" if res["issues"] else "OK"
                print(
                    f"[{status}] {res['path']} "
                    f"({res['size_mb']:.2f} MB, imgs={res['embedded_image_mb']:.2f} MB)"
                )
                for issue in res["issues"]:
                    print(f"  - {issue}")
        has_issues = any(r["issues"] for r in results)
        return 1 if (args.check and has_issues) else 0

    if args.command == "strip":
        nbs = _iter_notebooks(pathlib.Path(args.target))
        total = 0
        for nb in nbs:
            n_cleared = strip_notebook_outputs(nb, apply=args.apply)
            if n_cleared > 0:
                total += n_cleared
                verb = "stripped" if args.apply else "would strip"
                print(f"[{verb}] {nb}: {n_cleared} cell(s)")
        print(f"Total: {total} cell(s) across {len(nbs)} notebook(s)")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
