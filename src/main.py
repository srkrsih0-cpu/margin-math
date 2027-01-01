import asyncio
import json
import os
import random
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import edge_tts
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import requests
from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT = Path(".")
STATE_PATH = ROOT / "state" / "channel_state.json"
OUT_DIR = ROOT / "output"
OUT_DIR.mkdir(parents=True, exist_ok=True)

PALETTES = [
    {"bg": "#0B1020", "accent": "#22D3EE", "bar2": "#F59E0B", "text": "#F8FAFC"},
    {"bg": "#111827", "accent": "#34D399", "bar2": "#F87171", "text": "#F9FAFB"},
    {"bg": "#0F0E17", "accent": "#FF8906", "bar2": "#E53170", "text": "#FFFFFE"},
    {"bg": "#0A192F", "accent": "#64FFDA", "bar2": "#FFD166", "text": "#E6F1FF"},
]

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
    "search_queries": ["supermarket shopping", "hot dog food", "warehouse store", "cash register money"],
    "chart_title": "Costco's $1.50 Combo Math (Est.)",
    "chart_subtitle": "Why losing ~$0.50 can make millions",
    "chart_labels": ["Combo\nPrice", "Est. Unit\nCost", "Food\nMargin", "Yearly\nMember Fee"],
    "chart_values": [1.50, 2.00, -0.50, 65.00],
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
    yt = build("youtube", "v3", credentials=creds)
    yta = build("youtubeAnalytics", "v2", credentials=creds)
    return yt, yta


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
        rows = res.get("rows", [])
        metrics_map = {r[0]: {"views": r[1], "avp": r[2], "mins": r[3]} for r in rows}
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
        return data

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("[script] GEMINI_API_KEY missing; using default Costco breakdown")
        return DEFAULT_SCRIPT

    used = state.get("posted_topics", [])
    insights = state.get("analytics_insights", {})
    prompt = f"""You write viral 45-55 second YouTube Shorts scripts for "Margin Math" — a global English educational channel breaking down unit economics and hidden business math.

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
  tags (list of 6 strings), search_queries (list of 4 simple 2-word stock video queries),
  chart_title (str, max 36 chars), chart_subtitle (str, max 46 chars),
  chart_labels (list of 4 short labels), chart_values (list of 4 numbers in USD),
  voiceover (str)."""

    client = genai.Client(api_key=api_key)
    resp = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
    raw = resp.text.strip()
    raw = re.sub(r"^```json\s*|\s*```$", "", raw)
    return json.loads(raw)


def safety_check(script, state):
    text = f"{script['title']} {script['voiceover']}".lower()
    for phrase in BANNED_PHRASES:
        if phrase in text:
            raise ValueError(f"Safety gate blocked banned phrase: {phrase}")
    if script["topic"] in state.get("posted_topics", []):
        print(f"[safety] Warning: topic already used: {script['topic']}")
    words = len(script["voiceover"].split())
    if words < 60 or words > 180:
        raise ValueError(f"Voiceover word count out of range: {words}")
    print(f"[safety] PASSED ({words} words)")


def render_chart(script, palette, out_png):
    fig, ax = plt.subplots(figsize=(6, 10.66), dpi=180)
    fig.patch.set_facecolor(palette["bg"])
    ax.set_facecolor(palette["bg"])

    labels = script["chart_labels"]
    values = [float(v) for v in script["chart_values"]]
    colors = [palette["bar2"] if v < 0 else palette["accent"] for v in values]

    bars = ax.bar(labels, values, color=colors, width=0.58, edgecolor="none")
    ax.axhline(0, color="#475569", linewidth=1.2)
    ax.tick_params(colors=palette["text"], labelsize=12)
    for spine in ["top", "right", "left"]:
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color("#475569")
    ax.yaxis.grid(True, color="#1E293B", linestyle="--", alpha=0.6)
    ax.set_axisbelow(True)

    span = max(abs(max(values)), abs(min(values)), 1.0)
    for bar, val in zip(bars, values):
        y = val + (0.04 * span if val >= 0 else -0.07 * span)
        label = f"-${abs(val):,.2f}" if val < 0 else f"${val:,.2f}"
        ax.text(bar.get_x() + bar.get_width() / 2, y, label,
                ha="center", va="bottom" if val >= 0 else "top",
                color=palette["text"], fontsize=13, fontweight="bold")

    fig.text(0.5, 0.91, "MARGIN MATH", ha="center", color=palette["accent"], fontsize=14, fontweight="bold")
    fig.text(0.5, 0.85, script["chart_title"], ha="center", color=palette["text"], fontsize=18, fontweight="bold", wrap=True)
    fig.text(0.5, 0.80, script.get("chart_subtitle", ""), ha="center", color="#94A3B8", fontsize=12)
    fig.text(0.5, 0.06, "Estimated figures · Educational purposes only", ha="center", color="#64748B", fontsize=10)

    plt.subplots_adjust(left=0.14, right=0.92, top=0.72, bottom=0.22)
    plt.savefig(out_png, facecolor=palette["bg"])
    plt.close(fig)


