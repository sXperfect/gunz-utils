"""General graph algorithms: Dijkstra, Tarjan's SCC, Kruskal's MST, and graph
analysis.
"""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import heapq
import math
from collections import deque
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import TypeVar

T = TypeVar("T")


def breadth_first_search(
    graph: Mapping[T, Iterable[T]],
    start: T,
) -> list[T]:
    """Traverse graph in breadth-first order starting from start node."""
    visited: set[T] = {start}
    order: list[T] = []
    queue: deque[T] = deque([start])

    while queue:
        node = queue.popleft()
        order.append(node)
        for neighbor in graph.get(node, ()):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)
    return order


def depth_first_search(
    graph: Mapping[T, Iterable[T]],
    start: T,
) -> list[T]:
    """Traverse graph in depth-first order starting from start node."""
    visited: set[T] = set()
    order: list[T] = []

    def dfs(
        node: T,
    ) -> None:
        visited.add(node)
        order.append(node)
        for neighbor in graph.get(node, ()):
            if neighbor not in visited:
                dfs(neighbor)

    dfs(start)
    return order


def dijkstra(
    graph: Mapping[T, Mapping[T, float]],
    start: T,
    end: T | None = None,
) -> tuple[dict[T, float], dict[T, list[T]]]:
    """Compute shortest path distances and paths using Dijkstra's algorithm.

    Returns
    -------
    tuple[dict[T, float], dict[T, list[T]]]
        (distances, paths) from start to all reachable nodes (or up to end).
    """
    distances: dict[T, float] = {start: 0.0}
    predecessors: dict[T, T | None] = {start: None}
    pq: list[tuple[float, int, T]] = [(0.0, 0, start)]
    entry_count = 0

    while pq:
        curr_dist, _, u = heapq.heappop(pq)
        if curr_dist > distances.get(u, float("inf")):
            continue
        if end is not None and u == end:
            break

        for v, weight in graph.get(u, {}).items():
            if (
                isinstance(weight, bool)
                or not isinstance(weight, (int, float))
                or not math.isfinite(float(weight))
                or weight < 0
            ):
                raise ValueError(
                    "dijkstra edge weights must be finite non-negative numbers"
                )
            new_dist = curr_dist + float(weight)
            if new_dist < distances.get(v, float("inf")):
                distances[v] = new_dist
                predecessors[v] = u
                entry_count += 1
                heapq.heappush(pq, (new_dist, entry_count, v))

    paths: dict[T, list[T]] = {}
    for node in distances:
        path: list[T] = []
        curr: T | None = node
        while curr is not None:
            path.append(curr)
            curr = predecessors.get(curr)
        path.reverse()
        paths[node] = path

    return distances, paths


def strongly_connected_components(
    graph: Mapping[T, Iterable[T]],
) -> list[set[T]]:
    """Compute strongly connected components in a directed graph using Tarjan's
    algorithm.
    """
    index = 0
    indices: dict[T, int] = {}
    lowlinks: dict[T, int] = {}
    stack: list[T] = []
    on_stack: set[T] = set()
    sccs: list[set[T]] = []

    # ? Ensure all nodes exist in adjacency list
    adj: dict[T, list[T]] = {k: list(v) for k, v in graph.items()}
    for neighbors in list(adj.values()):
        for n in neighbors:
            if n not in adj:
                adj[n] = []

    def strongconnect(
        v: T,
    ) -> None:
        nonlocal index
        indices[v] = index
        lowlinks[v] = index
        index += 1
        stack.append(v)
        on_stack.add(v)

        for w in adj.get(v, ()):
            if w not in indices:
                strongconnect(w)
                lowlinks[v] = min(lowlinks[v], lowlinks[w])
            elif w in on_stack:
                lowlinks[v] = min(lowlinks[v], indices[w])

        if lowlinks[v] == indices[v]:
            scc: set[T] = set()
            while True:
                w = stack.pop()
                on_stack.remove(w)
                scc.add(w)
                if w == v:
                    break
            sccs.append(scc)

    for node in adj:
        if node not in indices:
            strongconnect(node)

    return sccs


def is_bipartite(
    graph: Mapping[T, Iterable[T]],
) -> bool:
    """Return True if graph is bipartite (can be colored with two colors)."""
    color: dict[T, int] = {}

    for start_node in graph:
        if start_node in color:
            continue
        color[start_node] = 0
        queue = deque([start_node])
        while queue:
            u = queue.popleft()
            curr_c = color[u]
            next_c = 1 - curr_c
            for v in graph.get(u, ()):
                if v not in color:
                    color[v] = next_c
                    queue.append(v)
                elif color[v] == curr_c:
                    return False
    return True


