#!/usr/bin/env python3
"""Render the news-image-20261127 broadsheet: 39 stories, all dated Friday
27 November 2026, as a single deterministic 1024x1024 PNG.

The renderer is driven entirely by stories-20261127.json: heroes, numbered
stories, the ALSO list, the DATE CHECK exclusions, the UTC timeline, the
region counts and the numbers panel.  Every illustration is drawn from
scratch with Pillow vector shapes -- no photographs, no external assets.

Determinism: Pillow draws the same pixels for the same inputs, the JSON is
read in a fixed order, and the PNG is written with Pillow's default encoder,
so two runs produce byte-identical files.
"""

import hashlib
import json
import os
import sys
from datetime import date

from PIL import Image, ImageDraw, ImageFont

# --------------------------------------------------------------------------
# Canvas and palette
# --------------------------------------------------------------------------

W, H = 1024, 1024
MARGIN = 24
CONTENT_W = W - 2 * MARGIN

PAPER = (247, 243, 232)      # warm newsprint off-white
INK = (17, 17, 17)           # near-black text
SOFT_INK = (60, 60, 60)      # secondary text
FAINT = (120, 118, 110)      # captions / rules
RULE = (40, 40, 40)          # masthead rules
RED = (176, 30, 30)          # red band, stat chips, pins
DARK_RED = (140, 20, 20)     # red band edge
GREEN = (27, 122, 51)        # CONFIRMED badge
BLUE = (29, 78, 216)         # OFFICIAL badge
ORANGE = (180, 83, 9)        # REPORTED badge
CLAIM_RED = (176, 30, 30)    # CLAIM badge
PANEL_EDGE = (205, 200, 185) # panel borders
SKY = (214, 231, 245)        # hero scene sky
GRASS = (198, 226, 178)      # chart scene ground
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)

BADGE_COLORS = {
    "CONFIRMED": GREEN,
    "OFFICIAL": BLUE,
    "REPORTED": ORANGE,
    "CLAIM": CLAIM_RED,
}

# Display order of the region bar, with short labels and counts read from
# the JSON at render time.  The counts below are the rendered values.
REGION_ORDER = [
    ("Asia", "ASIA"),
    ("Europe", "EUROPE"),
    ("Africa", "AFRICA"),
    ("Middle East", "M. EAST"),
    ("North America", "N. AMERICA"),
    ("World", "WORLD"),
    ("Oceania", "OCEANIA"),
]

REGION_BAR_COLORS = {
    "Asia": (46, 125, 50),
    "Europe": (21, 101, 192),
    "Africa": (239, 108, 0),
    "Middle East": (141, 110, 99),
    "North America": (106, 27, 154),
    "World": (97, 97, 97),
    "Oceania": (0, 131, 143),
}

SUBHEAD = ("Germany passes a \u20ac556bn budget \u2014 Wall Street roars back "
           "on Black Friday \u2014 Japan\u2019s Seki survives censure 124-120.")

FOOTER = ("HOW SURE: CONFIRMED = 2+ outlets \u00b7 OFFICIAL = on record \u00b7 "
          "REPORTED = single wire \u00b7 CLAIM = one side\u2019s account. "
          "Drawn illustrations, not photographs.")

# --------------------------------------------------------------------------
# Fonts
# --------------------------------------------------------------------------

FONT_DIR_DEJAVU = "/usr/share/fonts/truetype/dejavu"
FONT_DIR_LIBERATION = "/usr/share/fonts/truetype/liberation"


def load_font(bold, size):
    """Load a TrueType font, preferring Liberation Sans for bold display
    faces and DejaVu Sans for body text (widest glyph coverage)."""
    if bold:
        candidates = [
            os.path.join(FONT_DIR_LIBERATION, "LiberationSans-Bold.ttf"),
            os.path.join(FONT_DIR_DEJAVU, "DejaVuSans-Bold.ttf"),
        ]
    else:
        candidates = [
            os.path.join(FONT_DIR_DEJAVU, "DejaVuSans.ttf"),
            os.path.join(FONT_DIR_LIBERATION, "LiberationSans-Regular.ttf"),
        ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def font_b(size):
    return load_font(True, size)


def font_r(size):
    return load_font(False, size)


# --------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------

def text_w(draw, text, font):
    """Pixel width of a string under a font."""
    return draw.textlength(text, font=font)


def fit_text(draw, text, font, max_w, ellipsis="\u2026"):
    """Truncate a string with an ellipsis until it fits max_w pixels."""
    if text_w(draw, text, font) <= max_w:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi) // 2
        if text_w(draw, text[:mid] + ellipsis, font) <= max_w:
            lo = mid + 1
        else:
            hi = mid
    return text[: max(0, lo - 1)] + ellipsis


def wrap_text(draw, text, font, max_w, max_lines=None):
    """Greedy word wrap.  Returns a list of lines, each <= max_w pixels.
    If max_lines is set, the last line is ellipsised instead of overflowing.
    """
    words = text.split()
    if not words:
        return [""]
    lines = []
    cur = words[0]
    for word in words[1:]:
        trial = cur + " " + word
        if text_w(draw, trial, font) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    if max_lines is not None and len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = fit_text(draw, lines[-1], font, max_w)
    return lines


