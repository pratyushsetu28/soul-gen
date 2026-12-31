"""Build any story: `uv run python scripts/build_story.py <story-id>`

Generic. Nothing here knows about clouds or children -- it reads a story file
plus the theme that story names, synthesizes narration with the theme's voice,
and writes the timed scene data the renderer consumes.

Audience differences live in the data, not here: a preschool story asks
questions and leaves real silences for a caregiver to fill; an adult story sets
`ask: false` everywhere and carries longer lines. Same builder either way.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.soul_gen.schemas import DiagramElement  # noqa: E402
from src.soul_gen.story import layers_for_line, list_stories, load_story  # noqa: E402
from src.soul_gen.theme import load_theme  # noqa: E402
from src.soul_gen.tts_kokoro import KokoroNarrator, Sentence, VoiceConfig  # noqa: E402

FPS = 30
PUB = ROOT / "render" / "public"

# A question needs a real silence after it. Prerecorded video cannot be
# contingent, and video that merely *looks* interactive does not teach -- the
# gap exists so a caregiver can answer into it.
ANSWER_GAP = 1.7


def narrate(story, theme, out_wav: Path):
    prof = theme.identity.tts_profile
    cfg = VoiceConfig(
        blend=[(b.voice, b.weight) for b in prof.blend] if prof.blend else None,
        voice=prof.voice, speed=prof.speed, pause=prof.pause,
    )
    narrator = KokoroNarrator(cfg)

    sentences = [
        Sentence(
            text=line.say,
            delivery=line.delivery or ("slow" if line.slow else None),
            pause_after=ANSWER_GAP if line.ask else prof.pause,
        )
        for line in story.script
    ]
    total, spans = narrator.to_wav(sentences, out_wav)

    durs = []
    for i, (lo, _hi) in enumerate(spans):
        nxt = spans[i + 1][0] if i + 1 < len(spans) else total
        durs.append(nxt - lo)
    return durs, total


def review_gate(story) -> None:
    """Refuse to render an unreviewed or uncited script.

    YouTube's inauthentic-content policy targets automation *without* human
    editorial input; enforcement has terminated channels with millions of
    subscribers. This gate is what makes the human pass structural rather than
    optional -- and the citation check is the only thing standing between an
    LLM-drafted history script and the fabricated quotes it will confidently
    produce.

    Set `--draft` to bypass while writing; it will not let you render.
    """
    problems = story.check_sources()
    if problems:
        raise SystemExit(
            "REFUSING TO BUILD -- uncited factual claims:\n  - "
            + "\n  - ".join(problems)
            + "\n\nAdd a source to each line, or mark it `factual: false` if it "
              "asserts nothing."
        )
    if not story.approved_by:
        raise SystemExit(
            f"REFUSING TO BUILD -- {story.id!r} has not been reviewed.\n\n"
            "Read every line, follow every source, then set in the story file:\n"
            "    approved_by: your name\n"
            "    approved_on: YYYY-MM-DD\n\n"
            "Re-run with --draft to preview audio without approving."
        )


def build(story_id: str, draft: bool = False) -> dict:
    story = load_story(story_id)
    if not draft:
        review_gate(story)
    theme = load_theme(story.theme)

    audio_rel = f"audio/{story.id}.wav"
    print(f"synthesizing narration for {story.title!r} "
          f"(theme={theme.id}, {len(story.script)} lines)...")
    durs, total = narrate(story, theme, PUB / audio_rel)

    scenes, words = [], []
    t = 0.0
    for line, dur in zip(story.script, durs):
        start, end = round(t, 3), round(t + dur, 3)
        scenes.append({
            "start": start, "end": end,
            "caption": line.say,
            "headline": line.show,
            "question": line.ask,
            "layers": layers_for_line(story, line),
            # validate every diagram element up front: a bad chart should fail
            # the build, not silently render an empty frame
            "elements": [
                DiagramElement.model_validate(e).model_dump(mode="json", by_alias=True)
                for e in line.diagram
            ],
            "ink": [m.model_dump(exclude_none=True) for m in line.ink],
            "cameraPush": line.push,
        })
        # Words stop before the answer-gap, so a caption is not still crawling
        # through the silence the child is meant to fill.
        ws = line.say.split()
        span = dur * (0.62 if line.ask else 0.88)
        step = span / max(1, len(ws))
        wt = start
        for w in ws:
            words.append({"word": w, "start": round(wt, 3), "end": round(wt + step, 3)})
            wt += step
        t += dur

    return {
        "fps": FPS, "width": 1080, "height": 1920,
        "story_id": story.id, "title": story.title,
        "theme": theme.model_dump(mode="json"),
        "audio": audio_rel,
        "audio_duration": round(total, 3),
        "scenes": scenes, "words": words,
    }


def main():
    if len(sys.argv) < 2:
        sys.exit(f"usage: build_story.py <story-id>\navailable: {list_stories()}")
    story_id = sys.argv[1]
    draft = "--draft" in sys.argv
    doc = build(story_id, draft=draft)
    out = ROOT / "fixtures" / f"story.{story_id}.json"
    out.write_text(json.dumps(doc, indent=1))

    longest = max(len(s["caption"].split()) for s in doc["scenes"])
    asks = sum(1 for s in doc["scenes"] if s["question"])
    print(f"wrote {out.relative_to(ROOT)}")
    print(f"  {len(doc['scenes'])} lines, {doc['audio_duration']:.1f}s, "
          f"longest line {longest} words, {asks} questions")
    if draft:
        print("  DRAFT -- not reviewed, do not publish")
    dur = doc["audio_duration"]
    if dur > 45:
        print(f"  NOTE: {dur:.0f}s exceeds the 35-45s Shorts retention window")


if __name__ == "__main__":
    main()
