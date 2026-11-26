"""Async lifecycle and cancellation helpers."""

from __future__ import annotations

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================
import asyncio
import contextlib
import functools
import inspect
import math
import time
from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any, Generic, TypeVar

T = TypeVar("T")


async def cancel_and_wait(
    *tasks: asyncio.Future[object] | asyncio.Task[object],
) -> None:
    """Cancel tasks and wait for their cleanup without leaking cancellation.

    Parameters
    ----------
    tasks : asyncio.Future[object] | asyncio.Task[object]
        Futures or tasks to cancel and await.
    """
    for task in tasks:
        if not isinstance(task, (asyncio.Future, asyncio.Task)):
            raise TypeError(
                f"expected asyncio.Task or asyncio.Future, got {type(task).__name__}"
            )
        task.cancel()
    if tasks:
        drain = asyncio.gather(*tasks, return_exceptions=True)
        cancelled: asyncio.CancelledError | None = None
        while not drain.done():
            try:
                await asyncio.shield(drain)
            except asyncio.CancelledError as exc:
                cancelled = exc
        if cancelled is not None:
            raise cancelled


async def with_timeout(
    awaitable: Awaitable[T],
    timeout: float | None,
) -> T:
    """Await work with an optional timeout using asyncio.timeout.

    Parameters
    ----------
    awaitable : Awaitable[T]
        awaitable parameter.
    timeout : float | None
        timeout parameter.

    Returns
    -------
    T
        The result of the operation.
    """
    if timeout is None:
        return await awaitable
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(float(timeout))
        or timeout < 0
    ):
        if inspect.iscoroutine(awaitable):
            awaitable.close()
        raise ValueError("timeout must be a finite non-negative number or None")
    async with asyncio.timeout(float(timeout)):
        return await awaitable


async def gather_with_concurrency(
    max_concurrency: int,
    *awaitables: Awaitable[T],
) -> list[T]:
    """Execute awaitables with bounded parallelism and drain owned tasks.

    Submitted coroutine objects are closed if they never start. Worker failure
    and caller cancellation wait for sibling cleanup before returning.
    """
    tasks: list[asyncio.Task[T]] = []
    try:
        if (
            isinstance(max_concurrency, bool)
            or not isinstance(max_concurrency, int)
            or max_concurrency < 1
        ):
            raise ValueError("max_concurrency must be an integer >= 1")
        sem = asyncio.Semaphore(max_concurrency)

        async def _sem_task(
            awaitable: Awaitable[T],
        ) -> T:
            async with sem:
                return await awaitable

        for awaitable in awaitables:
            coroutine = _sem_task(awaitable)
            try:
                task = asyncio.create_task(coroutine)
            except BaseException:
                coroutine.close()
                raise
            tasks.append(task)
        # ? The finally block cancels and drains every task owned by this call.
        return await asyncio.gather(*tasks)  # gunz-style: ignore[GS233]
    finally:
        try:
            await cancel_and_wait(*tasks)
        finally:
            for awaitable in awaitables:
                if (
                    inspect.iscoroutine(awaitable)
                    and inspect.getcoroutinestate(awaitable) == inspect.CORO_CREATED
                ):
                    awaitable.close()


@asynccontextmanager
async def async_timeout(
    seconds: float,
) -> AsyncIterator[None]:
    """Async context manager applying a deadline using asyncio.timeout."""
    if (
        isinstance(seconds, bool)
        or not isinstance(seconds, (int, float))
        or seconds < 0
    ):
        raise ValueError("seconds must be a non-negative number")
    async with asyncio.timeout(float(seconds)):
        yield


def async_retry(
    retries: int = 3,
    delay: float = 0.05,
    backoff: float = 2.0,
    exceptions: tuple[type[Exception], ...] = (Exception,),
) -> Callable[[Callable[..., Awaitable[T]]], Callable[..., Awaitable[T]]]:
    """Async decorator that retries failing coroutines with exponential backoff.

    For jitter, predicate filtering, hooks, and timeouts, see
    :func:`gunz_utils.retry.async_retry`.
    """
    if retries < 0:
        raise ValueError("retries must be non-negative")

    def decorator(
        func: Callable[..., Awaitable[T]],
    ) -> Callable[..., Awaitable[T]]:
        @functools.wraps(func)
        async def wrapper(
            *args: Any,
            **kwargs: Any,
        ) -> T:
            current_delay = delay
            last_exc: Exception | None = None
            for attempt in range(retries + 1):
                try:
                    return await func(*args, **kwargs)
                except exceptions as exc:
                    last_exc = exc
                    if attempt == retries:
                        raise
                    await asyncio.sleep(current_delay)
                    current_delay *= backoff
            if last_exc is not None:
                raise last_exc
            raise RuntimeError("unreachable retry state")

        return wrapper

    return decorator


