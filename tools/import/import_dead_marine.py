"""Dead marine sprites (SurvDeadMarine / SurvCorpse): three positions x three skin tones.

Run from anywhere:  python tools/import/import_dead_marine.py     (numpy + scipy)

Source: references/marine/corpses/photo/<position>_<tone>.png (git-ignored), 1152x576 cut-outs made
with Z-Image Turbo in the local ComfyUI: the poses of the first, PixelLab-drawn set (the sprite with
its beret painted out, redrawn by image-to-image at denoise 0.75-0.85) in the seated marine's uniform,
bareheaded, seen from ground level: head toward the camera, feet toward the camera, and from the side,
each in fair, olive and dark skin. No wounds in the pictures; this script adds the damage: claw
scratches (three parallel slashes) and bites (two arcs of tooth punctures, bruised), some bleeding a
little down the body, in Freedoom's blood colours. No blood pools.

Pixel size, outline, sharpening and cloth colours are the seated marine's (import_seated_marine.py),
each picture with a small palette of its own.

Like a Doom corpse, each is one image that always faces the camera (rotation 0):
writes sprites/dead_marine/SVDM<frame>0.png, frame = position * 3 + tone (A-C head
toward the camera, D-F feet toward the camera, G-I side; fair, olive, dark), cropped,
grAb at the bottom centre (the body's lowest row on the floor, so nothing
hangs below it: a sprite reaching under the floor gets lifted and floats). Prints SCALES: each image's actor
scale so the bodies come out the same size in the world (SurvDeadMarine.SCALES).

--scientist: the same for the dead scientists (SurvDeadScientist): sources references/npc/scientist/corpses/ (tools/
gen_scientists.py: the marines' pictures redrawn as scientists in white lab coats, same poses and tones), sprites
sprites/dead_scientist/SVDS<frame>0, the same damage, frames and scales.
--female: the woman scientist (SurvDeadFemaleScientist): references/npc/scientist_female/corpses/ (gen_scientists.py
--female), head first and side only: SVDF A-C (head, fair / olive / dark), D-F (side).
"""
import colorsys
import math
import os
import random
import sys

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
import import_seated_marine as seated  # noqa: E402
from pngio import hsv, read_png, write_png  # noqa: E402
from sprite_dirs import sprite_path  # noqa: E402

ROOT = toolpaths.ROOT
SRC = os.path.join(ROOT, "references", "marine", "corpses", "photo")
POSITIONS = ("head", "feet", "side")
TONES = ("fair", "olive", "dark")
# how wide each position's body is in the world (map units): its image is scaled to it
WORLD_WIDTH = {"head": 60, "feet": 52, "side": 62}
PIXEL = 0.38             # map units per sprite pixel: the seated marine's scale
SQUASH = {"head": 0.88, "feet": 0.88, "side": 1.0}      # the photos look down a little more than the game's floor view
COLOURS = 30
SKIN_SAT, SKIN_VAL = 1.25, 0.88     # skin and hair: more colour, a little darker
SCIENTIST_SKIN = (0.95, 1.3)        # the scientists' pictures are lit dimmer: the marines' push made every tone one tan
SCIENTIST_COLOURS = 48   # the white coat's greys take most of 30: the skin tones all fell into one brown
SEED = 41
SHINE = True             # --female: off (her dim pictures have no burnt-out skin; beside her white coat, gloves and
                         # sheer tights it painted flat brown patches)
SHINE_S, SHINE_MAX, SHINE_REACH = 0.45, 0.8, 6         # skin highlights: saturation, brightest value, how far from skin
# where the head is in each position (fractions of the image: x0, x1, y0, y1): no wounds on the face
HEADS = {"head": (0.40, 0.60, 0.35, 1.0), "feet": (0.40, 0.60, 0.0, 0.25), "side": (0.0, 0.19, 0.0, 1.0)}

