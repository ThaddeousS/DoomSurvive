"""Build maps/CANYON.wad (UDMF): the canyon approach to the facility.

Run:  python tools/build/build_canyon.py

The player wakes in a wide, roughly circular desert canyon ringed by terraced
cliffs. North of the canyon the facility rises: one huge 3D model (SurvFacility,
tools/make/make_facility.py) standing on a flat site that runs off behind the cliffs on
both sides. The middle of its front holds the entrance: a blast door, a dark entry
hall behind it, and a walk-over exit line that loads the next map (MAPINFO Next, LOBBY).

Geometry is built from sector polygons (clockwise, y up). Shared edges become
two-sided lines; T-junctions are split automatically. Outdoor sectors share one
high sky ceiling, so the site and cliffs read as raised floors against the sky
(Doom's sky hack hides the uppers between them).

Anything with a real (non-sky) ceiling next to the outdoors grows walls up to the
sky, so the entrance keeps the sky ceiling too: the door recess and the hall are
roofed by solid 3D floors (Sector_Set3DFloor) that end at the site's floor,
and the door is an actor (SurvBlastDoor, a 3D model) that slides up into that roof.
The 3D floors' control sectors sit north of the facility. They, the recess and the
hall are marked user_nospawn so night waves never teleport in there.

Once CANYON is edited in Ultimate Doom Builder, stop running this script.
"""
import math
import os
import random
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
import make_sky_portal as P  # noqa: E402  (the sky room's numbers)

ROOT = toolpaths.ROOT
OUT = os.path.join(ROOT, "maps", "CANYON.wad")
MAP_NAME = "CANYON"

SKY_H = 6144                  # shared sky ceiling height of all outdoor sectors (room for the smoke)

# --- canyon ----------------------------------------------------------------
ARENA_R = 1536                # canyon floor radius
RING_R = [1700, 1900, 2140, 2420]     # terraced cliffs: outer radius of each ring
RING_FLOOR = [48, 320, 704, 1216]
RING_NOISE = 56               # how ragged the cliff edges are
SEGMENTS = 72                 # vertices per ring
SAND, SAND_LIGHT = "SVDESERT", 232   # canyon floor: cracked desert earth (tools/generate/gen_textures.py)
CLIFF_FLOOR, CLIFF_WALL = "SVROCKF", "SVROCKW"
CLIFF_WALLS = ["SVROCKW", "SVROCKW2", "SVROCKW3", "SVROCKW4", "SVROCKW5"]   # the cliff faces run_cliffs mixes
CLIFF_W = 1024                # their width in map units
CLIFF_END = 128               # each is SVROCKW's rock this far either side of its seam (gen_textures.py ROCK_END)

# --- road tunnel (behind the player start) ------------------------------------------
# A road runs south from the canyon floor through a cutting in the first cliff band and
# into a tunnel under the next two (sky ceilings + 3D-floor roofs flush with the terraces
# above). An overturned burning truck lies in the mouth, cab toward the canyon, and the
# portal line behind it is impassable: the way out is blocked.
TUNNEL_HW = 72                # half width: the wreck (96 wide on its side) leaves no gap to squeeze through
TUNNEL_H = 160                # tunnel roof height (slab bottom)
ROAD = "SVROAD"               # asphalt with a dashed centre line on x = 0
TUNNEL_WALL = "SVCONP1"       # concrete lining, retaining walls and the portal face
TUNNEL_CEIL = "SVCEILC"
TUNNEL_LIGHT = [200, 64]      # the cutting (open air, a little shaded), the tunnel (dark under the roof)
# The road comes out of the cutting north across the canyon floor and opens into a parking
# lot: a driving lane up the middle (LANE_HW) and stall rows either side. LOT_X / LOT_Y are
# multiples of SVPARK's tile (96 x 384), so the painted stalls line up with the lot's edges.
LOT_X = 672                   # half width (7 stalls each side of the lane)
LOT_Y = (-1152, -384)         # south / north edge (two double rows)
LANE_HW = 96
LOT_TEX, LANE_TEX = "SVPARK", "SVASPH"
PATH_HW = 64                  # walkway from the front door to the lot (as wide as the door recess)
PATH_TEX = "SVPAVE"
PORTAL_D = 16                 # the portal: a thin roofed strip at the mouth. The renderer draws its
                              # slab's side facing the canyon unlit (black), so a model headwall
                              # (SurvTunnelHeadwall, tunnel_things) stands in front of it

