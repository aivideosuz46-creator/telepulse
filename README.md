# TelePulse

[![PyPI version](https://img.shields.io/pypi/v/telepulse.svg)](https://pypi.org/project/telepulse/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)

Zero-dependency rate-limiting, escalating cooldown, and generation-guarded scoped timer toolkit for Telegram bots (`aiogram`, `pyTelegramBotAPI`, `python-telegram-bot`).

## Installation

```bash
pip install --upgrade telepulse
```

## Features in v0.2.0

- **Sliding Window & Multi-Tier Rate Limiting:** Combine burst limits (e.g. 2 msgs/sec) with sustained limits (e.g. 15 msgs/min) via `MultiTierLimiter` or `@throttle(tiers=[...])`.
- **Escalating Cooldown Penalties:** Automatically increase block duration on repeated spam (`penalty_multiplier=2.0`, `max_block_for=60.0`).
- **Spam-Safe Warnings (`notify_once_per_block`):** Warn throttled users once per cooldown window instead of flooding the chat.
- **Generation-Guarded Async Timers (`ScopedTimerManager`):** Prevent stale background timers from firing after a game phase or conversation state advances.
- **Zero External Dependencies:** Built purely on Python standard library (`time.monotonic`, `collections.deque`, `asyncio`).

## Quick Start

### 1. Multi-Tier Rate Limiting & Escalating Cooldowns

```python
from telepulse import throttle

@throttle(
    tiers=[(2, 1.0), (15, 60.0)],
    block_for=3.0,
    penalty_multiplier=2.0,
    max_block_for=60.0,
    notify_once_per_block=True,
    on_limited=lambda msg, res: msg.answer(
        f"Too fast! Try again in {res.retry_after:.1f}s (warning #{res.violations})."
    ),
)
async def handle_message(message):
    await message.answer("Processed!")
```

### 2. Generation-Guarded Scoped Timers

```python
import asyncio
from telepulse import ScopedTimerManager

timers = ScopedTimerManager()

async def on_round_timeout(chat_id: int, round_num: int):
    print(f"Chat {chat_id}: Round {round_num} ended!")

async def main():
    timers.schedule("room:42", 30.0, on_round_timeout, 42, 1)
    timers.schedule("room:42", 10.0, on_round_timeout, 42, 2)
    await asyncio.sleep(10.5)

asyncio.run(main())
```

## API Overview

| Component | Purpose |
| :--- | :--- |
| `SlidingWindowLimiter` | Single-window rate limiter with optional escalating `block_duration` and `penalty_multiplier`. |
| `MultiTierLimiter` | Combines multiple `(max_calls, period)` tiers (e.g. burst + sustained limits). |
| `@throttle(...)` | Sync/async handler decorator with automatic user/chat ID extraction and `notify_once_per_block`. |
| `ScopedTimerManager` | Cancellable, generation-guarded async timer scheduler (`schedule`, `cancel`, `active_scopes`). |
| `LimitResult` | Immutable check result containing `.allowed`, `.retry_after`, `.remaining`, and `.violations`. |

## License

MIT
