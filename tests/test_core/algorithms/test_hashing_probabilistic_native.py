"""Tests for hashing, probabilistic sketches, bitsets, DAG reduction, and graphs."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import math
import unittest

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.bitset import BitSet
from gunz_utils.dag import has_path, transitive_reduction
from gunz_utils.graph import graph_diameter
from gunz_utils.hashing import murmurhash3_32
from gunz_utils.probabilistic import HyperLogLog, MinHash


class TestHashingProbabilisticNative(unittest.TestCase):
    def test_murmurhash3_struct_matches_known_vectors(self) -> None:
        self.assertEqual(murmurhash3_32(b"", 0), 0x00000000)
        self.assertEqual(murmurhash3_32(b"hello", 0), 0x248BFA47)
        self.assertEqual(
            murmurhash3_32(b"abcdefg", 123), murmurhash3_32(bytearray(b"abcdefg"), 123)
        )

    def test_hll_lut_and_minhash_merge(self) -> None:
        hll = HyperLogLog(p=10)
        for i in range(500):
            hll.add(f"k{i}")
        est = hll.cardinality()
        self.assertGreater(est, 400)
        self.assertLess(est, 600)

        m1 = MinHash(num_perm=64, seed=7)
        m2 = MinHash(num_perm=64, seed=7)
        m_union = MinHash(num_perm=64, seed=7)
        for x in range(100):
            m1.update(x)
            m_union.update(x)
        for x in range(50, 150):
            m2.update(x)
            m_union.update(x)
        merged = m1.merge(m2)
        self.assertEqual(merged.digest, m_union.digest)

    def test_bitset_limb_to_bytes_from_bytes(self) -> None:
        bs = BitSet(133)
        for idx in (0, 7, 8, 63, 64, 65, 132):
            bs.set(idx, True)
        raw = bs.to_bytes()
        restored = BitSet.from_bytes(raw, size=133)
        self.assertEqual(list(restored.iter_set_bits()), [0, 7, 8, 63, 64, 65, 132])
        self.assertEqual(len(restored), 133)

    def test_transitive_reduction_and_graph_diameter(self) -> None:
        dag = {
            "a": ["b", "c", "d"],
            "b": ["c", "d"],
            "c": ["d"],
            "d": [],
        }
        tr = transitive_reduction(dag)
        self.assertEqual(tr, {"a": {"b"}, "b": {"c"}, "c": {"d"}, "d": set()})
        self.assertTrue(has_path(tr, "a", "d"))

        disconnected = {"a": {"b": 1.0}, "b": {"a": 1.0}, "c": {}}
        self.assertTrue(math.isinf(graph_diameter(disconnected, connected_only=True)))
        self.assertEqual(graph_diameter(disconnected, connected_only=False), 1.0)


if __name__ == "__main__":
    unittest.main()
