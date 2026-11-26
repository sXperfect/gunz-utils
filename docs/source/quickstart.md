# Quickstart

**Gunz Utils** provides reusable, domain-neutral Python primitives shared across
Gunz projects. The core package has no runtime dependencies.

## Collections and iteration

```python
from gunz_utils import chunked, deep_get

batches = list(chunked(range(5), n=2))
value = deep_get({"job": {"retries": 3}}, "job.retries")
```

## Deterministic hashing and serialization

```python
from gunz_utils import canonical_json, content_hash

payload = {"name": "example", "enabled": True}
encoded = canonical_json(payload)
digest = content_hash(encoded)
```

## Safe paths and redaction

```python
from gunz_utils import redact_dict, safe_path_join
from gunz_utils.redaction import redact_text

path = safe_path_join("/srv/data", "reports", "latest.json")
safe_log = redact_dict({"user": "alice", "password": "secret"})
safe_line = redact_text("Authorization: Bearer top-secret-token")
```

## Streaming, resilience, and data structures

```python
from gunz_utils.cache import WeightedLRUCache
from gunz_utils.intervals import IntervalTree
from gunz_utils.streaming import stream_batch, stream_merge_sorted
```

## Concurrency and retries

```python
from gunz_utils import async_retry, gather_limited

# See the API reference for policies, limits, and error handling.
```

## Optional integrations

Optional dependencies are loaded lazily:

```python
from gunz_utils import SecureStore, resolve_project_root, setup_logging, type_checked
```

Install the corresponding extras before using these symbols. See
[Installation](installation.md) for the extras matrix.

For a trusted legacy SecureStore whose records predate authenticated metadata,
use `store.unlock(passphrase, allow_legacy=True)` and then
`store.migrate_records()` once. Omit `passphrase` for file-key stores. Ordinary
unlock automatically upgrades older stores that already have strict envelope
metadata. Missing or inconsistent modern policy metadata raises an integrity
error, including when legacy migration is requested. Only opt in for a trusted
legacy database; authenticated snapshot rollback requires external freshness
state. Normal reads and key rotation preserve the authenticated format policy.

## Benchmarking

```python
from gunz_utils.benchmark import benchmark

result = benchmark(sum, range(10_000), warmup=3, iterations=20)
print(result.stats.mean, result.stats.p95)
```

The benchmark package also provides process profiling, comparison, regression
gates, history, reporting, artifact verification, and optional plotting.

For the complete surface, continue with the [API reference](api.rst) and
[Core concepts](concepts.md).
