"""The mutant bear's sprites: a huge dead bear, mostly bald, its head a bare skull. It bites, claws, rears up and slams, and
opens its jaws for the tentacles (those are models: tools/props/props_exact.py bear_tentacle).

Run from anywhere:  python tools/make/make_bear.py                  (numpy + scipy, a few minutes)
                    python tools/make/make_bear.py --sheet DIR [frames ...]   rough contact sheets only, no sprites
                    python tools/make/make_bear.py --concept        the source picture and mesh again (ComfyUI's Python)

Source (git-ignored): references/bear/models/bear.glb, a mesh with a colour per vertex made in the local ComfyUI
(tools/comfy.py): Z-Image Turbo drew references/bear/concept/b_11.png from CONCEPT alone (seed CONCEPT_SEED, 1280 x 1024),
BiRefNet cut it out onto a black square (bear_in.png), TRELLIS.2 made the mesh (figure=True, dense 1600000: fewer and the skull loses its eye sockets). The look follows
references/bear.jpg (a reference only, never a source).

The mesh stands side on, head toward +x, y up, its left side toward -z, about 1 long. As make_hound.py: turned to the
renderer's space, skinned to a four-legged skeleton (JOINTS, in the mesh's space), posed, drawn with make_zombies.

Writes sprites/bear/ (frame letters and timing: zscript/survival/actors/enemies/bear.zs):
  SVBE  A-D idle, E-L walk, M-T run, U pain: 8 rotations
  SVBA  A-D bite, E-I claws (right paw back, across, between, left paw back, across), J-O slam (gathers, rears, upright, comes
        down, hits, gets up), P-T tentacles (head back, jaws wide, held x 2, shut): 8 rotations
  SVBV  A-G death (falls on its side), H-O torn apart: one image, side on

Poses: degrees per bone in its parent's frame, (x, y, z): +x swings a leg back / bends the neck and head down / opens the
jaw; y turns to its left; z leans to a side. Legs: s = 1 its left, -1 its right. "move": the hips, map units; "lift": off the floor.
"""
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
import import_seated_marine as seated  # noqa: E402
import make_zombies as z  # noqa: E402
import props3d  # noqa: E402
from sprite_dirs import ROOT  # noqa: E402

HALF, GIB_HALF = 190, 250   # torn apart its pieces fly wider
z.HALF, z.HIGH, z.POINTS = HALF, 340, 3000000        # the canvas (upright it is twice as tall), and enough points to cover it
FOLDER = os.path.join(ROOT, "references", "bear")
SRC = os.path.join(FOLDER, "models", "bear.glb")
CONCEPT = ("A full body 3D render of an original monstrous undead mutated bear standing still on all four legs, seen from its left side, "
           "the camera turned only slightly toward its front, the whole long body in frame. Enormous and heavy, a long barrel body, a big humped "
           "shoulder, thick powerful legs, big clawed paws. Its head is carried low in front of its shoulders on a thick neck: a bare weathered "
           "bone bear skull, the skin rotted away, dark empty eye sockets, a hollow nose hole, long yellowed fangs, the lower jaw hanging wide "
           "open. Most of its body is hairless: pale grey-beige dead wrinkled elephant-like skin over the shoulders, back, flanks and hips, "
           "smeared with dark red blood and with raw wounds. Only sparse patches of long stringy black fur hang from its throat, belly and "
           "lower legs. No tail. Its four legs straight and apart, all four paws flat on the ground, clear gaps between all the legs. "
           "Plain flat grey studio background, soft even light, sharp focus, highly detailed.")
CONCEPT_SEED = 11
SHOULDER = 68.0             # map units from the floor to the top of its hump, as drawn
MESH_SHOULDER = 0.685       # the same in the mesh
SCALE = SHOULDER / MESH_SHOULDER / z.HEIGHT      # mesh units -> renderer units (z.HEIGHT map units each)
COLOURS = 48
GREY = 0.6                  # its brown hide this much toward grey (not the blood and the gullet)
MATT = 105                  # its hide's highlights are pressed down above this brightness
BLOODY = 7                  # percent of it smeared with blood
WORKERS = 6                 # poses drawn at once
QUICK = 2, 700000           # contact sheets: make_zombies' SUPER and POINTS

