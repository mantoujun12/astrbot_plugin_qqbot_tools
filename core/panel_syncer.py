"""Write the configured command entries into QQ official bot command panels.

Per robot and per scene: enabled scenes with items are created/updated in
place, scenes without items get this plugin's panels removed. All panels this
plugin owns are recognized by the remark prefix.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Coroutine
from pathlib import Path
from typing import TYPE_CHECKING, Any

from astrbot.api import logger

from .config import mask_appid
from .constants import (
    LOG_TAG,
    PANEL_ITEM_DESC_MAX,
    PANEL_ITEM_NAME_MAX,
    PANEL_ITEM_TYPE,
    PANEL_MAX_ITEMS,
    PANEL_REMARK_MAX,
    SCENES,
)
from .i18n import t
from .log_stream import log_message
from .qq_client import QQClient
from .robot_config import get_panel_runtime_robots, load_robot_config
from .state import PanelStateStore

if TYPE_CHECKING:
    # Type annotations only: aiohttp is provided by the AstrBot host and is not
    # declared in requirements.txt, so it must not be imported at runtime here.
    import aiohttp

# Concurrency cap for panel operations. The QQ API rate-limits (HTTP 429) and
# too many parallel requests per appid trigger a short ban.
DEFAULT_PANEL_OP_CONCURRENCY = 5

# Progress callback: receives one formatted progress message; the caller
# decides how to surface it. Callback exceptions never abort the sync.
ProgressCallback = Callable[[str], Awaitable[None]]

# Structured event callback for the dashboard's progress rendering.
EventCallback = Callable[[dict[str, Any]], Awaitable[None]]


class PanelSyncError(RuntimeError):
    """Some scenes of one robot failed to write.

    Carries the successfully written `{scope: panel_id}` so the caller can
    mark the robot as failed while still persisting the completed part.
    """

    def __init__(self, message: str, saved: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.saved: dict[str, str] = dict(saved or {})


class PanelSyncer:
    """Write each robot's per-scene command entries into QQ panels."""

    # Fixed remark prefix identifying panels created by this plugin (for
    # update-in-place and cleanup decisions).
    REMARK_PREFIX = "[astrbot_plugin_qqbot_tools]"

    def __init__(
        self,
        http: aiohttp.ClientSession,
        data_dir: str | Path,
    ) -> None:
        self._http = http
        self._data_dir = Path(data_dir)
        self._state = PanelStateStore(data_dir)

    @property
    def state(self) -> PanelStateStore:
        return self._state

    @staticmethod
    def is_owned_panel(panel: dict[str, Any]) -> bool:
        """Whether a panel was created by this plugin (remark prefix check).

        Single source of the ownership rule shared by sync and status code, so
        the strategy cannot drift between call sites.
        """
        panel_content = panel.get("panel")
        if isinstance(panel_content, dict):
            remark = panel_content.get("remark") or ""
        else:
            # Tolerate flat structures from older data or tests.
            remark = panel.get("remark") or ""
        return isinstance(remark, str) and remark.startswith(PanelSyncer.REMARK_PREFIX)

    @staticmethod
    async def _safe_delete_panel(
        client: QQClient,
        panel_id: Any,
        scope: str,
        *,
        log_prefix: str = "log_prefix.clean_panel",
    ) -> bool:
        """Delete one panel; failures are logged as warnings, never raised.

        Shared by every cleanup flow to avoid repeated try/except/log blocks.
        `log_prefix` is a translation key (e.g. "log_prefix.xxx").
        """
        try:
            await client.delete_panel(str(panel_id))
            log_message(
                logger,
                "info",
                f"{LOG_TAG} "
                + t(
                    "log.panel_action_scope",
                    action=t(log_prefix),
                    scope=scope,
                    panel_id=panel_id,
                ),
            )
            return True
        except Exception as exc:
            log_message(
                logger,
                "warning",
                f"{LOG_TAG} {t('log.panel_action_failed', action=t(log_prefix), exc=exc)}",
            )
            return False

    @staticmethod
    async def _run_concurrent(
        coros: list[Coroutine[Any, Any, Any]],
        *,
        limit: int = DEFAULT_PANEL_OP_CONCURRENCY,
    ) -> list[Any]:
        """Run coroutines concurrently behind a semaphore, preserving order.

        Returns the raw results (exceptions included); callers decide how to
        handle them.
        """
        if not coros:
            return []

        sem = asyncio.Semaphore(limit)

        async def _wrap(coro: Coroutine[Any, Any, Any]) -> Any:
            async with sem:
                return await coro

        return list(await asyncio.gather(*[_wrap(c) for c in coros], return_exceptions=True))

    @staticmethod
    async def _emit_progress(
        on_progress: ProgressCallback | None,
        message: str,
    ) -> None:
        """Fire the progress callback; failures are logged, never raised.

        Common callback failures (unsupported adapter, network issues, closed
        session) must not abort an ongoing sync.
        """
        if on_progress is None:
            return
        try:
            await on_progress(message)
        except Exception as exc:
            log_message(
                logger, "warning", f"{LOG_TAG} {t('log.progress_callback_failed', exc=exc)}"
            )

    @staticmethod
    async def _emit_event(
        on_event: EventCallback | None,
        event: dict[str, Any],
    ) -> None:
        """Fire the structured event callback; failures are logged, never raised."""
        if on_event is None:
            return
        try:
            await on_event(event)
        except Exception as exc:
            log_message(logger, "warning", f"{LOG_TAG} {t('log.event_callback_failed', exc=exc)}")

    def build_runtime_robots(
        self,
        robot_config: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Return the unified runtime robot list for panel syncing.

        Raises :class:`RobotConfigError` when `robots.json` is broken; the
        caller decides how to surface it — no silent fallback.
        """
        config = robot_config if robot_config is not None else load_robot_config(self._data_dir)
        return get_panel_runtime_robots(config)

    def build_clients(
        self,
        robot_config: dict[str, Any] | None = None,
    ) -> dict[str, QQClient]:
        """Build one QQClient per configured robot, keyed by robot id."""
        clients: dict[str, QQClient] = {}
        for robot in self.build_runtime_robots(robot_config):
            robot_id = str(robot.get("id") or robot.get("appid") or "")
            appid = str(robot.get("appid") or "")
            secret = str(robot.get("secret") or "")
            if not robot_id or not appid or not secret:
                continue
            clients[robot_id] = QQClient(
                appid=appid,
                secret=secret,
                http=self._http,
                platform_label=str(robot.get("platform") or "qq"),
            )
        return clients

    async def list_all_panels(
        self,
        client: QQClient,
    ) -> tuple[list[dict[str, Any]], set[str]]:
        """Merge list_panels results across all supported scenes.

        QQ requires one request per scene (with pagination handled by the
        client). Failures do not raise but are collected into failed_scopes so
        the caller can tell whether the listing is complete — otherwise a
        missing scene would be mistaken for "no existing panels" and create
        duplicates.

        Returns (panels, failed_scopes); empty failed_scopes means complete.
        """
        all_panels: list[dict[str, Any]] = []
        failed_scopes: set[str] = set()
        for scope in SCENES:
            try:
                panels = await client.list_panels(scope)
                all_panels.extend(panels)
            except Exception as exc:
                log_message(
                    logger,
                    "warning",
                    f"{LOG_TAG} {t('log.list_scope_panels_failed', scope=scope, exc=exc)}",
                )
                failed_scopes.add(scope)
        return all_panels, failed_scopes

    def owned_panels_by_scope(
        self,
        all_panels: list[dict[str, Any]],
    ) -> dict[str, list[dict[str, Any]]]:
        """Group this plugin's panels by scene, keeping every record in order.

        Keeping all records (instead of just the first) lets callers detect
        duplicate panels in one scene instead of silently swallowing them.
        """
        grouped: dict[str, list[dict[str, Any]]] = {}
        for panel in all_panels:
            if not self.is_owned_panel(panel):
                continue
            scope = panel.get("scope")
            if scope:
                grouped.setdefault(scope, []).append(panel)
        return grouped

    async def _sync_scope_panel(
        self,
        client: QQClient,
        robot_id: str,
        scope: str,
        items: list[dict[str, str]],
        remark: str,
        existing_panel: dict[str, Any] | None,
        total_panels: int,
    ) -> tuple[str | None, int, str | None]:
        """Sync one scene's panel: update in place when possible, else create.

        Returns (saved_panel_id_or_None, new_total_panels, error_or_None);
        a non-None error must be reported as a scene failure by the caller.
        """
        if existing_panel is not None:
            panel_id = existing_panel.get("panel_id")
            if panel_id:
                await client.update_panel(str(panel_id), items, remark)
                log_message(
                    logger,
                    "info",
                    f"{LOG_TAG} {t('log.update_panel', scope=scope, panel_id=panel_id)}",
                )
                return str(panel_id), total_panels, None

        # QQ limit: at most PANEL_MAX_ITEMS panels per robot. Updating an
        # existing panel is still allowed at the cap; only creation is blocked.
        if total_panels >= PANEL_MAX_ITEMS:
            reason = t(
                "log.panel_limit_reached",
                scope=scope,
                robot_id=robot_id,
                total=total_panels,
                limit=PANEL_MAX_ITEMS,
            )
            log_message(logger, "error", f"{LOG_TAG} {reason}")
            return None, total_panels, reason

        panel_id = await client.create_panel(scope=scope, items=items, remark=remark)
        log_message(
            logger, "info", f"{LOG_TAG} {t('log.create_panel', scope=scope, panel_id=panel_id)}"
        )
        return panel_id, total_panels + 1, None

    async def sync_for_robot(
        self,
        robot_id: str,
        client: QQClient,
        scenes: dict[str, list[dict[str, str]]],
    ) -> dict[str, str]:
        """Write one robot's per-scene command entries into QQ panels.

        Only scenes with items are synced; scenes absent from the mapping get
        this plugin's stale panels in that scene removed. Returns
        {scope: panel_id}; raises :class:`PanelSyncError` when any scene fails
        (the exception's `saved` keeps the successful scenes) instead of
        silently reporting success.
        """
        platform = getattr(client, "platform_label", "qq")
        remark = f"{self.REMARK_PREFIX} {platform}/{robot_id}"[:PANEL_REMARK_MAX]

        # Every panel item must carry a type; QQ rejects the whole panel with
        # 40030015 ("面板元素类型不合法") when it is missing. Config stores only
        # name/desc, so the type and the length caps are applied here, right
        # before writing.
        scenes = {
            scope: [
                {
                    "name": str(item.get("name") or "")[:PANEL_ITEM_NAME_MAX],
                    "type": PANEL_ITEM_TYPE,
                    "desc": str(item.get("desc") or "")[:PANEL_ITEM_DESC_MAX],
                }
                for item in raw_items
                if isinstance(item, dict) and str(item.get("name") or "").strip()
            ]
            for scope, raw_items in scenes.items()
            if scope in SCENES
        }

        active_scenes = [scope for scope in SCENES if scenes.get(scope)]
        all_existing, failed_scopes = await self.list_all_panels(client)
        # Abort when the listing is incomplete: a missing scene would be
        # mistaken for "no existing panels" and create duplicates, or stale
        # panels would survive cleanup.
        if failed_scopes:
            raise RuntimeError(t("panel.incomplete_list_retry", scopes=sorted(failed_scopes)))

        existing_by_scope = self.owned_panels_by_scope(all_existing)
        total_panels = len(all_existing)
        saved: dict[str, str] = {}
        failures: dict[str, str] = {}

        # Scene sync: updates run concurrently (they do not change
        # total_panels and are independent); creations run serially so the
        # panel-cap check stays accurate.
        update_scopes: list[str] = []
        create_scopes: list[str] = []
        for scope in active_scenes:
            if existing_by_scope.get(scope):
                update_scopes.append(scope)
            else:
                create_scopes.append(scope)

        async def _sync_update_scope(scope: str) -> tuple[str, str | None, str | None]:
            """Return (scope, saved_id_or_None, error_or_None)."""
            try:
                # With duplicate owned panels in one scene only the first is
                # updated; the status endpoint flags the duplicates.
                saved_id, _, reason = await self._sync_scope_panel(
                    client,
                    robot_id,
                    scope,
                    scenes[scope],
                    remark,
                    existing_by_scope[scope][0],
                    total_panels,
                )
                return scope, saved_id, reason
            except Exception as exc:
                log_message(
                    logger,
                    "error",
                    f"{LOG_TAG} "
                    + t("log.sync_scope_failed", scope=scope, robot_id=robot_id, exc=exc),
                )
                return scope, None, str(exc)

        update_coros = [_sync_update_scope(scope) for scope in update_scopes]
        for outcome in await self._run_concurrent(update_coros):
            # _sync_update_scope already swallowed Exception; only
            # BaseException (e.g. cancellation) can surface here.
            if isinstance(outcome, BaseException):
                raise outcome
            scope, saved_id, error = outcome
            if error is not None:
                failures[scope] = error
            elif saved_id is not None:
                saved[scope] = saved_id

        for scope in create_scopes:
            try:
                saved_id, total_panels, reason = await self._sync_scope_panel(
                    client,
                    robot_id,
                    scope,
                    scenes[scope],
                    remark,
                    None,
                    total_panels,
                )
                if reason is not None:
                    # Panel cap reached: report the scene as failed instead of
                    # silently skipping it.
                    failures[scope] = reason
                elif saved_id is not None:
                    saved[scope] = saved_id
            except Exception as exc:
                log_message(
                    logger,
                    "error",
                    f"{LOG_TAG} "
                    + t("log.sync_scope_failed", scope=scope, robot_id=robot_id, exc=exc),
                )
                failures[scope] = str(exc)

        # Remove this plugin's stale panels in disabled scenes (including
        # duplicates), concurrently.
        disabled_delete_coros: list[Coroutine[Any, Any, bool]] = []
        for scope, owned in existing_by_scope.items():
            if scope in active_scenes:
                continue
            for old in owned:
                old_id = old.get("panel_id")
                if not old_id:
                    continue
                disabled_delete_coros.append(
                    self._safe_delete_panel(
                        client,
                        old_id,
                        scope,
                        log_prefix="log_prefix.remove_disabled_scene_panel",
                    )
                )
        await self._run_concurrent(disabled_delete_coros)

        if failures:
            raise PanelSyncError(
                t(
                    "panel.scope_sync_failed",
                    detail=t("common.error_separator").join(
                        t("common.scope_error", scope=scope, message=message)
                        for scope, message in failures.items()
                    ),
                ),
                saved=saved,
            )

        return saved

    async def sync_all(
        self,
        *,
        robot_config: dict[str, Any] | None = None,
        on_progress: ProgressCallback | None = None,
        on_event: EventCallback | None = None,
    ) -> dict[str, dict[str, str]]:
        """Sync every robot's panels; returns {robot_id: {scope: panel_id} | {"error": ...}}.

        Per-robot failures are isolated: one failing robot never aborts the
        others. The caller (the sync orchestrator) owns start/finish events;
        this method only emits per-robot `platform` events tagged
        `feature="panel"`.
        """
        robots = self.build_runtime_robots(robot_config)
        if not robots:
            log_message(logger, "warning", f"{LOG_TAG} {t('log.no_robot_config')}")
            await self._emit_progress(on_progress, t("progress.sync_no_platform"))
            return {}

        scenes_by_robot: dict[str, dict[str, list[dict[str, str]]]] = {}
        robot_meta: dict[str, dict[str, str]] = {}
        for robot in robots:
            robot_id = str(robot.get("id") or robot.get("appid") or "")
            if not robot_id:
                continue
            robot_meta[robot_id] = {
                "name": str(robot.get("name") or "").strip(),
                "appid": str(robot.get("appid") or ""),
            }
            raw_scenes = robot.get("scenes")
            scenes_by_robot[robot_id] = (
                {scope: list(raw_scenes.get(scope) or []) for scope in SCENES}
                if isinstance(raw_scenes, dict)
                else {scope: [] for scope in SCENES}
            )

        clients = self.build_clients(robot_config)
        total = len(clients)
        total_items = sum(
            len(items) for scenes in scenes_by_robot.values() for items in scenes.values()
        )
        await self._emit_progress(
            on_progress,
            t(
                "progress.panel_sync_start",
                platforms=total,
                items=total_items,
            ),
        )

        result: dict[str, dict[str, str]] = {}
        # Panels actually written during partially failed runs, persisted
        # together with the error marker.
        partial_saved: dict[str, dict[str, str]] = {}
        for index, (robot_id, client) in enumerate(clients.items(), start=1):
            meta = robot_meta.get(robot_id, {})
            label = meta.get("name") or mask_appid(meta.get("appid")) or robot_id
            try:
                saved = await self.sync_for_robot(
                    robot_id,
                    client,
                    scenes_by_robot.get(robot_id, {scope: [] for scope in SCENES}),
                )
                # Robots that only performed cleanup still count, otherwise a
                # cleanup-only run would report platforms=0 and look like a no-op.
                result.setdefault(robot_id, {}).update(saved)
                await self._emit_progress(
                    on_progress,
                    t(
                        "progress.panel_robot_synced",
                        name=label,
                        index=index,
                        total=total,
                        saved=len(saved),
                    ),
                )
                await self._emit_event(
                    on_event,
                    {
                        "type": "platform",
                        "feature": "panel",
                        "pf_id": robot_id,
                        "name": meta.get("name", ""),
                        "appid": mask_appid(meta.get("appid")),
                        "index": index,
                        "total": total,
                        "status": "ok",
                        "saved": len(saved),
                        "error": None,
                    },
                )
            except Exception as exc:
                log_message(
                    logger,
                    "error",
                    f"{LOG_TAG} {t('log.sync_robot_failed', name=label, exc=exc)}",
                    exc_info=True,
                )
                result[robot_id] = {"error": str(exc)}
                partial = exc.saved if isinstance(exc, PanelSyncError) else {}
                if partial:
                    partial_saved[robot_id] = partial
                await self._emit_progress(
                    on_progress,
                    t(
                        "progress.panel_robot_failed",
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
                        "feature": "panel",
                        "pf_id": robot_id,
                        "name": meta.get("name", ""),
                        "appid": mask_appid(meta.get("appid")),
                        "index": index,
                        "total": total,
                        "status": "error",
                        "saved": len(partial),
                        "error": str(exc),
                    },
                )

        # Persist only mappings that actually hold panel_ids: a fully cleaned
        # robot does not need an empty entry.
        state_snapshot = {
            robot_id: scopes
            for robot_id, scopes in result.items()
            if "error" not in scopes and scopes
        }
        state_snapshot.update(partial_saved)
        self._state.save(state_snapshot)
        return result


__all__ = ["EventCallback", "PanelSyncError", "PanelSyncer", "ProgressCallback"]
