"""Adversarial oracle equivalence and concurrency race proofs (ALG-093..ALG-104)."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import asyncio
import itertools
import random
import threading

# =============================================================================
# THIRD-PARTY IMPORTS
# =============================================================================
import pytest

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.async_utils import AsyncBarrier, async_first_completed
from gunz_utils.cache import FIFOCache, LFUCache, TTLCache
from gunz_utils.dag import critical_path, topological_sort
from gunz_utils.diff import deep_diff, invert_diff, patch_dict
from gunz_utils.graph import dijkstra, minimum_spanning_tree
from gunz_utils.intervals import Interval, IntervalTree
from gunz_utils.rate_limit import SlidingWindowLog
from gunz_utils.text import levenshtein_distance


def _bellman_ford_oracle(
    graph: dict[int, dict[int, float]],
    start: int,
) -> dict[int, float]:
    nodes = set(graph.keys())
    for nbrs in graph.values():
        nodes.update(nbrs.keys())
    dist = {n: float("inf") for n in nodes}
    dist[start] = 0.0
    for _ in range(len(nodes) - 1):
        updated = False
        for u, nbrs in graph.items():
            if dist[u] == float("inf"):
                continue
            for v, w in nbrs.items():
                if dist[u] + w < dist[v]:
                    dist[v] = dist[u] + w
                    updated = True
        if not updated:
            break
    return {k: v for k, v in dist.items() if v < float("inf")}


def test_dijkstra_matches_bellman_ford_oracle():
    rng = random.Random(20261118)
    for _ in range(20):
        n = 10
        graph: dict[int, dict[int, float]] = {i: {} for i in range(n)}
        for u in range(n):
            for v in range(n):
                if u != v and rng.random() < 0.35:
                    graph[u][v] = round(rng.uniform(0.0, 20.0), 3)
        dists, paths = dijkstra(graph, 0)
        oracle = _bellman_ford_oracle(graph, 0)
        assert dists.keys() == oracle.keys()
        for node, expected_d in oracle.items():
            assert dists[node] == pytest.approx(expected_d)
            path = paths[node]
            assert path[0] == 0 and path[-1] == node
            path_cost = sum(
                graph[a][b] for a, b in itertools.pairwise(path)
            )
            assert path_cost == pytest.approx(expected_d)


def test_mst_matches_prim_oracle():
    rng = random.Random(101)
    for _ in range(15):
        n = 8
        edges: list[tuple[int, int, float]] = []
        adj: dict[int, list[tuple[int, float]]] = {i: [] for i in range(n)}
        #? Ensure connected spine first
        for i in range(n - 1):
            w = round(rng.uniform(1.0, 10.0), 2)
            edges.append((i, i + 1, w))
            adj[i].append((i + 1, w))
            adj[i + 1].append((i, w))
        for u in range(n):
            for v in range(u + 2, n):
                if rng.random() < 0.4:
                    w = round(rng.uniform(0.5, 15.0), 2)
                    edges.append((u, v, w))
                    adj[u].append((v, w))
                    adj[v].append((u, w))

        mst = minimum_spanning_tree(edges)
        assert len(mst) == n - 1
        kruskal_weight = sum(w for _, _, w in mst)

        #? Prim's oracle
        visited = {0}
        prim_weight = 0.0
        while len(visited) < n:
            best_w = float("inf")
            best_v = -1
            for u in visited:
                for v, w in adj[u]:
                    if v not in visited and w < best_w:
                        best_w = w
                        best_v = v
            visited.add(best_v)
            prim_weight += best_w
        assert kruskal_weight == pytest.approx(prim_weight)


def test_dag_topological_and_critical_path_oracle():
    rng = random.Random(42)
    for _ in range(20):
        n = 9
        graph: dict[int, list[int]] = {i: [] for i in range(n)}
        weights: dict[int, float] = {
            i: round(rng.uniform(0.5, 10.0), 2) for i in range(n)
        }
        for u in range(n):
            for v in range(u + 1, n):
                if rng.random() < 0.4:
                    graph[u].append(v)

        order = topological_sort(graph)
        pos = {node: idx for idx, node in enumerate(order)}
        for u, nbrs in graph.items():
            for v in nbrs:
                assert pos[u] < pos[v]

        cp_path, cp_weight = critical_path(graph, weights)

        #? Brute-force longest path oracle over all paths in DAG
        best_oracle = 0.0

        def dfs(
            curr: int,
            acc: float,
            g: dict[int, list[int]] = graph,
            w: dict[int, float] = weights,
        ) -> None:
            nonlocal best_oracle
            if acc > best_oracle:
                best_oracle = acc
            for nxt in g[curr]:
                dfs(nxt, acc + w[nxt], g, w)

        for start in range(n):
            dfs(start, weights[start])

        assert cp_weight == pytest.approx(best_oracle)
        assert sum(weights[x] for x in cp_path) == pytest.approx(cp_weight)


def test_interval_tree_matches_linear_scan_oracle():
    rng = random.Random(777)
    for base in (0.0, 1_700_000_000.0):
        items: list[Interval[int]] = []
        tree: IntervalTree[int] = IntervalTree()
        for i in range(60):
            s = base + rng.uniform(0.0, 100.0)
            e = s + rng.uniform(0.0, 25.0)
            iv = Interval(s, e, data=i)
            items.append(iv)
            tree.insert(iv)

        for _ in range(30):
            q_s = base + rng.uniform(-5.0, 120.0)
            q_e = q_s + rng.uniform(0.1, 30.0)
            got_ov = sorted(
                x.data for x in tree.find_overlapping((q_s, q_e)) if x.data is not None
            )
            exp_ov = sorted(
                x.data
                for x in items
                if x.data is not None and x.overlaps(Interval(q_s, q_e))
            )
            assert got_ov == exp_ov

            pt = items[rng.randrange(len(items))].start
            got_pt = sorted(
                x.data for x in tree.find_containing(pt) if x.data is not None
            )
            exp_pt = sorted(
                x.data for x in items if x.data is not None and x.contains_point(pt)
            )
            assert got_pt == exp_pt


def test_diff_patch_invert_roundtrip_property():
    rng = random.Random(999)
    for _ in range(30):
        a = {
            "k1": rng.randint(0, 5),
            "flag": rng.choice([True, False, 0, 1]),
            "nested": {"x": rng.randint(1, 3), "drop": "old"},
            "arr": [rng.randint(1, 9) for _ in range(rng.randint(1, 5))],
        }
        b = {
            "k1": rng.randint(0, 5),
            "flag": rng.choice([True, False, 0, 1]),
            "nested": {"x": rng.randint(1, 3), "add": "new"},
            "arr": [rng.randint(1, 9) for _ in range(rng.randint(1, 5))],
        }
        diffs = deep_diff(a, b)
        patched = patch_dict(a, diffs)
        assert patched == b
        reverted = patch_dict(patched, invert_diff(diffs))
        assert reverted == a


def test_levenshtein_metric_axioms():
    words = ["", "a", "ab", "abc", "axc", "kitten", "sitting"]
    for a in words:
        assert levenshtein_distance(a, a) == 0
        for b in words:
            d_ab = levenshtein_distance(a, b)
            assert d_ab == levenshtein_distance(b, a)
            for c in words:
                assert levenshtein_distance(a, c) <= d_ab + levenshtein_distance(b, c)


def test_concurrent_caches_and_rate_limiters_invariants():
    for cache in (
        FIFOCache(capacity=8),
        LFUCache(capacity=8),
        TTLCache(capacity=8, ttl_seconds=5.0),
    ):
        errors: list[BaseException] = []

        def worker(
            tid: int,
            c=cache,
            errs: list[BaseException] = errors,
        ) -> None:
            try:
                for step in range(150):
                    k = f"k{(tid + step) % 16}"
                    c.put(k, step)
                    c.get(k)
                    assert len(c) <= c.capacity
            except BaseException as exc:
                errs.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert not errors

    #? SlidingWindowLog conservation under contention (frozen clock)
    sw = SlidingWindowLog(max_requests=25, window_seconds=10.0, clock=lambda: 100.0)
    granted = 0
    lock = threading.Lock()

    def rate_worker() -> None:
        nonlocal granted
        local_ok = 0
        for _ in range(20):
            if sw.allow("shared"):
                local_ok += 1
        with lock:
            granted += local_ok

    threads = [threading.Thread(target=rate_worker) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert granted == 25
    assert sw.remaining("shared") == 0


@pytest.mark.asyncio
async def test_async_barrier_multi_generation_and_cancellation():
    barrier = AsyncBarrier(parties=3)
    for _gen in range(5):
        res = await asyncio.gather(barrier.wait(), barrier.wait(), barrier.wait())
        assert sorted(res) == [0, 1, 2]

    #? Cancellation during wait followed by normal completion
    t_cancel = asyncio.create_task(barrier.wait())
    await asyncio.sleep(0.005)
    t_cancel.cancel()
    with pytest.raises(asyncio.CancelledError):
        await t_cancel

    res_after = await asyncio.gather(barrier.wait(), barrier.wait(), barrier.wait())
    assert sorted(res_after) == [0, 1, 2]

    #? async_first_completed cleans up sibling tasks cleanly
    cleaned = 0

    async def worker(
        delay: float,
        val: int,
    ) -> int:
        nonlocal cleaned
        try:
            await asyncio.sleep(delay)
            return val
        except asyncio.CancelledError:
            cleaned += 1
            raise

    winner = await async_first_completed(
        worker(5.0, 1), worker(0.01, 2), worker(5.0, 3)
    )
    assert winner == 2
    assert cleaned == 2
