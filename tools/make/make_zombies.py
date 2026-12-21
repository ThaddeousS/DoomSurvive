"""The zombies' sprites: each build has its own clothes, gait, idle and attack.

Run from anywhere:  python tools/make/make_zombies.py [a b c d e]     (numpy + scipy, ~3 minutes each)
                    python tools/make/make_zombies.py --sheet DIR [a b c d e]     contact sheets only, no sprites

Sources (git-ignored): references/zombie/models/zombie_<letter>.glb, textured meshes (a colour per
vertex, ~400k triangles) made in the local ComfyUI: Z-Image Turbo drew the man in an A-pose (the pictures:
references/zombie/concept/ zombie_a.png, zombie_b.png, zombie_c.png, all from one pose map, pose.png, and seed, so the three have the same build; an original
character, with only the general look of references/zombie/zombie.jpg), TRELLIS.2 turned each picture into a mesh.
The charger (e) has its own broad rig and wind-up / run poses; tools/make/make_charger.py regenerates its source mesh
from references/zombie/charger.jpg.

This script puts a skeleton in each mesh (the standard JOINTS or a custom RIGS entry), poses it (the animations
below), and draws each pose from eight directions, level with the floor like the marines, at their pixel
size, with their sharpening and dark outline (import_seated_marine.paint) and one palette per zombie, so
nothing flickers from frame to frame or side to side.

Writes sprites/zombie/, <n> = A (shambler), B (limper), C (stalker), D (bloater), E (charger):
  SVZ<n>  A-F idle, G-N walk, O-S attack, T pain: 8 rotations each
  SVI<n>  A-N (stalker and charger A-J) climbing out of a hole in the floor: one image, the floor hides what is under it
  SVX<n>  A-G death, H-O gibbed (torn apart; G and O stay on the floor): one image facing the camera
The charger uses A-F idle, G-N walk, O-Q wind-up, R-Y run, Z pain.
Frame letters and timing: zscript/survival/actors/enemies/zombies.zs.

Poses: degrees per joint, (x, y, z) = bend forward / back, turn, lean to a side. +x bends the trunk and head forward,
swings an arm or thigh BACK, and folds a knee; the left side (s = 1) is the model's own left, at +x.
"""
import json
import math
import os
import random
import struct
import sys

import numpy as np
from scipy import ndimage
from scipy.optimize import least_squares

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
import import_gibbed_marine as gore  # noqa: E402
import import_seated_marine as seated  # noqa: E402
from pngio import write_png  # noqa: E402
from sprite_dirs import ROOT, sprite_path  # noqa: E402

SRC = os.path.join(ROOT, "references", "zombie", "models")
PIXEL = 0.38                # map units per sprite pixel: the marines' (SurvZombie's Scale)
HEIGHT = 66                 # standing straight, map units as drawn
PX_X = HEIGHT / PIXEL       # pixels per body height across ...
PX_Y = PX_X / 1.2           # ... and up: the engine draws sprites 1.2 times as tall
SUPER = 4                   # rendered this much bigger, then averaged down
POINTS = 1400000            # surface points drawn per picture
COLOURS = 40
HALF, HIGH = 150, 190       # the canvas: half its width and its height, in sprite pixels
LIGHT = np.array((-0.45, 0.62, 0.64))
BLOOD = np.array([(34, 4, 4), (58, 5, 5), (84, 8, 7), (110, 14, 11), (140, 26, 20)], float)

# joints in the meshes' space: the body is 1 tall, centre at the origin, y up, z front; x for the left side
JOINTS = {"pelvis": (0, 0.03, -0.01), "spine": (0, 0.09, -0.01), "chest": (0, 0.20, -0.01), "head": (0, 0.345, -0.01),
          "arm": (0.095, 0.30, -0.015), "fore": (0.168, 0.165, -0.025), "hand": (0.232, 0.055, 0.0),
          "thigh": (0.05, 0.0, -0.01), "shin": (0.075, -0.205, -0.015), "foot": (0.098, -0.44, -0.03)}
TIPS = {"pelvis": (0, 0.09, -0.01), "spine": (0, 0.20, -0.01), "chest": (0, 0.31, -0.01), "head": (0, 0.47, 0.0),
        "arm": JOINTS["fore"], "fore": JOINTS["hand"], "hand": (0.262, -0.035, 0.02),
        "thigh": JOINTS["shin"], "shin": JOINTS["foot"], "foot": (0.12, -0.485, 0.07)}
RADIUS = {"pelvis": 0.075, "spine": 0.07, "chest": 0.085, "head": 0.06, "arm": 0.032, "fore": 0.024, "hand": 0.025,
          "thigh": 0.045, "shin": 0.033, "foot": 0.03}
PARENT = {"pelvis": None, "spine": "pelvis", "chest": "spine", "head": "chest", "arm": "chest", "fore": "arm",
          "hand": "fore", "thigh": "pelvis", "shin": "thigh", "foot": "shin"}
MIDDLE = ("pelvis", "spine", "chest", "head")
BONES = [(b, 0) for b in MIDDLE] + [(b, s) for s in (1, -1) for b in ("arm", "fore", "hand", "thigh", "shin", "foot")]
STIFF = 7.0                 # how sharply a vertex belongs to its nearest bone
ARM_LINE = (0.085, 0.10, 0.28)  # the line from armpit to hip that parts the arms from the body: |x| = a + b * (c - y)
LEG_TOP = -0.01             # the legs move nothing above this
ARM_REST = 27               # the A-pose: the arms' angle out from hanging straight down

CONCEPT_D = ("A full body 3D render of an original grotesque obese zombie man standing in an A-pose, seen straight from the front, "
             "arms held out away from his body, legs apart, bald head, bloated pale grey-green mottled skin with dark purple veins and "
             "swollen yellow boils, a huge sagging belly and heavy jowls, mouth hanging open with rotten teeth and green bile running "
             "down his chin and chest, wearing only torn filthy grey underwear shorts, barefoot, plain light grey studio background, "
             "soft even lighting, the whole body in view")

# Other builds: their own skeleton (zombie d, the bloater: fat, the arms held out from the belly, short legs). use_rig()
# puts one in place of the tables above for a build.
RIGS = {"d": {"joints": {"pelvis": (0, -0.06, -0.01), "spine": (0, 0.06, -0.02), "chest": (0, 0.20, -0.03), "head": (0, 0.37, -0.01),
                         "arm": (0.18, 0.28, -0.06), "fore": (0.285, 0.15, -0.06), "hand": (0.355, 0.055, 0.0),
                         "thigh": (0.10, -0.11, -0.02), "shin": (0.118, -0.28, -0.02), "foot": (0.132, -0.43, -0.06)},
              "tips": {"pelvis": (0, 0.06, -0.01), "spine": (0, 0.20, -0.02), "chest": (0, 0.33, -0.03), "head": (0, 0.50, 0.0),
                       "arm": "fore", "fore": "hand", "hand": (0.385, -0.07, 0.005), "thigh": "shin", "shin": "foot",
                       "foot": (0.15, -0.49, 0.07)},
              "radius": {"pelvis": 0.15, "spine": 0.15, "chest": 0.15, "head": 0.065, "arm": 0.055, "fore": 0.045, "hand": 0.035,
                         "thigh": 0.075, "shin": 0.055, "foot": 0.04},
              "arm_line": (0.175, 0.03, 0.22), "leg_top": -0.07, "arm_rest": 38}}
