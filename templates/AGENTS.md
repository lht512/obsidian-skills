# Obsidian 仓库 AI Agent 通用规则（AGENTS.md 模板）

> 将本文件复制到你的 Obsidian 笔记库根目录（并按需修改 `<你的仓库名>`），即可让 OpenAI Codex、DeepSeek Harness (`dsh`)、Claude Code 等支持 `AGENTS.md` 的 Agent 自动遵守以下约定。

## 1. `.obsidian` 配置保护（强制）

- **严禁擅自修改** `.obsidian` 隐藏文件夹中的任何文件或配置（包括但不限于 `app.json`、`appearance.json`、`community-plugins.json`、插件数据、主题、CSS 片段、快捷键及工作区状态等），也不得新增、删除或重命名该目录下的文件。
- 如果某项任务确实需要改动 `.obsidian` 目录下的配置，**必须先停止操作**，说明原因、涉及的文件路径及具体改动内容，在获得用户明确授权后方可执行。
- 仅为排查问题而只读查看 `.obsidian` 内容时，不得产生任何写入或副作用。

## 2. Obsidian 一键跳转链接规范

每次新建、修改、检索或引用仓库内的笔记/白板/Excalidraw 文件时，在回复中同时提供：

1. 本地文件链接：`[文件名](file://<绝对路径>)`
2. Obsidian 新标签页跳转链接（`vault` 与 `file` 均须进行真实 URL 编码）：
   ```markdown
   [**↗ 在 Obsidian 中打开：<文件名>**](obsidian://open?vault=<URL编码的仓库名>&file=<URL编码的仓库内相对路径>&paneType=tab)
   ```
   - 末尾保留 `&paneType=tab`，确保默认在 Obsidian 新标签页打开，不覆盖当前已打开的笔记。
