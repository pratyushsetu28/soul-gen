"""The complete YouTube Shorts pipeline.

    uv run python scripts/shorts.py <video.mp4> <script.md>

One command from a finished reel plus a transcript to everything you need to
publish. It does eleven things, and refuses to produce a Short that will not
be distributed.

    1  validate      1080x1920 vertical, H.264, duration in range
    2  beats         measure the reel's own scene starts
    3  parse         pull narration out of the transcript
    4  budget        check the word count against the retention window
    5  narrate       Kokoro TTS at documentary pace
    6  place         lay cues CONTINUOUSLY -- never two voices at once
    7  fit           stretch the picture per beat only if needed
    8  mux           copy video, encode audio, normalise to -16 LUFS
    9  captions      burn-in-ready SRT from the real cue timings
   10  cover         extract the strongest frame as a thumbnail
   11  pack          title, description, hashtags, upload settings

Why the refusals matter. A Short over ~60s must clear roughly 50%
average-view-duration to get distribution, and dense narration rarely does; a
video that is not 9:16 gets letterboxed into the feed. Both are silent
failures at upload time, so this checks them here.

The budget is the number to internalise: **45s at documentary pace is about
105 words.** Write to that and nothing needs trimming afterwards.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import subprocess
import sys
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.voice_over import Cue, mux, stretch_to_narration, synth  # noqa: E402
from src.soul_gen.tts_kokoro import SAMPLE_RATE, VoiceConfig  # noqa: E402

# --- the constraints that decide whether a Short gets distributed ---------
SHORTS_HARD_MAX = 180.0     # platform limit
SHORTS_WINDOW = (35.0, 45.0)  # the retention sweet spot
DOC_WPM = 140                # documentary narration
ASPECT = (1080, 1920)


class Refused(SystemExit):
    """A check failed in a way that would waste an upload."""


@dataclass
class Report:
    video: Path
    duration: float = 0.0
    beats: list[float] = field(default_factory=list)
    cues: list[Cue] = field(default_factory=list)
    words: int = 0
    stretched: bool = False
    notes: list[str] = field(default_factory=list)


# ------------------------------------------------------------ 1. validate
def probe(video: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", str(video)],
        capture_output=True, text=True, check=True).stdout
    return json.loads(out)

def validate(video: Path, rep: Report) -> None:
    if not video.exists():
        raise Refused(f"no such video: {video}")
    info = probe(video)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    if not v:
        raise Refused(f"{video.name} has no video stream")

    rep.duration = float(info["format"]["duration"])
    w, h = int(v["width"]), int(v["height"])

    if (w, h) != ASPECT:
        ratio = w / h
        if abs(ratio - 9 / 16) > 0.02:
            raise Refused(
                f"{video.name} is {w}x{h} (ratio {ratio:.3f}).\n"
                f"Shorts needs 9:16 vertical -- anything else is letterboxed "
                f"in the feed. Re-export at 1080x1920.")
        rep.notes.append(f"{w}x{h} is 9:16 but not 1080x1920; upscaling is fine "
                         f"but 1080x1920 is the native size")

    if rep.duration > SHORTS_HARD_MAX:
        raise Refused(
            f"{video.name} is {rep.duration:.0f}s; the Shorts limit is "
            f"{SHORTS_HARD_MAX:.0f}s.")
    if v["codec_name"] != "h264":
        rep.notes.append(f"video codec is {v['codec_name']}, not h264 -- "
                         f"YouTube will re-encode")


# --------------------------------------------------------------- 2. beats
def measure_beats(video: Path, total: float, step: float = 0.5,
                  min_gap: float = 1.6) -> list[float]:
    """Scene starts by frame-difference sampling.

    Reels commonly cross-fade rather than cut, which defeats ffmpeg's
    `select='gt(scene,...)'` entirely -- it reports nothing on a fade.
    """
    from PIL import Image

    prev, diffs, t = None, [], 0.0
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


# --------------------------------------------------------------- 3. parse
CUE_RE = re.compile(r"^\*\*\s*(\d+):(\d+(?:\.\d+)?)")

def parse_script(path: Path, beats: list[float]) -> list[Cue]:
    """Quoted lines are narration; everything else is scaffolding, so working
    notes can live in the same file."""
    if not path.exists():
        raise Refused(f"no such script: {path}")

    cues: list[Cue] = []
    pending: float | None = None
    for line in path.read_text().splitlines():
        s = line.strip()
        if not s:
            continue
        m = CUE_RE.match(s)
        if m:
            pending = int(m.group(1)) * 60 + float(m.group(2))
            continue
        if s.startswith(("#", "-", "*", "|", "`", ">")):
            continue
        q = re.match(r'^["“](.+)["”]$', s)
        if not q:
            continue
        at = pending if pending is not None else (
            beats[len(cues)] if len(cues) < len(beats)
            else (cues[-1].at + 4.0 if cues else 0.0))
        cues.append(Cue(at=at, text=q.group(1).strip()))
        pending = None

    if not cues:
        raise Refused(
            f"no narration found in {path.name}.\n\n"
            "Spoken lines must be in quotes:\n"
            '    **0:00 - Hook**\n'
            '    "Your first line here."')
    return cues


# -------------------------------------------------------------- 4. budget
def budget(rep: Report, strict: bool) -> None:
    rep.words = sum(len(c.text.split()) for c in rep.cues)
    need = rep.words / DOC_WPM * 60
    lo, hi = SHORTS_WINDOW
    allow = int(hi / 60 * DOC_WPM)

    print(f"\n  {rep.words} words -> ~{need:.0f}s at {DOC_WPM} wpm")
    print(f"  budget for a {hi:.0f}s Short: ~{allow} words")

    if rep.words <= allow:
        print(f"  fits, {allow - rep.words} words to spare")
        return

    over = rep.words - allow
    msg = (f"script is {over} words ({over / rep.words:.0%}) over the "
           f"{hi:.0f}s budget.\n"
           f"  Cut to ~{allow} words, or drop --strict to stretch the "
           f"picture to {need:.0f}s.")
    if strict:
        raise Refused("REFUSED: " + msg)
    print(f"  {msg}")
    rep.notes.append(f"picture stretched to fit {rep.words} words")


# ------------------------------------------------------- 5-8. build video
def build(video: Path, rep: Report, out: Path, cfg: VoiceConfig,
          stretch: bool) -> list[tuple[float, float, str]]:
    wav = out.with_suffix(".voice.wav")
    placed = synth(rep.cues, cfg, rep.duration, wav)

    print()
    for i, (at, dur, text) in enumerate(placed):
        drift = at - rep.cues[i].at
        flag = f"  (+{drift:.1f}s)" if drift > 0.25 else ""
        print(f"  {at:5.1f}s {dur:5.1f}s{flag}  {text[:44]}")

    end = placed[-1][0] + placed[-1][1] if placed else 0.0
    source = video
    if stretch and end > rep.duration + 0.3:
        tmp = out.with_name(out.stem + ".stretch.mp4")
        print(f"\n  stretching picture {rep.duration:.1f}s -> {end + 0.6:.1f}s")
        stretch_to_narration(video, [c.at for c in rep.cues],
                             [p[0] for p in placed], rep.duration,
                             end + 0.6, tmp)
        source = tmp
        rep.stretched = True

    mux(source, wav, out)
    if source is not video:
        source.unlink(missing_ok=True)
    wav.unlink(missing_ok=True)
    return placed


# ------------------------------------------------------------ 9. captions
def write_srt(placed: list[tuple[float, float, str]], path: Path) -> None:
    """SRT from the REAL cue timings, not the authored ones -- so captions
    match what is actually spoken after any drift or stretching."""
    def ts(t: float) -> str:
        h, rem = divmod(t, 3600)
        m, s = divmod(rem, 60)
        return f"{int(h):02}:{int(m):02}:{int(s):02},{int((s % 1) * 1000):03}"

    lines = []
    for i, (at, dur, text) in enumerate(placed, 1):
        lines.append(f"{i}\n{ts(at)} --> {ts(at + dur)}\n"
                     + "\n".join(textwrap.wrap(text, 42)) + "\n")
    path.write_text("\n".join(lines))


# --------------------------------------------------------------- 10. cover
def extract_cover(video: Path, duration: float, out: Path,
                  at: float | None = None) -> float:
    """Grab a thumbnail. Default is 58% in -- past the hook, inside the
    payoff, before the close."""
    t = at if at is not None else duration * 0.58
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-ss", str(t), "-i", str(video),
         "-frames:v", "1", "-q:v", "2", str(out)], check=True)
    return t


# ----------------------------------------------------------------- 11. pack
def write_pack(out: Path, rep: Report, placed, cover: Path, cover_at: float,
               srt: Path, final_dur: float) -> Path:
    hook = rep.cues[0].text.rstrip(".!?") if rep.cues else ""
    title = hook if len(hook) <= 60 else hook[:57].rsplit(" ", 1)[0]
    body = " ".join(c.text for c in rep.cues)
    in_window = SHORTS_WINDOW[0] <= final_dur <= SHORTS_WINDOW[1]

    pack = out.with_suffix(".publish.md")
    pack.write_text(f"""# {out.stem} — Shorts publishing pack