# Freedoom's blood (sampled from PLAYN0 / PLAYW0 / POL5A0): dark to light
BLOOD = [(47, 0, 0), (67, 0, 0), (91, 0, 0), (111, 0, 0), (135, 0, 0), (155, 7, 7), (175, 23, 23)]
WOUND = (24, 0, 0)
RUN_MAX = 4              # how far blood runs down from a wound (pixels)
SCRATCHES = {"head": 2, "feet": 2, "side": 2}     # claw scratches per body
BITES = {"head": 1, "feet": 1, "side": 2}         # bites per body
SCRATCH_LENGTH = (9, 14)                          # pixels
APART = 24               # wounds keep this far from each other (pixels), so they read as separate ones
SCRATCH_GAP = 2.8                                 # between the three slashes


def blood(t):
    return BLOOD[max(0, min(len(BLOOD) - 1, int(t * len(BLOOD))))]


def tone(c, shine=0):
    """The seated marine's colours: cloth toward navy, steel and webbing neutral; skin and hair stay warm."""
    h, s, v = colorsys.rgb_to_hsv(*(np.clip(c, 0, 255) / 255))
    deg = h * 360
    if shine:                                               # a highlight on skin: the photo burns it out to white
        return colorsys.hsv_to_rgb(22 / 360, SHINE_S, min(shine, v * 0.88))
    v2 = min(1, v ** 0.82 * 1.02)
    if 195 <= deg <= 290 and s > 0.10 and v2 < 0.6:
        return colorsys.hsv_to_rgb(224 / 360, min(0.42, s * 0.95 + 0.05), v2 * 0.94)
    if (deg < 48 or deg > 345) and s > 0.28 and v > 0.2:                # skin, hair
        return colorsys.hsv_to_rgb(h, min(0.65, s * SKIN_SAT), min(1, v * SKIN_VAL))
    return colorsys.hsv_to_rgb(h, s * 0.5, v2)


def skin_shine(rgb, solid):
    """0, or on the pale burnt-out spots inside / beside skin, the brightest value that skin should have."""
    c = rgb / 255
    v, low = c.max(-1), c.min(-1)
    s = (v - low) / np.maximum(v, 1e-6)
    warm = solid & (c[..., 0] >= c[..., 1]) & (c[..., 1] >= c[..., 2] * 0.97)
    skin = warm & (s > 0.28) & (v > 0.35)
    if not skin.any():
        return np.zeros(solid.shape)
    top = min(SHINE_MAX, np.percentile(v[skin], 80) * 0.95)
    inside = ndimage.binary_closing(skin, iterations=3) & solid        # small grey glints within the skin too
    pale = warm & (v > top) | inside & (v > 0.35) & (s < 0.28)
    near = ndimage.binary_dilation(ndimage.binary_opening(skin) | skin & pale, iterations=SHINE_REACH, mask=pale | skin)
    return np.where((near | inside) & pale, top, 0.0)


def sprite(name, width, squash):
    """The cut-out as a sprite `width` pixels wide: rows of RGBA tuples."""
    w, h, px = read_png(os.path.join(SRC, name + ".png"))
    a = np.array(px, dtype=float)
    a[..., 3][a[..., 3] < 40] = 0
    ys, xs = np.nonzero(a[..., 3] >= 128)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = a.shape[:2]
    step = w / width
    height = max(1, round(h * squash / step))
    for k in range(3):
        a[..., k] = ndimage.median_filter(a[..., k], 3)
    cols = np.minimum((np.arange(w) + 0.5) / step, width - 1).astype(int)
    rows = np.minimum((np.arange(h) + 0.5) * height / h, height - 1).astype(int)
    key = (rows[:, None] * width + cols[None]).ravel()
    alpha = a[..., 3].ravel() / 255

    def total(v):
        return np.bincount(key, v, width * height).reshape(height, width)
    cover = total(alpha)
    rgb = np.stack([total(a[..., k].ravel() * alpha) for k in range(3)], -1) / np.maximum(cover, 1e-6)[..., None]
    solid = cover / total(np.ones(h * w)) >= 0.5
    lab, n = ndimage.label(solid, np.ones((3, 3)))          # the body only, no loose specks
    if n > 1:
        solid = lab == 1 + np.bincount(lab[lab > 0])[1:].argmax()
    out = seated.paint(rgb, solid, skin_shine(rgb, solid) if SHINE else np.zeros(solid.shape), tone)
    cs = seated.palette(out[solid], COLOURS)
    q = cs[((out[..., None, :] - cs) ** 2).sum(-1).argmin(-1)].astype(int)
    return [[tuple(int(v) for v in q[y, x]) + (255,) if solid[y, x] else (0, 0, 0, 0) for x in range(width)]
            for y in range(height)]