def find_connected_components(
    graph: Mapping[T, Iterable[T]],
) -> list[set[T]]:
    """Find connected components in an undirected graph."""
    # ? Undirected adjacency
    undirected: dict[T, set[T]] = {k: set(v) for k, v in graph.items()}
    for u, neighbors in list(undirected.items()):
        for v in neighbors:
            if v not in undirected:
                undirected[v] = set()
            undirected[v].add(u)

    visited: set[T] = set()
    components: list[set[T]] = []

    for node in undirected:
        if node not in visited:
            comp = set(breadth_first_search(undirected, node))
            visited.update(comp)
            components.append(comp)
    return components


def all_pairs_reachability(
    graph: Mapping[T, Iterable[T]],
) -> dict[T, set[T]]:
    """Compute transitive closure reachable nodes for all vertices."""
    adj = {k: list(v) for k, v in graph.items()}
    return {u: set(breadth_first_search(adj, u)) for u in adj}


def minimum_spanning_tree(
    edges: Sequence[tuple[T, T, float]],
) -> list[tuple[T, T, float]]:
    """Compute Minimum Spanning Tree of undirected edges using Kruskal's algorithm."""
    parent: dict[T, T] = {}
    rank: dict[T, int] = {}

    def find(
        i: T,
    ) -> T:
        if parent[i] == i:
            return i
        parent[i] = find(parent[i])
        return parent[i]

    def union(
        i: T,
        j: T,
    ) -> bool:
        root_i = find(i)
        root_j = find(j)
        if root_i == root_j:
            return False
        if rank[root_i] < rank[root_j]:
            parent[root_i] = root_j
        elif rank[root_i] > rank[root_j]:
            parent[root_j] = root_i
        else:
            parent[root_j] = root_i
            rank[root_i] += 1
        return True

    sorted_edges = sorted(edges, key=lambda e: e[2])
    mst: list[tuple[T, T, float]] = []

    for u, v, _ in sorted_edges:
        if u not in parent:
            parent[u] = u
            rank[u] = 0
        if v not in parent:
            parent[v] = v
            rank[v] = 0

    for u, v, weight in sorted_edges:
        if union(u, v):
            mst.append((u, v, weight))

    return mst


def graph_diameter(
    graph: Mapping[T, Mapping[T, float]],
    *,
    connected_only: bool = False,
) -> float:
    """Compute the diameter (longest shortest-path distance) of a weighted graph."""
    all_nodes: set[T] = set(graph.keys())
    for nbrs in graph.values():
        all_nodes.update(nbrs.keys())
    if not all_nodes:
        return 0.0

    max_dist = 0.0
    for start in all_nodes:
        dists, _ = dijkstra(graph, start)
        if connected_only and len(dists) < len(all_nodes):
            return math.inf
        for d in dists.values():
            if d > max_dist:
                max_dist = d
    return max_dist


def has_cycle_undirected(
    graph: Mapping[T, Iterable[T]],
) -> bool:
    """Return True if undirected graph contains any cycles."""
    visited: set[T] = set()

    for start in graph:
        if start in visited:
            continue
        queue: deque[tuple[T, T | None]] = deque([(start, None)])
        visited.add(start)
        while queue:
            u, parent = queue.popleft()
            for v in graph.get(u, ()):
                if v not in visited:
                    visited.add(v)
                    queue.append((v, u))
                elif v != parent:
                    return True
    return False


def eulerian_path(
    graph: Mapping[T, Sequence[T]],
) -> list[T] | None:
    """Find an Eulerian path visiting every edge exactly once (Hierholzer's
    algorithm).
    """
    adj: dict[T, list[T]] = {k: list(v) for k, v in graph.items()}
    in_deg: dict[T, int] = {k: 0 for k in adj}
    out_deg: dict[T, int] = {k: len(v) for k, v in adj.items()}

    for neighbors in adj.values():
        for v in neighbors:
            in_deg[v] = in_deg.get(v, 0) + 1
            if v not in adj:
                adj[v] = []
                out_deg[v] = 0

    start_nodes = [n for n in adj if out_deg[n] - in_deg.get(n, 0) == 1]
    end_nodes = [n for n in adj if in_deg.get(n, 0) - out_deg[n] == 1]

    if len(start_nodes) > 1 or len(end_nodes) > 1:
        return None

    curr = start_nodes[0] if start_nodes else next(iter(adj), None)
    if curr is None:
        return []

    path: list[T] = []
    stack: list[T] = [curr]

    while stack:
        u = stack[-1]
        if adj.get(u):
            nxt = adj[u].pop()
            stack.append(nxt)
        else:
            path.append(stack.pop())

    path.reverse()
    total_edges = sum(len(v) for v in graph.values())
    if len(path) != total_edges + 1:
        return None
    return path


