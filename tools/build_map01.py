"""Build maps/MAP01.wad (UDMF): the canyon approach to the facility.

Run:  python tools/build_map01.py

The player wakes in a wide, roughly circular desert canyon ringed by terraced
cliffs. North of the canyon a huge facility rises in stepped tiers that run off
behind the cliffs on both sides (it seems to go on forever). A tower in the middle
of its front holds the entrance: a blast door, a dark entry hall behind it, and a
walk-over exit line that loads the next map (MAPINFO Next, currently TEST_BED).

Geometry is built from sector polygons (clockwise, y up). Shared edges become
two-sided lines; T-junctions are split automatically. Outdoor sectors share one
high sky ceiling, so the tiers and cliffs read as raised floors against the sky
(Doom's sky hack hides the uppers between them).

Anything with a real (non-sky) ceiling next to the outdoors grows walls up to the
sky, so the entrance keeps the sky ceiling too: the door recess and the hall are
roofed by solid 3D floors (Sector_Set3DFloor) that end at the first tier's roof,
and the door is an actor (SurvBlastDoor, a voxel) that slides up into that roof.
The 3D floors' control sectors sit north of the facility. They, the recess and the
hall are marked user_nospawn so night waves never teleport in there.

Once MAP01 is edited in Ultimate Doom Builder, stop running this script.
"""
import math
import os
import random
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "maps", "MAP01.wad")
MAP_NAME = "MAP01"

SKY_H = 6144                  # shared sky ceiling height of all outdoor sectors (room for the smoke)

# --- canyon ----------------------------------------------------------------
ARENA_R = 1536                # canyon floor radius
RING_R = [1700, 1900, 2140, 2420]     # terraced cliffs: outer radius of each ring
RING_FLOOR = [48, 320, 704, 1216]
RING_NOISE = 56               # how ragged the cliff edges are
SEGMENTS = 72                 # vertices per ring
SAND, SAND_LIGHT = "RROCK09", 232
CLIFF_FLOOR, CLIFF_WALL = "RROCK16", "TANROCK5"

# --- facility ----------------------------------------------------------------
Y0 = 700                      # facade line (canyon is south of it)
HALF_W = 3600                 # facility half width: runs far past the cliffs
TIER_DEPTH = [384, 384, 448, 512, 640, 768]
TIER_FLOOR = [320, 704, 1152, 1664, 2304, 3072]
# Tier fronts: plain concrete, some tiers windowed all the way across (FRONT/SIDE_WINDOW_TIERS).
TIER_PLAIN = ["SVCONP1", "SVCONP2", "SVCONP1", "SVCONP2", "SVCONP1", "SVCONP2"]
TIER_WINDOWS = ["SVCONC1", "SVCONC2", "SVCONC1", "SVCONC2", "SVCONC1", "SVCONC2"]
TIER_FACE = TIER_PLAIN
FRONT_WINDOW_TIERS = (1, 3, 5)  # tiers (2nd, 4th, 6th) whose fronts have windows all the way across
SIDE_WINDOW_TIERS = (1, 3, 5)   # tiers whose side walls (one column per tier, up to the sky) have windows
                                # all the way up. The back wall (top tier, up to the sky) stays solid.
TIER_TOP = "FLAT5_8"
TIER_LIGHT = 208

# --- open edges ----------------------------------------------------------------
# A one-sided wall in a sky sector rises all the way to the sky, which boxes the level
# in. The outermost cliff ring and thin "lip" sectors along the facility's back and
# outer side edges get a sky ceiling just above their floor instead: between two sky
# sectors no upper wall is drawn, so the skybox (with more facility) shows past them.
# Such a low sky also hides what is behind it, so only use it on the outer edges.
SKY_EDGE = 8                  # low sky ceiling: this far above the floor
LIP = 16                      # lip sector depth

# --- side blocks + smoke stacks ----------------------------------------------
# Left and right of every tier a solid block (the facility's vertical side sections)
# with a flat roof; the top tier's blocks carry two smoke stacks each. The block's inner face is the
# tier's side texture; its outer walls are canyon rock (they rise to the sky).
WING_W = 512                  # side block width (x)
WING_RISE = 512               # side block roof above its tier's roof
STACK_R, STACK_H = 56, 512    # smoke stack radius / height above the block roof
STACK_WALL = 10               # rim thickness (the inside is a sooty hole)
STACK_SIDES = 16
STACK_X = (160, 352)          # stack centres, measured from the block's inner edge
STACK_TIERS = (len(TIER_DEPTH) - 1,)   # only the top tier's side blocks have stacks (2 each side)
STACK_TEX, SOOT = "SVSTACK", "SVSOOT"
SMOKE_EMITTER = 20050         # SurvSmokeEmitter ednum