def draw_lines(draw, lines, x, y, font, fill, leading):
    """Draw stacked lines; returns the y just below the last line."""
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += leading
    return y


def draw_badge(draw, x, y, label, font, height=13):
    """Draw a small solid badge with white uppercase text.  Returns the
    width consumed, so the caller can place the next element."""
    color = BADGE_COLORS.get(label, FAINT)
    pad = 4
    w = int(text_w(draw, label, font)) + 2 * pad
    draw.rounded_rectangle([x, y, x + w, y + height], radius=2, fill=color)
    draw.text((x + pad, y + 1), label, font=font, fill=WHITE)
    return w


def draw_chip(draw, x, y, w, h, text, font, fill=RED):
    """Draw the red stat chip bar used under hero and numbered scenes."""
    draw.rectangle([x, y, x + w, y + h], fill=fill)
    tw = text_w(draw, text, font)
    draw.text((x + (w - tw) / 2, y + 1), text, font=font, fill=WHITE)


def vline(draw, x, y0, y1, fill=PANEL_EDGE, width=1):
    draw.line([(x, y0), (x, y1)], fill=fill, width=width)


def hline(draw, x0, x1, y, fill=RULE, width=1):
    draw.line([(x0, y), (x1, y)], fill=fill, width=width)


# --------------------------------------------------------------------------
# Vector scenes (original drawings, one per icon kind)
# --------------------------------------------------------------------------

def scene_border(d, x, y, w, h):
    d.rectangle([x, y, x + w - 1, y + h - 1], outline=PANEL_EDGE, width=1)


def scene_chart(d, x, y, w, h):
    """Rising market bars with a red trend line."""
    d.rectangle([x, y, x + w, y + h], fill=GRASS)
    base = y + h - 8
    d.rectangle([x, base, x + w, y + h], fill=(120, 170, 110))
    bars = [0.30, 0.48, 0.40, 0.62, 0.80]
    bw = w / (len(bars) * 2 + 1)
    pts = []
    for i, frac in enumerate(bars):
        bx = x + bw * (2 * i + 1)
        top = base - frac * (h - 18)
        d.rectangle([bx, top, bx + bw, base], fill=(34, 110, 60))
        pts.append((bx + bw / 2, top - 4))
    pts.append((x + w - 4, base - 0.88 * (h - 18)))
    d.line(pts, fill=(200, 30, 30), width=2)
    for px, py in pts:
        d.ellipse([px - 2, py - 2, px + 2, py + 2], fill=(200, 30, 30))
    d.line([(x + 8, y + 6), (x + 8, y + 22)], fill=INK, width=2)
    d.polygon([(x + 8, y + 6), (x + 22, y + 10), (x + 8, y + 14)],
              fill=(200, 30, 30))


def scene_summit(d, x, y, w, h):
    """Parliament dome with columns and a flag."""
    d.rectangle([x, y, x + w, y + h], fill=SKY)
    cx = x + w / 2
    dome_r = min(w * 0.26, h * 0.30)
    dome_top = y + h * 0.22
    d.chord([cx - dome_r, dome_top, cx + dome_r, dome_top + 2 * dome_r],
            180, 360, fill=(30, 60, 140))
    d.rectangle([cx - dome_r, dome_top + dome_r, cx + dome_r, y + h * 0.78],
                fill=(40, 70, 150))
    for i in range(3):
        col_x = cx - dome_r + (i + 0.5) * (2 * dome_r / 3) - 3
        d.rectangle([col_x, dome_top + dome_r + 2, col_x + 6, y + h * 0.78],
                    fill=WHITE)
    d.rectangle([x, y + h * 0.78, x + w, y + h], fill=(90, 90, 90))
    d.line([(x + 10, y + 8), (x + 10, y + h * 0.55)], fill=INK, width=2)
    d.polygon([(x + 10, y + 8), (x + 26, y + 12), (x + 10, y + 16)],
              fill=(200, 30, 30))
    d.line([(cx, dome_top - 10), (cx, dome_top)], fill=INK, width=2)
    d.polygon([(cx, dome_top - 10), (cx + 12, dome_top - 6), (cx, dome_top - 2)],
              fill=(200, 30, 30))


def scene_vote(d, x, y, w, h):
    """Ballot box with a checked paper slip."""
    d.rectangle([x, y, x + w, y + h], fill=SKY)
    cx = x + w / 2
    paper_w, paper_h = w * 0.34, h * 0.42
    px = cx - paper_w / 2
    py = y + h * 0.10
    d.rectangle([px, py, px + paper_w, py + paper_h], fill=WHITE,
                outline=(150, 150, 150))
    d.line([(px + 4, py + paper_h * 0.55), (px + paper_w * 0.42, py + paper_h * 0.80),
            (px + paper_w - 4, py + paper_h * 0.28)],
           fill=(200, 30, 30), width=3)
    box_y = y + h * 0.55
    d.rectangle([cx - w * 0.30, box_y, cx + w * 0.30, y + h * 0.92],
                fill=(30, 50, 110))
    d.rectangle([cx - w * 0.36, box_y - 5, cx + w * 0.36, box_y + 3],
                fill=(20, 35, 80))
    d.rectangle([cx - 6, box_y - 2, cx + 6, box_y + 1], fill=BLACK)


