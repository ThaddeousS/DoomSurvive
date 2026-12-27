"""The models that have to fit the maps or the next segment exactly: doors, counters, stalls, signs, vents, pipes, the fence.
Boxes, tubes and plates (props3d.Build) covered with the surfaces tools/generate/gen_textures.py draws. tools/make/make_props.py builds
them. A function returns {frame letter: shape}.
"""
import math

import numpy as np

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from props3d import Build
from props_draw import ARROW, blot, far, holes, net, on, paint, rust, turn, write_text


# ---------------------------------------------------------------- doors

def blast_door():
    b = Build()
    b.box((-64, 64), (0, 128), (48, 64), "steel_grey", front="blast_door", back="blast_door", span=64)
    return {"A": b.shape()}


# a leaf's width and height: hinged 1 unit inside a 64 x 96 opening, it just reaches into the walls and the ceiling round it,
# so no light shows past it
LEAF_X, LEAF_H = (-1.05, 63.05), 96.05


def swing_door():
    out = {}
    for f, front, edge in (("A", "wood_door", "wood_dark"), ("B", "steel_door", "steel_grey")):
        b = Build()
        b.box(LEAF_X, (0, LEAF_H), (-2.5, 2.5), edge, front=front, back=(front, {"flip": True}))
        for z in (-1, 1):                                  # handles / push plates standing proud
            if f == "B":
                b.tube((56.5, 46, z * 2.4), (56.5, 46, z * 5), 0.8, "steel_brushed", sides=6)
                b.box((49.5, 57.5), (45.2, 46.8), (min(z * 4.2, z * 5.4), max(z * 4.2, z * 5.4)), "steel_brushed")
            else:
                b.box((54, 59.5), (38, 56), (min(z * 2.4, z * 2.9), max(z * 2.4, z * 2.9)), "steel_brushed", span=30)
        out[f] = b.shape()
    out["C"] = gate_leaf()
    out["D"] = glass_leaf()
    return out


PLANKS_HW, PLANKS_H = 79, 128        # OFFICE's blocked doors: the space behind them (build_office.py), its ceiling
GLASS_DOOR_H = LEAF_H       # the glass office door (models draw at their size in map units)


def glass_leaf():
    """A white aluminium framed glass door leaf for SurvSwingDoor (arg1 GLASS), hinged at x 0; its pane is a see-through
    actor of its own (office_glass C, SurvGlassPane)."""
    b = Build()
    H = GLASS_DOOR_H
    for x in ((LEAF_X[0], 3.5), (58, LEAF_X[1])):
        b.box(x, (0, H), (-1.2, 1.2), "steel_white", span=60)
    b.box((3.5, 58), (0, 7), (-1.2, 1.2), "steel_white", span=60)
    b.box((3.5, 58), (H - 3.5, H), (-1.2, 1.2), "steel_white", span=60)
    for z in (-1, 1):                                      # a long pull bar on two stand-offs, both sides
        b.tube((55, 26, z * 3.6), (55, 54, z * 3.6), 0.7, "steel_brushed", sides=8)
        for y in (29, 51):
            b.tube((55, y, z * 3.6), (59, y, z * 1), 0.45, "steel_brushed", sides=6)
    return b.shape(seed=41)


def door_planks():
    """Planks nailed across OFFICE's blocked double doors from the far side: a board every foot from the floor to the
    ceiling, none quite level, and a second row behind them over the gaps, so nothing shows through. The origin is the
    middle of the doors' line; PLANKS_HW either way reaches behind the walls beside the doorway."""
    b = Build()
    rng = np.random.default_rng(12)

    def plank(y, h, z, gain):                              # its middle's height, how tall, its front face
        tip = rng.uniform(-1.3, 1.3)
        (l, r), x = (y - tip, y + tip), PLANKS_HW
        look = dict(span=128, gain=gain, tint=(1, rng.uniform(.95, 1.0), rng.uniform(.86, 1.0)))
        v, tall = rng.uniform(0, 1 - h / x), h / x         # its own strip of the picture (twice as wide as high), end to end
        b.quad((-x, l + h / 2, z), (x, r + h / 2, z), (-x, l - h / 2, z), "plank_rough", flip=bool(rng.integers(2)), **dict(look, span=None, part=(0, v, 1, v + tall)))
        look["gain"] = gain * 0.6                          # the sawn edges
        b.quad((-x, l + h / 2, z - 2), (x, r + h / 2, z - 2), (-x, l + h / 2, z), "plank_rough", **look)
        b.quad((-x, l - h / 2, z), (x, r - h / 2, z), (-x, l - h / 2, z - 2), "plank_rough", **look)
    n = 11
    step = PLANKS_H / n
    for k in range(n):
        plank((k + 0.5) * step, step - rng.uniform(0.6, 2.4), -5.5 - rng.uniform(0, 0.8), rng.uniform(0.6, 0.88))
    for k in range(n + 1):
        plank(k * step, 8, -8.6 - rng.uniform(0, 0.4), rng.uniform(0.34, 0.45))
    return {"A": b.shape(seed=12)}


def gate_leaf():
    """A chain-link gate leaf for SurvSwingDoor (arg1 FENCE): galvanised tube frame, a mid rail, the wire net, a latch;
    the fence's height (75), hinged at x 0 like the doors."""
    b = Build()
    for x, r in ((0, 1.3), (61, 1.1)):
        b.tube((x, 0, 0), (x, 75, 0), r, "steel_galvanised", sides=8, span=30)
    for y, r in ((73.5, 1.0), (2, 1.0), (38, 0.8)):
        b.tube((0, y, 0), (61, y, 0), r, "steel_galvanised", sides=6, span=30)
    n0 = len(b.patches)
    b.quad((0, 73, 0.1), (61, 73, 0.1), (0, 2.5, 0.1), "steel_galvanised", span=40)
    b.quad((61, 73, -0.1), (0, 73, -0.1), (61, 2.5, -0.1), "steel_galvanised", span=40)
    b.box((57, 60.5), (40, 46), (-1.6, 1.6), "steel_grey")
    s = b.shape(seed=31)
    rust(s, 31)
    net(s, (n0, n0 + 1))
    return s


def elevator_leaves(gap, notice=False, pried=False, lit=""):         # lit: the floor its display shows
    b = Build()
    b.seed = 7
    for x in ((-32, -28), (28, 32)):
        b.box(x, (0, 112), (0, 4), "steel_brushed", span=70)
    b.box((-28, 28), (96, 112), (0, 4), "steel_brushed", span=70)
    b.box((-28, 28), (0, 1), (0, 4), "steel_rust" if pried else "steel_brushed")
    w = 28 - gap                                       # what still shows of a leaf: the rest is in the wall
    if w > 0:
        b.quad((-28, 96, 2), (-gap, 96, 2), (-28, 1, 2), "elevator_leaf", part=(1 - w / 28, 0, 1, 1), gain=0.95)
        b.quad((gap, 96, 2), (28, 96, 2), (gap, 1, 2), "elevator_leaf", part=(0, 0, w / 28, 1), gain=0.95)
        b.quad((-gap, 96, 2), (-gap, 96, 0.4), (-gap, 1, 2), "steel_black")
        b.quad((gap, 96, 0.4), (gap, 96, 2), (gap, 1, 0.4), "steel_black")
    if pried:
        b.quad((-gap, 96, 0.3), (gap, 96, 0.3), (-gap, 1, 0.3), (7, 7, 8))
    b.box((-7, 7), (99.5, 109), (3.6, 4.5), "steel_black", front="glass_dark")
    if notice:
        b.box((6, 18), (56, 72), (2.1, 2.5), (214, 208, 190))
    s = b.shape()
    for i, flip in ((-1, 1), (1, -1)):                 # direction arrows
        m = on(s, "z+", lambda p: (p[..., 2] > 3.9) & (p[..., 1] > 98))
        p = s.point[m]
        a = np.clip((0.8 - far(np.stack([p[:, 0] - i * 16, (p[:, 1] - 104) * flip + 1.6], -1), ARROW)) * 3, 0, 1)
        up = lit and i < 0
        paint(s, m, (70, 235, 110) if up else (34, 36, 38), a, 1 if up else None)
    if lit:
        write_text(s, "z+", lit, (0, 104.2), 6, (255, 170, 50), 0.65, worn=0, glow=1, limit=lambda p: p[..., 2] > 4.3)
    if notice:
        m = on(s, "z+", lambda p: abs(p[..., 2] - 2.5) < 0.1)
        p = s.point[m]
        line = (np.abs((p[:, 1] * 0.5) % 1 - 0.5) < 0.2) & (p[:, 1] < 65) & (p[:, 1] > 58) & (np.abs(p[:, 0] - 12) < 4.5 - (p[:, 1] < 60) * 2)
        paint(s, m, (70, 66, 60), line * 0.8)
        paint(s, m, (150, 30, 24), ((np.abs(p[:, 1] - 68.5) < 1.6) & (np.abs(p[:, 0] - 12) < 4.5)) * 0.85)
    if pried:
        for k, (y, r) in enumerate(((58, 6), (47, 8), (36, 5), (70, 3), (28, 3))):
            blot(s, (gap + 3, y, 2), r, (92, 10, 8), 0.85, k, "z+")
    return holes(s, 4, "z+", (-26, 26), (20, 80), 3 + notice)


SLIDE = (4, 10, 16, 21, 25.5, 28)       # the gap from the middle, frame by frame, as the doors slide open; the last = open


def elevator_door():
    make = elevator_leaves
    out = {"A": make(0.25), "B": make(0.25, notice=True), "C": make(5.5, pried=True),
           "J": broken_elevator_door(burnt=False), "K": broken_elevator_door(burnt=True)}
    for f, f3, g in zip("DEFGHI", "LMNOPQ", SLIDE):
        out[f], out[f3] = make(g, lit="1"), make(g, lit="3")    # L-Q: ATRIUM's, floor 3
    return out


def elevator_door_floors():
    """The working door sliding open on the floors SVEL has no letters left for: A-F OFFICE's (2), G-L BASEMENT01's (B1)."""
    return {f: elevator_leaves(g, lit=floor) for floor, letters in (("2", "ABCDEF"), ("B1", "GHIJKL")) for f, g in zip(letters, SLIDE)}


def broken_elevator_door(burnt):
    """ATRIUM's upper storeys: doors that will never open again, the shaft black behind them, the display smashed. Either one
    leaf off its track, its foot swung over the other one's, or (burnt) both buckled outward and scorched from inside the shaft."""
    b = Build()
    b.seed = 17 + burnt
    for x in ((-32, -28), (28, 32)):
        b.box(x, (0, 112), (0, 4), "steel_brushed", span=70, gain=0.8)
    b.box((-28, 28), (96, 112), (0, 4), "steel_brushed", span=70, gain=0.8)
    b.box((-28, 28), (0, 1), (0, 4), "steel_rust")
    b.quad((-28, 96, 0.2), (28, 96, 0.2), (-28, 1, 0.2), (6, 6, 7))

    def leaf(x0, x1, z, part, swing=0.0, bulge=0.0, torn=0.0):
        """swing: degrees about its outer top corner, the foot toward the middle; bulge: out of the frame, most by the
        middle edge; torn: how far that edge is bent back from the middle."""
        s = 1 if x0 >= 0 else -1                           # the right leaf / the left one
        a = math.radians(swing) * s

        def at(u, v):
            x, y = x0 + (x1 - x0) * u, 96 - 95 * v
            inner = u if s < 0 else 1 - u                  # 1 at the middle edge
            hit = np.exp(-((v - 0.52) / 0.2) ** 2)
            x = x + s * torn * inner ** 2 * hit * (1 + 0.35 * np.sin(v * 19 + s))
            out = z + bulge * inner * hit + 0.5 * bulge / 5 * np.sin(v * 23 + u * 7)
            px, py = x - 28 * s, y - 96
            return np.stack([28 * s + px * math.cos(a) + py * math.sin(a), 96 - px * math.sin(a) + py * math.cos(a), out], -1)
        b.patch(at, x1 - x0, 95, "elevator_leaf", nu=8 if bulge else 1, nv=20 if bulge else 1, part=part, gain=0.62 if burnt else 0.88)
        if swing:                                          # the swung leaf's thickness, along its middle edge and its outer one
            for u, f in ((0.0, 1), (1.0, -1)):
                top, foot = [at(np.array(u), np.array(v)) for v in (0.0, 1.0)]
                back = np.array((0, 0, -1.4))
                p, q, r = (top + back, top, foot + back) if f > 0 else (top, top + back, foot)
                b.quad(p, q, r, "steel_black")
    if burnt:
        leaf(-28, -0.4, 1.4, (0, 0, 1, 1), bulge=6.5, torn=12)
        leaf(0.4, 28, 1.4, (0, 0, 1, 1), bulge=4.5, torn=8)
    else:
        leaf(-28, -0.2, 1.2, (0, 0, 1, 1))
        leaf(0.2, 28, 3.0, (0, 0, 1, 1), swing=6.5)
    b.box((-7, 7), (99.5, 109), (3.6, 4.5), "steel_black", front="glass_dark")
    for k, (x, y) in enumerate(((-3, 101), (2, 103), (5, 100))):       # wires hanging out of the display
        b.tube((x, y, 4.3), (x + 1.5 - k, y - 9 - 2 * k, 5.2), 0.3, ((120, 30, 26), (34, 34, 36), (150, 128, 40))[k], sides=5)
    s = b.shape()
    m = on(s, "z+", lambda p: (p[..., 2] > 4.3) & (np.abs(p[..., 0]) < 7) & (p[..., 1] > 99))
    p = s.point[m]                                         # its glass starred
    rays = [(1, 104, 1 + 9 * math.cos(q), 104 + 9 * math.sin(q)) for q in (0.3, 1.2, 2.2, 3.0, 3.9, 4.8, 5.6)]
    paint(s, m, (170, 178, 180), np.clip((0.3 - far(p[:, :2], rays)) * 5, 0, 0.9))
    paint(s, m, (4, 4, 5), np.clip((1.8 - np.linalg.norm(p[:, :2] - (1, 104), axis=1)) * 2, 0, 1))
    rust(s, 23 + burnt, 0.66)
    if burnt:
        for k, (x, y, r) in enumerate(((0, 48, 21), (-7, 70, 12), (6, 26, 11), (0, 97, 13))):
            blot(s, (x, y, 3), r, (13, 11, 10), 0.85, 40 + k, "z+")
    else:
        m = on(s, "z+", lambda p: (p[..., 2] < 3.5) & (p[..., 1] < 96))
        p = s.point[m]                                     # bright scrapes where the loose leaf dragged over the other
        rng = np.random.default_rng(5)
        cuts = [(x, y, x + rng.uniform(5, 12), y + rng.uniform(-3, 1)) for x, y in zip(rng.uniform(-22, 8, 9), rng.uniform(8, 60, 9))]
        paint(s, m, (196, 196, 190), np.clip((0.35 - far(p[:, :2], cuts)) * 5, 0, 0.8))
        blot(s, (4, 40, 3), 9, (18, 16, 14), 0.7, 9, "z+")
        blot(s, (-14, 76, 1), 11, (18, 16, 14), 0.6, 10, "z+")
    return holes(s, 9, "z+", (-26, 26), (14, 90), 31 + burnt)


