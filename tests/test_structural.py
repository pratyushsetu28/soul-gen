"""A critic that never fires is worse than no critic."""

from __future__ import annotations

import json
from pathlib import Path

from src.soul_gen.optimize.structural import critique

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "storyboard.rich.json"


def _rules(sb: dict) -> set[str]:
    return {f.rule for f in critique(sb)}


def _scene(**kw):
    base = dict(start=0.0, end=3.0, beat="hook", caption="x",
                template="centerDiagram", mood="neutral",
                camera={"kind": "none", "target": None, "amount": 0.5},
                loop=None, headline=None, transitionOut=None, elements=[])
    base.update(kw)
    return base


def _el(kind="figure", role="neutral", zone="safe", claim_ids=None, **p):
    return {"params": {"kind": kind, "x": 1, "y": 1, **p}, "role": role,
            "zone": zone, "claim_ids": claim_ids or []}


def test_empty_hook_is_an_error():
    sb = {"scenes": [_scene(elements=[], headline=None)], "audio_duration": 10}
    assert "retention.hook_slow" in _rules(sb)


def test_unclosed_loop_detected():
    sb = {"audio_duration": 10, "scenes": [
        _scene(loop={"state": "open", "motifId": "m"}, elements=[_el()], template="titleImpact"),
        _scene(start=3, end=6, elements=[_el()], template="quoteCard"),
    ]}
    assert "retention.unclosed_loop" in _rules(sb)

    sb["scenes"][1]["loop"] = {"state": "close", "motifId": "m"}
    assert "retention.unclosed_loop" not in _rules(sb)


def test_payoff_without_a_number():
    sb = {"audio_duration": 10, "scenes": [
        _scene(beat="payoff", elements=[_el()], template="dataReveal"),
    ]}
    assert "retention.unvisualized_payoff" in _rules(sb)

    sb["scenes"][0]["elements"] = [_el("counter", **{"from": 0, "to": 9})]
    assert "retention.unvisualized_payoff" not in _rules(sb)


def test_asserting_image_without_a_claim_is_an_error():
    sb = {"audio_duration": 10, "scenes": [
        _scene(template="photoAnnotated", elements=[
            _el("photo", w=10, h=10, subject="a lab", asserts=True),
        ]),
    ]}
    fs = critique(sb)
    bad = [f for f in fs if f.rule == "asset.asserting_asset_ungrounded"]
    assert bad and bad[0].severity == "error"


def test_template_monoculture():
    sb = {"audio_duration": 10, "scenes": [
        _scene(start=i * 3, end=i * 3 + 3, template="centerDiagram", elements=[_el()])
        for i in range(5)
    ]}
    assert "template.template_monoculture" in _rules(sb)


def test_real_fixture_has_no_errors():
    """The shipped prototype may carry warnings, but never an error."""
    fs = critique(json.loads(FIXTURE.read_text()))
    errors = [f for f in fs if f.severity == "error"]
    assert not errors, f"prototype storyboard has errors: {errors}"


def test_scattered_layout_detected_within_a_zone():
    sb = {"audio_duration": 10, "scenes": [
        _scene(template="titleImpact", elements=[
            _el("figure", x=100, y=200), _el("figure", x=800, y=1400),
        ]),
    ]}
    assert "layout.scattered" in _rules(sb)


def test_elements_in_different_zones_are_not_scatter():
    """A photo in `hero` and a diagram in `thirdLower` are fitted separately,
    so the gap between them is deliberate composition."""
    sb = {"audio_duration": 10, "scenes": [
        _scene(template="photoAnnotated", elements=[
            _el("figure", x=100, y=200, zone="hero"),
            _el("figure", x=800, y=1400, zone="thirdLower"),
        ]),
    ]}
    assert "layout.scattered" not in _rules(sb)
