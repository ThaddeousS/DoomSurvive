"""The vulture's sprites: a gaunt crimson bird creature with blue-violet wings that flies, casts purple orbs from a staff
and dives at the player.

Run from anywhere:  python tools/make/make_vulture.py                  (numpy + scipy, a few minutes)
                    python tools/make/make_vulture.py --sheet DIR      contact sheets only, no sprites
                    <ComfyUI .venv python> tools/make/make_vulture.py --concept    the source picture and mesh again (ComfyUI)

Source (git-ignored): references/vulture/models/vulture.glb, a mesh with a colour per vertex made in the local ComfyUI
(tools/comfy.py): Z-Image Turbo drew references/vulture/concept/v_<CONCEPT_SEED>.png from CONCEPT, BiRefNet cut it out
onto a black square (vulture_in.png), TRELLIS.2 made the mesh (figure=True). An original creature: references/zombie/bird.jpg
(a painted miniature) is a guide to its colours and general look only, never copied.

The mesh faces the viewer (+z in its space), wings spread to both sides, the staff upright in its right hand (mesh -x).
It is rigged (JOINTS, in the mesh's space after FIT), skinned (each vertex follows its nearest bones), posed and drawn
with make_zombies.render / finish / save: the marines' pixel size, light and outline, one palette.

Writes sprites/vulture/ (frame letters and timing: zscript/survival/actors/enemies/vulture.zs):
  SVVU  A-D hover (wing beats), E-H fly (faster beats, leaning forward), I-L cast (staff raised, thrust), M-P dive
        (wings fold back, stooping head first, talons forward, then the strike), Q pain: 8 rotations
  SVVY  A-G death (wings crumple, it falls and lies on its back), H-O torn apart: one image
  SVVO  A-D the orb (purple glow), E-H its burst: one image each

Poses: degrees per bone in its parent's frame, (x, y, z): +x swings forward / bends down; y turns; z leans to a side.
Paired bones: s = 1 its left (mesh +x), -1 its right.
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

FOLDER = os.path.join(ROOT, "references", "vulture")
SRC = os.path.join(FOLDER, "models", "vulture.glb")
CONCEPT = ("A full body 3D render of an original monstrous vulture creature hovering in the air, seen straight from the "
           "front, the whole creature in frame. A gaunt humanoid bird-demon: a bald wrinkled vulture head with a long pale "
           "hooked beak and small glowing yellow eyes, a long bare wrinkled neck, a thin bony humanoid torso with ribs "
           "showing, skin deep crimson and magenta with raised ridged veins and small bony nodules, two huge feathered wings "
           "spread wide and flat to both sides, the feathers dark blue-violet fading to red at the roots, two long thin arms "
           "held out and down at its sides with long clawed fingers, its right hand gripping a tall gnarled twisted dark "
           "wooden staff held upright beside it, a faint purple glow at the staff's top, two thin bird legs hanging down with "
           "hooked black talons. Symmetrical pose, wings fully visible, no ground. Plain flat grey studio background, soft "
           "even light, sharp focus, highly detailed.")
CONCEPT_SEED = 3
COLOURS = 48

BODY_H = 62.0               # map units from its talons to the top of its head, at rest
MESH_TALON, MESH_TOP = -0.31, 0.27
SCALE = BODY_H / (MESH_TOP - MESH_TALON) / z.HEIGHT      # mesh units -> renderer units (z.HEIGHT map units each)
CANVAS = (210, 250)         # half width and height of the canvas, sprite pixels (the wings are wide)

# joints in the mesh's space (x its left, y up, z forward); (bone, side): side 1 its left, -1 its right, 0 the middle.
# The arms aren't mirror images (the right one reaches forward with the staff), so every paired joint is given per side.
JOINTS = {("pelvis", 0): (0, -0.07, 0.0), ("chest", 0): (0, 0.02, 0.01), ("neck", 0): (0, 0.12, 0.0),
          ("head", 0): (0, 0.20, 0.01), ("tail", 0): (0, -0.09, -0.04),
          ("wing", 1): (0.07, 0.13, -0.04), ("tip", 1): (0.24, 0.25, -0.07),
          ("wing", -1): (-0.07, 0.13, -0.04), ("tip", -1): (-0.24, 0.25, -0.07),
          ("arm", 1): (0.065, 0.10, 0.0), ("fore", 1): (0.12, 0.0, 0.02), ("hand", 1): (0.15, -0.11, 0.05),
          ("arm", -1): (-0.065, 0.10, 0.0), ("fore", -1): (-0.10, 0.03, 0.06), ("hand", -1): (-0.16, 0.0, 0.15),
          ("thigh", 1): (0.045, -0.08, 0.0), ("shin", 1): (0.045, -0.18, -0.02), ("foot", 1): (0.045, -0.27, -0.03),
          ("thigh", -1): (-0.045, -0.08, 0.0), ("shin", -1): (-0.045, -0.18, -0.02), ("foot", -1): (-0.045, -0.27, -0.03)}
TIPS = {("pelvis", 0): ("chest", 0), ("chest", 0): ("neck", 0), ("neck", 0): ("head", 0), ("head", 0): (0, 0.21, 0.10),
        ("tail", 0): (0, -0.23, -0.20), ("wing", 1): ("tip", 1), ("tip", 1): (0.50, 0.31, -0.11),
        ("wing", -1): ("tip", -1), ("tip", -1): (-0.50, 0.31, -0.11),
        ("arm", 1): ("fore", 1), ("fore", 1): ("hand", 1), ("hand", 1): (0.16, -0.17, 0.07),
        ("arm", -1): ("fore", -1), ("fore", -1): ("hand", -1), ("hand", -1): (-0.18, 0.0, 0.17),
        ("thigh", 1): ("shin", 1), ("shin", 1): ("foot", 1), ("foot", 1): (0.045, -0.31, 0.0),
        ("thigh", -1): ("shin", -1), ("shin", -1): ("foot", -1), ("foot", -1): (-0.045, -0.31, 0.0)}
RADIUS = {"pelvis": 0.06, "chest": 0.07, "neck": 0.04, "head": 0.06, "tail": 0.06, "wing": 0.09, "tip": 0.10,
          "arm": 0.03, "fore": 0.03, "hand": 0.035, "thigh": 0.035, "shin": 0.03, "foot": 0.035}
PARENT = {"pelvis": None, "chest": "pelvis", "neck": "chest", "head": "neck", "tail": "pelvis", "wing": "chest",
          "tip": "wing", "arm": "chest", "fore": "arm", "hand": "fore", "thigh": "pelvis", "shin": "thigh", "foot": "shin"}
MIDDLE = ("pelvis", "chest", "neck", "head", "tail")
PAIRED = ("wing", "tip", "arm", "fore", "hand", "thigh", "shin", "foot")
BONES = [(b, 0) for b in MIDDLE] + [(b, s) for s in (1, -1) for b in PAIRED]
STIFF = 7.0
WING_Z = -0.015             # behind this (and out past the shoulders) the wings; in front the arms
STAFF = (-0.185, 0.085, 0.045)   # the staff: within c of x = a (mesh) and in front of z = b: rigid in the right hand


def point(table, b):
    p = table[b]
    return np.array(JOINTS[p] if isinstance(p, tuple) and isinstance(p[0], str) else p, float)


class Vulture:
    soft = True

    def __init__(self):
        v, f, col = z.load_glb(SRC)
        self.mesh = v
        self.v, self.f = v * SCALE, f
        self.w = self.weights(v)
        self.j = {b: np.array(JOINTS[b], float) * SCALE for b in BONES}
        rng = np.random.default_rng(7)
        t = self.v[f]
        area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
        self.tri = rng.choice(len(f), z.POINTS, p=area / area.sum())
        u = rng.random((z.POINTS, 2))
        u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
        self.bary = np.c_[1 - u.sum(1), u]
        self.col = (col[f[self.tri]] * self.bary[..., None]).sum(1)
        self.part = self.w.argmax(1)

    def weights(self, v):
        d = np.full((len(v), len(BONES)), 99.0)
        x, y, w = v.T
        staff = (np.abs(x - STAFF[0]) < STAFF[2]) & (w > STAFF[1])
        wing = (np.abs(x) > 0.085) & (w < WING_Z) & (y > -0.03)
        for k, b in enumerate(BONES):
            p, q = point(JOINTS, b), point(TIPS, b)
            t = np.clip(((v - p) @ (q - p)) / ((q - p) @ (q - p)), 0, 1)
            d[:, k] = np.linalg.norm(v - p - t[:, None] * (q - p), axis=1) / RADIUS[b[0]]
            if b[1]:
                d[x * b[1] < 0.01, k] = 99                   # never the other side's
            if b[0] in ("wing", "tip"):
                d[~wing, k] = 99
            else:
                d[wing, k] += 6
            if b[0] in ("arm", "fore", "hand"):
                d[w < WING_Z - 0.02, k] += 6
        d[staff] = 99
        d[staff, BONES.index(("hand", -1))] = 0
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

    def posed(self, pose):
        """Posed, turned about its middle by pose["root"], its talons' rest height on the floor line (it flies:
        the sprite's bottom is the actor's z, so it is kept where the talons hang, not dropped to the lowest point)."""
        m = self.mats(pose)
        out = np.zeros_like(self.v)
        for k, b in enumerate(BONES):
            r, t = m[b]
            out += self.w[:, k:k + 1] * ((self.v - self.j[b]) @ r.T + t)
        c = self.j["chest", 0]
        if "root" in pose:
            out = (out - c) @ z.turn(*pose["root"]).T + c
        if pose.get("floor"):                               # fallen: lying on the floor
            out[:, 1] -= np.percentile(out[:, 1], 0.05)
        else:
            out[:, 1] -= MESH_TALON * SCALE - LIFT
        out[:, [0, 2]] -= c[[0, 2]]
        return out


LIFT = 0.04                 # renderer units of room under the talons at rest


# ---------------------------------------------------------------- the animations

def sin(p, at=0.0):
    return math.sin(2 * math.pi * (p + at))


def wings(o, raise_=0.0, sweep=0.0, bend=0.0, twist=0.0):
    """Both wings: raise_ + = up (degrees at the shoulder), sweep + = folded back, bend: the outer half's own raise
    (+ = its tip up), twist: the feathers' pitch."""
    for s in (1, -1):
        o["wing", s] = (twist, -sweep * s, raise_ * s)
        o["tip", s] = (0, -sweep * 0.6 * s, bend * s)


