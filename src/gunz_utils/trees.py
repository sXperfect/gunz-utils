"""Generic n-ary tree structures, lowest common ancestors, and hierarchy algorithms."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

T = TypeVar("T")


@dataclass(eq=False)
class TreeNode(Generic[T]):
    """Generic n-ary tree node with parent/children pointers."""

    value: T
    parent: TreeNode[T] | None = None
    children: list[TreeNode[T]] = field(default_factory=list)

    def __hash__(self) -> int:
        return id(self)

    def __eq__(self,
        other: object,
    ) -> bool:
        return self is other

    @property
    def is_leaf(self) -> bool:
        """Return True if node has no children."""
        return len(self.children) == 0

    @property
    def is_root(self) -> bool:
        """Return True if node has no parent."""
        return self.parent is None

    @property
    def depth(self) -> int:
        """Return the distance from the tree root to this node."""
        d = 0
        curr = self.parent
        while curr is not None:
            d += 1
            curr = curr.parent
        return d

    def add_child(self,
        child: TreeNode[T] | T,
    ) -> TreeNode[T]:
        """Add child to this node and set child's parent pointer."""
        if not isinstance(child, TreeNode):
            node = TreeNode(value=child, parent=self)
        else:
            node = child
            node.parent = self
        self.children.append(node)
        return node

    def remove_child(self,
        child: TreeNode[T],
    ) -> bool:
        """Remove child from this node. Returns True if removed."""
        if child in self.children:
            self.children.remove(child)
            child.parent = None
            return True
        return False

    def path_to_root(self) -> list[TreeNode[T]]:
        """Return list of nodes from this node up to the root."""
        path: list[TreeNode[T]] = []
        curr: TreeNode[T] | None = self
        while curr is not None:
            path.append(curr)
            curr = curr.parent
        return path

    def find(self,
        predicate: Any,
    ) -> TreeNode[T] | None:
        """Find first node in subtree matching predicate(node)."""
        for node in tree_preorder(self):
            if predicate(node):
                return node
        return None

    def find_all(self,
        predicate: Any,
    ) -> list[TreeNode[T]]:
        """Find all nodes in subtree matching predicate(node)."""
        return [node for node in tree_preorder(self) if predicate(node)]

    def clone(self) -> TreeNode[T]:
        """Deep-clone this subtree with fresh parent/children pointers."""
        copy_node = TreeNode(value=self.value)
        for child in self.children:
            copy_node.add_child(child.clone())
        return copy_node


def tree_preorder(
    root: TreeNode[T],
) -> Iterator[TreeNode[T]]:
    """Yield tree nodes in preorder (parent before children)."""
    yield root
    for child in root.children:
        yield from tree_preorder(child)


def tree_postorder(
    root: TreeNode[T],
) -> Iterator[TreeNode[T]]:
    """Yield tree nodes in postorder (children before parent)."""
    for child in root.children:
        yield from tree_postorder(child)
    yield root


def tree_level_order(
    root: TreeNode[T],
) -> Iterator[TreeNode[T]]:
    """Yield tree nodes in breadth-first level order."""
    queue = deque([root])
    while queue:
        curr = queue.popleft()
        yield curr
        queue.extend(curr.children)


def tree_height(
    node: TreeNode[T],
) -> int:
    """Return maximum height of subtree (0 for a leaf)."""
    if node.is_leaf:
        return 0
    return 1 + max(tree_height(child) for child in node.children)


def tree_size(
    node: TreeNode[T],
) -> int:
    """Return the total number of nodes in the subtree rooted at node."""
    return 1 + sum(tree_size(child) for child in node.children)


def lowest_common_ancestor(
    root: TreeNode[T],
    a: TreeNode[T],
    b: TreeNode[T],
) -> TreeNode[T] | None:
    """Find the lowest common ancestor node between a and b."""
    ancestors_a: set[TreeNode[T]] = set()
    curr: TreeNode[T] | None = a
    while curr is not None:
        ancestors_a.add(curr)
        curr = curr.parent

    curr = b
    while curr is not None:
        if curr in ancestors_a:
            return curr
        curr = curr.parent
    return None


def tree_to_dict(
    root: TreeNode[T],
) -> dict[str, Any]:
    """Serialize tree structure into a nested dictionary."""
    return {
        "value": root.value,
        "children": [tree_to_dict(child) for child in root.children],
    }


