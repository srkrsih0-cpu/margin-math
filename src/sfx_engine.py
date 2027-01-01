import subprocess
import wave
from pathlib import Path
import numpy as np

SR = 44100


def _write_stereo_wav(path: Path, left: np.ndarray, right: np.ndarray):
    stereo = np.stack([np.clip(left, -1, 1), np.clip(right, -1, 1)], axis=1)
    pcm = (stereo * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def generate_sfx_pack(sfx_dir: Path, total_duration: float):
    sfx_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)

    # 1. Stereo 3D Whoosh (L -> R sweep)
    t = np.linspace(0, 0.42, int(SR * 0.42), endpoint=False)
    noise = rng.normal(0, 1, len(t))
    # Smooth simple moving average sweep envelope
    env = np.sin(np.pi * t / t[-1]) ** 1.6
    # Low-pass via rolling window
    k = 18
    filtered = np.convolve(noise, np.ones(k) / k, mode="same") * env * 0.55
    pan = np.linspace(0.15, 0.95, len(t))
    _write_stereo_wav(sfx_dir / "whoosh.wav", filtered * (1.0 - pan), filtered * pan)

    # 2. Paper Rip (crisp textured burst)
    t = np.linspace(0, 0.34, int(SR * 0.34), endpoint=False)
    raw = rng.normal(0, 1, len(t))
    diff = np.diff(raw, prepend=raw[0])
    crackle = np.where(rng.random(len(t)) > 0.65, diff, diff * 0.25)
    env = np.exp(-t * 8.5) * (1 - np.exp(-t * 90))
    sig = crackle * env * 0.62
    _write_stereo_wav(sfx_dir / "paper_rip.wav", sig * 0.9, sig * 0.72)

    # 3. Marker Highlighter Sweep (soft rhythmic brush)
    t = np.linspace(0, 0.52, int(SR * 0.52), endpoint=False)
    noise = rng.normal(0, 1, len(t))
    w = 9
    band = np.convolve(noise, np.ones(w) / w, mode="same") - np.convolve(noise, np.ones(45) / 45, mode="same")
    env = (np.sin(np.pi * t / t[-1]) ** 0.7) * (0.7 + 0.3 * np.sin(2 * np.pi * 14 * t))
    pan = np.linspace(0.25, 0.85, len(t))
    sig = band * env * 0.5
    _write_stereo_wav(sfx_dir / "marker.wav", sig * (1 - pan * 0.7), sig * (0.3 + pan * 0.7))

    # 4. Card / Bar Pop (punchy pitch drop)
    t = np.linspace(0, 0.14, int(SR * 0.14), endpoint=False)
    freq = 620 * np.exp(-t * 28) + 95
    phase = 2 * np.pi * np.cumsum(freq) / SR
    env = np.exp(-t * 26)
    sig = np.sin(phase) * env * 0.58
    _write_stereo_wav(sfx_dir / "pop.wav", sig * 0.95, sig * 0.85)

    # 5. Sub-bass Hero Stamp (cinematic thump + snap)
    t = np.linspace(0, 0.38, int(SR * 0.38), endpoint=False)
    f = 135 * np.exp(-t * 16) + 38
    thump = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9.5) * 0.72
    click = rng.normal(0, 1, len(t)) * np.exp(-t * 140) * 0.32
    sig = thump + click
    _write_stereo_wav(sfx_dir / "stamp.wav", sig, sig)

    # 6. Profit / Verified Ding (harmonic chime, stereo spread)
    t = np.linspace(0, 0.95, int(SR * 0.95), endpoint=False)
    c1 = np.sin(2 * np.pi * 880 * t) * np.exp(-t * 5.2)
    c2 = np.sin(2 * np.pi * 1318.5 * t) * np.exp(-t * 6.5) * 0.6
    c3 = np.sin(2 * np.pi * 1760 * t) * np.exp(-t * 8.0) * 0.35
    sig_l = (c1 + c2 * 0.8 + c3) * 0.28
    sig_r = (c1 * 0.85 + c2 + c3 * 0.9) * 0.28
    _write_stereo_wav(sfx_dir / "cash_ding.wav", sig_l, sig_r)

    # 7. Subtle Wide Ambient Editorial Pulse Bed (faint room warmth + low pulse)
    n = max(int(SR * (total_duration + 0.8)), SR)
    t = np.linspace(0, total_duration + 0.8, n, endpoint=False)
    pad_l = (np.sin(2 * np.pi * 110 * t) * 0.28 + np.sin(2 * np.pi * 164.81 * t) * 0.16) * (0.65 + 0.35 * np.sin(2 * np.pi * 0.5 * t))
    pad_r = (np.sin(2 * np.pi * 110.4 * t) * 0.28 + np.sin(2 * np.pi * 165.2 * t) * 0.16) * (0.65 + 0.35 * np.cos(2 * np.pi * 0.5 * t))
    grain = rng.normal(0, 0.015, n)
    _write_stereo_wav(sfx_dir / "ambient_bed.wav", (pad_l + grain) * 0.11, (pad_r + grain) * 0.11)