def arm(o, s, swing, elbow, out=0.0, hand=0.0):
    """swing + = the upper arm forward / up; elbow + = bent; out + = away from the body; hand + = the wrist down."""
    o["arm", s] = (-swing, 0, out * s)
    o["fore", s] = (-elbow, 0, 0)
    o["hand", s] = (hand, 0, 0)


def legs(o, tuck=0.0, reach=0.0, spread=0.0):
    """tuck + = knees drawn up; reach + = talons thrown forward."""
    for s in (1, -1):
        o["thigh", s] = (-tuck - reach, 0, spread * s)
        o["shin", s] = (tuck * 1.6 - reach * 0.4, 0, 0)
        o["foot", s] = (-tuck * 0.5 - reach * 0.6, 0, 0)


def trunk(o, lean=0.0, neck=0.0, head=0.0, tail=0.0, yaw=0.0):
    o["root"] = (lean, yaw, 0)
    o["chest", 0] = (0, yaw * 0.3, 0)
    o["neck", 0] = (neck, 0, 0)
    o["head", 0] = (head, 0, 0)
    o["tail", 0] = (tail, 0, 0)


def hover(p):
    """Slow heavy wing beats, the body rising on each down stroke, legs dangling, the staff held ready."""
    o = {"move": (0, 2.5 * sin(p, 0.15), 0)}
    trunk(o, lean=4 + 2 * sin(p), neck=4 * sin(p, 0.3), head=-3 * sin(p, 0.3), tail=6 * sin(p, 0.2))
    wings(o, raise_=34 * sin(p, 0.25), bend=18 * sin(p, 0.1), sweep=6 - 6 * sin(p, 0.25))
    arm(o, -1, 4, 6)
    arm(o, 1, 6 + 4 * sin(p), 18)
    legs(o, tuck=10 + 6 * sin(p, 0.4))
    return o


