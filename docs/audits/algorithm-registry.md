# Algorithm Audit Registry

## Scope and evidence rules

This is the maintained inventory and evidence ledger for algorithmic behavior in
`gunz-utils`. The proof method and A0-A4 levels are defined in
[`docs/guides/algorithm-correctness-audit.md`](../guides/algorithm-correctness-audit.md).

The registry covers numerical/statistical routines, graph algorithms,
deterministic selection and hashing, parsing/canonicalization, bounded streaming,
timing/state machines, concurrency, persistence/publication, process profiling,
and benchmark calculations.

Inventory baseline: **2026-09-28**, starting from
`main@cf3697d7457c5901ee1c927bc6dae347d5428722`.

### Level reminder

- **A0** — inventoried only; no correctness claim.
- **A1** — implementation reviewed against an explicit contract/invariants.
- **A2** — A1 plus test evidence reviewed/added.
- **A3** — A2 plus focused proof/adversarial tests executed successfully.
- **A4** — A3 plus the canonical aggregate verification gate passes on the same revision, locally or in hosted CI.

Execution evidence is recorded per audited revision. Hosted CI run
`36382828055` passed the canonical aggregate verifier on
`f55c510e014cf0233fd18f279808d3e9b22caf4a`: release, Ruff/mypy, 864 Python 3.11 tests, strict docs,
all packaging/isolation cases, and 864 Python 3.12 tests.

The former A1 sweep is independently verified by hosted CI run
`36389874370` on `dc243517c01f9f9b2836df0dfb4570fa1519906f`: release, Ruff/mypy, 943 Python 3.11
tests, strict docs, all packaging/isolation cases, and 943 Python 3.12 tests.

## Integration verification status

The algorithm-audit history is composed onto security-hardened
`main@07244be5e6d24d83b3b7dcde62bc1702ff1f6e9d` on
`merge/algorithm-audit-main`.

The combined implementation was verified on
`416c1105404fa42f499f323fead8872644848103` by hosted CI run `36403271808`. Release preflight, Ruff,
mypy, strict documentation, packaging/isolation, 991 Python 3.11 tests, and 991
Python 3.12 tests all passed. Previously audited A4 families whose implementations
were recomposed during integration are therefore revalidated on this integrated
revision.

The integrated tree deliberately keeps newer `main` security behavior
(immutable CI action pins, dependency floors, bounded subprocess capture,
filesystem/file-identity hardening, diagnostic redaction, and crypto downgrade
protection) while layering the algorithm-audit contracts and proof suites on
top.

## CI/runtime follow-up — 2026-10-09

The [focused follow-up record](2026-10-09-ci-runtime-followup.md) starts from
`fix/ci-rate-limiter-clock@a44731baaa04ad81394feae3f8edd16e01043aaa` and records
retry callback/deadline corrections, exact token-capacity validation, procfs
identity checks, process-group cleanup, and truthful memory observations.
Focused proof suites passed on Python 3.11.17 and 3.12.14. The affected families
below are recorded at A3; older A4 evidence for other families is not a claim that
this scoped review re-audited the entire repository.

## Audited algorithm set

### ALG-056 and numerical utility follow-up, 2026-11-15

The follow-up in [verification fixes](2026-11-15-verification-fixes.md) covers
owned-task cleanup in `async_utils.gather_with_concurrency`, throttle startup and
failure behavior, process metric integration and scaled vector calculations.
Focused tests cover parameter boundaries, worker/caller failure, cleanup, order
and scale invariance against independent expected results. Scheduler storage
remains O(n), active work is bounded by the configured limit, and vector
reductions remain O(n). Evidence is A3: both Python versions, native/fallback
tests, docs and packaging checks pass, but strict style still fails on advisory
warnings. No A4 promotion is claimed.

### ALG-056 lazy async cleanup follow-up, 2026-11-15

The [bounded async cleanup review](2026-11-15-async-cleanup.md) records a focused
A3 follow-up on the current working tree. Lazy producers are no longer exhausted
during failure cleanup; completed siblings remain owned until observed; invalid
coroutine errors and repeated cancellation preserve their intended behavior.
The dedicated regressions and related concurrency suites pass on Python 3.11 and
3.12. Historical A4 rows below retain their original scope: repo-wide lint/type
and documentation failures prevent an A4 claim for this working tree. No
packaging, native Windows, or native macOS verification is claimed for this fix.

### Cross-process follow-up on 3f474ad

[The process proof program](../tasks/done/2026-10-08-storage-process-proofs.md)
adds bounded acknowledged spawn-process schedules on Python 3.11/3.12. SP-01
has 12 passing CAS cases; SP-02 has 10 passing real-flock/SQLite coordination
cases. SP-03 now passes all 26 strict crash cases after the approved mode-switch
recovery repair. SP-04 adds ten ordinary rejected-authentication and cleanup/fsync
failure regressions. Full canonical verification passed all six gates on both
interpreters; the completed parent records the actual source-input fingerprint.

The confirmed SP-04 recovery defect leaves obsolete opposite-mode primary key/
salt material after current-candidate unlock; the leftover salt blocks future
file-mode rotation. After the user authorized the concrete patch, authenticated
normal-candidate recovery now completes opposite-primary cleanup. Unchanged strict
crash tests and the complete aggregate gate now pass on both Python versions. Wrong credentials
and damaged policy preserve current/pending bytes in the executed proof packet.
Historical A4 rows below do not certify these new schedules by themselves.

### 2026-10-08 follow-up status

The [follow-up task hierarchy](../tasks/done/2026-10-08-audit-follow-up.md)
reviews `80bde76a641ce4577574fde60ec957251aee2ba0` plus the dirty working tree on
`audit/follow-up-20261008`. AU-01 through AU-06 are complete initial reviews;
reproduced source defects and verification/documentation gaps produced AR-01
through AR-11. Historical A4 rows below retain evidence for their original
revision; they do not certify this new working tree.

| Families | Current repair/proof packet |
|---|---|
| ALG-022 / ALG-056 | Rejected heartbeat coroutine closure, partial pipeline setup cleanup, terminal child cancellation and shielded owned-task draining |
| ALG-039 | Synchronous bounded-capture deadline includes inherited-pipe draining; POSIX readers can stop without waiting for escaped descendants |
| ALG-050 | Authenticated strict/legacy record policy, explicit trusted legacy upgrade, durable-generation reconciliation after failed rotation cleanup |
| ALG-054 | Descriptor-relative fanout operations, opened-source verification/copy, reserved staging descriptors, strict ASCII digest domain |
| ALG-055 | Atomic-write setup descriptor closure and atomic directory no-replace publication on supported OS/filesystem combinations |
| ALG-066 / ALG-067 | URI authority validation after IDNA normalization and finite sync timeout rejection before marker mutation |
| ALG-012 / ALG-076 / ALG-077 | Native recursion protection and integer-subclass fallback parity; compiled-present and forced-absent execution required by test gate |
| Package/CI contracts | Both distribution formats installed and checked outside checkout; wheel rebuilt from extracted sdist; native support inventoried and activation checked |

Focused repair evidence is recorded in each AR task. The final pinned aggregate
verifier passed all six gates on both supported interpreters; the execution-tree
fingerprint and counts are recorded in the completed parent task. This status
table does not blanket-promote historical A4 levels.

Residual contracts remain explicit: root/ancestor trust and mutable returned
Paths, mutable-parent final-name substitution detected after publication with a
potential substituted final entry left on failure, non-POSIX path guarantees,
Windows descendant-pipe reader lifetime, whole-store authenticated snapshot
rollback freshness, recursive deep graphs, non-transactional benchmark run
directories, sampled process-tree observations, and caller-owned input budgets.

