#!/usr/bin/env python3
"""
tweet2audio - 将推特/推文转为语音音频

一条命令把推文变成MP3：
  tweet2audio add https://x.com/user/status/1234567890
  tweet2audio list
  tweet2audio play 1

支持普通推文和 Article 长文，自动检测中英文选择语音。
"""

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import edge_tts

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

_APP_DIR = Path(os.environ.get("TWEET2AUDIO_HOME", Path.home() / ".tweet2audio"))
_CONFIG_PATH = _APP_DIR / "config.yaml"
_DATA_DIR = _APP_DIR / "data"
AUDIO_DIR = _DATA_DIR / "audios"
INDEX_PATH = _DATA_DIR / "index.json"


def _load_config() -> dict:
    """Load config.yaml; return empty dict on failure."""
    try:
        import yaml
        with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except (ImportError, FileNotFoundError):
        return {}


def _ensure_dirs():
    """Create necessary directories."""
    _APP_DIR.mkdir(parents=True, exist_ok=True)
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)


def _init_config():
    """Create default config if not exists."""
    if not _CONFIG_PATH.exists():
        _ensure_dirs()
        default_config = """\
# tweet2audio 配置文件
# 修改此文件即可调整行为，无需改代码

# TTS语音映射（按语言）
tts:
  voices:
    zh: "zh-CN-XiaoxiaoNeural"
    en: "en-US-JennyNeural"
  default_rate: "+20%"

# X/Twitter API
twitter:
  # Cookie文件路径（从浏览器导出）
  cookie_file: "cookies.json"
  rate_limit_seconds: 5
  rate_limit_margin: 0.1
"""
        _CONFIG_PATH.write_text(default_config, encoding="utf-8")
        print(f"✅ 已创建默认配置: {_CONFIG_PATH}")


_CFG = _load_config()

_tts_cfg = _CFG.get("tts", {})
_tw_cfg = _CFG.get("twitter", {})

VOICES = _tts_cfg.get("voices", {
    "zh": "zh-CN-XiaoxiaoNeural",
    "en": "en-US-JennyNeural",
})

DEFAULT_TTS_RATE = _tts_cfg.get("default_rate", "+20%")

COOKIE_PATH = str(_APP_DIR / _tw_cfg.get("cookie_file", "cookies.json"))
BEARER = "AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"
TWEET_DETAIL_QUERY_ID = _tw_cfg.get("tweet_detail_query_id", "_i0BBmP_dK_ZLFa2Y-ei9Q")
TWEET_RESULT_BY_REST_ID_QUERY_ID = _tw_cfg.get("tweet_result_by_rest_id_query_id", "uEyKTt72BfzaY84WLGC5Dw")
MIN_INTERVAL = _tw_cfg.get("rate_limit_seconds", 5)
RATE_LIMIT_MARGIN = _tw_cfg.get("rate_limit_margin", 0.1)

MAX_CJK_NAME_WIDTH = 20
MAX_ASCII_NAME_LEN = 30

LAST_REQUEST_TIME = 0

FEATURES = {
    "rweb_tipjar_consumption_enabled": True,
    "responsive_web_graphql_exclude_directive_enabled": True,
    "verified_phone_label_enabled": False,
    "creator_subscriptions_tweet_preview_api_enabled": True,
    "responsive_web_graphql_timeline_navigation_enabled": True,
    "responsive_web_graphql_skip_user_profile_image_extensions_enabled": False,
    "communities_web_enable_tweet_community_results_fetch": True,
    "c9s_tweet_anatomy_moderator_badge_enabled": True,
    "articles_preview_enabled": True,
    "responsive_web_edit_tweet_api_enabled": True,
    "graphql_is_translatable_rweb_tweet_is_translatable_enabled": True,
    "view_counts_everywhere_api_enabled": True,
    "longform_notetweets_consumption_enabled": True,
    "responsive_web_twitter_article_tweet_consumption_enabled": True,
    "content_disclosure_indicator_enabled": True,
    "content_disclosure_ai_generated_indicator_enabled": True,
    "responsive_web_grok_show_grok_translated_post": True,
    "responsive_web_grok_analysis_button_from_backend": True,
    "post_ctas_fetch_enabled": True,
    "freedom_of_speech_not_reach_fetch_enabled": True,
    "standardized_nudges_misinfo": True,
    "tweet_with_visibility_results_prefer_gql_limited_actions_policy_enabled": True,
    "longform_notetweets_rich_text_read_enabled": True,
    "longform_notetweets_inline_media_enabled": True,
    "responsive_web_enhance_cards_enabled": False,
}

