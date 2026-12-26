"""The HUD's news icons (zscript/survival/hud/hud.zs DrawNews): for objectives a scroll with a
heading box, lines of writing and a curled foot, for recipes a gear, in the yellow of the HUD's messages instead of black.

Run:  python tools/make/make_quest_icon.py

Writes graphics/quest/svquest.png and svgear.png, RES texels per HUD unit (hud.zs draws it at 1 / RES: QUEST_RES). Drawn here from
plain shapes with smooth edges, on a grid GRID units across; the paper's gaps are see-through, and a faint dark
shadow keeps it readable on bright walls. Pure stdlib.
"""
import math
import os

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
from pngio import write_png

ROOT = toolpaths.ROOT
RES = 6
SIZE = 22                    # HUD units across (hud.zs QUEST_D)
GRID = 446.0                 # the shapes' units across the image
YELLOW = (253, 252, 113)     # the messages' gold (bigfont in CR_GOLD) as it shows on screen
SHADOW = (0.6, 10)           # its opacity, and how far it falls down and right (GRID units)
GEAR_C = 216                 # the gear's middle: room for the shadow at its lower right
SUB = 4                      # samples per texel, each way


def rounded(x, y, x0, y0, x1, y1, r):
    """Is (x, y) in the box with corners of radius r?"""
    dx, dy = max(x0 + r - x, x - x1 + r, 0), max(y0 + r - y, y - y1 + r, 0)
    return x0 <= x <= x1 and y0 <= y <= y1 and math.hypot(dx, dy) <= r


def on_arc(x, y, cx, cy, r, half, a0, a1):
    """Is it within half of the arc from a0 to a1 degrees (0 = right, 90 = down, a1 may pass 360)?"""
    a = math.degrees(math.atan2(y - cy, x - cx)) % 360
    return abs(math.hypot(x - cx, y - cy) - r) <= half and (a0 <= a <= a1 or a0 <= a + 360 <= a1)


def scroll(x, y):
    # the sheet, its top rolled over to the left, and the roll at its foot
    sheet = rounded(x, y, 8, 8, 372, 420, 42) and x >= 75 and y <= 348
    hook = rounded(x, y, 8, 8, 120, 160, 42) and y <= 91 and x <= 100 and not (
        rounded(x, y, 25, 25, 75, 140, 25) and (y <= 75 or x >= 58))
    roll = rounded(x, y, 75, 340, 438, 438, 41) and (y >= 356 or x <= 116)
    if not (sheet or hook or roll):
        return False
    if rounded(x, y, 116, 49, 331, 116, 9) and not (132 <= x <= 315 and 66 <= y <= 99):
        return False                                                  # the heading's frame
    if any(rounded(x, y, 116, c - 8, 331, c + 8, 8) for c in (149, 190, 231, 273, 314)):
        return False                                                  # the writing
    if x >= 116 and 339 <= y <= 356:
        return False                                                  # between sheet and roll ...
    return not (on_arc(x, y, 116, 364, 17, 8, 90, 270)                # ... curling into it
                or on_arc(x, y, 116, 398, 17, 8, 270, 495))


def gear(x, y):
    """Eight teeth, narrowing outward, round a ring with a hole in it."""
    dx, dy = x - GEAR_C, y - GEAR_C
    r = math.hypot(dx, dy)
    if r < 68:
        return False
    if r <= 152:
        return True
    a = (math.degrees(math.atan2(dy, dx)) + 22.5) % 45 - 22.5          # from the nearest tooth's middle
    along, across = r * math.cos(math.radians(a)), abs(r * math.sin(math.radians(a)))
    return along <= 208 and across <= 42 - (along - 140) * 0.2


def draw(name, ink):
    n = SIZE * RES
    step = GRID / n

    def cover(px, py, shift=0):
        hits = sum(ink((px + (i + 0.5) / SUB) * step - shift, (py + (j + 0.5) / SUB) * step - shift)
                   for i in range(SUB) for j in range(SUB))
        return hits / SUB ** 2

    rows = []
    for y in range(n):
        row = []
        for x in range(n):
            a = cover(x, y)
            s = cover(x, y, SHADOW[1]) * SHADOW[0] * (1 - a)
            t = a + s
            row.append(tuple(round(c * a / t) if t else c for c in YELLOW) + (round(255 * t),))
        rows.append(row)
    out = os.path.join(ROOT, "graphics", "quest", name + ".png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    write_png(out, rows, alpha=True)
    print("wrote graphics/quest/%s.png  %dx%d" % (name, n, n))


def main():
    draw("svquest", scroll)
    draw("svgear", gear)


if __name__ == "__main__":
    main()
