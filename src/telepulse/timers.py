from __future__ import annotations

import asyncio
import time
from typing import Any, Awaitable, Callable, Dict, List

AsyncCallback = Callable[..., Awaitable[Any]]


class ScopedTimerManager:
    """Manages cancellable, generation-guarded async timers keyed by scope ID."""

    def __init__(self) -> None:
        self._tasks: Dict[str, asyncio.Task[Any]] = {}
        self._generations: Dict[str, int] = {}
        self._deadlines: Dict[str, float] = {}

    def schedule(
        self,
        scope: str,
        delay: float,
        callback: AsyncCallback,
        *args: Any,
        **kwargs: Any,
    ) -> int:
        """Schedule `callback` after `delay` seconds under `scope`."""
        if delay < 0:
            raise ValueError("delay cannot be negative")

        self._cancel_task_only(scope)
        generation = self._generations.get(scope, 0) + 1
        self._generations[scope] = generation
        self._deadlines[scope] = time.monotonic() + delay

        task = asyncio.create_task(
            self._runner(scope, generation, delay, callback, args, kwargs)
        )
        self._tasks[scope] = task
        return generation

    def cancel(self, scope: str) -> bool:
        """Cancel an active timer for `scope` and invalidate its generation."""
        self._generations[scope] = self._generations.get(scope, 0) + 1
        self._deadlines.pop(scope, None)
        return self._cancel_task_only(scope)

    def cancel_all(self) -> int:
        """Cancel all active timers across all scopes."""
        scopes = list(self._tasks.keys())
        cancelled = 0
        for scope in scopes:
            if self.cancel(scope):
                cancelled += 1
        return cancelled

    def remaining(self, scope: str) -> float:
        """Return seconds remaining for `scope`, or 0.0 if inactive."""
        deadline = self._deadlines.get(scope)
        if deadline is None:
            return 0.0
        rem = deadline - time.monotonic()
        return round(rem, 3) if rem > 0 else 0.0

    def is_active(self, scope: str) -> bool:
        """Return True if `scope` currently has a pending timer."""
        task = self._tasks.get(scope)
        return task is not None and not task.done()

    def active_scopes(self) -> List[str]:
        """Return a list of scopes with currently pending timers."""
        return [s for s, t in self._tasks.items() if not t.done()]

    def __len__(self) -> int:
        return len(self.active_scopes())

    def _cancel_task_only(self, scope: str) -> bool:
        task = self._tasks.pop(scope, None)
        if task is not None and not task.done():
            task.cancel()
            return True
        return False

    async def _runner(
        self,
        scope: str,
        generation: int,
        delay: float,
        callback: AsyncCallback,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
    ) -> None:
        try:
            await asyncio.sleep(delay)
            if self._generations.get(scope) != generation:
                return
            self._tasks.pop(scope, None)
            self._deadlines.pop(scope, None)
            await callback(*args, **kwargs)
        except asyncio.CancelledError:
            return
