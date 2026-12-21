"""Makes the seated marine's sprites, sprites/seated_marine/SVMY<A-E>0.png, and his muzzle flash
SVMQ<A-B>0.png (numpy + scipy).

Sources: references/marine/seated/ (git-ignored), 1152x896 cut-outs made with Z-Image Turbo in the
local ComfyUI after references/marine/marine.jpg: floor_rest.png (the marine of seated_a.png, the
pistol in his hand on the floor, his legs repainted as seen from floor level, so that his seat, hands
and heels are all on the ground) and, from before that repaint, the same picture with only his right
arm (left in the image) changed: arm_lift (the pistol just off the floor), arm_up, arm_aim (aimed at
the viewer). Of those only the part above the belt is used; floor_rest's legs go over it.

Five frames: A at rest, B lifted (arm_lift's forearm turned up at the elbow), C
coming up, D aimed, E dead (A with the head sunk lower and tilted). Outside the arm every frame takes
floor_rest.png's pixels, all share one canvas and one palette, so nothing else moves.
Then his pistol bursting in his hand (LOBBY's cutscene, marinescene.zs) and him without it: F aimed, the
pistol in pieces just apart, G the pieces flying off, H aimed with an empty hand, I / J / K = C / B / A
without the pistol, L = E without it. The pistol comes out of each source picture through GUN (polygons
round it); the pieces are arm_aim.png's pistol cut into PIECES at random and thrown (FLY_F / FLY_G).
SVMZ A-C: the burst's sparks (drawn additive), grab point on the pistol like the flash's.

LEG_SQUASH shortens everything below the belt a little, so that his heels end about level with his
hands. Colours: the cloth toward navy, the beret toward rust (tone()).
The claw scratches and bites are the lying marines' (import_dead_marine.py), at fixed spots (WOUNDS), the
same in every frame.
grAb at the bottom, under his belt buckle.

Usage: python tools/import/import_seated_marine.py
"""
import colorsys
import math
import os
import random

import numpy as np
from scipy import ndimage

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from pngio import read_png, write_png
from sprite_dirs import ROOT, sprite_path

SRC = os.path.join(ROOT, "references", "marine", "seated")
W, H = 1152, 896                        # the sources' size
STEP = 712 / 112                        # source pixels per sprite pixel
BELT = 480                              # source row below which LEG_SQUASH applies
LEG_SQUASH = 0.85
CENTRE = 580                            # source column of the belt buckle: grAb x
COLOURS = 32
# his wounds, as sprite pixels of frame A: spots the moving arm and head never cover, off the dark cloth
WOUNDS = [("scratch", 97, 45), ("scratch", 76, 52), ("bite", 59, 80), ("bite", 87, 77)]
WOUND_SIZE = 1.41                       # the lying marines' (import_dead_marine: their width / 112)
WOUND_SEED = 7
# source pixels that come from the arm's picture instead of floor_rest.png (down to the belt) ...
ARM_LOW = [(60, 330), (330, 180), (440, 215), (425, 440), (430, 700), (60, 700)]
ARM_HIGH = [(60, 100), (440, 100), (440, 215), (450, 440), (430, 700), (60, 700)]
# ... and his legs, which go over them
LEGS = [(340, 447), (370, 447), (396, 465), (420, 498), (428, 505), (440, 488), (452, 468), (W, 468), (W, H), (400, H),
        (395, 690), (345, 605), (330, 580), (313, 545), (310, 500), (314, 470)]
FOREARM = [(300, 440), (415, 440), (400, 500), (350, 560), (340, 612), (60, 640), (60, 480)]
ELBOW, LIFT = (362, 452), 30            # frame B: the forearm's pivot, degrees up
ELBOW_R = 37                            # ... the sleeve bunched there, closing the gap the turn leaves
HEAD = [(485, 40), (655, 40), (655, 185), (632, 190), (622, 232), (590, 256), (560, 256), (528, 232), (516, 190), (485, 185)]
BROW = 187                              # source row: the beret ends, the face starts
NECK = (577, 235)                       # frame E: the head's pivot, how far it sinks and tilts
DEAD_DROP, DEAD_TILT, DEAD_SQUASH = 34, 11, 0.94
MUZZLE = (358, 175)                     # source point of the aimed pistol's muzzle (arm_aim.png)
# the pistol in each source picture (taken out for the frames without it; arm_aim's is what bursts)
GUN = {
    "floor_rest": [(150, 558), (236, 558), (236, 634), (150, 634)],
    "arm_lift": [(135, 532), (262, 530), (262, 566), (248, 574), (244, 586), (196, 586), (190, 578), (135, 580)],
    "arm_up": [(314, 160), (372, 160), (410, 185), (420, 205), (410, 224), (345, 224), (314, 224)],
    "arm_aim": [(314, 155), (350, 155), (392, 175), (402, 195), (396, 205), (314, 206)],
}
PIECES, PIECE_SEED = 4, 5
FLY_F = (14, 26, 0, 35)                 # frame F: each piece this far out (source px, min / max), its drop, its turn (deg)
FLY_G = (60, 100, 60, 90)               # frame G


