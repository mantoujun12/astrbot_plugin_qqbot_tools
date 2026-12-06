# AGENTS.md

## Project overview

QQ Bot Tools (`astrbot_plugin_qqbot_tools`) is an AstrBot plugin that provides utility tools for QQ Official bots (`qq_official` / `qq_official_webhook`). It currently ships two tools:

- **Custom command panel**: per-robot, per-scene (`c2c` / `group` / `channel` / `dm`) command entries are written into the QQ official bot command panel.
- **Custom menu**: per-robot C2C custom menus (`send_message` / `link` / `switch` / sub-menus) are written into the QQ official bot global menu.

This plugin is the merged rewrite of two legacy plugins and **only supports AstrBot >= 4.30.0** (`astrbot_version` in `metadata.yaml` is the single source of truth). Do not reintroduce multi-version compatibility shims.

- Legacy panel plugin: https://github.com/mantoujun12/astrbot_plugin_qq_custom_command_panel
- Legacy menu plugin: https://github.com/mantoujun12/astrbot_plugin_qq_custom_menu

## Tech stack

- Python 3.12+ (`from __future__ import annotations`, `X | None` unions)
- aiohttp for QQ API calls (provided by the AstrBot host, not declared in `requirements.txt`; `PyYAML` is the only declared dependency)
- AstrBot Star plugin system (`Context` / `Star` / `AstrBotConfig`, `context.register_web_api()` + `astrbot.api.web`)
- View frontend: Vue 3 + TypeScript + Vite + Vuetify 4 + SCSS + vue-router (hash), source in `web/custom/`, build artifacts committed in `views/custom/`
- Frontend toolchain: Node `^22.12.0 || >=24` (see `web/custom/package.json` `engines`) and pnpm 12+ (dependency build allowlist lives in `web/custom/pnpm-workspace.yaml`)
- No database; runtime data lives in AstrBot's `data/plugin_data/astrbot_plugin_qqbot_tools/` (`robots.json`, `panel_state.yaml`, `menu_state.yaml`)

## Directory layout

```text
main.py                    Plugin entry: Star subclass, initialize()/terminate()
core/                      Plugin Python package; all business logic lives here
├─ __init__.py             Public API re-exports (__all__)
├─ callbacks.py            Shared progress/event callback emitters for syncers
├─ constants.py            PLUGIN_NAME / PLUGIN_VERSION / LOG_TAG / scenes / limits
├─ config.py               Plugin-config helpers (language, theme colors, masks, save)
├─ menu.py                 Menu entry normalization and QQ menu tree building
├─ robot_config.py         Unified robots.json load/validate/save/export
├─ qq_client.py            QQ Open Platform HTTP client (token + panels + menu)
├─ panel_syncer.py         Command panel sync per robot and scene
├─ menu_syncer.py          C2C custom menu sync per robot
├─ sync_runner.py          Single-flight background sync task + SSE event buffer
├─ state.py                panel_state.yaml / menu_state.yaml stores
├─ log_stream.py           Explicit AstrBot logger calls + plugin log ring buffer + SSE subscription
├─ redaction.py            Credential redaction for upstream responses and logs
├─ paths.py                Plugin data dir resolution (astrbot.api.util only)
├─ web_api.py              View Web API bundle (status/config/robots/sync/logs)
└─ i18n.py + i18n/         Runtime log translations (core/i18n/<locale>.json)
_conf_schema.json          WebUI plugin config schema (language + theme colors only)
metadata.yaml              Plugin metadata; the only version source
.astrbot-plugin/i18n/      WebUI-side i18n (metadata / config / views.custom)
views/custom/              Built view artifacts (generated; never edit by hand)
web/custom/                View frontend source (Vue 3 + TS + Vite + Vuetify 4 + SCSS)
scripts/                   bump_version.py, package_plugin.py
.github/workflows/         bump.yml (manual version PR), release.yml (tag + GitHub Release)
.github/ISSUE_TEMPLATE/    Bug/feature forms and contact links
```

## Development commands

The plugin is loaded by AstrBot; functional verification requires a running AstrBot >= 4.30.0 instance.

Python side:

```bash
pip install -r requirements.txt
ruff check . --fix
ruff format --check .
```

View frontend (run inside `web/custom/`):

```bash
pnpm install
pnpm dev            # local dev server (port 5178); no bridge, falls back to mock data
pnpm build          # vue-tsc type check + Vite bundle, writes views/custom/
```

Version bumping (`metadata.yaml` is the only version source; `core/constants.py` and `web/custom/package.json` must stay in sync; frontend code derives its version from `package.json`):

```bash
python scripts/bump_version.py            # interactive
python scripts/bump_version.py minor      # or patch / major / v1.2.3
python scripts/bump_version.py --check    # verify all three locations match
pnpm --dir web/custom build               # rebuild views/custom/ after a local bump
python scripts/package_plugin.py          # build dist/<name>-<version>.zip
```

