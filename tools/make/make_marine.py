"""The marine's sprites: one of the player's unit still alive in BASEMENT01's power room, a pistol in his right hand
(SurvMarine, zscript/survival/actors/npc/marine.zs).

Run from anywhere:  python tools/make/make_marine.py                  (numpy + scipy, under a minute)
                    python tools/make/make_marine.py --sheet DIR      a contact sheet only, no sprites
                    <ComfyUI .venv python> tools/make/make_marine.py --concept SEED ...      pictures to pick from (ComfyUI)
                    <ComfyUI .venv python> tools/make/make_marine.py --mesh                  the picked ones into meshes (ComfyUI)

Sources (git-ignored): references/npc/marine/, made as Jane's are (make_jane.py): Z-Image Turbo drew him in an A-pose over
the zombies' pose map (concept/marine_<CONCEPT_SEED>.png) and the pistol from the side (gun_<GUN_SEED>.png), TRELLIS.2
made the meshes (models/). An original character in the seated and dead marines' uniform: navy cloth, black vest, steel
shoulder plates, fingerless gloves; bareheaded (only the seated marine wears a beret).

Rigged and drawn by make_jane's Armed / draw, with a skeleton a little broader than hers.

Writes sprites/marine/:  SVNM  A-F idle, G-N walk, O-P his left hand going to his chin, Q-T rubbing it, U aim, V the shot,
W recovering, X-Y reload; SVNR A-H run: 8 rotations. The muzzle flash is Jane's (SVJF), drawn smaller.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make on the path too)
import make_jane as jane  # noqa: E402
import make_zombies as z  # noqa: E402

FOLDER = os.path.join(toolpaths.ROOT, "references", "npc", "marine")
CONCEPT = ("A realistic full body photograph of an original character, an adult man, a soldier about thirty, natural adult "
           "proportions, standing in an A-pose, seen straight from the front, arms held out away from his body, both hands closed "
           "in loose fists, legs apart. Bareheaded, short cropped dark brown hair, light stubble, a tired serious face with dirt "
           "smudges. He wears a dark navy blue combat uniform with long sleeves, a black ballistic vest with magazine pouches "
           "across the front, dull steel shoulder armour plates, black elbow pads, black fingerless gloves, a plain black belt, "
           "loose dark navy combat trousers with smooth plain thighs and side cargo pockets, black hard shell knee pads and heavy "
           "black boots. The uniform is battle worn, dusty and scuffed. Plain sleeves without patches, open empty hands. Plain "
           "light grey studio background, soft even lighting, the whole body in view, gritty realistic film still, no text.")
GUN = ("One worn black semi-automatic military pistol, exact side view, muzzle pointing left, short slide with rear serrations, "
       "trigger guard and trigger, black textured grip, scratched dark steel. The whole gun in view, centred, plain white "
       "background, soft even light, sharp product photograph, no text, no logo.")
CONCEPT_SEED, GUN_SEED = 14, 3

HEIGHT = 66                 # map units, standing
COLOURS = 56
IDLE, WALK, RAISE, RUB = 6, 8, 2, 4
# SurvMarine's WalkSpeed / RunSpeed (map units a tic) and his Walk / Run states' tics a frame: the strides are made from
# them, so his feet keep pace with the floor (make_jane.gait()). Change them together with marine.zs.
WALK_SPEED, WALK_TICS, RUN_SPEED, RUN_TICS = 1.5, 4, 2.8, 3
SHOT = IDLE + WALK + RAISE + RUB + 1           # the shot's frame (V): where the muzzle is goes to SurvMarine's Muzzle
z.RIGS["marine"] = {
    "joints": {**z.THIN["joints"], "arm": (0.115, 0.295, -0.02), "fore": (0.188, 0.155, -0.03), "hand": (0.236, 0.045, 0.0),
               "thigh": (0.06, 0.0, -0.01), "shin": (0.082, -0.205, -0.01), "foot": (0.10, -0.44, -0.03)},
    "tips": {**z.THIN["tips"], "arm": "fore", "fore": "hand", "hand": (0.262, -0.035, 0.02), "thigh": "shin", "shin": "foot"},
    "radius": {**z.THIN["radius"], "pelvis": 0.09, "spine": 0.095, "chest": 0.11, "arm": 0.042, "fore": 0.032, "hand": 0.03,
               "thigh": 0.055, "shin": 0.042, "foot": 0.036},
    "arm_line": (0.112, 0.12, 0.28), "leg_top": -0.01, "arm_rest": 27}
# the pistol in his right fist (as make_jane's GUN_LEN .. GUN_DOWN): it points along the hanging arm, its top forward
GUN_LEN, GRIP, FIST, GUN_DOWN = 0.130, (0.80, 0.42), (0.0, -0.052, 0.014), 78
# his left hand at his chin: the wrist, the way the hand points, where its back faces (mesh space); how far it strokes
CHIN, CHIN_POINT, CHIN_BACK = (0.044, 0.312, 0.080), (-0.45, 0.85, -0.10), (0.45, 0.15, 0.9)
STROKE = (0.015, 0.011, 0.0)
# shooting: his right wrist and the way the hand points (the barrel level), the shot's kick, his left hand round the grip
AIM_SPOT, AIM_POINT = (-0.020, 0.305, 0.225), (0.05, -0.20, 0.98)
KICK = (0.0, 0.022, -0.030)
# the reload: the pistol up in front of his chest, muzzle tipped up; his left hand from the vest's pouches to the grip's base
RELOAD_SPOT, RELOAD_POINT = (-0.030, 0.190, 0.165), (0.25, 0.25, 0.93)
POUCH = (0.075, 0.115, 0.150)

sin = z.sin


class Marine(jane.Armed):
    def __init__(self):
        z.use_rig("marine")
        super().__init__(FOLDER, "marine", -1, GUN_LEN, GRIP, FIST, GUN_DOWN)

    def recolour(self, col):
        """The mesh's skin is too red and its cloth nearly black: the other marines' skin and navy."""
        skin = (col[:, 0] - col[:, 2] > 30) & (col[:, 0] > 90)
        col[skin, 1] += 0.30 * (col[skin, 0] - col[skin, 1])
        col[skin] += 0.12 * (col[skin].mean(1, keepdims=True) - col[skin])
        cloth = ~skin & (col[:, 2] - col[:, 0] > 6)
        grey = col[cloth].mean(1, keepdims=True)
        col[cloth] = np.clip(grey + (col[cloth] - grey) * 0.62, 0, 70) * 1.05 + (6, 8, 13)
        hair = (self.v[:, 1] > 0.425) & (col.mean(1) < 105)
        col[hair] = col[hair].mean(1, keepdims=True) * (0.80, 0.62, 0.48)
        dark = ~skin & ~cloth
        col[dark] = np.minimum(col[dark] * 1.1 + 9, 150)      # (no white belt buckle)


def gun_arm(o, swing=0.0, elbow=12.0):
    """His right arm hanging, the pistol pointing at the floor beside him."""
    z.arms(o, -1, swing, elbow, 9)
    o["hand", -1] = (-swing + elbow - 14, 0, 0)


def idle(p):
    """Breathing, shifting his weight, a look around."""
    o = {}
    z.trunk(o, 3 + 1.2 * sin(p), yaw=-2 * sin(p, 0.1), side=1.2 * sin(p), head=-1 + 1.5 * sin(p, 0.2), look=12 * sin(p, 0.05))
    z.legs(o, 1, -4, 6, 3)
    z.legs(o, -1, 3, 5, 3)
    gun_arm(o, -5 + 1.5 * sin(p, 0.2), 15 + 2 * sin(p))
    z.arms(o, 1, -4 - 1.5 * sin(p, 0.2), 16 + 2 * sin(p), 9, 4)
    return o


def walk(m, p):
    """A steady soldier's walk, a little forward over his feet; the gun arm swings less. His left foot comes down at p 0
    (make_jane.gait())."""
    o = {}
    c, a = sin(p, 0.25), sin(p, 0.25 - jane.ARM_LAG)              # 1 = his left foot forward; the arms a little behind
    z.trunk(o, 4 + 0.8 * sin(2 * p, 0.5), yaw=6 * c, side=1.5 * sin(p, 0.5), head=-3, look=-4 * c, hips=-5 * c)
    jane.gait(o, m, p, jane.stride(WALK_SPEED, WALK_TICS, HEIGHT), 0.6, 0.05, 0.01, 0.045, out=2)
    gun_arm(o, -10 - 8 * a, 24)
    z.arms(o, 1, -6 + 22 * a, 26 + 8 * a, 7, 4)
    return o


def run(m, p):
    """Running at a creature: leaning into it, knees high, both feet off the floor between steps; the pistol held low,
    the other arm pumping."""
    o = {}
    c, a = sin(p, 0.25), sin(p, 0.25 - jane.ARM_LAG)
    z.trunk(o, 10 + 1.2 * sin(2 * p, 0.5), yaw=9 * c, side=2 * sin(p, 0.5), head=-7, look=-5 * c, hips=-7 * c)
    jane.gait(o, m, p, jane.stride(RUN_SPEED, RUN_TICS, HEIGHT), 0.38, 0.12, 0.02, 0.03, roll=30, strike=6, out=2,
              run=True)
    gun_arm(o, -12 - 10 * a, 40)
    z.arms(o, 1, 6 + 34 * a, 80 - 18 * a, 6, 4)
    return o


def chin(t, p=0.0):
    """Thinking: his left hand at his chin, the head a little down and aside; t = how far the hand is up (0..1), p = where
    in the rub it is."""
    o = {}
    b = sin(p)
    z.trunk(o, 3 + 0.8 * b, yaw=-3 * t, side=2 * t, head=5 * t + 1.0 * b, look=-3 * t, tilt=-4 * t, hips=-3 * t)
    z.legs(o, 1, -8 * t - 2, 6 + 5 * t, 4)
    z.legs(o, -1, 3, 4, 3)
    gun_arm(o, -5, 15)
    z.arms(o, 1, -35, 130, 5)
    r, at = z.joints(o)["head", 0]                                  # the spot goes with his head
    spot = np.array(CHIN) + np.array(STROKE) * (b, sin(p, 0.25), 0)
    z.plant(o, ("hand", 1), r @ (spot - z.JOINTS["head"]) + at, CHIN_POINT, CHIN_BACK)
    if t < 1:                                                       # on the way: between hanging and there
        there = {k: np.array(o[k, 1]) for k in ("arm", "fore", "hand")}
        z.arms(o, 1, -4, 16, 9, 4)
        for k, v in there.items():
            o[k, 1] = tuple(np.array(o[k, 1]) * (1 - t) + v * t)
    return o


def aim(m, kick=0.0):
    """Both hands on the pistol at eye height, arms out; kick 1 = the shot's recoil."""
    o = {}
    z.trunk(o, 8 - 5 * kick, yaw=6, head=-4 + 3 * kick, look=-4, tilt=-3)
    z.legs(o, 1, -16, 14, 4)                                        # the left foot forward, knees bent
    z.legs(o, -1, 10, 9, 4)
    z.arms(o, -1, -85, 15, 0)
    z.arms(o, 1, -75, 40, 0)
    z.plant(o, ("hand", -1), np.array(AIM_SPOT) + np.array(KICK) * kick, np.array(AIM_POINT) + (0, 0.30 * kick, 0), (-1, 0, 0))
    z.plant(o, ("hand", 1), m.on_gun(o, GRIP[0], -0.030) + (0.040, -0.012, -0.040), (-0.60, 0.10, 0.75), (0.8, 0, 0.6))
    return o