def elevator_panel():
    """The call buttons: A whole, B smashed (ATRIUM's upper storeys): the plate prised off at the top, one button gone, wires out."""
    b = Build()
    b.box((-5, 5), (0, 18), (0, 1.6), "steel_brushed", span=30)
    for y in (5.2, 12.8):
        b.box((-2.6, 2.6), (y - 2.6, y + 2.6), (1.5, 2.0), "steel_black")
        b.box((-1.8, 1.8), (y - 1.8, y + 1.8), (1.9, 2.5), (84, 86, 84))
    s = b.shape()
    for y, flip in ((5.2, -1), (12.8, 1)):
        m = on(s, "z+", lambda p: p[..., 2] > 2.2)
        p = s.point[m]
        paint(s, m, (20, 21, 22), np.clip((0.9 - far(np.stack([p[:, 0], (p[:, 1] - y) * flip + 0.7], -1) * 2.6, ARROW)) * 3, 0, 1))
    b = Build()
    b.box((-5, 5), (0, 18), (0, 0.5), "steel_black")       # the open box in the wall
    z = lambda y: 0.8 + 0.16 * y                           # the plate, leaning out from its foot
    b.quad((-4.2, 17.4, z(17.4)), (5.6, 16.6, z(16.6)), (-5, 0, z(0)), "steel_brushed", span=30, gain=0.7)
    b.quad((5.6, 16.6, z(16.6) - 0.3), (-4.2, 17.4, z(17.4) - 0.3), (4.8, -0.8, z(0) - 0.3), "steel_black")
    b.box((-2.2, 1.6), (3.4, 7.2), (1.2, 2.2), "steel_black")
    for k, (x, c) in enumerate(((-2.4, (150, 34, 28)), (-0.6, (38, 38, 40)), (1.4, (168, 142, 40)), (3.0, (40, 76, 140)))):
        b.tube((x, 14 - k % 2, 2.6), (x * 1.3, 9.5 - 1.3 * k, 4.6), 0.28, c, sides=5)
        b.tube((x * 1.3, 9.5 - 1.3 * k, 4.6), (x * 1.5 + 0.8, 6.5 - 1.5 * k, 4.0), 0.28, c, sides=5)
    w = b.shape(seed=6)
    m = on(w, "z+", lambda p: np.abs(p[..., 2] - z(p[..., 1])) < 0.25)
    d = np.linalg.norm(w.point[m][:, :2] - (0, 12.6), axis=1)     # the hole where the upper button was
    paint(w, m, (6, 6, 7), np.clip((2.7 - d) * 3, 0, 1))
    blot(w, (0, 12, 2.6), 6.5, (14, 12, 11), 0.9, 3, "z+")
    return {"A": s, "B": w}


def elevator_buttons():
    """The car's floor buttons: A the emergency brake on (all red), B / C / D / E released, on floor 1 / B1 / 2 / 3 (that one amber,
    the others that work white, the rest dead: red; B2 and 4-10 always red), F / G / H floor 1 / B1 / 2 again with 3 working too. The display at the top shows the floor; A is LOBBY's, the brake's map."""
    return {f: elevator_buttons_lit(here, braked, third) for f, here, braked, third in (
        ("A", "1", True, False), ("B", "1", False, False), ("C", "B1", False, False), ("D", "2", False, False),
        ("E", "3", False, True), ("F", "1", False, True), ("G", "B1", False, True), ("H", "2", False, True))}


def elevator_buttons_lit(here, braked, third):
    b = Build(density=5)                                   # small lettering, seen from close by
    b.box((-7, 7), (0, 40), (0, 1.5), "steel_brushed", span=40)
    b.box((-4.6, 4.6), (31.5, 37.5), (1.4, 2.0), "steel_black", front="glass_dark")
    floors = [("10", 3, 27), ("9", -3, 27), ("8", 3, 22.4), ("7", -3, 22.4), ("6", 3, 17.8), ("5", -3, 17.8), ("4", 3, 13.2), ("3", -3, 13.2),
              ("2", 3, 8.6), ("1", -3, 8.6), ("B1", -3, 4), ("B2", 3, 4)]
    for _, x, y in floors:
        b.box((x - 1.9, x + 1.9), (y - 1.9, y + 1.9), (1.4, 2.0), (38, 40, 42))
    s = b.shape()
    write_text(s, "z+", here, (0, 34.5), 3.8, (255, 170, 50), 0.5, worn=0, glow=1, limit=lambda p: (p[..., 2] > 1.9) & (p[..., 1] > 31))
    for name, x, y in floors:
        works = ("B1", "1", "2") + (("3",) if third else ())
        c = (220, 40, 30) if braked or name not in works else (255, 176, 60) if name == here else (235, 235, 225)
        box = lambda p, x=x, y=y: (p[..., 2] > 1.9) & (np.abs(p[..., 0] - x) < 2) & (np.abs(p[..., 1] - y) < 2)
        m = on(s, "z+", box)
        p = s.point[m]
        ring = np.maximum(np.abs(p[:, 0] - x), np.abs(p[:, 1] - y))
        paint(s, m, c, np.where(ring > 1.5, 0.85, 0.1), 0.9)
        write_text(s, "z+", name, (x, y), 2.0, c, 0.2, worn=0, glow=1, limit=box, wide=0.6 if len(name) > 1 else 1, gap=1.4)
    return s


# ---------------------------------------------------------------- the reception and kitchen runs

def reception_base(b, ends=""):
    x0, x1 = (-13 if "l" in ends else -16), (13 if "r" in ends else 16)
    b.box((x0, x1), (0, 4), (4, 12), "steel_black")
    b.box((x0, x1), (4, 41), (4, 13), "wood_dark", front=("wood_slats", {"part": ((x0 + 16) / 32, 0, (x1 + 16) / 32, 0.95)}))
    b.box((x0, x1), (25, 27.4), (12.9, 13.8), "steel_brushed", span=40)
    b.box((x0, x1), (41, 45), (2, 14), "stone_cream", span=36)
    b.box((x0, x1), (28, 31), (-14, 4), "wood_dark", span=36)
    if "l" in ends:
        b.box((-16, -13), (0, 45), (-14, 14), "wood_slats", span=32)
    if "r" in ends:
        b.box((13, 16), (0, 45), (-14, 14), "wood_slats", span=32)
    return b


def reception_counter():
    out = {}
    for f, ends, seed in (("A", "", 2), ("B", "l", 3), ("C", "r", 4)):
        s = reception_base(Build(), ends).shape(seed=seed)
        holes(s, 4, "z+", (-12, 12), (8, 38), seed, 0.6)
        if f != "C":
            blot(s, (-8 if f == "A" else 4, 16, 13), 6, (22, 17, 13), 0.9, seed, "z+")
        out[f] = s
    return out


def reception_drawers():
    def make(opened):
        b = reception_base(Build())
        b.box((-11, 11), (2, 28), (-12, 3), "steel_grey")
        for k, y in enumerate((20, 12, 4)):
            z = -19.5 if opened and k == 0 else -12.2
            b.box((-10, 10), (y, y + 7), (z - 0.8, z), "steel_grey", span=30, gain=1.12)
            b.box((-3, 3), (y + 3.2, y + 4.4), (z - 1.7, z - 0.7), "steel_brushed")
            if opened and k == 0:
                b.box((-9.6, 9.6), (y, y + 6.5), (z, -12), "steel_grey", top=("drawer_inside", {"gain": 0.8}))
        return b.shape(seed=5)
    return {"A": make(False), "B": make(True)}


def kitchen_base(b, drawer=False, sink=False):
    b.box((-16, 16), (0, 4), (-12, 10), "steel_black")
    b.box((-16, 16), (4, 33), (-12, 10.6), "laminate_cream", front=((60, 54, 44), {}))
    for i, x in enumerate(((-15.6, -0.4), (0.4, 15.6))):
        z = 18 if drawer and i == 0 else 11.6
        mid = (x[0] + x[1]) / 2
        b.box(x, (25.8, 32.4), (z - 1, z), "laminate_cream", span=26)
        b.box((mid - 2.5, mid + 2.5), (28.7, 29.6), (z, z + 0.9), "steel_brushed")
        if drawer and i == 0:
            b.box((x[0] + 0.6, x[1] - 0.6), (26.2, 31.6), (10, z - 0.9), "wood_inside", top="drawer_inside")
        b.box(x, (4.6, 25), (10.6, 11.6), "laminate_cream", span=26)
        hx = x[1] - 2 if i == 0 else x[0] + 2
        b.box((hx - 0.5, hx + 0.5), (16, 22), (11.6, 12.5), "steel_brushed")
    if not sink:
        b.box((-16, 16), (33, 36), (-12, 12), "granite_black", span=30)
        return b
    x0, x1, z0, z1, y = -10, 10, -5, 7, 28.5
    for x, z in (((-16, 16), (7, 12)), ((-16, 16), (-12, -5)), ((-16, -10), (-5, 7)), ((10, 16), (-5, 7))):
        b.box(x, (33, 36), z, "granite_black", span=30)
    b.quad((x0, y, z0), (x1, y, z0), (x0, y, z1), "steel_brushed", gain=0.75)
    b.quad((x0, 36.4, z0), (x1, 36.4, z0), (x0, y, z0), "steel_brushed", gain=0.8)
    b.quad((x1, 36.4, z1), (x0, 36.4, z1), (x1, y, z1), "steel_brushed", gain=0.6)
    b.quad((x0, 36.4, z1), (x0, 36.4, z0), (x0, y, z1), "steel_brushed", gain=0.7)
    b.quad((x1, 36.4, z0), (x1, 36.4, z1), (x1, y, z0), "steel_brushed", gain=0.7)
    for xs, zs in (((x0 - 1, x1 + 1), (z1, z1 + 1)), ((x0 - 1, x1 + 1), (z0 - 1, z0)), ((x0 - 1, x0), (z0, z1)), ((x1, x1 + 1), (z0, z1))):
        b.box(xs, (36, 36.5), zs, "steel_brushed")
    b.disc((0, 28.7, 1), (0, 1, 0), 1.6, (34, 24, 18), 8)
    b.tube((0, 36, -8), (0, 44, -8), 0.9, "steel_brushed", sides=8)
    b.tube((0, 43.6, -8.6), (0, 43.6, -1.5), 0.8, "steel_brushed", sides=8)
    b.tube((0, 41.6, -2), (0, 44, -2), 0.8, "steel_brushed", sides=8)
    for x, c in ((-4, (176, 40, 34)), (4, (46, 74, 160))):
        b.tube((x, 36, -8), (x, 38, -8), 0.8, "steel_brushed", sides=8)
        b.tube((x, 38, -8), (x, 39.2, -8), 1.3, c, sides=8)
    return b


def kitchen_counter():
    a = kitchen_base(Build())
    a.box((2, 12), (36, 37.2), (-9, -2), (206, 198, 178))      # a folded towel
    a.box((2.4, 11.8), (37.1, 38.2), (-8.6, -2.2), (196, 188, 168))
    return {"A": a.shape(seed=2), "B": kitchen_base(Build(), sink=True).shape(seed=3)}


def kitchen_cabinet():
    out, white = {}, (214, 208, 194)
    for f, d in (("A", False), ("B", True)):
        b = kitchen_base(Build(), drawer=d)
        b.tube((-7, 36, -5), (-7, 42, -5), 2.9, white, sides=12)      # a mug
        b.disc((-7, 42.05, -5), (0, 1, 0), 2.4, (44, 26, 16), 12)
        b.box((-4.4, -2.8), (37.5, 38.5), (-5.4, -4.6), white).box((-3.6, -2.8), (37.5, 41), (-5.4, -4.6), white)
        b.box((-4.4, -2.8), (40.2, 41.2), (-5.4, -4.6), white)
        out[f] = b.shape(seed=4)
    return out


# ---------------------------------------------------------------- restrooms, signs

def toilet_stall():
    out = {}
    for f in "ABC":
        b = Build()
        for x in ((-32, -30), (30, 32)):
            b.box(x, (10, 70), (0, 62), "laminate_green", span=64)
            for z in (4, 56):
                b.box((x[0] - 0.2, x[1] + 0.2), (0, 10), (z - 0.8, z + 0.8), "steel_brushed", span=30)
        for x in ((-32, -20), (20, 32)):
            b.box(x, (6, 70), (62, 64), "laminate_green", span=64)
            b.box(x, (0, 6), (61.8, 64.2), "steel_brushed", span=30)
        b.box((-32, 32), (70, 72), (61, 64), "steel_brushed", span=50)
        for y in (16, 60):
            b.box((-20.4, -18), (y, y + 4), (61, 64.4), "steel_brushed", span=30)
        if f == "A":
            b.box((-18.6, 19.6), (10, 68), (62.2, 63.8), "laminate_green", span=64, gain=1.05)
            b.box((14, 17), (37, 40), (63.6, 64.8), "steel_brushed", span=30)
        if f == "B":
            b.box((-19.6, -18), (10, 68), (24, 62), "laminate_green", span=64, gain=1.05)
            b.box((-18.2, -17), (37, 40), (27, 30), "steel_brushed", span=30)
        out[f] = holes(b.shape(seed=6), 3, "z+", (-31, 31), (20, 66), 4, 0.5)
    return out


def mirror():
    out = {}
    for f, skin in zip("ABC", ("mirror_dusty", "mirror_cracked", "mirror_shattered")):
        b = Build()
        b.box((-11, 11), (1, 29), (0, 1.4), "steel_grey", front=skin)
        for x, y in (((-12, 12), (28.5, 30)), ((-12, 12), (0, 1.5)), ((-12, -10.5), (1.5, 28.5)), ((10.5, 12), (1.5, 28.5))):
            b.box(x, y, (0, 2), "steel_brushed", span=30)
        out[f] = b.shape()
    return out