| ID | Algorithm / family | Location | Level | Main proof obligations / evidence | Current result |
|---|---|---|---|---|---|
| ALG-001 | Percentile bootstrap mean CI | `stats.bootstrap_mean_ci` | A4 | seeded determinism, confidence/sample/seed domains, finite real observations | verified in `test_stats.py` |
| ALG-002 | Paired standardized effect | `stats.paired_effect` | A4 | paired-length invariant, sample SD, singleton/zero variance, extreme finite values | verified in `test_stats.py` |
| ALG-003 | Normal mean summary | `stats.normal_mean_summary` | A4 | normal-approximation interval bounds, singleton collapse, non-negative finite z multiplier | verified in `test_stats.py` |
| ALG-004 | Numeric metric comparison | `experiments.compare_numeric_metrics` | A4 | missing keys, numeric filtering, relative delta, strict Mapping input validation | verified in `test_experiments.py` |
| ALG-005 | Relative metric improvement | `experiments.metric_improvement` | A4 | direction, threshold, non-finite rejection, real finite non-negative bounds | verified in `test_experiments.py` |
| ALG-006 | Cartesian parameter grid | `experiments.parameter_grid` | A4 | Cartesian product order, empty factors, strict Mapping validation | verified in `test_experiments.py` |
| ALG-007 | Stable priority hash | `sampling.stable_priority` | A4 | deterministic BLAKE2b output, seed influence, strict rejection of boolean seeds | verified in `test_sampling.py` |
| ALG-008 | Stable named-item sampling | `sampling.sample_named_items` | A4 | order independence, duplicate rejection, budget/filter ordering, strict seed/limit domain validation | verified in `test_sampling.py` |
| ALG-009 | Workflow topological order | `dag.WorkflowDAG._topological_order` | A4 | dependency-before-consumer, missing dependency, cycles; exhaustive four-node directed-graph test against independent Kahn oracle; iterative stack traversal verified at >1,000 node depth | iterative stack traversal resolves recursion limits |
| ALG-010 | Effective transitive fingerprint | `dag.WorkflowDAG.effective_fingerprint` | A2 | dependency sensitivity, propagation, cache invalidation | reviewed; no defect found |
| ALG-011 | Provenance DAG cycle/ancestor traversal | `provenance_graph.ProvenanceGraph` | A4 | cycle rollback, unresolved nodes, deterministic ancestors; iterative stack traversal verified at >1,000 node depth | iterative stack traversal resolves recursion limits |
| ALG-012 | Unsigned 64-bit canonical varint | `binary.encode_uvarint`, `ByteReader.read_uvarint` | A4 | exhaustive 0..65535 reference/round trip, uint64 boundaries, canonical form, malformed/truncation rollback | exhaustive/reference proof executed in CI |
| ALG-013 | Priority + recent retention | `structures.retain_priority_and_recent` | A4 | stable order, priority preservation, zero/None limits, one-pass predicate evaluation, boolean/negative rejection | verified in `test_structures_retention.py` |
| ALG-014 | Async token bucket | `rate_limit.AsyncRateLimiter` | A4 | balance in [0, capacity], exact integer capacity comparison, normalized request arithmetic, timeout, representable finite parameters | verified in `test_deadline_regressions.py`, `test_rate_limit.py`, full CI |
| ALG-015 | Benchmark loop calibration | `benchmark.runner.calibrate_loops` | A2 | monotonic loop growth, target/max bounds | fixed non-finite target and invalid max-loop domains |
| ALG-016 | Benchmark sampling/stat summary | `benchmark.runner.benchmark` | A2 | iteration bounds, min-time semantics, finite config, percentile summary | configuration hardened; focused execution pending |
| ALG-017 | Regression metric policy | `benchmark.policy.MetricPolicy`, `evaluate_metric` | A2 | valid direction, finite metrics, non-negative thresholds | fixed invalid direction/NaN/negative policy acceptance |
| ALG-018 | Multi-metric regression gate | `benchmark.gate.evaluate_regression_gate` | A2 | required metrics, policy aggregation, comparability warnings | inherits hardened policy validation |
| ALG-019 | Benchmark history trend summary | `benchmark.trends.summarize_history` | A2 | OLS slope, moving median, finite metric values, baseline window | hardened domains and unknown-metric errors |
| ALG-020 | Stability diagnostics | `benchmark.diagnostics.analyze_stability` | A2 | CV/range/outlier diagnostics, finite non-negative samples/thresholds | fixed invalid config appearing stable |
| ALG-021 | Retry backoff / deadline policy | `retry.RetryPolicy`, retry runners | A4 | bounded attempts, callback/predicate time accounting, exact deadline, finite delays/timeouts, overflow-safe cap | verified in `test_deadline_regressions.py`, `test_retry.py`, full CI |
| ALG-022 | Renewable lease heartbeat race | `leases.run_with_lease_heartbeat` | A4 | lease-loss precedence, cleanup, cancellation, Awaitable support, setup-failure cleanup | setup/race proofs executed successfully in aggregate CI; rejected-coroutine cleanup evidence in AR-06 |
| ALG-023 | Bounded/digest streaming writes | `streaming.BoundedWriter`, `DigestWriter`, `copy_and_hash` | A4 | partial-write progress, committed-byte accounting, byte limits, strict JSONL constants | partial-write/failure and strict-JSONL proofs executed successfully |
| ALG-024 | Partition overlap detection | `partitions.partition_overlaps`, `PartitionManifest` | A4 | deterministic pair order, overlap oracle, immutable manifest, invalid-shape handling | exhaustive small-domain overlap proof executed successfully |
| ALG-025 | TTL/LRU caches | `cache.ttl_cache`, `async_ttl_cache` | A4 | TTL expiry, capacity eviction, coalesced async misses, finite TTL/maxsize domains | verified in `test_cache.py` |
| ALG-026 | Circuit breaker | `resilience.AsyncCircuitBreaker` | A4 | state transitions, failure threshold, recovery timer, concurrent half-open probe isolation | verified in `test_resilience.py` |
| ALG-027 | Async bulkhead | `resilience.AsyncBulkhead` | A4 | concurrency bound, timeout acquisition, cancellation permit release | verified in `test_resilience.py` |
| ALG-028 | Monotonic deadline arithmetic | `time_utils.monotonic_deadline`, `remaining` | A4 | finite monotonic deadlines, non-negative remaining time, expired predicate, non-finite/boolean rejection | verified in `test_foundation_more.py` |
| ALG-029 | Sync/async eventually polling | `testing.eventually`, `eventually_async` | A4 | termination, interval positivity, finite timeout, exception trapping, async polling parity | verified in `test_foundation_more.py`, `test_acquisition_context.py` |
| ALG-030 | Manual clock / deterministic integer fuzz | `testkit.ManualClock`, `fuzz_integers` | A4 | monotonic clock, finite advance, finite range overflow prevention, integer generator bounds, seed determinism | verified in `test_m14_m15.py`, `test_property_generators.py` |
| ALG-031 | Resource budgets | `limits.Limits`, `ResourceBudget` | A4 | byte/item/depth monotonic consumption, non-negative integers, finite deadlines and injected clocks, deadline poisoning defense | verified in `test_shared_foundation.py`, `test_round5_cache_budget_contracts.py` |
| ALG-032 | Canonical JSON conversion | `serialization.to_jsonable`, `canonical_json` | A4 | deterministic sorted mappings/sets, JSON compatibility, key collision freedom, cycle and depth bounds, C acceleration parity | verified in `test_serialization.py`, `test_parser_native_resource_audit.py` |
| ALG-033 | Structured/content hashing parameters | `hashing.*` | A4 | deterministic digest, sorted directory manifests, symlink exclusion, bounded reads, integer chunk validation, collision rejection | verified in `test_hashing_structured.py`, `test_property_generators.py` |
| ALG-034 | Chunk/batch/flatten iteration | `iteration.chunked`, `batched`, `flatten` | A4 | laziness, grouping, cycle rejection, depth/nesting bounds, boolean rejection | verified in `test_iteration.py` |
| ALG-035 | Ring buffer / top-k bounds | `structures.RingBuffer`, `top_k`, `stable_unique` | A4 | capacity invariant, FIFO oldest eviction, heap-bounded top-k selection, first-seen unique order, boolean/negative rejection | verified in `test_structures_retention.py`, `test_m8_m10.py` |
| ALG-036 | Recursive redaction | `redaction.redact`, `redact_dict` | A4 | secret-context propagation, non-mutation, reveal-count bound, pattern matching, non-mapping pass-through | verified in `test_redaction.py`, `test_property_generators.py` |
| ALG-037 | Safe integer parsing | `parsing.safe_int` | A4 | strings/bytes/integers, base handling, bounds fallback, boolean non-coercion, whitespace stripping, overflow handling | verified in `test_parsing.py` |
| ALG-038 | Generic async timeout wrapper | `async_utils.with_timeout` | A4 | None semantics, finite non-negative timeout, cancellation propagation, TimeoutError semantics | verified in `test_foundation_more.py` |
| ALG-039 | Subprocess timeout/output validation | `subprocess.run_command`, `run_command_async` | A4 | structured argv, finite timeout/grace domains, streaming output cap, exit/drain deadline, owned cleanup | historical composed-tree proof; AR-08 sync and NP-04 async deadline proofs; actual Windows/macOS and final OS reap limits remain |
| ALG-040 | Upstream policy wrapper | `upstream_protocol.PolicyUpstream` | A2 | finite timeout, concurrency/attempt counts, idempotent retry set | parameter contracts hardened |
| ALG-041 | Scaling efficiency | `benchmark.metrics.scaling_efficiency` | A2 | valid baseline, per-point validity, ideal-scale formula | fixed invalid baseline producing nonsensical values |
| ALG-042 | Benchmark history trend | `benchmark.history.BenchmarkHistory.trend` | A2 | finite values, absolute/relative change, min/max | hardened unknown/non-finite metric handling |
| ALG-043 | Performance schema validation/migration | `benchmark.schema.*` | A2 | explicit version, shape requirements, deterministic migration | fixed `True == 1` schema-version acceptance |
| ALG-044 | Linux proc-stat parsing | `benchmark.process._parse_proc_stat` | A3 | exact fields with spaces/parentheses/non-UTF-8 command bytes, matching procfs identity; `test_process_profile_regressions.py` | preserved arbitrary command bytes and rejected foreign PID namespaces; deterministic proofs passed |
| ALG-045 | Process-tree sampling lifecycle | `benchmark.process.profile_command` | A3 | prelaunch capability validation, PID/start-time lifetime identity, cumulative observed monotonic counters, known/unknown memory, owned group cleanup, bounded reap and original failure preservation | exited observed children and PID reuse are now accounted across samples; deterministic regressions passed in focused reconstructed execution; event-incomplete sampling remains GAP-003 |
| ALG-046 | Benchmark experiment matrix | `benchmark.experiment.run_experiment` | A2 | Cartesian combinations, repetition association/count | strict repetition domain added |
| ALG-047 | Project-root discovery/cache | `ext.project_stdlib`, `ext.project_gitpython` | A2 | ancestor search, cross-anchor cache correctness, optional sys.path injection | fixed cached root leakage and late-injection bug |
| ALG-048 | Deep nested data utilities | `dict_utils.deep_get`, `deep_set`, `deep_merge` | A2 | path validation, override semantics, list strategies, non-mutation of roots | existing evidence reviewed; nested value aliasing remains contract-sensitive |
| ALG-049 | Secure AES-GCM format/key derivation | `ext.secure_crypto` | A2 | explicit passphrase, PBKDF2/AES-GCM round trip, legacy rejection | existing security tests reviewed; malformed-length matrix still pending |
| ALG-050 | Encrypted credential store | `ext.secure_store.SecureStore` | A4 | key modes, authenticated decrypt, ACLs, mutation/audit atomicity, threaded serialization, rotation recovery | historical isolation had 42 tests; current authenticated policy/rotation recovery evidence in AR-04 |
| ALG-051 | Stdlib runtime type checker | `ext.validation_stdlib.type_checked` | A4 | argument binding, PEP 604 unions, recursive containers, literals/Annotated, varargs/kwargs, redacted errors | recursive/type-boundary proofs executed; stdlib isolation had 18 passing tests |
| ALG-052 | Version migration | `versioning.*` | A4 | version/envelope validation, one-step migration order, missing/downgrade paths, failure stop | focused migration/failure-boundary proof executed successfully |
| ALG-053 | Plugin discovery/selection | `plugins.*` | A4 | deterministic ordering, sibling failure isolation, instantiation errors, process-control propagation | focused discovery/isolation proof executed successfully |
| ALG-054 | Content-addressed storage | `content_store.ContentAddressedStore` | A4 | digest/path mapping, integrity verification, symlinked fanout rejection, serialized fallback publication, materialization domains | anchored copy/publication evidence in AR-01; adversarial path/fallback proofs plus deterministic concurrent-writer fallback regression; cooperating writers share a symlink-safe advisory publication lock |
| ALG-055 | Atomic filesystem publication | `fs.*`, `io.*` atomic helpers | A4 | temp isolation, replace failure cleanup, directory publication, no-overwrite symlinks, explicit pre/post-replace durability semantics | no-replace/descriptor cleanup in AR-02/03; injected tests prove pre-replace fsync failure preserves the old target and post-replace directory-fsync failure may leave the new target visible while raising |
| ALG-056 | Core concurrency schedulers | `concurrency.*`, `pipeline.*` | A4 | task/queue bounds, initial-scheduling cleanup, ordering, worker-failure cancellation | adversarial setup/cancellation/worker-bound proofs executed successfully; lifecycle regressions in AR-05 |
| ALG-057 | Signal/resource lifecycle | `signals.*`, `resources.*` | A4 | partial registration rollback, idempotent restore, reverse sync/async cleanup | lifecycle/failure proofs executed successfully |
| ALG-058 | Collection transforms | `collections.unique/group_by/index_by/partition` | A4 | stable order, duplicate semantics, unhashable values, key-derived collisions | focused proof suite executed successfully |
| ALG-059 | Human-readable formatting | `formatting.*` | A4 | SI/IEC boundaries, duration decomposition, precision domain, non-finite/bool rejection, huge integer counts | domain coercion hardened and executed |
| ALG-060 | Deterministic/short identifiers | `identifiers.*` | A4 | determinism, prefix consistency, string contracts, length bounds and bool rejection | parameter contracts hardened and executed |
| ALG-061 | Layered configuration construction | `config.merge_configs`, `env_overrides` | A4 | recursive precedence, caller non-mutation, prefix/separator/path-segment validity | malformed override paths now fail explicitly |
| ALG-062 | Security path containment/open | `security.safe_path_join`, `open_path_under_base`, `NameAccessPolicy` | A4 | parent escape rejection, deny precedence, POSIX final-component no-follow | fixed final-symlink contract; broader parent-component race remains platform-dependent |
| ALG-063 | Deterministic fault injection | `faults.FailAfter`, `FaultSequence` | A4 | exact one-based transitions, configured failure indices, call accounting | focused transition proof executed |
| ALG-064 | Read-only buffers/backend dispatch | `buffers.as_readonly_view`, `dispatch` | A4 | zero-copy aliasing, read-only enforcement, exact backend selection | focused aliasing/dispatch proof executed |
| ALG-065 | Provenance manifests | `provenance.*` | A4 | allowlisted environment, copied/frozen caller mappings, identifier/version domains | immutability and allowlist evidence executed |
| ALG-066 | URI construction/TCP reachability | `network.*` | A4 | IPv6 brackets, IDNA, user-info escaping, ports, finite timeout | historical timing proof; post-IDNA authority validation evidence in AR-07 |
| ALG-067 | Rsync mirror completion protocol | `sync.rsync_mirror` | A4 | source normalization, destructive-argument rejection, success-only completion marker | historical publication proof; invalid timeout preserves marker before rejection in AR-09 |
| ALG-068 | Benchmark artifact registry | `benchmark.artifacts.*` | A4 | checksum/tamper detection, regular-file identity, symlink rejection | symlink artifacts now rejected |
| ALG-069 | Checked benchmark result loading | `benchmark.safe_io.load_result_checked` | A4 | bounded read, required structure, finite samples/stats, integer/schema domains | loader now bounds actual bytes read and validates persisted fields |
| ALG-070 | Benchmark run-directory publication | `benchmark.run_directory.save_run_directory` | A4 | artifact-name collision handling, copied checksum validity, run metadata, rollback of files created by a failed publication | collision proof plus rollback regressions cover later-copy failure, pre-existing artifacts, and cleanup-error precedence; older unreferenced artifacts are not garbage-collected |
| ALG-071 | Linux perf integration | `benchmark.perf.*` | A4 | event/frequency domains, unavailable counters, non-finite parser values | invalid domains/non-finite counters hardened |
| ALG-072 | Benchmark worker protocol | `benchmark.worker.*` | A4 | module/interpreter/timeout domains, failure propagation, strict JSON, bounded capture | integrated bounded worker capture and redacted diagnostics passed on the composed tree |
| ALG-073 | Benchmark reporting/export/plot transforms | `benchmark.report/export/plot` | A4 | profile representation, CSV export, CPU-core transform, invalid metric rejection, real plot smoke | proof and isolated matplotlib smoke executed |
| ALG-074 | Benchmark overhead probe | `benchmark.overhead.measure_runner_overhead` | A4 | positive integer iterations, bool rejection, zero timer-resolution semantics | focused proof executed |
| ALG-075 | Optional Pydantic validation adapter | `ext.validation_pydantic.type_checked` | A4 | valid scalar behavior, strict-int differential parity, redacted validation errors | strict-mode differential proof executed; default Pydantic coercion remains intentional backend behavior |
| ALG-076 | Native 64-bit varint codec & zero-copy parsing | `binary.encode_uvarint`, `binary.ByteReader.read_uvarint`, `_accel.*` | A4 | 64-bit uint range `[0, 2^64-1]`, canonical MSB continuation, rejection of non-canonical redundant zero bytes and overflow, zero-copy buffer view, pure-Python fallback parity | historical 28-test packet; non-exact integer semantics and active/fallback verification in AR-10/11 |
| ALG-077 | Fast JSON-clean validation & allocation bypass | `serialization.to_jsonable`, `streaming.write_jsonl`, `_accel.is_json_clean` | A4 | depth bounding (`max_depth=100`), strict byte rejection, finite float bounds, chunked streaming I/O batching, pure-Python fallback | historical roundtrip packet; interpreter-independent native depth safety and active/fallback verification in AR-10/11 |
| ALG-078 | Adversarial chaos and stream/await fault injection | `faults.VirtualClock`, `faults.FaultyStream`, `faults.AwaitBoundaryChaos` | A4 | deterministic monotonic clock progression, partial read/write truncation, EIO/ENOSPC injection, cooperative await cancellation | 5 focused unit and contract tests executed |
| ALG-079 | SingleFlight producer resource ownership | `cache.SingleFlight.run` | A4 | shared producer lifetime, waiter cancellation, registry release after completion, rejected coroutine submission closure, eager hashability/callable validation | verified in `test_cache.py`, `test_resource_lifetime_audit.py` |
| ALG-080 | TOCTOU-safe regular file reading | `io.read_regular_bytes` | A4 | `O_NOFOLLOW` descriptor open, max size enforcement, pre- and post-read inode/device signature check | verified in `test_io.py` |
| ALG-081 | Strict JSON object decoding | `serialization.decode_json_object`, `load_json_object` | A4 | duplicate key rejection, non-finite float rejection, UTF-8 validity, max nesting depth bounding (default 64) | verified in `test_serialization.py` |
| ALG-082 | Summary statistics & outlier detection | `stats.SummaryStats`, `percentile`, `median_absolute_deviation`, `mad_outlier_indices`, `summarize` | A4 | linear interpolation percentiles, normal consistency scaling, MAD-based outlier detection, single-pass summary, bool rejection in percentiles | verified in `test_stats.py`, `test_v1_17_1_audit_regressions.py` |
| ALG-083 | Terminal presentation escaping | `formatting.escape_terminal`, `supports_color` | A4 | non-printable control escaping, `NO_COLOR` / `FORCE_COLOR` standards adherence | verified in `test_formatting.py` |
| ALG-084 | Polynomial state-set glob matching & filtered directory walk | `fs.match_path_glob`, `matches_any_glob`, `walk_files` | A4 | $O(N \times M)$ deterministic state-set transition, recursive `**` evaluation without exponential backtracking, sorted path traversal, early excluded directory subtree pruning | verified in `test_v1_16_capabilities.py` |
| ALG-085 | Online streaming accumulator & parallel variance merge | `stats.RunningStats` | A4 | $O(1)$ space, Welford one-pass mean and variance update, Chan parallel pairwise variance combination, monotonic min/max bounds, failure-atomic `extend` & finite overflow guards | verified in `test_v1_16_capabilities.py`, `test_v1_17_1_audit_regressions.py` |
| ALG-086 | Exact rational mass empirical cumulative distribution | `stats.ecdf`, `stats.ECDFPoint` | A4 | Exact step-function cumulative distribution, duplicate collation, exact integer frequency counting, bounded probabilities $[0.0, 1.0]$ | verified in `test_v1_16_capabilities.py` |
| ALG-087 | Multi-objective Pareto dominance & frontier filtering | `stats.pareto_dominates`, `stats.pareto_frontier`, `stats.ParetoObjective` | A4 | Component-wise weak dominance with strict superiority in at least one dimension, user-defined directional objectives (min/max), non-dominated set extraction, eager objective validation & bool coordinate rejection | verified in `test_v1_16_capabilities.py`, `test_v1_17_1_audit_regressions.py` |
| ALG-088 | Cross-process advisory file locking & optimistic CAS file snapshot | `fs.advisory_file_lock`, `io.FileSnapshot`, `io.read_file_snapshot`, `io.read_source_file`, `io.physical_lines` | A4 | Symlink rejection (`O_NOFOLLOW`), non-blocking/timed acquire, cross-platform locking, single-descriptor `O_NOFOLLOW` snapshot read, inode/mtime CAS verification before atomic replacement or no-op short-circuit | verified in `test_v1_16_capabilities.py`, `test_v1_17_1_audit_regressions.py` |
| ALG-089 | $O(N \log N)$ 2D Pareto sweep & sorted candidate pruning | `stats.pareto_frontier` | A4 | $O(N \log N)$ monotone running-minimum sweep for $D=2$, sorted non-dominated set pruning for $D \ge 3$, native C sweep acceleration (`_accel.fast_pareto_2d`) with pure-Python parity, exact sub-$10^{-15}$ scale equivalence with `pareto_dominates`, stable preservation of tie points | verified in `test_v1_17_capabilities.py`, `test_binary_accel.py`, `test_v1_17_1_audit_regressions.py` |
| ALG-090 | Depth-bounded directory walking & symlink cycle detection | `fs.walk_files` | A4 | Eager precondition validation before iteration, deterministic `visited_dirs` inode tracking on `follow_symlinks=True`, `max_depth` directory pruning | verified in `test_v1_17_capabilities.py`, `test_v1_17_1_audit_regressions.py` |
| ALG-091 | Stat-based directory tree fingerprinting | `fs.tree_fingerprint` | A4 | Allowed digest validation, length-prefixed relative POSIX paths, regular-file `lstat` verification, signed 64-bit nanosecond mtime encoding | verified in `test_v1_17_capabilities.py`, `test_v1_17_1_audit_regressions.py` |
| ALG-092 | Native C statistical vector acceleration | `native/_accel.c`, `stats.RunningStats.extend`, `stats.RunningStats.merge`, `stats.summarize`, `stats.pareto_frontier` | A4 | Zero-leak `Py_BuildValue` dict construction, overflow/OOM guards, exact `float`/`int` check with `Real` delegation to Python fallback, near-zero mean CV parity, native C RunningStats Chan merge and 2D Pareto sweep | verified in `verify_native.py`, `test_binary_accel.py`, `test_v1_17_1_audit_regressions.py` |
| ALG-093 | Native C multi-line newline scanning acceleration | `native/_accel.c`, `io.physical_lines` | A4 | Direct pointer scan over UTF-8 buffer (`\r\n|\r|\n`), single-pass slice creation via `PyUnicode_Substring`, zero regex engine/heap churn, 100% differential parity with pure-Python regex fallback | verified in `verify_native.py`, `test_binary_accel.py` |
| ALG-094 | Native C 64-bit zigzag codec & transactional batch varint buffer decoding | `binary.encode_zigzag`, `binary.decode_zigzag`, `binary.ByteReader.read_zigzag`, `binary.ByteReader.read_uvarints`, `binary.ByteReader.read_zigzags`, `_accel.*` | A4 | Signed 64-bit range $[-2^{63}, 2^{63}-1]$, zigzag mapping $(v \ll 1) \oplus (v \gg 63)$, transactional offset rollback on EOF or non-canonical/overflow malformed input, zero-copy buffer slicing, zero-leak list creation, exact differential parity between native C and reference pure-Python | verified in `verify_native.py`, `test_binary_accel.py` |



