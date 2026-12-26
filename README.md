# obsidian-skills

通用标准格式的 **Obsidian 可视化与音视频笔记 Agent Skills** 集合，遵循开放的 **Agent Skills (`SKILL.md`)** 规范，可在 **Antigravity、DeepSeek Harness (`dsh`)、OpenAI Codex、Claude Code** 等工具间直接复用，方便换机同步与跨 Agent 调用。

所有内置脚本均只依赖 **Python 3.9+ 标准库**，零第三方 Python 包强制依赖，无个人路径硬编码。

---

## 包含的 Skills

| Skill 名称 | 用途 | 外部依赖 | 内置脚本 |
| :--- | :--- | :--- | :--- |
| **`excalidraw-mindmap-hachure`** | 将 Obsidian 笔记转换为**手绘斜线填充（hachure）风格的左→右层级 Excalidraw 思维导图**（`.excalidraw.md`），支持纵向虚线顺序箭头、双换行防吞字与零重叠校验 | Obsidian Excalidraw 插件 | `skills/excalidraw-mindmap-hachure/scripts/render_mindmap.py` |
| **`canvas-board-3col`** | 将 Obsidian 笔记转换为**三列镜像对称等高、内容全显免滚动的原生 JSON Canvas 白板**（`.canvas`），自动估算中英文/Markdown 卡片高度并预留安全缓冲、防止连线文字切边 | Obsidian 原生 Canvas | `skills/canvas-board-3col/scripts/render_canvas.py` |
| **`kanban-board-numbered`** | 将 Obsidian 笔记转换为**按主题/阶段分列、卡片带 `1. 2. 3.` 数字序号的原生 Obsidian Kanban 看板**（`.md`），底层不输出 `- [ ]` 避免污染全局待办事项 | Obsidian Kanban 插件 | `skills/kanban-board-numbered/scripts/render_kanban.py` |
| **`obsidian-video-download`** | 基于 `yt-dlp` 从 B站、YouTube、抖音、小红书等 1000+ 站点**仅抓字幕、提取纯音频或下载视频**；优先匿名抓取，遇风控/登录态时按用户授权记忆常用浏览器 Cookies | `yt-dlp`、`ffmpeg` | `skills/obsidian-video-download/scripts/download.py` |
| **`obsidian-video-transcribe`** | 将视频/音频/字幕转为结构化 Obsidian Markdown 笔记：**优先免费提取字幕 → 主力本地离线 `whisper-cli`（Metal GPU 加速、零费用）→ 云端 DeepSeek/OpenAI ASR 仅作可选备用** | `ffmpeg`、`whisper-cpp`（可选云端 API Key） | `skills/obsidian-video-transcribe/scripts/transcribe.py`、`subtitle_to_text.py` |
| **`obsidian-video-to-visual`** | **一条龙视频学习工作流**：给视频网址，自动抓字幕或下载音频到 `~/Downloads/obsidian转写视频/<目录>/`（不污染笔记库），离线转写进 `02-灵感/视频转写/<目录>/` 并联动生成配套 Excalidraw 脑图、Canvas 三列白板与 Obsidian 看板 | 同上 + Excalidraw & Kanban 插件 | `skills/obsidian-video-to-visual/scripts/run_video_pipeline.py`、`render_kanban.py` |

> **可选模板**：`templates/AGENTS.md` — 可复制到任意 Obsidian 仓库根目录，为 Codex / DSH 等同步 `.obsidian/` 只读保护和 `obsidian://` 新标签页跳转链接约定。

---

## 目录结构

```text
obsidian-skills/
├── README.md
├── .gitignore
├── templates/
│   └── AGENTS.md
└── skills/
    ├── excalidraw-mindmap-hachure/
    │   ├── SKILL.md
    │   └── scripts/
    │       └── render_mindmap.py
    ├── canvas-board-3col/
    │   ├── SKILL.md
    │   └── scripts/
    │       └── render_canvas.py
    ├── kanban-board-numbered/
    │   ├── SKILL.md
    │   └── scripts/
    │       └── render_kanban.py
    ├── obsidian-video-download/
    │   ├── SKILL.md
    │   ├── references/
    │   │   └── platform-tips.md
    │   └── scripts/
    │       └── download.py
    ├── obsidian-video-transcribe/
    │   ├── SKILL.md
    │   └── scripts/
    │       ├── transcribe.py
    │       └── subtitle_to_text.py
    └── obsidian-video-to-visual/
        ├── SKILL.md
        └── scripts/
            ├── render_kanban.py
            └── run_video_pipeline.py
```

