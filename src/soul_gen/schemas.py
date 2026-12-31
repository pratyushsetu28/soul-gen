"""The primitive catalog and storyboard contract.

DEF-0001 (self-containment) is the governing rule: every primitive computes
ALL its own pixels from *semantic* params -- positions, counts, labels, enums --
and never consumes a raw sub-part coordinate the LLM would have to invent.
`arrow`'s from/to is the single deliberate exception.

DEF-0003 (semantic color): the director emits a `role`, never a hex. Hex is
exactly "a raw value the LLM would have to invent"; inventing it produces the
color analog of the tangle -- mud, clash, unreadable ink.
"""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .theme import ColorRole

# --- caps (Mayer/Sweller cognitive load) ----------------------------------
MAX_LABEL_WORDS = 3
MAX_ELEMENTS_PER_SCENE = 7
MAX_QUANTITY_DOTS = 200
MAX_KINETIC_WORDS = 6      # kineticText *replaces* prose, so it earns more room
MAX_NON_NEUTRAL_ROLES = 3  # the color analog of the element cap
MAX_EMPHASIS_PER_SCENE = 1

Zone = Literal[
    "safe", "fullBleed", "hero", "thirdUpper", "thirdLower", "leftHalf", "rightHalf"
]


class P(BaseModel):
    """Base for every primitive param block."""
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


def _check_label(v: str | None, field: str = "label") -> str | None:
    if v is not None and len(v.split()) > MAX_LABEL_WORDS:
        raise ValueError(
            f"{field} {v!r} exceeds {MAX_LABEL_WORDS} words (cognitive-load cap)"
        )
    return v


class Labeled(P):
    label: str | None = None

    @model_validator(mode="after")
    def _label_cap(self):
        _check_label(self.label)
        return self


# --- ML-diagram primitives (9) -------------------------------------------

class TokenRowP(Labeled):
    kind: Literal["tokenRow"] = "tokenRow"
    x: float
    y: float
    tokens: list[str] = Field(min_length=1, max_length=12)
    highlightIdx: int | None = None
    highlightRole: ColorRole = "emphasis"


class LabeledBoxP(Labeled):
    kind: Literal["labeledBox"] = "labeledBox"
    x: float
    y: float
    w: float
    h: float
    dimTag: str | None = None


class ArrowP(P):
    kind: Literal["arrow"] = "arrow"
    frm: tuple[float, float] = Field(alias="from")  # the one DEF-0001 exception
    to: tuple[float, float]
    style: Literal["solid", "dashed", "crossed"] = "solid"
    label: str | None = None

    @model_validator(mode="after")
    def _label_cap(self):
        _check_label(self.label)
        return self


class DimStackP(P):
    kind: Literal["dimStack"] = "dimStack"
    x: float
    y: float
    cells: int = Field(ge=1, le=24)
    badge: str | None = None


class WeightedFanP(P):
    kind: Literal["weightedFan"] = "weightedFan"
    x: float
    y: float
    tokens: list[str] = Field(min_length=2, max_length=10)
    focusIdx: int = Field(ge=0)
    weights: list[float] | None = None
    focusRole: ColorRole = "subject"
    arcRole: ColorRole = "muted"

    @model_validator(mode="after")
    def _focus_in_range(self):
        if self.focusIdx >= len(self.tokens):
            raise ValueError("focusIdx out of range of tokens")
        if self.weights is not None and len(self.weights) != len(self.tokens):
            raise ValueError("weights must be the same length as tokens")
        return self


class HeatGridP(P):
    kind: Literal["heatGrid"] = "heatGrid"
    x: float
    y: float
    rows: int = Field(ge=1, le=16)
    cols: int = Field(ge=1, le=16)
    values: list[list[float]]
    mask: Literal["none", "causal"] = "none"
    scaleRole: ColorRole = "quantity"
    maskRole: ColorRole = "muted"

    @model_validator(mode="after")
    def _shape(self):
        if len(self.values) != self.rows or any(len(r) != self.cols for r in self.values):
            raise ValueError("values shape must match rows x cols")
        return self


class ParallelHeadsP(P):
    kind: Literal["parallelHeads"] = "parallelHeads"
    x: float
    y: float
    count: int = Field(ge=2, le=12)
    mergeLabel: str | None = None


class StackP(Labeled):
    kind: Literal["stack"] = "stack"
    x: float
    y: float
    count: int = Field(ge=2, le=12)
    badge: str | None = None


class BarItem(P):
    label: str
    value: float


class BarCompareP(P):
    kind: Literal["barCompare"] = "barCompare"
    x: float
    y: float
    items: list[BarItem] = Field(min_length=2, max_length=6)
    highlightIdx: int = Field(ge=0)
    deltaLabel: str | None = None
    highlightRole: ColorRole = "hero"
    baseRole: ColorRole = "muted"

    @model_validator(mode="after")
    def _idx(self):
        if self.highlightIdx >= len(self.items):
            raise ValueError("highlightIdx out of range of items")
        return self