# --- entrance (cut into the first tier) ----------------------------------------
RECESS_W, RECESS_D = 64, 160     # half width / depth: the blast door's 128x128 box + the inset
DOOR_INSET = 32                  # the door's face sits this far behind the facade
HALL_W, HALL_END = 128, Y0 + 352
RECESS_TEX = "SVCONP1"
LINTEL_TEX = "SVCONP1"           # side of the roof slab over the door, seen from outside
HALL_TEX, HALL_FLOOR, HALL_CEIL = "STARGR1", "FLOOR0_6", "CEIL1_1"


class Sector:
    def __init__(self, name, floor, ceil, ftex, ctex, light, face=None, inner=None, upper_face=None, special=0):
        self.name, self.floor, self.ceil = name, floor, ceil
        self.front_y = None           # tiers: y of the front (facade) edge
        self.interior = False         # walls show 'inner', not the neighbour's face
        self.tag = 0
        self.control = 0              # 3D floor control sector for this tag
        self.nospawn = False          # UDMF user_nospawn: night waves skip this sector
        self.ftex, self.ctex, self.light = ftex, ctex, light
        self.face = face              # shown on neighbours' lower parts when this floor is higher
        self.upper_face = upper_face  # shown on neighbours' upper parts when this ceiling is lower
        self.inner = inner            # one-sided walls of this sector
        self.special = special
        self.poly = []

    @property
    def sky(self):
        return self.ctex == "F_SKY1"


def ring_points(radius, k):
    """Ragged circle, clockwise from the top (angle 90 deg, decreasing)."""
    rng = random.Random(1000 + k)
    ph1, ph2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    pts = []
    for i in range(SEGMENTS):
        a = math.radians(90 - i * 360 / SEGMENTS)
        r = radius + RING_NOISE * (0.6 * math.sin(3 * a + ph1) + 0.4 * math.sin(7 * a + ph2)) \
            + rng.uniform(-RING_NOISE * 0.3, RING_NOISE * 0.3)
        pts.append((round(r * math.cos(a)), round(r * math.sin(a))))
    return pts


def clip_arc(pts):
    """The part of a closed clockwise ring south of y = Y0, as an arc from the
    east chord point R round the south to the west chord point L."""
    n = len(pts)
    start = next(i for i in range(n) if pts[i][1] >= Y0 and pts[(i + 1) % n][1] < Y0)

    def cross(p, q):
        t = (Y0 - p[1]) / (q[1] - p[1])
        return (round(p[0] + (q[0] - p[0]) * t), Y0)

    arc = [cross(pts[start], pts[(start + 1) % n])]
    i = (start + 1) % n
    while pts[i][1] < Y0:
        arc.append(pts[i])
        nxt = (i + 1) % n
        if pts[nxt][1] >= Y0:
            arc.append(cross(pts[i], pts[nxt]))
            break
        i = nxt
    return arc


def rect(x0, y0, x1, y1):
    """Clockwise rectangle (y up)."""
    return [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]


