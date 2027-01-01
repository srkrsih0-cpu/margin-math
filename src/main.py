import asyncio
import json
import os
import random
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import edge_tts
from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from sfx_engine import mix_voice_and_sfx

ROOT = Path(".")
STATE_PATH = ROOT / "state" / "channel_state.json"
OUT_DIR = ROOT / "output"
OUT_DIR.mkdir(parents=True, exist_ok=True)

BANNED_PHRASES = [
    "buy this stock", "guaranteed return", "financial advice", "not a doctor but",
    "crypto to the moon", "invest all your", "cure cancer", "legal advice",
]

DEFAULT_SCRIPT = {
    "topic": "Costco $1.50 Hot Dog Unit Economics",
    "hook_style": "contrarian_number",
    "title": "The Real Math Behind Costco's $1.50 Hot Dog #Shorts",
    "description": (
        "Costco has sold its hot dog and soda combo for $1.50 since 1985. "
        "Here is the real unit-economics math behind why they do it.\n\n"
        "For educational and informational purposes only — not financial advice.\n"
        "#MarginMath #UnitEconomics #BusinessBreakdown #Economics #Shorts"
    ),
    "tags": ["unit economics", "costco hot dog", "business breakdown", "profit margin", "margin math", "shorts"],
    "hook_big": "$1.50",
    "hook_small": "SOLD SINCE 1985",
    "evidence_headline": "Adjusted for inflation, it should cost over $4.50 today.",
    "evidence_highlight": "$4.50 today",
    "evidence_source": "EST. INFLATION MATH · 1985–2027",
    "card_left_label": "HOT DOG + SODA",
    "card_left_value": "$1.50",
    "card_right_label": "MEMBERSHIP CARD",
    "card_right_value": "$65/YR",
    "chart_title": "THE HIDDEN MATH",
    "chart_subtitle": "Estimated unit economics per combo",
    "chart_labels": ["Price", "Est. Cost", "Margin", "Member Fee"],
    "chart_values": [1.50, 2.00, -0.50, 65.00],
    "takeaway_big": "RETENTION",
    "takeaway_sub": "One $65 membership covers ~130 hot dog combos.",
    "cta_sub": "Real numbers behind everyday businesses.",
    "voiceover": (
        "Costco has sold this hot dog and soda combo for one dollar and fifty cents since 1985. "
        "Adjusted for inflation, it should cost over four dollars and fifty cents today. "
        "So why don't they raise the price? "
        "Because the hot dog isn't the product. Your membership card is. "
        "Even if Costco loses roughly fifty cents on a combo, it brings shoppers straight past the entrance and deep into the warehouse. "
        "With membership fees generating billions in high-margin recurring revenue, a sixty-five dollar membership easily covers a hundred hot dog combos. "
        "It's not charity — it's one of the smartest customer retention engines in retail. "
        "Follow Margin Math for the real numbers behind everyday businesses."
    ),
}


def load_state():
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return {"posted_topics": [], "videos": [], "analytics_insights": {}}


def save_state(state):
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def get_youtube_clients():
    cid = os.getenv("YOUTUBE_CLIENT_ID")
    csec = os.getenv("YOUTUBE_CLIENT_SECRET")
    rtok = os.getenv("YOUTUBE_REFRESH_TOKEN")
    if not (cid and csec and rtok):
        return None, None
    creds = Credentials(
        token=None,
        refresh_token=rtok,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=cid,
        client_secret=csec,
        scopes=[
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube.readonly",
            "https://www.googleapis.com/auth/yt-analytics.readonly",
        ],
    )
    return build("youtube", "v3", credentials=creds), build("youtubeAnalytics", "v2", credentials=creds)


