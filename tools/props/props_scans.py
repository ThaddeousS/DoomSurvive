"""The models made from generated meshes (tools/generate/gen_props.py, references/props/): containers, furniture, rocks, pickups, trucks.
tools/make/make_props.py builds them. A function returns {frame letter: shape or list of shapes}.

States with a moving part are cut from the one mesh: the part is cut loose along straight lines (Shape.block), turned about
its hinge, and the hole behind it gets an inside made of exact plates.
"""
import os

import numpy as np

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from props3d import DENSITY, Build, Scan, crispen, picture, scanned
from props_draw import blot, on, paint, strokes, far, turn, write_text
from sprite_dirs import ROOT

MODELS = os.path.join(ROOT, "references", "props", "models")
CUTS = os.path.join(ROOT, "references", "props", "cut")


TURN_CAR = 0       # the parked cars' quarter turn: their pictures all show the same corner (gen_props CAR_SHAPES)


def debadge(s, half=10.0, depth=14.0, side=(12.0, 18.0), low=6.0):
    """Wipes what sits on the centre line of the nose and the tail (badges, emblems, number plates, lettering): each texel
    there takes the colour at its own height a little to either side, so what runs across (lamps, grilles, trim) runs on."""
    from scipy.spatial import cKDTree
    used = s.used
    p, c = s.point[used], s.colour[used].copy()
    zmax, zmin = p[:, 2].max(), p[:, 2].min()
    for end in (1, -1):
        at_end = (p[:, 2] - zmax > -depth) if end > 0 else (p[:, 2] - zmin < depth)
        target = at_end & (np.abs(p[:, 0]) < half) & (p[:, 1] > low)
        source = at_end & (np.abs(p[:, 0]) >= side[0]) & (np.abs(p[:, 0]) <= side[1])
        if not target.any() or not source.any():
            continue
        q = p[source][:, 1:]                                # (height, length): matched without x
        tree = cKDTree(q * (1.0, 0.5))
        _, i = tree.query(p[target][:, 1:] * (1.0, 0.5), k=6)
        c[target] = np.median(c[source][i], axis=1)
    s.colour[used] = c
    return s


def smooth_paint(s, cell=3.0, tol=40.0, keep=0.15):
    """Clean paint: a texel close to the average of its neighbourhood (same facing, within a cell in space) moves to that
    average, so blotches and grain go while edges (lamps, windows, trim) stay."""
    used = s.used
    p, c = s.point[used], s.colour[used].copy()
    ax = s.axis[np.maximum(s.face, 0)][used]
    out = np.zeros_like(c)
    for shift in (0.0, 0.5):                                # two offset grids, averaged: no blocks
        key = np.floor(p / cell + shift).astype(np.int64)
        key = np.concatenate([key, ax[:, None]], 1)
        _, inv = np.unique(key, axis=0, return_inverse=True)
        inv = inv.ravel()
        n = np.bincount(inv)
        mean = np.stack([np.bincount(inv, c[:, k]) / n for k in range(3)], -1)[inv]
        out += mean / 2
    near = np.linalg.norm(c - out, axis=1) < tol
    c[near] = out[near] * (1 - keep) + c[near] * keep
    s.colour[used] = c
    return s


CAR_PAINTS = {"white": (232, 233, 230), "blue": (34, 66, 138), "red": (150, 22, 26), "gray": (112, 115, 120),
              "black": (22, 23, 26)}


def wheel_mask(p, n, H, W):
    """The wheels: what touches the ground on each side gives each wheel's middle (z); a wheel is about half the car's
    height across, standing on the ground, at the car's sides."""
    out = np.zeros(len(p), bool)
    r = 0.25 * H
    ground = p[:, 1] < 0.06 * H
    for half in (1, -1):
        for end in (1, -1):                                 # side (x) and end (z)
            m = ground & (np.sign(p[:, 0]) == half) & (np.sign(p[:, 2]) == end)
            if m.sum() < 5:
                continue
            zc = np.median(p[m, 2])
            out |= (p[:, 0] * half > W - 0.42 * W) & (np.hypot(p[:, 1] - r, p[:, 2] - zc) < r)
    return out


def paint_mask(s, by="colour"):
    """The body paint's texels (a mask over the atlas). by "colour": near the paint's own colour (measured on the doors),
    for a light or mid paint; "shape": everything but the glasshouse above the belt, the wheels and the grille / plate, for
    a dark one. Holes and specks are closed up in the atlas, then the wheels taken out."""
    from scipy import ndimage
    used = s.used
    p, n, c = s.point[used], s.normal[used], s.colour[used]
    H, W, L = p[:, 1].max(), np.abs(p[:, 0]).max(), np.abs(p[:, 2]).max()
    lum = c @ (0.3, 0.59, 0.11)
    sat = c.max(1) - c.min(1)
    doors = (np.abs(n[:, 0]) > 0.8) & (p[:, 1] > 0.3 * H) & (p[:, 1] < 0.5 * H) & (np.abs(p[:, 2]) < 0.25 * L)
    ref = np.median(c[doors], 0)
    ref_l = ref @ (0.3, 0.59, 0.11)
    if by == "colour":
        m = (sat < max(42, (ref.max() - ref.min()) * 1.5 + 30)) & (lum > ref_l * 0.45) & (lum < ref_l * 1.25 + 20)
    else:
        belt = 0.70 * H                                     # the glasshouse: above the belt, over the cabin's length
        cabin = (p[:, 1] > belt) & (p[:, 2] > -0.62 * L) & (p[:, 2] < 0.38 * L)
        glass = cabin & ((n[:, 1] < 0.88) | (p[:, 1] < 0.93 * H))   # windows and the laid-back screens; the roof is paint
        grille = (np.abs(n[:, 2]) > 0.55) & (p[:, 1] < 0.5 * H) & (np.abs(p[:, 0]) < 0.6 * W)
        m = ~glass & ~grille & (sat < 60) & (lum < ref_l * 2.2 + 25)
    grid = np.zeros(used.shape, bool)
    grid[used] = m
    light = np.zeros(used.shape, bool)
    light[used] = lum > ref_l * 0.35                                   # not glass, tyres or black trim
    grid |= ndimage.binary_closing(grid, np.ones((7, 7))) & light      # holes: the old colour showing through
    m = grid[used] & ~wheel_mask(p, n, H, W)
    return m, ref_l


def even_light(s, val, m, cell=5.0):
    """val (per used texel: a number or a vector) averaged over a few units, same facing, paint only: the paint's shading
    or its surface's lean without the generated mesh's blotches and noise."""
    p = s.point[s.used]
    ax = s.axis[np.maximum(s.face, 0)][s.used]
    v = val.reshape(len(p), -1)
    out = np.zeros_like(v)
    for shift in (0.0, 0.5):
        key = np.concatenate([np.floor(p / cell + shift).astype(np.int64), ax[:, None]], 1)
        _, inv = np.unique(key, axis=0, return_inverse=True)
        inv = inv.ravel()
        w = m.astype(float)
        num = np.bincount(inv, w)[inv]
        for k in range(v.shape[1]):
            tot = np.bincount(inv, v[:, k] * w)[inv]
            out[:, k] += np.where(num > 0, tot / np.maximum(num, 1e-9), v[:, k]) / 2
    return out.reshape(val.shape)