def astar_search(
    graph: Mapping[T, Mapping[T, float]],
    start: T,
    goal: T,
    heuristic: Callable[[T, T], float] | None = None,
) -> tuple[list[T], float]:
    """Compute shortest path from start to goal using A* with optional admissible
    heuristic."""
    h_fn = heuristic if heuristic is not None else (lambda _u, _v: 0.0)
    g_score: dict[T, float] = {start: 0.0}
    came_from: dict[T, T | None] = {start: None}
    pq: list[tuple[float, int, T]] = [(float(h_fn(start, goal)), 0, start)]
    seq = 0
    closed: set[T] = set()

    while pq:
        _, _, curr = heapq.heappop(pq)
        if curr == goal:
            path: list[T] = []
            node: T | None = goal
            while node is not None:
                path.append(node)
                node = came_from[node]
            path.reverse()
            return path, g_score[goal]
        if curr in closed:
            continue
        closed.add(curr)

        for nbr, weight in graph.get(curr, {}).items():
            if (
                isinstance(weight, bool)
                or not isinstance(weight, (int, float))
                or not math.isfinite(float(weight))
                or weight < 0
            ):
                raise ValueError(
                    "astar_search edge weights must be finite non-negative numbers"
                )
            tentative_g = g_score[curr] + float(weight)
            if tentative_g < g_score.get(nbr, float("inf")):
                came_from[nbr] = curr
                g_score[nbr] = tentative_g
                h_val = float(h_fn(nbr, goal))
                seq += 1
                heapq.heappush(pq, (tentative_g + h_val, seq, nbr))

    return [], float("inf")


def bellman_ford(
    graph: Mapping[T, Mapping[T, float]],
    start: T,
) -> tuple[dict[T, float], dict[T, T | None]]:
    """Compute shortest distances from start allowing negative weights; detects negative
    cycles."""
    nodes: set[T] = set(graph.keys())
    for nbrs in graph.values():
        nodes.update(nbrs.keys())
    nodes.add(start)

    dist: dict[T, float] = {n: float("inf") for n in nodes}
    pred: dict[T, T | None] = {n: None for n in nodes}
    dist[start] = 0.0

    edges: list[tuple[T, T, float]] = []
    for u, nbrs in graph.items():
        for v, w in nbrs.items():
            if (
                isinstance(w, bool)
                or not isinstance(w, (int, float))
                or not math.isfinite(float(w))
            ):
                raise ValueError("edge weights must be finite numbers")
            edges.append((u, v, float(w)))

    for _ in range(len(nodes) - 1):
        updated = False
        for u, v, w in edges:
            if dist[u] < float("inf") and dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                pred[v] = u
                updated = True
        if not updated:
            break

    for u, v, w in edges:
        if dist[u] < float("inf") and dist[u] + w < dist[v]:
            raise ValueError("graph contains a negative-weight cycle")

    return {k: d for k, d in dist.items() if d < float("inf")}, pred


def floyd_warshall(
    graph: Mapping[T, Mapping[T, float]],
) -> dict[T, dict[T, float]]:
    """Compute all-pairs shortest path distances."""
    nodes_set: set[T] = set(graph.keys())
    for nbrs in graph.values():
        nodes_set.update(nbrs.keys())
    nodes = list(nodes_set)
    dist: dict[T, dict[T, float]] = {
        u: {v: (0.0 if u == v else float("inf")) for v in nodes} for u in nodes
    }
    for u, nbrs in graph.items():
        for v, w in nbrs.items():
            if (
                isinstance(w, bool)
                or not isinstance(w, (int, float))
                or not math.isfinite(float(w))
            ):
                raise ValueError("edge weights must be finite numbers")
            if float(w) < dist[u][v]:
                dist[u][v] = float(w)

    for k in nodes:
        dist_k = dist[k]
        for i in nodes:
            dik = dist[i][k]
            if dik == float("inf"):
                continue
            dist_i = dist[i]
            for j in nodes:
                cand = dik + dist_k[j]
                if cand < dist_i[j]:
                    dist_i[j] = cand
    return dist


__all__ = [
    "all_pairs_reachability",
    "astar_search",
    "bellman_ford",
    "breadth_first_search",
    "depth_first_search",
    "dijkstra",
    "eulerian_path",
    "find_connected_components",
    "floyd_warshall",
    "graph_diameter",
    "has_cycle_undirected",
    "is_bipartite",
    "minimum_spanning_tree",
    "strongly_connected_components",
]
