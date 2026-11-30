"""QQ C2C custom menu entry normalization and validation.

The view and `robots.json` store menus as a flat editor entry list:

- ``{"type": "menu", "name": ...}`` — a top-level folder with sub-items
- ``{"type": "send_message", "name": ..., "message": ..., "parent": ...}``
- ``{"type": "link", "name": ..., "link": ..., "parent": ...}``
- ``{"type": "switch", "name": ..., "switch_id": ..., "default": bool}``

``parent`` references the owning folder's name (empty for top-level items).
`menu_from_entries` assembles the flat list into the QQ API menu tree.

Limits (QQ official docs): at most 10 top-level items, at most 5 sub-items per
folder; top-level names count a CJK character as 2 and are capped at 10,
sub-item names are capped at 14.
"""

from __future__ import annotations

from typing import Any

from astrbot.api import logger

from .constants import (
    LOG_TAG,
    MENU_ITEM_NAME_MAX,
    MENU_SUB_ITEM_MAX,
    MENU_SUB_ITEM_NAME_MAX,
    MENU_TOP_LEVEL_MAX,
)
from .i18n import t
from .log_stream import log_message

MENU_TYPES = frozenset({"switch", "send_message", "link", "menu"})
SUB_MENU_TYPES = frozenset({"send_message", "link"})


def display_width(value: str) -> int:
    """QQ-style display width: non-ASCII characters (e.g. CJK) count as 2."""
    return sum(2 if ord(char) > 127 else 1 for char in value)


def normalize_link(value: str) -> str | None:
    """Normalize a user-supplied link to the https:// form QQ requires.

    The QQ menu API rejects links not starting with https:// (error 40030008);
    tolerate a missing scheme or an accidental http:// prefix here. The
    frontend `normalizeLink` must stay consistent with this function.
    """
    value = value.strip()
    if not value:
        return None
    lowered = value.lower()
    if lowered.startswith("https://"):
        return "https://" + value[len("https://") :]
    if lowered.startswith("http://"):
        return "https://" + value[len("http://") :]
    if value.startswith("//"):
        return "https:" + value
    return "https://" + value


def _normalize_item(item: Any, allowed_types: frozenset[str] = MENU_TYPES) -> dict[str, Any] | None:
    """Normalize one editor entry into the internal structure."""
    if not isinstance(item, dict):
        return None
    item_type = item.get("type")
    name = item.get("name")
    if item_type not in allowed_types or not isinstance(name, str) or not name.strip():
        return None
    parent = item.get("parent")
    result: dict[str, Any] = {
        "type": item_type,
        "name": name.strip(),
        "parent": parent.strip() if isinstance(parent, str) else "",
    }
    if item_type == "send_message":
        message = item.get("message")
        if not isinstance(message, str) or not message.strip():
            return None
        result["message"] = message.strip()
    elif item_type == "link":
        link = item.get("link")
        normalized = normalize_link(link) if isinstance(link, str) else None
        if normalized is None:
            return None
        result["link"] = normalized
    elif item_type == "switch":
        switch_id = item.get("switch_id")
        if not isinstance(switch_id, str) or not switch_id.strip():
            return None
        default = item.get("default", False)
        result["switch_id"] = switch_id.strip()
        result["default"] = default if isinstance(default, bool) else False
    return result


def _to_qq_item(item: dict[str, Any]) -> dict[str, Any]:
    """Convert one internal entry into the QQ API menu item shape."""
    result: dict[str, Any] = {"type": item["type"], "name": item["name"]}
    if item["type"] == "send_message":
        result["send_message"] = item["message"]
    elif item["type"] == "link":
        result["link"] = item["link"]
    elif item["type"] == "switch":
        result["switch"] = {
            "switch_id": item["switch_id"],
            "default": item["default"],
        }
    return result


def menu_from_entries(entries: Any) -> dict[str, list[dict[str, Any]]]:
    """Assemble a flat editor entry list into the QQ API menu tree."""
    if not isinstance(entries, list):
        return {"items": []}
    normalized = [item for raw in entries if (item := _normalize_item(raw)) is not None]

    # Sub-items reference their folder through `parent`; invalid entries whose
    # folder does not exist are dropped with a warning instead of failing sync.
    pending_children: dict[str, list[dict[str, Any]]] = {}
    for item in normalized:
        if item["type"] in SUB_MENU_TYPES and item["parent"]:
            pending_children.setdefault(item["parent"], []).append(item)

    items: list[dict[str, Any]] = []
    for item in normalized:
        if item["type"] == "menu":
            children = pending_children.pop(item["name"], [])
            items.append(
                {
                    "type": "menu",
                    "name": item["name"],
                    "sub_menu_items": [_to_qq_item(child) for child in children],
                }
            )
        elif not item["parent"]:
            items.append(_to_qq_item(item))

    if pending_children:
        log_message(
            logger,
            "warning",
            f"{LOG_TAG} " + t("log.unmatched_parent", parents=", ".join(sorted(pending_children))),
        )
    return {"items": items}


