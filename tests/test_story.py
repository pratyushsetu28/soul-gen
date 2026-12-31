"""A story is data, and the loader must fail loud on bad data.

A story that silently drops a character renders a video with a hole in it --
far worse than refusing to load.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from src.soul_gen.story import (
    StoryError, layers_for_line, list_stories, load_story,
)
from src.soul_gen.theme import list_themes

STORIES = Path(__file__).resolve().parents[1] / "stories"


def _write(tmp_path: Path, doc: dict) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / f"{doc['id']}.yaml").write_text(yaml.safe_dump(doc))
    return tmp_path


BASE = {
    "id": "t", "title": "T", "theme": "ink-and-paper",
    "cast": {"c": {"poses": {"calm": "a.png"}, "place": {"x": 1, "y": 2}}},
    "settings": {"s": {"sky": "sky.png", "far": "f.png", "near": "n.png"}},
    "script": [{"say": "hello there", "set": "s", "c": "calm"}],
}


@pytest.mark.parametrize("story_id", list_stories())
def test_shipped_stories_load(story_id):
    s = load_story(story_id)
    assert s.script
    assert s.theme in list_themes(), f"{story_id} names a theme that does not exist"


def test_unknown_pose_fails_loud(tmp_path):
    doc = {**BASE, "script": [{"say": "x", "set": "s", "c": "grinning"}]}
    d = _write(tmp_path, doc)
    with pytest.raises(StoryError, match="no pose"):
        load_story("t", stories_dir=d)


def test_unknown_setting_fails_loud(tmp_path):
    doc = {**BASE, "script": [{"say": "x", "set": "nowhere", "c": "calm"}]}
    d = _write(tmp_path, doc)
    with pytest.raises(StoryError, match="unknown setting"):
        load_story("t", stories_dir=d)


def test_typo_key_fails_loud(tmp_path):
    """A misspelled key must not be silently ignored -- it would drop staging."""
    doc = {**BASE, "script": [{"say": "x", "sett": "s"}]}
    d = _write(tmp_path, doc)
    with pytest.raises(StoryError, match="unknown key"):
        load_story("t", stories_dir=d)


def test_layers_include_backdrop_and_cast(tmp_path):
    d = _write(tmp_path, BASE)
    s = load_story("t", stories_dir=d)
    layers = layers_for_line(s, s.script[0])
    srcs = [l["src"] for l in layers]
    assert srcs == ["sky.png", "f.png", "n.png", "a.png"]
    # parallax depth must increase toward the viewer, or the world reads flat
    depths = [l["depth"] for l in layers[:3]]
    assert depths == sorted(depths)


def test_backdrop_bands_overlap_vertically(tmp_path):
    """Bands must overlap: each hill PNG is transparent above its own ridge, so
    abutting them exactly leaves a horizontal seam of bare paper."""
    d = _write(tmp_path, BASE)
    s = load_story("t", stories_dir=d)
    sky, far, near = layers_for_line(s, s.script[0])[:3]
    assert near["y"] < far["y"] + far["h"], "near band must overlap far band"
    assert far["y"] < sky["y"] + sky["h"], "far band must overlap sky"
    for band in (sky, far, near):
        assert band["x"] < 0 and band["w"] > 1080, "bands must overhang horizontally"


def test_two_audiences_share_one_engine():
    """The generality claim: a preschool story and an adult story differ only
    in their data."""
    kid = load_story("little-cloud")
    adult = load_story("why-it-rains")
    assert kid.theme != adult.theme
    kid_len = max(len(l.say.split()) for l in kid.script)
    adult_len = max(len(l.say.split()) for l in adult.script)
    assert kid_len <= 7, "preschool lines must stay within 3-7 words"
    assert adult_len > kid_len
    assert any(l.ask for l in kid.script), "a preschool story needs answer-gaps"
    assert not any(l.ask for l in adult.script)
