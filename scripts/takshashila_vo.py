"""Narration for the Takshashila reel.

The picture was authored elsewhere; this only adds voice. Cue starts are the
reel's own measured beat boundaries, so the voice lands on the visual it
describes.

NOTE ON ACCURACY. This is the operator's script, recorded as written. Three
claims in it are flagged as unsupported in docs/india-research.md:

  * "the first university" -- Takshashila had no corporate structure, faculty
    or degrees; the scholarly position is that it was a place where teachers
    taught, not an institution. Nalanda is the one with institutional evidence.
  * "more than ten thousand" students and "sixty-four subjects" -- these
    numbers come from later traditional texts, not contemporaneous sources.
  * "seven hundred years before Oxford" -- the 700 BCE date is not
    archaeologically supported; Bhir Mound dates to roughly the 6th-5th c. BCE.

The documented and genuinely interesting part is the part the script already
leads with: no exams, no degrees, no fees, and the teacher deciding when a
student was finished.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.voice_over import Cue, run  # noqa: E402
from src.soul_gen.tts_kokoro import VoiceConfig  # noqa: E402

VIDEO = ROOT / "videos" / "Takshashila Reel.mp4"
OUT = ROOT / "videos" / "Takshashila Reel - voiced.mp4"

# Beat starts measured from the reel itself (frame-difference sampling), which
# matches the authored scene starts in the script.
CUES = [
    Cue(0.0, "Seven hundred years before Oxford, there was a university in "
             "India. It had no exams. No degrees. And no fees.", "neutral"),

    Cue(4.5, "Takshashila. Today it's a ruin in Punjab, Pakistan. Then, it was "
             "the crossroads where the Silk Road met the road to the Ganges.",
        "neutral"),

    Cue(10.0, "Students walked for months to get there. From Persia. From "
              "Greece. From Babylon. From China. At its height, more than ten "
              "thousand of them.", "neutral"),

    Cue(16.5, "Sixty-four subjects. Medicine. Law. Astronomy. Grammar. "
              "Warfare. And yes, elephant lore was a degree subject.",
        "neutral"),

    Cue(24.0, "There was no entrance exam, no graduation, no tuition. Your "
              "teacher simply decided when you were finished. You paid what "
              "you could, whenever you could, or never.", "neutral"),

    Cue(30.0, "Panini studied here, and wrote a grammar so precise that "
              "computer scientists still read it. Chanakya taught here, then "
              "engineered an empire. Jivaka trained here, and became the "
              "Buddha's physician.", "neutral"),

    Cue(38.0, "Then, around five hundred C E, wave after wave of invasion "
              "emptied the city. The libraries were never rebuilt.", "gentle"),

    Cue(42.0, "The ruins are still there. You can walk them today.", "gentle"),
]

# Low and unhurried, per the brief. am_michael measures 118 Hz with a wide
# 8.5-semitone range -- documentary register rather than the bright narration
# the children's theme uses.
VOICE = VoiceConfig(voice="am_michael", speed=0.94, pause=0.28)


if __name__ == "__main__":
    run(VIDEO, CUES, OUT, VOICE, keep_wav=ROOT / "videos" / "takshashila.wav",
        stretch=True)
