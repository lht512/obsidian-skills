---
name: obsidian-video-to-visual
description: >-
  一条龙视频学习工作流：给一个视频网址（B站/YouTube/抖音/小红书等），自动抓取字幕或下载音频到本地离线转写为结构化 Obsidian 笔记，并同步生成配套的 Excalidraw 层级脑图、Canvas 三列对称白板与 Obsidian Kanban 看板。
  当用户发来视频链接并要求“一条龙做笔记和脑图/白板/看板”、“总结视频并画脑图”、“把视频做成 Obsidian 笔记和白板”时使用本技能。
---

# 视频 → Obsidian 笔记 + 脑图 + 白板 + 看板一条龙技能

将一条在线视频链接（或本地视频）全自动转化为一套完整的 Obsidian 知识资产包，且**音视频文件严格与笔记库隔离**：

- **默认命名规范（不含前缀 ≤ 10 字，且必须说清视频用途）**：
  - 长视频标题在传入脚本前，**先提炼为 10 个字以内的核心短标题**（不含 `YouTube - `、`脑图-`、`白板-`、`看板-` 等前置词，不带标点与 `#标签`）；
  - 严禁过度缩写到看不懂用途，必须在 10 字内点明核心主题/用途（例如 `AI工作流实战指南`、`高效笔记管理技巧`）；
  - 文件夹名与文件名统一用该短标题：`<平台> - <≤10字短标题>/`、`脑图-<≤10字短标题>.excalidraw.md`、`白板-<≤10字短标题>.canvas`、`看板-<≤10字短标题>.md`（笔记 YAML `title` 与 `# 一级标题` 仍保留原完整标题以便检索）。
- **笔记与图表输出目录（笔记库内）**：`<笔记库根目录>/02-灵感/视频转写/<平台> - <≤10字短标题>/`
  - `<平台> - <≤10字短标题>.md`（结构化精读笔记 + 脑图/白板/看板双向关联 + 完整转写稿）
  - `脑图-<≤10字短标题>.excalidraw.md`（手绘斜线左→右层级思维导图）
  - `白板-<≤10字短标题>.canvas`（三列对称等高、免滚动 JSON Canvas 白板）
  - `看板-<≤10字短标题>.md`（Obsidian Kanban 分阶段步骤/要点看板，零待办干扰）
- **音视频与字幕缓存目录（笔记库外）**：`~/Downloads/obsidian转写视频/<平台> - <≤10字短标题>/`
  - 绝不将 `.mp4` / `.mp3` / `.wav` / `.srt` 留在 Obsidian 笔记库内。

## 标准四步工作流

### Step 1：提炼 ≤10 字用途明确短标题，并一键抓取/离线转写

1. **先获取视频原标题（约 1–2 秒）**，语义总结出 **≤ 10 字核心短标题**（不含前缀，说清用途，如 `AI工作流实战指南`）：
   ```bash
   python3 "<skill目录>/scripts/run_video_pipeline.py" \
     --url "<VIDEO_URL>" \
     --vault-root "<笔记库根目录>" \
     --meta-only
   ```
2. **携带 `--short-title` 启动下载与离线转写**（若未传 `--short-title`，脚本也会自动截断并去除标签，但由 AI 总结语意更准确）：
   ```bash
   python3 "<skill目录>/scripts/run_video_pipeline.py" \
     --url "<VIDEO_URL>" \
     --vault-root "<笔记库根目录>" \
     --vault "<可选：Obsidian仓库名>" \
     --short-title "<≤10字短标题>"
   ```
   - **Cookie 授权与本地记忆（方案 B）**：脚本默认优先**匿名抓取**，不读取任何浏览器数据；若匿名抓取遇阻，脚本会自动检查仓库外本机配置 `~/.config/obsidian-video-skills/config.json` 是否已保存过授权浏览器（如已保存则自动回退重试）。若尚未配置且输出 `NEEDS_COOKIES_CONSENT`，**必须先弹窗询问用户同意**并让其选择常用浏览器（`chrome`/`safari`/`edge`/`firefox`）以及是否记住偏好；用户同意记住时传入 `--cookies <browser> --remember-cookies` 即可写入本机配置，后续免再询问。

常用可选项：
- `--video`：除提音频外同时保留视频文件到 `~/Downloads/obsidian转写视频/<目录>/`
- `--provider local|auto|deepseek|openai`：默认 `local`（本地零费用离线为主力）
- `--cookies <browser>`：遇到需登录/风控站点且**经用户同意后**使用（`chrome`/`safari`/`edge`/`firefox`）
- `--remember-cookies`：配合 `--cookies` 将常用浏览器持久化到 `~/.config/obsidian-video-skills/config.json`
- `--clear-cookies-preference`：清除本机已保存的浏览器 Cookies 偏好
- `--proxy http://127.0.0.1:7890`：访问 YouTube 等需代理站点时使用
- `--file "<本地音视频路径>"`：若用户直接提供本地文件而非网址

