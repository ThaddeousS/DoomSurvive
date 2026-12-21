"""Build maps/BASEMENT01.wad (UDMF): level B1 under the lobby, the entrance to the parking garage.

Run:  python tools/build/build_basement01.py

The lobby elevator's B1 button brings the player down here (player start 0, in the car; its doors slide open by
themselves: a working elevator's doors open for a player standing in its shut car). The car opens onto an elevator hall with four elevators, its walls painted
orange; the hall opens south onto a raised landing (8 high, yellow railings along its edge, a crosswalk in front)
that looks over the garage's entrance plaza: a drive aisle running east and west, painted stalls, a painted orange
walkway, hanging direction signs, fluorescent tube fixtures, orange columns. The look follows
references/garage/entrance.jpg (its architecture only: no names or signage from it). West of the landing the
garage office (a swing door from the aisle, desks, lockers, a back office). South, straight ahead, the vehicle exit:
a ramp up to a roller shutter jammed shut. The aisle runs on both ways into a parking deck, west and east: stall
rows either side of the lane, abandoned cars (searchable), columns. The battle reached down here too: dead
marines, blood, shot-out lights.
Past the aisle's east end a curved, enclosed ramp tunnel winds down (a half turn, clockwise) to the lower deck, B2:
the same aisle, stall rows and columns 192 units lower, south of the first; no office or elevators down there.
The tunnel is not on the grid: each stretch of it is two triangles whose corners carry their own floor / ceiling
heights (UDMF vertex zfloor / zceiling: the engine slopes a three-sided sector through them), so it runs down
smoothly, and joins the aisles at their east ends (x 1440).

Geometry is a grid of 16-unit cells, each tagged with a region letter (a sector), as tools/build/build_lobby.py does it:
region boundaries become lines; collinear runs are merged and split wherever another line meets them.
The garage floors are one concrete base (SVPKBASE: landing, ramp) with paint on (tools/generate/gen_textures.py paint_over): SVPKFLR
the aisle's dashed centre line on y = 96, SVPKSTL bay lines on x = 0 and 96, SVPKXWK zebra stripes, SVPKWLK orange. All
repeat every 192 units, world-aligned, so the concrete runs on across their edges: stall rows start on multiples of
192 (y), their bays on multiples of 96 (x), and the aisle covers y 0..192.

Once BASEMENT01 is edited in Ultimate Doom Builder, stop running this script.
"""
import math
import os
import random
import struct

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
ROOT = toolpaths.ROOT
OUT = os.path.join(ROOT, "maps", "BASEMENT01.wad")
MAP_NAME = "BASEMENT01"

CELL = 16
X0, X1 = -1456, 1456
Y0, Y1 = -1776, 592

# region -> floor, ceiling, floor tex, ceiling tex, light, wall tex, step tex, special, nospawn
GARAGE = (0, 128, "SVPKFLR", "SVPKCEI", 136, "SVPKWHT", None, 0, False)
REGIONS = {
    "E": (8, 128, "SVPKBASE", "SVCEILA", 152, "SVPKORA", None, 0, False),      # elevator hall (orange walls)
    "A": (8, 120, "SVPKBASE", "SVCEILA", 136, "SVTRIM", None, 0, True),        # elevator door alcoves
    "C": (8, 120, "SVELFLR", "SVELCEI", 144, "SVELCAR", None, 0, True),        # the working car (the arrival)
    "P": (8, 128, "SVPKBASE", "SVPKCEI", 144, "SVPKORA", "SVPKORA", 0, False),  # the raised elevator landing
    "D": (0, 96, "SVFLOOR1", "SVCEILA", 136, "SVTRIM", None, 0, True),         # office doorway, aisle half
    "G": (0, 96, "SVFLOOR1", "SVCEILA", 136, "SVTRIM", None, 0, True),         #   office half
    "O": (0, 112, "SVFLOOR1", "SVCEILA", 144, "SVPKWHT", None, 0, False),      # garage office
    "V": (40, 88, "SVCEILA", "SVCEILA", 140, "SVTRIM", None, 0, True),          # office windows, garage half
    "U": (40, 88, "SVCEILA", "SVCEILA", 140, "SVTRIM", None, 0, True),          #   office half (the glass between)
    "M": (0, 112, "SVFLOOR1", "SVCEILA", 128, "SVPKWHT", None, 0, False),      # its back office
    "L": GARAGE,                                                                 # the drive aisle / lanes
    "X": GARAGE[:2] + ("SVPKXWK",) + GARAGE[3:],                                 # crosswalk
    "W": GARAGE[:2] + ("SVPKWLK",) + GARAGE[3:],                                 # painted orange walkway
    "T": GARAGE[:2] + ("SVPKSTL",) + GARAGE[3:],                                 # parking stall rows
    "R": (0, 128, "SVPKBASE", "SVPKCEI", 120, "SVPKWHT", None, 0, True),        # exit ramp (sloped: Plane_Align)
    "Q": (64, 192, "SVPKBASE", "SVPKCEI", 112, "SVPKWHT", None, 0, True),       # its top, the jammed shutter
}
# the lower deck (B2), at the tunnel's foot: the same garage, LEVEL2_DROP lower and darker
LEVEL2_DROP = 192
GARAGE2 = (-LEVEL2_DROP, 128 - LEVEL2_DROP, "SVPKFLR", "SVPKCEI", 120, "SVPKWHT", None, 0, False)
REGIONS["l"] = GARAGE2                                                          # its drive aisle
REGIONS["t"] = GARAGE2[:2] + ("SVPKSTL",) + GARAGE2[3:]                         # its stall rows
# the stairwell between the decks (STAIR_*): its doorway in the upper south row, two flights and three landings
STAIR_CEIL = 120                       # a stair sector's ceiling over its floor
REGIONS["d"] = (0, 96, "SVPKBASE", "SVCEILA", 128, "SVPKWHT", None, 0, True)     # stair doorway, garage half
REGIONS["g"] = (0, 96, "SVPKBASE", "SVCEILA", 104, "SVPKWHT", None, 0, True)     #   stairwell half
REGIONS["d2"] = (-LEVEL2_DROP, 96 - LEVEL2_DROP, "SVPKBASE", "SVCEILA", 120, "SVPKWHT", None, 0, True)   # bottom doorway, garage half
REGIONS["g2"] = (-LEVEL2_DROP, 96 - LEVEL2_DROP, "SVPKBASE", "SVCEILA", 104, "SVPKWHT", None, 0, True)  #   stairwell half
for _k in range(9):                    # the power room's stairs: "p0" landing, "p1".."p8" steps
    REGIONS["p%d" % _k] = (-LEVEL2_DROP - 12 * _k, -LEVEL2_DROP + STAIR_CEIL, "SVPKBASE", "SVCEILA", 104, "SVPKWHT",
                           "SVSTEP", 0, True)
REGIONS["d3"] = (-LEVEL2_DROP, 96 - LEVEL2_DROP, "SVPKBASE", "SVCEILA", 120, "SVPKWHT", None, 0, True)   # its doorway
REGIONS["g3"] = (-LEVEL2_DROP, 96 - LEVEL2_DROP, "SVPKBASE", "SVCEILA", 104, "SVPKWHT", None, 0, True)
REGIONS["N"] = (-LEVEL2_DROP - 96, -64, "SVPKBASE", "SVPKCEI", 72, "SVPKWHT", None, 0, False)     # the power room
REGIONS["Ng"] = REGIONS["N"]                                                    #   in front of each cage gate
REGIONS["F"] = REGIONS["N"][:8] + (True,)                                       #   inside the cages
REGIONS["k"] = GARAGE[:2] + ("SVPKBASE",) + GARAGE[3:]                         # kept clear in front of it (no bays)
REGIONS["k2"] = GARAGE2[:2] + ("SVPKBASE",) + GARAGE2[3:]                      #   and where it comes out below
STAIR_STEPS = 16                       # 12 high each: 192 down
STAIR_WALL_TOP = 128                   # the stairwell's walls hang their texture from this height, so the concrete
                                       #   runs on unbroken from step to step (offsety per sector)
