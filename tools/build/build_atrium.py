"""Build maps/ATRIUM.wad (UDMF): floor 3, the research atrium behind the facility's great glazed slope.

Run:  python tools/build/build_atrium.py [--plan FILE.png]      (--plan needs Pillow: ComfyUI's Python)

The way in is OFFICE's stairwell (behind its key reader's door): the door at its top (SurvTravelDoor) loads this map at
player start 1, in front of a door in the hall's west wall (STAIR_DOOR) that loads OFFICE again. Once the arrival cutscene has played,
the elevator comes here too (floor 3, the ground floor: player start 0 stands in its car). The storeys above have elevator doors of
their own, all broken. Storey 2 (floor 5) is the security offices. One giant hall: its whole south side
is the glazed roof slope CANYON shows from outside (the same bands of glass and concrete and the two big ribs,
SurvAtriumGlazing), leaning in over the hall from the ground to the ceiling 1280 up. Three storeys of galleries run round it
(LEVELS), their edges sweeping curves with thick smooth white fascias and glass on top, joined by curved flights of stairs
that hang in the hall and a bridge across it. Off the
galleries and the ground floor open laboratories and offices behind glass fronts; more stations stand in the open on the
hall's floor. Outside the glass is OFFICE's 3D skybox of the canyon, seen from higher up. What stands in it all:
build_atrium_things.py.

Geometry. Every storey is made of solid 3D floors (Sector_Set3DFloor) in one plan. The plan is a stack of shapes
(polygons) painted in order over each other: each says what it does to the column of blocks at a point (Column). All the
shapes' edges are cut against each other (arrange), every piece of the plan that comes out is one label (its base and its
blocks), pieces with the same label are one sector, and lines between equal labels go. Each different block is one control
sector with its own tag; a sector carries the tags of its blocks (id + moreids).

Navigation: the mesh generator knows only a sector's own floor, so a build also writes tools/navmesh/ATRIUM.boxes.json: the
blocks as boxes on 8-unit cells, which tools/navmesh/build_navmesh.js takes in place of the map's floors. Rerun it after this.

Once ATRIUM is edited in Ultimate Doom Builder, stop running this script.
"""
import json
import math
import os
import struct
import sys
from collections import defaultdict, namedtuple
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
import build_office as office  # noqa: E402

ROOT = toolpaths.ROOT
MAP_NAME = "ATRIUM"
OUT = os.path.join(ROOT, "maps", MAP_NAME + ".wad")
BOXES = os.path.join(ROOT, "tools", "navmesh", MAP_NAME + ".boxes.json")
WORKERS = 8

# --- the hall -----------------------------------------------------------------
HW = 1280                               # half its width, wall to wall
STOREY, SLAB = 256, 32                  # floor to floor, and the floors' thickness
TOP = 1280                              # the flat ceiling north of the slope
RUN, RISE, SILL = 1024, 1248, 32        # the glazed slope: from SILL up at y 0 to TOP at y RUN (props_exact GLAZE_RUN / _RISE)
SLOPE_LEN = math.hypot(RUN, RISE)
BANDS = ((0.06, 0.26), (0.31, 0.51), (0.56, 0.76), (0.81, 0.95))        # props_exact GLAZE_BANDS
BAY = 256
SIDE = 960                              # the rooms along the side walls lie beyond |x| SIDE
FRONT = 1472                            # the rooms along the north wall lie beyond it
NORTH = 1792
WALL = 8                                # room fronts and partitions
LOBBY_HW = 256                          # the elevator hall, in the middle of the ground floor's north rooms
ROOM_TOP = 992                          # the top storey's rooms have a real ceiling; its roof goes up to the hall's
S = (240, 448, 656, 832)                # storey k's rooms begin at this y
SOUTH = (0, S[0], S[1], S[2])           # storey k's floor begins here: the roofs of the rooms below are open terraces
LEVELS = (1, 2, 3)

# the galleries' edges round the hall, by storey: half width, north end, corner radius, how far the middle swells out
EDGE = {1: (776, 1304, 420, 0), 2: (736, 1240, 300, 96), 3: (800, 1336, 520, 0)}
PARAPET, PARAPET_UP, GLASS_UP, RAIL = 8, 30, 44, 2      # width; white fascia, then glass, then a steel rail over the floor
FASCIA_DOWN = 16                        # ... and under the slab
# white columns, floor to roof
COLUMN_R = 20
COLUMNS = [(s * 844, y) for s in (-1, 1) for y in (300, 560, 820, 1080, 1384)] + [(s * x, 1384) for s in (-1, 1) for x in (300, 600)]

# curved stairs: centre, first / last angle (degrees), storey they start from. 16 steps of 16
STEPS, STEP = 16, 16
R_IN, R_OUT = 254, 350
CURVED = {"west low": ((-356, 884), 190, 100, 0), "west high": ((-356, 884), 190, 100, 2), "east": ((356, 884), -10, 80, 1)}
LANDING = 18                            # degrees of landing at either end
# the straight flight up the east side: x range, first step's y, run, storey
STRAIGHT = (672, 768, 250, 22, 0)
STRAIGHT_LANDING = 78
# the bridge across the hall on storey 2: an arc bowing north, its ends' and its middle's y, half its width
BRIDGE_LEVEL, BRIDGE_END, BRIDGE_MID, BRIDGE_HW = 2, 596, 760, 56

