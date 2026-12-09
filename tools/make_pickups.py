"""Voxel models for the item pickups (crafting materials, food, water, medical, kits)
and their inventory icons, rendered from the same models.

Run from anywhere:  python tools/make_pickups.py
Pure standard library. Writes:
  voxels/<name>.kvx              the pickup models. Built at 2 voxels per map unit:
                                 VOXELDEF draws them with Scale = 0.5.
  graphics/icons/<PFX>ICON.png   32x32 inventory icons: the model ray-cast from above
                                 the front-right, lit per face (Inventory.Icon names them)
The pickups have no sprite images: VOXELDEF alone defines their sprite names.
Model space as in make_voxels.py: x = left -> right seen from the front, y = back ->
front, z = up; the front faces the actor's angle.
"""
import math
import os
import random
import struct
import zlib

from make_voxels import Model, clamp, shade

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICONS = os.path.join(ROOT, "graphics", "icons")

ICON_SIZE = 32
ICON_SS = 4                      # supersampling per icon pixel
VIEW_YAW = math.radians(32)      # camera this far round to the right of the front
VIEW_PITCH = math.radians(34)    # ... and looking down this much

STEEL = (150, 152, 150)
STEEL_DARK = (88, 90, 90)
RUST = (138, 72, 36)
RUST_DARK = (96, 50, 28)
WOOD = (154, 108, 62)
WOOD_DARK = (112, 76, 42)
WOOD_END = (190, 150, 98)
NAIL = (120, 120, 124)


# --------------------------------------------------------------------------
# Shape helpers
# --------------------------------------------------------------------------

def put(m, x, y, z, c):
    if 0 <= x < m.w and 0 <= y < m.d and 0 <= z < m.h:
        m.v[(x, y, z)] = c


def cylinder(m, cx, cy, r, z0, z1, colour):
    """Upright cylinder; colour(x, y, z, edge) -> rgb (edge: on the outer shell)."""
    for x in range(int(cx - r) - 1, int(cx + r) + 2):
        for y in range(int(cy - r) - 1, int(cy + r) + 2):
            d = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
            if d <= r:
                for z in range(z0, z1 + 1):
                    put(m, x, y, z, colour(x, y, z, d > r - 1.2))


def x_cylinder(m, cy, cz, r, x0, x1, colour):
    """Cylinder lying along x; colour(x, y, z, edge)."""
    for y in range(int(cy - r) - 1, int(cy + r) + 2):
        for z in range(int(cz - r) - 1, int(cz + r) + 2):
            d = math.hypot(y + 0.5 - cy, z + 0.5 - cz)
            if d <= r:
                for x in range(x0, x1 + 1):
                    put(m, x, y, z, colour(x, y, z, d))


def round_box(m, x0, y0, z0, x1, y1, z1, c, cut=1):
    """Box with its vertical edges cut off by `cut` voxels."""
    m.box(x0, y0, z0, x1, y1, z1, c)
    for k in range(cut):
        for (x, y) in ((x0 + k, y0), (x1 - k, y0), (x0 + k, y1), (x1 - k, y1),
                       (x0, y0 + k), (x1, y0 + k), (x0, y1 - k), (x1, y1 - k)):
            if (abs(x - x0) + abs(y - y0) < cut or abs(x - x1) + abs(y - y0) < cut
                    or abs(x - x0) + abs(y - y1) < cut or abs(x - x1) + abs(y - y1) < cut):
                m.box(x, y, z0, x, y, z1, None)


def top_light(m, f=1.1):
    """Brighten voxels with nothing above them (the engine lights a voxel model flat)."""
    for (x, y, z), c in list(m.v.items()):
        if (x, y, z + 1) not in m.v:
            m.v[(x, y, z)] = shade(c, f)


