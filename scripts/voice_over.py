"""Add narration to an existing video.

The pipeline's other path builds a video from a story file. This one is the
inverse: the video already exists (authored elsewhere), and only the voice is
missing. It synthesizes narration timed to the video's own beats and muxes it
in, leaving the picture untouched.

Timing model: cues play CONTINUOUSLY, back to back. Each starts at its authored
beat *or* when the previous cue finishes, whichever is later -- so a cue that
runs long pushes the next one instead of playing underneath it. Overlapping two
narration tracks is never right; a listener hears two voices at once, which is
worse than drifting off the picture by a second.

The consequence is honest drift: if the script is longer than the video, the
voice falls behind the visuals and the run report says by how much. Fixing that
is an editorial decision (cut words, or lengthen the picture), not something
this module should paper over.
"""

from __future__ import annotations

import subprocess
import sys
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.soul_gen.tts_kokoro import (  # noqa: E402
    SAMPLE_RATE, KokoroNarrator, Sentence, VoiceConfig, split_sentences,
)

TARGET_LUFS = -16          # what streaming platforms normalise to
DUCK_HEADROOM = 0.95


@dataclass
class Cue:
    """One spoken block, pinned to a moment in the finished video."""
    at: float
    text: str
    delivery: str | None = None


def video_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def synth(cues: list[Cue], cfg: VoiceConfig, total: float,
          out_wav: Path, gap: float = 0.18) -> list[tuple[float, float, str]]:
    """Lay each cue into a silent bed at its own start time.

    Sentences within a cue run consecutively; the cue as a whole starts exactly
    where the picture says it should.
    """
    narrator = KokoroNarrator(cfg)
    rendered = []
    for cue in cues:
        sentences = [
            Sentence(text=s, delivery=cue.delivery)
            for s in split_sentences(cue.text)
        ]
        audio, _ = narrator.say(sentences)
        rendered.append((cue, audio))

    # Lay the cues end to end. A cue begins at its beat, or when the previous
    # one finishes -- whichever is later. Two narration tracks playing at once
    # is never the right answer.
    starts, cursor = [], 0.0
    for cue, audio in rendered:
        start = max(cue.at, cursor)
        starts.append(start)
        cursor = start + len(audio) / SAMPLE_RATE + gap

    span = max(total, cursor) + 0.5
    bed = np.zeros(int(span * SAMPLE_RATE), dtype=np.float32)
    placed: list[tuple[float, float, str]] = []
    for (cue, audio), start in zip(rendered, starts):
        i = int(start * SAMPLE_RATE)
        bed[i: i + len(audio)] = audio
        placed.append((start, len(audio) / SAMPLE_RATE, cue.text))

    # RMS-normalise on speech only: long gaps between cues would otherwise drag
    # the average down and leave the voice too quiet to hear.
    voiced = bed[np.abs(bed) > 1e-3]
    if voiced.size:
        rms = float(np.sqrt((voiced ** 2).mean()))
        if rms > 0:
            bed *= 0.11 / rms
    peak = float(np.max(np.abs(bed)))
    if peak > DUCK_HEADROOM:
        bed *= DUCK_HEADROOM / peak

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes((np.clip(bed, -1, 1) * 32767).astype(np.int16).tobytes())
    return placed


def stretch_to_narration(video: Path, beats: list[float], starts: list[float],
                         total: float, target: float, out: Path) -> None:
    """Slow the picture so each scene holds until its narration finishes.

    Rather than uniformly slowing the whole reel -- which would make fast
    transitions sluggish and slow ones interminable -- this stretches each beat
    by its OWN factor: the amount that beat's narration overran. A beat whose
    line was short barely changes; one whose line ran long holds longer.

    Implemented as a piecewise-linear `setpts` map, so motion inside a scene
    slows smoothly instead of freezing on a still.
    """
    # target end of each beat = when its narration finishes
    src_pts, dst_pts = [0.0], [0.0]
    for i, b in enumerate(beats):
        src_end = beats[i + 1] if i + 1 < len(beats) else total
        dst_end = starts[i + 1] if i + 1 < len(starts) else target
        src_pts.append(src_end)
        dst_pts.append(max(dst_end, dst_pts[-1] + 0.1))

    # ffmpeg expression: nested if() chain mapping source time -> output time
    t = "(PTS*TB)"          # source time in seconds
    expr = f"{dst_pts[-1]:.4f}"
    for i in range(len(src_pts) - 2, -1, -1):
        s0, s1 = src_pts[i], src_pts[i + 1]
        d0, d1 = dst_pts[i], dst_pts[i + 1]
        k = (d1 - d0) / max(1e-6, s1 - s0)
        expr = (f"if(lt({t}\,{s1:.4f})\,{d0:.4f}+{k:.6f}*({t}-{s0:.4f})\,{expr})")

    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(video),
         "-vf", f"setpts=({expr})/TB", "-an",
         "-c:v", "libx264", "-preset", "medium", "-crf", "18",
         "-pix_fmt", "yuv420p", str(out)],
        check=True)


def mux(video: Path, voice: Path, out: Path) -> None:
    """Copy the video stream untouched; encode and loudness-normalise the voice."""
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error",
         "-i", str(video), "-i", str(voice),
         "-af", f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
         "-map", "0:v:0", "-map", "1:a:0", "-shortest", str(out)],
        check=True)


def run(video: Path, cues: list[Cue], out: Path, cfg: VoiceConfig,
        keep_wav: Path | None = None, gap: float = 0.18,
        stretch: bool = False) -> None:
    total = video_duration(video)
    wav = keep_wav or out.with_suffix(".voice.wav")
    placed = synth(cues, cfg, total, wav, gap=gap)

    print(f"video {total:.1f}s · {len(cues)} cues")
    worst = 0.0
    for i, (at, dur, text) in enumerate(placed):
        drift = at - cues[i].at
        worst = max(worst, drift)
        flag = f"  (+{drift:.1f}s late)" if drift > 0.25 else ""
        print(f"  {at:5.1f}s  {dur:4.1f}s{flag}  {text[:46]}")

    end = placed[-1][0] + placed[-1][1] if placed else 0.0
    if end > total + 0.3:
        print(f"\nnarration runs {end:.1f}s against a {total:.1f}s video "
              f"-- {end - total:.1f}s longer than the picture.")
        print(f"the last cue lands {worst:.1f}s after its beat. "
              f"cut words, or lengthen the video.")

    source = video
    if stretch and end > total + 0.3:
        stretched = out.with_name(out.stem + ".stretched.mp4")
        print(f"\nstretching picture {total:.1f}s -> {end + 0.6:.1f}s so every "
              f"line lands on its own scene...")
        stretch_to_narration(
            video, [c.at for c in cues], [p[0] for p in placed],
            total, end + 0.6, stretched)
        source = stretched

    mux(source, wav, out)
    if source is not video:
        source.unlink(missing_ok=True)
    if keep_wav is None:
        wav.unlink(missing_ok=True)
    print(f"wrote {out}")