# partitions between the rooms (y along the sides, x along the north), by storey
PART_W = {0: (640, 1056), 1: (944,), 2: (1056,), 3: ()}
PART_E = {0: (640, 1056), 1: (992,), 2: (1056,), 3: ()}
PART_N = {0: (-LOBBY_HW, LOBBY_HW), 1: (-384, 384), 2: (-512, 512), 3: (-320, 320)}
DOOR_W, DOOR_H, GLASS_H = 80, 120, 160
# storey 2's rooms (the security offices) are locked: a glass SurvSwingDoor in each doorway, KEYDOOR_W x KEYDOOR_H (its leaf's
# size) under a pane of glass, and beside it (on the right from outside) a stretch of wall READER_W wide for its SurvKeyReader
KEYDOOR_W, KEYDOOR_H, READER_W = 64, 96, 24
KERB = 20                               # solid foot of the glass fronts
# the ground floor's east rooms have solid fronts, each with a round vault door (SurvVaultDoor) in the middle: its square opening,
# VAULT_W wide and VAULT_H high (props_exact.py: the hole once shrunk, 46 either side, up to 106), the frame's round hole
# over it; their south end (room 0's, over the terrace) is solid too
VAULT_ROOMS = {("e", 0, 0), ("e", 0, 1), ("e", 0, 2)}
VAULT_W, VAULT_H = 96, 108

DAIS = (0, 700, 150, 16)                # the round platform in the middle of the hall: x, y, radius, height
POOLS = [(-330, 250, 70), (330, 250, 70)]     # round planters by the glass (x, y, r)

# the door to OFFICE's stairwell, in a recess in the hall's west wall on the ground floor: y range, depth; using it loads OFFICE
# at its player start 1 (on the stairwell's top landing)
STAIR_DOOR, STAIR_DOOR_D = (140, 204), 16
OFFICE_LEVELNUM, STAIR_START = 103, 1

# elevators, in the elevator hall's north wall: west x of each 64-wide alcove -> its door's look (SurvElevatorDoor arg0)
ELEV = {-240: 1, -112: 0, 16: 2, 144: 0}
ELEV_CAR = -112
ELEV_CAR_ID = 7
# ... the alcoves are there on every storey (one sector each up to SHAFT_TOP, a solid block between one storey's, ELEV_H high,
# and the next); the car is the ground floor's only: upstairs every door is broken (build_atrium_things BROKEN_DOORS)
ELEV_H = 112
SHAFT_TOP = STOREY * 3 + ELEV_H

WHITE, FASCIA, CEIL, FLOOR, LAB, METAL, GLASS, CONCRETE, CARPET = ("SVATWAL", "SVATFAS", "SVATCEI", "SVATFLR", "SVATLAB", "SVATMET",
                                                                    "SVATGLS", "SVATCON", "SVOFCAR")

# a solid block of the plan: z range, top / side / bottom texture, the light under it (0: it doesn't touch the light),
# how much of that light is the sky's (user_skylit) and what is left without power (user_daylight), alpha (glass),
# its sloped bottom and top planes (a, b, c, d), or () for flat ones
Block = namedtuple("Block", "z0 z1 top side bottom light sky day alpha low high")


def block(z0, z1, side=FASCIA, top=None, bottom=None, light=0, sky=0, day=0, alpha=255, low=(), high=()):
    return Block(z0, z1, top or side, side, bottom or side, light, sky, day, alpha, low, high)