def person(dress):
    """A washroom figure's body, units round (0, 0)."""
    body = [(0, 2.2, 0, -1), (-1.2, 2, 1.2, 2), (-1.2, 2, -2.2, -1), (1.2, 2, 2.2, -1), (-.8, -1, -.8, -6), (.8, -1, .8, -6)]
    if dress:
        body += [(0, 1, -2.2, -3), (0, 1, 2.2, -3), (-2, -3, 2, -3), (-1, -1.4, 1, -1.4)]
    return body


def sign():
    out = {}
    for f, w, text in (("A", 30.5, "RECEPTION"), ("B", 30.5, "ELEVATORS"), ("C", 30.5, "RESTROOMS"), ("D", 15.5, "MEN"), ("E", 21.5, "WOMEN"),
                       ("F", 45.5, "EMPLOYEES ONLY"), ("G", 33.5, "MECHANICAL")):
        b = Build()
        b.box((-w + 1, w - 1), (1, 16), (0, 1.4), "sign_blue", span=60)
        for x, y in (((-w, w), (15.6, 17)), ((-w, w), (0, 1.4)), ((-w, -w + 1.4), (1.4, 15.6)), ((w - 1.4, w), (1.4, 15.6))):
            b.box(x, y, (0, 2), "steel_brushed", span=50)
        s = b.shape(seed=ord(f))
        plate, x = (lambda p: p[..., 2] < 1.6), 0
        if f in "DE":
            x = 4
            m = on(s, "z+", plate)
            p = s.point[m][:, :2] - (-w + 6.5, 8.6)
            d = np.minimum(far(p, person(f == "E")) - 0.75, np.linalg.norm(p - (0, 4.4), axis=1) - 1.35)
            paint(s, m, (226, 228, 226), np.clip(0.5 - d * s.d, 0, 1))
        write_text(s, "z+", text, (x, 8.5), 6.6 if len(text) < 12 else 6.4, (226, 228, 226), 0.5, gap=1.7, wide=0.84, worn=0.22, limit=plate)
        holes(s, 1 + ord(f) % 2, "z+", (-w + 4, w - 4), (3, 14), ord(f), 0.7)
        out[f] = blot(s, (w * 0.8, 1, 1.4), 5, (20, 18, 16), 0.5, ord(f), "z+")
    return out


# ---------------------------------------------------------------- vents, pipes, lamps

def vent_cover():
    b = Build()
    x, z = 24, (23, 26)
    for xs, ys in (((-x, x), (28.5, 32)), ((-x, x), (0, 3.5)), ((-x, -x + 3.5), (3.5, 28.5)), ((x - 3.5, x), (3.5, 28.5))):
        b.box(xs, ys, z, "steel_galvanised", span=50)
    b.box((-1, 1), (3.5, 28.5), (23.6, 25.4), "steel_galvanised", span=50)
    for i in range(7):                                     # slats
        c = 5.6 + i * 3.45
        b.quad((-20.5, c + 1.2, 23.8), (20.5, c + 1.2, 23.8), (-20.5, c - 1.0, 25.2), "steel_galvanised", span=50)
        b.quad((20.5, c + 1.2, 23.8), (-20.5, c + 1.2, 23.8), (20.5, c - 1.0, 25.2), "steel_galvanised", span=50, gain=0.7)
    for px in (-22.2, 22.2):
        for py in (1.8, 30.2):
            b.tube((px, py, 25.8), (px, py, 26.5), 0.8, "steel_brushed", sides=6)
    s = b.shape()
    for k, at in enumerate(((-20, 3, 26), (15, 29, 26), (22, 12, 26))):
        blot(s, at, 5, (112, 62, 30), 0.6, k)
    # E: pried off, lying on its back
    return {"A": s, "E": s.moved(turn("x", -90), (0, 16, 24.5), (0, -12.5, -24.5))}


def wall_pipe():
    out = {}
    (by, bz), (sy, sz) = (56, 8), (42.5, 6.5)
    for f in "ABC":
        b = Build()
        for x0, x1 in ((-32, 32),) if f != "C" else ((-32, -25), (26, 32)):
            b.tube((x0, by, bz), (x1, by, bz), 5, "pipe_green", sides=14, span=40)
            b.tube((x0, sy, sz), (x1, sy, sz), 3.2, "steel_rust", sides=10, span=40)
        if f == "C":                                       # torn ends are dark inside
            for x, d in ((-24.9, 1), (25.9, -1)):
                b.disc((x, by, bz), (d, 0, 0), 4.2, (14, 12, 10), 10)
                b.disc((x, sy, sz), (d, 0, 0), 2.6, (14, 12, 10), 10)
        for s in (-1, 1):
            e = s * 32
            b.tube((min(e, e - s * 2.4), by, bz), (max(e, e - s * 2.4), by, bz), 7.2, "pipe_green", sides=14, span=40, gain=0.85)
            b.tube((min(e, e - s * 2), sy, sz), (max(e, e - s * 2), sy, sz), 4.8, "steel_rust", sides=10, span=40, gain=0.85)
            for k in range(6):
                a = k * math.pi / 3
                at = by + 6.1 * math.sin(a), bz + 6.1 * math.cos(a)
                b.tube((s * 29.7, *at), (s * 28.8, *at), 0.7, "steel_grey", sides=5)
            x = s * 16
            b.box((x - 2, x + 2), (36, 64), (0, 1.4), "steel_grey", span=40)
            for cy, cz, r in ((by, bz, 5.5), (sy, sz, 3.7)):
                if f != "C":
                    b.tube((x - 1.6, cy, cz), (x + 1.6, cy, cz), r, "steel_black", sides=14, span=40)
                else:                                      # only the lower half of each clamp is left
                    b.box((x - 1.6, x + 1.6), (cy - r - 0.6, cy - r + 1), (1.4, cz + 2), "steel_black")
                    b.box((x - 1.6, x + 1.6), (cy - r, cy - 1), (cz + 1.4, cz + 2.8), "steel_black")
                b.box((x - 1.2, x + 1.2), (cy - 1, cy + 1), (1.2, cz - r + 0.6), "steel_grey")
        if f == "A":                                       # a valve with its red wheel
            b.tube((-4, by, bz), (4, by, bz), 6.4, "pipe_green", sides=14, span=40, gain=0.9)
            b.tube((0, by, bz + 5), (0, by, 15), 1.2, "steel_grey", sides=8)
            rim = lambda t: (6 * math.cos(t), by + 6 * math.sin(t), 14.6)
            for k in range(14):
                b.tube(rim(2 * math.pi * k / 14), rim(2 * math.pi * (k + 1) / 14), 0.9, (164, 34, 28), sides=6, caps=False)
            for k in range(4):
                b.tube((0, by, 14.6), rim(math.pi / 2 * k + 0.4), 0.6, (150, 32, 26), sides=5, caps=False)
        s = b.shape(seed=3)
        for k in range(5):
            blot(s, (-26 + k * 13, 53 + (k % 3) * 2, 12), 4, (116, 62, 28), 0.6, k)
        out[f] = s
    return out


def lobby_light():
    """Two nested square rings of lit acrylic on a flush ceiling mount."""
    lit, off, grey = (255, 246, 226), (196, 194, 184), "steel_brushed"

    def ring(b, r, w, y0, y1, glow, gone=(), move=None):
        n0 = len(b.patches)
        for k, (x, z) in enumerate((((-r, r), (r - w, r)), ((-r, r), (-r, -r + w)), ((-r, -r + w), (-r + w, r - w)), ((r - w, r), (-r + w, r - w)))):
            g = glow and k not in gone
            b.box(x, (y0, y1), z, "acrylic_lit", span=30, tint=np.array(lit if g else off if not glow else (120, 116, 106)) / 255, glow=1.0 if g else 0, skip="t")
            b.box(x, (y1, y1 + 0.8), z, grey, span=40)
        if move is not None:
            for p in b.patches[n0:]:
                p["at"] = (lambda f: lambda u, v: move(f(u, v)))(p["at"])
    out = {}
    for f, glow, shot in (("A", True, False), ("B", False, False), ("C", True, True), ("D", False, True)):
        b = Build()
        b.box((-9, 9), (6.6, 8), (-9, 9), grey, span=40)
        ring(b, 28, 5, 3.2, 5.6, glow, (3,) if shot else ())
        for s in (-9, 9):
            b.box((-28, 28), (6, 7), (s - 0.6, s + 0.6), grey, span=40)
            b.box((s - 0.6, s + 0.6), (6, 7), (-28, 28), grey, span=40)
        tilt = None
        if shot:
            m = turn("z", -22) @ turn("x", 9)
            tilt = lambda p: (p - (-15, 4, 0)) @ m.T + (-15, 3, 0)
        ring(b, 16, 4, 1.0, 3.4, glow, (1,) if shot else (), tilt)
        for x, z in ((-14, -14), (-14, 14)) if shot else ((-14, -14), (-14, 14), (14, -14), (14, 14)):
            b.tube((x, 3, z), (x, 7, z), 0.4, grey, sides=5)
        s = b.shape(colours=48)
        if shot:
            rng = np.random.default_rng(2)
            for k in range(7):
                blot(s, (rng.uniform(10, 27), 3.2, rng.uniform(-27, 27)), 1.6, (12, 11, 10), 1, k)
                blot(s, (rng.uniform(-16, 16), 2, -14), 1.3, (12, 11, 10), 1, k + 9)
            s.glow[s.colour.max(-1) < 60] = 0
        out[f] = s
    return out


# ---------------------------------------------------------------- BASEMENT01's parking garage

HANGING_SIGNS = (("A", "ELEVATORS ^"), ("B", "< PARKING"), ("C", "PARKING >"), ("D", "EXIT ^"), ("E", "OFFICE"), ("F", "LEVEL B1"), ("G", "STAIRS v"), ("H", "STAIRS ^"), ("I", "POWER"),
                 ("J", "LABS ^"), ("K", "LEVEL 3"))
HANG = 36           # a hanging sign's height, rods included: the plate is y 0..15, the rods reach the ceiling at HANG


def hanging_sign():
    """Dark plates with a red top band and white lettering on both faces, on two rods from the ceiling. On the back the
    arrows are swapped, so from either side < / > point the same way in the world."""
    out = {}
    for f, text in HANGING_SIGNS:
        w = len(text) * 3.2 + 6
        b = Build()
        b.box((-w, w), (1, 14), (-0.8, 0.8), "sign_dark", span=60)
        for y in ((14, 15), (0, 1)):
            b.box((-w, w), y, (-1, 1), "steel_brushed", span=50)
        for x in (-w + 6, w - 6):
            b.tube((x, 15, 0), (x, HANG, 0), 0.5, "steel_grey", sides=6)
        s = b.shape(seed=ord(f))
        for face in ("z+", "z-"):
            paint(s, on(s, face, lambda p: (p[..., 1] > 1) & (p[..., 1] <= 11.6)), (50, 52, 56), 0.8)   # the drawn plate's own stripes away
            paint(s, on(s, face, lambda p: (p[..., 1] > 11.6) & (p[..., 1] < 14)), (178, 34, 30), 0.92)
            t = text if face == "z+" else text.translate(str.maketrans("<>", "><"))
            write_text(s, face, t, (0, 6.4), 6.8, (236, 236, 232), 0.55, gap=1.6, wide=0.84, worn=0.18,
                       limit=lambda p: (p[..., 1] > 1) & (p[..., 1] < 11.4))
        out[f] = blot(s, (w * 0.6, 3, 0.8), 6, (24, 22, 20), 0.4, ord(f))
    return out


def railing():
    """64 units of yellow steel pipe railing: a post at each end, a top and a middle rail."""
    b = Build()
    for x in (-31, 31):
        b.tube((x, 0, 0), (x, 36, 0), 1.2, "paint_yellow", sides=8)
        b.disc((x, 0.2, 0), (0, 1, 0), 2.6, "steel_grey", sides=10)
    b.tube((-32, 36, 0), (32, 36, 0), 1.4, "paint_yellow", sides=8, span=40)
    b.tube((-31, 18, 0), (31, 18, 0), 1.0, "paint_yellow", sides=8, span=40)
    s = b.shape(seed=5)
    for k in range(4):
        blot(s, (-24 + k * 16, 36, 0), 3, (60, 44, 24), 0.5, k)
    return {"A": s}


# ---------------------------------------------------------------- OFFICE

DESK_TOP = 26               # a SurvDeskMonitor stands on it at UDMF height 26


def office_desk():
    """A bench desk, 64 wide: ends meet the next one's. Dark top on white trestle legs; the front is the side it is used
    from. A bare, B with papers and a mug left on it."""
    out = {}
    for f in "AB":
        b = Build()
        b.box((-32, 32), (DESK_TOP - 1.5, DESK_TOP), (-16, 16), "laminate_charcoal", span=64)
        for x in (-25, 25):
            for z in (-1, 1):
                b.tube((x, 0.6, z * 13.5), (x, DESK_TOP - 2.5, z * 6), 1.0, "steel_white", sides=6, span=40)
                b.tube((x, 0, z * 13.5), (x, 0.8, z * 13.5), 1.4, "steel_black", sides=8)
            b.tube((x, 8, -11), (x, 8, 11), 0.8, "steel_white", sides=6, span=40)
            b.box((x - 1.2, x + 1.2), (DESK_TOP - 3, DESK_TOP - 1.5), (-14, 14), "steel_white", span=40)
        b.box((-25, 25), (DESK_TOP - 4.5, DESK_TOP - 1.5), (-1, 1), "steel_white", span=40)
        b.box((-20, 20), (DESK_TOP - 6.5, DESK_TOP - 5), (-9, -4), "steel_black", span=40)         # cable tray
        if f == "B":
            for x, z, w, d in ((-20, 4, 7, 9), (-17, 5.5, 7, 9), (15, 6, 9, 7)):                   # sheets of paper
                b.box((x - w / 2, x + w / 2), (DESK_TOP, DESK_TOP + 0.25 + 0.002 * abs(x)), (z - d / 2, z + d / 2), (214, 212, 204), span=20)
            b.box((20, 27), (DESK_TOP, DESK_TOP + 1.2), (-9, 0), (44, 62, 92), span=20)            # a folder
            b.tube((-27, DESK_TOP, -6), (-27, DESK_TOP + 4, -6), 1.6, (190, 188, 180), sides=8)    # a mug
            b.disc((-27, DESK_TOP + 4.02, -6), (0, 1, 0), 1.2, (46, 30, 20), sides=8)
        out[f] = b.shape(seed=ord(f))
    return out


PANEL_H, PANEL_LOW = 40, 33     # cubicle walls: 48 drawn (just over eye height), 40 (a screen behind a desk)


