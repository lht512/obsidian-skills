#!/usr/bin/env python3
"""将结构化 JSON 配置渲染为对称等高、内容全显免滚动的 Obsidian JSON Canvas 白板。

特点：
- 顶部居中标题横幅 + 三列等高镜像对称分组（left_group / mid_group / right_group）。
- 自动按 Markdown 行数、中英文显示宽度与标题/列表缩进估算真实高度并预留安全缓冲，避免滚动条。
- 列间距默认 160px、纵向卡片间距默认 76px，确保连线箭头文字完整清晰不被边框遮挡。
- 所有 group 节点置于 nodes 数组最前（底层 z-index），纯绝对坐标，符合 JSON Canvas 1.0 规范。
- 内置 ID 唯一性、边引用完整性、零重叠校验，并打印带 paneType=tab 的 obsidian:// 跳转链接。
"""

import argparse
import json
import math
import os
import re
import sys
import unicodedata
import urllib.parse
import uuid


def gen_id():
    return uuid.uuid4().hex[:16]


def display_units(s):
    """估算字符串显示宽度（中文/全角=1.05，英文/数字/符号=0.58，去除 Markdown 标记）。"""
    clean = re.sub(r"\[\[([^\]|]+\|)?([^\]]+)\]\]", r"\2", s)
    clean = re.sub(r"[*_`]", "", clean)
    w = 0.0
    for ch in clean:
        ea = unicodedata.east_asian_width(ch)
        if ea in ("W", "F"):
            w += 1.05
        else:
            w += 0.58
    return w


def estimate_card_height(text, width, buffer_px=48):
    """保守估算 Obsidian Canvas 卡片渲染高度（含 Blue Topaz 等第三方主题略大字号）。"""
    inner_w = max(120, width - 56)  # 左右内边距约 24-28px
    # Obsidian 默认正文字号约 16px，中文一字符 ~16.5-17.5px
    base_char_px = 17.2
    height = 48  # 上下内边距
    lines = text.split("\n")
    prev_was_list = False

    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            height += 14
            prev_was_list = False
            continue

        if stripped.startswith("# "):
            content = stripped[2:]
            chars_per_line = max(6.0, inner_w / 26.0)
            n_lines = max(1, math.ceil(display_units(content) / chars_per_line))
            height += n_lines * 38 + 18
            prev_was_list = False
        elif stripped.startswith("## "):
            content = stripped[3:]
            chars_per_line = max(6.0, inner_w / 22.0)
            n_lines = max(1, math.ceil(display_units(content) / chars_per_line))
            height += n_lines * 34 + 14
            prev_was_list = False
        elif stripped.startswith("### "):
            content = stripped[4:]
            chars_per_line = max(6.0, inner_w / 20.0)
            n_lines = max(1, math.ceil(display_units(content) / chars_per_line))
            height += n_lines * 30 + 14
            prev_was_list = False
        elif re.match(r"^(\s*)([-*]|\d+\.)\s+", raw):
            m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", raw)
            indent_px = 28 + len(m.group(1)) * 12
            content = m.group(3)
            avail_w = max(100, inner_w - indent_px)
            chars_per_line = max(5.0, avail_w / base_char_px)
            n_lines = max(1, math.ceil(display_units(content) / chars_per_line))
            height += n_lines * 26 + (8 if prev_was_list else 6)
            prev_was_list = True
        else:
            chars_per_line = max(6.0, inner_w / base_char_px)
            n_lines = max(1, math.ceil(display_units(stripped) / chars_per_line))
            height += n_lines * 26 + 6
            prev_was_list = False

    # 向上取整到 10px 网格并加上安全缓冲
    return int(math.ceil((height + buffer_px) / 10.0) * 10)


def overlaps(a, b):
    return not (
        a["x"] + a["width"] <= b["x"]
        or b["x"] + b["width"] <= a["x"]
        or a["y"] + a["height"] <= b["y"]
        or b["y"] + b["height"] <= a["y"]
    )