# --- polygons -----------------------------------------------------------------
def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def arc(c, r, a0, a1, step=7.5):
    n = max(1, round(abs(a1 - a0) / step))
    return [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def circle(x, y, r, n=12):
    return [(x + r * math.cos(2 * math.pi * (i + 0.5) / n), y + r * math.sin(2 * math.pi * (i + 0.5) / n)) for i in range(n)]


def band(c, r0, r1, a0, a1, step=7.5):
    """A piece of a ring."""
    return arc(c, r0, a0, a1, step) + arc(c, r1, a1, a0, step)


def void(level, grow=0):
    """The opening of the hall through storey `level`, open to the south; grow: that much wider."""
    a, n, r, swell = EDGE[level]
    a, n, r = a + grow, n + grow, r + grow
    c = (a - r, n - r)
    pts = [(-a, -64), (a, -64)] + arc(c, r, 0, 90)
    if swell:                                              # the gallery's middle swells out into the hall
        w = 260
        for i in range(1, 16):
            x = w - 2 * w * i / 16
            pts.append((x, n - swell * 0.5 * (1 + math.cos(math.pi * x / w))))
    return pts + arc((-c[0], c[1]), r, 90, 180)


def inside(p, poly):
    x, y = p
    hit = False
    x0, y0 = poly[-1]
    for x1, y1 in poly:
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
        x0, y0 = x1, y1
    return hit


# --- the plan -----------------------------------------------------------------
class Column:
    """What stands at one point of the plan: its base (a key of BASES, None = solid rock) and the blocks over it."""

    def __init__(self):
        self.base, self.blocks = None, set()

    def label(self):
        return None if self.base is None else (self.base, tuple(sorted(self.blocks)))


SHAPES = []                             # (polygon, its box, what it does to a Column)
STOREYS = []                            # (outlines, function(column, point)): run after the shapes, in order


def shape(poly, does):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    SHAPES.append((poly, (min(xs), max(xs), min(ys), max(ys)), does))


def based(name):
    def do(c):
        c.base = name
    return do


def adds(*blocks):
    return lambda c: c.blocks.update(blocks)


def at(k):
    return STOREY * k


def slab(k, top=FLOOR, room=False):
    """Storey k's floor: the ceiling and the light of the storey under it."""
    return block(at(k) - SLAB, at(k), FASCIA, top=top, bottom=CEIL, light=172 if room else 186, sky=8 if room else 34, day=45 if room else 75)


def tilted(x, y, z, gx, gy, up):
    """The plane through (x, y, z) rising gx, gy per unit, its normal pointing up (a sector's floor) or down (its ceiling)."""
    s = math.sqrt(gx * gx + gy * gy + 1) * (1 if up else -1)
    a, b, c = -gx / s, -gy / s, 1 / s
    return tuple(round(v, 9) for v in (a, b, c, -(a * x + b * y + c * z)))


# name -> floor, ceiling (None: the glazed slope, under the sky), floor texture, ceiling texture, light, walls, walls over lower
# ceilings, sky share, daylight, nospawn
BASES = {
    "sun": (0, None, FLOOR, "F_SKY1", 218, CONCRETE, CONCRETE, 0, 0, False),
    "sill": (32, None, CONCRETE, "F_SKY1", 200, CONCRETE, CONCRETE, 0, 0, True),
    "bed": (18, None, "SVPKBASE", "F_SKY1", 196, CONCRETE, CONCRETE, 0, 0, True),       # planters by the glass
    "dais": (DAIS[3], None, LAB, "F_SKY1", 220, METAL, CONCRETE, 0, 0, False),
    "hall1": (0, TOP, FLOOR, CEIL, 208, WHITE, CONCRETE, 80, 100, False),                 # north of the slope: less and less sky
    "hall2": (0, TOP, FLOOR, CEIL, 200, WHITE, CONCRETE, 64, 90, False),
    "hall3": (0, TOP, FLOOR, CEIL, 194, WHITE, CONCRETE, 50, 80, False),
    "sunroom": (0, None, LAB, "F_SKY1", 210, WHITE, CONCRETE, 0, 0, False),               # the side rooms: under the slope ...
    "room": (0, ROOM_TOP, LAB, CEIL, 172, WHITE, WHITE, 8, 45, False),                    # ... and under a ceiling of their own
    "office": (0, ROOM_TOP, CARPET, CEIL, 172, WHITE, WHITE, 8, 45, False),
    "lobby": (0, ROOM_TOP, FLOOR, CEIL, 172, WHITE, WHITE, 8, 45, False),
    "alcove": (0, SHAFT_TOP, FLOOR, CEIL, 140, "SVTRIM", "SVTRIM", 0, 30, True),
    "car": (0, ELEV_H, "SVELFLR", "SVELCEI", 144, "SVELCAR", "SVELCAR", 0, 0, True),
    "stairdoor": (0, 96, "SVPKBASE", CEIL, 140, "SVPKWHT", "SVPKWHT", 0, 20, True),     # the recess of the door to OFFICE's stairwell
}


def front(k, kind):
    """A room's front at storey k: a 'door' opening, the elevator hall's 'wide' one, 'glass', a 'post' (mullion) or a 'wall'."""
    z, top = at(k), at(k) + STOREY - SLAB
    if kind == "door":
        return adds(block(z + DOOR_H, top, FASCIA))
    if kind == "keydoor":
        return adds(block(z + KEYDOOR_H, z + KEYDOOR_H + 4, METAL), block(z + KEYDOOR_H + 4, z + GLASS_H, GLASS, alpha=70), block(z + GLASS_H, top, FASCIA))
    if kind == "wide":
        return adds(block(z + GLASS_H, top, FASCIA))
    if kind == "vault":
        return adds(block(z + VAULT_H, top, WHITE))
    if kind == "glass":
        return adds(block(z, z + KERB, FASCIA), block(z + KERB, z + GLASS_H, GLASS, alpha=70), block(z + GLASS_H, top, FASCIA))
    return adds(block(z, top, METAL if kind == "post" else WHITE))


def runs(lo, hi, doors, reader=0):
    """The pieces of a glass front from lo to hi: (from, to, kind). reader: locked doorways, each one's key reader on its
    upper (1) or lower (-1) side."""
    half = (KEYDOOR_W if reader else DOOR_W) / 2
    before, after = READER_W if reader < 0 else 0, READER_W if reader > 0 else 0
    out, x = [], lo
    for d in sorted(doors) + [None]:
        end = hi if d is None else d - half - before
        n = max(1, round((end - x) / 104))
        for i in range(n):
            a, b = x + (end - x) * i / n, x + (end - x) * (i + 1) / n
            out += [(a, a + 4, "post"), (a + 4, b if i < n - 1 else b - 4, "glass")]
        out.append((end - 4, end, "post"))
        if d is not None:
            out.append((d - half, d + half, "keydoor" if reader else "door"))
            x = d + half + after
            out += [(a, b, "wall") for a, b in ((end, d - half), (d + half, x)) if b > a]
    return out


Room = namedtuple("Room", "side k i x0 x1 y0 y1 doors")
CARPET_ROOMS = {("n", 0, 0), ("w", 1, 1), ("n", 1, 1), ("n", 3, 1)}       # offices: carpet, not vinyl
SECURITY_LEVEL = 2                      # storey 2 (the elevator's floor 5): the security offices, carpeted all through
CARPET_ROOMS |= {(side, SECURITY_LEVEL, i) for side, n in (("w", 2), ("e", 2), ("n", 3)) for i in range(n)}
LOBBY = ("n", 0, 1)


def reader_side(r):
    """Which side of a room's doorways its key readers hang on (runs' reader): the right seen from outside; 0: not locked."""
    return 0 if r.k != SECURITY_LEVEL else -1 if r.side == "e" else 1


def _rooms():
    """Every room; doors: the middles of its doorways along its front (y on the sides, x along the north)."""
    out = []
    for side, parts in (("w", PART_W), ("e", PART_E)):
        for k in range(4):
            edges = [S[k], *parts[k], FRONT - WALL]
            for i, (a, b) in enumerate(zip(edges, edges[1:])):
                x = (-HW, -SIDE) if side == "w" else (SIDE, HW)
                mid = (a + b) / 2 + (48 if side == "w" else -48)
                doors = ((a + b) / 2,) if (side, k, i) in VAULT_ROOMS else (mid,) if b - a < 560 else (a + 150, b - 150)
                out.append(Room(side, k, i, *x, a, b, doors))
    for k in range(4):
        edges = [-SIDE, *PART_N[k], SIDE]
        for i, (a, b) in enumerate(zip(edges, edges[1:])):
            mid = (a + b) / 2
            out.append(Room("n", k, i, a, b, FRONT, NORTH, (mid,) if b - a < 620 else (mid - 180, mid + 180)))
    return out


ROOMS = _rooms()


def edge_pieces(k):
    """What hangs off storey k's gallery: the bridge and the stairs' landings, each (outline, its outline inset by the
    parapet): where one lies inside another there is no parapet between them."""
    pieces = []
    if k == BRIDGE_LEVEL:
        a = EDGE[k][0]
        sag = BRIDGE_MID - BRIDGE_END
        r = (a * a + sag * sag) / (2 * sag)
        c = (0, BRIDGE_MID - r)
        t = math.degrees(math.asin((a + 24) / r))
        pieces.append((band(c, r - BRIDGE_HW, r + BRIDGE_HW, 90 + t, 90 - t, 3), band(c, r - BRIDGE_HW + PARAPET, r + BRIDGE_HW - PARAPET, 90 + t, 90 - t, 3)))
    for c, a0, a1, first in CURVED.values():
        d = 1 if a1 > a0 else -1
        for level, a, way in ((first, a0, -d), (first + 1, a1, d)):          # the landings: on from the flight's end ...
            if level != k or level == 0:
                continue
            b = a + way * LANDING
            e = math.degrees(PARAPET / R_OUT)
            pieces.append((band(c, R_IN - PARAPET, R_OUT + PARAPET, a, b), band(c, R_IN, R_OUT, a - way * 4, b - way * e)))
            m = math.radians(b - way * LANDING / 2)                           # ... and from its middle straight across to the gallery
            u = (math.cos(m), math.sin(m))
            u = (round(u[0]), 0) if abs(u[0]) > abs(u[1]) else (0, round(u[1]))
            v = (-u[1], u[0])
            r = R_OUT - (4 if min(abs(math.cos(m)), abs(math.sin(m))) < 0.05 else 30)       # from inside the landing's parapet
            mid = (c[0] + r * math.cos(m), c[1] + r * math.sin(m))

            def across(w, far=170):
                return [(mid[0] + v[0] * p + u[0] * q, mid[1] + v[1] * p + u[1] * q) for p, q in ((w, 0), (w, far), (-w, far), (-w, 0))]
            pieces.append((across(44 + PARAPET), across(44)))
    x0, x1, y, run, first = STRAIGHT
    if k == first + 1:
        y += run * STEPS
        pieces.append((rect(x0 - PARAPET, x1 + 40, y, y + STRAIGHT_LANDING), rect(x0, x1 + 40, y - 4, y + STRAIGHT_LANDING - PARAPET)))
    return pieces


def on_flight(p, z):
    """Is p on a curved flight (its parapets included) whose steps there are within three of z? No gallery or landing parapet
    goes there: the flight's own parapets do (one ran across the east flight's first steps)."""
    for c, a0, a1, first in CURVED.values():
        r = math.dist(p, c)
        if not R_IN - PARAPET <= r <= R_OUT + PARAPET:
            continue
        a = math.degrees(math.atan2(p[1] - c[1], p[0] - c[0]))
        t = ((a - a0 + 180) % 360 - 180) / (a1 - a0)
        if 0 <= t <= 1 and abs(at(first) + STEP * min(STEPS, int(t * STEPS) + 1) - z) <= 3 * STEP:
            return True
    return False


def storey(k):
    """Storey k's floor: the galleries, terraces, landings and bridge with their parapets."""
    z, y0 = at(k), SOUTH[k]
    floor = slab(k)
    fence = (block(z - SLAB - FASCIA_DOWN, z + PARAPET_UP, FASCIA, light=floor.light, sky=floor.sky, day=floor.day),
             block(z + PARAPET_UP, z + GLASS_UP, GLASS, alpha=80), block(z + GLASS_UP, z + GLASS_UP + RAIL, METAL))
    extra = edge_pieces(k)
    hole, wider = void(k), void(k, PARAPET)
    whole = rect(-HW, HW, y0, FRONT)
    inner = rect(-HW, HW, y0 + PARAPET, FRONT + 8)

    def do(c, p):
        gallery = inside(p, whole) and not inside(p, hole)
        on = [e for e in extra if inside(p, e[0])]
        if not gallery and not on:
            return
        if (gallery and inside(p, inner) and not inside(p, wider)) or any(inside(p, e[1]) for e in on):
            c.blocks.add(floor)
        elif not on_flight(p, z):
            c.blocks.update(fence)
    STOREYS.append(([whole, inner, hole, wider] + [q for e in extra for q in e], do))


def curved_stairs(c, a0, a1, first):
    """A flight round c: wedges for steps, a smooth sloping soffit, a solid white parapet either side."""
    z0 = at(first)
    d = (a1 - a0) / STEPS
    turn = 1 if d > 0 else -1
    look = dict(light=184, sky=40, day=80)
    for i in range(STEPS):
        a, b = a0 + d * i, a0 + d * (i + 1)
        m = math.radians((a + b) / 2)
        z, top = z0 + STEP * (i + 0.5), z0 + STEP * (i + 1)                   # the flight's middle height over this step; its tread

        def plane(r, dz, up):
            g = STEP / (abs(math.radians(d)) * r) * turn                      # rise per unit along the way round
            return tilted(c[0] + r * math.cos(m), c[1] + r * math.sin(m), z + dz, -math.sin(m) * g, math.cos(m) * g, up)
        solid = first == 0 and top <= 48                                      # the first steps stand on the floor
        shape(band(c, R_IN, R_OUT, a, b, abs(d)),
              adds(block(z0 if solid else top - 38, top, FASCIA, top=FLOOR, low=() if solid else plane((R_IN + R_OUT) / 2, -30, True), **look)))
        solid = first == 0 and top <= 64
        for r0, r1 in ((R_IN - PARAPET, R_IN), (R_OUT, R_OUT + PARAPET)):
            r = (r0 + r1) / 2
            shape(band(c, r0, r1, a, b, abs(d)),
                  adds(block(z0 if solid else top - 54, top + 30, FASCIA, low=() if solid else plane(r, -46, True), high=plane(r, 38, False), **look)))


def straight_stairs(x0, x1, y, run, first):
    z0 = at(first)
    look = dict(light=184, sky=40, day=80)
    for i in range(STEPS):
        y0, y1, top = y + run * i, y + run * (i + 1), z0 + STEP * (i + 1)

        def plane(dz, up):
            return tilted(0, (y0 + y1) / 2, z0 + STEP * (i + 0.5) + dz, 0, STEP / run, up)
        solid = first == 0 and top <= 48
        shape(rect(x0, x1, y0, y1), adds(block(z0 if solid else top - 38, top, FASCIA, top=FLOOR, low=() if solid else plane(-30, True), **look)))
        solid = first == 0 and top <= 64
        for a, b in ((x0 - PARAPET, x0), (x1, x1 + PARAPET)):
            shape(rect(a, b, y0, y1), adds(block(z0 if solid else top - 54, top + 30, FASCIA, low=() if solid else plane(-46, True), high=plane(38, False), **look)))


def plan():
    # the bases
    shape(rect(-HW, HW, 0, RUN), based("sun"))
    for name, y0, y1 in (("hall1", RUN, 1168), ("hall2", 1168, 1312), ("hall3", 1312, FRONT)):
        shape(rect(-HW, HW, y0, y1), based(name))
    shape(rect(-HW, HW, 0, 24), based("sill"))
    shape(circle(*DAIS[:3], 32), based("dais"))
    for x, y, r in POOLS:
        shape(circle(x, y, r, 20), based("bed"))
    for s in (-1, 1):
        lo, hi = sorted((s * (SIDE + 16), s * (HW - 16)))
        shape(rect(lo, hi, 56, 120), based("bed"))
        lo, hi = sorted((s * SIDE, s * HW))
        shape(rect(lo, hi, S[0], S[3]), based("sunroom"))
        shape(rect(lo, hi, S[3], FRONT), based("room"))
    shape(rect(-SIDE, SIDE, FRONT, NORTH), based("room"))
    for r in ROOMS:
        if r.k == 0 and r[:3] in CARPET_ROOMS:
            shape(rect(*r[3:7]), based("office"))
    shape(rect(-LOBBY_HW, LOBBY_HW, FRONT, NORTH), based("lobby"))
    for x in ELEV:
        shape(rect(x, x + 64, NORTH, NORTH + 32), based("alcove"))
    shape(rect(ELEV_CAR, ELEV_CAR + 64, NORTH + 32, NORTH + 96), based("car"))
    for k in LEVELS:                                       # the alcoves: solid from one storey's ceiling to the next one's floor
        for x in ELEV:
            shape(rect(x, x + 64, NORTH, NORTH + 32), adds(block(at(k - 1) + ELEV_H, at(k), WHITE, top=FLOOR, bottom=CEIL)))
    shape(rect(-HW - STAIR_DOOR_D, -HW, *STAIR_DOOR), based("stairdoor"))
    # the storeys: galleries, then the floors of the rooms over others (vinyl or carpet, less light under them)
    for k in LEVELS:
        storey(k)
        for r in ROOMS:
            if r.k != k:
                continue

            def do(c, p, r=r, new=slab(k, CARPET if r[:3] in CARPET_ROOMS else LAB, True), old=slab(k)):
                if r.x0 < p[0] < r.x1 and r.y0 < p[1] < r.y1:
                    c.blocks.discard(old)
                    c.blocks.add(new)
            STOREYS.append(([rect(*r[3:7])], do))
    # the rooms' fronts and partitions
    for r in ROOMS:
        if r.side == "n":
            pieces = [(r.x0, -128, "wall"), (-128, 128, "wide"), (128, r.x1, "wall")] if r[:3] == LOBBY else runs(r.x0, r.x1, r.doors, reader_side(r))
            for a, b, kind in pieces:
                shape(rect(a, b, FRONT, FRONT + WALL), front(r.k, kind))
            if r.i:
                shape(rect(r.x0 - WALL / 2, r.x0 + WALL / 2, FRONT + WALL, NORTH), front(r.k, "wall"))
            continue
        f = (r.x1 - WALL, r.x1) if r.side == "w" else (r.x0, r.x0 + WALL)
        lo, hi = (r.x0, r.x1 - WALL) if r.side == "w" else (r.x0 + WALL, r.x1)
        vault = r[:3] in VAULT_ROOMS
        if vault:                                          # a solid front, the vault door's opening in its middle
            d = r.doors[0]
            pieces = [(r.y0, d - VAULT_W / 2, "wall"), (d - VAULT_W / 2, d + VAULT_W / 2, "vault"), (d + VAULT_W / 2, r.y1, "wall")]
        else:
            pieces = runs(r.y0, r.y1, r.doors, reader_side(r))
        for a, b, kind in pieces:
            shape(rect(*f, a, b), front(r.k, kind))
        if r.i:
            shape(rect(lo, hi, r.y0 - WALL / 2, r.y0 + WALL / 2), front(r.k, "wall"))
        elif vault:
            shape(rect(lo, hi, r.y0, r.y0 + WALL), front(r.k, "wall"))
        else:                                              # the south end looks out over the terrace: glass
            for a, b, kind in runs(lo, hi, ()):
                shape(rect(a, b, r.y0, r.y0 + WALL), front(r.k, kind))
        if r.y1 == FRONT - WALL:                           # the north end: the north rooms begin behind it
            shape(rect(r.x0, r.x1, FRONT - WALL, FRONT), front(r.k, "wall"))
    for args in CURVED.values():
        curved_stairs(*args)
    straight_stairs(*STRAIGHT)
    for x, y in COLUMNS:                                   # solid up to the roof
        shape(circle(x, y, COLUMN_R), based(None))


def column_at(p):
    if not SHAPES:
        plan()
    c = Column()
    for poly, (x0, x1, y0, y1), does in SHAPES:
        if x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and inside(p, poly):
            does(c)
    if c.base is not None and c.base not in ("alcove", "car"):
        for _, do in STOREYS:
            do(c, p)
    return c


def floor_at(x, y):
    """The base floor's height (a thing's UDMF height counts from it)."""
    base = column_at((x + 0.013, y + 0.017)).base
    return BASES[base][0] if base else 0


# --- cutting the plan up ----------------------------------------------------------
SNAP = 256.0                            # vertices lie on a grid of 1/SNAP units


def snap(p):
    return (round(p[0] * SNAP) / SNAP, round(p[1] * SNAP) / SNAP)


def arrange(polys):
    """All the polygons' edges cut against each other -> the set of pieces (a, b), a < b."""
    segs = set()
    for poly in polys:
        q = [snap(p) for p in poly]
        for a, b in zip(q, q[1:] + q[:1]):
            if a != b:
                segs.add((min(a, b), max(a, b)))
    segs = sorted(segs)
    cell = 64
    grid = defaultdict(list)
    for i, (a, b) in enumerate(segs):
        for gx in range(math.floor(min(a[0], b[0]) / cell), math.floor(max(a[0], b[0]) / cell) + 1):
            for gy in range(math.floor(min(a[1], b[1]) / cell), math.floor(max(a[1], b[1]) / cell) + 1):
                grid[gx, gy].append(i)
    cuts, seen, near = defaultdict(set), set(), 0.02
    for ids in grid.values():
        for n, i in enumerate(ids):
            a, b = segs[i]
            for j in ids[n + 1:]:
                if (i, j) in seen:
                    continue
                seen.add((i, j))
                c, d = segs[j]
                if max(a[0], b[0]) < min(c[0], d[0]) - near or max(c[0], d[0]) < min(a[0], b[0]) - near or \
                        max(a[1], b[1]) < min(c[1], d[1]) - near or max(c[1], d[1]) < min(a[1], b[1]) - near:
                    continue
                r, s = (b[0] - a[0], b[1] - a[1]), (d[0] - c[0], d[1] - c[1])
                lr, ls = math.hypot(*r), math.hypot(*s)
                for k, p, o, v, L in ((i, c, a, r, lr), (i, d, a, r, lr), (j, a, c, s, ls), (j, b, c, s, ls)):       # an end on the other
                    t = ((p[0] - o[0]) * v[0] + (p[1] - o[1]) * v[1]) / L
                    if near < t < L - near and abs((p[0] - o[0]) * v[1] - (p[1] - o[1]) * v[0]) / L < near:
                        cuts[k].add(p)
                x = r[0] * s[1] - r[1] * s[0]
                if abs(x) < 1e-9 * lr * ls:
                    continue
                t = ((c[0] - a[0]) * s[1] - (c[1] - a[1]) * s[0]) / x
                u = ((c[0] - a[0]) * r[1] - (c[1] - a[1]) * r[0]) / x
                if near / lr < t < 1 - near / lr and near / ls < u < 1 - near / ls:
                    p = snap((a[0] + t * r[0], a[1] + t * r[1]))
                    cuts[i].add(p)
                    cuts[j].add(p)
    out = set()
    for i, (a, b) in enumerate(segs):
        r = (b[0] - a[0], b[1] - a[1])
        pts = sorted(cuts[i] | {a, b}, key=lambda p: (p[0] - a[0]) * r[0] + (p[1] - a[1]) * r[1])
        for p, q in zip(pts, pts[1:]):
            if p != q:
                out.add((min(p, q), max(p, q)))
    return out


def faces(edges):
    """Each directed edge -> the number of the loop on its left; and the loops (lists of points)."""
    out = defaultdict(list)
    for a, b in edges:
        out[a].append(b)
        out[b].append(a)
    order = {}
    for p, ends in out.items():
        ends.sort(key=lambda q: math.atan2(q[1] - p[1], q[0] - p[0]))
        for i, q in enumerate(ends):
            order[q, p] = ends[i - 1]                      # arriving at p from q: leave by the next one clockwise
    loop_of, loops = {}, []
    for e in list(edges) + [(b, a) for a, b in edges]:
        if e in loop_of:
            continue
        loop = []
        while e not in loop_of:
            loop_of[e] = len(loops)
            loop.append(e[0])
            e = (e[1], order[e])
        loops.append(loop)
    return loop_of, loops


def label_loop(loop):
    """The label left of a loop: asked just inside its longest edge."""
    a, b = max(zip(loop, loop[1:] + loop[:1]), key=lambda e: math.dist(*e))
    L, e = math.dist(a, b), 0.012
    return column_at(((a[0] + b[0]) / 2 - (b[1] - a[1]) / L * e, (a[1] + b[1]) / 2 + (b[0] - a[0]) / L * e)).label()


def label_loops(loops):
    return [label_loop(q) for q in loops]


def cut_up(pool):
    """[(a, b, label on the right, label on the left)]: the map's lines (a -> b), merged where nothing changes."""
    edges = arrange([s[0] for s in SHAPES] + [q for f in STOREYS for q in f[0]])
    loop_of, loops = faces(edges)
    labels, n = [None] * len(loops), WORKERS * 4
    for i, part in enumerate(pool.map(label_loops, [loops[i::n] for i in range(n)], 1)):
        labels[i::n] = part
    kept, ends = {}, defaultdict(set)
    for a, b in edges:
        left, right = labels[loop_of[a, b]], labels[loop_of[b, a]]
        if left != right:
            kept[a, b], kept[b, a] = (right, left), (left, right)
            ends[a].add(b)
            ends[b].add(a)
    for p in sorted(ends):                                 # straight on through a point with only two lines: one line
        if len(ends[p]) != 2:
            continue
        a, b = ends[p]
        if (a, b) in kept or kept[a, p] != kept[p, b]:
            continue
        L = math.dist(a, b)
        if abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) / L > 0.006 or L > 1024:
            continue
        kept[a, b], kept[b, a] = kept[a, p], kept[b, p]
        for e in ((a, p), (p, a), (b, p), (p, b)):
            del kept[e]
        del ends[p]
        ends[a] = ends[a] - {p} | {b}
        ends[b] = ends[b] - {p} | {a}
    return [(a, b, *kept[a, b]) for a, b in sorted(kept) if a < b]


