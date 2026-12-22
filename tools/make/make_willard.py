"""Willard's sprites: a scientist of the facility still alive, unarmed and unhurt, in ATRIUM in front of the specimen tanks
(SurvWillard, zscript/survival/actors/npc/willard.zs).

Run from anywhere:  python tools/make/make_willard.py                  (numpy + scipy, under a minute)
                    python tools/make/make_willard.py --sheet DIR      a contact sheet only, no sprites
                    <ComfyUI .venv python> tools/make/make_willard.py --concept SEED ...      pictures to pick from (ComfyUI)
                    <ComfyUI .venv python> tools/make/make_willard.py --mesh                  the picked one into a mesh (ComfyUI)

Sources (git-ignored): references/npc/willard/, made as Jane's are (make_jane.py): Z-Image Turbo drew him in an A-pose over the
zombies' pose map (concept/willard_<CONCEPT_SEED>.png), TRELLIS.2 made the mesh (models/willard.glb). An original character: an
older senior scientist in a clean white lab coat; no weapon, no blood, no tears (unlike Jane and the dead staff).

Rigged and drawn by make_zombies / make_jane's draw(), like Jane and the marine, but with nothing in his hands (Unarmed).

Writes sprites/willard/:  SVWI  A-F idle, G-N walk: 8 rotations.
"""
import math  # noqa: F401  (kept with the others' imports)
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make on the path too)
import make_jane as jane  # noqa: E402
import make_zombies as z  # noqa: E402

FOLDER = os.path.join(toolpaths.ROOT, "references", "npc", "willard")
CONCEPT = ("A realistic full body photograph of an original character, an older man, a senior research scientist about sixty, "
           "natural adult proportions, slightly heavy set, standing in an A-pose, seen straight from the front, arms held out away "
           "from his body, both hands closed in loose fists, legs apart. Short neatly combed grey hair, a short trimmed grey beard, "
           "thin rimless glasses, a calm thoughtful face. He wears a clean white knee length lab coat, buttoned, with long sleeves "
           "down to the wrists and two front pockets with pens, a plastic ID badge clipped to the breast pocket, over a light blue "
           "collared shirt and a dark navy tie, charcoal grey trousers and black leather shoes. Clean and tidy clothes, unhurt, no "
           "blood, no dirt, no tears. Empty hands, no weapon, no straps. Plain light grey studio background, soft even lighting, "
           "the whole body in view, realistic film still, no text.")
CONCEPT_SEED = 1

HEIGHT = 65                 # map units, standing
COLOURS = 56
IDLE, WALK = 6, 8
# SurvWillard's WALK_SPEED (map units a tic) and his Walk state's tics a frame: the stride is made from them, so his feet
# keep pace with the floor (make_jane.gait()). Change them together with willard.zs.
WALK_SPEED, WALK_TICS = 1.3, 4
POINTS = 2 * z.POINTS     # surface points drawn: twice the others' (the white coat showed its dark inner wall through the gaps)
RIG = "a"                   # make_zombies' skeleton his mesh is rigged with


class Unarmed(z.Body):
    """A figure with nothing in its hands: models/<name>.glb in its folder (Armed without the gun)."""
    soft = True                                             # lit by smoothed normals: no grain on the cloth
    muzzle = 0                                              # (draw() asks for it only for a shot frame: there is none)

    def __init__(self, folder, name):
        self.v, self.f, col = z.load_glb(os.path.join(folder, "models", name + ".glb"))
        self.v[:, 1] -= self.v[:, 1].min()
        self.v /= self.v[:, 1].max()
        self.v[:, 1] -= 0.5
        self.w = self.weights()
        self.recolour(col)
        rng = np.random.default_rng(7)
        t = self.v[self.f]
        area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
        self.tri = rng.choice(len(self.f), POINTS, p=area / area.sum())
        u = rng.random((POINTS, 2))
        u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
        self.bary = np.c_[1 - u.sum(1), u]
        near = np.argsort(self.tri, kind="stable")          # neighbours in the mesh next to each other in memory: quicker
        self.tri, self.bary = self.tri[near], self.bary[near]
        self.col = (col[self.f[self.tri]] * self.bary[..., None]).sum(1)
        self.part = self.w.argmax(1)

    def recolour(self, col):
        """Corrects the mesh's vertex colours, in place."""