**Video:** `{out.name}`
**Specs:** 1080×1920 · **{final_dur:.1f}s** · H.264 + AAC · −16 LUFS
**Narration:** {rep.words} words · {rep.words / final_dur * 60:.0f} wpm
**Captions:** `{srt.name}`
**Cover:** `{cover.name}` (t={cover_at:.0f}s)

{'✅ Inside the 35–45s retention window.' if in_window else
 f'⚠️  {final_dur:.0f}s is outside the 35–45s window — a Short this long must '
 f'clear ~50% average-view-duration to get distribution.'}

---

## Title

> {title}

Under 60 characters, so nothing truncates in search.

## Description

```
{textwrap.fill(body, 78)}

#Shorts #history #india
```

`#Shorts` is what routes it to the Shorts shelf — do not omit it.

## Upload settings

| Setting | Value |
|---|---|
| **Made for Kids** | **No** — general-audience educational |
| Visibility | Public |
| Category | Education |
| Comments | On |
| Cover | `{cover.name}` |

## Checklist

- [ ] Title set
- [ ] Description pasted, including `#Shorts`
- [ ] Cover uploaded
- [ ] **Made for Kids: No**
- [ ] Captions uploaded (`{srt.name}`) or auto-generated left on
{chr(10).join('- [ ] ' + n for n in rep.notes)}
""")
    return pack


# ------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser(
        description="Complete YouTube Shorts pipeline: video + transcript -> "
                    "publishable Short.")
    ap.add_argument("video", type=Path)
    ap.add_argument("script", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--voice", default="am_michael")
    ap.add_argument("--speed", type=float, default=0.94)
    ap.add_argument("--cover-at", type=float, default=None,
                    help="thumbnail timestamp (default: 58%% through)")
    ap.add_argument("--strict", action="store_true",
                    help="refuse rather than stretch when the script overruns")
    args = ap.parse_args()

    out = args.out or args.video.with_name(args.video.stem + " - SHORT.mp4")
    rep = Report(video=args.video)

    print(f"[1/11] validating {args.video.name}")
    validate(args.video, rep)
    print(f"       {rep.duration:.1f}s, 9:16 ok")

    print("[2/11] measuring beats")
    rep.beats = measure_beats(args.video, rep.duration)
    print(f"       {len(rep.beats)}: {', '.join(f'{b:.1f}' for b in rep.beats)}")

    print("[3/11] parsing transcript")
    rep.cues = parse_script(args.script, rep.beats)
    print(f"       {len(rep.cues)} cues")

    print("[4/11] checking word budget", end="")
    budget(rep, args.strict)

    print("\n[5-8/11] narrating, placing, muxing")
    placed = build(args.video, rep, out,
                   VoiceConfig(voice=args.voice, speed=args.speed, pause=0.28),
                   stretch=not args.strict)

    final_dur = float(probe(out)["format"]["duration"])

    print("\n[9/11] writing captions")
    srt = out.with_suffix(".srt")
    write_srt(placed, srt)

    print("[10/11] extracting cover")
    cover = out.with_suffix(".cover.jpg")
    cover_at = extract_cover(out, final_dur, cover, args.cover_at)

    print("[11/11] writing publishing pack")
    pack = write_pack(out, rep, placed, cover, cover_at, srt, final_dur)

    lo, hi = SHORTS_WINDOW
    print(f"\n{'=' * 58}")
    print(f"  {out.name}  ({final_dur:.1f}s)")
    print(f"  {srt.name}")
    print(f"  {cover.name}")
    print(f"  {pack.name}")
    if not (lo <= final_dur <= hi):
        print(f"\n  NOTE: {final_dur:.0f}s is outside the {lo:.0f}-{hi:.0f}s "
              f"retention window.")
    print("=" * 58)


if __name__ == "__main__":
    main()