# joints in the mesh's space (x forward, y up, z its right; legs: the left one, -z); TIPS: where each bone ends
JOINTS = {"pelvis": (-0.30, 0.10, 0), "spine": (-0.12, 0.11, 0), "chest": (0.05, 0.12, 0), "neck": (0.20, 0.14, 0),
          "head": (0.34, 0.14, 0), "jaw": (0.375, 0.09, 0),
          "thigh": (-0.33, 0.02, -0.11), "shin": (-0.29, -0.13, -0.14), "hock": (-0.41, -0.27, -0.14),
          "upper": (0.09, 0.04, -0.12), "fore": (0.06, -0.12, -0.14), "paw": (0.11, -0.29, -0.14)}
TIPS = {"pelvis": "spine", "spine": "chest", "chest": "neck", "neck": "head", "head": (0.49, 0.14, 0), "jaw": (0.48, 0.03, 0),
        "thigh": "shin", "shin": "hock", "hock": (-0.31, -0.33, -0.14),
        "upper": "fore", "fore": "paw", "paw": (0.20, -0.33, -0.14)}
RADIUS = {"pelvis": 0.17, "spine": 0.16, "chest": 0.17, "neck": 0.13, "head": 0.09, "jaw": 0.04,
          "thigh": 0.10, "shin": 0.07, "hock": 0.05, "upper": 0.09, "fore": 0.07, "paw": 0.05}
PARENT = {"pelvis": None, "spine": "pelvis", "chest": "spine", "neck": "chest", "head": "neck", "jaw": "head",
          "thigh": "pelvis", "shin": "thigh", "hock": "shin", "upper": "chest", "fore": "upper", "paw": "fore"}
MIDDLE = ("pelvis", "spine", "chest", "neck", "head", "jaw")
LEGS = ("thigh", "shin", "hock", "upper", "fore", "paw")
BONES = [(b, 0) for b in MIDDLE] + [(b, s) for s in (1, -1) for b in LEGS]
STIFF = 5.0
BELLY = -0.10               # legs only below this ... (mesh y)
LEG_ROOT = 0.06             # ... except up to here near their own hip / shoulder
SKULL = 0.35                # in front of this (mesh x) only the head and the jaw
JAW_LINE = (0.36, 0.10, -0.32)   # the jaw: x > a and y < b + c * (x - a), in the head
SHUT = -14                  # the mesh's jaws hang open: the turn that all but shuts them


def outside(v, f):
    """Only the faces seen from outside: the raw mesh has an inner wall, which showed through between the points. Worked
    out once, kept beside the mesh."""
    kept = SRC[:-4] + "_outside.npy"
    if not os.path.exists(kept) or os.path.getmtime(kept) < os.path.getmtime(SRC):
        np.save(kept, props3d.outer_skin(v, f))
    keep = np.load(kept)
    return f[keep] if keep.dtype == bool or keep.ndim == 1 else keep


def coloured(col, p):
    """The surface points' colours, finished: dead grey hide, pale bone, smears of blood. p: where they are (mesh)."""
    lum, (r, g, b) = col.mean(1, keepdims=True), col.T
    red = (r - g - 2 * np.clip(g - b, 0, None))[:, None]        # blood and gullet, not orange fur
    hide = lum + (col - lum) * (1 - GREY * np.clip(1.6 - red / 45, 0, 1))
    hide *= np.where(lum > MATT, (MATT + (lum - MATT) * 0.4) / np.maximum(lum, 1), 1)
    skull = (np.clip((p[:, 0] - 0.33) / 0.03, 0, 1) * (np.abs(red[:, 0]) < 30))[:, None]
    bone = np.clip((lum - 60) * 1.35 + 60, 0, 235) * (1.05, 0.98, 0.84)
    out = hide * (1 - skull) + bone * skull
    rng = np.random.default_rng(5)
    q = (p + 0.6) * (26, 26, 26)
    n = ndimage.map_coordinates(ndimage.gaussian_filter(rng.random((34, 34, 34)), 1.0), q.T, order=1, mode="nearest")
    fine = ndimage.map_coordinates(rng.random((160, 160, 160)), (q * 4.7).T, order=1, mode="wrap")
    wet = np.clip((n - np.percentile(n, 100 - BLOODY) + 0.09 * (fine - 0.5)) / 0.05, 0, 0.72)[:, None]
    return out * (1 - wet) + z.BLOOD[2] * (0.45 + out.mean(1, keepdims=True) / 200) * wet


