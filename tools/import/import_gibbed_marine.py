"""Gore sprites: the organ piles a hacked-apart marine leaves, scraps of flesh, brains, pools of blood.

Run from anywhere:  python tools/import/import_gibbed_marine.py     (numpy + scipy)

Sources: references/marine/gore/<name>.png (git-ignored), 1152x576 cut-outs made with Z-Image Turbo
in the local ComfyUI: the first, script-drawn sprites redrawn by image-to-image (denoise 0.75-0.85) as
film-prop offal seen from floor level, with scraps of the marines' navy cloth, vest and steel plate in the
piles. Pixel size, sharpening and outline are the marines' (import_seated_marine.py).

This script adds the blood on the floor: the camera rests on the floor, so it is only a thin ragged
sliver along the bottom, in Freedoom's blood colours. The plain pools of blood are that sliver alone.

Writes sprites/dead_marine/ SVDG<A-C>0 (organ piles), SVBF<A-C>0 (scraps of meat and gut), SVBN<A-B>0
(brains), SVBP<A-C>0 (pools of blood), cropped, grAb at the bottom centre (the floor line: nothing hangs
below it). Their actor scale is SurvCorpse.GIB_SCALE = PIXEL.

--scientist: only the organ piles, from references/npc/scientist/gore/pile_<a-c>.png (tools/generate/gen_scientists.py: the marines'
piles redrawn with scraps of a white lab coat and safety goggles), as sprites/dead_scientist/SVDJ<A-C>0.
"""
import colorsys
import os
import random
import sys

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
import import_seated_marine as seated  # noqa: E402
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import ROOT, sprite_path  # noqa: E402

SRC = os.path.join(ROOT, "references", "marine", "gore")
PIXEL = 0.38             # map units per sprite pixel: the marines' scale
COLOURS = 26
# sprite: (source, width in map units without the blood, height squash, blood beyond each side (pixels), its height)
SPRITES = {
    "SVDGA": ("pile_a", 40, 0.92, (3, 8), 3), "SVDGB": ("pile_b", 36, 0.92, (3, 8), 3),
    "SVDGC": ("pile_c", 38, 0.92, (3, 8), 3),
    "SVBFA": ("flesh_a", 26, 0.9, (7, 12), 4), "SVBFB": ("flesh_b", 21, 0.9, (7, 12), 4),
    "SVBFC": ("flesh_c", 28, 0.9, (6, 10), 4),
    "SVBNA": ("brains_a", 12, 0.85, (5, 10), 3), "SVBNB": ("brains_b", 12, 0.85, (5, 10), 3),
}
POOLS = {"SVBPA": 35, "SVBPB": 37, "SVBPC": 39}         # plain pools of blood: width in map units
POOL_HEIGHT = 6
BLOOD = [(47, 0, 0), (67, 0, 0), (91, 0, 0), (111, 0, 0), (135, 0, 0), (155, 7, 7), (175, 23, 23)]


def tone(c, _kind=0):
    """Cloth toward the marines' navy, steel neutral, flesh toward Freedoom's blood and a little darker."""
    h, s, v = colorsys.rgb_to_hsv(*(np.clip(c, 0, 255) / 255))
    deg = h * 360
    if 195 <= deg <= 290 and s > 0.15 and v < 0.6:
        return colorsys.hsv_to_rgb(224 / 360, min(0.42, s * 0.95 + 0.05), min(1, v ** 0.8))
    if (deg < 40 or deg > 325) and s > 0.18:
        red = ((deg + 180) % 360 - 180) * 0.6
        return colorsys.hsv_to_rgb(red % 360 / 360, min(0.95, s * 1.25 + 0.04), v ** 0.95 * 0.88)
    return colorsys.hsv_to_rgb(h, s * 0.5, min(0.85, v ** 0.88))


