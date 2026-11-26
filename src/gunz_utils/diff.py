"""Hierarchical data diffing, patch application, and inversion for nested mappings and
lists.
"""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class DiffOp(StrEnum):
    """Operation type for a single difference node."""

    ADDED = "ADDED"
    REMOVED = "REMOVED"
    MODIFIED = "MODIFIED"
    UNCHANGED = "UNCHANGED"


@dataclass(frozen=True, slots=True)
class DiffEntry:
    """Represents a discrete path change between two data structures."""

    path: tuple[str | int, ...]
    op: DiffOp
    old_value: Any = None
    new_value: Any = None

    @property
    def path_str(self) -> str:
        """Return dot-delimited path representation."""
        return ".".join(str(p) for p in self.path)


def resolve_path(
    data: Any,
    path: tuple[str | int, ...],
) -> Any:
    """Traverse a nested structure along path. Raises KeyError/IndexError if missing."""
    curr = data
    for step in path:
        if isinstance(curr, Mapping):
            curr = curr[step]
        elif isinstance(curr, (list, tuple)) and isinstance(step, int):
            curr = curr[step]
        else:
            raise LookupError(f"cannot traverse {step!r} on {type(curr).__name__}")
    return curr


def set_path(
    data: Any,
    path: tuple[str | int, ...],
    value: Any,
) -> None:
    """Set a value in a nested structure along path, creating intermediate dicts as
    needed.
    """
    if not path:
        raise ValueError("path must not be empty")
    curr = data
    for step in path[:-1]:
        if isinstance(curr, dict):
            if step not in curr or not isinstance(curr[step], (dict, list)):
                curr[step] = {}
            curr = curr[step]
        elif isinstance(curr, list) and isinstance(step, int):
            curr = curr[step]
        else:
            raise LookupError(f"cannot set along {step!r} on {type(curr).__name__}")

    last = path[-1]
    if isinstance(curr, dict):
        curr[last] = value
    elif isinstance(curr, list) and isinstance(last, int):
        if last < len(curr):
            curr[last] = value
        elif last == len(curr):
            curr.append(value)
        else:
            raise IndexError(f"list index out of range: {last}")
    else:
        raise LookupError(f"cannot assign to {type(curr).__name__}")


def deep_diff(
    a: Any,
    b: Any,
    prefix: tuple[str | int, ...] = (),
    *,
    ignore_keys: set[str] | None = None,
    ignore_paths: set[tuple[str | int, ...]] | None = None,
) -> list[DiffEntry]:
    """Compute recursive diff entries between any two JSON-compatible data
    structures.
    """
    if ignore_paths and prefix in ignore_paths:
        return []
    if (isinstance(a, bool) or isinstance(b, bool)) and type(a) is not type(b):
        return [DiffEntry(prefix, DiffOp.MODIFIED, a, b)]
    if a == b:
        return []

    # ? Mapping vs Mapping
    if isinstance(a, Mapping) and isinstance(b, Mapping):
        entries: list[DiffEntry] = []
        all_keys = sorted(set(a.keys()) | set(b.keys()), key=lambda k: str(k))
        for k in all_keys:
            if ignore_keys and isinstance(k, str) and k in ignore_keys:
                continue
            key_path = prefix + (k,)
            if ignore_paths and key_path in ignore_paths:
                continue
            if k not in a:
                entries.append(DiffEntry(key_path, DiffOp.ADDED, None, b[k]))
            elif k not in b:
                entries.append(DiffEntry(key_path, DiffOp.REMOVED, a[k], None))
            else:
                entries.extend(
                    deep_diff(
                        a[k],
                        b[k],
                        prefix=key_path,
                        ignore_keys=ignore_keys,
                        ignore_paths=ignore_paths,
                    )
                )
        return entries

    # ? Sequence vs Sequence (excluding str/bytes)
    if (
        isinstance(a, Sequence)
        and not isinstance(a, (str, bytes, bytearray))
        and isinstance(b, Sequence)
        and not isinstance(b, (str, bytes, bytearray))
    ):
        entries = []
        max_len = max(len(a), len(b))
        for idx in range(max_len):
            idx_path = prefix + (idx,)
            if ignore_paths and idx_path in ignore_paths:
                continue
            if idx >= len(a):
                entries.append(DiffEntry(idx_path, DiffOp.ADDED, None, b[idx]))
            elif idx >= len(b):
                entries.append(DiffEntry(idx_path, DiffOp.REMOVED, a[idx], None))
            else:
                entries.extend(
                    deep_diff(
                        a[idx],
                        b[idx],
                        prefix=idx_path,
                        ignore_keys=ignore_keys,
                        ignore_paths=ignore_paths,
                    )
                )
        return entries

    # ? Primitive mismatch or different types
    return [DiffEntry(prefix, DiffOp.MODIFIED, a, b)]


def diff_dicts(
    a: Mapping[str, Any],
    b: Mapping[str, Any],
) -> list[DiffEntry]:
    """Compute deep diff specifically between two mappings."""
    return deep_diff(a, b)


def diff_lists(
    a: Sequence[Any],
    b: Sequence[Any],
) -> list[DiffEntry]:
    """Compute deep diff specifically between two sequences."""
    return deep_diff(a, b)


def has_changes(
    diffs: Sequence[DiffEntry],
) -> bool:
    """Return True if sequence contains any non-UNCHANGED diff entries."""
    return any(d.op != DiffOp.UNCHANGED for d in diffs)


def filter_diffs(
    diffs: Sequence[DiffEntry],
    operations: set[DiffOp],
) -> list[DiffEntry]:
    """Filter diff entries by matching operation types."""
    return [d for d in diffs if d.op in operations]