# --- facility ----------------------------------------------------------------
# The facility is one 3D model (SurvFacility, tools/make/make_facility.py: meshes/facility/svfca)
# standing on a flat site north of the facade line; its plinth skin covers the site's front
# wall, the door recess opens through it. The site must hold the model: make_facility.py
# HALF_W / DEPTH stay inside SITE_HW - LIP / SITE_D - LIP.
Y0 = 700                      # facade line (canyon is south of it)
SITE_HW = 4112                # site half width (runs far past the cliffs)
SITE_D = 3136                 # site depth
SITE_FLOOR = 320              # the site's floor (make_facility.py BASE): the facade wall's height
SITE_FACE = "SVCONP1"         # the facade wall (behind the model's skin)
TIER_TOP = "SVGRAVEL"
TIER_LIGHT = 208
FACILITY = 20116              # SurvFacility ednum
SKY_VIEWPOINT = 9080          # the engine's SkyViewpoint (TID 0: every sky surface shows its view)
SKY_ROOF = 20117              # SurvSkyRoof (the facility's sloped part alone, scaled way up; carries the portal)

# --- open edges ----------------------------------------------------------------
# A one-sided wall in a sky sector rises all the way to the sky, which boxes the level
# in. The outermost cliff ring and thin "lip" sectors along the site's back and outer
# side edges get a sky ceiling just above their floor instead: between two sky sectors
# no upper wall is drawn, so the sky shows past them.
# Such a low sky also hides what is behind it, so only use it on the outer edges.
SKY_EDGE = 8                  # low sky ceiling: this far above the floor
LIP = 16                      # lip sector depth

# --- entrance (cut into the first tier) ----------------------------------------
RECESS_W, RECESS_D = 64, 160     # half width / depth: the blast door's 128x128 box + the inset
DOOR_INSET = 32                  # the door's face sits this far behind the facade
HALL_W, HALL_END = 128, Y0 + 352
RECESS_TEX = "SVCONP1"
LINTEL_TEX = "SVCONP1"           # side of the roof slab over the door, seen from outside
HALL_TEX, HALL_FLOOR, HALL_CEIL = "SVPLATE", "SVFLOOR3", "SVCEILB"


class Sector:
    def __init__(self, name, floor, ceil, ftex, ctex, light, face=None, inner=None, upper_face=None, special=0):
        self.name, self.floor, self.ceil = name, floor, ceil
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