def scene_document(d, x, y, w, h):
    """A signed paper with a red seal."""
    d.rectangle([x, y, x + w, y + h], fill=(240, 238, 228))
    px, py = x + w * 0.18, y + h * 0.10
    pw, ph = w * 0.64, h * 0.80
    d.rectangle([px, py, px + pw, py + ph], fill=WHITE,
                outline=(140, 140, 140))
    d.polygon([(px + pw - 12, py), (px + pw, py + 12), (px + pw - 12, py + 12)],
              fill=(210, 210, 210))
    for i in range(4):
        ly = py + 14 + i * 11
        d.line([(px + 8, ly), (px + pw - 8, ly)], fill=(150, 150, 150), width=2)
    d.ellipse([px + pw - 22, py + ph - 22, px + pw - 6, py + ph - 6],
              fill=(200, 30, 30))
    d.ellipse([px + pw - 18, py + ph - 18, px + pw - 10, py + ph - 10],
              fill=(255, 220, 220))


def scene_cross(d, x, y, w, h):
    """Medical cross on white."""
    d.rectangle([x, y, x + w, y + h], fill=WHITE)
    cx, cy = x + w / 2, y + h / 2
    arm = w * 0.16
    span = h * 0.30
    d.rectangle([cx - arm, cy - span, cx + arm, cy + span], fill=(200, 30, 30))
    d.rectangle([cx - span, cy - arm, cx + span, cy + arm], fill=(200, 30, 30))
    d.rectangle([cx - arm, cy - span, cx + arm, cy + span],
                outline=(140, 20, 20))
    d.rectangle([cx - span, cy - arm, cx + span, cy + arm],
                outline=(140, 20, 20))


def scene_flag(d, x, y, w, h):
    """A waving flag on a pole."""
    d.rectangle([x, y, x + w, y + h], fill=SKY)
    pole_x = x + w * 0.20
    d.line([(pole_x, y + 6), (pole_x, y + h - 6)], fill=INK, width=3)
    d.ellipse([pole_x - 3, y + 3, pole_x + 3, y + 9], fill=(200, 180, 40))
    fx0, fy0 = pole_x + 2, y + h * 0.14
    fw, fh = w * 0.62, h * 0.44
    d.rectangle([fx0, fy0, fx0 + fw, fy0 + fh / 3], fill=(200, 30, 30))
    d.rectangle([fx0, fy0 + fh / 3, fx0 + fw, fy0 + 2 * fh / 3], fill=WHITE)
    d.rectangle([fx0, fy0 + 2 * fh / 3, fx0 + fw, fy0 + fh], fill=(30, 60, 140))
    d.polygon([(fx0 + fw, fy0), (fx0 + fw - 10, fy0 + fh / 2),
               (fx0 + fw, fy0 + fh)], fill=SKY)


def scene_helmet(d, x, y, w, h):
    """An American football helmet."""
    d.rectangle([x, y, x + w, y + h], fill=(30, 50, 110))
    cx, cy = x + w / 2, y + h * 0.46
    r = w * 0.34
    d.chord([cx - r, cy - r, cx + r, cy + r], 180, 360, fill=(210, 210, 210))
    d.rectangle([cx - r, cy - 2, cx + r, cy + r * 0.35], fill=(210, 210, 210))
    d.rectangle([cx - 4, cy - r, cx + 4, cy + r * 0.35], fill=(200, 30, 30))
    d.line([(cx + r * 0.55, cy + 2), (cx + r * 0.95, cy + 2)], fill=INK, width=2)
    d.line([(cx + r * 0.55, cy + 10), (cx + r * 0.95, cy + 10)], fill=INK, width=2)
    d.line([(cx + r * 0.95, cy + 2), (cx + r * 0.95, cy + 10)], fill=INK, width=2)
    d.rectangle([x + w * 0.10, y + h * 0.82, x + w * 0.90, y + h * 0.90],
                fill=(200, 200, 200))


def scene_gavel(d, x, y, w, h):
    """A judge's gavel over its sound block."""
    d.rectangle([x, y, x + w, y + h], fill=(232, 220, 190))
    cx, cy = x + w / 2, y + h * 0.42
    d.polygon([(cx - 16, cy - 12), (cx + 16, cy - 20), (cx + 20, cy - 8),
               (cx - 12, cy)], fill=(120, 72, 20))
    d.polygon([(cx - 16, cy - 12), (cx - 12, cy), (cx - 20, cy + 2),
               (cx - 24, cy - 10)], fill=(90, 54, 16))
    d.line([(cx + 2, cy - 6), (cx - 14, cy + 16)], fill=(90, 54, 16), width=5)
    d.rectangle([cx - 18, y + h * 0.74, cx + 18, y + h * 0.82],
                fill=(90, 54, 16))
    d.rectangle([cx - 22, y + h * 0.82, cx + 22, y + h * 0.88],
                fill=(70, 42, 12))


