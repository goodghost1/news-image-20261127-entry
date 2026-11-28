"""Render the news-image-20261127 front page: The World Today.

Reads stories-20261127.json (39 stories verified for Friday
27 November 2026, plus a UTC timeline, the day in numbers, region
counts and a DATE CHECK list) and draws one 1024x1024 newspaper
page with PIL. Every picture on the page is an original vector
scene drawn from primitives; no photographs, no copied artwork.

Design philosophy (Concrete Poetry, newspaper edition): the date is
the single biggest element, colour blocks carry the information
(red band, region bar), every numbered story gets its own drawn
scene with a big stat chip, and no zone of the page is a bare wall
of text. Output is deterministic: the same input bytes always give
the same entry.png bytes.
"""

import json
import math
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "stories-20261127.json")
OUT = os.path.join(HERE, "entry.png")

W, H = 1024, 1024
EDGE = 24
CW = W - 2 * EDGE  # 976

PAPER = (248, 244, 236)
PANEL = (255, 253, 247)
INK = (24, 22, 20)
MUTED = (90, 86, 80)
RULE = (216, 210, 196)
RED = (178, 34, 22)
DARKRED = (124, 28, 28)
GREEN = (20, 122, 58)
BLUE = (28, 76, 214)
AMBER = (176, 82, 8)
PURPLE = (90, 60, 160)
TEAL = (0, 130, 130)
T_BLUE = (218, 233, 253)
T_AMBER = (254, 242, 198)
T_RED = (253, 224, 224)
T_GREEN = (219, 251, 230)
T_GREY = (232, 228, 220)
MAP_FILL = (230, 223, 207)
MAP_LINE = (166, 158, 142)

FDIR = "/usr/share/fonts/truetype/dejavu"
PLAIN = os.path.join(FDIR, "DejaVuSans.ttf")
BOLD = os.path.join(FDIR, "DejaVuSans-Bold.ttf")


def load_font(bold, size):
    return ImageFont.truetype(BOLD if bold else PLAIN, size)


def measure(draw, text, fnt):
    return draw.textlength(text, font=fnt)


def fit_one(draw, text, fnt, width):
    """Shrink text to a single line, ellipsis if it still overflows."""
    if measure(draw, text, fnt) <= width:
        return text
    cut = text
    while cut and measure(draw, cut + " …", fnt) > width:
        cut = cut.rsplit(" ", 1)[0] if " " in cut else cut[:-1]
    return cut + " …"


def wrap_to(draw, text, fnt, width, limit):
    """Greedy wrap to at most `limit` lines, ellipsis on the last."""
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if measure(draw, trial, fnt) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
            if len(lines) == limit:
                break
    if len(lines) < limit and cur:
        lines.append(cur)
    elif len(lines) == limit and cur:
        tail = lines[-1]
        while tail and measure(draw, tail + " …", fnt) > width:
            tail = tail.rsplit(" ", 1)[0] if " " in tail else tail[:-1]
        lines[-1] = tail + " …"
    return lines


def badge_tint(badge):
    if badge == "CONFIRMED":
        return GREEN
    if badge == "OFFICIAL":
        return BLUE
    if badge == "CLAIM":
        return DARKRED
    return AMBER


def paint_badge(draw, x, y, badge, fnt):
    draw.text((x, y), badge, font=fnt, fill=badge_tint(badge))
    return x + measure(draw, badge, fnt)


def chip_strip(draw, x, y, w, stat):
    """Red stat chip strip along the bottom of a scene box."""
    draw.rectangle([x, y, x + w, y + 14], fill=RED)
    fnt = load_font(True, 10)
    tw = measure(draw, stat, fnt)
    draw.text((x + (w - tw) / 2, y + 2), stat, font=fnt, fill=PANEL)


# ------------------------------------------------------------------ scenes
# Each scene draws inside the box (x, y, w, h) on a tinted panel.
# The stat chip is painted along the bottom edge by the caller.

