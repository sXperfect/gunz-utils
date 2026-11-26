"""Tests for Wave 8 Sub-Wave 2: Algorithmic Upgrades & Asymptotic Fixes (#11-#20)."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

# =============================================================================
# THIRD-PARTY IMPORTS
# =============================================================================
import pytest

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.dag import to_dot, to_mermaid, topological_sort
from gunz_utils.graph import astar_search, bellman_ford, floyd_warshall
from gunz_utils.intervals import (
    Interval,
    IntervalTree,
    interval_gaps,
    merge_overlapping,
    subtract_interval,
)
from gunz_utils.probabilistic import CountMinSketch, HyperLogLog


def test_interval_tree_avl_balancing_delete_and_algebra():
    tree: IntervalTree[int] = IntervalTree()
    #? 500 sorted inserts would previously hit height=500; AVL keeps height <= 15
    for i in range(500):
        tree.insert(Interval(float(i), float(i + 2), data=i))
    assert len(tree) == 500
    assert tree._root is not None
    assert tree._root.height <= 12

    assert tree.delete(Interval(10.0, 12.0, data=10))
    assert len(tree) == 499
    assert not tree.delete(Interval(10.0, 12.0, data=10))

    ivs = [Interval(0.0, 5.0), Interval(3.0, 8.0), Interval(12.0, 15.0)]
    merged = merge_overlapping(ivs)
    assert [(x.start, x.end) for x in merged] == [(0.0, 8.0), (12.0, 15.0)]

    gaps = interval_gaps(ivs, (0.0, 20.0))
    assert [(x.start, x.end) for x in gaps] == [(8.0, 12.0), (15.0, 20.0)]

    rem = subtract_interval(Interval(0.0, 10.0, data="x"), Interval(3.0, 7.0))
    assert [(x.start, x.end, x.data) for x in rem] == [
        (0.0, 3.0, "x"),
        (7.0, 10.0, "x"),
    ]


def test_graph_astar_bellman_ford_floyd_warshall():
    g = {
        "A": {"B": 2.0, "C": 5.0},
        "B": {"C": 1.0, "D": 4.0},
        "C": {"D": 1.0},
        "D": {},
    }
    path, cost = astar_search(g, "A", "D", heuristic=lambda _u, _v: 0.0)
    assert path == ["A", "B", "C", "D"]
    assert cost == 4.0

    neg_g = {"S": {"A": 4.0, "B": 5.0}, "A": {"B": -2.0}, "B": {"C": 3.0}, "C": {}}
    dists, _ = bellman_ford(neg_g, "S")
    assert dists == {"S": 0.0, "A": 4.0, "B": 2.0, "C": 5.0}

    neg_cyc = {"A": {"B": 1.0}, "B": {"A": -2.0}}
    with pytest.raises(ValueError, match="negative-weight cycle"):
        bellman_ford(neg_cyc, "A")

    fw = floyd_warshall(g)
    assert fw["A"]["D"] == 4.0
    assert fw["D"]["A"] == float("inf")


def test_dag_lexicographical_topo_and_exports():
    g = {"c": ["d"], "a": ["d"], "b": ["d"], "d": []}
    assert topological_sort(g, key=str) == ["a", "b", "c", "d"]
    assert "a --> d" in to_mermaid(g)
    assert '"a" -> "d";' in to_dot(g)


def test_probabilistic_cms_conservative_and_hll_serialization():
    cms = CountMinSketch.from_error_bounds(0.01, 0.01, conservative=True)
    cms.add("apple", 5)
    cms.add("banana", 2)
    assert cms.estimate("apple") >= 5

    hll1 = HyperLogLog(p=8)
    hll2 = HyperLogLog(p=8)
    for i in range(100):
        hll1.add(i)
    for i in range(50, 150):
        hll2.add(i)

    raw = hll1.to_bytes()
    restored = HyperLogLog.from_bytes(raw)
    assert restored.cardinality() == hll1.cardinality()
    j = hll1.jaccard_estimate(hll2)
    assert 0.15 <= j <= 0.65
