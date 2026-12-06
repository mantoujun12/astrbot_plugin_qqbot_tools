"""Core package public API."""

from .config import (
    export_plugin_config,
    get_language,
    get_theme_colors,
    mask_appid,
    mask_secret,
    normalize_config_payload,
    save_config_values,
)
from .constants import (
    DEFAULT_PRIMARY_COLOR,
    DEFAULT_SECONDARY_COLOR,
    LOG_TAG,
    MENU_LIMITS,
    PANEL_ITEM_DESC_MAX,
    PANEL_ITEM_NAME_MAX,
    PANEL_MAX_ITEMS,
    PLATFORM_TYPES,
    PLUGIN_NAME,
    PLUGIN_VERSION,
    SCENES,
)
from .i18n import (
    DEFAULT_LANGUAGE,
    SUPPORTED_LANGUAGES,
    Translator,
    get_instance,
    initialize,
    t,
)
from .log_stream import LogBuffer, LogEntry, log_message, set_log_buffer
from .menu import menu_from_entries, menu_stats, normalize_link, validate_menu_entries
from .menu_syncer import MenuSynchronizer
from .panel_syncer import EventCallback, PanelSyncer, PanelSyncError, ProgressCallback
from .paths import resolve_plugin_data_dir
from .qq_client import QQApiError, QQClient
from .robot_config import (
    ROBOT_CONFIG_FILENAME,
    RobotConfigError,
    empty_robot_config,
    export_robot_config,
    get_menu_runtime_robots,
    get_panel_runtime_robots,
    load_robot_config,
    robot_item_counts,
    save_robot_config,
    validate_robot_config,
)
from .state import MenuStateStore, PanelStateStore, menu_digest
from .sync_runner import SyncRunCallable, SyncRunner
from .web_api import WebApiBundle, build_status, register_web_apis

__all__ = [
    "DEFAULT_LANGUAGE",
    "DEFAULT_PRIMARY_COLOR",
    "DEFAULT_SECONDARY_COLOR",
    "EventCallback",
    "LOG_TAG",
    "LogBuffer",
    "LogEntry",
    "MENU_LIMITS",
    "MenuStateStore",
    "MenuSynchronizer",
    "PANEL_ITEM_DESC_MAX",
    "PANEL_ITEM_NAME_MAX",
    "PANEL_MAX_ITEMS",
    "PLATFORM_TYPES",
    "PLUGIN_NAME",
    "PLUGIN_VERSION",
    "PanelStateStore",
    "PanelSyncError",
    "PanelSyncer",
    "ProgressCallback",
    "QQApiError",
    "QQClient",
    "ROBOT_CONFIG_FILENAME",
    "RobotConfigError",
    "SCENES",
    "SUPPORTED_LANGUAGES",
    "SyncRunCallable",
    "SyncRunner",
    "Translator",
    "WebApiBundle",
    "build_status",
    "empty_robot_config",
    "export_plugin_config",
    "export_robot_config",
    "get_instance",
    "get_language",
    "get_menu_runtime_robots",
    "get_panel_runtime_robots",
    "get_theme_colors",
    "initialize",
    "load_robot_config",
    "log_message",
    "mask_appid",
    "mask_secret",
    "menu_digest",
    "menu_from_entries",
    "menu_stats",
    "normalize_config_payload",
    "normalize_link",
    "register_web_apis",
    "resolve_plugin_data_dir",
    "robot_item_counts",
    "save_config_values",
    "save_robot_config",
    "set_log_buffer",
    "t",
    "validate_menu_entries",
    "validate_robot_config",
]
