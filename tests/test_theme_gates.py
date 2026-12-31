"""The legibility gates must actually bite. A gate that never fires is worse
than no gate: it implies a guarantee it does not provide."""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest
import yaml

from src.soul_gen.theme import ThemeError, load_theme

BASE = Path(__file__).resolve().parents[1] / "themes" / "_base.yaml"


def _write(tmp_path: Path, name: str, over: dict) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "_base.yaml").write_text(BASE.read_text())
    doc = {"version": 1, "id": name, **over}
    (tmp_path / f"{name}.yaml").write_text(yaml.safe_dump(doc))
    return tmp_path


def test_illegible_label_fails_load(tmp_path):
    d = _write(tmp_path, "washed", {
        "skin": {"palette": {"roles": {"villain": "#FAF7EE"}}},  # on near-white paper
    })
    with pytest.raises(ThemeError, match="below the"):
        load_theme("washed", themes_dir=d)


def test_indistinguishable_villain_hero_fails(tmp_path):
    d = _write(tmp_path, "samey", {
        "skin": {"palette": {"roles": {"villain": "#B3261E", "hero": "#B52A22"}}},
    })
    with pytest.raises(ThemeError, match="indistinguishable|collapse"):
        load_theme("samey", themes_dir=d)


def test_cvd_collapse_fails_unless_texture_differentiated(tmp_path):
    # red vs green: the classic pair that vanishes under deuteranopia
    roles = {"villain": "#C62828", "hero": "#2E7D32"}
    d = _write(tmp_path, "cvdbad", {"skin": {"palette": {"roles": roles}}})
    with pytest.raises(ThemeError, match="collapse under"):
        load_theme("cvdbad", themes_dir=d)

    # declaring texture differentiation is the explicit, reviewable escape hatch
    d2 = _write(tmp_path / "b", "cvdok",
                {"skin": {"palette": {"cvdSafeBy": "texture", **{"roles": roles}}}})
    load_theme("cvdok", themes_dir=d2)  # must not raise


def test_unknown_theme_lists_available(tmp_path):
    d = _write(tmp_path, "only", {})
    with pytest.raises(ThemeError, match="available"):
        load_theme("nope", themes_dir=d)