## A0 sweep result

The initial A0 backlog is cleared. Families ALG-058 through ALG-075 were
reviewed, given focused proof tests, and executed successfully in hosted
aggregate CI run `36382828055` on `f55c510e014cf0233fd18f279808d3e9b22caf4a`.

A green A4 execution level does not erase explicitly documented limitations.
The remaining gaps below record contracts that are intentionally narrower than
stronger recursive-depth, event-complete sampling, or backend-completeness
guarantees.

## Resolved findings

### FIND-001 — overflow-prone variance arithmetic

Resolved for ALG-002/003 by replacing hand-written squared-deviation variance
with `statistics.stdev` and adding extreme-finite regressions. Pairwise
subtraction and final interval representability are checked explicitly.

### FIND-002 — token bucket accepted non-finite values

Resolved for ALG-014. Rates, capacities, requests and timeout values now reject
NaN/infinity/bools before internal state can be poisoned.

### FIND-003 — benchmark numerical configuration under-validation

Resolved across ALG-015-020/041-043/046 for the reviewed paths. Calibration,
stability, comparison, regression-policy, history/trend and repetition domains
now fail explicitly on invalid numerical configuration.

### FIND-004 — retry/cache/resilience/deadline NaN semantics

Resolved for reviewed timing paths. Most importantly,
`eventually(timeout=NaN)` can no longer create a non-expiring NaN deadline. Resource budgets also validate injected clock readings, and retry backoff caps huge exponents without overflowing the intermediate.