def straighten(arc, hw):
    """Replace the stretch of an arc that crosses |x| < hw at the south with a straight
    segment from (hw, yc) to (-hw, yc), so the tunnel's edges are straight lines
    shared by every ring. Returns the new arc and the index of (hw, yc)."""
    inside = [i for i, (x, y) in enumerate(arc) if abs(x) < hw and y < 0]
    first, last = inside[0], inside[-1]

    def y_at(x):
        for i in range(len(arc) - 1):
            (x0, y0), (x1, y1) = arc[i], arc[i + 1]
            if y0 < 0 and y1 < 0 and (x0 - x) * (x1 - x) <= 0 and x0 != x1:
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    yc = round((y_at(hw) + y_at(-hw)) / 2)
    return arc[:first] + [(hw, yc), (-hw, yc)] + arc[last + 1:], first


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
    cut = [straighten(a, TUNNEL_HW) for a in arcs]
    arcs, east_end = [c[0] for c in cut], [c[1] for c in cut]
    PORTAL_Y[0] = arcs[1][east_end[1]][1]
    MOUTH_Y[0] = arcs[0][east_end[0]][1]

    # canyon floor, with the tower front notched into its north edge
    a0 = arcs[0]
    L0, R0 = a0[-1], a0[0]
    # ... and the road + parking lot notched into its south side, from the cutting's mouth
    e, (ys, yn) = east_end[0], LOT_Y
    notch = [(TUNNEL_HW, ys), (LOT_X, ys), (LOT_X, yn), (-LOT_X, yn), (-LOT_X, ys), (-TUNNEL_HW, ys)]
    yc = a0[e][1]
    a0 = a0[:e + 1] + notch + a0[e + 1:]
    # ... and a paved walkway from the front door straight down to the lot's north edge,
    # which cuts the canyon floor into an east and a west half
    j = a0.index((LOT_X, yn))
    east = [(PATH_HW, Y0)] + a0[:j + 1] + [(PATH_HW, yn)]
    west = [(-PATH_HW, yn)] + a0[j + 1:] + [(-PATH_HW, Y0)]
    for half in (east, west):
        add(Sector("arena", 0, SKY_H, SAND, "F_SKY1", SAND_LIGHT, inner=CLIFF_WALL), half)
    add(Sector("path", 0, SKY_H, PATH_TEX, "F_SKY1", SAND_LIGHT, inner=CLIFF_WALL), rect(-PATH_HW, yn, PATH_HW, Y0))
    add(Sector("road", 0, SKY_H, ROAD, "F_SKY1", SAND_LIGHT, inner=CLIFF_WALL), rect(-TUNNEL_HW, yc, TUNNEL_HW, ys))
    add(Sector("lane", 0, SKY_H, LANE_TEX, "F_SKY1", SAND_LIGHT, inner=CLIFF_WALL), rect(-LANE_HW, ys, LANE_HW, yn))
    for x0, x1 in ((-LOT_X, -LANE_HW), (LANE_HW, LOT_X)):
        add(Sector("lot", 0, SKY_H, LOT_TEX, "F_SKY1", SAND_LIGHT, inner=CLIFF_WALL), rect(x0, ys, x1, yn))

    # terraced cliff rings; the inner two are cut in two by the road (cutting, then tunnel;
    # the tunnel ends in rock under the next band)
    for k in range(1, len(arcs)):
        inner, outer = arcs[k - 1], arcs[k]
        ceil = RING_FLOOR[k - 1] + SKY_EDGE if k == len(arcs) - 1 else SKY_H   # rim: open to the sky
        if k > 2:
            polys = [outer + list(reversed(inner))]     # outer clockwise, then inner back
        else:
            ie, ii = east_end[k], east_end[k - 1]
            polys = [outer[:ie + 1] + list(reversed(inner[:ii + 1])),          # east of the road
                     outer[ie + 1:] + list(reversed(inner[ii + 1:]))]          # west of it
            quad = [outer[ie], outer[ie + 1], inner[ii + 1], inner[ii]]
            if k == 2:                       # portal strip at the mouth, then the tunnel
                py = inner[ii][1]
                p = add(Sector("portal", 0, SKY_H, ROAD, "F_SKY1", SAND_LIGHT, inner=TUNNEL_WALL),
                        rect(-TUNNEL_HW, py - PORTAL_D, TUNNEL_HW, py))
                p.interior, p.tag = True, 6
                quad = [outer[ie], outer[ie + 1], (-TUNNEL_HW, py - PORTAL_D), (TUNNEL_HW, py - PORTAL_D)]
            t = add(Sector("tunnel%d" % k, 0, SKY_H, ROAD, "F_SKY1", SAND_LIGHT, inner=TUNNEL_WALL), quad)
            t.interior = True
            if k == 2:                       # roofed: a 3D floor from TUNNEL_H up to the terrace
                t.tag = 4
            else:
                t.light = TUNNEL_LIGHT[0]
        for poly in polys:
            add(Sector("ring%d" % k, RING_FLOOR[k - 1], ceil, CLIFF_FLOOR, "F_SKY1", SAND_LIGHT,
                       face=CLIFF_WALL, inner=CLIFF_WALL), poly)

    # the facility site: one flat sector (floor SITE_FLOOR) under the facility model
    # (SurvFacility, tools/make/make_facility.py), notched for the entrance recess + hall. Its
    # front wall (0..SITE_FLOOR at Y0) is the facade the model's plinth skin covers. Lips
    # along its outer sides and back: open to the sky.
    y = Y0
    xw = SITE_HW - LIP
    ry = y + RECESS_D
    poly = [(-xw, y), (-xw, y + SITE_D - LIP), (xw, y + SITE_D - LIP), (xw, y),
            (RECESS_W, y), (RECESS_W, ry), (HALL_W, ry), (HALL_W, HALL_END),
            (-HALL_W, HALL_END), (-HALL_W, ry), (-RECESS_W, ry), (-RECESS_W, y)]
    add(Sector("site", SITE_FLOOR, SKY_H, TIER_TOP, "F_SKY1", TIER_LIGHT, face=SITE_FACE, inner=SITE_FACE),
        poly).nospawn = True
    for lp in (rect(-SITE_HW, y, -xw, y + SITE_D), rect(xw, y, SITE_HW, y + SITE_D),
               rect(-xw, y + SITE_D - LIP, xw, y + SITE_D)):
        add(Sector("lip", SITE_FLOOR, SITE_FLOOR + SKY_EDGE, TIER_TOP, "F_SKY1", TIER_LIGHT,
                   face=SITE_FACE, inner=SITE_FACE), lp).nospawn = True
    y += SITE_D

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
        c = add(Sector("ctl%d" % tag, bottom, SITE_FLOOR, HALL_CEIL, TIER_TOP, light, inner=side),
                rect(x0, cy, x0 + 64, cy + 64))
        c.control = tag
    # tunnel roof: slab top = the terrace. The portal strip's (tag 6) is lit like the
    # outside: its underside is seen from the cutting.
    for tag, light in ((4, TUNNEL_LIGHT[1]), (6, SAND_LIGHT)):
        c = add(Sector("ctl%d" % tag, TUNNEL_H, RING_FLOOR[1], TUNNEL_CEIL, CLIFF_FLOOR, light,
                       inner=TUNNEL_WALL),
                rect(32 + 128 * tag, cy, 96 + 128 * tag, cy + 64))
        c.control = tag

    sky_room(add)
    return sectors