def fly(p):
    """Flying at the player: leaning forward, deeper and faster beats, legs drawn up."""
    o = {"move": (0, 3 * sin(p, 0.15), 0)}
    trunk(o, lean=34, neck=-18, head=-14, tail=-6 + 4 * sin(p))
    wings(o, raise_=44 * sin(p, 0.25), bend=24 * sin(p, 0.1), sweep=14 - 10 * sin(p, 0.25), twist=8 * sin(p))
    arm(o, -1, 10, 10)
    arm(o, 1, -6, 30)
    legs(o, tuck=36)
    return o


def cast(k):
    """Rears up, lifts the staff high (the orb gathers at its head), thrusts it forward, lowers it."""
    o = {"move": (0, [0, 2, 1, 0][k], 0)}
    trunk(o, lean=[-4, -10, 14, 4][k], neck=[-6, -14, 10, 2][k], head=[-4, -10, 6, 0][k])
    wings(o, raise_=[20, 38, -24, 6][k], bend=[10, 20, -10, 4][k], sweep=[4, 0, 10, 6][k])
    # the staff is rigid in the hand: the wrist undoes the arm's turn to keep it upright while it rises, then lets
    # it tip forward at the player for the thrust
    arm(o, -1, [30, 75, 50, 16][k], [10, -5, 10, 6][k], out=[4, 8, 0, 2][k], hand=[40, 70, 120, 22][k])
    arm(o, 1, [10, 20, 4, 6][k], [24, 30, 16, 18][k], out=[10, 18, 6, 4][k])
    legs(o, tuck=[12, 18, 6, 10][k])
    return o


