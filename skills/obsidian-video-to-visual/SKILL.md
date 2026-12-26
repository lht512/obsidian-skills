---
name: obsidian-video-to-visual
description: >-
  一条龙视频学习工作流：给一个视频网址（B站/YouTube/抖音/小红书等），自动抓取字幕或下载音频到本地离线转写为结构化 Obsidian 笔记，并同步生成配套的 Excalidraw 层级脑图与 Canvas 三列对称白板。
  当用户发来视频链接并要求“一条龙做笔记和脑图/白板”、“总结视频并画脑图”、“把视频做成 Obsidian 笔记和白板”时使用本技能。
---

# 视频 → Obsidian 笔记 + 脑图 + 白板一条龙技能

将一条在线视频链接（或本地视频）全自动转化为一套完整的 Obsidian 知识资产包，且**音视频文件严格与笔记库隔离**：

- **笔记与图表输出目录（笔记库内）**：`<笔记库根目录>/02-灵感/视频转写/<平台> - <视频标题>/`
  - `<平台> - <视频标题>.md`（结构化精读笔记 + 脑图/白板双向关联 + 完整转写稿）
  - `脑图-<视频标题>.excalidraw.md`（手绘斜线左→右层级思维导图）
  - `白板-<视频标题>.canvas`（三列对称等高、免滚动 JSON Canvas 白板）
- **音视频与字幕缓存目录（笔记库外）**：`~/Downloads/obsidian转写视频/<平台> - <视频标题>/`
  - 绝不将 `.mp4` / `.mp3` / `.wav` / `.srt` 留在 Obsidian 笔记库内。

## 标准四步工作流

### Step 1：一键下载/抓字幕并离线转写

调用内置编排脚本 [run_video_pipeline.py](./scripts/run_video_pipeline.py)，会自动完成：**读取视频元信息 → 创建独立笔记子目录与下载子目录 → 优先免费抓字幕 → 无字幕时下载纯音频并用本地 `whisper-cli`（$0 离线）转写 → 生成初始 Markdown**：

```bash
python3 "<skill目录>/scripts/run_video_pipeline.py" \
  --url "<VIDEO_URL>" \
  --vault-root "<笔记库根目录>" \
  --vault "<可选：Obsidian仓库名>"
```

常用可选项：
- `--video`：除提音频外同时保留视频文件到 `~/Downloads/obsidian转写视频/<目录>/`
- `--provider local|auto|deepseek|openai`：默认 `local`（本地零费用离线为主力）
- `--cookies chrome`：遇到需登录/风控站点且**经用户同意后**使用
- `--proxy http://127.0.0.1:7890`：访问 YouTube 等需代理站点时使用
- `--file "<本地音视频路径>"`：若用户直接提供本地文件而非网址

脚本完成后会输出以下路径供后续步骤使用：
- `NOTE_PATH`：文字笔记路径
- `MINDMAP_PATH`：建议 Excalidraw 脑图路径
- `CANVAS_PATH`：建议 Canvas 白板路径
- `MEDIA_DIR`：本机下载文件夹中的音视频存放目录

### Step 2：重构为结构化 Obsidian 精读笔记

读取 `NOTE_PATH`，**保留原有 YAML frontmatter 不变**，将正文整理为结构化笔记（完整原始转写稿保留在文末 `## 完整转写`）：

1. `> [!summary] 一句话总结`
2. `## 可视化总览`：放入即将生成的脑图和白板双链（如 `- 思维导图：[[脑图-<标题>]]`、`- 知识白板：[[白板-<标题>]]`）
3. `## 目录`（`[[#核心要点|核心要点]]` 等同页锚点）
4. `## 核心要点`（3–6 条加粗关键词结论）
5. `##` 主题拆解章节（2–5 个逻辑章节，适度使用表格与 Callout）
6. `> [!warning] 转写说明` + `## 完整转写`（分段保留原文，不删改事实）

### Step 3：生成 Excalidraw 脑图与 Canvas 3 列白板

基于整理后的结构化笔记内容，直接复用同级两个可视化技能生成图表并写入同一个视频专属文件夹（`NOTE_PATH` 所在目录）：

1. **生成 Excalidraw 脑图**（使用 `excalidraw-mindmap-hachure`）：
   - 梳理 `L0 → L1 → L2 → L3` 树状结构，根节点 `"link"` 指向 `[[<笔记文件名>]]`；
   - 运行 `../excalidraw-mindmap-hachure/scripts/render_mindmap.py` 输出到 `MINDMAP_PATH`（传入 `--vault`）。
2. **生成 Canvas 3 列对称白板**（使用 `canvas-board-3col`）：
   - 归纳顶部横幅（含 `[[<笔记文件名>]]`）+ 左/中/右三列阶段或维度卡片；
   - 运行 `../canvas-board-3col/scripts/render_canvas.py` 输出到 `CANVAS_PATH`（传入 `--vault`）。

### Step 4：交付完整结果

向用户汇报时，同时列出：
1. 本次生成的 **3 个文件**（文字笔记 + Excalidraw 脑图 + Canvas 白板），每个都提供本地文件链接及 `OBSIDIAN_URI` 一键新标签页跳转链接（`[**↗ 在 Obsidian 中打开：<文件名>**](obsidian://open?...&paneType=tab)`）；
2. 转写来源（免费字幕 / 本地离线 `whisper-cli` / 备用 API）、视频时长与字数；
3. 本机音视频存放位置（`MEDIA_DIR`，确认未留在笔记库内）。