# --- the navigation boxes ---------------------------------------------------------
CELL = 8


def label_row(y):
    return [column_at((x + CELL / 2 + 0.013, y + CELL / 2 + 0.017)).label() for x in range(-HW, HW, CELL)]


def write_boxes(pool):
    """Every solid thing of the plan as boxes [x0, x1, y0, y1, z0, z1] (rock, floors, blocks), equal cells merged."""
    ys = range(0, NORTH, CELL)
    rows = pool.map(label_row, ys, 4)
    out, open_ = [], {}

    def close(key, y0, y1):
        x0, x1, lab = key
        if lab is None:
            spans = [(-32, TOP)]
        else:
            spans = [(-32, BASES[lab[0]][0])] + [(b.z0, b.z1) for b in lab[1]]
        spans.sort()
        joined = [list(spans[0])]
        for lo, hi in spans[1:]:
            if lo <= joined[-1][1]:
                joined[-1][1] = max(hi, joined[-1][1])
            else:
                joined.append([lo, hi])
        out.extend([x0, x1, y0, y1, round(lo), round(hi)] for lo, hi in joined)
    for y, row in zip(ys, rows):
        now, x = set(), 0
        while x < len(row):
            e = x
            while e < len(row) and row[e] == row[x]:
                e += 1
            now.add((-HW + x * CELL, -HW + e * CELL, row[x]))
            x = e
        for key in [q for q in open_ if q not in now]:
            close(key, open_.pop(key), y)
        for key in now:
            open_.setdefault(key, y)
    for key, y0 in open_.items():
        close(key, y0, NORTH)
    with open(BOXES, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"comment": "written by tools/build/build_atrium.py for build_navmesh.js: x0, x1, y0, y1, z0, z1", "boxes": out}, f, separators=(",", ":"))
    return len(out)