# ---------------------------------------------------------------------------
# Twitter Reader (embedded, no external dependency)
# ---------------------------------------------------------------------------

def _load_cookies() -> dict:
    """Load X/Twitter cookies from JSON file."""
    try:
        with open(COOKIE_PATH) as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"""❌ Cookie文件不存在: {COOKIE_PATH}

请按以下步骤获取Cookie：
1. 用浏览器登录 x.com
2. 安装 Cookie-Editor 扩展
3. 导出 cookies 为 JSON 格式
4. 保存到 {COOKIE_PATH}

需要的Cookie字段：auth_token, ct0, twid""", file=sys.stderr)
        sys.exit(1)


def _rate_limit():
    """Enforce minimum interval between X API requests."""
    global LAST_REQUEST_TIME
    import time
    now = time.time()
    elapsed = now - LAST_REQUEST_TIME
    if elapsed < MIN_INTERVAL:
        wait = MIN_INTERVAL - elapsed + RATE_LIMIT_MARGIN
        time.sleep(wait)
    LAST_REQUEST_TIME = time.time()


def extract_tweet_id(input_str: str) -> str:
    """Extract tweet ID from URL or raw numeric ID."""
    input_str = input_str.strip()
    if re.match(r'^\d+$', input_str):
        return input_str
    m = re.search(r'/status/(\d+)', input_str)
    if m:
        return m.group(1)
    print(f"❌ 无法解析推文ID: {input_str}", file=sys.stderr)
    sys.exit(1)


def _extract_text_from_tweet_result(tweet_result: dict) -> str:
    """Extract text from a single tweet result object."""
    text_parts = []
    legacy = tweet_result.get("legacy", {})
    full_text = legacy.get("full_text", "")
    if full_text:
        text_parts.append(full_text)
    note_tweet = tweet_result.get("note_tweet", {})
    if note_tweet:
        note_result = note_tweet.get("note_tweet_results", {}).get("result", {})
        note_text = note_result.get("text", "")
        if note_text:
            text_parts = [note_text]
    return text_parts[0] if text_parts else ""


def _find_tweet_result(data, focal_tweet_id: str = None) -> list:
    """Recursively find tweet result objects in the GraphQL response."""
    results = []
    def _walk(obj):
        if isinstance(obj, dict):
            if "result" in obj and isinstance(obj["result"], dict):
                result = obj["result"]
                if result.get("__typename") == "Tweet":
                    results.append(result)
                elif result.get("__typename") == "TweetWithVisibilityResults":
                    tweet = result.get("tweet", {})
                    if tweet.get("__typename") == "Tweet":
                        results.append(tweet)
                elif "tweet" in result:
                    tweet = result.get("tweet", {})
                    if tweet.get("__typename") == "Tweet":
                        results.append(tweet)
            for v in obj.values():
                _walk(v)
        elif isinstance(obj, list):
            for item in obj:
                _walk(item)
    _walk(data)
    return results