def build():
    sectors = []

    def add(sec, poly):
        sec.poly = poly
        sectors.append(sec)
        return sec

    arcs = [clip_arc(ring_points(ARENA_R, 0))] + [clip_arc(ring_points(r, k + 1)) for k, r in enumerate(RING_R)]

    # canyon floor, with the tower front notched into its north edge
    a0 = arcs[0]
    L0, R0 = a0[-1], a0[0]
    arena = [L0] + a0[:-1]
    add(Sector("arena", 0, SKY_H, SAND, "F_SKY1", SAND_LIGHT, inner=CLIFF_WALL), arena)

    # terraced cliff rings
    for k in range(1, len(arcs)):
        inner, outer = arcs[k - 1], arcs[k]
        poly = outer + list(reversed(inner))     # outer clockwise, then inner back
        ceil = RING_FLOOR[k - 1] + SKY_EDGE if k == len(arcs) - 1 else SKY_H   # rim: open to the sky
        add(Sector("ring%d" % k, RING_FLOOR[k - 1], ceil, CLIFF_FLOOR, "F_SKY1", SAND_LIGHT,
                   face=CLIFF_WALL, inner=CLIFF_WALL), poly)

    # facility tiers
    y = Y0
    for i, depth in enumerate(TIER_DEPTH):
        sec = Sector("tier%d" % i, TIER_FLOOR[i], SKY_H, TIER_TOP, "F_SKY1", TIER_LIGHT,
                     face=TIER_FACE[i], inner=TIER_FACE[i])
        sec.plain = TIER_PLAIN[i]
        if i in FRONT_WINDOW_TIERS:
            sec.face = TIER_WINDOWS[i]
        if i in SIDE_WINDOW_TIERS:
            sec.inner = TIER_WINDOWS[i]
        sec.front_y = y
        if i == 0:   # notch for the entrance recess + hall
            ry = y + RECESS_D
            poly = [(-HALF_W, y), (-HALF_W, y + depth), (HALF_W, y + depth), (HALF_W, y),
                    (RECESS_W, y), (RECESS_W, ry), (HALL_W, ry), (HALL_W, HALL_END),
                    (-HALL_W, HALL_END), (-HALL_W, ry), (-RECESS_W, ry), (-RECESS_W, y)]
        else:
            last = i == len(TIER_DEPTH) - 1
            poly = rect(-HALF_W, y, HALF_W, y + depth - (LIP if last else 0))
            if last:   # back lip: open to the sky behind the facility
                add(Sector("lip", TIER_FLOOR[i], TIER_FLOOR[i] + SKY_EDGE, TIER_TOP, "F_SKY1", TIER_LIGHT,
                           face=TIER_PLAIN[i], inner=TIER_PLAIN[i]), rect(-HALF_W, y + depth - LIP, HALF_W, y + depth))
        add(sec, poly)
        y += depth

    # entrance: recess (blast door) | hall (exit line) | hall. Sky ceilings, 3D-floor roofs.
    ry = Y0 + RECESS_D
    # Their own light is what the roof (slab top) shows; the light under the slab comes
    # from the control sector (3D floors pass their light down).
    rec = add(Sector("recess", 0, SKY_H, HALL_FLOOR, "F_SKY1", TIER_LIGHT, inner=RECESS_TEX), rect(-RECESS_W, Y0, RECESS_W, ry))
    ha = add(Sector("hallA", 0, SKY_H, HALL_FLOOR, "F_SKY1", TIER_LIGHT, inner=HALL_TEX), rect(-HALL_W, ry, HALL_W, ry + 64))
    hb = add(Sector("hallB", 0, SKY_H, HALL_FLOOR, "F_SKY1", TIER_LIGHT, inner=HALL_TEX), rect(-HALL_W, ry + 64, HALL_W, HALL_END))
    for sec in (rec, ha, hb):
        sec.interior = True
    rec.tag, ha.tag, hb.tag = 1, 2, 2

    # 3D floor control sectors, out of sight north of the facility
    cy = y + 256
    for tag, bottom, side, light, x0 in ((1, 128, LINTEL_TEX, 160, -96), (2, 192, HALL_TEX, 88, 32)):
        c = add(Sector("ctl%d" % tag, bottom, TIER_FLOOR[0], HALL_CEIL, TIER_TOP, light, inner=side),
                rect(x0, cy, x0 + 64, cy + 64))
        c.control = tag

    # side blocks on both sides of every tier, smoke stacks on the STACK_TIERS ones
    y = Y0
    for i, depth in enumerate(TIER_DEPTH):
        side_tex = TIER_WINDOWS[i] if i in SIDE_WINDOW_TIERS else TIER_PLAIN[i]
        top = TIER_FLOOR[i] + WING_RISE
        yc = y + depth // 2
        for sign in (-1, 1):
            xa, xb = sorted((sign * HALF_W, sign * (HALF_W + WING_W)))
            # lips along the outer edge (and the back, for the last tier): open to the sky
            last = i == len(TIER_DEPTH) - 1
            y1 = y + depth - (LIP if last else 0)
            lips = [rect(xb - LIP, y, xb, y1) if sign > 0 else rect(xa, y, xa + LIP, y1)]
            if last:
                lips.append(rect(xa, y1, xb, y + depth))
            for lp in lips:
                add(Sector("lip", top, top + SKY_EDGE, TIER_TOP, "F_SKY1", TIER_LIGHT,
                           face=side_tex, inner=side_tex), lp).nospawn = True
            if sign > 0:
                xb -= LIP
            else:
                xa += LIP
            cxs = sorted(sign * HALF_W + sign * dx for dx in STACK_X) if i in STACK_TIERS else []
            outer = [circle(cx, yc, STACK_R) for cx in cxs]
            inner = [circle(cx, yc, STACK_R - STACK_WALL) for cx in cxs]
            for half in split_around(xa, y, xb, y1, yc, outer):
                w = add(Sector("wing", top, SKY_H, TIER_TOP, "F_SKY1", TIER_LIGHT,
                               face=side_tex, inner=CLIFF_WALL), half)
                w.nospawn = True
            for o, n in zip(outer, inner):
                for half in annulus_halves(o, n):
                    r = add(Sector("stack", top + STACK_H, SKY_H, TIER_TOP, "F_SKY1", TIER_LIGHT,
                                   face=STACK_TEX, inner=STACK_TEX), half)
                    r.nospawn = True
                hole = add(Sector("flue", top + STACK_H - 96, SKY_H, SOOT, "F_SKY1", 96,
                                  face=STACK_TEX, inner=STACK_TEX), list(reversed(n)))
                hole.nospawn = True
                hole.emitter = (n[0][0] - (STACK_R - STACK_WALL), yc)
        y += depth
    return sectors