脚本完成后会输出以下路径供后续步骤使用：
- `NOTE_PATH`：文字笔记路径
- `MINDMAP_PATH`：建议 Excalidraw 脑图路径
- `CANVAS_PATH`：建议 Canvas 白板路径
- `KANBAN_PATH`：建议 Obsidian Kanban 看板路径
- `MEDIA_DIR`：本机下载文件夹中的音视频存放目录

### Step 2：重构结构化精读笔记 + 脚本无损拼接原文（省 Token 铁律）

读取 `NOTE_PATH` 中的原始转写正文后，**严禁由大模型逐字重抄几千字原文写回笔记**！请按以下两步高效完成：

1. **先写入精炼的结构化草稿**（保存到临时目录如 `/tmp/summary_draft.md`；只需写出下列精简内容，文末放占位符 `<!-- TRANSCRIPT_PLACEHOLDER -->`）：
   - `> [!summary] 一句话总结`
   - `## 可视化总览`：放入即将生成的脑图、白板和看板双链（如 `- 思维导图：[[脑图-<标题>]]`、`- 知识白板：[[白板-<标题>]]`、`- 学习看板：[[看板-<标题>]]`）
   - `## 目录`（`[[#核心要点|核心要点]]` 等同页锚点）
   - `## 核心要点`（3–6 条加粗关键词结论）
   - `##` 主题拆解章节（2–5 个逻辑章节，适度使用表格与 Callout）
   - `<!-- TRANSCRIPT_PLACEHOLDER -->`
2. **调用拼接脚本无损保留 YAML 与完整原文**：
   ```bash
   python3 "<skill目录>/../obsidian-video-transcribe/scripts/merge_transcript.py" \
     --summary "/tmp/summary_draft.md" \
     --raw "<NOTE_PATH>" \
     --keep-frontmatter-from "<NOTE_PATH>" \
     -o "<NOTE_PATH>"
   ```
   - 多集/合集合并时，先将各集原始转写稿存到临时目录，再重复传入多个 `--raw` 与 `--section-title` 一次性合并（避免重复生成与重复抄写）。
   - 执行效率提示：直接按本文档与子技能文档的 CLI 参数调用脚本，无需反复通读脚本源码；若用户同时给出上下集多个链接，先全部下载转写后再统一生成一次笔记与可视化资产。

### Step 3：生成 Excalidraw 脑图、Canvas 白板与 Obsidian 看板

基于整理后的结构化笔记内容，将脑图、白板与看板写入同一个视频专属文件夹（`NOTE_PATH` 所在目录）：

1. **生成 Excalidraw 脑图**（使用 `excalidraw-mindmap-hachure`）：
   - 梳理 `L0 → L1 → L2 → L3` 树状结构，根节点 `"link"` 指向 `[[<笔记文件名>]]`；
   - 运行 `../excalidraw-mindmap-hachure/scripts/render_mindmap.py` 输出到 `MINDMAP_PATH`（传入 `--vault`）。
2. **生成 Canvas 3 列对称白板**（使用 `canvas-board-3col`）：
   - 归纳顶部横幅（含 `[[<笔记文件名>]]`）+ 左/中/右三列阶段或维度卡片；
   - 运行 `../canvas-board-3col/scripts/render_canvas.py` 输出到 `CANVAS_PATH`（传入 `--vault`）。
3. **生成 Obsidian Kanban 看板**（`KANBAN_PATH`，对应独立技能 `kanban-board-numbered`）：
   - **分列与编号规范（统一风格）**：
     - 统一按视频内容的**主题 / 阶段 / 维度**分列（如教程视频按实操阶段分列、普通视频按核心模块分列）；
     - 每列内每张卡片前统一自动添加 **`1. `、`2. `、`3. ` 数字序号**，内容精炼、一目了然。
   - **防 Obsidian 待办干扰规则（强制）**：必须调用 `<skill目录>/scripts/render_kanban.py` 生成看板；底层统一使用普通无序列表 `- ` 并在 `%% kanban:settings` 中关闭 `"show-checkboxes": false`，**严禁输出 `- [ ]` 原生任务语法**，确保完全不干扰 Obsidian 待办事项列表，也无需改动任何第三方插件配置。
   - JSON 示例与渲染命令：
     ```bash
     python3 "<skill目录>/scripts/render_kanban.py" "<kanban_spec.json>" \
       -o "<KANBAN_PATH>" --vault "<可选：Obsidian仓库名>"
     ```
     JSON 字段说明：`{"note_link": "[[<笔记文件名>]]", "tags": ["视频笔记/看板"], "columns": [{"title": "主题或阶段名", "items": ["关键点或步骤文本", {"text": "主卡片", "subitems": ["子要点"]}]}]}`。

### Step 4：交付完整结果

向用户汇报时，同时列出：
1. 本次生成的 **4 个文件**（文字笔记 + Excalidraw 脑图 + Canvas 白板 + Obsidian 看板），每个都提供本地文件链接及 `OBSIDIAN_URI` 一键新标签页跳转链接（`[**↗ 在 Obsidian 中打开：<文件名>**](obsidian://open?...&paneType=tab)`）；
2. 转写来源（免费字幕 / 本地离线 `whisper-cli` / 备用 API）、视频时长与字数；
3. 本机音视频存放位置（`MEDIA_DIR`，确认未留在笔记库内）。