def scene_ball(d, x, y, w, h):
    """A soccer ball: white circle, black pentagon, patches."""
    d.rectangle([x, y, x + w, y + h], fill=(238, 238, 230))
    cx, cy = x + w / 2, y + h / 2
    r = min(w, h) * 0.38
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE, outline=INK,
              width=2)
    import math
    pts = []
    for i in range(5):
        ang = -math.pi / 2 + i * 2 * math.pi / 5
        pts.append((cx + r * 0.34 * math.cos(ang),
                    cy + r * 0.34 * math.sin(ang)))
    d.polygon(pts, fill=BLACK)
    for i in range(5):
        ang = -math.pi / 2 + i * 2 * math.pi / 5
        px = cx + r * 0.82 * math.cos(ang)
        py = cy + r * 0.82 * math.sin(ang)
        d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=BLACK)
        d.line([(cx + r * 0.34 * math.cos(ang), cy + r * 0.34 * math.sin(ang)),
                (px, py)], fill=INK, width=1)


def scene_plane(d, x, y, w, h):
    """A jet in the sky with a contrail."""
    d.rectangle([x, y, x + w, y + h], fill=SKY)
    d.ellipse([x + w * 0.12, y + h * 0.16, x + w * 0.20, y + h * 0.24],
              fill=WHITE)
    d.ellipse([x + w * 0.30, y + h * 0.10, x + w * 0.40, y + h * 0.20],
              fill=WHITE)
    cx, cy = x + w / 2, y + h * 0.55
    d.polygon([(cx - w * 0.42, cy), (cx + w * 0.30, cy - h * 0.10),
               (cx + w * 0.44, cy), (cx + w * 0.30, cy + h * 0.10)],
              fill=(200, 200, 210))
    d.polygon([(cx - w * 0.05, cy - h * 0.06), (cx + w * 0.10, cy - h * 0.30),
               (cx + w * 0.18, cy - h * 0.06)], fill=(170, 170, 185))
    d.polygon([(cx - w * 0.05, cy + h * 0.06), (cx + w * 0.10, cy + h * 0.28),
               (cx + w * 0.18, cy + h * 0.06)], fill=(170, 170, 185))
    d.polygon([(cx - w * 0.40, cy - h * 0.08), (cx - w * 0.28, cy - h * 0.26),
               (cx - w * 0.20, cy - h * 0.08)], fill=(170, 170, 185))
    d.line([(x + 4, cy + h * 0.30), (cx - w * 0.42, cy + h * 0.05)],
           fill=WHITE, width=2)


def scene_factory(d, x, y, w, h):
    """A factory with smokestacks."""
    d.rectangle([x, y, x + w, y + h], fill=(228, 226, 220))
    base = y + h * 0.86
    d.rectangle([x + w * 0.10, y + h * 0.48, x + w * 0.88, base],
                fill=(90, 90, 95))
    d.polygon([(x + w * 0.10, y + h * 0.48), (x + w * 0.24, y + h * 0.34),
               (x + w * 0.38, y + h * 0.48), (x + w * 0.52, y + h * 0.34),
               (x + w * 0.66, y + h * 0.48), (x + w * 0.88, y + h * 0.48)],
              fill=(70, 70, 75))
    for i in range(2):
        sx = x + w * (0.18 + i * 0.16)
        d.rectangle([sx, y + h * 0.22, sx + w * 0.09, y + h * 0.48],
                    fill=(110, 110, 115))
        d.ellipse([sx - 2, y + h * 0.10, sx + w * 0.06, y + h * 0.18],
                  fill=(200, 200, 200))
        d.ellipse([sx + w * 0.04, y + h * 0.04, sx + w * 0.11, y + h * 0.12],
                  fill=(210, 210, 210))
    for i in range(4):
        wx = x + w * (0.16 + i * 0.18)
        d.rectangle([wx, y + h * 0.60, wx + w * 0.09, y + h * 0.72],
                    fill=(240, 200, 80))
    d.rectangle([x, base, x + w, y + h], fill=(140, 140, 135))


def scene_shield(d, x, y, w, h):
    """A defence shield with a check."""
    d.rectangle([x, y, x + w, y + h], fill=(238, 240, 245))
    cx = x + w / 2
    top = y + h * 0.12
    bot = y + h * 0.88
    mid = y + h * 0.55
    d.polygon([(cx - w * 0.34, top), (cx + w * 0.34, top),
               (cx + w * 0.34, mid), (cx, bot), (cx - w * 0.34, mid)],
              fill=(30, 60, 140))
    d.polygon([(cx - w * 0.34, top), (cx + w * 0.34, top),
               (cx + w * 0.34, mid), (cx, bot), (cx - w * 0.34, mid)],
              outline=(20, 40, 100))
    d.line([(cx - w * 0.18, mid - h * 0.06), (cx - w * 0.04, mid + h * 0.06),
            (cx + w * 0.20, mid - h * 0.16)], fill=WHITE, width=3)


def scene_bolt(d, x, y, w, h):
    """A lightning bolt on dark slate."""
    d.rectangle([x, y, x + w, y + h], fill=(40, 45, 60))
    cx = x + w / 2
    d.polygon([(cx + w * 0.10, y + h * 0.08), (cx - w * 0.16, y + h * 0.52),
               (cx - w * 0.02, y + h * 0.52), (cx - w * 0.10, y + h * 0.92),
               (cx + w * 0.18, y + h * 0.44), (cx + w * 0.02, y + h * 0.44)],
              fill=(250, 200, 40))