def load(name, gunless=False):
    w, h, px = read_png(os.path.join(SRC, name + ".png"))
    assert (w, h) == (W, H), name
    a = np.array(px, dtype=float)
    a[..., 3][a[..., 3] < 40] = 0
    if gunless:
        a[poly(GUN[name])] = 0
    return a


def poly(points):
    """Mask of a polygon (even-odd rule)."""
    y, x = np.mgrid[0:H, 0:W] + 0.5
    inside = np.zeros((H, W), bool)
    for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
        if y0 != y1:
            inside ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return inside


def turn(img, mask, pivot, deg, drop=0, squash=1.0, shift=0):
    """The masked part of img turned clockwise by deg about pivot, squashed and moved down (and right by shift)."""
    part = img * mask[..., None]
    part[..., :3] *= part[..., 3:4] / 255                    # premultiplied, so the edges don't darken
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    px, py = pivot
    y, x = np.mgrid[0:H, 0:W].astype(float)
    dx, dy = x - px - shift, (y - py - drop) / squash
    at = [-s * dx + c * dy + py, c * dx + s * dy + px]
    out = np.stack([ndimage.map_coordinates(part[..., k], at, order=1) for k in range(img.shape[2])], -1)
    out[..., :3] /= np.maximum(out[..., 3:4], 1) / 255
    out[..., 4] = out[..., 4].round()
    return out


def over(top, under):
    a = top[..., 3:4] / 255
    out = under.copy()
    out[..., :3] = top[..., :3] * a + under[..., :3] * (1 - a)
    out[..., 3:4] = np.maximum(top[..., 3:4], under[..., 3:4])
    out[..., 4:] = np.where(a > 0.5, top[..., 4:], under[..., 4:])
    return out


def frames():
    """The pictures at the sources' size, RGBA + a fifth channel: 2 beret, 1 face, 0 the rest; with the pistol's
    flying pieces (or None) apart, so the clean-up that drops loose specks leaves them."""
    with_gun = poses(False)
    bare = poses(True)
    out = [(f, None) for f in with_gun]
    aim = with_gun[3]
    out += [(bare[3], pieces(aim, FLY_F, 0)), (bare[3], pieces(aim, FLY_G, 1)), (bare[3], None)]
    out += [(bare[k], None) for k in (2, 1, 0, 4)]
    return out


def gun_centre():
    ys, xs = np.nonzero(poly(GUN["arm_aim"]))
    return xs.mean(), ys.mean()


def pieces(aim, fly, stage):
    """arm_aim's pistol cut into PIECES at random (the same cut every frame) and each thrown out from its middle."""
    gun = poly(GUN["arm_aim"]) & (aim[..., 3] > 0)
    rng = np.random.default_rng(PIECE_SEED)
    ys, xs = np.nonzero(gun)
    pick = rng.choice(len(xs), PIECES, replace=False)
    seeds = np.stack([xs[pick], ys[pick]], -1).astype(float)
    y, x = np.mgrid[0:H, 0:W]
    near = np.argmin([(x - sx) ** 2 + (y - sy) ** 2 for sx, sy in seeds], 0)
    cx, cy = gun_centre()
    rng = np.random.default_rng(PIECE_SEED + 1)
    far = rng.uniform(fly[0], fly[1], PIECES)
    spin = rng.uniform(-1, 1, PIECES) * fly[3]
    out = np.zeros_like(aim)
    for k in range(PIECES):
        m = gun & (near == k)
        if not m.any():
            continue
        py, px = np.nonzero(m)
        mx, my = px.mean(), py.mean()
        d = np.array((mx - cx, my - cy - 8))                # outward, a little upward
        d /= max(np.hypot(*d), 1)
        move = d * far[k] + (0, fly[2] * (0.6 + 0.4 * (k % 3)))
        out = over(turn(aim, m, (mx, my), spin[k], move[1], shift=move[0]), out)
    out[..., 4] = 0
    return out