def repaint(s, rgb, by="colour"):
    """A copy of s with its body paint changed to rgb: even shading from the smoothed brightness, a little of the detail,
    and the highlights."""
    import copy
    out = copy.deepcopy(s)
    m, ref_l = paint_mask(s, by)
    c = out.colour[out.used]
    lum = c @ (0.3, 0.59, 0.11)
    soft = even_light(s, lum, m)
    k = np.clip(soft / max(ref_l, 1.0), 0.82, 1.08)
    if by == "shape":                                       # a dark paint's shading is mostly noise: keep a little of it
        k = k ** 0.35
    detail = np.clip((lum - soft) / max(ref_l, 1.0), -0.15, 0.15) * 0.0
    shine = np.clip(lum - ref_l * 1.15, 0, None)[:, None] * 0.6
    new = np.clip(np.array(rgb, float) * (k + detail)[:, None] + shine, 0, 255)
    c[m] = new[m]
    out.colour[out.used] = c
    bump = out.bump[out.used]                               # an even, glossy paint: no bumps or glints from the mesh's noise
    bump[m] = out.normal[out.used][m]                       #   (flat normal map: the mesh's own smooth shading)
    out.bump[out.used] = bump
    for key, v in (("rough", 0.3), ("metal", 0.15)):
        a = getattr(out, key)[out.used]
        a[m] = v
        getattr(out, key)[out.used] = a
    return out


# the parked cars: body (SurvParkedCar arg0), the paint it was drawn in, how its paint is found, its box (LENGTHS).
# All are modelled white (gen_props: the saloons drawn again in white over their first pictures' outlines), so every
# other paint is repainted from clean white paint
CAR_BODIES = (("car_coupe", "white", "colour", (-32, 32), (0, 38), (-80, 80)),
              ("car_sport", "white", "colour", (-33, 33), (0, 42), (-84, 84)),
              ("car_luxury", "white", "colour", (-34, 34), (0, 43), (-88, 88)))
CAR_COLOURS = ("white", "blue", "red", "gray", "black")      # SurvParkedCar arg1; frame = A + body * 5 + colour


def car_frames():
    out = {}
    for b, (name, own, by, x, y, z) in enumerate(CAR_BODIES):
        s = scan(name, x, y, z, turn=TURN_CAR, clean=True)
        for k, col in enumerate(CAR_COLOURS):
            out[chr(ord("A") + b * len(CAR_COLOURS) + k)] = repaint(s, CAR_PAINTS[col], by)   # its own white too: evened
    return out


FOLIAGE_TRIS = 2400                 # leaves lose the most when a mesh is simplified: plants keep more triangles


def scan(name, x, y, z, turn=None, density=DENSITY, colours=64, tint=None, clean=False, most=None, **finish):
    """A generated mesh fitted into the box of ranges. turn: its quarter turn (None: found by comparing with its picture).
    clean: a clean, smooth painted thing with no badges (debadge, smooth_paint), finished without grain or few colours.
    most: its triangles at most (None: props3d.tri_budget of its size; foliage needs more)."""
    s = Scan(MODELS, name, (x[1] - x[0], y[1] - y[0], z[1] - z[0]), turn, y[0], ((x[0] + x[1]) / 2, (z[0] + z[1]) / 2), most)
    s = scanned(s, density)
    if clean:
        s = smooth_paint(smooth_paint(smooth_paint(debadge(s))))
        colours, finish = 0, {"sharp": 0.1, **finish}
    if tint:                                               # (life, red, green, blue)
        c = s.colour[s.used]
        g = (c @ (0.3, 0.59, 0.11))[:, None]
        s.colour[s.used] = np.clip((g + (c - g) * tint[0]) * np.array(tint[1:]), 0, 255)
    return crispen(s, colours=colours, **finish)


# the seated marine's pistol (gen_props broken_pistol: drawn whole, standing on its edge, muzzle at -x) cut into three
# pieces, each laid flat on its side and thrown a little apart: (piece, its turn about the upright, where it lies (x, z))
PISTOL_SLIDE = 4.8                  # height of the slide's bottom edge on the standing pistol
PISTOL_BREAK = ((-1, -0.35, 0), -1.4)    # the slanted break through the slide (n, d: front piece where n . p > d)
PISTOL_LAY = {"frame": (12, (1.5, 0.5)), "front": (-28, (-6.0, 3.5)), "rear": (20, (1.0, -4.5))}


def broken_pistol():
    s = scan("broken_pistol", (-5, 5), (0, 7), (-1.25, 1.25), turn=0)
    slide, frame = s.cut_by((0, 1, 0), PISTOL_SLIDE)
    front, rear = slide.cut_by(*PISTOL_BREAK)
    flat = np.array(((1, 0, 0), (0, 0, -1), (0, 1, 0)))   # its side up: up -> back, front -> up
    out = []
    for piece, name in ((frame, "frame"), (front, "front"), (rear, "rear")):
        yaw, (x, z) = PISTOL_LAY[name]
        c, n = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
        q = piece.moved(turn=np.array(((c, 0, n), (0, 1, 0), (-n, 0, c))) @ flat)
        mid = (q.v.min(0) + q.v.max(0)) / 2
        out.append(q.moved(by=(x - mid[0], -q.v[:, 1].min(), z - mid[2])))
    return out


def single(name, x, y, z, **k):
    return lambda: {"A": scan(name, x, y, z, **k)}


def banana():
    """Drawn standing on its curve, laid flat on its side (front up)."""
    s = scan("banana", (-6, 6), (0, 11), (-1.6, 1.6)).moved(turn=np.array(((1, 0, 0), (0, 0, 1), (0, -1, 0))))
    mid = (s.v.min(0) + s.v.max(0)) / 2
    return {"A": s.moved(by=(-mid[0], -s.v[:, 1].min(), -mid[2]))}


def candy(name, x, y, z, text, height, colour, fine=2):
    """A candy bar lying flat, its made up brand written on the blank panel on top."""
    def build():
        s = scan(name, x, y, z, density=fine * DENSITY)
        m = on(s, "y+")
        p = s.point[m]
        d = far(np.stack([p[:, 0], -p[:, 2]], -1), strokes(text, height, 1.7, 0.8))
        return {"A": paint(s, m, colour, np.clip((0.2 - d) * s.d + 0.5, 0, 1))}
    return build


def chips(name, x, y, z, lines, colour):
    """A bag of crisps with its made up brand on the blank band of its front: lines = (text, height over the floor, letter height)."""
    def build():
        s = scan(name, x, y, z, density=2 * DENSITY)      # finer than other props: the name has to be readable
        for text, up, height in lines:
            write_text(s, "z+", text, (0, up), height, colour, 0.27, gap=1.7, wide=0.72, worn=0)
        return {"A": s}
    return build


def inside(x, y, z, skin, back=None, floor=None, openside="z+", gain=0.6, **k):
    """The inner walls of a box, seen through its open side; back / floor: fitted skins (or None)."""
    (x0, x1), (y0, y1), (z0, z1) = x, y, z
    b = Build()
    far_skin = {"gain": gain, "span": 40} if back is None else {}
    if openside != "z-":
        b.quad((x0, y1, z0), (x1, y1, z0), (x0, y0, z0), back or skin, **far_skin)
    if openside != "z+":
        b.quad((x1, y1, z1), (x0, y1, z1), (x1, y0, z1), skin, gain=gain, span=40)
    b.quad((x0, y1, z1), (x0, y1, z0), (x0, y0, z1), skin, gain=gain * 0.9, span=40)
    b.quad((x1, y1, z0), (x1, y1, z1), (x1, y0, z0), skin, gain=gain * 0.9, span=40)
    if openside != "y-":
        b.quad((x0, y0, z0), (x1, y0, z0), (x0, y0, z1), floor or skin, **({} if floor else {"gain": gain, "span": 40}))
    if openside != "y+":
        b.quad((x0, y1, z1), (x1, y1, z1), (x0, y1, z0), skin, gain=gain * 0.6, span=40)
    return b


