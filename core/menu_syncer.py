"""Sync per-robot C2C custom menus to the QQ official bot.

For every robot with the menu enabled: read the remote menu, compare it with
the configured target, and PUT only when they differ (the remote menu is the
source of truth — local digests may be stale or may have failed to persist
after a successful PUT). Robots with the menu disabled are skipped; disabling
does not clear the remote menu.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

from astrbot.api import logger

from .config import mask_appid
from .constants import LOG_TAG
from .i18n import t
from .log_stream import log_message
from .menu import menu_from_entries
from .qq_client import QQClient
from .robot_config import get_menu_runtime_robots, load_robot_config
from .state import MenuStateStore, menu_digest

if TYPE_CHECKING:
    # Type annotations only: aiohttp is provided by the AstrBot host and is not
    # declared in requirements.txt, so it must not be imported at runtime here.
    import aiohttp

ProgressCallback = Callable[[str], Awaitable[None]]
EventCallback = Callable[[dict[str, Any]], Awaitable[None]]


class MenuSynchronizer:
    """Sync each robot's C2C custom menu, isolating per-robot failures."""

    def __init__(
        self,
        http: aiohttp.ClientSession,
        data_dir: str | Path,
    ) -> None:
        self._http = http
        self._data_dir = Path(data_dir)
        self._state = MenuStateStore(data_dir)

    @property
    def state(self) -> MenuStateStore:
        return self._state

    @staticmethod
    async def _emit_progress(callback: ProgressCallback | None, message: str) -> None:
        if callback is None:
            return
        try:
            await callback(message)
        except Exception as exc:
            log_message(
                logger, "warning", f"{LOG_TAG} {t('log.progress_callback_failed', exc=exc)}"
            )

    @staticmethod
    async def _emit_event(callback: EventCallback | None, event: dict[str, Any]) -> None:
        if callback is None:
            return
        try:
            await callback(event)
        except Exception as exc:
            log_message(logger, "warning", f"{LOG_TAG} {t('log.event_callback_failed', exc=exc)}")

    def build_runtime_robots(
        self,
        robot_config: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Return the unified runtime robot list for menu syncing.

        Raises :class:`RobotConfigError` when `robots.json` is broken.
        """
        config = robot_config if robot_config is not None else load_robot_config(self._data_dir)
        return get_menu_runtime_robots(config)

    async def sync_all(
        self,
        *,
        robot_config: dict[str, Any] | None = None,
        on_progress: ProgressCallback | None = None,
        on_event: EventCallback | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Sync every robot's menu; returns {robot_id: result-or-{"error": ...}}.

        Per-robot failures are isolated. The caller (the sync orchestrator)
        owns start/finish events; this method only emits per-robot `platform`
        events tagged `feature="menu"`.
        """
        robots = self.build_runtime_robots(robot_config)
        if not robots:
            log_message(logger, "warning", f"{LOG_TAG} {t('log.no_robot_config')}")
            await self._emit_progress(on_progress, t("progress.sync_no_platform"))
            return {}

        total = len(robots)
        enabled_total = sum(1 for robot in robots if robot["menu"].get("enabled"))
        total_items = sum(
            len(robot["menu"].get("items") or [])
            for robot in robots
            if robot["menu"].get("enabled")
        )
        await self._emit_progress(
            on_progress,
            t(
                "progress.menu_sync_start",
                platforms=total,
                enabled=enabled_total,
                items=total_items,
            ),
        )

        result: dict[str, dict[str, Any]] = {}
        for index, robot in enumerate(robots, start=1):
            robot_id = str(robot.get("id") or robot.get("appid") or "")
            appid = str(robot.get("appid") or "")
            display_appid = mask_appid(appid)
            name = str(robot.get("name") or "").strip()
            label = name or display_appid or robot_id
            menu_config = robot.get("menu") or {}
            try:
                if not menu_config.get("enabled"):
                    action = "skipped"
                    robot_result: dict[str, Any] = {"status": "ok", "action": action, "saved": 0}
                else:
                    client = QQClient(
                        appid,
                        str(robot.get("secret") or ""),
                        self._http,
                        platform_label=str(robot.get("platform") or "qq"),
                    )
                    target = menu_from_entries(menu_config.get("items") or [])
                    current = await client.get_menu()
                    remote = current.get("menu")
                    remote = remote if isinstance(remote, dict) else {"items": []}
                    log_message(
                        logger,
                        "info",
                        f"{LOG_TAG} "
                        + t("log.menu_read_ok", name=label, digest=menu_digest(remote)[:12]),
                    )

                    if remote == target:
                        # Already up to date remotely; only refresh the digest.
                        self._state.mark_synced(appid, target)
                        action = "unchanged"
                    else:
                        if not target["items"]:
                            log_message(logger, "info", f"{LOG_TAG} {t('log.menu_cleared')}")
                        await client.update_menu(target)
                        self._state.mark_synced(appid, target)
                        action = "updated"
                    robot_result = {
                        "status": "ok",
                        "action": action,
                        "saved": len(target["items"]) if action == "updated" else 0,
                    }
                result[robot_id] = robot_result
                await self._emit_progress(
                    on_progress,
                    t(
                        "progress.menu_robot_synced",
                        name=label,
                        index=index,
                        total=total,
                        action=t(f"menu.action.{robot_result['action']}"),
                    ),
                )
                await self._emit_event(
                    on_event,
                    {
                        "type": "platform",
                        "feature": "menu",
                        "pf_id": robot_id,
                        "name": name,
                        "appid": display_appid,
                        "index": index,
                        "total": total,
                        "status": "ok",
                        "action": robot_result["action"],
                        "saved": robot_result["saved"],
                        "error": None,
                    },
                )
            except Exception as exc:
                log_message(
                    logger,
                    "error",
                    f"{LOG_TAG} {t('log.menu_robot_failed', name=label, exc=exc)}",
                    exc_info=True,
                )
                result[robot_id] = {"status": "error", "action": "failed", "error": str(exc)}
                await self._emit_progress(
                    on_progress,
                    t(
                        "progress.menu_robot_failed",
                        name=label,
                        index=index,
                        total=total,
                        exc=exc,
                    ),
                )
                await self._emit_event(
                    on_event,
                    {
                        "type": "platform",
                        "feature": "menu",
                        "pf_id": robot_id,
                        "name": name,
                        "appid": display_appid,
                        "index": index,
                        "total": total,
                        "status": "error",
                        "action": "failed",
                        "saved": 0,
                        "error": str(exc),
                    },
                )

        return result


__all__ = ["EventCallback", "MenuSynchronizer", "ProgressCallback"]
