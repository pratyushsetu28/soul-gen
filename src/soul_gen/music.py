"""A simple synthesized music bed.

Deliberately modest: a soft chord pad plus a light pulse, generated from the
same key and tempo as the vocal. It exists to sit *under* the voice and give
the rhyme a floor, not to be listened to.

Why generate rather than ship an audio file: a bed has to match whatever key
the vocal was auto-transposed into, and that key depends on the narrator's
measured pitch. A fixed loop would clash. Generating it also sidesteps the
licensing question entirely -- nothing here is sampled from anyone.

Everything is a plain sine/triangle stack with soft envelopes. It will not be
mistaken for a real arrangement, and it is not trying to be.
"""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

SR = 24000

# Scale degrees of a major triad and the common I-V-vi-IV progression that
# almost every nursery rhyme sits over.
_TRIAD = (0, 4, 7)
_PROGRESSION = (0, 7, 9, 5)   # I  V  vi  IV in semitones from the tonic


def _adsr(n: int, attack=0.05, decay=0.15, sustain=0.65, release=0.35) -> np.ndarray:
    """A gentle envelope. Slow attack keeps the pad from clicking under speech."""
    a, d, r = int(n * attack), int(n * decay), int(n * release)
    s = max(0, n - a - d - r)
    return np.concatenate([
        np.linspace(0, 1, a, endpoint=False) if a else np.array([]),
        np.linspace(1, sustain, d, endpoint=False) if d else np.array([]),
        np.full(s, sustain),
        np.linspace(sustain, 0, r) if r else np.array([]),
    ])[:n]


def _tone(freq: float, n: int, harmonics: int = 3) -> np.ndarray:
    """A soft tone: a few decaying harmonics, which reads warmer than a sine."""
    t = np.arange(n) / SR
    out = np.zeros(n)
    for h in range(1, harmonics + 1):
        out += np.sin(2 * np.pi * freq * h * t) / (h ** 2)
    return out / max(1e-9, np.abs(out).max())


def bed(
    duration: float,
    tonic_hz: float,
    bpm: float = 100.0,
    out: Path | None = None,
    level: float = 0.16,
    bars: float = 2.0,
) -> np.ndarray:
    """Generate `duration` seconds of accompaniment in the key of `tonic_hz`.

    `level` is deliberately low: a bed that competes with narration is worse
    than no bed, and speech intelligibility is the whole point of the video.
    """
    n = int(duration * SR)
    music = np.zeros(n)
    beat = 60.0 / bpm
    chord_len = beat * bars * 2          # one chord every two bars

    # --- chord pad -------------------------------------------------------
    i = 0
    step = 0
    while i < n:
        root = tonic_hz * 2 ** (_PROGRESSION[step % len(_PROGRESSION)] / 12)
        seg = min(int(chord_len * SR), n - i)
        env = _adsr(seg, attack=0.18, release=0.30)
        for interval in _TRIAD:
            f = root * 2 ** (interval / 12)
            music[i:i + seg] += _tone(f / 2, seg, harmonics=4) * env * 0.30
        i += seg
        step += 1

    # --- a light pulse on the beat, so there is something to bounce to ---
    click = int(beat * SR)
    plen = int(0.09 * SR)
    for b in range(int(duration / beat)):
        p = b * click
        if p + plen >= n:
            break
        f = tonic_hz * (2 if b % 4 == 0 else 1)   # accent the downbeat
        music[p:p + plen] += _tone(f * 2, plen, harmonics=2) * _adsr(
            plen, attack=0.01, decay=0.3, sustain=0.2, release=0.6
        ) * (0.16 if b % 4 == 0 else 0.09)

    peak = float(np.abs(music).max()) or 1.0
    music = music / peak * level

    if out is not None:
        _write(out, music)
    return music


def under(
    voice_wav: Path,
    out_wav: Path,
    tonic_hz: float,
    bpm: float = 100.0,
    level: float = 0.16,
    lead_in: float = 0.0,
) -> float:
    """Mix a generated bed under an existing vocal track."""
    voice, sr = _read(voice_wav)
    if sr != SR:
        # resample by index -- adequate for a mix bus, and dependency-free
        idx = np.clip((np.arange(int(len(voice) * SR / sr)) * sr / SR).astype(int),
                      0, len(voice) - 1)
        voice = voice[idx]

    pad = int(lead_in * SR)
    total = pad + len(voice)
    mix = np.zeros(total)
    mix[pad:] = voice
    mix += bed(total / SR, tonic_hz, bpm, level=level)

    peak = float(np.abs(mix).max()) or 1.0
    if peak > 0.95:
        mix = mix / peak * 0.95
    _write(out_wav, mix)
    return total / SR


def _read(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path)) as w:
        sr, n = w.getframerate(), w.getnframes()
        raw = np.frombuffer(w.readframes(n), dtype=np.int16)
        if w.getnchannels() == 2:
            raw = raw.reshape(-1, 2).mean(axis=1)
    return raw.astype(np.float64) / 32768.0, sr


def _write(path: Path, audio: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
