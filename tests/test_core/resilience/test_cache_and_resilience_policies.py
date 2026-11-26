"""Tests for Wave 8 Sub-Wave 4: Caching, Rate Limiting & Resilience (#31-#40)."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import asyncio

# =============================================================================
# THIRD-PARTY IMPORTS
# =============================================================================
import pytest

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.cache import FIFOCache, LFUCache, TTLCache, WeightedLRUCache
from gunz_utils.leases import FencingTokenIssuer
from gunz_utils.rate_limit import LeakyBucket, SlidingWindowLog, TokenBucketGroup
from gunz_utils.resilience import AdaptiveConcurrencyLimiter, HedgedExecutor


def test_caches_extended_operations_and_weighted_lru():
    evicted: list[tuple[str, int]] = []
    now = [100.0]
    ttl = TTLCache(
        2, 5.0, clock=lambda: now[0], on_evict=lambda k, v: evicted.append((k, v))
    )
    assert ttl.get_or_set("a", lambda: 1) == 1
    assert ttl.peek("a") == 1
    assert ttl.metrics.hits == 0  #? peek doesn't touch metrics
    now[0] = 106.0
    assert ttl.get("a") is None
    assert evicted == [("a", 1)]

    lfu = LFUCache(2, on_evict=lambda k, v: evicted.append((k, v)))
    lfu.put("x", 10)
    assert lfu.pop("x") == 10
    assert lfu.delete("missing") is False

    fifo = FIFOCache(2)
    fifo.put("k", 99)
    assert fifo.items() == [("k", 99)]
    assert fifo.delete("k") is True

    weighted = WeightedLRUCache(max_weight=10)
    weighted.put("a", b"12345")
    weighted.put("b", b"67890")
    assert weighted.current_weight == 10
    weighted.get("a")  #? touch a so b is LRU
    weighted.put("c", b"123")
    assert weighted.get("b") is None
    assert weighted.get("a") == b"12345"
    assert weighted.current_weight == 8


@pytest.mark.asyncio
async def test_rate_limiters_and_resilience_and_fencing():
    now = [0.0]

    def fake_sleep(
        dt: float,
    ) -> None:
        now[0] += dt

    bucket = LeakyBucket(capacity=1, leak_rate=2.0, clock=lambda: now[0])
    assert bucket.acquire(1.0, sleep=fake_sleep)
    assert bucket.acquire(1.0, timeout=1.0, sleep=fake_sleep)

    sw = SlidingWindowLog(max_requests=2, window_seconds=10.0, clock=lambda: now[0])
    assert sw.allow("u1") and sw.allow("u1")
    assert not sw.allow("u1")
    assert sw.retry_after("u1") == pytest.approx(10.0)

    tbg = TokenBucketGroup(rate=1.0, capacity=2.0, max_keys=2, clock=lambda: now[0])
    assert tbg.allow("k1") and tbg.allow("k2")
    now[0] += 1.0
    assert tbg.allow("k3")  #? evicts oldest idle key k1

    #? HedgedExecutor cancels slower primary once backup finishes
    attempt = 0

    async def call() -> str:
        nonlocal attempt
        attempt += 1
        if attempt == 1:
            await asyncio.sleep(2.0)
            return "slow"
        await asyncio.sleep(0.01)
        return "fast"

    res = await HedgedExecutor(hedge_delay=0.02).run(call)
    assert res == "fast"

    aimd = AdaptiveConcurrencyLimiter(initial_limit=4, min_limit=2, max_limit=8)
    assert aimd.try_acquire()
    assert aimd.release(success=True) == 5
    assert aimd.try_acquire()
    assert aimd.release(success=False) == 2

    issuer = FencingTokenIssuer()
    t1 = issuer.next_token()
    t2 = issuer.next_token()
    assert issuer.validate_and_advance(t2)
    assert not issuer.validate_and_advance(t1)
