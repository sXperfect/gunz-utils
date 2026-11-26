"""Adversarial regression tests for Phase 1 security and correctness hardening."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import asyncio
import io
import sys
import tempfile
from pathlib import Path

# =============================================================================
# THIRD-PARTY IMPORTS
# =============================================================================
import pytest

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.async_utils import (
    AsyncBarrier,
    AsyncPeriodicTask,
    async_first_completed,
)
from gunz_utils.bitset import BitSet
from gunz_utils.cache import TTLCache
from gunz_utils.cli_utils import SimpleArgParser
from gunz_utils.coercion import CoercionError, coerce_bool, coerce_datetime, coerce_type
from gunz_utils.compression import (
    DecompressionLimitExceeded,
    compress_gzip,
    compress_zlib,
    decompress_bounded,
    decompress_gzip,
    decompress_stream,
    decompress_zlib,
)
from gunz_utils.dag import critical_path, topological_sort
from gunz_utils.diff import deep_diff, patch_dict
from gunz_utils.events import throttle
from gunz_utils.fs import copy_file_atomic
from gunz_utils.graph import dijkstra
from gunz_utils.intervals import Interval, IntervalTree
from gunz_utils.memory import MemoryChunkPool
from gunz_utils.probabilistic import CountingBloomFilter, HyperLogLog
from gunz_utils.rate_limit import BurstTokenBucket, SlidingWindowLog, rate_limited
from gunz_utils.streaming import AsyncDelimitedReader, AsyncStreamBuffer
from gunz_utils.subprocess import stream_command_output
from gunz_utils.tokenizer import RegexTokenizer, TokenizerError


def test_compression_zero_bound_and_streaming_limit():
    gz = compress_gzip(b"hello")
    zl = compress_zlib(b"hello")

    with pytest.raises(DecompressionLimitExceeded):
        decompress_gzip(gz, max_bytes=0)
    with pytest.raises(DecompressionLimitExceeded):
        decompress_zlib(zl, max_bytes=0)
    with pytest.raises(DecompressionLimitExceeded):
        decompress_bounded(gz, max_output_bytes=4)

    big_gz = compress_gzip(b"A" * 200_000)
    out = io.BytesIO()
    with pytest.raises(DecompressionLimitExceeded):
        decompress_stream(io.BytesIO(big_gz), out, max_bytes=1024)
    assert len(out.getvalue()) <= 1024

    ok_out = io.BytesIO()
    written = decompress_stream(io.BytesIO(gz), ok_out, max_bytes=5)
    assert written == 5
    assert ok_out.getvalue() == b"hello"


@pytest.mark.asyncio
async def test_async_delimited_reader_enforces_max_bytes_on_single_chunk():
    buf = AsyncStreamBuffer()
    await buf.write(b"0123456789\n")
    buf.write_eof()
    reader = AsyncDelimitedReader(buf)
    with pytest.raises(ValueError, match="max_bytes"):
        await reader.read_until(b"\n", max_bytes=5)


def test_copy_file_atomic_rejects_symlink_destination():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        src = root / "src.txt"
        victim = root / "victim.txt"
        link = root / "link.txt"
        src.write_text("new-data", encoding="utf-8")
        victim.write_text("original", encoding="utf-8")
        link.symlink_to(victim)

        with pytest.raises(ValueError, match="symlink"):
            copy_file_atomic(src, link)
        assert victim.read_text(encoding="utf-8") == "original"


def test_memory_chunk_pool_zeroes_released_chunks():
    pool = MemoryChunkPool(chunk_size=16, max_chunks=2)
    chunk = pool.acquire()
    chunk[:6] = b"SECRET"
    pool.release(chunk)
    reused = pool.acquire()
    assert bytes(reused) == b"\x00" * 16


def test_stream_command_output_cleanup_on_early_break():
    cmd = [
        sys.executable,
        "-c",
        "import time; print('line1', flush=True); time.sleep(10)",
    ]
    gen = stream_command_output(cmd)
    ts, tag, line = next(gen)
    assert tag == "stdout"
    assert line.strip() == "line1"
    assert ts > 0
    gen.close()


def test_regex_tokenizer_rejects_zero_width_match():
    lexer = RegexTokenizer().add_rule("ZERO", r"a*")
    with pytest.raises(TokenizerError, match="zero-width"):
        list(lexer.tokenize("bbb"))


@pytest.mark.asyncio
async def test_async_first_completed_and_barrier_and_periodic():
    cancelled_cleaned = False

    async def slow():
        nonlocal cancelled_cleaned
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            cancelled_cleaned = True
            raise

    async def fast():
        await asyncio.sleep(0.01)
        return "done"

    res = await async_first_completed(slow(), fast())
    assert res == "done"
    assert cancelled_cleaned

    barrier = AsyncBarrier(parties=2)
    waiter1 = asyncio.create_task(barrier.wait())
    await asyncio.sleep(0.01)
    waiter1.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiter1

    #? Barrier must still require 2 active parties, not 1
    results = await asyncio.gather(barrier.wait(), barrier.wait())
    assert sorted(results) == [0, 1]

    errors: list[Exception] = []

    async def failing_tick():
        raise RuntimeError("tick-boom")

    task = AsyncPeriodicTask(failing_tick, interval=0.02, on_error=errors.append)
    task.start()
    await asyncio.sleep(0.03)
    await task.stop_and_wait()
    assert errors and isinstance(task.last_error, RuntimeError)


def test_events_throttle_first_call_and_error_handling():
    calls = 0

    @throttle(10.0)
    def flaky(
        should_fail: bool,
    ) -> int:
        nonlocal calls
        calls += 1
        if should_fail:
            raise RuntimeError("fail")
        return calls

    with pytest.raises(RuntimeError):
        flaky(True)
    #? Failure must not burn the throttle window
    assert flaky(False) == 2
    assert flaky(False) == 2


def test_diff_patch_list_shrink_and_bool_int_distinction():
    a = {"items": [1, 2, 3, 4], "flag": 1}
    b = {"items": [1, 5], "flag": True}
    diffs = deep_diff(a, b)
    patched = patch_dict(a, diffs)
    assert patched == b
    assert type(patched["flag"]) is bool


def test_interval_tree_unix_timestamp_and_nan_rejection():
    with pytest.raises(ValueError, match="NaN"):
        Interval(float("nan"), 1.0)

    ts = 1_700_000_000.0
    tree = IntervalTree[str]()
    tree.insert(Interval(ts, ts + 10.0, "exact_start"))
    found = tree.find_containing(ts)
    assert [iv.data for iv in found] == ["exact_start"]


def test_cli_flag_explicit_false_and_coercion_bool_guards():
    parser = SimpleArgParser()
    parser.add_flag("verbose", default=False)
    assert parser.parse_args(["--verbose=false"])["verbose"] is False
    assert parser.parse_args(["--verbose=true"])["verbose"] is True

    with pytest.raises(CoercionError):
        coerce_type(True, int)
    with pytest.raises(CoercionError):
        coerce_bool(float("nan"))
    with pytest.raises(CoercionError):
        coerce_datetime(True)


def test_numeric_and_domain_validation_hardening():
    with pytest.raises(ValueError):
        critical_path({"A": ["B"], "B": []}, {"A": float("nan"), "B": 1.0})
    with pytest.raises(ValueError):
        dijkstra({"A": {"B": float("nan")}, "B": {}}, "A")
    with pytest.raises(ValueError):
        TTLCache(2, float("nan"))
    with pytest.raises(ValueError):
        BurstTokenBucket(rate=True, base_capacity=1.0, peak_capacity=2.0)  # type: ignore[arg-type]

    @rate_limited(SlidingWindowLog(5, 1.0))
    def documented_fn() -> int:
        """Keep metadata."""
        return 7

    assert documented_fn.__name__ == "documented_fn"
    assert documented_fn.__doc__ == "Keep metadata."

    b1 = BitSet(10)
    b2 = BitSet(10)
    b1.set(3)
    b2.set(3)
    assert b1 == b2
    assert "BitSet(" in repr(b1)

    hll = HyperLogLog(p=4)
    hll.add(1)
    hll.add("1")
    assert hll.cardinality() >= 1

    cbf = CountingBloomFilter(capacity=100, error_rate=0.01)
    for _ in range(260):
        cbf.add("hot")
    assert cbf.remove("hot")
    assert "hot" in cbf

    #? Topological sort determinism
    assert topological_sort({"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []}) == [
        "A",
        "C",
        "B",
        "D",
    ]
