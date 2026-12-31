"""Kokoro TTS behind a `text -> wav` seam.

Two things make this sound human rather than robotic, exactly as the design
specifies:

**Voice blend.** The narrator is not a stock voice but a weight-normalized
element-wise average of two voices' `(510, 1, 256)` style arrays, yielding one
custom timbre. `blend` and `voice` are mutually exclusive, and every voice name
is validated against the model at load time so a typo fails loud rather than
silently falling back to a default.

**Per-sentence prosody.** A calm base rate (Kokoro drones below 0.85 and rushes
above 1.15) plus an inter-sentence pause that lengthens after `?` and `!`. Each
sentence may override its own speed and trailing pause, so an author can slow a
key line or hold a beat -- which is what lets a rhyme land.
"""

from __future__ import annotations

import re
import wave
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

MODELS = Path.home() / ".soul-gen" / "models"
MODEL_PATH = MODELS / "kokoro-v1.0.onnx"
VOICES_PATH = MODELS / "voices-v1.0.bin"

SPEED_MIN, SPEED_MAX = 0.85, 1.15
PAUSE_MIN, PAUSE_MAX = 0.0, 3.0
SAMPLE_RATE = 24000

# Loudness targets. -20 dBFS RMS is a conventional speech level; the ceiling
# leaves headroom so the mux cannot clip.
TARGET_RMS = 0.10      # ~ -20 dBFS
PEAK_CEILING = 0.95


class TtsError(RuntimeError):
    pass


# Named deliveries. Kokoro exposes no emotion dial, but rate is a strong proxy
# for energy -- an excited line is faster and lands harder, a gentle one slower.
# Naming them keeps a story file readable and keeps every line from defaulting
# to the same flat middle, which is what makes a whole narration sound dull.
DELIVERY: dict[str, float] = {
    "excited": 1.12,   # near the top of Kokoro's usable range
    "bright":  1.04,   # the default for a children's line
    "neutral": 1.00,
    "gentle":  0.94,
    "slow":    0.88,   # Kokoro drones below 0.85
}


@dataclass
class Sentence:
    """One spoken sentence with optional prosody overrides."""
    text: str
    speed: float | None = None
    pause_after: float | None = None
    delivery: str | None = None

    def rate(self, base: float) -> float:
        """Resolve to a speed: an explicit speed wins, then a named delivery,
        then the config base. A delivery *scales* the base so a theme can still
        run globally faster or slower."""
        if self.speed is not None:
            return self.speed
        if self.delivery:
            if self.delivery not in DELIVERY:
                raise TtsError(
                    f"unknown delivery {self.delivery!r}; "
                    f"choose from {sorted(DELIVERY)}"
                )
            return base * DELIVERY[self.delivery]
        return base


@dataclass
class VoiceConfig:
    """Either `blend` or `voice`, never both."""
    blend: list[tuple[str, float]] | None = None
    voice: str | None = None
    speed: float = 0.90
    pause: float = 0.5
    lang: str = "en-us"

    def __post_init__(self):
        if self.blend and self.voice:
            raise TtsError("tts config takes either `blend` or `voice`, never both")
        if not self.blend and not self.voice:
            raise TtsError("tts config needs one of `blend` or `voice`")
        if not (SPEED_MIN <= self.speed <= SPEED_MAX):
            raise TtsError(f"speed {self.speed} outside [{SPEED_MIN}, {SPEED_MAX}]")


# Decimal-aware: must not split "3.5 billion" into two sentences.
_SENT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(])")


def split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SENT_RE.split(text.strip()) if p.strip()]
    return parts or ([text.strip()] if text.strip() else [])


class KokoroNarrator:
    """The `text -> wav` seam. Swapping the engine changes nothing downstream."""

    def __init__(self, cfg: VoiceConfig):
        from kokoro_onnx import Kokoro  # imported late: heavy, and optional

        if not MODEL_PATH.exists() or not VOICES_PATH.exists():
            raise TtsError(
                f"Kokoro model files missing under {MODELS}. Download "
                f"kokoro-v1.0.onnx and voices-v1.0.bin."
            )
        self.cfg = cfg
        self.k = Kokoro(str(MODEL_PATH), str(VOICES_PATH))
        self.style = self._resolve_style()

    def available_voices(self) -> list[str]:
        return sorted(self.k.get_voices())

    def _resolve_style(self) -> np.ndarray | str:
        """Blend voices into one custom timbre, or validate a single name."""
        names = self.available_voices()

        if self.cfg.voice:
            if self.cfg.voice not in names:
                raise TtsError(
                    f"unknown voice {self.cfg.voice!r}; available: {names[:12]}..."
                )
            return self.cfg.voice

        assert self.cfg.blend
        total = sum(w for _, w in self.cfg.blend)
        if total <= 0:
            raise TtsError("blend weights must sum to a positive number")

        acc: np.ndarray | None = None
        for name, weight in self.cfg.blend:
            if name not in names:
                raise TtsError(
                    f"unknown voice {name!r} in blend; available: {names[:12]}..."
                )
            arr = np.asarray(self.k.get_voice_style(name), dtype=np.float32)
            contrib = arr * (weight / total)
            acc = contrib if acc is None else acc + contrib
        assert acc is not None
        return acc

    def say(self, sentences: list[Sentence]) -> tuple[np.ndarray, list[tuple[float, float]]]:
        """Render sentences to one waveform. Returns (samples, per-sentence spans)."""
        chunks: list[np.ndarray] = []
        spans: list[tuple[float, float]] = []
        t = 0.0

        for i, s in enumerate(sentences):
            speed = max(SPEED_MIN, min(SPEED_MAX, s.rate(self.cfg.speed)))

            samples, sr = self.k.create(
                s.text, voice=self.style, speed=speed, lang=self.cfg.lang
            )
            samples = np.asarray(samples, dtype=np.float32)
            dur = len(samples) / sr
            spans.append((t, t + dur))
            chunks.append(samples)
            t += dur

            if i < len(sentences) - 1:
                pause = s.pause_after
                if pause is None:
                    # a question or an exclamation earns a longer beat
                    pause = self.cfg.pause * (1.6 if s.text.rstrip().endswith(("?", "!")) else 1.0)
                pause = max(PAUSE_MIN, min(PAUSE_MAX, pause))
                chunks.append(np.zeros(int(pause * sr), dtype=np.float32))
                t += pause

        return (np.concatenate(chunks) if chunks else np.zeros(0, np.float32)), spans

    def to_wav(self, sentences: list[Sentence], out: Path) -> tuple[float, list[tuple[float, float]]]:
        audio, spans = self.say(sentences)

        # Peak-normalizing alone leaves narration quiet: one loud consonant
        # sets the peak and the whole read sits far below it. Bring the RMS up
        # to a broadcast-ish level first, then peak-limit for headroom -- a
        # video nobody can hear reads as "no voice at all".
        if audio.size:
            voiced = audio[np.abs(audio) > 1e-3]
            rms = float(np.sqrt((voiced ** 2).mean())) if voiced.size else 0.0
            if rms > 0:
                audio = audio * (TARGET_RMS / rms)
            peak = float(np.max(np.abs(audio)))
            if peak > PEAK_CEILING:
                audio = audio * (PEAK_CEILING / peak)
        pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)

        out.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(out), "w") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SAMPLE_RATE)
            w.writeframes(pcm.tobytes())
        return len(audio) / SAMPLE_RATE, spans