### FIND-005 — canonical mapping-key collision

Resolved for ALG-032. Distinct Python mapping keys that normalize to the same
JSON string key now raise rather than silently overwriting one another, which
also protects structured-hash/cache-key semantics.

### FIND-006 — `safe_int` violated its documented integer-input contract

Resolved for ALG-037. Ordinary integer inputs no longer go through
`int(value, base)`, which previously rejected them and returned the fallback.

### FIND-007 — Linux proc-stat parser corrupted fields for spaced commands

Resolved for ALG-044/045. `/proc/<pid>/stat` is parsed using the parenthesized
command boundary rather than generic whitespace splitting.

### FIND-008 — project-root cache ignored anchor and injection intent

Resolved for ALG-047. A cached root is reused only for anchors within that root,
and a later request for `sys.path` injection is honored.

### FIND-009 — rooted open erased the final symlink before O_NOFOLLOW

Resolved for ALG-062. `open_path_under_base` previously used the resolved path
for the POSIX open, so a final in-base symlink had already disappeared before
`O_NOFOLLOW` could reject it. The containment check still resolves the target,
but the descriptor-relative open now preserves the caller's final component.

### FIND-010 — A0 parameter-domain coercion

Resolved across ALG-059-061/066/071-072/074. Formatting, identifier,
configuration, TCP, perf, worker, and overhead APIs now reject invalid bool,
non-finite, empty, or malformed parameter values before work starts.

