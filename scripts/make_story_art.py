"""Storybook scene art for the children's story.

Deliberately NOT the diagram primitives. Those exist to explain ML papers --
token rows, attention fans, bar charts. A children's story needs illustrated
scenes: a girl, a cloud, a garden, a sky. Ink is an accent on top, not the
whole picture.

Each scene is rendered as layered PNGs with transparency so the renderer can
move them independently -- sky, far hills, near hills, and each character as
its own sprite. That is what makes real motion possible: parallax between
layers, and a character that can drift across a scene, rather than one flat
image sliding around.

In the real pipeline these come from assets/local/ (operator-curated, with
license sidecars) or an illustration model behind the ImageProvider seam.
"""

from __future__ import annotations

import math
import pathlib
import random

from PIL import Image, ImageDraw, ImageFilter

OUT = pathlib.Path(__file__).resolve().parents[1] / "render" / "public" / "story"
OUT.mkdir(parents=True, exist_ok=True)

W, H = 1200, 900

# A warm storybook palette, chosen to sit on the story-time theme's cream paper.
SKY_DAY = [(255, 236, 196), (255, 214, 165)]
SKY_GREY = [(206, 216, 230), (176, 190, 210)]
SKY_DUSK = [(255, 214, 180), (250, 180, 160)]
GRASS_GREEN = [(146, 200, 122), (108, 172, 96)]
GRASS_DRY = [(206, 180, 124), (176, 150, 100)]
BROWN = (72, 52, 38)


def _grad(d: ImageDraw.ImageDraw, box, c0, c1):
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0)
        d.line([x0, y, x1, y], fill=tuple(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3)))


def sky(name: str, colors, sun=True, stars=False):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    _grad(d, (0, 0, W, H), colors[0], colors[1])
    if sun:
        for r, a in [(150, 40), (110, 70), (78, 255)]:
            d.ellipse([960 - r, 150 - r, 960 + r, 150 + r], fill=(255, 216, 92, a))
    if stars:
        random.seed(7)
        for _ in range(40):
            x, y = random.randint(0, W), random.randint(0, 420)
            r = random.choice([2, 2, 3])
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 200))
    img.save(OUT / f"{name}.png")


def hills(name: str, colors, y_base: int, flowers: int, seed: int, dry=False):
    """One band of rolling hills with alpha above the horizon."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    random.seed(seed)
    pts = [(0, H)]
    x = 0
    while x <= W:
        pts.append((x, y_base + int(math.sin(x / 190 + seed) * 46) + random.randint(-8, 8)))
        x += 60
    pts.append((W, H))
    d.polygon(pts, fill=colors[0])
    # Solid from the lowest point of the ridge all the way down. A transparent
    # skirt below the ridge is what let the paper show through the seam between
    # this band and the one drawn in front of it.
    lowest = max(y for _, y in pts[1:-1])
    d.rectangle([0, lowest, W, H], fill=colors[0])
    # a soft second ridge for depth
    d.ellipse([-200, y_base + 40, 560, y_base + 520], fill=colors[1])
    for _ in range(90):
        gx = random.randint(0, W)
        gy = random.randint(y_base + 70, H - 10)
        d.line([gx, gy, gx + random.randint(-5, 5), gy - random.randint(12, 26)],
               fill=tuple(max(0, c - 34) for c in colors[0]), width=3)
    for _ in range(flowers):
        fx = random.randint(40, W - 40)
        fy = random.randint(y_base + 110, H - 30)
        petal = (150, 132, 104) if dry else random.choice(
            [(216, 27, 96), (240, 98, 146), (255, 183, 77), (149, 117, 205)])
        for a in range(5):
            th = a * 72 * math.pi / 180
            d.ellipse([fx + math.cos(th) * 10 - 8, fy + math.sin(th) * 10 - 8,
                       fx + math.cos(th) * 10 + 8, fy + math.sin(th) * 10 + 8], fill=petal)
        d.ellipse([fx - 5, fy - 5, fx + 5, fy + 5], fill=(255, 214, 92))
    img.save(OUT / f"{name}.png")


def cloud_sprite(name: str, mood: str, w=520, h=380):
    """The story's protagonist, as its own sprite so it can drift and bob."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = w // 2, h // 2 - 20
    body = (188, 200, 216) if mood != "happy" else (222, 232, 245)
    for dx, dy, r in [(-118, 26, 84), (0, -18, 106), (118, 20, 90), (34, 46, 82), (-56, 50, 76)]:
        d.ellipse([cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r], fill=body)
    # face
    if mood == "sad":
        d.ellipse([cx - 66, cy + 6, cx - 34, cy + 40], fill=BROWN)
        d.ellipse([cx + 34, cy + 6, cx + 66, cy + 40], fill=BROWN)
        d.arc([cx - 44, cy + 46, cx + 44, cy + 112], 200, 340, fill=BROWN, width=9)
        d.ellipse([cx + 74, cy + 30, cx + 96, cy + 62], fill=(120, 180, 230))  # a tear
    elif mood == "happy":
        d.arc([cx - 68, cy - 4, cx - 30, cy + 34], 200, 340, fill=BROWN, width=9)
        d.arc([cx + 30, cy - 4, cx + 68, cy + 34], 200, 340, fill=BROWN, width=9)
        d.arc([cx - 46, cy + 20, cx + 46, cy + 96], 20, 160, fill=BROWN, width=10)
        for sx in (-96, 96):
            d.ellipse([cx + sx - 20, cy + 42, cx + sx + 20, cy + 78], fill=(255, 170, 170, 140))
    else:  # calm
        d.ellipse([cx - 62, cy + 8, cx - 36, cy + 36], fill=BROWN)
        d.ellipse([cx + 36, cy + 8, cx + 62, cy + 36], fill=BROWN)
        d.arc([cx - 34, cy + 34, cx + 34, cy + 82], 20, 160, fill=BROWN, width=8)
    img.save(OUT / f"{name}.png")