def dive(k):
    """Draws its wings up and back, stoops head first with the wings folded along its body, throws its talons and
    clawed hand forward for the strike, then flares the wings wide to brake."""
    o = {}
    trunk(o, lean=[-14, 58, 30, -10][k], neck=[-10, -24, -6, 6][k], head=[-6, -18, -4, 4][k], tail=[10, -18, -10, 16][k])
    wings(o, raise_=[58, 20, 10, 26][k], sweep=[24, 62, 52, -6][k], bend=[30, -10, -6, 18][k], twist=[0, 14, 10, -10][k])
    arm(o, -1, [20, -20, 30, 10][k], [20, 10, 6, 16][k])
    arm(o, 1, [10, 50, 96, 20][k], [30, 10, 4, 24][k], out=[6, 0, -4, 8][k], hand=[0, -10, -24, 0][k])
    legs(o, tuck=[20, 40, -10, 6][k], reach=[0, 0, 60, 14][k], spread=[0, 0, 8, 4][k])
    return o


def pain():
    o = {"move": (0, -2, 0)}
    trunk(o, lean=-16, neck=-20, head=-18, tail=14, yaw=-12)
    wings(o, raise_=48, sweep=-4, bend=-20, twist=-10)
    arm(o, -1, 30, 40, out=14, hand=60)               # flung out, the wrist keeping the staff upright
    arm(o, 1, 30, 50, out=18)
    legs(o, tuck=-6, spread=8)
    return o


def death(k):
    """Shrieks, the wings crumple, it drops and lands on its back, the wings spread limp over the floor."""
    if k == 0:
        return pain()
    t = [0, 0.15, 0.4, 0.7, 1.0, 1.0, 1.0][k]
    o = {"floor": True}
    trunk(o, lean=-90 * t + [0, 0, 0, 0, 6, -3, 0][k], neck=[0, -24, -10, 10, 18, 22, 24][k],
          head=[0, -20, -6, 10, 14, 16, 16][k], tail=TAIL_FLAT * t)        # the tail fan flat under it, in line with its back
    wings(o, raise_=[0, 60, 30, 0, -10, -14, -16][k], sweep=[0, 20, 40, 20, 6, 4, 4][k], bend=[0, -30, -40, -20, -6, -4, -4][k])
    # the arms flung back onto the floor beside it; the wrist keeps the staff in line with its body, lying flat
    arm(o, -1, ARM_DOWN * t, 0, out=30 * t, hand=ARM_DOWN * t)
    arm(o, 1, ARM_DOWN * t, 10 * t, out=36 * t)
    legs(o, tuck=30 * t + [0, 0, 0, 0, 16, -8, 0][k], spread=10 * t)
    return o


