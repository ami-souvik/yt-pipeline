"""Generate clean royalty-free BGM loop and SFX WAV assets using stdlib only."""

from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BGM_DIR = ROOT / "assets" / "bgm"
SFX_DIR = ROOT / "assets" / "sfx"
SAMPLE_RATE = 44100


def _write_wav(path: Path, samples: list[float], sample_rate: int = SAMPLE_RATE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for s in samples:
            clamped = max(-1.0, min(1.0, s))
            frames.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(frames))


def generate_bgm(duration_sec: float = 20.0) -> Path:
    """Warm minimal marimba/pad editorial explainer loop."""
    n = int(SAMPLE_RATE * duration_sec)
    # Soft warm major-7th progression (C -> Am -> F -> G), 5s per chord.
    chords = [
        [261.63, 329.63, 392.00, 493.88],  # Cmaj7
        [220.00, 261.63, 329.63, 392.00],  # Am7
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [196.00, 246.94, 293.66, 392.00],  # G6
    ]
    samples = [0.0] * n
    chord_len = int(SAMPLE_RATE * 5.0)
    beat_len = int(SAMPLE_RATE * 0.5)

    for i in range(n):
        t = i / SAMPLE_RATE
        chord_idx = (i // chord_len) % len(chords)
        chord_pos = (i % chord_len) / chord_len
        chord = chords[chord_idx]

        # Smooth pad crossfade
        pad_env = math.sin(math.pi * chord_pos) ** 0.45
        pad = sum(math.sin(2.0 * math.pi * (f * 0.5) * t) for f in chord[:3]) / 3.0

        # Subtle plucked arpeggio pulse every 0.5s
        beat_idx = (i // beat_len) % len(chord)
        beat_t = (i % beat_len) / SAMPLE_RATE
        pluck_freq = chord[beat_idx]
        pluck_env = math.exp(-beat_t * 6.5)
        pluck = math.sin(2.0 * math.pi * pluck_freq * t) * pluck_env

        samples[i] = 0.22 * pad * pad_env + 0.16 * pluck

    out = BGM_DIR / "editorial_loop.wav"
    _write_wav(out, samples)
    return out


def generate_whoosh() -> Path:
    rng = random.Random(42)
    duration = 0.38
    n = int(SAMPLE_RATE * duration)
    samples = []
    lp = 0.0
    for i in range(n):
        p = i / n
        env = math.sin(math.pi * p) ** 1.8
        alpha = 0.04 + 0.35 * math.sin(math.pi * p)
        noise = rng.uniform(-1.0, 1.0)
        lp = lp + alpha * (noise - lp)
        samples.append(lp * env * 0.75)
    out = SFX_DIR / "whoosh.wav"
    _write_wav(out, samples)
    return out


def generate_pop() -> Path:
    duration = 0.14
    n = int(SAMPLE_RATE * duration)
    samples = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        freq = 220.0 + 420.0 * math.exp(-t * 38.0)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        env = math.exp(-t * 28.0)
        samples.append(math.sin(phase) * env * 0.65)
    out = SFX_DIR / "pop.wav"
    _write_wav(out, samples)
    return out


def generate_ding() -> Path:
    duration = 0.75
    n = int(SAMPLE_RATE * duration)
    samples = []
    for i in range(n):
        t = i / SAMPLE_RATE
        env = math.exp(-t * 4.8)
        tone = (
            0.65 * math.sin(2.0 * math.pi * 1046.5 * t)
            + 0.25 * math.sin(2.0 * math.pi * 2093.0 * t)
            + 0.10 * math.sin(2.0 * math.pi * 3136.0 * t)
        )
        samples.append(tone * env * 0.55)
    out = SFX_DIR / "ding.wav"
    _write_wav(out, samples)
    return out


def generate_typewriter() -> Path:
    rng = random.Random(7)
    duration = 0.09
    n = int(SAMPLE_RATE * duration)
    samples = []
    for i in range(n):
        t = i / SAMPLE_RATE
        click = math.exp(-t * 140.0) * rng.uniform(-1.0, 1.0)
        body = math.exp(-t * 70.0) * math.sin(2.0 * math.pi * 1800.0 * t)
        samples.append((0.6 * click + 0.4 * body) * 0.6)
    out = SFX_DIR / "typewriter.wav"
    _write_wav(out, samples)
    return out


def main() -> None:
    generated = [
        generate_bgm(),
        generate_whoosh(),
        generate_pop(),
        generate_ding(),
        generate_typewriter(),
    ]
    for p in generated:
        print(f"Generated {p.relative_to(ROOT)} ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
