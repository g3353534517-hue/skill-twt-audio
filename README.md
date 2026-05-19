# Tweet to Audio Converter / 推文转音频转换器

![版本](https://img.shields.io/badge/版本-2.0.0-blue) ![分类](https://img.shields.io/badge/分类-媒体-green)

## 项目简介

将 X/Twitter 推文转换为语音音频。抓取推文全文 → Edge-TTS 生成 mp3 → 飞书文件附件发送。

支持普通推文和 Article 长文，自动检测中英文选择合适的语音。

## 核心流程

```
用户发推文链接
  ↓
提取推文ID → 查重（重复则0秒返回）
  ↓
GraphQL 抓取推文全文
  ├─ 普通推文：1次请求
  └─ Article 长文：2次请求（TweetDetail + TweetResultByRestId）
  ↓
Edge-TTS 生成 mp3（默认 +20% 语速）
  ↓
以文件附件形式发飞书（无需 ogg 转换）
```

## 使用方法

添加推文（自动抓取 + 生成音频）：

```bash
python3 ~/.hermes/skills/twt-audio/scripts/twt_audio.py add "https://x.com/user/status/1234567890"
```

查看音频库：

```bash
python3 ~/.hermes/skills/twt-audio/scripts/twt_audio.py list
```

发送第1条音频（输出文件路径，供飞书发送）：

```bash
python3 ~/.hermes/skills/twt-audio/scripts/twt_audio.py send 1
```

删除第1条：

```bash
python3 ~/.hermes/skills/twt-audio/scripts/twt_audio.py delete 1
```

## 性能参考

- 普通推文：约 5-8 秒（含抓取 + TTS）
- Article 长文：约 10-15 秒
- 重复推文：0 秒（直接返回已有音频）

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

## 许可证

MIT License
