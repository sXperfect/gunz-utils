"""Tests for Wave 8 Sub-Wave 3: Data Structures Completeness (#21-#30)."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.bitset import BitSet
from gunz_utils.memory import ChunkedMemoryStream
from gunz_utils.probabilistic import MinHash, MinHashLSH
from gunz_utils.structures import DisjointSet, OrderedSet
from gunz_utils.trees import BinarySearchTree, TreeNode, format_ascii_tree
from gunz_utils.trie import Trie


def test_bitset_extended_methods():
    b1 = BitSet(10)
    b1.set(1)
    b1.set(4)
    b1.set(8)
    assert b1.iter_set_bits() == [1, 4, 8]
    assert b1.next_set_bit(2) == 4
    assert b1.next_set_bit(9) == -1

    b2 = BitSet(12)
    b2.set(1)
    b2.set(4)
    b2.set(8)
    b2.set(11)
    assert b1.issubset(b2)
    assert b2.issuperset(b1)
    assert not b1.isdisjoint(b2)

    shifted = b1 << 2
    assert shifted.iter_set_bits() == [3, 6, 10]
    rshifted = shifted >> 2
    assert rshifted.iter_set_bits() == [1, 4, 8]

    b1.clear()
    assert b1.popcount() == 0


def test_trie_extended_methods():
    tr = Trie.from_mapping(
        {"/api": 1, "/api/v1": 2, "/api/v1/users": 3}, case_insensitive=True
    )
    assert tr.longest_prefix_match("/API/v1/users/42") == ("/api/v1/users", 3)
    assert tr.fuzzy_search("/apx", max_distance=1) == ["/api"]
    assert len(tr.items()) == 3


def test_trees_and_bst():
    root = TreeNode("root")
    a = root.add_child("a")
    b = a.add_child("b")
    assert [n.value for n in b.path_to_root()] == ["b", "a", "root"]
    assert root.find(lambda n: n.value == "b") is b
    assert len(root.find_all(lambda n: n.is_leaf)) == 1
    cloned = root.clone()
    assert cloned is not root and cloned.children[0].children[0].value == "b"
    assert "`-- b" in format_ascii_tree(root)

    bst = BinarySearchTree()
    for k in (10, 5, 15, 3, 7, 12, 20):
        bst.insert(k, f"v{k}")
    assert bst.floor(8) == 7
    assert bst.ceiling(8) == 10
    assert [k for k, _ in bst.range_query(5, 15)] == [5, 7, 10, 12, 15]
    assert bst.kth_smallest(2) == (7, "v7")


def test_minhash_lsh_disjoint_set_ordered_set_and_stream():
    m1 = MinHash(num_perm=64, seed=1)
    m2 = MinHash(num_perm=64, seed=1)
    m3 = MinHash(num_perm=64, seed=1)
    m1.update_batch(["a", "b", "c", "d"])
    m2.update_batch(["a", "b", "c", "d"])
    m3.update_batch(["x", "y", "z", "w"])

    lsh = MinHashLSH(num_perm=64, bands=16)
    lsh.insert("doc1", m1)
    lsh.insert("doc3", m3)
    assert "doc1" in lsh.query(m2)
    assert "doc3" not in lsh.query(m2)

    ds = DisjointSet([1, 2, 3])
    assert ds.union(1, 2)
    assert not ds.union(1, 2)
    assert ds.connected(1, 2)
    assert not ds.connected(1, 3)

    oset = OrderedSet([3, 1, 2, 1])
    assert list(oset) == [3, 1, 2]
    oset.discard(1)
    assert list(oset) == [3, 2]

    with ChunkedMemoryStream(chunk_size=4) as stream:
        assert stream.readable() and stream.writable() and stream.seekable()
        stream.write(b"abcdefgh")
        assert stream.seek(-3, 2) == 5
        assert stream.read() == b"fgh"
        assert stream.truncate(4) == 4
        assert stream.getvalue() == b"abcd"
