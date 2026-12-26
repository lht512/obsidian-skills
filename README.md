# obsidian-skills

通用标准格式的 **Obsidian 可视化 Agent Skills** 集合，遵循开放的 **Agent Skills (`SKILL.md`)** 规范，可在 **Antigravity、DeepSeek Harness (`dsh`)、OpenAI Codex、Claude Code** 等工具间直接复用，方便换机同步与跨 Agent 调用。

所有内置渲染校验脚本均只依赖 **Python 3.9+ 标准库**，零第三方依赖，无个人路径硬编码。

---

## 包含的 Skills

| Skill 名称 | 用途 | 依赖 | 内置脚本 |
| :--- | :--- | :--- | :--- |
| **`excalidraw-mindmap-hachure`** | 将 Obsidian 笔记转换为**手绘斜线填充（hachure）风格的左→右层级 Excalidraw 思维导图**（`.excalidraw.md`），支持纵向虚线顺序箭头、双换行防吞字与零重叠校验 | Python 3.9+ / Obsidian Excalidraw 插件 | `skills/excalidraw-mindmap-hachure/scripts/render_mindmap.py` |
| **`canvas-board-3col`** | 将 Obsidian 笔记转换为**三列镜像对称等高、内容全显免滚动的原生 JSON Canvas 白板**（`.canvas`），自动估算中英文/Markdown 卡片高度并预留安全缓冲、防止连线文字切边 | Python 3.9+ / Obsidian 原生 Canvas | `skills/canvas-board-3col/scripts/render_canvas.py` |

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
    └── canvas-board-3col/
        ├── SKILL.md
        └── scripts/
            └── render_canvas.py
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

复制示例：

```bash
mkdir -p ~/.agents/skills
cp -R obsidian-skills/skills/* ~/.agents/skills/
```

（若某个工具只扫描自家目录，改为 `~/.dsh/skills`、`~/.codex/skills` 或 `~/.claude/skills` 即可。）

### 调用方式

- **自然语言**：例如 “用之前的 Excalidraw 脑图风格整理这篇笔记” 或 “帮我把这篇笔记画成三列对称 Canvas 白板”。
- **显式命令**：
  - Antigravity / DSH：输入 `/excalidraw-mindmap-hachure` 或 `/canvas-board-3col`
  - Codex：输入 `$excalidraw-mindmap-hachure` 或 `$canvas-board-3col`

---

## 命名规范（方便后续扩展新风格）

后续新增不同风格的画图 Skill，建议统一采用 **`<工具>-<结构>-<风格>`** 命名：

- `excalidraw-mindmap-hachure`（左→右层级脑图 · 手绘斜线风）
- `excalidraw-flow-vertical`（示例：自上而下流程图）
- `canvas-board-3col`（三列对称看板 · 免滚动等高）
- `canvas-timeline-horizontal`（示例：横向时间线白板）

这样在输入 `/` 或 `$` 搜索时可以按前缀整齐归类。

---

## 可选：独立运行渲染脚本

两个脚本也可脱离 Agent 直接运行（均支持 `--vault` 输出 `obsidian://open?...&paneType=tab` 跳转链接）：

```bash
# Excalidraw 脑图
python3 skills/excalidraw-mindmap-hachure/scripts/render_mindmap.py \
  --input mindmap.json \
  --output "/path/to/MyVault/06-Excalidraw/demo.excalidraw.md" \
  --vault "MyVault"

# Canvas 白板
python3 skills/canvas-board-3col/scripts/render_canvas.py \
  --input canvas_spec.json \
  --output "/path/to/MyVault/06-Excalidraw/demo.canvas" \
  --vault "MyVault"
```
