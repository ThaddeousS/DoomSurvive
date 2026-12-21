"""The HUD's watch (zscript/survival/hud/hud.zs DrawWatch), in the look of references/watch/watch_face.png:
a round black face, big thin green digits, small pale lettering.

Run:  python tools/make/make_watch.py

Writes
  graphics/watch/svwface.png          the face, with a dark rim
  graphics/watch/svwsun / svwmoon     the day / night icon
  fonts/survwatch/                    SurvWatch: the time's digits, thin strokes, all equally wide
  fonts/survwatchsm/                  SurvWatchSm: DAY n, AM / PM, MORNING / DAY / DUSK / NIGHT: digits and the letters those need

Everything is drawn here as strokes (lines and arcs) with smooth edges, RES texels per HUD unit
(hud.zs draws it at 1 / RES: WATCH_RES). Pure stdlib.
"""
import math
import os

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
from pngio import write_png

ROOT = toolpaths.ROOT
RES = 6
FACE = 33                    # HUD units across (hud.zs WATCH_D)
GREEN = (190, 255, 110)      # the time
PALE = (226, 240, 214)       # everything small
BIG = (8.3, 4.4, 0.6)      # digit height, width, stroke (HUD units)
SMALL = (3.5, 2.1, 0.62)


def arc(cx, cy, rx, ry, a0, a1):
    """Points on an ellipse from a0 to a1 degrees (0 = right, 90 = down)."""
    n = max(2, int(abs(a1 - a0) / 6))
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# strokes per character, x and y 0..1 across the glyph's box
NINE = [arc(0.5, 0.31, 0.5, 0.31, 0, 360), arc(0.0, 0.31, 1.0, 0.69, 0, 62)]
GLYPHS = {
    "0": [arc(0.5, 0.29, 0.5, 0.29, 180, 360) + arc(0.5, 0.71, 0.5, 0.29, 0, 180) + [(0, 0.29)]],
    "1": [[(0.2, 0.17), (0.6, 0), (0.6, 1)]],
    "2": [arc(0.5, 0.29, 0.46, 0.29, 185, 385) + [(0.03, 1), (1, 1)]],
    "3": [arc(0.47, 0.26, 0.42, 0.26, 200, 450), arc(0.47, 0.73, 0.5, 0.27, -90, 160)],
    "4": [[(0.76, 1), (0.76, 0), (0, 0.7), (1, 0.7)]],
    "5": [[(0.92, 0), (0.14, 0), (0.07, 0.45)] + arc(0.46, 0.68, 0.5, 0.32, 222, 510)],
    "6": [[(1 - x, 1 - y) for x, y in s] for s in NINE],
    "7": [[(0, 0), (1, 0), (0.32, 1)]],
    "8": [arc(0.5, 0.25, 0.42, 0.25, 0, 360), arc(0.5, 0.75, 0.5, 0.25, 0, 360)],
    "9": NINE,
    "A": [[(0, 1), (0.5, 0), (1, 1)], [(0.17, 0.68), (0.83, 0.68)]],
    "D": [[(0.05, 0), (0.4, 0)] + arc(0.4, 0.5, 0.6, 0.5, 270, 450) + [(0.05, 1), (0.05, 0)]],
    "G": [arc(0.5, 0.5, 0.5, 0.5, 315, 90) + arc(0.5, 0.5, 0.5, 0.5, 90, 0) + [(0.55, 0.5)]],
    "H": [[(0.05, 0), (0.05, 1)], [(0.95, 0), (0.95, 1)], [(0.05, 0.48), (0.95, 0.48)]],
    "I": [[(0.5, 0), (0.5, 1)]],
    "K": [[(0.05, 0), (0.05, 1)], [(0.95, 0), (0.05, 0.6)], [(0.33, 0.42), (0.95, 1)]],
    "M": [[(0, 1), (0, 0), (0.5, 0.62), (1, 0), (1, 1)]],
    "N": [[(0.05, 1), (0.05, 0), (0.95, 1), (0.95, 0)]],
    "O": [arc(0.5, 0.5, 0.5, 0.5, 0, 360)],
    "P": [[(0.05, 1), (0.05, 0), (0.5, 0)] + arc(0.5, 0.28, 0.48, 0.28, 270, 450) + [(0.05, 0.56)]],
    "R": [[(0.05, 1), (0.05, 0), (0.5, 0)] + arc(0.5, 0.28, 0.48, 0.28, 270, 450) + [(0.05, 0.56)],
          [(0.45, 0.56), (0.95, 1)]],
    "S": [arc(0.5, 0.25, 0.45, 0.25, 330, 90) + arc(0.5, 0.75, 0.47, 0.25, -90, 150)],
    "U": [[(0.05, 0)] + arc(0.5, 0.62, 0.45, 0.38, 180, 0) + [(0.95, 0)]],
    "T": [[(0, 0), (1, 0)], [(0.5, 0), (0.5, 1)]],
    "Y": [[(0, 0), (0.5, 0.5), (1, 0)], [(0.5, 0.5), (0.5, 1)]],
}
WIDTHS = {"I": 0.35, "M": 1.2}


