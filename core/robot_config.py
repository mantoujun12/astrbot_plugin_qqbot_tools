"""Unified per-robot configuration stored in `robots.json`.

Each robot carries its own credentials plus both tools' content:

.. code-block:: json

    {
      "version": 1,
      "robots": [
        {
          "id": "uuid",
          "name": "备注",
          "appid": "...",
          "secret": "...",
          "platform": "qq_official",
          "panel": {
            "scenes": {
              "c2c": {"enabled": true, "items": [{"name": "/help", "desc": "帮助"}]}
            }
          },
          "menu": {
            "enabled": true,
            "items": [{"type": "send_message", "name": "帮助", "message": "/help", "parent": ""}]
          }
        }
      ]
    }

`version` is a revision counter incremented on every successful write so stale
pages cannot overwrite newer config (optimistic concurrency, HTTP 409).

Reads fail loudly (`RobotConfigError`) instead of silently falling back to an
empty config — a broken file must never wipe live panels/menus on the next
sync. This module only does pure data handling; it never touches the Web API,
logging sinks or AstrBot runtime objects.
"""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from pathlib import Path
from typing import Any

from .config import mask_secret
from .constants import (
    PANEL_ITEM_DESC_MAX,
    PANEL_ITEM_NAME_MAX,
    PANEL_MAX_ITEMS,
    PLATFORM_TYPES,
    SCENES,
)
from .i18n import t
from .menu import menu_stats, validate_menu_entries

ROBOT_CONFIG_FILENAME = "robots.json"
ROBOT_NAME_MAX = 64


class RobotConfigError(ValueError):
    """Reading, validating or saving the unified robot config failed."""


def empty_robot_config() -> dict[str, Any]:
    return {"version": 1, "robots": []}


def _config_path(data_dir: str | Path) -> Path:
    return Path(data_dir) / ROBOT_CONFIG_FILENAME


def empty_panel_scenes() -> dict[str, dict[str, Any]]:
    return {scene: {"enabled": False, "items": []} for scene in SCENES}


def _normalize_panel_scenes(scenes: Any) -> dict[str, dict[str, Any]]:
    """Best-effort scene normalization for reads/exports (validation is separate)."""
    normalized = empty_panel_scenes()
    if not isinstance(scenes, dict):
        return normalized
    for scene in SCENES:
        raw_scene = scenes.get(scene)
        if not isinstance(raw_scene, dict):
            continue
        raw_items = raw_scene.get("items")
        items = [
            {
                "name": str(item.get("name") or ""),
                "desc": str(item.get("desc") or ""),
            }
            for item in (raw_items if isinstance(raw_items, list) else [])
            if isinstance(item, dict) and str(item.get("name") or "").strip()
        ]
        normalized[scene] = {"enabled": bool(raw_scene.get("enabled", False)), "items": items}
    return normalized


def _normalize_menu_section(menu: Any) -> dict[str, Any]:
    """Best-effort menu normalization for reads/exports (validation is separate)."""
    if not isinstance(menu, dict):
        return {"enabled": False, "items": []}
    entries, errors = validate_menu_entries(menu.get("items", []))
    return {
        "enabled": bool(menu.get("enabled", False)),
        "items": [] if errors else entries,
    }


def load_robot_config(data_dir: str | Path) -> dict[str, Any]:
    """Load the unified robot config from `data_dir`.

    Returns an empty structure when the file does not exist; raises
    :class:`RobotConfigError` on read/parse failures.
    """
    path = _config_path(data_dir)
    try:
        exists = path.exists()
    except OSError as exc:
        raise RobotConfigError(t("robot.error.read_failed", path=path, exc=exc)) from exc
    if not exists:
        return empty_robot_config()

    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise RobotConfigError(t("robot.error.read_failed", path=path, exc=exc)) from exc

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RobotConfigError(t("robot.error.invalid_json", exc=exc)) from exc

    if not isinstance(payload, dict):
        raise RobotConfigError(t("robot.error.top_level_object"))
    version = payload.get("version", 1)
    if type(version) is not int or version < 1:
        raise RobotConfigError(t("robot.error.version_invalid"))
    if not isinstance(payload.get("robots", []), list):
        raise RobotConfigError(t("robot.error.robots_type"))

    # Reuse the write-path normalization, but keep the original revision so
    # optimistic concurrency checks are not reset.
    normalized, errors = validate_robot_config(empty_robot_config(), payload)
    if errors:
        raise RobotConfigError("\n".join(errors))
    normalized["version"] = version
    return normalized