### FIND-011 — checked benchmark loader trusted persisted numeric structure

Resolved for ALG-069. The loader now performs a bounded binary read and validates
sample finiteness, count/schema integer domains, statistics, system metadata, and
parameter structure before constructing the result.

### FIND-012 — performance artifacts followed symlinks

Resolved for ALG-068. Artifact registration and verification now reject symlinks
instead of treating a symlink to a regular file as the registered file identity.

### FIND-013 — lease/concurrency setup escaped cleanup scope

Resolved for ALG-022/056. Initial task creation now occurs inside the same
cleanup scope as steady-state execution, and the lease helper accepts the full
Awaitable contract rather than only coroutine objects.

### FIND-014 — JSONL accepted non-standard NaN/infinity constants

Resolved for ALG-023. Streaming JSON Lines now rejects non-standard numeric
constants on both encode and decode, matching the repository's strict JSON
semantics.

### FIND-015 — stdlib validator did not enforce documented PEP 604/container types

Resolved for ALG-051. The stdlib backend now handles PEP 604 unions, recursive
list/dict/tuple/set/frozenset element types, Literal, Annotated base types, and
Callable outer types. Backend-specific decorator options are rejected rather
than silently ignored.

### FIND-016 — SecureStore mutation and success audit could commit separately

Resolved for ALG-050. Individual and bulk secret mutations now couple successful
audit events to the same SQLite transaction. Bulk failures roll back all secret
changes and persist one post-rollback batch-denial event when possible.

### FIND-017 — content-store fanout ancestors could be symlinked

Resolved for ALG-054. Store roots and every digest fanout ancestor are checked
for symlinks before publication/access, preventing a malicious prefix directory
from redirecting a content path outside the intended store tree.

### FIND-018 — transactional directory could replace a dangling symlink target

Resolved for ALG-055. Publication treats both existing filesystem entries and
dangling symlinks as occupied targets, preserving the advertised no-overwrite
behavior.

### FIND-019 — subprocess output bound became a true streaming cap

Resolved for ALG-039 by integrating the newer `main` bounded-capture
implementation with the audit timing contracts. Overflow terminates the process
group promptly instead of buffering arbitrary output before checking the limit.
The combined behavior passed hosted run `36403271808`.

### FIND-020 — benchmark worker inherited bounded subprocess capture

Resolved for ALG-072. Benchmark workers now use the bounded subprocess path
while retaining strict JSON, finite timeout validation, and diagnostic
redaction. The combined worker/package proofs passed hosted run
`36403271808`.

### FIND-021 — process profile totals lost exited child counters

Resolved for ALG-045. Final CPU, I/O, fault, and context-switch totals no longer
use the maximum simultaneous aggregate snapshot. The profiler keeps a private
ledger keyed by Linux `(pid, start_time_ticks)` and retains the greatest observed
monotonic counter values for each process lifetime. Observed children therefore
remain represented after exit, while numeric PID reuse is treated as a distinct
lifetime. The public profile/sample schema is unchanged. Deterministic regressions
cover exited children and reused PIDs. Exact event-complete accounting remains
outside the sampled profiler contract under GAP-003.

### FIND-022 — failed run-directory publication left partial artifacts

Resolved for ALG-070. `save_run_directory` now records artifacts created by the
current call and removes them if a later copy, registration, or manifest write
fails. It removes newly created empty directories when possible while preserving
pre-existing files/directories. Cleanup failures are added as type-only exception
notes and do not replace the initiating error. `_copy_regular_source` applies the
same rule when cleanup of a partially copied target fails. Existing unreferenced
artifacts from earlier successful publications remain outside this rollback
contract.

### FIND-023 — durability failure semantics were under-specified in the registry

Resolved for ALG-055 without changing runtime behavior. Existing injected tests
prove both sides of the durability boundary: file `fsync` failure before replace
preserves the old target, while parent-directory `fsync` failure after replace
raises after the new target has become visible. The latter is a durability
uncertainty, not a claim of rollback atomicity.

### FIND-024 — content-store fallback could overwrite a cooperating winner

Resolved for ALG-054. All cooperating publishers now take a symlink-safe advisory
lock in the target fanout directory before checking or publishing a digest path.
The normal hard-link path and the hard-link-failure `os.replace` fallback share
that critical section. A deterministic two-writer regression forces fallback and
proves that the second writer waits, verifies the first writer's target, and does
not execute another replacement. The contract does not protect against unrelated
processes that deliberately ignore the advisory lock.

## Open limitations / proof gaps

### GAP-002 — recursive graph depth (Resolved)

Resolved for ALG-009 and ALG-011. `WorkflowDAG._topological_order`, cycle detection, and
`ProvenanceGraph` ancestor traversals were refactored from recursive implementations to
iterative stack-based algorithms. Deep graphs (>1,000 nodes) now execute safely without
hitting Python recursion limits.

### GAP-003 — process profiler observation is sampled, not event-complete

ALG-045 can miss descendants that fork and exit between snapshots. Reports
should be understood as sampled observations; exact accounting requires a
different OS mechanism.


### GAP-008 — SecureStore backend completeness