def async_throttle(
    seconds: float,
) -> Callable[[Callable[..., Awaitable[T]]], Callable[..., Awaitable[T]]]:
    """Async decorator restricting call rate to at most once per `seconds`."""
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError("seconds must be finite and non-negative")

    def decorator(
        func: Callable[..., Awaitable[T]],
    ) -> Callable[..., Awaitable[T]]:
        last_called: float | None = None
        lock = asyncio.Lock()
        last_result: T

        @functools.wraps(func)
        async def wrapper(
            *args: Any,
            **kwargs: Any,
        ) -> T:
            nonlocal last_called, last_result
            async with lock:
                now = time.monotonic()
                if last_called is None or now - last_called >= seconds:
                    last_result = await func(*args, **kwargs)
                    last_called = now
                return last_result

        return wrapper

    return decorator


def async_debounce(
    seconds: float,
) -> Callable[[Callable[..., Awaitable[Any]]], Callable[..., Awaitable[Any]]]:
    """Async decorator delaying coroutine execution until `seconds` elapsed since last
    call. Exposes `.cancel()` and `.flush()` helpers.
    """
    if seconds < 0:
        raise ValueError("seconds must be non-negative")

    def decorator(
        func: Callable[..., Awaitable[Any]],
    ) -> Callable[..., Awaitable[Any]]:
        task: asyncio.Task[Any] | None = None
        last_args: tuple[Any, ...] = ()
        last_kwargs: dict[str, Any] = {}
        has_pending = False

        @functools.wraps(func)
        async def wrapper(
            *args: Any,
            **kwargs: Any,
        ) -> None:
            nonlocal task, last_args, last_kwargs, has_pending
            if task is not None and not task.done():
                task.cancel()
            last_args = args
            last_kwargs = kwargs
            has_pending = True

            async def _delayed() -> None:
                nonlocal has_pending
                await asyncio.sleep(seconds)
                has_pending = False
                await func(*last_args, **last_kwargs)

            task = asyncio.create_task(_delayed())

        def cancel() -> None:
            nonlocal has_pending
            has_pending = False
            if task is not None and not task.done():
                task.cancel()

        async def flush() -> Any:
            nonlocal has_pending
            if task is not None and not task.done():
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
            if has_pending:
                has_pending = False
                return await func(*last_args, **last_kwargs)
            return None

        wrapper.cancel = cancel  # type: ignore[attr-defined]
        wrapper.flush = flush  # type: ignore[attr-defined]
        return wrapper

    return decorator


class AsyncQueueClosed(RuntimeError):
    """Raised when reading from or writing to a closed :class:`AsyncBoundedQueue`."""


class AsyncBoundedQueue(Generic[T]):
    """Bounded async queue supporting 'block', 'drop_oldest', and 'drop_newest'
    policies.
    """

    def __init__(self,
        maxsize: int,
        *,
        overflow_policy: str = "block",
    ) -> None:
        if isinstance(maxsize, bool) or not isinstance(maxsize, int) or maxsize < 1:
            raise ValueError("maxsize must be a positive integer")
        if overflow_policy not in ("block", "drop_oldest", "drop_newest"):
            raise ValueError(
                "overflow_policy must be 'block', 'drop_oldest', or 'drop_newest'"
            )
        self.maxsize = maxsize
        self.overflow_policy = overflow_policy
        self._items: deque[T] = deque()
        self._not_empty: asyncio.Condition | None = None
        self._not_full: asyncio.Condition | None = None
        self._closed = False
        self.dropped = 0

    def _conditions(self) -> tuple[asyncio.Condition, asyncio.Condition]:
        if self._not_empty is None:
            self._not_empty = asyncio.Condition()
        if self._not_full is None:
            self._not_full = asyncio.Condition()
        return self._not_empty, self._not_full

    def __len__(self) -> int:
        return len(self._items)

    @property
    def is_closed(self) -> bool:
        """Return True if the queue has been closed."""
        return self._closed

    async def close(self) -> None:
        """Close the queue and wake all waiting producers and consumers."""
        self._closed = True
        not_empty, not_full = self._conditions()
        async with not_empty:
            not_empty.notify_all()
        async with not_full:
            not_full.notify_all()

    async def put(self,
        item: T,
    ) -> bool:
        """Enqueue item according to overflow_policy. Returns False if dropped."""
        not_empty, not_full = self._conditions()
        async with not_full:
            if self._closed:
                raise AsyncQueueClosed("cannot put into closed AsyncBoundedQueue")
            if len(self._items) >= self.maxsize:
                if self.overflow_policy == "drop_newest":
                    self.dropped += 1
                    return False
                if self.overflow_policy == "drop_oldest":
                    self._items.popleft()
                    self.dropped += 1
                else:
                    while len(self._items) >= self.maxsize and not self._closed:
                        await not_full.wait()
                    if self._closed:
                        raise AsyncQueueClosed(
                            "cannot put into closed AsyncBoundedQueue"
                        )
            self._items.append(item)
            async with not_empty:
                not_empty.notify(1)
            return True

    async def get(self) -> T:
        """Dequeue and return the oldest item."""
        not_empty, not_full = self._conditions()
        async with not_empty:
            while not self._items:
                if self._closed:
                    raise AsyncQueueClosed("AsyncBoundedQueue is closed and empty")
                await not_empty.wait()
            item = self._items.popleft()
        async with not_full:
            not_full.notify(1)
        return item


