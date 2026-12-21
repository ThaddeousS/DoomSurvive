"""Turn the wrench's source art (references/wrench/) into game sprites.

Run from anywhere:  python tools/import/import_wrench.py
Pure standard library. Generated with PixelLab from references/wrench/wrench_reference.webp,
the gloved hand matching the pistol's (references/pistol/v1_hand_ready.png as style).
The wrench is held by a floating glove like the pistol's reload hand: the forearm is cut off
square ARM_LEN px past the cuff (float_hand). Three poses; SurvWrench animates the swing by
moving, turning and scaling them (A_ChopTick):
  v2/ready_tall.png   the wrench upright, the fist low on the handle (hand_ready.png with the
                      hand moved down 12 px, padded to 160x192)                      -> SVWN A
  v2/down_3.png       mid chop: upright, a little further away (animate_image)       -> SVWN B
  v2/strike_tall.png  the head forward at the crosshair (strike.png padded; the hit) -> SVWN C
  pickup.png          48x48 the wrench lying flat (create_image_pro), cropped        -> SVWP A
Canvases are 160x224: the 128x128 hand_ready canvas padded 16 left / right, 64 on top and
96 below (room for the ready pose's forearm, which the art cuts off at its bottom edge).
"""
import os

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from import_pistol import READY_AT, read_png, write_png

ROOT = toolpaths.ROOT
SRC = os.path.join(ROOT, "references", "wrench")
PAD_L, PAD_T = 16, 64          # where the 128x128 canvas sits in the 160x192 sources
CANVAS_H = 224                 # sprite canvas height (sources are 192)
ARM_LEN = 20                   # forearm left past the cuff, like the pistol's hands
ARM_DIR = (0.6, 0.8)           # the forearm runs down-right from the glove
ARM_EDGE = (92, 48, 36, 255)   # the cut's outline (the skin's dark outline colour)
CLEAR = (0, 0, 0, 0)

# (source, forearm rows to continue past the source's bottom edge first)
FRAMES = [("v2/ready_tall.png", 24), ("v2/down_3.png", 0), ("v2/strike_tall.png", 0)]


def opaque(p):
    return p[3] > 16


def is_skin(p):
    r, g, b, a = p
    return a > 128 and g >= 100 and 25 <= r - g <= 100 and g - b >= 15


def extend_arm(px, rows):
    """Run the arm on past its cut-off bottom row, along its slant."""
    bot = max(y for y, row in enumerate(px) if any(opaque(p) for p in row))
    src_y = bot - 2  # the last row may be the cut's outline

    def edges(y):
        xs = [x for x, p in enumerate(px[y]) if opaque(p)]
        return xs[0], xs[-1]
    l0, r0 = edges(src_y - 10)
    l1, r1 = edges(src_y)
    slope = ((l1 - l0) + (r1 - r0)) / 20.0
    src, w = px[src_y], len(px[0])
    for y in range(src_y + 1, min(bot + 1 + rows, len(px))):
        dx = round(slope * (y - src_y))
        px[y] = [src[x - dx] if 0 <= x - dx < w else CLEAR for x in range(w)]


def float_hand(px, skin_test=is_skin, top=0):
    """Cut the forearm off square, ARM_LEN past the cuff (the skin's end nearest the glove).
    skin_test tells skin from the rest, and only rows from `top` down count (the nail
    board's wood needs a stricter test, and has a few skin-coloured texels up top)."""
    d = ARM_DIR
    skin = [(x, y) for y, row in enumerate(px) for x, p in enumerate(row) if y >= top and skin_test(p)]
    along = lambda x, y: x * d[0] + y * d[1]
    across = lambda x, y: -x * d[1] + y * d[0]
    cut = min(along(x, y) for x, y in skin) + ARM_LEN
    band = [across(x, y) for x, y in skin if along(x, y) <= cut + 8]
    lo, hi = min(band) - 3, max(band) + 3
    for y, row in enumerate(px):
        for x, p in enumerate(row):
            if not opaque(p) or not lo <= across(x, y) <= hi:
                continue
            a = along(x, y)
            if a > cut:
                row[x] = CLEAR
            elif a > cut - 1.5:
                row[x] = ARM_EDGE


def keep_largest(px):
    """Clear everything but the biggest connected piece (bits of forearm past the cut)."""
    h, w = len(px), len(px[0])
    seen = [[False] * w for _ in range(h)]
    blobs = []
    for y in range(h):
        for x in range(w):
            if seen[y][x] or not opaque(px[y][x]):
                continue
            blob, todo = [], [(x, y)]
            seen[y][x] = True
            while todo:
                cx, cy = todo.pop()
                blob.append((cx, cy))
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and not seen[ny][nx] and opaque(px[ny][nx]):
                        seen[ny][nx] = True
                        todo.append((nx, ny))
            blobs.append(blob)
    blobs.sort(key=len)
    for blob in blobs[:-1]:
        for bx, by in blob:
            px[by][bx] = CLEAR


def main():
    grab = (-(READY_AT[0] - PAD_L), -(READY_AT[1] - PAD_T - 32))
    for letter, (src, ext) in zip("ABC", FRAMES):
        w, h, px = read_png(os.path.join(SRC, src))
        px = px + [[CLEAR] * w for _ in range(CANVAS_H - h)]
        if ext:
            extend_arm(px, ext)
        float_hand(px)
        keep_largest(px)
        write_png("SVWN%s0" % letter, px, grab)
    w, h, px = read_png(os.path.join(SRC, "pickup.png"))
    rows = [y for y in range(h) if any(p[3] > 16 for p in px[y])]
    cols = [x for x in range(w) if any(px[y][x][3] > 16 for y in range(h))]
    crop = [row[cols[0]:cols[-1] + 1] for row in px[rows[0]:rows[-1] + 1]]
    write_png("SVWPA0", crop, (len(crop[0]) // 2, len(crop)))
    print("wrench sprites: SVWN A-C, SVWP A")


if __name__ == "__main__":
    main()