RIGS["e"] = {"joints": {"pelvis": (0, 0.015, -0.01), "spine": (0, 0.105, -0.01), "chest": (0, 0.235, -0.02), "head": (0, 0.38, -0.01),
                         "arm": (0.13, 0.31, -0.025), "fore": (0.235, 0.17, -0.03), "hand": (0.31, 0.055, 0.0),
                         "thigh": (0.075, -0.015, -0.015), "shin": (0.095, -0.22, -0.02), "foot": (0.12, -0.45, -0.035)},
              "tips": {"pelvis": (0, 0.09, -0.01), "spine": (0, 0.235, -0.02), "chest": (0, 0.34, -0.02), "head": (0, 0.50, 0.0),
                       "arm": "fore", "fore": "hand", "hand": (0.34, -0.04, 0.02), "thigh": "shin", "shin": "foot",
                       "foot": (0.14, -0.49, 0.07)},
              "radius": {"pelvis": 0.11, "spine": 0.105, "chest": 0.13, "head": 0.065, "arm": 0.048, "fore": 0.038, "hand": 0.03,
                         "thigh": 0.06, "shin": 0.042, "foot": 0.035},
              "arm_line": (0.11, 0.12, 0.29), "leg_top": -0.015, "arm_rest": 34}
THIN = {"joints": dict(JOINTS), "tips": dict(TIPS), "radius": dict(RADIUS), "arm_line": ARM_LINE, "leg_top": LEG_TOP,
        "arm_rest": ARM_REST}


def use_rig(letter):
    """The skeleton tables for this zombie (the thin man's unless RIGS has its own)."""
    global ARM_LINE, LEG_TOP, ARM_REST
    rig = RIGS.get(letter, THIN)
    for table, key in ((JOINTS, "joints"), (TIPS, "tips"), (RADIUS, "radius")):
        table.clear()
        table.update(rig[key])
    for b, t in list(TIPS.items()):
        if isinstance(t, str):
            TIPS[b] = JOINTS[t]
    ARM_LINE, LEG_TOP, ARM_REST = rig["arm_line"], rig["leg_top"], rig["arm_rest"]


# ---------------------------------------------------------------- the mesh

def load_glb(path):
    """Vertices, triangles and vertex colours (0-255, as seen) of a one-mesh .glb."""
    d = open(path, "rb").read()
    n = struct.unpack("<I", d[12:16])[0]
    j, b = json.loads(d[20:20 + n]), d[28 + n:]
    kinds = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}

    def read(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        t, k = np.dtype(kinds[a["componentType"]]), {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.ndarray((a["count"], k), t, b, v.get("byteOffset", 0) + a.get("byteOffset", 0),
                          (v.get("byteStride", t.itemsize * k), t.itemsize)).copy()
    p = j["meshes"][0]["primitives"][0]
    col = read(p["attributes"]["COLOR_0"])[:, :3].astype(float)
    return (read(p["attributes"]["POSITION"]).astype(float), read(p["indices"]).reshape(-1, 3).astype(int),
            np.clip(col, 0, 1) ** (1 / 2.2) * 255)


def at(table, bone):
    x, y, z = table[bone[0]]
    return np.array((x * (bone[1] or 1), y, z))


class Body:
    def __init__(self, name):
        self.v, self.f, col = load_glb(os.path.join(SRC, "zombie_%s.glb" % name))
        self.v[:, 1] -= self.v[:, 1].min() + 0.5            # feet at -0.5
        self.w = self.weights()
        rng = np.random.default_rng(7)
        t = self.v[self.f]
        area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
        self.tri = rng.choice(len(self.f), POINTS, p=area / area.sum())
        u = rng.random((POINTS, 2))
        u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
        self.bary = np.c_[1 - u.sum(1), u]
        self.col = (col[self.f[self.tri]] * self.bary[..., None]).sum(1)
        self.part = self.w.argmax(1)                        # each vertex's main bone (torn apart: one piece per bone)

    def weights(self):
        """Vertex x bone: how much each bone moves a vertex."""
        v, d = self.v, np.full((len(self.v), len(BONES)), 99.0)
        for k, b in enumerate(BONES):
            p, q = at(JOINTS, b), at(TIPS, b)
            t = np.clip(((v - p) @ (q - p)) / ((q - p) @ (q - p)), 0, 1)
            d[:, k] = np.linalg.norm(v - p - t[:, None] * (q - p), axis=1) / RADIUS[b[0]]
            if b[1]:
                d[v[:, 0] * b[1] < -0.012, k] = 99          # a limb never moves the other side
            # arms: past the line from armpit to hip, and nothing else out there
            out = np.abs(v[:, 0]) - (ARM_LINE[0] + np.clip(ARM_LINE[2] - v[:, 1], 0, 1) * ARM_LINE[1])
            if b[0] in ("arm", "fore", "hand"):
                d[:, k] += np.clip(-out, 0, 1) * 60
                continue
            d[:, k] += np.clip(out - 0.02, 0, 1) * 90 * ((v[:, 1] < 0.2) & (v[:, 1] > -0.09))
            if b[0] in ("thigh", "shin", "foot"):
                d[:, k] += np.clip(v[:, 1] - LEG_TOP, 0, 1) * 60
        w = np.exp(-(d - d.min(1, keepdims=True)) * STIFF)
        return w / w.sum(1, keepdims=True)

    def posed(self, pose):
        """The vertices in a pose; the lowest one on the floor (y 0), or the hips at pose["place"] if it has one
        (the floor is still y 0: what is under it isn't drawn)."""
        mats = joints(pose)
        out = np.zeros_like(self.v)
        for k, b in enumerate(BONES):
            r, t = mats[b]
            out += self.w[:, k:k + 1] * ((self.v - at(JOINTS, b)) @ r.T + t)
        if "place" in pose:
            return out
        out = out @ turn(*pose.get("root", (0, 0, 0))).T
        out[:, 1] -= np.percentile(out[:, 1], 0.02)
        return out


def joints(pose):
    """Each bone's turn and joint position in a pose."""
    mats = {}
    for b in BONES:
        par = PARENT[b[0]]
        x, y, z = pose.get(b, (0, 0, 0))
        if b[0] == "thigh":                             # leg angles are from upright, however the hips tilt
            x -= pose.get(("pelvis", 0), (0, 0, 0))[0]
        r, o = turn(x, y, z), at(JOINTS, b)
        if par is None:
            mats[b] = (r, np.array(pose.get("place", o + pose.get("move", (0, 0, 0))), float))
        else:
            pb = (par, 0 if par in MIDDLE else b[1])
            pr, pt = mats[pb]
            mats[b] = (pr @ r, pr @ (o - at(JOINTS, pb)) + pt)
    return mats


def turn(x, y, z):
    x, y, z = np.radians((x, y, z))
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return (np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
            @ np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]))


# ---------------------------------------------------------------- the animations

def legs(pose, s, thigh, knee, out=0, foot=None):
    """Thigh angle (- = forward), knee bend, spread; the foot stays flat unless given."""
    pose["thigh", s] = (thigh, 0, out * s)
    pose["shin", s] = (knee, 0, 0)
    pose["foot", s] = (-(thigh + knee) * 0.85 if foot is None else foot, 0, 0)


def arms(pose, s, swing, elbow, out=0, hand=0, twist=0):
    """Arm angle (- = raised forward), elbow bend, out = degrees away from hanging straight down."""
    pose["arm", s] = (swing, twist * s, (out - ARM_REST) * s)
    pose["fore", s] = (-elbow, 0, 0)
    pose["hand", s] = (-hand, 0, 0)


def trunk(pose, lean, yaw=0, side=0, head=0, look=0, tilt=0, hips=0):
    """lean = how far the back bends forward; the head's own angles on top (head: - = face up)."""
    pose["pelvis", 0] = (lean * 0.25, hips, 0)
    pose["spine", 0] = (lean * 0.35, yaw * 0.4, side * 0.5)
    pose["chest", 0] = (lean * 0.40, yaw * 0.6 - hips, side * 0.5)
    pose["head", 0] = (head, look, tilt)


def sin(p, at=0.0):
    return math.sin(2 * math.pi * (p + at))


def walk_legs(pose, p, s, reach, knee, lift, base, out=0):
    """One leg through a step: p 0..1; it swings forward while its knee folds (lift), then carries him back."""
    q = p + (0.5 if s < 0 else 0)
    swing = max(0.0, sin(q, 0.25))
    legs(pose, s, base - reach * sin(q), knee + lift * swing, out)