def cubicle_panel():
    """A free-standing partition panel 64 wide: grey blue fabric in a white frame on two flat feet. A tall, B low,
    C lying on the floor."""
    def panel(h):
        b = Build()
        for x in (-32, 30.4):
            b.box((x, x + 1.6), (0, h), (-1.4, 1.4), "steel_white", span=50)
        b.box((-30.4, 30.4), (h - 1.4, h), (-1.4, 1.4), "steel_white", span=50)
        b.box((-30.4, 30.4), (2, 5), (-1.4, 1.4), "steel_white", span=50)
        b.box((-30.4, 30.4), (5, h - 1.4), (-1.0, 1.0), "fabric_blue", span=64, skip="tulr")
        for x in (-27, 27):
            b.box((x - 1.2, x + 1.2), (0, 0.8), (-6, 6), "steel_white", span=40)
        s = b.shape(seed=int(h))
        blot(s, (12, 9, 1), 5, (40, 40, 44), 0.25, int(h))
        return s
    a = panel(PANEL_H)
    return {"A": a, "B": panel(PANEL_LOW), "C": a.moved(turn("x", 90)).moved(by=(0, 1.6, -PANEL_H / 2))}


def whiteboard():
    """A whiteboard on a wheeled stand, marker sketches on its front, blank behind."""
    b = Build()
    b.box((-30, 30), (24, 59), (-0.8, 0.8), "steel_white", front=("whiteboard_face", {"part": (.02, .03, .98, .97)}), span=80)
    for y in ((22.8, 24), (59, 60.2)):
        b.box((-31, 31), y, (-1.1, 1.1), "steel_brushed", span=60)
    for x in ((-31.2, -30), (30, 31.2)):
        b.box(x, (22.8, 60.2), (-1.1, 1.1), "steel_brushed", span=60)
    b.box((-18, 18), (21.8, 22.8), (0.6, 4), "steel_brushed", span=60)                              # tray, pens, a rubber
    b.tube((-10, 23.2, 2.4), (-4, 23.2, 2.4), 0.45, (170, 34, 30), sides=6)
    b.tube((0, 23.2, 2.8), (6, 23.2, 2.2), 0.45, (30, 60, 140), sides=6)
    b.box((9, 14), (22.8, 24.2), (1.4, 3.4), (40, 42, 46))
    for x in (-27, 27):
        b.tube((x, 2.6, 0), (x, 23, 0), 0.9, "steel_grey", sides=8)
        b.tube((x, 2.6, -10), (x, 2.6, 10), 0.9, "steel_grey", sides=8)
        for z in (-9.5, 9.5):
            b.tube((x - 0.7, 1.2, z), (x + 0.7, 1.2, z), 1.2, "steel_black", sides=8)
    b.tube((-27, 10, 0), (27, 10, 0), 0.7, "steel_grey", sides=6)
    return {"A": b.shape(seed=8)}


# the office's slanted window wall: one bay, 128 wide, leaning in over the room from the sill (the origin) up to the
# ceiling line: WINDOW_RUN in, WINDOW_RISE up in the map (build_office.py's sloped sky ceiling lies WINDOW_GAP above it)
WINDOW_RUN, WINDOW_RISE, WINDOW_GAP = 112, 136, 3.2
WINDOW_BANDS = (0, 1 / 3, 2 / 3, 1)
PANE = (178, 200, 208)


def window_at(x, t, off=0.0):
    """A point on the leaning glass: x across, t 0..1 up the slope, off = into the room from it; map units."""
    L = math.hypot(WINDOW_RUN, WINDOW_RISE)
    d = WINDOW_GAP + off
    return (x, WINDOW_RISE * t - d * WINDOW_RUN / L, WINDOW_RUN * t + d * WINDOW_RISE / L)


def office_window():
    """The frame: white mullions and cross bars. A plain, B its roller blind half down, C the glass shot out (bent bar)."""
    out = {}
    for f in "ABC":
        b = Build()
        for x in (-64, 0):
            b.tube(window_at(x, 0.0), window_at(x, 1.0), 3.4, "steel_white", sides=4, span=60)
        # the head beam: closes the window against the room's ceiling (its top and back go into the ceiling)
        b.box((-64, 64), (WINDOW_RISE - 7, WINDOW_RISE + 1), (WINDOW_RUN - 5, WINDOW_RUN + 7), "steel_white", span=60)
        for k, t in enumerate(WINDOW_BANDS):
            t = min(max(t, 0.012), 0.985)
            if f == "C" and k == 2:                        # knocked loose, hanging from one end in the left half
                b.tube(window_at(-64, t), window_at(-6, t - 0.2, 5), 2.2, "steel_white", sides=4, span=60)
                b.tube(window_at(0, t), window_at(64, t), 2.6, "steel_white", sides=4, span=60)
            else:
                b.tube(window_at(-64, t), window_at(64, t), 2.6, "steel_white", sides=4, span=60)
        if f == "B":
            b.tube(window_at(-61, 0.965, 8), window_at(61, 0.965, 8), 2.6, "steel_white", sides=10, span=60)
            for lo, x0, x1 in ((0.48, -60, -2), (0.36, 2, 60)):
                tl, tr, bl = window_at(x1, 0.965, 6), window_at(x0, 0.965, 6), window_at(x1, lo, 6)
                b.quad(tr, tl, window_at(x0, lo, 6), "blind_fabric", span=64)                       # seen from the room
                tl, tr, bl = window_at(x1, 0.965, 5.2), window_at(x0, 0.965, 5.2), window_at(x1, lo, 5.2)
                b.quad(tl, tr, bl, "blind_fabric", span=64, gain=0.9)                              # and from behind
                b.tube(window_at(x0, lo, 6), window_at(x1, lo, 6), 1.0, "steel_white", sides=6, span=60)
        out[f] = b.shape(seed=ord(f))
    return out


def office_glass():
    """See-through panes (drawn translucent: SurvGlassPane). A: a window bay's six; B: what's left of a shot-out one; C: the
    glass door's, both faces."""
    out = {}
    for f in "AB":
        b = Build()
        for x0, x1 in ((-62, -2), (2, 62)):
            for t0, t1 in zip(WINDOW_BANDS, WINDOW_BANDS[1:]):
                b.quad(window_at(x0, t1), window_at(x1, t1), window_at(x0, t0), PANE)
        s = b.shape(seed=3, colours=0)
        if f == "B":                                       # jagged shards along the frame, two panes untouched
            rng = np.random.default_rng(5)
            p = s.point
            t = p[..., 2] / WINDOW_RUN
            side = np.minimum(np.abs(np.abs(p[..., 0]) - 2), np.abs(np.abs(p[..., 0]) - 62))
            up = np.min([np.abs(t - k) for k in WINDOW_BANDS], 0) * math.hypot(WINDOW_RUN, WINDOW_RISE)
            edge = np.minimum(side, up)
            teeth = 4 + 9 * np.abs(((p[..., 0] + p[..., 1] * 1.3) / 17) % 1 - 0.5) + 6 * np.abs(((p[..., 0] * 0.7 - p[..., 1]) / 11) % 1 - 0.5)
            whole = ((p[..., 0] > 0) & (t < 1 / 3)) | ((p[..., 0] < 0) & (t > 2 / 3))
            s.cut |= s.used & ~whole & (edge > teeth)
            rng.random()
        out[f] = s
    b = Build()
    H = GLASS_DOOR_H
    b.quad((3.5, H - 3.5, 0.1), (58, H - 3.5, 0.1), (3.5, 7, 0.1), PANE)
    b.quad((58, H - 3.5, -0.1), (3.5, H - 3.5, -0.1), (58, 7, -0.1), PANE)
    s = b.shape(seed=4, colours=0)
    for z in ("z+", "z-"):                                 # frosted strips at eye height, as on the glass walls
        paint(s, on(s, z, lambda p: ((p[..., 1] > 48) & (p[..., 1] < 52)) | ((p[..., 1] > 44) & (p[..., 1] < 46))), (255, 255, 255), 1)
    out["C"] = s
    return out


STAIR_RAIL_RUN, STAIR_RAIL_DROP = 128, 96     # a flight of BASEMENT01's stairs: 128 along, 96 down
STAIR_RAIL_UP = 36                            # the pipe over the steps' nosing line


def stair_rail():
    """A steel handrail along a stair wall for one flight: the pipe sloping with the steps (STAIR_RAIL_UP over the steps' nosing
    line at the middle, the origin), short level ends over the landings turned back into the wall, brackets with wall
    plates. A: the high end at +x; B mirrored (for the wall across)."""
    out = {}
    for f, sx in (("A", 1), ("B", -1)):
        b = Build()
        h, d = STAIR_RAIL_RUN / 2, STAIR_RAIL_DROP / 2
        up = STAIR_RAIL_UP
        z = 2.5                                                                   # the pipe's axis off the wall (z -1)
        lo, hi = (-sx * h, up - d, z), (sx * h, up + d, z)
        lo_end, hi_end = (-sx * (h + 10), up - d, z), (sx * (h + 10), up + d, z)
        for a, c in ((lo_end, lo), (lo, hi), (hi, hi_end)):
            b.tube(a, c, 1.1, "steel_brushed", sides=8, span=40)
        for p in (lo, hi):
            b.disc(p, (0, 0, 1), 1.1, "steel_brushed", sides=8)
        for e in (lo_end, hi_end):
            b.tube(e, (e[0], e[1], -1), 1.1, "steel_brushed", sides=8)              # returned into the wall
            b.disc((e[0], e[1], -0.8), (0, 0, 1), 2.4, "steel_grey", sides=10)
        for t in (-0.6, 0, 0.6):                                                  # brackets
            x, y = t * h * sx, up + t * d - 2.2
            b.tube((x, y, -1), (x, y, z), 0.5, "steel_grey", sides=6)
            b.tube((x, y, z), (x, y + 1.4, z), 0.5, "steel_grey", sides=6)
            b.disc((x, y, -0.8), (0, 0, 1), 1.8, "steel_grey", sides=10)
        s = b.shape(seed=ord(f) + 7)
        for k in range(3):
            blot(s, (sx * (-40 + k * 40), up + (k - 1) * d * 0.62, z + 1), 2.5, (52, 46, 40), 0.35, k)
        out[f] = s
    out.update(stair_balustrade())
    return out


STAIR_TREAD, STAIR_RISER = 16, 12             # the steps under it


def stair_balustrade():
    """Free-standing railings for the open side of a flight (OFFICE's stairwell), the same steel as the handrail: posts standing
    on the treads, a top rail STAIR_RAIL_UP over the nosing line and two rails under it, parallel. The origin as stair_rail's
    (the middle of the flight, on the upper step, the floor there on the nosing line). C: the high end at +x; D mirrored.
    E: STAIR_RAIL_RUN / 2 of level railing for a landing's edge, its middle at the origin."""
    out = {}
    h, d, up = STAIR_RAIL_RUN / 2, STAIR_RAIL_DROP / 2, STAIR_RAIL_UP
    slope = STAIR_RAIL_DROP / STAIR_RAIL_RUN
    for f, sx in (("C", 1), ("D", -1)):
        b = Build()

        def floor(u):                                  # u: along the flight, + toward its high end; the tread's floor there
            return STAIR_RISER * math.floor(u / STAIR_TREAD)
        posts = (-h + 2, -h / 3, h / 3, h - 2)
        for u in posts:
            b.tube((sx * u, floor(u), 0), (sx * u, up + slope * u + 1.2, 0), 1.2, "steel_grey", sides=8)
            b.disc((sx * u, floor(u) + 0.2, 0), (0, 1, 0), 2.6, "steel_grey", sides=10)
        for rail, r in ((up, 1.4), (up * 0.62, 0.9), (up * 0.28, 0.9)):
            b.tube((-sx * (h - 2), rail - slope * (h - 2), 0), (sx * (h - 2), rail + slope * (h - 2), 0), r, "steel_brushed", sides=8, span=40)
        s = b.shape(seed=ord(f) + 11)
        for k in range(3):
            blot(s, (sx * (-40 + k * 40), up * 0.6 + (k - 1) * d * 0.62, 1), 2.5, (52, 46, 40), 0.35, k + 3)
        out[f] = s
    b = Build()
    w = STAIR_RAIL_RUN / 4
    for x in (-w + 2, w - 2):
        b.tube((x, 0, 0), (x, up + 1.2, 0), 1.2, "steel_grey", sides=8)
        b.disc((x, 0.2, 0), (0, 1, 0), 2.6, "steel_grey", sides=10)
    for rail, r in ((up, 1.4), (up * 0.62, 0.9), (up * 0.28, 0.9)):
        b.tube((-w + 2, rail, 0), (w - 2, rail, 0), r, "steel_brushed", sides=8, span=40)
    out["E"] = blot(b.shape(seed=31), (8, up * 0.5, 1), 2.5, (52, 46, 40), 0.35, 9)
    return out


ELECTRICAL_BOX_TOP = 224    # its conduits reach this high: BASEMENT01's power room's ceiling


def electrical_box():
    """A big grey steel switchgear cabinet against a wall (its back on z -8, the actor 8 out from the wall), kept clean: two doors,
    handles, a yellow DANGER / HIGH / VOLTAGE plate in big black letters, six pilot lamp bezels (LAMPS; the lenses: box_lamp), louvre slots, a plinth; three galvanised
    conduits run from its top straight up the wall into the ceiling (ELECTRICAL_BOX_TOP), clamped every so often, into a junction box.
    A: the box alone; B: the same with BASEMENT01's power room feeds (power_feeds): a conduit along the floor from each generator into
    its sides."""
    return {"A": electrical_box_shape(False), "B": electrical_box_shape(True)}


# BASEMENT01's power room, seen from the electrical box (model space: x to the right seen from its front = west, z north, map units;
# build_basement01 power_things):
# the box at (1059, -1736) facing north, the generators at y -1600 (96 long, facing north: their back ends 88 north of the box)
FEED_GENS = (808, 888, 968, 1144, 1224, 1304)      # the generators' x (world)
FEED_BOX_X = 1059
FEED_GEN_Z = 88                                     # the generators' back ends, north of the box
FEED_OUT_Y = 12                                     # the outlet's height on a generator's back
FEED_LANES = (-4.5, 0, 4.5)                         # the runs along the wall, farthest generator nearest the wall
FEED_RISE_X = 40                                    # where they rise off the floor beside the box, into its side at FEED_IN_Y
FEED_IN_Y = 12
FEED_R = 1.5