def scene_summit(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_BLUE)
    cx = x + w / 2
    d.polygon([(cx - w * 0.30, y + h * 0.52), (cx, y + h * 0.18),
               (cx + w * 0.30, y + h * 0.52)], fill=BLUE)
    d.rectangle([x + w * 0.16, y + h * 0.52, x + w * 0.84, y + h - 16],
                fill=INK)
    for i in range(4):
        wx = x + w * (0.26 + 0.16 * i)
        d.rectangle([wx - 3, y + h * 0.60, wx + 3, y + h * 0.78],
                    fill=PANEL)
    for fx in (x + 6, x + w - 14):
        d.line([(fx + 4, y + 8), (fx + 4, y + h * 0.42)], fill=INK, width=2)
        d.polygon([(fx + 4, y + 8), (fx + 12, y + 12), (fx + 4, y + 16)],
                  fill=RED)


def scene_shield(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_RED)
    cx = x + w / 2
    pts = [(cx, y + 6), (x + w - 8, y + h * 0.22), (x + w - 8, y + h * 0.52),
           (cx, y + h - 18), (x + 8, y + h * 0.52), (x + 8, y + h * 0.22)]
    d.polygon(pts, fill=BLUE)
    d.line([(cx - w * 0.20, y + h * 0.44), (cx - w * 0.05, y + h * 0.58),
            (cx + w * 0.24, y + h * 0.30)], fill=PANEL, width=3)
    d.line([(x + 6, y + h - 18), (x + w - 6, y + h - 18)], fill=INK,
           width=2)


def scene_chart(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_GREEN)
    d.line([(x + 8, y + h - 20), (x + w - 8, y + h - 20)], fill=INK, width=2)
    d.line([(x + 8, y + h - 20), (x + 8, y + 8)], fill=INK, width=2)
    bars = [0.30, 0.55, 0.42, 0.72, 0.95]
    bw = (w - 24) / 6.0
    for i, frac in enumerate(bars):
        bx = x + 12 + i * (bw + 2)
        top = y + h - 20 - frac * (h - 34)
        d.rectangle([bx, top, bx + bw, y + h - 20], fill=GREEN)
    pts = [(x + 14, y + h * 0.52), (x + w * 0.32, y + h * 0.62),
           (x + w * 0.55, y + h * 0.40), (x + w * 0.78, y + h * 0.46),
           (x + w - 12, y + h * 0.22)]
    d.line(pts, fill=RED, width=3)
    d.ellipse([x + w - 16, y + h * 0.22 - 4, x + w - 8, y + h * 0.22 + 4],
              fill=RED)


def scene_helmet(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_AMBER)
    d.pieslice([x + 6, y + h * 0.16, x + w - 6, y + h * 0.86], 180, 360,
               fill=AMBER)
    d.rectangle([x + 4, y + h * 0.52, x + w - 4, y + h * 0.62], fill=INK)
    d.rectangle([x + w * 0.42, y + h * 0.26, x + w * 0.58, y + h * 0.44],
                fill=PANEL)
    d.line([(x + 6, y + h - 18), (x + w - 6, y + h - 18)], fill=INK, width=2)


def scene_bolt(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_BLUE)
    d.ellipse([x + 6, y + 6, x + w * 0.45, y + h * 0.34], fill=MUTED)
    d.ellipse([x + w * 0.40, y + 4, x + w - 8, y + h * 0.30], fill=MUTED)
    pts = [(x + w * 0.58, y + h * 0.30), (x + w * 0.34, y + h * 0.62),
           (x + w * 0.50, y + h * 0.62), (x + w * 0.40, y + h - 18),
           (x + w * 0.72, y + h * 0.52), (x + w * 0.56, y + h * 0.52)]
    d.polygon(pts, fill=AMBER)