def save_robot_config(data_dir: str | Path, payload: dict[str, Any]) -> Path:
    """Atomically persist the unified robot config and return the path.

    The file contains ClientSecrets, so permissions are tightened to 0600
    before replacing the target (path-based chmod: os.fchmod is unavailable on
    Windows Python 3.10-3.12).
    """
    target = _config_path(data_dir)
    fd: int | None = None
    temp: Path | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            prefix=f".{target.name}.",
            suffix=".tmp",
            dir=target.parent,
        )
        temp = Path(temp_name)
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            fd = None
            file.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        os.chmod(temp, 0o600)
        os.replace(temp, target)
        temp = None
    except (OSError, TypeError, ValueError) as exc:
        raise RobotConfigError(t("robot.error.save_failed", path=target, exc=exc)) from exc
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        if temp is not None:
            try:
                temp.unlink()
            except OSError:
                pass
    return target


def _existing_secrets(existing: dict[str, Any]) -> dict[str, str]:
    secrets: dict[str, str] = {}
    robots = existing.get("robots")
    if not isinstance(robots, list):
        return secrets
    for robot in robots:
        if not isinstance(robot, dict):
            continue
        appid = str(robot.get("appid") or "").strip()
        secret = str(robot.get("secret") or "").strip()
        if appid and secret:
            secrets.setdefault(appid, secret)
    return secrets


def _validate_panel_scenes(
    raw_panel: Any,
    *,
    robot_index: int,
) -> tuple[dict[str, dict[str, Any]], list[str]]:
    errors: list[str] = []
    normalized = empty_panel_scenes()
    panel_path = f"robots[{robot_index}].panel"
    if not isinstance(raw_panel, dict):
        return normalized, [t("robot.error.panel_type", path=panel_path)]
    scenes = raw_panel.get("scenes")
    if not isinstance(scenes, dict):
        return normalized, [t("robot.error.scenes_type", path=f"{panel_path}.scenes")]

    for scene in scenes:
        if scene not in SCENES:
            errors.append(
                t(
                    "robot.error.scene_unknown",
                    path=f"{panel_path}.scenes.{scene}",
                    scene=scene,
                )
            )

    for scene in SCENES:
        scene_path = f"{panel_path}.scenes.{scene}"
        raw_scene = scenes.get(scene)
        if raw_scene is None:
            # Missing scenes default to disabled instead of failing the save.
            continue
        if not isinstance(raw_scene, dict):
            errors.append(t("robot.error.scene_type", path=scene_path))
            continue

        enabled = raw_scene.get("enabled", False)
        if not isinstance(enabled, bool):
            errors.append(t("robot.error.scene_enabled_type", path=f"{scene_path}.enabled"))
            continue

        raw_items = raw_scene.get("items", [])
        if not isinstance(raw_items, list):
            errors.append(t("robot.error.scene_items_type", path=f"{scene_path}.items"))
            continue
        if len(raw_items) > PANEL_MAX_ITEMS:
            errors.append(
                t(
                    "robot.error.scene_items_limit",
                    path=f"{scene_path}.items",
                    limit=PANEL_MAX_ITEMS,
                )
            )
            continue
        if enabled and not raw_items:
            errors.append(t("robot.error.scene_items_empty", path=f"{scene_path}.items"))
            continue

        items: list[dict[str, str]] = []
        item_errors: list[str] = []
        for item_index, raw_item in enumerate(raw_items):
            item_path = f"{scene_path}.items[{item_index}]"
            if not isinstance(raw_item, dict):
                item_errors.append(t("robot.error.item_type", path=item_path))
                continue
            raw_name = raw_item.get("name")
            name = raw_name.strip() if isinstance(raw_name, str) else ""
            if not name:
                item_errors.append(t("robot.error.item_name_required", path=f"{item_path}.name"))
                continue
            if len(name) > PANEL_ITEM_NAME_MAX:
                item_errors.append(
                    t(
                        "robot.error.item_name_too_long",
                        path=f"{item_path}.name",
                        limit=PANEL_ITEM_NAME_MAX,
                    )
                )
                continue
            raw_desc = raw_item.get("desc", "")
            if raw_desc is None:
                desc = ""
            elif isinstance(raw_desc, str):
                desc = raw_desc.strip()
            else:
                item_errors.append(t("robot.error.item_desc_type", path=f"{item_path}.desc"))
                continue
            if len(desc) > PANEL_ITEM_DESC_MAX:
                item_errors.append(
                    t(
                        "robot.error.item_desc_too_long",
                        path=f"{item_path}.desc",
                        limit=PANEL_ITEM_DESC_MAX,
                    )
                )
                continue
            items.append({"name": name, "desc": desc})

        if item_errors:
            errors.extend(item_errors)
            continue
        normalized[scene] = {"enabled": enabled, "items": items}

    return normalized, errors