def plate(x, y, z, skin, **k):
    return Build().box(x, y, z, skin, **k)


def screen(s, x, y, z, text=None):
    """Lit glass on the front: a glowing green page of text (a real one would be unreadable at this size)."""
    m = on(s, "z+", lambda p: (p[..., 0] > x[0]) & (p[..., 0] < x[1]) & (p[..., 1] > y[0]) & (p[..., 1] < y[1]) & (p[..., 2] > z))
    m &= s.colour.max(-1) < 110
    p = s.point[m]
    paint(s, m, (8, 34, 16), 0.85, 0.5)
    row = ((y[1] - 1.2 - p[:, 1]) / 1.9)
    k = np.floor(row).astype(int)
    rng = np.random.default_rng(4)
    ends = rng.uniform(0.25, 0.9, 40)[np.clip(k, 0, 39)]
    w = x[1] - x[0]
    on_row = (row > 0) & (row - k < 0.5) & (p[:, 1] > y[0] + 1.2)
    word = rng.random((40, 64))[np.clip(k, 0, 39), np.clip(((p[:, 0] - x[0]) / 0.75).astype(int), 0, 63)] > 0.22
    letters = on_row & word & (p[:, 0] > x[0] + 1.2) & (p[:, 0] < x[0] + 1 + w * ends)
    return paint(s, m, (80, 235, 120), letters * 0.95, 1.0)


# ---------------------------------------------------------------- containers

def crate():
    s = scan("crate", (-20, 20), (0, 36), (-20, 20), 0)
    lid, rest = s.block(y=(33, None))
    b = inside((-17, 17), (28, 34.5), (-17, 17), "wood_inside", floor="crate_inside", openside="y+", gain=0.7)
    under = plate((-19, 19), (31.8, 33.1), (-19, 19), "wood_inside", gain=0.7, span=40)
    back = [q.moved(turn("x", -82), (0, 33, -20), (0, -12, -1.2)) for q in (lid, under.shape())]
    return {"A": s, "B": rest + [b.shape()] + back}


def locker():
    s = scan("locker", (-12, 12), (0, 58), (-10, 10), 0)
    door, rest = s.block(x=(-10.6, 10.6), y=(3, 55.5), z=(7.4, None))
    b = inside((-10.6, 10.6), (3, 55.5), (-8.5, 8.6), "steel_grey", back="locker_inside", gain=0.35)
    for y in (38, 21):
        b.box((-10.6, 10.6), (y, y + 0.9), (-8.5, 5.5), "steel_grey", tint=(0.5, 0.56, 0.42), span=40)
    b.box((-7, 0), (38.9, 45.5), (-6, 2), "wood_inside", gain=0.85, span=20)
    back = plate((-10.4, 10.4), (3.2, 55.3), (7.2, 7.9), "steel_grey", tint=(0.6, 0.68, 0.5), gain=0.75, span=40)
    swung = [q.moved(turn("y", -105), (-10.6, 0, 8.6), (0.3, 0, 0.8)) for q in (door, back.shape())]
    return {"A": s, "B": rest + [b.shape()] + swung}


def fridge():
    s = scan("fridge", (-16, 16), (0, 72), (-14, 14))
    door, rest = s.block(x=(-15, 15), y=(5, 47.5), z=(9.5, None))
    b = inside((-14, 14), (5.5, 47), (-11, 10.5), "enamel_white", back="food_shelf", gain=0.75)
    back = plate((-14.8, 14.8), (5.2, 47.3), (9.2, 10.2), "enamel_white", gain=0.85, span=50)
    for y in (12, 24, 35):
        back.box((-12, 12), (y, y + 4.5), (6.4, 9.3), "enamel_white", gain=0.7, span=50)
    back.tube((-6, 25, 7.8), (-6, 33.5, 7.8), 1.3, (46, 96, 52), sides=8).tube((3, 36, 7.8), (3, 41, 7.8), 1.4, (170, 48, 36), sides=8)
    swung = [q.moved(turn("y", -100), (-15, 0, 11), (0.6, 0, 0.6)) for q in (door, back.shape())]
    return {"A": s, "B": rest + [b.shape()] + swung}


def supply_box():
    s = scan("supply_box", (-20, 20), (0, 20), (-12, 12), 0)
    lid, rest = s.block(y=(14.5, None))
    b = inside((-18.3, 18.3), (11.5, 15), (-10.3, 10.3), "steel_grey", floor="box_rations", openside="y+", gain=0.4)
    for x, y in (((-19, 19), (-11, -10.2)), ((-19, 19), (10.2, 11))):
        b.box(x, (13.5, 14.7), y, "steel_grey", tint=(0.6, 0.66, 0.42), span=40)
    for x in ((-19, -18.2), (18.2, 19)):
        b.box(x, (13.5, 14.7), (-10.2, 10.2), "steel_grey", tint=(0.6, 0.66, 0.42), span=40)
    under = inside((-18.3, 18.3), (14.6, 18.6), (-10.3, 10.3), "steel_grey", openside="y-", gain=0.45)
    up = [q.moved(turn("x", -98), (0, 14.5, -12), (0, -1.2, 0.2)) for q in (lid, under.shape())]
    return {"A": s, "B": rest + [b.shape()] + up}


def desk():
    s = scan("desk", (-24, 24), (0, 35), (-13, 13))
    x, y, z = (-22.8, -9.6), (21.5, 27), 9
    drawer, rest = s.block(x=x, y=y, z=(z, None))
    hole = inside((x[0], x[1]), y, (-4, z + 2.5), "steel_grey", gain=0.2)
    box = plate((x[0] + 0.6, x[1] - 0.6), (y[0] + 0.2, y[1] - 1), (z - 11, z + 1), "steel_grey", tint=(0.8, 0.9, 0.78), gain=0.8, span=30,
                top="drawer_inside")
    out = [q.moved(by=(0, 0, 8.5)) for q in (drawer, box.shape())]
    return {"A": s, "B": rest + [hole.shape()] + out}


def trash_can():
    s = scan("trash_can", (-12, 12), (0, 42), (-12, 12))
    x, y, z = (-8, 8), (30.5, 36.5), 8
    flap, rest = s.block(x=x, y=y, z=(z, None))
    hole = inside(x, y, (-6, z + 3), "steel_black", gain=0.35).shape()
    slab = plate((x[0] + 0.2, x[1] - 0.2), (y[0] + 0.2, y[1] - 0.2), (z + 1.5, z + 2.4), "steel_grey", tint=(0.5, 0.56, 0.62), span=30).shape()
    if not len(flap.f):
        flap = slab
    frames = {"A": s}
    for f, a in zip("BCDEF", (20, 45, 70, 55, 62)):        # pushed in, it swings, rests half open
        frames[f] = rest + [hole] + [q.moved(turn("x", a), (0, y[1] - 0.3, z + 2)) for q in (flap, slab)]
    return frames