def _extract_article_blocks(data) -> list:
    """Extract article text from Draft.js blocks."""
    blocks = []
    def _walk(obj, depth=0):
        if depth > 20:
            return
        if isinstance(obj, dict):
            if "blocks" in obj and isinstance(obj["blocks"], list):
                candidate = obj["blocks"]
                if len(candidate) > 5:
                    blocks.extend(candidate)
            for v in obj.values():
                _walk(v, depth + 1)
        elif isinstance(obj, list):
            for item in obj:
                _walk(item, depth + 1)
    _walk(data)
    return blocks


def _blocks_to_text(blocks: list) -> str:
    """Convert Draft.js blocks to plain text."""
    texts = []
    for block in blocks:
        text = block.get("text", "")
        btype = block.get("type", "")
        if btype == "header-two":
            texts.append(f"\n{text}\n")
        elif btype == "unordered-list-item":
            texts.append(f"· {text}")
        elif btype == "ordered-list-item":
            texts.append(f"- {text}")
        elif btype == "blockquote":
            texts.append(f"> {text}")
        else:
            texts.append(text)
    return "\n".join(texts)


def _fetch_article_content(session, tweet_id: str, cookies: dict) -> str | None:
    """Fetch article content using TweetResultByRestId endpoint."""
    import requests
    variables = {
        "tweetId": str(tweet_id),
        "includePromotedContent": False,
        "withCommunity": False,
        "withVoice": False,
    }
    field_toggles = {
        "withArticleRichContentState": True,
        "withArticlePlainText": True,
        "withArticleSummaryText": True,
        "withArticleVoiceOver": False,
        "withGrokAnalyze": False,
        "withDisallowedReplyControls": False,
    }
    params = {
        "variables": json.dumps(variables),
        "features": json.dumps(FEATURES),
        "fieldToggles": json.dumps(field_toggles),
    }
    url = f"https://x.com/i/api/graphql/{TWEET_RESULT_BY_REST_ID_QUERY_ID}/TweetResultByRestId"
    _rate_limit()
    resp = session.get(url, params=params)
    if resp.status_code != 200:
        return None
    data = resp.json()
    article_blocks = _extract_article_blocks(data)
    if article_blocks:
        return _blocks_to_text(article_blocks)
    return None


def read_tweet(tweet_id: str) -> dict:
    """Read a single tweet and return its full text."""
    import requests

    cookies = _load_cookies()
    session = requests.Session()
    session.cookies.set("auth_token", cookies["auth_token"], domain=".x.com")
    session.cookies.set("ct0", cookies["ct0"], domain=".x.com")
    session.cookies.set("twid", cookies["twid"], domain=".x.com")
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/136.0.0.0 Safari/537.36"
        ),
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Authorization": f"Bearer {BEARER}",
        "X-Csrf-Token": cookies["ct0"],
    })

    # Step 1: Fetch tweet details via TweetDetail
    variables = {
        "focalTweetId": str(tweet_id),
        "includePromotedContent": True,
        "withCommunity": False,
        "withQuickPromoteEligibilityTweetFields": True,
        "withBirdwatchNotes": False,
        "withVoice": False,
        "withV2TimelineNotifications": False,
        "withRuxedTransitions": False,
        "withDownvotePerspective": False,
        "withReactions": False,
        "withReactionsMigration": False,
        "withReplies": True,
        "rankingMode": "Relevance",
    }
    field_toggles = {
        "withArticleRichContentState": True,
        "withArticlePlainText": True,
        "withArticleSummaryText": True,
        "withArticleVoiceOver": False,
        "withGrokAnalyze": False,
        "withDisallowedReplyControls": False,
    }
    params = {
        "variables": json.dumps(variables),
        "features": json.dumps(FEATURES),
        "fieldToggles": json.dumps(field_toggles),
    }

    url = f"https://x.com/i/api/graphql/{TWEET_DETAIL_QUERY_ID}/TweetDetail"
    _rate_limit()
    resp = session.get(url, params=params)

    if resp.status_code != 200:
        print(f"❌ HTTP {resp.status_code}", file=sys.stderr)
        print(resp.text[:500], file=sys.stderr)
        sys.exit(1)

    data = resp.json()
    all_tweets = _find_tweet_result(data, tweet_id)

    if not all_tweets:
        print("❌ 响应中未找到推文", file=sys.stderr)
        sys.exit(1)

    focal_text = ""
    author_name = ""
    is_article = False
    article_title = ""

    for tweet in all_tweets:
        text = _extract_text_from_tweet_result(tweet)
        legacy = tweet.get("legacy", {})
        tweet_id_str = str(legacy.get("id_str", ""))

        if tweet_id_str == str(tweet_id):
            article = tweet.get("article", {})
            if article:
                is_article = True
                article_result = article.get("article_results", {}).get("result", {})
                article_title = article_result.get("title", "")

            note_tweet = tweet.get("note_tweet", {})
            if note_tweet:
                note_result = note_tweet.get("note_tweet_results", {}).get("result", {})
                note_text = note_result.get("text", "")
                if note_text:
                    focal_text = note_text

            if not focal_text:
                focal_text = text

            core = tweet.get("core", {})
            user_results = core.get("user_results", {}).get("result", {})
            legacy_user = user_results.get("legacy", {})
            if legacy_user.get("name"):
                author_name = legacy_user["name"]

    # Step 2: If article, fetch full content
    if is_article:
        article_content = _fetch_article_content(session, tweet_id, cookies)
        if article_content:
            if article_title:
                focal_text = f"{article_title}\n\n{article_content}"
            else:
                focal_text = article_content

    return {
        "text": focal_text.strip(),
        "author": author_name,
        "tweet_id": str(tweet_id),
        "is_article": is_article,
        "article_title": article_title if is_article else "",
    }


