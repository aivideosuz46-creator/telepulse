from __future__ import annotations

import functools
import inspect
import time
from typing import Any, Callable, Dict, Hashable, Iterable, Optional, Tuple, Union

from .limiter import LimitResult, MultiTierLimiter, SlidingWindowLimiter

LimiterType = Union[SlidingWindowLimiter, MultiTierLimiter]


def _default_key_extractor(event: Any) -> Hashable:
    """Extract user ID from aiogram / pyTelegramBotAPI update objects or raw IDs."""
    if isinstance(event, (int, str)):
        return event
    from_user = getattr(event, "from_user", None)
    if from_user is not None and hasattr(from_user, "id"):
        return from_user.id
    chat = getattr(event, "chat", None)
    if chat is not None and hasattr(chat, "id"):
        return chat.id
    return id(event)


def throttle(
    rate: int = 3,
    per: float = 5.0,
    block_for: float = 0.0,
    penalty_multiplier: float = 1.0,
    max_block_for: Optional[float] = None,
    tiers: Optional[Iterable[Tuple[int, float]]] = None,
    limiter: Optional[LimiterType] = None,
    key_func: Optional[Callable[[Any], Hashable]] = None,
    on_limited: Optional[Callable[[Any, LimitResult], Any]] = None,
    notify_once_per_block: bool = False,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator to rate-limit sync or async Telegram bot handlers."""
    if limiter is not None:
        active_limiter: LimiterType = limiter
    elif tiers is not None:
        active_limiter = MultiTierLimiter(
            tiers=tiers,
            block_duration=block_for,
            penalty_multiplier=penalty_multiplier,
            max_block_duration=max_block_for,
        )
    else:
        active_limiter = SlidingWindowLimiter(
            max_calls=rate,
            period=per,
            block_duration=block_for,
            penalty_multiplier=penalty_multiplier,
            max_block_duration=max_block_for,
        )

    extractor = key_func or _default_key_extractor
    notified_until: Dict[Hashable, float] = {}

    def _should_notify(key: Hashable, result: LimitResult) -> bool:
        if on_limited is None:
            return False
        if not notify_once_per_block:
            return True
        now = time.monotonic()
        if now >= notified_until.get(key, 0.0):
            notified_until[key] = now + max(result.retry_after, 0.05)
            return True
        return False

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(event: Any, *args: Any, **kwargs: Any) -> Any:
                key = extractor(event)
                result = active_limiter.check(key)
                if not result.allowed:
                    if _should_notify(key, result):
                        res = on_limited(event, result)  # type: ignore[misc]
                        if inspect.isawaitable(res):
                            await res
                    return None
                return await func(event, *args, **kwargs)

            async_wrapper.limiter = active_limiter  # type: ignore[attr-defined]
            return async_wrapper

        @functools.wraps(func)
        def sync_wrapper(event: Any, *args: Any, **kwargs: Any) -> Any:
            key = extractor(event)
            result = active_limiter.check(key)
            if not result.allowed:
                if _should_notify(key, result):
                    on_limited(event, result)  # type: ignore[misc]
                return None
            return func(event, *args, **kwargs)

        sync_wrapper.limiter = active_limiter  # type: ignore[attr-defined]
        return sync_wrapper

    return decorator