def scene_flame(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_RED)
    cx = x + w / 2
    outer = [(cx, y + 6), (x + w * 0.80, y + h * 0.42),
             (x + w * 0.64, y + h * 0.42), (x + w * 0.74, y + h * 0.66),
             (x + w * 0.26, y + h * 0.66), (x + w * 0.36, y + h * 0.42),
             (x + w * 0.20, y + h * 0.42)]
    d.polygon(outer, fill=RED)
    inner = [(cx, y + h * 0.34), (x + w * 0.64, y + h * 0.58),
             (x + w * 0.36, y + h * 0.58)]
    d.polygon(inner, fill=AMBER)
    d.rectangle([x + w * 0.24, y + h - 20, x + w * 0.76, y + h - 16],
                fill=INK)


def scene_ship(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_BLUE)
    d.rectangle([x + w * 0.28, y + h * 0.18, x + w * 0.44, y + h * 0.46],
                fill=AMBER)
    d.rectangle([x + w * 0.48, y + h * 0.26, x + w * 0.64, y + h * 0.46],
                fill=INK)
    d.polygon([(x + 4, y + h * 0.46), (x + w - 4, y + h * 0.46),
               (x + w * 0.80, y + h * 0.66), (x + w * 0.20, y + h * 0.66)],
              fill=INK)
    d.ellipse([x + w * 0.70, y + h * 0.14, x + w * 0.86, y + h * 0.30],
              fill=MUTED)
    for wx in (0.10, 0.45, 0.78):
        d.line([(x + w * wx, y + h - 18), (x + w * (wx + 0.14), y + h - 18)],
               fill=BLUE, width=2)


def scene_cross(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_GREEN)
    d.rounded_rectangle([x + w * 0.18, y + 6, x + w * 0.82, y + h - 20],
                        radius=5, fill=GREEN)
    d.rectangle([x + w * 0.44, y + h * 0.22, x + w * 0.56, y + h * 0.72],
                fill=PANEL)
    d.rectangle([x + w * 0.28, y + h * 0.40, x + w * 0.72, y + h * 0.54],
                fill=PANEL)
    d.line([(x + 6, y + h - 18), (x + w - 6, y + h - 18)], fill=INK, width=2)


def scene_coin(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_AMBER)
    cx, cy = x + w / 2, y + h / 2 - 4
    r = min(w, h) * 0.30
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=AMBER, outline=INK,
              width=2)
    fnt = load_font(True, max(12, int(r)))
    d.text((cx, cy), "$", font=fnt, fill=PANEL, anchor="mm")
    for sx, sy in ((x + 8, y + 10), (x + w - 12, y + h * 0.42)):
        d.line([(sx - 3, sy), (sx + 3, sy)], fill=INK, width=1)
        d.line([(sx, sy - 3), (sx, sy + 3)], fill=INK, width=1)


def scene_gavel(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_GREY)
    d.line([(x + w * 0.26, y + h * 0.74), (x + w * 0.76, y + h * 0.24)],
           fill=INK, width=4)
    d.rectangle([x + w * 0.50, y + 6, x + w * 0.92, y + h * 0.30],
                fill=AMBER)
    d.rectangle([x + w * 0.44, y + h * 0.12, x + w * 0.58, y + h * 0.36],
                fill=INK)
    d.rectangle([x + w * 0.22, y + h - 22, x + w * 0.78, y + h - 16],
                fill=INK)


def scene_ball(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_BLUE)
    cx, cy = x + w / 2, y + h / 2 - 4
    r = min(w, h) * 0.32
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=INK, width=2)
    pts = []
    for i in range(5):
        a = math.pi / 2 + i * 2 * math.pi / 5
        pts.append((cx + r * 0.45 * math.cos(a),
                    cy - r * 0.45 * math.sin(a)))
    d.polygon(pts, fill=INK)
    for a in (math.pi / 2, math.pi / 2 + 2 * math.pi / 5,
              math.pi / 2 + 4 * math.pi / 5):
        d.line([(cx + r * 0.45 * math.cos(a), cy - r * 0.45 * math.sin(a)),
                (cx + r * math.cos(a), cy - r * math.sin(a))], fill=INK,
               width=1)