# ---------------------------------------------------------------------------
# Audio Generation
# ---------------------------------------------------------------------------

def _load_index() -> dict:
    """Load audio index from disk."""
    if not INDEX_PATH.exists():
        return {"audios": []}
    with open(INDEX_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_index(data: dict):
    """Save audio index to disk."""
    _ensure_dirs()
    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _sanitize_filename(name: str) -> str:
    """Clean a name for use as filename."""
    name = re.sub(r'[<>:"/\\|?*]', '', name)
    name = re.sub(r'[\s\n]+', ' ', name).strip()
    width = 0
    truncated = ""
    for ch in name:
        w = 2 if '\u4e00' <= ch <= '\u9fff' or '\u3000' <= ch <= '\u303f' else 1
        if width + w > MAX_CJK_NAME_WIDTH:
            break
        width += w
        truncated += ch
    name = truncated.rstrip()
    name = name.rstrip('.')
    return name or "untitled"


def _cjk_to_ascii(cjk_name: str) -> str:
    """Convert CJK display name to ASCII filename."""
    try:
        from pypinyin import lazy_pinyin, Style
        parts = lazy_pinyin(cjk_name, style=Style.NORMAL)
        slug = '_'.join(parts)
        slug = re.sub(r'[^a-zA-Z0-9_]', '', slug)
        slug = re.sub(r'_+', '_', slug).strip('_')
        if slug and len(slug) >= 3:
            if len(slug) > MAX_ASCII_NAME_LEN:
                words = slug.split('_')
                truncated = []
                total = 0
                for w in words:
                    if total + len(w) + 1 > MAX_ASCII_NAME_LEN:
                        break
                    truncated.append(w)
                    total += len(w) + 1
                slug = '_'.join(truncated) if truncated else slug[:MAX_ASCII_NAME_LEN]
            return slug.lower()
    except ImportError:
        pass

    ascii_parts = re.sub(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]', '', cjk_name)
    ascii_parts = re.sub(r'[^a-zA-Z0-9\s_-]', '', ascii_parts)
    ascii_parts = re.sub(r'[\s_]+', '_', ascii_parts).strip('_')
    if ascii_parts and len(ascii_parts) >= 3:
        return ascii_parts[:MAX_ASCII_NAME_LEN].lower()

    import hashlib
    h = hashlib.md5(cjk_name.encode('utf-8')).hexdigest()[:8]
    return f"twt_{h}"


def _generate_name(text: str, author: str = "", article_title: str = "") -> str:
    """Generate a short descriptive name from tweet text."""
    if article_title:
        return _sanitize_filename(article_title)

    clean = re.sub(r'https?://\S+', '', text)
    clean = re.sub(r'#\S+', '', clean)
    clean = re.sub(r'@\w+', '', clean)
    clean = ''.join(c for c in clean if not unicodedata.category(c).startswith('So'))
    clean = re.sub(r'\s+', ' ', clean).strip()

    first_phrase = re.split(r'[。，！？\n]', clean)[0].strip()

    if first_phrase:
        name = first_phrase
    elif author:
        name = f"{author}的推文"
    else:
        name = "推文音频"

    return _sanitize_filename(name)


def _generate_ascii_name(display_name: str, text: str = "", article_title: str = "") -> str:
    """Generate ASCII filename."""
    if article_title and re.match(r'^[a-zA-Z0-9\s\-_.,!?\'""]+$', article_title):
        slug = re.sub(r'[^\w\s-]', '', article_title)
        slug = re.sub(r'[\s]+', '_', slug).strip('_')
        return slug[:MAX_ASCII_NAME_LEN].lower()

    if re.match(r'^[a-zA-Z0-9\s\-_]+$', display_name):
        slug = re.sub(r'[\s]+', '_', display_name).strip('_')
        return slug[:MAX_ASCII_NAME_LEN].lower()

    english_words = re.findall(r'[a-zA-Z]{3,}', text)
    if len(english_words) >= 2:
        slug = '_'.join(english_words[:4]).lower()
        return slug[:MAX_ASCII_NAME_LEN]

    return _cjk_to_ascii(display_name)


def _detect_language(text: str) -> str:
    """Detect if text is primarily Chinese or English."""
    cn_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    en_chars = len(re.findall(r'[a-zA-Z]', text))
    return "zh" if cn_chars > en_chars else "en"


def _get_voice(text: str, voice_override: str = None) -> str:
    """Select TTS voice based on text language."""
    if voice_override:
        return voice_override
    lang = _detect_language(text)
    return VOICES.get(lang, VOICES["en"])


def _get_duration(file_path: str) -> int:
    """Get duration of audio file in seconds."""
    try:
        import mutagen
        audio = mutagen.File(file_path)
        if audio:
            return int(audio.info.length)
    except (ImportError, Exception):
        pass
    try:
        file_size = os.path.getsize(file_path)
        return int(file_size / 4000)
    except OSError:
        return 0


def _format_duration(seconds: int) -> str:
    """Format seconds as M分S秒."""
    minutes = seconds // 60
    secs = seconds % 60
    if minutes > 0:
        return f"{minutes}分{secs}秒"
    return f"{secs}秒"


def _now_cst():
    """Get current time in China Standard Time (UTC+8)."""
    from datetime import datetime, timezone, timedelta
    CST = timezone(timedelta(hours=8))
    return datetime.now(CST)


async def _generate_audio(text: str, output_path: str, voice: str, rate: str = DEFAULT_TTS_RATE):
    """Generate audio using edge-tts."""
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    await communicate.save(output_path)


def _play_audio(file_path: str):
    """Play audio file using system default player."""
    if sys.platform == "darwin":
        subprocess.run(["afplay", file_path], check=False)
    elif sys.platform == "linux":
        subprocess.run(["mpv", "--no-video", file_path], check=False)
    elif sys.platform == "win32":
        os.startfile(file_path)
    else:
        print(f"🎵 音频文件: {file_path}")


# ---------------------------------------------------------------------------
# CLI Commands
# ---------------------------------------------------------------------------

def cmd_add(args):
    """Fetch tweet and generate audio."""
    _ensure_dirs()
    _init_config()

    tweet_input = args.tweet
    tweet_id = extract_tweet_id(tweet_input)

    # Check for duplicate
    index = _load_index()
    for a in index.get("audios", []):
        if a.get("tweet_id") == str(tweet_id):
            print(f"⚠️ 已存在: {a.get('name', '')} (#{index['audios'].index(a)+1})")
            if args.play:
                _play_audio(a.get("file", ""))
            return

    # Fetch tweet
    print(f"📡 抓取推文: {tweet_input}")
    try:
        result = read_tweet(tweet_id)
    except Exception as e:
        print(f"❌ 抓取失败: {e}", file=sys.stderr)
        sys.exit(1)

    text = result["text"]
    author = result["author"]
    article_title = result.get("article_title", "")

    if not text:
        print("❌ 推文内容为空", file=sys.stderr)
        sys.exit(1)

    print(f"✅ 抓取成功: @{author} ({len(text)}字)")

    # Generate names
    display_name = _generate_name(text, author, article_title)
    ascii_name = _generate_ascii_name(display_name, text, article_title)

    existing_ascii = [a.get("ascii_name", "") for a in index["audios"]]
    base_ascii = ascii_name
    counter = 2
    while ascii_name in existing_ascii:
        ascii_name = f"{base_ascii}_{counter}"
        counter += 1

    # Generate audio
    voice = args.voice if hasattr(args, 'voice') and args.voice else None
    rate = args.rate if hasattr(args, 'rate') and args.rate else DEFAULT_TTS_RATE
    selected_voice = _get_voice(text, voice)

    mp3_path = AUDIO_DIR / f"{ascii_name}.mp3"
    print(f"🔊 生成音频: {display_name} (voice: {selected_voice}, rate: {rate})")
    asyncio.run(_generate_audio(text, str(mp3_path), selected_voice, rate=rate))

    # Get duration and save index
    duration = _get_duration(str(mp3_path))
    entry = {
        "name": display_name,
        "ascii_name": ascii_name,
        "file": str(mp3_path),
        "tweet_id": tweet_id,
        "author": author,
        "text_length": len(text),
        "duration": duration,
        "voice": selected_voice,
        "rate": rate,
        "created_at": _now_cst().strftime("%Y-%m-%d %H:%M"),
    }
    index["audios"].append(entry)
    _save_index(index)

    print(f"✅ 音频已保存: {display_name} ({_format_duration(duration)})")
    print(f"📁 {mp3_path}")

    if args.play:
        _play_audio(str(mp3_path))


def cmd_list(args):
    """List all audios in the library."""
    index = _load_index()
    audios = index.get("audios", [])

    if not audios:
        print("📭 音频库为空")
        return

    print(f"📚 音频库 ({len(audios)}条)\n")
    for i, audio in enumerate(audios, 1):
        dur = _format_duration(audio.get("duration", 0))
        author = audio.get("author", "")
        author_str = f" @{author}" if author else ""
        created = audio.get("created_at", "")
        name = audio.get("name", audio.get("ascii_name", ""))
        print(f"  {i}. {name}")
        print(f"     {dur}{author_str} · {created}")


def cmd_play(args):
    """Play an audio from the library."""
    index = _load_index()
    audios = index.get("audios", [])

    if not audios:
        print("❌ 音频库为空", file=sys.stderr)
        sys.exit(1)

    try:
        idx = int(args.identifier) - 1
        if 0 <= idx < len(audios):
            path = audios[idx].get("file", "")
            if os.path.exists(path):
                name = audios[idx].get("name", "")
                print(f"🎵 播放: {name}")
                _play_audio(path)
                return
            else:
                print(f"❌ 文件不存在: {path}", file=sys.stderr)
                sys.exit(1)
    except ValueError:
        pass

    # Try name match
    identifier_lower = args.identifier.lower()
    for i, audio in enumerate(audios, 1):
        names_to_check = [audio.get("name", "").lower(), audio.get("ascii_name", "").lower()]
        if any(identifier_lower in n for n in names_to_check):
            path = audio.get("file", "")
            if os.path.exists(path):
                print(f"🎵 播放: {audio.get('name', '')}")
                _play_audio(path)
                return

    print(f"❌ 未找到: {args.identifier}", file=sys.stderr)
    sys.exit(1)


def cmd_delete(args):
    """Delete an audio from the library."""
    index = _load_index()
    audios = index.get("audios", [])

    if not audios:
        print("❌ 音频库为空", file=sys.stderr)
        sys.exit(1)

    target_idx = None
    try:
        idx = int(args.identifier) - 1
        if 0 <= idx < len(audios):
            target_idx = idx
    except ValueError:
        pass

    if target_idx is None:
        identifier_lower = args.identifier.lower()
        for i, audio in enumerate(audios):
            names_to_check = [audio.get("name", "").lower(), audio.get("ascii_name", "").lower()]
            if any(identifier_lower in n for n in names_to_check):
                target_idx = i
                break

    if target_idx is None:
        print(f"❌ 未找到: {args.identifier}", file=sys.stderr)
        sys.exit(1)

    audio = audios[target_idx]
    name = audio.get("name", audio.get("ascii_name", ""))

    # Delete file
    file_path = audio.get("file", "")
    if file_path and os.path.exists(file_path):
        os.remove(file_path)
        print(f"🗑️ 已删除文件: {file_path}")

    # Remove from index
    audios.pop(target_idx)
    _save_index(index)
    print(f"🗑️ 已从库中移除: {name}")


def cmd_voices(args):
    """List available TTS voices."""
    print("📋 常用语音列表\n")
    print("中文：")
    print("  zh-CN-XiaoxiaoNeural  · 晓晓（女声，温柔自然）")
    print("  zh-CN-YunxiNeural     · 云希（男声，沉稳大气）")
    print("  zh-CN-XiaoyiNeural    · 晓依（女声，活泼可爱）")
    print("  zh-CN-YunjianNeural   · 云健（男声，新闻播报）")
    print()
    print("英文：")
    print("  en-US-JennyNeural     · Jenny（女声，自然流畅）")
    print("  en-US-GuyNeural       · Guy（男声，成熟稳重）")
    print("  en-US-AriaNeural      · Aria（女声，甜美亲切）")
    print()
    print("查看全部语音：")
    print("  python3 -m edge_tts --list-voices")


# ---------------------------------------------------------------------------
# Main Entry Point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        prog="tweet2audio",
        description="🐦 将推文转为语音音频 — tweet2audio",
        epilog="示例: tweet2audio add https://x.com/user/status/1234567890",
    )
    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # add
    p_add = subparsers.add_parser("add", help="抓取推文并生成音频")
    p_add.add_argument("tweet", help="推文URL或ID")
    p_add.add_argument("--voice", "-v", help="TTS语音（如 zh-CN-YunxiNeural）")
    p_add.add_argument("--rate", "-r", help="语速（如 +20%%、+50%%）", default=None)
    p_add.add_argument("--play", "-p", action="store_true", help="生成后立即播放")
    p_add.set_defaults(func=cmd_add)

    # list
    p_list = subparsers.add_parser("list", help="列出音频库")
    p_list.set_defaults(func=cmd_list)

    # play
    p_play = subparsers.add_parser("play", help="播放音频")
    p_play.add_argument("identifier", help="编号或名称")
    p_play.set_defaults(func=cmd_play)

    # delete
    p_del = subparsers.add_parser("delete", help="删除音频")
    p_del.add_argument("identifier", help="编号或名称")
    p_del.set_defaults(func=cmd_delete)

    # voices
    p_voices = subparsers.add_parser("voices", help="列出可用语音")
    p_voices.set_defaults(func=cmd_voices)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    args.func(args)


if __name__ == "__main__":
    main()