def to_render(p):
    """Mesh space -> the renderer's (x its left, y up, z forward)."""
    p = np.asarray(p, float)
    return np.stack([-p[..., 2], p[..., 1], p[..., 0]], -1) * SCALE


def joint(table, b):
    p = table[b[0]]
    if isinstance(p, str):
        p = JOINTS[p]
    x, y, w = p
    return np.array((x, y, w * b[1] if b[1] else w), float)       # the right side: mirrored


class Bear:
    soft = True

    def __init__(self):
        v, f, col = z.load_glb(SRC)
        f = outside(v, f)
        self.mesh = v
        self.v, self.f = to_render(v), f
        self.w = self.weights(v)
        self.j = {b: to_render(joint(JOINTS, b)) for b in BONES}
        rng = np.random.default_rng(7)
        t = self.v[f]
        area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
        self.tri = rng.choice(len(f), z.POINTS, p=area / area.sum())
        u = rng.random((z.POINTS, 2))
        u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
        self.bary = np.c_[1 - u.sum(1), u]
        self.col = (col[f[self.tri]] * self.bary[..., None]).sum(1)
        self.col = coloured(self.col, (v[f[self.tri]] * self.bary[..., None]).sum(1))
        self.part = self.w.argmax(1)
        rest = self.posed({})
        self.mid = rest[:, [0, 2]].mean(0)                  # the actor's spot: the body's middle, kept for every frame

    def weights(self, v):
        d = np.full((len(v), len(BONES)), 99.0)
        x, y, w = v.T
        for k, b in enumerate(BONES):
            p, q = joint(JOINTS, b), joint(TIPS, b)
            t = np.clip(((v - p) @ (q - p)) / ((q - p) @ (q - p)), 0, 1)
            d[:, k] = np.linalg.norm(v - p - t[:, None] * (q - p), axis=1) / RADIUS[b[0]]
            if b[1]:
                side = w * -b[1]                            # > 0 on its own side
                d[side < -0.01, k] = 99
                near = np.abs(x - p[0]) < 0.13
                d[:, k] += np.clip(y - np.where(near, LEG_ROOT, BELLY), 0, 1) * 80
            else:
                d[:, k] += np.clip(BELLY - 0.06 - y, 0, 1) * 80     # the body never takes the legs
            if b[0] not in ("head", "jaw"):
                d[:, k] += np.clip(x - SKULL, 0, 1) * 80
        jaw = (x > JAW_LINE[0]) & (y < JAW_LINE[1] + JAW_LINE[2] * (x - JAW_LINE[0])) & (np.abs(w) < 0.12)
        d[jaw, BONES.index(("jaw", 0))] = 0
        d[~jaw, BONES.index(("jaw", 0))] = 99
        e = np.exp(-(d - d.min(1, keepdims=True)) * STIFF)
        return e / e.sum(1, keepdims=True)

    def mats(self, pose):
        out = {}
        for b in BONES:
            par = PARENT[b[0]]
            r = z.turn(*pose.get(b, (0, 0, 0)))
            if par is None:
                out[b] = (r, self.j[b] + np.array(pose.get("move", (0, 0, 0)), float) * (1 / z.HEIGHT))
            else:
                pb = (par, 0 if par in MIDDLE else b[1])
                pr, pt = out[pb]
                out[b] = (pr @ r, pr @ (self.j[b] - self.j[pb]) + pt)
        return out

    def posed(self, pose, floor=True):
        m = self.mats(pose)
        out = np.zeros_like(self.v)
        for k, b in enumerate(BONES):
            r, t = m[b]
            out += self.w[:, k:k + 1] * ((self.v - self.j[b]) @ r.T + t)
        if "root" in pose:                                  # the whole animal turned about its middle
            c = out.mean(0)
            out = (out - c) @ z.turn(*pose["root"]).T + c
        if floor:
            out[:, 1] -= np.percentile(out[:, 1], 0.02)
        out[:, 1] += pose.get("lift", 0) / z.HEIGHT
        if hasattr(self, "mid"):
            out[:, [0, 2]] -= self.mid
        return out


# ---------------------------------------------------------------- the animations

def sin(p, at=0.0):
    return math.sin(2 * math.pi * (p + at))


def leg(pose, kind, s, a, b=0.0, c=0.0, out=0.0):
    """A leg's three bones: front (upper, fore, paw) or hind (thigh, shin, hock); out spreads it."""
    names = ("upper", "fore", "paw") if kind == "front" else ("thigh", "shin", "hock")
    pose[names[0], s] = (a, 0, out * s)
    pose[names[1], s] = (b, 0, 0)
    pose[names[2], s] = (c, 0, 0)


