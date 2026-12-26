#!/usr/bin/env python3
"""将 SRT/VTT 字幕文件无损转换为 Obsidian Markdown 笔记（零第三方依赖）。"""

import argparse
import html
import os
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from transcribe import compose_markdown, note_filename, print_obsidian_uri

TAG_RE = re.compile(r"<[^>]+>")
TIMESTAMP_RE = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3}\s*-->")
SPACE_RE = re.compile(r"\s+")


def clean_subtitle(text):
    lines_out = []
    last = None
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("WEBVTT") or line.startswith("NOTE"):
            continue
        if TIMESTAMP_RE.search(line) or "-->" in line:
            continue
        if line.isdigit():
            continue
        line = TAG_RE.sub("", line)
        line = html.unescape(line).replace("\u00a0", " ")
        line = SPACE_RE.sub(" ", line).strip()
        if not line:
            continue
        if line == last:
            continue
        lines_out.append(line)
        last = line
    return "\n".join(lines_out)


def main():
    parser = argparse.ArgumentParser(description="将 SRT/VTT 字幕转换为 Obsidian Markdown 笔记")
    parser.add_argument("subtitle_path", help="字幕文件路径（.srt / .vtt）")
    parser.add_argument("-o", "--output", default=None, help="自定义输出 .md 路径")
    parser.add_argument("--title", default=None, help="笔记完整标题")
    parser.add_argument("--short-title", dest="short_title", default=None, help="用于文件名的精简短标题（不含前缀，建议 ≤10 字且说清视频用途）")
    parser.add_argument("--source", default=None, help="原视频 URL")
    parser.add_argument("--platform", default=None, help="平台名称")
    parser.add_argument("--video-id", dest="video_id", default=None, help="平台视频 ID")
    parser.add_argument("--duration-seconds", dest="duration", type=float, default=None, help="视频时长（秒）")
    parser.add_argument("--vault", default=None, help="可选：Obsidian 仓库名（用于生成 obsidian:// 链接）")
    args = parser.parse_args()

    subtitle_path = Path(args.subtitle_path).expanduser().resolve()
    if not subtitle_path.is_file():
        print(f"error: subtitle not found: {subtitle_path}", file=sys.stderr)
        return 2

    text = clean_subtitle(subtitle_path.read_text(encoding="utf-8", errors="replace"))
    default_name = note_filename(args.platform, args.title or subtitle_path.stem, short_title=args.short_title)
    output_path = Path(args.output).expanduser().resolve() if args.output else subtitle_path.with_name(default_name)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    note = compose_markdown(
        text,
        title=args.title or subtitle_path.stem,
        source=args.source,
        platform=args.platform,
        video_id=args.video_id,
        duration=args.duration,
        provider_label="subtitle",
        source_file=subtitle_path.name,
    )
    output_path.write_text(note, encoding="utf-8")
    print(f"saved: {output_path} | Obsidian Markdown | {len(text)} chars, {len(text.splitlines())} lines")
    print_obsidian_uri(output_path, args.vault or os.environ.get("OBSIDIAN_VAULT"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
