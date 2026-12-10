"""Dead marine sprites (SurvDeadMarine / SurvCorpse): three positions x three skin tones.

Run from anywhere:  python tools/import_dead_marine.py
Pure standard library.

Source: references/marine/corpses/candidates/<stem>_<n>.png (git-ignored, see SOURCES), a
fallen marine in the look of references/marine/marine.jpg, drawn by PixelLab from ground
level (no downward tilt): head toward the camera, feet toward the camera, and from the
side, each in fair, olive and dark skin. The chosen candidates are in SOURCES. PixelLab
was only asked for a fallen soldier; this script adds the damage: claw scratches (three
parallel slashes) and bites (two arcs of tooth punctures, bruised), some bleeding a little
down the body, in Freedoom's blood colours. No blood pools.

Like a Doom corpse, each is one image that always faces the camera (rotation 0):
writes sprites/dead_marine/SVDM<frame>0.png, frame = position * 3 + tone (A-C head
toward the camera, D-F feet toward the camera, G-I side; fair, olive, dark), cropped,
grAb at the bottom centre (the body's lowest row on the floor, so nothing
hangs below it: a sprite reaching under the floor gets lifted and floats). Prints SCALE: each image's actor scale so
the bodies come out the same size in the world (SurvDeadMarine.SCALES).
"""
import colorsys
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pngio import hsv, read_png, write_png  # noqa: E402
from sprite_dirs import sprite_path  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "references", "marine", "corpses", "candidates")
POSITIONS = ("head", "feet", "side")
TONES = ("fair", "olive", "dark")
# (position, tone) -> (file stem, candidate, which body: top / bottom where a sheet holds two).
# The hires_* ones (256x96, create_image_pro) redraw the chosen 128-wide images (the *flat_*
# head / feet tries and the side_* sheets' bodies) at twice the resolution: each was given its
# old body as the reference for pose, camera, silhouette and colours, with the same prompt.
SOURCES = {
    ("head", "fair"): ("hires_head_fair", 0, None), ("head", "olive"): ("hires_head_olive", 0, None),
    ("head", "dark"): ("hires_head_dark", 0, None),
    ("feet", "fair"): ("hires_feet_fair", 1, None), ("feet", "olive"): ("hires_feet_olive", 0, None),
    ("feet", "dark"): ("hires_feet_dark", 1, None),
    ("side", "fair"): ("hires_side_fair", 1, None), ("side", "olive"): ("hires_side_olive", 0, None),
    ("side", "dark"): ("hires_side_dark", 0, None),
}
# how wide each position's body is in the world (map units): its image is scaled to it
WORLD_WIDTH = {"head": 60, "feet": 52, "side": 62}
SEED = 41

# Freedoom's blood (sampled from PLAYN0 / PLAYW0 / POL5A0): dark to light
BLOOD = [(47, 0, 0), (67, 0, 0), (91, 0, 0), (111, 0, 0), (135, 0, 0), (155, 7, 7), (175, 23, 23)]
WOUND = (24, 0, 0)
POOL_PAD = 10            # pixels of room round the body (cropped off again)
ALPHA_MIN = 128          # source pixels at least this opaque are the body; fainter ones are dropped
RUN_MAX = 4              # how far blood runs down from a wound (pixels)
SCRATCHES = {"head": 2, "feet": 2, "side": 2}     # claw scratches per body
BITES = {"head": 1, "feet": 1, "side": 2}         # bites per body
SCRATCH_LENGTH = (9, 14)                          # pixels
SCRATCH_GAP = 2.8                                 # between the three slashes


def blood(t):
    return BLOOD[max(0, min(len(BLOOD) - 1, int(t * len(BLOOD))))]


def components(img):
    h, w = len(img), len(img[0])
    seen, out = set(), []
    for y in range(h):
        for x in range(w):
            if img[y][x][3] >= ALPHA_MIN and (x, y) not in seen:
                stack, comp = [(x, y)], []
                seen.add((x, y))
                while stack:
                    p = stack.pop()
                    comp.append(p)
                    for q in ((p[0] + 1, p[1]), (p[0] - 1, p[1]), (p[0], p[1] + 1), (p[0], p[1] - 1)):
                        if 0 <= q[0] < w and 0 <= q[1] < h and q not in seen and img[q[1]][q[0]][3] >= ALPHA_MIN:
                            seen.add(q)
                            stack.append(q)
                out.append(comp)
    return out


