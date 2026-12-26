#!/usr/bin/env python3
"""将本地视频或音频离线转写为 Obsidian Markdown 笔记（本地主力 + 云端 API 备用）。

转写优先级与特性：
- 默认主力（local）：调用本机 whisper-cli（whisper.cpp，Apple Silicon Metal GPU 加速）
  + 本地 GGML 模型（零费用、完全离线、无需 API Key）。
- 自动模式（auto）：优先尝试 local，仅在本地引擎或模型缺失时回退到 deepseek -> openai。
- 付费备用（deepseek / openai）：仅在明确指定或 auto 回退时调用，凭据从 ~/.transcribe_video.env
  或环境变量读取（不内置任何密钥）。
- 仅依赖 Python 3.9+ 标准库。
"""

import argparse
from datetime import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
import wave
from pathlib import Path

ENV_FILE = Path.home() / ".transcribe_video.env"
MAX_CHUNK_SECONDS = 110
SAMPLE_RATE = 16000
DEEPSEEK_ASR_URL = "https://api.deepseek.com/v1/tools/asr"
DEFAULT_ZH_PROMPT = "以下是普通话的句子。"

MODEL_PREFERENCE = [
    "ggml-large-v3-turbo-q5_0.bin",
    "ggml-large-v3-turbo.bin",
    "ggml-large-v3-q5_0.bin",
    "ggml-large-v3.bin",
    "ggml-medium.bin",
    "ggml-small.bin",
    "ggml-base.bin",
    "ggml-tiny.bin",
]


def _safe_is_file(path):
    try:
        return Path(path).is_file()
    except OSError:
        return False


def _safe_is_dir(path):
    try:
        return Path(path).is_dir()
    except OSError:
        return False


def load_env_file():
    """读取 ~/.transcribe_video.env 中的 KEY=VALUE，不覆盖已有环境变量。"""
    if not _safe_is_file(ENV_FILE):
        return
    try:
        text = ENV_FILE.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"[warn] cannot read {ENV_FILE}: {exc}", file=sys.stderr)
        return
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key:
            os.environ.setdefault(key, value)


def find_ffmpeg():
    candidate = os.environ.get("FFMPEG_BINARY")
    if candidate and _safe_is_file(candidate):
        return candidate
    found = shutil.which("ffmpeg")
    if found:
        return found
    fallbacks = [
        Path("/opt/homebrew/bin/ffmpeg"),
        Path("/usr/local/bin/ffmpeg"),
        Path.home() / ".dsh" / "venvs" / "video-skills" / "bin" / "ffmpeg",
    ]
    for path in fallbacks:
        if _safe_is_file(path):
            return str(path)
    raise RuntimeError("未找到 ffmpeg。请运行 brew install ffmpeg，或设置 FFMPEG_BINARY。")


def find_whisper_cli():
    candidate = os.environ.get("WHISPER_CLI_BINARY")
    if candidate and _safe_is_file(candidate):
        return candidate
    found = shutil.which("whisper-cli")
    if found:
        return found
    for path in [Path("/opt/homebrew/bin/whisper-cli"), Path("/usr/local/bin/whisper-cli")]:
        if _safe_is_file(path):
            return str(path)
    return None


def find_whisper_model(explicit_model=None):
    if explicit_model:
        p = Path(explicit_model).expanduser().resolve()
        if _safe_is_file(p):
            return str(p)
        raise RuntimeError(f"指定的模型文件不存在: {p}")

    env_model = os.environ.get("WHISPER_MODEL_PATH", "").strip()
    if env_model:
        p = Path(env_model).expanduser().resolve()
        if _safe_is_file(p):
            return str(p)

    search_dirs = [
        Path.home() / ".local" / "share" / "whisper-cpp" / "models",
        Path("/opt/homebrew/share/whisper-cpp/models"),
        Path("/opt/homebrew/opt/whisper-cpp/share/whisper-cpp"),
    ]
    for folder in search_dirs:
        if not _safe_is_dir(folder):
            continue
        for name in MODEL_PREFERENCE:
            candidate = folder / name
            if _safe_is_file(candidate):
                return str(candidate)
        try:
            bins = sorted(folder.glob("ggml-*.bin"))
        except OSError:
            bins = []
        if bins:
            return str(bins[0])
    return None


