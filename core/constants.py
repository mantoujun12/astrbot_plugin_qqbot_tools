"""Plugin-wide constants: identity, QQ API limits and shared defaults."""

from __future__ import annotations

import re

PLUGIN_NAME = "astrbot_plugin_qqbot_tools"
# Keep in sync with metadata.yaml's version; scripts/bump_version.py updates both.
PLUGIN_VERSION = "v1.0.1"
LOG_TAG = "[qqbot-tools]"

# QQ command panel scenes.
SCENES: tuple[str, ...] = ("c2c", "group", "channel", "dm")
DEFAULT_SCENES: list[str] = ["c2c", "group"]

# QQ command panel limits (https://bot.q.qq.com/wiki/develop/api-v2/).
PANEL_ITEM_NAME_MAX = 14
PANEL_ITEM_DESC_MAX = 30
PANEL_MAX_ITEMS = 20
PANEL_REMARK_MAX = 255
# Every panel.items entry must carry a type; QQ rejects the whole panel with
# 40030015 otherwise. This plugin only writes command entries.
PANEL_ITEM_TYPE = "command"

# QQ C2C custom menu limits: at most 10 top-level items (a CJK character
# counts as 2), at most 5 sub-items per sub-menu.
MENU_TOP_LEVEL_MAX = 10
MENU_SUB_ITEM_MAX = 5
MENU_ITEM_NAME_MAX = 10
MENU_SUB_ITEM_NAME_MAX = 14
MENU_LIMITS: dict[str, int] = {
    "top_level_max": MENU_TOP_LEVEL_MAX,
    "sub_items_max": MENU_SUB_ITEM_MAX,
    "name_max": MENU_ITEM_NAME_MAX,
    "sub_name_max": MENU_SUB_ITEM_NAME_MAX,
}

# QQ platform adapter types supported by this plugin.
PLATFORM_TYPES: tuple[str, ...] = ("qq_official", "qq_official_webhook")

# Default view theme colors, aligned with the AstrBot dashboard palette.
DEFAULT_PRIMARY_COLOR = "#3c96ca"
DEFAULT_SECONDARY_COLOR = "#2f86bd"
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

__all__ = [
    "DEFAULT_PRIMARY_COLOR",
    "DEFAULT_SCENES",
    "DEFAULT_SECONDARY_COLOR",
    "HEX_COLOR_RE",
    "LOG_TAG",
    "MENU_ITEM_NAME_MAX",
    "MENU_LIMITS",
    "MENU_SUB_ITEM_MAX",
    "MENU_SUB_ITEM_NAME_MAX",
    "MENU_TOP_LEVEL_MAX",
    "PANEL_ITEM_DESC_MAX",
    "PANEL_ITEM_NAME_MAX",
    "PANEL_ITEM_TYPE",
    "PANEL_MAX_ITEMS",
    "PANEL_REMARK_MAX",
    "PLATFORM_TYPES",
    "PLUGIN_NAME",
    "PLUGIN_VERSION",
    "SCENES",
]
