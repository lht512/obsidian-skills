#!/usr/bin/env python3
"""将树状 JSON 渲染为手绘斜线风格（hachure）的 Obsidian Excalidraw 脑图。

特点：
- 左 -> 右树状层级布局，自动按中英文显示宽度测算节点宽高并垂直居中对齐。
- L0 / L1 采用 hachure 斜线填充，L2+ 采用 solid 纯浅色填充。
- 支持 sequence_count 在前 N 个一级步骤之间绘制纵向虚线顺序箭头。
- 严格使用双换行 "\\n\\n" 分隔 Text Elements 与 Element Links，避免 Obsidian 解析吞首字。
- 内置零重叠与引用完整性校验，并输出带 paneType=tab 的 obsidian:// 跳转链接。
"""

import argparse
import json
import os
import sys
import unicodedata
import urllib.parse
import uuid


def gen_id(length=8):
    return uuid.uuid4().hex[:length]


def rand_seed():
    return int(uuid.uuid4().int % 1000000000)


def text_display_units(s):
    w = 0.0
    for ch in s:
        ea = unicodedata.east_asian_width(ch)
        if ea in ("W", "F"):
            w += 1.05
        else:
            w += 0.58
    return w


def measure_box(text, font_size=16, pad_x=28, pad_y=20, line_height=1.40, min_w=160):
    lines = text.split("\n")
    max_units = max((text_display_units(line) for line in lines), default=1)
    # 留足余量适配 Excalidraw 手绘字体宽度波动
    w = max(min_w, int(round(max_units * font_size * 1.10 + pad_x * 2)))
    h = int(round(len(lines) * font_size * line_height + pad_y * 2))
    return w, h


def measure_tree(node, depth=0):
    pad_x = 30 if depth <= 1 else 26
    pad_y = 22 if depth <= 1 else 18
    min_w = 260 if depth == 0 else (240 if depth == 1 else 210)
    default_fs = 20 if depth == 0 else (17 if depth == 1 else (15 if depth == 2 else 14))
    node["font_size"] = node.get("font_size", default_fs)
    node.setdefault("children", [])
    w, h = measure_box(node["text"], node["font_size"], pad_x, pad_y, 1.40, min_w)
    node["w"] = w
    node["h"] = h
    node["depth"] = depth
    for child in node["children"]:
        measure_tree(child, depth + 1)


def collect_col_max_w(node, col_max_w):
    d = node["depth"]
    col_max_w[d] = max(col_max_w.get(d, 0), node["w"])
    for child in node["children"]:
        collect_col_max_w(child, col_max_w)


def compute_subtree_h(node, v_gap_l1=48, v_gap_leaf=26):
    if not node["children"]:
        node["sub_h"] = node["h"]
        return node["sub_h"]
    gap = v_gap_l1 if node["depth"] == 0 else v_gap_leaf
    total = sum(compute_subtree_h(c, v_gap_l1, v_gap_leaf) for c in node["children"])
    total += gap * (len(node["children"]) - 1)
    node["sub_h"] = max(node["h"], total)
    return node["sub_h"]


def assign_pos(node, col_x, top_y, v_gap_l1=48, v_gap_leaf=26):
    node["x"] = col_x[node["depth"]]
    node["y"] = int(round(top_y + (node["sub_h"] - node["h"]) / 2))
    if not node["children"]:
        return
    gap = v_gap_l1 if node["depth"] == 0 else v_gap_leaf
    children_total = sum(c["sub_h"] for c in node["children"]) + gap * (len(node["children"]) - 1)
    cur_y = top_y + (node["sub_h"] - children_total) / 2
    for child in node["children"]:
        assign_pos(child, col_x, cur_y, v_gap_l1, v_gap_leaf)
        cur_y += child["sub_h"] + gap


