"""Tests for async queues, event bus, worker pools, and state machines."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import asyncio
import gc

# =============================================================================
# THIRD-PARTY IMPORTS
# =============================================================================
import pytest

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.async_utils import AsyncBoundedQueue, async_debounce
from gunz_utils.concurrency import BoundedWorkerPool
from gunz_utils.events import AsyncValueEvent, EventBus, debounce
from gunz_utils.state_machine import (
    AsyncStateMachine,
    InvalidTransitionError,
    StateMachine,
)


@pytest.mark.asyncio
async def test_state_machine_async_wildcard_reentrancy_and_error_state():
    sm = AsyncStateMachine("idle", error_state="failed")

    async def on_exit_idle() -> None:
        await asyncio.sleep(0.005)

    async def boom() -> None:
        raise RuntimeError("hook failure")

    sm.add_state("idle", on_exit=on_exit_idle)
    sm.add_transition("start", source="*", target="running")
    sm.add_transition("explode", source="running", target="done", action=boom)

    await sm.trigger_async("start")
    assert sm.current_state == "running"
    assert "idle" in sm.to_mermaid() or "* --> running" in sm.to_mermaid()

    with pytest.raises(RuntimeError, match="hook failure"):
        await sm.trigger_async("explode")
    assert sm.current_state == "failed"

    #? Re-entrancy guard
    sync_sm = StateMachine("a")
    sync_sm.add_transition("go", "a", "b", action=lambda: sync_sm.trigger("go"))
    with pytest.raises(InvalidTransitionError, match="re-entrant"):
        sync_sm.trigger("go")


@pytest.mark.asyncio
async def test_event_bus_wildcards_priority_weak_and_concurrent():
    bus = EventBus()
    order: list[str] = []
    bus.subscribe("orders.*", lambda x: order.append(f"wild:{x}"), priority=1)
    bus.subscribe("orders.created", lambda x: order.append(f"exact:{x}"), priority=10)

    bus.publish("orders.created", 42)
    assert order == ["exact:42", "wild:42"]

    class Receiver:
        def __init__(self) -> None:
            self.hits = 0

        def on_evt(self) -> None:
            self.hits += 1

    r = Receiver()
    bus.subscribe_weak("weak.topic", r.on_evt)
    bus.publish("weak.topic")
    assert r.hits == 1
    del r
    gc.collect()
    assert bus.publish("weak.topic") == [None]

    async def slow_handler(
        v: int,
    ) -> int:
        await asyncio.sleep(0.01)
        return v + 1

    bus.subscribe("async.fan", slow_handler)
    bus.subscribe("async.fan", slow_handler)
    res = await bus.publish_concurrent_async("async.fan", 5, max_concurrency=2)
    assert res == [6, 6]


@pytest.mark.asyncio
async def test_debounce_flush_async_queue_and_worker_pool():
    seen: list[int] = []

    @debounce(5.0)
    def record(
        v: int,
    ) -> None:
        seen.append(v)

    record(1)
    record(2)
    assert seen == []
    record.flush()
    assert seen == [2]

    #? AsyncValueEvent
    ve: AsyncValueEvent[str] = AsyncValueEvent()
    ve.set("hello")
    assert await ve.wait(timeout=0.1) == "hello"

    #? AsyncBoundedQueue drop_oldest
    q: AsyncBoundedQueue[int] = AsyncBoundedQueue(2, overflow_policy="drop_oldest")
    await q.put(1)
    await q.put(2)
    await q.put(3)
    assert q.dropped == 1
    assert await q.get() == 2
    assert await q.get() == 3

    #? async_debounce flush
    async_hits: list[str] = []

    @async_debounce(5.0)
    async def a_ping(
        msg: str,
    ) -> None:
        async_hits.append(msg)

    await a_ping("x")
    await a_ping.flush()
    assert async_hits == ["x"]

    #? BoundedWorkerPool metrics
    async with BoundedWorkerPool(2) as pool:

        async def ok() -> int:
            await asyncio.sleep(0.01)
            return 1

        async def bad() -> None:
            raise ValueError("bad")

        t1 = pool.submit(ok)
        t2 = pool.submit(bad)
        assert await t1 == 1
        with pytest.raises(ValueError):
            await t2
    assert pool.metrics.completed == 1
    assert pool.metrics.failed == 1
    assert pool.metrics.active == 0
