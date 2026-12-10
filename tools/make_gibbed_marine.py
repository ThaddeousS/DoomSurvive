"""Generate the hacked-apart dead marine: a pile of organs and blood.

Run from anywhere:  python tools/make_gibbed_marine.py

Drawn locally (the gore is never asked of PixelLab), in the look of the SVDM dead marine
sprites (tools/import_dead_marine.py): pixel art with a near-black outline, light from the
upper left, seen from the same height, the camera resting on the floor with no downward
tilt. So the floor is a line: the pile rises from it, and the blood on the floor is only a
thin ragged sliver along the bottom.

Each piece is a shaded shape (ellipsoid lumps, tubes for the intestines, bones, flat cloth
scraps from his fatigues, vest and beret) put into a depth buffer, so pieces overlap and
tuck into each other; colours come from 5-step ramps, wet highlights on top, blood smeared
over them and running down. Every piece's edge against a piece behind it is outlined.

Writes sprites/dead_marine/SVDG{A,B,C}0.png (three piles, fixed seeds) and SVBF{A,B,C}0.png (three
pools of blood and flesh: a few scraps of meat and gut in a wider sliver of blood), SVBP{A,B,C}0
(plain pools of blood) and SVBN{A,B}0 (pools of brains), cropped, grAb at
the bottom centre (the floor line: nothing hangs below it). The actor scale is
SurvCorpse.GIB_SCALE (0.25: 4 pixels per map unit, the dead marines' pixel size); a pile is
~38 map units across, its height kept low since the engine draws sprites 1.2x tall.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pngio import write_png  # noqa: E402
from sprite_dirs import sprite_path  # noqa: E402

RES = 2                   # pixels per pile unit: 2 matches the 256-wide dead marine sprites (GIB_SCALE 0.25)
W, H = 150 * RES, 48 * RES   # working canvas (cropped on save)
G = 1.3 * RES             # every piece's position and size is scaled by it
CX = W // 2

OUTLINE = (6, 2, 2)
BLOOD = [(47, 0, 0), (67, 0, 0), (91, 0, 0), (111, 0, 0), (135, 0, 0), (155, 7, 7), (175, 23, 23)]
LIGHT = (-0.45, 0.62, 0.64)   # x right, y up, z toward the camera
LN = math.sqrt(sum(c * c for c in LIGHT))
LIGHT = tuple(c / LN for c in LIGHT)

RAMPS = {   # dark -> light
    "gut":     [(78, 16, 28), (128, 38, 52), (168, 66, 78), (196, 100, 102), (216, 138, 130)],
    "liver":   [(34, 8, 16), (60, 16, 28), (86, 28, 40), (112, 44, 52), (140, 66, 70)],
    "lung":    [(96, 34, 46), (142, 60, 70), (176, 90, 98), (198, 120, 122), (216, 150, 148)],
    "heart":   [(58, 10, 15), (98, 20, 25), (138, 34, 40), (168, 58, 58), (194, 92, 88)],
    "stomach": [(92, 52, 56), (134, 84, 84), (168, 116, 110), (192, 146, 136), (212, 176, 164)],
    "brain":   [(92, 62, 70), (138, 98, 104), (176, 134, 136), (202, 164, 162), (222, 192, 188)],
    "bone":    [(108, 98, 84), (158, 148, 128), (198, 188, 168), (224, 216, 198), (240, 234, 220)],
    "fatigue": [(14, 18, 38), (24, 31, 58), (37, 47, 80), (51, 63, 102), (68, 82, 122)],
    "vest":    [(38, 40, 44), (63, 66, 70), (93, 96, 100), (123, 126, 128), (148, 150, 153)],
    "beret":   [(68, 20, 10), (108, 34, 20), (148, 54, 30), (178, 74, 44), (198, 98, 64)],
}
WET = {"brain": 0.45, "gut": 0.55, "liver": 0.7, "lung": 0.35, "heart": 0.6, "stomach": 0.5, "bone": 0.2,
       "fatigue": 0.0, "vest": 0.05, "beret": 0.0}
BLOODY = {"brain": 0.08, "gut": 0.25, "liver": 0.3, "lung": 0.35, "heart": 0.4, "stomach": 0.3, "bone": 0.45,
          "fatigue": 0.35, "vest": 0.4, "beret": 0.3}


class Canvas:
    def __init__(self):
        self.front = [[-1e9] * W for _ in range(H)]
        self.col = [[None] * W for _ in range(H)]
        self.pid = [[-1] * W for _ in range(H)]
        self.kind = {}
        self.n = 0

    def new_piece(self, kind):
        self.n += 1
        self.kind[self.n] = kind
        return self.n

    def plot(self, x, y, front, colour, pid):
        """x from the canvas centre, y up from the floor line (pixels)."""
        sx, sy = math.floor(CX + x + 0.5), math.floor(H - 1 - y + 0.5)   # not round(): halves to even skip rows
        if 0 <= sx < W and 0 <= sy < H and front > self.front[sy][sx]:
            self.front[sy][sx] = front
            self.col[sy][sx] = colour
            self.pid[sy][sx] = pid


def shade(kind, nx, ny, nz, rng):
    ramp = RAMPS[kind]
    d = max(0.0, nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2])
    s = 0.08 + 0.8 * d + rng.uniform(-0.02, 0.02)
    c = ramp[max(0, min(4, int(s * 5)))]
    # wet highlight: the light's reflection toward the camera
    r = 2 * d * nz - LIGHT[2]
    if WET[kind] and r > 0.88 and rng.random() < WET[kind] + 0.3:
        c = tuple(min(255, int(v + (255 - v) * 0.55)) for v in ramp[4])
    return c


def lump(cv, kind, x, y, rx, ry, depth, rng, rot=0.0, rz=None, squash=1.0):
    """An ellipsoid lump centred x, y (pixels above the floor), rx / ry half sizes."""
    pid = cv.new_piece(kind)
    x, y, rx, ry, depth = x * G, y * G, rx * G, ry * G, depth * G
    rz = rz if rz is not None else min(rx, ry) * 1.2
    ca, sa = math.cos(rot), math.sin(rot)
    ext = int(max(rx, ry)) + 2
    for py in range(-ext, ext + 1):
        for px in range(-ext, ext + 1):
            u = (px * ca + py * sa) / rx
            v = (-px * sa + py * ca) / ry
            # lumpy edge
            q = u * u + v * v * squash
            wob = 1 + 0.12 * math.sin(3 * math.atan2(v, u) + x)
            if q > wob or y + py < 0:
                continue
            nz = math.sqrt(max(0.0, 1 - q / wob))
            nxl, nyl = u * (1 - nz * 0.3), v * (1 - nz * 0.3)
            nx, ny = nxl * ca - nyl * sa, nxl * sa + nyl * ca
            c = shade(kind, nx, ny, nz, rng)
            if kind == "brain":     # the folds: winding grooves over the surface
                g = math.sin(u * 5 + math.sin(v * 4 + x) * 2.0) * math.cos(v * 4.5 - math.sin(u * 3) * 1.5)
                if abs(g) < 0.3:
                    c = RAMPS["brain"][0] if nz > 0.35 else OUTLINE
            cv.plot(x + px, y + py, depth + nz * rz, c, pid)
    return pid


def tube(cv, kind, pts, radius, rng):
    """A tube (intestine) through pts = [(x, y, depth)], drawn as overlapping spheres."""
    pid = cv.new_piece(kind)
    pts = [(x * G, y * G, d * G) for x, y, d in pts]
    radius *= G
    seg = 0.0
    for i in range(len(pts) - 1):
        (x0, y0, d0), (x1, y1, d1) = pts[i], pts[i + 1]
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) * 2))
        for k in range(n):
            t = k / n
            x, y, d = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, d0 + (d1 - d0) * t
            seg += 1.0 / (2 * n) * math.hypot(x1 - x0, y1 - y0)
            crease = (seg % (3.6 * RES)) < 0.7 * RES         # the gut's rings
            r = radius * (0.93 + 0.07 * math.sin(seg * 1.4))
            e = int(r) + 1
            for py in range(-e, e + 1):
                for px in range(-e, e + 1):
                    q = (px * px + py * py) / (r * r)
                    if q > 1 or y + py < 0:
                        continue
                    nz = math.sqrt(1 - q)
                    c = shade(kind, px / r, py / r, nz, rng)
                    if crease and q > 0.3:
                        c = RAMPS[kind][1]
                    cv.plot(x + px, y + py, d + nz * r, c, pid)
    return pid


def bone(cv, x0, y0, x1, y1, depth, rng, r=1.5):
    """A rib / bone end sticking out of the pile: a smooth shaded rod, thicker at its knob end."""
    pid = cv.new_piece("bone")
    x0, y0, x1, y1, r, depth = x0 * G, y0 * G, x1 * G, y1 * G, r * G, depth * G
    dx, dy = x1 - x0, y1 - y0
    ln2 = dx * dx + dy * dy or 1.0
    ln = math.sqrt(ln2)
    ax, ay = -dy / ln, dx / ln                 # across the rod
    e = int(r * 1.4) + 2
    for py in range(int(min(y0, y1)) - e, int(max(y0, y1)) + e + 1):
        for px in range(int(min(x0, x1)) - e, int(max(x0, x1)) + e + 1):
            if py < 0:
                continue
            t = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / ln2))
            cx, cy = x0 + dx * t, y0 + dy * t
            rr = r * (1 + 0.4 * max(0.0, (t - 0.85) / 0.15))      # the knob
            ox, oy = px - cx, py - cy
            d = math.hypot(ox, oy)
            if d > rr:
                continue
            nz = math.sqrt(1 - (d / rr) ** 2)
            side = (ox * ax + oy * ay) / rr                       # -1..1 across the rod
            nx, ny = ax * side, ay * side
            cv.plot(px, py, depth + t * 2 * G + nz * rr, shade("bone", nx, ny, nz, rng), pid)
    return pid


def scrap(cv, kind, x, y, w, h, depth, rng):
    """A torn flat scrap of cloth draped over the pile: low, wide, ragged, a fold or two."""
    pid = cv.new_piece(kind)
    x, y, w, h, depth = x * G, y * G, w * G, h * G, depth * G
    edge = [rng.uniform(0.75, 1.1) for _ in range(9)]
    folds = [rng.uniform(-w, w) for _ in range(2)]
    for py in range(-int(h) - 1, int(h) + 2):
        for px in range(-int(w) - 1, int(w) + 2):
            a = (math.atan2(py / h, px / w) / (2 * math.pi) + 0.5) * 9
            i = int(a) % 9
            f = a - int(a)
            lim = edge[i] * (1 - f) + edge[(i + 1) % 9] * f
            q = (px / w) ** 2 + (py / h) ** 2
            if q > lim or y + py < 0:
                continue
            nz = math.sqrt(max(0.0, 1 - q / lim))
            ny = py / h * 0.6
            nx = px / w * 0.4 + sum(0.5 * math.exp(-((px - fx) / 1.5) ** 2) for fx in folds) * (1 if px < 0 else -1)
            cv.plot(x + px, y + py, depth + nz * 2 * G, shade(kind, nx, ny, max(0.2, nz), rng), pid)
    return pid


def coil(cx, cy, depth, turns, length, radius, rng):
    """Points of a looped length of gut lying on the pile."""
    pts = []
    n = int(turns * 16)
    ph = rng.uniform(0, 6.28)
    for k in range(n + 1):
        t = k / n
        ang = ph + t * turns * 2 * math.pi
        x = cx - length / 2 + length * t + radius * math.cos(ang)
        y = cy + radius * 0.55 * math.sin(ang) + rng.uniform(-0.3, 0.3)
        d = depth + radius * 1.2 * math.cos(ang - 1.2)
        pts.append((x, max(1.8, y), d))
    return pts


def build(seed):
    rng = random.Random(seed)
    cv = Canvas()
    mirror = rng.random() < 0.5
    m = -1 if mirror else 1
    # torn uniform underneath and draped over the back
    scrap(cv, "fatigue", m * rng.uniform(-14, -6), 3, rng.uniform(14, 18), 3.5, -12, rng)
    scrap(cv, "vest", m * rng.uniform(6, 14), 4, rng.uniform(10, 13), 3.5, -10, rng)
    # the big pieces at the back
    lump(cv, "liver", m * rng.uniform(-12, -4), 6, rng.uniform(11, 13), 5.5, -6, rng, rot=m * 0.2)
    lump(cv, "lung", m * rng.uniform(4, 12), 7.5, rng.uniform(7, 9), 6.5, -7, rng, rot=-m * 0.35, squash=1.2)
    lump(cv, "stomach", m * rng.uniform(-2, 4), 9, 7.5, 4.8, -4, rng, rot=m * 0.5)
    # ribs sticking up out of the pile
    for _ in range(rng.randint(2, 3)):
        bx = rng.uniform(-14, 10)
        lean = rng.uniform(-0.5, 0.45)
        ln = rng.uniform(8, 11)
        bone(cv, bx, 6, bx + math.sin(lean) * ln, 6 + math.cos(lean) * ln * 0.75, rng.uniform(-6, -2), rng)
    # the heart / a lump of meat on top
    lump(cv, "heart", m * rng.uniform(-6, 2), 13, 4.6, 4.2, -1, rng, rot=0.6)
    # gut spilling over everything and out to the sides
    tube(cv, "gut", coil(m * rng.uniform(-6, 0), 9, 0, 2.2, 22, 4.5, rng), 2.1, rng)
    tube(cv, "gut", coil(m * rng.uniform(6, 14), 4.5, 3, 1.6, 16, 3.5, rng), 2.0, rng)
    tube(cv, "gut", coil(-m * rng.uniform(16, 22), 2.6, 1, 1.2, 14, 2.6, rng), 1.9, rng)
    # a few chunks in front
    for _ in range(rng.randint(2, 3)):
        lump(cv, rng.choice(["liver", "heart", "lung"]), rng.uniform(-24, 24), 2.4,
             rng.uniform(2.6, 4.2), rng.uniform(2.0, 2.8), 6 + rng.uniform(0, 3), rng, rot=rng.uniform(-1, 1))
    if seed % 3 == 1:     # his beret, flung on top
        scrap(cv, "beret", m * rng.uniform(8, 14), 12, 5.5, 2.4, 2, rng)
    elif seed % 3 == 2:   # a strip of fatigue in front
        scrap(cv, "fatigue", -m * rng.uniform(8, 16), 2.5, 7, 2.2, 7, rng)
    return cv, rng


def build_pool(seed):
    """A pool of blood and flesh: a few torn scraps of meat and gut lying in the blood."""
    rng = random.Random(seed)
    cv = Canvas()
    for _ in range(rng.randint(4, 6)):
        lump(cv, rng.choice(["liver", "heart", "lung", "heart"]), rng.uniform(-14, 14), 2.4,
             rng.uniform(3.0, 5.0), rng.uniform(2.4, 3.4), rng.uniform(-3, 3), rng, rot=rng.uniform(-0.8, 0.8))
    cx = rng.uniform(-6, 6)
    tube(cv, "gut", coil(cx, 2.2, 2, 1.1, rng.uniform(10, 14), 2.4, rng), 1.9, rng)
    if rng.random() < 0.6:
        bx = rng.uniform(-10, 10)
        bone(cv, bx, 2, bx + rng.uniform(-3, 3), 7, 1, rng, r=1.3)
    return cv, rng


def build_brains(seed):
    """A pool of brains: a burst lump of brain and a few bits, a skull chip, in blood."""
    rng = random.Random(seed)
    cv = Canvas()
    lump(cv, "brain", rng.uniform(-4, 4), 4.2, rng.uniform(7, 8.5), 4.6, 0, rng, rot=rng.uniform(-0.2, 0.2))
    for _ in range(rng.randint(2, 3)):
        lump(cv, "brain", rng.uniform(-14, 14), 2.0, rng.uniform(2.2, 3.4), 2.0, rng.uniform(2, 5), rng,
             rot=rng.uniform(-0.6, 0.6))
    side = rng.choice([-1, 1])
    lump(cv, "bone", side * rng.uniform(9, 13), 2.4, 3.6, 1.6, -2, rng, rot=side * 0.3)   # a piece of skull
    return cv, rng


def finish(cv, rng, sliver=2.6, spread=(5, 9), width=0, shine=0):
    """sliver / spread / width are in pile units (pixels at RES 1)."""
    sliver, spread, width = sliver * RES, (spread[0] * RES, spread[1] * RES), int(width * RES)
    img = [[(0, 0, 0, 0)] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            if cv.col[y][x] is not None:
                img[y][x] = cv.col[y][x] + (255,)
    # blood over the pieces: smears in patches
    blobs = [(rng.uniform(0, W), rng.uniform(H * 0.4, H), rng.uniform(2, 5) * RES) for _ in range(24)]
    smear = {}
    for y in range(H):
        for x in range(W):
            if not img[y][x][3]:
                continue
            kind = cv.kind[cv.pid[y][x]]
            near = any((x - bx) ** 2 + (y - by) ** 2 < br * br for bx, by, br in blobs)
            block = (x // RES, y // RES, cv.pid[y][x])     # one choice per RES x RES block: no speckle
            if block not in smear:
                smear[block] = rng.random()
            if near and smear[block] < BLOODY[kind] * 2.0:
                c = img[y][x]
                b = BLOOD[min(6, int(sum(c[:3]) / 765 * 9))]
                img[y][x] = tuple(int(c[k] * 0.25 + b[k] * 0.75) for k in range(3)) + (255,)
    # outline: the silhouette, and each piece's edge over a piece well behind it
    out = [row[:] for row in img]
    for y in range(H):
        for x in range(W):
            if not img[y][x][3]:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                qx, qy = x + dx, y + dy
                if not (0 <= qx < W and 0 <= qy < H) or not img[qy][qx][3]:
                    if dy != 1 or qy < H:      # not along the floor line
                        out[y][x] = OUTLINE + (255,)
                    break
                if cv.pid[qy][qx] != cv.pid[y][x] and cv.front[qy][qx] < cv.front[y][x] - 2.5 * RES:
                    c = img[y][x]
                    out[y][x] = tuple(int(c[k] * 0.35 + OUTLINE[k] * 0.65) for k in range(3)) + (255,)
                    break
    img = out
    # blood running down the front of the pile
    for _ in range(14):
        x = rng.randrange(W - RES)
        ys = [y for y in range(H) if img[y][x][3]]
        if len(ys) < 4 * RES:
            continue
        y = ys[0] + rng.randint(1, 3) * RES
        run = rng.randint(2, 6) * RES
        for k in range(run):
            for xx in range(x, x + RES):          # RES pixels wide
                if y + k < H and img[y + k][xx][3] and img[y + k][xx][:3] != OUTLINE:
                    img[y + k][xx] = BLOOD[max(0, 4 - k // RES)] + (255,)
    # the blood on the floor: seen from the floor, a thin ragged sliver along the bottom
    xs = [x for x in range(W) if img[H - 1][x][3]] or ([CX - width // 2, CX + width // 2] if width else [])
    if xs:
        x0, x1 = min(xs) - rng.randint(*spread), max(xs) + rng.randint(*spread)
        cx, rx = (x0 + x1) / 2, (x1 - x0) / 2
        lobes = [rng.uniform(0.5, 1.0) for _ in range(12)]
        for x in range(max(0, x0), min(W, x1 + 1)):
            u = (x - cx) / rx
            if abs(u) > 1:
                continue
            i = int((u + 1) / 2 * 11.99)
            hgt = sliver * math.sqrt(1 - u * u) * lobes[i]
            for k in range(int(round(hgt)) + 1):
                y = H - 1 - k
                if img[y][x][3] and k > 0:
                    continue
                if k == 0 or not img[y][x][3]:
                    shadeidx = 1 if k == int(round(hgt)) else (3 if k == 0 else 2)
                    img[y][x] = BLOOD[shadeidx] + (255,)
        # wet shine: the light caught along the pool's surface, just under its far edge
        for _ in range(shine):
            x = int(cx + rx * rng.uniform(-0.6, 0.6))
            ys = [y for y in range(H) if img[y][x][3]]
            if len(ys) > 2:
                for dx in range(rng.randint(2, 5) * RES):
                    if 0 <= x + dx < W and img[ys[0] + 1][x + dx][3]:
                        img[ys[0] + 1][x + dx] = BLOOD[6] + (255,)
    return img


def crop(img):
    ys = [y for y in range(H) if any(p[3] for p in img[y])]
    xs = [x for x in range(W) if any(img[y][x][3] for y in range(H))]
    y0, x0, x1 = min(ys), min(xs), max(xs)
    return [row[x0:x1 + 1] for row in img[y0:]], x0


def main():
    for i, frame in enumerate("ABC"):
        cv, rng = build(101 + i)
        img, x0 = crop(finish(cv, rng))
        path = sprite_path("SVDG%s0" % frame)
        write_png(path, img, alpha=True, grab=(CX - x0, len(img)))
        print("SVDG%s0  %dx%d" % (frame, len(img[0]), len(img)))
    for i, frame in enumerate("ABC"):
        cv, rng = build_pool(201 + i)
        img, x0 = crop(finish(cv, rng, sliver=3.6, spread=(10, 16)))
        write_png(sprite_path("SVBF%s0" % frame), img, alpha=True, grab=(CX - x0, len(img)))
        print("SVBF%s0  %dx%d" % (frame, len(img[0]), len(img)))
    for i, frame in enumerate("ABC"):           # plain pools of blood
        rng = random.Random(301 + i)
        img, x0 = crop(finish(Canvas(), rng, sliver=rng.uniform(3.6, 4.6), spread=(0, 2),
                              width=rng.randint(52, 76), shine=rng.randint(2, 3)))
        write_png(sprite_path("SVBP%s0" % frame), img, alpha=True, grab=(CX - x0, len(img)))
        print("SVBP%s0  %dx%d" % (frame, len(img[0]), len(img)))
    for i, frame in enumerate("AB"):            # pools of brains
        cv, rng = build_brains(401 + i)
        img, x0 = crop(finish(cv, rng, sliver=3.4, spread=(8, 14), shine=1))
        write_png(sprite_path("SVBN%s0" % frame), img, alpha=True, grab=(CX - x0, len(img)))
        print("SVBN%s0  %dx%d" % (frame, len(img[0]), len(img)))


if __name__ == "__main__":
    main()