TAIL_FLAT = -45             # the dead's tail, turned up in line with its back
ARM_DOWN = -70              # the dead's arms, swung back onto the floor
HOVER, FLY, CAST, DIVE = 4, 4, 4, 4
ALIVE = [hover(k / HOVER) for k in range(HOVER)] + [fly(k / FLY) for k in range(FLY)] + [cast(k) for k in range(CAST)] \
    + [dive(k) for k in range(DIVE)] + [pain()]
DEATH = 7


# ---------------------------------------------------------------- drawing

ORB_SRC = os.path.join(FOLDER, "concept", "orb.png")
ORB_PROMPT = ("A single glowing sphere of swirling violet and magenta magic energy floating in total darkness, crackling thin "
              "purple arcs around it, a bright white-violet hot core, soft purple glow fading out, centered, pure black "
              "background, no other objects, no text.")
ORB_SEED = 5
ORB_PX = 34                 # the orb's width in sprite pixels (SurvVultureOrb draws it at its own Scale)


def build(sheet=None):
    z.HALF, z.HIGH = CANVAS
    bird, pics = Vulture(), []
    for n, pose in enumerate(ALIVE):
        v = bird.posed(pose)
        for rot in range(8):
            if sheet and rot not in (0, 2, 4):
                continue
            # rotation 1 = facing the viewer, 3 = facing the viewer's left, 5 = away
            pics.append(("SVVU%s%d" % (chr(65 + n), rot + 1),) + z.finish(*z.render(bird, v, -45 * rot)))
    for n in range(DEATH):
        pics.append(("SVVY%s0" % chr(65 + n),) + z.finish(*z.render(bird, bird.posed(death(n)), -90)))
    start = bird.posed(dict(death(DEATH - 1))) @ z.turn(0, -90, 0).T     # on its back, side on, like the death
    group = {"pelvis": 0, "chest": 1, "neck": 2, "head": 2, "tail": 3, "wing": 4, "tip": 5, "arm": 6, "fore": 6,
             "hand": 7, "thigh": 8, "shin": 8, "foot": 9}
    part = np.array([group[BONES[k][0]] * 3 + BONES[k][1] + 1 for k in bird.part])
    for n, (img, solid, t) in enumerate(z.burst(bird, start, part, 67)):
        pics.append(("SVVY%s0" % chr(65 + DEATH + n),) + z.heap(img, solid, "pile_c", t, 140 + n))
    orbs = orb_frames()
    if sheet:
        return contact(pics, os.path.join(sheet, "vulture.png"))
    rng = np.random.default_rng(3)
    some = np.concatenate([i[s][rng.integers(0, s.sum(), 400)] for _, i, s in pics])
    colours = seated.palette(some, COLOURS)
    for name, img, solid in pics:
        z.save(name, img, solid, colours)
    for name, rgba in orbs:
        save_orb(name, rgba)
    print("vulture: %d sprites, %d orb frames" % (len(pics), len(orbs)))