Current SecureStore transaction/policy/recovery regressions and existing AES
malformed salt/hex cases are recorded in AU-02 and AR-04. Fixed key/salt read
bounds (`max_bytes=4096`), early salt shape validation (length 16) before PBKDF2,
and fixed crypto envelope field length validation before variable payload decode
are complete and verified across 164 secure test cases. Remaining proof work
includes broader multiprocess schedules and platforms beyond SP-01 through SP-04.
RS-02 adds independent OpenSSL AES/PBKDF/component and bounded lifetime evidence;
RP-01 preserves those proofs alongside repaired authentication/recovery cases.
The optional Pydantic validation adapter itself is covered by ALG-075.

### GAP-010 — actual Windows/macOS execution

[Native platform tasks](../tasks/done/2026-10-08-platform-macos.md)
record native execution evidence. On macOS Darwin 25.6.0 arm64 on APFS:
`tests/test_core/test_platform_macos_contracts.py` passed all 11 tests with zero skips
(verifying `renamex_np` with `RENAME_EXCL` on APFS and private atomic writes/directory fsync).
`scripts/verify_native.py --mode all` compiled the native C extension with Apple clang and passed
all 134 native tests. Dual-interpreter platform verification (`scripts/verify_platform.py --platform macos`
across Python 3.11.16 and 3.12.15) verified filesystem (18 passed), secure-store (79 passed),
subprocess (34 passed), native platform (3 passed), fallback (103 passed, 31 expected exclusions),
and compiled-native (134 passed) with zero failures and zero unexpected skips on each runtime (`status=passed`).
Windows native host execution remains pending.

### 2026-10-08 resource/security repair follow-up

[RS-01 through RS-03](../tasks/done/2026-10-08-resource-security-audit.md)
reproduced six resource cleanup regressions, four SecureStore authentication/
recovery regressions and two native/reference depth-budget parity cases before
source repair. The user authorized [RP-01 through RP-03](../tasks/done/2026-10-08-resource-security-repairs.md).

- ALG-025/056/079: rejected consumed/generated coroutines close before ownership
  publication; owned scheduler children drain through repeated cancellation,
  retaining initiating failures and cooperative descriptor cleanup. Positive
  weakref/cache/task/fd checks remain strict. Focused proof: 101 passes plus seven
  subtests per supported Python version.
- ALG-050: guarded mutations authenticate current policy and numeric generation
  inside SQLite write exclusion; raw-writer interleavings are tested for owned
  and joined transactions. Missing material cannot initialize a database with
  prior metadata/secrets/audit history; format-invalid primary file keys do not
  hide independently valid pending recovery. Unsafe-file errors still propagate.
  Focused proof: 160 secure tests pass per version. This does not authenticate a
  whole old snapshot's freshness or promise arbitrary concurrent hostile-root safety.
- ALG-077: Python depth rejection precedes acceleration, and only the native
  optimization budget is capped at 129, beyond its existing depth128 fallback
  boundary. Caller recursion budgets and reference values/errors remain intact.
  Both native matrices pass 91 tests; fallback passes 60 with 31 exact native-only
  exclusions. Finite C buffer/refcount/weakref/allocation probes found no additional
  leak; they do not prove all allocations or arbitrarily long workloads safe.

Coordinator integration passed all six canonical gates. Main Python 3.11 had
1,440 passes/38 skips; final Python 3.12 had 1,444 passes/38 skips. Four final
verifier exclusion regressions were separately executed on both runtimes (41
verifier cases total); final lint and typing passed. Stable-source evidence
records 18 filesystem/75 secure-store/34 subprocess/60 fallback/91 compiled-native
passes per version, with 31 exact native-only fallback exclusions and zero other
gaps. See the completed parent for JSON paths and executable fingerprint. Fixed-format key/salt read budgets and
early fixed-field crypto admission remain documented follow-ups under GAP-008;
arbitrary valid payload limits remain caller-owned. Actual Windows/macOS evidence
is pending. Historical A4 rows are not blanket-promoted by these focused packets.

## Completion rule

The long-horizon repository-wide algorithm audit is complete only when:

1. no A0 family remains without either an A1 proof packet or an explicitly
   accepted exclusion;
2. every A1/A2 proof gap is resolved or documented as a deliberate limitation;
3. high-risk numerical, graph, binary, concurrency and state-machine families
   reach A4;
4. every discovered correctness defect has a regression test;
5. the canonical aggregate verifier passes on the audited code revision;
6. this registry is updated with the final audited commit and execution evidence.

## Merge reconciliation — 2026-10-11

The local audit branch is being integrated with main@b105e26. Main retains
its newer process_imap API, style/docstring changes, cumulative process lifetime
accounting, run-directory rollback and cooperating content-store publication
locking. Audit authentication, recovery, cancellation and native parity repairs
and their strict regressions are retained. Older GAP-004/005/006 descriptions
from the audit branch do not reopen guarantees already reconciled on main.
Native-platform execution is numbered GAP-010 to avoid conflating it with the
2026-10-09 observed-process-lifetime GAP-009 record. Historical proof counts
remain evidence for their original trees; this merge needs fresh integration
verification before commit. That verification completed successfully; see the
[merge record](../tasks/done/2026-10-11-main-audit-merge.md) for corrected
publication schedules, full-suite/backend counts and exact rerun provenance.
Serialized cooperating CAS publication preserves the winning inode on both
paths; raw noncooperating replacement remains a reader snapshot risk. No actual
Windows/macOS or hosted-CI claim is added.


## Remote branch follow-up — 2026-10-11

Scoped review starts at `fix/audit-bugs-20261011@672bfb1`.
The [execution record](2026-10-11-comprehensive/local-verification.md) and
[task hierarchy](../tasks/done/2026-10-11-remote-audit-repairs.md) retain
baseline failures, independent finite probes and compatibility decisions.

- ALG-012/076: supported integer subclasses keep reference arithmetic/comparison
  semantics; booleans and nonintegers fail explicitly. Actual compiled and forced
  fallback execution remains required.
- ALG-025: clearing advances generation; older producers can finish for existing
  callers but cannot publish into the new generation. Pending calls require one
  live event loop; no cross-thread event-loop safety claim is made.
- ALG-032: supported normalized JSON set elements are sorted by canonical JSON
  keys, independent of mapping insertion order. Unsupported passthrough leaves
  are still rejected by the actual encoder; no arbitrary-object canonicality claim.
- ALG-033: traversal and file-opening errors propagate instead of returning a
  partial directory fingerprint. Links are excluded; explicitly supplied root
  aliases resolve as before. There is no atomic filesystem snapshot guarantee.
- ALG-066/067: owned synchronization metadata is hidden from source payloads
  and protected from deletion; rule reset/external rule sources that can erase
  those protections are rejected before target or marker mutation. Real local
  rsync and bounded spawn-process lock/crash schedules are required evidence.
- ALG-048: containers and copyable leaves are isolated; leaves whose copy fails
  retain identity under the existing tested compatibility contract.
- Process mapping: options validate before source consumption; automatic worker
  count is limited by observed finite work; arbitrary integer thresholds do not
  overflow platform-sized slice arguments. Configured lookahead and window
  budgets bound submission; they are not unconditional memory/deadline limits.
  Callable preflight uses the executor encoder and preserves registered reducers;
  exception-only imports do not enable any deserialization API. Existing strict
  security-import guards remain unchanged.

The frozen-source canonical local gate passes all six checks on input SHA256
`bd23ab31df2a8fd7d15954cd61c79e7e6693775a189a8f398928daa4fc789cbe`. Scoped repaired/proven contracts have local A4 integration
evidence within the linked packet; broader family and native-host limitations
remain as recorded. Historical A4 evidence alone did not certify this branch.


## Round-five remote verification — 2026-10-11

[The round-five record](2026-10-11-comprehensive/round-5-static-followup.md)
verifies `d94adfe` plus local style, proof and contract-documentation corrections.
ALG-025 synchronous clear now prevents earlier-generation producers from
publishing; existing callers keep their return/error outcome. Independent
concurrent misses remain permitted and run outside the cache bookkeeping lock.
ALG-031 is explicitly single-owner or externally synchronized; deadline checks
are cooperative and do not replace body exceptions with expiry failures.

