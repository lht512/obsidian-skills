#!/usr/bin/env python3
"""零 Token 消耗的原始转写稿无损拼接工具。

用途：
- 大模型只需生成精炼的结构化精读笔记（可含占位符 `<!-- TRANSCRIPT_PLACEHOLDER -->`），
  本脚本直接从本地原始转写 `.md` / `.txt` 中提取纯净正文并无损拼接到 `## 完整转写` 下；
- 彻底避免模型逐字重抄数千字转写原文，大幅节省输出 Token 并保证 100% 不丢字；
- 支持单视频拼接与多集/合集合并（传入多个 `--raw` 与可选 `--section-title`）；
- 零第三方依赖，仅使用 Python 3.9+ 标准库。
"""

import argparse
import re
import sys
from pathlib import Path

DEFAULT_PLACEHOLDER = "<!-- TRANSCRIPT_PLACEHOLDER -->"
DEFAULT_HEADING = "## 完整转写"
DEFAULT_WARNING = (
    "以下文字由本地离线转写或字幕直接提取生成，未改写原意。"
    "若为语音识别（ASR）文本，可能存在少量同音字/英文术语误差，上文结构化笔记已按语境校对。"
)

_FRONTMATTER_RE = re.compile(r"\A---\r?\n.*?\r?\n---(?:\r?\n|\Z)", re.DOTALL)
_SECTION_HEADING_RE = re.compile(r"^(#{1,3})\s*(完整转写|转写正文|原始转写)\s*$", re.MULTILINE)


def split_frontmatter(text: str) -> tuple[str, str]:
    """拆分文件顶部的 YAML frontmatter 与正文。"""
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return "", text
    return match.group(0).rstrip("\r\n") + "\n\n", text[match.end():].lstrip("\r\n")


def _strip_leading_callout(text: str) -> str:
    """移除开头紧跟的 Obsidian callout 引用块（如旧的转写说明）。"""
    lines = text.splitlines()
    idx = 0
    while idx < len(lines) and not lines[idx].strip():
        idx += 1
    if idx < len(lines) and re.match(r"^\s*>\s*\[!\w+\]", lines[idx]):
        while idx < len(lines) and (lines[idx].lstrip().startswith(">") or not lines[idx].strip()):
            # 遇到空行后下一行若不再是引用行，则认为 callout 结束
            if not lines[idx].strip():
                next_idx = idx + 1
                while next_idx < len(lines) and not lines[next_idx].strip():
                    next_idx += 1
                if next_idx < len(lines) and not lines[next_idx].lstrip().startswith(">"):
                    idx = next_idx
                    break
            idx += 1
        return "\n".join(lines[idx:]).strip()
    return text.strip()


def extract_transcript_body(raw_text: str) -> str:
    """从原始转写 .md 或纯文本 .txt 中提取纯净转写正文。"""
    _, body = split_frontmatter(raw_text.replace("\r\n", "\n"))
    match = _SECTION_HEADING_RE.search(body)
    if match:
        extracted = body[match.end():].strip()
        return _strip_leading_callout(extracted)

    # 若无明显转写小节标题，跳过文件开头的 # 一级标题、> 元信息行与空行
    lines = body.splitlines()
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].strip()
        if not stripped or stripped.startswith("# ") or stripped.startswith(">"):
            idx += 1
            continue
        break
    return "\n".join(lines[idx:]).strip()


def build_transcript_block(
    raw_entries: list[tuple[str, str]],
    heading: str,
    warning: str,
    include_heading: bool,
) -> str:
    """构建可直接插入笔记的完整转写区块。"""
    parts: list[str] = []
    if include_heading and heading.strip():
        parts.append(heading.strip())
    if warning.strip():
        parts.append(f"> [!warning] 转写说明\n> {warning.strip()}")

    multi = len(raw_entries) > 1
    for idx, (sec_title, content) in enumerate(raw_entries, start=1):
        if multi:
            title = sec_title.strip() or f"第 {idx} 部分原始转写"
            parts.append(f"### {title}")
        parts.append(content.strip())

    return "\n\n".join(parts).strip() + "\n"


