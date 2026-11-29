"""Plugin data directory resolution.

AstrBot convention: runtime plugin data belongs in
`<AstrBot data>/plugin_data/<plugin_name>/` so it is migrated, backed up and
audited together with AstrBot instead of being scattered in the repository.

AstrBot v4.30.0 exposes the path helpers through `astrbot.api.util`; earlier
multi-version fallback chains (StarTools, context attributes, environment
guessing) were removed together with support for older hosts.
"""

from __future__ import annotations

from pathlib import Path

from astrbot.api.util import get_astrbot_plugin_data_path

from .constants import PLUGIN_NAME


def resolve_plugin_data_dir(plugin_name: str = PLUGIN_NAME) -> Path:
    """Return `<AstrBot data>/plugin_data/<plugin_name>/`.

    Only resolves the path; stores create the directory before writing.
    """
    return Path(get_astrbot_plugin_data_path()) / plugin_name


__all__ = ["resolve_plugin_data_dir"]
