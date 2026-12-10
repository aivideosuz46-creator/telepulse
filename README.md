# TelePulse

[![PyPI version](https://img.shields.io/pypi/v/telepulse.svg)](https://pypi.org/project/telepulse/)
[![Python versions](https://img.shields.io/pypi/pyversions/telepulse.svg)](https://pypi.org/project/telepulse/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Stop button spam and stale timers in your Telegram bot. Zero dependencies, ~300 lines, works with any framework.**

TelePulse gives group and game bots two small building blocks:

- **`@throttle`**: a per-user anti-flood decorator (sliding window, optional temporary block).
- **`ScopedTimerManager`**: async timers keyed by scope (for example one per chat) where scheduling a new timer *replaces* the old one, so an outdated timer can never fire.

It uses only the Python standard library and works with `aiogram`, `pyTelegramBotAPI`, `python-telegram-bot`, or your own webhook handlers.

## The problem

Group and game bots tend to break in two ways:

1. **Spam.** Someone hammers an inline button or a command. You get duplicate DB writes, repeated replies, or Telegram `429 Too Many Requests`.
2. **Ghost timers.** A "round ends in 30s" timer fires after the game was restarted or finished, and the bot announces a result for a round that no longer exists.

TelePulse handles both in a few lines.

## Install

```bash
pip install telepulse
```

Requires Python 3.9+.

## Quick start

### Rate-limit a handler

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

This allows 3 calls per 5 seconds per user. If a user exceeds that, they are blocked for 10 seconds and `on_spam` is called instead of your handler.

### Timers that cannot go stale

```python
from telepulse import ScopedTimerManager

timers = ScopedTimerManager()

async def finish_round(chat_id: int, round_id: int) -> None:
    print(f"Chat {chat_id}: round {round_id} ended")

timers.schedule("chat:-100123:round", 30.0, finish_round, -100123, 1)
# The game restarts: this replaces the first timer. Round 1 never fires.
timers.schedule("chat:-100123:round", 30.0, finish_round, -100123, 2)

timers.remaining("chat:-100123:round")  # seconds left
timers.cancel("chat:-100123:round")     # game ended early
```

A full runnable example combining both is in [`examples/game_bot_example.py`](examples/game_bot_example.py).

## API

### `throttle(rate=3, per=5.0, block_for=0.0, key_func=None, on_limited=None)`

Decorator for sync or async handlers.

| Argument | Meaning |
|---|---|
| `rate` | Max calls allowed inside the window |
| `per` | Window length in seconds |
| `block_for` | If > 0, a user who exceeds the limit is blocked for this many seconds |
| `key_func` | `event -> hashable`. Default: `event.from_user.id`, then `event.chat.id`, or the value itself if it is an `int`/`str` |
| `on_limited` | Called as `on_limited(event, result)` when a call is rejected (may be async) |

Rejected calls return `None` and your handler is not run. The limiter is available as `handler.limiter`.

### `SlidingWindowLimiter(max_calls, period, block_duration=0.0)`

The engine behind `throttle`, usable directly.

- `check(key) -> LimitResult` records an attempt and tells you if it is allowed.
- `reset(key)` clears history and blocks for a key.
- `LimitResult` has `allowed`, `retry_after` (seconds) and `remaining`.

### `ScopedTimerManager`

| Method | Purpose |
|---|---|
| `schedule(scope, delay, callback, *args, **kwargs)` | Start a timer. Replaces any timer in the same scope. Returns its generation number |
| `cancel(scope)` | Cancel and invalidate the scope's timer |
| `cancel_all()` | Cancel every active timer |
| `remaining(scope)` | Seconds left, or `0.0` |
| `is_active(scope)` | Whether a timer is pending |

Each `schedule` or `cancel` bumps the scope's generation. A timer only runs its callback if its generation is still current, which is what prevents stale callbacks.

## Good to know

- State is **in memory and per process**. If you run several bot processes, each has its own counters and timers.
- `ScopedTimerManager` must be used inside a running asyncio event loop.
- Stale limiter entries are purged periodically, so memory does not grow without bound.
- The limiter is designed for single-threaded asyncio use and does not use locks.

## Development

```bash
git clone [https://github.com/aivideosuz46-creator/telepulse](https://github.com/aivideosuz46-creator/telepulse)
cd telepulse
PYTHONPATH=src python -m unittest discover -s tests -v
```

Issues and pull requests are welcome. If you use TelePulse in a bot, feel free to open an issue and say so.

## O'zbekcha qisqacha

TelePulse Telegram botlar uchun ikkita kichik vosita beradi: foydalanuvchi tugma yoki buyruqni spam qilishidan himoya (`@throttle`) va eskirib qolmaydigan taymerlar (`ScopedTimerManager`). Qo'shimcha kutubxona kerak emas: `pip install telepulse`.

## License

MIT. See [LICENSE](LICENSE).
