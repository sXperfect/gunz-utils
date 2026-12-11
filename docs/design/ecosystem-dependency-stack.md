# Gunz Ecosystem Dependency Stack & Subsystem Extraction Plan

## 1. Purpose

This document defines the canonical dependency stack across the `gunz` library
ecosystem and establishes the architectural boundaries for extracting domain
subsystems out of `gunz-utils` and `gunz-style` into focused sibling packages.

The core invariant remains unchanged from
[`production-foundation-utils.md`](production-foundation-utils.md) and
[`gunz-bench-migration-handoff.md`](gunz-bench-migration-handoff.md):

> **`gunz-utils` stays a pure-Python, zero-dependency foundation** for
> domain-neutral primitives, reliability/coordination helpers, and lineage
> utilities that require no third-party runtime dependencies. Only subsystems
> with distinct dependency profiles (`gunz-ds`) or distinct product surfaces
> (`gunz-codemap`) are extracted into Layer 1 sibling repositories.

---

## 2. Target Ecosystem Dependency Stack

Dependencies strictly flow **downward** (acyclic DAG). Lower layers must never
depend on higher layers.

```mermaid
flowchart TD
    UTILS["gunz-utils (Layer 0)\nPure-Python, zero-dependency core\n(enums, UNSET, dataclasses, fs/io, hashing,\nresilience/retry/rate-limit, provenance/lineage)"]

    DS["gunz-ds (Layer 1)\nSimple → Advanced Data Structures\n(+ [fast, numpy, roaring])"]
    STYLE["gunz-style (Layer 1)\nAST/Tree-sitter/TeX parsers, 606-rule\npolyglot linter & autofixer"]
    BENCH["gunz-bench (Layer 1)\nBenchmarking & regression gates"]
    VIZ["gunz-viz (Layer 1)\nPublication figures & .fig.json"]

    VFS["gunz-vfs (Layer 2)\nVirtual filesystem"]
    CMAP["gunz-codemap (Layer 2)\nPolyglot symbols, refs, repo graphs\n& minification"]
    LATEX["gunz-latex (Layer 2)\nLaTeX notation checks & build"]
    RUN["gunz-run (Layer 2)\nContent-addressed DAG + SLURM"]
    SYNC["gunz-sync (Layer 2)\nSynchronization"]

    DATA["gunz-data (Layer 3)\nGrouped splits & manifests"]
    PROSE["gunz-prose (Layer 3)\nNLP on code/docs, editorial & scientific prose"]

    ML["gunz-ml (Layer 4)\nML training & numerics"]
    CM["gunz-cm (Layer 4)\nGenomic contact matrices"]
    AGENTS["gunz-agents (Layer 4)\nAutonomous coding & workflow agents"]

    DS --> UTILS
    STYLE --> UTILS
    BENCH --> UTILS
    VIZ --> UTILS

    VFS --> UTILS
    VFS -.-> DS
    CMAP --> UTILS
    CMAP --> STYLE
    LATEX --> UTILS
    LATEX -.-> STYLE
    RUN --> UTILS
    SYNC --> UTILS

    DATA --> UTILS
    DATA -.-> VFS
    PROSE --> UTILS
    PROSE --> STYLE
    PROSE -.-> LATEX

    ML -.-> UTILS
    ML -.-> BENCH
    ML -.-> STYLE
    ML -.-> DS
    ML -.-> DATA
    ML -.-> VIZ
    CM --> UTILS
    CM --> BENCH
    CM -.-> VIZ
    AGENTS --> UTILS
    AGENTS -.-> CMAP
    AGENTS -.-> STYLE

    linkStyle default stroke:#dbe4ee,stroke-width:2px
    linkStyle 5,9,13,16,17,18,19,20,21,22,25,27,28 stroke:#c79a52,stroke-width:1.4px,stroke-dasharray:5 4

    classDef l0 fill:#1f2d3d,stroke:#5b9bd5,stroke-width:2px,color:#f3f4f6
    classDef l1 fill:#1c3029,stroke:#4ea88a,stroke-width:2px,color:#f3f4f6
    classDef l2 fill:#302618,stroke:#d99b43,stroke-width:2px,color:#f3f4f6
    classDef l3 fill:#33211b,stroke:#d9734f,stroke-width:2px,color:#f3f4f6
    classDef l4 fill:#2e1f26,stroke:#b86b84,stroke-width:2px,color:#f3f4f6

    class UTILS l0
    class DS,STYLE,BENCH,VIZ l1
    class VFS,CMAP,LATEX,RUN,SYNC l2
    class DATA,PROSE l3
    class ML,CM,AGENTS l4
```

