# 多平台抓取常见参数速查

## 1. B站（Bilibili）

- 优先查字幕 / 仅抓字幕：
  ```bash
  python3 "<skill目录>/scripts/download.py" "https://www.bilibili.com/video/BV..." --subs-only -o ./video-work
  ```
- 高画质或大会员内容需登录态（先征得用户同意，或由本机 `~/.config/obsidian-video-skills/config.json` 自动回退）：
  ```bash
  python3 "<skill目录>/scripts/download.py" "https://www.bilibili.com/video/BV..." --cookies chrome --remember-cookies -o ./video-work
  ```

## 2. YouTube

- 网络需代理（也可使用环境变量 `ALL_PROXY`）：
  ```bash
  python3 "<skill目录>/scripts/download.py" "https://youtu.be/VIDEO_ID" --subs-only --proxy http://127.0.0.1:7890 -o ./video-work
  ```
- 若遇到风控或年龄限制，征得用户同意后加 `--cookies <chrome|safari|edge|firefox>`（可附带 `--remember-cookies` 记住偏好，后续免再询问）。

## 3. 抖音 / 小红书 / X

- 通常先试直接提取音频：
  ```bash
  python3 "<skill目录>/scripts/download.py" "VIDEO_URL" -a -o ./video-work
  ```
- 若提示需要登录态或无格式，征得用户同意后加 `--cookies <chrome|safari|edge|firefox>`（可附带 `--remember-cookies` 记住偏好）。