def scene_chess(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_GREY)
    cell = min(w, h - 16) / 4.0
    ox, oy = x + (w - cell * 4) / 2, y + 4
    for row in range(4):
        for col in range(4):
            if (row + col) % 2 == 0:
                d.rectangle([ox + col * cell, oy + row * cell,
                             ox + (col + 1) * cell, oy + (row + 1) * cell],
                            fill=INK)
    d.ellipse([ox + cell * 2.4, oy - 2, ox + cell * 3.8, oy + cell * 1.4],
              fill=RED, outline=PANEL)


def scene_star(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_AMBER)
    cx, cy = x + w / 2, y + h / 2 - 4
    outer, inner = min(w, h) * 0.36, min(w, h) * 0.16
    pts = []
    for i in range(10):
        rad = outer if i % 2 == 0 else inner
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    d.polygon(pts, fill=AMBER)
    for a in (-math.pi / 2, -math.pi / 2 + 2 * math.pi / 5,
              -math.pi / 2 + 4 * math.pi / 5):
        d.line([(cx, cy), (cx + (outer + 6) * math.cos(a),
                            cy + (outer + 6) * math.sin(a))], fill=INK,
               width=1)


def scene_vote(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_BLUE)
    cx = x + w / 2
    d.rectangle([x + w * 0.20, y + h * 0.34, x + w * 0.80, y + h - 18],
                fill=INK)
    d.rectangle([x + w * 0.20, y + h * 0.34, x + w * 0.80, y + h * 0.44],
                fill=AMBER)
    d.rectangle([cx - 6, y + h * 0.37, cx + 6, y + h * 0.41], fill=PANEL)
    d.rectangle([cx - 8, y + 6, cx + 8, y + h * 0.30], fill=PANEL,
                outline=INK)
    d.line([(cx - 5, y + h * 0.18), (cx - 1, y + h * 0.24),
            (cx + 5, y + h * 0.10)], fill=RED, width=2)


def scene_plane(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_BLUE)
    cx, cy = x + w / 2, y + h * 0.44
    d.polygon([(x + 8, cy), (x + w - 8, cy - 4), (x + w - 4, cy + 2),
               (x + 8, cy + 6)], fill=INK)
    d.polygon([(cx - 4, cy - 2), (cx + 8, cy - h * 0.28),
               (cx + 14, cy - h * 0.26), (cx + 10, cy)], fill=AMBER)
    d.polygon([(cx - 2, cy + 2), (cx + 6, cy + h * 0.22),
               (cx + 12, cy + h * 0.20), (cx + 10, cy + 2)], fill=AMBER)
    d.polygon([(x + w - 12, cy - 2), (x + w - 4, cy - h * 0.18),
               (x + w - 2, cy - h * 0.14), (x + w - 6, cy + 2)], fill=RED)
    for sx in (x + 10, x + w * 0.45, x + w * 0.80):
        d.line([(sx, y + h - 18), (sx + 8, y + h - 18)], fill=BLUE, width=2)


def scene_factory(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_GREY)
    d.rectangle([x + w * 0.14, y + h * 0.30, x + w * 0.86, y + h - 18],
                fill=INK)
    d.polygon([(x + w * 0.14, y + h * 0.30), (x + w * 0.32, y + h * 0.12),
               (x + w * 0.50, y + h * 0.30), (x + w * 0.68, y + h * 0.12),
               (x + w * 0.86, y + h * 0.30)], fill=AMBER)
    d.rectangle([x + w * 0.20, y + 6, x + w * 0.28, y + h * 0.28],
                fill=MUTED)
    for i, (sx, sy) in enumerate(((0.24, 0.10), (0.28, 0.04))):
        r = 3 - i
        d.ellipse([x + w * sx - r, y + h * sy - r, x + w * sx + r,
                   y + h * sy + r], fill=MUTED)
    for i in range(3):
        wx = x + w * (0.30 + 0.18 * i)
        d.rectangle([wx - 3, y + h * 0.55, wx + 3, y + h * 0.72],
                    fill=PANEL)


