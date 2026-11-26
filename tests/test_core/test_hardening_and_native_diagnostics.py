"""Tests for native diagnostics, CLI help, FSM bounds, queue close, and leases."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import asyncio
import io
import unittest

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from gunz_utils.async_utils import AsyncBoundedQueue, AsyncQueueClosed
from gunz_utils.cli_utils import SimpleArgParser
from gunz_utils.diagnostics import has_native_accel, native_accel_status
from gunz_utils.leases import LeaseToken
from gunz_utils.state_machine import StateMachine


class TestHardeningAndNativeDiagnostics(unittest.TestCase):
    def test_native_accel_diagnostics(self) -> None:
        status = native_accel_status()
        self.assertIn("loaded", status)
        self.assertIn("kernels", status)
        self.assertEqual(has_native_accel(), bool(status["loaded"]))

    def test_cli_help_configurable_output_without_exit(self) -> None:
        buf = io.StringIO()
        parser = SimpleArgParser(prog="demo", exit_on_help=False, output=buf)
        parser.add_flag("verbose", short="v")
        res = parser.parse_args(["--help"])
        self.assertTrue(res.get("help"))
        self.assertIn("Usage: demo", buf.getvalue())

    def test_state_machine_clock_and_bounded_history(self) -> None:
        ticks = iter([10.0, 20.0, 30.0])
        fsm = StateMachine("a", max_history=2, clock=lambda: next(ticks))
        fsm.add_state("b")
        fsm.add_transition("go", "a", "b")
        fsm.add_transition("back", "b", "a")
        fsm.trigger("go")
        fsm.trigger("back")
        fsm.trigger("go")
        hist = fsm.history
        self.assertEqual(len(hist), 2)
        self.assertEqual([h.timestamp for h in hist], [20.0, 30.0])

    def test_lease_is_expired_at(self) -> None:
        rec = LeaseToken(
            holder_id="worker-1",
            expiry_epoch=100.0,
            fencing_token=1,
        )
        self.assertFalse(rec.is_expired_at(99.9))
        self.assertTrue(rec.is_expired_at(100.0))

    def test_async_bounded_queue_close(self) -> None:
        async def _run() -> None:
            q: AsyncBoundedQueue[int] = AsyncBoundedQueue(2)
            await q.put(1)
            await q.close()
            self.assertTrue(q.is_closed)
            self.assertEqual(await q.get(), 1)
            with self.assertRaises(AsyncQueueClosed):
                await q.get()
            with self.assertRaises(AsyncQueueClosed):
                await q.put(2)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
