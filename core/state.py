"""Sync state persistence.

Two small YAML stores under the plugin data dir (per the AstrBot plugin
principle "persist data under the data directory, not the plugin directory"):

- `panel_state.yaml`: `{robot_id: {scope: panel_id}}` — panels this plugin
  created, used for status display and update-in-place decisions.
- `menu_state.yaml`: `{"c2c:<appid>": digest}` — digests of the last
  successfully synced menus, used for change detection.

Both stores write atomically (unique temp file + replace) and never raise on
IO errors: state is an optimization, not a source of truth — the remote QQ
state is always re-read before deciding whether to write.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

import yaml
from astrbot.api import logger

from .constants import LOG_TAG
from .i18n import t
from .log_stream import log_message

PANEL_STATE_FILENAME = "panel_state.yaml"
MENU_STATE_FILENAME = "menu_state.yaml"


def _atomic_write_yaml(path: Path, data: dict[str, Any], *, error_key: str) -> None:
    """Write YAML atomically; failures are logged, never raised."""
    fd: int | None = None
    tmp_path: Path | None = None
    try:
        fd, tmp_name = tempfile.mkstemp(
            prefix=f"{path.name}.",
            suffix=".tmp",
            dir=path.parent,
        )
        tmp_path = Path(tmp_name)
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            fd = None
            yaml.safe_dump(data, file, allow_unicode=True, sort_keys=False)
        os.replace(tmp_path, path)
        tmp_path = None
    except Exception as exc:
        log_message(logger, "error", f"{LOG_TAG} {t(error_key, exc=exc)}")
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        if tmp_path is not None:
            try:
                tmp_path.unlink()
            except OSError:
                pass


class PanelStateStore:
    """Persist the `{robot_id: {scope: panel_id}}` mapping."""

    def __init__(self, data_dir: Path | str):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.data_dir / PANEL_STATE_FILENAME

    def load(self) -> dict[str, dict[str, str]]:
        if not self.state_file.exists():
            return {}
        try:
            with self.state_file.open("r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            if not isinstance(data, dict):
                return {}
            normalized: dict[str, dict[str, str]] = {}
            for key, value in data.items():
                if isinstance(value, dict):
                    normalized[str(key)] = {
                        str(scope): str(panel_id) for scope, panel_id in value.items() if panel_id
                    }
            return normalized
        except Exception as exc:
            log_message(logger, "warning", f"{LOG_TAG} {t('log.load_panel_state_failed', exc=exc)}")
            return {}

    def save(self, state: dict[str, dict[str, str]]) -> None:
        _atomic_write_yaml(self.state_file, dict(state), error_key="log.save_panel_state_failed")

    def clear(self) -> None:
        try:
            if self.state_file.exists():
                self.state_file.unlink()
        except Exception as exc:
            log_message(
                logger, "warning", f"{LOG_TAG} {t('log.clear_panel_state_failed', exc=exc)}"
            )


def menu_digest(menu: dict[str, Any]) -> str:
    """Stable digest used to detect menu content changes."""
    payload = json.dumps(menu, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class MenuStateStore:
    """Record the digest of each robot's last successfully synced menu."""

    def __init__(self, data_dir: Path | str) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.data_dir / MENU_STATE_FILENAME

    @staticmethod
    def scoped_key(appid: str, scene: str = "c2c") -> str:
        return f"{scene}:{appid}"

    def load(self) -> dict[str, str]:
        if not self.state_file.exists():
            return {}
        try:
            with self.state_file.open("r", encoding="utf-8") as file:
                data = yaml.safe_load(file) or {}
        except Exception as exc:
            log_message(logger, "warning", f"{LOG_TAG} {t('log.load_menu_state_failed', exc=exc)}")
            return {}
        if not isinstance(data, dict):
            log_message(logger, "warning", f"{LOG_TAG} {t('log.menu_state_not_mapping')}")
            return {}
        return {str(key): str(value) for key, value in data.items() if value}

    def save(self, state: dict[str, str]) -> None:
        _atomic_write_yaml(self.state_file, dict(state), error_key="log.save_menu_state_failed")

    def digest_for(self, appid: str, scene: str = "c2c") -> str | None:
        return self.load().get(self.scoped_key(appid, scene))

    def mark_synced(self, appid: str, menu: dict[str, Any], scene: str = "c2c") -> None:
        """Record the digest after a scene was successfully synced."""
        state = self.load()
        state[self.scoped_key(appid, scene)] = menu_digest(menu)
        self.save(state)


__all__ = [
    "MENU_STATE_FILENAME",
    "PANEL_STATE_FILENAME",
    "MenuStateStore",
    "PanelStateStore",
    "menu_digest",
]