def scene_drone(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_BLUE)
    cx, cy = x + w / 2, y + h * 0.46
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        rx, ry = cx + sx * w * 0.32, cy + sy * h * 0.22
        d.line([(cx, cy), (rx, ry)], fill=INK, width=2)
        d.ellipse([rx - 7, ry - 3, rx + 7, ry + 3], fill=MUTED)
    d.ellipse([cx - w * 0.14, cy - h * 0.10, cx + w * 0.14, cy + h * 0.10],
              fill=INK)
    d.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=RED)
    d.line([(cx, cy + h * 0.10), (cx, y + h - 18)], fill=INK, width=2)


def scene_chip(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_GREY)
    cx, cy = x + w / 2, y + h / 2 - 4
    s = min(w, h) * 0.30
    d.rectangle([cx - s, cy - s, cx + s, cy + s], fill=INK)
    d.rectangle([cx - s * 0.45, cy - s * 0.45, cx + s * 0.45, cy + s * 0.45],
                fill=AMBER)
    for i in range(3):
        off = -s * 0.6 + i * s * 0.6
        d.line([(cx + off, cy - s - 5), (cx + off, cy - s)], fill=INK,
               width=2)
        d.line([(cx + off, cy + s), (cx + off, cy + s + 5)], fill=INK,
               width=2)
        d.line([(cx - s - 5, cy + off), (cx - s, cy + off)], fill=INK,
               width=2)
        d.line([(cx + s, cy + off), (cx + s + 5, cy + off)], fill=INK,
               width=2)


def scene_tank(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_GREEN)
    d.rectangle([x + w * 0.12, y + h * 0.52, x + w * 0.88, y + h - 20],
                fill=INK)
    d.rectangle([x + w * 0.30, y + h * 0.32, x + w * 0.62, y + h * 0.54],
                fill=INK)
    d.line([(x + w * 0.62, y + h * 0.40), (x + w * 0.94, y + h * 0.34)],
           fill=INK, width=3)
    for i in range(4):
        wx = x + w * (0.22 + 0.18 * i)
        d.ellipse([wx - 4, y + h - 24, wx + 4, y + h - 16], fill=PANEL)
    d.line([(x + 6, y + 8), (x + w - 6, y + 8)], fill=MUTED, width=1)


def scene_flag(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_BLUE)
    px = x + w * 0.24
    d.line([(px, y + 6), (px, y + h - 18)], fill=INK, width=2)
    d.polygon([(px, y + 8), (x + w - 8, y + h * 0.20),
               (x + w * 0.62, y + h * 0.32), (x + w - 8, y + h * 0.44),
               (px, y + h * 0.52)], fill=RED)
    d.ellipse([px - 3, y + 4, px + 3, y + 10], fill=AMBER)


def scene_document(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=T_GREY)
    d.rectangle([x + w * 0.24, y + 6, x + w * 0.76, y + h - 18],
                fill=PANEL, outline=INK)
    d.polygon([(x + w * 0.76, y + 6), (x + w * 0.64, y + 6),
               (x + w * 0.76, y + h * 0.22)], fill=MUTED)
    for i in range(3):
        ly = y + h * (0.30 + 0.14 * i)
        d.line([(x + w * 0.32, ly), (x + w * 0.68, ly)], fill=INK, width=2)
    d.line([(x + w * 0.32, y + h * 0.72), (x + w * 0.52, y + h * 0.72)],
           fill=RED, width=2)


SCENES = {
    "summit": scene_summit, "shield": scene_shield, "chart": scene_chart,
    "helmet": scene_helmet, "bolt": scene_bolt, "flame": scene_flame,
    "ship": scene_ship, "cross": scene_cross, "coin": scene_coin,
    "gavel": scene_gavel, "ball": scene_ball, "chess": scene_chess,
    "star": scene_star, "vote": scene_vote, "plane": scene_plane,
    "factory": scene_factory, "drone": scene_drone, "chip": scene_chip,
    "tank": scene_tank, "flag": scene_flag, "document": scene_document,
}