def check_environment(explicit_model=None):
    print("=== 本地离线转写环境 ===")
    try:
        ffmpeg_bin = find_ffmpeg()
    except RuntimeError:
        ffmpeg_bin = None
    whisper_bin = find_whisper_cli()
    try:
        model_path = find_whisper_model(explicit_model)
    except RuntimeError:
        model_path = None
    print(f"ffmpeg     : {ffmpeg_bin or 'NOT FOUND'}")
    print(f"whisper-cli: {whisper_bin or 'NOT FOUND'}")
    print(f"model      : {model_path or 'NOT FOUND'}")
    print("=== 可选云端备用凭据 ===")
    load_env_file()
    print(f"DEEPSEEK_API_KEY: {'SET' if os.environ.get('DEEPSEEK_API_KEY') else 'UNSET'}")
    print(f"OPENAI_API_KEY  : {'SET' if os.environ.get('OPENAI_API_KEY') else 'UNSET'}")
    return 0 if (ffmpeg_bin and whisper_bin and model_path) else 1


def extract_audio(video_path, wav_path):
    ffmpeg = find_ffmpeg()
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(video_path), "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE),
        "-c:a", "pcm_s16le", str(wav_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            "ffmpeg 提取音频失败（请检查文件是否包含音轨）: "
            + (proc.stderr or "").strip()[-500:]
        )


def wav_duration(wav_path):
    with wave.open(str(wav_path), "rb") as src:
        return src.getnframes() / float(src.getframerate())


def transcribe_local(wav_path, model_path, whisper_bin, language="auto", prompt=DEFAULT_ZH_PROMPT, threads=None):
    """调用本地 whisper-cli 对 16kHz WAV 做离线语音识别。"""
    out_prefix = Path(wav_path).with_suffix("")
    txt_file = Path(str(out_prefix) + ".txt")
    cmd = [
        whisper_bin,
        "-m", str(model_path),
        "-f", str(wav_path),
        "-l", language,
        "-nt",
        "-np",
        "-otxt",
        "-of", str(out_prefix),
    ]
    if prompt:
        cmd.extend(["--prompt", prompt])
    if threads:
        cmd.extend(["-t", str(threads)])

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        detail = ((proc.stderr or "") + "\n" + (proc.stdout or "")).strip()[-600:]
        raise RuntimeError(f"whisper-cli 转写失败: {detail}")

    if txt_file.is_file():
        return txt_file.read_text(encoding="utf-8", errors="replace").strip()
    return (proc.stdout or "").strip()


def deepseek_headers():
    api_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if api_key:
        return {"Authorization": f"Bearer {api_key}"}, "deepseek-api-key"
    raise RuntimeError("未找到 DEEPSEEK_API_KEY。请在 ~/.transcribe_video.env 中配置，或优先使用免费的 --provider local。")


def openai_headers():
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("未设置 OPENAI_API_KEY。请在 ~/.transcribe_video.env 中配置，或使用免费的 --provider local。")
    return {"Authorization": f"Bearer {api_key}"}


def _multipart_body(fields, file_field, file_path):
    boundary = "----obsidianvideo" + uuid.uuid4().hex
    out = bytearray()
    for name, value in (fields or {}).items():
        out.extend(f"--{boundary}\r\n".encode())
        out.extend(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode())
        out.extend(str(value).encode("utf-8"))
        out.extend(b"\r\n")
    data = Path(file_path).read_bytes()
    out.extend(f"--{boundary}\r\n".encode())
    out.extend(
        f'Content-Disposition: form-data; name="{file_field}"; filename="{Path(file_path).name}"\r\n'.encode()
    )
    out.extend(b"Content-Type: audio/wav\r\n\r\n")
    out.extend(data)
    out.extend(b"\r\n")
    out.extend(f"--{boundary}--\r\n".encode())
    return boundary, bytes(out)


