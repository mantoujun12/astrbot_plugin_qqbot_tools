"""View Web API bundle.

Registers the plugin view's backend endpoints under `/<plugin_name>/`:

- `GET /status`        local status overview (no QQ API calls)
- `GET|POST /config`   plugin config (language, theme colors)
- `GET|POST /robots`   unified robot config (optimistic concurrency, 409)
- `POST /sync`         trigger a background sync (single-flight)
- `GET /sync/events`   SSE progress stream (`since` for resumption)
- `GET /logs/events`   SSE log stream (replay + `since` / `streamId`)

Handlers use `astrbot.api.web` (AstrBot v4.30.0+); raw FastAPI/Quart request
objects are never exposed to business code.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from astrbot.api import logger
from astrbot.api.star import Context
from astrbot.api.web import error_response, json_response, request, stream_response

from .config import (
    export_plugin_config,
    get_language,
    mask_appid,
    normalize_config_payload,
)
from .constants import (
    LOG_TAG,
    MENU_LIMITS,
    PANEL_ITEM_DESC_MAX,
    PANEL_ITEM_NAME_MAX,
    PANEL_MAX_ITEMS,
    PLUGIN_NAME,
    PLUGIN_VERSION,
    SCENES,
)
from .i18n import t
from .log_stream import LogBuffer, LogSubscriberLimitError, log_message
from .menu import menu_from_entries, menu_stats
from .menu_syncer import MenuSynchronizer
from .panel_syncer import PanelSyncer
from .robot_config import (
    RobotConfigError,
    export_robot_config,
    load_robot_config,
    robot_item_counts,
    save_robot_config,
    validate_robot_config,
)
from .state import menu_digest
from .sync_runner import SyncRunner

# View route suffixes; full paths are /<PLUGIN_NAME>/<suffix>.
STATUS_ROUTE_SUFFIX = "status"
CONFIG_ROUTE_SUFFIX = "config"
ROBOTS_ROUTE_SUFFIX = "robots"
SYNC_ROUTE_SUFFIX = "sync"
SYNC_EVENTS_ROUTE_SUFFIX = "sync/events"
LOG_EVENTS_ROUTE_SUFFIX = "logs/events"

SYNC_TARGETS = ("all", "panel", "menu")


def build_status(
    robot_config: dict[str, Any],
    panel_state: dict[str, dict[str, str]],
    menu_state: dict[str, str],
    *,
    version: str,
    language: str,
    sync_running: bool,
) -> dict[str, Any]:
    """Build the local status overview; never calls the QQ API.

    Args:
        robot_config: The loaded unified robot config.
        panel_state: `{robot_id: {scope: panel_id}}` from panel_state.yaml.
        menu_state: `{scene:appid: digest}` from menu_state.yaml.
        version: Plugin version string.
        language: Configured log language.
        sync_running: Whether a sync run is active.
    """
    robots: list[dict[str, Any]] = []
    raw_robots = robot_config.get("robots")
    for raw in raw_robots if isinstance(raw_robots, list) else []:
        if not isinstance(raw, dict):
            continue
        robot_id = str(raw.get("id") or "")
        appid = str(raw.get("appid") or "").strip()
        if not appid:
            continue

        raw_panel = raw.get("panel")
        raw_scenes = raw_panel.get("scenes") if isinstance(raw_panel, dict) else {}
        raw_scenes = raw_scenes if isinstance(raw_scenes, dict) else {}
        synced_scopes = panel_state.get(robot_id, {})
        scenes: dict[str, dict[str, Any]] = {}
        for scene in SCENES:
            raw_scene = raw_scenes.get(scene)
            raw_scene = raw_scene if isinstance(raw_scene, dict) else {}
            raw_items = raw_scene.get("items")
            items = len(raw_items) if isinstance(raw_items, list) else 0
            enabled = bool(raw_scene.get("enabled", False))
            scenes[scene] = {
                "enabled": enabled,
                "items": items,
                "panel_id": synced_scopes.get(scene, ""),
                # Approximate local state: an enabled scene counts as synced
                # once a panel_id was persisted for it.
                "synced": bool(enabled and items and synced_scopes.get(scene)),
            }

        raw_menu = raw.get("menu")
        raw_menu = raw_menu if isinstance(raw_menu, dict) else {}
        menu_items = raw_menu.get("items")
        menu_items = menu_items if isinstance(menu_items, list) else []
        menu_enabled = bool(raw_menu.get("enabled", False))
        stats = menu_stats(menu_items)
        stored_digest = menu_state.get(f"c2c:{appid}")
        target_digest = menu_digest(menu_from_entries(menu_items)) if menu_enabled else None
        robots.append(
            {
                "id": robot_id,
                "name": str(raw.get("name") or ""),
                "appid": mask_appid(appid),
                "platform": str(raw.get("platform") or ""),
                "panel": {"scenes": scenes},
                "menu": {
                    "enabled": menu_enabled,
                    **stats,
                    "synced": bool(
                        menu_enabled and stored_digest and stored_digest == target_digest
                    ),
                },
            }
        )

    return {
        "plugin": {"name": PLUGIN_NAME, "version": version},
        "language": language,
        "sync": {"running": sync_running},
        "counts": robot_item_counts(robot_config),
        "robots": robots,
    }


class WebApiBundle:
    """Owns the view's routes, the sync runner and the log buffer."""

    def __init__(
        self,
        get_syncers: Callable[[], tuple[PanelSyncer | None, MenuSynchronizer | None]],
        get_config: Callable[[], dict[str, Any]],
        *,
        save_config: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
        data_dir: Path | None = None,
        log_buffer: LogBuffer | None = None,
        version: str = PLUGIN_VERSION,
    ) -> None:
        self._get_syncers = get_syncers
        self._get_config = get_config
        self._save_config = save_config
        self._data_dir = Path(data_dir) if data_dir is not None else None
        self._log_buffer = log_buffer
        self._version = version
        self.runner = SyncRunner()
        self._robot_config_lock = asyncio.Lock()
        # Validation, persistence and failure rollback must stay serialized,
        # otherwise concurrent saves could overwrite or roll back each other.
        self._config_save_lock = asyncio.Lock()

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def register(self, context: Context) -> None:
        """Register every view endpoint."""
        prefix = f"/{PLUGIN_NAME}"
        context.register_web_api(
            f"{prefix}/{STATUS_ROUTE_SUFFIX}",
            self.page_status,
            ["GET"],
            "Plugin view status overview",
        )
        context.register_web_api(
            f"{prefix}/{CONFIG_ROUTE_SUFFIX}",
            self.page_config_get,
            ["GET"],
            "Plugin view config read",
        )
        context.register_web_api(
            f"{prefix}/{CONFIG_ROUTE_SUFFIX}",
            self.page_config_save,
            ["POST"],
            "Plugin view config save",
        )
        context.register_web_api(
            f"{prefix}/{ROBOTS_ROUTE_SUFFIX}",
            self.page_robots_get,
            ["GET"],
            "Plugin view robot config read",
        )
        context.register_web_api(
            f"{prefix}/{ROBOTS_ROUTE_SUFFIX}",
            self.page_robots_save,
            ["POST"],
            "Plugin view robot config save",
        )
        context.register_web_api(
            f"{prefix}/{SYNC_ROUTE_SUFFIX}",
            self.page_sync_start,
            ["POST"],
            "Plugin view sync trigger",
        )
        context.register_web_api(
            f"{prefix}/{SYNC_EVENTS_ROUTE_SUFFIX}",
            self.page_sync_events,
            ["GET"],
            "Plugin view sync progress (SSE)",
        )
        context.register_web_api(
            f"{prefix}/{LOG_EVENTS_ROUTE_SUFFIX}",
            self.page_log_events,
            ["GET"],
            "Plugin view live logs (SSE)",
        )

    # ------------------------------------------------------------------
    # Status overview
    # ------------------------------------------------------------------

    async def page_status(self) -> Any:
        if self._data_dir is None:
            return error_response(t("web.not_ready"), status_code=503)
        try:
            robot_config = load_robot_config(self._data_dir)
        except RobotConfigError as exc:
            log_message(
                logger,
                "error",
                f"{LOG_TAG} {t('log.robot_config_read_failed', exc=exc)}",
                exc_info=True,
            )
            return error_response(str(exc), status_code=500)

        panel_syncer, menu_syncer = self._get_syncers()
        panel_state = panel_syncer.state.load() if panel_syncer is not None else {}
        menu_state = menu_syncer.state.load() if menu_syncer is not None else {}
        return json_response(
            build_status(
                robot_config,
                panel_state,
                menu_state,
                version=self._version,
                language=get_language(self._get_config()),
                sync_running=self.runner.running,
            )
        )

    # ------------------------------------------------------------------
    # Plugin config
    # ------------------------------------------------------------------

    async def page_config_get(self) -> Any:
        return json_response(export_plugin_config(self._get_config()))

    async def page_config_save(self) -> Any:
        if self._save_config is None:
            return error_response(t("web.config_unavailable"), status_code=503)

        payload = await request.json(default={})
        if not isinstance(payload, dict):
            return error_response(t("web.config_invalid_body"), status_code=400)

        async with self._config_save_lock:
            values, errors = normalize_config_payload(self._get_config(), payload)
            if errors:
                return error_response(
                    t("common.error_separator").join(errors),
                    status_code=400,
                )
            try:
                await self._save_config(values)
            except Exception as exc:
                log_message(
                    logger,
                    "error",
                    f"{LOG_TAG} {t('log.config_save_failed', exc=exc)}",
                    exc_info=True,
                )
                return error_response(t("web.config_save_failed", exc=exc), status_code=500)
            return json_response(export_plugin_config(self._get_config()))

    # ------------------------------------------------------------------
    # Unified robot config
    # ------------------------------------------------------------------

    def _load_robots(self) -> dict[str, Any]:
        if self._data_dir is None:
            raise RobotConfigError(t("web.robots_unavailable"))
        return load_robot_config(self._data_dir)

    def _robots_response(self, config: dict[str, Any]) -> dict[str, Any]:
        """Attach scene/limit metadata expected by the frontend contract."""
        payload = export_robot_config(config)
        payload["available_scenes"] = list(SCENES)
        payload["panel_limits"] = {
            "name_max": PANEL_ITEM_NAME_MAX,
            "desc_max": PANEL_ITEM_DESC_MAX,
            "items_max": PANEL_MAX_ITEMS,
        }
        payload["menu_limits"] = dict(MENU_LIMITS)
        return payload

    async def page_robots_get(self) -> Any:
        """Read the unified robot config; broken files yield a readable 500."""
        try:
            config = self._load_robots()
        except RobotConfigError as exc:
            log_message(
                logger,
                "error",
                f"{LOG_TAG} {t('log.robot_config_read_failed', exc=exc)}",
                exc_info=True,
            )
            return error_response(str(exc), status_code=500)
        return json_response(self._robots_response(config))

    async def page_robots_save(self) -> Any:
        """Validate and atomically persist the robot config.

        An empty secret keeps the stored secret of the same appid; stale
        versions are rejected with HTTP 409.
        """
        payload = await request.json(default={})
        if not isinstance(payload, dict):
            return error_response(t("web.config_invalid_body"), status_code=400)

        async with self._robot_config_lock:
            try:
                existing = self._load_robots()
            except RobotConfigError as exc:
                log_message(
                    logger,
                    "error",
                    f"{LOG_TAG} {t('log.robot_config_read_failed', exc=exc)}",
                    exc_info=True,
                )
                return error_response(str(exc), status_code=500)

            expected_version = payload.get("version")
            current_version = existing.get("version", 1)
            if type(expected_version) is not int or expected_version < 1:
                return error_response(t("web.robot_version_invalid"), status_code=400)
            if expected_version != current_version:
                return error_response(t("web.robot_config_conflict"), status_code=409)

            config, errors = validate_robot_config(existing, payload)
            if errors:
                return error_response(
                    t("common.error_separator").join(errors),
                    status_code=400,
                )

            config["version"] = current_version + 1
            try:
                save_robot_config(self._data_dir, config)
            except RobotConfigError as exc:
                log_message(
                    logger,
                    "error",
                    f"{LOG_TAG} {t('log.robot_config_save_failed', exc=exc)}",
                    exc_info=True,
                )
                return error_response(str(exc), status_code=500)

            return json_response(self._robots_response(config))

    # ------------------------------------------------------------------
    # Sync trigger + progress stream
    # ------------------------------------------------------------------

    def _make_run(
        self,
        target: str,
    ) -> Callable[[Callable[[dict[str, Any]], Awaitable[None]]], Awaitable[Any]]:
        """Build the sync run: panel phase then menu phase, one event stream."""

        async def run(emit: Callable[[dict[str, Any]], Awaitable[None]]) -> Any:
            panel_syncer, menu_syncer = self._get_syncers()
            if panel_syncer is None or menu_syncer is None or self._data_dir is None:
                await emit({"type": "finish", "ok": False, "reason": "not_ready"})
                return None

            await emit({"type": "start", "target": target})
            try:
                robot_config = load_robot_config(self._data_dir)
            except Exception as exc:
                await emit(
                    {
                        "type": "finish",
                        "ok": False,
                        "reason": "config_error",
                        "error": str(exc),
                    }
                )
                return None

            def progress_cb(feature: str) -> Callable[[str], Awaitable[None]]:
                async def push(message: str) -> None:
                    await emit({"type": "message", "feature": feature, "text": message})

                return push

            phases: dict[str, Any] = {}
            if target in ("all", "panel"):
                phases["panel"] = await panel_syncer.sync_all(
                    robot_config=robot_config,
                    on_progress=progress_cb("panel"),
                    on_event=emit,
                )
            if target in ("all", "menu"):
                phases["menu"] = await menu_syncer.sync_all(
                    robot_config=robot_config,
                    on_progress=progress_cb("menu"),
                    on_event=emit,
                )

            succeeded = 0
            failed = 0
            summary: dict[str, dict[str, int]] = {}
            for feature, result in phases.items():
                if not isinstance(result, dict):
                    continue
                feature_failed = sum(
                    1
                    for entry in result.values()
                    if isinstance(entry, dict)
                    and (entry.get("error") or entry.get("status") == "error")
                )
                feature_ok = len(result) - feature_failed
                summary[feature] = {"succeeded": feature_ok, "failed": feature_failed}
                succeeded += feature_ok
                failed += feature_failed

            await emit(
                {
                    "type": "finish",
                    "ok": failed == 0,
                    "reason": "done",
                    "target": target,
                    "succeeded": succeeded,
                    "failed": failed,
                    "phases": summary,
                }
            )
            return phases

        return run

    def start_sync(self, target: str = "all") -> bool:
        """Start one background sync; returns False while a run is active.

        The dashboard trigger and the plugin startup sync share the same
        runner, so at most one run touches the QQ API at any moment.
        """
        return self.runner.start(self._make_run(target))

    async def run_startup_sync(self, target: str = "all") -> bool:
        """Sync once at plugin startup through the shared single-flight runner.

        If a run is already active this does not start a second one; it waits
        for the active run instead. Returns whether this call started the run.
        """
        started = self.start_sync(target)
        await self.runner.join()
        return started

    async def page_sync_start(self) -> Any:
        """Trigger a sync; returns busy instead of queueing when one is active."""
        panel_syncer, menu_syncer = self._get_syncers()
        if panel_syncer is None or menu_syncer is None:
            return error_response(t("web.not_ready"), status_code=503)

        payload = await request.json(default={})
        if not isinstance(payload, dict):
            return error_response(t("web.config_invalid_body"), status_code=400)
        target = str(payload.get("target") or "all")
        if target not in SYNC_TARGETS:
            return error_response(t("web.sync_target_invalid", target=target), status_code=400)

        started = self.start_sync(target)
        return json_response({"started": started, "busy": not started, "target": target})

    async def page_sync_events(self) -> Any:
        """SSE progress stream; `since` replays events missed while offline."""
        raw_since = request.query.get("since", "")
        try:
            since = max(0, int(raw_since))
        except (TypeError, ValueError):
            since = 0

        runner = self.runner

        async def events():  # noqa: ANN202 - astrbot.api.web streaming body
            async for event in runner.stream(since):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

        return stream_response(events())

    async def page_log_events(self) -> Any:
        """SSE log stream; `since`/`streamId` resume after reconnects/reloads."""
        log_buffer = self._log_buffer
        if log_buffer is None:
            return error_response(t("web.not_ready"), status_code=503)

        raw_since = request.query.get("since", "")
        try:
            since = max(0, int(raw_since))
        except (TypeError, ValueError):
            since = 0
        client_stream_id = request.query.get("streamId", "")
        stream_id = log_buffer.stream_id
        reset = (bool(client_stream_id) and client_stream_id != stream_id) or (
            since > log_buffer.last_seq
        )
        if reset:
            since = 0

        async def events():  # noqa: ANN202 - astrbot.api.web streaming body
            yield f"data: {json.dumps({'type': 'stream', 'id': stream_id, 'reset': reset})}\n\n"
            try:
                async for entry in log_buffer.follow(since):
                    if entry is None:
                        yield ": keep-alive\n\n"
                        continue
                    yield f"data: {json.dumps(entry.as_event(), ensure_ascii=False)}\n\n"
            except LogSubscriberLimitError:
                event = {"type": "error", "code": "subscriber_limit"}
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

        return stream_response(events())


def register_web_apis(
    context: Context,
    get_syncers: Callable[[], tuple[PanelSyncer | None, MenuSynchronizer | None]],
    get_config: Callable[[], dict[str, Any]],
    *,
    save_config: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
    data_dir: Path | None = None,
    log_buffer: LogBuffer | None = None,
    version: str = PLUGIN_VERSION,
) -> WebApiBundle:
    """Create the bundle and register every view endpoint."""
    bundle = WebApiBundle(
        get_syncers,
        get_config,
        save_config=save_config,
        data_dir=data_dir,
        log_buffer=log_buffer,
        version=version,
    )
    bundle.register(context)
    return bundle


__all__ = [
    "CONFIG_ROUTE_SUFFIX",
    "LOG_EVENTS_ROUTE_SUFFIX",
    "ROBOTS_ROUTE_SUFFIX",
    "STATUS_ROUTE_SUFFIX",
    "SYNC_EVENTS_ROUTE_SUFFIX",
    "SYNC_ROUTE_SUFFIX",
    "SYNC_TARGETS",
    "WebApiBundle",
    "build_status",
    "register_web_apis",
]