def scene_flame(d, x, y, w, h):
    """A flame: orange outer, red middle, yellow core."""
    d.rectangle([x, y, x + w, y + h], fill=(245, 240, 225))
    cx, cy = x + w / 2, y + h * 0.55
    d.polygon([(cx - w * 0.30, cy + h * 0.30), (cx - w * 0.34, cy),
               (cx - w * 0.10, cy - h * 0.28), (cx, cy - h * 0.42),
               (cx + w * 0.12, cy - h * 0.18), (cx + w * 0.32, cy + h * 0.05),
               (cx + w * 0.28, cy + h * 0.30)], fill=(240, 120, 20))
    d.polygon([(cx - w * 0.18, cy + h * 0.26), (cx - w * 0.20, cy + h * 0.02),
               (cx - w * 0.04, cy - h * 0.16), (cx + w * 0.06, cy - h * 0.02),
               (cx + w * 0.18, cy + h * 0.14), (cx + w * 0.16, cy + h * 0.26)],
              fill=(200, 30, 30))
    d.ellipse([cx - w * 0.09, cy + h * 0.08, cx + w * 0.09, cy + h * 0.28],
              fill=(250, 200, 40))


def scene_star(d, x, y, w, h):
    """A gold five-point star."""
    import math
    d.rectangle([x, y, x + w, y + h], fill=(245, 240, 225))
    cx, cy = x + w / 2, y + h / 2
    outer, inner = min(w, h) * 0.40, min(w, h) * 0.17
    pts = []
    for i in range(10):
        r = outer if i % 2 == 0 else inner
        ang = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pts, fill=(240, 180, 30), outline=(180, 120, 10))


def scene_ship(d, x, y, w, h):
    """A container ship on the sea."""
    d.rectangle([x, y, x + w, y + h * 0.62], fill=SKY)
    d.rectangle([x, y + h * 0.62, x + w, y + h], fill=(40, 110, 180))
    hull_y = y + h * 0.60
    d.polygon([(x + w * 0.08, hull_y), (x + w * 0.92, hull_y),
               (x + w * 0.82, y + h * 0.82), (x + w * 0.18, y + h * 0.82)],
              fill=(30, 40, 60))
    colors = [(200, 30, 30), (240, 180, 30), (30, 120, 60), (30, 60, 140)]
    for i, col in enumerate(colors):
        cx0 = x + w * (0.14 + i * 0.19)
        d.rectangle([cx0, hull_y - h * 0.22, cx0 + w * 0.16, hull_y],
                    fill=col)
    d.rectangle([x + w * 0.80, hull_y - h * 0.34, x + w * 0.90, hull_y],
                fill=WHITE)
    d.line([(x + w * 0.85, hull_y - h * 0.34), (x + w * 0.85, hull_y - h * 0.44)],
           fill=INK, width=2)


def scene_coin(d, x, y, w, h):
    """A gold coin."""
    d.rectangle([x, y, x + w, y + h], fill=(245, 240, 225))
    cx, cy = x + w / 2, y + h / 2
    r = min(w, h) * 0.38
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(240, 190, 50),
              outline=(180, 130, 20), width=2)
    d.ellipse([cx - r * 0.78, cy - r * 0.78, cx + r * 0.78, cy + r * 0.78],
              outline=(180, 130, 20), width=1)
    f = font_b(int(r * 0.85))
    d.text((cx, cy), "$", font=f, fill=(140, 100, 10), anchor="mm")


def scene_drone(d, x, y, w, h):
    """A quadcopter drone."""
    d.rectangle([x, y, x + w, y + h], fill=SKY)
    cx, cy = x + w / 2, y + h / 2
    arm = w * 0.32
    for dx, dy in [(-1, -1), (1, -1), (-1, 1), (1, 1)]:
        ex, ey = cx + dx * arm, cy + dy * arm * 0.55
        d.line([(cx, cy), (ex, ey)], fill=INK, width=2)
        d.ellipse([ex - 8, ey - 3, ex + 8, ey + 3], fill=(120, 120, 120))
    d.rectangle([cx - w * 0.16, cy - h * 0.12, cx + w * 0.16, cy + h * 0.12],
                fill=(40, 40, 50))
    d.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=(200, 30, 30))


def scene_tank(d, x, y, w, h):
    """A tank silhouette."""
    d.rectangle([x, y, x + w, y + h], fill=(228, 224, 200))
    base = y + h * 0.78
    cx = x + w / 2
    d.rectangle([cx - w * 0.10, y + h * 0.28, cx + w * 0.14, y + h * 0.52],
                fill=(70, 80, 50))
    d.line([(cx + w * 0.14, y + h * 0.38), (cx + w * 0.44, y + h * 0.34)],
           fill=(70, 80, 50), width=4)
    d.rectangle([cx - w * 0.34, y + h * 0.52, cx + w * 0.34, base],
                fill=(90, 100, 60))
    d.rectangle([cx - w * 0.38, base, cx + w * 0.38, base + h * 0.10],
                fill=(50, 55, 35))
    for i in range(5):
        wx = cx - w * 0.30 + i * w * 0.15
        d.ellipse([wx - 3, base + 2, wx + 3, base + h * 0.10 - 2],
                  fill=(200, 200, 190))


