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

SKY_H = 4096                  # shared sky ceiling height of all outdoor sectors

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
# Tier fronts: plain concrete, with windowed sections here and there (tools/make_textures.py).
TIER_PLAIN = ["SVCONP1", "SVCONP2", "SVCONP1", "SVCONP2", "SVCONP1", "SVCONP2"]
TIER_WINDOWS = ["SVCONC1", "SVCONC2", "SVCONC1", "SVCONC2", "SVCONC1", "SVCONC2"]
TIER_FACE = TIER_PLAIN
SECTION = 256                 # section grid (window textures tile every 128 / 256)
PLAIN_RUN = (3, 8)            # plain sections are 3-8 grid cells wide
WINDOW_RUN = (1, 4)           # windowed sections 1-4 cells
TIER_TOP = "FLAT5_8"
TIER_LIGHT = 208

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
        self.window_spans = []        # [(x0, x1)] on this sector's front edge that get windows
        self.window_face = None
        self.interior = False         # walls show 'inner', not the neighbour's face
        self.tag = 0
        self.control = 0              # 3D floor control sector for this tag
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


def window_spans(tier):
    """Alternating plain / windowed runs across the whole front, on the SECTION grid."""
    rng = random.Random(500 + tier)
    spans = []
    x = -HALF_W - rng.randrange(PLAIN_RUN[1]) * SECTION
    x -= x % SECTION
    while x < HALF_W:
        x += rng.randint(*PLAIN_RUN) * SECTION
        w = rng.randint(*WINDOW_RUN) * SECTION
        spans.append((x, x + w))
        x += w
    return spans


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
        add(Sector("ring%d" % k, RING_FLOOR[k - 1], SKY_H, CLIFF_FLOOR, "F_SKY1", SAND_LIGHT,
                   face=CLIFF_WALL, inner=CLIFF_WALL), poly)

    # facility tiers
    y = Y0
    for i, depth in enumerate(TIER_DEPTH):
        sec = Sector("tier%d" % i, TIER_FLOOR[i], SKY_H, TIER_TOP, "F_SKY1", TIER_LIGHT,
                     face=TIER_FACE[i], inner=TIER_FACE[i])
        sec.window_spans = window_spans(i)
        sec.window_face = TIER_WINDOWS[i]
        sec.front_y = y
        if i == 0:   # notch for the entrance recess + hall
            ry = y + RECESS_D
            poly = [(-HALF_W, y), (-HALF_W, y + depth), (HALF_W, y + depth), (HALF_W, y),
                    (RECESS_W, y), (RECESS_W, ry), (HALL_W, ry), (HALL_W, HALL_END),
                    (-HALL_W, HALL_END), (-HALL_W, ry), (-RECESS_W, ry), (-RECESS_W, y)]
        else:
            poly = rect(-HALF_W, y, HALF_W, y + depth)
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
    return sectors


def on_segment(p, a, b):
    (px, py), (ax, ay), (bx, by) = p, a, b
    if (bx - ax) * (py - ay) - (by - ay) * (px - ax) != 0:
        return False
    return min(ax, bx) <= px <= max(ax, bx) and min(ay, by) <= py <= max(ay, by) and p != a and p != b


def split_edges(sectors):
    """Insert every vertex that lies on a polygon edge into that edge (T-junctions).
    Window section ends on a tier's front edge are added as vertices too."""
    allpts = {p for s in sectors for p in s.poly}
    for s in sectors:
        for x0, x1 in s.window_spans:
            for x in (x0, x1):
                if -HALF_W < x < HALF_W:
                    allpts.add((x, s.front_y))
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


def face_for(sec, a, b):
    """A tier's front texture for the edge a-b: windows if it lies in a window span
    (and starts on the section grid, so the windows line up), else plain concrete."""
    if sec.window_spans and a[1] == b[1] == sec.front_y:
        x0, x1 = sorted((a[0], b[0]))
        for w0, w1 in sec.window_spans:
            if w0 <= x0 and x1 <= w1 and x0 % SECTION == 0 and x1 % SECTION == 0:
                return sec.window_face
    return sec.face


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
            return sd
        if other.floor > s.floor and s.interior:
            sd["texturebottom"] = s.inner
        elif other.floor > s.floor and other.face:
            sd["texturebottom"] = face_for(other, *cur)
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
                ld.update({"special": 243, "arg0": 0, "playercross": True})   # Exit_Normal
        linedefs.append(ld)

    things = [
        (0, -1150, 90, 1),                     # player 1 start, facing the facility
        (0, Y0 + DOOR_INSET + 64, 270, 20009), # SurvBlastDoor in the entrance recess, facing out
        (-700, -600, 0, 43), (820, -380, 0, 43), (-260, -980, 0, 43), (1100, 260, 0, 43),
        (-1150, 120, 0, 43),                   # burnt trees
        (-90, Y0 - 190, 300, 20030), (150, Y0 - 330, 30, 20033),   # dead zombie, imp near the door
        (60, Y0 - 140, 0, 20003),              # searchable marine corpse by the entrance
        (-30, Y0 - 230, 0, 80),                # blood pool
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

    for x, y, ang, typ in things:
        block("thing", {"x": float(x), "y": float(y), "type": typ, "angle": ang,
                        "skill1": True, "skill2": True, "skill3": True, "skill4": True, "skill5": True,
                        "single": True, "coop": True, "dm": True})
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
        if s.control or s.interior:   # waves skip these (inside the door / hall, or out of bounds)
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