def orb_frames():
    """SVVO A-D: the orb turning and throbbing; E-H: it bursts (swells, breaks into sparks, fades). From the picture
    Z-Image drew (ORB_SRC, --concept): black is see-through, its brightness the cover (the actor draws it additive)."""
    from scipy import ndimage
    pic = np.clip(np.asarray(_read(ORB_SRC), float) - 24, 0, 255)      # the dark haze round it: nothing
    lum = pic.max(-1)
    ys, xs = np.nonzero(lum > 40)
    c = ((ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2)
    r = max(ys.max() - ys.min(), xs.max() - xs.min()) / 2 * 1.05
    size = ORB_PX * 2                                       # room for the burst
    out = []
    rng = np.random.default_rng(11)
    ang, spd = rng.uniform(0, 2 * math.pi, 70), rng.uniform(0.55, 1.0, 70)     # sparks: out from its edge
    for n in range(8):
        burst = max(0, n - 3) / 4                           # 0 for A-D, 0.25 .. 1 for E-H
        spin = n * 37.0
        pulse = 1 + 0.08 * math.sin(n * math.pi / 2)
        grow = pulse * (1 + 1.4 * burst)
        k = r * 2 / ORB_PX / grow                           # source pixels per sprite pixel
        yy, xx = np.mgrid[0:size, 0:size] - (size - 1) / 2
        a = math.radians(spin)
        sy = c[0] + (yy * math.cos(a) - xx * math.sin(a)) * k
        sx = c[1] + (yy * math.sin(a) + xx * math.cos(a)) * k
        img = np.stack([ndimage.map_coordinates(pic[..., i], (sy, sx), order=1, cval=0) for i in range(3)], -1)
        if burst:
            hole = np.clip(1 - np.hypot(yy, xx) / (ORB_PX * 0.5 * grow * burst), 0, 1)
            img *= (1 - burst * 0.7) * (1 - hole[..., None] * 0.8)      # hollows out from the middle, fades
            for a_, v_ in zip(ang, spd):                   # flying sparks
                d = (ORB_PX * 0.45 + v_ * size * 0.5 * burst) * min(1, 0.6 + burst)
                y, x = int(size / 2 + math.sin(a_) * d), int(size / 2 + math.cos(a_) * d)
                if 0 <= y < size and 0 <= x < size:
                    img[y, x] = np.array((235, 170, 255)) * (1.15 - burst)
        out.append(("SVVO%s0" % chr(65 + n), np.clip(img, 0, 255)))
    return out


def _read(path):
    from PIL import Image
    return np.asarray(Image.open(path).convert("RGB"))


def save_orb(name, img):
    """Brightness as cover (premultiplied light on black), grab point in the middle."""
    a = np.clip(img.max(-1) * 1.6, 0, 255)
    rgb = np.where(a[..., None] > 0, img * 255 / np.maximum(a[..., None], 1), 0)
    h, w = a.shape
    z.write_png(z.sprite_path(name), [[tuple(int(v) for v in rgb[y, x]) + (int(a[y, x]),) for x in range(w)]
                                     for y in range(h)], alpha=True, grab=(w // 2, h // 2))


def contact(pics, path):
    cols = 12
    h, w = 200, 300
    rows = -(-len(pics) // cols)
    out = np.full((rows * h, cols * w, 3), 96.0)
    for k, (_, img, s) in enumerate(pics):
        c = img.shape[1] // 2
        a, m = img[-h:, max(0, c - w // 2):c + w // 2], s[-h:, max(0, c - w // 2):c + w // 2]
        y, x = k // cols * h, k % cols * w
        out[y:y + a.shape[0], x:x + a.shape[1]][m] = a[m]
    z.write_png(path, [[tuple(int(v) for v in p) for p in r] for r in np.clip(out, 0, 255)])
    print(path, len(pics))


def concept():
    """The source picture and mesh, again (ComfyUI must be running; TRELLIS needs the video memory to itself)."""
    import io
    import comfy
    from PIL import Image
    folder = os.path.join(FOLDER, "concept")
    os.makedirs(folder, exist_ok=True)
    pic = os.path.join(folder, "v_%d.png" % CONCEPT_SEED)
    comfy.free()
    if not os.path.isfile(pic):
        open(pic, "wb").write(comfy.picture(CONCEPT, 1280, 1024, seed=CONCEPT_SEED))
    cut = Image.open(io.BytesIO(comfy.cutout(pic))).convert("RGBA")
    cut = cut.crop(cut.getbbox())
    side = int(max(cut.size) * 1.1)
    sq = Image.new("RGB", (side, side), (0, 0, 0))
    sq.paste(cut, ((side - cut.width) // 2, (side - cut.height) // 2), cut)
    inp = os.path.join(folder, "vulture_in.png")
    sq.resize((1024, 1024), Image.LANCZOS).save(inp)
    comfy.free()
    os.makedirs(os.path.dirname(SRC), exist_ok=True)
    open(SRC, "wb").write(comfy.model(inp, "vulture", dense=400000, figure=True))
    comfy.free()
    print("wrote", SRC)
    orb()


def orb():
    """The orb's picture (Z-Image, on black)."""
    import comfy
    comfy.free()
    open(ORB_SRC, "wb").write(comfy.picture(ORB_PROMPT, 1024, 1024, seed=ORB_SEED))
    print("wrote", ORB_SRC)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--concept"]:
        concept()
    elif sys.argv[1:2] == ["--orb"]:
        orb()
    elif sys.argv[1:2] == ["--orb-frames"]:
        for name, rgba in orb_frames():
            save_orb(name, rgba)
    else:
        build(sys.argv[2] if sys.argv[1:2] == ["--sheet"] else None)
