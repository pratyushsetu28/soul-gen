"""Add narration to a finished reel, end to end.

    uv run python scripts/voice_reel.py <video.mp4> <script.md> [--shorts]

You supply the picture and the words; this does everything else:

  1. measures the video's own beat boundaries (frame-difference sampling,
     because cross-faded reels defeat ffmpeg's scene detector)
  2. parses the transcript's timestamps, or falls back to the measured beats
  3. synthesizes narration with Kokoro
  4. lays cues CONTINUOUSLY -- never two voices at once
  5. stretches the picture per beat if the words need longer than the picture
  6. muxes and loudness-normalises to -16 LUFS
  7. writes a publishing pack (title, description, hashtags, cover frame)

`--shorts` targets the 35-45s YouTube Shorts window: it refuses to stretch the
picture past 45s and instead reports exactly how many words to cut, because a
Short that overruns the retention window does not get distributed.

Transcript format -- markdown, one block per cue:

    **0:00 - Hook**
    "Seven hundred years before Oxford, there was a university in India."

    **0:04.5 - Place**
    "Takshashila. Today it's a ruin in Punjab, Pakistan."

Timestamps are optional; without them the measured beats are used in order.
"""

from __future__ import annotations

import argparse
import io
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.voice_over import Cue, run, video_duration  # noqa: E402
from src.soul_gen.tts_kokoro import VoiceConfig  # noqa: E402

SHORTS_MAX = 45.0          # the retention window, not the platform limit
DOC_WPM = 140              # documentary narration


# ---------------------------------------------------------------- beats
def measure_beats(video: Path, step: float = 0.5,
                  min_gap: float = 1.6) -> list[float]:
    """Find scene starts by sampling frames and looking for sustained change.

    Reels commonly cross-fade rather than cut, which defeats ffmpeg's
    `select='gt(scene,...)'` entirely -- it reports nothing. Sampling every
    half-second and thresholding the frame-to-frame difference finds the
    transitions a viewer actually reads as beats.
    """
    from PIL import Image

    total = video_duration(video)
    prev, diffs = None, []
    t = 0.0
    while t < total:
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(video),
             "-frames:v", "1", "-vf", "scale=120:-1",
             "-f", "image2pipe", "-vcodec", "png", "-"],
            capture_output=True).stdout
        if not raw:
            break
        f = np.asarray(Image.open(io.BytesIO(raw)).convert("L"), dtype=np.float32)
        if prev is not None:
            diffs.append((t, float(np.abs(f - prev).mean())))
        prev = f
        t += step

    if not diffs:
        return [0.0]
    thr = float(np.percentile([d for _, d in diffs], 82))
    beats = [0.0]
    for at, d in diffs:
        if d > thr and at - beats[-1] > min_gap:
            beats.append(at)
    return beats


# ------------------------------------------------------------ transcript
CUE_RE = re.compile(r"^\*\*\s*(\d+):(\d+(?:\.\d+)?)", re.M)


def parse_script(path: Path, beats: list[float]) -> list[Cue]:
    """Pull spoken lines out of a markdown transcript.

    Quoted lines are the narration; headings, notes and caption blocks are not.
    A `**0:04.5 - Label**` heading pins the cue; without one the next measured
    beat is used.
    """
    text = path.read_text()
    cues: list[Cue] = []
    pending_at: float | None = None

    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        m = CUE_RE.match(s)
        if m:
            pending_at = int(m.group(1)) * 60 + float(m.group(2))
            continue
        # a spoken line is quoted; everything else is scaffolding
        if s.startswith(("#", "-", "*", "|", "`")) or s.startswith("##"):
            continue
        q = re.match(r'^["“](.+)["”]$', s)
        if not q:
            continue
        at = pending_at if pending_at is not None else (
            beats[len(cues)] if len(cues) < len(beats) else
            (cues[-1].at + 4.0 if cues else 0.0))
        cues.append(Cue(at=at, text=q.group(1).strip()))
        pending_at = None

    if not cues:
        raise SystemExit(
            f"no narration found in {path.name}.\n"
            'Spoken lines must be in quotes, one per cue:\n'
            '    **0:00 - Hook**\n'
            '    "Your first line here."')
    return cues


# ------------------------------------------------------------- publishing
def publish_pack(video: Path, cues: list[Cue], out_md: Path,
                 duration: float, shorts: bool) -> None:
    words = sum(len(c.text.split()) for c in cues)
    hook = cues[0].text if cues else ""
    cover = max(1.0, duration * 0.55)

    out_md.write_text(f"""# {video.stem} — publishing pack

**File:** `{video.name}`
**Specs:** 1080×1920 · {duration:.1f}s · H.264 + AAC · −16 LUFS
**Narration:** {words} words · {words / duration * 60:.0f} wpm

## Title

> {hook[:60].rstrip('.,')}

## Description

{chr(10).join(c.text for c in cues)}

#history #india #shorts

## Cover frame

```bash
ffmpeg -ss {cover:.0f} -i "{video.name}" -frames:v 1 -q:v 2 cover.jpg
```

## Checklist

- [ ] Title set
- [ ] Description pasted
- [ ] Cover frame extracted
- [ ] "Made for Kids": **No**
- [ ] Duration {'within' if duration <= SHORTS_MAX else 'OUTSIDE'} the 35–45s Shorts window
""")


# -------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video", type=Path)
    ap.add_argument("script", type=Path)
    ap.add_argument("--shorts", action="store_true",
                    help="target the 35-45s Shorts window; refuse to overrun it")
    ap.add_argument("--voice", default="am_michael")
    ap.add_argument("--speed", type=float, default=0.94)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()

    if not args.video.exists():
        raise SystemExit(f"no such video: {args.video}")
    if not args.script.exists():
        raise SystemExit(f"no such script: {args.script}")

    out = args.out or args.video.with_name(args.video.stem + " - voiced.mp4")
    total = video_duration(args.video)

    print(f"measuring beats in {args.video.name} ({total:.1f}s)...")
    beats = measure_beats(args.video)
    print(f"  {len(beats)} beats: {', '.join(f'{b:.1f}' for b in beats)}")

    cues = parse_script(args.script, beats)
    words = sum(len(c.text.split()) for c in cues)
    print(f"  {len(cues)} cues, {words} words")

    if args.shorts:
        budget = int(SHORTS_MAX / 60 * DOC_WPM)
        need = words / DOC_WPM * 60
        print(f"\nshorts target: {SHORTS_MAX:.0f}s at {DOC_WPM} wpm = ~{budget} words")
        if words > budget:
            print(f"  script is {words} words and needs ~{need:.0f}s at "
                  f"documentary pace.")
            print(f"  CUT ~{words - budget} words ({(words - budget) / words:.0%}) "
                  f"to hold the picture at {SHORTS_MAX:.0f}s.")
            print(f"  rendering without stretching -- narration will be clipped "
                  f"at {total:.0f}s so you can hear what fits.")
        else:
            print(f"  fits with {budget - words} words to spare.")

    run(args.video, cues, out,
        VoiceConfig(voice=args.voice, speed=args.speed, pause=0.28),
        stretch=not args.shorts)

    pack = out.with_suffix(".publish.md")
    publish_pack(out, cues, pack, video_duration(out), args.shorts)
    print(f"wrote {pack}")


if __name__ == "__main__":
    main()