# --- writing --------------------------------------------------------------------
def run_on(a, b, h=256):
    """offsetx so that a wall texture runs on across lines along the same axis."""
    if abs(a[1] - b[1]) < 0.01:
        return (a[0] if b[0] > a[0] else -a[0]) % h
    if abs(a[0] - b[0]) < 0.01:
        return (a[1] if b[1] > a[1] else -a[1]) % h
    return 0


def main():
    plan()
    with Pool(WORKERS) as pool:
        lines = cut_up(pool)
        boxes = write_boxes(pool)
    out = ['namespace = "zdoom";', ""]
    vertices, vindex, linedefs, sidedefs = [], {}, [], []

    def vert(p):
        if p not in vindex:
            vindex[p] = len(vertices)
            vertices.append(p)
        return vindex[p]

    labels = sorted({q for l in lines for q in l[2:] if q is not None})
    sector = {q: i for i, q in enumerate(labels)}
    blocks = sorted({b for q in labels for b in q[1]})
    tag = {b: 100 + i for i, b in enumerate(blocks)}
    for a, b, right, left in lines:
        if right is None:
            a, b, right, left = b, a, left, right
        F = BASES[right[0]]
        ld = {"v1": vert(a), "v2": vert(b), "sidefront": len(sidedefs)}
        sd = {"sector": sector[right], "offsetx": int(round(run_on(a, b)))}
        if left is None:
            sd["texturemiddle"] = F[5]
            if any(math.dist(a, c) < COLUMN_R + 1 for c in COLUMNS):
                sd["texturemiddle"] = FASCIA
            ld.update(blocking=True, dontpegbottom=True)    # the walls stand on the floor: one texture a storey
            sidedefs.append(sd)
        else:
            B = BASES[left[0]]

            def face(M, O, side):
                if O[0] > M[0]:
                    side["texturebottom"] = O[5]
                if O[1] is not None and (M[1] is None or O[1] < M[1]):
                    side["texturetop"] = M[6]
                return side
            sidedefs.append(face(F, B, sd))
            ld.update(twosided=True, sideback=len(sidedefs))
            sidedefs.append(face(B, F, {"sector": sector[left], "offsetx": int(round(run_on(b, a)))}))
            if {right[0], left[0]} == {"alcove", "car"}:     # the car's doors: block while shut
                ld.update(id=ELEV_CAR_ID, blocking=True)
        linedefs.append(ld)

    # a control sector per block, far east of the hall
    controls = []
    for i, b in enumerate(blocks):
        x, y = 2048 + 40 * (i % 48), 40 * (i // 48)
        pts = [(x, y), (x, y + 32), (x + 32, y + 32), (x + 32, y)]
        for j in range(4):
            ld = {"v1": vert(pts[j]), "v2": vert(pts[(j + 1) % 4]), "sidefront": len(sidedefs), "blocking": True}
            if j == 0:
                ld.update(special=160, arg0=tag[b], arg1=17 if b.alpha < 255 else 1, arg2=0 if b.light else 1, arg3=b.alpha)
            sd = {"sector": len(labels) + i, "texturemiddle": b.side}
            if b.side == WHITE:                                # its skirting at the bottom of the block
                sd["offsety"] = (256 - (b.z1 - b.z0)) % 256
            sidedefs.append(sd)
            linedefs.append(ld)
        sec = {"heightfloor": b.z0, "heightceiling": b.z1, "texturefloor": b.bottom, "textureceiling": b.top, "lightlevel": b.light or 160, "user_nospawn": 1}
        for key, v in (("user_skylit", b.sky), ("user_daylight", b.day)):
            if v:
                sec[key] = v
        for name, planes in (("floor", b.low), ("ceiling", b.high)):
            sec.update({"%splane_%s" % (name, q): v for q, v in zip("abcd", planes)})
        controls.append(sec)

    sky_sectors, sky_edges = office.sky_room()
    first = len(labels) + len(controls)
    for a, b, right, left, u in sky_edges:
        ld = {"v1": vert(a), "v2": vert(b), "sidefront": len(sidedefs), "dontdraw": True}
        sd = {"sector": first + right}
        if left is None:
            sd["texturemiddle"] = "SVROCKW"
            ld["blocking"] = True
            sidedefs.append(sd)
        else:
            if sky_sectors[left][0] > sky_sectors[right][0]:
                sd.update({"texturebottom": "SVROCKW", "offsetx": int(round(u))})
            sidedefs.append(sd)
            ld.update({"twosided": True, "sideback": len(sidedefs)})
            sidedefs.append({"sector": first + left})
        linedefs.append(ld)

    def put(kind, props):
        out.append(kind)
        out.append("{")
        for k, v in props.items():
            v = ("true" if v else "false") if isinstance(v, bool) else '"%s"' % v if isinstance(v, str) else v
            out.append("  %s = %s;" % (k, v))
        out.append("}")
        out.append("")

    import build_atrium_things
    things = build_atrium_things.build_things(sys.modules[__name__])
    for x, y, ang, typ, arg0, *rest in things:                 # rest: height over the hall's floor 0 or None, arg1, arg2
        props = {"x": round(float(x), 3), "y": round(float(y), 3), "type": typ, "angle": int(round(ang)) % 360, "skill1": True, "skill2": True, "skill3": True,
                 "skill4": True, "skill5": True, "single": True, "coop": True, "dm": True}
        if rest and rest[0] is not None:
            props["height"] = float(rest[0] - (floor_at(x, y) if y > -100 else 0))
        for key, v in zip(("arg0", "arg1", "arg2", "arg3", "arg4"), (arg0, *rest[1:])):
            if v:
                props[key] = v
        put("thing", props)
    for x, y in vertices:
        put("vertex", {"x": round(float(x), 3), "y": round(float(y), 3)})
    for ld in linedefs:
        put("linedef", ld)
    for sd in sidedefs:
        put("sidedef", sd)
    # the glazed slope: a x + b y + c z + d = 0, at unit length (the engine scales a, b, c to it but not d)
    slope = {"ceilingplane_a": 0.0, "ceilingplane_b": RISE / SLOPE_LEN, "ceilingplane_c": -RUN / SLOPE_LEN, "ceilingplane_d": SILL * RUN / SLOPE_LEN}
    for base, own in labels:
        fl, ce, ft, ct, lit, _, _, sky, day, nospawn = BASES[base]
        sec = {"heightfloor": fl, "heightceiling": TOP if ce is None else ce, "texturefloor": ft, "textureceiling": ct, "lightlevel": lit}
        if ce is None:
            sec.update(slope)
        if own:
            sec["id"] = tag[own[0]]
            if len(own) > 1:
                sec["moreids"] = " ".join(str(tag[b]) for b in own[1:])
        for key, v in (("user_skylit", sky), ("user_daylight", day), ("user_nospawn", nospawn), ("user_ownpower", base == "car"),
                       ("user_noseam", any(b.low for b in own))):
            if v:
                sec[key] = int(v)
        put("sector", sec)
    for sec in controls:
        put("sector", sec)
    for fl, ce, tex, lit in sky_sectors:
        put("sector", {"heightfloor": fl, "heightceiling": ce, "texturefloor": tex, "textureceiling": "F_SKY1", "lightlevel": lit, "user_nospawn": 1})

    textmap = "\n".join(out).encode("ascii")
    lumps = [(MAP_NAME, b""), ("TEXTMAP", textmap), ("ENDMAP", b"")]
    data, directory, offset = b"", b"", 12
    for name, content in lumps:
        directory += struct.pack("<ii8s", offset, len(content), name.encode())
        data += content
        offset += len(content)
    with open(OUT, "wb") as f:
        f.write(b"PWAD" + struct.pack("<ii", len(lumps), offset) + data + directory)
    print("wrote %s: %d sectors (%d blocks), %d lines, %d things, %d navigation boxes" % (OUT, first + len(sky_sectors), len(blocks), len(linedefs), len(things), boxes))
    if "--plan" in sys.argv:
        draw_plan(sys.argv[sys.argv.index("--plan") + 1], lines, things)


def draw_plan(path, lines, things):
    """The plan as pictures, one per storey (its things on it), for a look at it."""
    from PIL import Image, ImageDraw
    k = 0.5
    W, H = int((2 * HW + 40) * k), int((NORTH + 140) * k)
    im = Image.new("RGB", (W * 2, H * 2), (24, 24, 28))
    d = ImageDraw.Draw(im)
    for lev in range(4):
        ox, oy = lev % 2 * W, lev // 2 * H
        lo, hi = at(lev), at(lev) + 200

        def solid(lab):
            return lab is None or any(b.z0 < lo + 60 and b.z1 > lo + 8 for b in lab[1])

        def floor(lab):
            return lab is not None and (lev == 0 or any(b.z1 == lo for b in lab[1]))

        def to(p):
            return ox + (p[0] + HW + 20) * k, oy + H - (p[1] + 20) * k
        for a, b, r, l in lines:
            c = (235, 235, 235) if solid(r) != solid(l) else (90, 130, 190) if floor(r) != floor(l) else None
            if c:
                d.line([to(a), to(b)], fill=c)
        for x, y, ang, typ, arg0, *rest in things:
            z = (rest[0] if rest and rest[0] is not None else 0)
            if y > -100 and lo - 10 < z < hi and typ != 20195:
                q = to((x, y))
                e = math.radians(ang)
                d.ellipse([q[0] - 3, q[1] - 3, q[0] + 3, q[1] + 3], outline=(255, 150, 60))
                d.line([q, (q[0] + 7 * math.cos(e), q[1] - 7 * math.sin(e))], fill=(255, 210, 90))
    im.save(path)


if __name__ == "__main__":
    main()
