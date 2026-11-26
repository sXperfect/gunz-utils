"""Memory-efficient chunk pools, sliding byte buffers, and non-contiguous byte
streams.
"""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from ._validation import require_positive_int


@dataclass(frozen=True, slots=True)
class PoolStats:
    """Telemetry snapshot for :class:`MemoryChunkPool`."""

    acquired: int
    reused: int
    allocated: int
    released: int
    discarded: int
    pooled: int


class MemoryChunkPool:
    """Pre-allocated pool of reusable bytearrays to minimize GC overhead."""

    def __init__(self,
        chunk_size: int = 65536,
        max_chunks: int = 16,
        *,
        zero_on_release: bool = True,
    ) -> None:
        require_positive_int(chunk_size, "chunk_size")
        require_positive_int(max_chunks, "max_chunks")
        self.chunk_size = chunk_size
        self.max_chunks = max_chunks
        self.zero_on_release = zero_on_release
        self._pool: list[bytearray] = []
        self._lock = threading.Lock()
        self._acquired = 0
        self._reused = 0
        self._allocated = 0
        self._released = 0
        self._discarded = 0

    def acquire(self) -> bytearray:
        """Acquire a bytearray of length chunk_size from pool."""
        with self._lock:
            self._acquired += 1
            if self._pool:
                self._reused += 1
                return self._pool.pop()
            self._allocated += 1
        return bytearray(self.chunk_size)

    def release(self,
        chunk: bytearray,
    ) -> None:
        """Optionally zero and return a chunk to the pool."""
        if not isinstance(chunk, bytearray) or len(chunk) != self.chunk_size:
            with self._lock:
                self._discarded += 1
            return  # ? wrong type or size, discard
        if self.zero_on_release:
            chunk[:] = bytes(self.chunk_size)
        with self._lock:
            self._released += 1
            if len(self._pool) < self.max_chunks:
                self._pool.append(chunk)
            else:
                self._discarded += 1

    def stats(self) -> PoolStats:
        """Return a thread-safe snapshot of pool telemetry."""
        with self._lock:
            return PoolStats(
                acquired=self._acquired,
                reused=self._reused,
                allocated=self._allocated,
                released=self._released,
                discarded=self._discarded,
                pooled=len(self._pool),
            )

    @contextmanager
    def scoped(self) -> Iterator[bytearray]:
        """Context manager leasing a chunk for the duration of the block."""
        chunk = self.acquire()
        try:
            yield chunk
        finally:
            self.release(chunk)


class SlidingByteBuffer:
    """Sliding-window byte buffer for stream parsing and pattern lookahead."""

    def __init__(self,
        capacity: int = 65536,
    ) -> None:
        if capacity < 1:
            raise ValueError("capacity must be a positive integer")
        self.capacity = capacity
        self._buffer = bytearray()
        self._lock = threading.Lock()

    def __len__(self) -> int:
        with self._lock:
            return len(self._buffer)

    def write(self,
        data: bytes | bytearray | memoryview,
    ) -> int:
        """Append bytes to buffer. Raises BufferError if capacity exceeded."""
        view = memoryview(data).cast("B")
        with self._lock:
            if len(self._buffer) + len(view) > self.capacity:
                raise BufferError(f"buffer capacity ({self.capacity}) exceeded")
            self._buffer.extend(view)
        return len(view)

    def read(self,
        n: int = -1,
    ) -> bytes:
        """Consume and return up to n bytes from front of buffer."""
        with self._lock:
            if not self._buffer:
                return b""
            if n < 0 or n >= len(self._buffer):
                res = bytes(self._buffer)
                self._buffer.clear()
                return res
            res = bytes(self._buffer[:n])
            del self._buffer[:n]
            return res

    def peek(self,
        n: int = -1,
    ) -> bytes:
        """Preview up to n bytes from front of buffer without consuming."""
        with self._lock:
            if not self._buffer:
                return b""
            if n < 0 or n >= len(self._buffer):
                return bytes(self._buffer)
            return bytes(self._buffer[:n])

    def find(self,
        sub: bytes,
    ) -> int:
        """Return index of byte substring in buffer, or -1 if not found."""
        with self._lock:
            return self._buffer.find(sub)

    def consume_until(self,
        delimiter: bytes,
        *,
        include_delimiter: bool = False,
    ) -> bytes | None:
        """Consume bytes up to ``delimiter`` (or return None if absent)."""
        if not delimiter:
            raise ValueError("delimiter must not be empty")
        with self._lock:
            idx = self._buffer.find(delimiter)
            if idx < 0:
                return None
            end = idx + len(delimiter) if include_delimiter else idx
            out = bytes(self._buffer[:end])
            del self._buffer[: idx + len(delimiter)]
            return out

    def discard(self,
        n: int,
    ) -> int:
        """Discard up to ``n`` bytes from the front of the buffer."""
        if n < 0:
            raise ValueError("n must be non-negative")
        with self._lock:
            removed = min(n, len(self._buffer))
            del self._buffer[:removed]
            return removed


