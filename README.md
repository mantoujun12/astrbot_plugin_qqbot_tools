# QQ 机器人工具集 (astrbot_plugin_qqbot_tools)

为 QQ 官方机器人（`qq_official` / `qq_official_webhook`）提供实用工具的 AstrBot 插件，仅适配 AstrBot **v4.30.0** 及以上版本。

目前包含的工具：

- **自定义指令面板**：在插件视图中按机器人、按场景（单聊 / 群聊 / 文字子频道 / 频道私信）配置指令条目，插件将其写入 QQ 官方机器人的指令面板，用户在 QQ 输入 `/` 即可看到。
- **自定义菜单**：在插件视图中按机器人配置私聊自定义菜单（发送消息 / 链接 / 开关 / 子菜单），插件将其写入 QQ 官方机器人的全局自定义菜单。

本插件是两个旧插件的合并重构版：

- [astrbot_plugin_qq_custom_command_panel](https://github.com/mantoujun12/astrbot_plugin_qq_custom_command_panel)（QQ 自定义指令面板）
- [astrbot_plugin_qq_custom_menu](https://github.com/mantoujun12/astrbot_plugin_qq_custom_menu)（QQ 自定义菜单）

## 使用

1. 安装插件并确保 AstrBot 版本不低于 v4.30.0。
2. 打开 WebUI 插件页，点击本插件进入详情页，打开「QQ 机器人工具」视图。
3. 在「机器人」页添加机器人凭证（AppID + ClientSecret，来自 QQ 开放平台机器人后台的开发设置）。
4. 在「指令面板」页按场景配置要展示的指令条目；在「自定义菜单」页配置私聊菜单。
5. 保存后在「状态概览」页触发同步，或等待插件启动时自动同步。

> AstrBot 不向插件暴露平台适配器的机器人凭证，因此必须在插件视图中手动填写 AppID 与 ClientSecret。ClientSecret 在接口响应、日志与前端中只以掩码形式出现。

## 目录结构

```text
main.py                  插件入口
core/                    Python 核心代码
_conf_schema.json        WebUI 插件配置（日志语言与视图主题色）
metadata.yaml            插件元数据（版本号唯一来源）
.astrbot-plugin/i18n/    WebUI 侧 i18n（metadata / config / views）
views/custom/            插件视图构建产物（生成文件，不要手工编辑）
web/custom/              插件视图前端源码（Vite + Vue 3 + TypeScript + Vuetify 4 + SCSS）
scripts/                 维护脚本（版本号、打包）
```

## 开发

后端检查：

```bash
pip install -r requirements.txt
ruff check . --fix
ruff format --check .
```

前端构建（需要 Node `^22.12.0 || >=24` 与 pnpm 9+）：

```bash
cd web/custom
pnpm install
pnpm build    # vue-tsc 类型检查 + Vite 打包，产物直接写入 views/custom/
```

功能验证需要在运行中的 AstrBot v4.30.0+ 实例下进行。

## 许可证

[MIT LICENSE](LICENSE)