Independent before/after and finite lifecycle proofs plus all six canonical
local gates pass (1716 tests per interpreter, actual native 91 each). Scoped
contracts have local A4 evidence on input SHA256 `f7615473b8c32f494e89fc1f28ede57f138d1cf9c56f2a224d8d41c095a68f80`; this does not
certify unexecuted hosts or invent budget thread safety. Existing family-wide
levels and broader proof gaps remain as recorded.


## Offline rounds 6–9 — 2026-10-12

[Local execution](2026-10-11-comprehensive/2026-10-12-offline-verification.md)
starts from `af0366f`. Scoped A3 packets establish iterative standard-container
traversal with preserved shallow/original oracles, cycle/value order, Result
variant integrity including None, finite cleanup timeout domains and cancellation,
and ALG-013 invalid-bound rejection before source consumption. ALG-029 polling
and handler/environment ownership are explicitly cooperative/caller-controlled.
Full interpreter/native suites and offline static/docs/artifact variants pass.
No canonical A4 promotion is claimed from reused cached dependencies or
unexecuted Windows/macOS hosts. Input SHA256: `b912b51a45747a6325e2cf930e27948696360e989c0ce9cb8cabc664c59d91fb`.


## Deep security & algorithm audit — 2026-10-17 (v1.17.1)

Post-v1.17.0 deep audit of `native/src/_accel.c`, `stats.py`, `io.py`,
`plugins.py`, and `fs.py`:

- **ALG-092 (`native/src/_accel.c`):** Eliminated 9 `PyObject` reference leaks per
  `py_fast_summary` call by constructing the return dictionary via
  `Py_BuildValue("{s:n,s:d,...,s:N,s:N}")`; added allocation overflow and OOM
  guards; aligned `coefficient_of_variation` near-zero mean threshold
  (`fabs(mean) > 1e-15`) with the pure-Python fallback; restricted native fast
  paths to exact `int`/`float` items and finite Welford intermediates so custom
  `Real` types (such as `Fraction`) and overflow edge cases delegate cleanly to
  the Python fallback.
- **ALG-087 / ALG-089 (`stats.pareto_frontier`, `stats.pareto_dominates`):**
  Replaced `math.isclose(..., abs_tol=1e-15)` in the 1D and 2D sweep paths with
  sorted-order exact comparisons (`<=`), restoring 100% oracle equivalence with
  `pareto_dominates` at sub-$10^{-15}$ coordinate scales. Enforced eager
  objective validation before empty-`items` short-circuiting and rejected
  boolean coordinates.
- **ALG-082 / ALG-085 (`stats.RunningStats`, `stats.summarize`):** Made
  `RunningStats.extend` failure-atomic across pure-Python/generator inputs via
  staged copy commit, added finite-float overflow guards (`OverflowError`) to
  `update`/`extend`/`merge`, and rejected booleans in `summarize(..., percentiles=...)`.
- **ALG-088 (`io.read_file_snapshot`, `io.FileSnapshot.write_if_unchanged`):**
  Unified `read_file_snapshot(max_bytes=...)` into the single `O_NOFOLLOW` +
  `fstat` descriptor read loop (eliminating the split `read_regular_bytes` +
  separate `lstat()` TOCTOU window) and verified on-disk `lstat()` identity
  before the no-op `payload == self.raw` short-circuit.
- **ALG-090 / ALG-091 (`fs.walk_files`, `fs.tree_fingerprint`, `fs.advisory_file_lock`) & `plugins.py`:**
  Made `walk_files` validate arguments eagerly at call time; hardened
  `tree_fingerprint` with `SUPPORTED_ALGOS` validation, `lstat()` regular-file
  checks, length-prefixed path framing, and signed 64-bit `st_mtime_ns`
  encoding; hardened `advisory_file_lock` to translate `ELOOP` on `O_NOFOLLOW`
  open to `ValueError` and bound retry sleep to the remaining timeout; hardened
  `GunzFileFinder.find_spec` and `load_module_from_path` to inspect `lstat()`
  before `.resolve()` so symlinked plugins or directories are rejected.


## Foundational utilities algorithm audit — 2026-10-17 (v1.17.3)

Promotion of foundational utility algorithms to **A4** following comprehensive domain,
boundary, and adversarial test coverage:

- **ALG-013 (`structures.retain_priority_and_recent`):** Validated stable ordering,
  priority retention, zero and None recent limits, single-pass predicate evaluation,
  and explicit rejection of negative and boolean limits in `test_structures_retention.py`.
- **ALG-028 (`time_utils.monotonic_deadline`, `remaining`, `expired`):** Validated
  finite non-negative monotonic deadlines, non-negative remaining time, expired
  predicate on elapsed deadlines, and rejection of negative/boolean/non-finite timing
  in `test_foundation_more.py`.
- **ALG-029 (`testing.eventually`, `eventually_async`):** Validated poll termination,
  finite interval and timeout positivity, exception trapping, and parity between sync
  and async loop polling in `test_foundation_more.py` and `test_acquisition_context.py`.
- **ALG-030 (`testkit.ManualClock`, `fuzz_integers`):** Validated monotonic advance,
  zero advance no-op, negative/non-finite rejection, float overflow guards, integer
  generator range and seed determinism, and domain validation in `test_m14_m15.py` and
  `test_property_generators.py`.
- **ALG-031 (`limits.Limits`, `ResourceBudget`):** Validated monotonic byte/item/depth
  consumption, non-negative integer domains, finite deadlines, injected monotonic clocks,
  and NaN-clock deadline poisoning defenses in `test_shared_foundation.py` and
  `test_round5_cache_budget_contracts.py`.
- **ALG-032 (`serialization.to_jsonable`, `canonical_json`):** Validated deterministic
  sorted mappings and sets, JSON compatibility, key collision freedom, cycle and depth
  guards, and C acceleration differential parity in `test_serialization.py` and
  `test_parser_native_resource_audit.py`.
- **ALG-033 (`hashing.*`):** Validated deterministic SHA-256 digests, sorted directory
  manifests, symlink exclusion, bounded chunk reads, and collision rejection in
  `test_hashing_structured.py` and `test_property_generators.py`.
- **ALG-034 (`iteration.chunked`, `batched`, `flatten`):** Validated lazy evaluation,
  exact and partial grouping, tuple immutability vs list mutability, cycle rejection,
  and depth/nesting bounds in `test_iteration.py`.
- **ALG-035 (`structures.RingBuffer`, `top_k`, `stable_unique`):** Validated capacity
  invariants, FIFO oldest eviction, heap-bounded top-k selection, first-seen unique order,
  and domain boundaries in `test_structures_retention.py` and `test_m8_m10.py`.
- **ALG-036 (`redaction.redact`, `redact_dict`):** Validated secret-context propagation,
  non-mutation of original structures, reveal-count bounds, pattern matching, and
  non-mapping pass-through in `test_redaction.py` and `test_property_generators.py`.
- **ALG-037 (`parsing.safe_int`, `safe_float`, `safe_bool`, `parse_bool`):** Validated
  strings, bytes, bytearrays, and ordinary integers, base handling, bounds fallbacks,
  boolean non-coercion, whitespace stripping, and overflow handling in `test_parsing.py`.
- **ALG-038 (`async_utils.with_timeout`):** Validated None timeout bypass, finite
  non-negative timeouts, cancellation propagation, and TimeoutError semantics in
  `test_foundation_more.py`.


## Wave 5–7 & Phase 1 Hardening Algorithm Inventory — 2026-11-18 (A3)

Inventory and focused adversarial verification of algorithmic families introduced in
Waves 5–7 and hardened in Phase 1. Evidence level is **A3** (unit + adversarial
regression tests executed via `python3 scripts/run_tests.py`; full Ruff/mypy/Sphinx
aggregate gate not claimed on this environment):

- **ALG-093 (`probabilistic.HyperLogLog`, `CountMinSketch`, `CountingBloomFilter`, `MinHash`):**
  Precision $p \in [4, 16]$ ($m = 2^p$ registers), type-tagged `_encode_item` hashing
  preventing cross-type collisions (`1` vs `"1"`), exact `w == 0` rank (`64 - p + 1`),
  non-negative sketch counts, and arbitrary-precision counters avoiding 8-bit saturation
  corruption in `tests/test_core/algorithms/test_probabilistic.py` and
  `tests/test_core/test_phase1_hardening_regressions.py`.