def invert_diff(
    diffs: Sequence[DiffEntry],
) -> list[DiffEntry]:
    """Invert diff entries to rollback from destination back to origin."""
    inverted: list[DiffEntry] = []
    for d in diffs:
        if d.op == DiffOp.ADDED:
            inverted.append(DiffEntry(d.path, DiffOp.REMOVED, d.new_value, None))
        elif d.op == DiffOp.REMOVED:
            inverted.append(DiffEntry(d.path, DiffOp.ADDED, None, d.old_value))
        elif d.op == DiffOp.MODIFIED:
            inverted.append(
                DiffEntry(d.path, DiffOp.MODIFIED, d.new_value, d.old_value)
            )
        else:
            inverted.append(d)
    return inverted


def patch_dict(
    target: dict[str, Any],
    diffs: Sequence[DiffEntry],
) -> dict[str, Any]:
    """Apply diff entries onto a copy of target dictionary."""
    res = copy.deepcopy(target)
    adds_and_mods = [d for d in diffs if d.op in (DiffOp.ADDED, DiffOp.MODIFIED)]
    removals = [d for d in diffs if d.op == DiffOp.REMOVED]

    for d in adds_and_mods:
        set_path(res, d.path, copy.deepcopy(d.new_value))

    #? Delete deeper/higher-index removals first so list indices do not shift earlier
    #? entries
    for d in sorted(
        removals,
        key=lambda entry: (
            len(entry.path),
            entry.path[-1] if entry.path and isinstance(entry.path[-1], int) else -1,
        ),
        reverse=True,
    ):
        if not d.path:
            continue
        parent: Any = res
        found = True
        for step in d.path[:-1]:
            if isinstance(parent, dict) and step in parent:
                parent = parent[step]
            elif (
                isinstance(parent, list)
                and isinstance(step, int)
                and 0 <= step < len(parent)
            ):
                parent = parent[step]
            else:
                found = False
                break
        if not found:
            continue
        last = d.path[-1]
        if isinstance(parent, dict) and last in parent:
            del parent[last]
        elif (
            isinstance(parent, list)
            and isinstance(last, int)
            and 0 <= last < len(parent)
        ):
            del parent[last]
    return res


def format_diff_summary(
    diffs: Sequence[DiffEntry],
) -> str:
    """Format diff entries into a concise human-readable summary string."""
    lines: list[str] = []
    for d in diffs:
        path = d.path_str or "<root>"
        if d.op == DiffOp.ADDED:
            lines.append(f"+ {path}: {d.new_value!r}")
        elif d.op == DiffOp.REMOVED:
            lines.append(f"- {path}: {d.old_value!r}")
        elif d.op == DiffOp.MODIFIED:
            lines.append(f"~ {path}: {d.old_value!r} -> {d.new_value!r}")
    return "\n".join(lines)


def _escape_pointer(
    token: str | int,
) -> str:
    return str(token).replace("~", "~0").replace("/", "~1")


def _parse_pointer(
    pointer: str,
) -> tuple[str | int, ...]:
    if not pointer or pointer == "/":
        return ()
    if not pointer.startswith("/"):
        raise ValueError(f"invalid JSON Pointer: {pointer!r}")
    parts = [p.replace("~1", "/").replace("~0", "~") for p in pointer[1:].split("/")]
    return tuple(int(p) if p.isdigit() else p for p in parts)


def to_json_patch(
    diffs: Sequence[DiffEntry],
) -> list[dict[str, Any]]:
    """Export DiffEntry sequence as RFC 6902 JSON Patch operations."""
    ops: list[dict[str, Any]] = []
    ordered_adds_mods = [d for d in diffs if d.op in (DiffOp.ADDED, DiffOp.MODIFIED)]
    ordered_removals = sorted(
        (d for d in diffs if d.op == DiffOp.REMOVED),
        key=lambda e: (
            len(e.path),
            e.path[-1] if e.path and isinstance(e.path[-1], int) else -1,
        ),
        reverse=True,
    )
    for d in ordered_adds_mods:
        ptr = "/" + "/".join(_escape_pointer(p) for p in d.path)
        op_name = "add" if d.op == DiffOp.ADDED else "replace"
        ops.append({"op": op_name, "path": ptr, "value": copy.deepcopy(d.new_value)})
    for d in ordered_removals:
        ptr = "/" + "/".join(_escape_pointer(p) for p in d.path)
        ops.append({"op": "remove", "path": ptr})
    return ops


def apply_json_patch(
    target: dict[str, Any],
    patch: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Apply RFC 6902 JSON Patch operations onto a copy of target."""
    entries: list[DiffEntry] = []
    for item in patch:
        op = item["op"]
        path = _parse_pointer(str(item["path"]))
        if op == "add":
            entries.append(DiffEntry(path, DiffOp.ADDED, None, item.get("value")))
        elif op == "replace":
            entries.append(DiffEntry(path, DiffOp.MODIFIED, None, item.get("value")))
        elif op == "remove":
            entries.append(DiffEntry(path, DiffOp.REMOVED, None, None))
        else:
            raise ValueError(f"unsupported JSON Patch op: {op!r}")
    return patch_dict(target, entries)


__all__ = [
    "DiffEntry",
    "DiffOp",
    "apply_json_patch",
    "deep_diff",
    "diff_dicts",
    "diff_lists",
    "filter_diffs",
    "format_diff_summary",
    "has_changes",
    "invert_diff",
    "patch_dict",
    "resolve_path",
    "set_path",
    "to_json_patch",
]
