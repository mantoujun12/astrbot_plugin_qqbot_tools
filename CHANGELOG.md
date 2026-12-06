# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [v1.0.2] - 2026-12-06

### 变更

- 后端：抽出 `core/callbacks.py` 统一同步进度与结构化事件回调，`PanelSyncer` / `MenuSynchronizer` 不再各自维护一份实现。
- 后端：面板列表按场景并发查询（保留逐场景失败收集），并在一次同步内复用已规范化的机器人列表构建客户端，缩短同步耗时。
- 后端：access_token 的 `expires_in` 解析增加容错，异常值回退到默认有效期，避免中转响应中断整次同步。
- 前端：抽取 `useSceneLabels` / `useSnackbar` / `useRobotsSave` / `robotKey` 与 `MockBanner` / `EditorAlerts`，去掉机器人、指令面板、自定义菜单与设置页的重复代码。
- 前端：未保存的机器人草稿在页面间切换时保持选中；机器人配置冲突检测覆盖全部四种内置语言。
- 清理：移除未使用的 `DEFAULT_SCENES`、`PanelStateStore.clear`、`MenuStateStore.digest_for` 及对应日志文案。

## [v1.0.1] - 2026-11-30

### 修复

- 日志页改为显式记录插件自身日志，移除对 Python 内置 `logging` 与 Loguru 的采集器依赖，不再安装宿主日志 handler 或 sink。

## [v1.0.0] - 2026-11-29

首次发布。本插件是 [astrbot_plugin_qq_custom_command_panel](https://github.com/mantoujun12/astrbot_plugin_qq_custom_command_panel) 与 [astrbot_plugin_qq_custom_menu](https://github.com/mantoujun12/astrbot_plugin_qq_custom_menu) 的合并重构版，仅适配 AstrBot v4.30.0 及以上版本。

### 新增

- 自定义指令面板：按机器人、按场景（c2c / group / channel / dm）配置指令条目并写入 QQ 官方机器人指令面板。
- 自定义菜单：按机器人配置私聊自定义菜单（send_message / link / switch / 子菜单）并写入 QQ 官方机器人全局菜单。
- 插件视图「QQ 机器人工具」：状态概览、机器人、指令面板、自定义菜单、日志、设置六个页面，基于 Vite + Vue 3 + Vuetify 4 + SCSS，样式集与 AstrBot Dashboard 对齐。
- 统一的机器人配置 `robots.json`：凭证、指令面板场景与私聊菜单按机器人集中维护，保存带乐观并发检查。
- 指令面板列表查询支持 cursor 分页，面板数量超过单页时不再漏判。
- 同步进度与插件日志通过 SSE 实时推送到视图。

### 变更（相对两个旧插件）

- 仅适配 AstrBot v4.30.0+：数据目录解析改用 `astrbot.api.util`，Web API 直接使用 `astrbot.api.web`，移除全部多版本兼容回退。
- 插件视图由 `pages/` 迁移到 `views/` 并在 `metadata.yaml` 的 `views` 中声明，i18n 键由 `pages.*` 迁移到 `views.*`。
- 机器人凭证、生效场景与展示内容全部移至插件视图配置，`_conf_schema.json` 只保留日志语言与视图主题色，不再提供旧版兼容性配置。

[Unreleased]: https://github.com/mantoujun12/astrbot_plugin_qqbot_tools/compare/v1.0.2...HEAD
[v1.0.2]: https://github.com/mantoujun12/astrbot_plugin_qqbot_tools/releases/tag/v1.0.2
[v1.0.1]: https://github.com/mantoujun12/astrbot_plugin_qqbot_tools/releases/tag/v1.0.1
[v1.0.0]: https://github.com/mantoujun12/astrbot_plugin_qqbot_tools/releases/tag/v1.0.0