def sky_room(add):
    """CANYON's 3D skybox room (make_sky_portal.py ROOM), far south of everything: one sector,
    sky floor and ceiling, ringed by strips with floor = ceiling = its floor (sky too). Between
    sky ceilings no upper wall is drawn and the strips' outer walls have no height, so the view
    from its SkyViewpoint is all sky (the cube skybox) but for the actors in it: the portal and
    the lightning (world/skyportal.zs) over the giant sloped roof (SurvSkyRoof, facility.zs).
    Everything in it must stay inside: the sky drawn between its lines hides what is past them."""
    x0, y0, x1, y1 = P.ROOM
    room = add(Sector("skyroom", 0, P.ROOM_H, "F_SKY1", "F_SKY1", 255, inner="-"), rect(x0, y0, x1, y1))
    room.nospawn = True
    e = 64
    for poly in (rect(x0 - e, y0 - e, x0, y1 + e), rect(x1, y0 - e, x1 + e, y1 + e),
                 rect(x0, y0 - e, x1, y0), rect(x0, y1, x1, y1 + e)):
        add(Sector("skyring", 0, 0, "F_SKY1", "F_SKY1", 255, inner="-"), poly).nospawn = True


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


# --- the convoy that didn't make it ----------------------------------------------
TRUCK, CORPSE, DEAD_MARINE, GIBBED_MARINE = 20080, 20003, 20109, 20110
GIBS = GIBBED_MARINE       # was Freedoom's second gibbed marine (12): both are SurvGibbedMarine piles
GIB_VARIANTS = 3
MARINE_VARIANTS = 9                      # SurvDeadMarine / SurvCorpse arg0: position * 3 + skin tone
TUNNEL_HEADWALL = 20082
BLOOD_POOL = BLOOD_FLESH = 20112   # SurvBloodPool (was Freedoom's pools of blood 80 / 79)
SCRAP, CLOTH, CHEMICALS, ELECTRONICS, PLANKS = 20010, 20011, 20012, 20098, 20024
TRUCK_BURNT, TRUCK_STRIPPED, TRUCK_ON_SIDE = 0, 1, 2
# (x, y, angle, variant): on the canyon floor, clear of the path from the start to the door
TRUCKS = [(-560, 160, 35, TRUCK_BURNT), (520, -240, 160, TRUCK_ON_SIDE),
          (330, 330, 100, TRUCK_STRIPPED), (-360, -560, 75, TRUCK_BURNT)]


PORTAL_Y = [0]          # set by build(): y of the tunnel portal (the cutting / tunnel line)
MOUTH_Y = [0]           # set by build(): y where the cutting opens onto the canyon floor

# The lot and the road down to the cutting are fenced (chain link, SurvFence): two runs,
# each from the cutting's mouth up the road side, along the lot's south, outer and north
# edges to the lane, which stays open to the walkway. The lines under them block (the
# models are drawing only). At the mouth stands the road gate, rammed open (SurvFenceGate).
FENCE, FENCE_GATE = 20083, 20084
FENCE_LENGTHS = (64, 60, 63)     # the fence lengths meshes/fence/ has (frames 0-2, 3-5, 6-8)
FENCE_END_POST = 9