def mix_voice_and_sfx(voice_mp3: Path, sfx_dir: Path, out_m4a: Path, total_duration: float):
    generate_sfx_pack(sfx_dir, total_duration)

    # Scene cue timestamps aligned to VoxShort.tsx percentages
    cues = [
        ("stamp.wav", 0.05, 0.85),
        ("pop.wav", 0.45, 0.45),
        ("whoosh.wav", total_duration * 0.14 - 0.12, 0.65),
        ("paper_rip.wav", total_duration * 0.14, 0.72),
        ("marker.wav", total_duration * 0.19, 0.55),
        ("whoosh.wav", total_duration * 0.30 - 0.10, 0.65),
        ("pop.wav", total_duration * 0.31, 0.55),
        ("pop.wav", total_duration * 0.36, 0.55),
        ("marker.wav", total_duration * 0.40, 0.48),
        ("whoosh.wav", total_duration * 0.48 - 0.10, 0.65),
        ("pop.wav", total_duration * 0.50, 0.45),
        ("pop.wav", total_duration * 0.53, 0.45),
        ("pop.wav", total_duration * 0.56, 0.45),
        ("cash_ding.wav", total_duration * 0.61, 0.65),
        ("whoosh.wav", total_duration * 0.72 - 0.10, 0.65),
        ("stamp.wav", total_duration * 0.73, 0.75),
        ("marker.wav", total_duration * 0.77, 0.45),
        ("whoosh.wav", total_duration * 0.88 - 0.10, 0.65),
        ("cash_ding.wav", total_duration * 0.89, 0.60),
    ]

    cmd = ["ffmpeg", "-y", "-i", str(voice_mp3), "-i", str(sfx_dir / "ambient_bed.wav")]
    for fname, _, _ in cues:
        cmd.extend(["-i", str(sfx_dir / fname)])

    filters = [
        "[0:a]aformat=channel_layouts=stereo:sample_rates=44100,highpass=f=80,loudnorm=I=-14:TP=-1.5:LRA=11[vo]",
        "[1:a]aformat=channel_layouts=stereo:sample_rates=44100,volume=0.35[bed]",
    ]
    mix_labels = ["[vo]", "[bed]"]
    for idx, (_, sec, vol) in enumerate(cues, start=2):
        ms = max(0, int(sec * 1000))
        lbl = f"[s{idx}]"
        filters.append(f"[{idx}:a]volume={vol:.2f},adelay={ms}|{ms}{lbl}")
        mix_labels.append(lbl)

    total_inputs = len(mix_labels)
    filters.append(f"{''.join(mix_labels)}amix=inputs={total_inputs}:duration=first:dropout_transition=2,alimiter=limit=0.95[out]")

    cmd.extend([
        "-filter_complex", ";".join(filters),
        "-map", "[out]",
        "-c:a", "aac", "-b:a", "192k",
        str(out_m4a),
    ])
    subprocess.check_call(cmd)
