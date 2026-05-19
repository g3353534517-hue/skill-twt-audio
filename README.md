<div align="center">

# 🐦 tweet2audio

**把推文变成音频，用耳朵刷推特**

[![PyPI](https://img.shields.io/badge/PyPI-1.0.0-blue)](https://pypi.org/project/tweet2audio/)
[![Python](https://img.shields.io/badge/Python-3.9+-green)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

一条命令，推文变MP3 👇

```bash
tweet2audio add https://x.com/elaboratemark/status/1900000000000000000
```

</div>

---

## ✨ 它能干嘛

你有没有过这种体验——

> 刷到一条长推文，想看但没时间读？想通勤时听推文？想把大佬的Thread转成播客？

**tweet2audio** 就是干这个的：

1. 给它一个推文链接
2. 自动抓取全文（支持普通推文和 Article 长文）
3. 自动检测中英文，选合适的语音
4. 用 Edge-TTS 生成高质量 MP3
5. 保存到本地音频库，随时播放

## 🎬 效果演示

```bash
$ tweet2audio add https://x.com/someone/status/1234567890

📡 抓取推文: https://x.com/someone/status/1234567890
✅ 抓取成功: @someone (1523字)
🔊 生成音频: AI将改变一切 (voice: zh-CN-XiaoxiaoNeural, rate: +20%)
✅ 音频已保存: AI将改变一切 (2分15秒)
📁 ~/.tweet2audio/data/audios/ai_will_change_everything.mp3
```

```bash
$ tweet2audio list

📚 音频库 (3条)

  1. AI将改变一切
     2分15秒 @someone · 2026-05-19 23:00
  2. How to build a startup
     5分30秒 @paulg · 2026-05-18 10:00
  3. 关于未来的思考
     1分45秒 @kaboru · 2026-05-17 08:00
```

```bash
$ tweet2audio play 1

🎵 播放: AI将改变一切
```

## 🚀 安装

### 方式一：pip 安装（推荐）

```bash
pip install tweet2audio
```

### 方式二：从源码安装

```bash
git clone https://github.com/g3353534517-hue/skill-twt-audio.git
cd skill-twt-audio
pip install -e .
```

## ⚙️ 首次配置

需要 X/Twitter 的 Cookie 才能抓取推文：

1. 用浏览器登录 [x.com](https://x.com)
2. 安装 [Cookie-Editor](https://cookie-editor.com/) 浏览器扩展
3. 点击扩展 → Export → 导出为 JSON
4. 保存到 `~/.tweet2audio/cookies.json`

只需配置一次，后续直接使用。

> 首次运行 `tweet2audio add` 时会自动创建配置目录和默认配置文件。

## 📖 使用指南

### 添加推文

```bash
# 基本用法
tweet2audio add https://x.com/user/status/1234567890

# 用推文ID也行
tweet2audio add 1234567890

# 指定语音
tweet2audio add https://x.com/user/status/123 -v zh-CN-YunxiNeural

# 调整语速
tweet2audio add https://x.com/user/status/123 -r "+50%"

# 生成后立即播放
tweet2audio add https://x.com/user/status/123 -p
```

### 查看音频库

```bash
tweet2audio list
```

### 播放音频

```bash
# 按编号播放
tweet2audio play 1

# 按名称播放
tweet2audio play "AI将改变一切"
```

### 删除音频

```bash
tweet2audio delete 1
```

### 查看可用语音

```bash
tweet2audio voices
```

## 🗣️ 支持的语言和语音

| 语言 | 默认语音 | 风格 |
|------|---------|------|
| 中文 | zh-CN-XiaoxiaoNeural | 晓晓，温柔自然 |
| 英文 | en-US-JennyNeural | Jenny，流畅专业 |

自动检测：推文含中文字多 → 中文语音，英文多 → 英文语音。

也可以用 `-v` 手动指定任何 Edge-TTS 语音（超过400种）。

## 📁 数据存储

所有数据保存在 `~/.tweet2audio/` 目录下：

```
~/.tweet2audio/
├── config.yaml        # 配置文件（首次运行自动生成）
├── cookies.json       # X/Twitter Cookie（需手动配置）
└── data/
    ├── audios/        # MP3 音频文件
    └── index.json     # 音频索引
```

可通过环境变量 `TWEET2AUDIO_HOME` 自定义路径。

## 🔧 高级配置

编辑 `~/.tweet2audio/config.yaml`：

```yaml
# TTS语音映射
tts:
  voices:
    zh: "zh-CN-XiaoxiaoNeural"
    en: "en-US-JennyNeural"
  default_rate: "+20%"    # 默认语速

# X/Twitter API
twitter:
  cookie_file: "cookies.json"
  rate_limit_seconds: 5   # 请求最小间隔
```

## 🤔 为什么做这个

X/Twitter 没有官方语音功能。长推文和 Article 用眼睛读太累，用耳朵听更轻松。

这不是一个浏览器扩展或 Web 应用，而是一个纯粹的命令行工具——因为：

- 无需安装浏览器扩展
- 无需注册账号
- 可以脚本化、定时化
- 可以和其他工具集成

## 🧩 技术细节

- **推文抓取**：X/Twitter GraphQL API + Cookie 认证
- **TTS引擎**：Microsoft Edge-TTS（免费，高质量，无需API Key）
- **Article支持**：二次请求 TweetResultByRestId 获取全文
- **语言检测**：中文字符数 vs 英文字符数，自动切换语音
- **文件名处理**：中文自动转拼音，兼容所有系统
- **重复检测**：同一推文不会重复生成

## 📄 许可证

[MIT License](LICENSE) — 随便用，随便改。

## 🙏 致谢

- [edge-tts](https://github.com/rany2/edge-tts) — 微软Edge TTS的Python封装
- [pypinyin](https://github.com/mozillazg/python-pinyin) — 中文转拼音
- [mutagen](https://github.com/quodlibet/mutagen) — 音频元数据读取
