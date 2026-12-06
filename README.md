# TelePulse

[![PyPI version](https://img.shields.io/pypi/v/telepulse.svg)](https://pypi.org/project/telepulse/)
[![Python versions](https://img.shields.io/pypi/pyversions/telepulse.svg)](https://pypi.org/project/telepulse/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://github.com/aivideosuz46-creator/telepulse/blob/main/LICENSE)

**TelePulse** is a lightweight, zero-dependency Python toolkit providing memory-bounded **anti-flood rate limiting** and **generation-guarded scoped async timers** for Telegram bots (`aiogram`, `pyTelegramBotAPI`, `python-telegram-bot`, or custom webhook handlers).

## Why TelePulse?

Group and game Telegram bots frequently suffer from two reliability bottlenecks:
1. **Button & Command Spam:** Users rapidly tapping inline buttons or spamming commands, triggering Telegram `429 Too Many Requests` errors or duplicate database writes.
2. **Stale / Overlapping Timers:** Round or session timers that fire *after* a game has already restarted or ended, causing ghost notifications and race conditions.

TelePulse solves both with pure Python standard library primitives (`time.monotonic`, `collections.deque`, `asyncio`).

## Installation

```bash
pip install telepulse
```

## Quick Start

### 1. Anti-Flood Decorator (`@throttle`)

```python
from aiogram import Router, types
from telepulse import LimitResult, throttle

router = Router()

async def on_spam(message: types.Message, result: LimitResult) -> None:
    await message.answer(f"Too fast! Try again in {result.retry_after}s.")

@router.message()
@throttle(rate=3, per=5.0, block_for=10.0, on_limited=on_spam)
async def handle_message(message: types.Message) -> None:
    await message.answer("Action accepted!")
```

### 2. Generation-Guarded Scoped Timers (`ScopedTimerManager`)

```python
from telepulse import ScopedTimerManager

timers = ScopedTimerManager()

async def finish_round(chat_id: int, round_id: int) -> None:
    print(f"Chat {chat_id}: Round {round_id} ended!")

timers.schedule("chat:-100123:round", 30.0, finish_round, -100123, 1)
timers.schedule("chat:-100123:round", 30.0, finish_round, -100123, 2)
```

## Running Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## License

MIT License — see [LICENSE](LICENSE) for details.
