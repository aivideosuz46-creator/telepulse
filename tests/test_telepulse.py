import asyncio
import time
import unittest

from telepulse import ScopedTimerManager, SlidingWindowLimiter, throttle


class TestSlidingWindowLimiter(unittest.TestCase):
    def test_allows_within_limit_and_blocks_excess(self) -> None:
        limiter = SlidingWindowLimiter(max_calls=2, period=1.0)
        self.assertTrue(limiter.check("user_1").allowed)
        self.assertTrue(limiter.check("user_1").allowed)

        blocked = limiter.check("user_1")
        self.assertFalse(blocked.allowed)
        self.assertGreater(blocked.retry_after, 0.0)

    def test_recovers_after_window(self) -> None:
        limiter = SlidingWindowLimiter(max_calls=1, period=0.05)
        self.assertTrue(limiter.check(42).allowed)
        self.assertFalse(limiter.check(42).allowed)
        time.sleep(0.06)
        self.assertTrue(limiter.check(42).allowed)

    def test_block_duration_penalty(self) -> None:
        limiter = SlidingWindowLimiter(max_calls=1, period=0.05, block_duration=0.15)
        self.assertTrue(limiter.check("u").allowed)
        res = limiter.check("u")
        self.assertFalse(res.allowed)
        self.assertGreaterEqual(res.retry_after, 0.1)


class TestScopedTimerManager(unittest.IsolatedAsyncioTestCase):
    async def test_timer_executes_and_replaces_previous_scope(self) -> None:
        timers = ScopedTimerManager()
        log: list[str] = []

        async def record(label: str) -> None:
            log.append(label)

        timers.schedule("chat:100:round", 0.08, record, "stale_round")
        await asyncio.sleep(0.02)
        timers.schedule("chat:100:round", 0.05, record, "active_round")

        await asyncio.sleep(0.09)
        self.assertEqual(log, ["active_round"])

    async def test_cancel_prevents_callback(self) -> None:
        timers = ScopedTimerManager()
        fired = False

        async def trigger() -> None:
            nonlocal fired
            fired = True

        timers.schedule("game:1", 0.05, trigger)
        self.assertTrue(timers.is_active("game:1"))
        self.assertTrue(timers.cancel("game:1"))
        await asyncio.sleep(0.07)
        self.assertFalse(fired)


class TestThrottleDecorator(unittest.IsolatedAsyncioTestCase):
    async def test_async_throttle_decorator(self) -> None:
        calls = 0

        @throttle(rate=2, per=1.0)
        async def handle_click(user_id: int) -> str:
            nonlocal calls
            calls += 1
            return "ok"

        self.assertEqual(await handle_click(777), "ok")
        self.assertEqual(await handle_click(777), "ok")
        self.assertIsNone(await handle_click(777))
        self.assertEqual(calls, 2)


if __name__ == "__main__":
    unittest.main()