def plank(m, x0, y0, z0, length, width, thick, seed, along_x=True):
    rng = random.Random(seed)
    stripes = [rng.random() < 0.3 for _ in range(width)]
    x1 = x0 + (length if along_x else width) - 1
    y1 = y0 + (width if along_x else length) - 1
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            across = (y - y0) if along_x else (x - x0)
            run = (x - x0) if along_x else (y - y0)
            for z in range(z0, z0 + thick):
                c = WOOD_DARK if stripes[across % width] else WOOD
                if run in (0, length - 1):
                    c = WOOD_END
                put(m, x, y, z, shade(c, 0.94 + 0.12 * rng.random()))
    for run in (2, length - 3):                                   # nail heads
        for across in (1, width - 2):
            x = x0 + (run if along_x else across)
            y = y0 + (across if along_x else run)
            put(m, x, y, z0 + thick - 1, NAIL)


# --------------------------------------------------------------------------
# The pickups (2 voxels per map unit)
# --------------------------------------------------------------------------

def scrap_metal():
    m = Model(40, 28, 14)
    rng = random.Random(11)
    for x in range(2, 32):                                         # bent rusty plate
        lift = max(0, x - 22) // 2
        for y in range(4, 20):
            c = RUST if rng.random() < 0.55 else RUST_DARK
            put(m, x, y, lift, c)
            put(m, x, y, lift + 1, shade(c, 1.1))
    for x in range(14, 38):                                        # grey sheet on top, askew
        for y in range(12 + (x - 14) // 6, 26):
            if (x - 14) + (y - 12) > 32:
                continue
            put(m, x, y, 2 + (y - 12) // 7, shade(STEEL, 0.9 + 0.15 * rng.random()))
    x_cylinder(m, 9, 5, 3.2, 4, 22,                                # pipe stub
               lambda x, y, z, d: shade(STEEL_DARK if d > 2 else (40, 40, 40), 0.9 + 0.2 * rng.random())
               if rng.random() > 0.2 else RUST)
    for (x, y) in ((30, 6), (33, 8), (8, 22)):                     # loose bolts
        m.box(x, y, 0, x + 1, y + 1, 1, STEEL_DARK)
    top_light(m)
    return m


def cloth():
    m = Model(36, 26, 9)
    layers = [((150, 132, 92), 0), ((100, 106, 72), 2), ((170, 160, 132), 4), ((128, 112, 80), 6)]
    for i, (c, z) in enumerate(layers):
        x0, y0 = 3 + (i % 2) * 2, 2 + (i * 3) % 5
        m.box(x0, y0, z, x0 + 28, y0 + 18, z + 1, c)
        m.paint(x0, y0, z, x0 + 28, y0, z + 1, shade(c, 0.75))        # folded edge
        m.paint(x0 + 14, y0, z + 1, x0 + 14, y0 + 18, z + 1, shade(c, 0.85))  # fold crease
    for k in range(6):                                             # loose corner hanging down
        m.box(30 - k, 22 + k // 2, max(0, 5 - k), 33 - k, 23 + k // 2, max(0, 5 - k), (150, 132, 92))
    m.noise(6, 21)
    top_light(m)
    return m


def chemicals():
    m = Model(24, 22, 40)
    green = (64, 146, 62)
    round_box(m, 2, 3, 0, 21, 18, 27, green, cut=2)
    for z, inset in ((28, 1), (29, 2), (30, 4)):                   # shoulders
        round_box(m, 2 + inset, 3 + inset, z, 21 - inset, 18 - inset, z, shade(green, 1.05), cut=2)
    cylinder(m, 12, 10.5, 3, 31, 34, lambda x, y, z, e: shade(green, 0.9))
    cylinder(m, 12, 10.5, 3.5, 35, 37, lambda x, y, z, e: (190, 40, 30) if not e else (150, 30, 24))
    m.box(6, 13, 31, 7, 16, 35, green)                             # handle
    m.box(6, 13, 36, 9, 16, 36, green)
    y = 18                                                         # hazard label on the front
    m.paint(5, y, 6, 18, y, 21, (230, 196, 40))
    for k in range(5):                                             # black diamond
        m.paint(11 - k, y, 9 + k, 12 + k, y, 9 + k, (30, 28, 24))
        m.paint(11 - k, y, 18 - k, 12 + k, y, 18 - k, (30, 28, 24))
    m.paint(10, y, 12, 13, y, 15, (230, 196, 40))
    m.paint(11, y, 13, 12, y, 14, (30, 28, 24))
    m.noise(4, 31)
    top_light(m)
    return m


def wood_planks():
    m = Model(46, 24, 12)
    plank(m, 1, 2, 0, 44, 9, 3, 41)
    plank(m, 1, 13, 0, 44, 9, 3, 42)
    plank(m, 3, 7, 3, 42, 9, 3, 43)
    plank(m, 6, 1, 6, 9, 22, 3, 44, along_x=False)                 # cross piece
    top_light(m, 1.08)
    return m


def wiring():
    m = Model(36, 34, 10)
    red, blue = (190, 40, 34), (40, 80, 180)
    cx, cy, R = 16, 16, 11.5
    for x in range(m.w):
        for y in range(m.d):
            for z in range(m.h):
                rho = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
                for ring, r, c in ((R, 3.2, red), (R - 6, 2.6, blue)):
                    if math.hypot(rho - ring, z + 0.5 - 3.2) <= r:
                        a = math.atan2(y - cy, x - cx)
                        band = int((a + math.pi) * 8) % 2               # turns of the coil
                        put(m, x, y, z, shade(c, 0.85 if band else 1.0))
    for k in range(10):                                            # loose end with a copper tip
        x, y = 27 + k // 3, 22 + k
        if y < m.d:
            put(m, x, y, 1, red)
            put(m, x, y, 2, red)
    m.box(30, 31, 1, 31, 33, 2, (200, 130, 60))
    top_light(m)
    return m


def switch_part():
    m = Model(28, 24, 36)
    m.box(4, 4, 0, 23, 17, 21, STEEL)
    m.box(3, 3, 0, 24, 18, 1, STEEL_DARK)                          # base flange
    y = 17
    m.paint(6, y, 3, 21, y, 19, shade(STEEL, 0.8))                 # face plate
    for (x, z) in ((6, 3), (21, 3), (6, 19), (21, 19)):
        m.paint(x, y, z, x, y, z, (60, 60, 60))                    # screws
    m.box(12, 18, 9, 15, 19, 12, (40, 40, 42))                     # lever pivot
    for k in range(10):                                            # lever, up and out
        m.box(13, 19 + k // 3, 12 + k, 14, 20 + k // 3, 12 + k, (70, 70, 74))
    m.box(12, 21, 22, 15, 23, 26, (200, 36, 30))                   # red knob
    for x, c in ((8, (190, 40, 34)), (18, (30, 30, 30))):          # terminals with wire stubs
        m.box(x, 9, 22, x + 1, 10, 23, (200, 160, 70))
        for k in range(8):
            put(m, x, 9 - k // 2, 24 + k // 2, c)
            put(m, x + 1, 9 - k // 2, 24 + k // 2, c)
    m.noise(4, 51)
    top_light(m)
    return m


def canned_food():
    m = Model(24, 24, 28)
    label, stripe = (186, 44, 36), (236, 228, 210)

    def col(x, y, z, edge):
        if z in (0, 1, 26, 27):
            return (176, 176, 170)                                # rims
        if 4 <= z <= 22:
            if 11 <= z <= 14:
                return stripe
            a = math.degrees(math.atan2(y + 0.5 - 12, x + 0.5 - 12))
            if 12 <= z <= 20 and 60 < a < 120:                      # picture on the front
                return (230, 170, 60) if z > 15 else (120, 150, 60)
            return label
        return (150, 150, 146)
    cylinder(m, 12, 12, 11, 0, 27, col)
    cylinder(m, 12, 12, 9, 27, 27, lambda x, y, z, e: (190, 190, 184) if e else (160, 160, 154))
    m.box(9, 6, 27, 14, 7, 27, (120, 120, 116))                    # ring pull
    m.noise(3, 61)
    return m


def bottle(glass, water, level, cap, label=None, ribs=False, seed=0):
    m = Model(20, 20, 40)

    def body(x, y, z, edge):
        if label and label[0] <= z <= label[1]:
            return label[2]
        if ribs and z % 5 == 0:
            return shade(water if z <= level else glass, 0.85)
        c = water if z <= level else glass
        return shade(c, 1.0 if edge else 0.9)
    cylinder(m, 10, 10, 8, 0, 25, body)
    for z, r in ((26, 7), (27, 6), (28, 5), (29, 4), (30, 3.5)):
        cylinder(m, 10, 10, r, z, z, lambda x, y, zz, e: glass)
    cylinder(m, 10, 10, 3, 31, 35, lambda x, y, z, e: glass)
    cylinder(m, 10, 10, 3.6, 36, 38, lambda x, y, z, e: cap)
    m.noise(3, seed)
    top_light(m, 1.08)
    return m


def dirty_water():
    m = bottle((150, 170, 150), (104, 88, 52), 17, (90, 100, 110),
               label=(9, 14, (200, 188, 150)), seed=71)
    for (x, y, z) in list(m.v):                                    # grime streaks
        if z < 26 and (x * 7 + z * 3) % 11 == 0:
            m.v[(x, y, z)] = shade(m.v[(x, y, z)], 0.8)
    return m


def clean_water():
    return bottle((190, 214, 230), (110, 168, 222), 22, (36, 84, 196),
                  label=(10, 16, (40, 90, 200)), ribs=True, seed=81)


def bandage():
    m = Model(28, 24, 12)
    white = (232, 230, 220)

    def roll(x, y, z, d):
        c = white if int(d * 1.6) % 2 == 0 else (204, 200, 188)    # wound layers on the ends
        if x not in (3, 20):
            c = shade(white, 0.96 if d < 5 else 1.0)
        return c
    x_cylinder(m, 9, 5.5, 5.5, 3, 20, roll)
    for y in range(13, 23):                                        # strip unrolled forward
        for x in range(6, 18):
            put(m, x, y, 0, white if (x + y) % 3 else (214, 210, 198))
    m.box(6, 22, 0, 17, 23, 0, (220, 216, 204))
    m.noise(3, 91)
    top_light(m, 1.04)
    return m


def medkit():
    m = Model(40, 26, 24)
    white, green = (226, 226, 220), (40, 170, 70)
    round_box(m, 1, 2, 0, 38, 23, 19, white, cut=2)
    m.paint(1, 2, 13, 38, 23, 13, (170, 170, 166))                 # lid seam
    y = 23
    m.paint(17, y, 4, 22, y, 17, green)                            # cross on the front
    m.paint(12, y, 8, 27, y, 13, green)
    m.paint(17, 6, 19, 22, 19, 19, green)                          # ... and on the lid
    m.paint(12, 10, 19, 27, 15, 19, green)
    m.box(14, 12, 20, 15, 13, 22, (60, 60, 64))                    # handle
    m.box(24, 12, 20, 25, 13, 22, (60, 60, 64))
    m.box(14, 12, 23, 25, 13, 23, (60, 60, 64))
    for x in (6, 33):                                              # latches
        m.paint(x, y, 11, x + 1, y, 15, (130, 130, 136))
    m.noise(3, 101)
    top_light(m, 1.05)
    return m


def barricade_kit():
    m = Model(48, 26, 18)
    plank(m, 1, 2, 0, 46, 10, 3, 111)
    plank(m, 1, 13, 0, 46, 10, 3, 112)
    rng = random.Random(113)
    for x in range(3, 45):                                         # corrugated sheet on top
        for y in range(3, 23):
            z = 3 + (1 if (x // 3) % 2 else 0)
            put(m, x, y, z, shade(STEEL, 0.85 + 0.2 * rng.random()) if rng.random() > 0.15 else RUST)
    plank(m, 4, 8, 5, 40, 10, 3, 114)
    for x0 in (10, 34):                                            # straps round the bundle
        for y in range(1, 25):
            for z in range(0, 10):
                if y in (1, 24) or z == 9:
                    m.box(x0, y, z, x0 + 2, y, z, (200, 110, 30))
        m.box(x0, 1, 9, x0 + 2, 24, 9, (200, 110, 30))
    top_light(m, 1.06)
    return m


def raw_meat(cooked=False):
    """A slab of red meat with a fat rim and marbling, a round bone through it.
    cooked: browned, with dark grill stripes from the microwave's grill."""
    m = Model(32, 24, 9)
    rng = random.Random(121)
    if cooked:
        red, dark, fat = (150, 84, 44), (104, 54, 28), (200, 150, 96)
    else:
        red, dark, fat = (160, 34, 34), (112, 20, 22), (226, 196, 176)
    cx, cy, rx, ry = 15.5, 12, 14.5, 10
    for x in range(m.w):
        for y in range(m.d):
            e = ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 \
                + 0.12 * math.sin(x * 0.7 + y * 0.4)                    # lumpy outline
            if e > 1:
                continue
            top = 6 - int(3 * e)                                     # thicker in the middle
            for z in range(0, top + 1):
                c = fat if e > 0.78 else (red if rng.random() > 0.25 else dark)
                if e <= 0.78 and z == top:
                    if cooked and (x + y) % 6 == 0:
                        c = (62, 32, 18)                             # grill stripes
                    elif not cooked and math.sin(x * 1.3 + y * 2.1) > 0.82:
                        c = (210, 150, 140)                          # marbling
                put(m, x, y, z, c)
    bone, marrow = ((214, 196, 160), (150, 110, 74)) if cooked else ((236, 228, 206), (196, 160, 120))
    cylinder(m, 21, 9, 2.6, 0, 7, lambda x, y, z, e: bone if e else marrow)  # bone
    m.noise(5, 122)
    top_light(m, 1.06)
    return m


def cooked_meat():
    return raw_meat(cooked=True)


def gear(m, cx, cy, z0, z1, r, teeth, steel, hole=2.2):
    """A flat spur gear lying on the floor: rim with square teeth, a hole in the hub."""
    for x in range(int(cx - r) - 3, int(cx + r) + 4):
        for y in range(int(cy - r) - 3, int(cy + r) + 4):
            dx, dy = x + 0.5 - cx, y + 0.5 - cy
            d = math.hypot(dx, dy)
            a = math.atan2(dy, dx)
            tooth = math.cos(a * teeth) > 0.1
            if d > r + (3.2 if tooth else 0) or d < hole:
                continue
            for z in range(z0, z1 + 1):
                c = steel
                if d > r + 0.5:
                    c = shade(steel, 1.12)                           # teeth catch the light
                elif d > r - 1.2:
                    c = shade(steel, 0.62)                           # rim groove
                elif d < hole + 1.5:
                    c = shade(steel, 1.15)                           # hub boss
                put(m, x, y, z + (1 if d < hole + 1.5 else 0), c)


def metal_cogs():
    """Two cut steel cogs: a big one standing on its edge (its face to the front), a
    small one lying flat in front of it."""
    m = Model(30, 20, 22)
    steel = (156, 160, 166)
    cx, cz, r, teeth, hole = 13, 10.5, 7.5, 8, 2.8
    for x in range(m.w):
        for z in range(m.h):
            dx, dz = x + 0.5 - cx, z + 0.5 - cz
            d = math.hypot(dx, dz)
            tooth = math.cos(math.atan2(dz, dx) * teeth) > 0.1
            if d > r + (3 if tooth else 0) or d < hole:
                continue
            c = shade(steel, 1.12) if d > r + 0.5 else shade(steel, 0.6) if d > r - 1.2 else steel
            for y in range(4, 7):
                put(m, x, y, z, c)
            if d < hole + 1.6:
                put(m, x, 7, z, shade(steel, 1.2))                  # hub boss
    gear(m, 22, 13, 0, 1, 3.6, 6, (184, 172, 140), hole=1.6)
    top_light(m, 1.08)
    return m


def electronic_scrap():
    """A cracked green circuit board with chips, a capacitor and a wire stub, and a
    loose second board fragment."""
    m = Model(30, 24, 8)
    rng = random.Random(131)
    pcb, trace = (40, 112, 56), (190, 170, 80)
    for x in range(2, 24):                                         # main board, a corner snapped off
        for y in range(3, 19):
            if x + (18 - y) > 36:
                continue
            put(m, x, y, 0, pcb)
            put(m, x, y, 1, trace if (x * 3 + y) % 7 == 0 else shade(pcb, 0.95 + 0.1 * rng.random()))
    m.box(5, 6, 2, 10, 10, 3, (24, 24, 26))                        # chips
    m.box(13, 5, 2, 16, 8, 2, (24, 24, 26))
    for x in range(5, 11, 2):
        put(m, x, 5, 2, (200, 200, 200))                           # pins
        put(m, x, 11, 2, (200, 200, 200))
    cylinder(m, 18.5, 13.5, 2.2, 2, 6, lambda x, y, z, e: (40, 60, 150) if z < 6 else (180, 180, 186))  # capacitor
    m.box(7, 13, 2, 8, 14, 3, (200, 120, 40))                      # resistors
    m.box(11, 14, 2, 12, 15, 3, (200, 120, 40))
    for k in range(7):                                             # wire stub
        put(m, 23 + k // 2, 16 + k // 3, 2, (190, 40, 34))
    for x in range(18, 28):                                        # a loose fragment
        for y in range(19, 24):
            if x - 18 < (y - 19) * 2 + 3:
                put(m, x, y, 0, shade(pcb, 0.85))
    top_light(m)
    return m


def fiber_scrap():
    """A tangled handful of stems, leaves and plant fibre."""
    m = Model(32, 22, 8)
    rng = random.Random(141)
    greens = [(70, 112, 48), (96, 128, 56), (120, 104, 60), (88, 72, 44)]
    for _ in range(26):                                            # strands
        x, y, z = rng.uniform(4, 28), rng.uniform(4, 18), rng.uniform(0, 4)
        a = rng.uniform(0, math.pi)
        c = rng.choice(greens)
        for k in range(rng.randint(8, 16)):
            put(m, int(x), int(y), int(z), shade(c, 0.9 + 0.2 * rng.random()))
            x += math.cos(a); y += math.sin(a) * 0.6; z += rng.uniform(-0.3, 0.35)
            a += rng.uniform(-0.35, 0.35)
            z = max(0, min(m.h - 1, z))
    for _ in range(6):                                             # leaves
        cx, cy = rng.randint(5, 26), rng.randint(4, 17)
        for dx in range(-2, 3):
            for dy in range(-1, 2):
                if abs(dx) + abs(dy) * 2 <= 3:
                    put(m, cx + dx, cy + dy, rng.randint(1, 4), (82, 134, 52))
    top_light(m)
    return m


def plastic_scrap():
    """Broken plastic: a curved beige casing shard, a white piece, a blue cap and a
    red chunk."""
    m = Model(30, 24, 9)
    rng = random.Random(151)
    beige = (206, 196, 168)
    for x in range(2, 20):                                         # curved casing shard
        for y in range(3, 14):
            if (x - 2) + (y - 3) * 0.6 > 20:
                continue
            z = int(3 * math.sin((y - 3) / 10.0 * math.pi))
            put(m, x, y, z, shade(beige, 0.92 + 0.12 * rng.random()))
            put(m, x, y, z + 1, beige)
    for x in range(14, 27):                                        # white flat piece
        for y in range(13, 21):
            if (x - 14) * 0.7 + (20 - y) < 9:
                put(m, x, y, 0, (232, 232, 228))
    cylinder(m, 7, 18, 3.2, 0, 3, lambda x, y, z, e: (40, 90, 200) if e or z == 3 else (30, 70, 160))  # cap
    m.box(22, 4, 0, 26, 8, 2, (196, 46, 40))                       # red chunk
    m.box(23, 5, 3, 25, 7, 3, (210, 60, 52))
    top_light(m)
    return m


def broken_glass():
    """A scatter of jagged pale glass shards."""
    m = Model(30, 24, 5)
    rng = random.Random(161)
    tints = [(176, 214, 220), (150, 196, 206), (200, 230, 234), (130, 176, 190)]
    for _ in range(11):
        cx, cy = rng.uniform(6, 24), rng.uniform(6, 18)
        size = rng.uniform(4.0, 7.0)
        pts = [(cx + size * math.cos(a), cy + size * math.sin(a))
               for a in sorted(rng.uniform(0, 2 * math.pi) for _ in range(3))]
        c = rng.choice(tints)
        z = rng.randint(0, 2)
        for x in range(int(cx - size) - 1, int(cx + size) + 2):
            for y in range(int(cy - size) - 1, int(cy + size) + 2):
                px, py = x + 0.5, y + 0.5
                signs = []
                for i in range(3):
                    (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % 3]
                    signs.append((x2 - x1) * (py - y1) - (y2 - y1) * (px - x1) >= 0)
                if all(signs) or not any(signs):
                    edge = rng.random() < 0.3
                    put(m, x, y, z, (236, 248, 250) if edge else c)   # glints along the edges
    top_light(m, 1.04)
    return m


# --------------------------------------------------------------------------
# Icons: an orthographic ray cast of the model
# --------------------------------------------------------------------------

def render_icon(m, path):
    cy_, sy_ = math.cos(VIEW_YAW), math.sin(VIEW_YAW)
    cp, sp = math.cos(VIEW_PITCH), math.sin(VIEW_PITCH)
    fwd = (-sy_ * cp, -cy_ * cp, -sp)               # from the camera into the scene
    right = (cy_, -sy_, 0.0)
    up = (-sy_ * sp, -cy_ * sp, cp)
    corners = [(x, y, z) for x in (0, m.w) for y in (0, m.d) for z in (0, m.h)]
    us = [sum(a * b for a, b in zip(c, right)) for c in corners]
    vs = [sum(a * b for a, b in zip(c, up)) for c in corners]
    span = max(max(us) - min(us), max(vs) - min(vs))
    n = ICON_SIZE * ICON_SS
    scale = span / (n - 2 * ICON_SS)                # model units per supersample
    u0 = (max(us) + min(us)) / 2 - scale * n / 2
    v0 = (max(vs) + min(vs)) / 2 + scale * n / 2
    centre = (m.w / 2, m.d / 2, m.h / 2)
    far = m.w + m.d + m.h
    light = {0: 0.72, 1: 0.88, 2: 1.0}               # entered through an x / y / z face
    big = [[None] * n for _ in range(n)]
    for j in range(n):
        for i in range(n):
            u = u0 + (i + 0.5) * scale
            v = v0 - (j + 0.5) * scale
            o = [u * right[k] + v * up[k] - far * fwd[k] for k in range(3)]
            big[j][i] = cast(m, o, fwd, light)
    px = []
    for j in range(ICON_SIZE):
        row = []
        for i in range(ICON_SIZE):
            cs = [big[j * ICON_SS + b][i * ICON_SS + a] for b in range(ICON_SS) for a in range(ICON_SS)]
            hit = [c for c in cs if c]
            if not hit:
                row.append((0, 0, 0, 0))
                continue
            rgb = tuple(sum(c[k] for c in hit) // len(hit) for k in range(3))
            row.append(rgb + (255 * len(hit) // len(cs),))
        px.append(row)
    write_png(path, px)


def cast(m, o, d, light):
    """First voxel along the ray o + t d (Amanatides-Woo), shaded by the face it enters."""
    t0, t1 = 0.0, float("inf")
    for k, size in enumerate((m.w, m.d, m.h)):      # clip to the model's box
        if abs(d[k]) < 1e-9:
            if not 0 <= o[k] <= size:
                return None
            continue
        a, b = (0 - o[k]) / d[k], (size - o[k]) / d[k]
        t0, t1 = max(t0, min(a, b)), min(t1, max(a, b))
    if t0 >= t1:
        return None
    t = t0 + 1e-6
    p = [o[k] + d[k] * t for k in range(3)]
    cell = [min(int(math.floor(p[k])), s - 1) for k, s in enumerate((m.w, m.d, m.h))]
    step = [1 if d[k] > 0 else -1 for k in range(3)]
    tmax, tdelta = [], []
    for k in range(3):
        if abs(d[k]) < 1e-9:
            tmax.append(float("inf"))
            tdelta.append(float("inf"))
        else:
            edge = cell[k] + (1 if d[k] > 0 else 0)
            tmax.append(t + (edge - p[k]) / d[k])
            tdelta.append(abs(1 / d[k]))
    # the face the ray came in through: the axis whose entry plane is latest
    entries = []
    for k, size in enumerate((m.w, m.d, m.h)):
        if abs(d[k]) > 1e-9:
            entries.append((min((0 - o[k]) / d[k], (size - o[k]) / d[k]), k))
    axis = max(entries)[1]
    sizes = (m.w, m.d, m.h)
    while all(0 <= cell[k] < sizes[k] for k in range(3)):
        c = m.v.get(tuple(cell))
        if c:
            return shade(c, light[axis])
        axis = min(range(3), key=lambda k: tmax[k])
        cell[axis] += step[axis]
        tmax[axis] += tdelta[axis]
    return None


def write_png(path, px):
    h, w = len(px), len(px[0])
    raw = b"".join(b"\0" + bytes(v for p in row for v in p) for row in px)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


# sprite prefix -> model builder ('SVCI', the crafting table kit, is the placed table's
# model at half size: icon from make_voxels' crafting_table_model)
PICKUPS = [
    ("SVSC", scrap_metal), ("SVCL", cloth), ("SVCH", chemicals), ("SVWD", wood_planks),
    ("SVWR", wiring), ("SVSP", switch_part), ("SVFD", canned_food), ("SVDW", dirty_water),
    ("SVCW", clean_water), ("SVBD", bandage), ("SVMK", medkit), ("SVBK", barricade_kit),
    ("SVRM", raw_meat), ("SVEC", electronic_scrap), ("SVFB", fiber_scrap),
    ("SVPT", plastic_scrap), ("SVGL", broken_glass),
    ("SVCO", metal_cogs), ("SVKM", cooked_meat),
]


def main():
    import sys
    only = {a.upper() for a in sys.argv[1:]}
    for pfx, build in PICKUPS:
        if only and pfx not in only:
            continue
        m = build()
        m.save(pfx.lower() + "a")
        render_icon(m, os.path.join(ICONS, pfx + "ICON.png"))
    if not only or "SVCI" in only:
        from make_voxels import crafting_table_model, CT_D
        table = crafting_table_model()
        table.d = CT_D
        render_icon(table, os.path.join(ICONS, "SVCIICON.png"))
    print("icons in graphics/icons/")


if __name__ == "__main__":
    main()