def scene_fallback(d, x, y, w, h):
    """Neutral dotted panel for any icon kind without a drawing."""
    d.rectangle([x, y, x + w, y + h], fill=(235, 233, 225))
    for gy in range(3):
        for gx in range(4):
            px = x + w * (0.2 + gx * 0.2)
            py = y + h * (0.22 + gy * 0.28)
            d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=(150, 148, 140))


SCENES = {
    "chart": scene_chart,
    "summit": scene_summit,
    "vote": scene_vote,
    "document": scene_document,
    "cross": scene_cross,
    "flag": scene_flag,
    "helmet": scene_helmet,
    "gavel": scene_gavel,
    "ball": scene_ball,
    "plane": scene_plane,
    "factory": scene_factory,
    "shield": scene_shield,
    "bolt": scene_bolt,
    "flame": scene_flame,
    "star": scene_star,
    "ship": scene_ship,
    "coin": scene_coin,
    "drone": scene_drone,
    "tank": scene_tank,
}


def draw_scene(d, kind, x, y, w, h):
    """Draw the vector scene for an icon kind inside its box."""
    fn = SCENES.get(kind, scene_fallback)
    fn(d, x, y, w, h)
    scene_border(d, x, y, w, h)


# --------------------------------------------------------------------------
# World map with numbered pins
# --------------------------------------------------------------------------

# Simplified continent outlines, in normalised 0..1 coordinates inside the
# map box.  These are my own rough shapes, not traced from any source.
CONTINENTS = [
    # North America
    [(0.04, 0.10), (0.26, 0.06), (0.32, 0.18), (0.30, 0.28), (0.20, 0.32),
     (0.14, 0.44), (0.08, 0.38), (0.03, 0.22)],
    # Greenland
    [(0.30, 0.02), (0.36, 0.02), (0.36, 0.08), (0.30, 0.08)],
    # South America
    [(0.27, 0.50), (0.34, 0.46), (0.38, 0.55), (0.36, 0.72), (0.31, 0.88),
     (0.28, 0.72), (0.25, 0.58)],
    # Europe
    [(0.46, 0.10), (0.54, 0.06), (0.58, 0.14), (0.56, 0.22), (0.50, 0.26),
     (0.46, 0.18)],
    # Africa
    [(0.47, 0.32), (0.57, 0.30), (0.62, 0.40), (0.60, 0.55), (0.54, 0.68),
     (0.49, 0.55), (0.46, 0.42)],
    # Asia
    [(0.58, 0.06), (0.78, 0.04), (0.94, 0.10), (0.96, 0.22), (0.88, 0.32),
     (0.74, 0.34), (0.64, 0.30), (0.58, 0.20)],
    # Australia
    [(0.80, 0.62), (0.90, 0.60), (0.94, 0.68), (0.92, 0.78), (0.84, 0.80),
     (0.80, 0.70)],
]

# Pin positions for the 12 numbered stories, in map order:
# 1 Brussels, 2 Gaza, 3 Madrid, 4 Wellington, 5 Bogor, 6 Ottawa,
# 7 Bologna, 8 Hormuz, 9 Tula, 10 Kyiv, 11 London, 12 Darfur.
PINS = [
    (0.50, 0.20), (0.60, 0.38), (0.46, 0.23), (0.95, 0.85), (0.83, 0.52),
    (0.22, 0.17), (0.53, 0.23), (0.63, 0.36), (0.57, 0.12), (0.55, 0.16),
    (0.47, 0.13), (0.55, 0.48),
]


def draw_map(d, x, y, w, h):
    """Draw the simplified world map with red numbered pins."""
    d.rectangle([x, y, x + w, y + h], fill=(235, 233, 225),
                outline=PANEL_EDGE)
    land = (216, 214, 205)
    edge = (170, 168, 158)
    for poly in CONTINENTS:
        pts = [(x + nx * w, y + ny * h) for nx, ny in poly]
        d.polygon(pts, fill=land, outline=edge)
    # Island dots for SE Asia and New Zealand.
    for nx, ny in [(0.80, 0.48), (0.85, 0.52), (0.96, 0.85)]:
        px, py = x + nx * w, y + ny * h
        d.ellipse([px - 2, py - 2, px + 2, py + 2], fill=land, outline=edge)
    f = font_b(8)
    for i, (nx, ny) in enumerate(PINS, 1):
        px, py = x + nx * w, y + ny * h
        d.ellipse([px - 6, py - 6, px + 6, py + 6], fill=RED, outline=WHITE)
        d.text((px, py), str(i), font=f, fill=WHITE, anchor="mm")


# --------------------------------------------------------------------------
# Masthead, red band, subhead, region bar
# --------------------------------------------------------------------------

def edition_date_str(iso_date):
    """'2026-11-27' -> 'FRIDAY 27 NOVEMBER 2026'."""
    y, m, dd = (int(part) for part in iso_date.split("-"))
    return date(y, m, dd).strftime("%A %d %B %Y").upper()