def body(pose, back=0.0, neck=0.0, head=0.0, jaw=0.0, yaw=0.0, side=0.0, hips=0.0):
    """back: the spine arching (+ = hunched); neck / head: + = down; jaw: + = open; hips: + = head end down, - = rearing up."""
    pose["pelvis", 0] = (hips, yaw * 0.3, side * 0.5)
    pose["spine", 0] = (-back * 0.5, yaw * 0.3, side * 0.5)
    pose["chest", 0] = (back * 0.5, yaw * 0.4, 0)
    pose["neck", 0] = (neck, yaw * 0.5, 0)
    pose["head", 0] = (head, yaw * 0.5, side * 0.3)
    pose["jaw", 0] = (jaw + SHUT, 0, 0)


def legs(pose, front, hind):
    """The same angles for both legs of a pair, each (a, b, c, out)."""
    for s in (1, -1):
        leg(pose, "front", s, *front)
        leg(pose, "hind", s, *hind)


def idle(p):
    """Head hanging low, breathing heavily, swaying a little."""
    o = {}
    body(o, back=2 * sin(p), neck=14 + 3 * sin(p, 0.1), head=2 * sin(p, 0.3), jaw=9 + 5 * sin(p, 0.2), yaw=5 * sin(p, 0.5))
    legs(o, (1.5 * sin(p), -2 * sin(p), 0, 0), (-1.5 * sin(p), 2 * sin(p), 0, 0))
    return o


def walk(p):
    """A heavy amble, one paw after the other (left hind, left front, right hind, right front), the head swinging low."""
    o = {"lift": 0.6 + 0.6 * sin(2 * p)}
    body(o, back=2 * sin(2 * p), neck=16 + 3 * sin(2 * p, 0.2), head=2, jaw=8, yaw=6 * sin(p), side=4 * sin(p, 0.25))
    for s in (1, -1):
        for kind, at in (("hind", 0.0), ("front", 0.25)):
            q = p - at + (0 if s > 0 else 0.5)
            up = max(0, sin(q, 0.25))                       # in the air while it comes forward
            if kind == "front":
                leg(o, kind, s, -20 * sin(q) - 8 * up, 30 * up, 22 * up)
            else:
                leg(o, kind, s, -20 * sin(q) - 14 * up, 26 * up, -8 * up)
    return o


def run(p):
    """A gallop: the forelegs reach and pull, the hind legs swing up under the body and push; it leaves the ground."""
    o = {"lift": 3.5 + 3.5 * sin(p, 0.1)}
    body(o, back=9 * sin(p, 0.45), neck=12 - 6 * sin(p), head=-6 + 4 * sin(p, 0.3), jaw=20 + 6 * sin(2 * p), hips=-5 * sin(p, 0.1))
    for s in (1, -1):
        q = p + (0.04 if s > 0 else -0.06)
        up = max(0, sin(q, 0.25))
        leg(o, "front", s, -36 * sin(q) - 6 * up, 34 * up, 26 * up)
        q = p + 0.45 + (0.05 if s > 0 else -0.05)
        up = max(0, sin(q, 0.25))
        leg(o, "hind", s, -34 * sin(q) - 12 * up, 28 * up, -10 * up)
    return o


def pain():
    o = {}
    body(o, back=10, neck=-16, head=-14, jaw=30, side=-8, yaw=-18)
    for s in (1, -1):
        leg(o, "front", s, 8 * s, 10, 4)
        leg(o, "hind", s, -10, 8, 4)
    return o


def bite(k):
    """Draws its head back, throws it forward with the jaws wide, snaps them shut and shakes."""
    o = {"move": (0, 0, [-5, 7, 9, 3][k])}
    body(o, back=[8, -4, -4, 2][k], neck=[-6, 2, 14, 12][k], head=[-8, -20, 6, 4][k], jaw=[16, 44, 0, 6][k], yaw=[0, 0, 0, 14][k])
    legs(o, ([14, -14, -18, -6][k], [4, 2, 6, 2][k], 0, 3), ([-8, 14, 16, 6][k], [6, 0, 0, 0][k], 0, 0))
    return o


