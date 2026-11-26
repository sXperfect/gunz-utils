"""Pub-sub event bus, observer patterns, debounce, and throttle decorators."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import asyncio
import fnmatch
import functools
import inspect
import math
import threading
import time
import weakref
from collections import defaultdict
from collections.abc import Callable
from typing import Any, Generic, TypeVar

T = TypeVar("T")
F = TypeVar("F", bound=Callable[..., Any])


class EventBus:
    """Thread-safe and async-compatible publish-subscribe event bus with wildcards and
    priority."""

    def __init__(self,
        *,
        on_error: Callable[[Exception, str], None] | None = None,
    ) -> None:
        self.on_error = on_error
        self._lock = threading.Lock()
        # ? Stores tuples: (priority_negated, seq, handler, once)
        self._subscribers: dict[
            str, list[tuple[int, int, Callable[..., Any], bool]]
        ] = defaultdict(list)
        self._seq = 0

    def _match_topic(self,
        pattern: str,
        topic: str,
    ) -> bool:
        if pattern == topic or pattern == "#":
            return True
        if "*" in pattern or "?" in pattern:
            return fnmatch.fnmatchcase(topic, pattern)
        if pattern.endswith(".#"):
            prefix = pattern[:-2]
            return topic == prefix or topic.startswith(prefix + ".")
        return False

    def subscribe(self,
        topic: str,
        handler: Callable[..., Any],
        *,
        priority: int = 0,
    ) -> Callable[[], None]:
        """Register a callback for topic (supports '*' and '.#' wildcards). Returns
        unsubscribe."""
        if not isinstance(topic, str) or not topic:
            raise ValueError("topic must be a non-empty string")
        if not callable(handler):
            raise TypeError("handler must be callable")

        with self._lock:
            self._seq += 1
            self._subscribers[topic].append((-priority, self._seq, handler, False))

        def unsubscribe() -> None:
            self.unsubscribe(topic, handler)

        return unsubscribe

    def subscribe_once(self,
        topic: str,
        handler: Callable[..., Any],
        *,
        priority: int = 0,
    ) -> Callable[[], None]:
        """Register a one-time callback auto-removed after its first trigger."""
        if not isinstance(topic, str) or not topic:
            raise ValueError("topic must be a non-empty string")
        if not callable(handler):
            raise TypeError("handler must be callable")

        with self._lock:
            self._seq += 1
            self._subscribers[topic].append((-priority, self._seq, handler, True))

        def unsubscribe() -> None:
            self.unsubscribe(topic, handler)

        return unsubscribe

    def subscribe_weak(self,
        topic: str,
        handler: Callable[..., Any],
        *,
        priority: int = 0,
    ) -> Callable[[], None]:
        """Subscribe via weak reference so garbage-collected methods auto-unregister."""
        ref: weakref.ref[Any] = (
            weakref.WeakMethod(handler)
            if inspect.ismethod(handler)
            else weakref.ref(handler)
        )

        def _proxy(
            *args: Any,
            **kwargs: Any,
        ) -> Any:
            target = ref()
            if target is None:
                self.unsubscribe(topic, _proxy)
                return None
            return target(*args, **kwargs)

        return self.subscribe(topic, _proxy, priority=priority)

    def unsubscribe(self,
        topic: str,
        handler: Callable[..., Any],
    ) -> bool:
        """Unregister a callback from the specified topic."""
        with self._lock:
            subs = self._subscribers.get(topic)
            if not subs:
                return False
            before = len(subs)
            self._subscribers[topic] = [
                entry
                for entry in subs
                if entry[2] is not handler and entry[2] != handler
            ]
            return len(self._subscribers[topic]) < before

    def _collect_handlers(self,
        topic: str,
    ) -> list[Callable[..., Any]]:
        matched: list[tuple[int, int, Callable[..., Any]]] = []
        with self._lock:
            for pattern, entries in list(self._subscribers.items()):
                if self._match_topic(pattern, topic):
                    kept = []
                    for prio, seq, h, is_once in entries:
                        matched.append((prio, seq, h))
                        if not is_once:
                            kept.append((prio, seq, h, False))
                    self._subscribers[pattern] = kept
        matched.sort(key=lambda item: (item[0], item[1]))
        return [h for _, _, h in matched]

    def publish(self,
        topic: str,
        *args: Any,
        **kwargs: Any,
    ) -> list[Any]:
        """Synchronously dispatch event to all matching subscribers."""
        handlers = self._collect_handlers(topic)
        results: list[Any] = []
        for handler in handlers:
            try:
                res = handler(*args, **kwargs)
                results.append(res)
            except Exception as exc:
                if self.on_error is not None:
                    self.on_error(exc, topic)
                else:
                    raise
        return results

    async def publish_async(self,
        topic: str,
        *args: Any,
        **kwargs: Any,
    ) -> list[Any]:
        """Asynchronously dispatch event to all matching subscribers sequentially."""
        handlers = self._collect_handlers(topic)
        results: list[Any] = []
        for handler in handlers:
            try:
                if inspect.iscoroutinefunction(handler):
                    res = await handler(*args, **kwargs)
                else:
                    res = handler(*args, **kwargs)
                    if inspect.isawaitable(res):
                        res = await res
                results.append(res)
            except Exception as exc:
                if self.on_error is not None:
                    self.on_error(exc, topic)
                else:
                    raise
        return results

    async def publish_concurrent_async(self,
        topic: str,
        *args: Any,
        max_concurrency: int = 10,
        **kwargs: Any,
    ) -> list[Any]:
        """Asynchronously fan-out event to matching subscribers with bounded
        concurrency.
        """
        handlers = self._collect_handlers(topic)
        if not handlers:
            return []
        sem = asyncio.Semaphore(max_concurrency)

        async def _invoke(
            h: Callable[..., Any],
        ) -> Any:
            async with sem:
                try:
                    res = h(*args, **kwargs)
                    if inspect.isawaitable(res):
                        return await res
                    return res
                except Exception as exc:
                    if self.on_error is not None:
                        self.on_error(exc, topic)
                        return None
                    raise

        tasks: list[asyncio.Task[Any]] = []
        async with asyncio.TaskGroup() as tg:
            for h in handlers:
                tasks.append(tg.create_task(_invoke(h)))
        return [t.result() for t in tasks]


def debounce(
    seconds: float,
    *,
    leading: bool = False,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Delay execution until `seconds` elapsed since last call, with .cancel() and
    .flush()."""
    if (
        isinstance(seconds, bool)
        or not isinstance(seconds, (int, float))
        or not math.isfinite(float(seconds))
        or seconds < 0
    ):
        raise ValueError("seconds must be a finite non-negative number")

    def decorator(
        func: Callable[..., Any],
    ) -> Callable[..., Any]:
        timer: threading.Timer | None = None
        lock = threading.Lock()
        pending: tuple[tuple[Any, ...], dict[str, Any]] | None = None

        def _fire(
            a: tuple[Any, ...],
            kw: dict[str, Any],
        ) -> None:
            nonlocal timer, pending
            with lock:
                timer = None
                pending = None
            func(*a, **kw)

        @functools.wraps(func)
        def wrapper(
            *args: Any,
            **kwargs: Any,
        ) -> Any:
            nonlocal timer, pending
            call_now = False
            with lock:
                if leading and timer is None and pending is None:
                    call_now = True
                if timer is not None:
                    timer.cancel()
                if call_now:
                    timer = threading.Timer(seconds, lambda: None)
                    timer.daemon = True
                    timer.start()
                else:
                    pending = (args, kwargs)
                    timer = threading.Timer(seconds, _fire, (args, kwargs))
                    timer.daemon = True
                    timer.start()
            if call_now:
                return func(*args, **kwargs)
            return None

        def cancel() -> None:
            nonlocal timer, pending
            with lock:
                if timer is not None:
                    timer.cancel()
                    timer = None
                pending = None

        def flush() -> Any:
            nonlocal timer, pending
            with lock:
                if timer is not None:
                    timer.cancel()
                    timer = None
                p = pending
                pending = None
            if p is not None:
                return func(*p[0], **p[1])
            return None

        wrapper.cancel = cancel  # type: ignore[attr-defined]
        wrapper.flush = flush  # type: ignore[attr-defined]
        return wrapper

    return decorator