def tree_from_dict(
    d: dict[str, Any],
) -> TreeNode[Any]:
    """Deserialize a nested dictionary into a TreeNode hierarchy."""
    node = TreeNode(value=d.get("value"))
    for child_dict in d.get("children", []):
        child_node = tree_from_dict(child_dict)
        node.add_child(child_node)
    return node


def format_ascii_tree(
    root: TreeNode[Any],
) -> str:
    """Render an n-ary tree as an indented ASCII hierarchy."""
    lines: list[str] = [str(root.value)]

    def _walk(
        node: TreeNode[Any],
        prefix: str,
    ) -> None:
        for idx, child in enumerate(node.children):
            is_last = idx == len(node.children) - 1
            connector = "`-- " if is_last else "|-- "
            lines.append(f"{prefix}{connector}{child.value}")
            ext = "    " if is_last else "|   "
            _walk(child, prefix + ext)

    _walk(root, "")
    return "\n".join(lines)


class _BSTNode(Generic[T]):
    __slots__ = ("key", "left", "right", "value")

    def __init__(self,
        key: Any,
        value: T,
    ) -> None:
        self.key = key
        self.value = value
        self.left: _BSTNode[T] | None = None
        self.right: _BSTNode[T] | None = None


class BinarySearchTree(Generic[T]):
    """Ordered binary search tree supporting floor, ceiling, range queries, and rank
    selection."""

    def __init__(self) -> None:
        self._root: _BSTNode[T] | None = None
        self._size: int = 0

    def __len__(self) -> int:
        return self._size

    def insert(self,
        key: Any,
        value: T = None,  # type: ignore[assignment]
    ) -> None:
        """Insert or update a key-value pair."""

        def _ins(
            node: _BSTNode[T] | None,
        ) -> _BSTNode[T]:
            if node is None:
                self._size += 1
                return _BSTNode(key, value)
            if key < node.key:
                node.left = _ins(node.left)
            elif key > node.key:
                node.right = _ins(node.right)
            else:
                node.value = value
            return node

        self._root = _ins(self._root)

    def search(self,
        key: Any,
    ) -> T | None:
        """Return value for key, or None if absent."""
        curr = self._root
        while curr is not None:
            if key < curr.key:
                curr = curr.left
            elif key > curr.key:
                curr = curr.right
            else:
                return curr.value
        return None

    def floor(self,
        key: Any,
    ) -> Any | None:
        """Return largest key <= key, or None."""
        curr = self._root
        best: Any = None
        while curr is not None:
            if key == curr.key:
                return curr.key
            if key < curr.key:
                curr = curr.left
            else:
                best = curr.key
                curr = curr.right
        return best

    def ceiling(self,
        key: Any,
    ) -> Any | None:
        """Return smallest key >= key, or None."""
        curr = self._root
        best: Any = None
        while curr is not None:
            if key == curr.key:
                return curr.key
            if key > curr.key:
                curr = curr.right
            else:
                best = curr.key
                curr = curr.left
        return best

    def range_query(self,
        lo: Any,
        hi: Any,
    ) -> list[tuple[Any, T]]:
        """Return sorted (key, value) pairs with lo <= key <= hi."""
        res: list[tuple[Any, T]] = []

        def _walk(
            node: _BSTNode[T] | None,
        ) -> None:
            if node is None:
                return
            if node.key > lo:
                _walk(node.left)
            if lo <= node.key <= hi:
                res.append((node.key, node.value))
            if node.key < hi:
                _walk(node.right)

        _walk(self._root)
        return res

    def kth_smallest(self,
        k: int,
    ) -> tuple[Any, T]:
        """Return the 0-indexed kth smallest (key, value) pair."""
        if k < 0 or k >= self._size:
            raise IndexError("k out of range")
        items: list[tuple[Any, T]] = []

        def _inorder(
            node: _BSTNode[T] | None,
        ) -> None:
            if node is None or len(items) > k:
                return
            _inorder(node.left)
            if len(items) <= k:
                items.append((node.key, node.value))
            _inorder(node.right)

        _inorder(self._root)
        return items[k]


__all__ = [
    "BinarySearchTree",
    "TreeNode",
    "format_ascii_tree",
    "lowest_common_ancestor",
    "tree_from_dict",
    "tree_height",
    "tree_level_order",
    "tree_postorder",
    "tree_preorder",
    "tree_size",
    "tree_to_dict",
]