def circle(cx, cy, r):
    """STACK_SIDES points counter-clockwise from east (index 0 = east, n/2 = west)."""
    return [(cx + round(r * math.cos(2 * math.pi * i / STACK_SIDES)),
             cy + round(r * math.sin(2 * math.pi * i / STACK_SIDES))) for i in range(STACK_SIDES)]


def split_around(x0, y0, x1, y1, yc, holes):
    """A rectangle with circular holes centred on y = yc, as two clockwise polygons
    (north and south of yc), so no polygon needs a hole."""
    h = STACK_SIDES // 2
    holes = sorted(holes, key=lambda c: c[0][0])
    north = [(x0, yc), (x0, y1), (x1, y1), (x1, yc)]
    for c in reversed(holes):
        north += c[:h + 1]                   # east -> over the top -> west
    south = [(x0, yc)]
    for c in holes:
        south += c[h:] + [c[0]]              # west -> under the bottom -> east
    south += [(x1, yc), (x1, y0), (x0, y0)]
    return north, south


def annulus_halves(outer, inner):
    """The ring between two circles as two clockwise polygons (north and south)."""
    h = STACK_SIDES // 2
    north = [outer[i] for i in range(h, -1, -1)] + inner[:h + 1]
    south = [outer[0]] + [outer[i] for i in range(STACK_SIDES - 1, h - 1, -1)] + inner[h:] + [inner[0]]
    return north, south


