"""A children's rhyming story, built through the same schemas as the research
explainer.

This is the generality test for the theme system: same 22 primitives, same
renderer, same structural critic -- an entirely different kind of video, driven
by a theme file and a storyboard.

The 7-beat spine holds for stories too, it just goes by other names:
  hook -> meet someone   curiosity_gap -> a problem   villain -> it gets worse
  reframe -> an idea     mechanism -> the try          payoff -> it works
  close -> the rhyme lands

Note on grounding: a folk tale has no factsheet, so `claim_ids` stay empty and
the grounding gate passes trivially (grounded mode is keyed on
`len(factsheet.claims) >= 1`). soul-gen's factual-grounding differentiator buys
nothing here -- it earns its keep on the science content, not the stories.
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


def el(params, role="neutral", zone="safe"):
    return {"params": params, "role": role, "zone": zone, "claim_ids": []}


# "The Little Cloud Who Could Not Rain" -- rhyming couplets, AABB.
SCENES = [
    # 1. HOOK -- meet someone. Illustration + drawn sky, ink on top.
    dict(
        start=0.0, end=7.0, beat="hook", template="titleImpact", mood="calm",
        headline="The Little Cloud",
        caption="High on a hill where the tall grass grows, a small grey cloud "
                "drifted slow.",
        camera={"kind": "pushIn", "amount": 0.5},
        elements=[
            el({"kind": "illustration", "x": 40, "y": 430, "w": 1000, "h": 720,
                "subject": "green hill with flowers", "fit": "cover",
                "frame": "torn", "treatment": "full", "kenBurns": "panR",
                "src": "photos/story_hill.jpg",
                "annotate": [
                    {"kind": "circle", "atX": 0.47, "atY": 0.30, "atW": 0.30,
                     "atH": 0.34, "role": "subject"},
                ]}, zone="hero"),
            el({"kind": "icon", "x": 430, "y": 1290, "size": 130,
                "concept": "cloud", "label": "our cloud"}, role="subject"),
        ],
    ),
    # 2. CURIOSITY GAP -- the problem, and the open loop
    dict(
        start=7.0, end=15.0, beat="curiosity_gap", template="questionCard",
        mood="tense", headline="But it could not rain.",
        caption="The other clouds poured, they rumbled and spun. But our little "
                "cloud? Not a drop. Not one.",
        camera={"kind": "none", "amount": 0},
        loop={"state": "open", "motifId": "raindrop"},
        elements=[
            el({"kind": "quantityDots", "x": 230, "y": 700, "count": 24, "cols": 6,
                "compareCount": 1, "groupLabel": "their rain",
                "compareLabel": "ours"}, role="contrastA"),
            el({"kind": "icon", "x": 300, "y": 1010, "size": 160,
                "concept": "cloud", "label": "dry"}, role="villain"),
            el({"kind": "spotlight", "x": 700, "y": 1090, "r": 90,
                "label": "not one"}, role="villain"),
        ],
    ),
    # 3. VILLAIN -- it gets worse. Illustration of the dry garden + ink.
    dict(
        start=15.0, end=23.0, beat="villain", template="photoAnnotated",
        mood="tense", headline="The garden went brown.",
        caption="The garden went brown and the river ran thin. The flowers all "
                "drooped and gave up within.",
        camera={"kind": "pushIn", "amount": 0.4},
        elements=[
            el({"kind": "illustration", "x": 60, "y": 330, "w": 960, "h": 690,
                "subject": "dry brown garden", "fit": "cover", "frame": "polaroid",
                "treatment": "full", "kenBurns": "pushIn",
                "src": "photos/story_dry.jpg",
                "annotate": [
                    {"kind": "crossOut", "atX": 0.30, "atY": 0.72, "atW": 0.26,
                     "atH": 0.22, "role": "villain"},
                    {"kind": "label", "atX": 0.66, "atY": 0.90, "text": "so thirsty",
                     "role": "accent"},
                ]}, zone="hero"),
            el({"kind": "icon", "x": 260, "y": 1150, "size": 220,
                "concept": "flower", "label": "droopy"}, role="villain",
               zone="thirdLower"),
            el({"kind": "icon", "x": 600, "y": 1150, "size": 220,
                "concept": "waves", "label": "thin river"}, role="muted",
               zone="thirdLower"),
        ],
    ),
    # 4. REFRAME -- the idea arrives
    dict(
        start=23.0, end=31.0, beat="reframe", template="stackedSteps",
        mood="revelation", headline="Then Mira looked up.",
        caption="A girl named Mira climbed up the hill, and said: you are not "
                "empty, you are just still.",
        camera={"kind": "panTo", "target": "hero", "amount": 0.3},
        elements=[
            el({"kind": "figure", "x": 280, "y": 700, "pose": "point",
                "label": "Mira"}, role="accent"),
            el({"kind": "icon", "x": 590, "y": 700, "size": 190,
                "concept": "cloud", "label": "hello!"}, role="subject"),
            el({"kind": "connector", "x": 190, "y": 1120, "dir": "h",
                "fromLabel": "not empty", "toLabel": "just still",
                "relLabel": "only", "fromShape": "box", "toShape": "blob"},
               role="hero"),
        ],
    ),
    # 5. MECHANISM -- the try, closing the loop
    dict(
        start=31.0, end=41.0, beat="mechanism", template="dataReveal",
        mood="calm", headline="She taught it to breathe.",
        caption="She showed it to gather the mist from the sea, to hold it and "
                "hug it and count up to three.",
        camera={"kind": "none", "amount": 0},
        loop={"state": "close", "motifId": "raindrop"},
        elements=[
            el({"kind": "icon", "x": 150, "y": 690, "size": 130,
                "concept": "mist", "label": "gather"}, role="subject"),
            el({"kind": "labeledBox", "x": 420, "y": 690, "w": 210, "h": 130,
                "label": "hold it"}, role="subject"),
            el({"kind": "icon", "x": 770, "y": 690, "size": 130,
                "concept": "droplet", "label": "three!"}, role="emphasis"),
            el({"kind": "timelineTrack", "x": 160, "y": 1000, "w": 780,
                "points": [{"label": "gather", "atFrac": 0.0},
                           {"label": "hold", "atFrac": 0.5},
                           {"label": "three", "atFrac": 1.0}],
                "nowFrac": 1.0}, role="subject"),
            el({"kind": "counter", "x": 540, "y": 1240, "from": 0, "to": 3,
                "label": "one two three"}, role="quantity"),
        ],
    ),
    # 6. PAYOFF -- it works. The rain illustration plus a hundred drops.
    dict(
        start=41.0, end=50.0, beat="payoff", template="photoAnnotated",
        mood="payoff", headline="And then it rained!",
        caption="A wobble, a shiver, a rumble, a shout -- and a hundred bright "
                "raindrops came tumbling out!",
        camera={"kind": "pushIn", "amount": 0.5},
        elements=[
            el({"kind": "illustration", "x": 60, "y": 300, "w": 960, "h": 690,
                "subject": "rain falling on grass", "fit": "cover",
                "frame": "drawn", "treatment": "full", "kenBurns": "pullOut",
                "src": "photos/story_rain.jpg",
                "annotate": [
                    {"kind": "arrow", "atX": 0.50, "atY": 0.62, "atW": 0.2,
                     "atH": 0.2, "role": "hero"},
                ]}, zone="hero"),
            el({"kind": "quantityDots", "x": 250, "y": 1130, "count": 100,
                "cols": 14, "groupLabel": "a hundred"}, role="subject",
               zone="thirdLower"),
        ],
    ),
    # 7. CLOSE -- the rhyme lands, and it rhymes with the opening frame
    dict(
        start=50.0, end=59.0, beat="close", template="buttonClose",
        mood="revelation", headline="You are not empty.",
        caption="So if you feel small and you cannot yet see -- you are not "
                "empty, you are still becoming me.",
        camera={"kind": "pullOut", "amount": 0.55},
        elements=[
            el({"kind": "kineticText", "x": 540, "y": 620,
                "text": "Just still becoming.", "motion": "riseIn", "size": "xl"},
               role="accent"),
            el({"kind": "icon", "x": 180, "y": 900, "size": 150,
                "concept": "rainbow", "label": "after rain"}, role="hero"),
            el({"kind": "icon", "x": 470, "y": 900, "size": 150,
                "concept": "flower", "label": "green again"}, role="hero"),
            el({"kind": "enclosure", "x": 150, "y": 860, "w": 780, "h": 240,
                "shape": "blob", "label": "all better"}, role="hero"),
        ],
    ),
]


def words_for(scenes):
    """Even word timings stand in for real alignment. A rhyme needs the last
    word of a couplet to land, so the final word of each line gets extra dwell."""
    out = []
    for s in scenes:
        ws = s["caption"].split()
        if not ws:
            continue
        span = (s["end"] - s["start"]) * 0.94
        weights = [1.0] * len(ws)
        for i, w in enumerate(ws):
            if w.rstrip(".,!?-").endswith(("!", ".")) or i == len(ws) - 1:
                weights[i] = 2.2  # let the rhyme land
        total = sum(weights)
        t = s["start"]
        for w, wt in zip(ws, weights):
            d = span * wt / total
            out.append({"word": w, "start": round(t, 3), "end": round(t + d, 3)})
            t += d
    return out


def build(theme_id: str = "story-time") -> dict:
    theme = load_theme(theme_id)
    scenes = json.loads(json.dumps(SCENES))

    misses = []
    for s in scenes:
        for e in s["elements"]:
            if not inline_icon_paths(e):
                misses.append(e["params"].get("concept"))
    if misses:
        print(f"  icon misses (fall back to enclosure): {misses}")

    sb = Storyboard(
        fps=FPS, width=1080, height=1920,
        theme_id=theme.id, theme_version=theme.version,
        audio_duration=59.0, scenes=scenes, words=words_for(SCENES), credits=[],
    )
    doc = sb.model_dump(mode="json", by_alias=True)
    doc["theme"] = theme.model_dump(mode="json")
    return doc


if __name__ == "__main__":
    out = ROOT / "fixtures" / "storyboard.story.json"
    doc = build(sys.argv[1] if len(sys.argv) > 1 else "story-time")
    out.write_text(json.dumps(doc, indent=1))
    print(f"wrote {out.relative_to(ROOT)}  scenes={len(doc['scenes'])} "
          f"words={len(doc['words'])}")
