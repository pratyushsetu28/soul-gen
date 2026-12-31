# Voicing a finished reel

You make the picture and write the words; the pipeline does the rest.

```bash
uv run python scripts/voice_reel.py <video.mp4> <script.md> [--shorts]
```

## What it does

1. **Measures the video's own beats.** Frame-difference sampling every 0.5s —
   necessary because cross-faded reels defeat ffmpeg's scene detector entirely
   (`select='gt(scene,...)'` reports nothing on a fade).
2. **Parses the transcript.** Quoted lines are narration; `**0:04.5 — Label**`
   headings pin a cue. Without timestamps it uses the measured beats in order.
3. **Synthesizes** with Kokoro at documentary pace.
4. **Lays cues continuously** — each starts at its beat *or* when the previous
   finishes, whichever is later. Two narration tracks playing at once is never
   right; a listener hears two voices, which is worse than drifting a second
   off the picture.
5. **Stretches the picture per beat** if the words need longer than the
   picture — each beat by its own factor, so a scene with a short line barely
   changes while one with a long line holds. Piecewise `setpts`, so motion
   inside a scene slows smoothly rather than freezing.
6. **Muxes and normalises** to −16 LUFS.
7. **Writes a publishing pack** beside the video.

## Script format

```markdown
**0:00 — Hook**
"Your first line, in quotes."

**0:04.5 — Place**
"The second line."
```

Only quoted lines are spoken. Headings, notes and caption drafts are ignored,
so you can keep working notes in the same file.

## `--shorts`

Targets the 35–45s YouTube Shorts retention window. It refuses to stretch the
picture past 45s and instead tells you exactly how many words to cut:

```
shorts target: 45s at 140 wpm = ~105 words
  script is 168 words and needs ~72s at documentary pace.
  CUT ~63 words (38%) to hold the picture at 45s.
```

That arithmetic is the useful part. 45s at documentary pace is about **105
words** — write to that budget and nothing needs trimming later.

## Options

| Flag | Default | Notes |
|---|---|---|
| `--shorts` | off | enforce the 45s window |
| `--voice` | `am_michael` | 118 Hz, documentary register |
| `--speed` | `0.94` | Kokoro drones below 0.85, rushes above 1.15 |
| `--out` | `<name> - voiced.mp4` | |

## Length guide

| Target | Duration | Words |
|---|---|---|
| YouTube Shorts | 35–45s | 80–105 |
| Instagram Reels | up to 90s | up to 210 |
| YouTube long-form | any | ~140/min |

A Short over ~60s must clear roughly 50% average-view-duration to get
distribution, which dense narration rarely does. Write to 105 words.
