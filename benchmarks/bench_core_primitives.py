"""Micro-benchmarks for Wave 5-8 hot paths (pure stdlib)."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import argparse
import json
import os
import time
from collections.abc import Callable
from pathlib import Path

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.bitset import BitSet
from gunz_utils.cache import WeightedLRUCache
from gunz_utils.dag import transitive_reduction
from gunz_utils.events import EventBus
from gunz_utils.hashing import fnv1a_64, murmurhash3_32
from gunz_utils.intervals import Interval, IntervalTree
from gunz_utils.probabilistic import HyperLogLog, MinHash
from gunz_utils.text import levenshtein_distance
from gunz_utils.trie import Trie


def _bench(
    name: str,
    fn: Callable[[], object],
    *,
    iters: int = 50,
) -> float:
    start = time.perf_counter()
    for _ in range(iters):
        fn()
    elapsed = (time.perf_counter() - start) * 1000.0 / iters
    print(f"{name:<36} {elapsed:8.3f} ms/op ({iters} iters)")
    return elapsed


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Wave 5-8 pure-stdlib benchmarks.")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    payload = os.urandom(4096)
    bs = BitSet(4096)
    for i in range(0, 4096, 3):
        bs.set(i, True)
    dag = {f"n{i}": [f"n{j}" for j in range(i + 1, min(i + 6, 40))] for i in range(40)}
    hll = HyperLogLog(p=12)
    for i in range(2000):
        hll.add(f"item-{i}")
    m1 = MinHash(num_perm=64, seed=1)
    m2 = MinHash(num_perm=64, seed=1)
    for i in range(200):
        m1.update(i)
        m2.update(i + 100)

    itree = IntervalTree()
    for i in range(200):
        itree.insert(Interval(i * 10, i * 10 + 15, i))
    trie: Trie[int] = Trie()
    for i in range(200):
        trie.insert(f"service.endpoint.{i}", i)
    wcache: WeightedLRUCache[bytes] = WeightedLRUCache(max_weight=1024)
    bus = EventBus()
    bus.subscribe("metrics.*", lambda _p: None)

    results = {
        "murmurhash3_32": _bench(
            "murmurhash3_32 (4 KiB)", lambda: murmurhash3_32(payload), iters=200
        ),
        "fnv1a_64": _bench("fnv1a_64 (4 KiB)", lambda: fnv1a_64(payload), iters=200),
        "levenshtein_banded": _bench(
            "levenshtein_distance (banded)",
            lambda: levenshtein_distance("abcdef" * 8, "abcxyz" * 8, max_distance=16),
            iters=100,
        ),
        "bitset_bytes": _bench(
            "BitSet.to_bytes/from_bytes",
            lambda: BitSet.from_bytes(bs.to_bytes(), size=len(bs)),
            iters=200,
        ),
        "hll_cardinality": _bench(
            "HyperLogLog.cardinality()", hll.cardinality, iters=200
        ),
        "minhash_merge": _bench("MinHash.merge()", lambda: m1.merge(m2), iters=500),
        "dag_transitive_reduction": _bench(
            "transitive_reduction(40 nodes)",
            lambda: transitive_reduction(dag),
            iters=100,
        ),
        "interval_tree_query": _bench(
            "IntervalTree.find_overlapping",
            lambda: itree.find_overlapping(Interval(500, 750)),
            iters=200,
        ),
        "trie_prefix_search": _bench(
            "Trie.find_with_prefix",
            lambda: trie.find_with_prefix("service.endpoint.1"),
            iters=200,
        ),
        "weighted_lru_put_get": _bench(
            "WeightedLRUCache put/get",
            lambda: (wcache.put("k", b"x" * 64), wcache.get("k")),
            iters=500,
        ),
        "event_bus_publish": _bench(
            "EventBus.publish(wildcard)",
            lambda: bus.publish("metrics.cpu", 0.5),
            iters=500,
        ),
    }
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