def power_feeds(b):
    """One conduit from each generator's back: out, down to the floor, south to its lane along the wall, along it to the
    box, up and into its side through a gland. A side's three runs never cross: the nearest generator takes the lane
    farthest from the wall."""
    y = FEED_R + 0.1
    for side in (-1, 1):
        gens = sorted((FEED_BOX_X - g for g in FEED_GENS if (g < FEED_BOX_X) == (side > 0)), key=abs, reverse=True)
        for gx, lane in zip(gens, FEED_LANES):
            rx = side * FEED_RISE_X
            pts = [(gx, FEED_OUT_Y, FEED_GEN_Z - 1), (gx, FEED_OUT_Y, FEED_GEN_Z - 8), (gx, y, FEED_GEN_Z - 8), (gx, y, lane),
                   (rx, y, lane), (rx, FEED_IN_Y, lane), (side * 31, FEED_IN_Y, lane)]
            for a, c in zip(pts, pts[1:]):
                b.tube(a, c, FEED_R, "steel_galvanised", sides=8, span=40, caps=False)
            for c in pts[1:-1]:                                                # couplings at the bends
                b.box((c[0] - 2.1, c[0] + 2.1), (c[1] - 2.1, c[1] + 2.1), (c[2] - 2.1, c[2] + 2.1), "steel_galvanised")
            b.box((gx - 3.2, gx + 3.2), (FEED_OUT_Y - 3.2, FEED_OUT_Y + 3.2), (FEED_GEN_Z - 1.5, FEED_GEN_Z + 0.5), "steel_black")   # outlet flange
            b.box((side * 32, side * 34.2)[::side], (FEED_IN_Y - 2.1, FEED_IN_Y + 2.1), (lane - 2.1, lane + 2.1), "steel_black")  # gland
            for z in range(int(FEED_GEN_Z - 24), int(lane) + 8, -32):          # floor clamps
                b.box((gx - 2.6, gx + 2.6), (0, 2 * FEED_R + 0.6), (z - 0.7, z + 0.7), "cabinet_grey")
            x0, x1 = sorted((gx, rx))
            for x in range(int(x0) + 24, int(x1) - 8, 40):
                b.box((x - 0.7, x + 0.7), (0, 2 * FEED_R + 0.6), (lane - 2.0, lane + 2.0), "cabinet_grey")


def electrical_box_shape(feeds):
    b = Build()
    b.box((-32, 32), (3, 72), (-8, 8), "cabinet_grey", span=50)
    b.box((-33, 33), (0, 3), (-8, 9), "steel_black")
    b.box((-33, 33), (72, 74.5), (-8, 9.5), "cabinet_grey", span=50)
    for x0, x1 in ((-31, -0.6), (0.6, 31)):                                 # the doors, standing proud
        b.box((x0, x1), (5, 70), (8, 8.7), "cabinet_grey", span=50)
    for x in (-3.2, 3.2):                                                     # handles
        b.tube((x, 34, 9.6), (x, 44, 9.6), 0.7, "steel_brushed", sides=6)
        for y in (34, 44):
            b.tube((x, y, 8.7), (x, y, 9.6), 0.5, "steel_brushed", sides=6)
    for x0 in (-26, 7):                                                        # louvre slots, low on each door
        for k in range(4):
            b.box((x0, x0 + 19), (9 + k * 3.2, 10.6 + k * 3.2), (8.7, 9.1), "steel_black")
    b.box(PLATE_X, PLATE_Y, (8.7, 9.0), "sign_yellow", span=30)                # the warning plate
    for x, y in LAMPS:                                                         # pilot lamps, one per generator
        b.disc((x, y, 8.75), (0, 0, 1), 1.6, "steel_black", sides=10)
    for x in (-20, 0, 20):                                                     # conduits up the wall
        b.tube((x, 74.5, -4), (x, ELECTRICAL_BOX_TOP, -4), 1.7, "steel_galvanised", sides=8, span=40)
        for y in range(100, ELECTRICAL_BOX_TOP - 12, 34):
            b.box((x - 2.6, x + 2.6), (y, y + 1.4), (-8, -1.6), "cabinet_grey")
    b.box((-27, 27), (ELECTRICAL_BOX_TOP - 9, ELECTRICAL_BOX_TOP), (-8, 0), "cabinet_grey", span=50)
    if feeds:
        power_feeds(b)
    s = b.shape(seed=41)
    (x0, x1), (y0, y1) = PLATE_X, PLATE_Y
    face = lambda p: (p[..., 2] > 8.95) & (p[..., 0] > x0) & (p[..., 0] < x1) & (p[..., 1] > y0) & (p[..., 1] < y1)
    m = on(s, "z+", face)
    q = s.point[m]
    edge = np.minimum(np.minimum(q[:, 0] - x0, x1 - q[:, 0]), np.minimum(q[:, 1] - y0, y1 - q[:, 1]))
    paint(s, m, (18, 16, 14), ((edge > 0.7) & (edge < 1.5)).astype(float))         # black frame
    paint(s, m, (18, 16, 14), (abs(q[:, 1] - 57.2) < 0.45) & (edge > 0.7))         # rule under DANGER
    cx = (x0 + x1) / 2
    ink = (18, 16, 14)
    write_text(s, "z+", "DANGER", (cx, 62.2), 4.6, ink, 0.55, gap=1.1, wide=0.66, worn=0, limit=face)
    write_text(s, "z+", "HIGH", (cx, 52.4), 3.8, ink, 0.5, gap=1.2, wide=0.75, worn=0, limit=face)
    write_text(s, "z+", "VOLTAGE", (cx, 46.2), 3.8, ink, 0.5, gap=1.2, wide=0.75, worn=0, limit=face)
    return s


def box_lamp():
    """One of the electrical box's pilot lamps, its own actor (SurvBoxLamp) so it can change with its generator: a glowing
    lens standing just proud of its black bezel on the box's door (model z 8.75). A red, B green."""
    out = {}
    for f, colour in (("A", (255, 40, 30)), ("B", (60, 255, 90))):
        b = Build()
        b.tube((0, 0, 8.8), (0, 0, 9.15), 1.3, (128, 128, 128), sides=10)
        s = b.shape(seed=5)
        paint(s, s.used, colour, 1.0, glow=1.0)
        paint(s, on(s, "z+", lambda p: np.hypot(p[..., 0] + 0.4, p[..., 1] - 0.4) < 0.45), (255, 255, 235), 0.6)   # a glint
        out[f] = s
    return out


# the pilot lamps' bezels on its right door: two rows of three (SurvElectricalBox.LAMP_X / _Y; the lenses are SurvBoxLamps)
LAMPS = [(x, y) for y in (64, 58) for x in (12, 19.5, 27)]
PLATE_X, PLATE_Y = (-29.5, -6.0), (41.0, 67.5)   # the electrical box's warning plate, on its left door (clear of the handle at x -3.2)


def bollard():
    """A yellow steel bollard with a black band near the top."""
    b = Build()
    b.tube((0, 0, 0), (0, 34, 0), 4, "paint_yellow", sides=14)
    b.tube((0, 34, 0), (0, 36, 0), 4, "paint_yellow", r2=2.6, sides=14)
    s = b.shape(seed=7)
    paint(s, s.used & (s.point[..., 1] > 27) & (s.point[..., 1] < 30), (22, 22, 22), 0.9)
    blot(s, (3, 4, 3), 4, (60, 40, 22), 0.6, 2)
    return {"A": s}


def tube_light():
    """A fluorescent batten fixture under the ceiling: a steel housing, two tubes. A lit / B off; C / D shot up (lit / off):
    one tube gone, the housing bent."""
    lit, off = (236, 244, 255), (184, 188, 190)
    out = {}
    for f, glow, shot in (("A", True, False), ("B", False, False), ("C", True, True), ("D", False, True)):
        b = Build()
        b.box((-26, 26), (2.4, 4), (-4, 4), "steel_grey", span=40)
        b.box((-26, 26), (1.4, 2.4), (-4, -3.2), "steel_grey", span=40)
        b.box((-26, 26), (1.4, 2.4), (3.2, 4), "steel_grey", span=40)
        for z, gone in ((-1.6, False), (1.6, shot)):
            if gone:
                continue
            b.tube((-24, 1.2, z), (24, 1.2, z), 0.9, "acrylic_lit", sides=8, span=30,
                   tint=np.array(lit if glow else off) / 255, glow=1.0 if glow else 0)
            for x in (-24.6, 24.6):
                b.box((x - 0.6, x + 0.6), (0.6, 2.4), (z - 1.1, z + 1.1), "steel_black")
        s = b.shape(colours=48)
        if shot:
            rng = np.random.default_rng(4)
            for k in range(5):
                blot(s, (rng.uniform(-24, 24), 2.4, rng.uniform(-4, 4)), 1.4, (12, 11, 10), 1, k)
            s = s.moved(turn("z", 6))
        out[f] = s
    return out


# ---------------------------------------------------------------- the canyon's man-made things

def tunnel_headwall():
    b = Build()
    b.box((-74, 74), (0, 160), (0, 4), "concrete_old", span=128)
    b.box((-74, 74), (0, 12), (4, 6), "concrete_old", span=128, gain=1.06)
    b.box((-74, 74), (150, 160), (4, 5.5), "concrete_old", span=128, gain=1.04)
    for x in ((-74, -66), (66, 74)):
        b.box(x, (12, 150), (4, 5.2), "concrete_old", span=128, gain=1.04)
    s = b.shape()
    write_text(s, "z+", "T2", (-2, 112), 15, (40, 40, 38), 1.2, gap=2, worn=0.45, limit=lambda p: p[..., 2] < 4.5)
    for k, (x, y, r) in enumerate(((4, 0, 46), (14, 34, 34), (-12, 30, 30), (6, 66, 34), (10, 100, 26))):
        blot(s, (x, y, 5), r, (16, 14, 13), (0.8, 0.6, 0.6, 0.45, 0.3)[k], k, "z+")
    return {"A": s}


def chain_link(length, kind, seed):
    """One fence panel: steel post and rails, the wire net drawn with see-through gaps."""
    b = Build()
    b.tube((0, 0, 0), (0, 75, 0), 1.5, "steel_galvanised", sides=8, span=30)
    b.tube((0, 68, 0), (length, 68, 0), 0.9, "steel_galvanised", sides=6, span=30)
    b.tube((0, 3, 0), (length, 3, 0), 0.7, "steel_galvanised", sides=6, span=30)
    n0 = len(b.patches)
    b.quad((0, 68, 0.1), (length, 68, 0.1), (0, 3, 0.1), "steel_galvanised", span=40)
    b.quad((length, 68, -0.1), (0, 68, -0.1), (length, 3, -0.1), "steel_galvanised", span=40)
    for y in (71, 74):
        b.tube((0, y, 0), (length, y, 0), 0.28, "steel_rust", sides=4, span=30, caps=False)
    if kind == "sign":
        b.box((length / 2 - 25, length / 2 + 25), (34, 46), (-0.7, 0.7), "enamel_white", span=50)
    s = b.shape(seed=seed)
    rust(s, seed)
    net(s, (n0, n0 + 1), hole=(length * 0.45, 20) if kind == "torn" else None)
    if kind == "sign":
        plate = lambda p: (np.abs(np.abs(p[..., 2]) - 0.7) < 0.02) & (p[..., 1] > 33.9) & (p[..., 1] < 46.1)
        for side in ("z+", "z-"):
            m = on(s, side, plate)
            p = s.point[m]
            edge = (np.minimum(p[:, 1] - 34, 46 - p[:, 1]) < 1.1) | (25 - np.abs(p[:, 0] - length / 2) < 1.1)
            paint(s, m, (166, 30, 26), edge * 0.9)
            write_text(s, side, "RESTRICTED", (length / 2, 40), 5.6, (166, 30, 26), 0.6, gap=1.6, wide=0.8, limit=plate)
    return s


def fence():
    out = {}
    for i, n in enumerate((64, 60, 63)):                   # FENCE_LENGTHS in build_canyon.py
        for k, kind in enumerate(("whole", "torn", "sign")):
            out["ABCDEFGHI"[i * 3 + k]] = chain_link(n, kind, i * 3 + k + 1)
    b = Build()
    b.tube((0, 0, 0), (0, 75, 0), 1.5, "steel_galvanised", sides=8, span=30)
    out["J"] = rust(b.shape(), 9)
    return out


def fence_gate():
    """Two gate posts, both leaves rammed flat onto the road in front of them."""
    b = Build()
    for x in (-72, 72):
        b.box((x - 2, x + 2), (0, 80), (-2, 2), "steel_galvanised", span=40)
        b.box((x - 2.4, x + 2.4), (80, 81), (-2.4, 2.4), "steel_rust")
    leaves = []
    for side in (-1, 1):
        n0 = len(b.patches)

        def bend(u, v, side=side):
            u = u if side > 0 else 1 - u
            return np.stack([side * (2 + u * 66) + 5 * side * v, 2.2 + 5.5 * np.abs(np.sin(u * 3.3 + side)) * (0.4 + 0.6 * v) + 1.5 * np.abs(np.sin(v * 5 + u * 4)),
                             4 + v * 66 + 4 * np.sin(u * 2 + side)], -1)
        b.patch(bend, 66, 68, "steel_galvanised", nu=8, nv=8, span=40)
        b.patch(lambda u, v, g=bend: g(1 - u, v) - (0, 0.2, 0), 66, 68, "steel_galvanised", nu=8, nv=8, span=40)
        leaves += [n0, n0 + 1]
        t = np.linspace(0, 1, 9)
        for path in ([(a, 0) for a in t], [(a, 1) for a in t], [(0, a) for a in t], [(1, a) for a in t], [(a, a) for a in t]):
            q = [bend(np.array(u), np.array(v)) for u, v in path]
            for a, c in zip(q, q[1:]):
                b.tube(a, c, 1.1, "steel_galvanised", sides=6, caps=False, span=30)
    s = rust(b.shape(), 5, 0.55)
    return {"A": net(s, leaves, plane=(0, 2))}


PUDDLE_R = 12.0       # the acid puddle's mean radius (SurvAcidPuddle.RADIUS; the actor's Scale grows it)
PUDDLE_H = 0.45       # its height: a flat top, the rim rounding down to the floor


