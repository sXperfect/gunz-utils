"""Generic circuit-breaker and bulkhead resilience primitives."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import asyncio
import math
import threading
import time
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from enum import StrEnum
from typing import Any, TypeVar

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from .async_utils import cancel_and_wait

T = TypeVar("T")

_breaker_context: ContextVar[dict[int, tuple[bool, int]] | None] = ContextVar(
    "_breaker_context", default=None
)


class CircuitState(StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitOpenError(RuntimeError):
    """Raised when an open circuit rejects work."""


class AsyncCircuitBreaker:
    """Protect async dependencies from repeated failing calls."""

    def __init__(self,
        *,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        failure_predicate: Callable[[BaseException], bool] | None = None,
        on_state_change: Callable[[CircuitState, CircuitState], None] | None = None,
    ) -> None:
        if (
            isinstance(failure_threshold, bool)
            or not isinstance(failure_threshold, int)
            or failure_threshold < 1
        ):
            raise ValueError("failure_threshold must be a positive integer")
        if (
            isinstance(recovery_timeout, bool)
            or not isinstance(recovery_timeout, (int, float))
            or not math.isfinite(float(recovery_timeout))
            or recovery_timeout < 0
        ):
            raise ValueError("recovery_timeout must be finite and non-negative")
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failure_predicate = failure_predicate
        self.on_state_change = on_state_change
        self._failures = 0
        self._opened_at: float | None = None
        self._half_open_in_flight = False
        self._generation = 0
        self._lock = asyncio.Lock()

    @property
    def failure_count(self) -> int:
        """Return the current consecutive failure count.

        Returns
        -------
        int
            The number of consecutive failures.
        """
        return self._failures

    @property
    def state(self) -> CircuitState:
        """Return the current breaker state.

        Returns
        -------
        CircuitState
            The result of the operation.
        """
        if self._opened_at is None:
            return CircuitState.CLOSED
        if time.monotonic() - self._opened_at >= self.recovery_timeout:
            return CircuitState.HALF_OPEN
        return CircuitState.OPEN

    async def reset(self) -> None:
        """Reset the breaker to closed state, clearing failure counts."""
        async with self._lock:
            old_state = self.state
            self._failures = 0
            self._opened_at = None
            self._half_open_in_flight = False
            self._generation += 1
            if self.on_state_change and old_state != CircuitState.CLOSED:
                self.on_state_change(old_state, CircuitState.CLOSED)

    async def __aenter__(self) -> AsyncCircuitBreaker:
        async with self._lock:
            state = self.state
            if state is CircuitState.OPEN:
                raise CircuitOpenError("circuit is open")
            if state is CircuitState.HALF_OPEN:
                if self._half_open_in_flight:
                    raise CircuitOpenError("half-open probe already in flight")
                self._half_open_in_flight = True
                is_half_open_probe = True
            else:
                is_half_open_probe = False
            admitted_generation = self._generation

        ctx = _breaker_context.get()
        new_ctx = dict(ctx) if ctx is not None else {}
        new_ctx[id(self)] = (is_half_open_probe, admitted_generation)
        _breaker_context.set(new_ctx)
        return self

    async def __aexit__(self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any,
    ) -> None:
        ctx = _breaker_context.get()
        token_val = ctx.pop(id(self), None) if ctx else None
        if token_val is None:
            return None
        is_half_open_probe, admitted_generation = token_val
        try:
            if exc_val is not None:
                if isinstance(
                    exc_val, (asyncio.CancelledError, KeyboardInterrupt, SystemExit)
                ):
                    return None
                predicate_exc: Exception | None = None
                is_failure = True
                if self.failure_predicate is not None:
                    try:
                        is_failure = bool(self.failure_predicate(exc_val))
                    except Exception as p_exc:
                        predicate_exc = p_exc
                        is_failure = True

                async with self._lock:
                    if is_failure:
                        if is_half_open_probe:
                            self._failures += 1
                            self._opened_at = time.monotonic()
                            self._generation += 1
                            if self.on_state_change:
                                self.on_state_change(
    CircuitState.HALF_OPEN, CircuitState.OPEN)
                        elif (
                            self._generation == admitted_generation
                            and self._opened_at is None
                        ):
                            self._failures += 1
                            if self._failures >= self.failure_threshold:
                                self._opened_at = time.monotonic()
                                self._generation += 1
                                if self.on_state_change:
                                    self.on_state_change(
    CircuitState.CLOSED, CircuitState.OPEN)

                if predicate_exc is not None:
                    raise predicate_exc from exc_val
            else:
                async with self._lock:
                    if is_half_open_probe:
                        self._failures = 0
                        self._opened_at = None
                        if self.on_state_change:
                            self.on_state_change(
    CircuitState.HALF_OPEN, CircuitState.CLOSED)
                    elif (
                        self._generation == admitted_generation
                        and self._opened_at is None
                    ):
                        self._failures = 0
        finally:
            if is_half_open_probe:
                async with self._lock:
                    self._half_open_in_flight = False

    async def call(self,
        operation: Callable[[], Awaitable[T]],
    ) -> T:
        """Execute work when allowed and update breaker state from its result.

        Parameters
        ----------
        operation : Callable[[], Awaitable[T]]
            operation parameter.

        Returns
        -------
        T
            The result of the operation.
        """
        async with self:
            return await operation()


class AsyncBulkhead:
    """Limit concurrent work for one dependency or resource class."""

    def __init__(self,
        limit: int,
    ) -> None:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")
        self.limit = limit
        self._semaphore = asyncio.Semaphore(limit)
        self._active = 0

    @property
    def active_count(self) -> int:
        """Return the number of currently active operations.

        Returns
        -------
        int
            Number of active operations.
        """
        return self._active

    @property
    def available_slots(self) -> int:
        """Return the currently available permit count.

        Returns
        -------
        int
            Number of available permits.
        """
        return self.available

    @property
    def available(self) -> int:
        """Return the currently available permit estimate.

        Returns
        -------
        int
            The result of the operation.
        """
        return self.limit - self._active

    async def __aenter__(self) -> AsyncBulkhead:
        await self._semaphore.acquire()
        self._active += 1
        return self

    async def __aexit__(self,
        *args: object,
    ) -> None:
        self._active -= 1
        self._semaphore.release()

    async def run(self,
        operation: Callable[[], Awaitable[T]],
        *,
        timeout: float | None = None,
    ) -> T:
        """Execute one operation after bounded permit acquisition.

        Parameters
        ----------
        operation : Callable[[], Awaitable[T]]
            operation parameter.
        timeout : float | None
            timeout parameter.

        Returns
        -------
        T
            The result of the operation.
        """
        if timeout is not None and (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(float(timeout))
            or timeout < 0
        ):
            raise ValueError("timeout must be a finite non-negative number or None")
        try:
            if timeout is None:
                await self._semaphore.acquire()
            else:
                await asyncio.wait_for(self._semaphore.acquire(), timeout)
        except TimeoutError:
            raise TimeoutError("bulkhead acquisition timed out") from None

        self._active += 1
        try:
            return await operation()
        finally:
            self._active -= 1
            self._semaphore.release()


class CircuitBreaker:
    """Synchronous thread-safe circuit breaker."""

    def __init__(self,
        *,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        failure_predicate: Callable[[BaseException], bool] | None = None,
        on_state_change: Callable[[CircuitState, CircuitState], None] | None = None,
    ) -> None:
        if (
            isinstance(failure_threshold, bool)
            or not isinstance(failure_threshold, int)
            or failure_threshold < 1
        ):
            raise ValueError("failure_threshold must be a positive integer")
        if (
            isinstance(recovery_timeout, bool)
            or not isinstance(recovery_timeout, (int, float))
            or not math.isfinite(float(recovery_timeout))
            or recovery_timeout < 0
        ):
            raise ValueError("recovery_timeout must be finite and non-negative")
        self.failure_threshold = failure_threshold
        self.recovery_timeout = float(recovery_timeout)
        self.failure_predicate = failure_predicate
        self.on_state_change = on_state_change
        self._failures = 0
        self._opened_at: float | None = None
        self._half_open_in_flight = False
        self._generation = 0
        self._lock = threading.Lock()

    @property
    def failure_count(self) -> int:
        return self._failures

    @property
    def state(self) -> CircuitState:
        if self._opened_at is None:
            return CircuitState.CLOSED
        if time.monotonic() - self._opened_at >= self.recovery_timeout:
            return CircuitState.HALF_OPEN
        return CircuitState.OPEN

    def reset(self) -> None:
        with self._lock:
            old_state = self.state
            self._failures = 0
            self._opened_at = None
            self._half_open_in_flight = False
            self._generation += 1
            if self.on_state_change and old_state != CircuitState.CLOSED:
                self.on_state_change(old_state, CircuitState.CLOSED)

    def __enter__(self) -> CircuitBreaker:
        with self._lock:
            state = self.state
            if state is CircuitState.OPEN:
                raise CircuitOpenError("circuit is open")
            if state is CircuitState.HALF_OPEN:
                if self._half_open_in_flight:
                    raise CircuitOpenError("half-open probe already in flight")
                self._half_open_in_flight = True
        return self

    def __exit__(self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any,
    ) -> None:
        with self._lock:
            was_half_open = self._half_open_in_flight
            try:
                if exc_val is not None:
                    if isinstance(exc_val, (KeyboardInterrupt, SystemExit)):
                        return None
                    is_failure = True
                    if self.failure_predicate is not None:
                        is_failure = bool(self.failure_predicate(exc_val))

                    if is_failure:
                        self._failures += 1
                        if was_half_open:
                            self._opened_at = time.monotonic()
                            self._generation += 1
                            if self.on_state_change:
                                self.on_state_change(
    CircuitState.HALF_OPEN, CircuitState.OPEN)
                        elif (
                            self._failures >= self.failure_threshold
                            and self._opened_at is None
                        ):
                            self._opened_at = time.monotonic()
                            self._generation += 1
                            if self.on_state_change:
                                self.on_state_change(
    CircuitState.CLOSED, CircuitState.OPEN)
                else:
                    if was_half_open:
                        self._failures = 0
                        self._opened_at = None
                        if self.on_state_change:
                            self.on_state_change(
    CircuitState.HALF_OPEN, CircuitState.CLOSED)
                    elif self._opened_at is None:
                        self._failures = 0
            finally:
                if was_half_open:
                    self._half_open_in_flight = False

    def call(self,
        func: Callable[..., T],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        with self:
            return func(*args, **kwargs)


class Bulkhead:
    """Synchronous thread-safe bulkhead concurrency limiter."""

    def __init__(self,
        limit: int,
        max_queue: int = 0,
    ) -> None:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")
        if isinstance(
    max_queue,
    bool) or not isinstance(
        max_queue,
         int) or max_queue < 0:
            raise ValueError("max_queue must be a non-negative integer")
        self.limit = limit
        self.max_queue = max_queue
        self._semaphore = threading.Semaphore(limit)
        self._active = 0
        self._lock = threading.Lock()

    @property
    def active_count(self) -> int:
        with self._lock:
            return self._active

    @property
    def available_slots(self) -> int:
        return self.available

    @property
    def available(self) -> int:
        with self._lock:
            return self.limit - self._active

    def __enter__(self) -> Bulkhead:
        self._semaphore.acquire()
        with self._lock:
            self._active += 1
        return self

    def __exit__(self,
        *args: object,
    ) -> None:
        with self._lock:
            self._active -= 1
        self._semaphore.release()

    def run(self,
        func: Callable[..., T],
        *args: Any,
        timeout: float | None = None,
        **kwargs: Any,
    ) -> T:
        if timeout is not None and (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(float(timeout))
            or timeout < 0
        ):
            raise ValueError("timeout must be a finite non-negative number or None")

        acquired = self._semaphore.acquire(
    timeout=timeout if timeout is not None else -1)
        if not acquired:
            raise TimeoutError("bulkhead acquisition timed out")

        with self._lock:
            self._active += 1
        try:
            return func(*args, **kwargs)
        finally:
            with self._lock:
                self._active -= 1
            self._semaphore.release()


class HedgedExecutor:
    """Issue a backup hedged coroutine if primary exceeds hedge_delay."""

    def __init__(self,
        hedge_delay: float = 0.05,
    ) -> None:
        if (
            isinstance(hedge_delay, bool)
            or not isinstance(hedge_delay, (int, float))
            or not math.isfinite(float(hedge_delay))
            or hedge_delay < 0
        ):
            raise ValueError("hedge_delay must be a finite non-negative number")
        self.hedge_delay = float(hedge_delay)

    async def run(self,
        factory: Callable[[], Any],
    ) -> Any:
        """Run factory() and launch a backup factory() if hedge_delay elapses first."""
        primary = asyncio.create_task(factory())
        try:
            done, _ = await asyncio.wait({primary}, timeout=self.hedge_delay)
            if primary in done:
                return primary.result()
            backup = asyncio.create_task(factory())
            try:
                done_both, pending = await asyncio.wait(
                    {primary, backup},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if pending:
                    await cancel_and_wait(*pending)
                winner = next(iter(done_both))
                return winner.result()
            except BaseException:
                await cancel_and_wait(primary, backup)
                raise
        except BaseException:
            await cancel_and_wait(primary)
            raise


class AdaptiveConcurrencyLimiter:
    """AIMD (Additive Increase, Multiplicative Decrease) concurrency controller."""

    def __init__(self,
        initial_limit: int = 8,
        min_limit: int = 1,
        max_limit: int = 64,
    ) -> None:
        if min_limit < 1 or initial_limit < min_limit or max_limit < initial_limit:
            raise ValueError("invalid AIMD concurrency bounds")
        self._limit = float(initial_limit)
        self.min_limit = min_limit
        self.max_limit = max_limit
        self._inflight = 0
        self._lock = threading.Lock()

    @property
    def limit(self) -> int:
        with self._lock:
            return int(self._limit)

    def try_acquire(self) -> bool:
        with self._lock:
            if self._inflight >= int(self._limit):
                return False
            self._inflight += 1
            return True

    def release(self,
        *,
        success: bool = True,
    ) -> int:
        """Release slot and adjust limit via AIMD based on outcome."""
        with self._lock:
            if self._inflight > 0:
                self._inflight -= 1
            if success:
                self._limit = min(float(self.max_limit), self._limit + 1.0)
            else:
                self._limit = max(float(self.min_limit), self._limit * 0.5)
            return int(self._limit)


__all__ = [
    "AdaptiveConcurrencyLimiter",
    "AsyncBulkhead",
    "AsyncCircuitBreaker",
    "Bulkhead",
    "CircuitBreaker",
    "CircuitOpenError",
    "CircuitState",
    "HedgedExecutor",
]
