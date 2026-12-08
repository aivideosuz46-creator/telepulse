import asyncio
import time
import unittest
from types import SimpleNamespace

from telepulse import (
    LimitResult,
    MultiTierLimiter,
    ScopedTimerManager,
    SlidingWindowLimiter,
    throttle,
)


class TestSlidingWindowLimiter(unittest.TestCase):
    def test_basic_window_and_reset(self) -> None:
        limiter = SlidingWindowLimiter(max_calls=2, period=0.2)
        r1 = limiter.check(101)
        r2 = limiter.check(101)
        r3 = limiter.check(101)

        self.assertTrue(r1.allowed)
        self.assertEqual(r1.remaining, 1)
        self.assertTrue(r2.allowed)
        self.assertEqual(r2.remaining, 0)
        self.assertFalse(r3.allowed)
        self.assertEqual(r3.violations, 1)

        limiter.reset(101)
        self.assertTrue(limiter.check(101).allowed)

    def test_escalating_penalty(self) -> None:
        limiter = SlidingWindowLimiter(
            max_calls=1,
            period=0.5,
            block_duration=0.1,
            penalty_multiplier=2.0,
            max_block_duration=0.35,
        )
        self.assertTrue(limiter.check("u1").allowed)

        v1 = limiter.check("u1")
        self.assertFalse(v1.allowed)
        self.assertEqual(v1.violations, 1)
        self.assertAlmostEqual(v1.retry_after, 0.1, delta=0.03)

        time.sleep(0.12)
        v2 = limiter.check("u1")
        self.assertFalse(v2.allowed)
        self.assertEqual(v2.violations, 2)
        self.assertAlmostEqual(v2.retry_after, 0.2, delta=0.03)


class TestMultiTierLimiter(unittest.TestCase):
    def test_burst_and_sustained_tiers(self) -> None:
        limiter = MultiTierLimiter(tiers=[(2, 0.1), (3, 1.0)])
        self.assertTrue(limiter.check(1).allowed)
        self.assertTrue(limiter.check(1).allowed)
        # Burst limit (2 per 0.1s) hit
        self.assertFalse(limiter.check(1).allowed)

        time.sleep(0.12)
        # Burst recovered, 3rd call in 1.0s succeeds
        self.assertTrue(limiter.check(1).allowed)
        # Sustained limit (3 per 1.0s) hit
        self.assertFalse(limiter.check(1).allowed)


class TestThrottleDecorator(unittest.TestCase):
    def test_sync_and_notify_once_per_block(self) -> None:
        warnings: list[LimitResult] = []

        @throttle(
            rate=1,
            per=0.5,
            block_for=0.15,
            on_limited=lambda msg, res: warnings.append(res),
            notify_once_per_block=True,
        )
        def handler(msg: SimpleNamespace) -> str:
            return "ok"

        user_msg = SimpleNamespace(from_user=SimpleNamespace(id=77))
        self.assertEqual(handler(user_msg), "ok")
        self.assertIsNone(handler(user_msg))
        self.assertIsNone(handler(user_msg))
        self.assertEqual(len(warnings), 1)

    def test_async_multitier_handler(self) -> None:
        async def run() -> None:
            @throttle(tiers=[(1, 0.1), (2, 1.0)])
            async def cmd(uid: int) -> int:
                return uid * 2

            self.assertEqual(await cmd(5), 10)
            self.assertIsNone(await cmd(5))
            await asyncio.sleep(0.12)
            self.assertEqual(await cmd(5), 10)

        asyncio.run(run())


class TestScopedTimerManager(unittest.TestCase):
    def test_generation_guard_and_active_scopes(self) -> None:
        async def run() -> None:
            timers = ScopedTimerManager()
            fired: list[str] = []

            async def cb(label: str) -> None:
                fired.append(label)

            timers.schedule("room_1", 0.08, cb, "old")
            self.assertEqual(timers.active_scopes(), ["room_1"])
            self.assertEqual(len(timers), 1)

            # Reschedule invalidates "old"
            timers.schedule("room_1", 0.05, cb, "new")
            await asyncio.sleep(0.11)
            self.assertEqual(fired, ["new"])
            self.assertEqual(len(timers), 0)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
