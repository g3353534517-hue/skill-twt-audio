# 推文转音频 / Tweet to Audio Converter

![版本](https://img.shields.io/badge/版本-2.0.0-blue) ![分类](https://img.shields.io/badge/分类-twt--audio-green)

## 简介 / Overview

X/Twitter推文转音频 — 抓取全文 → Edge-TTS生成mp3 → 飞书文件附件发送

## 详细说明 / Details

把 X/Twitter 推文转成语音音频，通过飞书发送给用户。
支持普通推文和 Article 长文，自动检测中英文选择语音。

## 快速开始

```bash
python3 ~/.hermes/skills/twt-audio/scripts/twt_audio.py add "https://x.com/user/status/1234567890"

python3 ~/.hermes/skills/twt-audio/scripts/twt_audio.py list

python3 ~/.hermes/skills/twt-audio/scripts/twt_audio.py send 1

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

tts:
  voices:
    zh: "zh-CN-XiaoxiaoNeural"  # 中文女声
    en: "en-US-...

## 功能特性 / Features

- twt-audio: 推文转音频
- 快速开始
- 添加推文 → 自动抓取+生成音频
- 查看音频库
- 发送第1条音频（输出文件路径，供飞书发送）
- 删除第1条
- 核心流程
- 性能参考
- 配置文件
- ~/.hermes/skills/twt-audio/config.yaml

## 使用示例 / Usage Examples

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
  tweet_detail_query_id: "_i0BBmP_d
...
```

## 文件结构 / File Structure

```
SKILL.md
_meta.json
config.yaml
requirements.txt
scripts/__init__.py
scripts/twt_audio.py
scripts/twt_read.py
```

## 作者 / Author

local

## 许可证 / License

MIT License

---

更多技能请访问：[github.com/g3353534517-hue?tab=repositories](https://github.com/g3353534517-hue?tab=repositories)