def analyze_recent_performance(state):
    _, yta = get_youtube_clients()
    if not yta or not state.get("videos"):
        return state
    end = datetime.now(timezone.utc).date().isoformat()
    start = (datetime.now(timezone.utc).date() - timedelta(days=14)).isoformat()
    try:
        res = yta.reports().query(
            ids="channel==MINE",
            startDate=start,
            endDate=end,
            metrics="views,averageViewPercentage,estimatedMinutesWatched",
            dimensions="video",
            sort="-views",
            maxResults=15,
        ).execute()
        metrics_map = {r[0]: {"views": r[1], "avp": r[2], "mins": r[3]} for r in res.get("rows", [])}
        winners, weak = [], []
        for v in state["videos"]:
            vid = v.get("video_id")
            if vid in metrics_map:
                v["metrics"] = metrics_map[vid]
                if metrics_map[vid]["avp"] >= 70:
                    winners.append(v.get("hook_style", "unknown"))
                elif metrics_map[vid]["avp"] < 50:
                    weak.append(v.get("hook_style", "unknown"))
        state["analytics_insights"] = {
            "winning_hook_patterns": list(set(winners)),
            "weak_hook_patterns": list(set(weak)),
            "last_checked": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        print(f"[analytics] skipped: {e}")
    return state


def generate_script(state):
    custom_path = ROOT / "state" / "approved_script.json"
    if custom_path.exists():
        data = json.loads(custom_path.read_text(encoding="utf-8"))
        print("[script] using approved_script.json")
        # Merge any missing v2 Vox scene fields from DEFAULT_SCRIPT
        merged = {**DEFAULT_SCRIPT, **data}
        return merged

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return DEFAULT_SCRIPT

    used = state.get("posted_topics", [])
    insights = state.get("analytics_insights", {})
    prompt = f"""You write viral 45-55 second Vox-style YouTube Shorts scripts for "Margin Math" — a global English educational channel breaking down unit economics and hidden business math.

STRICT RULES:
- Informational case studies ONLY. NO personal financial, investment, medical, or legal advice.
- Never repeat any of these used topics: {used}
- Winning hook styles so far: {insights.get('winning_hook_patterns', [])}
- Weak hook styles to avoid: {insights.get('weak_hook_patterns', [])}
- First sentence MUST be a punchy pattern-interrupt hook under 16 words.
- Target 110-135 spoken words total.
- Return ONLY valid JSON with these exact keys:
  topic (str), hook_style (str), title (str, max 75 chars, include #Shorts),
  description (str, include brief educational disclaimer & hashtags),
  tags (list of 6 strings),
  hook_big (str, 1 short stat/number like "$3.50"),
  hook_small (str, max 24 chars),
  evidence_headline (str, 1 crisp sentence),
  evidence_highlight (str, exact substring inside evidence_headline),
  evidence_source (str, max 34 chars),
  card_left_label (str), card_left_value (str),
  card_right_label (str), card_right_value (str),
  chart_title (str, max 24 chars), chart_subtitle (str, max 42 chars),
  chart_labels (list of 4 short labels), chart_values (list of 4 numbers in USD),
  takeaway_big (str, 1 uppercase word like "RETENTION"),
  takeaway_sub (str, 1 punchy sentence),
  cta_sub (str, max 42 chars),
  voiceover (str)."""

    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
    raw = re.sub(r"^```json\s*|\s*```$", "", resp.text.strip())
    return {**DEFAULT_SCRIPT, **json.loads(raw)}


def safety_check(script, state):
    text = f"{script['title']} {script['voiceover']}".lower()
    for phrase in BANNED_PHRASES:
        if phrase in text:
            raise ValueError(f"Safety gate blocked banned phrase: {phrase}")
    words = len(script["voiceover"].split())
    if words < 60 or words > 180:
        raise ValueError(f"Voiceover word count out of range: {words}")
    print(f"[safety] PASSED ({words} words)")


def get_duration(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        text=True,
    ).strip()
    return float(out)


async def generate_voice_and_words(text, mp3_path):
    for voice in ["en-US-ChristopherNeural", "en-US-GuyNeural", "en-US-AriaNeural"]:
        try:
            comm = edge_tts.Communicate(text, voice, rate="+6%", boundary="WordBoundary")
            words = []
            with open(mp3_path, "wb") as f:
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        start = chunk["offset"] / 10_000_000
                        dur = chunk["duration"] / 10_000_000
                        words.append({"text": chunk["text"], "start": start, "end": start + dur})
            if words and mp3_path.stat().st_size > 1000:
                print(f"[tts] edge-tts succeeded with {voice}")
                return words
        except Exception as e:
            print(f"[tts] edge-tts {voice} failed: {e}")

    print("[tts] Falling back to gTTS")
    from gtts import gTTS
    gTTS(text=text, lang="en", tld="com").save(str(mp3_path))
    dur = get_duration(mp3_path)
    toks = text.split()
    total_chars = max(sum(len(t) for t in toks), 1)
    words = []
    t = 0.0
    for tok in toks:
        w_dur = dur * (len(tok) / total_chars)
        words.append({"text": tok, "start": round(t, 3), "end": round(t + w_dur, 3)})
        t += w_dur
    return words


def render_remotion(props, raw_mp4):
    props_path = OUT_DIR / "props.json"
    props_path.write_text(json.dumps(props), encoding="utf-8")
    subprocess.check_call(
        [
            "npx", "remotion", "render", "src/index.ts", "MarginMathShort",
            str(raw_mp4.resolve()),
            f"--props={props_path.resolve()}",
            "--concurrency=2",
        ],
        cwd=str(ROOT / "remotion"),
    )


def upload_to_youtube(script, out_mp4, mode):
    yt, _ = get_youtube_clients()
    if not yt:
        print("[upload] Missing YouTube OAuth secrets — skipping upload.")
        return None
    body = {
        "snippet": {
            "title": script["title"][:100],
            "description": script["description"],
            "tags": script.get("tags", []),
            "categoryId": "27",
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": {
            "privacyStatus": mode,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(out_mp4), chunksize=-1, resumable=True, mimetype="video/mp4")
    res = yt.videos().insert(part="snippet,status", body=body, media_body=media).execute()
    vid_id = res["id"]
    print(f"[upload] Uploaded https://youtube.com/shorts/{vid_id} ({mode})")
    return vid_id


def main():
    state = load_state()
    state = analyze_recent_performance(state)

    script = generate_script(state)
    safety_check(script, state)

    voice_mp3 = OUT_DIR / "voice.mp3"
    mixed_m4a = OUT_DIR / "mixed_audio.m4a"
    raw_mp4 = OUT_DIR / "short_raw.mp4"
    out_mp4 = OUT_DIR / "short.mp4"

    words = asyncio.run(generate_voice_and_words(script["voiceover"], voice_mp3))
    dur = get_duration(voice_mp3)
    total_frames = max(300, int((dur + 0.6) * 30))

    mix_voice_and_sfx(voice_mp3, OUT_DIR / "sfx", mixed_m4a, dur)

    theme_idx = len(state.get("videos", [])) % 6
    props = {
        "durationInFrames": total_frames,
        "themeIndex": theme_idx,
        "topic": script["topic"],
        "hookBig": script["hook_big"],
        "hookSmall": script["hook_small"],
        "evidenceHeadline": script["evidence_headline"],
        "evidenceHighlight": script["evidence_highlight"],
        "evidenceSource": script["evidence_source"],
        "cardLeftLabel": script["card_left_label"],
        "cardLeftValue": script["card_left_value"],
        "cardRightLabel": script["card_right_label"],
        "cardRightValue": script["card_right_value"],
        "chartTitle": script["chart_title"],
        "chartSubtitle": script["chart_subtitle"],
        "chartLabels": script["chart_labels"],
        "chartValues": script["chart_values"],
        "takeawayBig": script["takeaway_big"],
        "takeawaySub": script["takeaway_sub"],
        "ctaSub": script["cta_sub"],
        "words": words,
    }

    render_remotion(props, raw_mp4)

    # Mux crisp stereo SFX + voiceover into final MP4
    subprocess.check_call([
        "ffmpeg", "-y", "-i", str(raw_mp4), "-i", str(mixed_m4a),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out_mp4),
    ])

    (OUT_DIR / "metadata.json").write_text(json.dumps(script, indent=2), encoding="utf-8")

    dry_run = os.getenv("DRY_RUN", "false").lower() == "true"
    mode = os.getenv("UPLOAD_MODE", "private")

    if dry_run:
        print("[done] DRY_RUN=true — Remotion Vox v2 video rendered as artifact, NOT uploaded.")
    else:
        vid_id = upload_to_youtube(script, out_mp4, mode)
        if vid_id:
            state.setdefault("posted_topics", []).append(script["topic"])
            state.setdefault("videos", []).append({
                "video_id": vid_id,
                "topic": script["topic"],
                "title": script["title"],
                "hook_style": script.get("hook_style", "unknown"),
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
                "privacy": mode,
            })

    save_state(state)


if __name__ == "__main__":
    main()
