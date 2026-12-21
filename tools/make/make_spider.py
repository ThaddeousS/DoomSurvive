"""The mutant spider's sprites: eight legs, a twisted torn body, a face that is nothing but teeth.

Run from anywhere:  python tools/make/make_spider.py                 (numpy + scipy, a few minutes)
                    python tools/make/make_spider.py --sheet DIR     contact sheets only, no sprites

Sources (git-ignored): references/spider/models/body.glb and leg.glb, meshes with a colour per vertex made in the
local ComfyUI (tools/comfy.py: picture, cutout, model(figure=True)) from references/spider/concept/body_in.png and
references/spider/concept/leg_in.png (cut out of mix_2_70.png and leg_1.png there): our own creature, with only the general mood of references/spider/spider.jpg.

The body has three bones: the head end, its lower jaw and the abdomen, which hangs twisted on the waist. TOOTH more
teeth are grown out of the face here, and eight eyes. The eight legs are one leg's three rigid pieces (thigh, shin,
claw), each leg with its own size; legs() finds the knee from where hip and claw tip are, so the feet stay planted.

Drawn by make_zombies.render / finish / save: same pixel size, light, outline. Writes sprites/spider/:
  SVQA  A-F idle, G-N walk, O-S bite, T-W spit, X pain: 8 rotations each
  SVQX  A-G death (over on its back, the legs curl up), H-O torn apart: one image
  SVQR  A-J climbing out of the floor: one image, what is under the floor isn't drawn
  SVQS  A-B the gob of blood and teeth it spits, C-F that bursting: one image
Frame letters and timing: zscript/survival/actors/enemies/spider.zs.

Lengths are map units; x = its left, y up, z forward.
"""
import math
import os
import sys

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
import import_seated_marine as seated  # noqa: E402
import make_zombies as z  # noqa: E402
from pngio import write_png  # noqa: E402
from sprite_dirs import ROOT  # noqa: E402

SRC = os.path.join(ROOT, "references", "spider", "models")
UNIT = z.HEIGHT                     # map units per unit of the renderer
z.HALF, z.POINTS = 190, 2400000
BODY = 64                           # length of the body
STAND = 29                          # height of its middle over the floor
THIGH, SHIN, CLAW = 31.0, 33.0, 19.0
HIPS = [(11.0, -3, 12.0), (12.0, -3, 5.0), (11.5, -3, -2.5), (10.0, -2, -9.0)]    # left side, front to back; from the body's middle
FEET = [(27, 43), (46, 20), (47, -11), (33, -40)]                                    # x, z on the floor
SIZE = {1: (1.0, 0.93, 1.06, 0.97), -1: (1.07, 1.0, 0.90, 1.04)}                      # each leg its own
TWIST = (-8, 13, 34)                # the abdomen's lasting turn on the waist
TOOTH = 150
EYES = [(0.10, 0.45, 0.030), (-0.07, 0.44, 0.034), (0.025, 0.40, 0.024), (-0.15, 0.39, 0.022), (0.17, 0.37, 0.020),
        (-0.02, 0.34, 0.017)]       # on top of the head: x, z, radius (of the body's length)
turn = z.turn


# ---------------------------------------------------------------- the pieces

def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def flesh(c, gain, red):
    """The meshes come out dark and flat: lifted, and the legs' magenta pulled to flesh."""
    c = 255 * (c / 255) ** gain
    grey = c.mean(1, keepdims=True)
    c = grey + (c - grey) * red
    c[:, 2] = np.minimum(c[:, 2], c[:, 1] * 0.90 + 3)
    return np.clip(c, 0, 255)


