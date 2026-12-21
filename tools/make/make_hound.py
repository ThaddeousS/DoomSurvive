"""The hound's sprites: a gaunt black beast with cracked, ember-glowing skin that bites, spits fire and leaps.

Run from anywhere:  python tools/make/make_hound.py                  (numpy + scipy, a few minutes)
                    python tools/make/make_hound.py --sheet DIR      contact sheets only, no sprites
                    python tools/make/make_hound.py --concept        the source picture and mesh again (ComfyUI)

Source (git-ignored): references/hell/models/hound.glb, a mesh with a colour per vertex made in the local ComfyUI
(tools/comfy.py): Z-Image Turbo drew references/hell/concept/b_4.png from CONCEPT (seed CONCEPT_SEED, 1280 x 1024),
BiRefNet cut it out onto a black square (hound_in.png), TRELLIS.2 made the mesh (figure=True, dense 400000). An original
creature: references/hell/dog.jpg (another studio's painting) is a guide to the general mood only, never copied.

The mesh stands side on, head toward +x, tail toward -x, y up, its left side toward -z, about 1 long. This script turns it
to the renderer's space (x its left, y up, z forward), puts a four-legged skeleton in it (JOINTS, in the mesh's space),
skins it (each vertex follows its nearest bones), poses it and draws it with make_zombies.render / finish / save: the
marines' pixel size, light and outline, one palette.

Writes sprites/hound/ (frame letters and timing: zscript/survival/actors/enemies/hound.zs):
  SVHN  A-D idle, E-L run, M-P bite, Q-T spit fire, U-X leap (crouch, launch, in the air, landing), Y pain: 8 rotations
  SVHX  A-G death (falls on its side), H-O torn apart: one image, side on

Poses: degrees per bone in its parent's frame, (x, y, z): +x swings a leg back / bends the neck and head down / opens the
jaw; y turns; z leans to a side. Legs: s = 1 its left, -1 its right.
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
import import_seated_marine as seated  # noqa: E402
import make_zombies as z  # noqa: E402
from sprite_dirs import ROOT  # noqa: E402

SRC = os.path.join(ROOT, "references", "hell", "models", "hound.glb")
CONCEPT = ("A full body 3D render of an original monstrous hound creature standing still on all four legs, seen from a "
           "three-quarter view from the front left, the whole animal in frame. An emaciated demonic wolf-like beast, much "
           "bigger than a wolf, long bony legs, a hunched back with a ridge of bony spine spikes, ribs and hip bones showing, "
           "patchy coarse black fur with bald patches of charred black cracked skin glowing deep red like embers in the "
           "cracks, the throat, chest and belly glowing red, small glowing red eyes, long jaws half open in a snarl showing "
           "long yellowed fangs, torn ears laid back, a long thin hairless bony tail held straight out behind it, big clawed "
           "paws. Its legs straight and apart, all four paws flat on the ground and visible. Plain flat grey studio "
           "background, soft even light, sharp focus, highly detailed.")
CONCEPT_SEED = 4
SHOULDER = 34.0             # map units from the floor to the top of its shoulders
MESH_SHOULDER = 0.61        # the same in the mesh (paws at -0.37, withers at 0.24)
SCALE = SHOULDER / MESH_SHOULDER / z.HEIGHT      # mesh units -> renderer units (z.HEIGHT map units each)
COLOURS = 40

# joints in the mesh's space (x forward, y up, z its right; legs: the left one, -z); TIPS: where each bone ends
JOINTS = {"pelvis": (-0.24, 0.13, 0), "spine": (-0.06, 0.15, 0), "chest": (0.12, 0.15, 0), "neck": (0.22, 0.20, 0),
          "head": (0.33, 0.24, 0), "jaw": (0.35, 0.165, 0), "tail": (-0.31, 0.14, 0), "tail2": (-0.40, 0.0, -0.04),
          "thigh": (-0.24, 0.08, -0.08), "shin": (-0.21, -0.05, -0.10), "hock": (-0.36, -0.17, -0.12),
          "upper": (0.13, 0.08, -0.07), "fore": (0.11, -0.05, -0.09), "paw": (0.17, -0.30, -0.11)}
TIPS = {"pelvis": "spine", "spine": "chest", "chest": "neck", "neck": "head", "head": (0.49, 0.19, 0),
        "jaw": (0.46, 0.11, 0), "tail": "tail2", "tail2": (-0.47, -0.16, -0.10),
        "thigh": "shin", "shin": "hock", "hock": (-0.27, -0.37, -0.13),
        "upper": "fore", "fore": "paw", "paw": (0.24, -0.37, -0.11)}
RADIUS = {"pelvis": 0.11, "spine": 0.11, "chest": 0.11, "neck": 0.09, "head": 0.07, "jaw": 0.04, "tail": 0.06,
          "tail2": 0.06, "thigh": 0.06, "shin": 0.045, "hock": 0.04, "upper": 0.055, "fore": 0.045, "paw": 0.04}
PARENT = {"pelvis": None, "spine": "pelvis", "chest": "spine", "neck": "chest", "head": "neck", "jaw": "head",
          "tail": "pelvis", "tail2": "tail", "thigh": "pelvis", "shin": "thigh", "hock": "shin",
          "upper": "chest", "fore": "upper", "paw": "fore"}
MIDDLE = ("pelvis", "spine", "chest", "neck", "head", "jaw", "tail", "tail2")
LEGS = ("thigh", "shin", "hock", "upper", "fore", "paw")
BONES = [(b, 0) for b in MIDDLE] + [(b, s) for s in (1, -1) for b in LEGS]
STIFF = 7.0
BELLY = -0.05               # legs only below this ... (mesh y)
LEG_ROOT = 0.13             # ... except up to here near their own hip / shoulder
JAW_LINE = (0.36, 0.163, -0.35)   # the jaw: x > a and y < b + c * (x - a), in the head
GIB = 8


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


class Hound:
    soft = True

    def __init__(self):
        v, f, col = z.load_glb(SRC)
        self.mesh = v
        self.v, self.f = to_render(v), f[:, ::-1].copy()       # to_render mirrors: keep the faces' outside out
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
                near = np.abs(x - p[0]) < 0.09
                d[:, k] += np.clip(y - np.where(near, LEG_ROOT, BELLY), 0, 1) * 80
            elif b[0] not in ("tail", "tail2"):
                d[:, k] += np.clip(BELLY - 0.03 - y, 0, 1) * 80     # the body never takes the legs
            if b[0] in ("tail", "tail2"):
                d[:, k] += np.clip(x + 0.30, 0, 1) * 80
        jaw = (x > JAW_LINE[0]) & (y < JAW_LINE[1] + JAW_LINE[2] * (x - JAW_LINE[0])) & (np.abs(w) < 0.08)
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


def body(pose, back=0.0, neck=0.0, head=0.0, jaw=0.0, tail=(0, 0), yaw=0.0, side=0.0, hips=0.0):
    """back: the spine arching (+ = hunched); neck / head: + = down; jaw: + = open; tail: (droop, swing)."""
    pose["pelvis", 0] = (hips, yaw * 0.3, side * 0.5)
    pose["spine", 0] = (-back * 0.5, yaw * 0.3, side * 0.5)
    pose["chest", 0] = (back * 0.5, yaw * 0.4, 0)
    pose["neck", 0] = (neck, yaw * 0.5, 0)
    pose["head", 0] = (head, yaw * 0.5, side * 0.3)
    pose["jaw", 0] = (jaw, 0, 0)
    pose["tail", 0] = (tail[0], tail[1], 0)
    pose["tail2", 0] = (tail[0] * 0.6, tail[1] * 0.8, 0)


def idle(p):
    """Head low, breathing hard, the jaw working, the tail twitching."""
    o = {}
    body(o, back=4 + 2 * sin(p), neck=10 + 3 * sin(p, 0.1), head=4 + 2 * sin(p, 0.3), jaw=6 + 6 * max(0, sin(p, 0.2)),
         tail=(-4 + 3 * sin(p), 8 * sin(p, 0.4)))
    for s in (1, -1):
        leg(o, "front", s, 2 * sin(p) * s, -3, 3)
        leg(o, "hind", s, -2 * sin(p) * s, 3, -3)
    return o


def run(p):
    """A loping run: front and hind pairs reach and push off a little apart, the spine flexes, the head low and forward."""
    o = {}
    body(o, back=6 * sin(p, 0.25), neck=14 + 4 * sin(2 * p), head=-2 + 3 * sin(2 * p, 0.2), jaw=10 + 6 * sin(2 * p),
         tail=(-18 + 6 * sin(2 * p), 10 * sin(p)), hips=4 * sin(p))
    for s in (1, -1):
        f = p + (0.0 if s > 0 else 0.12)
        h = p + (0.5 if s > 0 else 0.62)
        reach = sin(f)                                      # + = forward
        leg(o, "front", s, -32 * reach, 8 + 28 * max(0, sin(f, 0.25)), 20 * max(0, sin(f, 0.25)) - 6 * reach)
        reach = sin(h)
        leg(o, "hind", s, -30 * reach, -10 - 26 * max(0, sin(h, 0.25)), 26 * max(0, sin(h, 0.25)) + 8 * reach)
    return o


def bite(k):
    """Draws back, lunges with the jaws wide, snaps them shut, pulls back."""
    lunge = [-0.5, 1.0, 1.0, 0.2][k]
    o = {"move": (0, -2 * abs(lunge), 6 * lunge)}
    body(o, back=[8, -6, -6, 2][k], neck=[22, -4, 2, 12][k], head=[10, -12, 8, 4][k], jaw=[10, 38, 0, 8][k],
         tail=(-10, [6, -10, -4, 0][k]))
    for s in (1, -1):
        leg(o, "front", s, [10, -26, -22, -6][k], [20, 4, 6, 6][k], [4, -6, -4, 0][k])
        leg(o, "hind", s, [-14, 22, 18, 6][k], [-20, -6, -8, -4][k], [10, 2, 2, 0][k])
    return o


def spit(k):
    """Rears its head back with the throat swelling, then throws it forward with the jaws wide: the fire comes out."""
    o = {}
    body(o, back=[2, 10, -8, 2][k], neck=[0, -26, 14, 8][k], head=[0, -14, -10, 4][k], jaw=[8, 18, 46, 14][k],
         tail=(-6, [0, 8, -8, 0][k]))
    for s in (1, -1):
        leg(o, "front", s, [0, 8, -12, -4][k], [0, 10, 0, 2][k], [0, 0, -2, 0][k])
        leg(o, "hind", s, [0, -6, 10, 2][k], [0, -8, -4, 0][k], [0, 4, 0, 0][k])
    return o


def leap(k):
    """Crouches, launches stretched out, flies with the forelegs reaching and the jaws open, lands on its forelegs."""
    o = {"root": [(0, 0, 0), (-14, 0, 0), (-4, 0, 0), (12, 0, 0)][k]}
    body(o, back=[16, -14, -10, 10][k], neck=[28, -8, 0, 20][k], head=[8, -14, -18, 6][k], jaw=[8, 20, 42, 16][k],
         tail=([-6, 22, 14, -18][k], 0))
    for s in (1, -1):
        leg(o, "front", s, [24, -40, -62, -20][k], [44, 16, 10, 34][k], [-8, 10, 6, 4][k])
        leg(o, "hind", s, [-30, 48, 40, 18][k], [-42, -4, -14, -30][k], [30, 30, 24, 12][k])
    return o


def pain():
    o = {}
    body(o, back=14, neck=-18, head=-16, jaw=30, tail=(10, 20), side=-10, yaw=-14)
    for s in (1, -1):
        leg(o, "front", s, 10 * s, 18, 6)
        leg(o, "hind", s, -12, -16, 8)
    return o


def death(k):
    """Rears, staggers, falls onto its side, the legs kick and go still."""
    if k == 0:
        return pain()
    t = [0, 0.2, 0.55, 0.85, 1.0, 1.0, 1.0][k]
    o = {"root": (0, 0, -96 * t + [0, 0, 0, 0, 6, -3, 0][k])}
    body(o, back=[0, -6, 4, 8, 10, 12, 12][k], neck=[0, -10, 12, 28, 30, 34, 36][k], head=[0, -12, 0, 10, 12, 14, 14][k],
         jaw=[0, 30, 22, 14, 24, 18, 16][k], tail=(-10 * t, -20 * t))
    for s in (1, -1):
        kick = [0, 0, 0, 0, 18, -10, 0][k] * s
        leg(o, "front", s, -18 * t + kick, 30 * t, 10 * t, 14 * t * s)
        leg(o, "hind", s, 22 * t - kick, -30 * t, 16 * t, 12 * t * s)
    return o


ALIVE = [idle(k / 4) for k in range(4)] + [run(k / 8) for k in range(8)] + [bite(k) for k in range(4)] \
    + [spit(k) for k in range(4)] + [leap(k) for k in range(4)] + [pain()]
DEATH = 7


# ---------------------------------------------------------------- drawing

def build(sheet=None):
    hound, pics = Hound(), []
    for n, pose in enumerate(ALIVE):
        v = hound.posed(pose)
        for rot in range(8):
            if sheet and rot not in (0, 2, 4):
                continue
            pics.append(("SVHN%s%d" % (chr(65 + n), rot + 1),) + z.finish(*z.render(hound, v, -45 * rot)))
    for n in range(DEATH):
        pics.append(("SVHX%s0" % chr(65 + n),) + z.finish(*z.render(hound, hound.posed(death(n)), -90)))
    start = hound.posed(pain()) @ z.turn(0, -90, 0).T      # side on, like the death
    group = {"pelvis": 0, "spine": 0, "chest": 1, "neck": 2, "head": 2, "jaw": 2, "tail": 3, "tail2": 3,
             "thigh": 4, "shin": 5, "hock": 5, "upper": 6, "fore": 7, "paw": 7}
    part = np.array([group[BONES[k][0]] * 3 + BONES[k][1] + 1 for k in hound.part])
    for n, (img, solid, t) in enumerate(z.burst(hound, start, part, 61)):
        pics.append(("SVHX%s0" % chr(65 + DEATH + n),) + z.heap(img, solid, "pile_b", t, 120 + n))
    if sheet:
        return contact(pics, os.path.join(sheet, "hound.png"))
    rng = np.random.default_rng(3)
    some = np.concatenate([i[s][rng.integers(0, s.sum(), 400)] for _, i, s in pics])
    colours = seated.palette(some, COLOURS)
    for name, img, solid in pics:
        z.save(name, img, solid, colours)
    print("hound: %d sprites" % len(pics))


def contact(pics, path):
    cols = 12
    h, w = 150, 220
    rows = -(-len(pics) // cols)
    out = np.full((rows * h, cols * w, 3), 96.0)
    for k, (_, img, s) in enumerate(pics):
        c = img.shape[1] // 2
        a, m = img[-h:, c - w // 2:c + w // 2], s[-h:, c - w // 2:c + w // 2]
        y, x = k // cols * h, k % cols * w
        out[y:y + h, x:x + w][m] = a[m]
        out[y + h - 1, x:x + w] = 60
    z.write_png(path, [[tuple(int(v) for v in p) for p in r] for r in np.clip(out, 0, 255)])
    print(path, len(pics))


def concept():
    """The source picture and mesh, again (ComfyUI must be running; TRELLIS needs the video memory to itself)."""
    import io
    import comfy
    from PIL import Image
    folder = os.path.join(ROOT, "references", "hell", "concept")
    os.makedirs(folder, exist_ok=True)
    pic = os.path.join(folder, "b_%d.png" % CONCEPT_SEED)
    comfy.free()
    open(pic, "wb").write(comfy.picture(CONCEPT, 1280, 1024, seed=CONCEPT_SEED))
    cut = Image.open(io.BytesIO(comfy.cutout(pic))).convert("RGBA")
    cut = cut.crop(cut.getbbox())
    side = int(max(cut.size) * 1.1)
    sq = Image.new("RGB", (side, side), (0, 0, 0))
    sq.paste(cut, ((side - cut.width) // 2, (side - cut.height) // 2), cut)
    inp = os.path.join(folder, "hound_in.png")
    sq.resize((1024, 1024), Image.LANCZOS).save(inp)
    comfy.free()
    os.makedirs(os.path.dirname(SRC), exist_ok=True)
    open(SRC, "wb").write(comfy.model(inp, "hound", dense=400000, figure=True))
    print("wrote", SRC)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--concept"]:
        concept()
    else:
        build(sys.argv[2] if sys.argv[1:2] == ["--sheet"] else None)