def shrink(name, width, squash):
    """The cut-out `width` pixels wide: colours (painted) and which pixels are solid."""
    w, h, px = read_png(os.path.join(SRC, name + ".png"))
    a = np.array(px, dtype=float)
    ys, xs = np.nonzero(a[..., 3] >= 128)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = a.shape[:2]
    height = max(1, round(h * squash * width / w))
    cols = np.minimum(((np.arange(w) + 0.5) * width / w).astype(int), width - 1)
    rows = np.minimum(((np.arange(h) + 0.5) * height / h).astype(int), height - 1)
    key = (rows[:, None] * width + cols[None]).ravel()
    alpha = a[..., 3].ravel() / 255

    def total(v):
        return np.bincount(key, v, width * height).reshape(height, width)
    cover = total(alpha)
    rgb = np.stack([total(a[..., k].ravel() * alpha) for k in range(3)], -1) / np.maximum(cover, 1e-6)[..., None]
    solid = cover / total(np.ones(h * w)) >= 0.5
    lab, n = ndimage.label(solid, np.ones((3, 3)))          # no loose specks
    size = np.bincount(lab.ravel(), minlength=n + 1)
    solid &= size[lab] >= 8
    out = seated.paint(rgb, solid, np.zeros(solid.shape, int), tone)
    cs = seated.palette(out[solid], COLOURS)
    return cs[((out[..., None, :] - cs) ** 2).sum(-1).argmin(-1)], solid


def pool(img, full, x0, x1, height, rng, shine):
    """The blood on the floor from column x0 to x1, behind whatever is there."""
    h = len(img)
    lobes = ndimage.gaussian_filter1d(np.array([rng.uniform(0.35, 1.25) for _ in range(x1 - x0 + 1)]), 3)
    lobes /= lobes.max()
    top = {}
    for i, x in enumerate(range(x0, x1 + 1)):
        u = 2 * i / (x1 - x0) - 1
        n = max(1, round(height * (1 - u * u) ** 0.6 * lobes[i]))
        top[x] = h - n
        for y in range(h - n, h):
            if not full[y, x]:
                img[y, x] = BLOOD[1 if y == h - n else 2 if y < h - 1 else 0]
                full[y, x] = True
    for _ in range(shine):                                  # wet shine along its far edge
        x = int(rng.uniform(x0 + (x1 - x0) * 0.2, x0 + (x1 - x0) * 0.75))
        for xx in range(x, x + rng.randint(4, 9)):
            if xx in top and top[xx] < h - 2:
                img[top[xx] + 1, xx] = BLOOD[6 if xx > x + 1 else 4]


def save(name, img, full, centre):
    xs, ys = np.nonzero(full.any(0))[0], np.nonzero(full.any(1))[0]
    img, full = img[ys[0]:, xs[0]:xs[-1] + 1], full[ys[0]:, xs[0]:xs[-1] + 1]
    h, w = full.shape
    rows = [[tuple(int(v) for v in img[y, x]) + (255,) if full[y, x] else (0, 0, 0, 0) for x in range(w)]
            for y in range(h)]
    write_png(sprite_path(name + "0"), rows, alpha=True, grab=(centre - int(xs[0]), h))
    print("%s0  %dx%d" % (name, w, h))


def main():
    global SRC
    sprites, pools = SPRITES, POOLS
    if "--scientist" in sys.argv:
        SRC = os.path.join(ROOT, "references", "npc", "scientist", "gore")
        sprites = {"SVDJ" + k[4:]: v for k, v in SPRITES.items() if k.startswith("SVDG")}
        pools = {}
    for n, (name, (src, units, squash, spread, height)) in enumerate(sprites.items()):
        rng = random.Random(500 + n)
        small, solid = shrink(src, round(units / PIXEL), squash)
        pad = spread[1] + 1
        img = np.pad(small, ((0, 0), (pad, pad), (0, 0)))
        full = np.pad(solid, ((0, 0), (pad, pad)))
        w = full.shape[1]
        pool(img, full, pad - rng.randint(*spread), w - 1 - pad + rng.randint(*spread), height, rng, 1)
        save(name, img, full, w // 2)
    for n, (name, units) in enumerate(pools.items()):
        w = round(units / PIXEL)
        img, full = np.zeros((POOL_HEIGHT, w, 3)), np.zeros((POOL_HEIGHT, w), bool)
        pool(img, full, 0, w - 1, POOL_HEIGHT, random.Random(600 + n), 3)
        save(name, img, full, w // 2)


if __name__ == "__main__":
    main()