---

## 3. Layer Responsibilities & Extraction Targets

### Layer 0 — `gunz-utils` (Foundation, Pure Python, Zero Required Deps)
Retains the pure-Python, zero-dependency foundation:
- **Domain primitives:** `enums.py` (`BaseStrEnum`, `OptionalBaseStrEnum`, `BaseIntEnum`), `sentinels.py` (`UNSET`, `UnsetType`), `models.py`, `result.py`, `deprecation.py`, `diagnostics.py`, `identifiers.py`.
- **I/O, OS & security:** `fs.py`, `io.py` (`atomic_write`), `hashing.py`, `serialization.py`, `compression.py`, `binary.py`, `env.py`, `time_utils.py`, `timing.py`, `concurrency.py`, `subprocess.py`, `security.py`, `redaction.py`.
- **Resilience & coordination (retained in `gunz-utils`):** `retry.py`, `resilience.py`, `rate_limit.py`, `faults.py`, `leases.py`, `limits.py`, `signals.py`, `health.py`, `state_machine.py`, `events.py`, `async_utils.py`.
- **Provenance & experiment helpers (retained in `gunz-utils`):** `content_store.py`, `dag.py`, `experiments.py`, `notebook*.py`, `partitions.py`, `provenance*.py`, `spec.py`, `versioning.py`.
- **General helpers:** `coercion.py`, `dict_utils.py`, `text.py`, `formatting.py`, `iteration.py`, `parsing.py`, `cli_utils.py`, `typed_config.py`, `testing.py`, `testkit.py`.

> **Decision note (resilience & provenance):** Separate `gunz-resilience` and
> `gunz-provenance` repositories were evaluated and deliberately **not**
> adopted. Both are 100% pure-Python stdlib modules with no third-party runtime
> dependencies; splitting them out would add multi-repo release and
> version-pinning overhead without reducing dependency weight.

### Layer 1A — `gunz-ds` (`../ds`, **Active Extraction #1**)
- **Depends on:** `gunz-utils>=1.18.0` (for `UNSET`, `BaseStrEnum`, base dataclasses, `hashing`, `atomic_write`), plus **optional** compiled/native extras (`gunz-ds[fast]`, `gunz-ds[numpy]`, `gunz-ds[roaring]`, future Rust/C extensions).
- **Rationale:** Data structures benefit from optional native acceleration and dedicated asymptotic benchmarking without bloating `gunz-utils` with binary wheels or compiled toolchains.
- **Tiered scope (simple $\to$ advanced):**
  - `core`: `RingBuffer`, `BiMap`, `MultiMap`, `OrderedSet`, `DisjointSet`, `IndexedHeap`, `BitSet` (optional `pyroaring` + `to_bytes`/`from_bytes`), `ConsistentHashRing`
  - `trees`: `Trie`, `RadixTree`, `AhoCorasick`, `IntervalTree` (AVL self-balancing + `remove`), `FenwickTree`, `SegmentTree`, `SkipList`, `BTree` (with deletion rebalancing + `floor`/`ceiling`), `Treap` (order-statistic `select`/`rank`), `OrderedMap` (optional `sortedcontainers`)
  - `graphs`: `Graph`, `DiGraph` (BFS/DFS, Dijkstra, `shortest_path`, `a_star`, `bellman_ford`, Dinic `max_flow`, topological sort, Tarjan SCC, cycle detection, Kruskal MST)
  - `spatial`: `KDTree` (optional vectorized `numpy`), `SpatialPoint`, `QuadTree`, `Rect`
  - `persistent`: `PersistentMap` (HAMT), `PersistentVector` (32-way bit-partitioned trie)
  - `probabilistic`: `BloomFilter`, `CuckooFilter`, `XorFilter`, `CountMinSketch` (`merge` + `to_bytes`/`from_bytes`), `HyperLogLog`, `ReservoirSampler`, `TDigest`
  - `cache`: `LRUCache`, `LFUCache`, `TTLCache`, `S3FIFOCache`, `CacheStats`
  - `accel`: backend capability registry (`AUTO` / `PYTHON` / `NATIVE`)
