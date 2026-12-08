from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass
from typing import Deque, Dict, Hashable, Iterable, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class LimitResult:
    """Outcome of a rate-limit check."""

    allowed: bool
    retry_after: float = 0.0
    remaining: int = 0
    violations: int = 0


class SlidingWindowLimiter:
    """Memory-bounded sliding window rate limiter with optional escalating penalties."""

    def __init__(
        self,
        max_calls: int,
        period: float,
        block_duration: float = 0.0,
        penalty_multiplier: float = 1.0,
        max_block_duration: Optional[float] = None,
        cleanup_interval: int = 256,
    ) -> None:
        if max_calls <= 0:
            raise ValueError("max_calls must be greater than 0")
        if period <= 0:
            raise ValueError("period must be greater than 0")
        if block_duration < 0:
            raise ValueError("block_duration cannot be negative")
        if penalty_multiplier < 1.0:
            raise ValueError("penalty_multiplier must be >= 1.0")
        if max_block_duration is not None and max_block_duration < block_duration:
            raise ValueError("max_block_duration cannot be less than block_duration")

        self.max_calls = max_calls
        self.period = float(period)
        self.block_duration = float(block_duration)
        self.penalty_multiplier = float(penalty_multiplier)
        self.max_block_duration = (
            float(max_block_duration) if max_block_duration is not None else None
        )
        self._cleanup_interval = max(16, cleanup_interval)

        self._events: Dict[Hashable, Deque[float]] = {}
        self._blocked_until: Dict[Hashable, float] = {}
        self._violations: Dict[Hashable, int] = {}
        self._checks = 0

    def _compute_block_time(self, violations: int) -> float:
        if self.block_duration <= 0:
            return 0.0
        duration = self.block_duration * (self.penalty_multiplier ** max(0, violations - 1))
        if self.max_block_duration is not None:
            duration = min(duration, self.max_block_duration)
        return duration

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
                    violations=self._violations.get(key, 1),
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
            violations = self._violations.get(key, 0) + 1
            self._violations[key] = violations
            block_time = self._compute_block_time(violations)

            if block_time > 0:
                self._blocked_until[key] = now + block_time
                retry_after = block_time
            else:
                retry_after = max(0.0, (bucket[0] + self.period) - now)

            return LimitResult(
                allowed=False,
                retry_after=round(retry_after, 3),
                remaining=0,
                violations=violations,
            )

        bucket.append(now)
        return LimitResult(
            allowed=True,
            retry_after=0.0,
            remaining=self.max_calls - len(bucket),
            violations=self._violations.get(key, 0),
        )

    def reset(self, key: Hashable) -> None:
        """Clear rate-limit history, violations, and active blocks for `key`."""
        self._events.pop(key, None)
        self._blocked_until.pop(key, None)
        self._violations.pop(key, None)

    def _purge_expired(self, now: float) -> None:
        cutoff = now - self.period
        stale_keys = [
            k for k, dq in self._events.items() if not dq or dq[-1] <= cutoff
        ]
        for k in stale_keys:
            del self._events[k]
            if k not in self._blocked_until:
                self._violations.pop(k, None)

        expired_blocks = [
            k for k, until in self._blocked_until.items() if now >= until
        ]
        for k in expired_blocks:
            del self._blocked_until[k]


class MultiTierLimiter:
    """Combines multiple rate-limit tiers (e.g. burst per second + sustained per minute)."""

    def __init__(
        self,
        tiers: Iterable[Tuple[int, float] | SlidingWindowLimiter],
        block_duration: float = 0.0,
        penalty_multiplier: float = 1.0,
        max_block_duration: Optional[float] = None,
    ) -> None:
        built: List[SlidingWindowLimiter] = []
        for tier in tiers:
            if isinstance(tier, SlidingWindowLimiter):
                built.append(tier)
            else:
                max_calls, period = tier
                built.append(
                    SlidingWindowLimiter(
                        max_calls=max_calls,
                        period=period,
                        block_duration=block_duration,
                        penalty_multiplier=penalty_multiplier,
                        max_block_duration=max_block_duration,
                    )
                )
        if not built:
            raise ValueError("MultiTierLimiter requires at least one tier")
        self.tiers: Sequence[SlidingWindowLimiter] = tuple(built)

    def check(self, key: Hashable) -> LimitResult:
        """Evaluate all tiers; fails fast if any tier is exceeded."""
        results: List[LimitResult] = []
        for limiter in self.tiers:
            res = limiter.check(key)
            if not res.allowed:
                return res
            results.append(res)

        min_remaining = min(r.remaining for r in results)
        max_violations = max(r.violations for r in results)
        return LimitResult(
            allowed=True,
            retry_after=0.0,
            remaining=min_remaining,
            violations=max_violations,
        )

    def reset(self, key: Hashable) -> None:
        """Reset state across all tiers for `key`."""
        for limiter in self.tiers:
            limiter.reset(key)