# --- storytelling props (8) ----------------------------------------------

class FigureP(Labeled):
    kind: Literal["figure"] = "figure"
    x: float
    y: float
    pose: Literal["stand", "point", "think"] = "stand"


class SpotlightP(Labeled):
    kind: Literal["spotlight"] = "spotlight"
    x: float
    y: float
    r: float = Field(gt=0)


class ConnectorP(P):
    kind: Literal["connector"] = "connector"
    x: float
    y: float
    dir: Literal["h", "v"] = "h"
    fromLabel: str
    toLabel: str
    relLabel: str | None = None
    fromShape: Literal["box", "circle", "blob"] = "box"
    toShape: Literal["box", "circle", "blob"] = "box"


class BeforeAfterP(P):
    kind: Literal["beforeAfter"] = "beforeAfter"
    x: float
    y: float
    beforeLabel: str
    afterLabel: str
    struck: bool = True
    beforeRole: ColorRole = "villain"
    afterRole: ColorRole = "hero"


class EnclosureP(Labeled):
    kind: Literal["enclosure"] = "enclosure"
    x: float
    y: float
    w: float
    h: float
    shape: Literal["blob", "brace"] = "blob"


class IconKitP(Labeled):
    kind: Literal["iconKit"] = "iconKit"
    x: float
    y: float
    icon: Literal["scale", "lock", "funnel"]


class IconP(Labeled):
    """Open-set concept. The director writes only `concept`; the storyboard
    stage inlines the resolved glyph's normalized 0..1 polylines into `paths`,
    so the geometry travels with the element (DEF-0001) and the director never
    carries 7k glyphs."""
    kind: Literal["icon"] = "icon"
    x: float
    y: float
    size: float = 120
    concept: str
    paths: list[list[tuple[float, float]]] | None = None


class QuantityDotsP(P):
    kind: Literal["quantityDots"] = "quantityDots"
    x: float
    y: float
    count: int = Field(ge=1, le=MAX_QUANTITY_DOTS)
    cols: int | None = Field(default=None, ge=1, le=40)
    compareCount: int | None = Field(default=None, ge=1, le=MAX_QUANTITY_DOTS)
    groupLabel: str | None = None
    compareLabel: str | None = None


# --- v2 additions (5) -----------------------------------------------------

class Annotation(P):
    """Ink drawn on top of a photo. Positions are in 0..1 NORMALIZED IMAGE
    SPACE, never pixels -- that is what makes 'circle the thing upper-left'
    expressible without the LLM inventing a coordinate in someone else's
    picture. Resolution-independent by construction."""
    kind: Literal["circle", "arrow", "underline", "bracket", "label", "crossOut"]
    atX: float = Field(ge=0, le=1)
    atY: float = Field(ge=0, le=1)
    atW: float | None = Field(default=None, ge=0, le=1)
    atH: float | None = Field(default=None, ge=0, le=1)
    text: str | None = None
    role: ColorRole = "emphasis"


class AssetBase(P):
    x: float
    y: float
    w: float
    h: float
    subject: str = Field(min_length=1)
    assetRef: str | None = None  # minted by asset_fetch, never by the LLM
    fit: Literal["cover", "contain", "fullBleed", "circleCrop"] = "cover"
    frame: Literal["none", "drawn", "torn", "polaroid", "tape"] | None = None
    treatment: Literal["theme", "duotone", "halftone", "mono", "full"] = "theme"
    kenBurns: Literal["none", "pushIn", "pullOut", "panL", "panR"] = "none"
    annotate: list[Annotation] = []
    src: str | None = None  # resolved local path, filled by asset_fetch

    @model_validator(mode="after")
    def _subject_cap(self):
        if len(self.subject.split()) > 6:
            raise ValueError(f"subject {self.subject!r} exceeds 6 words")
        return self


class PhotoP(AssetBase):
    kind: Literal["photo"] = "photo"
    asserts: bool = False


class IllustrationP(AssetBase):
    kind: Literal["illustration"] = "illustration"
    styleKey: str | None = None
    asserts: bool = False


class CounterP(P):
    kind: Literal["counter"] = "counter"
    x: float
    y: float
    frm: float = Field(alias="from")
    to: float
    suffix: str | None = None
    prefix: str | None = None
    decimals: int = Field(0, ge=0, le=3)
    label: str | None = None

    @model_validator(mode="after")
    def _label_cap(self):
        _check_label(self.label)
        return self


class TimelinePoint(P):
    label: str
    atFrac: float = Field(ge=0, le=1)


