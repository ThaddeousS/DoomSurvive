"""Render CANYON's skybox (day and night) into <mod>/textures/skybox/
(sprite_dirs.texture_path).

Run from anywhere:  python tools/make/make_skybox.py
Pure standard library (a small ray caster, faces rendered in parallel).

The skybox continues the facility past the edges of the map: the stepped tiers keep
rising to the north far behind the last real tier, and blocks with smoke stacks
sprawl out east and west past the real side blocks. The scene is built in map units
around the old tiered facility (OLD_* constants below; CANYON had it in map geometry
before the facility became one model, tools/make/make_facility.py) and rendered from the
middle of the canyon. Those tiers and side blocks are left out (the map had them).

Unused for now: CANYON's sky is the plain SVSKYPD (tools/make/make_plain_sky.py). Kept for later.

Output (GLDEFS defines the boxes; a map with Sky1 SVSKYD gets SVSKYN swapped in at night):
  SVKD[NESWTB]  day faces    (north, east, south, west, top, bottom), FACE x FACE
  SVKN[NESWTB]  night faces: dark sky, stars, lit windows, red beacons on the stacks
"""
import math
import os
import random
import struct
import sys
import zlib
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
import build_canyon as M
from sprite_dirs import texture_path

# The tiered facility CANYON had before the facility became a model (tools/make/make_facility.py):
# the skybox continues it. Kept here so the skybox can still be rebuilt (it is unused for now).
OLD_HALF_W = 3600
OLD_TIER_DEPTH = [384, 384, 448, 512, 640, 768]
OLD_TIER_FLOOR = [320, 704, 1152, 1664, 2304, 3072]
OLD_FRONT_WINDOW_TIERS = (1, 3, 5)
OLD_SIDE_WINDOW_TIERS = (1, 3, 5)
OLD_WING_W, OLD_WING_RISE = 512, 512
OLD_STACK_R, OLD_STACK_H = 56, 512
OLD_STACK_X = (160, 352)

ROOT = toolpaths.ROOT
FACE = 512
TILE = 16
CAM = (0.0, -300.0, 48.0)          # canyon centre, eye height

# extra tiers north of the real ones: steeper, so they climb into the sky
EXTRA_TIERS = 14
EXTRA_DEPTH, EXTRA_RISE = 768, 1400
# blocks east and west of the real side blocks
SPRAWL_COLS = 7
SPRAWL_W = 1024
# side blocks with smoke stacks: every this many tiers (counting the real ones), plus the top
STACK_EVERY = 6

SUN = (0.45, -0.62, 0.64)
PLAIN = [(150, 148, 140), (128, 126, 118)]
GLASS = (46, 58, 72)


def norm(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / l, v[1] / l, v[2] / l)


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def hash3(a, b, c):
    h = (a * 73856093) ^ (b * 19349663) ^ (c * 83492791)
    h = (h ^ (h >> 13)) * 1274126177
    return (h ^ (h >> 16)) & 0xFFFF


# --- scene ----------------------------------------------------------------------
class Box:
    def __init__(self, x0, y0, z0, x1, y1, z1, color, windows, oid):
        self.lo, self.hi = (x0, y0, z0), (x1, y1, z1)
        self.color, self.windows, self.oid = color, windows, oid

    def corners(self):
        return [(x, y, z) for x in (self.lo[0], self.hi[0]) for y in (self.lo[1], self.hi[1])
                for z in (self.lo[2], self.hi[2])]


class Stack:
    def __init__(self, x, y, z0, z1, r, oid):
        self.x, self.y, self.z0, self.z1, self.r, self.oid = x, y, z0, z1, r, oid

    def corners(self):
        return [(self.x + dx, self.y + dy, z) for dx in (-self.r, self.r) for dy in (-self.r, self.r)
                for z in (self.z0, self.z1)]


