---
name: twt-audio
description: X/Twitter推文转音频 — 抓取全文 → Edge-TTS生成mp3 → 飞书文件附件发送
version: 2.0.0
author: local
license: MIT
metadata:
  hermes:
    tags: [twitter, audio, tts, feishu, chinese, edge-tts]
    category: media
    related_skills: []
---

# twt-audio: 推文转音频

把 X/Twitter 推文转成语音音频，通过飞书发送给用户。
支持普通推文和 Article 长文，自动检测中英文选择语音。

## 快速开始

```bash
# 添加推文 → 自动抓取+生成音频
python3 ~/.hermes/skills/twt-audio/scripts/twt_audio.py add "https://x.com/user/status/1234567890"

# 查看音频库
python3 ~/.hermes/skills/twt-audio/scripts/twt_audio.py list

# 发送第1条音频（输出文件路径，供飞书发送）
python3 ~/.hermes/skills/twt-audio/scripts/twt_audio.py send 1

# 删除第1条
python3 ~/.hermes/skills/twt-audio/scripts/twt_audio.py delete 1
```

## 核心流程

```
用户发推文链接
  ↓
提取tweet ID → 查重（重复则0秒返回）
  ↓
GraphQL抓取推文全文
  ├─ 普通推文：1次请求
  └─ Article长文：2次请求（TweetDetail + TweetResultByRestId）
  ↓
Edge-TTS 生成 mp3（默认+20%语速）
  ↓
以文件附件形式发飞书（无需ogg转换）
```

## 性能参考

| 场景 | 耗时 |
|---|---|
| 重复推文（命中查重） | 0s |
| 短推文（~100字） | ~7s |
| Article长文（~10k字） | ~30s |

## 配置文件

所有配置集中在 `config.yaml`，修改后立即生效无需改代码：

```yaml
# ~/.hermes/skills/twt-audio/config.yaml

tts:
  voices:
    zh: "zh-CN-XiaoxiaoNeural"  # 中文女声
    en: "en-US-JennyNeural"      # 英文女声
  default_rate: "+20%"           # 语速：+0%=正常，+20%=稍快，+50%=很快
  max_filename_len: 30           # ASCII文件名最大长度

paths:
  audio_dir: "data/twts"
  index_file: "data/twts/index.json"
  cookie_file: "secrets/x_cookies.json"

twitter:
  tweet_detail_query_id: "_i0BBmP_dK_ZLFa2Y-ei9Q"
  tweet_result_by_rest_id_query_id: "uEyKTt72BfzaY84WLGC5Dw"
  rate_limit_seconds: 5
  rate_limit_margin: 0.1
```

## 命令详解

### `add` — 抓取推文并生成音频

```bash
python3 twt_audio.py add <URL或ID> [--voice VOICE] [--rate RATE] [--ascii-name NAME]
```

参数：
- `--voice`：覆盖TTS语音（如 `zh-CN-YunxiNeural` 中文男声）
- `--rate`：覆盖语速（如 `+0%` 正常速度，`+50%` 很快）
- `--ascii-name`：覆盖ASCII文件名（飞书上传用）

行为：
- 自动查重：同一tweet_id不会重复生成
- 自动语言检测：中文→XiaoxiaoNeural，英文→JennyNeural
- 自动文件名：中文→pypinyin转拼音，英文→直接取词

输出格式：最后一行 `__JSON_OUTPUT__{...}` 供程序解析。

### `list` — 列出音频库

```bash
python3 twt_audio.py list
```

### `send` — 获取音频文件路径

```bash
python3 twt_audio.py send <编号或名称>
```

### `delete` — 删除音频

```bash
python3 twt_audio.py delete <编号或名称>
```

## 踩坑记录

### 1. 飞书上传不支持中文文件名
`/im/v1/files` 接口中文文件名返回 `40009`。
必须用ASCII英文文件名，且文件名要与内容对应。
中文内容自动用 pypinyin 转拼音。

### 2. Article推文需要两次GraphQL请求
TweetDetail 只返回摘要，必须再调 TweetResultByRestId
才能拿到 Draft.js blocks 的完整内容。

### 3. GraphQL queryId 会过期
queryId 从 X 的 JS bundle 提取，随版本更新变化。
过期后需重新提取，配置在 `config.yaml` 的 `twitter` 段。

### 4. Cookie 认证
用 auth_token + ct0 + twid 三条 cookie，存在
`~/.hermes/secrets/x_cookies.json`。Bearer token 是公开的。

### 5. mp3 直发（不再转 ogg）
send_voice 已改走 send_document，mp3 作为文件附件发送。
飞书用户可下载、预览。不再需要 ffmpeg，省去大量时间。

### 6. 重复检测
add 命令先按 tweet_id 查 index，重复则直接返回已有音频，
不浪费网络请求和 TTS 生成时间。

## 目录结构

```
twt-audio/
├── _meta.json          # 技能元数据（版本、标签等）
├── SKILL.md            # 本文档
├── config.yaml         # 配置文件（语音、路径、API参数）
├── requirements.txt    # Python依赖
├── scripts/
│   ├── __init__.py     # 包导入
│   ├── twt_read.py     # 推文抓取（GraphQL + Cookie）
│   └── twt_audio.py    # 主程序（add/list/send/delete）
```

数据目录：
```
~/.hermes/data/twts/
├── index.json          # 音频索引
├── *.mp3               # 音频文件
```

## 依赖

Python 包（见 requirements.txt）：
- edge-tts >= 6.0（TTS引擎，免费）
- mutagen >= 1.46（获取音频时长）
- pypinyin >= 0.49（中文→拼音文件名）
- requests >= 2.28（HTTP请求）
- pyyaml（读 config.yaml，通常已安装）

系统依赖：无（已移除 ffmpeg）

## 触发词

用户说"音频库"或"语音列表"时，运行 `twt_audio.py list`。