---

## 安装与使用（跨工具 / 换机通用）

先克隆本仓库：

```bash
git clone https://github.com/lht512/obsidian-skills.git
```

### 方式一：按项目安装（推荐放在 Obsidian 笔记库内）

把 `skills/` 下的目录复制到你的笔记库 `.agents/skills/`：

```bash
mkdir -p "<你的笔记库>/.agents/skills"
cp -R obsidian-skills/skills/* "<你的笔记库>/.agents/skills/"
```

这样在笔记库里打开 **Antigravity / DeepSeek Harness (`dsh`) / OpenAI Codex** 时，都会自动识别 `.agents/skills/` 下的 Skill。

### 方式二：全局安装（跨仓库复用）

| 工具 | 目标目录 |
| :--- | :--- |
| **通用标准 / Antigravity / DSH** | `~/.agents/skills/` |
| **DeepSeek Harness (`dsh`)** | `~/.dsh/skills/`（或 `~/.agents/skills/`） |
| **OpenAI Codex** | `~/.codex/skills/`（或 `~/.agents/skills/`） |
| **Claude Code** | `~/.claude/skills/` |

### 音视频离线转写依赖安装（macOS Apple Silicon）

```bash
brew install yt-dlp ffmpeg whisper-cpp
mkdir -p ~/.local/share/whisper-cpp/models
curl -fL -o ~/.local/share/whisper-cpp/models/ggml-large-v3-turbo-q5_0.bin \
  "https://hf-mirror.com/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin"
```

如需启用云端付费备用引擎（`--provider deepseek` 或 `--provider openai`），可在 `~/.transcribe_video.env` 中配置 `DEEPSEEK_API_KEY` 或 `OPENAI_API_KEY`。

### 调用方式

- **自然语言**：例如 “把这条视频链接一条龙做成 Obsidian 笔记、脑图、白板和看板”、“用之前的 Excalidraw 脑图风格整理这篇笔记”、“帮我把这篇笔记画成三列对称 Canvas 白板”、“把这篇笔记转成 Obsidian 看板”。
- **显式命令**：
  - Antigravity / DSH：输入 `/obsidian-video-to-visual`、`/excalidraw-mindmap-hachure`、`/canvas-board-3col`、`/kanban-board-numbered`、`/obsidian-video-download`、`/obsidian-video-transcribe`
  - Codex：输入 `$<skill-name>`

---

## 命名规范（方便后续扩展新风格）

后续新增不同风格的画图 Skill，建议统一采用 **`<工具/领域>-<结构>-<风格>`** 命名：

- `excalidraw-mindmap-hachure`（左→右层级脑图 · 手绘斜线风）
- `excalidraw-flow-vertical`（示例：自上而下流程图）
- `canvas-board-3col`（三列对称看板 · 免滚动等高）
- `kanban-board-numbered`（Obsidian 原生分栏看板 · 数字序号防待办干扰）
- `obsidian-video-download` / `obsidian-video-transcribe` / `obsidian-video-to-visual`（视频抓取、离线转写与一条龙可视化笔记）

这样在输入 `/` 或 `$` 搜索时可以按前缀整齐归类。

---

## 可选：独立运行脚本

```bash
# 一条龙前置（抓字幕或下音频到 ~/Downloads/obsidian转写视频/，生成初始笔记到 02-灵感/视频转写/）
python3 skills/obsidian-video-to-visual/scripts/run_video_pipeline.py \
  --url "https://www.bilibili.com/video/BV..." \
  --vault-root "/path/to/MyVault" \
  --vault "MyVault"

# Excalidraw 脑图
python3 skills/excalidraw-mindmap-hachure/scripts/render_mindmap.py \
  --input mindmap.json \
  --output "/path/to/MyVault/02-灵感/视频转写/B站 - 示例/脑图-示例.excalidraw.md" \
  --vault "MyVault"

# Canvas 白板
python3 skills/canvas-board-3col/scripts/render_canvas.py \
  --input canvas_spec.json \
  --output "/path/to/MyVault/02-灵感/视频转写/B站 - 示例/白板-示例.canvas" \
  --vault "MyVault"

# Obsidian 看板（数字序号防待办干扰）
python3 skills/kanban-board-numbered/scripts/render_kanban.py \
  --input kanban_spec.json \
  --output "/path/to/MyVault/02-灵感/视频转写/B站 - 示例/看板-示例.md" \
  --vault "MyVault"
```
