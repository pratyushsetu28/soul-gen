"""Generate the Phase A fixture THROUGH the real schemas.

This is what keeps a prototype-first build from being throwaway: the fixture is
validated by the same Pydantic models `render.py` will later emit, so whatever
looks good here is a contract the pipeline must satisfy -- not a mock that
drifts from it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.soul_gen.icons import inline_icon_paths  # noqa: E402
from src.soul_gen.schemas import Storyboard  # noqa: E402
from src.soul_gen.theme import load_theme  # noqa: E402

FPS = 30


def el(params, role="neutral", zone="safe", claim_ids=None):
    return {"params": params, "role": role, "zone": zone, "claim_ids": claim_ids or []}


SCENES = [
    # 1. HOOK -- content on frame 1, a number by 0.8s, full-bleed photo
    dict(
        start=0.0, end=6.0, beat="hook", template="titleImpact", mood="revelation",
        headline="Your model forgets",
        caption="Every long document you feed a language model, it quietly forgets the middle.",
        camera={"kind": "pushIn", "amount": 0.6},
        transitionOut=None,
        elements=[
            el({"kind": "photo", "x": 90, "y": 420, "w": 900, "h": 620,
                "subject": "library stacks", "fit": "cover", "frame": "torn",
                "treatment": "theme", "kenBurns": "pushIn",
                "src": "photos/stacks.jpg", "asserts": False, "annotate": []},
               zone="hero"),
            el({"kind": "counter", "x": 540, "y": 1230, "from": 0, "to": 73,
                "suffix": "%", "label": "middle lost"}, role="emphasis"),
        ],
    ),
    # 2. CURIOSITY GAP -- opens the loop
    dict(
        start=6.0, end=13.0, beat="curiosity_gap", template="questionCard", mood="tense",
        headline="Why the middle?",
        caption="The start it remembers. The end it remembers. So why does the middle vanish?",
        camera={"kind": "none", "amount": 0},
        loop={"state": "open", "motifId": "middle"},
        elements=[
            el({"kind": "tokenRow", "x": 180, "y": 880,
                "tokens": ["start", "middle", "end"], "highlightIdx": 1,
                "highlightRole": "subject"}),
            el({"kind": "figure", "x": 400, "y": 1120, "pose": "think", "label": "a reader"}),
        ],
    ),
    # 3. VILLAIN -- the old way, struck through
    dict(
        start=13.0, end=21.0, beat="villain", template="splitContrast", mood="tense",
        caption="Attention compares every word to every other word, so cost grows with the square of the length.",
        camera={"kind": "pushIn", "amount": 0.35},
        elements=[
            el({"kind": "weightedFan", "x": 90, "y": 620,
                "tokens": ["the", "cat", "sat", "here"], "focusIdx": 1,
                "weights": [0.4, 0.1, 0.3, 0.2],
                "focusRole": "subject", "arcRole": "muted"}),
            el({"kind": "quantityDots", "x": 150, "y": 1180, "count": 16, "cols": 4,
                "compareCount": 64, "groupLabel": "4 words", "compareLabel": "8 words"},
               role="villain"),
        ],
    ),
    # 4. REFRAME -- before/after, the turn
    dict(
        start=21.0, end=29.0, beat="reframe", template="stackedSteps", mood="calm",
        caption="So the fix is not a bigger window. The fix is remembering what mattered.",
        camera={"kind": "panTo", "target": "hero", "amount": 0.3},
        elements=[
            el({"kind": "beforeAfter", "x": 110, "y": 780,
                "beforeLabel": "read it all", "afterLabel": "keep the gist",
                "struck": True, "beforeRole": "villain", "afterRole": "hero"}),
            el({"kind": "icon", "x": 400, "y": 1080, "size": 160,
                "concept": "brain", "label": "compress"}, role="hero"),
        ],
    ),
    # 5. MECHANISM -- photo with ink annotation, closes the loop
    dict(
        start=29.0, end=39.0, beat="mechanism", template="photoAnnotated", mood="neutral",
        headline="Summarize, then forget",
        caption="Each chunk is summarized as it passes, and the summary is what carries forward.",
        camera={"kind": "none", "amount": 0},
        loop={"state": "close", "motifId": "middle"},
        elements=[
            el({"kind": "photo", "x": 130, "y": 330, "w": 820, "h": 620,
                "subject": "notebook with notes", "fit": "cover", "frame": "drawn",
                "treatment": "theme", "src": "photos/notebook.jpg", "asserts": False,
                "kenBurns": "panR",
                "annotate": [
                    {"kind": "circle", "atX": 0.62, "atY": 0.38, "atW": 0.34, "atH": 0.3,
                     "role": "emphasis"},
                    {"kind": "label", "atX": 0.62, "atY": 0.86, "text": "the gist",
                     "role": "emphasis"},
                ]}, zone="hero"),
            el({"kind": "connector", "x": 150, "y": 1150, "dir": "h",
                "fromLabel": "long text", "toLabel": "short gist",
                "relLabel": "compress", "fromShape": "box", "toShape": "blob"},
               role="subject", zone="thirdLower"),
        ],
    ),
    # 6. PAYOFF -- the numbers, seen not narrated
    dict(
        start=39.0, end=49.0, beat="payoff", template="dataReveal", mood="payoff",
        headline="Same answer, less work",
        caption="On the same benchmark, it matched full attention while reading a fraction of the text.",
        camera={"kind": "pushIn", "amount": 0.4},
        elements=[
            el({"kind": "barCompare", "x": 200, "y": 780,
                "items": [{"label": "full attention", "value": 100},
                          {"label": "compressed", "value": 97}],
                "highlightIdx": 1, "deltaLabel": "97% score",
                "highlightRole": "hero", "baseRole": "muted"}),
            el({"kind": "counter", "x": 430, "y": 1180, "from": 100, "to": 12,
                "suffix": "%", "label": "the compute"}, role="emphasis"),
        ],
    ),
    # 7. CLOSE -- rhymes with the hook for loopability
    dict(
        start=49.0, end=58.0, beat="close", template="buttonClose", mood="revelation",
        headline="Not bigger. Better.",
        caption="The next jump probably is not a longer memory. It is a better one.",
        camera={"kind": "pullOut", "amount": 0.5},
        elements=[
            el({"kind": "kineticText", "x": 540, "y": 780,
                "text": "Not bigger. Better.", "motion": "riseIn", "size": "xl"},
               role="accent"),
            el({"kind": "icon", "x": 470, "y": 960, "size": 140,
                "concept": "bulb", "label": "the idea"}, role="accent"),
        ],
    ),
]


def words_for(scenes):
    """Even word timings stand in for WhisperX alignment in the prototype."""
    out = []
    for s in scenes:
        ws = s["caption"].split()
        if not ws:
            continue
        span = (s["end"] - s["start"]) * 0.92
        step = span / len(ws)
        for i, w in enumerate(ws):
            out.append({"word": w, "start": round(s["start"] + i * step, 3),
                        "end": round(s["start"] + (i + 1) * step, 3)})
    return out


def build(theme_id: str) -> dict:
    theme = load_theme(theme_id)
    scenes = json.loads(json.dumps(SCENES))

    misses = []
    for s in scenes:
        for e in s["elements"]:
            if not inline_icon_paths(e):
                misses.append(e["params"].get("concept"))
    if misses:
        print(f"  icon misses (would fall back to enclosure): {misses}")

    sb = Storyboard(
        fps=FPS, width=1080, height=1920,
        theme_id=theme.id, theme_version=theme.version,
        audio_duration=58.0, scenes=scenes, words=words_for(SCENES),
        credits=["Photos: operator-owned"],
    )
    doc = sb.model_dump(mode="json", by_alias=True)
    doc["theme"] = theme.model_dump(mode="json")
    return doc


if __name__ == "__main__":
    theme_id = sys.argv[1] if len(sys.argv) > 1 else "ink-and-paper"
    name = "rich" if theme_id == "neon-lab" else theme_id
    out = ROOT / "fixtures" / f"storyboard.{name}.json"
    doc = build(theme_id)
    out.write_text(json.dumps(doc, indent=1))
    n_el = sum(len(s["elements"]) for s in doc["scenes"])
    print(f"wrote {out.relative_to(ROOT)}  theme={theme_id} scenes={len(doc['scenes'])} "
          f"elements={n_el} words={len(doc['words'])}")