class ChunkedMemoryStream:
    """Non-contiguous memory stream built on chunks avoiding massive continuous
    reallocations.
    """

    def __init__(self,
        chunk_size: int = 65536,
    ) -> None:
        if chunk_size < 1:
            raise ValueError("chunk_size must be a positive integer")
        self.chunk_size = chunk_size
        self._chunks: list[bytearray] = []
        self._write_pos: int = 0
        self._read_pos: int = 0

    def write(self,
        data: bytes | bytearray | memoryview,
    ) -> int:
        """Append data to the stream."""
        view = memoryview(data).cast("B")
        offset = 0
        total = len(view)

        while offset < total:
            if not self._chunks or len(self._chunks[-1]) == self.chunk_size:
                self._chunks.append(bytearray())
            curr_chunk = self._chunks[-1]
            space = self.chunk_size - len(curr_chunk)
            take = min(space, total - offset)
            curr_chunk.extend(view[offset : offset + take])
            offset += take
            self._write_pos += take

        return total

    def read(self,
        n: int = -1,
    ) -> bytes:
        """Read up to n bytes from the stream."""
        if n == 0 or self._read_pos >= self._write_pos:
            return b""

        to_read = (
            self._write_pos - self._read_pos
            if n < 0
            else min(n, self._write_pos - self._read_pos)
        )
        out = bytearray(to_read)
        out_offset = 0

        while out_offset < to_read:
            chunk_idx = self._read_pos // self.chunk_size
            in_chunk_offset = self._read_pos % self.chunk_size
            chunk = self._chunks[chunk_idx]
            avail = len(chunk) - in_chunk_offset
            take = min(avail, to_read - out_offset)
            out[out_offset : out_offset + take] = chunk[
                in_chunk_offset : in_chunk_offset + take
            ]
            self._read_pos += take
            out_offset += take

        return bytes(out)

    def getvalue(self) -> bytes:
        """Return all written bytes as a single bytes object."""
        return bytes(b"".join(self._chunks))

    def tell(self) -> int:
        """Return current read position."""
        return self._read_pos

    def readable(self) -> bool:
        return True

    def writable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def __enter__(self) -> ChunkedMemoryStream:
        return self

    def __exit__(self,
        *args: object,
    ) -> None:
        return None

    def seek(self,
        pos: int,
        whence: int = 0,
    ) -> int:
        """Set current read position relative to start (0), current (1), or end (2)."""
        if whence == 0:
            target = pos
        elif whence == 1:
            target = self._read_pos + pos
        elif whence == 2:
            target = self._write_pos + pos
        else:
            raise ValueError(f"invalid whence: {whence}")
        if not (0 <= target <= self._write_pos):
            raise ValueError(
                f"seek position {target} out of range (0..{self._write_pos})"
            )
        self._read_pos = target
        return self._read_pos

    def truncate(self,
        size: int | None = None,
    ) -> int:
        """Truncate the stream to at most size bytes (defaults to current position)."""
        target = self._read_pos if size is None else size
        if target < 0:
            raise ValueError("truncate size must be non-negative")
        if target >= self._write_pos:
            return self._write_pos
        keep_chunks = target // self.chunk_size
        rem = target % self.chunk_size
        if rem == 0:
            del self._chunks[keep_chunks:]
        else:
            del self._chunks[keep_chunks + 1 :]
            del self._chunks[keep_chunks][rem:]
        self._write_pos = target
        if self._read_pos > target:
            self._read_pos = target
        return target


__all__ = [
    "ChunkedMemoryStream",
    "MemoryChunkPool",
    "PoolStats",
    "SlidingByteBuffer",
]
