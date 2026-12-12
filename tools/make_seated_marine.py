"""Draws the seated marine: sprites/seated_marine/SVMS<A-D>0.png (pure standard library).

Source: references/marine/corpses/candidates/feetflat_olive_5.png (git-ignored), a marine lying
feet toward the camera, seen from floor level. Sitting, his legs look the same from there, so
everything from the belt down, the boots, forearms and hands are kept pixel for pixel; the lying
head and foreshortened torso are dropped and an upright torso with the head slumped onto the
chest is drawn in their place, at the same pixel size and only in the source's own colours.

Four frames of him raising a pistol in his right hand (the left one in the image): A at rest, the
gun on the floor; B lifted; C coming up; D aimed at the viewer. Only that arm differs (POSES). E: dead, A with the head hanging lower. All
frames share one canvas, so nothing else moves.

Coordinates are the source's (y grows down, the belt is at SEAM); the new part reaches up to
y = -TOP. grAb at the bottom centre, like the dead marines.

Usage: python tools/make_seated_marine.py
"""
import math
import os
import random

from pngio import read_png, write_png
from sprite_dirs import ROOT, sprite_path

SRC = os.path.join(ROOT, "references", "marine", "corpses", "candidates", "feetflat_olive_5.png")
TOP = 28                    # rows added above the source
SEAM = 21                   # first row kept between the boots
KEEP_L, KEEP_R = 38, 89     # columns outside these are boots / arms: kept on every row
OUT = (5, 1, 0)             # the source's outline
CENTRE = 64                 # the body's middle column: grAb x
FOREARM = {29: 25, 30: 25, 31: 25, 32: 26, 33: 27, 34: 28, 35: 28, 36: 28}  # row -> the right forearm's last column
WRIST = 21                  # his right hand is left of this column (rows of FOREARM and below)

NAVY = [(9, 10, 19), (16, 17, 25), (23, 25, 38), (29, 31, 42), (37, 38, 50), (45, 49, 63)]
GREY = [(21, 21, 21), (39, 37, 35), (54, 53, 52), (76, 74, 71), (95, 95, 95), (113, 111, 110), (132, 131, 129)]
DARK = [(5, 6, 6), (14, 14, 13), (21, 21, 21), (30, 30, 28), (39, 37, 35), (47, 45, 43), (54, 53, 52), (76, 74, 71)]

# the bowed head: beret from above the brow, shadowed eyes, nose, grey-brown beard on the chest
HEAD_X, HEAD_Y = 54, -17
TILT = 0.21                 # the head lolls to one side: shear per pixel, across and down
HEAD_KEY = {
    "k": (11, 1, 0), "a": (47, 12, 3), "b": (62, 13, 8), "c": (91, 38, 23), "e": (119, 48, 26),
    "f": (143, 59, 17), "g": (157, 62, 24), "h": (233, 171, 114), "i": (186, 162, 160),
    "1": (49, 30, 16), "2": (77, 56, 31), "3": (117, 93, 62), "4": (138, 110, 75),
    "5": (162, 128, 72), "6": (163, 131, 86), "x": (39, 37, 35), "y": (54, 53, 52), "z": (81, 65, 47)}
HEAD = """
.......kkkkkk......
....kkkceeffckk....
...kceffgggffeck...
..kcefgggggggfeck..
.kcefggggggfffeeck.
.kcefgggffffffeecbk
kceffffffffhhfeecbk
kcefffffffehheeccbk
kbceeffffeeeeeccbak
kbbceeeeeeeeccccbak
kabbccccccccccbbaak
.kabbbbbbbbbbbbaak.
.kkaaaakkkkkkkaakk.
..k1kkk11111111kk1k
..k211222133122212k
..k32kkkk144kkkk13k
...k32221355122233k
...k2332z3553z233k.
....k1zxx1331xxzk..
....kkxyyxkkxyyxk..
.....kxyzyyyyzyxk..
......kxxyzzyxxk...
.......kkxxxxkk....
.........kkkk......
""".strip("\n").split("\n")


SKIN = [(77, 56, 31), (113, 84, 65), (131, 98, 50), (162, 128, 72), (163, 131, 86)]
GUN_KEY = {"k": OUT, "0": (0, 0, 0), "w": GREY[6], "G": GREY[4], "g": GREY[3], "s": GREY[2], "d": DARK[2], "D": DARK[4],
           "3": SKIN[1], "4": SKIN[2], "5": SKIN[3], "6": SKIN[4]}