class Shambler:
    """a: undershirt. A slow, slack lurch from side to side, arms hanging."""

    def idle(self, p):
        o = {}
        trunk(o, 20 + 2 * sin(p), yaw=5 * sin(p), side=5 * sin(p), head=-14 + 5 * sin(p, 0.2), look=8 * sin(p, 0.1),
              tilt=12 + 5 * sin(p, 0.3))
        legs(o, 1, -10, 18, 4)
        legs(o, -1, 2, 12, 5)
        arms(o, 1, -20 + 5 * sin(p, 0.1), 16, 6, 12)
        arms(o, -1, -24 - 5 * sin(p, 0.25), 26 + 4 * sin(p), 4, 18)
        return o

    def walk(self, p):
        o = {}
        trunk(o, 24 + 4 * sin(2 * p), yaw=12 * sin(p), side=9 * sin(p, 0.2), head=-18 - 4 * sin(2 * p), look=-8 * sin(p),
              tilt=12 * sin(p, 0.35), hips=-7 * sin(p))
        for s in (1, -1):
            walk_legs(o, p, s, 23, 10, 36, -10, 3)
            arms(o, s, -26 + 15 * sin(p + (0.5 if s < 0 else 0)), 20 + 8 * sin(p, 0.3 * s), 7, 14)
        return o

    def attack(self, k):
        """The right arm up and over, clawing down."""
        o = {}
        lean, yaw, arm, elbow, out, head = [(10, -24, -85, 75, 30, -4), (2, -38, -150, 70, 22, -12), (34, 26, -82, 16, 4, -16),
                                            (44, 40, -38, 14, -14, -6), (30, 16, -28, 24, 2, 4)][k]
        trunk(o, lean, yaw=yaw, head=head, look=-yaw * 0.5, hips=yaw * 0.3)
        legs(o, 1, -24 if k > 1 else -8, 26 if k > 1 else 18, 5)
        legs(o, -1, 14 if k > 1 else 2, 16, 6)
        arms(o, -1, arm, elbow, out, 24 if k < 2 else -8)
        arms(o, 1, -20 - 8 * k, 40, 14, 20)
        return o

    def pain(self):
        o = {}
        trunk(o, -6, yaw=26, side=-12, head=-24, look=16, tilt=-16)
        legs(o, 1, -14, 26, 6)
        legs(o, -1, 12, 18, 8)
        arms(o, 1, -42, 62, 30, 20)
        arms(o, -1, 6, 42, 38, 10)
        return o

    def death(self, k):
        """The knees give way and he drops on his face, head toward the viewer."""
        o = {}
        t = [0.0, 0.25, 0.5, 0.75, 0.95, 1.0, 1.0][k]
        kneel = [10, 45, 88, 92, 46, 14, 10][k]
        fall = [0, 0, 8, 34, 68, 84, 86][k]
        trunk(o, [-4, 22, 34, 30, 8, 2, 2][k], yaw=10 * (1 - t), head=[-16, 20, 26, 6, -22, -18, -14][k], tilt=14 * t, look=30 * t)
        legs(o, 1, [-12, -38, -14, -2, -2, 0, 0][k], [24, 86, 104, kneel, kneel, 14, 10][k], 4 + 8 * t, 20 + 30 * t)
        legs(o, -1, [4, -20, -4, 4, 2, 2, 2][k], [20, 84, 104, kneel, kneel * 0.7, 20, 18][k], 5 + 10 * t, 20 + 30 * t)
        arms(o, 1, [-30, -20, -24, -70, -120, -150, -152][k], [40, 20, 14, 30, 40, 34, 34][k], 8 + 30 * t)
        arms(o, -1, [-12, -10, -18, -60, -80, -60, -58][k], [30, 18, 12, 20, 30, 40, 40][k], 8 + 46 * t)
        o["root"] = (fall, 0, 0)
        return o


class Limper:
    """b: half a jacket. Drags a stiff right leg, one arm held out in front; twitches when he stands."""

    def idle(self, p):
        o = {}
        jerk = [0, 0, 1, -0.6, 0.2, 0][int(p * 6 + 0.01) % 6]
        trunk(o, 14 + 2 * sin(p), yaw=-14 + 5 * jerk, side=-10 + 2 * sin(p), head=2 - 10 * jerk, look=14 + 24 * jerk,
              tilt=-20 + 14 * jerk)
        legs(o, 1, -14, 26, 5)
        legs(o, -1, 6, 3, 8)
        arms(o, 1, -34 + 3 * sin(p) - 8 * jerk, 62 + 10 * jerk, 2, 36)
        arms(o, -1, -4 + 3 * sin(p, 0.3), 8, 12, 6)
        return o

    def walk(self, p):
        o = {}
        drag = sin(p, 0.5)                                  # the bad leg's swing, short and stiff
        trunk(o, 18 + 6 * sin(p, 0.1), yaw=-12 + 10 * sin(p), side=-9 + 11 * sin(p, 0.55), head=-2 + 6 * sin(p, 0.3),
              look=12 - 8 * sin(p), tilt=-12 + 12 * sin(p, 0.6), hips=8 * sin(p))
        walk_legs(o, p, 1, 25, 12, 42, -13, 3)
        legs(o, -1, 8 - 13 * drag, 5 + 5 * max(0, sin(p, 0.75)), 9, 4)
        arms(o, 1, -66 + 7 * sin(p, 0.2), 32 + 8 * sin(p, 0.4), 0, 14 + 10 * sin(p))
        arms(o, -1, 6 - 8 * drag, 8, 14, 8)
        return o

    def attack(self, k):
        """Throws himself forward with both arms to grab and bite."""
        o = {}
        lean, arm, elbow, out, head = [(4, -60, 70, 24, -6), (-8, -84, 92, 34, -18), (36, -112, 12, 14, -34),
                                       (46, -100, 46, -16, -16), (28, -60, 46, 4, -4)][k]
        trunk(o, lean, yaw=-8 + 6 * k, head=head, look=6, tilt=-10 + 6 * k)
        legs(o, 1, -30 if k > 1 else -12, 32 if k > 1 else 24, 5)
        legs(o, -1, 20 if k > 1 else 6, 6, 8)
        arms(o, 1, arm, elbow, out, 10)
        arms(o, -1, arm + 8, elbow * 0.9, out + 4, 10)
        return o

    def pain(self):
        o = {}
        trunk(o, 34, yaw=-24, side=14, head=16, look=-20, tilt=18)
        legs(o, 1, -22, 42, 5)
        legs(o, -1, 2, 10, 10)
        arms(o, 1, -44, 96, 4, 30)
        arms(o, -1, -30, 70, 20, 20)
        return o

    def death(self, k):
        """Thrown over backward, feet toward the viewer."""
        o = {}
        t = [0.0, 0.2, 0.45, 0.7, 0.92, 1.0, 1.0][k]
        trunk(o, [-10, -22, -20, -8, 6, 2, 0][k], yaw=-16 * (1 - t), head=[-26, -24, 4, 22, 20, -6, -8][k], tilt=-14, look=-24 * t)
        legs(o, 1, [-12, -28, -44, -50, -34, -14, -8][k], [20, 44, 62, 66, 44, 22, 14][k], 6 + 8 * t, 10)
        legs(o, -1, [4, -8, -18, -22, -12, -4, -2][k], [6, 12, 16, 18, 10, 4, 4][k], 8 + 8 * t, 14)
        arms(o, 1, [-50, -84, -100, -84, -40, -4, 2][k], [60, 40, 26, 20, 16, 8, 6][k], 10 + 48 * t)
        arms(o, -1, [-20, -60, -80, -64, -24, 0, 2][k], [30, 24, 20, 16, 14, 6, 6][k], 12 + 56 * t)
        o["root"] = (-[0, 8, 26, 52, 78, 88, 89][k], 0, 0)
        return o