def dist(x, y, strokes):
    best = 1e9
    for s in strokes:
        for (ax, ay), (bx, by) in zip(s, s[1:]):
            dx, dy = bx - ax, by - ay
            ln = dx * dx + dy * dy
            t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / ln)) if ln else 0
            best = min(best, math.hypot(x - ax - t * dx, y - ay - t * dy))
    return best


def cover(d):
    """How much of a texel is inside a shape whose edge is d texels away (- = inside)."""
    return max(0.0, min(1.0, 0.5 - d))


def write_font(name, chars, size, colour, gap, space):
    h, w, stroke = (v * RES for v in size)
    folder = os.path.join(ROOT, "fonts", name)
    os.makedirs(folder, exist_ok=True)
    pad = stroke / 2 + 1
    H = math.ceil(h + 2 * pad)
    for ch in chars:
        gw = w * WIDTHS.get(ch, 1)
        strokes = [[(pad + x * gw, pad + y * h) for x, y in s] for s in GLYPHS[ch]]
        W = math.ceil(gw + 2 * pad)
        px = [[colour + (round(255 * cover(dist(x + 0.5, y + 0.5, strokes) - stroke / 2)),) for x in range(W)]
              + [(0, 0, 0, 0)] * gap for y in range(H)]
        write_png(os.path.join(folder, "%04X.png" % ord(ch)), px, alpha=True)
    # never drawn: text colours (Font.CR_*) spread from a font's darkest texel to its brightest, so
    # with the letters' one colour alone they would all come out at the dark end
    write_png(os.path.join(folder, "002E.png"), [[(12, 12, 12, 255)] * 4] * 4, alpha=True)
    with open(os.path.join(folder, "font.inf"), "w") as f:
        f.write("SpaceWidth %d\nFontHeight %d\n" % (space, H))
    print("fonts/%s: %d glyphs, %d texels high" % (name, len(chars), H))


def image(name, n, fn):
    """A square image: fn(x, y) from its centre, in texels -> rgba."""
    folder = os.path.join(ROOT, "graphics", "watch")
    os.makedirs(folder, exist_ok=True)
    write_png(os.path.join(folder, name + ".png"),
              [[fn(x + 0.5 - n / 2, y + 0.5 - n / 2) for x in range(n)] for y in range(n)], alpha=True)
    print("graphics/watch/%s.png  %dx%d" % (name, n, n))


def face(x, y):
    r, R = math.hypot(x, y), FACE * RES / 2
    rim = R - 0.9 * RES
    lit = 0.5 - 0.5 * (x + y) / (1.42 * R)                      # the rim catches light from the upper left
    c = tuple(round(v * (0.45 + 0.75 * lit)) for v in (78, 80, 84))
    k = cover(r - rim)
    return tuple(round(a * (1 - k) + b * k) for a, b in zip(c, (2, 3, 3))) + (round(255 * cover(r - R + 0.5)),)


def sun(x, y):
    r = math.hypot(x, y)
    a = math.atan2(y, x)
    ray = cover(abs(math.sin(a * 4)) * r / 1.6 - 1.4) * cover(r - 11.4) * cover(8.2 - r)
    return (255, 214, 92, round(255 * max(cover(r - 6), ray)))


def moon(x, y):
    return (170, 200, 255, round(255 * min(cover(math.hypot(x, y) - 10), cover(8.6 - math.hypot(x - 5, y + 3)))))


if __name__ == "__main__":
    image("svwface", FACE * RES, face)
    image("svwsun", 24, sun)
    image("svwmoon", 24, moon)
    write_font("survwatch", "0123456789", BIG, GREEN, 4, 20)
    write_font("survwatchsm", "0123456789ADGHIKMNOPRSTUY", SMALL, PALE, 1, 9)