def cut_body(img, which):
    """The chosen body (largest piece, or the top / bottom one of two), on a padded canvas."""
    comps = sorted(components(img), key=len, reverse=True)
    f = len(img[0]) / 128                                    # source resolution (128 or 256 wide)
    big = [c for c in comps if len(c) > 400 * f * f]
    if which and len(big) > 1:
        big.sort(key=lambda c: min(p[1] for p in c))
        body = big[0] if which == "top" else big[-1]
    else:
        body = big[0]
    keep = set(body) | {p for c in comps if len(c) <= 400 * f * f for p in c
                        if min(abs(p[1] - q[1]) for q in body[::25]) < 6 * f}    # bits of the same body
    xs, ys = [p[0] for p in keep], [p[1] for p in keep]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    W, H = x1 - x0 + 1 + 2 * POOL_PAD, y1 - y0 + 1 + POOL_PAD
    out = [[(0, 0, 0, 0)] * W for _ in range(H)]
    for x, y in keep:
        out[y - y0][x - x0 + POOL_PAD] = tuple(img[y][x][:3]) + (255,)
    fill_pinholes(out)
    return out, (POOL_PAD, 0, POOL_PAD + x1 - x0, y1 - y0)      # body box in the new canvas


def fill_pinholes(img):
    """Close the single clear pixels inside the body (the floor showed through them)."""
    h, w = len(img), len(img[0])
    for _ in range(2):
        holes = []
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                if img[y][x][3]:
                    continue
                nb = [img[y + dy][x + dx] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if img[y + dy][x + dx][3]]
                if len(nb) >= 3:
                    holes.append((x, y, tuple(sum(c[k] for c in nb) // len(nb) for k in range(3)) + (255,)))
        for x, y, c in holes:
            img[y][x] = c


def warm_skin(img):
    """PixelLab drew some olive skin yellow-green: turn those pixels to a warm tan."""
    for row in img:
        for x, c in enumerate(row):
            if not c[3]:
                continue
            hh, ss, vv = colorsys.rgb_to_hsv(c[0] / 255, c[1] / 255, c[2] / 255)
            if 45 / 360 <= hh <= 80 / 360 and ss > 0.2 and vv > 0.25:
                r, g, b = colorsys.hsv_to_rgb(27 / 360, min(1.0, ss * 1.1), vv * 0.92)
                row[x] = (int(r * 255), int(g * 255), int(b * 255), c[3])


def is_vest(c):
    hue, s, v = hsv(c)
    return s < 0.18 and 0.3 < v < 0.75


def is_cloth(c):
    hue, s, v = hsv(c)
    return v > 0.1


def mix(c, b, f):
    return tuple(int(c[k] * (1 - f) + b[k] * f) for k in range(3)) + (255,)


def add_damage(img, box, position, seed, k=1.0):
    """k = the image's resolution against the 128-wide originals: marks scale with it."""
    rng = random.Random(seed)
    h, w = len(img), len(img[0])
    solid = {(x, y) for y in range(h) for x in range(w) if img[y][x][3]}
    bx0, by0, bx1, by1 = box
    # claw scratches and bites, anywhere on him but the dark outline
    def markable(c):        # skin, cloth, vest: not the outline or black boots / gloves
        hue, sat, val = hsv(c)
        return val > 0.3 or (val > 0.18 and sat > 0.3)
    body = [p for p in solid if markable(img[p[1]][p[0]])
            and all(q in solid for q in ((p[0] + int(4 * k), p[1]), (p[0] - int(4 * k), p[1]),
                                          (p[0], p[1] + int(3 * k)), (p[0], p[1] - int(3 * k))))]
    marks = SCRATCHES[position] + BITES[position]
    kinds = ["scratch"] * SCRATCHES[position] + ["bite"] * BITES[position]
    rng.shuffle(kinds)
    for kind in kinds[:marks]:
        mx, my = rng.choice(body)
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
    scales = []
    for pi, pos in enumerate(POSITIONS):
        for ti, tone in enumerate(TONES):
            stem, n, which = SOURCES[(pos, tone)]
            _, _, src = read_png(os.path.join(SRC, "%s_%d.png" % (stem, n)))
            img, box = cut_body(src, which)
            if tone == "olive":
                warm_skin(img)
            body_w = box[2] - box[0] + 1
            # the marks were sized on the first ~112-pixel-wide bodies: scale them with the image
            img = add_damage(img, box, pos, SEED * 31 + pi * 7 + ti, k=body_w / 112)
            img, x0, y0 = crop(img)
            grab = ((box[0] + box[2]) // 2 - x0, len(img))          # the floor: nothing hangs below it
            frame = chr(ord("A") + pi * 3 + ti)
            write_png(sprite_path("SVDM%s0" % frame), img, alpha=True, grab=grab)
            scales.append(WORLD_WIDTH[pos] / body_w)
            print("SVDM%s0  %s, %s skin  %dx%d  scale %.3f" % (frame, pos, tone, len(img[0]), len(img), scales[-1]))
    print("SCALES = { %s };" % ", ".join("%.3f" % s for s in scales))


if __name__ == "__main__":
    main()