class Stalker:
    """c: bare chest, rags. Low and quick, knees bent, claws spread; looks about and breathes hard."""

    def idle(self, p):
        o = {}
        trunk(o, 46 + 5 * sin(p), yaw=6 * sin(p), head=-34 - 3 * sin(p), look=26 * sin(p, 0.05), tilt=8 * sin(p, 0.3))
        legs(o, 1, -44 - 3 * sin(p), 66 + 5 * sin(p), 9)
        legs(o, -1, -26 - 3 * sin(p), 62 + 5 * sin(p), 10)
        arms(o, 1, -44 + 4 * sin(p, 0.15), 42 + 6 * sin(p, 0.3), 24, 22)
        arms(o, -1, -48 + 4 * sin(p, 0.65), 46 - 6 * sin(p, 0.3), 26, 22)
        return o

    def walk(self, p):
        o = {}
        trunk(o, 50 + 3 * sin(2 * p), yaw=15 * sin(p), side=4 * sin(p), head=-40, look=-12 * sin(p), tilt=5 * sin(p, 0.25),
              hips=-9 * sin(p))
        for s in (1, -1):
            walk_legs(o, p, s, 29, 38, 44, -36, 6)
            arms(o, s, -52 + 24 * sin(p + (0.5 if s < 0 else 0)), 48 - 12 * sin(p + (0.5 if s < 0 else 0)), 20, 18)
        return o

    def attack(self, k):
        """Springs up with both claws wide and rakes them together."""
        o = {}
        lean, arm, elbow, out, head, knee = [(50, -30, 70, 44, -36, 74), (22, -72, 56, 74, -28, 40), (28, -86, 22, 40, -30, 26),
                                             (48, -72, 24, -20, -34, 34), (48, -52, 44, 8, -36, 56)][k]
        trunk(o, lean, yaw=[-10, -16, 4, 20, 8][k], head=head, look=[8, 12, 0, -12, -4][k])
        legs(o, 1, -knee * 0.75, knee, 8)
        legs(o, -1, 14 - knee * 0.35, knee * 0.8, 10)
        arms(o, 1, arm, elbow, out, 16)
        arms(o, -1, arm - 8, elbow, out + 6, 16)
        return o

    def pain(self):
        o = {}
        trunk(o, 20, yaw=-30, side=10, head=-30, look=-14, tilt=20)
        legs(o, 1, -36, 60, 8)
        legs(o, -1, -8, 46, 12)
        arms(o, 1, -20, 70, 54, 20)
        arms(o, -1, -70, 80, 30, 30)
        return o

    def death(self, k):
        """Spins round and crumples on his side, lying across the view."""
        o = {}
        t = [0.0, 0.2, 0.45, 0.7, 0.92, 1.0, 1.0][k]
        trunk(o, [14, 30, 44, 46, 36, 26, 24][k], yaw=20 * (1 - t), head=[-26, -4, 10, 14, 10, 2, 0][k], tilt=-10 * t)
        legs(o, 1, [-34, -58, -70, -64, -48, -38, -36][k], [56, 94, 112, 100, 74, 60, 58][k], 8 - 14 * t, 10)
        legs(o, -1, [-10, -34, -50, -44, -22, -10, -8][k], [44, 88, 106, 88, 48, 30, 28][k], 8 - 4 * t, 14)
        arms(o, 1, [-20, -46, -50, -60, -70, -74, -74][k], [60, 50, 40, 36, 34, 30, 30][k], 26 - 40 * t)
        arms(o, -1, [-50, -60, -44, -40, -50, -60, -60][k], [60, 56, 44, 30, 22, 18, 18][k], 20 - 10 * t)
        o["root"] = (0, 0, [0, 6, 20, 46, 76, 88, 90][k])
        o["spin"] = [0, 8, 14, 18, 20, 20, 20][k]
        return o


class Bloater:
    """d: the fat one, in torn shorts. Wheezes and sways; waddles from foot to foot, arms out from the belly; rears back and
    spews acid (the attack: zscript SurvZombieBloater fires on its third frame)."""

    def idle(self, p):
        o = {}
        trunk(o, 8 + 3 * sin(p), yaw=5 * sin(p), side=4 * sin(p, 0.2), head=-6 + 5 * sin(p, 0.1), look=12 * sin(p, 0.05),
              tilt=7 * sin(p, 0.3))
        legs(o, 1, -4, 8, 3)
        legs(o, -1, 4, 6, 3)
        arms(o, 1, -10 + 5 * sin(p), 22, 30 + 3 * sin(p), 10)
        arms(o, -1, -6 - 5 * sin(p, 0.3), 26, 32 - 3 * sin(p), 12)
        return o

    def walk(self, p):
        o = {}
        trunk(o, 10 + 3 * sin(2 * p), yaw=9 * sin(p), side=11 * sin(p, 0.25), head=-8 + 3 * sin(2 * p), look=-6 * sin(p),
              tilt=-8 * sin(p, 0.25), hips=-6 * sin(p))
        for s in (1, -1):
            walk_legs(o, p, s, 17, 8, 28, -4, 4)
            arms(o, s, -12 + 14 * sin(p + (0.5 if s < 0 else 0)), 24, 32 + 4 * sin(p, 0.25 * s), 10)
        return o

    def attack(self, k):
        """Rears back with a heave, then lurches forward with his mouth wide and spews; straightens."""
        o = {}
        lean, head, arm, out, front, back = [(-6, -22, 10, 44, -6, 6), (-14, -34, 22, 50, -8, 10), (30, 18, 26, 46, -24, 18),
                                             (38, 24, 20, 44, -26, 20), (16, 4, 0, 34, -12, 10)][k]
        trunk(o, lean, yaw=[4, 6, -4, -6, 0][k], head=head, look=[0, 4, 0, -2, 0][k])
        legs(o, 1, front, 14 + abs(front) * 0.4, 5)
        legs(o, -1, back, 8, 5)
        arms(o, 1, arm, 30, out, 16)
        arms(o, -1, arm + 6, 34, out + 2, 16)
        return o

    def pain(self):
        o = {}
        trunk(o, -10, yaw=22, side=-10, head=-22, look=14, tilt=-14)
        legs(o, 1, -10, 18, 5)
        legs(o, -1, 10, 10, 6)
        arms(o, 1, -36, 60, 44, 20)
        arms(o, -1, 4, 40, 50, 10)
        return o

    def death(self, k):
        """Topples over backward like a felled tree, feet toward the viewer; the belly heaves up."""
        o = {}
        t = [0.0, 0.2, 0.45, 0.7, 0.92, 1.0, 1.0][k]
        trunk(o, [-8, -16, -14, -6, 4, 2, 0][k], yaw=-12 * (1 - t), head=[-24, -26, -4, 16, 18, -4, -6][k], tilt=-10, look=-20 * t)
        legs(o, 1, [-6, -18, -34, -44, -30, -12, -8][k], [12, 30, 44, 50, 34, 16, 10][k], 4 + 8 * t, 8)
        legs(o, -1, [4, -6, -14, -18, -10, -4, -2][k], [6, 10, 14, 16, 10, 4, 4][k], 5 + 8 * t, 10)
        arms(o, 1, [-30, -60, -74, -64, -36, -6, 0][k], [40, 34, 28, 22, 16, 8, 6][k], 32 + 12 * t)
        arms(o, -1, [-14, -44, -60, -50, -20, 0, 2][k], [30, 28, 24, 18, 14, 6, 6][k], 34 + 14 * t)
        o["root"] = (-[0, 8, 26, 52, 78, 88, 89][k], 0, 0)
        return o