def fetch_pixabay_clip(query, api_key, dest):
    if not api_key:
        return False
    try:
        r = requests.get(
            "https://pixabay.com/api/videos/",
            params={"key": api_key, "q": query, "per_page": 5, "safesearch": "true"},
            timeout=20,
        )
        hits = r.json().get("hits", [])
        if not hits:
            return False
        hit = random.choice(hits[:3])
        vids = hit.get("videos", {})
        url = (vids.get("medium") or vids.get("small") or {}).get("url")
        if not url:
            return False
        data = requests.get(url, timeout=60).content
        dest.write_bytes(data)
        return True
    except Exception as e:
        print(f"[pixabay] {query} failed: {e}")
        return False


def format_ass_time(sec):
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _write_ass_from_words(words, ass_path):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Default,DejaVu Sans,68,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,5,2,2,80,80,260,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    lines = [header]
    chunk_size = 3
    for i in range(0, len(words), chunk_size):
        grp = words[i:i + chunk_size]
        if not grp:
            continue
        for j, (w, st, en) in enumerate(grp):
            end = grp[j + 1][1] if j + 1 < len(grp) else en + 0.12
            styled = []
            for k, (tw, _, _) in enumerate(grp):
                if k == j:
                    styled.append(r"{\c&H0022E6FF&}" + tw.upper() + r"{\c&H00FFFFFF&}")
                else:
                    styled.append(tw.upper())
            lines.append(f"Dialogue: 0,{format_ass_time(st)},{format_ass_time(end)},Default,,0,0,0,,{' '.join(styled)}\n")
    ass_path.write_text("".join(lines), encoding="utf-8")


async def generate_voice_and_subs(text, mp3_path, ass_path):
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
                        words.append((chunk["text"], start, start + dur))
            if words and mp3_path.stat().st_size > 1000:
                print(f"[tts] edge-tts succeeded with {voice}")
                _write_ass_from_words(words, ass_path)
                return
        except Exception as e:
            print(f"[tts] edge-tts {voice} failed: {e}")

    print("[tts] Falling back to gTTS (reliable cloud fallback)")
    from gtts import gTTS
    gTTS(text=text, lang="en", tld="com").save(str(mp3_path))
    dur = get_duration(mp3_path)
    toks = text.split()
    total_chars = max(sum(len(t) for t in toks), 1)
    words = []
    t = 0.0
    for tok in toks:
        w_dur = dur * (len(tok) / total_chars)
        words.append((tok, t, t + w_dur))
        t += w_dur
    _write_ass_from_words(words, ass_path)


def get_duration(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        text=True,
    ).strip()
    return float(out)


def build_video(script, voice_mp3, ass_path, chart_png, out_mp4):
    dur = get_duration(voice_mp3)
    pix_key = os.getenv("PIXABAY_API_KEY", "")
    clips = []
    for idx, q in enumerate(script.get("search_queries", [])[:3]):
        dest = OUT_DIR / f"broll_{idx}.mp4"
        if fetch_pixabay_clip(q, pix_key, dest):
            clips.append(dest)

    # Create animated chart clip (~55% of video, or 100% if no b-roll available)
    chart_dur = dur if not clips else max(dur * 0.45, 10.0)
    seg_files = []

    if clips:
        each = (dur - chart_dur) / len(clips)
        for idx, c in enumerate(clips):
            seg = OUT_DIR / f"seg_{idx}.mp4"
            subprocess.check_call([
                "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(c),
                "-t", f"{each:.2f}",
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=brightness=-0.12:contrast=1.08,fps=30",
                "-an", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(seg)
            ])
            seg_files.append(seg)

    chart_seg = OUT_DIR / "seg_chart.mp4"
    frames = max(int(chart_dur * 30), 30)
    subprocess.check_call([
        "ffmpeg", "-y", "-loop", "1", "-i", str(chart_png),
        "-t", f"{chart_dur:.2f}",
        "-vf", f"scale=1200:2133,zoompan=z='min(zoom+0.0005,1.08)':d={frames}:s=1080x1920:fps=30",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(chart_seg)
    ])
    seg_files.append(chart_seg)

    concat_txt = OUT_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.resolve()}'" for p in seg_files), encoding="utf-8")
    merged = OUT_DIR / "merged.mp4"
    subprocess.check_call([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-c", "copy", str(merged)
    ])

    ass_escaped = str(ass_path).replace("\\", "/").replace(":", "\\:")
    subprocess.check_call([
        "ffmpeg", "-y", "-i", str(merged), "-i", str(voice_mp3),
        "-vf", f"ass={ass_escaped}",
        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", str(out_mp4)
    ])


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
            "categoryId": "27", # Education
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

    palette = random.choice(PALETTES)
    chart_png = OUT_DIR / "chart.png"
    voice_mp3 = OUT_DIR / "voice.mp3"
    ass_path = OUT_DIR / "captions.ass"
    out_mp4 = OUT_DIR / "short.mp4"

    render_chart(script, palette, chart_png)
    asyncio.run(generate_voice_and_subs(script["voiceover"], voice_mp3, ass_path))
    build_video(script, voice_mp3, ass_path, chart_png, out_mp4)

    (OUT_DIR / "metadata.json").write_text(json.dumps(script, indent=2), encoding="utf-8")

    dry_run = os.getenv("DRY_RUN", "false").lower() == "true"
    mode = os.getenv("UPLOAD_MODE", "private")

    if dry_run:
        print("[done] DRY_RUN=true — video rendered as GitHub Actions artifact, NOT uploaded.")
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
