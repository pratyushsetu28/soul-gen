"""Story documents: a narrated, illustrated video described as data.

This is the generic path. Nothing here knows about clouds, children, or any
particular subject -- a story is a cast, some settings, and a script, and the
builder turns any such file into narration plus timed scene layers. The theme
supplies the voice and the look; the story supplies the words and the staging.

Two audiences are already very different in what they need, and both are
expressible here without a code change:

* a preschool story wants a fixed carrier frame, 3-7 word lines, and real
  silences after questions for a caregiver to fill
* an adult story wants longer lines, no answer-gaps, and a colder palette

Those differences live in the story file and the theme, not in this module.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

STORIES_DIR = Path(__file__).resolve().parents[2] / "stories"

Motion = Literal["none", "bob", "drift", "fall", "sway", "riseIn", "popIn"]
InkKind = Literal["circle", "arrow", "underline", "sparkle", "heart"]


class StoryError(ValueError):
    """A story file is malformed, or refers to something it never declared."""


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Placement(Strict):
    """Where a character stands, and how it moves. Sizes are in canvas units."""
    x: float = 0
    y: float = 0
    w: float = 400
    h: float = 400
    depth: float = Field(0.5, ge=0, le=1)
    motion: Motion = "none"


class Character(Strict):
    poses: dict[str, str] = Field(min_length=1)
    place: Placement = Placement()


class Setting(Strict):
    """A backdrop.

    Two shapes, because two kinds of scene need different things:

    * `html` -- an HTML/CSS artboard rendered live at 1080x1920. Remotion
      draws in headless Chrome, so this is the renderer's *native* format:
      no export step, no raster round-trip, and the visual stays editable as
      text. Correct for anything typographic, tabular, or laid out.
    * `full` -- one full-frame image. Correct for a map, a photograph, or
      generated artwork. Splitting such an image across parallax bands tiles
      it and looks broken.
    * `sky`/`far`/`near` -- a layered landscape, where each band moves at its
      own depth. Bands are over-sized and overlapping because parallax shifts
      them sideways.
    """
    html: str | None = None
    full: str | None = None
    sky: str | None = None
    far: str | None = None
    near: str | None = None

    @model_validator(mode="after")
    def _one_shape(self):
        layered = [self.sky, self.far, self.near]
        chosen = sum([bool(self.html), bool(self.full), any(layered)])
        if chosen > 1:
            raise ValueError(
                "a setting is exactly one of `html`, `full`, or sky/far/near"
            )
        if chosen == 0:
            raise ValueError("a setting needs `html`, `full`, or sky/far/near")
        if any(layered) and not all(layered):
            raise ValueError("a layered setting needs all of sky, far and near")
        return self


class InkMark(Strict):
    kind: InkKind
    x: float
    y: float
    w: float | None = None
    h: float | None = None
    role: str = "accent"
    at: float = 0.5


class Prop(Strict):
    """Either a cast member in a pose, or a raw layer image."""
    char: str | None = None
    pose: str | None = None
    layer: str | None = None
    x: float | None = None
    y: float | None = None
    w: float | None = None
    h: float | None = None
    depth: float | None = None
    motion: Motion | None = None
    delay: float = 0.0

    @model_validator(mode="after")
    def _one_source(self):
        if bool(self.char) == bool(self.layer):
            raise ValueError("a prop needs exactly one of `char` or `layer`")
        if self.char and not self.pose:
            raise ValueError(f"prop char={self.char!r} needs a `pose`")
        return self


class Source(Strict):
    """Where a claim comes from. `url` is optional so an offline book cite is
    expressible, but *something* citable is always required."""
    cite: str = Field(min_length=3)
    url: str | None = None
    note: str | None = None


class Line(Strict):
    """One spoken line and the picture that accompanies it."""
    say: str = Field(min_length=1)
    # Every line asserting a fact must cite. An LLM writing history will
    # confidently reproduce fabricated quotes ("let them eat cake") and
    # debunked myths (Nero's fiddle) because they are heavily represented in
    # training data as repeated assertions -- so the citation is not paperwork,
    # it is the only thing standing between the pipeline and that failure.
    sources: list[Source] = []
    # False for narration that carries no factual claim ("So what happened?").
    factual: bool = True
    show: str | None = None       # optional on-screen word
    ask: bool = False             # leave a real gap for an answer
    slow: bool = False            # deprecated: prefer `delivery: slow`
    # how the line is spoken. Varying this across a story is what stops the
    # narration sounding flat -- one rate for every line is what makes it dull.
    delivery: Literal["excited", "bright", "neutral", "gentle", "slow"] | None = None
    set: str | None = None        # which backdrop
    # Diagram primitives for this line, in the 22-kind vocabulary
    # (counter, barCompare, quantityDots, timelineTrack, kineticText, ...).
    # Validated by schemas.DiagramElement at build time, so a malformed chart
    # fails before render rather than drawing nothing.
    diagram: list[dict] = []
    props: list[Prop] = []
    ink: list[InkMark] = []
    push: float = Field(0.0, ge=0, le=1)

    # A cast member's pose is given by its own name as a key, e.g. `cloud: sad`.
    # Kept out of the strict field set and captured in `poses` at load time.
    poses: dict[str, str] = {}


class StoryDoc(Strict):
    id: str
    title: str
    theme: str
    age_range: tuple[int, int] | None = None
    # Human-in-the-loop. YouTube's inauthentic-content policy targets
    # automation *without* human editorial input, and enforcement has deleted
    # multi-million-subscriber channels. `approved_by` is the record that a
    # person read this script and stands behind it; `build_story` refuses to
    # render without it.
    approved_by: str | None = None
    approved_on: str | None = None
    cast: dict[str, Character] = {}
    settings: dict[str, Setting] = {}
    script: list[Line] = Field(min_length=1)

    def check_sources(self) -> list[str]:
        """Every factual line must cite. Returns violations rather than raising,
        so a draft can be written and reviewed before it is renderable."""
        missing = []
        for i, line in enumerate(self.script):
            if line.factual and not line.sources:
                missing.append(f"line {i}: {line.say[:60]!r} asserts a fact but cites nothing")
        return missing

    def check_references(self) -> None:
        """Fail loud on a typo'd pose or setting. A story that silently drops a
        character renders a video with a hole in it, which is far worse than a
        load error.

        Called by `load_story` rather than as a model validator: Pydantic wraps
        validator exceptions in ValidationError, which would bury the specific,
        actionable message below."""
        errors: list[str] = []
        for i, line in enumerate(self.script):
            if line.set and line.set not in self.settings:
                errors.append(f"line {i}: unknown setting {line.set!r}")
            for name, pose in line.poses.items():
                if name not in self.cast:
                    errors.append(f"line {i}: unknown character {name!r}")
                elif pose not in self.cast[name].poses:
                    errors.append(
                        f"line {i}: character {name!r} has no pose {pose!r} "
                        f"(has {sorted(self.cast[name].poses)})"
                    )
            for p in line.props:
                if p.char and p.char not in self.cast:
                    errors.append(f"line {i}: prop uses unknown character {p.char!r}")
                elif p.char and p.pose not in self.cast[p.char].poses:
                    errors.append(f"line {i}: {p.char!r} has no pose {p.pose!r}")
        if errors:
            raise StoryError(
                f"story {self.id!r} has broken references:\n  - " + "\n  - ".join(errors)
            )


def load_story(story_id: str, stories_dir: Path | None = None) -> StoryDoc:
    d = stories_dir or STORIES_DIR
    path = d / f"{story_id}.yaml"
    if not path.exists():
        available = sorted(p.stem for p in d.glob("*.yaml"))
        raise StoryError(f"unknown story {story_id!r}; available: {available}")

    raw = yaml.safe_load(path.read_text()) or {}
    if raw.get("id") != path.stem:
        raise StoryError(f"story id {raw.get('id')!r} must equal filename stem {path.stem!r}")

    # Pull cast-pose keys (`cloud: sad`) out of each line into `poses`, so the
    # story file can read naturally while the model stays strict.
    known = set(Line.model_fields) - {"poses"}
    cast_names = set(raw.get("cast") or {})
    for line in raw.get("script") or []:
        poses = {k: v for k, v in list(line.items()) if k not in known and k in cast_names}
        for k in poses:
            line.pop(k)
        line["poses"] = poses
        unknown = set(line) - set(Line.model_fields)
        if unknown:
            raise StoryError(
                f"story {path.stem!r}: unknown key(s) {sorted(unknown)} in a script "
                f"line. Cast members are {sorted(cast_names)}."
            )

    doc = StoryDoc.model_validate(raw)
    doc.check_references()
    return doc


def list_stories(stories_dir: Path | None = None) -> list[str]:
    d = stories_dir or STORIES_DIR
    return sorted(p.stem for p in d.glob("*.yaml")) if d.exists() else []


# --------------------------------------------------------------- staging

def layers_for_line(story: StoryDoc, line: Line) -> list[dict[str, Any]]:
    """One line -> the ordered layer stack that renders it."""
    out: list[dict[str, Any]] = []

    if line.set:
        s = story.settings[line.set]
        if s.html:
            out.append({"html": s.html, "depth": 0.15, "x": 0, "y": 0,
                        "w": 1080, "h": 1920, "motion": "none"})
            return _props(story, line, out)
        if s.full:
            # a single composed image: fill the frame, and let the camera push
            # supply the motion rather than faking parallax between copies
            out.append({"src": s.full, "depth": 0.15, "x": 0, "y": 0,
                        "w": 1080, "h": 1920, "motion": "none"})
            return _props(story, line, out)
        # Each hill PNG is transparent above its own ridge and fully opaque
        # from ~64% (far) / ~77% (near) down its canvas. Placement must put the
        # NEAR band's opaque region above where the FAR band's ends, or the
        # paper shows through as a horizontal seam. Both run past the bottom of
        # the 1920 frame, and all bands overhang horizontally because parallax
        # shifts them sideways.
        out += [
            {"src": s.sky,  "depth": 0.05, "x": -80, "y": -80,
             "w": 1240, "h": 1300, "motion": "none"},
            {"src": s.far,  "depth": 0.25, "x": -80, "y": 200,
             "w": 1240, "h": 1700, "motion": "none"},
            {"src": s.near, "depth": 0.60, "x": -80, "y": 120,
             "w": 1240, "h": 1900, "motion": "none"},
        ]

    return _props(story, line, out)


def _props(story: StoryDoc, line: Line, out: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for name, pose in line.poses.items():
        c = story.cast[name]
        p = c.place
        out.append({
            "src": c.poses[pose], "depth": p.depth,
            "x": p.x, "y": p.y, "w": p.w, "h": p.h, "motion": p.motion,
        })

    for prop in line.props:
        if prop.layer:
            out.append({
                "src": prop.layer, "depth": prop.depth or 0.5,
                "x": prop.x or 0, "y": prop.y or 0,
                "w": prop.w or 400, "h": prop.h or 400,
                "motion": prop.motion or "none", "delay": prop.delay,
            })
        else:
            c = story.cast[prop.char]  # type: ignore[index]
            base = c.place
            out.append({
                "src": c.poses[prop.pose],  # type: ignore[index]
                "depth": prop.depth if prop.depth is not None else base.depth,
                "x": prop.x if prop.x is not None else base.x,
                "y": prop.y if prop.y is not None else base.y,
                "w": prop.w if prop.w is not None else base.w,
                "h": prop.h if prop.h is not None else base.h,
                "motion": prop.motion or base.motion,
                "delay": prop.delay,
            })
    return out