def paint_scene(d, name, x, y, w, h, stat):
    fn = SCENES.get(name, scene_star)
    fn(d, x, y, w, h)
    d.rectangle([x, y, x + w, y + h], outline=RULE)
    chip_strip(d, x, y + h - 14, w, stat)


# ------------------------------------------------------------------ sections

def masthead(d, y):
    f_title = load_font(True, 34)
    f_date = load_font(True, 42)
    title = "THE WORLD TODAY"
    date = "FRIDAY 27 NOVEMBER 2026"
    tw = measure(d, title, f_title)
    d.text(((W - tw) / 2, y), title, font=f_title, fill=INK)
    y += 38
    dw = measure(d, date, f_date)
    d.text(((W - dw) / 2, y), date, font=f_date, fill=INK)
    y += 50
    d.line([(EDGE, y), (W - EDGE, y)], fill=INK, width=2)
    return y + 6


def red_band(d, y):
    d.rectangle([EDGE, y, W - EDGE, y + 28], fill=RED)
    fnt = load_font(True, 19)
    text = "39 STORIES  ·  EVERY ONE DATED FRIDAY 27 NOVEMBER 2026"
    tw = measure(d, text, fnt)
    d.text(((W - tw) / 2, y + 5), text, font=fnt, fill=PANEL)
    return y + 28


def subhead(d, y):
    fnt = load_font(False, 18)
    text = ("Germany passes a €556bn budget — Wall Street roars back on "
            "Black Friday — Japan's Seki survives censure 124-120.")
    for line in wrap_to(d, text, fnt, CW, 2):
        d.text((EDGE, y), line, font=fnt, fill=INK)
        y += 21
    return y + 2


REGION_COLORS = [
    ("ASIA", 7, RED), ("EUROPE", 13, BLUE), ("AFRICA", 2, GREEN),
    ("MIDDLE EAST", 2, AMBER), ("N. AMERICA", 10, PURPLE),
    ("WORLD", 3, MUTED), ("OCEANIA", 2, TEAL),
]


def region_bar(d, y):
    total = sum(count for _, count, _ in REGION_COLORS)
    x = EDGE
    fnt = load_font(True, 10)
    for name, count, color in REGION_COLORS:
        seg = CW * count / total
        d.rectangle([x, y, x + seg, y + 18], fill=color)
        label = "%s %d" % (name, count)
        if measure(d, label, fnt) <= seg - 4:
            lw = measure(d, label, fnt)
            d.text((x + (seg - lw) / 2, y + 4), label, font=fnt, fill=PANEL)
        elif measure(d, str(count), fnt) <= seg - 4:
            lw = measure(d, str(count), fnt)
            d.text((x + (seg - lw) / 2, y + 4), str(count), font=fnt,
                   fill=PANEL)
        x += seg
    return y + 18


def heroes_row(d, y, heroes):
    col = (CW - 16) // 3
    f_head = load_font(True, 19)
    f_sum = load_font(False, 13)
    f_out = load_font(True, 11)
    for i, hero in enumerate(heroes):
        x = EDGE + i * (col + 8)
        paint_scene(d, hero["icon"], x, y, col, 72, hero["stat"])
        ty = y + 76
        for line in wrap_to(d, hero["headline"], f_head, col, 2):
            d.text((x, ty), line, font=f_head, fill=INK)
            ty += 22
        for line in wrap_to(d, hero["summary"], f_sum, col, 2):
            d.text((x, ty), line, font=f_sum, fill=MUTED)
            ty += 16
        d.text((x, ty + 2), hero["outlet"], font=f_out, fill=INK)
        bx = x + measure(d, hero["outlet"], f_out) + 8
        paint_badge(d, bx, ty + 2, hero["badge"], f_out)
    return y + 170