def menu_stats(entries: Any) -> dict[str, int]:
    """Count top-level items and sub-items of a flat editor entry list."""
    if not isinstance(entries, list):
        return {"top_level": 0, "sub_items": 0, "total": 0}
    total = 0
    sub_items = 0
    for raw in entries:
        if not isinstance(raw, dict):
            continue
        total += 1
        if str(raw.get("parent") or ""):
            sub_items += 1
    return {"top_level": total - sub_items, "sub_items": sub_items, "total": total}


def validate_menu_entries(raw_menu: Any) -> tuple[list[dict[str, Any]], list[str]]:
    """Validate a submitted flat editor entry list.

    Returns (normalized entries, errors); a non-empty error list means the
    caller must not persist anything.
    """
    if not isinstance(raw_menu, list):
        return [], [t("menu.error.entries_type")]

    entries: list[dict[str, Any]] = []
    errors: list[str] = []
    menu_names: set[str] = set()
    child_counts: dict[str, int] = {}
    child_names: dict[str, set[str]] = {}
    switch_ids: set[str] = set()

    for index, raw in enumerate(raw_menu):
        path = f"menu[{index}]"
        if not isinstance(raw, dict):
            errors.append(t("menu.error.entry_type", path=path))
            continue
        item_type = str(raw.get("type") or "")
        name = str(raw.get("name") or "").strip()
        parent = str(raw.get("parent") or "").strip()

        if item_type not in MENU_TYPES:
            errors.append(t("menu.error.type_invalid", path=f"{path}.type"))
            continue
        if not name:
            errors.append(t("menu.error.name_required", path=f"{path}.name"))
            continue

        if item_type == "menu":
            if parent:
                errors.append(t("menu.error.parent_not_allowed", name=name))
                continue
            if display_width(name) > MENU_ITEM_NAME_MAX:
                errors.append(
                    t("menu.error.name_too_long", path=f"{path}.name", limit=MENU_ITEM_NAME_MAX)
                )
                continue
            if name in menu_names:
                errors.append(t("menu.error.duplicate", name=name))
                continue
            menu_names.add(name)
            entries.append({"type": "menu", "name": name})
            continue

        if item_type == "switch":
            if parent:
                errors.append(t("menu.error.switch_parent_not_allowed", name=name))
                continue
            if display_width(name) > MENU_ITEM_NAME_MAX:
                errors.append(
                    t("menu.error.name_too_long", path=f"{path}.name", limit=MENU_ITEM_NAME_MAX)
                )
                continue
            switch_id = str(raw.get("switch_id") or "").strip()
            if not switch_id:
                errors.append(t("menu.error.switch_id_required", name=name))
                continue
            if switch_id in switch_ids:
                errors.append(t("menu.error.switch_id_duplicate", switch_id=switch_id))
                continue
            switch_ids.add(switch_id)
            entries.append(
                {
                    "type": "switch",
                    "name": name,
                    "switch_id": switch_id,
                    "default": bool(raw.get("default", False)),
                }
            )
            continue

        # send_message / link may live at top level or under a folder.
        name_limit = MENU_SUB_ITEM_NAME_MAX if parent else MENU_ITEM_NAME_MAX
        if display_width(name) > name_limit:
            errors.append(t("menu.error.name_too_long", path=f"{path}.name", limit=name_limit))
            continue

        if item_type == "send_message":
            message = raw.get("message")
            if not isinstance(message, str) or not message.strip():
                errors.append(t("menu.error.message_required", name=name))
                continue
            entries.append(
                {
                    "type": "send_message",
                    "name": name,
                    "message": message.strip(),
                    "parent": parent,
                }
            )
            continue

        link = raw.get("link")
        normalized_link = normalize_link(link) if isinstance(link, str) else None
        if normalized_link is None:
            errors.append(t("menu.error.link_required", name=name))
            continue
        entries.append(
            {
                "type": "link",
                "name": name,
                "link": normalized_link,
                "parent": parent,
            }
        )

    top_level_count = sum(1 for entry in entries if not entry.get("parent"))
    for entry in entries:
        parent = str(entry.get("parent") or "")
        if not parent:
            continue
        if parent not in menu_names:
            errors.append(t("menu.error.parent_invalid", name=entry["name"], parent=parent))
            continue
        child_counts[parent] = child_counts.get(parent, 0) + 1
        name = str(entry["name"])
        sibling_names = child_names.setdefault(parent, set())
        if name in sibling_names:
            errors.append(t("menu.error.child_duplicate", name=name, parent=parent))
        else:
            sibling_names.add(name)

    if top_level_count > MENU_TOP_LEVEL_MAX:
        errors.append(t("menu.error.top_limit", limit=MENU_TOP_LEVEL_MAX))
    for name, count in child_counts.items():
        if count > MENU_SUB_ITEM_MAX:
            errors.append(t("menu.error.sub_limit", name=name, limit=MENU_SUB_ITEM_MAX))

    return entries, errors


__all__ = [
    "MENU_TYPES",
    "SUB_MENU_TYPES",
    "display_width",
    "menu_from_entries",
    "menu_stats",
    "normalize_link",
    "validate_menu_entries",
]
