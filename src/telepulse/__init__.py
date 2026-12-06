"""TelePulse: Zero-dependency rate-limiting and scoped timer toolkit for Telegram bots."""

from .decorators import throttle
from .limiter import LimitResult, SlidingWindowLimiter
from .timers import ScopedTimerManager

__all__ = [
    "LimitResult",
    "SlidingWindowLimiter",
    "ScopedTimerManager",
    "throttle",
]

__version__ = "0.1.0"
