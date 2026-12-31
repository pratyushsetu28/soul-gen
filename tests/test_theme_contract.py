"""The Python/TS boundary is a subprocess with a JSON wire format; neither side
imports the other. So nothing but a test keeps ThemeSkin (Pydantic) and
ThemeSkin (TypeScript) in agreement -- and a silent drift here shows up as a
missing color in a rendered video, not an error."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from src.soul_gen.theme import ROLE_NAMES, ThemeSkin, list_themes, load_theme

TS_TYPES = Path(__file__).resolve().parents[1] / "render" / "src" / "theme" / "types.ts"


def _ts_interface(name: str) -> set[str]:
    src = TS_TYPES.read_text()
    m = re.search(rf"export interface {name} \{{(.*?)\n\}}", src, re.S)
    assert m, f"interface {name} not found in types.ts"
    return set(re.findall(r"^\s*(\w+)\??:", m.group(1), re.M))


@pytest.mark.parametrize(
    "model,ts_name",
    [(f.annotation, f.annotation.__name__) for f in ThemeSkin.model_fields.values()],
)
def test_skin_submodels_match_ts(model, ts_name):
    assert set(model.model_fields) == _ts_interface(ts_name), (
        f"{ts_name}: Python and TS disagree on fields"
    )


def test_skin_top_level_matches_ts():
    assert set(ThemeSkin.model_fields) == _ts_interface("ThemeSkin")


def test_ts_role_names_match_python():
    src = TS_TYPES.read_text()
    m = re.search(r"export const ROLE_NAMES = \[(.*?)\] as const", src, re.S)
    assert m
    ts_roles = tuple(re.findall(r'"(\w+)"', m.group(1)))
    assert ts_roles == ROLE_NAMES


@pytest.mark.parametrize("theme_id", list_themes())
def test_every_shipped_theme_loads_and_passes_gates(theme_id):
    t = load_theme(theme_id)
    assert set(t.roles) == set(ROLE_NAMES)
    for name, tok in t.roles.items():
        assert tok.ink.startswith("#"), name
        assert tok.label.startswith("#"), name
