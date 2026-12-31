"""Deterministic concept -> glyph resolution.

No embeddings. The director writes a `concept` string; this maps it to a slug
in the corpus and inlines the glyph's normalized 0..1 polylines into the
element, so the geometry travels with the element (DEF-0001) and the director
never carries 7k glyphs.

Unresolved concepts fall back to a labeled `enclosure` and are logged, exactly
mirroring how the pipeline already handles a miss.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

CORPUS = Path(__file__).resolve().parents[2] / "render" / "src" / "generated" / "icon-corpus.json"

# Hand-mapped synonyms for concepts whose obvious word is not a glyph name.
ALIASES = {
    "person": "user", "people": "users", "researcher": "user-search",
    "paper": "file-text", "study": "file-text", "model": "brain",
    "ai": "robot", "neural network": "topology-star-3", "memory": "database",
    "speed": "bolt", "fast": "bolt", "slow": "hourglass", "time": "clock",
    "money": "coin", "cost": "coin", "growth": "trending-up", "drop": "trending-down",
    "warning": "alert-triangle", "idea": "bulb", "search": "search",
    "doctor": "stethoscope", "hospital": "building-hospital", "lab": "flask",
    "chip": "cpu", "server": "server", "cloud": "cloud", "phone": "device-mobile",
    "earth": "world", "globe": "world", "planet": "world",
    # story vocabulary
    "rain": "droplet", "raindrop": "droplet", "grass": "plant",
    "kite": "kite-surfing", "watering can": "droplet", "sea": "waves",
    "mist": "fog", "girl": "mood-kid", "child": "mood-kid",
}


@lru_cache(maxsize=1)
def _corpus() -> dict:
    if not CORPUS.exists():
        raise FileNotFoundError(
            f"icon corpus missing at {CORPUS}. Build it: cd render && npm run import-icons"
        )
    return json.loads(CORPUS.read_text())


def resolve_icon(concept: str) -> tuple[str, list] | None:
    """concept -> (slug, paths) or None if unresolvable."""
    c = _corpus()
    key = concept.strip().lower()

    for cand in (ALIASES.get(key), key, key.replace(" ", "-"), key.rstrip("s")):
        if cand and cand in c:
            return cand, c[cand]["paths"]

    # prefix match, then containment -- deterministic by sorted order
    for slug in sorted(c):
        if slug.startswith(key + "-") or slug == key:
            return slug, c[slug]["paths"]
    # Word-boundary containment only. Plain substring matching makes short
    # concepts resolve to the wrong glyph -- "rain" would find "brain".
    toks = [t for t in key.replace("-", " ").split() if len(t) > 2]
    if toks:
        for slug in sorted(c):
            parts = set(slug.split("-"))
            if all(t in parts for t in toks):
                return slug, c[slug]["paths"]
    return None


def inline_icon_paths(element: dict) -> bool:
    """Fill an icon element's `paths` in place. Returns False on a miss."""
    p = element.get("params", {})
    if p.get("kind") != "icon" or p.get("paths"):
        return True
    hit = resolve_icon(p.get("concept", ""))
    if not hit:
        return False
    p["paths"] = hit[1]
    return True