class Charger:
    """e: a broad zombie that drops one shoulder, then sprints straight at its target."""

    def idle(self, p):
        o = {}
        trunk(o, 16 + 3 * sin(p), yaw=5 * sin(p), side=3 * sin(p, 0.2), head=-18 + 3 * sin(p, 0.1),
              look=8 * sin(p, 0.1), tilt=5 * sin(p, 0.3))
        legs(o, 1, -8, 18, 5)
        legs(o, -1, 4, 14, 5)
        arms(o, 1, -22 + 4 * sin(p), 36 + 4 * sin(p), 18, 12)
        arms(o, -1, -18 - 4 * sin(p, 0.3), 34, 18, 12)
        return o

    def walk(self, p):
        o = {}
        trunk(o, 30 + 4 * sin(2 * p), yaw=9 * sin(p), side=5 * sin(p), head=-28, look=-8 * sin(p),
              tilt=4 * sin(p, 0.25), hips=-5 * sin(p))
        for s in (1, -1):
            walk_legs(o, p, s, 24, 20, 36, -12, 5)
            arms(o, s, -38 + 20 * sin(p + (0.5 if s < 0 else 0)), 42 + 8 * sin(p, 0.3),
                 20, 12 + 6 * sin(p))
        return o

    def windup(self, k):
        o = {}
        lean, knee, arm, elbow, head, side = [
            (-4, 20, -12, 38, -20, 0),
            (12, 32, -40, 54, -34, 8),
            (52, 54, -96, 82, -52, 26),
        ][k]
        trunk(o, lean, yaw=[0, -4, -8][k], side=side, head=head, look=4, tilt=-4)
        legs(o, 1, [-10, -20, -34][k], knee, 7)
        legs(o, -1, [4, 10, 18][k], knee - 4, 7)
        arms(o, 1, arm, elbow, 8, 10)
        arms(o, -1, arm + 8, elbow - 4, 10, 12)
        return o

    def charge(self, k):
        p = k / 8
        o = {}
        trunk(o, 80 + 4 * sin(2 * p), yaw=8 * sin(p), side=24 + 3 * sin(p), head=-62, look=-8 * sin(p),
              tilt=4 * sin(p, 0.25), hips=-10 * sin(p))
        for s in (1, -1):
            phase = p + (0.5 if s < 0 else 0)
            walk_legs(o, p, s, 39, 54, 60, -42, 8)
            arms(o, s, -62 + 20 * sin(2 * math.pi * phase), 72 + 10 * sin(2 * math.pi * phase),
                 -6, 8)
        return o

    def pain(self):
        o = {}
        trunk(o, -4, yaw=20, side=-14, head=-30, look=18, tilt=-16)
        legs(o, 1, -18, 32, 8)
        legs(o, -1, 10, 18, 8)
        arms(o, 1, -42, 74, 26, 22)
        arms(o, -1, 4, 46, 34, 10)
        return o

    def death(self, k):
        o = {}
        t = [0.0, 0.2, 0.45, 0.7, 0.92, 1.0, 1.0][k]
        trunk(o, [-4, -18, -20, -8, 6, 2, 0][k], yaw=-14 * (1 - t),
              head=[-18, -22, 4, 22, 20, -6, -8][k], tilt=-12, look=-20 * t)
        legs(o, 1, [-10, -28, -44, -50, -34, -14, -8][k], [18, 42, 62, 66, 44, 22, 14][k], 8 + 8 * t, 12)
        legs(o, -1, [4, -8, -18, -22, -12, -4, -2][k], [8, 14, 18, 20, 12, 6, 4][k], 10 + 8 * t, 16)
        arms(o, 1, [-42, -76, -92, -74, -36, -4, 2][k], [54, 38, 28, 22, 16, 8, 6][k], 24 + 42 * t)
        arms(o, -1, [-18, -54, -76, -60, -24, 0, 2][k], [36, 26, 22, 18, 14, 6, 6][k], 28 + 48 * t)
        o["root"] = (-[0, 8, 26, 52, 78, 88, 89][k], 0, 0)
        return o


# ---------------------------------------------------------------- climbing out of the floor

def plant(pose, bone, spot, point, palm=(0, 1, 0)):
    """Bends an arm or leg (bone = ("hand", s) or ("foot", s)) so that its wrist / ankle stands on spot, the
    hand / foot pointing along point, a hand's back facing palm (up: palm down). Starts from the angles the pose has and stays near them."""
    kind, s = bone
    up, mid = ("arm", "fore") if kind == "hand" else ("thigh", "shin")
    first = np.array(list(pose[up, s]) + [pose[mid, s][0]] + [pose[kind, s][0], pose[kind, s][2], 0, 0], float)
    low, high = (-165, -2) if kind == "hand" else (2, 150)  # an elbow folds one way, a knee the other
    first[3] = np.clip(first[3], low + 1, high - 1)
    tip = at(TIPS, bone) - at(JOINTS, bone)
    tip /= np.linalg.norm(tip)
    point = np.array(point, float) / np.linalg.norm(point)

    back = np.array((s, 0, 0)) - tip * tip[0] * s           # the back of a hanging hand faces away from him
    back *= (kind == "hand") * 1.6 / np.linalg.norm(back)
    want = np.array(palm, float) / np.linalg.norm(palm) * np.linalg.norm(back)

    def put(a):
        pose[up, s], pose[mid, s], pose[kind, s] = tuple(a[:3]), (a[3], a[6], 0), (a[4], a[7], a[5])

    def off(a):
        put(a)
        r, o = joints(pose)[bone]
        return np.r_[(o - spot) * 40, (r @ tip - point) * 2.5, r @ back - want,
                     (a - first) * (0.004, 0.008, 0.004, 0.003, 0.002, 0.010, 0.004, 0.004)]
    lim = np.array([(-260, 260), (-110, 110), (-160, 160), (low, high), (-95, 95), (-40, 40), (-80, 80), (-80, 80)], float)
    put(least_squares(off, np.clip(first, lim[:, 0] + 0.5, lim[:, 1] - 0.5), bounds=(lim[:, 0], lim[:, 1])).x)


def climb(up, back, lean, hands, feet, head=0, yaw=0, side=0, look=0, tilt=0, hips=None, x=0):
    """One pose on the way out of the hole. up / back: the hips' height over the floor and how far behind the
    hands' edge; lean: the trunk; hands / feet (his left, his right): ("up", swing, elbow, out) = free in the
    air, or (x, z[, y]) = planted there; a foot None = hanging below."""
    o = {"place": (x, up, -back)}
    trunk(o, lean, yaw=yaw, side=side, head=head, look=look, tilt=tilt)
    for part, share in (("pelvis", 0.5), ("spine", 0.28), ("chest", 0.22)):    # he folds at the hips, more than a walker
        o[part, 0] = (lean * share,) + o[part, 0][1:]
    if hips is not None:                                    # lying: the hips tilt, not the back
        o["pelvis", 0] = (hips, 0, 0)
    for s, h in zip((1, -1), hands):
        if h[0] == "up":
            arms(o, s, h[1] - lean, h[2], h[3], h[4] if len(h) > 4 else -10)
        else:
            arms(o, s, -50 - lean, 70, 45, -40)
            plant(o, ("hand", s), (h[0] * s, h[2] if len(h) > 2 else 0.022, h[1]), (0.25 * s, -0.12, 1))
    for s, f in zip((1, -1), feet):
        legs(o, s, -8 if f is None else -70, 20 if f is None else 100, 4 if f is None else 14, 40 if f is None else 0)
        if f is not None:
            plant(o, ("foot", s), (f[0] * s, f[2] if len(f) > 2 else 0.052, f[1]), (0.25 * s, -0.35, 1))
    return o


