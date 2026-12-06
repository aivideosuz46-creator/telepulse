from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, Hashable


@dataclass(frozen=True)
class LimitResult:
    """Outcome of a rate-limit check."""

    allowed: bool
    retry_after: float = 0.0
    remaining: int = 0


class SlidingWindowLimiter:
    """Thread-safe, memory-bounded sliding window rate limiter."""

    def __init__(
        self,
        max_calls: int,
        period: float,
        block_duration: float = 0.0,
        cleanup_interval: int = 256,
    ) -> None:
        if max_calls <= 0:
            raise ValueError("max_calls must be greater than 0")
        if period <= 0:
            raise ValueError("period must be greater than 0")
        if block_duration < 0:
            raise ValueError("block_duration cannot be negative")

        self.max_calls = max_calls
        self.period = float(period)
        self.block_duration = float(block_duration)
        self._cleanup_interval = max(16, cleanup_interval)

        self._events: Dict[Hashable, Deque[float]] = {}
        self._blocked_until: Dict[Hashable, float] = {}
        self._checks = 0

    def check(self, key: Hashable) -> LimitResult:
        """Record an attempt for `key` and return whether it is permitted."""
        now = time.monotonic()
        self._checks += 1
        if self._checks % self._cleanup_interval == 0:
            self._purge_expired(now)

        blocked_until = self._blocked_until.get(key)
        if blocked_until is not None:
            if now < blocked_until:
                return LimitResult(
                    allowed=False,
                    retry_after=round(blocked_until - now, 3),
                    remaining=0,
                )
            del self._blocked_until[key]

        bucket = self._events.get(key)
        if bucket is None:
            bucket = deque()
            self._events[key] = bucket

        cutoff = now - self.period
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= self.max_calls:
            if self.block_duration > 0:
                self._blocked_until[key] = now + self.block_duration
                retry_after = self.block_duration
            else:
                retry_after = max(0.0, (bucket[0] + self.period) - now)
            return LimitResult(
                allowed=False,
                retry_after=round(retry_after, 3),
                remaining=0,
            )

        bucket.append(now)
        return LimitResult(
            allowed=True,
            retry_after=0.0,
            remaining=self.max_calls - len(bucket),
        )

    def reset(self, key: Hashable) -> None:
        """Clear rate-limit history and active blocks for `key`."""
        self._events.pop(key, None)
        self._blocked_until.pop(key, None)

    def _purge_expired(self, now: float) -> None:
        cutoff = now - self.period
        stale_keys = [
            k for k, dq in self._events.items() if not dq or dq[-1] <= cutoff
        ]
        for k in stale_keys:
            del self._events[k]

        expired_blocks = [
            k for k, until in self._blocked_until.items() if now >= until
        ]
        for k in expired_blocks:
            del self._blocked_until[k]