def merge_note(
    summary_text: str,
    raw_entries: list[tuple[str, str]],
    frontmatter_override: str = "",
    placeholder: str = DEFAULT_PLACEHOLDER,
    heading: str = DEFAULT_HEADING,
    warning: str = DEFAULT_WARNING,
) -> str:
    """将纯净转写正文无损合并进结构化精读笔记。"""
    summary_norm = summary_text.replace("\r\n", "\n")
    summary_fm, summary_body = split_frontmatter(summary_norm)

    final_fm = frontmatter_override if frontmatter_override else summary_fm
    if placeholder in summary_body:
        before, after = summary_body.split(placeholder, 1)
        # 若占位符前最近一个非空行已经是 `## 完整转写` 标题，避免重复生成标题
        prev_lines = [line.strip() for line in before.splitlines() if line.strip()]
        has_heading_above = bool(prev_lines and prev_lines[-1] == heading.strip())
        block = build_transcript_block(
            raw_entries=raw_entries,
            heading=heading,
            warning=warning,
            include_heading=not has_heading_above,
        )
        merged_body = before.rstrip() + "\n\n" + block
        if after.strip():
            merged_body += "\n" + after.lstrip("\n")
    else:
        block = build_transcript_block(
            raw_entries=raw_entries,
            heading=heading,
            warning=warning,
            include_heading=True,
        )
        merged_body = summary_body.rstrip() + "\n\n" + block

    return (final_fm + merged_body.lstrip("\n")).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="将本地原始转写稿无损拼接进结构化 Obsidian 笔记（省输出 Token）"
    )
    parser.add_argument("--summary", required=True, help="结构化笔记草稿路径（可含占位符）")
    parser.add_argument(
        "--raw",
        action="append",
        required=True,
        help="原始转写 .md/.txt 文件路径（多集可重复传入多次）",
    )
    parser.add_argument(
        "--section-title",
        dest="section_titles",
        action="append",
        default=[],
        help="多集模式下对应每个 --raw 的三级小节标题（按顺序对应）",
    )
    parser.add_argument(
        "--keep-frontmatter-from",
        default="",
        help="可选：从指定文件读取并保留 YAML frontmatter（当 --summary 不含 YAML 时使用）",
    )
    parser.add_argument("-o", "--output", required=True, help="输出 Markdown 文件路径")
    parser.add_argument(
        "--placeholder",
        default=DEFAULT_PLACEHOLDER,
        help=f"占位符字符串（默认 {DEFAULT_PLACEHOLDER}）",
    )
    parser.add_argument(
        "--heading",
        default=DEFAULT_HEADING,
        help=f"完整转写区块标题（默认 {DEFAULT_HEADING}）",
    )
    parser.add_argument(
        "--warning",
        default=DEFAULT_WARNING,
        help="转写说明 callout 内容；传空字符串可省略提示框",
    )
    args = parser.parse_args()

    summary_path = Path(args.summary).expanduser().resolve()
    if not summary_path.is_file():
        print(f"error: summary 文件不存在: {summary_path}", file=sys.stderr)
        return 2
    summary_text = summary_path.read_text(encoding="utf-8")

    frontmatter_override = ""
    if args.keep_frontmatter_from:
        fm_path = Path(args.keep_frontmatter_from).expanduser().resolve()
        if not fm_path.is_file():
            print(f"error: frontmatter 来源文件不存在: {fm_path}", file=sys.stderr)
            return 2
        fm_text, _ = split_frontmatter(fm_path.read_text(encoding="utf-8").replace("\r\n", "\n"))
        if not fm_text:
            print(f"warning: 指定文件不含 YAML frontmatter: {fm_path}", file=sys.stderr)
        frontmatter_override = fm_text

    raw_entries: list[tuple[str, str]] = []
    total_raw_chars = 0
    for idx, raw_arg in enumerate(args.raw):
        raw_path = Path(raw_arg).expanduser().resolve()
        if not raw_path.is_file():
            print(f"error: 原始转写文件不存在: {raw_path}", file=sys.stderr)
            return 2
        body = extract_transcript_body(raw_path.read_text(encoding="utf-8"))
        if not body:
            print(f"warning: 提取到的转写正文为空: {raw_path}", file=sys.stderr)
            continue
        sec_title = (
            args.section_titles[idx]
            if idx < len(args.section_titles)
            else raw_path.stem
        )
        raw_entries.append((sec_title, body))
        total_raw_chars += len(body)

    if not raw_entries:
        print("error: 没有可拼接的有效转写正文", file=sys.stderr)
        return 1

    # 全部输入读取完成后再写入，支持原地覆盖 --summary 或 --raw
    merged = merge_note(
        summary_text=summary_text,
        raw_entries=raw_entries,
        frontmatter_override=frontmatter_override,
        placeholder=args.placeholder,
        heading=args.heading,
        warning=args.warning,
    )
    out_path = Path(args.output).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(merged, encoding="utf-8")

    print(
        f"OK: {out_path} | merged {len(raw_entries)} transcript(s), "
        f"{total_raw_chars} raw chars (0 LLM copy tokens)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