def acid_puddle():
    """A puddle of the bloater's acid (SurvAcidPuddle):
    smooth vivid green with soft darker patches (Build.CALM), an outline of rounded lobes. One patch of acid_green
    pushed onto the outline, flat on top with a rounded rim, glowing faintly (the acid shows in the dark). A-D: four outlines."""
    out = {}
    for k, f in enumerate("ABCD"):
        rng = np.random.default_rng(31 + k)
        waves = [(n, rng.uniform(0.10, 0.24) / (1 + 0.25 * n), rng.uniform(0, 2 * math.pi)) for n in (2, 3, 4, 5, 7)]

        def radius(a, waves=waves):
            return PUDDLE_R * (1 + sum(amp * np.sin(n * a + ph) for n, amp, ph in waves))

        def top(u, v, radius=radius):                        # a square grid pushed onto the outline, flat-topped
            x, y = u * 2 - 1, v * 2 - 1
            m = np.maximum(np.maximum(abs(x), abs(y)), 1e-9)
            a = np.arctan2(y, x)
            r = radius(a) * m
            h = 0.05 + PUDDLE_H * np.sqrt(np.clip(1 - m ** 8, 0, 1))
            return np.stack((r * np.cos(a), h, r * np.sin(a)), -1)
        b = Build()
        b.patch(top, 2.6 * PUDDLE_R, 2.6 * PUDDLE_R, "acid_green", nu=32, nv=32, glow=0.3)
        out[f] = b.shape(seed=11 + k)
    return out


TENTACLE_LEN, TENTACLE_R = 12.0, 4.2      # one length of the bear's tentacles (SurvBearTentacle.SEG_LENGTH; the actor scales it)


def bear_tentacle():
    """The mutant bear's tentacles, a length at a time (SurvBearTentacle, laid end to end along a curve): A a round length
    standing on its end, two swollen rings, rounded ends reaching into its neighbours; B the last one, tapering to a hook."""
    out = {}
    for f, tip in (("A", False), ("B", True)):
        def at(u, v, tip=tip):
            t = 1 - v                                       # v runs from the top down
            w = -u * 2 * math.pi
            if tip:
                r = TENTACLE_R * np.sqrt(np.clip(1 - t, 0, 1)) * (1 + 0.10 * np.cos(t * 6 * math.pi))
                y, lean = t * TENTACLE_LEN * 1.9, 5.0 * t ** 3
            else:
                end = np.clip(np.minimum(t, 1 - t) / 0.12, 0, 1)
                r = TENTACLE_R * (0.55 + 0.45 * np.sqrt(end * (2 - end))) * (1 + 0.09 * np.cos((t - 0.25) * 4 * math.pi))
                y, lean = -1.2 + t * (TENTACLE_LEN + 2.4), 0.0
            return np.stack((r * np.cos(w), y + 0 * u, r * np.sin(w) + lean), -1)
        b = Build(density=4)
        b.patch(at, 2 * math.pi * TENTACLE_R, TENTACLE_LEN * (1.9 if tip else 1.2), "tentacle_flesh", nu=10, nv=12, span=24, glow=0.0)
        out[f] = b.shape(seed=41)
    return out


def key_reader():
    """A wall key card reader, its back at z 0: a charcoal body in a silver shell, a light bar in its sloping top, a card and
    waves printed low on it (no maker's badge). A dead, B red, C green."""
    out = {}
    for f, colour, glow in (("A", (46, 20, 20), 0), ("B", (255, 44, 34), 1), ("C", (50, 255, 90), 1)):
        b = Build(density=6)
        b.box((-4.6, 4.6), (0, 14), (0, 1.3), "steel_brushed", span=30)
        b.box((-4.2, 4.2), (0.4, 13.6), (1.2, 2.0), "laminate_charcoal", span=40, tint=0.5)
        b.box((-3.9, 3.9), (0.8, 11.2), (1.9, 2.5), "laminate_charcoal", span=40, tint=0.5)
        b.quad((-3.9, 13.3, 2.02), (3.9, 13.3, 2.02), (-3.9, 11.2, 2.5), "laminate_charcoal", span=40, tint=0.42)     # the sloping top
        b.box((-3.0, 3.0), (11.8, 12.6), (1.9, 2.55), "acrylic_lit", span=30)                             # the light bar
        s = b.shape(seed=19)
        paint(s, s.used & (s.point[..., 2] > 1.95) & (np.abs(s.point[..., 0]) < 3.05) & (s.point[..., 1] > 11.75) & (s.point[..., 1] < 12.65)
              & ((s.point[..., 2] > 2.4) | (np.abs(s.normal[..., 2]) < 0.6)), colour, 1.0, glow=glow)
        m = on(s, "z+", lambda p: (p[..., 2] > 2.4) & (p[..., 1] < 11))
        p = s.point[m]
        card = np.maximum(np.abs(p[:, 0] + 0.9) - 1.1, np.abs(p[:, 1] - 2.6) - 0.75)                      # the printed card
        mark = np.abs(card) < 0.14
        r, a = np.hypot(p[:, 0] - 0.5, p[:, 1] - 2.6), np.degrees(np.arctan2(p[:, 1] - 2.6, p[:, 0] - 0.5))
        for k in (0.8, 1.4, 2.0):                                                                        # and its waves
            mark |= (np.abs(r - k) < 0.14) & (np.abs(a) < 42)
        paint(s, m, (196, 200, 204), mark.astype(float) * 0.9)
        out[f] = s
    return out


def key_card():
    """A security officer's key card lying on its lanyard clip, tipped up toward its front: white, a blue band with SECURITY,
    a photo, lines of print, a magnetic strip on the back."""
    b = Build(density=8)
    b.box((-5, 5), (0, 6.4), (0, 0.35), "steel_white", span=40)
    b.box((-0.9, 0.9), (5.9, 7.2), (-0.15, 0.5), "steel_grey", span=20)
    s = b.shape(seed=23)
    face = lambda p: (p[..., 2] > 0.3) & (p[..., 2] < 0.4)
    m = on(s, "z+", face)
    p = s.point[m]
    paint(s, m, (236, 238, 240), 0.8)
    paint(s, m, (24, 74, 150), (p[:, 1] > 4.2).astype(float))
    paint(s, m, (120, 134, 150), ((p[:, 0] > -4.5) & (p[:, 0] < -2) & (p[:, 1] > 0.6) & (p[:, 1] < 3.7)).astype(float))
    head = (np.hypot(p[:, 0] + 3.25, p[:, 1] - 2.6) < 0.62) | ((np.hypot((p[:, 0] + 3.25) / 1.1, p[:, 1] - 0.7) < 0.95) & (p[:, 1] > 0.6))
    paint(s, m, (52, 44, 42), head.astype(float))
    for y, x1 in ((3.2, 4.3), (2.4, 3.4), (1.6, 3.9)):
        paint(s, m, (70, 76, 84), ((p[:, 0] > -1.3) & (p[:, 0] < x1) & (np.abs(p[:, 1] - y) < 0.16)).astype(float))
    write_text(s, "z+", "SECURITY", (0, 5.15), 1.05, (245, 246, 248), 0.16, gap=0.4, worn=0, limit=face)
    back = on(s, "z-", lambda p: (p[..., 1] > 4) & (p[..., 1] < 5.4) & (p[..., 2] < 0.1))
    paint(s, back, (20, 20, 22), 1)
    return {"A": s.moved(turn("x", -62), (0, 0, 0), (0, 0.3, 2.6))}


# name: (sprite prefix, builder, {intact frame: its first cracked copy})
# ---------------------------------------------------------------- ATRIUM's laboratories and glazed slope

LAB_BENCH_TOP = 34              # what stands on a bench goes at this UDMF height


def lab_bench():
    """A laboratory bench, 64 wide, 32 deep: white epoxy top, steel legs, two white cupboards and a drawer under it, a
    reagent shelf along its back. A empty shelf, B in use: flasks, racks, papers."""
    out = {}
    glassy = ((118, 74, 32), (190, 205, 205), (120, 160, 150), (60, 88, 130))
    for f in "AB":
        b = Build()
        T = LAB_BENCH_TOP
        b.box((-32, 32), (T - 2.4, T), (-16, 16), "epoxy_white", span=64)
        for x0, x1 in ((-31, -2), (2, 31)):
            b.box((x0, x1), (4, T - 2.4), (-14, 12), "steel_white", span=50)
            b.box((x0 + 1, x1 - 1), (T - 9, T - 3.4), (12, 12.8), "steel_white", span=50)          # drawer front
            b.box((x0 + 1, x1 - 1), (5, T - 10), (12, 12.8), "steel_white", span=50)               # cupboard door
            m = (x0 + x1) / 2
            b.tube((m - 5, T - 6, 13.8), (m + 5, T - 6, 13.8), 0.5, "steel_brushed", sides=6)
            b.tube((x1 - 4, T - 20, 13.8), (x1 - 4, T - 12, 13.8), 0.5, "steel_brushed", sides=6)
            b.box((x0 + 1, x1 - 1), (0, 4), (-12, 9), "steel_black")
        for x in (-29, 0, 29):                                                                     # the reagent shelf
            b.box((x - 0.8, x + 0.8), (T, T + 15), (-14, -12.4), "steel_brushed", span=40)
        b.box((-31, 31), (T + 13.6, T + 15), (-15, -7), "steel_white", span=50)
        if f == "B":
            rng = np.random.default_rng(4)
            for k in range(9):                                                                     # bottles on the shelf
                x, r, h = -27 + k * 6.6 + rng.uniform(-1, 1), rng.uniform(1.3, 2.2), rng.uniform(4, 8)
                c = glassy[k % 4]
                b.tube((x, T + 15, -11), (x, T + 15 + h, -11), r, c, sides=8, caps=False)
                b.tube((x, T + 15 + h, -11), (x, T + 16.4 + h, -11), r, (225, 226, 222) if k % 3 else (40, 42, 46), r2=r * 0.6, sides=8)
            for x, z, r, h in ((-22, 2, 3.2, 5), (-15, -2, 2.4, 4)):                               # conical flasks
                b.tube((x, T, z), (x, T + h, z), r, (150, 200, 176), r2=0.9, sides=10)
                b.tube((x, T + h, z), (x, T + h + 2.4, z), 0.9, (205, 215, 212), sides=8)
            b.box((8, 20), (T, T + 1), (-3, 1), "steel_brushed")                                   # a rack of tubes
            b.box((8, 20), (T + 3, T + 3.5), (-3, 1), "steel_brushed")
            for k in range(6):
                b.tube((9 + k * 2, T + 0.6, -1), (9 + k * 2, T + 5.4, -1), 0.6, ((190, 40, 36), (206, 190, 90), (90, 150, 190))[k % 3], sides=6)
            b.box((-6, 1), (T, T + 0.3), (2, 11), (214, 212, 204), span=20)
            b.box((-3, 4), (T, T + 0.35), (0, 9), (206, 206, 200), span=20)
        out[f] = b.shape(seed=ord(f))
    return out


TANK_R, TANK_LO, TANK_HI = 17, 13, 84


def specimen_tank():
    """A specimen tank: a steel base and cap joined by two struts, a lit ring in the base, empty (the specimens that hung in the
    fluid were taken out: the "specimen" scan is unused now). A whole, B shot open. Its glass and fluid: tank_glass."""
    out = {}
    for f in "AB":
        b = Build()
        b.tube((0, 0, 0), (0, 4, 0), 21, "steel_black", sides=20)
        b.tube((0, 4, 0), (0, TANK_LO, 0), 19.5, "epoxy_white", sides=20, span=50)
        b.tube((0, TANK_LO - 3, 0), (0, TANK_LO - 1.6, 0), 19.9, (120, 235, 170) if f == "A" else (34, 48, 42), sides=20, caps=False, glow=0.9 if f == "A" else 0)
        b.tube((0, TANK_HI, 0), (0, TANK_HI + 9, 0), 19.5, "epoxy_white", sides=20, span=50)
        b.tube((0, TANK_HI + 9, 0), (0, TANK_HI + 12, 0), 14, "steel_black", sides=20)
        for x in (-1, 1):
            b.tube((x * 19, TANK_LO, 0), (x * 19, TANK_HI, 0), 1.3, "steel_brushed", sides=8, span=40)
        for x, z in ((-6, -4), (5, -6)):                                              # hoses out of the cap, down the back
            b.tube((x, TANK_HI + 11, z), (x, TANK_HI + 15, z - 4), 1.6, "steel_black", sides=8)
            b.tube((x, TANK_HI + 15, z - 4), (x, TANK_HI + 13, -21), 1.6, "steel_black", sides=8)
            b.tube((x, TANK_HI + 13, -21), (x, 3, -21), 1.6, "steel_black", sides=8, span=40)
        b.box((-6, 6), (5, 10), (18.6, 20.6), "steel_black", front="glass_dark")      # its readout
        s = b.shape(seed=ord(f))
        lamp = (110, 240, 160) if f == "A" else (240, 60, 40)
        paint(s, on(s, "z+", lambda p: (np.abs(p[..., 1] - 7.5) < 0.5) & (np.abs(p[..., 0]) < (4 if f == "A" else 1.5)) & (p[..., 2] > 20)), lamp, 1, 0.9)
        if f == "B":
            holes(s, 5, "z+", (-14, 14), (4, 12), 6, 0.7)
        out[f] = [s]
    return out


def tank_glass():
    """A: the tank's glass with its glowing fluid; B: what's left of a shot-out one, jagged, no fluid. Drawn translucent."""
    out = {}
    for f in "AB":
        b = Build(density=1.5)
        b.tube((0, TANK_LO, 0), (0, TANK_HI, 0), TANK_R, (118, 222, 166) if f == "A" else (190, 214, 206), sides=20, caps=False, glow=0.55 if f == "A" else 0)
        s = b.shape(seed=3, colours=0)
        if f == "B":
            p = s.point
            a = np.arctan2(p[..., 2], p[..., 0])
            teeth = 7 + 9 * np.abs((a * 2.1) % 1 - 0.5) + 14 * np.abs((a * 0.9 + 0.3) % 1 - 0.5)
            s.cut |= s.used & (p[..., 1] > TANK_LO + teeth) & (p[..., 1] < TANK_HI - teeth * 0.6)
        out[f] = s
    return out


# ATRIUM's glazed slope (tools/build/build_atrium.py): the front slope of the facility's roof from inside. Pieces for one bay,
# GLAZE_BAY wide, each at its lower edge on the map's sloped sky ceiling, running up it; the same bands of glass and concrete
# as tools/make/make_facility.py's outside (slope_bands), in shares of the slope's length
GLAZE_RUN, GLAZE_RISE, GLAZE_BAY = 1024, 1248, 256
GLAZE_LEN = math.hypot(GLAZE_RUN, GLAZE_RISE)
GLAZE_BANDS = ((0.06, 0.26), (0.31, 0.51), (0.56, 0.76), (0.81, 0.95))      # the glass; concrete beams between
GLAZE_GAP = 4
RIB_LEN, RIB_W, RIB_DEEP, RIB_LEAN = GLAZE_LEN / 4, 140, 52, 10


