# Gunz Ecosystem Dependency Stack & Subsystem Extraction Plan

## 1. Purpose

This document defines the canonical dependency stack across the `gunz` library
ecosystem and establishes the architectural boundaries for extracting domain
subsystems out of `gunz-utils` and `gunz-style` into focused sibling packages.

The core invariant remains unchanged from
[`production-foundation-utils.md`](production-foundation-utils.md) and
[`gunz-bench-migration-handoff.md`](gunz-bench-migration-handoff.md):

> **`gunz-utils` stays a lean, pure-Python, zero-dependency foundation** for
> domain-neutral primitives (`enums`, `sentinels`, `models`, `result`, `fs`,
> `io`, `hashing`, `serialization`, `env`, `time_utils`, `concurrency`,
> `subprocess`, `security`, `redaction`, `testkit`).

---

## 2. Target Ecosystem Dependency Stack

Dependencies strictly flow **downward** (acyclic DAG). Lower layers must never
depend on higher layers.

```mermaid
flowchart TD
    UTILS["gunz-utils\nPure-Python, zero-dependency core\n(enums, UNSET sentinel, base dataclasses, result,\nfs/io, hashing, serialization, env, time, concurrency)"]

    DS["gunz-ds\nSimple → Advanced Data Structures\n(+ optional native/compiled accelerators)"]
    RES["gunz-resilience\nRetry, rate-limit, circuit-breakers,\nleases, faults, signals, state machines"]
    PROV["gunz-provenance\nContent store, provenance graph,\nexperiments, notebook assets"]
    CMAP["gunz-codemap\nPolyglot Tree-sitter symbols, refs,\nrepo graphs & move planning"]

    BENCH["gunz-bench\nBenchmarking & regression gates"]
    STYLE["gunz-style\nPolyglot static linter & autofixer"]
    PROSE["gunz-prose\nProse & editorial analysis"]
    VFS["gunz-vfs\nVirtual filesystem"]
    SYNC["gunz-sync\nSynchronization"]
    ML["gunz-ml\nML training & numerics"]
    AGENTS["gunz-agents\nAutonomous coding & workflow agents"]

    DS --> UTILS
    RES --> UTILS
    PROV --> UTILS
    CMAP --> UTILS

    BENCH --> UTILS
    STYLE --> UTILS
    STYLE -.-> CMAP
    PROSE --> UTILS
    VFS --> UTILS
    VFS -.-> DS
    SYNC --> UTILS
    SYNC -.-> RES
    ML --> UTILS
    ML -.-> DS
    ML -.-> PROV
    AGENTS --> UTILS
    AGENTS -.-> CMAP
    AGENTS -.-> RES
```

---

## 3. Layer Responsibilities & Extraction Targets

### Layer 0 — `gunz-utils` (Foundation, Pure Python, Zero Required Deps)
Retains the cohesive ~25-module core utility belt:
- **Domain primitives:** `enums.py` (`BaseStrEnum`, `OptionalBaseStrEnum`, `BaseIntEnum`), `sentinels.py` (`UNSET`, `UnsetType`), `models.py`, `result.py`, `deprecation.py`, `diagnostics.py`, `identifiers.py`.
- **I/O, OS & security:** `fs.py`, `io.py` (`atomic_write`), `hashing.py`, `serialization.py`, `compression.py`, `binary.py`, `env.py`, `time_utils.py`, `timing.py`, `concurrency.py`, `subprocess.py`, `security.py`, `redaction.py`.
- **General helpers:** `coercion.py`, `dict_utils.py`, `text.py`, `formatting.py`, `iteration.py`, `parsing.py`, `cli_utils.py`, `typed_config.py`, `testing.py`, `testkit.py`.

### Layer 1A — `gunz-ds` (`../ds`, **Active Extraction #1**)
- **Depends on:** `gunz-utils>=1.18.0` (for `UNSET`, `BaseStrEnum`, base dataclasses, `hashing`, `atomic_write`), plus **optional** compiled/native extras (`gunz-ds[fast]`, `gunz-ds[numpy]`, future Rust/C extensions).
- **Rationale:** Data structures benefit from optional native acceleration and dedicated asymptotic benchmarking without bloating `gunz-utils` with binary wheels or compiled toolchains.
- **Tiered scope (simple $\to$ advanced):**
  - `core`: `RingBuffer`, `BiMap`, `OrderedSet`, `DisjointSet`, `IndexedHeap`, `BitSet` (optional `pyroaring` + `to_bytes`/`from_bytes`), `ConsistentHashRing`
  - `trees`: `Trie`, `RadixTree`, `AhoCorasick`, `IntervalTree`, `FenwickTree`, `SegmentTree`, `SkipList`, `BTree`, `Treap`, `OrderedMap` (optional `sortedcontainers`)
  - `graphs`: `Graph`, `DiGraph` (BFS/DFS, Dijkstra, `shortest_path`, `a_star`, `bellman_ford`, Dinic `max_flow`, topological sort, Tarjan SCC, cycle detection, Kruskal MST)
  - `spatial`: `KDTree` (optional vectorized `numpy`), `SpatialPoint`, `QuadTree`, `Rect`
  - `persistent`: `PersistentMap` (HAMT), `PersistentVector` (32-way bit-partitioned trie)
  - `probabilistic`: `BloomFilter`, `CuckooFilter`, `XorFilter`, `CountMinSketch`, `HyperLogLog`, `ReservoirSampler`, `TDigest`
  - `cache`: `LRUCache`, `LFUCache`, `TTLCache`, `S3FIFOCache`, `CacheStats`
  - `accel`: backend capability registry (`AUTO` / `PYTHON` / `NATIVE`)