def squeeze_cloud(name: str, w=520, h=380):
    """The cloud mid-effort: eyes screwed shut, cheeks puffed. The *same*
    character in a new pose -- a stable cast is what lets a 2-year-old follow a
    story at all."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = w // 2, h // 2 - 20
    for dx, dy, r in [(-112, 28, 80), (0, -14, 100), (112, 22, 86), (32, 46, 78), (-52, 50, 72)]:
        d.ellipse([cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r], fill=(198, 210, 226))
    # squeezed-shut eyes: two downward arcs
    d.arc([cx - 70, cy + 2, cx - 26, cy + 40], 200, 340, fill=BROWN, width=9)
    d.arc([cx + 26, cy + 2, cx + 70, cy + 40], 200, 340, fill=BROWN, width=9)
    # a small round straining mouth
    d.ellipse([cx - 20, cy + 52, cx + 20, cy + 88], fill=BROWN)
    # puffed pink cheeks
    for sx in (-92, 92):
        d.ellipse([cx + sx - 24, cy + 40, cx + sx + 24, cy + 82], fill=(248, 150, 150))
    # effort marks
    for sx in (-150, 150):
        d.line([cx + sx, cy - 40, cx + sx + (18 if sx > 0 else -18), cy - 70],
               fill=(150, 160, 180), width=7)
    img.save(OUT / f"{name}.png")


def drop_sprite(name: str, w=160, h=210):
    """One fat raindrop with a highlight -- countable, and friendly."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    blue, pale = (86, 156, 222), (170, 210, 245)
    d.polygon([(w // 2, 10), (w - 18, h - 74), (w // 2, h - 10), (18, h - 74)], fill=blue)
    d.ellipse([16, h - 150, w - 16, h - 10], fill=blue)
    d.ellipse([w // 2 - 34, h - 128, w // 2 - 6, h - 88], fill=pale)   # highlight
    # a little face so the drop reads as a character, not a shape
    d.ellipse([w // 2 - 30, h - 100, w // 2 - 14, h - 80], fill=(40, 60, 90))
    d.ellipse([w // 2 + 14, h - 100, w // 2 + 30, h - 80], fill=(40, 60, 90))
    d.arc([w // 2 - 20, h - 84, w // 2 + 20, h - 52], 20, 160, fill=(40, 60, 90), width=5)
    img.save(OUT / f"{name}.png")


def girl_sprite(name: str, arm: str = "down", w=300, h=560):
    """Mira. A simple, warm storybook child -- not a stick figure."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = w // 2
    skin, hair, dress, shoe = (244, 194, 156), (74, 48, 36), (216, 27, 96), (90, 62, 46)
    # legs + shoes
    d.line([cx - 26, 400, cx - 30, 500], fill=skin, width=22)
    d.line([cx + 26, 400, cx + 30, 500], fill=skin, width=22)
    d.ellipse([cx - 48, 494, cx - 10, 524], fill=shoe)
    d.ellipse([cx + 10, 494, cx + 48, 524], fill=shoe)
    # dress
    d.polygon([(cx - 34, 236), (cx + 34, 236), (cx + 66, 410), (cx - 66, 410)], fill=dress)
    d.ellipse([cx - 66, 392, cx + 66, 428], fill=dress)
    # arms
    if arm == "up":
        d.line([cx - 30, 260, cx - 88, 150], fill=skin, width=20)
        d.line([cx + 30, 260, cx + 92, 138], fill=skin, width=20)
        d.ellipse([cx + 78, 118, cx + 110, 150], fill=skin)
    elif arm == "point":
        d.line([cx - 30, 262, cx - 78, 330], fill=skin, width=20)
        d.line([cx + 30, 258, cx + 104, 196], fill=skin, width=20)
        d.ellipse([cx + 92, 178, cx + 124, 210], fill=skin)
    else:
        d.line([cx - 30, 262, cx - 62, 372], fill=skin, width=20)
        d.line([cx + 30, 262, cx + 62, 372], fill=skin, width=20)
    # head
    d.ellipse([cx - 62, 96, cx + 62, 224], fill=skin)
    d.polygon([(cx - 66, 150), (cx - 52, 78), (cx + 52, 78), (cx + 66, 150),
               (cx + 50, 120), (cx - 50, 120)], fill=hair)
    d.ellipse([cx - 78, 120, cx - 40, 210], fill=hair)   # pigtail
    d.ellipse([cx + 40, 120, cx + 78, 210], fill=hair)
    d.ellipse([cx - 28, 156, cx - 12, 176], fill=BROWN)
    d.ellipse([cx + 12, 156, cx + 28, 176], fill=BROWN)
    d.arc([cx - 22, 176, cx + 22, 208], 20, 160, fill=BROWN, width=5)
    d.ellipse([cx - 50, 178, cx - 28, 194], fill=(240, 150, 150, 130))
    d.ellipse([cx + 28, 178, cx + 50, 194], fill=(240, 150, 150, 130))
    img.save(OUT / f"{name}.png")


def rain_sprite(name: str, n=140):
    """A tileable rain layer, moved vertically for continuous fall."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    random.seed(21)
    for _ in range(n):
        x, y = random.randint(0, W), random.randint(0, H)
        ln = random.randint(18, 34)
        d.line([x, y, x - 5, y + ln], fill=(96, 158, 220, 210), width=5)
    img.save(OUT / f"{name}.png")


def rainbow_sprite(name: str):
    img = Image.new("RGBA", (W, 520), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bands = [(230, 80, 80), (245, 160, 70), (250, 214, 90),
             (120, 200, 120), (90, 160, 225), (150, 120, 210)]
    for i, c in enumerate(bands):
        inset = i * 34
        d.arc([120 + inset, 90 + inset, W - 120 - inset, 900 - inset],
              180, 360, fill=c + (235,), width=32)
    img.save(OUT / f"{name}.png")


if __name__ == "__main__":
    sky("sky_day", SKY_DAY, sun=True)
    sky("sky_grey", SKY_GREY, sun=False)
    sky("sky_dusk", SKY_DUSK, sun=True, stars=True)

    hills("hills_far_green", [(168, 210, 140), (150, 196, 126)], 520, 0, 3)
    hills("hills_near_green", GRASS_GREEN, 640, 30, 5)
    hills("hills_far_dry", [(214, 192, 140), (198, 174, 122)], 520, 0, 3)
    hills("hills_near_dry", GRASS_DRY, 640, 14, 5, dry=True)

    cloud_sprite("cloud_calm", "calm")
    cloud_sprite("cloud_sad", "sad")
    cloud_sprite("cloud_happy", "happy")
    squeeze_cloud("cloud_squeeze")
    drop_sprite("drop")

    girl_sprite("girl_stand", "down")
    girl_sprite("girl_point", "point")
    girl_sprite("girl_cheer", "up")

    rain_sprite("rain")
    rainbow_sprite("rainbow")

    print(f"wrote {len(list(OUT.glob('*.png')))} art layers to {OUT}")