def toilet():
    s = scan("toilet", (-9, 9), (0, 32), (-15, 12))
    lid, rest = s.block(y=(29, None), z=(None, -4))
    top = np.concatenate([q.v[np.unique(q.f)] for q in rest])
    top = top[(top[:, 1] > 26) & (top[:, 2] < -4)]
    (x0, _, z0), (x1, _, z1) = top.min(0) + 1.0, top.max(0) - 1.0
    z1 -= 1.6
    water = inside((x0, x1), (27.4, 29.2), (z0, z1), "enamel_white", floor=None, openside="y+", gain=0.6)
    water.quad((x0, 27.6, z0), (x1, 27.6, z0), (x0, 27.6, z1), (52, 56, 38))
    for a, b in (((x0 - 1, x1 + 1), (z0 - 1, z0)), ((x0 - 1, x1 + 1), (z1, z1 + 1))):
        water.box(a, (28.3, 29.2), b, "enamel_white", span=30)
    for a in ((x0 - 1, x0), (x1, x1 + 1)):
        water.box(a, (28.3, 29.2), (z0, z1), "enamel_white", span=30)
    return {"A": s, "B": rest + [water.shape()]}


def computer():
    s = scan("computer", (-14, 14), (0, 47), (-12, 12))
    lit = s.copy()
    v = s.v
    top = v[v[:, 1] > 34]
    front = np.percentile(top[:, 2], 90) - 4
    cx = (top[:, 0].min() + top[:, 0].max()) / 2
    screen(lit, (cx - 8, cx + 8), (31, 45), front)
    return {"A": lit, "B": s}


def janitor_cart():
    return {"A": scan("janitor_cart", (-20, 20), (0, 48), (-11, 11)), "B": scan("janitor_cart_empty", (-20, 20), (0, 42), (-11, 11))}


def janitor_shelf():
    return {"A": scan("janitor_shelf", (-20, 20), (0, 72), (0, 16)), "B": scan("janitor_rack", (-20, 20), (0, 72), (0, 16))}


# ---------------------------------------------------------------- furniture

def microwave():
    s = scan("microwave", (-11, 11), (0, 12), (-7, 7.6), 0)
    m = on(s, "z+", lambda p: (p[..., 0] > -8.3) & (p[..., 0] < 3.2) & (p[..., 1] > 2.2) & (p[..., 1] < 9.6) & (p[..., 2] > 2))
    s.colour[m] = np.minimum(s.colour[m], 30) + np.random.default_rng(2).normal(0, 2.5, (m.sum(), 1))      # its window
    on_ = s.copy()
    m = on(on_, "z+", lambda p: (p[..., 0] > -8.2) & (p[..., 0] < 3.2) & (p[..., 1] > 2.4) & (p[..., 1] < 9.8))
    p = on_.point[m]
    edge = np.clip(np.minimum(np.minimum(p[:, 0] + 8.2, 3.2 - p[:, 0]), np.minimum(p[:, 1] - 2.4, 9.8 - p[:, 1])) / 1.0, 0, 1)
    mesh = 0.8 + 0.2 * ((np.floor(p[:, 0] / 0.38) + np.floor(p[:, 1] / 0.38)) % 2)
    food = np.exp(-(((p[:, 0] + 2.5) / 3) ** 2 + ((p[:, 1] - 4) / 1.4) ** 2))
    paint(on_, m, (0, 0, 0), 0.0)
    on_.colour[m] = np.stack([255 * mesh, 190 * mesh, 92 * mesh], -1) * (1 - 0.55 * food)[:, None] * edge[:, None] + on_.colour[m] * (1 - edge[:, None])
    on_.glow[m] = edge
    m = on(on_, "z+", lambda p: (p[..., 0] > 5.3) & (p[..., 0] < 9.8) & (p[..., 1] > 8.4) & (p[..., 1] < 10.4))
    p = on_.point[m][:, :2] - (7.55, 9.4)
    paint(on_, m, (6, 18, 8), 0.8)
    paint(on_, m, (90, 255, 130), np.clip((0.32 - far(p, strokes("130", 1.5, gap=2))) * 4, 0, 1), 1)
    return {"A": s, "B": on_}


def on_its_side(s, back=True):
    """Tipped over: lying on its back (or side), lowest point on the floor."""
    q = s.moved(turn("x", -90) if back else turn("z", 90))
    v = q.v[np.unique(q.f)]
    lo, hi = v.min(0), v.max(0)
    return q.moved(by=(-(lo[0] + hi[0]) / 2, -lo[1], -(lo[2] + hi[2]) / 2))


def kitchen_chair():
    s = scan("kitchen_chair", (-8, 8), (0, 32), (-8, 8))
    return {"A": s, "B": on_its_side(s).moved(by=(0, 0, -8))}


def office_chair():
    s = scan("office_chair", (-11, 11), (0, 38), (-11, 11))
    return {"A": s, "B": on_its_side(s, False).moved(turn("y", 90))}


def task_chair():
    """OFFICE's black mesh chair: A upright, B on its side."""
    s = scan("task_chair", (-11, 11), (0, 38), (-11, 11))
    return {"A": s, "B": on_its_side(s, False).moved(turn("y", 90))}


def filing_cabinet():
    """A low drawer cabinet: A shut, B its top drawer pulled out (searched)."""
    s = scan("filing_cabinet", (-10, 10), (0, 24), (-10, 10), turn=0)
    x, y, z = (-8.9, 8.9), (16.6, 22.4), 7.4
    drawer, rest = s.block(x=x, y=y, z=(z, None))
    hole = inside(x, y, (-6, z + 2.4), "steel_grey", gain=0.2)
    box = plate((x[0] + 0.5, x[1] - 0.5), (y[0] + 0.2, y[1] - 1), (z - 11, z + 1), "steel_white", gain=0.85, span=30, top="drawer_inside")
    out = [q.moved(by=(0, 0, 8)) for q in (drawer, box.shape())]
    return {"A": s, "B": rest + [hole.shape()] + out}


def water_cooler():
    """The generated bottle on a cabinet of boxes (the generated one lost its niche and taps)."""
    bottle, _ = scan("water_cooler", (-8, 8), (0, 54), (-8, 8), turn=0).cut_by((0, 1, 0), 37.4)
    b = Build()
    w, d = 7.5, 7.5
    b.box((-w, w), (1, 18), (-d, d), "steel_white", span=40)                              # cabinet, with a niche above
    b.box((-w, w), (33, 37), (-d, d), "steel_white", span=40)
    b.box((-w, -w + 1.6), (18, 33), (-d, d), "steel_white", span=40)
    b.box((w - 1.6, w), (18, 33), (-d, d), "steel_white", span=40)
    b.box((-w + 1.6, w - 1.6), (18, 33), (-d, 1.5), "steel_white", span=40, gain=0.82)
    b.box((-w + 0.6, w - 0.6), (2.5, 16.5), (d, d + 0.25), "steel_white", span=40, gain=0.94)   # its door
    b.box((-4.6, 4.6), (18, 18.5), (2, d + 0.6), "steel_black", span=30)                  # drip tray
    b.tube((0, 37, 0), (0, 38.2, 0), 4.6, "steel_white", r2=3.8, sides=12)
    for x, c in ((-2.8, (186, 40, 34)), (2.8, (36, 84, 170))):
        b.tube((x, 30, 1.4), (x, 30, 5.6), 0.75, "steel_white", sides=8)
        b.tube((x, 30.4, 5.2), (x, 27.4, 5.2), 0.6, "steel_white", sides=8)
        b.box((x - 0.9, x + 0.9), (30.6, 31.7), (4.2, 6.4), c)
    for x in (-5.8, 5.8):
        for z in (-5.8, 5.8):
            b.tube((x, 0, z), (x, 1, z), 0.9, "steel_black", sides=6)
    return {"A": [bottle, b.shape(seed=6)]}


