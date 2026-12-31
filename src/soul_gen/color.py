"""Color science for theme validation.

All of this runs at theme-load time, in Python, *before* any LLM spend --
the same philosophy that puts the grounding gate before tts. A theme whose
labels are illegible or whose villain/hero collapse under colorblindness
fails immediately, not after a render.

Pure stdlib: no numpy, no colour-science dependency.
"""

from __future__ import annotations

import math

RGB = tuple[float, float, float]


def hex_to_rgb(value: str) -> RGB:
    """'#RRGGBB' -> (r, g, b) in 0..255."""
    s = value.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        raise ValueError(f"not a hex color: {value!r}")
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError as exc:
        raise ValueError(f"not a hex color: {value!r}") from exc


def rgb_to_hex(rgb: RGB) -> str:
    return "#" + "".join(f"{max(0, min(255, round(c))):02X}" for c in rgb)


# --------------------------------------------------------------------------
# APCA (Accessible Perceptual Contrast Algorithm)
#
# Preferred over WCAG 2.x for text on light grounds, which is exactly our
# case: dark ink on off-white paper. Implements APCA 0.1.9 (W3C draft).
# Returns Lc, roughly -108..106. We care about |Lc|.
# --------------------------------------------------------------------------

_APCA_MAIN_TRC = 2.4
_APCA_S_TRC = 0.57
_APCA_R_TRC = 0.62
_APCA_S_CLIP = 0.001
_APCA_SCALE_BOW = 1.14
_APCA_SCALE_WOB = 1.14
_APCA_LO_CLIP = 0.1
_APCA_LO_BOW_OFFSET = 0.027
_APCA_LO_WOB_OFFSET = 0.027
_APCA_BLK_THRS = 0.022
_APCA_BLK_CLMP = 1.414


def _apca_luminance(rgb: RGB) -> float:
    r, g, b = (c / 255.0 for c in rgb)
    return (
        0.2126729 * (r ** _APCA_MAIN_TRC)
        + 0.7151522 * (g ** _APCA_MAIN_TRC)
        + 0.0721750 * (b ** _APCA_MAIN_TRC)
    )


def _apca_soft_clamp(y: float) -> float:
    return y if y > _APCA_BLK_THRS else y + (_APCA_BLK_THRS - y) ** _APCA_BLK_CLMP


def apca_contrast(text_hex: str, bg_hex: str) -> float:
    """APCA Lc for text on background. Sign indicates polarity; magnitude is
    what thresholds are stated against."""
    y_txt = _apca_soft_clamp(_apca_luminance(hex_to_rgb(text_hex)))
    y_bg = _apca_soft_clamp(_apca_luminance(hex_to_rgb(bg_hex)))

    if abs(y_bg - y_txt) < _APCA_S_CLIP:
        return 0.0

    if y_bg > y_txt:  # normal polarity: dark text on light bg
        sapc = (y_bg ** _APCA_S_TRC - y_txt ** _APCA_R_TRC) * _APCA_SCALE_BOW
        out = 0.0 if sapc < _APCA_LO_CLIP else sapc - _APCA_LO_BOW_OFFSET
    else:  # reverse polarity: light text on dark bg
        sapc = (y_bg ** _APCA_R_TRC - y_txt ** _APCA_S_TRC) * _APCA_SCALE_WOB
        out = 0.0 if sapc > -_APCA_LO_CLIP else sapc + _APCA_LO_WOB_OFFSET

    return out * 100.0


# --------------------------------------------------------------------------
# CIEDE2000 -- perceptual distance between two colors.
# Used to guarantee two roles never read as the same color.
# --------------------------------------------------------------------------

