#!/usr/bin/env python3
"""将结构化 JSON 渲染为 Obsidian Kanban 看板（.md），统一使用分列 + 数字序号卡片风格。

防待办干扰设计：
- 底层统一使用普通无序列表 `- ` 与 `"show-checkboxes": false`，绝不输出 `- [ ]`；
- 每列内卡片自动按 `1. `、`2. `、`3. ` 添加数字序号，贴合原生分栏看板风格且完全不进入 Obsidian 待办列表；
- 零第三方依赖，仅依赖 Python 3.9+ 标准库。
"""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

_LEADING_TASK_RE = re.compile(r"^\s*(?:[-*+]\s*)?\[[ xX/\->?]\]\s*")
_LEADING_BOX_RE = re.compile(r"^\s*(?:[-*+]\s*)?[☐☑✅⬜□]\s*")
_LEADING_NUM_RE = re.compile(r"^\s*\d+\s*[.、,，)]\s*")


def _clean_text(text: str) -> str:
    s = str(text or "").strip()
    s = _LEADING_TASK_RE.sub("", s)
    s = _LEADING_BOX_RE.sub("", s)
    s = re.sub(r"^\s*[-*+]\s+", "", s)
    # 避免单个卡片内部出现换行破坏 Kanban 列表项解析
    s = re.sub(r"\s*\n+\s*", " ", s)
    return s.strip()


def _yaml_quote(value: str) -> str:
    escaped = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _format_card_lines(item, index: int) -> list[str]:
    if isinstance(item, dict):
        raw_text = item.get("text") or item.get("title") or ""
        subitems = item.get("subitems") or []
    else:
        raw_text = str(item)
        subitems = []

    text = _clean_text(raw_text)
    if not text:
        return []

    plain = _LEADING_NUM_RE.sub("", text).strip() or text
    lines = [f"- {index}. {plain}"]
    for sub in subitems:
        sub_text = _clean_text(sub)
        sub_text = _LEADING_NUM_RE.sub("", sub_text).strip() or sub_text
        if sub_text:
            lines.append(f"\t- {sub_text}")
    return lines


def render_kanban(spec: dict) -> str:
    columns = spec.get("columns") or []
    if not columns:
        raise ValueError("columns 不能为空，至少需要 1 个看板列")

    tags = spec.get("tags") or ["笔记/看板"]
    note_link = (spec.get("note_link") or "").strip()

    frontmatter = ["---", "", "kanban-plugin: board"]
    if note_link:
        frontmatter.append(f"source_note: {_yaml_quote(note_link)}")
    if tags:
        frontmatter.append("tags:")
        for tag in tags:
            clean_tag = str(tag).lstrip("#").strip()
            if clean_tag:
                frontmatter.append(f"  - {clean_tag}")
    frontmatter.extend(["", "---", ""])

    body = []
    valid_col_count = 0
    for col in columns:
        col_title = _clean_text(col.get("title") or "")
        if not col_title:
            continue
        valid_col_count += 1
        body.append(f"## {col_title}")
        body.append("")
        items = col.get("items") or []
        card_idx = 0
        for item in items:
            card_idx += 1
            card_lines = _format_card_lines(item, card_idx)
            if not card_lines:
                card_idx -= 1
                continue
            body.extend(card_lines)
        body.extend(["", ""])

    if valid_col_count == 0:
        raise ValueError("columns 中没有有效标题的列")

    settings = {
        "kanban-plugin": "board",
        "list-collapse": [False] * valid_col_count,
        "show-checkboxes": False,
        "show-archive-all": False,
    }
    settings_json = json.dumps(settings, ensure_ascii=False, separators=(",", ":"))
    footer = [
        "",
        "%% kanban:settings",
        "```",
        settings_json,
        "```",
        "%%",
        "",
    ]
    return "\n".join(frontmatter + body + footer)


def find_vault_root(path: Path):
    cur = path.resolve()
    if cur.is_file():
        cur = cur.parent
    for parent in [cur, *cur.parents]:
        if (parent / ".obsidian").is_dir():
            return parent
    return None


def print_obsidian_uri(output_path: Path, vault_name: str):
    if not vault_name:
        return
    vault_root = find_vault_root(output_path)
    if vault_root is not None:
        try:
            rel = output_path.resolve().relative_to(vault_root).as_posix()
        except ValueError:
            rel = output_path.name
    else:
        rel = output_path.name
    uri = f"obsidian://open?vault={quote(vault_name)}&file={quote(rel)}&paneType=tab"
    print(f"OBSIDIAN_URI: {uri}")


def main():
    parser = argparse.ArgumentParser(description="将 JSON 渲染为 Obsidian Kanban 看板 (.md)")
    parser.add_argument("input", nargs="?", help="输入 JSON 文件路径")
    parser.add_argument("--input", dest="input_flag", help="输入 JSON 文件路径（等同于位置参数）")
    parser.add_argument("-o", "--output", required=True, help="输出看板 .md 文件路径")
    parser.add_argument("--vault", default="", help="可选：Obsidian 仓库名称（生成 obsidian:// 链接）")
    args = parser.parse_args()

    input_arg = args.input_flag or args.input
    if not input_arg:
        parser.error("必须提供输入 JSON 文件路径（位置参数或 --input）")

    in_path = Path(input_arg).expanduser().resolve()
    spec = json.loads(in_path.read_text(encoding="utf-8"))
    markdown = render_kanban(spec)

    out_path = Path(args.output).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(markdown, encoding="utf-8")

    cols = [c for c in (spec.get("columns") or []) if _clean_text(c.get("title") or "")]
    card_count = sum(len(c.get("items") or []) for c in cols)
    vault_name = (args.vault or spec.get("vault") or "").strip()
    print(f"OK: {out_path}")
    print(f"COLUMNS: {len(cols)} | CARDS: {card_count}")
    if vault_name:
        print_obsidian_uri(out_path, vault_name)


if __name__ == "__main__":
    main()