def build_scene():
    rng = random.Random(4242)
    boxes, stacks = [], []
    rows = []                                  # (y0, y1, roof, windows on front, windows on sides, colour)
    y = M.Y0
    for i, d in enumerate(OLD_TIER_DEPTH):
        rows.append((y, y + d, OLD_TIER_FLOOR[i], i in OLD_FRONT_WINDOW_TIERS, i in OLD_SIDE_WINDOW_TIERS, PLAIN[i % 2]))
        y += d
    roof = OLD_TIER_FLOOR[-1]
    for k in range(EXTRA_TIERS):
        roof += EXTRA_RISE
        i = len(OLD_TIER_DEPTH) + k
        rows.append((y, y + EXTRA_DEPTH, roof, i % 2 == 1, i % 2 == 1, PLAIN[i % 2]))
        y += EXTRA_DEPTH
    # the first painted (not real) tier with windows also gets stacks
    first_win = next(r for r in range(len(OLD_TIER_DEPTH), len(rows)) if rows[r][3])
    oid = 0
    for row, (y0, y1, roof, fwin, swin, col) in enumerate(rows):
        real = row < len(OLD_TIER_DEPTH)            # this row exists in the map: skip its tier + side blocks
        oid += 1
        if not real:
            boxes.append(Box(-OLD_HALF_W, y0, 0, OLD_HALF_W, y1, roof, col, fwin, oid))
        top = roof + OLD_WING_RISE
        for sign in (-1, 1):
            # the side block, then the sprawl outwards (lower). Side blocks get two smoke
            # stacks like the real top tier's (the 6th): every STACK_EVERY tiers from it,
            # on the first painted tier with windows, and on the topmost row.
            x_in = OLD_HALF_W
            stacked = row % STACK_EVERY == STACK_EVERY - 1 or row in (first_win, len(rows) - 1)
            cols = [(x_in, x_in + OLD_WING_W, top, stacked)]
            x = x_in + OLD_WING_W
            for c in range(SPRAWL_COLS):
                h = max(roof * 0.35, top - (c + 1) * rng.uniform(150, 420)) + rng.choice((0, 0, 256, 512))
                cols.append((x, x + SPRAWL_W, h, False))
                x += SPRAWL_W
            for n, (a, b, h, has_stacks) in enumerate(cols):
                oid += 1
                if real and n == 0:
                    continue
                xa, xb = sorted((sign * a, sign * b))
                boxes.append(Box(xa, y0, 0, xb, y1, h, col, swin, oid))
                if has_stacks:
                    for dx in OLD_STACK_X:            # same spots as the real stacks
                        oid += 1
                        stacks.append(Stack(sign * (a + dx), (y0 + y1) / 2, h, h + OLD_STACK_H, OLD_STACK_R, oid))
    return boxes, stacks


# --- faces --------------------------------------------------------------------------
# forward, right, up of each face (as seen from inside the box)
FACES = {
    "N": ((0, 1, 0), (1, 0, 0), (0, 0, 1)),
    "E": ((1, 0, 0), (0, -1, 0), (0, 0, 1)),
    "S": ((0, -1, 0), (-1, 0, 0), (0, 0, 1)),
    "W": ((-1, 0, 0), (0, 1, 0), (0, 0, 1)),
    "T": ((0, 0, 1), (1, 0, 0), (0, 1, 0)),     # image top edge meets the north face
    "B": ((0, 0, -1), (1, 0, 0), (0, 1, 0)),
}


def project(p, f, r, u):
    d = (p[0] - CAM[0], p[1] - CAM[1], p[2] - CAM[2])
    depth = d[0] * f[0] + d[1] * f[1] + d[2] * f[2]
    if depth <= 1:
        return None
    sx = (d[0] * r[0] + d[1] * r[1] + d[2] * r[2]) / depth
    sy = (d[0] * u[0] + d[1] * u[1] + d[2] * u[2]) / depth
    return ((sx + 1) * 0.5 * FACE, (1 - sy) * 0.5 * FACE)