def render(spec, output_path, vault_override=None):
    layout = spec.get("layout", {})
    col_gap = int(layout.get("col_gap", 160))
    card_gap = int(layout.get("card_gap", 76))
    title_gap = int(layout.get("title_gap", 70))
    side_w = int(layout.get("side_col_width", 440))
    mid_w = int(layout.get("mid_col_width", 860))
    g_pad_x = int(layout.get("group_pad_x", 20))
    g_pad_top = int(layout.get("group_pad_top", 44))
    g_pad_bot = int(layout.get("group_pad_bottom", 28))
    buf = int(layout.get("card_height_buffer", 48))
    vault_name = (vault_override if vault_override is not None else spec.get("vault", "")).strip()

    total_w = side_w + col_gap + mid_w + col_gap + side_w
    left_x = 0
    mid_x = left_x + side_w + col_gap
    right_x = mid_x + mid_w + col_gap

    # 1. 标题横幅
    title_spec = spec["title"]
    title_h = max(130, estimate_card_height(title_spec["text"], total_w, buffer_px=34))

    # 2. 估算各列内容所需的总高度（不含 group 外 padding）
    def measure_stack(cards, card_w):
        heights = [estimate_card_height(c["text"], card_w, buffer_px=buf) for c in cards]
        total = sum(heights) + card_gap * max(0, len(heights) - 1)
        return heights, total

    left_spec = spec["left_group"]
    right_spec = spec["right_group"]
    mid_spec = spec["mid_group"]

    left_card_w = side_w - g_pad_x * 2
    right_card_w = side_w - g_pad_x * 2
    left_hs, left_total = measure_stack(left_spec["cards"], left_card_w)
    right_hs, right_total = measure_stack(right_spec["cards"], right_card_w)

    mid_top_w = mid_w - g_pad_x * 2
    mid_top_h = estimate_card_height(mid_spec["top_card"]["text"], mid_top_w, buffer_px=buf)
    compare_cards = mid_spec.get("compare_cards", [])
    cmp_gap = 24
    if compare_cards:
        cmp_w = (mid_top_w - cmp_gap * (len(compare_cards) - 1)) // len(compare_cards)
        cmp_h = max(estimate_card_height(c["text"], cmp_w, buffer_px=buf) for c in compare_cards)
        mid_total = mid_top_h + card_gap + cmp_h
    else:
        cmp_w = 0
        cmp_h = 0
        mid_total = mid_top_h

    # 3. 取三列最大内容高度，保证底边像素级齐平
    content_h = max(left_total, mid_total, right_total)
    group_y = title_h + title_gap
    group_h = g_pad_top + content_h + g_pad_bot
    cards_top_y = group_y + g_pad_top

    def distribute_extra(heights, total_raw, target_h):
        """将多余高度按比例温和分配到各卡片，保持底部齐平且不出现过大空白带。"""
        extra = target_h - total_raw
        if extra <= 0 or not heights:
            return heights
        res = list(heights)
        each = extra // len(res)
        rem = extra - each * len(res)
        for i in range(len(res)):
            res[i] += each + (1 if i == len(res) - 1 else 0) * rem
        return res

    left_hs = distribute_extra(left_hs, left_total, content_h)
    right_hs = distribute_extra(right_hs, right_total, content_h)
    if compare_cards:
        cmp_h += content_h - mid_total
    else:
        mid_top_h += content_h - mid_total

    # 4. 构造 nodes（groups 必须在前以保证 z-index 在最底层）
    key_to_id = {}
    groups = []
    cards = []

    def add_group(key, x, y, w, h, color, label):
        gid = gen_id()
        key_to_id[key] = gid
        groups.append({
            "id": gid,
            "type": "group",
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "color": str(color),
            "label": label,
        })

    def add_card(key, x, y, w, h, color, text):
        nid = gen_id()
        key_to_id[key] = nid
        cards.append({
            "id": nid,
            "type": "text",
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "color": str(color),
            "text": text,
        })

    add_group("left_group", left_x, group_y, side_w, group_h, left_spec.get("color", "2"), left_spec.get("label", ""))
    add_group("mid_group", mid_x, group_y, mid_w, group_h, mid_spec.get("color", "4"), mid_spec.get("label", ""))
    add_group("right_group", right_x, group_y, side_w, group_h, right_spec.get("color", "6"), right_spec.get("label", ""))

    add_card("title", 0, 0, total_w, title_h, title_spec.get("color", "5"), title_spec["text"])

    cur_y = cards_top_y
    for c, h in zip(left_spec["cards"], left_hs):
        add_card(c["key"], left_x + g_pad_x, cur_y, left_card_w, h, c.get("color", "5"), c["text"])
        cur_y += h + card_gap

    add_card(
        mid_spec["top_card"]["key"],
        mid_x + g_pad_x,
        cards_top_y,
        mid_top_w,
        mid_top_h,
        mid_spec["top_card"].get("color", "4"),
        mid_spec["top_card"]["text"],
    )

    if compare_cards:
        cmp_y = cards_top_y + mid_top_h + card_gap
        cur_x = mid_x + g_pad_x
        for idx, c in enumerate(compare_cards):
            # 最后一张补齐整数除法余数，严丝合缝对齐 top_card 右边
            w = (mid_x + g_pad_x + mid_top_w - cur_x) if idx == len(compare_cards) - 1 else cmp_w
            add_card(c["key"], cur_x, cmp_y, w, cmp_h, c.get("color", "4"), c["text"])
            cur_x += w + cmp_gap

    cur_y = cards_top_y
    for c, h in zip(right_spec["cards"], right_hs):
        add_card(c["key"], right_x + g_pad_x, cur_y, right_card_w, h, c.get("color", "6"), c["text"])
        cur_y += h + card_gap

    # 5. 构造 edges
    edges = []
    for e in spec.get("edges", []):
        if e["from"] not in key_to_id or e["to"] not in key_to_id:
            raise ValueError(f"边引用了不存在的节点 key: {e}")
        edge = {
            "id": gen_id(),
            "fromNode": key_to_id[e["from"]],
            "fromSide": e.get("fromSide", "right"),
            "toNode": key_to_id[e["to"]],
            "toSide": e.get("toSide", "left"),
            "toEnd": e.get("toEnd", "arrow"),
        }
        if e.get("color"):
            edge["color"] = str(e["color"])
        if e.get("label"):
            edge["label"] = e["label"]
        edges.append(edge)

    canvas_data = {"nodes": groups + cards, "edges": edges}

    # 6. 校验
    all_nodes = canvas_data["nodes"]
    node_ids = {n["id"] for n in all_nodes}
    edge_ids = {e["id"] for e in edges}
    if len(node_ids) != len(all_nodes):
        raise ValueError("存在重复节点 ID")
    if len(edge_ids) != len(edges):
        raise ValueError("存在重复边 ID")
    if not node_ids.isdisjoint(edge_ids):
        raise ValueError("节点与边 ID 冲突")
    for i in range(len(cards)):
        for j in range(i + 1, len(cards)):
            if overlaps(cards[i], cards[j]):
                raise ValueError(f"卡片重叠: {cards[i]['id']} vs {cards[j]['id']}")
    for i in range(len(groups)):
        for j in range(i + 1, len(groups)):
            if overlaps(groups[i], groups[j]):
                raise ValueError(f"分组重叠: {groups[i]['id']} vs {groups[j]['id']}")

    out_dir = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(out_dir, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(canvas_data, f, ensure_ascii=False, indent=2)

    print(
        f"OK: {len(groups)} groups, {len(cards)} cards, {len(edges)} edges, "
        f"canvas={total_w}x{group_y + group_h}, 0 overlaps -> {output_path}"
    )

    # 若指定了 vault 名称且输出位于该目录下，打印标准一键跳转 URI
    if vault_name:
        vault_marker = f"/{vault_name}/"
        norm_out = os.path.abspath(output_path).replace("\\", "/")
        if vault_marker in norm_out:
            rel_path = norm_out.split(vault_marker, 1)[1]
            uri = (
                f"obsidian://open?vault={urllib.parse.quote(vault_name)}"
                f"&file={urllib.parse.quote(rel_path)}&paneType=tab"
            )
            print(f"OBSIDIAN_URI: {uri}")


def main():
    parser = argparse.ArgumentParser(description="生成对称等高免滚动 Obsidian Canvas 白板")
    parser.add_argument("--input", "-i", help="白板配置 JSON 文件路径（省略则从 stdin 读取）")
    parser.add_argument("--output", "-o", required=True, help="输出 .canvas 文件路径")
    parser.add_argument("--vault", help="可选：Obsidian 仓库名（用于生成 obsidian:// 新标签页跳转链接）")
    args = parser.parse_args()

    if args.input:
        with open(args.input, "r", encoding="utf-8") as f:
            spec = json.load(f)
    else:
        spec = json.load(sys.stdin)

    render(spec, args.output, vault_override=args.vault)


if __name__ == "__main__":
    main()