def rise_a():
    """Shambler: one hand gropes out, then the other; he heaves himself up on both arms, a knee, a foot."""
    R, L = (0.21, 0.06), (0.22, 0.08)                       # where his right and left hand hold on
    n = None
    return [climb(-0.58, 0, 6, (("up", 0, 10, 20), ("up", -172, 8, 14)), (n, n), 30),
            climb(-0.42, 0, 8, (("up", 0, 10, 20), ("up", -176, 22, 24, 30)), (n, n), 34, yaw=-12),
            climb(-0.44, 0, 10, (("up", -170, 30, 16, 20), R), (n, n), 30, yaw=14, side=-6),
            climb(-0.35, 0, 8, (L, R), (n, n), 14, side=-8, tilt=10),
            climb(-0.26, 0, 6, (L, R), (n, n), -4, side=8, look=-12, tilt=14),
            climb(-0.17, 0.01, 10, (L, R), (n, n), -12, yaw=8, side=6, look=10, tilt=12),
            climb(-0.08, 0.04, 22, (L, R), (n, n), 10, yaw=-6, side=-7, tilt=-8),
            climb(0.02, 0.08, 36, (L, R), (n, n), -22, side=5, tilt=12),
            climb(0.10, 0.12, 72, (L, R), ((0.13, 0.0), n), -44, side=-9, look=10, tilt=12),
            climb(0.18, 0.14, 94, (L, R), ((0.13, 0.0), n), -44, side=-6, tilt=14),
            climb(0.23, 0.15, 104, (L, R), ((0.13, 0.0), (0.10, -0.12)), -52, tilt=8),
            climb(0.34, 0.09, 66, (("up", -32, 24, 8), (0.17, 0.12, 0.20)), ((0.12, 0.0), (0.10, -0.10)), -20, yaw=-10, tilt=14),
            climb(0.44, 0.05, 36, (("up", -24, 18, 8), ("up", -30, 26, 8)), ((0.11, 0.0), (0.10, -0.06)), -18, yaw=-4, side=5, tilt=14),
            climb(0.49, 0.04, 26, (("up", -20, 16, 7), ("up", -26, 22, 6)), ((0.10, 0.01), (0.10, -0.03)), -18, side=2, tilt=12)]


def rise_b():
    """Limper: hauls himself out over the edge on his belly, crawls on his good arm, then gets up on his good leg."""
    n = None
    return [climb(-0.58, 0, 4, (("up", -170, 14, 12), ("up", 0, 10, 10)), (n, n), 30),
            climb(-0.43, 0, 8, (("up", -165, 34, 22, 40), ("up", 0, 10, 10)), (n, n), 34, yaw=14, tilt=-12),
            climb(-0.40, 0, 14, ((0.20, 0.12), ("up", -150, 60, 20, 20)), (n, n), 24, yaw=-12, side=8),
            climb(-0.31, 0, 14, ((0.20, 0.12), (0.20, 0.06)), (n, n), -6, side=9, tilt=-18, look=10),
            climb(-0.21, 0, 18, ((0.20, 0.12), (0.20, 0.06)), (n, n), -14, side=-8, tilt=-22, look=14),
            climb(-0.11, 0, 34, ((0.22, 0.16), (0.21, 0.10)), (n, n), -26, yaw=-8, tilt=-16),
            climb(-0.02, 0.05, 66, ((0.20, 0.36), (0.21, 0.18)), (n, n), -44, yaw=-10, side=6, tilt=-18),
            climb(0.04, 0.08, 34, ((0.12, 0.42), (0.21, 0.16)), (n, n), -50, yaw=10, side=8, tilt=-20, hips=58),
            climb(0.07, 0.04, 30, ((0.19, 0.24), (0.14, 0.34)), (n, n), -54, yaw=-12, side=-8, tilt=14, look=-12, hips=60),
            climb(0.12, 0.07, 80, ((0.20, 0.20), (0.20, 0.18)), ((0.14, 0.02), n), -52, side=-8, tilt=-14),
            climb(0.20, 0.13, 98, ((0.21, 0.14), (0.19, 0.14)), ((0.13, 0.02), (0.22, -0.22)), -52, side=-10, tilt=-18),
            climb(0.32, 0.09, 64, (("up", -50, 40, 8), (0.18, 0.10, 0.16)), ((0.11, 0.02), (0.18, -0.12)), -18, side=-12, tilt=-18, look=8),
            climb(0.43, 0.05, 34, (("up", -56, 46, 4), ("up", -10, 10, 14)), ((0.10, 0.02), (0.15, -0.07)), -8, yaw=-10, side=-11, tilt=-18, look=12),
            climb(0.49, 0.03, 20, (("up", -58, 46, 2), ("up", -4, 8, 13)), ((0.10, 0.02), (0.13, -0.03)), -2, yaw=-12, side=-10, tilt=-16, look=12)]


def rise_c():
    """Stalker: both claws burst out at once, he vaults up between them and lands in a crouch, ready to spring."""
    n, H = None, (0.25, 0.10)
    return [climb(-0.58, 0, 4, (("up", -168, 14, 18), ("up", -168, 10, 18)), (n, n), 30),
            climb(-0.40, 0, 4, (("up", -160, 40, 34, 40), ("up", -164, 34, 32, 40)), (n, n), -10),
            climb(-0.33, 0, 10, (H, H), (n, n), -22, look=-14),
            climb(-0.20, 0, 16, (H, H), (n, n), 14, look=10),
            climb(-0.05, 0.03, 26, (H, H), (n, n), -24, side=5),
            climb(0.09, 0.11, 66, (H, H), ((0.16, 0.0, 0.0), n), -56, side=-5),
            climb(0.22, 0.15, 98, (H, H), ((0.18, 0.03), (0.16, -0.10, 0.16)), -74, yaw=8),
            climb(0.17, 0.13, 92, ((0.26, 0.12), (0.22, 0.16)), ((0.18, 0.03), (0.18, -0.06)), -78, yaw=-6, look=14, tilt=10),
            climb(0.25, 0.13, 82, (("up", -40, 60, 40, 20), (0.23, 0.14)), ((0.17, 0.03), (0.17, -0.06)), -62, yaw=-14, look=-10),
            climb(0.34, 0.08, 62, (("up", -44, 50, 28, 20), ("up", -44, 56, 32, 20)), ((0.15, 0.03), (0.15, -0.05)), -40, yaw=-4)]


def rise_d():
    """Bloater: a hand slaps onto the floor, then the other; he drags his belly up over the edge, gets a foot under him and
    heaves himself up."""
    R, L = (0.30, 0.07), (0.31, 0.09)
    n = None
    return [climb(-0.56, 0, 6, (("up", 0, 10, 40), ("up", -172, 8, 40)), (n, n), 26),
            climb(-0.42, 0, 8, (("up", 0, 10, 40), ("up", -176, 22, 46, 30)), (n, n), 30, yaw=-12),
            climb(-0.42, 0, 10, (("up", -170, 30, 40, 20), R), (n, n), 26, yaw=14, side=-6),
            climb(-0.34, 0, 10, (L, R), (n, n), 10, side=-8, tilt=10),
            climb(-0.25, 0, 10, (L, R), (n, n), -6, side=8, look=-12, tilt=12),
            climb(-0.16, 0.02, 16, (L, R), (n, n), -14, yaw=8, side=6, look=10, tilt=10),
            climb(-0.08, 0.05, 26, (L, R), (n, n), 6, yaw=-6, side=-7, tilt=-8),
            climb(0.01, 0.08, 40, (L, R), (n, n), -20, side=5, tilt=10),
            climb(0.08, 0.11, 64, (L, R), ((0.13, 0.02), n), -36, side=-8, look=10, tilt=10),
            climb(0.15, 0.12, 80, (L, R), ((0.13, 0.02), n), -36, side=-6, tilt=12),
            climb(0.20, 0.12, 86, (L, R), ((0.13, 0.02), (0.13, -0.12)), -40, tilt=8),
            climb(0.29, 0.07, 54, (("up", -30, 24, 34), (0.26, 0.12, 0.20)), ((0.13, 0.01), (0.13, -0.10)), -16, yaw=-10, tilt=12),
            climb(0.37, 0.04, 26, (("up", -20, 20, 32), ("up", -24, 24, 32)), ((0.13, 0.0), (0.13, -0.06)), -12, yaw=-4, side=5, tilt=10),
            climb(0.41, 0.03, 16, (("up", -14, 20, 30), ("up", -18, 22, 30)), ((0.13, 0.01), (0.13, -0.03)), -10, side=2, tilt=8)]