def utc_strip(d, y, timeline):
    f_h = load_font(True, 12)
    d.text((EDGE, y), "THE DAY IN UTC", font=f_h, fill=INK)
    y += 15
    slot = (CW - 12) // 7
    f_t = load_font(True, 12)
    f_l = load_font(False, 10)
    for i, item in enumerate(timeline):
        x = EDGE + i * (slot + 2)
        d.text((x, y), item["utc"], font=f_t, fill=RED)
        ly = y + 13
        for line in wrap_to(d, item["label"], f_l, slot, 2):
            d.text((x, ly), line, font=f_l, fill=INK)
            ly += 12
    return y + 37


def numbered_grid(d, y, numbered):
    col = (CW - 16) // 2
    f_n = load_font(True, 16)
    f_h = load_font(True, 15)
    f_s = load_font(False, 12)
    f_o = load_font(True, 10)
    row_h = 50
    for idx, story in enumerate(numbered):
        c = idx // 6
        r = idx % 6
        x = EDGE + c * (col + 16)
        ry = y + r * row_h
        paint_scene(d, story["icon"], x, ry + 2, 62, 42, story["stat"])
        nx = x + 70
        d.text((nx, ry + 6), "%d." % (idx + 1), font=f_n, fill=RED)
        tx = nx + 24
        tw = col - 70 - 24 - 4
        tail = (measure(d, story["outlet"], f_o) + 6 +
                measure(d, story["badge"], f_o) + 4)
        head = fit_one(d, story["headline"], f_h, tw - tail)
        d.text((tx, ry + 2), head, font=f_h, fill=INK)
        hx = tx + measure(d, head, f_h) + 6
        d.text((hx, ry + 3), story["outlet"], font=f_o, fill=MUTED)
        paint_badge(d, hx + measure(d, story["outlet"], f_o) + 6, ry + 3,
                    story["badge"], f_o)
        summ = fit_one(d, story["summary"], f_s, tw)
        d.text((tx, ry + 21), summ, font=f_s, fill=MUTED)
    return y + 6 * row_h


# Numbered pins on the world map: (story number, map x, map y).
MAP_PINS = [
    (1, 150, 9), (2, 196, 28), (3, 138, 24), (4, 312, 56),
    (5, 258, 40), (6, 58, 10), (7, 164, 20), (8, 214, 34),
    (9, 190, 6), (10, 172, 14), (11, 118, 28), (12, 168, 40),
]


