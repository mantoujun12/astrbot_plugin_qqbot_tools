"""Plugin config helpers: read, validate, export and persist.

Robot credentials, panel scenes and menu content are NOT part of the plugin
config; they live in `robots.json` under the plugin data dir (see
`core/robot_config.py`). The plugin config only carries the log language and
the view theme colors.

Except for `save_config_values`, which invokes the host-provided persist
callback, every function here is a pure data transformation.
"""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from .constants import DEFAULT_PRIMARY_COLOR, DEFAULT_SECONDARY_COLOR, HEX_COLOR_RE
from .i18n import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES, t


def mask_appid(value: Any) -> str:
    """Mask an AppID for display: keep the first 3 and last 2 characters."""
    text = str(value or "")
    if not text:
        return ""
    if len(text) <= 6:
        return "*" * len(text)
    return f"{text[:3]}{'*' * (len(text) - 5)}{text[-2:]}"


def mask_secret(value: Any) -> str:
    """Mask a ClientSecret for display; the plaintext never leaves the backend."""
    text = str(value or "")
    if not text:
        return ""
    if len(text) <= 6:
        return "*" * len(text)
    return f"{text[:2]}{'*' * (len(text) - 4)}{text[-2:]}"


def get_language(config: dict[str, Any]) -> str:
    """Return the configured log language, falling back to the default."""
    language = config.get("language")
    return language if language in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE


def get_theme_colors(config: dict[str, Any]) -> dict[str, str]:
    """Read the view theme colors, falling back to the default palette."""
    primary = config.get("primary_color")
    secondary = config.get("secondary_color")
    primary_text = primary.strip() if isinstance(primary, str) else ""
    secondary_text = secondary.strip() if isinstance(secondary, str) else ""
    return {
        "primary_color": (
            primary_text.lower() if HEX_COLOR_RE.fullmatch(primary_text) else DEFAULT_PRIMARY_COLOR
        ),
        "secondary_color": (
            secondary_text.lower()
            if HEX_COLOR_RE.fullmatch(secondary_text)
            else DEFAULT_SECONDARY_COLOR
        ),
    }


def export_plugin_config(config: dict[str, Any]) -> dict[str, Any]:
    """Export the plugin config as the view's config endpoint response."""
    return {
        "language": get_language(config),
        **get_theme_colors(config),
    }


def normalize_config_payload(
    existing: dict[str, Any],
    payload: dict[str, Any],
) -> tuple[dict[str, Any], list[str]]:
    """Validate a partial config submission from the view.

    Missing fields keep their existing values so the settings page and other
    pages cannot overwrite each other. Returns (normalized values, errors);
    a non-empty error list means the caller must not persist anything.
    """
    errors: list[str] = []
    values: dict[str, Any] = {}

    if "language" in payload:
        language = payload.get("language")
        if not isinstance(language, str) or language not in SUPPORTED_LANGUAGES:
            errors.append(
                t(
                    "config.error.language",
                    value=language,
                    supported=t("common.list_separator").join(SUPPORTED_LANGUAGES),
                )
            )
        else:
            values["language"] = language

    for field in ("primary_color", "secondary_color"):
        if field not in payload:
            continue
        raw_color = payload.get(field)
        color = raw_color.strip() if isinstance(raw_color, str) else ""
        if not HEX_COLOR_RE.fullmatch(color):
            errors.append(t("config.error.theme_color", field=field, value=raw_color))
        else:
            values[field] = color.lower()

    return values, errors


async def save_config_values(
    config: MutableMapping[str, Any],
    values: dict[str, Any],
    *,
    save_async: Callable[[], Awaitable[Any]] | None = None,
    save_sync: Callable[[], Any] | None = None,
) -> None:
    """Merge normalized values into memory and persist, rolling back on failure.

    The host persists through AstrBotConfig itself, so memory is updated first
    and `save_config_async()` / `save_config()` is called afterwards. If the
    write fails (disk full, permissions, host error) the in-memory config is
    restored from the snapshot to avoid diverging from the on-disk config.
    Task cancellation is not treated as a persist failure: the host's async
    save may already have committed in a thread, and rolling back memory then
    would itself diverge from disk.
    """
    persist = save_async if callable(save_async) else save_sync
    if not callable(persist):
        raise RuntimeError(t("web.config_unavailable"))

    snapshot = dict(config)
    config.update(values)
    try:
        result = persist()
        if inspect.isawaitable(result):
            await result
    except Exception:
        config.clear()
        config.update(snapshot)
        raise


__all__ = [
    "export_plugin_config",
    "get_language",
    "get_theme_colors",
    "mask_appid",
    "mask_secret",
    "normalize_config_payload",
    "save_config_values",
]