class TimelineTrackP(P):
    kind: Literal["timelineTrack"] = "timelineTrack"
    x: float
    y: float
    w: float
    points: list[TimelinePoint] = Field(min_length=2, max_length=8)
    nowFrac: float | None = Field(default=None, ge=0, le=1)


class KineticTextP(P):
    """Deliberate on-screen headline. Capped at 6 words rather than 3: it
    *replaces* narration on screen instead of annotating a shape."""
    kind: Literal["kineticText"] = "kineticText"
    x: float
    y: float
    text: str
    motion: Literal["riseIn", "snapIn", "drawUnderline", "scaleShout", "typeOn"] = "riseIn"
    size: Literal["sm", "md", "lg", "xl"] = "lg"

    @model_validator(mode="after")
    def _word_cap(self):
        if len(self.text.split()) > MAX_KINETIC_WORDS:
            raise ValueError(
                f"kineticText {self.text!r} exceeds {MAX_KINETIC_WORDS} words"
            )
        return self


PrimitiveParams = Annotated[
    Union[
        TokenRowP, LabeledBoxP, ArrowP, DimStackP, WeightedFanP, HeatGridP,
        ParallelHeadsP, StackP, BarCompareP,
        FigureP, SpotlightP, ConnectorP, BeforeAfterP, EnclosureP, IconKitP,
        IconP, QuantityDotsP,
        PhotoP, IllustrationP, CounterP, TimelineTrackP, KineticTextP,
    ],
    Field(discriminator="kind"),
]

ASSET_KINDS = {"photo", "illustration"}
PRIMITIVE_KINDS = 22


class DiagramElement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    params: PrimitiveParams
    role: ColorRole = "neutral"
    zone: Zone = "safe"
    claim_ids: list[str] = []


class SceneCamera(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["none", "pushIn", "pullOut", "panTo", "whipTo"] = "none"
    target: str | None = None
    amount: float = Field(0.5, ge=0, le=1)


class Loop(BaseModel):
    """An open loop: a motif introduced at the curiosity gap and paid off at
    the mechanism, so the viewer has a reason to stay."""
    model_config = ConfigDict(extra="forbid")
    state: Literal["open", "carry", "close"]
    motifId: str


Template = Literal[
    "titleImpact", "questionCard", "splitContrast", "stackedSteps", "centerDiagram",
    "photoAnnotated", "dataReveal", "timelineWalk", "quoteCard", "buttonClose",
]

Beat = Literal[
    "hook", "curiosity_gap", "villain", "reframe", "mechanism", "payoff", "close"
]


class Scene(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    beat: Beat | None = None
    caption: str = ""
    template: Template = "centerDiagram"
    mood: Literal["calm", "tense", "revelation", "payoff", "neutral"] = "neutral"
    camera: SceneCamera = SceneCamera()
    loop: Loop | None = None
    headline: str | None = None
    transitionOut: str | None = None
    elements: list[DiagramElement] = []

    @model_validator(mode="after")
    def _caps(self):
        if self.end <= self.start:
            raise ValueError(f"scene end {self.end} must exceed start {self.start}")
        if len(self.elements) > MAX_ELEMENTS_PER_SCENE:
            raise ValueError(
                f"{len(self.elements)} elements exceeds the cap of "
                f"{MAX_ELEMENTS_PER_SCENE} (cognitive load)"
            )
        # DEF-0003 scarcity: color must stay meaningful.
        non_neutral = {e.role for e in self.elements if e.role != "neutral"}
        if len(non_neutral) > MAX_NON_NEUTRAL_ROLES:
            raise ValueError(
                f"scene uses {len(non_neutral)} non-neutral roles "
                f"{sorted(non_neutral)}; cap is {MAX_NON_NEUTRAL_ROLES}"
            )
        emphasis = sum(1 for e in self.elements if e.role == "emphasis")
        if emphasis > MAX_EMPHASIS_PER_SCENE:
            raise ValueError(
                f"scene uses `emphasis` on {emphasis} elements; cap is "
                f"{MAX_EMPHASIS_PER_SCENE} (emphasis must stay scarce to mean anything)"
            )
        return self


class WordTiming(BaseModel):
    model_config = ConfigDict(extra="forbid")
    word: str
    start: float
    end: float


class Storyboard(BaseModel):
    """What render.py emits and Remotion consumes."""
    model_config = ConfigDict(extra="forbid")
    fps: int = 30
    width: int = 1080
    height: int = 1920
    theme_id: str
    theme_version: int = 1
    audio_duration: float = Field(gt=0)
    scenes: list[Scene] = Field(min_length=1)
    words: list[WordTiming] = []
    credits: list[str] = []

    @model_validator(mode="after")
    def _monotonic(self):
        for a, b in zip(self.scenes, self.scenes[1:]):
            if b.start < a.start:
                raise ValueError("scene starts must be monotonic")
        return self
