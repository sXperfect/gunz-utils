"""Prefix tree (Trie) for fast prefix searching, autocompletion, and key-value
indexing.
"""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(slots=True)
class TrieNode(Generic[T]):
    """Individual node within a prefix tree."""

    children: dict[str, TrieNode[T]] = field(default_factory=dict)
    is_terminal: bool = False
    value: T | None = None


class Trie(Generic[T]):
    """Memory-efficient prefix tree for string indexing and autocomplete."""

    def __init__(self,
        *,
        case_insensitive: bool = False,
    ) -> None:
        self.root: TrieNode[T] = TrieNode()
        self._size: int = 0
        self.case_insensitive = case_insensitive

    def _norm(self,
        key: str,
    ) -> str:
        return key.lower() if self.case_insensitive else key

    def __len__(self) -> int:
        """Return the number of stored keys in the trie."""
        return self._size

    def __contains__(self,
        key: str,
    ) -> bool:
        """Return True if key exists in trie."""
        node = self._find_node(key)
        return node is not None and node.is_terminal

    def clear(self) -> None:
        """Reset the trie to empty."""
        self.root = TrieNode()
        self._size = 0

    def insert(self,
        key: str,
        value: T | None = None,
    ) -> None:
        """Insert a string key and optional associated value."""
        if not isinstance(key, str):
            raise TypeError(f"key must be a string, got {type(key).__name__}")
        key = self._norm(key)
        curr = self.root
        for char in key:
            if char not in curr.children:
                curr.children[char] = TrieNode()
            curr = curr.children[char]
        if not curr.is_terminal:
            self._size += 1
            curr.is_terminal = True
        curr.value = value

    def _find_node(self,
        prefix: str,
    ) -> TrieNode[T] | None:
        curr = self.root
        for char in self._norm(prefix):
            if char not in curr.children:
                return None
            curr = curr.children[char]
        return curr

    def search(self,
        key: str,
    ) -> T | None:
        """Look up the value associated with key. Returns None if missing."""
        node = self._find_node(key)
        if node is not None and node.is_terminal:
            return node.value
        return None

    def starts_with(self,
        prefix: str,
    ) -> bool:
        """Check if any key in the trie starts with prefix."""
        return self._find_node(prefix) is not None

    def autocomplete(self,
        prefix: str,
        limit: int | None = None,
    ) -> list[str]:
        """Find all keys starting with prefix, optionally limited."""
        if limit is not None and (
            isinstance(limit, bool) or not isinstance(limit, int) or limit < 0
        ):
            raise ValueError("limit must be a non-negative integer or None")
        start_node = self._find_node(prefix)
        if start_node is None:
            return []

        results: list[str] = []

        def dfs(
            node: TrieNode[T],
            path: list[str],
        ) -> None:
            if limit is not None and len(results) >= limit:
                return
            if node.is_terminal:
                results.append("".join(path))
            for char in sorted(node.children.keys()):
                path.append(char)
                dfs(node.children[char], path)
                path.pop()

        dfs(start_node, list(prefix))
        return results

    def find_with_prefix(self,
        prefix: str,
    ) -> dict[str, T | None]:
        """Return a mapping of all keys starting with prefix to their stored values."""
        start_node = self._find_node(prefix)
        if start_node is None:
            return {}

        results: dict[str, T | None] = {}

        def dfs(
            node: TrieNode[T],
            path: list[str],
        ) -> None:
            if node.is_terminal:
                results["".join(path)] = node.value
            for char in sorted(node.children.keys()):
                path.append(char)
                dfs(node.children[char], path)
                path.pop()

        dfs(start_node, list(prefix))
        return results

    def delete(self,
        key: str,
    ) -> bool:
        """Delete a key from the trie and prune dead nodes. Returns True if deleted."""
        stack: list[tuple[TrieNode[T], str]] = []
        curr = self.root
        for char in self._norm(key):
            if char not in curr.children:
                return False
            stack.append((curr, char))
            curr = curr.children[char]

        if not curr.is_terminal:
            return False

        curr.is_terminal = False
        curr.value = None
        self._size -= 1

        # ? Prune bottom-up
        if not curr.children:
            for parent, char in reversed(stack):
                child = parent.children[char]
                if not child.children and not child.is_terminal:
                    del parent.children[char]
                else:
                    break
        return True

    def longest_prefix_match(self,
        text: str,
    ) -> tuple[str, T | None] | None:
        """Return (matched_prefix, value) for the longest stored key that prefixes
        text.
        """
        curr = self.root
        last_match: tuple[str, T | None] | None = (
            ("", curr.value) if curr.is_terminal else None
        )
        normed = self._norm(text)
        for idx, char in enumerate(normed):
            if char not in curr.children:
                break
            curr = curr.children[char]
            if curr.is_terminal:
                last_match = (normed[: idx + 1], curr.value)
        return last_match

    def items(self) -> list[tuple[str, T | None]]:
        """Return all stored (key, value) pairs in lexicographical order."""
        return list(self.find_with_prefix("").items())

    def fuzzy_search(self,
        query: str,
        max_distance: int = 1,
    ) -> list[str]:
        """Return all keys within Levenshtein edit distance <= max_distance of query."""
        if max_distance < 0:
            raise ValueError("max_distance must be non-negative")
        target = self._norm(query)
        results: list[str] = []
        n = len(target)
        init_row = list(range(n + 1))

        def _dfs(
            node: TrieNode[T],
            prefix: list[str],
            prev_row: list[int],
        ) -> None:
            if node.is_terminal and prev_row[n] <= max_distance:
                results.append("".join(prefix))
            for ch in sorted(node.children.keys()):
                curr_row = [prev_row[0] + 1]
                for col in range(1, n + 1):
                    cost = 0 if target[col - 1] == ch else 1
                    curr_row.append(
                        min(
                            curr_row[col - 1] + 1,
                            prev_row[col] + 1,
                            prev_row[col - 1] + cost,
                        )
                    )
                if min(curr_row) <= max_distance:
                    prefix.append(ch)
                    _dfs(node.children[ch], prefix, curr_row)
                    prefix.pop()

        _dfs(self.root, [], init_row)
        return results

    @classmethod
    def from_mapping(cls,
        mapping: dict[str, T],
        *,
        case_insensitive: bool = False,
    ) -> Trie[T]:
        """Construct a Trie populated from a key-value mapping."""
        trie: Trie[T] = cls(case_insensitive=case_insensitive)
        for k, v in mapping.items():
            trie.insert(k, v)
        return trie


def longest_common_prefix(
    words: Sequence[str],
) -> str:
    """Find the longest common prefix among a sequence of strings."""
    if not words:
        return ""
    if len(words) == 1:
        return words[0]
    shortest = min(words, key=len)
    for i, char in enumerate(shortest):
        for other in words:
            if other[i] != char:
                return shortest[:i]
    return shortest


__all__ = [
    "Trie",
    "TrieNode",
    "longest_common_prefix",
]