def slope_at(x, s, off=0.0):
    """x across, s units up the slope from the piece's lower edge, off = into the hall from the glass plane."""
    d = GLAZE_GAP + off
    return (x, (GLAZE_RISE * s - GLAZE_RUN * d) / GLAZE_LEN, (GLAZE_RUN * s + GLAZE_RISE * d) / GLAZE_LEN)


def slope_box(b, x0, x1, s0, s1, off, skin, lean=0.0, **k):
    """A bar on the slope from the glass plane into the hall: the faces seen from inside."""
    q = lambda x, s, o: slope_at(x + lean * (s - s0) / (s1 - s0), s, o)
    b.quad(q(x0, s1, off), q(x1, s1, off), q(x0, s0, off), skin, **k)                # toward the hall
    b.quad(q(x0, s0, off), q(x1, s0, off), q(x0, s0, -GLAZE_GAP), skin, gain=0.8, **k)      # its underside
    b.quad(q(x0, s1, -GLAZE_GAP), q(x1, s1, -GLAZE_GAP), q(x0, s1, off), skin, **k)         # its top
    b.quad(q(x0, s1, -GLAZE_GAP), q(x0, s1, off), q(x0, s0, -GLAZE_GAP), skin, gain=0.92, **k)
    b.quad(q(x1, s1, off), q(x1, s1, -GLAZE_GAP), q(x1, s0, off), skin, gain=0.92, **k)


def glazing():
    """A: a glass band's steel frame, C: the short top band's; B: a concrete beam between two bands; D / E: a quarter of one of
    the two big ribs running up the slope (leaning toward the middle as outside: D to +x, E to -x)."""
    long_, short = [(t1 - t0) * GLAZE_LEN for t0, t1 in (GLAZE_BANDS[0], GLAZE_BANDS[3])]
    out = {}
    for f, length, rows in (("A", long_, 3), ("C", short, 2)):
        b = Build(density=1.3)
        for x, w, o in ((-128, 5, 12), (-64, 2.2, 5), (0, 5, 12), (64, 2.2, 5)):
            slope_box(b, x - w, x + w, 0, length, o, "steel_white", span=90)
        for k in range(1, rows):
            s = length * k / rows
            slope_box(b, -128, 128, s - 2.2, s + 2.2, 4.4, "steel_white", span=90)
        out[f] = b.shape(seed=ord(f), colours=0)
    b = Build(density=1.0)
    slope_box(b, -128, 128, 0, 0.06 * GLAZE_LEN, 20, "concrete_pale", span=128)
    out["B"] = b.shape(seed=6, colours=0)
    for f, lean in (("D", RIB_LEAN), ("E", -RIB_LEAN)):
        b = Build(density=1.0)
        slope_box(b, -RIB_W / 2, RIB_W / 2, 0, RIB_LEN, RIB_DEEP, "concrete_pale", lean=lean, span=128)
        for x in (-RIB_W / 2 + 14, RIB_W / 2 - 18):                                  # two raised fillets along it
            slope_box(b, x, x + 4, 0, RIB_LEN, RIB_DEEP + 2, "concrete_pale", lean=lean, span=128)
        out[f] = b.shape(seed=ord(f), colours=0)
    return dict(sorted(out.items()))


def glaze_glass():
    """The panes of a glass band. A whole, B some of them shot out, C the short top band's. Drawn translucent (SurvGlazePane)."""
    long_, short = [(t1 - t0) * GLAZE_LEN for t0, t1 in (GLAZE_BANDS[0], GLAZE_BANDS[3])]
    out = {}
    for f, length, rows in (("A", long_, 3), ("B", long_, 3), ("C", short, 2)):
        b = Build(density=0.7)
        for i in range(4):
            for k in range(rows):
                x0, x1, s0, s1 = -128 + 64 * i, -64 + 64 * i, length * k / rows, length * (k + 1) / rows
                b.quad(slope_at(x0, s1), slope_at(x1, s1), slope_at(x0, s0), PANE)
        s = b.shape(seed=3, colours=0)
        if f == "B":
            p = s.point
            up = p[..., 2] * GLAZE_LEN / GLAZE_RUN
            i, k = np.floor((p[..., 0] + 128) / 64), np.floor(up / (length / rows))
            across, along = (p[..., 0] + 128) % 64, up % (length / rows)
            edge = np.minimum(np.minimum(across, 64 - across), np.minimum(along, length / rows - along))
            teeth = 5 + 14 * np.abs(((p[..., 0] + up * 1.3) / 23) % 1 - 0.5) + 9 * np.abs(((p[..., 0] * 0.7 - up) / 15) % 1 - 0.5)
            out_ = ((i * 3 + k * 5) % 7 < 3)
            s.cut |= s.used & out_ & (edge > teeth)
        out[f] = s
    return out


# ATRIUM's vault doors (SurvVaultDoor, actors/props/vault.zs; a flat panel
# display in its middle). The frame is on the wall's hall face (z 0 = the face, the wall 8 deep behind it),
# its round hole over the map's square opening (VAULT_HOLE_R either side of the middle, floor to VAULT_CY + VAULT_HOLE_R:
# build_atrium.py VAULT_W / VAULT_H); the leaf turns about its hinge pin (VAULT_HINGE: x, z) behind the wall, its model's origin.
# The builders draw it at a design size (VAULT_CY ...); vault_sized() shrinks it across (x, y) by VAULT_K to a person's door, its
# middle at VAULT_MID over the floor, so its round collar clears the floor; depths (z: the wall's) stay. In the game: the hole's
# radius VAULT_HOLE_R x VAULT_K (46), its top 106, the hinge pin at (VAULT_HINGE x * VAULT_K, z).
VAULT_CY, VAULT_HOLE_R, VAULT_R = 88, 80, 78
VAULT_PLATE = (-116, 116, -16, 188)         # the frame's plate: x and y (design size; its foot is on the floor once shrunk)
VAULT_HINGE = (-88, -16)
VAULT_K, VAULT_MID = 0.58, 60


def vault_sized(s):
    """A part at the size it is in the game (see VAULT_K)."""
    o = s.moved()
    v = o.v.copy()
    v[:, 0] *= VAULT_K
    v[:, 1] = (v[:, 1] - VAULT_CY) * VAULT_K + VAULT_MID
    o.v = v
    return o


def vault_ring(b, r_in, r_out, z, skin, facing=1, n=64, span=40, outer=None, **k):
    """A flat ring round (0, VAULT_CY) at depth z facing +z (facing 1) or -z; outer: (x0, x1, y0, y1), a rectangle in place
    of the outer circle (a plate with a round hole), its corners on the grid's vertices."""
    c = np.array((0.0, VAULT_CY))

    def edge(u):                                           # the outer edge at u, and its direction from the middle
        if outer is None:
            w = u * 2 * math.pi
            return c[None, None] + r_out * np.stack([np.cos(w), np.sin(w)], -1)
        x0, x1, y0, y1 = outer
        corners = np.array(((x1, y0), (x1, y1), (x0, y1), (x0, y0), (x1, y0)), float)
        i = np.clip((u * 4).astype(int), 0, 3)
        t = (u * 4 - i)[..., None]
        return c + corners[i] * (1 - t) + corners[i + 1] * t

    def at(u, v):
        u = u if facing > 0 else 1 - u
        o = edge(u)
        d = o - c
        d = d / np.maximum(np.linalg.norm(d, axis=-1), 1e-9)[..., None]
        p = c + d * r_in
        q = p + (o - p) * v[..., None]
        return np.concatenate([q, np.full(q.shape[:-1] + (1,), float(z))], -1)
    size = (r_out if outer is None else max(abs(q) for q in outer)) * 2
    return b.patch(at, size * math.pi, size / 2 - r_in, skin, nu=n, span=span, **k)


def vault_lining(b, r, z0, z1, skin, n=64, **k):
    """The inside of a round hole (faces inward)."""
    def at(u, v):
        w = -u * 2 * math.pi
        return np.stack([r * np.cos(w), VAULT_CY + r * np.sin(w), z1 + (z0 - z1) * v], -1)
    return b.patch(at, 2 * math.pi * r, z1 - z0, skin, nu=n, span=40, **k)


def turned_about(b, n0, degrees):
    """The patches from n0 on turned about the door's axis (z through (0, VAULT_CY))."""
    m = turn("z", degrees)
    for p in b.patches[n0:]:
        p["at"] = (lambda f: lambda u, v: (f(u, v) - (0, VAULT_CY, 0)) @ m.T + (0, VAULT_CY, 0))(p["at"])


def vault_frame():
    """The steel surround: a plate with a round hole on the wall, a thick collar round the hole with bolts, clamps either side,
    a plate on the room side too, the hinge's two mounts and its pin."""
    b = Build()
    x0, x1, y0, y1 = VAULT_PLATE
    rel = (x0, x1, y0 - VAULT_CY, y1 - VAULT_CY)
    vault_ring(b, VAULT_HOLE_R, 0, 3, "steel_grey", outer=rel)                       # the plate on the hall side
    vault_ring(b, VAULT_HOLE_R, 0, -11, "steel_grey", -1, outer=rel)                # ... and on the room side
    for z0, z1 in ((0, 3), (-11, -8)):                                               # their edges
        b.box((x0, x1), (y0, y1), (z0, z1), "steel_grey", skip="fb")
    vault_lining(b, VAULT_HOLE_R, -11, 12, "steel_black")
    b.tube((0, VAULT_CY, 3), (0, VAULT_CY, 12), 99, "steel_brushed", sides=64, caps=False, span=60)
    vault_ring(b, VAULT_HOLE_R, 99, 12, "steel_brushed")                             # the collar's face
    vault_ring(b, 86, 93, 12.4, "steel_black", n=64)                                 # a dark groove in it
    for k in range(16):                                                              # its bolts
        a = math.radians(k * 22.5 + 11.25)
        p = (89.5 * math.cos(a), VAULT_CY + 89.5 * math.sin(a))
        b.tube((p[0], p[1], 12), (p[0], p[1], 14), 2.2, "steel_brushed", sides=6)
    for s in (-1, 1):                                                                # the clamps either side
        b.box(sorted((s * 98, s * 112)), (VAULT_CY - 10, VAULT_CY + 10), (3, 9), "steel_brushed")
        b.box(sorted((s * 102, s * 110)), (VAULT_CY - 34, VAULT_CY + 34), (9, 14), "steel_grey")
        b.tube((s * 106, VAULT_CY - 52, 11.5), (s * 106, VAULT_CY + 52, 11.5), 1.8, "steel_brushed", sides=8)
        for e in (-1, 1):
            b.tube((s * 106, VAULT_CY + e * 52, 11.5), (s * 106, VAULT_CY + e * 58, 11.5), 4, "steel_black", sides=10)
        for e in (-1, 1):                                                            # brackets top and bottom, at 45 degrees
            n0 = len(b.patches)
            b.box((-7, 7), (VAULT_CY + 96, VAULT_CY + 108), (3, 13), "steel_grey")
            turned_about(b, n0, s * 45 + (0 if e > 0 else 180))
    b.box((-14, 14), (VAULT_CY + 97, y1 + 2), (3, 15), "steel_grey")                 # the top mount
    hx, hz = VAULT_HINGE
    for e in (-1, 1):                                                                # the hinge's mounts on the room side
        b.box((hx - 12, hx + 8), sorted((VAULT_CY + e * 54, VAULT_CY + e * 72)), (hz - 8, -11), "steel_grey")
    b.tube((hx, VAULT_CY - 74, hz), (hx, VAULT_CY + 74, hz), 2.6, "steel_brushed", sides=10)
    s = b.shape(seed=61)
    rust(s, 8, 0.78)
    return {"A": vault_sized(s)}