def poses(gunless):
    """The five poses (A-E), with or without the pistol."""
    load_ = lambda name: load(name, gunless)
    body = load_("floor_rest")
    legs = poly(LEGS)
    head = poly(HEAD)
    part = np.zeros((H, W))
    part[head] = 1
    part[:BROW][head[:BROW]] = 2

    def arm(name, mask):
        pic = load_(name)
        bent = pic.copy()
        bent[BELT:] = 0
        out = np.where((poly(mask) & ~legs)[..., None], bent, body)
        return np.dstack([out, part]), np.dstack([pic, part])
    up, _ = arm("arm_up", ARM_HIGH)
    rest = np.dstack([body, part])
    lift, whole = arm("arm_lift", ARM_LOW)
    fore = poly(FOREARM)
    raised = np.where((fore & ~legs)[..., None], 0, lift)
    y, x = np.mgrid[0:H, 0:W]
    joint = np.hypot(x - ELBOW[0], y - ELBOW[1]) < ELBOW_R
    raised[joint, :4] = np.where(raised[joint, 3:4] > 200, raised[joint, :4], (20, 21, 28, 255))
    raised = over(turn(whole, fore, ELBOW, LIFT), raised)
    raised = over(rest * legs[..., None], raised)
    # dead: the head goes down over the chest; where it was, only the collar (dark) stays
    bare = rest.copy()
    bare[head, 4] = 0
    bare[head, :3] = (22, 22, 28)
    bare[:186][head[:186]] = 0
    dead = over(turn(rest, head, NECK, DEAD_TILT, DEAD_DROP, DEAD_SQUASH), bare)
    dead[..., 4] = np.where(dead[..., 3] > 0, dead[..., 4], 0)
    return [rest, raised, up, arm("arm_aim", ARM_HIGH)[0], dead]


def row_of(y):
    """Source row -> row after LEG_SQUASH."""
    return y if y < BELT else BELT + (y - BELT) * LEG_SQUASH


def shrink(img, x0, y0, w, h, fill=0.5):
    """Box-average onto the sprite's grid, which starts at source column x0, squashed row y0."""
    img = img.copy()
    for k in range(3):
        img[..., k] = ndimage.median_filter(img[..., k], 5)
    cols = np.floor((np.arange(W) + 0.5 - x0) / STEP).astype(int)
    rows = np.floor((np.array([row_of(y + 0.5) for y in range(H)]) - y0) / STEP).astype(int)
    ok = (rows[:, None] >= 0) & (rows[:, None] < h) & (cols[None] >= 0) & (cols[None] < w)
    r, c = np.broadcast_arrays(rows[:, None], cols[None])
    key = (r * w + c)[ok]

    def total(v):
        return np.bincount(key, v[ok], w * h).reshape(h, w)
    a = img[..., 3] / 255
    n, cover = total(np.ones((H, W))), total(a)
    rgb = np.stack([total(img[..., k] * a) for k in range(3)], -1) / np.maximum(cover, 1e-6)[..., None]
    kind = np.stack([total((img[..., 4] == k) * a) for k in range(3)], -1).argmax(-1)
    return rgb, cover / np.maximum(n, 1) >= fill, kind


def tone(c, kind):
    h, s, v = colorsys.rgb_to_hsv(*(np.clip(c, 0, 255) / 255))
    deg = h * 360
    if kind == 2 and s > 0.4 and v > 0.2 and (deg < 28 or deg > 345):       # beret: rust
        return colorsys.hsv_to_rgb(14 / 360, s * 0.95, v * 0.82)
    v2 = v ** 0.85 if kind else v ** 0.8 * 0.98             # the clothes are near black: lift them
    if kind and deg < 60:                                   # skin, beard
        return colorsys.hsv_to_rgb(24 / 360 if s > 0.2 else h, min(0.62, max(s, 0.3) * 1.1), min(0.86, v2))
    if 195 <= deg <= 290 and s > 0.10 and v2 < 0.5:         # cloth: navy
        return colorsys.hsv_to_rgb(224 / 360, min(0.5, s * 1.5 + 0.08), v2)
    if s < 0.3 and v2 < 0.8:                                # steel, webbing, rubber: neutral
        s *= 0.5
    elif 12 <= deg <= 60 and s < 0.7 and v2 < 0.4:          # mud: quieter
        s *= 0.6
    return colorsys.hsv_to_rgb(h, s, min(1, v2))


