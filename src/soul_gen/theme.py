"""Theme = content identity + visual skin, in one file.

A theme is the unit the operator swaps per video series. It carries both
halves under one id: who the series is for and how it talks (`identity`),
and how it looks and moves (`skin`).

Load-time validation is deliberately strict and deliberately *early*: a
theme with illegible labels, indistinguishable roles, or a villain/hero pair
that collapses under colorblindness fails here, before a single token of LLM
spend. This mirrors the pipeline's own rule about putting the cheap gate
before the expensive thing.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .color import (
    CVD_KINDS,
    apca_contrast,
    delta_e_2000,
    derive_label_color,
    simulate_cvd,
)

THEMES_DIR = Path(__file__).resolve().parents[2] / "themes"

# --- thresholds -----------------------------------------------------------
LC_LABEL_MIN = 60.0      # hard: a label below this is not readable
LC_LABEL_TARGET = 75.0   # derive_label_color aims here
LC_INK_MIN = 45.0        # strokes are thin; treat like small text
DELTA_E_ROLE_MIN = 12.0  # below this, two roles read as one color
DELTA_E_CVD_MIN = 10.0   # villain/hero must survive CVD simulation

HEX_RE = r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$"

ColorRole = Literal[
    "neutral", "subject", "villain", "hero", "emphasis", "quantity",
    "contrastA", "contrastB", "muted", "accent", "surface", "warning",
]
ROLE_NAMES: tuple[str, ...] = (
    "neutral", "subject", "villain", "hero", "emphasis", "quantity",
    "contrastA", "contrastB", "muted", "accent", "surface", "warning",
)


class ThemeError(ValueError):
    """A theme file is malformed or fails a legibility/distinctness gate."""


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- identity -------------------------------------------------------------

class VoiceBlend(Strict):
    voice: str
    weight: float = Field(gt=0, le=1)


class TtsProfile(Strict):
    blend: list[VoiceBlend] | None = None
    voice: str | None = None
    speed: float = Field(0.90, ge=0.85, le=1.15)
    pause: float = Field(0.5, ge=0.0, le=3.0)

    @model_validator(mode="after")
    def _blend_xor_voice(self) -> "TtsProfile":
        if self.blend and self.voice:
            raise ValueError("tts_profile takes either `blend` or `voice`, never both")
        return self


class ThemeIdentity(Strict):
    series_name: str
    audience: str
    voice_notes: str
    domain_hint: str
    forbidden_moves: list[str] = []
    example_titles: list[str] = []
    tts_profile: TtsProfile


# --- skin -----------------------------------------------------------------

class Ground(Strict):
    base: str = Field(pattern=HEX_RE)
    texture: Literal["paper", "toothed", "graph", "dark_slate", "none"] = "paper"
    textureOpacity: float = Field(0.35, ge=0, le=1)
    vignette: float = Field(0.12, ge=0, le=1)
    grainSeed: int = 0


class Palette(Strict):
    fillAlpha: float = Field(0.12, ge=0, le=1)
    cvdSafeBy: Literal["hue", "texture", "both"] = "hue"
    roles: dict[str, str]

    @field_validator("roles")
    @classmethod
    def _all_roles_present(cls, v: dict[str, str]) -> dict[str, str]:
        import re
        missing = set(ROLE_NAMES) - set(v)
        if missing:
            raise ValueError(f"palette.roles missing: {sorted(missing)}")
        unknown = set(v) - set(ROLE_NAMES)
        if unknown:
            raise ValueError(f"palette.roles has unknown roles: {sorted(unknown)}")
        for name, hexv in v.items():
            if not re.match(HEX_RE, hexv):
                raise ValueError(f"palette.roles.{name} is not a hex color: {hexv!r}")
        return v


class Ink(Strict):
    color: str = Field(pattern=HEX_RE)
    widthScale: float = Field(1.0, ge=0.6, le=1.8)
    roughness: float = Field(1.2, ge=0, le=3)
    bowing: float = Field(1.0, ge=0, le=3)
    jitterSeed: int = 0
    pressureVariance: float = Field(0.25, ge=0, le=1)


class FontSpec(Strict):
    family: str
    weight: int = Field(400, ge=100, le=900)
    letterSpacing: float = 0.0
    sizeScale: float = Field(1.0, gt=0, le=3)


class CaptionStyle(Strict):
    backing: Literal["plate", "marker", "none"] = "plate"
    activeRole: ColorRole = "accent"
    spokenOpacity: float = Field(1.0, ge=0, le=1)
    upcomingOpacity: float = Field(0.55, ge=0, le=1)
    maxLines: int = Field(2, ge=1, le=3)
    fontSize: int = Field(34, ge=18, le=64)


class Typography(Strict):
    display: FontSpec
    body: FontSpec
    mono: FontSpec
    captionStyle: CaptionStyle


class MotionProfile(Strict):
    drawFraction: float = Field(0.72, gt=0, le=1)
    dwellGap: float = Field(0.06, ge=0, le=0.5)
    easing: Literal["linear", "outSketch", "springLoose", "snap"] = "outSketch"
    penNib: bool = True
    cameraIntensity: float = Field(0.6, ge=0, le=1)
    parallaxDepth: float = Field(0.4, ge=0, le=1)


TransitionKind = Literal[
    "cut", "inkWipe", "paperSlide", "maskGrow", "crossDissolve", "pageTurn", "flashCut"
]


class TransitionSpec(Strict):
    kind: TransitionKind = "cut"
    durationMs: int = Field(0, ge=0, le=1200)
    direction: Literal["left", "right", "up", "down"] | None = None


class TransitionSet(Strict):
    default: TransitionSpec = TransitionSpec()
    allowed: list[TransitionKind] = ["cut"]
    byBeatPair: dict[str, TransitionSpec] = {}

    @model_validator(mode="after")
    def _defaults_are_allowed(self) -> "TransitionSet":
        if self.default.kind not in self.allowed:
            raise ValueError(
                f"transitions.default.kind={self.default.kind!r} not in allowed {self.allowed}"
            )
        for pair, spec in self.byBeatPair.items():
            if spec.kind not in self.allowed:
                raise ValueError(
                    f"transitions.byBeatPair[{pair!r}].kind={spec.kind!r} not in allowed"
                )
        return self


class AssetPolicy(Strict):
    providers: list[Literal["local", "openverse", "wikimedia", "generated"]] = ["local"]
    allowed_licenses: list[str] = ["CC0", "CC-BY", "CC-BY-SA", "public-domain", "operator-owned"]
    allow_generated_photo: bool = False
    photo_treatment: Literal["duotone", "halftone", "mono", "full", "torn_paper"] = "duotone"
    photo_frame: Literal["none", "drawn", "torn", "polaroid", "tape"] = "drawn"
    illustration_style_prompt: str = ""
    max_photos_per_video: int = Field(6, ge=0, le=40)
    max_photo_fraction: float = Field(0.35, ge=0, le=1)
    showCredit: bool = True


class ThemeSkin(Strict):
    ground: Ground
    palette: Palette
    ink: Ink
    type: Typography
    motion: MotionProfile
    transitions: TransitionSet
    assets: AssetPolicy


class ThemeDoc(Strict):
    version: int = 1
    id: str
    identity: ThemeIdentity
    skin: ThemeSkin


# --- resolved form (what crosses the wire to Remotion) --------------------

class RoleTokens(Strict):
    """Each role resolves to a triple, not one hex. `fill` is derived from
    `ink` at fillAlpha so a theme author never authors fills separately --
    that halves the palette surface and guarantees harmony. `label` is the
    contrast-guaranteed variant."""
    ink: str
    fill: str
    label: str


class ResolvedTheme(Strict):
    """`theme_resolved.json` -- frozen into the run dir so editing a theme
    mid-run cannot race a resumed run."""
    version: int
    id: str
    identity: ThemeIdentity
    skin: ThemeSkin
    roles: dict[str, RoleTokens]
    warnings: list[str] = []


# --- merge + load ---------------------------------------------------------

def deep_merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    """Recursive dict merge. `over` wins at the leaves.

    Note the same trap the config surface has: a *partial* override silently
    shadows the preset it merges onto. That is intended -- it is what makes a
    theme file a small diff -- but it is worth knowing when debugging.
    """
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def _hex_with_alpha(hex_color: str, alpha: float) -> str:
    a = max(0, min(255, round(alpha * 255)))
    return f"{hex_color.upper()}{a:02X}"


def resolve_roles(skin: ThemeSkin) -> tuple[dict[str, RoleTokens], list[str]]:
    """role -> {ink, fill, label}, plus non-fatal warnings."""
    ground = skin.ground.base
    tokens: dict[str, RoleTokens] = {}
    warnings: list[str] = []

    for name in ROLE_NAMES:
        ink = skin.palette.roles[name]
        label = derive_label_color(ink, ground, LC_LABEL_TARGET)
        tokens[name] = RoleTokens(
            ink=ink,
            fill=_hex_with_alpha(ink, skin.palette.fillAlpha),
            label=label,
        )
        if abs(apca_contrast(label, ground)) < LC_LABEL_TARGET:
            warnings.append(
                f"role {name!r}: label Lc "
                f"{abs(apca_contrast(label, ground)):.1f} < target {LC_LABEL_TARGET}"
            )
    return tokens, warnings


def validate_theme(doc: ThemeDoc) -> tuple[dict[str, RoleTokens], list[str]]:
    """Run every legibility and distinctness gate. Raises ThemeError on any
    hard failure; returns (roles, warnings)."""
    skin = doc.skin
    ground = skin.ground.base
    tokens, warnings = resolve_roles(skin)
    errors: list[str] = []

    # 1. every label must clear the hard floor against the ground
    for name, tok in tokens.items():
        lc = abs(apca_contrast(tok.label, ground))
        if lc < LC_LABEL_MIN:
            errors.append(
                f"role {name!r}: label {tok.label} on ground {ground} is Lc {lc:.1f}, "
                f"below the hard minimum {LC_LABEL_MIN}"
            )

    # 2. ink must be visible as a thin stroke
    for name, tok in tokens.items():
        lc = abs(apca_contrast(tok.ink, ground))
        if lc < LC_INK_MIN:
            errors.append(
                f"role {name!r}: ink {tok.ink} on ground {ground} is Lc {lc:.1f}, "
                f"below the stroke minimum {LC_INK_MIN}"
            )

    # 3. roles that carry opposed meaning must not read as the same color.
    #    A theme may deliberately collapse roles (ink-and-paper does exactly
    #    that, and monochrome is a legitimate design), so this only fires for
    #    pairs whose whole job is to be told apart -- and only when the theme
    #    has not already declared it differentiates by texture.
    opposed = [("villain", "hero"), ("contrastA", "contrastB")]
    if skin.palette.cvdSafeBy in ("hue", "both"):
        for a, b in opposed:
            ha, hb = skin.palette.roles[a], skin.palette.roles[b]
            if ha.upper() == hb.upper():
                continue  # deliberately monochrome; nothing to distinguish
            d = delta_e_2000(ha, hb)
            if d < DELTA_E_ROLE_MIN:
                errors.append(
                    f"roles {a!r} and {b!r} are indistinguishable: dE00 {d:.1f} "
                    f"< {DELTA_E_ROLE_MIN} ({ha} vs {hb})"
                )

    # 4. colorblind safety: villain/hero must survive simulation, unless the
    #    theme declares it differentiates them by texture as well as hue.
    if skin.palette.cvdSafeBy == "hue":
        for a, b in opposed:
            ha, hb = skin.palette.roles[a], skin.palette.roles[b]
            if ha.upper() == hb.upper():
                continue
            for kind in CVD_KINDS:
                d = delta_e_2000(simulate_cvd(ha, kind), simulate_cvd(hb, kind))
                if d < DELTA_E_CVD_MIN:
                    errors.append(
                        f"roles {a!r}/{b!r} collapse under {kind}: dE00 {d:.1f} "
                        f"< {DELTA_E_CVD_MIN}. Pick different hues, or set "
                        f"palette.cvdSafeBy: texture to differentiate by fill too."
                    )

    if errors:
        raise ThemeError(
            f"theme {doc.id!r} failed validation:\n  - " + "\n  - ".join(errors)
        )
    return tokens, warnings


def load_theme(
    theme_id: str,
    overrides: dict[str, Any] | None = None,
    themes_dir: Path | None = None,
) -> ResolvedTheme:
    """Load `themes/<id>.yaml` merged over `themes/_base.yaml`, apply
    `theme_overrides`, validate, and resolve roles."""
    d = themes_dir or THEMES_DIR
    base_path = d / "_base.yaml"
    theme_path = d / f"{theme_id}.yaml"

    if not base_path.exists():
        raise ThemeError(f"missing base theme: {base_path}")
    if not theme_path.exists():
        available = sorted(p.stem for p in d.glob("*.yaml") if not p.stem.startswith("_"))
        raise ThemeError(f"unknown theme {theme_id!r}; available: {available}")

    base = yaml.safe_load(base_path.read_text()) or {}
    over = yaml.safe_load(theme_path.read_text()) or {}
    merged = deep_merge(base, over)
    if overrides:
        merged = deep_merge(merged, overrides)

    # `blend` and `voice` are mutually exclusive, so a theme that sets one must
    # clear the other rather than inheriting it from the base. Without this a
    # plain dict merge produces a doc carrying both, which fails validation for
    # a reason that has nothing to do with what the author wrote.
    over_tts = ((over.get("identity") or {}).get("tts_profile")) or {}
    merged_tts = ((merged.get("identity") or {}).get("tts_profile")) or {}
    if "voice" in over_tts and "blend" not in over_tts:
        merged_tts.pop("blend", None)
    elif "blend" in over_tts and "voice" not in over_tts:
        merged_tts.pop("voice", None)

    stem = theme_path.stem
    if merged.get("id") != stem:
        raise ThemeError(f"theme id {merged.get('id')!r} must equal filename stem {stem!r}")

    doc = ThemeDoc.model_validate(merged)
    roles, warnings = validate_theme(doc)
    return ResolvedTheme(
        version=doc.version, id=doc.id, identity=doc.identity,
        skin=doc.skin, roles=roles, warnings=warnings,
    )


def list_themes(themes_dir: Path | None = None) -> list[str]:
    d = themes_dir or THEMES_DIR
    return sorted(p.stem for p in d.glob("*.yaml") if not p.stem.startswith("_"))
