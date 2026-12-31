"""Build the children's story: narration audio + layered scene data.

Designed for ages 2-5, against the evidence rather than against taste:

* **A fixed carrier frame with one varying slot.** Repetition with a stable
  frame is the strongest device available here: same-story repetition produces
  a large retention effect, while a different-story group with *identical*
  exposure counts performs at chance. So this is "Wheels on the Bus" shaped --
  one refrain, one thing that changes each time.
* **Three beats, not seven.** A 3-year-old's ceiling is a primitive narrative:
  something happens -> someone acts -> a consequence. Goal/attempt/resolution
  comprehension does not arrive until 5-6.
* **3-7 word sentences, every word pointable-at.** No abstract nouns, no
  process verbs, no "not X but Y" constructions.
* **Questions with real gaps after them.** Prerecorded video cannot be
  contingent, and video that merely *looks* interactive does not teach. The gap
  exists to recruit the caregiver, who can be.
* **Counting and sound words carry the teaching load in speech**, because song
  helps attention but tends to lose to speech at first encoding.

Narration is KokoroTTS with the theme's voice blend -- a weight-normalized
element-wise average of two (510,1,256) style arrays. Word timings come from the
real measured duration of each line, so captions stay locked to the voice.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.soul_gen.theme import load_theme  # noqa: E402
from src.soul_gen.tts_kokoro import KokoroNarrator, Sentence, VoiceConfig  # noqa: E402

FPS = 30
PUB = ROOT / "render" / "public"
AUDIO_DIR = PUB / "audio"

# --------------------------------------------------------------- the story
# "One Little Cloud" -- a counting/cumulative tale.
# Carrier frame: "Little Cloud goes squeeze!" -> N drops -> "can you...?"
# The varying slot is the number: 1, 2, then all of it.
# Each entry: (spoken line, on-screen word, art beat, is_question)
LINES = [
    # BEAT 1 -- something happens: the cloud has no rain
    ("Hello! I am Little Cloud.",       "Hello!",   "meet",  False),
    ("Little Cloud has no rain.",       None,       "meet",  False),
    ("Can you wave to Little Cloud?",   "Wave!",    "meet",  True),

    # refrain, first time -- one drop
    ("Little Cloud goes... squeeze!",   "Squeeze!", "try1",  False),
    ("One drop! Drip!",                 "1",        "drop1", False),
    ("Can you say drip?",               "Drip!",    "drop1", True),

    # refrain, second time -- two drops
    ("Little Cloud goes... squeeze!",   "Squeeze!", "try2",  False),
    ("Two drops! Drip, drop!",          "2",        "drop2", False),
    ("Can you count them? One, two!",   "1  2",     "drop2", True),

    # BEAT 2 -- someone acts: the big squeeze
    ("Now a big one. Ready?",           "Ready?",   "try3",  True),
    ("Squeeze, squeeze, SQUEEZE!",      "SQUEEZE!", "try3",  False),

    # BEAT 3 -- the consequence: rain, flowers, a happy cloud
    ("Rain! Rain! Rain!",               "Rain!",    "rain",  False),
    ("The flowers are drinking.",       None,       "rain",  False),
    ("Little Cloud is happy.",          "Happy!",   "happy", False),
    ("Bye bye, Little Cloud!",          "Bye bye!", "happy", True),
]


def build_audio(theme):
    """Synthesize with the theme's blended narrator.

    A question gets a much longer trailing pause: the child is meant to answer
    out loud and the caregiver to answer with them. That silence is the only
    contingency a prerecorded video can offer.
    """
    prof = theme.identity.tts_profile
    cfg = VoiceConfig(
        blend=[(b.voice, b.weight) for b in prof.blend] if prof.blend else None,
        voice=prof.voice, speed=prof.speed, pause=prof.pause,
    )
    narrator = KokoroNarrator(cfg)

    sentences = [
        Sentence(
            text=text,
            speed=prof.speed - 0.05 if "SQUEEZE" in text else None,
            pause_after=1.7 if is_q else prof.pause,
        )
        for text, _, _, is_q in LINES
    ]

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    out = AUDIO_DIR / "story.wav"
    total, spans = narrator.to_wav(sentences, out)

    durs = []
    for i, (lo, _hi) in enumerate(spans):
        nxt = spans[i + 1][0] if i + 1 < len(spans) else total
        durs.append(nxt - lo)
    return durs, total


def scenes_for(durs):
    """Scene boundaries follow the real audio, so picture and voice cannot drift."""
    out, t = [], 0.0
    for (text, word, beat, is_q), d in zip(LINES, durs):
        out.append({"start": round(t, 3), "end": round(t + d, 3),
                    "caption": text, "word": word, "beat": beat, "question": is_q})
        t += d
    return out


def words_for(scenes):
    """Spread each line's words across its own measured duration, stopping
    before the answer-gap so the caption is not still crawling in silence."""
    out = []
    for s in scenes:
        ws = s["caption"].split()
        span = (s["end"] - s["start"]) * (0.62 if s["question"] else 0.88)
        step = span / max(1, len(ws))
        t = s["start"]
        for w in ws:
            out.append({"word": w, "start": round(t, 3), "end": round(t + step, 3)})
            t += step
    return out


# ---------------------------------------------------------- the picture book
G = "story/"


def _bg(sky, far, near):
    """Over-sized, overlapping bands. Parallax shifts layers sideways, so a band
    sized exactly to the frame would reveal the paper behind it."""
    return [
        {"src": G + sky,  "depth": 0.05, "x": -80, "y": -80,
         "w": 1240, "h": 1300, "motion": "none"},
        {"src": G + far,  "depth": 0.25, "x": -80, "y": 340,
         "w": 1240, "h": 1560, "motion": "none"},
        {"src": G + near, "depth": 0.6,  "x": -80, "y": 260,
         "w": 1240, "h": 1800, "motion": "none"},
    ]


GREEN = ("sky_day.png", "hills_far_green.png", "hills_near_green.png")
DRY   = ("sky_day.png", "hills_far_dry.png", "hills_near_dry.png")
WET   = ("sky_grey.png", "hills_far_green.png", "hills_near_green.png")

# The cloud sits centred and face-on in every beat. Direct-to-camera gaze is
# the cheapest ostensive cue there is, and matched gaze is what lets a toddler
# imitate from video nearly as well as from life.
CLOUD = {"depth": 0.4, "x": 240, "y": 470, "w": 620, "h": 460, "motion": "bob"}


def art_for(beat: str):
    if beat == "meet":
        return (_bg(*DRY) + [{"src": G + "cloud_calm.png", **CLOUD}], [], 0.25)

    if beat in ("try1", "try2"):
        return (_bg(*DRY) + [{"src": G + "cloud_squeeze.png", **CLOUD}],
                [{"kind": "sparkle", "x": 540, "y": 700, "w": 300,
                  "role": "emphasis", "at": 0.4}], 0.4)

    if beat == "try3":
        return (_bg(*DRY) + [{"src": G + "cloud_squeeze.png", **CLOUD}],
                [{"kind": "sparkle", "x": 360, "y": 660, "w": 340,
                  "role": "emphasis", "at": 0.25},
                 {"kind": "sparkle", "x": 730, "y": 720, "w": 340,
                  "role": "accent", "at": 0.55}], 0.55)

    if beat == "drop1":
        return (_bg(*DRY) + [
            {"src": G + "cloud_calm.png", **CLOUD},
            {"src": G + "drop.png", "depth": 0.5, "x": 480, "y": 1000,
             "w": 120, "h": 165, "motion": "popIn", "delay": 0.1},
        ], [], 0.3)

    if beat == "drop2":
        return (_bg(*DRY) + [
            {"src": G + "cloud_calm.png", **CLOUD},
            {"src": G + "drop.png", "depth": 0.5, "x": 360, "y": 1000,
             "w": 120, "h": 165, "motion": "popIn", "delay": 0.1},
            {"src": G + "drop.png", "depth": 0.5, "x": 600, "y": 1000,
             "w": 120, "h": 165, "motion": "popIn", "delay": 0.55},
        ], [], 0.3)

    if beat == "rain":
        return (_bg(*WET) + [
            {"src": G + "cloud_happy.png", **CLOUD},
            {"src": G + "rain.png", "depth": 0.3, "x": 40, "y": 820,
             "w": 1000, "h": 900, "motion": "fall"},
        ], [{"kind": "sparkle", "x": 250, "y": 1260, "w": 300,
             "role": "hero", "at": 0.7}], 0.35)

    # happy: rainbow up, flowers drinking, cloud beaming
    return (_bg(*GREEN) + [
        {"src": G + "rainbow.png", "depth": 0.2, "x": 0, "y": 720,
         "w": 1080, "h": 620, "motion": "riseIn", "delay": 0.2},
        {"src": G + "cloud_happy.png", **CLOUD},
    ], [{"kind": "heart", "x": 540, "y": 1380, "w": 240,
         "role": "accent", "at": 0.8}], 0.3)


def main():
    theme = load_theme("story-time")
    print("synthesizing narration (Kokoro, blended voice)...")
    durs, total = build_audio(theme)
    print(f"  {len(durs)} lines, {total:.1f}s total")

    scenes = scenes_for(durs)
    shots = []
    for s in scenes:
        layers, ink, push = art_for(s["beat"])
        shots.append({
            "start": s["start"], "end": s["end"], "caption": s["caption"],
            "headline": s["word"], "question": s["question"],
            "layers": layers, "ink": ink, "cameraPush": push,
        })

    doc = {
        "fps": FPS, "width": 1080, "height": 1920,
        "theme": theme.model_dump(mode="json"),
        "audio": "audio/story.wav",
        "audio_duration": round(total, 3),
        "scenes": shots,
        "words": words_for(scenes),
    }
    out = ROOT / "fixtures" / "story.video.json"
    out.write_text(json.dumps(doc, indent=1))

    longest = max(len(l[0].split()) for l in LINES)
    print(f"wrote {out.relative_to(ROOT)}  scenes={len(shots)} "
          f"duration={total:.1f}s  longest line={longest} words")


if __name__ == "__main__":
    main()
