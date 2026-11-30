"""Background sync execution with a replayable progress event buffer.

The view's sync entry needs asynchronous progress feedback; this module
provides:

- a single-flight guard: only one sync run at a time, duplicate triggers get
  `False`, so the QQ API is never hammered;
- an in-memory event buffer with monotonically increasing `seq`, letting SSE
  subscribers attach/resume by cursor;
- a `asyncio.create_task` background task: view disconnects or reloads do not
  affect the run itself.

The buffer lives in process memory and is cleared on plugin reload, which is
acceptable.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from astrbot.api import logger

from .constants import LOG_TAG
from .i18n import t
from .log_stream import log_message

# A run receives an "emit one structured event" callback and returns the
# orchestration result.
SyncRunCallable = Callable[[Callable[[dict[str, Any]], Awaitable[None]]], Awaitable[Any]]


class SyncRunner:
    """Single-flight background sync task plus replayable progress events."""

    def __init__(self) -> None:
        # asyncio primitives bind the event loop lazily on Python 3.10+, so
        # creating them here is safe.
        self._condition = asyncio.Condition()
        self._task: asyncio.Task[None] | None = None
        self._events: list[dict[str, Any]] = []
        self._seq = 0
        self._running = False

    @property
    def running(self) -> bool:
        """Whether a sync run is currently active."""
        return self._running

    @property
    def last_seq(self) -> int:
        """The largest emitted seq, for subscriber resumption."""
        return self._seq

    def start(self, run: SyncRunCallable) -> bool:
        """Start one run; returns False while another run is active.

        The event buffer is cleared at the start of each run while `seq` keeps
        increasing, so subscribers of the previous round still receive new
        events once their cursor falls behind.
        """
        if self._running:
            return False
        self._events = []
        self._running = True
        self._task = asyncio.create_task(self._execute(run))
        return True

    async def _execute(self, run: SyncRunCallable) -> None:
        """Execute the run, converting exceptions into a finish event so
        subscribers always terminate."""
        try:
            await run(self._append)
        except Exception as exc:
            log_message(
                logger,
                "error",
                f"{LOG_TAG} {t('log.sync_task_failed', exc=exc)}",
                exc_info=True,
            )
            await self._append(
                {
                    "type": "finish",
                    "ok": False,
                    "reason": "exception",
                    "error": str(exc),
                }
            )
        else:
            # The orchestrator normally emits its own finish; this is a safety net.
            if not self._events or self._events[-1].get("type") != "finish":
                await self._append({"type": "finish", "ok": True, "reason": "done"})
        finally:
            self._running = False
            await self._notify()

    async def _append(self, event: dict[str, Any]) -> None:
        """Append one event and wake every subscriber."""
        async with self._condition:
            self._seq += 1
            payload = dict(event)
            payload["seq"] = self._seq
            self._events.append(payload)
            self._condition.notify_all()

    async def _notify(self) -> None:
        """Wake every subscriber for state changes that produce no event."""
        async with self._condition:
            self._condition.notify_all()

    async def join(self) -> None:
        """Wait for the current run to finish (returns immediately if idle)."""
        task = self._task
        if task is not None and not task.done():
            await task

    async def cancel(self) -> None:
        """Cancel the active run (plugin unload), so it cannot keep writing
        to QQ after teardown."""
        task = self._task
        if task is None or task.done():
            return
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    async def stream(self, since: int = 0) -> AsyncIterator[dict[str, Any]]:
        """Yield events with seq > since; ends once the run is done and the
        buffer is drained.

        A subscriber that cannot receive a finish event (buffer cleared by a
        reload, run cancelled, etc.) gets a synthetic `reason="idle"` finish:
        the host bridge does not signal a cleanly closed SSE stream, so without
        a terminal event the frontend would stay in "running" forever.
        """
        cursor = max(0, int(since))
        while True:
            pending: list[dict[str, Any]] = []
            finished = False
            async with self._condition:
                pending = [event for event in self._events if event["seq"] > cursor]
                if not pending and self._running:
                    await self._condition.wait()
                    continue
                if pending:
                    cursor = pending[-1]["seq"]
                    finished = pending[-1].get("type") == "finish"
                else:
                    # Nothing to send and no run active: the stream is over.
                    finished = True
                    # The subscriber never saw a finish when the buffer is
                    # empty (reload) or its tail is not a finish (cancelled
                    # run); a cursor past the whole buffer (stale lastSeq from
                    # before a reload) gets the same treatment.
                    tail = self._events[-1] if self._events else None
                    if tail is None or tail.get("type") != "finish" or tail["seq"] < cursor:
                        pending = [
                            {
                                "type": "finish",
                                "seq": self._seq,
                                "ok": False,
                                "reason": "idle",
                            }
                        ]
            for event in pending:
                yield event
            if finished:
                return


__all__ = ["SyncRunCallable", "SyncRunner"]
