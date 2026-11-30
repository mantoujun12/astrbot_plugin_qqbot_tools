"""插件日志的内存缓冲与实时订阅。

各模块通过 log_message 调用 AstrBot logger，并显式写入本插件缓冲区。
不安装宿主日志收集器，避免把宿主和其他插件的日志暴露给面板。
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime
from threading import Lock
from traceback import format_exc
from typing import Any, Literal
from uuid import uuid4

from .constants import LOG_TAG

DEFAULT_LOG_BUFFER_CAPACITY = 1000
DEFAULT_LOG_HEARTBEAT_SECONDS = 15.0
DEFAULT_LOG_MAX_SUBSCRIBERS = 32
MAX_LOG_ENTRY_CHARS = 32 * 1024

LogLevel = Literal["debug", "info", "warning", "error", "critical"]
_active_buffer: LogBuffer | None = None


@dataclass(frozen=True)
class LogEntry:
    """一条供 dashboard 展示的插件日志。"""

    seq: int
    timestamp: str
    level: LogLevel
    message: str
    traceback: str = ""

    def as_event(self) -> dict[str, Any]:
        """转换为 SSE JSON 载荷。"""
        event: dict[str, Any] = {
            "type": "log",
            "seq": self.seq,
            "timestamp": self.timestamp,
            "level": self.level,
            "message": self.message,
        }
        if self.traceback:
            event["traceback"] = self.traceback
        return event


class LogSubscriberLimitError(RuntimeError):
    """日志流并发订阅数已达到上限。"""


class LogBuffer:
    """线程安全的插件日志环形缓冲与异步订阅源。"""

    def __init__(
        self,
        capacity: int = DEFAULT_LOG_BUFFER_CAPACITY,
        heartbeat_seconds: float = DEFAULT_LOG_HEARTBEAT_SECONDS,
        max_subscribers: int = DEFAULT_LOG_MAX_SUBSCRIBERS,
    ) -> None:
        if capacity < 1:
            raise ValueError("capacity must be positive")
        if heartbeat_seconds <= 0:
            raise ValueError("heartbeat_seconds must be positive")
        if max_subscribers < 1:
            raise ValueError("max_subscribers must be positive")
        self._entries: deque[LogEntry] = deque(maxlen=capacity)
        self._lock = Lock()
        self._waiters: dict[asyncio.Event, asyncio.AbstractEventLoop] = {}
        self._max_subscribers = max_subscribers
        self._active_subscribers = 0
        self._seq = 0
        self._stream_id = uuid4().hex
        self._closed = False
        self._heartbeat_seconds = heartbeat_seconds

    @property
    def stream_id(self) -> str:
        """当前缓冲区实例的标识，用于识别插件重新加载。"""
        return self._stream_id

    @property
    def last_seq(self) -> int:
        """已记录的最大序号。"""
        with self._lock:
            return self._seq

    def add(self, level: LogLevel, message: str, *, traceback: str = "") -> None:
        """写入一条由插件显式记录的日志。"""
        if not message.startswith(LOG_TAG):
            return

        message = message[len(LOG_TAG) :].lstrip() or LOG_TAG
        message, traceback = _truncate_entry(message, traceback)
        timestamp = datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")

        with self._lock:
            if self._closed:
                return
            self._seq += 1
            entry = LogEntry(
                seq=self._seq,
                timestamp=timestamp,
                level=level,
                message=message,
                traceback=traceback,
            )
            self._entries.append(entry)
            waiters = list(self._waiters.items())
        self._wake(waiters)

    def close(self) -> None:
        """停止记录并唤醒所有等待中的订阅者。"""
        with self._lock:
            self._closed = True
            waiters = list(self._waiters.items())
        self._wake(waiters)

    async def follow(
        self,
        since: int = 0,
        *,
        heartbeat_seconds: float | None = None,
    ) -> AsyncIterator[LogEntry | None]:
        """从 ``seq > since`` 开始产出日志；空闲时以 ``None`` 表示心跳。"""
        cursor = max(0, int(since))
        interval = self._heartbeat_seconds if heartbeat_seconds is None else heartbeat_seconds
        if interval <= 0:
            raise ValueError("heartbeat_seconds must be positive")

        with self._lock:
            if self._active_subscribers >= self._max_subscribers:
                raise LogSubscriberLimitError("maximum log stream subscribers reached")
            self._active_subscribers += 1

        loop = asyncio.get_running_loop()
        try:
            while True:
                event = asyncio.Event()
                with self._lock:
                    pending = [entry for entry in self._entries if entry.seq > cursor]
                    closed = self._closed
                    if not pending and not closed:
                        self._waiters[event] = loop

                if pending:
                    cursor = pending[-1].seq
                    for entry in pending:
                        yield entry
                    continue
                if closed:
                    return

                try:
                    await asyncio.wait_for(event.wait(), timeout=interval)
                except asyncio.TimeoutError:  # noqa: UP041 - Python 3.10 alias
                    yield None
                finally:
                    with self._lock:
                        self._waiters.pop(event, None)
        finally:
            with self._lock:
                self._active_subscribers -= 1

    @staticmethod
    def _wake(waiters: list[tuple[asyncio.Event, asyncio.AbstractEventLoop]]) -> None:
        for event, loop in waiters:
            if loop.is_closed():
                continue
            try:
                loop.call_soon_threadsafe(event.set)
            except RuntimeError:
                pass


def set_log_buffer(buffer: LogBuffer | None) -> None:
    """设置接收插件显式日志的缓冲区。"""
    global _active_buffer
    _active_buffer = buffer


def log_message(
    host_logger: Any,
    level: LogLevel,
    message: str,
    *,
    exc_info: bool = False,
) -> None:
    """通过 AstrBot logger 输出，并同步写入当前插件日志缓冲区。"""
    log_method = getattr(host_logger, level)
    if exc_info:
        log_method(message, exc_info=True)
    else:
        log_method(message)

    buffer = _active_buffer
    if buffer is not None:
        buffer.add(level, message, traceback=format_exc().rstrip() if exc_info else "")


def _truncate_entry(message: str, traceback: str) -> tuple[str, str]:
    from .i18n import t

    marker = f"\n{t('log.stream_entry_truncated')}"
    budget = MAX_LOG_ENTRY_CHARS - len(marker)
    if len(message) + len(traceback) <= budget:
        return message, traceback

    message = message[:budget]
    remaining = budget - len(message)
    traceback = traceback[:remaining]
    if traceback:
        traceback = f"{traceback}{marker}"
    else:
        message = f"{message}{marker}"
    return message, traceback


__all__ = [
    "DEFAULT_LOG_BUFFER_CAPACITY",
    "DEFAULT_LOG_HEARTBEAT_SECONDS",
    "DEFAULT_LOG_MAX_SUBSCRIBERS",
    "LogBuffer",
    "LogEntry",
    "LogLevel",
    "LogSubscriberLimitError",
    "MAX_LOG_ENTRY_CHARS",
    "log_message",
    "set_log_buffer",
]