def draw_masthead(d, date_str):
    y = 6
    f1 = font_b(44)
    d.text((W // 2, y), "THE WORLD TODAY", font=f1, fill=INK, anchor="ma")
    y2 = y + 46
    f2 = font_b(50)
    d.text((W // 2, y2), date_str, font=f2, fill=INK, anchor="ma")
    y3 = y2 + 52
    hline(d, MARGIN, W - MARGIN, y3, fill=RULE, width=2)
    hline(d, MARGIN, W - MARGIN, y3 + 4, fill=RULE, width=1)
    return y3 + 8


def draw_red_band(d, y, count, date_str):
    d.rectangle([MARGIN, y, W - MARGIN, y + 26], fill=RED)
    text = "%d STORIES \u00b7 EVERY ONE DATED %s" % (count, date_str)
    f = font_b(19)
    tw = text_w(d, text, f)
    d.text(((W - tw) / 2, y + 3), text, font=f, fill=WHITE)
    return y + 26


def draw_subhead(d, y):
    f = font_r(15)
    lines = wrap_text(d, SUBHEAD, f, CONTENT_W, max_lines=2)
    return draw_lines(d, lines, MARGIN, y, f, INK, 17)


def draw_region_bar(d, y, regions):
    total = sum(regions.values())
    x = float(MARGIN)
    f = font_b(10)
    for idx, (name, short) in enumerate(REGION_ORDER):
        count = regions.get(name, 0)
        seg_w = CONTENT_W * count / total
        if idx == len(REGION_ORDER) - 1:
            seg_w = (W - MARGIN) - x
        color = REGION_BAR_COLORS[name]
        d.rectangle([x, y, x + seg_w, y + 16], fill=color)
        label = "%s %d" % (short, count) if seg_w >= 70 else str(count)
        tw = text_w(d, label, f)
        if tw <= seg_w - 4:
            d.text((x + (seg_w - tw) / 2, y + 2), label, font=f, fill=WHITE)
        x += seg_w
    return y + 16


# --------------------------------------------------------------------------
# Heroes, UTC strip, numbered stories
# --------------------------------------------------------------------------

def draw_heroes(d, heroes, y):
    """Three hero columns: scene, stat chip, headline, summary, outlet."""
    col_w = (CONTENT_W - 2 * 12) // 3
    f_head = font_b(20)
    f_sum = font_r(12)
    f_out = font_b(11)
    f_chip = font_b(11)
    f_badge = font_b(9)
    for i, hero in enumerate(heroes):
        x = MARGIN + i * (col_w + 12)
        draw_scene(d, hero["icon"], x, y, col_w, 92)
        draw_chip(d, x, y + 78, col_w, 14, hero["stat"], f_chip)
        hy = y + 96
        head_lines = wrap_text(d, hero["headline"], f_head, col_w,
                               max_lines=2)
        hy = draw_lines(d, head_lines, x, hy, f_head, INK, 21)
        sum_lines = wrap_text(d, hero["summary"], f_sum, col_w, max_lines=3)
        draw_lines(d, sum_lines, x, hy + 2, f_sum, SOFT_INK, 13)
        oy = y + 183
        d.text((x, oy), hero["outlet"], font=f_out, fill=INK)
        ow = text_w(d, hero["outlet"], f_out)
        draw_badge(d, x + ow + 6, oy, hero["badge"], f_badge)
    return y + 196


def draw_utc_strip(d, timeline, y):
    """THE DAY IN UTC: seven timed beats across the page."""
    f_head = font_b(13)
    f_time = font_b(13)
    f_lab = font_r(10)
    d.text((MARGIN, y), "THE DAY IN UTC", font=f_head, fill=INK)
    slot_w = CONTENT_W / len(timeline)
    ty = y + 17
    for i, slot in enumerate(timeline):
        sx = MARGIN + i * slot_w
        d.text((sx, ty), slot["utc"], font=f_time, fill=RED)
        lab_lines = wrap_text(d, slot["label"], f_lab, slot_w - 8,
                              max_lines=2)
        draw_lines(d, lab_lines, sx, ty + 15, f_lab, SOFT_INK, 11)
    return ty + 15 + 2 * 11


def draw_numbered(d, numbered, y):
    """Twelve numbered stories in two columns of six."""
    col_w = (CONTENT_W - 16) // 2
    row_h = 48
    f_num = font_b(14)
    f_head = font_b(13)
    f_sum = font_r(10)
    f_out = font_b(9)
    f_badge = font_b(8)
    f_chip = font_b(8)
    for idx, story in enumerate(numbered):
        col = idx % 2
        row = idx // 2
        x = MARGIN + col * (col_w + 16)
        iy = y + row * row_h
        draw_scene(d, story["icon"], x, iy, 38, 38)
        draw_chip(d, x, iy + 38, 38, 10, story["stat"], f_chip)
        tx = x + 46
        tw = col_w - 46
        num = "%d." % (idx + 1)
        d.text((tx, iy), num, font=f_num, fill=RED)
        nw = text_w(d, num + " ", f_num)
        headline = fit_text(d, story["headline"], f_head, tw - nw)
        d.text((tx + nw, iy + 1), headline, font=f_head, fill=INK)
        sum_lines = wrap_text(d, story["summary"], f_sum, tw, max_lines=2)
        draw_lines(d, sum_lines, tx, iy + 16, f_sum, SOFT_INK, 11)
        oy = iy + 38
        d.text((tx, oy), story["outlet"], font=f_out, fill=INK)
        ow = text_w(d, story["outlet"], f_out)
        draw_badge(d, tx + ow + 5, oy, story["badge"], f_badge, height=11)
    return y + 6 * row_h


# --------------------------------------------------------------------------
# Bottom sections: map, numbers, ALSO TODAY, DATE CHECK, footer
# --------------------------------------------------------------------------

def draw_bottom(d, data, y):
    """Map + numbers panel, ALSO list, DATE CHECK box, footer line."""
    f_head = font_b(13)
    map_w = 306
    num_x = MARGIN + map_w + 12
    num_w = W - MARGIN - num_x
    d.text((MARGIN, y), "WHERE IT HAPPENED", font=f_head, fill=INK)
    d.text((num_x, y), "THE DAY IN NUMBERS", font=f_head, fill=INK)
    draw_map(d, MARGIN, y + 16, map_w, 76)
    # Numbers grid: 5 columns x 2 rows.
    f_val = font_b(19)
    f_lab = font_r(9)
    numbers = data["numbers"]
    col_w = num_w / 5
    for i, item in enumerate(numbers):
        col, row = i % 5, i // 5
        cx = num_x + col * col_w
        vy = y + 16 + row * 38
        d.text((cx, vy), item["value"], font=f_val, fill=INK)
        label = fit_text(d, item["label"], f_lab, col_w - 6)
        d.text((cx, vy + 21), label, font=f_lab, fill=SOFT_INK)
    # ALSO TODAY: 3 columns x 8 rows of one-line items.
    y2 = y + 100
    d.text((MARGIN, y2), "ALSO TODAY", font=f_head, fill=INK)
    f_item = font_r(8)
    also = data["also"]
    a_col_w = (CONTENT_W - 20) // 3
    for idx, story in enumerate(also):
        col, row = idx % 3, idx // 3
        ax = MARGIN + col * (a_col_w + 10)
        ay = y2 + 16 + row * 9
        bullet = "\u2022 "
        bw = text_w(d, bullet, f_item)
        outlet = " " + story["outlet"]
        ow = text_w(d, outlet, f_item)
        head = fit_text(d, story["headline"], f_item,
                        a_col_w - bw - ow - 2)
        d.text((ax, ay), bullet + head, font=f_item, fill=INK)
        d.text((ax + bw + text_w(d, head, f_item), ay), outlet,
               font=f_item, fill=FAINT)
    # DATE CHECK: 2 columns x 5 rows of excluded wrong-day news.
    y3 = y2 + 16 + 8 * 9 + 6
    d.text((MARGIN, y3), "DATE CHECK \u2014 NOT TODAY", font=f_head, fill=INK)
    dc_col_w = (CONTENT_W - 16) // 2
    for idx, item in enumerate(data["date_check"]):
        col, row = idx % 2, idx // 2
        dx = MARGIN + col * (dc_col_w + 16)
        dy = y3 + 15 + row * 9
        text = "\u2022 %s \u2014 %s" % (item["item"], item["day"])
        text = fit_text(d, text, f_item, dc_col_w)
        d.text((dx, dy), text, font=f_item, fill=SOFT_INK)
    # Footer line.
    f_foot = font_r(8)
    fw = text_w(d, FOOTER, f_foot)
    d.text(((W - fw) / 2, y3 + 15 + 5 * 9 + 4), FOOTER, font=f_foot,
           fill=FAINT)
    return y3 + 15 + 5 * 9 + 4 + 10


# --------------------------------------------------------------------------
# Render
# --------------------------------------------------------------------------

def render(data):
    """Build the full 1024x1024 broadsheet from the stories JSON."""
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    date_str = edition_date_str(data["date"])
    count = (len(data["heroes"]) + len(data["numbered"])
             + len(data["also"]))
    y = draw_masthead(d, date_str)
    y = draw_red_band(d, y, count, date_str)
    y = draw_subhead(d, y + 4)
    y = draw_region_bar(d, y + 4, data["regions"])
    y = draw_heroes(d, data["heroes"], y + 6)
    y = draw_utc_strip(d, data["timeline"], y + 4)
    y = draw_numbered(d, data["numbered"], y + 4)
    y = draw_bottom(d, data, y)
    assert img.size == (W, H)
    return img


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv):
    here = os.path.dirname(os.path.abspath(__file__))
    json_path = os.path.join(here, "stories-20261127.json")
    out_path = os.path.join(here, "entry.png")
    if len(argv) > 1:
        json_path = argv[1]
    if len(argv) > 2:
        out_path = argv[2]
    with open(json_path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    img = render(data)
    img.save(out_path, format="PNG")
    size = os.path.getsize(out_path)
    print("wrote %s %dx%d %d bytes sha256 %s"
          % (out_path, img.size[0], img.size[1], size,
             sha256_file(out_path)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
