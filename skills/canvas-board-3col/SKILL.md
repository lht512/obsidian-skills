---
name: canvas-board-3col
description: >-
  将 Obsidian 笔记转换为对称等高网格布局、内容全显免滚动的原生 JSON Canvas 白板（.canvas）。
  当用户要求根据某篇笔记制作 Obsidian 白板、Canvas 看板、知识卡片总览、对比白板，或提到“用之前的白板风格”时使用本技能。
---

# Obsidian Canvas 对称网格白板生成技能

使用本技能将 Obsidian 笔记结构化为**对称等高、间距舒展、卡片内容一屏全显（无需下拉滚动）**的 `.canvas` 白板文件，并通过内置脚本稳定排版与校验。

## 布局与视觉黄金规范

1. **三列镜像对称等高网格（默认看板布局）**
   - 顶部**标题横幅**：居中横跨三列总宽，写明标题、来源笔记双链与一句话核心策略。
   - **主体三列分组（`group`）**：顶边与底边严格像素级齐平；左右两列宽度与卡片高度呈**镜像对称**（如左列“上短下长”、右列“上长下短”），中列放核心内容与左右并排对比卡。
   - 所有坐标严格按绝对画布坐标计算，并遵循 `20px` 网格对齐风格。
2. **留白与间距避坑铁律（必守）**
   - **带文字标签的列间水平间距 ≥ `150px`**：防止连线标签被两侧分组边框遮挡或切边。
   - **带文字标签的组内卡片纵向间距 ≥ `70px`**：防止箭头太短导致标签紧贴上下卡片边框。
   - **标题横幅与下方分组间距 ≥ `70px`**。
   - **Group `label` 禁止放入 `[[双链]]` 且精简到 16 个汉字宽度以内**：Obsidian 分组标题栏不支持渲染双链且过长会自动省略号截断；双链一律放在卡片正文里。
   - **卡片标题尽量保持单行**：避免出现孤字折行（如 `最推 / 荐）`）。
3. **内容全显免滚动（核心体验）**
   - 内置脚本按中英文显示宽度（考虑 `h1/h3` 标题、Markdown 列表缩进、主题稍大字号与内边距）自动测算每张卡片的最小所需高度，并额外预留 **≥ `45px` 安全缓冲**，确保在 Obsidian 深浅主题与 Blue Topaz 等第三方主题下均无需点击卡片下拉滚动。
   - 同列/同排对齐时只向**更大**的安全高度取齐，绝不压缩任何卡片高度。
4. **JSON Canvas 1.0 技术规范**
   - 所有 `group` 节点必须排在 `nodes` 数组最前面（保证 z-index 在底层，不遮挡内部卡片）。
   - 不使用非标准的 `parentNode` 字段，全部使用绝对坐标。
   - 必须通过脚本使用 `json.dump(..., ensure_ascii=False)` 序列化，禁止手动拼接 JSON 字符串（避免 `\n` 或双引号转义损坏）。
   - 颜色预设：`"1"` 红（风险/慎选）、`"2"` 橙（环境/阶段一）、`"3"` 黄（成本/汇总）、`"4"` 绿（核心/推荐）、`"5"` 青蓝（标题/基础）、`"6"` 紫（工具/阶段三）。

## 标准执行步骤

1. **读取目标笔记**
   - 通读笔记内容，归纳为 **顶部标题横幅 + 三个阶段列**（左列前期/基础、中列核心/对比、右列执行/工具/汇总），保留重要 `[[双链]]` 放进卡片正文。