- **Gradual migration from `gunz-utils`:** `bitset.py`, `buffers.py`, `collections.py`, `graph.py`, `intervals.py`, `probabilistic.py`, `structures.py`, `trees.py`, `trie.py` (keep backward-compatible shims in `gunz-utils` until 2.0).

### Layer 1B — `gunz-resilience` (`../resilience`, **Planned Extraction #2**)
- **Depends on:** `gunz-utils`
- **Candidate modules from `gunz-utils`:** `retry.py`, `resilience.py`, `rate_limit.py`, `faults.py`, `leases.py`, `limits.py`, `signals.py`, `health.py`, `state_machine.py`, `events.py`, `async_utils.py`.
- **Rationale:** Separates service/distributed reliability primitives (circuit breakers, token buckets, fault injection, leases, graceful shutdown) from core language utilities.

### Layer 1C — `gunz-provenance` (`../provenance`, **Planned Extraction #3**)
- **Depends on:** `gunz-utils` (and optionally `gunz-ds` for DAG/graph structures)
- **Candidate modules from `gunz-utils`:** `notebook.py`, `notebook_assets.py`, `notebook_cli.py`, `experiments.py`, `provenance.py`, `provenance_graph.py`, `content_store.py`, `spec.py`, `versioning.py`, `dag.py`, `partitions.py`.
- **Rationale:** Unifies scientific/ML experiment lineage, content-addressed storage, and notebook asset management across `gunz-ml`, `gunz-bench`, and `gunz-style`.

### Layer 1D — `gunz-codemap` (`../codemap`, **Planned Extraction #4, from `gunz-style`**)
- **Depends on:** `gunz-utils` (+ optional Tree-sitter language grammars)
- **Candidate modules from `gunz-style`:** `navigation/` (symbols, references, minification), `repository/` (static call/import graphs, cycle/reachability queries), and read-only move planning from `project/`.
- **Rationale:** Allows `gunz-agents` and IDE/MCP integrations to consume polyglot code intelligence without pulling in 540+ static linter rules.

---

## 4. Extraction Protocol (Phased, Zero-Breakage)

Following the [`gunz-bench-migration-handoff.md`](gunz-bench-migration-handoff.md)
precedent, every extraction follows three phases:

1. **Phase 1 — Bootstrap & Independent Gate:** Create the sibling repo under
   `../<name>` depending on `gunz-utils`, pass `ruff`, `mypy`, `pytest`, and
   `gunz-style` self-lint independently.
2. **Phase 2 — Downstream Adoption & Deprecation Shims:** Downstream repos adopt
   the new package; legacy modules in `gunz-utils` emit `DeprecationWarning`
   pointing to the new package while preserving backward compatibility.
3. **Phase 3 — Major-Version Removal:** Remove deprecated legacy modules in
   `gunz-utils 2.0.0`.

---

## 5. Phase 1 Bootstrap Status

| Package | Local Path | Status | Initial Scope |
|---|---|---|---|
| `gunz-ds` | `../ds` | Waves A–E + wheel smoke (`v0.1.0`) | 43 modules (`core`, `trees`, `graphs`, `spatial`, `persistent`, `probabilistic`, `cache`, `accel`) + 20-workload benchmarks |
| `gunz-resilience` | `../resilience` | Phase 1 complete (`v0.1.0`) | 11 extracted modules (`async_utils`, `events`, `faults`, `health`, `leases`, `limits`, `rate_limit`, `resilience`, `retry`, `signals`, `state_machine`) |
| `gunz-provenance` | `../provenance` | Phase 1 complete (`v0.1.0`) | 11 extracted modules (`content_store`, `dag`, `experiments`, `notebook*`, `partitions`, `provenance*`, `spec`, `versioning`) |
| `gunz-codemap` | `../codemap` | Phase 1 complete (`v0.1.0`) | 20 modules (`navigation/` + `graph/`, zero `gunz-style` dependency) |
