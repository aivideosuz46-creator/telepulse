"""Example showing how to combine @throttle and ScopedTimerManager in a group game bot."""

import asyncio
from dataclasses import dataclass

from telepulse import LimitResult, ScopedTimerManager, throttle


@dataclass
class FakeUser:
    id: int
    first_name: str


@dataclass
class FakeMessage:
    from_user: FakeUser
    text: str


timers = ScopedTimerManager()


async def notify_spam(msg: FakeMessage, result: LimitResult) -> None:
    print(f"[ANTI-FLOOD] {msg.from_user.first_name}, wait {result.retry_after}s!")


@throttle(rate=2, per=3.0, block_for=5.0, on_limited=notify_spam)
async def on_vote_command(msg: FakeMessage) -> None:
    print(f"[VOTE] {msg.from_user.first_name} cast a vote.")


async def end_game_round(chat_id: int, round_num: int) -> None:
    print(f"[TIMER] Chat {chat_id} - Round #{round_num} finished!")


async def main() -> None:
    user = FakeUser(id=101, first_name="Ali")
    msg = FakeMessage(from_user=user, text="/vote")

    for _ in range(4):
        await on_vote_command(msg)

    timers.schedule("chat:-100123:round", 2.0, end_game_round, -100123, 1)
    await asyncio.sleep(0.5)
    timers.schedule("chat:-100123:round", 1.0, end_game_round, -100123, 2)

    await asyncio.sleep(1.5)


if __name__ == "__main__":
    asyncio.run(main())
