"""TelePulse: Zero-dependency rate-limiting and scoped timer toolkit for Telegram bots."""

from .decorators import throttle
from .limiter import LimitResult, MultiTierLimiter, SlidingWindowLimiter
from .timers import ScopedTimerManager

__all__ = [
    "LimitResult",
    "MultiTierLimiter",
    "SlidingWindowLimiter",
    "ScopedTimerManager",
    "throttle",
]

__version__ = "0.2.0"