- **Gradual migration from `gunz-utils`:** `bitset.py`, `buffers.py`, `collections.py`, `graph.py`, `intervals.py`, `probabilistic.py`, `structures.py`, `trees.py`, `trie.py` (keep backward-compatible shims in `gunz-utils` until 2.0).

### Layer 2 — `gunz-codemap` (`../codemap`, **Active Extraction #2, built on `gunz-style`**)
- **Depends on:** `gunz-utils`, `gunz-style` (+ optional Tree-sitter language grammars and `parso`).
- **Scope:** `navigation/` (polyglot symbols, references, minification) and `graph/` (static call/import graphs, metrics, queries, rendering) built on `gunz-style`'s parsing/analysis layer.
- **Rationale:** Gives `gunz-agents` and IDE/MCP integrations a dedicated polyglot code-intelligence surface while sharing `gunz-style`'s AST/Tree-sitter parsing primitives.

---

## 4. Extraction Protocol (Phased, Zero-Breakage)

Following the [`gunz-bench-migration-handoff.md`](gunz-bench-migration-handoff.md)
precedent, every extraction follows three phases:

1. **Phase 1 — Bootstrap & Independent Gate:** Create the sibling repo under
   `../<name>` depending on `gunz-utils`, pass `ruff`, `mypy`, `pytest`, and
   `gunz-style` self-lint independently.
2. **Phase 2 — Downstream Adoption & Deprecation Shims:** Downstream repos adopt
   the new package; legacy modules emit `DeprecationWarning` pointing to the
   new package while preserving backward compatibility.
3. **Phase 3 — Major-Version Removal:** Remove deprecated legacy modules in the
   next major release (`2.0.0`).

---

## 5. Active Extracted Repository Status

| Package | Local Path | Layer | Mamba Env | Status | Current Scope |
|---|---|---|---|---|---|
| `gunz-ds` | `../ds` | Layer 1 | `gunz` | Waves A–F + wheel smoke (`v0.1.0`) | 44 modules, 48 exports, 37 unit/differential tests, 26-workload multi-scale benchmarks |
| `gunz-codemap` | `../codemap` | Layer 2 | `gunz` (`+ agents_cli`) | Phase 1 + unit/graph tests (`v0.1.0`) | 20 modules (`navigation/` + `graph/` + `graph/assets/`), 6 tests, 0 `gunz-style` warnings |

## 6. Corresponding Mamba Environments

| Mamba Env | Path | Python | Target Layers / Scope |
|---|---|---|---|
| `gunz` | `/mamba/envs/gunz` | 3.12 | **Layers 0–3** shared core, parsers, tooling, and prose/viz/data packages |
| `gunz-ml` | `/phys/data3/sxperfect/miniforge3/envs/gunz-ml` | 3.12 | **Layer 4 ML** (`gunz-ml`, `torch` CUDA 12.4, `scipy`, `matplotlib`) |
| `gunz-cm` | `/phys/data3/sxperfect/miniforge3/envs/gunz-cm` | 3.12 | **Layer 4 Genomics** (`gunz-cm`, `cooler`, `numba`, `scipy`, `matplotlib`) |
| `agents_cli` | `/phys/data3/sxperfect/miniforge3/envs/agents_cli` | 3.12 | **Layer 4 Agents** (`gunz-style`, `gunz-utils`, `tree-sitter` grammars, `torch+cpu`) |