# the pistol in his gloved fist from the side, pointing left; turned about the wrist (GUN_PIVOT)
GUN_SIDE = """
.kk.............
kwGGGGGGGGGGkk..
kGgkggggsgsgsgk.
kgggggggggggggk.
.kkkkkkkksssskk.
......kk4kDDDdk.
......k5kkkDDDdk
.......k454kDDdk
.......k565kDDdk
........k34kDdk.
........kkkkkkk.
""".strip("\n").split("\n")
GUN_PIVOT = (14, 7)
# pointing at the viewer
GUN_FRONT = """
....k.k....
...kkkkk...
..kwGGGgk..
..kGkkkgk..
..kGk0kgk..
..kGkkkgk..
..kgsssgk..
..kkkkkkk..
.kdk454kdk.
kdDk5645kdk
kdDk4554kdk
kdDk5654kDk
kdDkk34kkDk
.kdDDDDDdk.
..kkdddkk..
...kkkkk...
""".strip("\n").split("\n")

# The right arm per frame: up = the upper arm swung out (else it hangs as at rest), arm = the forearm
# drawn from elbow to wrist (None: the source's, on the floor), gun = the wrist, the angle the muzzle
# points up and how much of the length shows (None: GUN_FRONT, its middle top at `front`).
POSES = [
    dict(up=False, arm=None, gun=((21, 36), 0, 1.0)),
    dict(up=False, arm=((31, 31), (21, 25)), gun=((20, 25), 22, 1.0)),
    dict(up=True, arm=((38, 13), (27, 8)), gun=((26, 8), 30, 0.8)),
    dict(up=True, arm=((38, 13), (33, 5)), gun=None, front=(31, -9)),
    dict(up=False, arm=None, gun=((21, 36), 0, 1.0), head=(5, 0.36)),     # dead: the head hangs lower, over to the side
]


def edge(points, y):
    """x on the polyline points [(y, x), ...] at row y."""
    for (y0, x0), (y1, x1) in zip(points, points[1:]):
        if y0 <= y <= y1:
            return x0 + (x1 - x0) * (y - y0) / max(1, y1 - y0)
    return None