def claw(k):
    """Two swipes: the right paw lifted out and back, across; the weight comes over; the left paw lifted, across."""
    o = {"move": (0, 0, [-2, 5, 3, -1, 5][k])}
    body(o, back=4, neck=[2, 8, 10, 2, 8][k], head=-6, jaw=[24, 34, 14, 24, 34][k], yaw=[-20, 20, 4, 20, -20][k],
         side=[8, -6, 0, -8, 6][k], hips=[-10, -4, 0, -10, -4][k])
    legs(o, (0, 4, 0, 4), (8, 0, 0, 2))
    s = -1 if k < 2 else 1
    if k in (0, 3):
        leg(o, "front", s, -52, 44, 30, 46)
    elif k in (1, 4):
        leg(o, "front", s, -74, 10, -14, -26)
    return o


def slam(k):
    """Gathers itself, rears up on its hind legs, stands upright with its paws over its head, comes down with all its weight."""
    up = [4, -38, -70, -34, 9, 3][k]
    o = {"move": (0, 0, [-6, 6, 20, 26, 10, 4][k])}
    body(o, back=[12, 0, -10, 4, 8, 4][k], neck=[20, 14, 34, 14, 6, 12][k], head=[4, 6, 18, 2, -10, 0][k],
         jaw=[8, 26, 44, 44, 34, 14][k], hips=up)
    legs(o, [(10, 14, 0, 2), (-14, 44, 34, 8), (-52, 30, 24, 16), (-34, 6, -10, 12), (-34, 34, -12, 16), (-8, 10, 0, 6)][k],
         [(-16, 18, -4, 4), (24, 16, 0, 6), (54, 18, 0, 9), (46, -4, 0, 8), (12, -2, 0, 5), (2, 0, 0, 2)][k])
    return o


def lash(k):
    """Its head goes back, the jaws open wider than they should and stay so, braced, shaking; then shut again."""
    o = {"move": (0, 0, [-4, 2, 0, 0, 0][k])}
    body(o, back=[8, -2, 0, 0, 4][k], neck=[-8, 4, 2, 6, 10][k], head=[-8, -24, -24, -20, 0][k], jaw=[22, 60, 62, 56, 16][k],
         yaw=[0, 0, 5, -5, 0][k])
    legs(o, ([8, -8, -10, -10, 0][k], [6, 8, 10, 10, 0][k], 0, 6), ([-4, 8, 10, 10, 0][k], 0, 0, 3))
    return o


def death(k):
    """Throws its head up, its legs go, it falls over onto its side and lies still."""
    if k == 0:
        return pain()
    t = [0, 0.10, 0.45, 0.82, 1.0, 1.0, 1.0][k]
    o = {"root": (0, 0, -90 * t + [0, 0, 0, 0, 5, -2, 0][k])}
    body(o, back=[0, 4, 6, 6, 8, 8, 8][k], neck=[0, -14, 6, 18, 20, 24, 26][k], head=[0, -14, 0, 8, 8, 10, 10][k],
         jaw=[0, 34, 26, 20, 28, 20, 18][k])
    for s in (1, -1):
        kick = [0, 0, 0, 0, 12, -6, 0][k] * s
        leg(o, "front", s, -22 * t + kick, 34 * t + [0, 30, 20, 0, 0, 0, 0][k], 12 * t, 8 * t * s)
        leg(o, "hind", s, 14 * t - kick - [0, 20, 10, 0, 0, 0, 0][k], 10 * t + [0, 22, 10, 0, 0, 0, 0][k], 0, 8 * t * s)
    return o


ALIVE = [idle(k / 4) for k in range(4)] + [walk(k / 8) for k in range(8)] + [run(k / 8) for k in range(8)] + [pain()]
ATTACKS = [bite(k) for k in range(4)] + [claw(k) for k in range(5)] + [slam(k) for k in range(6)] + [lash(k) for k in range(5)]
DEATH = 7


# ---------------------------------------------------------------- drawing

def _start(quick):
    global BEAR
    if quick:
        z.SUPER, z.POINTS = QUICK
    BEAR = Bear()


