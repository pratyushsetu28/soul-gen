"""Draw real maps from real geographic data.

Uses Natural Earth (public domain, no attribution required, explicitly free for
any use) rather than hand-drawn approximations. A schematic map is honest about
being schematic, but a viewer checking a border explainer against an atlas
should find the same coastline -- and a wrong-shaped lake in a video about a
treaty boundary undermines the one thing the video is claiming to explain.

Data lives outside the repo under ~/.soul-gen/geo, fetched once:

    ne_10m_admin_0_countries   national borders
    ne_10m_lakes               lakes
    ne_10m_rivers_lake_centerlines  rivers

Projection is Web Mercator, which is what every viewer has seen a map in. It
distorts area badly at high latitude, so it is the wrong choice for anything
comparing sizes -- but for "where does this border bend", matching the reader's
mental image matters more.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

GEO = Path.home() / ".soul-gen" / "geo"
LAKES = GEO / "ne_10m_lakes.shp"
COUNTRIES = GEO / "ne_10m_admin_0_countries.shp"
RIVERS = GEO / "ne_10m_rivers_lake_centerlines.shp"
PLACES = GEO / "ne_10m_populated_places.shp"


class MapDataMissing(FileNotFoundError):
    """Natural Earth data has not been downloaded."""


@dataclass
class BBox:
    """A geographic window, in degrees."""
    west: float
    south: float
    east: float
    north: float


@dataclass
class Style:
    paper: tuple[int, int, int] = (244, 239, 228)
    land: tuple[int, int, int] = (223, 216, 200)
    land_alt: tuple[int, int, int] = (214, 222, 206)
    water: tuple[int, int, int] = (158, 190, 206)
    coast: tuple[int, int, int] = (118, 152, 172)
    ink: tuple[int, int, int] = (35, 32, 28)
    accent: tuple[int, int, int] = (181, 101, 29)
    muted: tuple[int, int, int] = (120, 112, 100)


def _merc_y(lat: float) -> float:
    """Web Mercator y, clamped away from the poles where it diverges."""
    lat = max(-85.05, min(85.05, lat))
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


class MapCanvas:
    """Projects lon/lat onto a pixel canvas and draws Natural Earth features."""

    def __init__(self, bbox: BBox, width: int, height: int, style: Style | None = None):
        self.bbox = bbox
        self.w, self.h = width, height
        self.style = style or Style()
        self.img = Image.new("RGB", (width, height), self.style.paper)
        self.d = ImageDraw.Draw(self.img)

        self._x0, self._x1 = bbox.west, bbox.east
        self._y0, self._y1 = _merc_y(bbox.south), _merc_y(bbox.north)

    # --- projection ------------------------------------------------------
    def xy(self, lon: float, lat: float) -> tuple[float, float]:
        px = (lon - self._x0) / (self._x1 - self._x0) * self.w
        py = (1 - (_merc_y(lat) - self._y0) / (self._y1 - self._y0)) * self.h
        return px, py

    def lat_y(self, lat: float) -> float:
        return self.xy(self._x0, lat)[1]

    def lon_x(self, lon: float) -> float:
        return self.xy(lon, self.bbox.south)[0]

    # --- data ------------------------------------------------------------
    def _reader(self, path: Path):
        import shapefile  # pyshp

        if not path.exists():
            raise MapDataMissing(
                f"missing {path.name} under {GEO}. Fetch Natural Earth 10m data first."
            )
        return shapefile.Reader(str(path))

    def _visible(self, shape) -> bool:
        w, s, e, n = shape.bbox
        b = self.bbox
        return not (e < b.west or w > b.east or n < b.south or s > b.north)

    def _parts(self, shape):
        pts = shape.points
        idx = list(shape.parts) + [len(pts)]
        for a, b in zip(idx, idx[1:]):
            yield pts[a:b]

    def fill_countries(self, colors: dict[str, tuple[int, int, int]] | None = None,
                       default: tuple[int, int, int] | None = None) -> None:
        """Fill land, optionally colouring named countries differently."""
        colors = colors or {}
        r = self._reader(COUNTRIES)
        fields = [f[0] for f in r.fields[1:]]
        name_i = fields.index("NAME") if "NAME" in fields else 0
        for rec in r.iterShapeRecords():
            if not self._visible(rec.shape):
                continue
            name = rec.record[name_i]
            fill = colors.get(name, default or self.style.land)
            for part in self._parts(rec.shape):
                if len(part) < 3:
                    continue
                self.d.polygon([self.xy(*p) for p in part], fill=fill)

    def draw_lakes(self, min_area: float = 0.0) -> None:
        r = self._reader(LAKES)
        for rec in r.iterShapeRecords():
            if not self._visible(rec.shape):
                continue
            for part in self._parts(rec.shape):
                if len(part) < 3:
                    continue
                self.d.polygon([self.xy(*p) for p in part],
                               fill=self.style.water, outline=self.style.coast, width=2)

    def draw_rivers(self, names: set[str] | None = None, width: int = 5) -> None:
        r = self._reader(RIVERS)
        fields = [f[0] for f in r.fields[1:]]
        name_i = fields.index("name") if "name" in fields else None
        for rec in r.iterShapeRecords():
            if not self._visible(rec.shape):
                continue
            if names and name_i is not None:
                nm = rec.record[name_i]
                if not nm or not any(k.lower() in str(nm).lower() for k in names):
                    continue
            for part in self._parts(rec.shape):
                if len(part) < 2:
                    continue
                self.d.line([self.xy(*p) for p in part],
                            fill=self.style.water, width=width, joint="curve")

    def draw_borders(self, width: int = 5,
                     color: tuple[int, int, int] | None = None) -> None:
        r = self._reader(COUNTRIES)
        for rec in r.iterShapeRecords():
            if not self._visible(rec.shape):
                continue
            for part in self._parts(rec.shape):
                if len(part) < 2:
                    continue
                self.d.line([self.xy(*p) for p in part],
                            fill=color or self.style.ink, width=width, joint="curve")

    def draw_cities(self, country: str | None = None, min_pop: int = 0,
                    color: tuple[int, int, int] | None = None,
                    scale: float = 1.0, label_top: int = 0) -> list[tuple]:
        """Plot populated places as area-proportional dots.

        Dot AREA scales with population, not radius -- scaling radius by
        population makes a city ten times larger look a hundred times bigger,
        which is a well-known way to mislead with a map.
        """
        import math as _m
        r = self._reader(PLACES)
        f = [x[0] for x in r.fields[1:]]
        ni, ai, pi = f.index("NAME"), f.index("ADM0NAME"), f.index("POP_MAX")
        got = []
        for rec in r.iterShapeRecords():
            if country and rec.record[ai] != country:
                continue
            pop = rec.record[pi] or 0
            if pop < min_pop:
                continue
            lon, lat = rec.shape.points[0]
            b = self.bbox
            if not (b.west <= lon <= b.east and b.south <= lat <= b.north):
                continue
            got.append((rec.record[ni], lat, lon, pop))

        c = color or self.style.accent
        for name, lat, lon, pop in sorted(got, key=lambda g: g[3]):
            x, y = self.xy(lon, lat)
            rad = max(4, _m.sqrt(pop) * 0.010 * scale)
            self.d.ellipse([x - rad, y - rad, x + rad, y + rad],
                           fill=c, outline=self.style.paper, width=2)
        for name, lat, lon, pop in sorted(got, key=lambda g: -g[3])[:label_top]:
            x, y = self.xy(lon, lat)
            self.d.text((x + 22, y), name, fill=self.style.ink,
                        font=_font(28, True), anchor="lm")
        return got

    # --- annotation ------------------------------------------------------
    def parallel(self, lat: float, width: int = 6, dashed: bool = False,
                 color: tuple[int, int, int] | None = None) -> None:
        y = self.lat_y(lat)
        c = color or self.style.accent
        if not dashed:
            self.d.line([0, y, self.w, y], fill=c, width=width)
            return
        for x in range(0, self.w, 34):
            self.d.line([x, y, x + 18, y], fill=c, width=width)

    def ring(self, lon: float, lat: float, r_px: int,
             color: tuple[int, int, int] | None = None, width: int = 7) -> None:
        """A translucent highlight. Drawn on an overlay so it tints the map
        rather than erasing what is underneath."""
        x, y = self.xy(lon, lat)
        ov = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        ImageDraw.Draw(ov).ellipse([x - r_px, y - r_px, x + r_px, y + r_px],
                                   outline=(color or self.style.accent) + (215,), width=width)
        self.img = Image.alpha_composite(self.img.convert("RGBA"), ov).convert("RGB")
        self.d = ImageDraw.Draw(self.img)

    def text(self, lon: float, lat: float, s: str, size: int = 34,
             color: tuple[int, int, int] | None = None, bold: bool = False,
             anchor: str = "lm", dx: int = 0, dy: int = 0) -> None:
        x, y = self.xy(lon, lat)
        self.d.text((x + dx, y + dy), s, fill=color or self.style.ink,
                    font=_font(size, bold), anchor=anchor)

    def label_px(self, x: int, y: int, s: str, size: int = 34,
                 color: tuple[int, int, int] | None = None, bold: bool = False,
                 anchor: str = "lm") -> None:
        self.d.text((x, y), s, fill=color or self.style.ink,
                    font=_font(size, bold), anchor=anchor)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.img.save(path)


def _font(size: int, bold: bool = False):
    candidates = (
        ["/System/Library/Fonts/Supplemental/Georgia Bold.ttf"] if bold
        else ["/System/Library/Fonts/Supplemental/Georgia.ttf"]
    ) + ["/System/Library/Fonts/Helvetica.ttc"]
    for p in candidates:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()