class Canvas:
    def __init__(self):
        self.px = {}
        self.rng = random.Random(7)

    def put(self, x, y, c):
        self.px[(x, y)] = c

    def shape(self, left, right, ramp, light, folds=0.0):
        """Fill between two edges, outlined; light(u, y) 0..1 picks from the ramp (u across, 0..1)."""
        y0, y1 = left[0][0], left[-1][0]
        rows = {y: (round(edge(left, y)), round(edge(right, y))) for y in range(y0, y1 + 1)}
        wear = {}
        for y, (a, b) in rows.items():
            for x in range(a, b + 1):
                up = rows.get(y - 1)
                if x in (a, b) or up is None or not up[0] <= x <= up[1]:
                    self.put(x, y, OUT)
                    continue
                # patches two pixels wide, like the source's cloth
                key = ((x + y) // 2, y // 2)
                n = wear.setdefault(key, self.rng.uniform(-folds, folds))
                t = light((x - a) / max(1, b - a), y) + n
                self.put(x, y, ramp[max(0, min(len(ramp) - 1, int(t * len(ramp))))])

    def box(self, x0, y0, x1, y1, ramp, lit):
        """A pouch / plate: lit top row, shaded right and bottom, black gap round it."""
        for y in range(y0 - 1, y1 + 2):
            for x in range(x0 - 1, x1 + 2):
                if not (x0 <= x <= x1 and y0 <= y <= y1):
                    self.put(x, y, DARK[0])
                    continue
                i = lit + (1 if y == y0 else 0) - (1 if x == x1 else 0) - (1 if y == y1 else 0)
                self.put(x, y, ramp[max(0, min(len(ramp) - 1, i))])


def draw_torso(cv, up):
    # upper arms: down from the shoulders to the forearms that show beside the boots
    def sleeve(u, y):
        return 0.78 - 0.75 * abs(u - 0.35) - 0.008 * (y + 8)
    cv.shape([(-8, 47), (-5, 43), (0, 41), (10, 39), (21, 39)],
             [(-8, 54), (-5, 54), (0, 53), (10, 49), (21, 46)], NAVY, sleeve, 0.12)
    if up:              # swung out instead; the same random state after it, so the rest comes out the same
        state = cv.rng.getstate()
        cv.px.clear()
        cv.shape([(-8, 47), (-5, 43), (0, 40), (7, 36), (12, 34), (16, 35)],
                 [(-8, 54), (-5, 54), (0, 52), (7, 48), (12, 45), (16, 41)], NAVY, sleeve, 0.12)
        cv.rng.setstate(state)
    cv.shape([(-8, 74), (-5, 74), (0, 75), (10, 79), (21, 82)],
             [(-8, 81), (-5, 85), (0, 87), (10, 88), (21, 88)], NAVY, sleeve, 0.12)
    for x0, y, n, d in ((42, 6, 6, 1), (41, 13, 6, -1), (41, 17, 4, 1), (80, 8, 6, -1), (81, 14, 5, 1), (83, 18, 4, -1)):
        if up and x0 < 60:
            x0, y = x0 - 2, y - 4
            if y > 10:
                continue
        for i in range(n):                                          # creases
            cv.put(x0 + i, y + (i // 2) * d, NAVY[0])
    # trunk
    cv.shape([(-10, 54), (-7, 50), (0, 49), (12, 50), (22, 52)],
             [(-10, 74), (-7, 78), (0, 79), (12, 78), (22, 76)], DARK,
             lambda u, y: 0.62 - 0.6 * abs(u - 0.4) - 0.008 * (y + 8), 0.06)
    # chest plate: two halves, a seam between, the edges bevelled
    cv.shape([(-7, 55), (-4, 53), (3, 53), (6, 56)], [(-7, 73), (-4, 75), (3, 75), (6, 72)], GREY,
             lambda u, y: 0.98 - 0.75 * max(0, u - 0.3) - 0.045 * (y + 7), 0.04)
    for y in range(-5, 6):
        cv.put(64, y, GREY[0])
        cv.put(65, y, GREY[3])
    for x in range(55, 74):
        if x not in (64, 65):
            cv.put(x, 4, GREY[1])
    for x, y in ((55, 2), (73, 2)):
        cv.put(x, y, GREY[6])                                       # rivets
    # shoulder straps with buckles
    for x0 in (54, 72):
        for y in range(-10, -2):
            for x in range(x0, x0 + 3):
                cv.put(x, y, DARK[3 if x == x0 else 1])
        for x in range(x0, x0 + 3):
            cv.put(x, -3, GREY[4])
    # two rows of pouches over the belly, side straps, belt
    for i, x0 in enumerate((53, 59, 66, 72)):
        cv.box(x0, 8, x0 + 4, 12, DARK, 7 - (i > 1) - (i > 2))
        cv.put(x0 + 2, 10, GREY[4] if i < 2 else GREY[3])           # snaps
    for i, x0 in enumerate((54, 60, 66, 71)):
        cv.box(x0, 14, x0 + 4, 18, DARK, 6 - (i > 1) - (i > 2))
        for x in range(x0, x0 + 5):
            cv.put(x, 16, DARK[1])                                  # flaps
    for y in (19, 20, 21):
        for x in range(53, 76):
            cv.put(x, y, DARK[3] if y == 20 and x % 5 else DARK[1])
    # the armoured shoulder (the source's right one), ridged
    cv.shape([(-10, 77), (-8, 75), (-3, 74), (2, 76), (4, 79)],
             [(-10, 82), (-8, 86), (-3, 89), (2, 89), (4, 87)], GREY,
             lambda u, y: 0.95 - 0.8 * max(0, u - 0.3) - 0.04 * (y + 10), 0.04)
    for x in range(76, 89):
        cv.put(x, -2 + (x > 85), GREY[0])
        if x < 86:
            cv.put(x, -1, GREY[4] if x < 82 else GREY[2])


def draw_head(cv, drop=0, tilt=TILT):
    # the head's shadow on the chest plate
    for y in range(-4, 9):
        for x in range(54, 74):
            c = cv.px.get((x, y))
            if c in GREY and abs(x - 62) < 10 - max(0, y - 3):
                cv.put(x, y, GREY[max(0, GREY.index(c) - 1)])
    for r, line in enumerate(HEAD):
        for i, ch in enumerate(line):
            if ch != ".":
                x = i + round((11 - r) * tilt)
                cv.put(HEAD_X + x, HEAD_Y + drop + r + round((x - 9) * tilt), HEAD_KEY[ch])
    # the tilt can leave a lone pixel standing on the beret's outline
    for x, y in [p for p in cv.px if p[1] < HEAD_Y + drop + 2]:
        if not any(q in cv.px for q in ((x - 1, y), (x + 1, y), (x, y - 1))):
            del cv.px[(x, y)]


def draw_forearm(cv, a, b):
    """Bare forearm from the elbow a to the wrist b, lit from above."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dy)
    for y in range(min(a[1], b[1]) - 6, max(a[1], b[1]) + 7):
        for x in range(min(a[0], b[0]) - 6, max(a[0], b[0]) + 7):
            t = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (ln * ln)))
            ox, oy = x - a[0] - t * dx, y - a[1] - t * dy
            d, rad = math.hypot(ox, oy), 4.4 - 0.8 * t
            if d <= rad - 0.9:
                i = 3 if oy + 0.4 * ox < 0.8 else 2 if oy + 0.4 * ox < 2 else 1
                cv.put(x, y, SKIN[i])
            elif d <= rad:
                cv.put(x, y, OUT)


def draw_gun(cv, pose):
    if pose["gun"] is None:
        fx, fy = pose["front"]
        for r, line in enumerate(GUN_FRONT):
            for i, ch in enumerate(line):
                if ch != ".":
                    cv.put(fx + i - len(line) // 2, fy + r, GUN_KEY[ch])
        return
    (wx, wy), deg, length = pose["gun"]
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    for y in range(wy - 20, wy + 21):
        for x in range(wx - 20, wx + 21):
            u, v = x - wx, y - wy
            i = round((u * c + v * s) / length + GUN_PIVOT[0])
            r = round(-u * s + v * c + GUN_PIVOT[1])
            if 0 <= r < len(GUN_SIDE) and 0 <= i < len(GUN_SIDE[r]) and GUN_SIDE[r][i] != ".":
                cv.put(x, y, GUN_KEY[GUN_SIDE[r][i]])


def render(src, pose):
    cv = Canvas()
    draw_torso(cv, pose["up"])
    draw_head(cv, *pose.get("head", ()))
    if pose["arm"]:
        draw_forearm(cv, *pose["arm"])
        draw_gun(cv, pose)
    for y, row in enumerate(src):                                   # the kept source goes in front
        for x, c in enumerate(row):
            if c[3] < 128 or not (y >= SEAM or x <= KEEP_L or x >= KEEP_R):
                continue
            if y >= min(FOREARM) and x <= FOREARM.get(y, WRIST) and (pose["arm"] or x < WRIST):
                continue                                            # his right hand (and forearm, raised)
            if pose["up"] and 38 <= x <= 45 and y <= 26 and (c[0] > c[2] + 20 or y < 23):
                top = 22 + (46 - x) // 4                            # the elbow's gone: the hip behind it
                if y >= top:
                    cv.put(x, y, OUT if y == top else NAVY[2])
                continue
            cv.put(x, y, c[:3])
    if not pose["arm"]:
        draw_gun(cv, pose)
    return cv.px


def main():
    _, _, src = read_png(SRC)
    frames = [render(src, pose) for pose in POSES]
    xs, ys = [p[0] for f in frames for p in f], [p[1] for f in frames for p in f]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    for n, px in enumerate(frames):
        img = [[px[(x, y)] + (255,) if (x, y) in px else (0, 0, 0, 0) for x in range(x0, x1 + 1)]
               for y in range(y0, y1 + 1)]
        out = sprite_path("SVMS%s0" % "ABCDE"[n])
        os.makedirs(os.path.dirname(out), exist_ok=True)
        write_png(out, img, alpha=True, grab=(CENTRE - x0, len(img)))
        print("%s  %dx%d" % (os.path.basename(out), len(img[0]), len(img)))
    for n, size in enumerate((23, 15)):
        draw_flash("AB"[n], size, n, y1 + 1)


def draw_flash(letter, size, seed, bottom):
    """SVMZ: the pistol's yellow muzzle flash (drawn additive by SurvMarineFlash): a ragged star,
    pale in the middle. Its grab point is the marine's, seen from the raised gun's muzzle."""
    (fx, fy), row = POSES[3]["front"], 4                    # the muzzle's hole is GUN_FRONT's row 4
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
    write_png(sprite_path("SVMZ%s0" % letter), img, alpha=True,
              grab=(size + CENTRE - fx, size + bottom - (fy + row)))
    print("SVMZ%s0  %dx%d" % (letter, len(img[0]), len(img)))


if __name__ == "__main__":
    main()