def mix(c, b, f):
    return tuple(int(c[k] * (1 - f) + b[k] * f) for k in range(3)) + (255,)


def add_damage(img, position, seed, k=1.0):
    """k = the image's resolution against the 112-pixel-wide bodies the marks were sized on."""
    rng = random.Random(seed)
    h, w = len(img), len(img[0])
    solid = {(x, y) for y in range(h) for x in range(w) if img[y][x][3]}
    # claw scratches and bites, anywhere on him but the face and the dark outline
    def markable(c):        # skin, cloth, vest: not the outline or black boots / gloves
        hue, sat, val = hsv(c)
        return val > 0.3 or (val > 0.18 and sat > 0.3)
    body = [p for p in sorted(solid) if markable(img[p[1]][p[0]])
            and all(q in solid for q in ((p[0] + int(4 * k), p[1]), (p[0] - int(4 * k), p[1]),
                                          (p[0], p[1] + int(3 * k)), (p[0], p[1] - int(3 * k))))]
    hx0, hx1, hy0, hy1 = HEADS[position]
    body = [p for p in body if not (hx0 * w <= p[0] <= hx1 * w and hy0 * h <= p[1] <= hy1 * h)]
    marks = SCRATCHES[position] + BITES[position]
    kinds = ["scratch"] * SCRATCHES[position] + ["bite"] * BITES[position]
    rng.shuffle(kinds)
    placed = []
    for kind in kinds[:marks]:
        def apart(p):
            return min((math.hypot(p[0] - q[0], p[1] - q[1]) for q in placed), default=1e9)
        free = [p for p in body if apart(p) >= APART * k]
        mx, my = rng.choice(free) if free else max(sorted(body), key=apart)
        placed.append((mx, my))
        if kind == "scratch":
            scratch(img, solid, mx, my, rng, k)
        else:
            bite(img, solid, mx, my, rng, k)
        if rng.random() < 0.6:                                     # a little bleeds down
            for x in range(mx, mx + max(1, int(k))):
                y = my + int(2 * k)
                stop = y + int(rng.randint(1, RUN_MAX) * k)
                while (x, y) in solid and y < min(h, stop):
                    img[y][x] = mix(img[y][x], blood(rng.uniform(0.2, 0.5)), 0.65)
                    y += 1
    return img


def dot(x, y, k):
    """The pixels of one mark point at resolution k (1 pixel at k 1, a 2x2 block at k 2)."""
    n = max(1, int(round(k)))
    return [(x + i, y + j) for i in range(n) for j in range(n)]


def scratch(img, solid, cx, cy, rng, k=1.0):
    """Three parallel claw slashes: a dark wet core, a lighter torn edge beside it."""
    ang = math.radians(rng.choice((-1, 1)) * rng.uniform(25, 65))
    dx, dy = math.cos(ang), math.sin(ang)
    nx, ny = -dy, dx                                               # across the slashes
    length = rng.uniform(*SCRATCH_LENGTH) * k
    done = set()
    for c in (-1, 0, 1):
        ox, oy = cx + nx * c * SCRATCH_GAP * k, cy + ny * c * SCRATCH_GAP * k
        ln = length * (0.75 if c else 1.0) * rng.uniform(0.85, 1.0)   # the middle claw longest
        shift = rng.uniform(-1.5, 1.5) * k
        t = -ln / 2
        while t <= ln / 2:
            x0, y0 = int(round(ox + dx * (t + shift))), int(round(oy + dy * (t + shift)))
            taper = 1 - abs(t) / (ln / 2 + 0.01)
            # the slash narrows to one pixel at its ends
            for x, y in (dot(x0, y0, k) if taper > 0.35 else [(x0, y0)]):
                if (x, y) in solid and (x, y) not in done:
                    done.add((x, y))
                    img[y][x] = mix(img[y][x], WOUND if taper > 0.5 else BLOOD[3], 0.85 if taper > 0.2 else 0.5)
            ex = x0 + (1 if nx > 0 else -1) * max(1, int(round(k)))      # torn edge, one side
            ey = y0 + (1 if ny > 0 else -1) * max(1, int(round(k)))
            if taper > 0.4 and (ex, ey) in solid and (ex, ey) not in done and rng.random() < 0.5:
                img[ey][ex] = mix(img[ey][ex], BLOOD[5], 0.35)
            t += 0.3