def validate_robot_config(
    existing: dict[str, Any],
    payload: dict[str, Any],
) -> tuple[dict[str, Any], list[str]]:
    """Validate and normalize a submitted robot config.

    Returns (normalized config, errors); a non-empty error list means the
    caller must not persist anything. AppIDs are unique across the config; an
    empty secret keeps the stored secret of the same appid, while new robots
    must provide one.
    """
    errors: list[str] = []
    if not isinstance(payload, dict):
        return empty_robot_config(), [t("robot.error.payload_type")]
    if "robots" not in payload:
        return empty_robot_config(), [t("robot.error.robots_required")]
    raw_robots = payload.get("robots")
    if not isinstance(raw_robots, list):
        return empty_robot_config(), [t("robot.error.robots_list")]

    secret_by_appid = _existing_secrets(existing)
    robots: list[dict[str, Any]] = []
    seen_appids: set[str] = set()
    seen_ids: set[str] = set()

    for index, raw_robot in enumerate(raw_robots):
        robot_path = f"robots[{index}]"
        if not isinstance(raw_robot, dict):
            errors.append(t("robot.error.robot_entry_type", path=robot_path))
            continue

        raw_appid = raw_robot.get("appid")
        appid = raw_appid.strip() if isinstance(raw_appid, str) else ""
        if not appid:
            errors.append(t("robot.error.appid_required", path=f"{robot_path}.appid"))
            continue
        if appid in seen_appids:
            errors.append(t("robot.error.appid_duplicate", path=f"{robot_path}.appid", appid=appid))
            continue
        seen_appids.add(appid)

        raw_name = raw_robot.get("name")
        name = raw_name.strip() if isinstance(raw_name, str) else ""
        if not name:
            errors.append(t("robot.error.name_required", path=f"{robot_path}.name"))
            continue
        if len(name) > ROBOT_NAME_MAX:
            errors.append(
                t("robot.error.name_too_long", path=f"{robot_path}.name", limit=ROBOT_NAME_MAX)
            )
            continue

        raw_platform = raw_robot.get("platform")
        platform = raw_platform.strip() if isinstance(raw_platform, str) else ""
        if platform not in PLATFORM_TYPES:
            errors.append(
                t(
                    "robot.error.platform_unsupported",
                    path=f"{robot_path}.platform",
                    platform=platform,
                )
            )
            continue

        raw_secret = raw_robot.get("secret")
        if not isinstance(raw_secret, str):
            errors.append(t("robot.error.secret_type", path=f"{robot_path}.secret"))
            continue
        secret = raw_secret.strip()
        if not secret:
            secret = secret_by_appid.get(appid, "")
        if not secret:
            errors.append(t("robot.error.secret_required", path=f"{robot_path}.secret"))
            continue

        scenes, scene_errors = _validate_panel_scenes(
            raw_robot.get("panel"),
            robot_index=index,
        )
        if scene_errors:
            errors.extend(scene_errors)
            continue

        raw_menu = raw_robot.get("menu")
        menu_path = f"{robot_path}.menu"
        if not isinstance(raw_menu, dict):
            errors.append(t("robot.error.menu_type", path=menu_path))
            continue
        menu_enabled = raw_menu.get("enabled", False)
        if not isinstance(menu_enabled, bool):
            errors.append(t("robot.error.menu_enabled_type", path=f"{menu_path}.enabled"))
            continue
        menu_items, menu_errors = validate_menu_entries(raw_menu.get("items", []))
        if menu_errors:
            errors.extend(f"{menu_path}.{error}" for error in menu_errors)
            continue
        if menu_enabled and not menu_items:
            errors.append(t("robot.error.menu_items_empty", path=f"{menu_path}.items"))
            continue

        robot_id = raw_robot.get("id")
        if isinstance(robot_id, str) and robot_id.strip():
            normalized_id = robot_id.strip()
        else:
            normalized_id = str(uuid.uuid4())
        if normalized_id in seen_ids:
            errors.append(t("robot.error.id_duplicate", path=f"{robot_path}.id", id=normalized_id))
            continue
        seen_ids.add(normalized_id)

        robots.append(
            {
                "id": normalized_id,
                "name": name,
                "appid": appid,
                "secret": secret,
                "platform": platform,
                "panel": {"scenes": scenes},
                "menu": {"enabled": menu_enabled, "items": menu_items},
            }
        )

    if errors:
        return empty_robot_config(), errors
    return {"version": 1, "robots": robots}, []