def lobby_chair():
    """One seat of a row: A armrest on the left only, B on both sides, C / D the same with a torn, bloody cushion."""
    s = scan("lobby_chair", (-12.6, 12.6), (0, 34), (-12, 12))
    both = [s]
    v = s.v
    arm = v[(v[:, 0] > 8.8) & (v[:, 1] > 15)]
    lone = s.without(x=(9.6, None), y=(min(15, arm[:, 1].min() + 1) if len(arm) else 15, None))
    torn = s.copy()
    blot(torn, (1, 26, -6), 6, (44, 10, 9), 0.8, 3)
    blot(torn, (-3, 15, 3), 3.2, (196, 178, 120), 0.95, 5)
    blot(torn, (4, 15, -1), 2.4, (196, 178, 120), 0.95, 6)
    blot(torn, (2, 14, 5), 5, (40, 10, 9), 0.7, 7)
    same = lambda parts: [_with_skin(q, torn) for q in parts]
    return {"A": lone, "B": both, "C": same(lone), "D": [torn]}


def _with_skin(part, s):
    q = part.moved()
    for a in ("colour", "glow", "rough"):
        setattr(q, a, getattr(s, a))
    return q


def potted_plant():
    a = scan("potted_plant", (-16, 16), (0, 56), (-15, 15), most=FOLIAGE_TRIS)
    d = scan("potted_dead", (-16, 16), (0, 48), (-16, 16), most=FOLIAGE_TRIS)
    v = a.v
    pot = v[v[:, 1] < 12]
    r = (pot[:, 0].max() - pot[:, 0].min()) / 2
    fallen = a.moved(turn("z", -86)).moved(by=(0, r, 0))
    low = fallen.v[np.unique(fallen.f)]
    fallen = fallen.moved(scale=(1, 18 / max(np.percentile(low[:, 1], 99.5), 18), 1)).moved(by=(-6, 0, 0))
    dirt = Build()
    rng = np.random.default_rng(4)
    for _ in range(16):
        x, z, w = rng.uniform(10, 24), rng.normal(0, 6), rng.uniform(0.8, 2.4)
        dirt.box((x - w, x + w), (0, w * 0.6), (z - w, z + w), (58, 40, 28))
    return {"A": a, "B": d, "C": [fallen, dirt.shape(colours=12)]}


def sink():
    s = scan("sink", (-10, 10), (0, 36), (-9, 9))
    broken = s.copy()
    blot(broken, (4, 29, 8), 3, (40, 36, 32), 0.85, 2)
    m = broken.used
    from props3d import cracks
    c = cracks(broken, 2, 11)
    del m
    return {"A": s, "B": c}


def placed_ghosts(s, front):
    """A placeable prop's ghosts: A green (fits), B red (blocked), all lit, with an arrow on the floor in front (from z = front)."""
    arrow = Build()
    y = 0.5
    arrow.box((-3, 3), (0, y), (front, front + 9), (235, 205, 70), glow=1.0)
    for k in range(5):
        w = 7.5 - k * 1.5
        arrow.box((-w, w), (0, y), (front + 9 + k * 1.5, front + 10.5 + k * 1.5), (235, 205, 70), glow=1.0)
    ghosts = {}
    for f, c in (("A", (90, 235, 120)), ("B", (240, 80, 70))):
        g = s.copy()
        lum = (g.colour @ (0.3, 0.59, 0.11) / 255)[..., None]
        g.colour = np.clip(np.array(c) * (0.35 + 0.95 * lum), 0, 255)
        g.glow = np.where(g.used, 1.0, 0)
        ghosts[f] = [g, arrow.shape(colours=4)]
    return ghosts


def cooking_table():
    return scan("cooking_table", (-24, 24), (0, 46), (-15, 15))


def crafting_table():
    s = scan("crafting_table", (-24, 24), (0, 58), (-14, 16))
    arrow = Build()
    y = 0.5
    arrow.box((-3, 3), (0, y), (19, 28), (235, 205, 70), glow=1.0)
    for k in range(5):
        w = 7.5 - k * 1.5
        arrow.box((-w, w), (0, y), (28 + k * 1.5, 29.5 + k * 1.5), (235, 205, 70), glow=1.0)
    out = {"A": s}
    ghosts = {}
    for f, c in (("A", (90, 235, 120)), ("B", (240, 80, 70))):
        g = s.copy()
        lum = (g.colour @ (0.3, 0.59, 0.11) / 255)[..., None]
        g.colour = np.clip(np.array(c) * (0.35 + 0.95 * lum), 0, 255)
        g.glow = np.where(g.used, 1.0, 0)
        ghosts[f] = [g, arrow.shape(colours=4)]
    out["ghosts"] = ghosts
    return out


def crafting_bench():
    d = crafting_table()
    return {"A": d["A"]}


def crafting_ghost():
    return crafting_table()["ghosts"]


def crafting_kit():
    return {"A": crafting_table()["A"].moved(scale=0.5)}


# ---------------------------------------------------------------- free-standing machines

def water_tank():
    s = scan("water_tank", (-18, 18), (0, 44), (-18, 18), 180)
    return {"A": s, "B": s}


def exit_switch():
    s = scan("exit_switch", (-12, 12), (0, 50), (-10, 10), 270)
    top = s.v[:, 1].max()

    def lamp(c, glow):
        o = s.copy()
        m = o.used & (o.point[..., 1] > top - 6.5)
        lum = (o.colour[m] @ (0.3, 0.59, 0.11) / 255)[:, None]
        o.colour[m] = np.clip(np.array(c) * (0.5 + 1.2 * lum), 0, 255)
        o.glow[m] = glow
        return o
    return {"A": lamp((46, 14, 12), 0), "B": lamp((96, 18, 14), 0), "C": lamp((255, 60, 40), 1), "D": lamp((70, 255, 110), 1)}


def lab_console():
    """Its two screens are on: a dim blue with a few traces drawn across."""
    s = scan("lab_console", (-28, 28), (0, 50), (-15, 15), turn=0)
    q = on(s, "z+", lambda p: p[..., 1] > 31) & (s.colour.max(-1) < 42)
    p = s.point[q]
    s.colour[q] = (16, 40, 62)
    s.glow[q] = 0.5
    x, y = np.abs(p[:, 0]) - 13, p[:, 1] - 39
    wave = np.minimum(np.abs(y - 2.2 * np.sin(p[:, 0] * 0.9)), np.abs(y + 4 - 0.8 * np.sin(p[:, 0] * 2.3)))
    paint(s, q, (120, 220, 235), ((wave < 0.28) & (np.abs(x) < 9)) * 0.9, 1)
    return {"A": s, "H": unlit(s)}


def unlit(s, dark=(14, 16, 19)):
    """The same model with its lights off."""
    o = s.moved()
    o.colour, o.glow = s.colour.copy(), np.zeros_like(s.glow)
    o.colour[s.used & (s.glow > 0)] = dark
    return o


def server_rack():
    """Its small lights glow."""
    s = scan("server_rack", (-14, 14), (0, 80), (-14, 14))
    c = s.colour
    lit = s.used & (c.max(-1) > 90) & (c.max(-1) - c.min(-1) > 45)
    s.colour[lit] = np.clip(s.colour[lit] * 1.5, 0, 255)
    s.glow[lit] = 0.9
    return {"A": s, "H": unlit(s)}


def generator():
    return {"A": scan("generator", (-26, 26), (0, 60), (-48, 48), colours=96)}