# Canyon floor scatter (nature.zs): boulders (solid; more toward the cliffs), stone patches,
# scrub grass (some tucked against boulders) and bushes, kept off the fenced lot and road,
# the walkway, the door approach, the wrecks and the cliff foot.
BOULDER, ROCKS, SCRUB_GRASS, BUSH = 20085, 20086, 20087, 20088
BOULDER_R = (28, 20, 38, 15, 30, 25)   # SurvBoulder radius per variant (nature.zs RADII)
SCATTER = [(BOULDER, 16), (BUSH, 20), (ROCKS, 45), (SCRUB_GRASS, 55)]
SCATTER_R = ARENA_R - 2 * RING_NOISE    # stay inside the ragged cliff foot


def scatter_free(x, y):
    """Open canyon floor: not on or by the lot / road / walkway / door, inside the cliffs."""
    ys, yn = LOT_Y
    if math.hypot(x, y) > SCATTER_R or y > Y0 - 60:
        return False
    if -LOT_X - 48 < x < LOT_X + 48 and ys - 48 < y < yn + 48:
        return False
    if abs(x) < TUNNEL_HW + 48 and y < ys:
        return False
    if abs(x) < PATH_HW + 40 and y > yn:
        return False
    if abs(x) < 240 and y > Y0 - 280:
        return False
    return all(math.hypot(x - tx, y - ty) > 190 for tx, ty, _, _ in TRUCKS)


def scatter_things(existing):
    rng = random.Random(4242)
    placed = [(x, y, 24) for x, y, *_ in existing]          # (x, y, keep-clear radius)
    boulders, t = [], []
    for typ, count in SCATTER:
        n = tries = 0
        while n < count and tries < 5000:
            tries += 1
            if typ == BOULDER:                               # fallen from the cliffs: outer ring
                r, a = rng.uniform(750, SCATTER_R), rng.uniform(0, 2 * math.pi)
                x, y = r * math.cos(a), r * math.sin(a)
                v = rng.choice((0, 0, 1, 1, 2, 3, 3))
                rad = BOULDER_R[v] + 8
            else:
                if typ == SCRUB_GRASS and boulders and rng.random() < 0.3:   # in a boulder's lee
                    bx, by, br = rng.choice(boulders)
                    a = rng.uniform(0, 2 * math.pi)
                    x, y = bx + math.cos(a) * (br + 18), by + math.sin(a) * (br + 18)
                else:
                    r, a = SCATTER_R * math.sqrt(rng.random()), rng.uniform(0, 2 * math.pi)
                    x, y = r * math.cos(a), r * math.sin(a)
                v = rng.randrange(3 if typ == BUSH else 4)
                if typ == BUSH and rng.random() < 0.5:
                    v = 2 if rng.random() < 0.4 else v       # plenty of dead ones
                rad = {BUSH: 26, ROCKS: 20, SCRUB_GRASS: 18}[typ]
            x, y = round(x), round(y)
            if not scatter_free(x, y):
                continue
            if any(math.hypot(x - px, y - py) < rad + pr for px, py, pr in placed):
                continue
            placed.append((x, y, rad))
            if typ == BOULDER:
                boulders.append((x, y, rad))
            t.append((x, y, rng.randrange(360), typ, v))
            n += 1
    return t


# The first cliff ring ("ring1", RING_FLOOR[0] = 48) is low enough to jump up onto, and
# from its edge by the cutting the wreck (80 high) is in reach. Tall outcrops (boulder
# variants 4 / 5, too tall to jump onto) wall off the ledge on both sides of the cutting,
# from the canyon-side edge back to the next cliff. The rest of the ring gets its own scatter.
OUTCROP, SLAB = 4, 5
LEDGE_SCATTER = [(BOULDER, 14), (BUSH, 16), (ROCKS, 36), (SCRUB_GRASS, 46)]
LEDGE_CLEAR = 300            # no ledge scatter within this of the cutting (x) south of y = -1350


def point_in_poly(x, y, poly):
    inside = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (x1 - x0) * (y - y0) / (y1 - y0):
            inside = not inside
    return inside


def edge_distance(x, y, poly):
    best = 1e9
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy or 1)))
        best = min(best, math.hypot(x - x0 - t * dx, y - y0 - t * dy))
    return best


def ledge_barrier(mouth_y, portal_y):
    """Overlapping tall rocks along both cutting edges, plus one at the canyon-side corner.
    Nothing climbable may stand near them: standing on a 52-high boulder, a jump reaches
    their tops."""
    rng = random.Random(606)
    t = []
    n = 5
    for side in (1, -1):
        for i in range(n):
            v = (OUTCROP, SLAB)[(i + (side < 0)) % 2]
            r = BOULDER_R[v]
            y = round(mouth_y - 16 + (portal_y + 14 - (mouth_y - 16)) * i / (n - 1))
            x = side * (TUNNEL_HW + r + 4 + rng.randrange(4))
            t.append((x, y, rng.randrange(360), BOULDER, v))
        # a tall one at the corner too: a normal boulder here would be a step up onto the row
        t.append((side * (TUNNEL_HW + 96), mouth_y - 40, rng.randrange(360), BOULDER, (SLAB, OUTCROP)[side < 0]))
    return t