def export_robot_config(config: dict[str, Any]) -> dict[str, Any]:
    """Export the config for the view; secrets are masked, never plaintext."""
    robots: list[dict[str, Any]] = []
    raw_robots = config.get("robots")
    if isinstance(raw_robots, list):
        for raw_robot in raw_robots:
            if not isinstance(raw_robot, dict):
                continue
            appid = str(raw_robot.get("appid") or "").strip()
            if not appid:
                continue
            secret = str(raw_robot.get("secret") or "").strip()
            raw_panel = raw_robot.get("panel")
            scenes = raw_panel.get("scenes") if isinstance(raw_panel, dict) else None
            robots.append(
                {
                    "id": str(raw_robot.get("id") or ""),
                    "name": str(raw_robot.get("name") or ""),
                    "appid": appid,
                    "platform": str(raw_robot.get("platform") or ""),
                    "secret_masked": mask_secret(secret),
                    "secret_set": bool(secret),
                    "panel": {"scenes": _normalize_panel_scenes(scenes)},
                    "menu": _normalize_menu_section(raw_robot.get("menu")),
                }
            )

    version = config.get("version", 1)
    if type(version) is not int or version < 1:
        version = 1
    return {"version": version, "robots": robots}


def _iter_valid_robots(config: dict[str, Any]) -> list[dict[str, Any]]:
    raw_robots = config.get("robots")
    if not isinstance(raw_robots, list):
        return []
    robots: list[dict[str, Any]] = []
    for raw in raw_robots:
        if not isinstance(raw, dict):
            continue
        appid = str(raw.get("appid") or "").strip()
        secret = str(raw.get("secret") or "").strip()
        if not appid or not secret:
            continue
        robots.append(raw)
    return robots


def get_panel_runtime_robots(config: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert the unified config into the panel syncer's runtime robot list.

    `scenes` maps every scene to its item list; only enabled scenes keep their
    items, so disabled scenes are cleaned up on the QQ side during sync.
    """
    runtime: list[dict[str, Any]] = []
    for raw in _iter_valid_robots(config):
        raw_panel = raw.get("panel")
        scenes = raw_panel.get("scenes") if isinstance(raw_panel, dict) else None
        normalized = _normalize_panel_scenes(scenes)
        runtime.append(
            {
                "id": str(raw.get("id") or raw.get("appid") or ""),
                "name": str(raw.get("name") or ""),
                "appid": str(raw.get("appid") or "").strip(),
                "secret": str(raw.get("secret") or "").strip(),
                "platform": str(raw.get("platform") or "qq_official"),
                "scenes": {
                    scene: (
                        [dict(item) for item in normalized[scene]["items"]]
                        if normalized[scene]["enabled"]
                        else []
                    )
                    for scene in SCENES
                },
            }
        )
    return runtime


def get_menu_runtime_robots(config: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert the unified config into the menu syncer's runtime robot list."""
    runtime: list[dict[str, Any]] = []
    for raw in _iter_valid_robots(config):
        menu = _normalize_menu_section(raw.get("menu"))
        runtime.append(
            {
                "id": str(raw.get("id") or raw.get("appid") or ""),
                "name": str(raw.get("name") or ""),
                "appid": str(raw.get("appid") or "").strip(),
                "secret": str(raw.get("secret") or "").strip(),
                "platform": str(raw.get("platform") or "qq_official"),
                "menu": menu,
            }
        )
    return runtime


def robot_item_counts(config: dict[str, Any]) -> dict[str, Any]:
    """Count robots and configured items for the status overview."""
    result: dict[str, Any] = {
        "robots": 0,
        "panel_items": 0,
        "panel_scenes": 0,
        "menu_items": 0,
        "menu_enabled": 0,
    }
    for raw in _iter_valid_robots(config):
        result["robots"] += 1
        raw_panel = raw.get("panel")
        scenes = _normalize_panel_scenes(
            raw_panel.get("scenes") if isinstance(raw_panel, dict) else None
        )
        for scene in SCENES:
            if scenes[scene]["enabled"]:
                result["panel_scenes"] += 1
                result["panel_items"] += len(scenes[scene]["items"])
        menu = _normalize_menu_section(raw.get("menu"))
        if menu["enabled"]:
            result["menu_enabled"] += 1
            result["menu_items"] += menu_stats(menu["items"])["total"]
    return result


__all__ = [
    "ROBOT_CONFIG_FILENAME",
    "ROBOT_NAME_MAX",
    "RobotConfigError",
    "empty_panel_scenes",
    "empty_robot_config",
    "export_robot_config",
    "get_menu_runtime_robots",
    "get_panel_runtime_robots",
    "load_robot_config",
    "robot_item_counts",
    "save_robot_config",
    "validate_robot_config",
]
