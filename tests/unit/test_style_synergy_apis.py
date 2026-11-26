"""Unit tests for gunz-utils primitives added for cross-repo tool synergy."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================
from __future__ import annotations

import stat
from pathlib import Path

# =============================================================================
# THIRD-PARTY IMPORTS
# =============================================================================
import pytest

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.cli_utils import sanitize_terminal_text
from gunz_utils.enums import BaseStrEnum
from gunz_utils.io import atomic_write
from gunz_utils.sentinels import UNSET, merge_non_unset, omit_unset
from gunz_utils.sqlite_cache import SQLiteKVCache


class _Color(BaseStrEnum):
    DARK_BLUE = "dark_blue"
    LIGHT_RED = "light_red"


def test_base_str_enum_parse_and_coerce() -> None:
    """BaseStrEnum.parse/coerce resolve fuzzy values and raise clean errors."""
    assert _Color.parse("  DARK-BLUE ") is _Color.DARK_BLUE
    assert _Color.coerce(_Color.LIGHT_RED) is _Color.LIGHT_RED
    assert _Color.coerce("light red") is _Color.LIGHT_RED

    class CustomErr(ValueError):
        pass

    with pytest.raises(CustomErr, match="color must be one of"):
        _Color.parse("purple", label="color", exc_type=CustomErr)


def test_sentinels_omit_and_merge_non_unset() -> None:
    """omit_unset drops UNSET while preserving explicit None."""
    data = {"a": 1, "b": None, "c": UNSET}
    assert omit_unset(data) == {"a": 1, "b": None}

    base = {"line_length": 120, "strict": False, "keep": "yes"}
    override = {"line_length": None, "strict": UNSET, "extra": 42}
    assert merge_non_unset(base, override) == {
        "line_length": None,
        "strict": False,
        "keep": "yes",
        "extra": 42,
    }


def test_atomic_write_reject_symlink_preserve_perms_and_before_replace(
    tmp_path: Path,
) -> None:
    """atomic_write honors reject_symlink, preserve_permissions, and before_replace."""
    target = tmp_path / "script.py"
    target.write_text("old\n", encoding="utf-8")
    target.chmod(0o750)

    link = tmp_path / "link.py"
    link.symlink_to(target)
    with pytest.raises(OSError, match="symbolic link"):
        atomic_write(link, "bad\n", reject_symlink=True)

    called: list[Path] = []

    def _abort(
        p: Path,
    ) -> None:
        called.append(p)
        raise OSError("concurrent edit detected")

    with pytest.raises(OSError, match="concurrent edit detected"):
        atomic_write(
            target,
            "new\n",
            preserve_permissions=True,
            before_replace=_abort,
        )
    assert called == [target]
    assert target.read_text(encoding="utf-8") == "old\n"

    atomic_write(
        target,
        "updated\n",
        durable=True,
        reject_symlink=True,
        preserve_permissions=True,
    )
    assert target.read_text(encoding="utf-8") == "updated\n"
    assert stat.S_IMODE(target.stat().st_mode) == 0o750


def test_sanitize_terminal_text() -> None:
    """sanitize_terminal_text escapes ANSI ESC and C0/C1 control chars."""
    raw = "safe\tline\n\x1b[31mred\x1b[0m\x07"
    sanitized = sanitize_terminal_text(raw)
    assert "\x1b" not in sanitized
    assert "\x07" not in sanitized
    assert "\\x1b[31mred\\x1b[0m\\x07" in sanitized
    assert "safe\tline\n" in sanitized


def test_sqlite_kv_cache_roundtrip_batch_and_metadata_invalidation(
    tmp_path: Path,
) -> None:
    """SQLiteKVCache persists batched entries and invalidates on metadata change."""
    db = tmp_path / "cache.sqlite3"
    with SQLiteKVCache(db, metadata={"schema": "1", "engine": "abc"}) as cache:
        cache.put("a.py", {"ok": True})
        cache.put_many([("b.py", {"count": 2}), ("c.py", {"count": 3})])

    with SQLiteKVCache(db, metadata={"schema": "1", "engine": "abc"}) as cache2:
        assert cache2.get("a.py") == {"ok": True}
        assert cache2.get("b.py") == {"count": 2}
        cache2.delete("b.py")
        assert cache2.get("b.py") is None

    #? Changing metadata invalidates previous entries
    with SQLiteKVCache(db, metadata={"schema": "2", "engine": "abc"}) as cache3:
        assert cache3.get("a.py") is None
        assert cache3.get("c.py") is None
