---
name: excalidraw-mindmap-hachure
description: >-
  将 Obsidian 笔记转换为手绘斜线填充（hachure）风格的左→右层级 Excalidraw 思维导图（.excalidraw.md）。
  当用户要求根据某篇笔记画 Excalidraw 脑图、思维导图、层级示意图、流程脑图，或提到“用之前的 Excalidraw 风格”时使用本技能。
---

# Excalidraw 层级脑图生成技能

使用本技能将 Obsidian 笔记提炼为**兼顾“标题父子层级”与“步骤先后顺序”**的手绘风格 Excalidraw 思维导图，并通过内置脚本稳定生成、自动校验零重叠且杜绝渲染吞字问题。

## 设计原则与视觉规范

1. **结构优先（忠实原笔记逻辑）**
   - 采用 **左 → 右树状层级脑图**（`L0 根节点 → L1 一级标题/步骤 → L2 二级要点 → L3 细节/方案对比`）。
   - **禁止**为了迎合某张参考截图而强行压平层级或打乱原笔记顺序。
   - 若原笔记有明确的先后步骤（如 `第一步～第四步`），按顺序自上而下排列，并通过 `sequence_count` 在相邻 L1 步骤之间自动绘制柔和的**纵向虚线顺序箭头**。
2. **手绘斜线配色体系（推荐按主分支循环配色）**
   - `L0 根节点`：深蓝边框 `#1971c2` + 浅蓝斜线填充 `#a5d8ff`（加粗边框 `3px`）。
   - **分支 1（起步/基础）**：蓝系（`#1971c2` / `#d0ebff` → 子项 `#339af0` / `#e7f5ff`）。
   - **分支 2（环境/配置）**：橙系（`#e8590c` / `#ffd8a8` → 子项 `#f76707` / `#fff4e6`）。
   - **分支 3（核心/架构）**：绿系（`#2f9e44` / `#b2f2bb` → 子项 `#2b8a3e` / `#d3f9d8`）。
   - **分支 4（工具/执行）**：紫系（`#7048e8` / `#d0bfff` → 子项 `#7950f2` / `#e5dbff` → `#f3f0ff`）。
   - **分支 5（成本/总结）**：暖橙棕系（`#d9480f` / `#ffe8cc` → 子项 `#e8590c` / `#fff4e6`）。
   - **风险 / 慎选 / 避坑节点**：红框 `#e03131` + 浅红底 `#ffc9c9` + **`"dashed": true`** 虚线框与虚线箭头。
   - **待补充 / 占位节点**：设置 `"dashed": true` 以示区分。
   - `L0` 与 `L1` 使用 `hachure` 斜线填充，`L2+` 使用纯浅色 `solid` 填充，层次分明且不杂乱。
3. **Obsidian Excalidraw 避坑铁律（必守）**
   - **`## Text Elements` 与 `## Element Links` 每个条目之间必须使用双换行 `\n\n`（空一行）分隔**。若使用单换行 `\n`，Obsidian Excalidraw 插件在打开回写解析时会吞掉每段开头的 1 个字符。
   - **禁止**在汇聚折线箭头上绑定短文字标签（易叠在竖直重合段并被线穿过）；应将步骤编号和说明直接写在节点文本中。
   - 多条列表项目（含 `•`）自动左对齐，其余节点居中对齐。
   - 尽量精简单行文本，用 `\n` 主动换行，避免节点过宽导致整图过于狭长。

## 标准执行步骤

1. **读取目标笔记**
   - 通读笔记正文，梳理出清晰的 `L0 → L1 → L2 → L3` 树状结构，保留重要的 Obsidian 双链（`[[关联笔记]]`）放入对应节点的 `"link"` 字段。
2. **编写树状 JSON 数据**
   - 保存到临时文件（如 `/tmp/mindmap.json` 或会话临时目录），结构示例见下方 [JSON 结构规范](#json-结构规范)。
   - 默认输出目录：`<笔记库目录>/06-Excalidraw/`（若仓库有其他 Excalidraw 目录则遵循用户指定），文件名推荐：`脑图-<笔记主题>.excalidraw.md`。
3. **运行渲染与校验脚本**
   - 调用本 Skill 目录下的内置脚本（`<skill目录>` 为包含本 `SKILL.md` 的文件夹路径，例如 `.agents/skills/excalidraw-mindmap-hachure`）：
   ```bash
   python3 "<skill目录>/scripts/render_mindmap.py" \
     --input "<mindmap.json>" \
     --output "<笔记库路径>/06-Excalidraw/<文件名>.excalidraw.md" \
     --vault "<可选：Obsidian仓库名>"
   ```
   - 脚本会自动完成：中英文宽度测算、列对齐、自下而上居中排布、平滑分支箭头绑定、纵向顺序虚线箭头绘制、双换行 `\n\n` 序列化、零重叠与引用完整性校验；传入 `--vault` 或 JSON 中含 `"vault"` 时会额外打印 `obsidian://open?...&paneType=tab` 跳转链接。
4. **交付结果**
   - 若脚本输出了 `OBSIDIAN_URI` 或用户仓库有跳转链接规则，向用户汇报时附带 `[**↗ 在 Obsidian 中打开：<文件名>**](<OBSIDIAN_URI>)` 链接及本地文件链接。
   - 提醒用户：如果 Obsidian 打开后显示为 Markdown 源码，在右上角菜单切换为 **Open as Excalidraw**；若此前已开着旧标签页，关闭重开即可刷新。

## JSON 结构规范

```json
{
  "title": "笔记主题（思维导图 · 层级与执行顺序）",
  "subtitle": "主线顺序：第一步 XXX  →  第二步 XXX  →  第三步 XXX",
  "tags": ["excalidraw", "相关标签"],
  "sequence_count": 3,
  "vault": "可选：Obsidian仓库名",
  "tree": {
    "text": "根节点\n（核心定位）",
    "stroke": "#1971c2",
    "bg": "#a5d8ff",
    "font_size": 20,
    "link": "[[原笔记名]]",
    "children": [
      {
        "text": "第一步：分支标题",
        "stroke": "#1971c2",
        "bg": "#d0ebff",
        "font_size": 17,
        "link": "[[关联笔记]]",
        "children": [
          {
            "text": "关键要点\n• 细节 1\n• 细节 2",
            "stroke": "#339af0",
            "bg": "#e7f5ff",
            "font_size": 14,
            "dashed": false,
            "children": []
          }
        ]
      }
    ]
  }
}
```

- `sequence_count`（可选，整数）：在 `tree.children` 的前 `N` 个一级分支之间绘制纵向虚线顺序箭头；设为 `0` 或省略则不绘制。
- `dashed`（可选，布尔）：为 `true` 时该节点边框及连向它的箭头均使用虚线（适合风险/慎选/待补充节点）。
- `edge_style`（可选，`"solid"` / `"dashed"`）：单独控制连线样式。
- `align`（可选，`"left"` / `"center"`）：省略时包含 `•` 则左对齐，否则居中对齐。
- `link`（可选）：Obsidian 双链格式，如 `"[[笔记标题]]"`，会自动写入 `Element Links` 段落（同样以 `\n\n` 分隔）。
- `vault`（可选）：Obsidian 仓库名称，也可通过命令行 `--vault` 传入；仅用于生成 `OBSIDIAN_URI`。

## 运行环境要求

- Python 3.9+（仅依赖标准库，无需安装第三方包）
- Obsidian 需安装 **Excalidraw** 插件（`obsidian-excalidraw-plugin`）