## Architecture rules

1. QQ API auth: POST `https://bots.qq.com/app/getAppAccessToken` with `{appId, clientSecret}`, then call `https://api.bot.qq.com` endpoints with `Authorization: QQBot {token}`. Tokens are cached per `QQClient` instance and refreshed 600s before expiry.
2. `GET /v2/panels` requires `scope` (`c2c` / `group` / `channel` / `dm`) and is paginated (`cursor` / `limit`, `next_cursor` / `is_end`); always drain all pages. If listing any scene fails, abort that robot's whole sync — never treat a partial list as "no existing panels" (it creates duplicates).
3. Every panel item written to QQ must carry `type: "command"` (added by `PanelSyncer` right before writing); a missing type makes QQ reject the whole panel with 40030015.
4. Panel limits: item `name` <= 14 chars, `desc` <= 30 chars, <= 20 items per panel, <= 20 panels per robot, `remark` <= 255 chars. Menu limits: <= 10 top-level items (name <= 10 chars, one CJK char counts as 2), <= 5 sub-items per menu (name <= 14 chars). Menu links must be normalized to start with `https://` (`core/menu.py` and the frontend `normalizeLink` must stay consistent).
5. Robot credentials, panel scenes and menu content are configured **only** in the plugin view and stored in `robots.json` under the plugin data dir. `_conf_schema.json` must never carry robot credentials, scenes or content; it only holds `language`, `primary_color`, `secondary_color`. AstrBot does not expose platform adapter credentials to plugins — never try to read them from `context`.
6. `robots.json` reads fail loudly (`RobotConfigError`); never silently fall back to an empty config, or a broken file would wipe live panels/menus on the next sync. Saves use optimistic concurrency on `version`; stale writes get HTTP 409.
7. All panel writes go through `PanelSyncer`, all menu writes through `MenuSynchronizer`; both emit structured events consumed by `core/sync_runner.py`. Only one sync run at a time; `start()` returns `False` while busy.
8. Async code is `async`/`await` throughout, including progress/event callbacks (`Awaitable`).
9. Logging uses `from astrbot.api import logger` with the `[qqbot-tools]` prefix; call `core.log_stream.log_message()` so entries also reach the plugin log page. Never import built-in `logging` or third-party logging frameworks, and never install handlers or sinks on host loggers. Runtime strings live in `core/i18n/*.json` — do not hardcode log text in code.
10. Runtime data is written under AstrBot's `data/plugin_data/astrbot_plugin_qqbot_tools/` (resolve via `core/paths.py`, which uses `astrbot.api.util.get_astrbot_plugin_data_path`), never into the repo.
11. `ClientSecret` may only appear masked in responses, logs and the frontend; upstream QQ API errors must be redacted via `core/redaction.py` before being formatted into exceptions or logs. On save, an empty `secret` means "keep the stored secret for the same appid"; new robots must provide one.
12. The view Web API is registered under `/<plugin_name>/` in `core/web_api.py`:
    - `GET /status`: local status overview (no QQ API calls)
    - `GET|POST /config`: read/write plugin config (language, theme colors)
    - `GET|POST /robots`: read/write the unified robot config (409 on version conflict)
    - `POST /sync`: trigger a background sync (`{"target": "all" | "panel" | "menu"}`), single-flight
    - `GET /sync/events`: SSE progress stream, `since` for resumption
    - `GET /logs/events`: SSE log stream, replays the last 1000 entries, `since` / `streamId` for resumption
13. Two i18n pipelines: `core/i18n/*.json` for runtime logs (flat keys, read by `core/i18n.py`); `.astrbot-plugin/i18n/*.json` for the WebUI (nested `metadata` / `config` / `views` keys, read by AstrBot and `bridge.t`). The four locales (`zh-CN`, `en-US`, `ru-RU`, `ja-JP`) must keep identical key sets and placeholders in both pipelines.
14. `metadata.yaml` `version` is the only version source; `core/constants.py` `PLUGIN_VERSION` and `web/custom/package.json` `version` are synced by `scripts/bump_version.py`. Frontend code imports the package version through `web/custom/src/version.ts`; the bump workflow rebuilds `views/custom/` so committed view artifacts never retain the previous version.
15. `views/custom/` is generated by `pnpm build`; never edit it by hand. On merge conflicts rebuild and `git add` (see `.gitattributes`).

## View (web/custom) rules