async def run_in_executor(
    func: Callable[..., T],
    *args: Any,
    **kwargs: Any,
) -> T:
    """Run a blocking synchronous callable in the default thread pool executor."""
    loop = asyncio.get_running_loop()
    p_func = functools.partial(func, *args, **kwargs) if kwargs else func
    if kwargs:
        return await loop.run_in_executor(None, p_func)
    return await loop.run_in_executor(None, p_func, *args)


async def async_first_completed(
    *awaitables: Awaitable[T],
) -> T:
    """Return the result of the first awaitable to finish and cancel the rest."""
    if not awaitables:
        raise ValueError("at least one awaitable must be provided")

    tasks = [asyncio.ensure_future(a) for a in awaitables]
    try:
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    except BaseException:
        await cancel_and_wait(*tasks)
        raise

    if pending:
        await cancel_and_wait(*pending)

    ordered_done = [t for t in tasks if t in done]
    first = ordered_done[0]
    for other in ordered_done[1:]:
        if not other.cancelled():
            other.exception()
    return first.result()


class AsyncBarrier:
    """Async synchronization barrier coordinating a fixed number of tasks."""

    def __init__(self,
        parties: int,
    ) -> None:
        if isinstance(parties, bool) or not isinstance(parties, int) or parties < 1:
            raise ValueError("parties must be a positive integer")
        self.parties = parties
        self._count = 0
        self._event = asyncio.Event()

    async def wait(self) -> int:
        """Wait for all parties to arrive at the barrier."""
        gen_event = self._event
        index = self._count
        self._count += 1
        if self._count == self.parties:
            self._count = 0
            self._event = asyncio.Event()
            gen_event.set()
            return index
        try:
            await gen_event.wait()
        except BaseException:
            if not gen_event.is_set() and self._event is gen_event and self._count > 0:
                self._count -= 1
            raise
        return index

    def reset(self) -> None:
        """Reset barrier for another cycle."""
        self._count = 0
        self._event = asyncio.Event()


class AsyncPeriodicTask:
    """Background recurring task running a coroutine on an interval."""

    def __init__(self,
        func: Callable[[], Awaitable[Any]],
        interval: float,
        *,
        on_error: Callable[[Exception], Any] | None = None,
    ) -> None:
        if not callable(func):
            raise TypeError("func must be callable")
        if (
            isinstance(interval, bool)
            or not isinstance(interval, (int, float))
            or not math.isfinite(float(interval))
            or interval <= 0
        ):
            raise ValueError("interval must be a finite positive number")
        self.func = func
        self.interval = float(interval)
        self.on_error = on_error
        self.last_error: Exception | None = None
        self._task: asyncio.Task[None] | None = None
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self) -> None:
        """Start the periodic task in the background."""
        if self._running:
            return
        self._running = True

        async def _loop() -> None:
            while self._running:
                try:
                    await self.func()
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    self.last_error = exc
                    if self.on_error is not None:
                        self.on_error(exc)
                try:
                    await asyncio.sleep(self.interval)
                except asyncio.CancelledError:
                    break

        self._task = asyncio.create_task(_loop())

    def stop(self) -> None:
        """Stop the periodic task."""
        self._running = False
        if self._task is not None and not self._task.done():
            self._task.cancel()

    async def stop_and_wait(self) -> None:
        """Stop the periodic task and await its clean cancellation."""
        self._running = False
        if self._task is not None:
            task = self._task
            self._task = None
            await cancel_and_wait(task)


__all__ = [
    "AsyncBarrier",
    "AsyncBoundedQueue",
    "AsyncPeriodicTask",
    "AsyncQueueClosed",
    "async_debounce",
    "async_first_completed",
    "async_retry",
    "async_throttle",
    "async_timeout",
    "cancel_and_wait",
    "gather_with_concurrency",
    "run_in_executor",
    "with_timeout",
]
