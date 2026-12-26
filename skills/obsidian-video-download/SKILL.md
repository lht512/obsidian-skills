---
name: obsidian-video-download
description: >-
  使用 yt-dlp 从 B站、YouTube、抖音、小红书、Twitter/X 等 1000+ 视频平台下载视频、提取音频或抓取字幕。
  当用户给出视频链接、要求保存视频、提取音频、抓取视频字幕，或准备将在线视频转写为 Obsidian 笔记时使用本技能。
---

# 多平台视频下载与字幕抓取技能

基于 `yt-dlp` 与 `ffmpeg` 从主流视频平台下载视频、提取纯音频或**零成本抓取平台自带字幕**，为后续 `obsidian-video-transcribe` 转写为 Obsidian 笔记提供输入。

## 前置依赖检测

内置脚本会自动依次查找系统 `PATH`（如 `/opt/homebrew/bin`）以及兼容虚拟环境 `~/.dsh/venvs/video-skills/bin` 中的 `yt-dlp` 与 `ffmpeg`：

```bash
python3 "<skill目录>/scripts/download.py" --check
```

若尚未安装（macOS）：

```bash
brew install yt-dlp ffmpeg
```

## 推荐省流策略（配合转写技能时必看）

如果你的目的是**提取视频信息做 Obsidian 笔记**，优先按以下顺序省时省盘操作：

1. **优先只抓字幕（最快、免下载视频本体）**：
   ```bash
   python3 "<skill目录>/scripts/download.py" "<VIDEO_URL>" --subs-only -o "<工作临时目录>"
   ```
   - 若成功生成 `.srt` / `.vtt` 字幕文件，直接交给 `obsidian-video-transcribe` 的 `subtitle_to_text.py` 即可秒出笔记。
2. **无字幕时只下音频（体积小、速度快）**：
   ```bash
   python3 "<skill目录>/scripts/download.py" "<VIDEO_URL>" -a -o "<工作临时目录>"
   ```
   - 支持同时附带 `--subs` 顺便尝试拉取字幕；拉取失败时音频直接交给本地离线 `whisper-cli` 转写。
3. **用户明确要求保留原视频时**：
   ```bash
   python3 "<skill目录>/scripts/download.py" "<VIDEO_URL>" -f 1080 --subs -o "<保存目录>"
   ```

## 常用参数

```bash
python3 "<skill目录>/scripts/download.py" "URL" -o "./video-work"        # 指定输出目录
python3 "<skill目录>/scripts/download.py" "URL" -a                       # 仅提取音频 (mp3/m4a)
python3 "<skill目录>/scripts/download.py" "URL" --subs                   # 随视频下载字幕
python3 "<skill目录>/scripts/download.py" "URL" --subs-only              # 仅抓取字幕，不下载视频
python3 "<skill目录>/scripts/download.py" "URL" -f 1080                  # 限制最高 1080p
python3 "<skill目录>/scripts/download.py" "URL" -F                       # 列出可用清晰度/轨道
python3 "<skill目录>/scripts/download.py" "URL" --cookies chrome         # 借用浏览器登录态（须先征得用户同意）
```

## 注意事项

- **Cookie 隐私边界**：遇到需要登录/高画质/风控拦截的链接时，**必须先询问用户同意**，再传入 `--cookies chrome`（或 `safari`/`edge`/`firefox`）。
- **临时文件管理**：若只为生成 Obsidian 笔记且用户未要求保留原视频，建议下载到系统 `/tmp` 或临时工作目录，笔记生成后提示或按约定清理音视频缓存。
- 更多站点参数与代理说明见 [references/platform-tips.md](./references/platform-tips.md)。
