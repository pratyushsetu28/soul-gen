"""Deterministic storyboard critique -- free, no LLM, no render.

Every rule here is computable from storyboard.json alone. That matters twice
over: it costs nothing, and it runs before the expensive vision critic, so an
obviously-broken storyboard never reaches a render.

An undetected device does not get built. Each retention device in the design
has a rule here; that is what keeps them from silently rotting away.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Literal

Severity = Literal["error", "warn"]

# Thresholds
MAX_INTERRUPT_GAP = 2.5     # seconds without a visual state change
HOOK_FIRST_CONTENT = 1.0    # scene 0 must have content on screen by here
MAX_TEMPLATE_FRACTION = 0.5
MAX_KIND_FRACTION = 0.4
MAX_ACCENT_FRACTION = 1 / 3
MIN_BROLL_SECONDS = 45      # below this, a video need not carry b-roll

ACCENT_KINDS = {"spotlight", "kineticText"}
NUMERIC_KINDS = {"counter", "quantityDots", "barCompare"}


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: Severity
    message: str
    scene: int | None = None


def critique(sb: dict) -> list[Finding]:
    scenes = sb.get("scenes", [])
    out: list[Finding] = []
    if not scenes:
        return [Finding("empty", "error", "storyboard has no scenes")]

    out += _hook(scenes)
    out += _interrupts(scenes)
    out += _loops(scenes)
    out += _color(scenes)
    out += _templates(scenes)
    out += _kinds(scenes)
    out += _assets(sb, scenes)
    out += _payoff(scenes)
    out += _composition(scenes)
    out += _backdrops(scenes)
    return out


def _hook(scenes: list[dict]) -> list[Finding]:
    """R1. The first seconds decide whether anyone sees the rest."""
    s0 = scenes[0]
    out = []
    if not s0.get("elements") and not s0.get("headline"):
        out.append(Finding("retention.hook_slow", "error",
                           "scene 0 opens on an empty frame", 0))
    if s0.get("start", 0) > 0.3:
        out.append(Finding("retention.hook_slow", "warn",
                           f"first scene starts at {s0['start']:.2f}s; open on frame 1", 0))
    if (s0.get("template")
            and s0["template"] not in
            ("titleImpact", "photoAnnotated", "dataReveal", "questionCard")):
        out.append(Finding("retention.hook_weak", "warn",
                           f"scene 0 uses {s0.get('template')!r}; a hook wants a "
                           f"high-impact template", 0))
    return out


def _interrupts(scenes: list[dict]) -> list[Finding]:
    """R2. A visual state change at least every MAX_INTERRUPT_GAP seconds."""
    out = []
    for i, s in enumerate(scenes):
        dur = s.get("end", 0) - s.get("start", 0)
        # story-format scenes express motion as `cameraPush`; storyboard scenes
        # as a `camera` object. A scene is static only if it has neither.
        static_camera = (
            (s.get("camera") or {}).get("kind", "none") == "none"
            and not s.get("cameraPush")
        )
        moving_layers = any(
            (l.get("motion") or "none") != "none" for l in (s.get("layers") or [])
        )
        if (dur > MAX_INTERRUPT_GAP and static_camera and not moving_layers
                and len(s.get("elements", [])) < 2):
            out.append(Finding("retention.interrupt_gap", "warn",
                               f"scene {i} runs {dur:.1f}s with a static camera and "
                               f"<2 elements: nothing changes on screen", i))
    for a, b in zip(scenes, scenes[1:]):
        if a.get("template") == b.get("template") and a.get("template"):
            out.append(Finding("template.template_repeat", "warn",
                               f"consecutive scenes both use {a['template']!r}",
                               scenes.index(b)))
    return out


def _loops(scenes: list[dict]) -> list[Finding]:
    """R4. An opened loop that never closes is a promise broken."""
    opened: dict[str, int] = {}
    closed: set[str] = set()
    for i, s in enumerate(scenes):
        loop = s.get("loop")
        if not loop:
            continue
        if loop["state"] == "open":
            opened[loop["motifId"]] = i
        elif loop["state"] == "close":
            closed.add(loop["motifId"])
    return [
        Finding("retention.unclosed_loop", "warn",
                f"motif {m!r} opened at scene {i} and never closed", i)
        for m, i in opened.items() if m not in closed
    ]


def _color(scenes: list[dict]) -> list[Finding]:
    """Color must stay scarce to stay meaningful. The schema caps per scene;
    these rules catch whole-storyboard overuse the schema cannot see."""
    out = []
    total = 0
    emphasis_scenes = 0
    role_counts: Counter[str] = Counter()

    for i, s in enumerate(scenes):
        els = s.get("elements", [])
        roles = [e.get("role", "neutral") for e in els]
        total += len(els)
        role_counts.update(roles)
        if "emphasis" in roles:
            emphasis_scenes += 1
        non_neutral = {r for r in roles if r != "neutral"}
        if {"villain", "hero"} <= non_neutral:
            kinds = {e["params"]["kind"] for e in els}
            if not kinds & {"beforeAfter", "barCompare", "connector"}:
                out.append(Finding("color.color_without_contrast", "warn",
                                   f"scene {i} uses villain+hero with no contrasting "
                                   f"primitive to carry the comparison", i))

    if scenes and emphasis_scenes / len(scenes) > MAX_ACCENT_FRACTION:
        out.append(Finding("color.emphasis_overuse", "warn",
                           f"`emphasis` appears in {emphasis_scenes}/{len(scenes)} scenes; "
                           f"it stops meaning 'look here'"))
    for role, n in role_counts.items():
        if role != "neutral" and total and n / total > MAX_KIND_FRACTION:
            out.append(Finding("color.role_monoculture", "warn",
                               f"role {role!r} on {n}/{total} elements "
                               f"({n / total:.0%})"))
    return out


def _templates(scenes: list[dict]) -> list[Finding]:
    # story-format scenes carry no template; backdrop variety is checked
    # separately by _backdrops, so do not double-report here
    if not any(s.get("template") for s in scenes):
        return []
    c = Counter(s.get("template", "centerDiagram") for s in scenes)
    out = []
    for tpl, n in c.items():
        if n / len(scenes) > MAX_TEMPLATE_FRACTION:
            out.append(Finding("template.template_monoculture", "warn",
                               f"template {tpl!r} in {n}/{len(scenes)} scenes "
                               f"({n / len(scenes):.0%})"))
    return out


def _kinds(scenes: list[dict]) -> list[Finding]:
    kinds = Counter(
        e["params"]["kind"] for s in scenes for e in s.get("elements", [])
    )
    total = sum(kinds.values())
    out = []
    for kind, n in kinds.items():
        limit = MAX_ACCENT_FRACTION if kind in ACCENT_KINDS else MAX_TEMPLATE_FRACTION
        in_scenes = sum(
            1 for s in scenes if any(e["params"]["kind"] == kind for e in s.get("elements", []))
        )
        if scenes and in_scenes / len(scenes) > limit:
            out.append(Finding("overused_kind", "warn",
                               f"{kind} appears in {in_scenes}/{len(scenes)} scenes "
                               f"({in_scenes / len(scenes):.0%})"))
        if total and n / total > MAX_KIND_FRACTION:
            out.append(Finding("kind_monoculture", "warn",
                               f"{kind} is {n}/{total} of all elements"))
    return out


def _assets(sb: dict, scenes: list[dict]) -> list[Finding]:
    """R5. B-roll belongs at low-information moments, never over a number."""
    out = []
    asset_seconds = 0.0
    n_assets = 0
    for i, s in enumerate(scenes):
        els = s.get("elements", [])
        assets = [e for e in els if e["params"]["kind"] in ("photo", "illustration")]
        if not assets:
            continue
        n_assets += len(assets)
        asset_seconds += s.get("end", 0) - s.get("start", 0)
        full_bleed = any(e.get("zone") == "fullBleed" for e in assets)
        numeric = any(e["params"]["kind"] in NUMERIC_KINDS for e in els)
        if full_bleed and numeric:
            out.append(Finding("asset.broll_over_data", "warn",
                               f"scene {i} puts a full-bleed image behind a number; "
                               f"the number is the point", i))
        for e in assets:
            if e["params"].get("asserts") and not e.get("claim_ids"):
                out.append(Finding("asset.asserting_asset_ungrounded", "error",
                                   f"scene {i}: an asserting image cites no claim", i))

    dur = sb.get("audio_duration", 0)
    if dur > MIN_BROLL_SECONDS and n_assets == 0:
        out.append(Finding("asset.broll_starved", "warn",
                           f"{dur:.0f}s of video with no imagery at all"))
    if dur and asset_seconds / dur > 0.6:
        out.append(Finding("asset.asset_fraction_exceeded", "warn",
                           f"images cover {asset_seconds / dur:.0%} of the runtime"))
    return out


def _payoff(scenes: list[dict]) -> list[Finding]:
    """R7. A payoff number narrated but not shown is a wasted payoff."""
    out = []
    for i, s in enumerate(scenes):
        if s.get("beat") != "payoff":
            continue
        kinds = {e["params"]["kind"] for e in s.get("elements", [])}
        if not kinds & NUMERIC_KINDS:
            out.append(Finding("retention.unvisualized_payoff", "warn",
                               f"scene {i} is the payoff but shows no number", i))
    return out


def _composition(scenes: list[dict]) -> list[Finding]:
    """Elements strung along a diagonal with a hole in the middle read as
    scattered rather than composed. Approximated cheaply from authored anchors:
    if a scene's elements span both axes widely but there are only a few of
    them, they are probably corner-to-corner with dead space between."""
    out = []
    for i, s in enumerate(scenes):
        # Use each element's CENTRE, not its anchor: a photo anchors at its
        # top-left corner while a counter anchors at its middle, so comparing
        # raw anchors reports a spread that is not visually there.
        # Elements in different zones are fitted independently, so a spread
        # between them is deliberate composition, not scatter. Only compare
        # elements that share a zone.
        by_zone: dict[str, list[tuple[float, float]]] = {}
        for e in s.get("elements", []):
            prm = e["params"]
            x, y = prm.get("x"), prm.get("y")
            if not isinstance(x, (int, float)) or not isinstance(y, (int, float)):
                continue
            w, h = prm.get("w"), prm.get("h")
            if isinstance(w, (int, float)) and isinstance(h, (int, float)):
                x, y = x + w / 2, y + h / 2
            by_zone.setdefault(e.get("zone", "safe"), []).append((x, y))

        for zone, pts in by_zone.items():
            if len(pts) < 2 or len(pts) > 3:
                continue
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            spread_x = max(xs) - min(xs)
            spread_y = max(ys) - min(ys)
            # a wide span on BOTH axes with few elements is a diagonal
            if spread_x > 300 and spread_y > 300:
                out.append(Finding(
                    "layout.scattered", "warn",
                    f"scene {i}: {len(pts)} elements in zone {zone!r} span "
                    f"{spread_x:.0f}x{spread_y:.0f} authoring units -- likely a "
                    f"diagonal with dead space between", i))
    return out


def _backdrops(scenes: list[dict]) -> list[Finding]:
    """A backdrop held across many scenes is the "template with little
    variation" pattern -- the thing platform policy names, and the thing a
    viewer reads as a slideshow. Nothing else in this module sees backdrops,
    because the primitive rules only look at `elements`."""
    out = []
    firsts = []
    for s in scenes:
        layers = s.get("layers") or []
        firsts.append(layers[0].get("src") if layers else None)

    if not firsts or not any(firsts):
        return out

    counts = Counter(f for f in firsts if f)
    n = len(firsts)
    for src, k in counts.items():
        if k / n > MAX_TEMPLATE_FRACTION:
            out.append(Finding("template.backdrop_monoculture", "warn",
                               f"backdrop {src!r} on {k}/{n} scenes ({k / n:.0%})"))

    run, worst, at = 1, 1, 0
    for i, (a, b) in enumerate(zip(firsts, firsts[1:]), start=1):
        run = run + 1 if a == b and a else 1
        if run > worst:
            worst, at = run, i
    if worst >= 4:
        out.append(Finding("template.backdrop_run", "warn",
                           f"{worst} consecutive scenes share one backdrop; "
                           f"nothing changes on screen for that stretch", at))

    blank = sum(1 for f in firsts if not f)
    if blank:
        out.append(Finding("template.blank_frames", "warn",
                           f"{blank}/{n} scenes have no backdrop at all -- a caption "
                           f"over bare paper reads as a slideshow"))
    return out


def format_findings(fs: list[Finding]) -> str:
    if not fs:
        return "no findings"
    lines = []
    for f in sorted(fs, key=lambda f: (f.severity != "error", f.rule)):
        loc = f" [scene {f.scene}]" if f.scene is not None else ""
        lines.append(f"  {f.severity.upper():5} {f.rule}{loc}: {f.message}")
    return "\n".join(lines)
