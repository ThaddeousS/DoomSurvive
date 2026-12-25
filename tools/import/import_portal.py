"""Superseded, don't run: tools/make/make_portal.py makes these sprites now (the red swirl); this overwrites them.

Monster portal sprites (SurvPortal, zscript/survival/actors/enemies/portal.zs).

Run from anywhere:  python tools/import/import_portal.py
Pure standard library.

Source: references/portal/pixellab/ (git-ignored; animation keys: upright_point.png,
upright_open_0.png, upright_handskey.png (upright_hands_0.png pasted into the void),
flat_point.png, flat_open_1.png, flat_handskey.png, flat_hands_0.png), PixelLab art,
seen head-on from ground level like the dead marines:
  upright_opening_0..8   a burning rift opening from a point (0) to a human-sized
                         portal (8), upright (standing on the floor / on a wall)
  upright_reach_1..8     the open portal with thin shadowed hands reaching out of the
                         void (reach_0 = opening_8)
  flat_opening_0..8, flat_reach_1..8   the same lying on the floor, seen at floor level
All frames of a set share one canvas, so they line up.

Writes sprites/portal/:
  SVPV A-Q  upright: A-I opening (A = the point, I = open), J-Q hands reaching
  SVPF A-Q  on the floor, same frames
  SVPU A-Q  on the ceiling: SVPF flipped upside down
Each set is cropped to the union of its frames' pixels. grAb at the bottom centre of the
portal (SVPU: the top, it hangs from the ceiling). Alpha is made binary (ALPHA_MIN), like
the dead marines: fainter pixels made ragged edges.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import sprite_path  # noqa: E402

ROOT = toolpaths.ROOT
SRC = os.path.join(ROOT, "references", "portal", "pixellab")
ALPHA_MIN = 128
FRAMES = "ABCDEFGHIJKLMNOPQ"


def sources(kind):
    return ["%s_opening_%d.png" % (kind, i) for i in range(9)] + \
           ["%s_reach_%d.png" % (kind, i) for i in range(1, 9)]


def load(kind):
    imgs = []
    for name in sources(kind):
        w, h, px = read_png(os.path.join(SRC, name))
        imgs.append([[(r, g, b, 255) if a >= ALPHA_MIN else (0, 0, 0, 0) for (r, g, b, a) in row] for row in px])
    return imgs


def crop_box(imgs):
    x0 = y0 = 10 ** 9
    x1 = y1 = -1
    for px in imgs:
        for y, row in enumerate(px):
            for x, p in enumerate(row):
                if p[3]:
                    x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
    return x0, y0, x1, y1


def write_set(spr, imgs, flip=False):
    x0, y0, x1, y1 = crop_box(imgs)
    w, h = x1 - x0 + 1, y1 - y0 + 1
    gx = w // 2
    for frame, px in zip(FRAMES, imgs):
        out = [row[x0:x1 + 1] for row in px[y0:y1 + 1]]
        if flip:
            out = out[::-1]
        write_png(sprite_path("%s%s0" % (spr, frame)), out, alpha=True, grab=(gx, 0 if flip else h))
    print("%s A-%s  %dx%d" % (spr, FRAMES[len(imgs) - 1], w, h))


def main():
    upright = load("upright")
    flat = load("flat")
    write_set("SVPV", upright)
    write_set("SVPF", flat)
    write_set("SVPU", flat, flip=True)


if __name__ == "__main__":
    main()