def tile_lists(objs, f, r, u):
    nt = FACE // TILE
    tiles = [[[] for _ in range(nt)] for _ in range(nt)]
    for o in objs:
        pts = [project(c, f, r, u) for c in o.corners()]
        if all(p is None for p in pts):
            continue
        if any(p is None for p in pts):
            x0, y0, x1, y1 = 0, 0, nt - 1, nt - 1          # straddles the face plane: everywhere
        else:
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            x0, x1 = int(max(0, min(xs)) // TILE), int(min(FACE - 1, max(xs)) // TILE)
            y0, y1 = int(max(0, min(ys)) // TILE), int(min(FACE - 1, max(ys)) // TILE)
            if x0 > x1 or y0 > y1 or max(xs) < 0 or max(ys) < 0 or min(xs) >= FACE or min(ys) >= FACE:
                continue
        for ty in range(y0, y1 + 1):
            for tx in range(x0, x1 + 1):
                tiles[ty][tx].append(o)
    return tiles


def hit_box(b, d):
    tmin, tmax, axis = 0.0, 1e18, -1
    for a in range(3):
        if abs(d[a]) < 1e-12:
            if CAM[a] < b.lo[a] or CAM[a] > b.hi[a]:
                return None
            continue
        t1 = (b.lo[a] - CAM[a]) / d[a]
        t2 = (b.hi[a] - CAM[a]) / d[a]
        if t1 > t2:
            t1, t2 = t2, t1
        if t1 > tmin:
            tmin, axis = t1, a
        tmax = min(tmax, t2)
        if tmin > tmax:
            return None
    if axis < 0:
        return None
    n = [0, 0, 0]
    n[axis] = -1 if d[axis] > 0 else 1
    return tmin, tuple(n)


def hit_stack(s, d):
    ox, oy = CAM[0] - s.x, CAM[1] - s.y
    a = d[0] * d[0] + d[1] * d[1]
    best = None
    if a > 1e-12:
        bq = 2 * (ox * d[0] + oy * d[1])
        c = ox * ox + oy * oy - s.r * s.r
        disc = bq * bq - 4 * a * c
        if disc >= 0:
            t = (-bq - math.sqrt(disc)) / (2 * a)
            if t > 0:
                z = CAM[2] + d[2] * t
                if s.z0 <= z <= s.z1:
                    nx, ny = (ox + d[0] * t) / s.r, (oy + d[1] * t) / s.r
                    best = (t, (nx, ny, 0), False)
    if d[2] < 0:                                         # looking down onto the top
        t = (s.z1 - CAM[2]) / d[2]
        px, py = ox + d[0] * t, oy + d[1] * t
        if px * px + py * py <= s.r * s.r and (best is None or t < best[0]):
            best = (t, (0, 0, 1), px * px + py * py < (s.r * 0.8) ** 2)
    return best


# --- shading ---------------------------------------------------------------------------
def sky(d, night):
    e = max(0.0, d[2])
    if night:
        c = mix((34, 32, 48), (5, 7, 16), min(1, e * 2.2) ** 0.7)
        q = (int(d[0] * 900), int(d[1] * 900), int(d[2] * 900))
        h = hash3(*q)
        if d[2] > 0.05 and h < 90:
            b = 90 + (h * 7) % 160
            c = mix(c, (b, b, min(255, b + 20)), 0.9)
        return c
    c = mix((226, 200, 164), (104, 146, 198), min(1, e * 1.8) ** 0.6)
    s = max(0.0, d[0] * SUN[0] + d[1] * SUN[1] + d[2] * SUN[2])
    return mix(c, (255, 246, 220), min(1, s ** 48 * 1.2 + s ** 6 * 0.15))


def haze(c, d, t, night):
    k = 1 - math.exp(-t / (26000 if night else 34000))
    h = sky((d[0], d[1], 0.02), night) if not night else (30, 28, 40)
    return mix(c, h, k)


def shade_wall(o, p, n, t, night):
    base = o.color
    lit = False
    if n[2] == 0 and o.windows:
        u = p[0] if n[1] != 0 else p[1]
        zz = o.hi[2] - p[2]
        foot = t * (math.pi / 2) / FACE
        inside = 44 <= u % 128 < 84 and 18 <= zz % 64 < 42
        cell = hash3(int(u // 128), int(zz // 64), o.oid)
        win = GLASS
        if night and cell % 100 < 14:
            win, lit = (255, 196, 110), True
        elif not night and cell % 100 < 6:
            win = (12, 12, 14)                             # smashed
        cov = 40 * 24 / (128 * 64)
        if foot > 12:
            w = min(1.0, (foot - 12) / 24)
            avg = mix(base, win, cov)
            base = mix(win if inside else base, avg, w)
        elif inside:
            base = win
        if 62 <= zz % 64 and foot < 20:
            base = mix(base, (0, 0, 0), 0.2)
    diff = max(0.0, n[0] * SUN[0] + n[1] * SUN[1] + n[2] * SUN[2])
    if night:
        c = base if lit else mix((0, 0, 0), base, 0.16 + 0.05 * diff)
    else:
        c = mix((0, 0, 0), base, 0.55 + 0.5 * diff)
    return c


def render(job):
    name, night = job
    f, r, u = FACES[name]
    boxes, stacks = build_scene()
    objs = boxes + stacks
    tiles = tile_lists(objs, f, r, u)
    img = [[(0, 0, 0)] * FACE for _ in range(FACE)]
    tbuf = [[1e18] * FACE for _ in range(FACE)]
    rng = random.Random(9)
    for j in range(FACE):
        sv = 1 - (j + 0.5) * 2 / FACE
        trow = tiles[j // TILE]
        for i in range(FACE):
            su = (i + 0.5) * 2 / FACE - 1
            d = norm((f[0] + su * r[0] + sv * u[0], f[1] + su * r[1] + sv * u[1], f[2] + su * r[2] + sv * u[2]))
            best = None
            for o in trow[i // TILE]:
                h = hit_box(o, d) if isinstance(o, Box) else hit_stack(o, d)
                if h and (best is None or h[0] < best[0]):
                    best = (h[0], h[1], o, h[2] if len(h) > 2 else False)
            if best:
                t, n, o, hole = best
                p = (CAM[0] + d[0] * t, CAM[1] + d[1] * t, CAM[2] + d[2] * t)
                if isinstance(o, Stack):
                    if hole:
                        c = (14, 12, 12)
                    else:
                        band = (p[2] - o.z0) % 128 < 8
                        base = (96, 92, 86) if band else (118, 112, 104)
                        diff = max(0.0, n[0] * SUN[0] + n[1] * SUN[1])
                        c = mix((0, 0, 0), base, (0.14 + 0.05 * diff) if night else (0.55 + 0.5 * diff))
                else:
                    c = shade_wall(o, p, n, t, night)
                c = haze(c, d, t, night)
                tbuf[j][i] = t
            elif d[2] < 0:
                t = -CAM[2] / d[2]
                g = (176, 140, 100) if not night else (24, 22, 26)
                c = haze(g, d, t, night)
                tbuf[j][i] = t
            else:
                c = sky(d, night)
            img[j][i] = c
    # smoke plumes (and red beacons at night), depth-tested against the scene
    for s in stacks:
        drift = rng.uniform(0.7, 1.2)
        for k in range(16):
            q = (s.x + k * 70 * drift, s.y + k * 24, s.z1 + 30 + k * 150)
            rad = s.r * 1.1 + k * 28
            alpha = (0.55 if not night else 0.35) * (1 - k / 16) ** 1.3
            col = (206, 202, 196) if not night else (44, 44, 50)
            splat(img, tbuf, q, rad, col, alpha, f, r, u)
        if night:
            splat(img, tbuf, (s.x, s.y, s.z1 + 8), 22, (255, 40, 30), 0.95, f, r, u, hard=True)
    return name, night, img


def splat(img, tbuf, q, rad, col, alpha, f, r, u, hard=False):
    pc = project(q, f, r, u)
    if pc is None:
        return
    d = (q[0] - CAM[0], q[1] - CAM[1], q[2] - CAM[2])
    dist = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
    depth = d[0] * f[0] + d[1] * f[1] + d[2] * f[2]
    pr = rad / depth * FACE / 2
    if hard:
        pr = max(pr, 0.8)
    if pr < 0.4:
        return
    x0, x1 = int(pc[0] - pr - 1), int(pc[0] + pr + 1)
    y0, y1 = int(pc[1] - pr - 1), int(pc[1] + pr + 1)
    for y in range(max(0, y0), min(FACE, y1 + 1)):
        for x in range(max(0, x0), min(FACE, x1 + 1)):
            if tbuf[y][x] < dist - rad:
                continue
            q2 = ((x + 0.5 - pc[0]) ** 2 + (y + 0.5 - pc[1]) ** 2) / (pr * pr)
            if q2 >= 1:
                continue
            a = alpha * ((1 - q2) if not hard else 1)
            img[y][x] = mix(img[y][x], col, a)


def save(name, img):
    raw = b"".join(b"\0" + bytes(max(0, min(255, int(v))) for p in row for v in p) for row in img)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", FACE, FACE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    path = texture_path(name)
    with open(path, "wb") as fh:
        fh.write(png)
    print("wrote %s" % os.path.relpath(path, ROOT).replace(os.sep, "/"))


def main():
    jobs = [(n, night) for night in (False, True) for n in FACES]
    with Pool() as pool:
        for name, night, img in pool.imap_unordered(render, jobs):
            save(("SVKN" if night else "SVKD") + name, img)


if __name__ == "__main__":
    main()
