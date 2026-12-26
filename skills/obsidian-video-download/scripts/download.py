#!/usr/bin/env python3
"""
通用多平台视频下载与字幕抓取脚本（基于 yt-dlp）。

特性：
- 仅依赖 Python 3.9+ 标准库与外部 yt-dlp / ffmpeg 可执行文件。
- 自动查找系统 PATH、Homebrew 及兼容虚拟环境（~/.dsh/venvs/video-skills/bin）中的 yt-dlp 与 ffmpeg。
- 支持完整视频下载、仅提取音频（-a）、仅抓取字幕（--subs-only）及清晰度筛选。
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_OUTPUT_DIR = "~/Downloads/Videos"


def _safe_is_file(path):
    try:
        return Path(path).is_file()
    except OSError:
        return False


def find_yt_dlp():
    """按优先级定位 yt-dlp：环境变量 -> PATH -> 常见目录。"""
    env_bin = os.environ.get("YT_DLP_BINARY")
    if env_bin and _safe_is_file(env_bin):
        return env_bin
    found = shutil.which("yt-dlp")
    if found:
        return found
    candidates = [
        Path("/opt/homebrew/bin/yt-dlp"),
        Path("/usr/local/bin/yt-dlp"),
        Path.home() / ".dsh" / "venvs" / "video-skills" / "bin" / "yt-dlp",
    ]
    for path in candidates:
        if _safe_is_file(path):
            return str(path)
    return None


def find_ffmpeg_dir():
    """定位 ffmpeg 所在目录，便于传给 yt-dlp --ffmpeg-location。"""
    env_bin = os.environ.get("FFMPEG_BINARY")
    if env_bin and _safe_is_file(env_bin):
        return str(Path(env_bin).parent)
    found = shutil.which("ffmpeg")
    if found:
        return str(Path(found).parent)
    candidates = [
        Path("/opt/homebrew/bin/ffmpeg"),
        Path("/usr/local/bin/ffmpeg"),
        Path.home() / ".dsh" / "venvs" / "video-skills" / "bin" / "ffmpeg",
    ]
    for path in candidates:
        if _safe_is_file(path):
            return str(path.parent)
    return None


def get_yt_dlp_version(yt_dlp_bin):
    result = subprocess.run([yt_dlp_bin, "--version"], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def check_environment():
    yt_dlp_bin = find_yt_dlp()
    ffmpeg_dir = find_ffmpeg_dir()
    print(f"yt-dlp: {yt_dlp_bin or 'NOT FOUND'}")
    if yt_dlp_bin:
        print(f"yt-dlp version: {get_yt_dlp_version(yt_dlp_bin)}")
    print(f"ffmpeg dir: {ffmpeg_dir or 'NOT FOUND'}")
    return 0 if yt_dlp_bin else 1


def download(
    url,
    output_dir=DEFAULT_OUTPUT_DIR,
    max_height=None,
    audio_only=False,
    list_formats=False,
    with_subs=False,
    subs_only=False,
    use_cookies=None,
    proxy=None,
):
    yt_dlp_bin = find_yt_dlp()
    if not yt_dlp_bin:
        print("Error: yt-dlp is not installed.", file=sys.stderr)
        print("Install via Homebrew: brew install yt-dlp ffmpeg", file=sys.stderr)
        return 1

    print(f"yt-dlp: {yt_dlp_bin} ({get_yt_dlp_version(yt_dlp_bin)})")
    cmd = [yt_dlp_bin]

    ffmpeg_dir = find_ffmpeg_dir()
    if ffmpeg_dir:
        cmd.extend(["--ffmpeg-location", ffmpeg_dir])

    if proxy:
        cmd.extend(["--proxy", proxy])

    if use_cookies:
        cmd.extend(["--cookies-from-browser", use_cookies])

    if list_formats:
        cmd.extend(["-F", url])
        return subprocess.run(cmd).returncode

    output_path = Path(output_dir).expanduser().resolve()
    output_path.mkdir(parents=True, exist_ok=True)
    cmd.extend(["-P", str(output_path)])

    if subs_only:
        cmd.extend([
            "--skip-download",
            "--write-subs",
            "--write-auto-subs",
            "--sub-langs",
            "zh.*,zh-Hans,zh-Hant,ai-zh,en.*,ja.*",
            "--convert-subs",
            "srt",
        ])
    else:
        if audio_only:
            cmd.extend(["-x", "--audio-format", "mp3"])
        elif max_height:
            cmd.extend(["-f", f"bestvideo[height<={max_height}]+bestaudio/best"])
        else:
            cmd.extend(["-f", "bestvideo+bestaudio/best"])

        if with_subs:
            cmd.extend([
                "--write-subs",
                "--write-auto-subs",
                "--sub-langs",
                "zh.*,zh-Hans,zh-Hant,ai-zh,en.*,ja.*",
                "--convert-subs",
                "srt",
            ])

    cmd.append("--progress")
    cmd.append(url)

    print(f"Command: {' '.join(cmd)}")
    result = subprocess.run(cmd)

    if result.returncode == 0:
        print("Download completed!")
        print(f"Location: {output_path}")
    else:
        print(f"Download failed (exit code: {result.returncode})", file=sys.stderr)
        print("Tips: check URL / proxy, or retry with --cookies chrome (with user approval).", file=sys.stderr)

    return result.returncode


def main():
    parser = argparse.ArgumentParser(
        description="从 B站/YouTube/抖音等 1000+ 站点下载视频、音频或字幕"
    )
    parser.add_argument("url", nargs="?", help="目标视频 URL")
    parser.add_argument("--check", action="store_true", help="检查 yt-dlp 与 ffmpeg 环境")
    parser.add_argument("-o", "--output", default=DEFAULT_OUTPUT_DIR, help="输出目录")
    parser.add_argument("-f", "--format", type=int, metavar="HEIGHT", help="最高视频分辨率（如 1080/720）")
    parser.add_argument("-a", "--audio", action="store_true", help="仅提取音频（MP3）")
    parser.add_argument("-F", "--list-formats", action="store_true", help="列出可用格式与字幕")
    parser.add_argument("--subs", action="store_true", help="随视频下载字幕（转换为 srt）")
    parser.add_argument("--subs-only", action="store_true", help="仅抓取字幕，不下载视频本体")
    parser.add_argument("--cookies", metavar="BROWSER", help="从指定浏览器读取 cookies（chrome/safari/edge/firefox）")
    parser.add_argument("--proxy", help="可选代理地址（如 http://127.0.0.1:7890）")
    args = parser.parse_args()

    if args.check:
        return check_environment()
    if not args.url:
        parser.print_help()
        return 2

    return download(
        url=args.url,
        output_dir=args.output,
        max_height=args.format,
        audio_only=args.audio,
        list_formats=args.list_formats,
        with_subs=args.subs,
        subs_only=args.subs_only,
        use_cookies=args.cookies,
        proxy=args.proxy,
    )


if __name__ == "__main__":
    sys.exit(main())