2. **编写白板配置 JSON**
   - 保存到临时文件（如 `/tmp/canvas_spec.json` 或会话临时目录），结构示例见下方 [JSON 配置规范](#json-配置规范)。
   - 默认输出目录：`<笔记库目录>/06-Excalidraw/`（若仓库有其他目录则遵循用户指定），文件名推荐：`白板-<笔记主题>.canvas`。
3. **运行渲染与校验脚本**
   - 调用本 Skill 目录下的内置脚本（`<skill目录>` 为包含本 `SKILL.md` 的文件夹路径，例如 `.agents/skills/canvas-board-3col`）：
   ```bash
   python3 "<skill目录>/scripts/render_canvas.py" \
     --input "<canvas_spec.json>" \
     --output "<笔记库路径>/06-Excalidraw/<文件名>.canvas" \
     --vault "<可选：Obsidian仓库名>"
   ```
   - 脚本会自动完成：卡片真实高度估算与免滚动缓冲、三列等高镜像齐平、列间距/行间距控制、group 置底排序、ID 唯一性/引用完整性/零重叠校验；传入 `--vault` 或 JSON 中含 `"vault"` 时会额外打印 `obsidian://open?...&paneType=tab` 跳转链接。
4. **交付结果**
   - 若脚本输出了 `OBSIDIAN_URI` 或用户仓库有跳转链接规则，向用户汇报时附带 `[**↗ 在 Obsidian 中打开：<文件名>**](<OBSIDIAN_URI>)` 链接及本地文件链接。
   - 提醒用户：若此前已打开同名旧标签页，关闭重开即可看到刷新后的排版。

## JSON 配置规范

```json
{
  "vault": "可选：Obsidian仓库名",
  "title": {
    "color": "5",
    "text": "# 笔记主题\n来源笔记：[[笔记名]]　｜　**核心策略：一句话总结**"
  },
  "layout": {
    "col_gap": 160,
    "card_gap": 76,
    "title_gap": 70,
    "side_col_width": 440,
    "mid_col_width": 860,
    "group_pad_x": 20,
    "group_pad_top": 44,
    "group_pad_bottom": 28,
    "card_height_buffer": 48
  },
  "left_group": {
    "label": "阶段一：基础与准备",
    "color": "2",
    "cards": [
      {
        "key": "s1",
        "color": "5",
        "text": "### 第一步：XXX\n\n- 要点 1\n- 参考：[[关联笔记]]"
      },
      {
        "key": "s2",
        "color": "2",
        "text": "### 第二步：XXX\n\n- 要点 1\n- 要点 2"
      }
    ]
  },
  "mid_group": {
    "label": "阶段二：核心配置与对比",
    "color": "4",
    "top_card": {
      "key": "mid_top",
      "color": "4",
      "text": "### 1. 核心主干\n\n- 说明"
    },
    "compare_cards": [
      {
        "key": "mid_a",
        "color": "4",
        "text": "### 2A. 方案 A（推荐）\n\n- 特点 1"
      },
      {
        "key": "mid_b",
        "color": "1",
        "text": "### 2B. 方案 B（有风险）\n\n- 特点 1"
      }
    ]
  },
  "right_group": {
    "label": "阶段三：执行与汇总",
    "color": "6",
    "cards": [
      {
        "key": "s4",
        "color": "6",
        "text": "### 第四步：工具与方法\n\n- 要点 1"
      },
      {
        "key": "cost",
        "color": "3",
        "text": "### 费用成本汇总\n\n1. 项目 1"
      }
    ]
  },
  "edges": [
    { "from": "title", "fromSide": "bottom", "to": "mid_group", "toSide": "top" },
    { "from": "s1", "fromSide": "bottom", "to": "s2", "toSide": "top", "label": "基础就绪" },
    { "from": "left_group", "fromSide": "right", "to": "mid_group", "toSide": "left", "label": "进入核心配置" },
    { "from": "mid_top", "fromSide": "bottom", "to": "mid_a", "toSide": "top", "color": "4", "label": "主流推荐" },
    { "from": "mid_top", "fromSide": "bottom", "to": "mid_b", "toSide": "top", "color": "1", "label": "备选（需注意限制）" },
    { "from": "right_group", "fromSide": "left", "to": "mid_group", "toSide": "right", "label": "输出与落地" },
    { "from": "s4", "fromSide": "bottom", "to": "cost", "toSide": "top", "label": "汇总评估" }
  ]
}
```

## 运行环境要求

- Python 3.9+（仅依赖标准库，无需安装第三方包）
- Obsidian 原生内置 Canvas 白板功能（无需额外插件）
