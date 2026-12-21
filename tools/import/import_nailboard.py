"""Turn the nail board's source art (references/nailboard/) into game sprites.

Run from anywhere:  python tools/import/import_nailboard.py
Pure standard library. Generated with PixelLab edit_image from the wrench's own sources
(references/wrench/v2/ready_tall.png, down_3.png, strike_tall.png, pickup.png): the same
glove, pose and 160x192 canvas, the wrench swapped for a wooden plank with rusty nails
through its top end. So the frames line up with the wrench's and SurvNailBoard reuses its
chop (SurvMeleeWeapon) unchanged:
  ready.png    the board upright, the fist low on it                     -> SVNB A
  down.png     mid chop, the fist higher                                 -> SVNB B
  strike.png   the nailed end forward at the crosshair (foreshortened)   -> SVNB C
  pickup.png   48x48 the board lying diagonally, cropped                 -> SVNP A
The forearm is cut like the wrench's (import_wrench.float_hand / extend_arm), with a
stricter skin test (is_skin) that leaves the brown wood alone.
"""
import os

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from import_pistol import READY_AT, read_png, write_png
from import_wrench import CANVAS_H, CLEAR, PAD_L, PAD_T, extend_arm, float_hand, opaque

ROOT = toolpaths.ROOT
SRC = os.path.join(ROOT, "references", "nailboard")

def is_skin(p):
    """The forearm's skin, not the board: the wood is brown too, but less red (r - g <= 47
    against the skin's 55+)."""
    r, g, b, a = p
    return a > 128 and g >= 90 and 55 <= r - g <= 100 and g - b >= 15


def drop_arm_bits(px):
    """Clear the loose bits of forearm the cut leaves (pieces wholly in the lower half). Not
    the wrench's keep_largest: the nail tips up top can be pieces of their own."""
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
    biggest = max(blobs, key=len)
    for blob in blobs:
        if blob is not biggest and min(by for bx, by in blob) >= h // 2:
            for bx, by in blob:
                px[by][bx] = CLEAR


# (source, forearm rows to continue past the source's bottom edge first), as the wrench's
FRAMES = [("ready.png", 24), ("down.png", 0), ("strike.png", 0)]


def main():
    grab = (-(READY_AT[0] - PAD_L), -(READY_AT[1] - PAD_T - 32))
    for letter, (src, ext) in zip("ABC", FRAMES):
        w, h, px = read_png(os.path.join(SRC, src))
        px = px + [[CLEAR] * w for _ in range(CANVAS_H - h)]
        if ext:
            extend_arm(px, ext)
        float_hand(px, is_skin, CANVAS_H // 2)
        drop_arm_bits(px)
        write_png("SVNB%s0" % letter, px, grab)
    w, h, px = read_png(os.path.join(SRC, "pickup.png"))
    rows = [y for y in range(h) if any(p[3] > 16 for p in px[y])]
    cols = [x for x in range(w) if any(px[y][x][3] > 16 for y in range(h))]
    crop = [row[cols[0]:cols[-1] + 1] for row in px[rows[0]:rows[-1] + 1]]
    write_png("SVNPA0", crop, (len(crop[0]) // 2, len(crop)))
    print("nail board sprites: SVNB A-C, SVNP A")


if __name__ == "__main__":
    main()