def paint(rgb, solid, kind, tone=tone):
    out = np.array([[tone(rgb[y, x], kind[y, x]) if solid[y, x] else (0, 0, 0) for x in range(rgb.shape[1])]
                    for y in range(rgb.shape[0])]) * 255
    mean = out[solid].mean()
    out = mean + (out - mean) * 1.1
    blur = np.stack([ndimage.gaussian_filter(out[..., k] * solid, 1) for k in range(3)], -1)
    blur /= np.maximum(ndimage.gaussian_filter(solid.astype(float), 1), 1e-6)[..., None]
    out = np.clip(out + 0.6 * (out - blur), 0, 255)
    edge = solid & ~ndimage.binary_erosion(solid)
    out[edge] *= 0.3                                        # dark outline
    return out


def palette(colours, n):
    """n colours: spread out first (so small ones like skin get theirs), then settled by k-means."""
    cs = [colours.mean(0)]
    near = ((colours - cs[0]) ** 2).sum(1)
    while len(cs) < n:
        cs.append(colours[near.argmax()])
        near = np.minimum(near, ((colours - cs[-1]) ** 2).sum(1))
    cs = np.array(cs)
    for _ in range(12):
        which = ((colours[:, None] - cs[None]) ** 2).sum(-1).argmin(1)
        cs = np.array([colours[which == k].mean(0) if (which == k).any() else cs[k] for k in range(n)])
    return cs.round()


def wound(q, solid):
    """Frame A with the lying marines' claw scratches and bites (import_dead_marine.py) on it."""
    import import_dead_marine as marks                      # here: it imports this module
    rng = random.Random(WOUND_SEED)
    img = [[tuple(int(v) for v in c) + (255,) for c in row] for row in q]
    body = {(int(x), int(y)) for y, x in zip(*np.nonzero(solid))}
    for kind, x, y in WOUNDS:
        getattr(marks, kind)(img, body, x, y, rng, WOUND_SIZE)
        for yy in range(y + 3, y + 3 + rng.randint(3, 6)):  # a little bleeds down
            if (x, yy) in body:
                img[yy][x] = marks.mix(img[yy][x], marks.blood(rng.uniform(0.2, 0.5)), 0.65)
    return np.array(img)[..., :3]


def flash_image(size, seed):
    """A yellow muzzle flash (2 * size + 1 pixels square, drawn additive): a ragged star, pale in the middle."""
    spikes = [1.0, 0.55, 0.8, 0.5, 0.95, 0.6, 0.75, 0.45]
    img = []
    for y in range(-size, size + 1):
        line = []
        for x in range(-size, size + 1):
            turn = (math.degrees(math.atan2(y, x)) + 11 + 23 * seed) % 360 / 45
            k = int(turn)
            near = abs(turn - k - 0.5) * 2                  # 0 on a spike's axis, 1 between two
            reach = size * (0.3 + (spikes[(k + 3 * seed) % 8] - 0.3) * (1 - near) ** 1.6)
            d = math.hypot(x, y) / reach
            line.append((0, 0, 0, 0) if d > 1 else (255, 252, 214, 255) if d < 0.35 else (255, 232, 96, 255) if d < 0.62
                        else (255, 196, 32, 255) if d < 0.85 else (214, 128, 10, 255))
        img.append(line)
    return img