def overlaps(a, b):
    return not (
        a["x"] + a["width"] <= b["x"]
        or b["x"] + b["width"] <= a["x"]
        or a["y"] + a["height"] <= b["y"]
        or b["y"] + b["height"] <= a["y"]
    )


def render(spec, output_path, vault_override=None):
    tree = spec["tree"]
    title = spec.get("title", "")
    subtitle = spec.get("subtitle", "")
    tags = spec.get("tags", ["excalidraw"])
    sequence_count = int(spec.get("sequence_count", 0))
    vault_name = (vault_override if vault_override is not None else spec.get("vault", "")).strip()
    updated_ts = 1766710800000

    measure_tree(tree)
    col_max_w = {}
    collect_col_max_w(tree, col_max_w)

    col_gap = {0: 105, 1: 90, 2: 85}
    col_x = {0: 60}
    for d in range(1, max(col_max_w.keys()) + 1):
        col_x[d] = col_x[d - 1] + col_max_w[d - 1] + col_gap.get(d - 1, 85)

    top_start = 120 if (title or subtitle) else 60
    compute_subtree_h(tree)
    assign_pos(tree, col_x, top_start)

    elements = []
    text_elements_md = []
    element_links_md = []

    def add_free_text(x, y, text, color="#1e1e1e", font_size=22, align="left"):
        tid = gen_id(8)
        w, h = measure_box(text, font_size, pad_x=0, pad_y=0, line_height=1.25, min_w=80)
        el = {
            "id": tid,
            "type": "text",
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "angle": 0,
            "strokeColor": color,
            "backgroundColor": "transparent",
            "fillStyle": "solid",
            "strokeWidth": 2,
            "strokeStyle": "solid",
            "roughness": 1,
            "opacity": 100,
            "groupIds": [],
            "frameId": None,
            "roundness": None,
            "seed": rand_seed(),
            "version": 1,
            "versionNonce": rand_seed(),
            "isDeleted": False,
            "boundElements": None,
            "updated": updated_ts,
            "link": None,
            "locked": False,
            "text": text,
            "fontSize": font_size,
            "fontFamily": 1,
            "textAlign": align,
            "verticalAlign": "top",
            "baseline": int(font_size * 0.85),
            "containerId": None,
            "originalText": text,
            "lineHeight": 1.25,
        }
        elements.append(el)
        text_elements_md.append(f"{text} ^{tid}")

    if title:
        add_free_text(60, 26, title, color="#1e1e1e", font_size=24)
    if subtitle:
        add_free_text(60, 68 if title else 26, subtitle, color="#495057", font_size=14)

    def emit_node(node):
        rid = gen_id(8)
        tid = gen_id(8)
        x, y, w, h = node["x"], node["y"], node["w"], node["h"]
        stroke = node.get("stroke", "#1971c2")
        bg = node.get("bg", "#d0ebff")
        fs = node["font_size"]
        text = node["text"]
        link = node.get("link")
        is_dashed = bool(node.get("dashed", False))
        align = node.get("align", "left" if "•" in text else "center")
        stroke_w = 3 if node["depth"] == 0 else (2 if node["depth"] == 1 else 1.5)
        fill_style = "hachure" if node["depth"] <= 1 else "solid"

        rect = {
            "id": rid,
            "type": "rectangle",
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "angle": 0,
            "strokeColor": stroke,
            "backgroundColor": bg,
            "fillStyle": fill_style,
            "strokeWidth": stroke_w,
            "strokeStyle": "dashed" if is_dashed else "solid",
            "roughness": 1,
            "opacity": 100,
            "groupIds": [],
            "frameId": None,
            "roundness": {"type": 3},
            "seed": rand_seed(),
            "version": 1,
            "versionNonce": rand_seed(),
            "isDeleted": False,
            "boundElements": [{"id": tid, "type": "text"}],
            "updated": updated_ts,
            "link": link,
            "locked": False,
        }
        node["rect"] = rect

        lines = text.split("\n")
        text_h = int(round(len(lines) * fs * 1.40))
        txt = {
            "id": tid,
            "type": "text",
            "x": x + 16,
            "y": y + (h - text_h) / 2,
            "width": w - 32,
            "height": text_h,
            "angle": 0,
            "strokeColor": stroke if node["depth"] <= 1 else "#212529",
            "backgroundColor": "transparent",
            "fillStyle": "solid",
            "strokeWidth": 1,
            "strokeStyle": "solid",
            "roughness": 1,
            "opacity": 100,
            "groupIds": [],
            "frameId": None,
            "roundness": None,
            "seed": rand_seed(),
            "version": 1,
            "versionNonce": rand_seed(),
            "isDeleted": False,
            "boundElements": None,
            "updated": updated_ts,
            "link": None,
            "locked": False,
            "text": text,
            "fontSize": fs,
            "fontFamily": 1,
            "textAlign": align,
            "verticalAlign": "middle",
            "baseline": int(fs * 0.85),
            "containerId": rid,
            "originalText": text,
            "lineHeight": 1.40,
        }

        elements.append(rect)
        elements.append(txt)
        text_elements_md.append(f"{text} ^{tid}")
        if link:
            element_links_md.append(f"{rid}: {link}")

        for child in node["children"]:
            emit_node(child)

    def emit_edges(node):
        px = node["x"] + node["w"]
        py = node["y"] + node["h"] / 2
        for child in node["children"]:
            cx = child["x"]
            cy = child["y"] + child["h"] / 2
            mid_x = px + (cx - px) * 0.5
            if abs(cy - py) < 8:
                pts = [[0, 0], [cx - px, cy - py]]
            else:
                pts = [
                    [0, 0],
                    [mid_x - px, 0],
                    [mid_x - px, cy - py],
                    [cx - px, cy - py],
                ]
            aid = gen_id(8)
            edge_color = child.get("stroke", "#1971c2")
            edge_style = child.get("edge_style", "dashed" if child.get("dashed") else "solid")
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            arrow = {
                "id": aid,
                "type": "arrow",
                "x": px,
                "y": py,
                "width": max(1, max(xs) - min(xs)),
                "height": max(1, max(ys) - min(ys)),
                "angle": 0,
                "strokeColor": edge_color,
                "backgroundColor": "transparent",
                "fillStyle": "solid",
                "strokeWidth": 2 if node["depth"] == 0 else 1.6,
                "strokeStyle": edge_style,
                "roughness": 1,
                "opacity": 100,
                "groupIds": [],
                "frameId": None,
                "roundness": {"type": 2},
                "seed": rand_seed(),
                "version": 1,
                "versionNonce": rand_seed(),
                "isDeleted": False,
                "boundElements": [],
                "updated": updated_ts,
                "link": None,
                "locked": False,
                "points": pts,
                "lastCommittedPoint": None,
                "startBinding": {"elementId": node["rect"]["id"], "focus": 0, "gap": 4},
                "endBinding": {"elementId": child["rect"]["id"], "focus": 0, "gap": 4},
                "startArrowhead": None,
                "endArrowhead": "arrow",
            }
            node["rect"]["boundElements"].append({"id": aid, "type": "arrow"})
            child["rect"]["boundElements"].append({"id": aid, "type": "arrow"})
            elements.append(arrow)
            emit_edges(child)

    emit_node(tree)
    emit_edges(tree)

    # 在前 N 个一级步骤之间绘制纵向虚线顺序箭头
    if sequence_count > 1:
        seq_nodes = tree["children"][:sequence_count]
        for i in range(len(seq_nodes) - 1):
            a = seq_nodes[i]
            b = seq_nodes[i + 1]
            ax = a["x"] + 28
            ay = a["y"] + a["h"] + 4
            by = b["y"] - 4
            if by - ay > 18:
                seq_arrow = {
                    "id": gen_id(8),
                    "type": "arrow",
                    "x": ax,
                    "y": ay,
                    "width": 1,
                    "height": by - ay,
                    "angle": 0,
                    "strokeColor": "#868e96",
                    "backgroundColor": "transparent",
                    "fillStyle": "solid",
                    "strokeWidth": 1.5,
                    "strokeStyle": "dashed",
                    "roughness": 1,
                    "opacity": 75,
                    "groupIds": [],
                    "frameId": None,
                    "roundness": {"type": 2},
                    "seed": rand_seed(),
                    "version": 1,
                    "versionNonce": rand_seed(),
                    "isDeleted": False,
                    "boundElements": [],
                    "updated": updated_ts,
                    "link": None,
                    "locked": False,
                    "points": [[0, 0], [0, by - ay]],
                    "lastCommittedPoint": None,
                    "startBinding": {"elementId": a["rect"]["id"], "focus": 0, "gap": 4},
                    "endBinding": {"elementId": b["rect"]["id"], "focus": 0, "gap": 4},
                    "startArrowhead": None,
                    "endArrowhead": "arrow",
                }
                elements.append(seq_arrow)

    # 内置校验：矩形零重叠 + ID 唯一 + 引用完整
    el_map = {el["id"]: el for el in elements}
    if len(el_map) != len(elements):
        raise ValueError("检测到重复元素 ID")

    rects = [el for el in elements if el["type"] == "rectangle"]
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            if overlaps(rects[i], rects[j]):
                raise ValueError(f"检测到矩形重叠: {rects[i]['id']} vs {rects[j]['id']}")

    for el in elements:
        if el.get("containerId") and el["containerId"] not in el_map:
            raise ValueError(f"缺失 containerId: {el['containerId']}")
        for be in el.get("boundElements") or []:
            if be["id"] not in el_map:
                raise ValueError(f"缺失 boundElement: {be['id']}")

    excalidraw_json = {
        "type": "excalidraw",
        "version": 2,
        "source": "https://github.com/zsviczian/obsidian-excalidraw-plugin/releases/tag/2.0.0",
        "elements": elements,
        "appState": {
            "gridSize": None,
            "viewBackgroundColor": "#ffffff",
        },
        "files": {},
    }

    # 关键：必须用双换行 "\n\n" 分隔 Text Elements 与 Element Links，防止插件吞首字符
    tags_yaml = ", ".join(tags)
    te_section = "\n\n".join(text_elements_md)
    el_section = "\n\n".join(element_links_md)
    json_section = json.dumps(excalidraw_json, ensure_ascii=False, indent=2)

    links_block = ("\n\n## Element Links\n" + el_section) if el_section else ""
    md = (
        "---\n\n"
        "excalidraw-plugin: parsed\n"
        "tags: [" + tags_yaml + "]\n\n"
        "---\n"
        "==⚠  Switch to EXCALIDRAW VIEW in the MORE OPTIONS menu of this document. ⚠== "
        "You can decompress Drawing data with the command palette: 'Decompress current Excalidraw file'. "
        "For more info check in plugin settings under 'Saving'\n\n\n"
        "# Excalidraw Data\n\n"
        "## Text Elements\n"
        + te_section
        + links_block
        + "\n\n%%\n"
        "## Drawing\n"
        "```json\n"
        + json_section
        + "\n```\n"
        "%%\n"
    )

    out_dir = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(out_dir, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(md)

    print(
        f"OK: {len(rects)} boxes, {len(text_elements_md)} text entries (double-newline separated), "
        f"{len(elements)} total elements, 0 overlaps -> {output_path}"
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
    parser = argparse.ArgumentParser(description="生成手绘斜线风格 Excalidraw 层级脑图")
    parser.add_argument("--input", "-i", help="树状 JSON 文件路径（省略则从 stdin 读取）")
    parser.add_argument("--output", "-o", required=True, help="输出 .excalidraw.md 文件路径")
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
