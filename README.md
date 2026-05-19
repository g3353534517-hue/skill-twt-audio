# Tweet to Audio Converter / 推文转音频转换器

![版本](https://img.shields.io/badge/版本-2.0.0-blue) ![分类](https://img.shields.io/badge/分类-媒体-green)

## 项目简介

将 X/Twitter 推文转换为语音音频。抓取推文全文 → Edge-TTS 生成 mp3 → 飞书文件附件发送。支持普通推文和 Article 长文，自动检测中英文选择语音。

## 功能特性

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
- 命令详解
- `add` — 抓取推文并生成音频
- `list` — 列出音频库
- `send` — 获取音频文件路径
- `delete` — 删除音频

## 使用示例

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

## 文件结构

```
SKILL.md
_meta.json
config.yaml
requirements.txt
scripts/__init__.py
scripts/twt_audio.py
scripts/twt_read.py
```

## 作者

local

## 许可证

MIT License

---

更多项目请访问：[github.com/g3353534517-hue?tab=repositories](https://github.com/g3353534517-hue?tab=repositories)