- **ALG-094 (`intervals.Interval`, `IntervalTree`):** Half-open $[start, end)$ intervals
  rejecting boolean and `NaN` endpoints; direct tree traversal in `find_containing`
  without epsilon-addition precision loss on large Unix timestamps in
  `tests/test_core/algorithms/test_intervals_bitset.py` and
  `tests/test_core/test_phase1_hardening_regressions.py`.
- **ALG-095 (`bitset.BitSet`):** Arbitrary-length 64-bit limb storage, $O(n/64)$ bitwise
  algebra (`&`, `|`, `^`, `~`) masking unused trailing bits, `popcount()`, byte
  round-trips, and value equality (`__eq__`) in
  `tests/test_core/algorithms/test_intervals_bitset.py` and
  `tests/test_core/test_phase1_hardening_regressions.py`.
- **ALG-096 (`graph.dijkstra`, `strongly_connected_components`, `minimum_spanning_tree`, `is_bipartite`, `eulerian_path`):**
  Finite non-negative edge weight validation (rejecting `bool`/`NaN`/`inf`/negative) in
  Dijkstra, Tarjan's $O(V + E)$ SCC, Kruskal's Union-Find MST, and 2-coloring BFS in
  `tests/test_core/algorithms/test_graph.py` and
  `tests/test_core/test_phase1_hardening_regressions.py`.
- **ALG-097 (`dag.topological_sort`, `critical_path`, `transitive_reduction`, `parallel_levels`):**
  Deterministic topological ordering independent of `PYTHONHASHSEED`, cycle rejection
  (`CycleError`), and finite numeric node-weight validation in `critical_path` in
  `tests/test_core/algorithms/test_dag_ext.py` and
  `tests/test_core/test_phase1_hardening_regressions.py`.
- **ALG-098 (`trie.Trie`, `trees.TreeNode`, `lowest_common_ancestor`):** Prefix tree
  insertion/search/deletion with dead-branch pruning and $O(h)$ identity-hashed LCA on
  n-ary trees in `tests/test_core/algorithms/test_trie.py` and
  `tests/test_core/algorithms/test_trees.py`.
- **ALG-099 (`diff.deep_diff`, `patch_dict`, `invert_diff`):** Recursive mapping/sequence
  diffing distinguishing `bool` from `int`, reverse-index list deletion during patching,
  and invertible patches in `tests/test_core/data_structures/test_diff_patching.py` and
  `tests/test_core/test_phase1_hardening_regressions.py`.
- **ALG-100 (`compression.decompress_bounded`, `decompress_stream`, `detect_compression_format`):**
  Magic-byte format detection, incremental chunked decompression enforcing `max_bytes`
  (including `max_bytes=0`) without full-stream buffering in
  `tests/test_core/fs_io/test_compression.py` and
  `tests/test_core/test_phase1_hardening_regressions.py`.
- **ALG-101 (`hashing.murmurhash3_32`, `fnv1a_32`, `fnv1a_64`, `RollingHash`, `MerkleTree`):**
  $O(1)$ sliding polynomial rolling hash and Merkle inclusion proof verification in
  `tests/test_core/fs_io/test_hashing_rolling_merkle.py`.
- **ALG-102 (`text.levenshtein_distance`, `damerau_levenshtein_distance`, `jaro_winkler_similarity`, `hamming_distance`):**
  Bounded edit-distance metrics in `tests/test_core/text_formatting/test_text_metrics.py`.
- **ALG-103 (`rate_limit.LeakyBucket`, `SlidingWindowLog`, `BurstTokenBucket`, `cache.FIFOCache`, `LFUCache`, `TTLCache`):**
  Finite non-boolean bounds validation, $O(1)$ LFU frequency buckets, and TTL eviction in
  `tests/test_core/resilience/test_rate_limit_ext.py`,
  `tests/test_core/resilience/test_cache_and_benchmarks.py`, and
  `tests/test_core/test_phase1_hardening_regressions.py`.
- **ALG-104 (`async_utils.async_first_completed`, `AsyncBarrier`, `AsyncPeriodicTask`):**
  Deterministic sibling task cancellation/draining, cancellation-safe reusable barrier
  generations, and observable periodic error reporting in
  `tests/test_core/async_concurrency/test_async_flow.py` and
  `tests/test_core/test_phase1_hardening_regressions.py`.
- **ALG-105 (`intervals.IntervalTree` AVL, `merge_overlapping`, `interval_gaps`, `subtract_interval`):**
  Self-balancing AVL rotations preserving $O(\log n + k)$ interval queries across ordered
  insertions/deletions in `tests/test_core/algorithms/test_graph_and_interval_algorithms.py`.
- **ALG-106 (`graph.astar_search`, `bellman_ford`, `floyd_warshall`, `graph_diameter`):**
  Non-negative heuristic A*, negative-edge/negative-cycle-detecting Bellman-Ford, all-pairs
  Floyd-Warshall, and `connected_only` diameter bounds in
  `tests/test_core/algorithms/test_graph_and_interval_algorithms.py` and
  `tests/test_core/algorithms/test_hashing_probabilistic_native.py`.
- **ALG-107 (`dag.transitive_reduction`, `topological_sort(..., key=...)`):**
  $O(V \cdot E)$ bitmask reachability DP for transitive reduction and heap-ordered
  priority topological sort in
  `tests/test_core/algorithms/test_graph_and_interval_algorithms.py` and
  `tests/test_core/algorithms/test_hashing_probabilistic_native.py`.
- **ALG-108 (`probabilistic.CountMinSketch`, `HyperLogLog`, `MinHash.merge`, `MinHashLSH`):**
  Conservative sketch update + PAC error-bound sizing, HLL binary round-trip/LUT/Jaccard,
  and banded MinHash LSH in `tests/test_core/algorithms/test_graph_and_interval_algorithms.py`,
  `tests/test_core/data_structures/test_structures_and_lsh.py`, and
  `tests/test_core/algorithms/test_hashing_probabilistic_native.py`.
- **ALG-109 (`hashing.MerkleTree` RFC 6962, `text.levenshtein_distance` banded, `diff.to_json_patch`/`apply_json_patch`):**
  Domain-separated `0x00`/`0x01` Merkle hashing against second-preimage attacks, banded
  $O(\min(m, n))$ edit distance, and RFC 6902 patch round-trips in
  `tests/test_core/fs_io/test_security_and_tar_guards.py`,
  `tests/test_core/text_formatting/test_formatting_text_streaming.py`, and
  `tests/test_core/fs_io/test_fuzz_and_fault_injection.py`.


## Notebook glossary mathematics protection (2026-12-01)

- Contract: [task and proof packet](../tasks/done/2026-12-01-glossary-mathematics.md).
- Algorithm: `notebook_assets._markdown_math_spans` and `autolink_terms`.
- Level: A3. All 36 notebook tests and scoped Ruff pass. The broader synchronous run has 27 failures also reproduced with the original helper. Aggregate verification remains open; no A4 claim.
- Oracles: literal mathematical strings; independent expected prose-link counts; unchanged dry-run bytes, notebook code/output dictionaries and repeated-run bytes.
- Tests: `tests/test_notebook/test_glossary_math.py` covers Markdown/notebooks, single/double dollar and backslash delimiters, multiline/unclosed notation, escaped currency, code fences/inline code, Unicode offsets, existing links, first-only/all-mention selection and notebook-cell boundaries.
- Limits: conservative delimiter recognition, not a full Markdown/TeX parser. An unmatched opener suppresses further links in that block. Existing source serialization behavior is unchanged.

## Explicit release-root isolation (2026-12-01)

- Contract: release Git operations require metadata at the explicit working-tree
  root. A source folder nested inside another checkout must not inherit tags.
- Evidence: `tests/test_core/test_release_tooling.py::test_nested_metadata_does_not_inherit_parent_tags`,
  existing release workflow checks and the synchronous suite passed.
- Level: A3. Full asynchronous, typing, packaging and cross-version gates remain
  open. See [report](../analysis/notebook-library-checks.md).