def ledge_things(sectors, existing):
    """Random rocks and plants on the first cliff ring, away from its edges and the cutting."""
    polys = [s.poly for s in sectors if s.name == "ring1"]
    rng = random.Random(5151)
    placed = [(x, y, 24) for x, y, *_ in existing]
    t = []
    for typ, count in LEDGE_SCATTER:
        n = tries = 0
        while n < count and tries < 20000:
            tries += 1
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(ARENA_R - RING_NOISE * 2, RING_R[0] + RING_NOISE * 2)
            x, y = round(r * math.cos(a)), round(r * math.sin(a))
            if abs(x) < LEDGE_CLEAR and y < -1350:
                continue
            if typ == BOULDER:
                v = rng.choice((0, 1, 1, 3, 3, 3, 2, OUTCROP, SLAB))
                rad = BOULDER_R[v] + 6
            else:
                v = rng.randrange(3 if typ == BUSH else 4)
                if typ == BUSH and rng.random() < 0.5:
                    v = 2 if rng.random() < 0.4 else v
                rad = {BUSH: 26, ROCKS: 20, SCRUB_GRASS: 18}[typ]
            poly = next((p for p in polys if point_in_poly(x, y, p)), None)
            if not poly or edge_distance(x, y, poly) < rad + 10:
                continue
            if any(math.hypot(x - px, y - py) < rad + pr for px, py, pr in placed):
                continue
            placed.append((x, y, rad))
            t.append((x, y, rng.randrange(360), typ, v))
            n += 1
    return t


def fence_things(mouth_y):
    ys, yn = LOT_Y
    rng = random.Random(77)
    runs = [[(TUNNEL_HW, mouth_y), (TUNNEL_HW, ys), (LOT_X, ys), (LOT_X, yn), (LANE_HW, yn)],
            [(-LANE_HW, yn), (-LOT_X, yn), (-LOT_X, ys), (-TUNNEL_HW, ys), (-TUNNEL_HW, mouth_y)]]
    t = []
    for run in runs:
        for (x0, y0), (x1, y1) in zip(run, run[1:]):
            length = math.hypot(x1 - x0, y1 - y0)
            # the model length that divides this side evenly (or nearly: road sides)
            gi = min(range(len(FENCE_LENGTHS)),
                     key=lambda i: abs(length / FENCE_LENGTHS[i] - round(length / FENCE_LENGTHS[i])))
            n = max(1, round(length / FENCE_LENGTHS[gi]))
            ang = round(math.degrees(math.atan2(y1 - y0, x1 - x0))) - 90   # front faces out of the lot
            for i in range(n):
                r = rng.random()
                kind = 2 if r < 0.14 else 1 if r < 0.34 else 0
                t.append((round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n), ang % 360,
                          FENCE, gi * 3 + kind))
    t.append((LANE_HW, yn, 0, FENCE, FENCE_END_POST))    # the run along the north edge ends here
    t.append((0, mouth_y, 90, FENCE_GATE))
    return t


def tunnel_things(portal_y):
    """The wreck blocking the tunnel mouth, cab toward the canyon, and the dead around it."""
    return [
        # the concrete face over the mouth, 1 unit out so it takes the cutting's light
        (0, portal_y + 1, 90, TUNNEL_HEADWALL, 0, TUNNEL_H),
        (0, portal_y + 40, 90, TRUCK, TRUCK_ON_SIDE),     # 224 long: reaches 72 into the tunnel
        (-40, portal_y + 185, 250, DEAD_MARINE), (50, portal_y + 180, 0, BLOOD_POOL),
        (30, portal_y + 310, 300, DEAD_MARINE), (-30, portal_y + 335, 0, SCRAP),   # past the fallen gate
    ]