def on_segment(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    if (bx - ax) * (py - ay) - (by - ay) * (px - ax) != 0:
        return False
    return min(ax, bx) <= px <= max(ax, bx) and min(ay, by) <= py <= max(ay, by) and p != a and p != b


def split_edges(sectors):
    """Insert every vertex that lies on a polygon edge into that edge (T-junctions)."""
    allpts = {p for s in sectors for p in s.poly}
    for s in sectors:
        out = []
        n = len(s.poly)
        for i in range(n):
            a, b = s.poly[i], s.poly[(i + 1) % n]
            mids = [p for p in allpts if on_segment(p, a, b)]
            mids.sort(key=lambda p: (p[0] - a[0]) ** 2 + (p[1] - a[1]) ** 2)
            out.append(a)
            out.extend(mids)
        s.poly = out


def world_offset(a, b):
    """X offset for a side drawn from a to b (axis-aligned) so its texture is aligned
    to world coordinates: windows line up across lines that were split."""
    if a[1] == b[1]:
        return (a[0] if b[0] > a[0] else -a[0]) % 256
    return (a[1] if b[1] > a[1] else -a[1]) % 256


def main():
    sectors = build()
    split_edges(sectors)
    index = {id(s): i for i, s in enumerate(sectors)}

    edges = {}
    for s in sectors:
        n = len(s.poly)
        for i in range(n):
            a, b = s.poly[i], s.poly[(i + 1) % n]
            if a == b:
                continue
            edges.setdefault(frozenset((a, b)), []).append((s, a, b))

    vertices, vindex = [], {}

    def vert(p):
        if p not in vindex:
            vindex[p] = len(vertices)
            vertices.append(p)
        return vindex[p]

    linedefs, sidedefs = [], []

    def side_for(s, other):
        sd = {"sector": index[id(s)]}
        if other is None:
            sd["texturemiddle"] = s.inner
            if s.front_y is not None and cur[0][1] == cur[1][1]:
                sd["texturemiddle"] = s.plain   # back wall: solid
            if s.front_y is not None:   # tier side/back walls
                sd["offsetx"] = world_offset(*cur)
            return sd
        if other.floor > s.floor and s.interior:
            sd["texturebottom"] = s.inner
        elif other.floor > s.floor and other.face:
            sd["texturebottom"] = other.face
            if cur[0][0] == cur[1][0] or cur[0][1] == cur[1][1]:
                # align straight walls to world coordinates, so windows line up across split lines
                sd["offsetx"] = world_offset(*(cur if s is cur_front else cur[::-1]))
        elif other.floor > s.floor:
            sd["texturebottom"] = other.inner
        if other.ceil < s.ceil and not (s.sky and other.sky):
            sd["texturetop"] = other.upper_face or other.inner
        return sd

    for key, uses in edges.items():
        assert len(uses) <= 2, "edge used by more than two sectors"
        s, a, b = uses[0]
        other = uses[1][0] if len(uses) == 2 else None
        cur = (a, b)
        cur_front = s
        ld = {"v1": vert(a), "v2": vert(b), "sidefront": len(sidedefs)}
        sidedefs.append(side_for(s, other))
        if other is None:
            ld["blocking"] = True
            if s.control and not any(l.get("special") == 160 and l.get("arg0") == s.control for l in linedefs):
                ld.update({"special": 160, "arg0": s.control, "arg1": 1, "arg2": 0, "arg3": 255})  # Sector_Set3DFloor, solid
        else:
            ld["twosided"] = True
            ld["sideback"] = len(sidedefs)
            sidedefs.append(side_for(other, s))
            if {s.name, other.name} == {"hallA", "hallB"}:
                ld.update({"special": 243, "arg0": 0, "playercross": True, "repeatspecial": True})   # Exit_Normal
        linedefs.append(ld)

    things = [
        (0, -1150, 90, 1),                     # player 1 start, facing the facility
        (0, Y0 - 24, 270, 1, 1),               # start 1: back out of the door from MAP02
        (0, Y0 + DOOR_INSET + 64, 270, 20009), # SurvBlastDoor in the entrance recess, facing out
        (-700, -600, 0, 43), (820, -380, 0, 43), (-260, -980, 0, 43), (1100, 260, 0, 43),
        (-1150, 120, 0, 43),                   # burnt trees
        (-90, Y0 - 190, 300, 20030), (150, Y0 - 330, 30, 20033),   # dead zombie, imp near the door
        (60, Y0 - 140, 0, 20003),              # searchable marine corpse by the entrance
        (-30, Y0 - 230, 0, 80),                # blood pool
        (-124, Y0 - 16, 270, 20022), (128, Y0 - 18, 270, 20022),   # trash cans either side of the entrance
    ]

    out = ['namespace = "zdoom";', ""]

    def block(kind, props):
        out.append(kind)
        out.append("{")
        for k, v in props.items():
            if isinstance(v, bool):
                v = "true" if v else "false"
            elif isinstance(v, str):
                v = '"%s"' % v
            out.append("  %s = %s;" % (k, v))
        out.append("}")
        out.append("")

    things += [(*s.emitter, 0, SMOKE_EMITTER) for s in sectors if getattr(s, "emitter", None)]

    for x, y, ang, typ, *args in things:     # optional 5th value: arg0 (a player start's position)
        props = {"x": float(x), "y": float(y), "type": typ, "angle": ang,
                 "skill1": True, "skill2": True, "skill3": True, "skill4": True, "skill5": True,
                 "single": True, "coop": True, "dm": True}
        if args and args[0]:
            props["arg0"] = args[0]
        block("thing", props)
    for x, y in vertices:
        block("vertex", {"x": float(x), "y": float(y)})
    for ld in linedefs:
        block("linedef", ld)
    for sd in sidedefs:
        block("sidedef", sd)
    for s in sectors:
        sec = {"heightfloor": s.floor, "heightceiling": s.ceil, "texturefloor": s.ftex,
               "textureceiling": s.ctex, "lightlevel": s.light}
        if s.tag:
            sec["id"] = s.tag
        if s.control or s.interior or s.nospawn:   # waves skip these (door / hall / roofs, or out of bounds)
            sec["user_nospawn"] = 1
        if s.special:
            sec["special"] = s.special
        block("sector", sec)

    textmap = "\n".join(out).encode("ascii")
    lumps = [(MAP_NAME, b""), ("TEXTMAP", textmap), ("ENDMAP", b"")]
    data, directory, offset = b"", b"", 12
    for name, content in lumps:
        directory += struct.pack("<ii8s", offset, len(content), name.encode())
        data += content
        offset += len(content)
    with open(OUT, "wb") as f:
        f.write(b"PWAD" + struct.pack("<ii", len(lumps), offset) + data + directory)
    print("wrote %s: %d sectors, %d lines, %d things" % (OUT, len(sectors), len(linedefs), len(things)))


if __name__ == "__main__":
    main()
