"""Lightweight runtime i18n support.

Zero third-party dependencies: loads flat translation tables from
`core/i18n/<lang>.json` and exposes a module-level singleton plus the
convenience function `t`.

Note: this module serves runtime log/progress text. It is a separate pipeline
from the WebUI-only `.astrbot-plugin/i18n/*.json` (nested metadata/config/views
structure read by AstrBot) — do not mix them up:

- core/i18n/*.json              -> runtime flat keys, read by this Translator
- .astrbot-plugin/i18n/*.json   -> WebUI metadata/config/views, read by AstrBot
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from astrbot.api import logger

from .constants import LOG_TAG
from .log_stream import log_message

SUPPORTED_LANGUAGES: tuple[str, ...] = ("zh-CN", "en-US", "ru-RU", "ja-JP")
DEFAULT_LANGUAGE: str = "zh-CN"

_instance: Translator | None = None


class Translator:
    """JSON translation loader with zh-CN fallback lookup."""

    def __init__(
        self,
        locales_dir: Path | str,
        language: str = DEFAULT_LANGUAGE,
    ) -> None:
        self.locales_dir = Path(locales_dir)
        self._fallback_lang = DEFAULT_LANGUAGE
        self._active: dict[str, str] = {}
        self._fallback: dict[str, str] = {}
        self._language: str = DEFAULT_LANGUAGE
        # Load the fallback table first so a failed set_language still works.
        self._fallback = self._load_dict(self._fallback_lang)
        self.set_language(language)

    @property
    def language(self) -> str:
        """The currently active language."""
        return self._language

    def set_language(self, language: str | None) -> None:
        """Switch language, falling back to DEFAULT_LANGUAGE with a warning.

        Non-string config values fall back to the default language directly so
        callers never have to guard `.strip()` calls.
        """
        if not isinstance(language, str):
            language = DEFAULT_LANGUAGE
        target = (language or DEFAULT_LANGUAGE).strip()
        if target not in SUPPORTED_LANGUAGES:
            log_message(
                logger,
                "warning",
                f"{LOG_TAG} "
                + self._diagnostic(
                    "log.unsupported_language",
                    f"unsupported language={target!r}, fallback to {DEFAULT_LANGUAGE}",
                    language=target,
                    fallback=DEFAULT_LANGUAGE,
                ),
            )
            target = DEFAULT_LANGUAGE
        if target == self._fallback_lang:
            self._active = self._fallback
        else:
            loaded = self._load_dict(target)
            if not loaded:
                log_message(
                    logger,
                    "warning",
                    f"{LOG_TAG} "
                    + self._diagnostic(
                        "log.locale_not_loaded",
                        f"no translations loaded for {target}, fallback to {DEFAULT_LANGUAGE}",
                        language=target,
                        fallback=DEFAULT_LANGUAGE,
                    ),
                )
                self._active = self._fallback
                target = DEFAULT_LANGUAGE
            else:
                self._active = loaded
        self._language = target

    def t(self, key: str, **kwargs: Any) -> str:
        """Translate a key, falling back to zh-CN, then to the key itself."""
        template = self._active.get(key)
        if template is None:
            template = self._fallback.get(key)
        if template is None:
            return key
        if not kwargs:
            return template
        try:
            return template.format(**kwargs)
        except Exception as exc:
            log_message(
                logger,
                "debug",
                f"{LOG_TAG} "
                + self._diagnostic(
                    "log.i18n_format_failed",
                    f"i18n format failed key={key} kwargs={kwargs}: {exc}",
                    key=key,
                    kwargs=kwargs,
                    exc=exc,
                ),
            )
            return template

    def _diagnostic(self, message_key: str, default: str, /, **kwargs: Any) -> str:
        """Translate this module's own diagnostics; English default as fallback."""
        template = self._active.get(message_key) or self._fallback.get(message_key) or default
        try:
            return template.format(**kwargs)
        except Exception:
            return default

    def _load_dict(self, language: str) -> dict[str, str]:
        """Load one locale JSON file; any failure returns {} with a warning."""
        path = self.locales_dir / f"{language}.json"
        if not path.exists():
            log_message(
                logger,
                "warning",
                f"{LOG_TAG} "
                + self._diagnostic(
                    "log.locale_file_missing",
                    f"locale file not found: {path}",
                    path=path,
                ),
            )
            return {}
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as exc:
            log_message(
                logger,
                "warning",
                f"{LOG_TAG} "
                + self._diagnostic(
                    "log.locale_load_failed",
                    f"load locale {path} failed: {exc}",
                    path=path,
                    exc=exc,
                ),
            )
            return {}
        if not isinstance(data, dict):
            log_message(
                logger,
                "warning",
                f"{LOG_TAG} "
                + self._diagnostic(
                    "log.locale_not_object",
                    f"locale {path} is not a JSON object, ignored",
                    path=path,
                ),
            )
            return {}
        return {str(k): v for k, v in data.items() if isinstance(v, str)}


def initialize(
    locales_dir: Path | str,
    language: str = DEFAULT_LANGUAGE,
) -> Translator:
    """Initialize (or reset) the module-level singleton and return it."""
    global _instance
    _instance = Translator(locales_dir, language)
    return _instance


def get_instance() -> Translator:
    """Return the initialized singleton, creating a default one if needed."""
    global _instance
    if _instance is None:
        default_dir = Path(__file__).resolve().parent / "i18n"
        _instance = Translator(default_dir, DEFAULT_LANGUAGE)
    return _instance


def t(key: str, **kwargs: Any) -> str:
    """Convenience translate function, equivalent to get_instance().t(...)."""
    return get_instance().t(key, **kwargs)


__all__ = [
    "DEFAULT_LANGUAGE",
    "SUPPORTED_LANGUAGES",
    "Translator",
    "get_instance",
    "initialize",
    "t",
]
