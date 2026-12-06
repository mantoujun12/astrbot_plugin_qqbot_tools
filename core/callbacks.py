"""Shared async callback helpers for sync progress and structured events.

Both syncers accept optional progress/event callbacks. Callback failures
(unsupported adapter, network issues, closed session) must never abort an
ongoing sync, so emission is centralized here.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from astrbot.api import logger

from .constants import LOG_TAG
from .i18n import t
from .log_stream import log_message

# Progress callback: receives one formatted progress message; the caller
# decides how to surface it.
ProgressCallback = Callable[[str], Awaitable[None]]

# Structured event callback for the dashboard's progress rendering.
EventCallback = Callable[[dict[str, Any]], Awaitable[None]]


async def emit_progress(callback: ProgressCallback | None, message: str) -> None:
    """Fire the progress callback; failures are logged, never raised."""
    if callback is None:
        return
    try:
        await callback(message)
    except Exception as exc:
        log_message(logger, "warning", f"{LOG_TAG} {t('log.progress_callback_failed', exc=exc)}")


async def emit_event(callback: EventCallback | None, event: dict[str, Any]) -> None:
    """Fire the structured event callback; failures are logged, never raised."""
    if callback is None:
        return
    try:
        await callback(event)
    except Exception as exc:
        log_message(logger, "warning", f"{LOG_TAG} {t('log.event_callback_failed', exc=exc)}")


__all__ = ["EventCallback", "ProgressCallback", "emit_event", "emit_progress"]