def post_multipart(url, headers, fields, file_field, file_path, timeout=900):
    boundary, body = _multipart_body(fields, file_field, file_path)
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            **(headers or {}),
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", "replace")[:500]
        except Exception:
            pass
        raise RuntimeError(f"HTTP {exc.code} from {url}: {detail}") from None
    except urllib.error.URLError as exc:
        raise RuntimeError(f"cannot reach {url}: {exc.reason}") from None
    try:
        return json.loads(payload)
    except ValueError:
        raise RuntimeError(f"unexpected non-JSON response from {url}: {payload[:300]}") from None


def split_wav(wav_path, out_dir, max_seconds=MAX_CHUNK_SECONDS):
    chunks = []
    with wave.open(str(wav_path), "rb") as src:
        params = src.getparams()
        total_frames = src.getnframes()
        duration = total_frames / float(params.framerate)
        per_chunk = int(params.framerate * max_seconds)
        index = 1
        remaining = total_frames
        while remaining > 0:
            count = min(per_chunk, remaining)
            frames = src.readframes(count)
            if not frames:
                break
            chunk_path = Path(out_dir) / f"chunk_{index:03d}.wav"
            with wave.open(str(chunk_path), "wb") as dst:
                dst.setnchannels(params.nchannels)
                dst.setsampwidth(params.sampwidth)
                dst.setframerate(params.framerate)
                dst.writeframes(frames)
            chunks.append(chunk_path)
            remaining -= count
            index += 1
    return chunks, duration


def transcribe_deepseek(chunk_path, headers):
    result = post_multipart(DEEPSEEK_ASR_URL, headers, {}, "file", chunk_path)
    return (result.get("text") or "").strip()


def transcribe_openai(chunk_path):
    base = (os.environ.get("OPENAI_API_BASE") or "https://api.openai.com/v1").rstrip("/")
    model = os.environ.get("TRANSCRIBE_MODEL", "gpt-4o-transcribe")
    result = post_multipart(
        base + "/audio/transcriptions",
        openai_headers(),
        {"model": model, "response_format": "json"},
        "file",
        chunk_path,
    )
    return (result.get("text") or "").strip()


def _yaml_string(value):
    return json.dumps(str(value), ensure_ascii=False)


