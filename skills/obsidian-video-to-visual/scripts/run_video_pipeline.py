#!/usr/bin/env python3
"""一条龙编排脚本：抓取元信息 -> 创建独立目录 -> 优先免费字幕 -> 本地离线转写为 Obsidian 笔记。

目录规范：
- 笔记与图表目录（笔记库内）：<vault_root>/<note_base>/<平台> - <标题>/
- 音视频与字幕目录（笔记库外）：~/Downloads/obsidian转写视频/<平台> - <标题>/
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[2]
DOWNLOAD_SCRIPT = SKILL_ROOT / "obsidian-video-download" / "scripts" / "download.py"
TRANSCRIBE_DIR = SKILL_ROOT / "obsidian-video-transcribe" / "scripts"
TRANSCRIBE_SCRIPT = TRANSCRIBE_DIR / "transcribe.py"
SUBTITLE_SCRIPT = TRANSCRIBE_DIR / "subtitle_to_text.py"

sys.path.insert(0, str(SKILL_ROOT / "obsidian-video-download" / "scripts"))
sys.path.insert(0, str(TRANSCRIBE_DIR))

from download import (  # noqa: E402
    clear_cookies_browser,
    find_yt_dlp,
    load_saved_cookies_browser,
    save_cookies_browser,
)
from transcribe import (  # noqa: E402
    _FILENAME_TRANSLATE,
    find_ffmpeg,
    platform_label,
    print_obsidian_uri,
    shorten_title,
)

DEFAULT_NOTE_BASE = "02-灵感/视频转写"
DEFAULT_MEDIA_BASE = "~/Downloads/obsidian转写视频"
SUB_LANG_PRIORITY = [".zh-Hans.", ".zh-CN.", ".zh.", ".ai-zh.", ".zh-Hant.", ".en."]


def safe_slug(text, max_len=10):
    return shorten_title(text, max_len=max_len)


def folder_basename(platform, title, short_title=None):
    label = platform_label(platform)
    return f"{label} - {safe_slug(short_title if short_title else title, max_len=10)}"


def infer_platform(url, extractor_key=""):
    low_url = (url or "").lower()
    low_ext = (extractor_key or "").lower()
    for key in ("bilibili", "youtube", "douyin", "tiktok", "xiaohongshu"):
        if key in low_ext or key in low_url:
            return "douyin" if key == "tiktok" else key
    if "youtu.be" in low_url:
        return "youtube"
    if "x.com/" in low_url or "twitter.com/" in low_url:
        return "twitter"
    return extractor_key.lower() if extractor_key else "video"


def fetch_metadata(url, cookies=None, proxy=None, no_saved_cookies=False):
    yt_dlp_bin = find_yt_dlp()
    if not yt_dlp_bin:
        raise RuntimeError("未找到 yt-dlp。请运行 brew install yt-dlp ffmpeg。")

    def _run_dump(browser_cookies):
        cmd = [yt_dlp_bin, "--dump-single-json", "--no-playlist", "--no-warnings", "--ignore-no-formats-error"]
        if browser_cookies:
            cmd.extend(["--cookies-from-browser", browser_cookies])
        if proxy:
            cmd.extend(["--proxy", proxy])
        cmd.append(url)
        return subprocess.run(cmd, capture_output=True, text=True)

    proc = _run_dump(cookies)
    if proc.returncode != 0 and not cookies and not no_saved_cookies:
        saved = load_saved_cookies_browser()
        if saved:
            print(f"[cookies] 匿名读取元信息未成功，使用本机已授权的默认浏览器 Cookies ({saved}) 重试...")
            proc = _run_dump(saved)

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()[-600:]
        if not cookies and (no_saved_cookies or not load_saved_cookies_browser()):
            raise RuntimeError(
                f"获取视频元信息失败: {detail}\n"
                "NEEDS_COOKIES_CONSENT: 如需使用浏览器登录态，请先询问用户同意并选择常用浏览器后重试。"
            )
        raise RuntimeError(f"获取视频元信息失败: {detail}")
    try:
        info = json.loads(proc.stdout)
    except ValueError as exc:
        raise RuntimeError(f"解析视频元信息 JSON 失败: {exc}") from None
    return {
        "title": info.get("title") or info.get("fulltitle") or "未命名视频",
        "source": info.get("webpage_url") or url,
        "platform": infer_platform(url, info.get("extractor_key") or info.get("extractor") or ""),
        "video_id": str(info.get("id") or ""),
        "duration": info.get("duration"),
    }


def pick_best_subtitle(media_dir):
    files = list(Path(media_dir).glob("*.srt")) + list(Path(media_dir).glob("*.vtt"))
    files = [f for f in files if f.is_file() and f.stat().st_size > 0]
    if not files:
        return None
    for marker in SUB_LANG_PRIORITY:
        for f in files:
            if marker in f.name:
                return f
    return sorted(files)[0]


def pick_media_file(media_dir):
    exts = (
        ".mp3", ".m4a", ".wav", ".aiff", ".aif", ".flac", ".aac", ".ogg", ".opus", ".wma",
        ".mp4", ".m4v", ".mkv", ".webm", ".mov", ".flv", ".ts", ".avi",
    )
    candidates = [
        f for f in Path(media_dir).iterdir()
        if f.is_file() and f.suffix.lower() in exts and f.stat().st_size > 0
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_size)


def try_extract_embedded_sub(media_path):
    try:
        ffmpeg_bin = find_ffmpeg()
    except RuntimeError:
        return None
    out_srt = Path(str(media_path) + ".embedded.srt")
    cmd = [
        ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(media_path), "-map", "0:s:0", "-c:s", "srt", str(out_srt),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode == 0 and out_srt.is_file() and out_srt.stat().st_size > 0:
        return out_srt
    if out_srt.exists():
        out_srt.unlink()
    return None


def main():
    parser = argparse.ArgumentParser(
        description="视频下载/抓字幕 -> 离线转写 -> Obsidian 独立文件夹初始化流水线"
    )
    parser.add_argument("--url", help="在线视频 URL（B站/YouTube/抖音等）")
    parser.add_argument("--file", dest="local_file", help="本地已有视频或音频文件路径")
    parser.add_argument("--vault-root", help="Obsidian 笔记库根目录路径")
    parser.add_argument("--vault", default="", help="可选：Obsidian 仓库名称（生成 obsidian:// 链接）")
    parser.add_argument("--note-base", default=DEFAULT_NOTE_BASE, help="笔记库内相对父目录（默认 02-灵感/视频转写）")
    parser.add_argument("--media-base", default=DEFAULT_MEDIA_BASE, help="音视频下载存放父目录（默认 ~/Downloads/obsidian转写视频）")
    parser.add_argument("--provider", choices=["local", "auto", "deepseek", "openai"], default="local")
    parser.add_argument("--title", default=None, help="可选：手动覆盖完整标题")
    parser.add_argument("--short-title", dest="short_title", default=None, help="可选：AI 提炼的 ≤10 字短标题（不含前缀，需说清用途）")
    parser.add_argument("--meta-only", action="store_true", help="仅抓取并输出视频原标题与平台信息，供 AI 提炼 ≤10 字短标题后再次调用")
    parser.add_argument("--platform", default=None, help="可选：手动覆盖平台标识")
    parser.add_argument("--video", action="store_true", help="下载完整视频而不只是音频（仍保存在 media-base）")
    parser.add_argument("--cookies", default=None, help="浏览器 cookies（chrome/safari/edge/firefox，需用户同意）")
    parser.add_argument("--remember-cookies", action="store_true", help="将本次 --cookies 指定的浏览器保存到本机配置文件（后续免重复询问）")
    parser.add_argument("--no-saved-cookies", action="store_true", help="本次忽略本机已保存的浏览器 Cookies 偏好")
    parser.add_argument("--clear-cookies-preference", action="store_true", help="清除本机已保存的浏览器 Cookies 偏好")
    parser.add_argument("--proxy", default=None, help="代理地址")
    args = parser.parse_args()

    if args.clear_cookies_preference:
        cleared = clear_cookies_browser()
        print("已清除本机默认浏览器 Cookies 偏好。" if cleared else "本机当前未保存浏览器 Cookies 偏好。")
        return 0

    if args.remember_cookies:
        if not args.cookies:
            print("error: --remember-cookies 必须配合 --cookies <browser> 使用", file=sys.stderr)
            return 2
        cfg_path = save_cookies_browser(args.cookies)
        print(f"[cookies] 已将默认浏览器偏好 ({args.cookies}) 保存到 {cfg_path}")

    if not args.vault_root:
        print("error: 必须提供 --vault-root", file=sys.stderr)
        return 2
    if not args.url and not args.local_file:
        print("error: 必须提供 --url 或 --file", file=sys.stderr)
        return 2

    vault_root = Path(args.vault_root).expanduser().resolve()
    note_base = (vault_root / args.note_base).resolve()
    media_base = Path(args.media_base).expanduser().resolve()
    note_base.mkdir(parents=True, exist_ok=True)
    media_base.mkdir(parents=True, exist_ok=True)

    if args.url:
        print("[step 1/4] 读取视频元信息...")
        meta = fetch_metadata(
            args.url,
            cookies=args.cookies,
            proxy=args.proxy,
            no_saved_cookies=args.no_saved_cookies,
        )
    else:
        src = Path(args.local_file).expanduser().resolve()
        if not src.is_file():
            print(f"error: 文件不存在: {src}", file=sys.stderr)
            return 2
        meta = {
            "title": src.stem,
            "source": "",
            "platform": "video",
            "video_id": "",
            "duration": None,
        }

    if args.title:
        meta["title"] = args.title
    if args.platform:
        meta["platform"] = args.platform

    if args.meta_only:
        print(json.dumps({
            "title": meta["title"],
            "platform": meta["platform"],
            "platform_label": platform_label(meta["platform"]),
            "source": meta["source"],
            "video_id": meta["video_id"],
            "duration": meta["duration"],
            "fallback_short_title": safe_slug(meta["title"], max_len=10),
        }, ensure_ascii=False, indent=2))
        return 0

    safe_title = safe_slug(args.short_title if args.short_title else meta["title"], max_len=10)
    folder_name = folder_basename(meta["platform"], meta["title"], short_title=safe_title)
    note_dir = note_base / folder_name
    media_dir = media_base / folder_name
    note_dir.mkdir(parents=True, exist_ok=True)
    media_dir.mkdir(parents=True, exist_ok=True)

    note_path = note_dir / f"{folder_name}.md"
    mindmap_path = note_dir / f"脑图-{safe_title}.excalidraw.md"
    canvas_path = note_dir / f"白板-{safe_title}.canvas"
    kanban_path = note_dir / f"看板-{safe_title}.md"

    transcript_mode = None
    sub_file = None
    media_file = None

    if args.url:
        print(f"[step 2/4] 尝试免费抓取字幕到 {media_dir} ...")
        dl_subs_cmd = [
            sys.executable, str(DOWNLOAD_SCRIPT), args.url,
            "--subs-only", "-o", str(media_dir),
        ]
        if args.cookies:
            dl_subs_cmd.extend(["--cookies", args.cookies])
        if args.no_saved_cookies:
            dl_subs_cmd.append("--no-saved-cookies")
        if args.proxy:
            dl_subs_cmd.extend(["--proxy", args.proxy])
        subprocess.run(dl_subs_cmd, check=False)
        sub_file = pick_best_subtitle(media_dir)

        if sub_file and not args.video:
            print(f"[step 3/4] 命中免费字幕: {sub_file.name}")
            transcript_mode = "subtitle"
        else:
            mode_label = "完整视频" if args.video else "纯音频"
            print(f"[step 2b/4] {'用户指定保留视频，' if args.video else '未获取到外挂字幕，'}下载{mode_label}到 {media_dir} ...")
            dl_media_cmd = [
                sys.executable, str(DOWNLOAD_SCRIPT), args.url,
                "-o", str(media_dir),
            ]
            if not args.video:
                dl_media_cmd.append("-a")
            else:
                dl_media_cmd.extend(["-f", "1080", "--subs"])
            if args.cookies:
                dl_media_cmd.extend(["--cookies", args.cookies])
            if args.no_saved_cookies:
                dl_media_cmd.append("--no-saved-cookies")
            if args.proxy:
                dl_media_cmd.extend(["--proxy", args.proxy])
            dl_res = subprocess.run(dl_media_cmd)
            if dl_res.returncode != 0:
                if not args.cookies and (args.no_saved_cookies or not load_saved_cookies_browser()):
                    raise RuntimeError(
                        "视频/音频下载失败：匿名抓取受阻且未配置本机默认浏览器授权。"
                        "请先征得用户同意后选择常用浏览器（chrome/safari/edge/firefox），并可配合 --remember-cookies 记住偏好。"
                    )
                raise RuntimeError("视频/音频下载失败，请检查链接、代理或浏览器登录态。")
            sub_file = sub_file or pick_best_subtitle(media_dir)
            media_file = pick_media_file(media_dir)
            if not sub_file and media_file:
                sub_file = try_extract_embedded_sub(media_file)
            if sub_file:
                print(f"[step 3/4] 提取到字幕: {sub_file.name}")
                transcript_mode = "subtitle"
            elif media_file:
                transcript_mode = "asr"
            else:
                raise RuntimeError(f"未在 {media_dir} 找到可用的字幕或音视频文件。")
    else:
        src = Path(args.local_file).expanduser().resolve()
        dest_media = media_dir / src.name
        if src != dest_media:
            try:
                src_inside_vault = vault_root in src.parents
            except Exception:
                src_inside_vault = False
            if src_inside_vault:
                shutil.move(str(src), str(dest_media))
            elif not dest_media.exists():
                shutil.copy2(str(src), str(dest_media))
        media_file = dest_media
        sub_file = try_extract_embedded_sub(media_file)
        transcript_mode = "subtitle" if sub_file else "asr"

    if transcript_mode == "subtitle":
        sub_cmd = [
            sys.executable, str(SUBTITLE_SCRIPT), str(sub_file),
            "-o", str(note_path),
            "--title", meta["title"],
            "--short-title", safe_title,
            "--platform", meta["platform"],
        ]
        if meta["source"]:
            sub_cmd.extend(["--source", meta["source"]])
        if meta["video_id"]:
            sub_cmd.extend(["--video-id", meta["video_id"]])
        if meta["duration"] is not None:
            sub_cmd.extend(["--duration-seconds", str(meta["duration"])])
        if args.vault:
            sub_cmd.extend(["--vault", args.vault])
        subprocess.run(sub_cmd, check=True)
    else:
        media_file = media_file or pick_media_file(media_dir)
        asr_cmd = [
            sys.executable, str(TRANSCRIBE_SCRIPT), str(media_file),
            "--provider", args.provider,
            "-o", str(note_path),
            "--title", meta["title"],
            "--short-title", safe_title,
            "--platform", meta["platform"],
        ]
        if meta["source"]:
            asr_cmd.extend(["--source", meta["source"]])
        if meta["video_id"]:
            asr_cmd.extend(["--video-id", meta["video_id"]])
        if args.vault:
            asr_cmd.extend(["--vault", args.vault])
        subprocess.run(asr_cmd, check=True)

    print("[step 4/4] 一条龙前置完成（笔记已落盘，音视频保存在笔记库外）：")
    print(f"TITLE        : {meta['title']}")
    print(f"PLATFORM     : {meta['platform']}")
    print(f"SOURCE       : {meta['source']}")
    print(f"MODE         : {transcript_mode}")
    print(f"NOTE_DIR     : {note_dir}")
    print(f"NOTE_PATH    : {note_path}")
    print(f"MINDMAP_PATH : {mindmap_path}")
    print(f"CANVAS_PATH  : {canvas_path}")
    print(f"KANBAN_PATH  : {kanban_path}")
    print(f"MEDIA_DIR    : {media_dir}")
    if args.vault:
        print_obsidian_uri(note_path, args.vault)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