1. Keep `base: './'` and hash routing. The host serves view assets under a token-prefixed path (`/api/v1/plugins/<plugin>/views/<view>/_t/<token>/`); absolute `/assets/...` paths and history routing both 404.
2. All data access goes through the bridge (`window.AstrBotPluginView`) in `src/api/`; use `apiGet` / `apiPost` / `subscribeSSE` — never hand-build plugin-name prefixes or auth headers. Without a bridge (local dev), fall back to mock data and label it visibly; never present mock saves/syncs as real.
3. Text uses `bridge.t(key, fallback)` with keys under `views.custom.*` in `.astrbot-plugin/i18n/<locale>.json`. The bundle ships no translations, only compiled fallbacks: changing copy only needs JSON edits + plugin reload, but keys and fallbacks must be maintained in pairs.
4. Theme follows the host: switch `<v-app :theme>` via the bridge context `isDark`; the SCSS style set under `src/scss/` is ported from the AstrBot Dashboard (`dashboard/src/scss/`) — keep it in sync instead of inventing local overrides, and do not add extra global styles that fight it (e.g. focus font-size jumps on form controls, oversized v-select/v-textarea text). The iframe does not inherit the host's `--v-theme-*` variables, so theme colors are registered in `src/theme/`.
5. Vuetify component styles must compile with the ported settings: `vite.config.ts` passes `styles: { configFile: 'src/scss/settings.scss' }` to `vite-plugin-vuetify`. Without it, auto-imported component styles silently fall back to Vuetify 4 defaults.
6. Sidebar icons are Lucide components (`@lucide/vue`, 18px, stroke-width 2) like the host sidebar; page-content action icons stay on MDI via `@mdi/js`.
7. The iframe is sandboxed (no `allow-same-origin`): no `localStorage`, cookies or parent DOM. Persist state on the backend.
8. Asset filenames carry no content hash (the host serves view assets with `Cache-Control: no-store`); artifacts are generated files — rebuild on conflict instead of merging.
9. Backend handlers use `context.register_web_api()` + `astrbot.api.web` (`json_response` / `error_response` / `stream_response` / `request`); never leak FastAPI/Quart request objects into business code.
10. Sidebar pages: 状态概览 (status), 机器人 (robots), 指令面板 (panel), 自定义菜单 (menu), 日志 (logs), 设置 (settings).
11. View/bridge behavior can only be verified against a real AstrBot instance; after changes run at least `pnpm build` to confirm the type check passes.

## Code style

- Full type annotations, `from __future__ import annotations`, `pathlib.Path` instead of string paths, `__all__` exports for public APIs.
- Ruff config lives in `pyproject.toml`: line-length 100, target py312, select `E/W/F/I/UP/B/S`.
- Frontend is strict TypeScript; do not assert on Vuetify internals.
- Chinese copy (docs, comments, docstrings, `zh-CN` i18n, `_conf_schema.json`) uses full-width punctuation（，。：；？！（）""）; English copy and code use half-width punctuation. Never change punctuation that is part of syntax.
- Copy lives in three places — update them together: `core/i18n/<locale>.json` (runtime logs), `.astrbot-plugin/i18n/<locale>.json` (WebUI metadata / config / view labels, also the `bridge.t` key source), and the `bridge.t(key, fallback)` fallback literals in `web/custom/src` (compiled into the bundle; rebuild after changing them).
- Avoid hard line wrapping in prose: in Markdown files (this file, README, CHANGELOG) write one line per paragraph or list item and let the editor soft-wrap; only break lines where Markdown structure requires it (headings, list items, table rows, code blocks). The same applies to comments and docstrings where practical — do not reflow existing wrapped text wholesale, but write new prose unwrapped.

## Commit conventions

Conventional Commits, English messages, one concern per commit:

- `feat:` / `fix:` / `refactor:` / `chore:` / `docs:` / `build:`
- Branch names: `feat/xxx` / `fix/xxx` / `chore/xxx` / `docs/xxx`
- Documentation changes use `docs:`; user-visible behavior changes must also update `CHANGELOG.md` under `## [Unreleased]`.
- Release commits use `chore: release vX.Y.Z`.

## Changelog and releases

- `CHANGELOG.md` follows Keep a Changelog; unreleased work goes under `## [Unreleased]`.
- `metadata.yaml` `changelog_url` points at the raw `CHANGELOG.md` on the default branch and must stay anonymously fetchable as Markdown (marketplace spec section 7.3); bump it together with `version`.
- `.github/workflows/bump.yml` manually bumps `patch` / `minor` / `major` through `scripts/bump_version.py`, rebuilds `views/custom/` with pnpm, and opens a `chore/release-vX.Y.Z` PR containing both source versions and built assets; it never auto-merges, so release notes can be reviewed first.
- `.github/workflows/release.yml` runs when `metadata.yaml` changes on `master` (or on manual retry), builds the zip, and idempotently creates the version tag and GitHub Release.
- `scripts/package_plugin.py` builds the release zip with only the files AstrBot reads (`metadata.yaml`, `main.py`, `_conf_schema.json`, `requirements.txt`, `README.md`, `LICENSE`, `core/`, `.astrbot-plugin/`, `views/`); `web`, `.github`, `CHANGELOG.md` never ship.
