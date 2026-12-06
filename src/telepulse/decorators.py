from __future__ import annotations

import functools
import inspect
from typing import Any, Callable, Hashable, Optional

from .limiter import LimitResult, SlidingWindowLimiter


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
    key_func: Optional[Callable[[Any], Hashable]] = None,
    on_limited: Optional[Callable[[Any, LimitResult], Any]] = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator to rate-limit sync or async Telegram bot handlers."""
    limiter = SlidingWindowLimiter(
        max_calls=rate,
        period=per,
        block_duration=block_for,
    )
    extractor = key_func or _default_key_extractor

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(event: Any, *args: Any, **kwargs: Any) -> Any:
                key = extractor(event)
                result = limiter.check(key)
                if not result.allowed:
                    if on_limited is not None:
                        res = on_limited(event, result)
                        if inspect.isawaitable(res):
                            await res
                    return None
                return await func(event, *args, **kwargs)

            async_wrapper.limiter = limiter  # type: ignore[attr-defined]
            return async_wrapper

        @functools.wraps(func)
        def sync_wrapper(event: Any, *args: Any, **kwargs: Any) -> Any:
            key = extractor(event)
            result = limiter.check(key)
            if not result.allowed:
                if on_limited is not None:
                    on_limited(event, result)
                return None
            return func(event, *args, **kwargs)

        sync_wrapper.limiter = limiter  # type: ignore[attr-defined]
        return sync_wrapper

    return decorator