def _srgb_to_linear(c: float) -> float:
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb_to_lab(rgb: RGB) -> tuple[float, float, float]:
    r, g, b = (_srgb_to_linear(c) for c in rgb)
    # sRGB D65 -> XYZ
    x = r * 0.4124564 + g * 0.3575761 + b * 0.1804375
    y = r * 0.2126729 + g * 0.7151522 + b * 0.0721750
    z = r * 0.0193339 + g * 0.1191920 + b * 0.9503041
    # D65 white
    x, y, z = x / 0.95047, y / 1.00000, z / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 216 / 24389 else (841 / 108) * t + 4 / 29

    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def delta_e_2000(hex_a: str, hex_b: str) -> float:
    """CIEDE2000 color difference. < ~12 reads as 'the same color' at a glance."""
    l1, a1, b1 = rgb_to_lab(hex_to_rgb(hex_a))
    l2, a2, b2 = rgb_to_lab(hex_to_rgb(hex_b))

    avg_l = (l1 + l2) / 2
    c1 = math.hypot(a1, b1)
    c2 = math.hypot(a2, b2)
    avg_c = (c1 + c2) / 2

    g = 0.5 * (1 - math.sqrt(avg_c**7 / (avg_c**7 + 25**7))) if avg_c > 0 else 0.0
    a1p, a2p = a1 * (1 + g), a2 * (1 + g)
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    avg_cp = (c1p + c2p) / 2

    h1p = math.degrees(math.atan2(b1, a1p)) % 360 if (a1p or b1) else 0.0
    h2p = math.degrees(math.atan2(b2, a2p)) % 360 if (a2p or b2) else 0.0

    dlp = l2 - l1
    dcp = c2p - c1p
    if c1p * c2p == 0:
        dhp = 0.0
    elif abs(h2p - h1p) <= 180:
        dhp = h2p - h1p
    elif h2p - h1p > 180:
        dhp = h2p - h1p - 360
    else:
        dhp = h2p - h1p + 360
    dhp_big = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(dhp) / 2)

    if c1p * c2p == 0:
        avg_hp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        avg_hp = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        avg_hp = (h1p + h2p + 360) / 2
    else:
        avg_hp = (h1p + h2p - 360) / 2

    t = (
        1
        - 0.17 * math.cos(math.radians(avg_hp - 30))
        + 0.24 * math.cos(math.radians(2 * avg_hp))
        + 0.32 * math.cos(math.radians(3 * avg_hp + 6))
        - 0.20 * math.cos(math.radians(4 * avg_hp - 63))
    )
    d_theta = 30 * math.exp(-(((avg_hp - 275) / 25) ** 2))
    rc = 2 * math.sqrt(avg_cp**7 / (avg_cp**7 + 25**7)) if avg_cp > 0 else 0.0
    sl = 1 + (0.015 * (avg_l - 50) ** 2) / math.sqrt(20 + (avg_l - 50) ** 2)
    sc = 1 + 0.045 * avg_cp
    sh = 1 + 0.015 * avg_cp * t
    rt = -math.sin(math.radians(2 * d_theta)) * rc

    return math.sqrt(
        (dlp / sl) ** 2
        + (dcp / sc) ** 2
        + (dhp_big / sh) ** 2
        + rt * (dcp / sc) * (dhp_big / sh)
    )


# --------------------------------------------------------------------------
# Color vision deficiency simulation (Brettel/Vienot-style linear approximation).
# We only need "do these two collapse into each other", not clinical accuracy.
# --------------------------------------------------------------------------

_CVD_MATRICES: dict[str, tuple[tuple[float, ...], ...]] = {
    "protanopia": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "deuteranopia": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
    "tritanopia": (
        (1.255528, -0.076749, -0.178779),
        (-0.078411, 0.930809, 0.147602),
        (0.004733, 0.691367, 0.303900),
    ),
}

CVD_KINDS = tuple(_CVD_MATRICES)


def simulate_cvd(hex_color: str, kind: str) -> str:
    """Simulate how a color appears under a color vision deficiency."""
    if kind not in _CVD_MATRICES:
        raise ValueError(f"unknown cvd kind: {kind!r}")
    m = _CVD_MATRICES[kind]
    r, g, b = (_srgb_to_linear(c) for c in hex_to_rgb(hex_color))

    def to_srgb(c: float) -> float:
        c = max(0.0, min(1.0, c))
        s = 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055
        return s * 255.0

    out = tuple(to_srgb(m[i][0] * r + m[i][1] * g + m[i][2] * b) for i in range(3))
    return rgb_to_hex(out)  # type: ignore[arg-type]


# --------------------------------------------------------------------------
# Label derivation: the contrast-guaranteed variant of a role's ink.
# --------------------------------------------------------------------------

def _mix(hex_a: str, hex_b: str, t: float) -> str:
    a, b = hex_to_rgb(hex_a), hex_to_rgb(hex_b)
    return rgb_to_hex(tuple(a[i] + (b[i] - a[i]) * t for i in range(3)))  # type: ignore[arg-type]


def derive_label_color(ink_hex: str, ground_hex: str, target_lc: float = 75.0) -> str:
    """Darken (or lighten) a role's ink until its label clears `target_lc`
    against the ground. Returns the ink unchanged if it already clears.

    This is why `label` is computed rather than authored: a theme author picks
    one pleasant hue per role, and legibility is guaranteed mechanically.
    """
    if abs(apca_contrast(ink_hex, ground_hex)) >= target_lc:
        return ink_hex
    # Push away from the ground: toward black on light grounds, white on dark.
    ground_lum = _apca_luminance(hex_to_rgb(ground_hex))
    pole = "#000000" if ground_lum > 0.35 else "#FFFFFF"
    best, best_lc = ink_hex, abs(apca_contrast(ink_hex, ground_hex))
    for i in range(1, 21):
        cand = _mix(ink_hex, pole, i / 20)
        lc = abs(apca_contrast(cand, ground_hex))
        if lc > best_lc:
            best, best_lc = cand, lc
        if lc >= target_lc:
            return cand
    return best
