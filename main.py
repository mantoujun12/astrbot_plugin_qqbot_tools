"""QQ Bot Tools plugin entry.

Provides utility tools for QQ Official bots; currently a custom command panel
and a custom C2C menu, both configured in the plugin view and written to the
QQ official bot APIs. Requires AstrBot >= 4.30.0.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import aiohttp
from astrbot.api import AstrBotConfig, logger
from astrbot.api.star import Context, Star

from .core import (
    LOG_TAG,
    PLUGIN_NAME,
    PLUGIN_VERSION,
    LogBuffer,
    MenuSynchronizer,
    PanelSyncer,
    WebApiBundle,
    get_language,
    initialize,
    register_web_apis,
    resolve_plugin_data_dir,
    save_config_values,
    t,
)

_LOCALES_DIR = Path(__file__).resolve().parent / "core" / "i18n"


class QQBotToolsPlugin(Star):
    """Sync the configured command panels and C2C menus at startup."""

    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.config = config
        # Install the log buffer as early as possible so the view's log page
        # can show records from the plugin's startup phase. Star creates a
        # dedicated logger per plugin; prefer it over the forwarding proxy so
        # the handler lands on the plugin's own logger.
        self._log_buffer: LogBuffer | None = LogBuffer()
        try:
            self._log_buffer.install(getattr(self, "logger", None) or logger)
        except Exception as exc:
            # The log page is optional; an incompatible host logger must not
            # prevent the plugin from starting.
            self._close_log_buffer()
            logger.warning(f"{LOG_TAG} {t('log.log_capture_unavailable', exc=exc)}")
        # Initialize the translator early so startup logs use the target language.
        initialize(_LOCALES_DIR, get_language(dict(self.config)))
        self.data_dir = resolve_plugin_data_dir(PLUGIN_NAME)
        self._http: aiohttp.ClientSession | None = None
        self._panel_syncer: PanelSyncer | None = None
        self._menu_syncer: MenuSynchronizer | None = None
        # View endpoints are registered in __init__; the syncers are created in
        # initialize(), so handlers resolve the latest instances per request
        # through this callback instead of holding stale references.
        self._web_api: WebApiBundle = register_web_apis(
            self.context,
            lambda: (self._panel_syncer, self._menu_syncer),
            lambda: dict(self.config),
            save_config=self._save_config,
            data_dir=self.data_dir,
            log_buffer=self._log_buffer,
            version=PLUGIN_VERSION,
        )

    def _close_log_buffer(self) -> None:
        """Close the log buffer; safe to call repeatedly after failed starts."""
        buffer = self._log_buffer
        self._log_buffer = None
        if buffer is not None:
            try:
                buffer.close()
            except Exception as exc:
                logger.debug(f"{LOG_TAG} {t('log.log_cleanup_failed', exc=exc)}")

    async def _save_config(self, values: dict[str, Any]) -> None:
        """Persist view-submitted config through AstrBotConfig and apply it.

        AstrBot's plugin config is an AstrBotConfig (a dict subclass) that owns
        persistence; `save_config_values` updates memory, writes to disk and
        rolls memory back when the write fails.
        """
        await save_config_values(
            self.config,
            values,
            save_async=getattr(self.config, "save_config_async", None),
            save_sync=getattr(self.config, "save_config", None),
        )
        initialize(_LOCALES_DIR, get_language(dict(self.config)))

    async def initialize(self) -> None:
        """Create the HTTP session and syncers, then sync once at startup."""
        self._http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))
        self._panel_syncer = PanelSyncer(self._http, self.data_dir)
        self._menu_syncer = MenuSynchronizer(self._http, self.data_dir)
        try:
            # Share the view's single-flight runner so a dashboard-triggered
            # sync during reload/restart cannot run concurrently with this one.
            await self._web_api.run_startup_sync("all")
        except Exception as exc:
            logger.error(
                f"{LOG_TAG} {t('log.startup_sync_failed', exc=exc)}",
                exc_info=True,
            )

    async def terminate(self) -> None:
        """Cancel background work and close the HTTP session on unload."""
        if self._web_api is not None:
            # Sync runs in the background; cancel it first so requests cannot
            # hit a closed HTTP session after unload.
            await self._web_api.runner.cancel()
        if self._http is not None and not self._http.closed:
            await self._http.close()
        self._http = None
        self._panel_syncer = None
        self._menu_syncer = None
        self._close_log_buffer()


__all__ = ["QQBotToolsPlugin"]