def _draw(job):
    """One pose from the sides asked for: [(sprite name, image, solid)]."""
    name, pose, rots = job
    if pose is None:                                        # torn apart, side on like the death
        z.HALF = GIB_HALF
        start = BEAR.posed(pain()) @ z.turn(0, -90, 0).T
        group = {"pelvis": 0, "spine": 0, "chest": 1, "neck": 2, "head": 2, "jaw": 2, "thigh": 4, "shin": 5, "hock": 5,
                 "upper": 6, "fore": 7, "paw": 7}
        part = np.array([group[BONES[k][0]] * 3 + BONES[k][1] + 1 for k in BEAR.part])
        return [("%s%s0" % (name, chr(65 + DEATH + n)),) + z.heap(img, solid, "pile_a", t, 140 + n)
                for n, (img, solid, t) in enumerate(z.burst(BEAR, start, part, 71))]
    z.HALF = HALF
    v = BEAR.posed(pose)
    if rots is None:
        return [(name + "0",) + z.finish(*z.render(BEAR, v, -90))]
    points = z.surface(BEAR, v)
    return [("%s%d" % (name, r + 1),) + z.finish(*z.render(BEAR, v, -45 * r, points=points)) for r in rots]


def build(sheet=None, only=()):
    """sheet: only contact sheets there, drawn roughly; only: of these frames (SVBAJ ...; SVBV = torn apart)."""
    rots = (0, 1, 2, 4) if sheet else range(8)
    jobs = [("SVBV", None, None)] + [("SVBE" + chr(65 + n), p, rots) for n, p in enumerate(ALIVE)]
    jobs += [("SVBA" + chr(65 + n), p, rots) for n, p in enumerate(ATTACKS)]
    jobs += [("SVBV" + chr(65 + n), death(n), None) for n in range(DEATH)]
    jobs = [j for j in jobs if not only or j[0] in only]
    with ProcessPoolExecutor(min(WORKERS, len(jobs)), initializer=_start, initargs=(bool(sheet),)) as pool:
        pics = [p for some in pool.map(_draw, jobs) for p in some]
        if sheet:
            for name in ("SVBE", "SVBA", "SVBV"):
                some = [p for p in pics if p[0].startswith(name)]
                if some:
                    contact(some, os.path.join(sheet, name.lower() + ".png"))
            return
        rng = np.random.default_rng(3)
        some = np.concatenate([i[s][rng.integers(0, s.sum(), 400)] for _, i, s in pics])
        colours = seated.palette(some, COLOURS)
        list(pool.map(z.save, *zip(*pics), [colours] * len(pics), chunksize=8))
    print("bear: %d sprites" % len(pics))


def contact(pics, path):
    cols = 4 if len(pics) < 16 else 12
    h, w = 330, 380
    rows = -(-len(pics) // cols)
    out = np.full((rows * h, cols * w, 3), 96.0)
    for k, (_, img, s) in enumerate(pics):
        c = img.shape[1] // 2
        a, m = img[-h:, c - w // 2:c + w // 2], s[-h:, c - w // 2:c + w // 2]
        y, x = k // cols * h, k % cols * w
        out[y:y + h, x:x + w][m] = a[m]
        out[y + h - 1, x:x + w] = 60
        out[y:y + h, x] = 60
    z.write_png(path, [[tuple(int(v) for v in p) for p in r] for r in np.clip(out, 0, 255)])
    print(path, len(pics))


def concept():
    """The source picture and mesh, again (ComfyUI must be running; TRELLIS needs the video memory to itself)."""
    import io
    import comfy
    from PIL import Image
    folder = os.path.join(FOLDER, "concept")
    os.makedirs(folder, exist_ok=True)
    pic = os.path.join(folder, "b_%d.png" % CONCEPT_SEED)
    comfy.free()
    open(pic, "wb").write(comfy.picture(CONCEPT, 1280, 1024, seed=CONCEPT_SEED))
    cut = Image.open(io.BytesIO(comfy.cutout(pic))).convert("RGBA")
    cut = cut.crop(cut.getbbox())
    side = int(max(cut.size) * 1.1)
    sq = Image.new("RGB", (side, side), (0, 0, 0))
    sq.paste(cut, ((side - cut.width) // 2, (side - cut.height) // 2), cut)
    inp = os.path.join(folder, "bear_in.png")
    sq.resize((1024, 1024), Image.LANCZOS).save(inp)
    comfy.free()
    os.makedirs(os.path.dirname(SRC), exist_ok=True)
    open(SRC, "wb").write(comfy.model(inp, "bear", dense=1600000, figure=True))
    print("wrote", SRC)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--concept"]:
        concept()
    else:
        sheets = sys.argv[1:2] == ["--sheet"]
        build(sys.argv[2] if sheets else None, sys.argv[3:] if sheets else ())