def desk_monitor():
    """Its screen faces the model's back: the staff side of the counter."""
    s = scan("desk_monitor", (-11.5, 11.5), (0, 21), (-5.5, 5.5)).moved(turn("y", 180))
    m = on(s, "z+", lambda p: p[..., 1] > 1e9)
    del m
    # texel normals are the unturned ones: the screen looks along z+ in them
    q = on(s, "z+", lambda p: (p[..., 1] > 6.5) & (p[..., 1] < 19.6) & (np.abs(p[..., 0]) < 9.4))
    q &= s.colour.max(-1) < 90
    p = s.point[q]
    off = s.moved()                                        # switched off: the same screen, dark glass
    off.colour, off.glow = s.colour.copy(), s.glow.copy()
    off.colour[q] = (17, 19, 23)
    off.glow[q] = 0
    shade = 0.55 + 0.45 * np.clip((p[:, 1] - 6) / 13, 0, 1)
    s.colour[q] = np.stack([22 * shade, 44 * shade, 84 * shade], -1)
    s.glow[q] = 0.55
    box = (np.abs(p[:, 0]) < 5) & (np.abs(p[:, 1] - 13.5) < 2.4)
    paint(s, q, (150, 190, 235), (box & ((np.abs(np.abs(p[:, 0]) - 4.7) < 0.35) | (np.abs(np.abs(p[:, 1] - 13.5) - 2.1) < 0.3) | ((np.abs(p[:, 1] - 13.4) < 0.3) & (p[:, 0] < 1) & (p[:, 0] > -3.6)))) * 0.9, 1)
    return {"A": s, "H": off}


def barricade():
    return {"A": scan("barricade", (-32, 32), (0, 40), (-7, 7))}


# ---------------------------------------------------------------- the canyon

ROCK = (0.62, 0.94, 0.92, 0.88)     # the cliffs' brown (gen_textures.py SVROCKW): less red than drawn


def boulders():
    # a little sunk into the sand, so none stands on a tip
    box = {"a": ((-33, 34), (-5, 40), (-26, 28)), "b": ((-24, 25), (-9, 28), (-24, 24)), "c": ((-44, 44), (-4, 44), (-31, 33)),
           "d": ((-18, 19), (-6, 21), (-16, 17)), "e": ((-33, 34), (-5, 112), (-28, 29)), "f": ((-27, 27), (-5, 97), (-23, 23))}
    return {k.upper(): scan("boulder_" + k, *b, tint=(0.4, 0.97, 0.92, 0.84) if k in "ef" else ROCK) for k, b in box.items()}


def rocks():
    box = {"a": ((-18, 20), (0, 6.5), (-19, 20)), "b": ((-17, 18), (0, 6), (-18, 16)), "c": ((-15, 18), (0, 7), (-17, 19)), "d": ((-19, 20), (0, 6), (-20, 18))}
    return {k.upper(): scan("rocks_" + k, *b, tint=(0.35, 1.06, 0.99, 0.88)) for k, b in box.items()}


def bush():
    box = {"a": ((-22, 22), (0, 28), (-20, 20)), "b": ((-17, 17), (0, 19), (-16, 16)), "c": ((-20, 20), (0, 21), (-17, 17))}
    return {k.upper(): scan("bush_" + k, *b) for k, b in box.items()}


# the sun lamp (actors/props/sunlamp.zs; gen_props sun_lamp): its power cable runs out of its
# back over the floor into a socket on the floor (SUN_PLUG, model space), part of the same model
SUN_PLUG = (-30.0, -44.0)           # (x, z) of the floor socket
SUN_SILVER = (186, 189, 194)        # the lamp's one metal colour
SUN_GLOW = (255, 186, 86)           # its light ring and windows
SUN_RING = (28.4, 38.8, 41.4)       # the light ring: past this radius, between these heights (the hood's rim edge)
SUN_BALL = (15.0, 14.3)             # the base sphere's middle height and radius
SUN_WINDOW_Y = 16.0                 # the windows' middle height
SUN_WINDOWS = ((45, 15), (135, 15), (225, 15), (315, 15), (0, 9), (90, 9), (180, 9), (270, 9))   # (angle, half size in degrees)
SUN_CABLE = ((-3, 13, -9), (-6, 6, -15), (-9, 1.0, -21), (-16, 1.0, -30), (-24, 1.0, -38), SUN_PLUG)


def sun_cable():
    b = Build()
    pts = [(p[0], p[1], p[2]) if len(p) == 3 else (p[0], 1.0, p[1]) for p in SUN_CABLE]
    pts[-1] = (SUN_PLUG[0] + 2.5, 1.0, SUN_PLUG[1] + 2.5)
    for a, c in zip(pts, pts[1:]):
        b.tube(a, c, 0.9, "steel_black", sides=8, span=30, caps=False)
    for c in pts[1:-1]:                                                       # rounded bends
        b.tube((c[0], c[1] - 0.9, c[2]), (c[0], c[1] + 0.9, c[2]), 0.9, "steel_black", sides=8)
    x, z = SUN_PLUG
    b.box((x - 4.5, x + 4.5), (0, 1.2), (z - 4.5, z + 4.5), "steel_grey", span=20)          # the floor box
    b.box((x - 3.2, x + 3.2), (1.2, 1.6), (z - 3.2, z + 3.2), "cabinet_grey", span=20)      # its cover plate
    b.box((x - 1.6, x + 3.4), (1.6, 3.6), (z - 1.6, z + 3.4), "steel_black", span=20)       # the plug in it
    return b.shape(seed=19)


def sun_lamp():
    """A on: the light ring round the hood's rim and the round windows in the base glow orange; B off. Everything else is
    one flat, smooth silver metal: no colour of the scan's own (TRELLIS lost most of the orange anyway), only a little of
    its shading over several units, a flat normal map (the mesh's own smooth shading) and a low roughness. The glowing
    parts are placed by position on the mesh (SUN_RING, SUN_WINDOWS), not found by colour."""
    s = scan("sun_lamp", (-30, 30), (0, 72), (-30, 30), colours=0, sharp=0.0)
    u = s.used
    p, n = s.point[u], s.normal[u]
    lum = s.colour[u] @ (0.3, 0.59, 0.11)
    soft = even_light(s, lum, np.ones(len(p), bool), cell=8.0)
    shade = np.clip(soft / max(np.median(lum), 1.0), 0.82, 1.06) ** 0.5               # broad shading only: no blotches
    col = np.array(SUN_SILVER, float) * shade[:, None]
    r = np.hypot(p[:, 0], p[:, 2])
    ring = (r > SUN_RING[0]) & (p[:, 1] > SUN_RING[1]) & (p[:, 1] < SUN_RING[2]) & (np.abs(n[:, 1]) < 0.75)
    glass, bezel = np.zeros(len(p), bool), np.zeros(len(p), bool)
    cy, rad = SUN_BALL
    d = p - (0, cy, 0)
    d /= np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]
    for ang, size in SUN_WINDOWS:                                                       # angle between texel and window middle
        a, el = np.radians(ang), np.arctan2(SUN_WINDOW_Y - cy, rad)
        w = np.array((np.cos(a) * np.cos(el), np.sin(el), np.sin(a) * np.cos(el)))
        off = np.degrees(np.arccos(np.clip(d @ w, -1, 1)))
        glass |= off < size
        bezel |= (off >= size) & (off < size + 3.0)
    col[bezel] *= 0.72                                                                  # a darker steel frame round each
    glow = ring | glass
    col[glow] = SUN_GLOW
    s.colour[u] = col
    g = s.glow[u]
    g[:] = 0
    g[glow] = 1.0
    s.glow[u] = g
    s.bump[u] = s.normal[u]
    rough, metal = s.rough[u], s.metal[u]
    rough[:], metal[:] = 0.25, 0.9
    rough[glow], metal[glow] = 0.4, 0.0
    s.rough[u], s.metal[u] = rough, metal
    cable = sun_cable()
    return {"A": [s, cable], "B": [unlit(s, (58, 44, 34)), cable]}