def human_duration(seconds):
    total = int(round(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


PLATFORM_LABELS = {
    "bilibili": "B站",
    "douyin": "抖音",
    "youtube": "YouTube",
    "xiaohongshu": "小红书",
}

_FILENAME_TRANSLATE = str.maketrans({
    "/": "／", "\\": "＼", ":": "：", "*": "＊", "?": "？",
    '"': "＂", "<": "＜", ">": "＞", "|": "｜", "\n": " ", "\r": " ", "\t": " ",
})


def platform_label(platform):
    value = str(platform or "").strip()
    return PLATFORM_LABELS.get(value.lower(), value) if value else "视频"


def shorten_title(title, max_len=10):
    """将长视频标题精简为不超过 max_len 个字符的短标题（去除 #标签、标点与多余空格，不含平台/脑图前缀）。"""
    text = re.sub(r"#\S+", "", str(title or ""))
    text = re.sub(r"\[[^\]]+\]$", "", text).strip()
    text = text.translate(_FILENAME_TRANSLATE)
    text = re.sub(r"[，,。.!！?？:：;；/／\\＼|｜()（）【】\[\]<>《》\"'“”‘’…·~～@#$%^&*+=`]+", " ", text)
    compact = "".join(text.split())
    if not compact:
        return "未命名"
    return compact[:max_len]


def note_filename(platform, title, short_title=None, max_len=10):
    label = platform_label(platform)
    chosen = shorten_title(short_title if short_title else title, max_len=max_len)
    return f"{label} - {chosen}.md"


def print_obsidian_uri(output_path, vault_name):
    vault_name = (vault_name or "").strip()
    if not vault_name:
        return
    vault_marker = f"/{vault_name}/"
    norm_out = os.path.abspath(str(output_path)).replace("\\", "/")
    if vault_marker in norm_out:
        rel_path = norm_out.split(vault_marker, 1)[1]
        uri = (
            f"obsidian://open?vault={urllib.parse.quote(vault_name)}"
            f"&file={urllib.parse.quote(rel_path)}&paneType=tab"
        )
        print(f"OBSIDIAN_URI: {uri}")


def compose_markdown(
    transcript,
    *,
    title,
    source=None,
    platform=None,
    video_id=None,
    duration=None,
    provider_label=None,
    transcribed_at=None,
    source_file=None,
):
    title = (title or "视频转写").strip()
    when = transcribed_at or datetime.now().astimezone().isoformat(timespec="seconds")
    tags = ["transcript"]
    if platform:
        tags.append(str(platform).strip().lower().replace(" ", "-"))
    lines = ["---", "title: " + _yaml_string(title)]
    if source:
        lines.append("source: " + _yaml_string(source))
    if platform:
        lines.append("platform: " + _yaml_string(platform))
    if video_id:
        lines.append("video_id: " + _yaml_string(video_id))
    if duration is not None:
        lines.append(f"duration_seconds: {float(duration):.2f}")
    lines.append("transcribed_at: " + _yaml_string(when))
    if provider_label:
        lines.append("transcription_provider: " + _yaml_string(provider_label))
    if source_file:
        lines.append("source_file: " + _yaml_string(source_file))
    lines.append("tags: [" + ", ".join(_yaml_string(tag) for tag in tags) + "]")
    lines.append("---")
    lines.append("")
    lines.append("# " + title)
    lines.append("")
    meta_bits = []
    if duration is not None:
        meta_bits.append(f"时长 {human_duration(duration)}")
    if provider_label:
        meta_bits.append(f"转写 {provider_label}")
    if source:
        meta_bits.append(f"来源 <{source}>")
    if meta_bits:
        lines.append("> " + " · ".join(meta_bits))
        lines.append("")
    lines.append("## 转写正文")
    lines.append("")
    body = "\n\n".join(part.strip() for part in transcript.splitlines() if part.strip())
    lines.append(body)
    return "\n".join(lines).rstrip() + "\n"


def resolve_provider(requested, explicit_model=None):
    if requested == "local":
        whisper_bin = find_whisper_cli()
        model_path = find_whisper_model(explicit_model)
        if not whisper_bin:
            raise RuntimeError("未找到 whisper-cli。请运行 brew install whisper-cpp。")
        if not model_path:
            raise RuntimeError(
                "未找到 Whisper GGML 模型。请下载模型到 ~/.local/share/whisper-cpp/models/ "
                "或通过 --model / WHISPER_MODEL_PATH 指定。"
            )
        return "local", {"whisper_bin": whisper_bin, "model_path": model_path}, f"local-whisper({Path(model_path).stem})"

    if requested == "deepseek":
        headers, label = deepseek_headers()
        return "deepseek", headers, label

    if requested == "openai":
        headers = openai_headers()
        return "openai", headers, "openai"

    if requested == "auto":
        whisper_bin = find_whisper_cli()
        try:
            model_path = find_whisper_model(explicit_model)
        except RuntimeError:
            model_path = None
        if whisper_bin and model_path:
            return "local", {"whisper_bin": whisper_bin, "model_path": model_path}, f"local-whisper({Path(model_path).stem})"
        try:
            headers, label = deepseek_headers()
            return "deepseek", headers, label
        except RuntimeError:
            headers = openai_headers()
            return "openai", headers, "openai"

    raise RuntimeError(f"不支持的 provider: {requested}")


def main():
    parser = argparse.ArgumentParser(
        description="离线主力 + 云端备用的视频/音频转写工具（输出 Obsidian Markdown）"
    )
    parser.add_argument("video_path", nargs="?", help="本地视频或音频文件路径")
    parser.add_argument("--check", action="store_true", help="检查本地转写引擎、模型与可选 API 凭据")
    parser.add_argument(
        "--provider",
        choices=["local", "auto", "deepseek", "openai"],
        default=None,
        help="转写引擎（默认 local；auto 优先 local 再回退云端 API）",
    )
    parser.add_argument("--model", default=None, help="本地 GGML 模型文件路径（local 模式有效）")
    parser.add_argument("--language", default="auto", help="语音语言（默认 auto；中文可强制 zh）")
    parser.add_argument("--prompt", default=DEFAULT_ZH_PROMPT, help="whisper-cli 提示词（默认引导简体中文）")
    parser.add_argument("--no-prompt", action="store_true", help="禁用 whisper-cli 默认提示词")
    parser.add_argument("--threads", type=int, default=None, help="whisper-cli 计算线程数")
    parser.add_argument("--title", default=None, help="Obsidian 笔记完整标题（写入正文与属性）")
    parser.add_argument("--short-title", dest="short_title", default=None, help="用于文件名的精简短标题（不含前缀，建议 ≤10 字且说清视频用途）")
    parser.add_argument("--source", default=None, help="原视频链接")
    parser.add_argument("--platform", default=None, help="平台标识（bilibili / youtube / douyin 等）")
    parser.add_argument("--video-id", dest="video_id", default=None, help="平台视频 ID")
    parser.add_argument("--vault", default=None, help="可选：Obsidian 仓库名（用于生成 obsidian:// 链接）")
    parser.add_argument("-o", "--output", default=None, help="自定义输出 .md 路径")
    args = parser.parse_args()

    if args.check:
        return check_environment(args.model)
    if not args.video_path:
        parser.print_help()
        return 2

    load_env_file()
    video_path = Path(args.video_path).expanduser().resolve()
    if not video_path.is_file():
        print(f"error: file not found: {video_path}", file=sys.stderr)
        return 2

    default_name = note_filename(args.platform, args.title or video_path.stem, short_title=args.short_title)
    output_path = Path(args.output).expanduser().resolve() if args.output else video_path.with_name(default_name)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    requested = (args.provider or os.environ.get("TRANSCRIBE_PROVIDER") or "local").lower()
    provider, ctx, provider_label = resolve_provider(requested, explicit_model=args.model)

    with tempfile.TemporaryDirectory(prefix="obsidian-transcribe-") as tmp:
        wav_path = Path(tmp) / "audio.wav"
        print(f"[1/3] extracting audio: {video_path.name}")
        extract_audio(video_path, wav_path)

        if provider == "local":
            duration = wav_duration(wav_path)
            if duration <= 0:
                raise RuntimeError("音频时长为 0")
            print(f"[2/3] transcribing locally ({duration:.1f}s) with {provider_label} ...")
            prompt = None if args.no_prompt else args.prompt
            transcript = transcribe_local(
                wav_path,
                ctx["model_path"],
                ctx["whisper_bin"],
                language=args.language,
                prompt=prompt,
                threads=args.threads,
            )
            chunk_info = "local single-pass"
        else:
            chunks, duration = split_wav(wav_path, tmp)
            if not chunks:
                raise RuntimeError("未检测到有效音频帧")
            print(f"[2/3] audio {duration:.1f}s -> {len(chunks)} chunk(s), provider={provider_label}")
            parts = []
            for i, chunk in enumerate(chunks, 1):
                secs = min(MAX_CHUNK_SECONDS, max(0.0, duration - (i - 1) * MAX_CHUNK_SECONDS))
                print(f"      chunk {i}/{len(chunks)} (~{secs:.0f}s) ...", flush=True)
                if provider == "deepseek":
                    text = transcribe_deepseek(chunk, ctx)
                else:
                    text = transcribe_openai(chunk)
                print(f"      -> {len(text)} chars")
                if text:
                    parts.append(text)
            transcript = "\n".join(parts).strip()
            chunk_info = f"{len(chunks)} chunks"

    note = compose_markdown(
        transcript,
        title=args.title or video_path.stem,
        source=args.source,
        platform=args.platform,
        video_id=args.video_id,
        duration=duration,
        provider_label=provider_label,
        source_file=video_path.name,
    )
    output_path.write_text(note, encoding="utf-8")
    lines = len(transcript.splitlines())
    print(
        f"[3/3] saved: {output_path} | Obsidian Markdown | "
        f"{len(transcript)} chars, {lines} lines, {duration:.1f}s audio, {chunk_info}, {provider_label}"
    )
    vault_name = args.vault or os.environ.get("OBSIDIAN_VAULT")
    print_obsidian_uri(output_path, vault_name)
    if not transcript:
        print("[warn] transcript is empty", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