for _k in range(STAIR_STEPS + 1):      # "S0" the top landing .. "S16" the last step and the bottom landing
    _f = -LEVEL2_DROP * _k // STAIR_STEPS
    _c = STAIR_CEIL - (LEVEL2_DROP // 2 if _k >= STAIR_STEPS // 2 else 0)     # one flat ceiling over each flight
    REGIONS["S%d" % _k] = (_f, _c, "SVPKBASE", "SVCEILA", 96, "SVPKWHT", "SVSTEP", 0, True)
# extra sector properties: the ramp's floor turned to run with its travel (north - south)
SECTOR_EXTRA = {"R": {"rotationfloor": 90.0}, "Q": {"rotationfloor": 90.0}}
SOLID = {"#": None, "|": "SVPKORA"}      # solid cells: wall, column (painted orange)

ELEV_ALCOVES = (-176, -80, 16, 112)    # west x of each 64-wide alcove in the hall's north wall
ELEV_CAR_X = -80                       # the car the player arrives in, behind its alcove
ELEV_CAR_ID = 7                        # line id between that alcove and the car: blocks until the doors open
HALL = (-192, 192, 304, 480)           # elevator hall x0, x1, y0, y1; opens onto the landing x -128..128
LANDING = (-256, 256, 192, 288)
LANDING_GAP = (-64, 64)                # the crosswalk: the only gap in the railing
OFFICE = (-640, -320, 224, 384)
BACK_OFFICE = (-640, -320, 400, 528)
OFFICE_DOOR = (-512, -448)             # in the office's front wall (y 192..224), closes at y 208
OFFICE_DOOR_Y = 208
DOOR_IDS = {OFFICE_DOOR: 1}    # (the stair door: STAIR_DOOR_ID)
# the office's windows onto the garage, sill 40 / head 88: (x0, x1, y0, y1, glass) in the front wall (y 192..224, onto the
# aisle) and the west wall (x -672..-640, onto the west deck's cars); glass None = shot out (broken glass on the floor)
WINDOWS = ((-624, -528, 192, 224, None), (-432, -336, 192, 224, "SVPKGLC"),
           (OFFICE[0] - 32, OFFICE[0], 256, 352, "SVPKGLS"))
GLASS_ALPHA = 0.55
LANE = (0, 192)                        # the drive aisle (y) from x -1440 to 1440
ROWS_N, ROWS_S = (192, 384), (-192, 0) # stall rows (y)
DECK_W, DECK_E = -672, 672             # the parking decks lie west / east of these
RAMP = (-96, 96, -320, 0)              # exit ramp x0, x1, y0, y1 (rises 64 to the south)
RAMP_TOP = -416
COLUMNS = (-1152, -864, -480, 480, 864, 1152)   # centre x of the columns at the stall rows' front edges
SHUTTER_Y = RAMP_TOP
# the stairs down to the lower deck: a stairwell standing in the upper south row (its door at x STAIR_X, the door line on
# STAIR_DOOR_Y, the wall's face on y -144), straight south under the floor: top landing, 8 steps, a landing, 8 steps, a
# landing opening into the lower north row's back (y ROWS2_N[1]). Steps 16 deep.
STAIR_X = (1024, 1088)
STAIR_WALL = (-176, -144)              # the doorway through its front wall
STAIR_DOOR_Y = -160
STAIR_TOP = -224                       # the top landing: y -224..-176
STAIR_FLIGHTS = ((-352, -224), (-528, -400))   # the two flights (y0, y1), 8 steps each; between them the mid landing
STAIR_SHELL = (1008, 1104)             # its walls in the stall row, 16 thick
STAIR_CLEAR = (976, 1136)              # no bays here, above or below (the bay lines on 960 and 1152 stay whole)
STAIR_DOOR_ID = 2
STAIR_BOTTOM_WALL = (-608, -576)       # the bottom door's wall, standing in the lower north row like the top one
STAIR_BOTTOM_DOOR_Y = -592
STAIR_BOTTOM_ID = 3
STAIR_LAMP = 112
# the power room, across the lower aisle from the stairs' bottom door: a door in the lower south row (POWER_WALL, the
# door line POWER_DOOR_Y), a landing and one flight of 8 steps (12 high) down POWER_DROP more, into a room
# (POWER_ROOM) with two chain-link cages of three generators each (POWER_CAGES), their gates on the middle aisle
POWER_WALL = (-1152, -1120)
POWER_DOOR_Y = -1136
POWER_DOOR_ID = 4
POWER_LANDING = -1200                  # the landing: y -1200..-1152; then 8 steps to POWER_FLIGHT_END
POWER_FLIGHT_END = -1328
POWER_DROP = 96
POWER_FLOOR = -LEVEL2_DROP - POWER_DROP
POWER_ROOM = (736, 1376, -1744, -1328)  # x0, x1, y0, y1
POWER_CAGES = ((768, 1008, -1696, -1440, 1008), (1104, 1344, -1696, -1440, 1104))   # x0, x1, y0, y1, gate side x
POWER_GATE = (-1504, -1440)            # the gates (y), at the cages' north end of their aisle sides
POWER_GATE_IDS = {1008: 5, 1104: 6}
POWER_LAMP = 150                       # the room's tubes' light radius (from its height they'd light it all)
GEN_STOPPED, GEN_RUNNING, GEN_SMOKING, GEN_SPARKING = range(4)     # SurvPowerGenerator arg0
POWER_GEN_STATES = {1008: (GEN_STOPPED, GEN_RUNNING, GEN_SPARKING), 1104: (GEN_SMOKING, GEN_STOPPED, GEN_SPARKING)}
                       # the landings' lamps' light radius
LANE2 = (-960, -768)                   # the lower deck's aisle (y), x -1440 to 1440; multiples of 192 like the first
ROWS2_N, ROWS2_S = (-768, -576), (-1152, -960)
COLUMNS2 = (-1152, -864, -480, -192, 192, 480, 864, 1152)
# the ramp tunnel: from the aisle's east end (x TUNNEL_X, y LANE) east TUNNEL_STRAIGHT, a half turn clockwise about
# (TUNNEL_X + TUNNEL_STRAIGHT, TUNNEL_CY) at centreline radius TUNNEL_R, then west TUNNEL_STRAIGHT into LANE2
TUNNEL_X = 1440
TUNNEL_STRAIGHT = 128
TUNNEL_HW = (LANE[1] - LANE[0]) // 2
TUNNEL_CY = (LANE[0] + LANE2[1]) // 2                # -384: the turn's centre, halfway between the lanes
TUNNEL_R = (LANE[0] + LANE[1]) // 2 - TUNNEL_CY                 # 480
TUNNEL_ARC_STEPS = 36                  # stretches in the half turn (5 degrees each)
TUNNEL_STRAIGHT_STEPS = 2
TUNNEL_CEIL = 128                      # its height over the floor, as the garage's
TUNNEL_LIGHT = 112
TUNNEL_WALL, TUNNEL_FLOOR, TUNNEL_CEILING = "SVPKWHT", "SVPKBASE", "SVPKCEI"


def tunnel_sections():
    """The tunnel's cross-sections in order, top to bottom: (inner point, outer point, floor height, centre, angle).
    Inner = the side toward the turn's centre (the right, going down)."""
    import math
    cs = []                                # (centre x, centre y, direction angle in degrees)
    sx = TUNNEL_X + TUNNEL_STRAIGHT
    top_y, low_y = (LANE[0] + LANE[1]) / 2, (LANE2[0] + LANE2[1]) / 2
    for i in range(TUNNEL_STRAIGHT_STEPS + 1):
        cs.append((TUNNEL_X + TUNNEL_STRAIGHT * i / TUNNEL_STRAIGHT_STEPS, top_y, 0.0))
    for i in range(1, TUNNEL_ARC_STEPS + 1):
        th = math.radians(90 - 180 * i / TUNNEL_ARC_STEPS)
        cs.append((sx + TUNNEL_R * math.cos(th), TUNNEL_CY + TUNNEL_R * math.sin(th), math.degrees(th) - 90))
    for i in range(1, TUNNEL_STRAIGHT_STEPS + 1):
        cs.append((sx - TUNNEL_STRAIGHT * i / TUNNEL_STRAIGHT_STEPS, low_y, 180.0))
    dist = [0.0]
    for (ax, ay, _), (bx, by, _) in zip(cs, cs[1:]):
        dist.append(dist[-1] + math.hypot(bx - ax, by - ay))
    out = []
    for (x, y, a), d in zip(cs, dist):
        r = math.radians(a)
        rx, ry = math.sin(r), -math.cos(r)              # right of the direction of travel
        inner = (round(x + TUNNEL_HW * rx, 3), round(y + TUNNEL_HW * ry, 3))
        outer = (round(x - TUNNEL_HW * rx, 3), round(y - TUNNEL_HW * ry, 3))
        inner, outer = (tuple(int(v) if v == int(v) else v for v in p) for p in (inner, outer))
        out.append((inner, outer, -LEVEL2_DROP * d / dist[-1], (x, y), a % 360))
    return out


TUNNEL_PAINT = "SVPKLIN"                # the centre line's dashes: floor pieces painted white all over
TUNNEL_LINE_HW = 2                      # the line is 4 wide, as the aisles' (gen_textures SVPKFLR)
TUNNEL_DASH = 96                        # about one dash and one gap, as the aisles'; stretched to fit the tunnel


def tunnel_slices():
    """The tunnel floor cut up for its dashed centre line: the cross-sections of tunnel_sections() plus one at each end
    of every dash, by distance along the centreline. Each: (points across from the inner wall to the outer: inner, the
    line's right edge, its left edge, outer; floor height; whether the line is painted from here to the next). A dash is
    centred on both ends, where the aisles' lines have one (x 1440 is a multiple of 96), so the line runs on into the
    tunnel and out of it."""
    import math
    arc = math.pi * TUNNEL_R
    total = 2 * TUNNEL_STRAIGHT + arc
    top_y, low_y = (LANE[0] + LANE[1]) / 2, (LANE2[0] + LANE2[1]) / 2
    sx = TUNNEL_X + TUNNEL_STRAIGHT

    def path(d):                                   # centre and direction of travel (degrees) d along the centreline
        if d <= TUNNEL_STRAIGHT:
            return TUNNEL_X + d, top_y, 0.0
        if d >= TUNNEL_STRAIGHT + arc:
            return sx - (d - TUNNEL_STRAIGHT - arc), low_y, 180.0
        th = math.pi / 2 - (d - TUNNEL_STRAIGHT) / TUNNEL_R
        return sx + TUNNEL_R * math.cos(th), TUNNEL_CY + TUNNEL_R * math.sin(th), math.degrees(th) - 90

    stops = [TUNNEL_STRAIGHT * i / TUNNEL_STRAIGHT_STEPS for i in range(TUNNEL_STRAIGHT_STEPS)]
    stops += [TUNNEL_STRAIGHT + arc * i / TUNNEL_ARC_STEPS for i in range(TUNNEL_ARC_STEPS)]
    stops += [TUNNEL_STRAIGHT + arc + TUNNEL_STRAIGHT * i / TUNNEL_STRAIGHT_STEPS for i in range(TUNNEL_STRAIGHT_STEPS + 1)]
    n = max(1, round(total / TUNNEL_DASH))
    period = total / n
    dashes = [k * period + s * period / 4 for k in range(n + 1) for s in (-1, 1)]
    for d in dashes:
        if 0 < d < total and all(abs(d - e) > 2 for e in stops):
            stops.append(d)
    stops.sort()
    out = []
    for i, d in enumerate(stops):
        x, y, a = path(d)
        r = math.radians(a)
        rx, ry = math.sin(r), -math.cos(r)              # right of the direction of travel
        pts = []
        for off in (TUNNEL_HW, TUNNEL_LINE_HW, -TUNNEL_LINE_HW, -TUNNEL_HW):
            p = (round(x + off * rx, 3), round(y + off * ry, 3))
            pts.append(tuple(int(v) if v == int(v) else v for v in p))
        mid = (d + stops[i + 1]) / 2 if i + 1 < len(stops) else d
        out.append((pts, -LEVEL2_DROP * d / total, (mid + period / 4) % period < period / 2))
    return out


def stall_row(cx, cy):
    if ROWS_N[0] <= cy < ROWS_N[1] and (-1440 <= cx < DECK_W or 288 <= cx < 1440):
        return True
    return ROWS_S[0] <= cy < ROWS_S[1] and -1440 <= cx < 1440 and not RAMP[0] - 16 <= cx < RAMP[1] + 16


def stair_region(cx, cy):
    """The stairwell's cells: its doorway, landings and steps; None outside it."""
    if not STAIR_X[0] <= cx < STAIR_X[1]:
        return None
    if STAIR_WALL[0] <= cy < STAIR_WALL[1]:
        return "d" if cy >= STAIR_DOOR_Y else "g"
    if STAIR_TOP <= cy < STAIR_WALL[0]:
        return "S0"
    (f1, f1_top), (f2, f2_top) = STAIR_FLIGHTS
    n = (f1_top - f1) // CELL                                     # steps per flight
    if f1 <= cy < STAIR_TOP:
        return "S%d" % ((f1_top - cy) // CELL + 1)
    if f2_top <= cy < f1:
        return "S%d" % n                                          # the mid landing
    if f2 <= cy < f2_top:
        return "S%d" % (n + (f2_top - cy) // CELL + 1)
    if ROWS2_N[1] <= cy < f2:
        return "S%d" % STAIR_STEPS                               # the bottom landing
    if STAIR_BOTTOM_WALL[0] <= cy < STAIR_BOTTOM_WALL[1]:
        return "g2" if cy >= STAIR_BOTTOM_DOOR_Y else "d2"
    return None


def power_region(cx, cy):
    """The power room's cells (its door, stairs, room, cages); None outside it, "#" for its walls in the stall row."""
    if STAIR_X[0] <= cx < STAIR_X[1]:
        if POWER_WALL[0] <= cy < POWER_WALL[1]:
            return "d3" if cy >= POWER_DOOR_Y else "g3"
        if POWER_LANDING <= cy < POWER_WALL[0]:
            return "p0"
        if POWER_FLIGHT_END <= cy < POWER_LANDING:
            return "p%d" % ((POWER_LANDING - cy) // CELL + 1)
    if STAIR_SHELL[0] <= cx < STAIR_SHELL[1] and POWER_WALL[0] <= cy < POWER_WALL[1]:
        return "#"
    x0, x1, y0, y1 = POWER_ROOM
    if x0 <= cx < x1 and y0 <= cy < y1:
        for cx0, cx1, cy0, cy1, gx in POWER_CAGES:
            if cx0 <= cx < cx1 and cy0 <= cy < cy1:
                return "F"
            if POWER_GATE[0] <= cy < POWER_GATE[1] and (gx <= cx < gx + CELL if gx == cx1 else gx - CELL <= cx < gx):
                return "Ng"
        return "N"
    return None


def region_at(x, y):
    cx, cy = x + CELL / 2, y + CELL / 2
    st = stair_region(cx, cy) or power_region(cx, cy)
    if st:
        return st
    if STAIR_SHELL[0] <= cx < STAIR_SHELL[1] and ROWS_S[0] <= cy < STAIR_WALL[1]:
        return "#"                                                # the stairwell's walls in the stall row
    if STAIR_SHELL[0] <= cx < STAIR_SHELL[1] and STAIR_BOTTOM_WALL[0] <= cy < STAIR_BOTTOM_WALL[1]:
        return "#"                                                #   and in the lower one, round the bottom door
    if ELEV_CAR_X <= cx < ELEV_CAR_X + 64 and HALL[3] + 32 <= cy < HALL[3] + 96:
        return "C"
    for ax in ELEV_ALCOVES:
        if ax <= cx < ax + 64 and HALL[3] <= cy < HALL[3] + 32:
            return "A"
    if HALL[0] <= cx < HALL[1] and HALL[2] <= cy < HALL[3]:
        return "E"
    if -128 <= cx < 128 and LANDING[3] <= cy < HALL[2]:          # the hall's wide opening
        return "E"
    if LANDING[0] <= cx < LANDING[1] and LANDING[2] <= cy < LANDING[3]:
        return "P"
    for x0, x1, y0, y1, _ in WINDOWS:
        if x0 <= cx < x1 and y0 <= cy < y1:
            if y1 - y0 == 32:                              # front wall: V on the aisle side (south)
                return "V" if cy < y0 + 16 else "U"
            return "V" if cx < x0 + 16 else "U"            # west wall: V on the deck side (west)
    if OFFICE_DOOR[0] <= cx < OFFICE_DOOR[1] and LANE[1] <= cy < OFFICE[2]:
        return "D" if cy < OFFICE_DOOR_Y else "G"
    if OFFICE[0] <= cx < OFFICE[1] and OFFICE[2] <= cy < OFFICE[3]:
        return "O"
    if -400 <= cx < -352 and OFFICE[3] <= cy < BACK_OFFICE[2]:   # doorway to the back office
        return "O"
    if BACK_OFFICE[0] <= cx < BACK_OFFICE[1] and BACK_OFFICE[2] <= cy < BACK_OFFICE[3]:
        return "M"
    if RAMP[0] <= cx < RAMP[1] and RAMP[2] <= cy < RAMP[3]:
        return "R"
    if RAMP[0] <= cx < RAMP[1] and RAMP_TOP <= cy < RAMP[2]:
        return "Q"
    if stall_row(cx, cy):
        for c in COLUMNS:
            if c - 16 <= cx < c + 16 and (ROWS_N[0] <= cy < ROWS_N[0] + 32 or ROWS_S[1] - 32 <= cy < ROWS_S[1]):
                return "|"
        return "k" if STAIR_CLEAR[0] <= cx < STAIR_CLEAR[1] and cy < ROWS_S[1] else "T"
    if -1440 <= cx < 1440 and LANE[0] <= cy < LANE[1]:
        if LANDING_GAP[0] <= cx < LANDING_GAP[1]:
            return "X"
        if cy >= LANE[1] - 32 and (DECK_W <= cx < LANDING[0] or LANDING[1] <= cx < DECK_E):
            return "W"
        return "L"
    if -1440 <= cx < 1440 and (ROWS2_N[0] <= cy < ROWS2_N[1] or ROWS2_S[0] <= cy < ROWS2_S[1]):   # the lower deck
        for c in COLUMNS2:
            if c - 16 <= cx < c + 16 and (ROWS2_N[0] <= cy < ROWS2_N[0] + 32 or ROWS2_S[1] - 32 <= cy < ROWS2_S[1]):
                return "|"
        return "k2" if STAIR_CLEAR[0] <= cx < STAIR_CLEAR[1] else "t"
    if -1440 <= cx < 1440 and LANE2[0] <= cy < LANE2[1]:
        return "l"
    return "#"


# --- things -----------------------------------------------------------------
PLAYER = 1
LOCKER, CORPSE, DESK, COMPUTER, SCRAP, FOOD, CLEAN_WATER = 20002, 20003, 20007, 20008, 20010, 20014, 20015
WIRING, TRASH_CAN, PLANKS = 20019, 20022, 20024
OFFICE_CHAIR, LOBBY_CHAIR, PLANT = 20062, 20063, 20065
ELEV_DOOR, ELEV_PANEL, SWING_DOOR, ELEV_BUTTONS = 20067, 20068, 20073, 20106
ELECTRONICS, PLASTIC, GLASS = 20098, 20100, 20101
CEILING_LIGHT = 20107
DEAD_MARINE, GIBBED_MARINE, GIBS, BLOOD_POOL, BRAINS = 20109, 20110, 20111, 20112, 20113
CAR, PAY_STATION, HANGING_SIGN, RAILING, BOLLARD, TUBE_LIGHT, AMBIENCE, SHUTTER, STAIR_RAIL, POWER_GENERATOR, ELECTRICAL_BOX = range(20131, 20142)
FENCE, FENCE_END_POST = 20083, 9
MARINE = 20181                              # the armed marine (actors/npc/marine.zs): fights by night, comes back here
LAMP_PANEL, LAMP_EMERGENCY, LAMP_CAR = 0, 1, 2
LAMP_STEADY, LAMP_FLICKER, LAMP_OFF = 0, 1, 2
SIGN_ELEVATORS, SIGN_PARKING_W, SIGN_PARKING_E, SIGN_EXIT, SIGN_OFFICE, SIGN_LEVEL, SIGN_STAIRS, SIGN_STAIRS_UP, SIGN_POWER = range(9)
# HANGING_SIGN 1 reads "< PARKING" on its front, 2 "PARKING >"; seen from behind the arrows swap, so both point the
# same way in the world. Facing north (90) a viewer looks south at the front: '>' points west.
CAR_COUPE, CAR_SPORT, CAR_LONG = 0, 1, 2      # SurvParkedCar arg0 (the body); arg1 its paint, 0-4:
CAR_COLOURS = 5                               #   white, blue, red, gray, black
CAR_HALF = (80, 84, 88)                     # half their lengths (SurvParkedCar.LENGTHS)
CAR_N_NOSE, CAR_S_NOSE = 380, -188         # where a car's nose stops in the north / south stall rows (nose in)


def lamp(x, y, kind, mode, size=0):
    """A SurvCeilingLight; size = its light radius (0: from the room's height)."""
    return (x, y, 0, CEILING_LIGHT, kind, None, mode, size)


def tube(x, y, mode=LAMP_STEADY, angle=0, size=0):
    """A SurvTubeLight; size = its light radius (0: from the room's height)."""
    return (x, y, angle, TUBE_LIGHT, 0, None, mode, size)


def chair_row(x0, y0, dx, dy, n, angle):
    import math
    a = math.radians(angle)
    right = (-math.sin(a), math.cos(a))
    seats = [(x0 + i * dx, y0 + i * dy) for i in range(n)]
    end = max(seats, key=lambda p: p[0] * right[0] + p[1] * right[1])
    return [(x, y, angle, LOBBY_CHAIR, 1 if (x, y) == end else 0) for x, y in seats]


def elevator_things():
    t = [(ELEV_CAR_X + 32, HALL[3] + 64, 270, PLAYER, 0)]
    variants = {-176: 1, -80: 0, 16: 0, 112: 2}
    for ax in ELEV_ALCOVES:
        working = ax == ELEV_CAR_X
        t.append((ax + 32, HALL[3] + 31, 270, ELEV_DOOR, variants[ax], None, ELEV_CAR_ID if working else 0))
        if ax + 80 < HALL[1]:
            t.append((ax + 80, HALL[3] - 1, 270, ELEV_PANEL, 0, 40))
    t.append((ELEV_CAR_X + 63, HALL[3] + 48, 180, ELEV_BUTTONS, 0, 36))
    t.append(lamp(ELEV_CAR_X + 32, HALL[3] + 64, LAMP_CAR, LAMP_STEADY))
    t += [lamp(-96, 400, LAMP_PANEL, LAMP_STEADY), lamp(96, 400, LAMP_PANEL, LAMP_FLICKER)]
    t.append((0, 330, 90, HANGING_SIGN, SIGN_LEVEL))                  # read by whoever steps out of the car
    t += chair_row(176, 336, 0, 24, 3, 180)                           # a bench of seats along the east wall
    t += [(-176, 320, 30, PLANT, 1), (184, 448, 0, TRASH_CAN, 0), (-176, 464, 0, PLANT, 2)]
    t += [(-140, 372, 0, CORPSE, 2), (-120, 352, 0, BLOOD_POOL, 0), (60, 420, 0, GIBS, 1)]
    return t


def landing_things():
    t = [(x, LANDING[2] + 2, 270, RAILING, 0) for x in (-224, -160, -96, 96, 160, 224)]
    t += [(-232, 268, 270, PAY_STATION, 0), (232, 268, 270, PAY_STATION, 0)]
    t.append((0, 216, 270, HANGING_SIGN, SIGN_ELEVATORS))
    t += [tube(-160, 240), tube(160, 240, LAMP_FLICKER)]
    t += [(-60, 250, 0, DEAD_MARINE, 4), (-40, 230, 0, BLOOD_POOL, 2), (150, 220, 0, ELECTRONICS, 0)]
    return t


def office_things():
    t = [(sum(OFFICE_DOOR) // 2, OFFICE_DOOR_Y, 270, SWING_DOOR, DOOR_IDS[OFFICE_DOOR])]
    t.append((sum(OFFICE_DOOR) // 2, 172, 270, HANGING_SIGN, SIGN_OFFICE))
    t += [(OFFICE_DOOR[0] - 16, 172, 0, BOLLARD, 0), (OFFICE_DOOR[1] + 16, 172, 0, BOLLARD, 0)]
    # the front office: two desks facing the door, chairs behind them, lockers on the west wall, a computer
    t += [(-580, 300, 270, DESK, 0), (-580, 334, 270, OFFICE_CHAIR, 0),
          (-410, 300, 270, DESK, 0), (-404, 336, 230, OFFICE_CHAIR, 1),
          (-338, 362, 180, COMPUTER, 0)]
    t += [(OFFICE[1] - 13, y, 180, LOCKER, 0) for y in (252, 276, 300)]   # east wall: the west one has the window
    t += [(-342, 330, 90, TRASH_CAN, 0), (-624, 240, 45, PLANT, 1)]
    # the shot-out window: its glass on the office floor (blown in) and a little outside
    t += [(-600, 236, 0, GLASS, 0), (-566, 244, 0, GLASS, 0), (-548, 182, 0, GLASS, 0)]
    t += [(-500, 250, 0, BLOOD_POOL, 1), (-470, 262, 0, PLASTIC, 0)]
    # the back office: the manager's desk, a dead marine who hid in here
    t += [(-480, 470, 270, DESK, 0), (-480, 504, 270, OFFICE_CHAIR, 0), (-620, 506, 0, COMPUTER, 0),
          (BACK_OFFICE[1] - 13, 500, 180, LOCKER, 0), (-560, 430, 0, CORPSE, 7), (-540, 446, 0, BLOOD_POOL, 0),
          (-360, 430, 0, FOOD, 0)]
    t += [lamp(-480, 300, LAMP_PANEL, LAMP_STEADY), lamp(-480, 464, LAMP_PANEL, LAMP_FLICKER)]
    return t


def garage_things():
    t = []
    # signs over the aisle and the exit
    t += [(-320, 96, 90, HANGING_SIGN, SIGN_PARKING_E), (320, 96, 90, HANGING_SIGN, SIGN_PARKING_W),
          (0, 16, 90, HANGING_SIGN, SIGN_EXIT)]
    t += [(RAMP[0] + 12, 12, 0, BOLLARD, 0), (RAMP[1] - 12, 12, 0, BOLLARD, 0)]
    t.append((0, SHUTTER_Y + 8, 90, SHUTTER, 0))
    t.append(lamp(0, -360, LAMP_EMERGENCY, LAMP_STEADY))
    t += [tube(0, -160, LAMP_FLICKER, 90)]
    # tube fixtures: along the aisle and over the stall rows; some shot up, some dead
    rng = random.Random(11)
    for x in range(-1344, 1345, 192):
        if abs(x) < 100:
            continue
        r = rng.random()
        t.append(tube(x, 96, LAMP_FLICKER if r < 0.15 else LAMP_OFF if r < 0.25 else LAMP_STEADY))
    for x in range(-1296, 1297, 288):
        for y, ok in ((288, lambda x: x < DECK_W or x > 288), (-96, lambda x: abs(x) > 160)):
            if ok(x):
                r = rng.random()
                t.append(tube(x, y, LAMP_FLICKER if r < 0.15 else LAMP_OFF if r < 0.3 else LAMP_STEADY, 90))
    # cars: about half the bays taken, nose in
    bays = [(x + 48, CAR_N_NOSE, 90) for x in range(-1440, DECK_W, 96)] + [(x + 48, CAR_N_NOSE, 90) for x in range(288, 1440, 96)]
    bays += [(x + 48, CAR_S_NOSE, 270) for x in range(-1440, 1440, 96) if x + 96 <= RAMP[0] - 16 or x >= RAMP[1] + 16]
    for x, nose, a in bays:
        r = rng.random()
        if r < 0.52 and not STAIR_CLEAR[0] <= x < STAIR_CLEAR[1]:
            v = CAR_COUPE if r < 0.17 else CAR_SPORT if r < 0.35 else CAR_LONG
            y = nose - CAR_HALF[v] if a == 90 else nose + CAR_HALF[v]
            paint = rng.randrange(CAR_COLOURS)
            t.append((x, y + rng.uniform(-3, 0), a + rng.uniform(-4, 4), CAR, v, None, paint))
    # the fighting: dead marines, gore, what they dropped
    t += [(-860, 80, 0, DEAD_MARINE, 0), (-840, 110, 0, BLOOD_POOL, 1), (-1210, 140, 0, GIBBED_MARINE, 1),
          (700, 60, 0, DEAD_MARINE, 7), (730, 90, 0, BLOOD_POOL, 2), (1100, 40, 0, CORPSE, 3),
          (1080, 60, 0, BLOOD_POOL, 0), (380, -40, 0, GIBS, 2), (-260, 40, 0, CORPSE, 5), (-280, 60, 0, BLOOD_POOL, 1),
          (-1390, -40, 0, GIBS, 0), (1380, 160, 0, DEAD_MARINE, 2)]
    t += [(-700, 150, 0, SCRAP, 0), (540, 40, 0, ELECTRONICS, 0), (-1000, 30, 0, CLEAN_WATER, 0),
          (1250, 120, 0, PLANKS, 0), (900, 150, 0, WIRING, 0), (-420, 120, 0, PLASTIC, 0)]
    return t


def tunnel_things():
    secs = tunnel_sections()
    t = []
    for i in range(2, len(secs) - 1, 5):                       # tube fixtures down the middle, along the way
        (x, y), a = secs[i][3], secs[i][4]
        t.append(tube(round(x), round(y), LAMP_OFF if i in (17, 27) else LAMP_FLICKER if i == 22 else LAMP_STEADY, round(a)))
    def at(i, side, d):                                        # a spot d units off the centreline (+ = inner side)
        import math
        (x, y), a = secs[i][3], math.radians(secs[i][4])
        return round(x + d * math.sin(a)), round(y - d * math.cos(a))
    t += [at(14, 0, 50) + (0, DEAD_MARINE, 6), at(15, 0, 30) + (0, BLOOD_POOL, 1), at(24, 0, -60) + (0, GIBS, 0),
          at(30, 0, 40) + (0, SCRAP, 0)]
    return t


def level2_things():
    t = []
    mid = sum(LANE2) // 2
    t.append((TUNNEL_X - 64, mid, 180, HANGING_SIGN, SIGN_EXIT))       # the way back up, read driving east
    t += [(-320, mid, 90, HANGING_SIGN, SIGN_PARKING_E), (320, mid, 90, HANGING_SIGN, SIGN_PARKING_W)]
    rng = random.Random(23)
    for x in range(-1344, 1345, 192):                                    # darker than upstairs: more shot out
        r = rng.random()
        t.append(tube(x, mid, LAMP_FLICKER if r < 0.2 else LAMP_OFF if r < 0.4 else LAMP_STEADY))
    for x in range(-1296, 1297, 288):
        for y in (ROWS2_N[0] + 96, ROWS2_S[0] + 96):
            r = rng.random()
            t.append(tube(x, y, LAMP_FLICKER if r < 0.15 else LAMP_OFF if r < 0.4 else LAMP_STEADY, 90))
    bays = [(x + 48, ROWS2_N[1] - 4, 90) for x in range(-1440, 1440, 96)]
    bays += [(x + 48, ROWS2_S[0] + 4, 270) for x in range(-1440, 1440, 96)]
    for x, nose, a in bays:
        r = rng.random()
        if r < 0.45 and not STAIR_CLEAR[0] <= x < STAIR_CLEAR[1]:
            v = CAR_COUPE if r < 0.15 else CAR_SPORT if r < 0.3 else CAR_LONG
            y = nose - CAR_HALF[v] if a == 90 else nose + CAR_HALF[v]
            t.append((x, y + rng.uniform(-3, 0), a + rng.uniform(-4, 4), CAR, v, None, rng.randrange(CAR_COLOURS)))
    # the marines got this far: a last stand at the deck's dead end, west
    t += [(-1380, mid + 50, 0, DEAD_MARINE, 1), (-1360, mid + 70, 0, BLOOD_POOL, 0), (-1330, mid - 40, 0, CORPSE, 8),
          (-1310, mid - 20, 0, BLOOD_POOL, 2), (-1250, mid + 10, 0, GIBBED_MARINE, 2), (-1200, mid - 60, 0, GIBS, 1),
          (-600, mid + 30, 0, DEAD_MARINE, 5), (-580, mid + 50, 0, BLOOD_POOL, 1), (420, mid - 50, 0, GIBS, 2),
          (1000, mid + 40, 0, CORPSE, 4), (1020, mid + 60, 0, BLOOD_POOL, 0)]
    t += [(-1290, mid + 70, 0, CLEAN_WATER, 0), (-1270, mid - 70, 0, FOOD, 0), (-200, mid - 30, 0, SCRAP, 0),
          (700, mid + 60, 0, ELECTRONICS, 0), (1200, mid - 50, 0, PLASTIC, 0)]
    return t


def stair_things():
    """The stairwell: its steel doors (pushed from the garage, top and bottom), a STAIRS sign hanging in front of it, lamps on the landings."""
    x = sum(STAIR_X) // 2
    t = [(x, STAIR_DOOR_Y, 90, SWING_DOOR, STAIR_DOOR_ID, None, 2)]              # arg1 2: the steel leaf
    t.append((x, STAIR_BOTTOM_DOOR_Y, 270, SWING_DOOR, STAIR_BOTTOM_ID, None, 2)) # pushed from the lower deck
    t.append((x, STAIR_WALL[1] + 20, 90, HANGING_SIGN, SIGN_STAIRS))
    t.append((x, STAIR_BOTTOM_WALL[0] - 20, 270, HANGING_SIGN, SIGN_STAIRS_UP))  # and over the bottom door: up from here
    t += [(STAIR_X[0] - 32, STAIR_WALL[1] + 12, 0, BOLLARD, 0), (STAIR_X[1] + 32, STAIR_WALL[1] + 12, 0, BOLLARD, 0)]
    t += [lamp(x, (STAIR_TOP + STAIR_WALL[0]) // 2, LAMP_PANEL, LAMP_STEADY, STAIR_LAMP),       # small: the shaft is narrow
          lamp(x, (STAIR_FLIGHTS[0][0] + STAIR_FLIGHTS[1][1]) // 2, LAMP_PANEL, LAMP_FLICKER, STAIR_LAMP),
          lamp(x, (STAIR_FLIGHTS[1][0] + ROWS2_N[1]) // 2, LAMP_PANEL, LAMP_STEADY, STAIR_LAMP)]
    for y0, y1 in STAIR_FLIGHTS:                                                  # handrails down both walls
        mid = (y0 + y1) / 2 + 0.5                                                 # just on the upper step: its floor is
        t += [(STAIR_X[0] + 1, mid, 0, STAIR_RAIL, 0, None),                       #   the nosing line's height here
              (STAIR_X[1] - 1, mid, 180, STAIR_RAIL, 1, None)]
    t += [(x - 14, STAIR_FLIGHTS[1][0] - 28, 0, BLOOD_POOL, 2), (x + 12, (STAIR_FLIGHTS[0][0] + STAIR_FLIGHTS[1][1]) // 2, 0, SCRAP, 0)]
    return t


def power_things():
    """The power room: its door and POWER sign, the cages' fences (models on the blocking lines) and gates, six
    generators, lights, a little of the fighting."""
    x = sum(STAIR_X) // 2
    t = [(x, POWER_DOOR_Y, 90, SWING_DOOR, POWER_DOOR_ID, None, 2),
         (x, POWER_WALL[1] + 20, 90, HANGING_SIGN, SIGN_POWER)]
    fence_len = {240: (60, 1), 256: (64, 0), 192: (64, 0)}                   # side length -> model length, FENCE_LENGTHS index
    for cx0, cx1, cy0, cy1, gx in POWER_CAGES:
        g0, g1 = POWER_GATE
        # each cage's fence counter-clockwise from above (fronts face out), leaving the gate open
        if gx == cx1:
            runs = [((cx0, cy0), (cx1, cy0)), ((cx1, cy0), (cx1, g0)), ((cx1, cy1), (cx0, cy1)), ((cx0, cy1), (cx0, cy0))]
            ends = [(cx1, g0)]
        else:
            runs = [((cx0, g0), (cx0, cy0)), ((cx0, cy0), (cx1, cy0)), ((cx1, cy0), (cx1, cy1)), ((cx1, cy1), (cx0, cy1))]
            ends = [(cx0, cy1)]
        for i, ((x0, y0), (x1, y1)) in enumerate(runs):
            length = abs(x1 - x0) + abs(y1 - y0)
            seg, gi = fence_len[length]
            ang = round(math.degrees(math.atan2(y1 - y0, x1 - x0))) - 90
            n = length // seg
            for k in range(n):
                kind = 2 if (i == 2 and k == 1) else 0                         # one RESTRICTED sign a cage
                t.append((x0 + (x1 - x0) * k // n, y0 + (y1 - y0) * k // n, ang % 360, FENCE, gi * 3 + kind))
        t += [(ex, ey, 0, FENCE, FENCE_END_POST) for ex, ey in ends]
        # the gate: hinged on the fence, pushed from the aisle
        t.append((gx, sum(POWER_GATE) // 2, 0 if gx == cx1 else 180, SWING_DOOR, POWER_GATE_IDS[gx], None, 4))
        for k in range(3):                                                     # three generators side by side
            t.append((cx0 + 40 + 80 * k, -1600, 90, POWER_GENERATOR, POWER_GEN_STATES[gx][k]))
    x0, x1, y0, y1 = POWER_ROOM
    for lx in (832, 1056, 1280):                                               # tube fixtures over the cages and aisle
        for ly in (-1392, -1568):
            mode = {(1280, -1392): LAMP_FLICKER, (832, -1568): LAMP_OFF, (1280, -1568): LAMP_OFF}.get((lx, ly), LAMP_STEADY)
            t.append(tube(lx, ly, mode, 90, POWER_LAMP))                       # dim: half out or flickering, small lights
    t += [lamp(x, (POWER_LANDING + POWER_WALL[0]) // 2, LAMP_PANEL, LAMP_STEADY, STAIR_LAMP)]
    t += [(1086, -1612, 0, DEAD_MARINE, 3), (1070, -1596, 0, BLOOD_POOL, 1), (800, -1380, 0, CORPSE, 6),
          (820, -1400, 0, BLOOD_POOL, 2), (1330, -1720, 0, GIBS, 1), (1200, -1370, 0, SCRAP, 0),
          (1020, -1640, 0, ELECTRONICS, 0), (760, -1720, 0, WIRING, 0)]
    # the last stand in here: kept off the generators, fences, gates, the floor conduits (x of each generator south of it,
    # the lanes along the south wall) and the foot of the stairs
    t += [(1056, -1468, 0, DEAD_MARINE, 7), (1072, -1488, 0, BLOOD_POOL, 0), (1082, -1560, 0, GIBBED_MARINE, 2),
          (1080, -1705, 0, BRAINS, 0), (1300, -1352, 0, DEAD_MARINE, 1), (1320, -1372, 0, BLOOD_POOL, 2),
          (930, -1400, 0, GIBS, 1), (1185, -1410, 0, GIBBED_MARINE, 0), (1150, -1352, 0, CORPSE, 2),
          (850, -1500, 0, DEAD_MARINE, 5), (870, -1520, 0, BLOOD_POOL, 1), (940, -1470, 0, GIBS, 2),
          (920, -1675, 0, BRAINS, 1), (1250, -1480, 0, DEAD_MARINE, 8), (1270, -1500, 0, BLOOD_POOL, 0),
          (1184, -1478, 0, GIBS, 0), (850, -1716, 0, BLOOD_POOL, 2), (1264, -1675, 0, GIBBED_MARINE, 1)]
    t.append((1059, y0 + 8, 90, ELECTRICAL_BOX, 1))                            # against the south wall, conduits to the ceiling and
                                                                               # along the floor from each generator (arg0 1: props_exact FEED_*)
    t.append((1040, y0 + 72, 270, MARINE, 0))                                  # in front of its lamps (on its right door), looking at them
    return t


def build_things():
    return (elevator_things() + landing_things() + office_things() + garage_things() + tunnel_things() + level2_things()
            + stair_things() + power_things())


# --- geometry -----------------------------------------------------------------
def main():
    cols, rows = (X1 - X0) // CELL, (Y1 - Y0) // CELL
    grid = [[region_at(X0 + c * CELL, Y0 + r * CELL) for c in range(cols)] for r in range(rows)]

    def reg(c, r):
        return grid[r][c] if 0 <= c < cols and 0 <= r < rows else "#"

    def solid(ch):
        return ch in SOLID

    # unit edges between a sector and another sector or a solid cell (solid against solid: nothing)
    vert_edges, horz_edges = {}, {}
    for r in range(rows):
        for c in range(cols + 1):
            a, b = reg(c - 1, r), reg(c, r)                  # west, east
            if a == b or (solid(a) and solid(b)):
                continue
            x, y0, y1 = X0 + c * CELL, Y0 + r * CELL, Y0 + (r + 1) * CELL
            vert_edges[(x, y0)] = (b, a, (x, y0), (x, y1)) if not solid(b) else (a, b, (x, y1), (x, y0))
    for r in range(rows + 1):
        for c in range(cols):
            a, b = reg(c, r - 1), reg(c, r)                  # south, north
            if a == b or (solid(a) and solid(b)):
                continue
            y, x0, x1 = Y0 + r * CELL, X0 + c * CELL, X0 + (c + 1) * CELL
            horz_edges[(y, x0)] = (a, b, (x0, y), (x1, y)) if not solid(a) else (b, a, (x1, y), (x0, y))

    vpts = {p for e in vert_edges.values() for p in (e[2], e[3])}
    hpts = {p for e in horz_edges.values() for p in (e[2], e[3])}

    lines = []
    for (x, y0), e in sorted(vert_edges.items()):
        if (x, y0 - CELL) in vert_edges and vert_edges[(x, y0 - CELL)][:2] == e[:2] and (x, y0) not in hpts:
            continue
        y1 = y0 + CELL
        while (x, y1) in vert_edges and vert_edges[(x, y1)][:2] == e[:2] and (x, y1) not in hpts:
            y1 += CELL
        front, back = e[:2]
        lines.append((front, back, (x, y0), (x, y1)) if e[2][1] < e[3][1] else (front, back, (x, y1), (x, y0)))
    for (y, x0), e in sorted(horz_edges.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        if (y, x0 - CELL) in horz_edges and horz_edges[(y, x0 - CELL)][:2] == e[:2] and (x0, y) not in vpts:
            continue
        x1 = x0 + CELL
        while (y, x1) in horz_edges and horz_edges[(y, x1)][:2] == e[:2] and (x1, y) not in vpts:
            x1 += CELL
        front, back = e[:2]
        lines.append((front, back, (x0, y), (x1, y)) if e[2][0] < e[3][0] else (front, back, (x1, y), (x0, y)))

    letters = sorted({ch for row in grid for ch in row if not solid(ch)})
    sec_index = {ch: i for i, ch in enumerate(letters)}
    vertices, vindex = [], {}

    def vert(p):
        if p not in vindex:
            vindex[p] = len(vertices)
            vertices.append(p)
        return vindex[p]

    def world_offset(a, b):
        if a[1] == b[1]:
            return (a[0] if b[0] > a[0] else -a[0]) % 256
        return (a[1] if b[1] > a[1] else -a[1]) % 256

    linedefs, sidedefs = [], []
    for front, back, a, b in lines:
        if (front, back) == ("Q", "R"):        # Plane_Align below: the ramp is the line's front
            front, back, a, b = back, front, b, a
        F = REGIONS[front]
        ld = {"v1": vert(a), "v2": vert(b), "sidefront": len(sidedefs)}
        sd = {"sector": sec_index[front], "offsetx": world_offset(a, b)}
        if solid(back):
            sd["texturemiddle"] = SOLID[back] or F[5]
            if front[0] in "Sp" or front in ("g", "g2", "g3"):     # the stairwells: one texture height throughout
                sd["offsety"] = (STAIR_WALL_TOP - F[1]) % 128
            if front == "Q" and a[1] == b[1] == SHUTTER_Y:
                sd["texturemiddle"] = "SVPKSHT"                # the vehicle exit's roller shutter
            ld["blocking"] = True
            sidedefs.append(sd)
        else:
            B = REGIONS[back]

            def two_sided(S, O, side):
                if O[0] > S[0]:
                    side["texturebottom"] = O[6] or S[5]
                if O[1] < S[1]:
                    side["texturetop"] = S[5]
                return side

            sidedefs.append(two_sided(F, B, sd))
            ld["twosided"] = True
            if F[1] != B[1]:
                ld["dontpegtop"] = True
            ld["sideback"] = len(sidedefs)
            sidedefs.append(two_sided(B, F, {"sector": sec_index[back], "offsetx": world_offset(b, a)}))
            if {front, back} == {"D", "G"}:                    # the office's swing door: blocks while shut
                ld.update({"id": DOOR_IDS[OFFICE_DOOR], "blocking": True})
            if {front, back} == {"d", "g"}:                    # the stairwell's
                ld.update({"id": STAIR_DOOR_ID, "blocking": True})
            if {front, back} == {"d2", "g2"}:                  # and its bottom door
                ld.update({"id": STAIR_BOTTOM_ID, "blocking": True})
            if {front, back} == {"d3", "g3"}:                  # the power room's door
                ld.update({"id": POWER_DOOR_ID, "blocking": True})
            if {front, back} == {"N", "F"}:                    # the cages' chain-link fence (models on the lines)
                ld["blocking"] = True
            if {front, back} == {"Ng", "F"}:                   # their gates
                ld.update({"id": POWER_GATE_IDS[a[0]], "blocking": True})
            if {front, back} & {"V", "U"}:                    # the windows: nobody climbs through
                ld["blocking"] = True
            if {front, back} == {"V", "U"}:                    # the pane, if it's still there
                glass = next(g for x0, x1, y0, y1, g in WINDOWS if x0 <= min(a[0], b[0]) < x1 and y0 <= min(a[1], b[1]) < y1)
                if glass:
                    sidedefs[ld["sidefront"]]["texturemiddle"] = sidedefs[ld["sideback"]]["texturemiddle"] = glass
                    ld.update({"alpha": GLASS_ALPHA, "renderstyle": "translucent"})
            if {front, back} == {"A", "C"}:                    # the arrival car's doors: block while shut
                ld.update({"id": ELEV_CAR_ID, "blocking": True})
            if {front, back} == {"P", "L"}:                    # the landing's railing
                ld["blocking"] = True
            if (front, back) == ("R", "Q"):                    # the ramp's floor and ceiling meet the top's
                ld.update({"special": 181, "arg0": 1, "arg1": 1})
        linedefs.append(ld)

    # --- the ramp tunnel: triangles off the grid, joined to both aisles' east ends ---
    import math
    slices = tunnel_slices()
    vz = {}                                                   # vertex index -> (zfloor, zceiling)
    tunnel_sectors = []                                       # floor texture per triangle sector
    for pts, h, _ in slices:
        for p in pts:
            vz[vert(p)] = (h, h + TUNNEL_CEIL)
    first = len(letters)

    def tri(pts, floor):
        tunnel_sectors.append(floor)
        return first + len(tunnel_sectors) - 1, pts

    def front_is(sector_pts, a, b):
        """Order (a, b) so the triangle with corners sector_pts lies on the line's right (its front)."""
        cx = sum(p[0] for p in sector_pts) / 3
        cy = sum(p[1] for p in sector_pts) / 3
        cross = (b[0] - a[0]) * (cy - a[1]) - (b[1] - a[1]) * (cx - a[0])
        return (a, b) if cross < 0 else (b, a)

    def tunnel_line(a, b, front, back=None, wall_offset=0.0):
        a, b = front_is(front[1], a, b)
        ld = {"v1": vert(a), "v2": vert(b), "sidefront": len(sidedefs)}
        if back is None:
            sidedefs.append({"sector": front[0], "texturemiddle": TUNNEL_WALL, "offsetx": int(wall_offset) % 128})
            ld["blocking"] = True
        else:
            sidedefs.append({"sector": front[0]})
            ld.update({"twosided": True, "sideback": len(sidedefs)})
            sidedefs.append({"sector": back})
        linedefs.append(ld)

    def join(pts, sectors):
        """Open the grid's end wall pts[0]-pts[-1] (an aisle's east end) onto the tunnel: cut at pts, each piece
        two-sided onto its strip's sector."""
        ld = next(l for l in linedefs if {l["v1"], l["v2"]} == {vert(pts[0]), vert(pts[-1])})
        sd = sidedefs[ld["sidefront"]]                        # the wall's sidedef stays the first piece's: the engine
        sd.pop("texturemiddle", None)                         #   wants every sidedef used by a line
        ld.pop("blocking", None)
        forward = ld["v1"] == vert(pts[0])
        for i, ((p, q), sector) in enumerate(zip(zip(pts, pts[1:]), sectors)):
            piece = ld if i == 0 else dict(ld, sidefront=len(sidedefs))
            if i:
                sidedefs.append(dict(sd))
                linedefs.append(piece)
            piece.update(v1=vert(p if forward else q), v2=vert(q if forward else p), twosided=True,
                         sideback=len(sidedefs))
            sidedefs.append({"sector": sector})

    prev = None                                               # each strip's last triangle of the stretch before
    run_in = run_out = 0.0
    for k in range(len(slices) - 1):
        p0, p1, painted = slices[k][0], slices[k + 1][0], slices[k][2]
        cur = []
        for j in range(3):                                    # inner side, the centre line, outer side
            a0, b0, a1, b1 = p0[j], p0[j + 1], p1[j], p1[j + 1]
            floor = TUNNEL_PAINT if j == 1 and painted else TUNNEL_FLOOR
            t1, t2 = tri((a0, b0, b1), floor), tri((a0, b1, a1), floor)
            tunnel_line(a0, b1, t1, t2[0])
            if prev is not None:
                tunnel_line(a0, b0, t1, prev[j][0])
            if j:
                tunnel_line(a0, a1, t2, cur[-1][0][0])         # against the strip before's t1
            cur.append((t1, t2))
        if prev is None:
            join(p0, [c[0][0] for c in cur])
        tunnel_line(p0[0], p1[0], cur[0][1], wall_offset=run_in)
        tunnel_line(p0[3], p1[3], cur[2][0], wall_offset=run_out)
        run_in += math.dist(p0[0], p1[0])
        run_out += math.dist(p0[3], p1[3])
        prev = [c[1] for c in cur]
    join(slices[-1][0], [t[0] for t in prev])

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

    things = build_things()
    for x, y, ang, typ, arg0, *rest in things:
        props = {"x": float(x), "y": float(y), "type": typ, "angle": int(round(ang)) % 360,
                 "skill1": True, "skill2": True, "skill3": True, "skill4": True, "skill5": True,
                 "single": True, "coop": True, "dm": True}
        if rest and rest[0]:
            props["height"] = float(rest[0])
        if arg0:
            props["arg0"] = arg0
        if len(rest) > 1 and rest[1]:
            props["arg1"] = rest[1]
        if len(rest) > 2 and rest[2]:
            props["arg2"] = rest[2]
        block("thing", props)
    for i, (x, y) in enumerate(vertices):
        v = {"x": float(x), "y": float(y)}
        if i in vz:
            v.update({"zfloor": float(round(vz[i][0], 3)), "zceiling": float(round(vz[i][1], 3))})
        block("vertex", v)
    for ld in linedefs:
        block("linedef", ld)
    for sd in sidedefs:
        block("sidedef", sd)
    for ch in letters:
        fl, ce, ft, ct, light, wall, step, special, nospawn = REGIONS[ch]
        sec = {"heightfloor": fl, "heightceiling": ce, "texturefloor": ft, "textureceiling": ct, "lightlevel": light}
        if special:
            sec["special"] = special
        if nospawn:
            sec["user_nospawn"] = 1
        if ch[0] in "Sp":
            sec["user_noseam"] = 1                     # the steps: no contact shadow toward each one's floor (SeamGlow)
        sec.update(SECTOR_EXTRA.get(ch, {}))
        block("sector", sec)
    # the tunnel's triangles: sloped by their vertices' heights. Their own heights only anchor the wall texture (a
    # one-sided wall hangs from the sector's ceiling height): the same for all, so the panel joints run on unbroken
    for floor in tunnel_sectors:
        block("sector", {"heightfloor": -LEVEL2_DROP, "heightceiling": TUNNEL_CEIL,
                         "texturefloor": floor, "textureceiling": TUNNEL_CEILING,
                         "lightlevel": TUNNEL_LIGHT, "user_nospawn": 1})

    textmap = "\n".join(out).encode("ascii")
    lumps = [(MAP_NAME, b""), ("TEXTMAP", textmap), ("ENDMAP", b"")]
    data, directory, offset = b"", b"", 12
    for name, content in lumps:
        directory += struct.pack("<ii8s", offset, len(content), name.encode())
        data += content
        offset += len(content)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(b"PWAD" + struct.pack("<ii", len(lumps), offset) + data + directory)
    print("wrote %s: %d sectors, %d lines, %d things" % (OUT, len(letters) + len(tunnel_sectors), len(linedefs), len(things)))
    if "--show" in os.sys.argv:
        for r in range(rows - 1, -1, -2):
            print("".join(grid[r][::2]))


if __name__ == "__main__":
    main()