def throttle(
    seconds: float,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Limit execution frequency to at most once per `seconds`."""
    if (
        isinstance(seconds, bool)
        or not isinstance(seconds, (int, float))
        or not math.isfinite(float(seconds))
        or seconds < 0
    ):
        raise ValueError("seconds must be a finite non-negative number")

    interval = float(seconds)

    def decorator(
        func: Callable[..., Any],
    ) -> Callable[..., Any]:
        last_called: float | None = None
        lock = threading.Lock()
        last_result: Any = None

        @functools.wraps(func)
        def wrapper(
            *args: Any,
            **kwargs: Any,
        ) -> Any:
            nonlocal last_called, last_result
            with lock:
                now = time.monotonic()
                if last_called is None or now - last_called >= interval:
                    result = func(*args, **kwargs)
                    last_called = now
                    last_result = result
                return last_result

        return wrapper

    return decorator


class AsyncEvent:
    """Asyncio Event wrapper with wait_with_timeout support."""

    def __init__(self) -> None:
        self._event = asyncio.Event()

    def is_set(self) -> bool:
        """Return True if the internal flag is true."""
        return self._event.is_set()

    def set(self) -> None:
        """Set the internal flag to true."""
        self._event.set()

    def clear(self) -> None:
        """Reset the internal flag to false."""
        self._event.clear()

    async def wait(self) -> bool:
        """Block until the internal flag is true."""
        return await self._event.wait()

    async def wait_with_timeout(self,
        timeout: float | None = None,
    ) -> bool:
        """Block until flag is true or timeout expires. Returns True if flag set."""
        if timeout is None:
            await self._event.wait()
            return True
        try:
            async with asyncio.timeout(timeout):
                await self._event.wait()
            return True
        except TimeoutError:
            return False


class SignalObserver(Generic[T]):
    """State observer notifying subscribers upon value transitions."""

    def __init__(self,
        initial_value: T,
    ) -> None:
        self._value = initial_value
        self._listeners: list[Callable[[T, T], Any]] = []

    @property
    def value(self) -> T:
        """Return the current observed value."""
        return self._value

    @value.setter
    def value(self,
        new_value: T,
    ) -> None:
        """Set a new value and notify listeners if changed."""
        old_value = self._value
        if old_value != new_value:
            self._value = new_value
            for listener in list(self._listeners):
                listener(old_value, new_value)

    def subscribe(self,
        listener: Callable[[T, T], Any],
    ) -> Callable[[], None]:
        """Subscribe to value changes with listener(old_value, new_value)."""
        self._listeners.append(listener)

        def unsubscribe() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return unsubscribe


class AsyncValueEvent(Generic[T]):
    """One-shot async event broadcasting a typed value to multiple waiters."""

    def __init__(self) -> None:
        self._event: asyncio.Event | None = None
        self._has_value = False
        self._value: T | None = None

    def _get_event(self) -> asyncio.Event:
        if self._event is None:
            self._event = asyncio.Event()
            if self._has_value:
                self._event.set()
        return self._event

    def set(self,
        value: T,
    ) -> None:
        self._value = value
        self._has_value = True
        if self._event is not None:
            self._event.set()

    def is_set(self) -> bool:
        return self._has_value

    async def wait(self,
        timeout: float | None = None,
    ) -> T:
        if self._has_value:
            return self._value  # type: ignore[return-value]
        ev = self._get_event()
        if timeout is None:
            await ev.wait()
        else:
            async with asyncio.timeout(timeout):
                await ev.wait()
        return self._value  # type: ignore[return-value]


__all__ = [
    "AsyncEvent",
    "AsyncValueEvent",
    "EventBus",
    "SignalObserver",
    "debounce",
    "throttle",
]