SPECK_R = 0.03             # the neighbourhood (mesh units: he is 1 tall) a speck on the coat is judged by
COAT_WHITE = 165           # brightness of a neighbourhood that is the white coat
SPECK = 0.82               # darker than this share of it = a speck


class Willard(Unarmed):
    def __init__(self):
        z.use_rig(RIG)
        super().__init__(FOLDER, "willard")

    def recolour(self, col):
        """TRELLIS made up the coat's back with grime specks, and the skin a little too red: a clean coat (a speck behind him
        or on its inside whose neighbourhood is white coat takes that white) and the other marines' skin correction."""
        from scipy.spatial import cKDTree
        skin = (col[:, 0] - col[:, 2] > 30) & (col[:, 0] > 90)
        col[skin, 1] += 0.30 * (col[skin, 0] - col[skin, 1])
        col[skin] += 0.12 * (col[skin].mean(1, keepdims=True) - col[skin])
        bright = col.mean(1)
        grey = (col.max(1) - col.min(1)) < 70              # grime: grey to brownish
        # anywhere but the chest pocket's pens and badge on the front: the mesh's inner walls (dark) show through the coat too
        pocket = (self.v[:, 2] > 0.045) & (self.v[:, 1] > 0.1)
        tree = cKDTree(self.v)
        for i in np.nonzero(~pocket & grey & ~skin)[0]:
            near = tree.query_ball_point(self.v[i], SPECK_R)
            ring = np.percentile(bright[near], 80)
            if ring > COAT_WHITE and bright[i] < SPECK * ring:
                col[i] = np.median(col[near][bright[near] >= ring * 0.95], 0)


sin = z.sin


def idle(p):
    """Standing at ease, breathing, the weight shifting a little, a look round; his hands loose at his sides."""
    o = {}
    z.trunk(o, 3 + 1.0 * sin(p), yaw=-2 * sin(p, 0.1), side=1.2 * sin(p), head=1 + 1.5 * sin(p, 0.2), look=10 * sin(p, 0.05))
    z.legs(o, 1, -4, 6, 2)
    z.legs(o, -1, 3, 5, 2)
    z.arms(o, -1, -3 + 1.5 * sin(p, 0.2), 14 + 2 * sin(p), 7, 4)
    z.arms(o, 1, -3 - 1.5 * sin(p, 0.2), 14 + 2 * sin(p), 7, 4)
    return o


def walk(w, p):
    """An unhurried walk, upright (his mesh already stoops a little: no more lean than standing), the arms swinging a
    little. His left foot comes down at p 0 (make_jane.gait())."""
    o = {}
    c, a = sin(p, 0.25), sin(p, 0.25 - jane.ARM_LAG)              # 1 = his left foot forward; the arms a little behind
    z.trunk(o, 2 + 0.6 * sin(2 * p, 0.5), yaw=5 * c, side=1.5 * sin(p, 0.5), head=0, look=-4 * c, hips=-5 * c)
    jane.gait(o, w, p, jane.stride(WALK_SPEED, WALK_TICS, HEIGHT), 0.62, 0.045, 0.01, 0.04, roll=20, strike=8)
    z.arms(o, -1, -4 - 18 * a, 20 - 6 * a, 5, 4)
    z.arms(o, 1, -4 + 18 * a, 20 + 6 * a, 5, 4)
    return o


def poses(w):
    return [idle(k / IDLE) for k in range(IDLE)] + [walk(w, k / jane.FRAMES) for k in range(jane.FRAMES)]


def concept(seeds):
    import comfy
    folder = os.path.join(FOLDER, "concept")
    os.makedirs(folder, exist_ok=True)
    comfy.free()
    for s in seeds:
        path = os.path.join(folder, "willard_%d.png" % s)
        open(path, "wb").write(comfy.picture(CONCEPT, 1024, 1280, seed=s, control=jane.POSE, strength=0.8))
        print("wrote", path)


def build(sheet=None):
    jane.draw(Willard, HEIGHT, "SVWI", poses(Willard()), -1, COLOURS, sheet and os.path.join(sheet, "willard.png"))


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--concept"]:
        concept([int(a) for a in args[1:]] or [CONCEPT_SEED])
    elif args == ["--mesh"]:
        jane.mesh(FOLDER, (("willard", CONCEPT_SEED, 400000),))
    else:
        build(args[1] if args[:1] == ["--sheet"] else None)