def cone(root, way, length, width, rng):
    """One crooked tooth: vertices, triangles, colours."""
    way = way / np.linalg.norm(way)
    side = np.cross(way, rng.normal(size=3))
    side /= np.linalg.norm(side)
    up, bend, rows, n = np.cross(way, side), rng.uniform(0.05, 0.30) * length, 5, 7
    v, c = [], []
    for k in range(rows):
        t = k / (rows - 1)
        mid = root + way * (length * t - 0.15 * length) + side * bend * t * t
        r = width * (1 - t) ** 0.7
        for a in np.arange(n) * 2 * math.pi / n:
            v.append(mid + (side * math.cos(a) + up * math.sin(a)) * r)
            c.append(np.array((128, 44, 34)) * (1 - min(1, t * 3)) + np.array((212, 196, 156)) * min(1, t * 3) + 22 * t)
    f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + i) for k in range(rows - 1) for i in range(n)]
    f += [(k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(rows - 1) for i in range(n)]
    return np.array(v), np.array(f), np.array(c) * rng.uniform(0.82, 1.08)


def ball(at, r, colour, shine=None):
    """A ball; shine: a highlight on its upper front."""
    a, b = np.meshgrid(np.linspace(0, math.pi, 17), np.arange(24) * 2 * math.pi / 24, indexing="ij")
    n = np.stack([np.sin(a) * np.cos(b), np.cos(a), np.sin(a) * np.sin(b)], -1).reshape(-1, 3)
    f = [(i * 24 + j, i * 24 + (j + 1) % 24, i * 24 + 24 + j) for i in range(16) for j in range(24)]
    f += [(i * 24 + (j + 1) % 24, i * 24 + 24 + (j + 1) % 24, i * 24 + 24 + j) for i in range(16) for j in range(24)]
    c = np.tile(np.array(colour, float), (len(n), 1))
    if shine:
        c[n @ (np.array((-0.3, 0.7, 0.65)) / 1.0) > 0.86] = shine
    return np.array(at) + n * np.reshape(r, (1, -1)), np.array(f), c


class Pile:
    """Meshes put together, each vertex with the number of its piece."""

    def __init__(self):
        self.v, self.f, self.c, self.p, self.n = [], [], [], [], 0

    def add(self, v, f, c, piece):
        self.v.append(v), self.f.append(f + self.n), self.c.append(c)
        self.p.append(np.full(len(v), piece) if np.isscalar(piece) else piece)
        self.n += len(v)


def visible(v, f):
    """Which triangles can be seen from anywhere: the meshes have a second wall inside, which would only be
    drawn for nothing (and shine through)."""
    rng = np.random.default_rng(2)
    seen = np.zeros(len(f), bool)
    mid, size = v[f].mean(1), np.ptp(v, axis=0).max()
    for way in rng.normal(size=(90, 3)):
        way = way / np.linalg.norm(way)
        side = np.cross(way, (0.3, 1, 0.2))
        side /= np.linalg.norm(side)
        q = ((v @ np.array([side, np.cross(way, side)]).T) / size * 150).astype(int) + 200
        depth = np.full((400, 400), -99.0)
        np.maximum.at(depth, (q[:, 0], q[:, 1]), v @ way)
        m = ((mid @ np.array([side, np.cross(way, side)]).T) / size * 150).astype(int) + 200
        seen |= mid @ way > depth[m[:, 0], m[:, 1]] - size * 0.008
    return seen


def calm(a, f, times):
    """Each corner drawn toward the average of its neighbours: takes the mesh's speckle out."""
    e = np.concatenate([f[:, (0, 1)], f[:, (1, 2)], f[:, (2, 0)]])
    e = np.concatenate([e, e[:, ::-1]])
    m = np.bincount(e[:, 0], minlength=len(a)).astype(float)
    for _ in range(times):
        near = np.stack([np.bincount(e[:, 0], a[e[:, 1], k], len(a)) for k in range(3)], 1)
        a = np.where(m[:, None] > 0, (a + near) / (1 + m[:, None]), a)
    return a


def stain(c, v, amount, seed):
    """Dried blood, in smears."""
    rng = np.random.default_rng(seed)
    q = v - v.min(0)
    g = ndimage.gaussian_filter(rng.random((40, 40, 40)), 1.6)
    g = (g - g.mean()) / g.std()
    n = ndimage.map_coordinates(g, (q / np.ptp(v, axis=0).max() * 38).T, order=1)
    k = smooth(n, 0.45, 1.3)[:, None] * amount
    return c * (1 - k) + np.array((96, 10, 8)) * k


def cut(v, f, c, keep):
    """The part of a mesh whose vertices all satisfy keep."""
    f = f[keep[f].all(1)]
    used, f = np.unique(f, return_inverse=True)
    return v[used], f.reshape(-1, 3), c[used]


def along(v, a, b, front):
    """Puts a piece on the y axis, a at 0 and b at 1; front is turned to +z."""
    y = b - a
    length = np.linalg.norm(y)
    y = y / length
    w = front - y * (front @ y)
    w /= np.linalg.norm(w)
    return (v - a) @ np.array([np.cross(y, w), y, w]).T / length


class Spider:
    soft = True
    HEAD, JAW, BELLY = 0, 1, 2      # then 3 + leg * 3 + (thigh, shin, claw)

    def __init__(self):
        rng = np.random.default_rng(11)
        pile = Pile()
        v, f, c = z.load_glb(os.path.join(SRC, "body.glb"))
        f = f[visible(v, f)]
        v = v - (v.min(0) + v.max(0)) / 2
        c = stain(flesh(calm(c, f, 2), 0.66, 1.06), v, 0.55, 4)
        v = calm(v, f, 1)
        extra = [(v, f, c)] + self.face(v, f, rng)
        v, f, c = [np.concatenate([e[0] for e in extra]), None, np.concatenate([e[2] for e in extra])]
        n, faces = 0, []
        for e in extra:
            faces.append(e[1] + n)
            n += len(e[0])
        f = np.concatenate(faces)
        # how much the jaw and the abdomen move each vertex; a tooth or an eye as a whole goes by its root
        key = np.concatenate([extra[0][0]] + [np.tile(e[0][:7].mean(0), (len(e[0]), 1)) for e in extra[1:]])
        self.jaw = smooth(key[:, 2], 0.18, 0.31) * smooth(key[:, 1], 0.02, -0.06)
        self.belly = 1 - smooth(key[:, 2], -0.14, -0.01)
        self.body = v * BODY
        pile.add(v, f, c, np.where(self.jaw > 0.5, self.JAW, np.where(self.belly > 0.5, self.BELLY, self.HEAD)))
        v, f, c = z.load_glb(os.path.join(SRC, "leg.glb"))
        f = f[visible(v, f)]
        c = stain(flesh(calm(c, f, 5), 0.74, 0.62), v, 0.8, 6)
        v = calm(v, f, 3)
        hip, knee, ankle, tip = (np.array(q) for q in ((0, -0.13, -0.40), (0, 0.41, 0.05), (0.37, -0.03, 0.38), (0.34, -0.5, 0.40)))
        x, y, d = v.T
        shin = (x > 0.005) & (d > 0.065 - (y - 0.41) * 0.1)
        parts = [(hip, knee, (np.abs(x) < 0.105) & (d < 0.12), (0, 1.0, 0)),
                 ((knee + (0.03, 0, 0.04)), ankle, shin & (y > -0.07), (0.4, 0.3, 0.4)),
                 (ankle, tip, shin & (y < 0.0) & (d > 0.28), (1.0, 0, 0.6))]
        self.parts = []
        for k, (a, b, keep, front) in enumerate(parts):
            pv, pf, pc = cut(v, f, c, keep)
            self.parts.append(along(pv, a, b, np.array(front, float)))
            for leg in range(8):
                shade = 0.93 + 0.05 * ((leg * 5) % 4)
                pile.add(pv, pf, pc * shade, 3 + leg * 3 + k)
        self.v, self.f = np.concatenate(pile.v), np.concatenate(pile.f)
        self.part = np.concatenate(pile.p)
        self.scatter(np.concatenate(pile.c))

    def scatter(self, c):
        """The surface points that get drawn (make_zombies.render), evenly spread at true size."""
        rng = np.random.default_rng(7)
        t = self.posed(Pose())[self.f]
        area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
        self.tri = rng.choice(len(self.f), z.POINTS, p=area / area.sum())
        u = rng.random((z.POINTS, 2))
        u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
        self.bary = np.c_[1 - u.sum(1), u]
        self.col = (c[self.f[self.tri]] * self.bary[..., None]).sum(1)

    def face(self, v, f, rng):
        """Teeth all over the head, the eyes between them, and a dark throat."""
        n = np.zeros_like(v)
        t = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
        for k in range(3):
            np.add.at(n, f[:, k], t)
        n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
        out = [ball((0, -0.01, 0.10), (0.17, 0.13, 0.06), (34, 5, 5))]
        eyes = []
        for x, d, r in EYES:
            near = (np.abs(v[:, 0] - x) < 0.02) & (np.abs(v[:, 2] - d) < 0.02)
            y = v[near, 1].max() if near.any() else 0.2
            eyes.append(np.array((x, y + r * 0.25, d)))
            out.append(ball(eyes[-1], r, (20, 14, 16), (235, 225, 215)))
        # the two big sockets: one blind and milky, one black
        for s, r, colour in ((1, 0.056, (188, 184, 168)), (-1, 0.052, (24, 14, 16))):
            at = np.array((0.185 * s, 0.135, 0.335))
            eyes.append(at)
            out.append(ball(at, r, colour, (245, 240, 230)))
        # outside of the head: where a line from well inside it leaves the mesh last
        mid = np.array((0, 0.0, 0.12))
        way = v - mid
        far = np.linalg.norm(way, axis=1)
        way = way / far[:, None]
        cell = np.round(way * 24).astype(int) @ (1, 100, 10000)
        order = np.argsort(far)
        top = dict(zip(cell[order], far[order]))
        outer = far > np.array([top[k] for k in cell]) - 0.03
        ok = np.nonzero(outer & ((n * way).sum(1) > 0.2) & (v[:, 2] > 0.13))[0]
        ok = ok[rng.permutation(len(ok))]
        # thickest round the mouth, thinner toward the back of the head
        want = (0.2 + 0.8 * smooth(v[ok, 2], 0.14, 0.36)) * (0.12 + 0.88 * smooth(v[ok, 1], -0.2, -0.02))
        ok = ok[rng.random(len(ok)) < want]
        roots = []
        for i in ok:
            q = v[i]
            if len(roots) >= TOOTH:
                break
            if any(np.linalg.norm(q - e) < 0.058 for e in eyes) or any(np.linalg.norm(q - r) < 0.026 for r in roots):
                continue
            roots.append(q)
            big = rng.random() ** 2.2
            way_out = n[i] * 0.8 + way[i] * 0.5 + (0, -0.10, 0.45) + rng.normal(size=3) * 0.28
            out.append(cone(q, way_out, 0.045 + 0.085 * big, 0.0085 + 0.0095 * big, rng))
        return out

    # ------------------------------------------------------------ a pose

    def posed(self, o):
        """The vertices in a pose, in the renderer's units."""
        v = self.body.copy()
        hinge, waist = np.array((0, -0.01, 0.21)) * BODY, np.array((0, 0.0, -0.07)) * BODY
        j = (v - hinge) @ turn(-o.close, 0, 0).T + hinge
        v += self.jaw[:, None] * (j - v)
        b = (v - waist) * (1 + o.swell * np.array((1, 1, 0.6))) @ turn(*(np.array(TWIST) + o.belly)).T + waist
        v += self.belly[:, None] * (b - v)
        r, at = turn(*o.turn), np.array((0, STAND, 0)) + o.move
        out = [v @ r.T + at]
        for k, part in enumerate(self.parts):
            for leg in range(8):
                a, b, side = o.bones(leg, r, at)[k]
                y = b - a
                long = np.linalg.norm(y)
                y /= long
                w = side - y * (side @ y)
                w /= np.linalg.norm(w)
                thick = (THIGH, SHIN, CLAW)[k] * o.size(leg) * (0.95, 1.0, 1.35)[k]
                p = part * (thick, long, thick)
                if k == 0:                                  # slimmer at the knee than the drawn leg, fat at the hip
                    p[:, [0, 2]] *= (1.12 - 0.2 * np.clip(part[:, 1:2], 0, 1))
                # x axis mirrored for the right side
                m = np.array([np.cross(y, w) * (1 if leg < 4 else -1), y, w])
                out.append(p @ m + a)
        out = np.concatenate(self.order(out))
        if o.root is not None:                              # the whole animal turned over, resting on the floor
            out = (out - (0, STAND, 0)) @ turn(*o.root).T
            out[:, 1] -= np.percentile(out[:len(self.body), 1], 0.3) - o.lift    # the floor hides what is under it
        return out / UNIT

    @staticmethod
    def order(out):
        return out                                          # body, then thighs, shins, claws: as piled up


class Pose:
    """move / turn: the body; close: the jaw shut by so many degrees; belly, swell: the abdomen; feet: {leg: (dx, dy,
    dz)} from where the foot stands, air = the claws' tips at these places instead (in the body's space when
    loose); root: the whole animal turned. Legs 0-3 left side front to back, 4-7 right."""

    def __init__(self, move=(0, 0, 0), turn=(0, 0, 0), close=10, belly=(0, 0, 0), swell=0.0, feet=None, at=None, root=None,
                 loose=False, lift=0.0):
        self.move, self.turn, self.close, self.belly, self.swell = np.array(move, float), turn, close, np.array(belly, float), swell
        self.lift = lift            # root: the body's height over the floor
        self.feet, self.at, self.root, self.loose = feet or {}, at or {}, root, loose

    @staticmethod
    def size(leg):
        return SIZE[1 if leg < 4 else -1][leg % 4]

    @staticmethod
    def stand(leg):
        s = 1 if leg < 4 else -1
        x, d = FEET[leg % 4]
        g = Pose.size(leg)
        return np.array((x * s * g, 0, d * g), float)

    def bones(self, leg, r, at):
        """(start, end, which way its back faces) of the thigh, shin and claw."""
        s, g = 1 if leg < 4 else -1, self.size(leg)
        h = np.array(HIPS[leg % 4], float) * (s, 1, 1)
        hip = h @ r.T + at
        tip = np.array(self.at[leg], float) if leg in self.at else self.stand(leg) + self.feet.get(leg, (0, 0, 0))
        if self.loose:
            tip = (tip - (0, STAND, 0)) @ r.T + at
        flat = tip - hip
        up = r @ np.array((0, 1.0, 0)) if self.loose else np.array((0, 1.0, 0))
        flat = flat - up * (flat @ up)
        if np.linalg.norm(flat) < 6:                        # right over the hip: lean the way the leg points
            flat = r @ (np.array(FEET[leg % 4] + (0,), float)[[0, 2, 1]] * (s, 1, 1))
        flat = flat / np.linalg.norm(flat)
        high = np.clip((tip - hip) @ up / 40, -1, 1)        # raised claws point up, standing ones down
        c = -up * (0.94 - 0.5 * max(0, high + 0.2)) + flat * (0.16 + 0.9 * max(0, high + 0.3))
        ankle = tip - c / np.linalg.norm(c) * CLAW * g
        a, b = THIGH * g, SHIN * g
        d = ankle - hip
        long = np.linalg.norm(d)
        if long > (a + b) * 0.985:                          # out of reach: the claw comes closer
            ankle = hip + d / long * (a + b) * 0.985
            tip = ankle + c / np.linalg.norm(c) * CLAW * g
            long = (a + b) * 0.985
        d = (ankle - hip) / long
        n = up + flat * 0.8                                 # knees up and outward
        n = n - d * (n @ d)
        n /= np.linalg.norm(n)
        q = np.clip((a * a + long * long - b * b) / (2 * a * long), -1, 1)
        knee = hip + (d * q + n * math.sqrt(1 - q * q)) * a
        return (hip, knee, up + flat * 0.01), (knee, ankle, up + flat), (ankle, tip, flat)


# ---------------------------------------------------------------- the animations

def sin(p, at=0.0):
    return math.sin(2 * math.pi * (p + at))


def idle(p):
    """Breathes, the belly throbs, the jaw works, a front claw taps."""
    tap = max(0, sin(p, 0.1)) * 7
    return Pose((0.8 * sin(p), 1.6 * sin(p, 0.2), 0), (2 * sin(p), 2 * sin(p, 0.3), 3 * sin(p, 0.1)), 14 + 8 * sin(2 * p),
                (3 * sin(p, 0.4), 4 * sin(p, 0.1), 5 * sin(p, 0.2)), 0.03 + 0.04 * sin(p, 0.5), {0: (0, tap, 2), 5: (0, max(0, sin(p, 0.6)) * 4, 0)})


def walk(p):
    """Four legs step while the other four carry it."""
    feet = {}
    for leg in range(8):
        q = (p + 0.5 * ((leg % 4 + leg // 4) % 2) + 0.06 * (leg % 4)) % 1
        if q < 0.5:
            t = q / 0.5
            feet[leg] = (0, 10 * math.sin(math.pi * t), -10 + 20 * smooth(t, 0, 1))
        else:
            feet[leg] = (0, 0, 10 - 40 * (q - 0.5))
    return Pose((1.8 * sin(p), 1.5 * sin(2 * p, 0.1), 0), (2.5 * sin(2 * p), 4 * sin(p), 5 * sin(p, 0.2)), 13 + 9 * sin(2 * p, 0.3),
                (4 * sin(2 * p, 0.3), -7 * sin(p), 8 * sin(p, 0.45)), 0.03 * sin(2 * p), feet)


def bite(k):
    """Rears up with the front claws high, throws itself on the prey, snaps shut."""
    raised = [8, 34, 12, 0, 0][k]
    up = {leg: ((4, 6, 2)[i] * (1 if leg < 4 else -1) * (k < 3), raised * (1.0, 1.15, 0.35)[i], (2, 0, 18, 14, 4)[k] * (1, 1, 0.5)[i])
          for leg, i in ((0, 0), (4, 1), (5, 2))}
    return Pose([(0, 0, -5), (0, 7, -8), (0, 3, 12), (0, -5, 15), (0, -1, 4)][k], [(-8, 4, 3), (-27, 6, 6), (4, -3, -5), (13, -6, -8), (3, 0, 0)][k],
                [8, 0, -8, 26, 18][k], [(6, 0, 0), (16, 4, 6), (-12, 0, -6), (-18, -6, -10), (-4, 0, 0)][k], [0.03, 0.08, 0, -0.04, 0][k], up)


def spit(k):
    """The belly swells, shrinks, and the throat throws it out."""
    f = [(0, 0, 0), (0, 4, -2), (0, 2, 6), (0, 0, 2)][k]
    return Pose([(0, -4, -4), (0, -6, -9), (0, 3, 6), (0, 1, 2)][k], [(6, 0, 4), (12, -3, 8), (-15, 2, -4), (-6, 0, 0)][k], [22, 28, -10, 4][k],
                [(8, 0, 0), (20, 6, 10), (-14, -4, -8), (-5, 0, 0)][k], [0.10, 0.22, -0.10, -0.03][k], {0: f, 4: f})


def pain():
    return Pose((-4, -5, -8), (-18, -20, 16), -6, (18, 16, -22), 0.06,
                {0: (4, 22, -6), 4: (-6, 9, -10), 1: (5, 0, -4), 6: (-6, 12, 0), 3: (4, 0, -4)})


CURL = [(7, -7, 17), (10, -10, 6), (10, -11, -2), (7, -9, -10)]     # the feet of a dead one, from the body's middle


def death(k):
    """Staggers, tips over on its back; the legs kick, then curl in."""
    if k < 2:
        o = pain() if k == 0 else Pose((5, -3, -4), (-24, 14, -24), -8, (20, -14, 20), 0.05, {0: (0, 34, -8), 1: (2, 22, 0), 4: (0, 12, -4), 2: (0, 14, 0)})
        return o
    t = [0.0, 0.25, 0.75, 0.86, 0.9][k - 2]
    roll = [-62, -128, -176, -184, -178][k - 2]
    at = {}
    for leg in range(8):
        s = 1 if leg < 4 else -1
        c = np.array(CURL[leg % 4], float) * (s, 1, 1) + (0, STAND - 9, 0)
        q = np.clip(t + 0.12 * ((leg * 3) % 4 - 1.5) * (t < 1), 0, 1)
        kick = np.array((6 * s, 8 * ((leg * 5) % 3 - 1), 5 * ((leg * 7) % 3 - 1))) * (1 - q)
        at[leg] = Pose.stand(leg) * 0.85 * (1 - q) + c * q + kick
    return Pose((0, 0, 0), (0, 0, 0), [-6, -8, -2, 4, 2][k - 2], [(10, -6, 10), (4, 0, 14), (0, 4, 6), (0, 4, 2), (0, 4, 0)][k - 2],
                [0.04, 0, -0.06, -0.12, -0.14][k - 2], at=at, root=(0, [14, 22, 26, 26, 26][k - 2], roll), loose=True, lift=[9, 3, 0, 1.5, 0][k - 2])


def rise():
    """Claws feel their way out of the hole, hook into its edge, haul the body up, then step outward one after another."""
    def near(leg, f, y=0.0):
        f = f * 1.2 if 0.4 < f < 0.7 else f
        p = Pose.stand(leg) * f
        return p[0], y, p[2]
    sunk = [-64, -56, -50, -44, -34, -20, -8, 2, 4, 0]
    # per frame: how far out each leg stands (None = still down there, (f, height) = in the air)
    n = None
    steps = [[(.16, 13), n, n, n, n, n, n, n],
             [(.24, 27), n, n, n, (.14, 15), n, n, n],
             [.46, (.14, 16), n, n, (.26, 30), n, n, n],
             [.46, (.3, 25), n, n, .47, (.2, 20), n, (.2, 11)],
             [.46, .42, (.2, 15), (.25, 18), .47, (.4, 24), (.2, 12), (.3, 20)],
             [.46, .42, .42, .44, .47, .43, .42, .44],
             [(.7, 12), .42, .42, .5, .47, .43, .5, .44],
             [.9, (.7, 10), .5, .6, (.75, 14), .5, (.7, 10), .6],
             [.95, .9, (.8, 9), .8, .95, (.8, 9), .9, (.85, 8)],
             [1, 1, 1, (1, 4), 1, 1, 1, 1]]
    out = []
    for k, s in enumerate(steps):
        at = {}
        for leg, q in enumerate(s):
            at[leg] = near(leg, 0.12, -30) if q is None else near(leg, *q) if isinstance(q, tuple) else near(leg, q)
        out.append(Pose((0, sunk[k], -3 if k < 8 else 0), (-34 + 4 * k if k < 8 else -2, [0, 6, -8, 8, -6, 6, -5, 3, 0, 0][k], [0, 5, -6, 9, -8, 6, -5, 4, 2, 0][k]),
                        [10, 10, 10, 8, -4, -8, -6, 2, 18, 12][k], (-8, 0, 0), 0.04, at=at))
    return out


# ---------------------------------------------------------------- the spit

class Gob:
    """A clot of blood and broken teeth; burst = 0 in flight .. 1 gone."""

    def __init__(self, spin, burst):
        rng = np.random.default_rng(5)
        pile = Pile()
        for k in range(34):
            way = rng.normal(size=3)
            way /= np.linalg.norm(way)
            r = rng.uniform(0.9, 2.6) * (1 - 0.7 * burst)
            pile.add(*ball(way * (2.4 + burst * rng.uniform(5, 19)) * (1, 1, 1), r, z.BLOOD[rng.integers(0, 5)] * 1.2, (205, 70, 56)), k)
        for k in range(9):
            way = rng.normal(size=3)
            way /= np.linalg.norm(way)
            v, f, c = cone(np.zeros(3), way, rng.uniform(4.0, 6.0), 0.9, rng)
            pile.add(v + way * (2.0 + burst * rng.uniform(6, 22)), f, c * 1.1, k)
        self.v = np.concatenate(pile.v) @ turn(0, 0, spin).T
        self.v[:, 1] += 30
        self.v /= UNIT
        self.f, c = np.concatenate(pile.f), np.concatenate(pile.c)
        self.tri = rng.integers(0, len(self.f), 300000)
        u = rng.random((300000, 2))
        u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
        self.bary = np.c_[1 - u.sum(1), u]
        self.col = (c[self.f[self.tri]] * self.bary[..., None]).sum(1)


def speckle(rgb, cover):
    solid = cover >= 0.4
    return seated.paint(rgb, solid, np.zeros(solid.shape, int), z.tone) * solid[..., None], solid


def save_middle(name, img, solid, colours):
    """Like make_zombies.save, the grab point in the gob's middle (30 units up the canvas)."""
    line = z.HIGH - 1 - round(30 / UNIT * z.PX_Y)
    keep = z.write_png

    def write(path, px, alpha, grab):
        keep(path, px, alpha=alpha, grab=(grab[0], line - int(np.nonzero(solid)[0].min())))
    z.write_png = write
    z.save(name, img, solid, colours)
    z.write_png = keep


# ----------------------------------------------------------------

def build(sheet=None):
    body, pics = Spider(), []
    alive = ([idle(k / 6) for k in range(6)] + [walk(k / 8) for k in range(8)] + [bite(k) for k in range(5)]
             + [spit(k) for k in range(4)] + [pain()])
    for n, o in enumerate(alive):
        v = body.posed(o)
        for rot in range(8):
            if not sheet or rot in (0, 1, 2, 4):
                pics.append(("SVQA%s%d" % (chr(65 + n), rot + 1),) + z.finish(*z.render(body, v, -45 * rot)))
    for n in range(7):
        pics.append(("SVQX%s0" % chr(65 + n),) + z.finish(*z.render(body, body.posed(death(n)), 0)))
    part = np.where(body.part < 3, body.part, np.where((body.part - 3) % 3 == 0, body.part, (body.part - 3) // 3 * 3 + 4))
    for n, (img, solid, t) in enumerate(z.burst(body, body.posed(pain()), part, 23)):
        pics.append(("SVQX%s0" % chr(72 + n),) + z.heap(img, solid, "pile_b", t, 90 + n))
    out = [("SVQR%s0" % chr(65 + n),) + z.finish(*z.render(body, body.posed(o), 0)) for n, o in enumerate(rise())]
    gobs = []
    for n, (spin, burst) in enumerate(((0, 0), (100, 0.04), (20, 0.25), (20, 0.5), (20, 0.75), (20, 0.95))):
        g = Gob(spin, burst)
        gobs.append(("SVQS%s0" % chr(65 + n),) + speckle(*z.render(g, g.v, 0)))
    if sheet:
        contact([p for p in pics if p[0][:4] == "SVQA"], os.path.join(sheet, "spider_alive.png"), 8)
        return contact([p for p in pics if p[0][:4] != "SVQA"] + [("", np.zeros_like(pics[0][1]), np.zeros_like(pics[0][2]))]
                       + out + gobs, os.path.join(sheet, "spider_rest.png"), 8)
    rng = np.random.default_rng(3)
    some = np.concatenate([i[s][rng.integers(0, s.sum(), 400)] for _, i, s in pics])
    colours = seated.palette(some, 48)
    for name, img, solid in pics + out:
        z.save(name, img, solid, colours)
    for name, img, solid in gobs:
        save_middle(name, img, solid, colours)
    print("spider: %d sprites" % (len(pics) + len(out) + len(gobs)))


def contact(pics, path, cols):
    h, w = 170, 320
    out = np.full((-(-len(pics) // cols) * h, cols * w, 3), 96.0)
    for k, (_, img, s) in enumerate(pics):
        c = img.shape[1] // 2
        a, m = img[-h:, c - w // 2:c + w // 2], s[-h:, c - w // 2:c + w // 2]
        y, x = k // cols * h, k % cols * w
        out[y:y + h, x:x + w][m] = a[m]
        out[y + h - 1, x:x + w] = 60
    write_png(path, np.clip(out, 0, 255).astype(int).tolist())
    print(path, len(pics))


if __name__ == "__main__":
    build(sys.argv[2] if sys.argv[1:2] == ["--sheet"] else None)