def marine_variants(things, start=0):
    """Give each dead marine (SurvDeadMarine, searchable SurvCorpse) a variant, stepping
    by 4 of 9 so neighbours differ in both position and skin tone; each gibbed marine
    (SurvGibbedMarine) / pool of blood (SurvBloodPool) the next of its 3 images."""
    out, k, g, b = [], start, start, start
    for th in things:
        if th[3] in (DEAD_MARINE, CORPSE) and len(th) == 4:
            th = tuple(th) + ((k * 4) % MARINE_VARIANTS,)
            k += 1
        elif th[3] == GIBBED_MARINE and len(th) == 4:
            th = tuple(th) + (g % GIB_VARIANTS,)
            g += 1
        elif th[3] == BLOOD_POOL and len(th) == 4:
            th = tuple(th) + (b % GIB_VARIANTS,)
            b += 1
        out.append(th)
    return out


def convoy_things():
    """Burning military trucks with the marines who came in on them strewn around."""
    t = [(x, y, ang, TRUCK, v) for x, y, ang, v in TRUCKS]
    t += [
        # around the first truck
        (-450, 60, 200, DEAD_MARINE), (-650, 40, 70, DEAD_MARINE), (-520, 290, 0, CORPSE),
        (-470, 80, 0, BLOOD_POOL), (-690, 220, 0, GIBBED_MARINE),
        # thrown clear of the one on its side
        (420, -140, 120, DEAD_MARINE), (640, -110, 0, GIBBED_MARINE), (460, -370, 0, CORPSE),
        (560, -390, 0, BLOOD_POOL), (380, -300, 300, DEAD_MARINE), (650, -330, 0, GIBS),
        # the stripped one by the facility
        (220, 240, 250, DEAD_MARINE), (430, 430, 0, GIBS), (240, 255, 0, BLOOD_FLESH),
        # the one near the start
        (-250, -470, 160, DEAD_MARINE), (-450, -670, 0, GIBBED_MARINE), (-300, -640, 0, BLOOD_FLESH),
        (-220, -700, 0, CORPSE),
        # strays caught in the open
        (130, -320, 45, DEAD_MARINE), (-150, -820, 210, DEAD_MARINE), (150, -330, 0, BLOOD_POOL),
        (760, 120, 300, DEAD_MARINE), (-860, -250, 20, DEAD_MARINE),
    ]
    # salvage thrown around the wrecks
    t += [
        (-430, 250, 0, SCRAP), (-680, 60, 0, ELECTRONICS), (-600, 280, 0, CLOTH),
        (430, -60, 0, SCRAP), (680, -220, 0, CHEMICALS), (600, -400, 0, SCRAP), (380, -230, 0, ELECTRONICS),
        (250, 420, 0, PLANKS), (420, 250, 0, CLOTH), (360, 470, 0, SCRAP),
        (-280, -440, 0, CHEMICALS), (-460, -540, 0, PLANKS), (-330, -700, 0, SCRAP),
    ]
    return t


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
    cliffs = {}                                # which cliff (the upper sector's floor) -> [(sidedef, from, to)]

    def side_for(s, other):
        sd = {"sector": index[id(s)]}
        if other is None:
            sd["texturemiddle"] = s.inner
            return sd
        if other.floor > s.floor and s.name == "tunnel2" and other.name == "ring3":
            sd["texturebottom"] = other.face     # the tunnel's end (rock: seen above the roof)
        elif other.floor > s.floor and s.interior:
            sd["texturebottom"] = s.inner
        elif other.floor > s.floor and other.face:
            sd["texturebottom"] = other.face
            if cur[0][0] == cur[1][0] or cur[0][1] == cur[1][1]:
                # align straight walls to world coordinates, so windows line up across split lines
                sd["offsetx"] = world_offset(*(cur if s is cur_front else cur[::-1]))
        elif other.floor > s.floor:
            sd["texturebottom"] = other.inner
        if sd.get("texturebottom") == CLIFF_WALL:
            cliffs.setdefault(other.floor, []).append((sd,) + (cur if s is cur_front else cur[::-1]))
        if other.ceil < s.ceil and not (s.sky and other.sky):
            sd["texturetop"] = other.upper_face or other.inner
        return sd

    def run_cliffs():
        """The rock runs on round each cliff instead of starting anew at every line; every cliff starts elsewhere in it.
        Its face changes among CLIFF_WALLS on the way, at random: all of them are the same rock within CLIFF_END of
        their seam, so the face may change at a vertex there (once per seam) without a break in the rock."""
        rng = random.Random(29)
        longest = 0
        for k, sides in enumerate(cliffs.values()):
            start = {a: (sd, a, b) for sd, a, b in sides}
            ends = {b for _, _, b in sides}
            while start:
                first = next((a for a in start if a not in ends), next(iter(start)))
                u = 211 * k
                tex, seam = rng.randrange(len(CLIFF_WALLS)), None
                while first in start:
                    sd, a, b = start.pop(first)
                    near = round(u / CLIFF_W)            # the nearest seam
                    if abs(u - near * CLIFF_W) <= CLIFF_END and near != seam:
                        seam = near
                        tex = rng.choice([t for t in range(len(CLIFF_WALLS)) if t != tex])
                    sd["texturebottom"] = CLIFF_WALLS[tex]
                    sd["offsetx"] = int(round(u)) % CLIFF_W
                    sd["offsety"] = 173 * k % 512
                    length = math.hypot(b[0] - a[0], b[1] - a[1])
                    longest = max(longest, length)
                    u += length
                    first = b
        print("cliff lines: longest %d units (a face changes only if a vertex falls within %d of a seam)" % (longest, 2 * CLIFF_END))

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
            pair = {s.name, other.name}
            if pair in ({"lot", "arena"}, {"road", "arena"}) or                     (pair == {"lane", "arena"} and a[1] == b[1] == LOT_Y[0]):
                ld["blocking"] = True            # under the fence
            if {s.name, other.name} == {"tunnel1", "portal"}:
                ld["blocking"] = True            # the portal, behind the wreck: no way through
            if {s.name, other.name} == {"hallA", "hallB"}:
                ld.update({"special": 243, "arg0": 0, "playercross": True, "repeatspecial": True})   # Exit_Normal
        if s.name.startswith("sky"):
            ld["dontdraw"] = True                # the sky room: not on the automap
        linedefs.append(ld)

    run_cliffs()
    things = [
        (0, PORTAL_Y[0] + 184, 90, 1),         # player 1 start: in the cutting, just in front of the overturned
                                               # truck blocking the tunnel (its cab ends at +152), facing the facility
        (0, -1120, 30, 20021),                 # the wrench, on the road where it meets the lot (hint.zs points at it)
        (0, Y0 - 24, 270, 1, 1),               # start 1: back out of the door from LOBBY
        (0, Y0 + DOOR_INSET + 64, 270, 20009), # SurvBlastDoor in the entrance recess, facing out
        (0, Y0 - 1, 270, FACILITY),            # the facility model: origin on the facade's centre (1 unit
                                               # south, so it is in the canyon's sector, floor 0)
        (1100, 260, 0, 20121), (-1150, 120, 140, 20121),   # burnt trees (none on or by the parking lot)
        (60, Y0 - 140, 0, 20003),              # searchable marine corpse by the entrance
        (-30, Y0 - 230, 0, BLOOD_POOL, 2),        # blood pool
        (-124, Y0 - 16, 270, 20022), (128, Y0 - 18, 270, 20022),   # trash cans either side of the entrance
        (P.EYE[0], P.EYE[1], 0, SKY_VIEWPOINT, 0, P.EYE_Z),          # the 3D skybox's eye (angle 0: no turn)
        # the giant sloped roof, facing the eye (south), eave on the horizon; arg0 / arg1 = where its portal hangs
        (P.EYE[0], P.EYE[1] + P.ROOF_DIST, 270, SKY_ROOF, P.PORTAL_D, P.EYE_Z, P.PORTAL_Z,
         (P.ROOF_SCALE, P.ROOF_SCALE * P.ROOF_STRETCH)),
    ]
    things += marine_variants(convoy_things())
    things += marine_variants(tunnel_things(PORTAL_Y[0]), start=5)
    things += fence_things(MOUTH_Y[0])
    things += ledge_barrier(MOUTH_Y[0], PORTAL_Y[0])
    things += scatter_things(things)
    things += ledge_things(sectors, things)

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


    for x, y, ang, typ, *args in things:     # optional 5th value: arg0; 6th: height above the floor; 7th arg1; 8th (scale x, y)
        props = {"x": float(x), "y": float(y), "type": typ, "angle": ang,
                 "skill1": True, "skill2": True, "skill3": True, "skill4": True, "skill5": True,
                 "single": True, "coop": True, "dm": True}
        if args and args[0]:
            props["arg0"] = args[0]
        if len(args) > 1:
            props["height"] = float(args[1])
        if len(args) > 2 and args[2]:
            props["arg1"] = args[2]
        if len(args) > 3:
            props["scalex"], props["scaley"] = float(args[3][0]), float(args[3][1])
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