def rise_e():
    """Charger: shoulders and both fists rise over the edge before its legs haul the heavy frame up."""
    R, L = (0.25, 0.06), (0.27, 0.08)
    n = None
    return [climb(-0.58, 0, 6, (("up", -170, 12, 26), ("up", 0, 10, 26)), (n, n), 24),
            climb(-0.43, 0, 10, (("up", -166, 30, 30, 20), ("up", -2, 12, 28)), (n, n), 26, yaw=-8),
            climb(-0.39, 0, 14, (("up", -160, 38, 30, 16), R), (n, n), 18, yaw=8, side=-5),
            climb(-0.30, 0, 16, (L, R), (n, n), 2, side=-8, tilt=8),
            climb(-0.20, 0.01, 20, (L, R), (n, n), -10, yaw=6, side=6, tilt=10),
            climb(-0.08, 0.04, 30, (L, R), (n, n), 2, yaw=-4, side=-6, tilt=-8),
            climb(0.04, 0.09, 52, (L, R), ((0.15, 0.02), n), -28, side=5, tilt=8),
            climb(0.14, 0.12, 78, (L, R), ((0.15, 0.02), n), -42, side=-6, tilt=10),
            climb(0.25, 0.12, 88, (L, R), ((0.14, 0.02), (0.17, -0.12)), -42, tilt=8),
            climb(0.38, 0.05, 42, (("up", -26, 22, 28), ("up", -30, 26, 28)),
                  ((0.13, 0.01), (0.14, -0.05)), -18, side=3, tilt=8)]


RISE = {"a": rise_a, "b": rise_b, "c": rise_c, "d": rise_d, "e": rise_e}
ZOMBIES = {"a": Shambler(), "b": Limper(), "c": Stalker(), "d": Bloater(), "e": Charger()}
IDLE, WALK, ATTACK, DEATH, GIB = 6, 8, 5, 7, 8


# ---------------------------------------------------------------- drawing

def surface(body, q):
    """Where the body's surface points are, and their normals, with its vertices at q."""
    t = q[body.f[body.tri]]
    p = (t * body.bary[..., None]).sum(1)
    if getattr(body, "soft", False):                        # rounded: the light of the corners, not the triangles'
        c = np.cross(q[body.f[:, 1]] - q[body.f[:, 0]], q[body.f[:, 2]] - q[body.f[:, 0]])
        m = np.stack([sum(np.bincount(body.f[:, i], c[:, j], len(q)) for i in range(3)) for j in range(3)], 1)
        n = (m[body.f[body.tri]] * body.bary[..., None]).sum(1)
        return p, n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    return p, n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]