def reload(m, t):
    """The pistol held up in front of him, head bent to it; his left hand brings a magazine from the vest (t = 0) up into
    the grip (1)."""
    o = {}
    z.trunk(o, 7, yaw=4, head=12, look=-5, tilt=-3)
    z.legs(o, 1, -10, 10, 4)
    z.legs(o, -1, 6, 7, 4)
    z.arms(o, -1, -50, 80, 5)
    z.arms(o, 1, -30, 90, 5)
    z.plant(o, ("hand", -1), np.array(RELOAD_SPOT), RELOAD_POINT, (-1, 0.2, 0))
    base = m.on_gun(o, 0.95, -0.050) + (0.030, -0.060, -0.015)
    z.plant(o, ("hand", 1), np.array(POUCH) * (1 - t) + base * t, (-0.5, 0.25 + 0.6 * t, 0.3), (0.6, -0.3, 0.8))
    return o


def poses(m):
    return ([idle(k / IDLE) for k in range(IDLE)] + [walk(m, k / jane.FRAMES) for k in range(jane.FRAMES)]
            + [chin((k + 1) / (RAISE + 1)) for k in range(RAISE)] + [chin(1, k / RUB) for k in range(RUB)]
            + [aim(m, 0), aim(m, 1), aim(m, 0.35), reload(m, 0), reload(m, 1)])


def concept(seeds):
    import comfy
    folder = os.path.join(FOLDER, "concept")
    os.makedirs(folder, exist_ok=True)
    comfy.free()
    for s in seeds:
        for name, data in (("marine", lambda: comfy.picture(CONCEPT, 1024, 1280, seed=s, control=jane.POSE, strength=0.8)),
                           ("gun", lambda: comfy.picture(GUN, 1280, 768, seed=s))):
            path = os.path.join(folder, "%s_%d.png" % (name, s))
            open(path, "wb").write(data())
            print("wrote", path)


def build(sheet=None):
    m = Marine()
    jane.draw(Marine, HEIGHT, "SVNM", poses(m), SHOT, COLOURS, sheet and os.path.join(sheet, "marine.png"),
              more=[("SVNR", [run(m, (k + 0.5) / jane.FRAMES) for k in range(jane.FRAMES)])])


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--concept"]:
        concept([int(a) for a in args[1:]] or [CONCEPT_SEED, GUN_SEED])
    elif args == ["--mesh"]:
        jane.mesh(FOLDER, (("marine", CONCEPT_SEED, 400000), ("gun", GUN_SEED, 60000)))
    else:
        build(args[1] if args[:1] == ["--sheet"] else None)
