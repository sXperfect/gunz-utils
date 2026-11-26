"""Range queries and interval trees for efficient 1D overlap detection."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Interval(Generic[T]):
    """1D interval [start, end) with optional associated payload."""

    start: float
    end: float
    data: T | None = None

    def __post_init__(self) -> None:
        if (
            isinstance(self.start, bool)
            or not isinstance(self.start, (int, float))
            or math.isnan(float(self.start))
            or isinstance(self.end, bool)
            or not isinstance(self.end, (int, float))
            or math.isnan(float(self.end))
        ):
            raise ValueError("interval endpoints must be non-NaN numbers")
        if self.start > self.end:
            raise ValueError(
                f"interval start ({self.start}) cannot exceed end ({self.end})"
            )

    @property
    def length(self) -> float:
        """Return the span length of the interval."""
        return self.end - self.start

    def overlaps(self,
        other: Interval[Any],
    ) -> bool:
        """Return True if this interval overlaps with other."""
        return self.start < other.end and other.start < self.end

    def contains_point(self,
        point: float,
    ) -> bool:
        """Return True if point falls within [start, end)."""
        return self.start <= point < self.end


class _IntervalNode(Generic[T]):
    __slots__ = ("height", "interval", "left", "max_end", "right")

    def __init__(self,
        interval: Interval[T],
    ) -> None:
        self.interval = interval
        self.max_end = interval.end
        self.height = 1
        self.left: _IntervalNode[T] | None = None
        self.right: _IntervalNode[T] | None = None


def _node_height(
    node: _IntervalNode[Any] | None,
) -> int:
    return 0 if node is None else node.height


def _refresh_node(
    node: _IntervalNode[T],
) -> None:
    node.height = 1 + max(_node_height(node.left), _node_height(node.right))
    node.max_end = max(
        node.interval.end,
        node.left.max_end if node.left else float("-inf"),
        node.right.max_end if node.right else float("-inf"),
    )


def _rotate_right(
    y: _IntervalNode[T],
) -> _IntervalNode[T]:
    x = y.left
    if x is None:
        return y
    y.left = x.right
    x.right = y
    _refresh_node(y)
    _refresh_node(x)
    return x


def _rotate_left(
    x: _IntervalNode[T],
) -> _IntervalNode[T]:
    y = x.right
    if y is None:
        return x
    x.right = y.left
    y.left = x
    _refresh_node(x)
    _refresh_node(y)
    return y


def _rebalance(
    node: _IntervalNode[T],
) -> _IntervalNode[T]:
    _refresh_node(node)
    bf = _node_height(node.left) - _node_height(node.right)
    if bf > 1:
        if node.left is not None and _node_height(node.left.left) < _node_height(
            node.left.right
        ):
            node.left = _rotate_left(node.left)
        return _rotate_right(node)
    if bf < -1:
        if node.right is not None and _node_height(node.right.right) < _node_height(
            node.right.left
        ):
            node.right = _rotate_right(node.right)
        return _rotate_left(node)
    return node


class IntervalTree(Generic[T]):
    """AVL-balanced augmented interval tree for O(log n + k) intersection queries."""

    def __init__(self) -> None:
        self._root: _IntervalNode[T] | None = None
        self._size: int = 0

    def __len__(self) -> int:
        return self._size

    def clear(self) -> None:
        self._root = None
        self._size = 0

    def insert(self,
        interval: Interval[T],
    ) -> None:
        """Insert an interval into the tree."""
        if not isinstance(interval, Interval):
            raise TypeError("expected Interval instance")
        self._root = self._insert_node(self._root, interval)
        self._size += 1

    def _insert_node(self,
        node: _IntervalNode[T] | None,
        interval: Interval[T],
    ) -> _IntervalNode[T]:
        if node is None:
            return _IntervalNode(interval)

        if (interval.start, interval.end) < (node.interval.start, node.interval.end):
            node.left = self._insert_node(node.left, interval)
        else:
            node.right = self._insert_node(node.right, interval)

        return _rebalance(node)

    def delete(self,
        interval: Interval[T],
    ) -> bool:
        """Delete one matching interval from the tree. Returns True if removed."""
        if not isinstance(interval, Interval):
            raise TypeError("expected Interval instance")
        removed = [False]

        def _min_node(
            n: _IntervalNode[T],
        ) -> _IntervalNode[T]:
            while n.left is not None:
                n = n.left
            return n

        def _del(
            node: _IntervalNode[T] | None,
        ) -> _IntervalNode[T] | None:
            if node is None:
                return None
            if node.interval == interval:
                removed[0] = True
                if node.left is None:
                    return node.right
                if node.right is None:
                    return node.left
                succ = _min_node(node.right)
                node.interval = succ.interval
                removed_inner = [False]

                def _del_succ(
                    n: _IntervalNode[T] | None,
                ) -> _IntervalNode[T] | None:
                    if n is None:
                        return None
                    if (
                        not removed_inner[0]
                        and n.interval == succ.interval
                        and n.left is None
                    ):
                        removed_inner[0] = True
                        return n.right
                    n.left = _del_succ(n.left)
                    return _rebalance(n)

                node.right = _del_succ(node.right)
                return _rebalance(node)
            if (interval.start, interval.end) < (
                node.interval.start,
                node.interval.end,
            ):
                node.left = _del(node.left)
            else:
                node.right = _del(node.right)
            return _rebalance(node)

        self._root = _del(self._root)
        if removed[0]:
            self._size -= 1
        return removed[0]

    def find_overlapping(self,
        query: Interval[Any] | tuple[float, float],
    ) -> list[Interval[T]]:
        """Find all intervals overlapping with query interval [start, end)."""
        if isinstance(query, tuple):
            q: Interval[Any] = Interval(query[0], query[1])
        else:
            q = query

        results: list[Interval[T]] = []

        def search(
            node: _IntervalNode[T] | None,
        ) -> None:
            if node is None:
                return
            if node.interval.overlaps(q):
                results.append(node.interval)

            if node.left and node.left.max_end > q.start:
                search(node.left)
            if node.right and node.interval.start < q.end:
                search(node.right)

        search(self._root)
        return sorted(results, key=lambda i: (i.start, i.end))

    def find_containing(self,
        point: float,
    ) -> list[Interval[T]]:
        """Find all intervals containing the given point."""
        if (
            isinstance(point, bool)
            or not isinstance(point, (int, float))
            or math.isnan(float(point))
        ):
            raise ValueError("point must be a non-NaN number")

        results: list[Interval[T]] = []

        def search(
            node: _IntervalNode[T] | None,
        ) -> None:
            if node is None:
                return
            if node.interval.contains_point(point):
                results.append(node.interval)
            if node.left and node.left.max_end > point:
                search(node.left)
            if node.right and node.interval.start <= point:
                search(node.right)

        search(self._root)
        return sorted(results, key=lambda i: (i.start, i.end))


def merge_overlapping(
    intervals: list[Interval[Any]] | tuple[Interval[Any], ...],
) -> list[Interval[None]]:
    """Merge overlapping or adjacent intervals into sorted disjoint intervals."""
    if not intervals:
        return []
    ordered = sorted(intervals, key=lambda iv: (iv.start, iv.end))
    merged: list[Interval[None]] = [Interval(ordered[0].start, ordered[0].end)]
    for iv in ordered[1:]:
        last = merged[-1]
        if iv.start <= last.end:
            merged[-1] = Interval(last.start, max(last.end, iv.end))
        else:
            merged.append(Interval(iv.start, iv.end))
    return merged


def interval_gaps(
    intervals: list[Interval[Any]] | tuple[Interval[Any], ...],
    bounds: tuple[float, float],
) -> list[Interval[None]]:
    """Return uncovered gaps within [bounds[0], bounds[1])."""
    lo, hi = bounds
    if lo > hi:
        raise ValueError("bounds start cannot exceed end")
    merged = merge_overlapping(intervals)
    gaps: list[Interval[None]] = []
    cursor = lo
    for iv in merged:
        if iv.end <= cursor:
            continue
        if iv.start >= hi:
            break
        if iv.start > cursor:
            gaps.append(Interval(cursor, min(iv.start, hi)))
        cursor = max(cursor, min(iv.end, hi))
    if cursor < hi:
        gaps.append(Interval(cursor, hi))
    return gaps


def subtract_interval(
    a: Interval[T],
    b: Interval[Any],
) -> list[Interval[T]]:
    """Subtract interval b from interval a, returning 0, 1, or 2 remaining intervals."""
    if not a.overlaps(b):
        return [a]
    parts: list[Interval[T]] = []
    if a.start < b.start:
        parts.append(Interval(a.start, b.start, data=a.data))
    if b.end < a.end:
        parts.append(Interval(b.end, a.end, data=a.data))
    return parts


__all__ = [
    "Interval",
    "IntervalTree",
    "interval_gaps",
    "merge_overlapping",
    "subtract_interval",
]