def render(body, v, angle, wounds=None, centre=None, points=None):
    """Colour and cover (both averaged down to sprite pixels) of the posed body, turned by angle degrees.
    wounds: a colour per surface point instead of the skin's (nan = keep). points: surface(body, v), when the same pose is
    drawn from several sides."""
    r = turn(0, angle, 0)
    p, n = surface(body, v @ r.T) if points is None else (points[0] @ r.T, points[1] @ r.T)
    back = n[:, 2] < 0
    n[back] *= -1
    col = body.col
    if wounds is not None:
        col = np.where(np.isnan(wounds), col, wounds)
        if getattr(body, "soft", False):                    # raw inside
            col = np.where(back[:, None], BLOOD[2 + body.tri % 3] * 0.8, col)
    lit = 0.50 + 0.78 * np.clip(n @ (LIGHT / np.linalg.norm(LIGHT)), 0, 1)
    x0 = 0.0 if centre is None else centre
    sx, sy = (p[:, 0] - x0) * PX_X * SUPER, p[:, 1] * PX_Y * SUPER
    half, high = HALF * SUPER, HIGH * SUPER
    x, y = (sx + half).astype(int), high - 1 - sy.astype(int)
    ok = (x >= 0) & (x < 2 * half) & (y >= 0) & (y < high)
    order = np.argsort(p[ok, 2], kind="stable")
    big, depth = np.zeros((high, 2 * half, 3)), np.full((high, 2 * half), -9.0)
    x, y = x[ok][order], y[ok][order]
    big[y, x] = (col[ok] * lit[ok, None])[order]
    depth[y, x] = p[ok, 2][order]
    # close pinholes, then darken creases: spots well behind what is around them
    hole = depth < -8
    near = ndimage.grey_dilation(depth, 3)
    fill = hole & (ndimage.uniform_filter((~hole).astype(float), 3) > 0.6)
    i = ndimage.distance_transform_edt(hole, return_distances=False, return_indices=True)
    big[fill], depth[fill] = big[i[0][fill], i[1][fill]], near[fill]
    solid = depth > -8
    d = np.where(solid, depth, 0)
    g = ndimage.gaussian_filter(d, 6) / np.maximum(ndimage.gaussian_filter(solid.astype(float), 6), 1e-6)
    big *= (1 - np.clip((g - d) * 9, 0, 0.5) * solid)[..., None]

    def down(a):
        return a.reshape(high // SUPER, SUPER, 2 * half // SUPER, SUPER, *a.shape[2:]).mean((1, 3))
    cover = down(solid.astype(float))
    return down(big * solid[..., None]) / np.maximum(cover, 1e-6)[..., None], cover


def tone(c, _kind=0):
    """A little more life in the flesh and contrast in the rags than the meshes' flat colours."""
    c = np.clip(c, 0, 255)
    m = c.mean()
    return np.clip(m + (c - m) * 1.18, 0, 255) / 255


def finish(rgb, cover):
    solid = cover >= 0.45
    lab, n = ndimage.label(solid, np.ones((3, 3)))          # no loose specks
    if n > 1:
        solid &= np.bincount(lab.ravel())[lab] >= 20
    return seated.paint(rgb, solid, np.zeros(solid.shape, int), tone) * solid[..., None], solid


def save(name, img, solid, colours):
    """Crop and write; the grab point is the middle of the canvas on the floor line."""
    ys, xs = np.nonzero(solid)
    y0, x0, x1 = ys.min(), xs.min(), xs.max() + 1
    q, s = img[y0:, x0:x1], solid[y0:, x0:x1]
    flat = q[s]
    q = np.zeros_like(q)
    q[s] = colours[((flat[:, None] - colours) ** 2).sum(-1).argmin(-1)]
    write_png(sprite_path(name), [[tuple(int(c) for c in q[y, x]) + (255,) if s[y, x] else (0, 0, 0, 0)
              for x in range(q.shape[1])] for y in range(q.shape[0])], alpha=True,
              grab=(img.shape[1] // 2 - int(x0), q.shape[0]))


def frames(kind):
    """Every pose of the living animations, in frame order."""
    attack = ([kind.windup(k) for k in range(3)] + [kind.charge(k) for k in range(8)]
              if isinstance(kind, Charger) else [kind.attack(k) for k in range(ATTACK)])
    return [kind.idle(k / IDLE) for k in range(IDLE)] + [kind.walk(k / WALK) for k in range(WALK)] + attack + [kind.pain()]


def centred(v, share=0.5):
    """Moves him so that the middle between his feet and his body stands on the actor's spot."""
    low = v[:, 1] < 0.08
    for k in (0, 2):
        v[:, k] -= share * v[low, k].mean() + (1 - share) * v[:, k].mean()
    return v


# ---------------------------------------------------------------- torn apart

def flat(v, yaw):
    """The rotation that lays a piece down: its longest axis along the floor, yaw degrees from across the view."""
    a = np.linalg.svd(v[::9] - v.mean(0), full_matrices=False)[2][0]
    b = turn(0, yaw, 0)[:, 0] * (1 if a[0] >= 0 else -1)
    c, x = a @ b, np.cross(a, b)
    m = np.array([[0, -x[2], x[1]], [x[2], 0, -x[0]], [-x[1], x[0], 0]])
    return np.eye(3) + m + m @ m / (1 + c)


def gibbed(body, kind, seed):
    """The frames of the body bursting: each bone's piece flies off, spins and drops; blood sprays, and a heap of
    flesh stays in the middle (the marines' gore, import_gibbed_marine)."""
    start = centred(body.posed(kind.pain()))
    piece = np.array([BONES[k][0] for k in body.part])
    side = np.array([BONES[k][1] for k in body.part])
    group = {"pelvis": 0, "spine": 0, "chest": 1, "head": 2, "arm": 3, "fore": 3, "hand": 3, "thigh": 4, "shin": 5, "foot": 5}
    return burst(body, start, np.array([group[p] for p in piece]) * 3 + side + 1, seed)


def burst(body, start, part, seed):
    """The frames of a body in the pose start flying apart; part: which piece each vertex belongs to."""
    rng = np.random.default_rng(seed)
    # raw flesh where the pieces were joined: triangles across two pieces go, points near them turn to meat
    tri = part[body.f]
    split = (tri != tri[:, :1]).any(1)
    edge = np.zeros(len(body.v), bool)
    edge[body.f[split].ravel()] = True
    from scipy.spatial import cKDTree
    far = cKDTree(body.v[edge]).query(body.v)[0]
    f = far[body.f[body.tri]].min(1)
    meat = np.full((POINTS, 3), np.nan)
    raw = f < 0.008 + 0.012 * rng.random(POINTS)
    meat[raw] = BLOOD[rng.integers(0, 5, raw.sum())] * 0.9
    splash = ndimage.map_coordinates(ndimage.gaussian_filter(rng.random((24, 48, 24)), 1.3),
                                     ((body.v[body.f[body.tri, 0]] + 0.6) * (20, 40, 20)).T, order=1, mode="nearest")
    meat[(splash > 0.565) & ~raw] = BLOOD[1]
    keep = ~split[body.tri]
    ids = sorted(set(part))
    speed, spin, rest = {}, {}, {}
    order = rng.permutation(len(ids))
    for n, k in enumerate(ids):
        a = (order[n] + 0.5) / len(ids) * 2 - 1             # spread out evenly to both sides
        speed[k] = np.array((a * 0.62, rng.uniform(0.9, 1.9), rng.uniform(-0.25, 0.35)))
        spin[k] = rng.uniform(-1, 1, 3) * (200, 160, 260)
        rest[k] = flat(start[part == k], rng.uniform(-50, 50))
    out = []
    drops = rng.uniform(-1, 1, (110, 3)) * (1.0, 0.6, 0.5) + (0, 0.9, 0)
    for k in range(GIB):
        t = [0.06, 0.16, 0.3, 0.46, 0.62, 0.78, 0.92, 1.0][k]
        v = start.copy()
        for i in ids:
            m = part == i
            mid = start[m].mean(0)
            q = min(1, t * 1.15)
            r = rest[i] if q >= 1 else turn(*(spin[i] * t))
            if q > 0.7:                                     # settles flat as it lands
                g = min(1, (q - 0.7) / 0.3)
                u, _, w = np.linalg.svd(turn(*(spin[i] * t)) * (1 - g) + rest[i] * g)
                r = u @ np.diag((1, 1, np.linalg.det(u @ w))) @ w
            p = (start[m] - mid) @ r.T
            y = mid[1] + speed[i][1] * t - 2.9 * t * t
            low = p[:, 1].min()
            v[m] = p + mid * (1, 0, 1) + speed[i] * (t, 0, t) + (0, max(y, -low), 0)
            if t >= 0.9:
                v[m, 1] -= v[m, 1].min()
        wound = meat.copy()
        saved = body.col
        hidden = body.tri
        body.tri, body.bary2, body.col = body.tri[keep], body.bary, body.col[keep]
        body.bary = body.bary[keep]
        rgb, cover = render(body, v, 0, wound[keep])
        body.tri, body.bary, body.col = hidden, body.bary2, saved
        img, solid = finish(rgb, cover)
        h, w = solid.shape
        for d in drops:                                     # the spray
            x = int(w / 2 + d[0] * 1.5 * t * PX_X * 0.6)
            y = int(h - 1 - (0.55 + d[1] * 1.5 * t - 2.6 * t * t) * PX_Y)
            size = 1 if t > 0.5 else 2
            if t < 0.8 and 0 <= x < w - 2 and 0 <= y < h - 2:
                img[y:y + size, x:x + size] = BLOOD[int(abs(d[2]) * 9) % 4 + 1]
                solid[y:y + size, x:x + size] = True
        out.append((img, solid, t))
    return out


def heap(img, solid, name, t, seed):
    """The heap of flesh in the middle and the blood on the floor, in the last frames."""
    rng = random.Random(seed)
    h, w = solid.shape
    if t >= 0.6:
        small, s = gore.shrink(name, round(60 * min(1, t + 0.1)), 0.95)
        y0, x0 = h - s.shape[0], w // 2 - s.shape[1] // 2
        img[y0:, x0:x0 + s.shape[1]][s] = small[s] * 0.86
        solid[y0:, x0:x0 + s.shape[1]] |= s
        xs = np.nonzero(solid[h - 12:].any(0))[0]
        grow = (t - 0.6) / 0.4
        half = round((20 + grow * max(30, (xs.max() - xs.min()) / 2 - 12)))
        gore.pool(img, solid, max(0, w // 2 - half), min(w - 1, w // 2 + half), 2 + round(2 * grow), rng, 2)
    return img, solid


# ----------------------------------------------------------------

def build(letter, sheet=None, only=False):
    use_rig(letter)
    kind, body, big = ZOMBIES[letter], Body(letter), letter.upper()
    pics = []                                               # (sprite name, image, solid)
    for n, pose in enumerate([] if only else frames(kind)):
        v = centred(body.posed(pose))
        for rot in range(8):
            if sheet and rot not in (0, 1, 2, 4):
                continue
            # rotation 1 = facing the viewer, 3 = facing the viewer's left, 5 = away
            pics.append(("SVZ%s%s%d" % (big, chr(65 + n), rot + 1),) + finish(*render(body, v, -45 * rot)))
    for n in range(0 if only else DEATH):
        pose = kind.death(n)
        v = centred(body.posed(pose), 0.5 * (1 - n / (DEATH - 1)))
        pics.append(("SVX%s%s0" % (big, chr(65 + n)),) + finish(*render(body, v, pose.get("spin", 0))))
    flesh = {"a": "pile_a", "b": "pile_b", "c": "pile_c", "d": "pile_a", "e": "pile_b"}[letter]
    for n, (img, solid, t) in enumerate([] if only else gibbed(body, kind, 40 + ord(letter))):
        pics.append(("SVX%s%s0" % (big, chr(65 + DEATH + n)),) + heap(img, solid, flesh, t, 70 + n))
    climbing = [("SVI%s%s0" % (big, chr(65 + n)),) + finish(*render(body, body.posed(pose), 0))
                for n, pose in enumerate(RISE[letter]())]
    if sheet:
        return contact(climbing if only else pics + climbing, os.path.join(sheet, "zombie_%s.png" % letter))
    rng = np.random.default_rng(3)                          # (the climb takes the others' palette)
    some = np.concatenate([i[s][rng.integers(0, s.sum(), 400)] for _, i, s in pics])
    colours = seated.palette(some, COLOURS)
    for name, img, solid in pics + climbing:
        save(name, img, solid, colours)
    print("zombie %s: %d sprites" % (letter, len(pics)))


def contact(pics, path):
    cols = 16
    h, w = 165, 150
    rows = -(-len(pics) // cols)
    out = np.full((rows * h, cols * w, 3), 96.0)
    for k, (_, img, s) in enumerate(pics):
        c = img.shape[1] // 2
        a, m = img[-h:, c - w // 2:c + w // 2], s[-h:, c - w // 2:c + w // 2]
        y, x = k // cols * h, k % cols * w
        out[y:y + h, x:x + w][m] = a[m]
        out[y + h - 1, x:x + w] = 60
    write_png(path, [[tuple(int(v) for v in p) for p in r] for r in np.clip(out, 0, 255)])
    print(path, len(pics))


if __name__ == "__main__":
    args = sys.argv[1:]
    rises = "--rise" in args                                # with --sheet: only the climbs, quickly
    args = [a for a in args if a != "--rise"]
    folder = args[1] if args[:1] == ["--sheet"] else None
    for z in (args[2:] if folder else args) or "abcd":
        build(z, folder, rises and folder)