def vault_door():
    """The leaf: a thick steel disc, a raised hub, eight locking bolt housings round it, a flat panel display in the middle,
    two heavy hinge arms to the pin behind the wall. A powered and shut (the display lit: SEALED, blue lamps), B without power,
    C powered and open (OPEN, green), D powered and locked (ACCESS DENIED, red). Its origin is the hinge pin (VAULT_HINGE)."""
    out = {}
    for f in "ABCD":
        lit = f != "B"
        b = Build()
        b.tube((0, VAULT_CY, -7), (0, VAULT_CY, 11), VAULT_R, "steel_grey", sides=64, span=60)
        vault_ring(b, 64, 68, 11.3, "steel_black")                                     # the channel between rim and face
        b.tube((0, VAULT_CY, 11), (0, VAULT_CY, 15), 48, "steel_brushed", sides=48, span=50)
        vault_ring(b, 42, 45, 15.3, "steel_black", n=48)                     # a lit ring round the display
        for k in range(8):                                                             # the locking bolt housings
            n0 = len(b.patches)
            b.box((-6.5, 6.5), (VAULT_CY + 47, VAULT_CY + 74), (11, 18), "steel_grey")
            b.box((-4, 4), (VAULT_CY + 58, VAULT_CY + 68), (18, 20), "steel_brushed")
            b.box((-2, 2), (VAULT_CY + 50, VAULT_CY + 54), (18, 19), "steel_black")
            turned_about(b, n0, k * 45 + 22.5)
        b.box((-27, 27), (VAULT_CY - 19, VAULT_CY + 19), (15, 19), "laminate_charcoal", span=40, tint=0.55)     # the display's bezel
        b.quad((-23.5, VAULT_CY + 15.5, 19.05), (23.5, VAULT_CY + 15.5, 19.05), (-23.5, VAULT_CY - 15.5, 19.05), (12, 18, 26))
        hx, hz = VAULT_HINGE
        for e in (-1, 1):                                                              # hinge arms and knuckles
            y = sorted((VAULT_CY + e * 34, VAULT_CY + e * 50))
            b.box((hx + 4, -44), y, (hz - 4, -7), "steel_grey")
            b.tube((hx, y[0], hz), (hx, y[1], hz), 7, "steel_brushed", sides=12)
        s = b.shape(seed=62)
        rust(s, 9, 0.8)
        blue, dark = {"C": (80, 255, 150), "D": (255, 44, 30)}.get(f, (70, 190, 255)), (20, 34, 44)
        ring = on(s, "z+", lambda p: (np.abs(np.hypot(p[..., 0], p[..., 1] - VAULT_CY) - 43.5) < 1.6) & (p[..., 2] > 15.2) & (p[..., 2] < 15.5))
        paint(s, ring, blue if lit else dark, 1.0, glow=1.0 if lit else None)
        for k in range(8):                                                             # a lamp on each bolt housing
            cx, cy = -52 * math.sin(math.radians(k * 45 + 22.5)), VAULT_CY + 52 * math.cos(math.radians(k * 45 + 22.5))
            lamp = on(s, "z+", lambda p, cx=cx, cy=cy: (np.hypot(p[..., 0] - cx, p[..., 1] - cy) < 1.7) & (p[..., 2] > 18.5) & (p[..., 2] < 19.5))
            paint(s, lamp, blue if lit else dark, 1.0, glow=1.0 if lit else None)
        screen = lambda p: (p[..., 2] > 19.0) & (p[..., 2] < 19.1) & (np.abs(p[..., 0]) < 23.6) & (np.abs(p[..., 1] - VAULT_CY) < 15.6)
        m = on(s, "z+", screen)
        if f == "D":
            p = s.point[m]
            x, y = p[:, 0], p[:, 1] - VAULT_CY
            paint(s, m, (62, 5, 4), 1.0, glow=0.7)
            edge = np.maximum(np.abs(x) - 21.5, np.abs(y) - 13.5)
            paint(s, m, (255, 70, 50), ((np.abs(edge) < 0.35) | (np.abs(y) < 0.25) & (np.abs(x) < 19)).astype(float), glow=1.0)
            for text, up in (("ACCESS", 5.8), ("DENIED", -5.8)):
                write_text(s, "z+", text, (0, VAULT_CY + up), 6.4, (255, 150, 126), 0.62, gap=1.2, worn=0, glow=1.0, limit=screen)
        elif lit:
            p = s.point[m]
            x, y = p[:, 0], p[:, 1] - VAULT_CY
            paint(s, m, (10, 26, 40), 1.0, glow=0.55)                                  # the display's dark blue
            ui = (np.abs(np.maximum(np.abs(x) - 21.5, np.abs(y) - 13.5)) < 0.35)       # its border
            ui |= (np.abs(y - 4.6) < 0.22) & (np.abs(x) < 21.5)                        # a rule under the heading
            ui |= (np.abs(y + 8) < 1.4) & (x > -19) & (x < 19) & ((np.abs(y + 8) > 1.0) | (x < 6))  # a bar, two thirds full
            for k in range(3):                                                         # lines of status text
                ui |= (np.abs(y - (1.6 - k * 2.7)) < 0.45) & (x > -19) & (x < -19 + (24, 15, 20)[k]) & ((x * 2.3).astype(int) % 3 != 0)
            if f == "C":
                ui &= ~((np.abs(y + 8) <= 1.0) & (x >= 6))                              # the bar full
            paint(s, m, (120, 220, 255) if f == "A" else (120, 255, 170), ui.astype(float), glow=1.0)
            write_text(s, "z+", "SEALED" if f == "A" else "OPEN", (0, VAULT_CY + 8.9), 4.4, (150, 236, 255) if f == "A" else (160, 255, 190),
                       0.42, gap=0.9, worn=0, glow=1.0, limit=screen)
        else:
            paint(s, m, (8, 9, 11), 1.0)
        out[f] = vault_sized(s).moved(by=(-hx * VAULT_K, 0, -hz))
    return out


# ---------------------------------------------------------------- ATRIUM's security floor
CCTV = ("cctv_hall", "cctv_corridor", "cctv_garage", "cctv_stairs", "cctv_lobby", "cctv_lab")
CCTV_TINT = (0.84, 1.0, 0.94)           # the feeds' faint green


def cctv_screen(b, x, y, z, w, h, feed, lit):
    """A camera feed (or a dead screen) on the plane z, facing +z, centred on (x, y)."""
    b.box((x - w / 2, x + w / 2), (y - h / 2, y + h / 2), (z - 0.1, z), "steel_black", skip="tbulr",
          front=(feed, {"glow": 0.8, "tint": CCTV_TINT}) if lit else "glass_dark")


def monitor_wall():
    """The CCTV wall: six screens in two rows on a black rail, its back on the wall at z 0, its foot at y 0. A the feeds
    on, B without power. A wall fitting: not breakable, not craftable."""
    out = {}
    for f in "AB":
        b = Build(density=5)
        b.box((-50, 50), (3, 43), (0, 1.4), "steel_black", span=50)                    # the rail
        for row, y in enumerate((11.5, 34)):
            for col, x in enumerate((-32.5, 0, 32.5)):
                b.box((x - 15.8, x + 15.8), (y - 11, y + 11), (1.4, 4.2), "steel_black", span=40)
                cctv_screen(b, x, y + 0.4, 4.3, 29.4, 19.8, CCTV[row * 3 + col], f == "A")
        s = b.shape(colours=96, seed=71)
        for x in (-32.5, 0, 32.5):                                                     # the power lamps under the screens
            for y in (1.1, 23.6):
                lamp = on(s, "z+", lambda p, x=x, y=y: (np.hypot(p[..., 0] - x - 13, p[..., 1] - y) < 0.5) & (p[..., 2] > 4.1))
                paint(s, lamp, (90, 255, 120) if f == "A" else (30, 34, 30), 1.0, glow=1.0 if f == "A" else None)
        out[f] = s
    return out


def security_console():
    """The operators' desk: a long charcoal top on grey steel, three feed screens on a riser at the back, two keyboards,
    a camera joystick and a phone. Its front (+z) is the side it is worked from. A on, H without power."""
    out = {}
    for f in "AH":
        lit = f == "A"
        b = Build()
        top = 29
        b.box((-32, 32), (top, top + 1.5), (-15, 15), "laminate_charcoal", span=64)
        for x in (-32, 30):                                                            # the end panels
            b.box((x, x + 2), (0, top), (-14, 14), "steel_grey", span=40)
        b.box((-30, 30), (6, top), (-14, -12.6), "steel_grey", span=60)                # modesty panel
        b.box((15, 30), (1, top), (-12.6, 10), "cabinet_grey", span=40)                # a drawer pedestal
        for y in (4, 12, 20):
            b.box((16, 29), (y, y + 7), (10, 10.6), "cabinet_grey", span=30, gain=1.1)
            b.box((20.5, 24.5), (y + 5, y + 6), (10.6, 11.4), "steel_brushed")
        b.box((-31, 31), (top + 1.5, top + 4.5), (-15, -9), "steel_black", span=60)    # the riser
        for k, x in enumerate((-20.5, 0, 20.5)):
            b.box((x - 2, x + 2), (top + 4.5, top + 8), (-13, -11), "steel_black")
            b.box((x - 10, x + 10), (top + 7, top + 21), (-13.5, -10.5), "steel_black", span=30)
            cctv_screen(b, x, top + 14.2, -10.4, 18.6, 12.4, CCTV[(k * 2 + 1) % len(CCTV)], lit)
        for x in (-14, 6):                                                             # keyboards
            b.box((x - 8, x + 8), (top + 1.5, top + 2.3), (1, 6.5), (40, 42, 46))
        b.box((18, 27), (top + 1.5, top + 3), (-2, 6), (34, 36, 40))                   # the camera joystick
        b.tube((22.5, top + 3, 2), (22.5, top + 8, 2.6), 0.7, (30, 30, 32), sides=8)
        b.tube((22.5, top + 8, 2.6), (22.5, top + 9.6, 2.6), 1.3, (170, 30, 26), sides=8)
        b.box((-30, -23), (top + 1.5, top + 3.5), (-7, 0), (44, 46, 50))               # a desk phone
        b.box((-29.5, -23.5), (top + 3.5, top + 4.6), (-6.5, -5), (36, 38, 40))
        s = b.shape(colours=96, seed=72)
        keys = on(s, "y+", lambda p: (p[..., 1] > top + 2.2) & (p[..., 2] > 1.4) & (p[..., 2] < 6.1) & (np.abs(np.abs(p[..., 0] + 4) - 10) < 7.6))
        q = s.point[keys]
        paint(s, keys, (90, 92, 98), (((q[:, 0] * 1.6).astype(int) % 2 == 0) & ((q[:, 2] * 1.6).astype(int) % 2 == 0)) * 0.7)
        out[f] = s
    return out


def vault_terminal():
    """The terminal that locks ATRIUM's vault doors: a steel stand with a keyboard on its sloping desk and one big screen,
    its front (+z) the side it is worked from. A the screen red (VAULT DOORS / LOCKED), B without power, C green (OPEN)."""
    out = {}
    for f, back, line, text in (("A", (84, 6, 5), (255, 60, 42), (255, 168, 146)), ("B", (8, 9, 11), None, None), ("C", (6, 66, 26), (70, 255, 130), (190, 255, 208))):
        b = Build(density=5)
        b.box((-15, 15), (0, 3), (-11, 11), "steel_black", span=40)                     # foot, column
        b.box((-10, 10), (3, 32), (-9, 5), "steel_grey", span=40)
        b.box((-7, 7), (8, 26), (5, 5.8), "cabinet_grey", span=30)                      # its service hatch
        b.box((-20, 20), (32, 34.5), (-10, 13), "laminate_charcoal", span=50)           # the desk
        b.box((-13, 9), (34.5, 35.4), (3, 10.5), (40, 42, 46))                          # keyboard
        b.box((11.5, 17.5), (34.5, 35.3), (3.5, 10), (48, 50, 54))                      # a number pad
        b.box((-5, 5), (34.5, 40), (-9, -5), "steel_black")                             # the screen's neck
        b.box((-23, 23), (38, 69), (-9, -4.5), "steel_black", span=50)                  # the screen
        b.quad((-21, 67, -4.4), (21, 67, -4.4), (-21, 40, -4.4), (12, 12, 14))
        s = b.shape(colours=96, seed=81)
        face = lambda p: (p[..., 2] > -4.45) & (p[..., 2] < -4.35) & (np.abs(p[..., 0]) < 21) & (np.abs(p[..., 1] - 53.5) < 13.5)
        m = on(s, "z+", face)
        paint(s, m, back, 1.0, glow=0.85 if line else None)
        for lo, hi in ((-13, 9), (11.5, 17.5)):                                         # keys
            keys = on(s, "y+", lambda p, lo=lo, hi=hi: (p[..., 1] > 35.2) & (p[..., 1] < 35.5) & (p[..., 0] > lo + 0.5) & (p[..., 0] < hi - 0.5) & (p[..., 2] > 3.6))
            q = s.point[keys]
            paint(s, keys, (96, 98, 104), (((q[:, 0] * 1.4) % 2 < 1.4) & ((q[:, 2] * 1.4) % 2 < 1.4)) * 0.7)
        if line:
            p = s.point[m]
            x, y = p[:, 0], p[:, 1] - 53.5
            ui = np.abs(np.maximum(np.abs(x) - 19.4, np.abs(y) - 11.9)) < 0.3
            ui |= (np.abs(y - 5) < 0.25) & (np.abs(x) < 19.4)
            ui |= (np.abs(np.abs(y + 1.9) - 5.2) < 0.25) & (np.abs(x) < 15)
            for k in range(2):                                                          # a line or two of status text
                ui |= (np.abs(y + 9 + k * 1.5) < 0.35) & (x > -17) & (x < (12, 5)[k]) & ((x * 2.1).astype(int) % 3 != 0)
            paint(s, m, line, ui.astype(float), glow=1.0)
            write_text(s, "z+", "VAULT DOORS", (0, 62), 3.4, text, 0.4, gap=0.8, worn=0, glow=1.0, limit=face)
            write_text(s, "z+", "LOCKED" if f == "A" else "OPEN", (0, 51.6), 6.2, text, 0.62, gap=1.2, worn=0, glow=1.0, limit=face)
        out[f] = s
    return out


EXACT = {
    "vault_terminal": ("SVVT", vault_terminal, {}),
    "vault_frame": ("SVVF", vault_frame, {}), "vault_door": ("SVVD", vault_door, {}),
    "lab_bench": ("SVAL", lab_bench, {"A": "C", "B": "F"}), "specimen_tank": ("SVAJ", specimen_tank, {}), "tank_glass": ("SVAU", tank_glass, {}),
    "glazing": ("SVGZ", glazing, {}), "glaze_glass": ("SVGX", glaze_glass, {}),
    "blast_door": ("SVDO", blast_door, {}), "swing_door": ("SVSD", swing_door, {}), "elevator_door": ("SVEL", elevator_door, {}),
    "elevator_door_floors": ("SVEF", elevator_door_floors, {}),
    "elevator_panel": ("SVEP", elevator_panel, {}), "elevator_buttons": ("SVEB", elevator_buttons, {}),
    "reception_counter": ("SVRC", reception_counter, {"A": "E", "B": "H", "C": "K"}),
    "reception_drawers": ("SVRD", reception_drawers, {"A": "C", "B": "F"}),
    "kitchen_counter": ("SVKN", kitchen_counter, {"A": "C", "B": "F"}), "kitchen_cabinet": ("SVKB", kitchen_cabinet, {"A": "C", "B": "F"}),
    "toilet_stall": ("SVST", toilet_stall, {}), "mirror": ("SVMR", mirror, {}), "sign": ("SVRS", sign, {}),
    "vent_cover": ("SVVC", vent_cover, {"A": "B"}), "wall_pipe": ("SVPP", wall_pipe, {}), "lobby_light": ("SVLL", lobby_light, {}),
    "hanging_sign": ("SVHS", hanging_sign, {}), "railing": ("SVRL", railing, {}), "stair_rail": ("SVHR", stair_rail, {}),
    "electrical_box": ("SVEQ", electrical_box, {}), "box_lamp": ("SVEK", box_lamp, {}), "bollard": ("SVBL", bollard, {}),
    "office_desk": ("SVWK", office_desk, {"A": "C", "B": "F"}), "cubicle_panel": ("SVCU", cubicle_panel, {"A": "D", "B": "G"}),
    "whiteboard": ("SVWB", whiteboard, {"A": "B"}), "office_window": ("SVOW", office_window, {}), "office_glass": ("SVOX", office_glass, {}),
    "door_planks": ("SVYP", door_planks, {}), "key_reader": ("SVKR", key_reader, {}), "key_card": ("SVKU", key_card, {}),
    "tube_light": ("SVTL", tube_light, {}), "acid_puddle": ("SVAP", acid_puddle, {}), "bear_tentacle": ("SVBI", bear_tentacle, {}),
    "monitor_wall": ("SVQW", monitor_wall, {}), "security_console": ("SVQK", security_console, {"A": "B", "H": "E"}),
    "tunnel_headwall": ("SVTH", tunnel_headwall, {}), "fence": ("SVFN", fence, {}), "fence_gate": ("SVFG", fence_gate, {}),
}
