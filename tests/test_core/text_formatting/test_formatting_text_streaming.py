"""Wave 8 Sub-Wave 7A tests: formatting, text, streaming, and memory enhancements."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import asyncio
import time
import unittest

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.formatting import format_hex_dump, format_table, visible_width
from gunz_utils.memory import MemoryChunkPool, SlidingByteBuffer
from gunz_utils.streaming import (
    AsyncStreamBuffer,
    async_stream_batch,
    stream_batch,
    stream_dedupe_consecutive,
    stream_merge_sorted,
)
from gunz_utils.text import (
    levenshtein_distance,
    normalize_unicode,
    pluralize_count,
    redact_middle,
    strip_accents,
)


class TestFormattingTextStreaming(unittest.TestCase):
    def test_formatting_ansi_cjk_and_hex_dump(self) -> None:
        self.assertEqual(visible_width("\x1b[31mhi\x1b[0m"), 2)
        self.assertEqual(visible_width("日本"), 4)
        self.assertEqual(visible_width("e\u0301"), 1)

        table = format_table(["Name", "Status"], [["\x1b[32mok\x1b[0m", "done"]])
        lines = table.splitlines()
        self.assertEqual(visible_width(lines[0]), visible_width(lines[2]))

        dump = format_hex_dump(
            b"ABCDEF", bytes_per_line=4, base_offset=0x10, group_size=2, max_bytes=4
        )
        self.assertEqual(dump, "00000010  4142 4344  |ABCD|")

    def test_text_banded_levenshtein_and_helpers(self) -> None:
        self.assertEqual(levenshtein_distance("kitten", "sitting", max_distance=3), 3)
        self.assertEqual(levenshtein_distance("kitten", "sitting", max_distance=2), 3)
        self.assertEqual(levenshtein_distance("abcdef", "abcxyz", max_distance=1), 2)

        self.assertEqual(normalize_unicode("e\u0301", form="NFC"), "\u00e9")
        self.assertEqual(strip_accents("caf\u00e9"), "cafe")
        self.assertEqual(pluralize_count(1, "item"), "1 item")
        self.assertEqual(pluralize_count(2, "item"), "2 items")
        self.assertEqual(pluralize_count(2, "index", "indices"), "2 indices")
        self.assertEqual(redact_middle("abcdefgh"), "ab****gh")
        self.assertEqual(redact_middle("abc"), "***")

    def test_streaming_batch_merge_dedupe_and_async(self) -> None:
        def _slow() -> list[int]:
            return [1, 2, 3, 4]

        self.assertEqual(list(stream_batch(_slow(), 2)), [[1, 2], [3, 4]])
        self.assertEqual(list(stream_merge_sorted([1, 4], [2, 3])), [1, 2, 3, 4])
        self.assertEqual(list(stream_dedupe_consecutive([1, 1, 2, 2, 2, 1])), [1, 2, 1])

        def _timed_iter():
            yield 1
            time.sleep(0.03)
            yield 2

        batches = list(stream_batch(_timed_iter(), 10, max_interval=0.01))
        self.assertEqual(batches, [[1], [2]])

        async def _run_async() -> None:
            async def _agen():
                for x in (10, 20, 30):
                    yield x

            out = [b async for b in async_stream_batch(_agen(), 2)]
            self.assertEqual(out, [[10, 20], [30]])

            buf = AsyncStreamBuffer(max_bytes=4, block_when_full=True)
            await buf.write(b"abcd")
            writer = asyncio.create_task(buf.write(b"ef"))
            await asyncio.sleep(0.01)
            self.assertFalse(writer.done())
            first = await buf.read(4)
            self.assertEqual(first, b"abcd")
            await writer
            buf.write_eof()
            self.assertEqual(await buf.read(), b"ef")

        asyncio.run(_run_async())

    def test_memory_pool_stats_and_sliding_buffer(self) -> None:
        pool = MemoryChunkPool(chunk_size=8, max_chunks=2, zero_on_release=False)
        c1 = pool.acquire()
        c1[:] = b"12345678"
        pool.release(c1)
        c2 = pool.acquire()
        self.assertEqual(bytes(c2), b"12345678")
        st = pool.stats()
        self.assertEqual(
            (st.acquired, st.reused, st.allocated, st.released), (2, 1, 1, 1)
        )

        buf = SlidingByteBuffer(64)
        buf.write(b"hello\nworld")
        self.assertEqual(buf.consume_until(b"\n"), b"hello")
        self.assertEqual(buf.discard(3), 3)
        self.assertEqual(buf.read(), b"ld")


if __name__ == "__main__":
    unittest.main()
