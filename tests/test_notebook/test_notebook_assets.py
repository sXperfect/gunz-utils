"""Unit tests for gunz_utils.notebook_assets and setup_notebook env checks."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================
from __future__ import annotations

import json
import pathlib
import warnings

# =============================================================================
# THIRD-PARTY IMPORTS
# =============================================================================
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils import (
    ArtifactCache,
    NotebookAssets,
    apply_plot_style,
    autolink_terms,
    display_figure_card,
    display_run_info,
    display_table,
    file_fingerprint,
    find_terms_markdown,
    render_with_glossary,
    resolve_data_root,
    setup_notebook,
    summarize_caption,
    sync_term_tooltips,
)
from gunz_utils.notebook_cli import (
    audit_notebook,
    scaffold_notebook,
    strip_notebook_outputs,
)
from gunz_utils.notebook_cli import (
    main as nb_cli_main,
)


def test_notebook_assets_save_figure_png_only_and_manifest(
    tmp_path: pathlib.Path,
) -> None:
    assets = NotebookAssets(tmp_path)
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])

    saved = assets.save_figure(fig, "roc_curve", "ROC comparison across models.")
    assert set(saved.keys()) == {"png", "txt"}
    assert saved["png"].exists()
    assert saved["txt"].read_text(encoding="utf-8").strip() == (
        "ROC comparison across models."
    )
    manifest = json.loads(assets.manifest_path.read_text(encoding="utf-8"))
    assert len(manifest["figures"]) == 1
    assert manifest["figures"][0]["name"] == "roc_curve"
    assert len(manifest["figures"][0]["png_sha256"]) == 64


def test_notebook_assets_save_and_load_table(
    tmp_path: pathlib.Path,
) -> None:
    assets = NotebookAssets(tmp_path)
    rows = [
        {"model": "PEKORA", "auroc": "0.664"},
        {"model": "FLAMINGO", "auroc": "0.580"},
    ]
    saved = assets.save_table(rows, "summary", title="Summary Table")
    assert saved["csv"].exists()
    assert saved["md"].exists()
    assert "| PEKORA | 0.664 |" in saved["md"].read_text(encoding="utf-8")

    loaded = assets.load_table("summary", as_dataframe=False)
    assert len(loaded) == 2
    assert loaded[0]["model"] == "PEKORA"


def test_artifact_cache_json_npz_and_invalidation(
    tmp_path: pathlib.Path,
) -> None:
    cache = ArtifactCache(tmp_path / "cache")
    calls = {"n": 0}

    def _compute_json() -> dict[str, int]:
        calls["n"] += 1
        return {"value": 42}

    v1 = cache.get_or_compute("demo", {"seed": 1}, _compute_json, codec="json")
    v2 = cache.get_or_compute("demo", {"seed": 1}, _compute_json, codec="json")
    assert v1 == v2 == {"value": 42}
    assert calls["n"] == 1
    assert cache.stats == {"hits": 1, "misses": 1}

    #? Different key input triggers recomputation.
    cache.get_or_compute("demo", {"seed": 2}, _compute_json, codec="json")
    assert calls["n"] == 2

    #? npz+json round-trip
    meta, arrays = cache.get_or_compute(
        "arrays",
        {"k": 10},
        lambda: ({"auroc": 0.75}, {"scores": np.array([1.0, 2.0])}),
        codec="npz+json",
    )
    meta2, arrays2 = cache.get_or_compute(
        "arrays",
        {"k": 10},
        lambda: ({"auroc": 0.0}, {"scores": np.array([0.0])}),
        codec="npz+json",
    )
    assert meta == meta2 == {"auroc": 0.75}
    assert np.allclose(arrays["scores"], arrays2["scores"])

    cache.invalidate("demo")
    assert not (tmp_path / "cache" / "demo").exists()


def test_file_fingerprint_and_resolve_data_root(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sample = tmp_path / "data.txt"
    sample.write_text("hello", encoding="utf-8")
    assert len(file_fingerprint(sample, mode="sha256")) == 64
    assert str(sample.resolve()) in file_fingerprint(sample, mode="stat")

    fallback = tmp_path / "fallback"
    fallback.mkdir()
    assert resolve_data_root([tmp_path / "missing", fallback]) == fallback

    env_dir = tmp_path / "from_env"
    env_dir.mkdir()
    monkeypatch.setenv("TEST_GUNZ_DATA_ROOT", str(env_dir))
    assert (
        resolve_data_root([fallback], env_var="TEST_GUNZ_DATA_ROOT") == env_dir
    )

    with pytest.raises(FileNotFoundError):
        resolve_data_root([tmp_path / "nope"])


def test_apply_plot_style_and_setup_notebook_expected_env() -> None:
    params = apply_plot_style(preset="paper", fmt="png")
    assert params["savefig.format"] == "png"
    assert plt.rcParams["savefig.format"] == "png"

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        setup_notebook(
            anchor=str(pathlib.Path(__file__).parent),
            autoreload=False,
            expected_env="__definitely_wrong_env__",
        )
    assert any("expected '__definitely_wrong_env__'" in str(w.message) for w in caught)


def test_render_with_glossary_and_sync_tooltips(
    tmp_path: pathlib.Path,
) -> None:
    terms = tmp_path / "terms_and_metrics.md"
    terms.write_text(
        "| Shorthand | Meaning | Label |\n"
        "| :--- | :--- | :--- |\n"
        '| <a id="term-hg19"></a>`hg19 / GRCh37` '
        "| Human reference genome build. | hg19 |\n"
        '| <a id="term-auroc"></a>`AUROC` | Area under ROC curve. | AUROC |\n',
        encoding="utf-8",
    )

    out_html = render_with_glossary(
        "Coordinates use hg19 and score AUROC.",
        terms,
        terms_href="terms_and_metrics.md",
        display_in_notebook=False,
    )
    assert 'title="Human reference genome build."' in out_html
    assert 'href="terms_and_metrics.md#term-hg19"' in out_html
    assert 'title="Area under ROC curve."' in out_html

    doc = tmp_path / "note.md"
    doc.write_text("Uses [`hg19`](terms_and_metrics.md#term-hg19).\n", encoding="utf-8")
    updated = sync_term_tooltips(doc, terms)
    assert updated == 1
    assert '"Human reference genome build."' in doc.read_text(encoding="utf-8")


def test_autolink_terms_is_idempotent(
    tmp_path: pathlib.Path,
) -> None:
    terms = tmp_path / "terms_and_metrics.md"
    terms.write_text(
        "| Shorthand | Meaning | Label |\n"
        "| :--- | :--- | :--- |\n"
        '| <a id="term-ld"></a>`LD` | Linkage Disequilibrium. | LD |\n',
        encoding="utf-8",
    )
    doc = tmp_path / "report.md"
    doc.write_text("# LD Heading\n\nHigh LD inflates counts.\n", encoding="utf-8")

    n1 = autolink_terms(doc, terms, terms_href="terms_and_metrics.md")
    n2 = autolink_terms(doc, terms, terms_href="terms_and_metrics.md")
    text = doc.read_text(encoding="utf-8")
    assert n1 == 1
    assert n2 == 0
    assert text.startswith("# LD Heading\n")
    assert '[LD](terms_and_metrics.md#term-ld "Linkage Disequilibrium.")' in text


def test_find_terms_markdown_and_optional_args(
    tmp_path: pathlib.Path,
) -> None:
    (tmp_path / ".git").mkdir()
    glossary = tmp_path / "docs" / "design" / "experiments" / "terms_and_metrics.md"
    glossary.parent.mkdir(parents=True)
    glossary.write_text(
        "| Shorthand | Meaning | Label |\n"
        "| :--- | :--- | :--- |\n"
        '| <a id="term-hg19"></a>`hg19 / GRCh37` '
        "| Human reference genome build. | hg19 |\n",
        encoding="utf-8",
    )
    nb_dir = tmp_path / "notebooks" / "qtl"
    nb_dir.mkdir(parents=True)
    nb_path = nb_dir / "demo.ipynb"
    nb_payload = {
        "cells": [
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": ["Coordinates use hg19 throughout.\n"],
            }
        ],
        "metadata": {},
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    nb_path.write_text(json.dumps(nb_payload), encoding="utf-8")

    assert find_terms_markdown(nb_path) == glossary.resolve()

    #? Dry-run does not modify the notebook.
    assert autolink_terms(nb_path, apply=False) == 1
    assert "terms_and_metrics.md" not in nb_path.read_text(encoding="utf-8")

    #? Auto-discovered glossary and relative href work without explicit arguments.
    assert autolink_terms(nb_path) == 1
    assert autolink_terms(nb_path) == 0
    raw = nb_path.read_text(encoding="utf-8")
    assert "../../docs/design/experiments/terms_and_metrics.md#term-hg19" in raw
    assert "Human reference genome build." in raw

    #? sync_term_tooltips is idempotent and updates when glossary changes.
    assert sync_term_tooltips(nb_path, apply=False) == 0
    glossary.write_text(
        "| Shorthand | Meaning | Label |\n"
        "| :--- | :--- | :--- |\n"
        '| <a id="term-hg19"></a>`hg19 / GRCh37` '
        "| Updated genome build definition. | hg19 |\n",
        encoding="utf-8",
    )
    assert sync_term_tooltips(nb_path, apply=False) == 1
    assert sync_term_tooltips(nb_path) == 1
    assert sync_term_tooltips(nb_path) == 0
    assert "Updated genome build definition." in nb_path.read_text(encoding="utf-8")


def test_display_helpers_and_summarize_caption(
    tmp_path: pathlib.Path,
) -> None:
    terms = tmp_path / "terms_and_metrics.md"
    terms.write_text(
        "| Shorthand | Meaning | Label |\n"
        "| :--- | :--- | :--- |\n"
        '| <a id="term-auroc"></a>`AUROC` | Area under ROC curve. | AUROC |\n',
        encoding="utf-8",
    )

    long_cap = (
        "PEKORA leads distal hQTL AUROC at 0.664. "
        "ShNeigh drops to random after LD pruning. "
        "Native Uchimata 0.3.3 camera settings and glyph radius 0.006. "
        "Full provenance: input-verification.json. "
        + "Extra detail sentence. " * 10
    )
    summary, trimmed = summarize_caption(long_cap, max_chars=120)
    assert trimmed is True
    assert "PEKORA leads" in summary
    assert "Native Uchimata" not in summary

    img = tmp_path / "demo.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\n")
    card_html = display_figure_card(
        img,
        long_cap,
        title="Demo Figure",
        records=[("TXT 1", terms)],
        base_dir=tmp_path,
        terms_md=terms,
        display_in_notebook=False,
    )
    assert "<h3>Demo Figure</h3>" in card_html
    assert 'title="Area under ROC curve."' in card_html
    assert "<details><summary>Full saved caption &amp; records</summary>" in card_html

    tbl_html = display_table(
        [{"Model": "PEKORA", "AUROC": 0.66412}],
        caption="Benchmark",
        precision=3,
        terms_md=terms,
        display_in_notebook=False,
    )
    assert "<caption>Benchmark</caption>" in tbl_html
    assert 'title="Area under ROC curve."' in tbl_html
    assert "<td>0.664</td>" in tbl_html

    info_html = display_run_info(
        extra={"seed": 42},
        input_files=[terms],
        cwd=tmp_path,
        display_in_notebook=False,
    )
    assert "<details><summary>Run info" in info_html
    assert "seed" in info_html
    assert "terms_and_metrics.md" in info_html


def test_gunz_nb_cli_new_audit_strip(
    tmp_path: pathlib.Path,
) -> None:
    nb_path = scaffold_notebook(
        tmp_path / "01_demo.ipynb",
        title="Demo Review",
        expected_env="3d_recon",
    )
    assert nb_path.is_file()
    res = audit_notebook(nb_path)
    assert res["issues"] == []

    #? Inject an output and out-of-order counts, then audit and strip.
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    nb["cells"][1]["execution_count"] = 5
    nb["cells"][2]["execution_count"] = 2
    nb["cells"][2]["outputs"] = [{"output_type": "error", "ename": "ValueError"}]
    nb_path.write_text(json.dumps(nb, indent=1) + "\n", encoding="utf-8")

    assert nb_cli_main(["audit", str(nb_path), "--check"]) == 1
    assert strip_notebook_outputs(nb_path, apply=False) == 2
    assert nb_cli_main(["strip", str(nb_path), "--apply"]) == 0
    assert nb_cli_main(["audit", str(nb_path), "--check"]) == 0