def bite(img, solid, cx, cy, rng, k=1.0):
    """A bite: two facing arcs of tooth punctures, bruised and bloody between them."""
    rx, ry = rng.uniform(3.2, 4.5) * k, rng.uniform(2.2, 3.0) * k
    for y in range(int(cy - ry - 1), int(cy + ry + 2)):
        for x in range(int(cx - rx - 1), int(cx + rx + 2)):
            if (x, y) in solid and math.hypot((x - cx) / rx, (y - cy) / ry) < 0.9:
                img[y][x] = mix(img[y][x], BLOOD[1], 0.4)          # the bruise
    for upper in (True, False):
        teeth = rng.randint(4, 6)
        for i in range(teeth):
            a = math.pi * (0.15 + 0.7 * i / (teeth - 1))
            x = int(round(cx + math.cos(a) * rx))
            y = int(round(cy + (-1 if upper else 1) * math.sin(a) * ry))
            if (x, y) in solid:
                for q in dot(x, y, k):
                    if q in solid:
                        img[q[1]][q[0]] = WOUND + (255,)
                n = max(1, int(round(k)))
                for q in ((x + n, y), (x, y + n)):
                    if q in solid and rng.random() < 0.6:
                        img[q[1]][q[0]] = mix(img[q[1]][q[0]], BLOOD[4], 0.8)


def crop(img):
    h, w = len(img), len(img[0])
    pts = [(x, y) for y in range(h) for x in range(w) if img[y][x][3]]
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    return [row[x0:x1 + 1] for row in img[y0:y1 + 1]], x0, y0


def main():
    global SRC, COLOURS, SKIN_SAT, SKIN_VAL, SHINE
    prefix = "SVDM"
    if "--scientist" in sys.argv:
        SRC, prefix = os.path.join(ROOT, "references", "npc", "scientist", "corpses"), "SVDS"
        COLOURS = SCIENTIST_COLOURS
        SKIN_SAT, SKIN_VAL = SCIENTIST_SKIN
    positions = POSITIONS
    if "--female" in sys.argv:      # the woman scientist: head first and side only (A-C, D-F)
        SRC, prefix = os.path.join(ROOT, "references", "npc", "scientist_female", "corpses"), "SVDF"
        COLOURS = SCIENTIST_COLOURS
        SKIN_SAT, SKIN_VAL = SCIENTIST_SKIN
        positions = ("head", "side")
        SHINE = False
    scales = []
    for pi, pos in enumerate(positions):
        for ti, skin in enumerate(TONES):
            width = round(WORLD_WIDTH[pos] / PIXEL)
            img = sprite("%s_%s" % (pos, skin), width, SQUASH[pos])
            img = add_damage(img, pos, SEED * 31 + pi * 7 + ti, k=width / 112)
            img, x0, _ = crop(img)
            frame = chr(ord("A") + pi * 3 + ti)
            write_png(sprite_path("%s%s0" % (prefix, frame)), img, alpha=True, grab=(width // 2 - x0, len(img)))
            scales.append(WORLD_WIDTH[pos] / width)
            print("%s%s0  %s, %s skin  %dx%d  scale %.3f" % (prefix, frame, pos, skin, len(img[0]), len(img), scales[-1]))
    print("SCALES = { %s };" % ", ".join("%.3f" % s for s in scales))


if __name__ == "__main__":
    main()