def burst_image(size, stage):
    """The pistol bursting (2 * size + 1 pixels square, drawn additive): a hot core, then sparks flying out and fading."""
    rng = random.Random(40 + stage)
    img = [[(0, 0, 0, 0)] * (2 * size + 1) for _ in range(2 * size + 1)]

    def put(x, y, c):
        x, y = int(round(x)) + size, int(round(y)) + size
        if 0 <= x <= 2 * size and 0 <= y <= 2 * size:
            img[y][x] = c
    core = (5, 2, 0)[stage]
    for y in range(-core, core + 1):
        for x in range(-core, core + 1):
            d = math.hypot(x, y) / max(core, 1)
            if d <= 1:
                put(x, y, (255, 250, 220, 255) if d < 0.5 else (255, 200, 70, 255))
    hot = [(255, 240, 160, 255), (255, 170, 40, 255), (200, 90, 10, 255)]
    for _ in range((26, 18, 10)[stage]):
        a = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(0.2, 0.5) * size * (0.4 + stage * 0.4)
        r1 = r0 + rng.uniform(2, 5)
        for t in np.linspace(0, 1, 6):
            r = r0 + (r1 - r0) * t
            put(math.cos(a) * r, math.sin(a) * r + stage * stage * 1.5 * t, hot[min(2, stage + (t > 0.6))])
    return img


LETTERS = "ABCDEFGHIJKL"


def main():
    big = frames()
    used = np.any([f[..., 3] >= 128 for f, _ in big] + [l[..., 3] >= 128 for _, l in big if l is not None], axis=0)
    ys, xs = np.nonzero(used)
    x0, y0, bottom = xs.min() - STEP, ys.min() - STEP, row_of(ys.max() + 1)
    w = int(np.ceil((xs.max() + 1 - x0) / STEP)) + 1
    h = int(np.ceil((bottom - y0) / STEP))
    y0 = bottom - h * STEP
    small = []
    for f, loose in big:
        rgb, solid, kind = shrink(f, x0, y0, w, h)
        lab, n = ndimage.label(solid, np.ones((3, 3)))      # drop loose specks
        if n > 1:
            solid = lab == 1 + np.bincount(lab[lab > 0])[1:].argmax()
        beside = ndimage.convolve(solid.astype(int), [[0, 1, 0], [1, 0, 1], [0, 1, 0]], mode="constant")
        solid &= beside > 1                                 # ... and single pixels sticking out
        if loose is not None:                               # the pistol's pieces over him
            lrgb, lsolid, _ = shrink(loose, x0, y0, w, h, 0.25)
            rgb = np.where(lsolid[..., None], lrgb, rgb)
            kind = np.where(lsolid, 0, kind)
            solid |= lsolid
        small.append((paint(rgb, solid, kind), solid))
    cs = palette(np.concatenate([p[s] for p, s in small]), COLOURS)
    grab = round((CENTRE - x0) / STEP)
    plain = [cs[((p[..., None, :] - cs) ** 2).sum(-1).argmin(-1)].astype(int) for p, _ in small]
    hurt = wound(plain[0], small[0][1])
    for letter, (p, s), q in zip(LETTERS, small, plain):
        # every frame gets frame A's wounds, wherever it shows the same part of him
        q = np.where((np.abs(q - plain[0]).max(-1) < 40)[..., None] & (hurt != plain[0]).any(-1)[..., None], hurt, q)
        img = [[tuple(int(v) for v in q[y, x]) + (255,) if s[y, x] else (0, 0, 0, 0) for x in range(w)] for y in range(h)]
        write_png(sprite_path("SVMY%s0" % letter), img, alpha=True, grab=(grab, h))
        print("SVMY%s0  %dx%d" % (letter, w, h))
    mx, my = round((MUZZLE[0] - x0) / STEP), round((row_of(MUZZLE[1]) - y0) / STEP)
    for n, size in enumerate((27, 18)):                     # his flash, its grab point the marine's own
        name = "SVMQ%s0" % "AB"[n]
        write_png(sprite_path(name), flash_image(size, n), alpha=True, grab=(size + grab - mx, size + h - my))
        print("%s  %dx%d" % (name, 2 * size + 1, 2 * size + 1))
    gx, gy = gun_centre()
    bx, by = round((gx - x0) / STEP), round((row_of(gy) - y0) / STEP)
    for n, size in enumerate((16, 20, 22)):                 # the burst, its grab point the marine's own
        name = "SVMZ%s0" % "ABC"[n]
        write_png(sprite_path(name), burst_image(size, n), alpha=True, grab=(size + grab - bx, size + h - by))
        print("%s  %dx%d" % (name, 2 * size + 1, 2 * size + 1))
    print("grab %d, muzzle %d %d, burst %d %d" % (grab, mx, my, bx, by))


if __name__ == "__main__":
    main()
