# The Shorts pipeline

```bash
uv run python scripts/shorts.py <video.mp4> <script.md>
```

You make the reel and write the words. This produces everything needed to
publish, and refuses to make a Short that will not be distributed.

## Output

| File | What it is |
|---|---|
| `<name> - SHORT.mp4` | the video with narration, −16 LUFS |
| `<name> - SHORT.srt` | captions from the *real* cue timings |
| `<name> - SHORT.cover.jpg` | thumbnail, 58% through by default |
| `<name> - SHORT.publish.md` | title, description, hashtags, upload settings |

## The eleven steps

1. **validate** — 9:16, H.264, duration in range
2. **beats** — measure the reel's own scene starts
3. **parse** — pull narration from the transcript
4. **budget** — word count against the retention window
5. **narrate** — Kokoro at documentary pace
6. **place** — cues laid *continuously*
7. **fit** — stretch the picture per beat, only if needed
8. **mux** — copy video, encode audio, normalise
9. **captions** — SRT from real timings
10. **cover** — extract the thumbnail
11. **pack** — the publishing document

## What it refuses, and why

**Not 9:16.** Anything else is letterboxed in the feed. Caught at step 1
rather than discovered after upload.

**Over 180s.** The platform limit.

**`--strict` and over budget.** Without it the picture is stretched to fit the
words; with it, the script must fit the picture.

## The number to internalise

**45 seconds at documentary pace is about 105 words.**

Write to that budget and nothing needs trimming. The retention sweet spot is
35–45s; a Short over ~60s must clear roughly 50% average-view-duration to get
distribution, which dense narration rarely does.

| Duration | Words |
|---|---|
| 35s | ~82 |
| 45s | ~105 |
| 60s | ~140 |

## Script format

```markdown
**0:00 — Hook**
"A university with no exams. No degrees. And no fees."

**0:04.5 — Place**
"Takshashila. Where the Silk Road met the road to the Ganges."
```

Only quoted lines are spoken, so working notes can live in the same file.
Timestamps are optional — without them the measured beats are used in order.

## Options

| Flag | Default | Notes |
|---|---|---|
| `--strict` | off | refuse rather than stretch |
| `--voice` | `am_michael` | 118 Hz documentary register |
| `--speed` | `0.94` | Kokoro drones below 0.85, rushes above 1.15 |
| `--cover-at` | 58% | thumbnail timestamp |
| `--out` | `<name> - SHORT.mp4` | |

## Two design decisions worth knowing

**Cues play continuously, never pinned-and-mixed.** Each starts at its beat
*or* when the previous finishes, whichever is later. The first implementation
pinned each cue and added it to the mix, so an overrunning cue played
*underneath* the next one — two voices at once. Drifting a second off the
picture is much better than that.

**Beat detection samples frames rather than using ffmpeg's scene detector.**
Cross-faded reels defeat `select='gt(scene,...)'` entirely — it reports
nothing on a fade. Sampling every 0.5s and thresholding the frame-to-frame
difference finds the transitions a viewer actually reads as beats.
