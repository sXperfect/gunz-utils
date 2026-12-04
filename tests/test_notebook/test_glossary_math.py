"""Preserve scientific notation during optional glossary auto-linking."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from gunz_utils.notebook_assets import autolink_terms


@pytest.mark.parametrize("notebook", [False, True])
@pytest.mark.parametrize(
    "notation",
    [
        "$LR$",
        "$$LR$$",
        "$$\nLR + HR\n$$",
        r"\(LR + HR\)",
        "\\[\nLR + HR\n\\]",
        r"$LR + \$5$",
        "$LR",
        r"\[LR",
    ],
)
def test_math_is_unchanged_and_does_not_consume_first_prose_link(
    tmp_path: Path,
    notation: str,
    notebook: bool,
) -> None:
    """Use a literal notation oracle and separately require eligible prose links."""
    terms = tmp_path / "terms.md"
    terms.write_text(
        "| Term | Meaning |\n"
        "| --- | --- |\n"
        '| <a id="term-lr"></a> LR | Low-depth matrix. |\n'
        '| <a id="term-hr"></a> HR | High-depth matrix. |\n'
    )
    closed = notation not in ("$LR", r"\[LR")
    source = notation + ("\n\nLR is input." if closed else "")
    path = tmp_path / ("review.ipynb" if notebook else "review.md")
    code = dict(
        cell_type="code",
        source=['LR = "keep $LR$"\n'],
        metadata={},
        execution_count=2,
        outputs=[dict(output_type="stream", name="stdout", text=["unchanged\n"])],
    )
    book = dict(
        cells=[
            dict(
                cell_type="markdown",
                source=source.splitlines(keepends=True),
                metadata={},
            ),
            code,
        ],
        metadata=dict(custom="keep"),
        nbformat=4,
        nbformat_minor=4,
    )
    path.write_text(json.dumps(book) if notebook else source)
    original = path.read_bytes()
    expected = int(closed)
    assert autolink_terms(path, terms, terms_href="terms.md", apply=False) == expected
    assert path.read_bytes() == original
    assert autolink_terms(path, terms, terms_href="terms.md") == expected
    updated = json.loads(path.read_text()) if notebook else None
    rendered = "".join(updated["cells"][0]["source"]) if notebook else path.read_text()
    assert rendered.startswith(notation)
    if closed:
        assert '[LR](terms.md#term-lr "Low-depth matrix.") is input.' in rendered
    if notebook:
        assert updated["cells"][1] == code
        assert updated["metadata"] == book["metadata"]
    after = path.read_bytes()
    assert autolink_terms(path, terms, terms_href="terms.md") == 0
    assert path.read_bytes() == after


@pytest.mark.parametrize(
    "prefix",
    [
        r"Price: \$5.",
        "`literal $`",
        '```python\ntext = "$LR"\n```',
        "~~~text\n$LR\n~~~",
    ],
)
def test_escaped_currency_and_code_do_not_open_math_in_later_prose(
    tmp_path: Path,
    prefix: str,
) -> None:
    """Literal dollars in code or currency must not hide an ordinary LR mention."""
    terms = tmp_path / "terms.md"
    terms.write_text(
        "| Term | Meaning |\n"
        "| --- | --- |\n"
        '| <a id="term-lr"></a> LR | Low-depth matrix. |\n'
    )
    path = tmp_path / "review.md"
    path.write_text(prefix + "\n\nLR is input.\n")
    assert autolink_terms(path, terms, terms_href="terms.md") == 1
    assert path.read_text().startswith(prefix)
    assert '[LR](terms.md#term-lr "Low-depth matrix.") is input.' in path.read_text()


@pytest.mark.parametrize("notation", ["$LR$", "$$\nLR\n$$", r"\(LR\)", r"\[LR\]"])
def test_prose_on_both_sides_of_math_links_when_all_mentions_are_requested(
    tmp_path: Path,
    notation: str,
) -> None:
    """Keep protected offsets correct after Unicode text and existing links."""
    terms = tmp_path / "terms.md"
    terms.write_text(
        "| Term | Meaning |\n"
        "| --- | --- |\n"
        '| <a id="term-lr"></a> LR | Low-depth matrix. |\n'
    )
    path = tmp_path / "review.md"
    path.write_text(
        "\u03b1 [reference](notes.md) LR before " + notation + " and LR after.\n"
    )
    assert (
        autolink_terms(path, terms, terms_href="terms.md", first_only_per_block=False)
        == 2
    )
    result = path.read_text()
    assert notation in result
    assert result.count("[LR](terms.md#term-lr") == 2
    assert "[reference](notes.md)" in result


def test_unclosed_math_does_not_hide_a_different_notebook_cell(
    tmp_path: Path,
) -> None:
    """Conservative protection ends at the current Markdown cell boundary."""
    terms = tmp_path / "terms.md"
    terms.write_text(
        "| Term | Meaning |\n"
        "| --- | --- |\n"
        '| <a id="term-lr"></a> LR | Low-depth matrix. |\n'
    )
    path = tmp_path / "review.ipynb"
    path.write_text(
        json.dumps(
            dict(
                cells=[
                    dict(cell_type="markdown", source=["$LR"]),
                    dict(cell_type="markdown", source=["LR is input."]),
                ]
            )
        )
    )
    assert autolink_terms(path, terms, terms_href="terms.md") == 1
    updated = json.loads(path.read_text())
    assert updated["cells"][0]["source"] == ["$LR"]
    assert "[LR](terms.md#term-lr" in "".join(updated["cells"][1]["source"])