def map_and_numbers(d, y, regions, numbers):
    f_h = load_font(True, 12)
    map_w = 336
    d.text((EDGE, y), "WHERE IT HAPPENED", font=f_h, fill=INK)
    d.text((EDGE + map_w + 16, y), "THE DAY IN NUMBERS", font=f_h, fill=INK)
    my = y + 15
    mh = 63
    d.rectangle([EDGE, my, EDGE + map_w, my + mh], fill=PANEL, outline=RULE)
    continents = [
        [(14, 6), (66, 4), (86, 12), (78, 30), (50, 36), (24, 28),
         (10, 16)],
        [(72, 40), (92, 38), (100, 50), (86, 66), (74, 56)],
        [(142, 6), (166, 4), (174, 12), (162, 20), (144, 18)],
        [(146, 26), (174, 24), (182, 40), (168, 58), (150, 48),
         (140, 34)],
        [(178, 4), (258, 2), (278, 12), (266, 28), (228, 34), (194, 28),
         (180, 16)],
        [(254, 46), (278, 44), (284, 52), (270, 58), (254, 56)],
    ]
    for poly in continents:
        pts = [(EDGE + px, my + py) for px, py in poly]
        d.polygon(pts, fill=MAP_FILL, outline=MAP_LINE)
    f_p = load_font(True, 8)
    for num, px, py in MAP_PINS:
        label = str(num)
        half = 10 if len(label) > 1 else 8
        cx, cy = EDGE + px, my + py
        d.ellipse([cx - half, cy - 7, cx + half, cy + 7], fill=RED)
        tw = measure(d, label, f_p)
        d.text((cx - tw / 2, cy - 5), label, font=f_p, fill=PANEL)
    nx = EDGE + map_w + 16
    nw = W - EDGE - nx
    cell = nw // 5
    f_v = load_font(True, 19)
    f_l = load_font(False, 9)
    for i, item in enumerate(numbers):
        cx = nx + (i % 5) * cell
        cy = my + (i // 5) * 31
        d.text((cx, cy), item["value"], font=f_v, fill=INK)
        d.text((cx, cy + 22), item["label"], font=f_l, fill=MUTED)
    return y + 82


def also_grid(d, y, also):
    f_h = load_font(True, 12)
    d.text((EDGE, y), "ALSO TODAY", font=f_h, fill=INK)
    y += 15
    col = (CW - 16) // 3
    f_t = load_font(False, 10)
    f_o = load_font(True, 10)
    for i, story in enumerate(also):
        c = i // 8
        r = i % 8
        x = EDGE + c * (col + 8)
        ry = y + r * 11
        head = fit_one(d, story["headline"], f_t, col - 104)
        d.text((x, ry), "• " + head, font=f_t, fill=INK)
        ox = x + measure(d, "• " + head, f_t) + 4
        out = fit_one(d, story["outlet"], f_o, col - (ox - x) - 2)
        d.text((ox, ry), out, font=f_o, fill=MUTED)
    return y + 8 * 11


def date_check_box(d, y, date_check):
    f_h = load_font(True, 12)
    d.text((EDGE, y), "DATE CHECK — NOT TODAY", font=f_h, fill=DARKRED)
    y += 15
    col = (CW - 16) // 2
    f_t = load_font(False, 10)
    for i, item in enumerate(date_check):
        c = i // 5
        r = i % 5
        x = EDGE + c * (col + 16)
        ry = y + r * 11
        text = "• %s — %s" % (item["item"], item["day"])
        d.text((x, ry), fit_one(d, text, f_t, col), font=f_t, fill=MUTED)
    return y + 5 * 11


def footer_note(d, y):
    fnt = load_font(False, 11)
    text = ("HOW SURE: CONFIRMED = 2+ outlets · OFFICIAL = on record · "
            "REPORTED = single wire · CLAIM = one side's account. "
            "Drawn illustrations, not photographs.")
    tw = measure(d, text, fnt)
    d.text(((W - tw) / 2, y), text, font=fnt, fill=MUTED)
    return y + 12


# ------------------------------------------------------------------ build

def main():
    with open(DATA, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    assert len(data["heroes"]) == 3, "need 3 heroes"
    assert len(data["numbered"]) == 12, "need 12 numbered stories"
    assert len(data["also"]) == 24, "need 24 ALSO stories"
    assert len(data["date_check"]) == 10, "need 10 DATE CHECK items"
    assert len(data["timeline"]) == 7, "need 7 timeline slots"
    assert len(data["numbers"]) == 10, "need 10 numbers"
    total = sum(data["regions"].values())
    assert total == 39, "region counts must sum to 39"
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    y = EDGE
    y = masthead(d, y)
    y = red_band(d, y)
    y = subhead(d, y)
    y = region_bar(d, y)
    y = heroes_row(d, y, data["heroes"])
    y = utc_strip(d, y, data["timeline"])
    y = numbered_grid(d, y, data["numbered"])
    y = map_and_numbers(d, y, data["regions"], data["numbers"])
    y = also_grid(d, y, data["also"])
    y = date_check_box(d, y, data["date_check"])
    y = footer_note(d, y)
    if y > 1016:
        raise SystemExit("layout overflow: bottom y=%d" % y)
    img.save(OUT, format="PNG")
    size = os.path.getsize(OUT)
    print("entry.png: %d bytes, bottom y=%d" % (size, y))
    if size > 1048576:
        raise SystemExit("entry.png over the 1 MiB limit")


if __name__ == "__main__":
    main()
