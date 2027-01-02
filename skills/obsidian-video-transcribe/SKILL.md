---
name: obsidian-video-transcribe
description: >-
  将本地视频/音频或字幕文件零成本离线转写并整理为结构化 Obsidian Markdown 笔记。
  优先免费提取字幕；无字幕时默认使用本地离线 whisper-cli（Apple Silicon Metal GPU 加速，零 API 费用）作为主力，DeepSeek/OpenAI 云端 ASR 仅作可选备用。
  当用户要求“视频转文字”、“提取字幕”、“语音转写”、“把视频做成 Obsidian 笔记”时使用本技能。
---

# 视频/音频离线转写为 Obsidian 笔记技能

将本地视频/音频或字幕文件转为**带 YAML 属性、一句话摘要、目录双链、核心要点和完整转写**的 Obsidian Markdown 笔记。

## 成本与转写优先级（强制遵守）

1. **第一优先级：免费字幕提取（0 费用，秒级）**
   - 检查同目录外挂字幕（`.srt` / `.vtt`）或内嵌字幕流，有则用 `subtitle_to_text.py` 直接转换，**不调用任何语音识别**。
2. **第二优先级（主力）：本地离线 `whisper-cli`（0 费用、无需联网、无需 API Key）**
   - 默认模式 `--provider local`：调用本机 `whisper-cli`（Homebrew `whisper-cpp`，Apple Silicon Metal GPU 加速）+ 本地 GGML 模型（推荐 `ggml-large-v3-turbo-q5_0.bin`），支持中英文自动识别与简体中文输出。
3. **第三优先级（付费备用）：云端 ASR API**
   - 仅当本地引擎/模型不可用，或用户明确要求时使用：
     - `--provider auto`：先尝试 `local`，失败后再依次尝试 `deepseek` → `openai`；
     - `--provider deepseek`：调用 DeepSeek ASR（需 `DEEPSEEK_API_KEY`）；
     - `--provider openai`：调用 OpenAI `/audio/transcriptions`（需 `OPENAI_API_KEY`）。

## 运行环境检查

```bash
python3 "<skill目录>/scripts/transcribe.py" --check
```

若本机未安装本地转写依赖（macOS Apple Silicon 推荐，零 PyTorch 臃肿依赖）：

```bash
brew install whisper-cpp ffmpeg
mkdir -p ~/.local/share/whisper-cpp/models
curl -fL -o ~/.local/share/whisper-cpp/models/ggml-large-v3-turbo-q5_0.bin \
  "https://hf-mirror.com/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin"
```

## 标准执行步骤

### Step 1：优先检测免费字幕

1. **检查同目录外挂字幕**：
   ```bash
   ls "<video_dir>/<video_stem>"*.srt "<video_dir>/<video_stem>"*.vtt 2>/dev/null
   ```
2. **尝试提取内嵌字幕**：
   ```bash
   ffmpeg -hide_banner -loglevel error -y -i "<video_path>" -map 0:s:0 -c:s srt "<video_path>.sub.srt"
   ```
3. 若拿到非空中文/英文字幕，运行转换脚本：
   ```bash
   python3 "<skill目录>/scripts/subtitle_to_text.py" "<subtitle_path>" \
     --title "<视频完整标题>" --short-title "<≤10字短标题>" \
     --source "<原链接>" --platform "<平台>" --video-id "<视频ID>" \
     --vault "<可选：Obsidian仓库名>"
   ```

### Step 2：无字幕时，用本地离线 Whisper 转写（主力）

```bash
python3 "<skill目录>/scripts/transcribe.py" "<video_or_audio_path>" \
  --provider local \
  --title "<视频完整标题>" --short-title "<≤10字短标题>" \
  --source "<原链接>" --platform "<平台>" --video-id "<视频ID>" \
  --vault "<可选：Obsidian仓库名>"
```

- 默认模型会依次检查 `--model`、环境变量 `WHISPER_MODEL_PATH`、`~/.local/share/whisper-cpp/models/` 及 Homebrew 目录。
- 默认文件名：`<平台> - <≤10字短标题>.md`（**不含平台前缀，将核心视频标题提炼在 10 字以内，同时说清视频核心用途/主题**，例如 `AI工作流实战指南`、`高效笔记管理技巧`；未传 `--short-title` 时脚本也会自动清洗并截断至 10 字以内；完整原标题保留在笔记 YAML `title` 与 `# 一级标题` 中）。可用 `-o` 指定保存到笔记库目标目录。
- 仅在用户明确指定或本地引擎缺失时改用 `--provider auto` / `--provider deepseek` / `--provider openai`（API Key 放在 `~/.transcribe_video.env` 或环境变量中）。

### Step 3（必做）：重构结构化笔记 + 脚本无损拼接原文（省 Token 铁律）

**严禁由大模型逐字重抄原始转写稿输出到最终笔记中！** 这不仅浪费大量输出 Token，还容易漏字改字。请按以下两步完成：

1. **先写入精炼的结构化草稿**（仅含摘要、目录、要点与主题拆解，文末放占位符 `<!-- TRANSCRIPT_PLACEHOLDER -->`）：
   - `# 一级标题`（保留原完整标题）
   - `> [!summary] 一句话总结`（1–2 句核心主旨）
   - `## 目录`（使用同笔记标题内链 `- [[#核心要点|核心要点]]` 等）
   - `## 核心要点`（3–6 条带**加粗关键词**的核心结论）
   - `##` 主题拆解章节（2–5 个逻辑章节，适度用表格、Callout）
   - `<!-- TRANSCRIPT_PLACEHOLDER -->`
2. **再调用脚本无损合入 YAML 与完整原始转写稿**：
   ```bash
   python3 "<skill目录>/scripts/merge_transcript.py" \
     --summary "<精读草稿.md>" \
     --raw "<原始转写稿.md>" \
     --keep-frontmatter-from "<原始转写稿.md>" \
     -o "<最终笔记路径.md>"
   ```
   - 脚本会自动剥离原始稿中的冗余元信息与旧提示块，保留 YAML frontmatter，并在文末生成 `## 完整转写` + `> [!warning] 转写说明` + 原文（支持原地覆盖 `-o` 与 `--raw` 同路径）。
   - **多集/合集合并**：可重复传入多个 `--raw` 与对应 `--section-title`（如 `--raw part1.md --section-title "上集原始转写" --raw part2.md --section-title "下集原始转写"`），一次拼接完成。
   - 若草稿未放占位符，脚本会自动追加到文末。

### Step 4：交付结果

- 若输出位置在 Obsidian 仓库内且指定了 `--vault`，脚本会打印 `OBSIDIAN_URI`，回复时一并提供 `[**↗ 在 Obsidian 中打开：<文件名>**](<OBSIDIAN_URI>)` 与本地链接。
- 汇报转写来源（字幕 / 本地 `whisper-cli` / 付费 API）、字数与音频时长。