def work_lamp():
    s = scan("work_lamp", (-10, 10), (0, 50), (-9, 9), 0)
    m = on(s, "z+", lambda p: p[..., 1] > 33)
    m &= s.colour.min(-1) > 120
    s.colour[m] = np.clip(s.colour[m] * 0.4 + np.array((255, 246, 220)) * 0.6, 0, 255)
    s.glow[m] = 1
    return {"A": s}


def scrub_grass():
    """Cut-out pictures on three crossed cards."""
    out = {}
    for f, (w, h) in zip("ABCD", ((26, 18), (32, 18), (28, 13), (25, 20))):
        px = picture(os.path.join(CUTS, "grass_%s.png" % f.lower())).astype(float)
        a = px[..., 3] > 128
        ys, xs = np.nonzero(a)
        px = px[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        from gen_textures import resize
        tw, th = round(w * DENSITY), round(h * DENSITY)
        al = np.repeat(px[..., 3:] / 255, 3, -1)
        cov = resize(al, tw, th)[..., 0]
        col = resize(px[..., :3] * al, tw, th) / np.maximum(cov, 1e-3)[..., None]
        b = Build()
        for k in range(3):
            c, s = np.cos(k * np.pi / 3 + 0.3), np.sin(k * np.pi / 3 + 0.3)
            for side in (1, -1):
                l, r = np.array((-c * w / 2 * side, h, -s * w / 2 * side)), np.array((c * w / 2 * side, h, s * w / 2 * side))
                b.quad(l, r, l - (0, h, 0), (128, 118, 80))
        sh = b.shape(colours=0)
        for i, p in enumerate(b.patches):
            ys, xs = np.nonzero(sh.face == i)
            sl = slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1)
            flip = (i % 2 == 1) ^ (i // 2 == 1)
            hh, ww = min(th, sl[0].stop - sl[0].start), min(tw, sl[1].stop - sl[1].start)
            C, A = (col[:, ::-1], cov[:, ::-1]) if flip else (col, cov)
            sh.colour[ys.min():ys.min() + hh, xs.min():xs.min() + ww] = np.clip(C[:hh, :ww] * 0.95, 0, 255)
            cut = np.ones((sl[0].stop - sl[0].start, sl[1].stop - sl[1].start), bool)
            cut[:hh, :ww] = A[:hh, :ww] < 0.4
            sh.cut[sl] = cut
        out[f] = sh
    return out


def truck():
    """A canvas torn, B only its hoops left, C lying on its side. The front half comes from a picture of the front, the rear
    half from one of the rear; a flat bed for the supply box (SurvMilitaryTruck.BED_TOP) goes in between."""
    out = {}
    join = 14
    for f, name, front, rear, tint in (("A", "truck", 270, 0, None), ("B", "truck_bare", 0, 270, (0.75, 1.1, 1.08, 1.1))):
        x, y, z = (-40, 40), (0, 94), (-111, 111)
        fore = scan(name, x, y, z, front, colours=96)
        aft = scan(name + "_back", x, y, z, rear, colours=96, tint=tint)
        a, b = fore.cut_by((0, 0, 1), join)[0], aft.cut_by((0, 0, -1), -join)[0]
        out[f] = [a, b]
    side = [q.moved(turn("z", 90)) for q in out["A"]]
    v = np.concatenate([q.v[np.unique(q.f)] for q in side])
    lo, hi = v.min(0), v.max(0)
    out["C"] = [q.moved(by=(-(lo[0] + hi[0]) / 2, -lo[1], 0)) for q in side]
    for f in "AB":
        bed = Build()
        bed.box((-33, 33), (25, 28.3), (-104, 34), "steel_rust", tint=(0.3, 0.34, 0.27), span=60)
        out[f].append(bed.shape())
    return out


# name: (sprite prefix, builder, {intact frame: its first cracked copy})
SCANNED = {
    "crate": ("SVCR", crate, {"A": "C", "B": "F"}), "locker": ("SVLK", locker, {"A": "C", "B": "F"}), "fridge": ("SVFR", fridge, {"A": "C", "B": "F"}),
    "supply_box": ("SVMB", supply_box, {"A": "C", "B": "F"}), "desk": ("SVDK", desk, {"A": "C", "B": "F"}),
    "trash_can": ("SVTC", trash_can, {"A": "G", "F": "J"}), "toilet": ("SVTO", toilet, {"A": "C", "B": "F"}),
    "computer": ("SVPC", computer, {"A": "C", "B": "F"}), "janitor_cart": ("SVJC", janitor_cart, {"A": "C", "B": "F"}),
    "janitor_shelf": ("SVJS", janitor_shelf, {"A": "C", "B": "F"}), "microwave": ("SVMW", microwave, {"A": "C", "B": "F"}),
    "kitchen_chair": ("SVKC", kitchen_chair, {"A": "C", "B": "F"}), "office_chair": ("SVOC", office_chair, {"A": "C", "B": "F"}),
    "lobby_chair": ("SVLC", lobby_chair, {"A": "E", "B": "H", "C": "K", "D": "N"}),
    "potted_plant": ("SVPL", potted_plant, {"A": "D", "B": "G", "C": "J"}), "sink": ("SVSK", sink, {"A": "C", "B": "F"}),
    "break_table": ("SVBT", single("break_table", (-24, 24), (0, 34), (-24, 24), tint=(0.72, 0.95, 0.95, 0.95)), {"A": "B"}),
    "coffee_table": ("SVCF", single("coffee_table", (-24, 24), (0, 18), (-14, 14)), {"A": "B"}),
    "crafting_table": ("SVCT", crafting_bench, {"A": "B"}), "crafting_ghost": ("SVCG", crafting_ghost, {}), "crafting_kit": ("SVCI", crafting_kit, {}),
    "desk_monitor": ("SVMN", desk_monitor, {"A": "B", "H": "E"}), "mop_bucket": ("SVMP", single("mop_bucket", (-10, 10), (0, 60), (-9, 9)), {"A": "B"}),
    "wet_floor_sign": ("SVWF", single("wet_floor_sign", (-7, 7), (0, 26), (-6, 6)), {"A": "B"}),
    "generator": ("SVGN", generator, {}), "water_tank": ("SVWT", water_tank, {}), "exit_switch": ("SVXS", exit_switch, {}),
    "barricade": ("SVBR", barricade, {}), "military_truck": ("SVTK", truck, {}),
    "boulder": ("SVBO", boulders, {}), "rocks": ("SVRK", rocks, {}), "bush": ("SVBU", bush, {}), "scrub_grass": ("SVGR", scrub_grass, {}),
    "cooking_table": ("SVKT", lambda: {"A": cooking_table()}, {"A": "B"}), "cooking_table_ghost": ("SVKG", lambda: placed_ghosts(cooking_table(), 17), {}),
    "cooking_table_kit": ("SVKI", lambda: {"A": cooking_table().moved(scale=0.5)}, {}),
    "dead_tree": ("SVDT", single("dead_tree", (-30, 30), (0, 88), (-26, 26), tint=(0.7, 0.8, 0.78, 0.76)), {}),
    "barrel": ("SVDR", single("barrel", (-10, 10), (0, 29), (-10, 10)), {}), "work_lamp": ("SVWL", work_lamp, {}),
    # pickups
    "bandage": ("SVBD", single("bandage", (-5.5, 5.5), (0, 6), (-5, 5)), {}),
    "barricade_kit": ("SVBK", single("barricade_kit", (-12, 12), (0, 6), (-6, 6)), {}),
    "chemicals": ("SVCH", single("chemicals", (-5.5, 5.5), (0, 17), (-4, 4)), {}),
    "cloth": ("SVCL", single("cloth", (-8, 8), (0, 5), (-6, 6)), {}),
    "metal_cogs": ("SVCO", single("metal_cogs", (-6.5, 6.5), (0, 11), (-4, 4)), {}),
    "clean_water": ("SVCW", single("clean_water", (-4, 4), (0, 19), (-4, 4)), {}),
    "dirty_water": ("SVDW", single("dirty_water", (-4, 4), (0, 19), (-4, 4)), {}),
    "electronic_scrap": ("SVEC", single("electronic_scrap", (-7, 7), (0, 3.5), (-5.5, 5.5)), {}),
    "fiber_scrap": ("SVFB", single("fiber_scrap", (-9, 9), (0, 4.5), (-6, 6)), {}),
    "canned_food": ("SVFD", single("canned_food", (-5, 5), (0, 12.5), (-5, 5)), {}),
    "broken_glass": ("SVGL", single("broken_glass", (-7, 7), (0, 4), (-5, 5)), {}),
    "cooked_meat": ("SVKM", single("cooked_meat", (-8, 8), (0, 4), (-6, 6)), {}),
    "raw_meat": ("SVRM", single("raw_meat", (-8, 8), (0, 4), (-6, 6)), {}),
    "medkit": ("SVMK", single("medkit", (-9.5, 9.5), (0, 13), (-5.5, 5.5)), {}),
    "metal_tubing": ("SVMT", single("metal_tubing", (-8, 8), (0, 6.5), (-5, 5)), {}),
    "plastic_scrap": ("SVPT", single("plastic_scrap", (-7, 7), (0, 4), (-5, 5)), {}),
    "scrap_metal": ("SVSC", single("scrap_metal", (-9, 9), (0, 5.5), (-6, 6)), {}),
    "switch_part": ("SVSP", single("switch_part", (-6, 6), (0, 14), (-5, 5)), {}),
    "wood_planks": ("SVWD", single("wood_planks", (-11, 11), (0, 5), (-5, 5)), {}),
    "wiring": ("SVWR", single("wiring", (-8, 8), (0, 4), (-8, 8)), {}),
    "backpack": ("SVBX", single("backpack", (-7, 7), (0, 16), (-5, 5)), {}),
    # BASEMENT01's parking garage: three bodies, each in five colours (car_frames, CAR_BODIES / CAR_COLOURS); long axis front / back (z)
    "car": ("SVCV", lambda: car_frames(), {}),
    "pay_station": ("SVPY", single("pay_station", (-11, 11), (0, 60), (-9, 9), turn=0), {"A": "B"}),
    # OFFICE
    "filing_cabinet": ("SVFI", filing_cabinet, {"A": "C", "B": "F"}),
    "task_chair": ("SVTA", task_chair, {"A": "C", "B": "F"}),
    "photocopier": ("SVCZ", single("photocopier", (-16, 16), (0, 42), (-13, 13)), {"A": "B"}),
    "water_cooler": ("SVWC", water_cooler, {"A": "B"}),
    "bookshelf": ("SVBS", single("bookshelf", (-20, 20), (0, 66), (-8, 8)), {"A": "B"}),
    # ATRIUM's laboratories
    "microscope": ("SVAM", single("microscope", (-5, 5), (0, 17), (-5.5, 5.5)), {"A": "B"}),
    "centrifuge": ("SVAF", single("centrifuge", (-7.5, 7.5), (0, 11), (-8, 8), turn=90), {"A": "B"}),
    "server_rack": ("SVAR", server_rack, {"A": "B", "H": "E"}),
    "lab_console": ("SVAC", lab_console, {"A": "B", "H": "E"}),
    "fume_hood": ("SVAH", single("fume_hood", (-24, 24), (0, 90), (-15, 15), turn=0), {"A": "B"}),
    "gas_cylinders": ("SVAG", single("gas_cylinders", (-17, 17), (0, 56), (-9, 9)), {"A": "B"}),
    "analyzer": ("SVAZ", single("analyzer", (-26, 26), (0, 68), (-15, 15)), {"A": "B"}),
    "chem_cabinet": ("SVAB", single("chem_cabinet", (-18, 18), (0, 76), (-9, 9), turn=0), {"A": "B"}),
    "exam_table": ("SVAX", single("exam_table", (-36, 36), (0, 42), (-15, 15)), {"A": "B"}),
    "robot_arm": ("SVAO", single("robot_arm", (-42, 42), (0, 98), (-21, 21)), {}),
    "scanner": ("SVAQ", single("scanner", (-44, 44), (0, 92), (-46, 46)), {}),
    "meat_stew": ("SVSW", single("meat_stew", (-6, 6), (0, 5), (-6, 6)), {}),
    "apple": ("SVEA", single("apple", (-3.2, 3.2), (0, 5.8), (-3.2, 3.2), density=1.5 * DENSITY, sharp=0.1), {}),
    "banana": ("SVEN", banana, {}),
    "chips_small": ("SVEH", chips("chips_small", (-5, 5), (0, 13.5), (-2, 2), (("POFF", 7.6, 2.4),), (255, 214, 60)), {}),
    "chips_medium": ("SVEI", chips("chips_medium", (-6.5, 6.5), (0, 17.5), (-2.5, 2.5), (("KRAX", 10.2, 3.1),), (250, 240, 225)), {}),
    "chips_large": ("SVEJ", chips("chips_large", (-8.5, 8.5), (0, 23), (-3.3, 3.3), (("OLD", 17.0, 2.8), ("MESA", 13.2, 2.8)), (40, 84, 48)), {}),
    "candy_small": ("SVEO", candy("candy_small", (-4, 4), (0, 1.9), (-1.4, 1.4), "NUBBI", 1.25, (24, 78, 150), fine=3), {}),
    "candy_medium": ("SVNA", candy("candy_medium", (-5.5, 5.5), (0, 2.3), (-1.8, 1.8), "TORVO", 1.65, (255, 214, 90)), {}),
    "candy_large": ("SVNC", candy("candy_large", (-7.5, 7.5), (0, 2.8), (-2.3, 2.3), "BIG DUNE", 1.55, (92, 44, 16)), {}),
    "protein_bar": ("SVPN", single("protein_bar", (-6, 6), (0, 2.5), (-2.5, 2.5)), {}),
    "cooked_protein_bar": ("SVCP", single("cooked_protein_bar", (-6, 6), (0, 2.5), (-2.5, 2.5)), {}),
    "glass_bottle": ("SVGB", single("glass_bottle", (-3, 3), (0, 15), (-3, 3), tint=(1, 0.86, 1.04, 0.88)), {}),
    "specimen_jar": ("SVSJ", single("specimen_jar", (-4, 4), (0, 13), (-4, 4)), {}),            # the rift's specimens (rift.zs)
    "plastic_bottle": ("SVPO", single("plastic_bottle", (-3.2, 3.2), (0, 17), (-3.2, 3.2), tint=(1, 0.95, 1.0, 1.1)), {}),
    # the seated marine's pistol, burst in his hand (LOBBY, marinescene.zs): laid flat, the torn-off piece beside it
    "broken_pistol": ("SVBZ", lambda: {"A": broken_pistol()}, {}),
    "wood_scrap": ("SVWS", single("wood_scrap", (-9, 9), (0, 5), (-6, 6)), {}),
    "sun_lamp": ("SVSU", sun_lamp, {}),
}
