"""Build maps/OFFICE.wad (UDMF): floor 2, the offices over the lobby.

Run:  python tools/build/build_office.py [--show]

The elevator's floor 2 button brings the player up here (player start 0, in the car; its doors open by themselves). The
car opens onto an elevator hall with four elevators in its west wall, glass either side of its wide opening. South of it one big open plan
office (after references/office.webp: its look only): cubicles on the west side, long bench desks on the east side, a
lounge by the windows. Either side of the hall, along the north wall, rooms behind glass walls with glass doors: two
offices, a meeting room and a corner office. In the hall's north wall, glass double doors nobody can open: planks
board them up from the other side (SurvDoorPlanks). Behind the key reader's door in the open plan's west wall, a stairwell
(STAIR_*) climbs one floor, along the north wall and up the west one, to a door (SurvTravelDoor) that loads ATRIUM.

The whole south side is the facility's glazed roof slope, as CANYON shows it from outside: from a sill 24 high the
windows lean in over the room up to the ceiling (WINDOW_RUN in, WINDOW_RISE up: about 50 degrees, as
tools/make/make_facility.py's front slope). The strip under them has a sky ceiling sloped just behind the window models
(SurvOfficeWindow, props_exact.office_window), so it is lit like the outdoors, day and night.
What they look out on is a 3D skybox (sky_room()): CANYON's canyon floor, cliffs, parking lot and burning trucks in
simple shapes far south of the map, seen by a SkyViewpoint at the height of the facility's windows.

Geometry is a grid of 8-unit cells, each tagged with a region letter (a sector), as tools/build/build_lobby.py does it:
region boundaries become lines; collinear runs are merged and split wherever another line meets them.

Once OFFICE is edited in Ultimate Doom Builder, stop running this script.
"""
import math
import os
import random
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
import build_canyon as canyon  # noqa: E402

ROOT = toolpaths.ROOT
OUT = os.path.join(ROOT, "maps", "OFFICE.wad")
MAP_NAME = "OFFICE"

CELL = 8
X0, X1 = -1168, 848
Y0, Y1 = -16, 1256

CEIL = 160                              # the open plan's ceiling = the height of the painted wall textures
ROOM_CEIL = 128                         # glass rooms and the hall: their glass walls are that high, plaster above
WALL_H = 160                            # SVOFWAL / SVOFBLU: skirting at their bottom
SILL = 24
WINDOW_RUN, WINDOW_RISE = 112, 136      # props_exact.py: the leaning windows
SILL_D = 32

# region -> floor, ceiling, floor tex, ceiling tex, light, wall tex, step tex, special, nospawn
ROOM = (0, ROOM_CEIL, "SVOFCAR", "SVOFCEI", 136, "SVOFWAL", None, 0, False)
REGIONS = {
    "L": (0, CEIL, "SVPKBASE", "SVOFCEI", 148, "SVOFWAL", None, 0, False),          # the open plan: polished concrete
    "K": (0, CEIL, "SVOFCAR", "SVOFCEI", 148, "SVOFWAL", None, 0, False),           #   carpet under the desks
    "v": (0, CEIL, "SVPKBASE", "F_SKY1", 208, "SVOFWAL", "SVOFWAL", 0, True),       # under the leaning windows
    "w": (SILL, CEIL, "SVPKBASE", "F_SKY1", 208, "SVOFWAL", "SVOFWAL", 0, True),     # their sill
    "o": ROOM,                                                                        # glass walled rooms
    "D": ROOM[:8] + (True,),                                                          #   the cells inside their doors
    "d": (0, 96, "SVPKBASE", "SVOFCEI", 130, "SVTRIM", None, 0, True),              # the security room's doorway, office side
    "g": (0, 96, "SVPKBASE", "SVOFCEI", 130, "SVTRIM", None, 0, True),              #   and its own side: the door line between
    "s": (0, 320, "SVPKBASE", "SVOFCEI", 120, "SVPKWHT", None, 0, True),           #   the stairwell (locked: no waves in it)
    "e": (192, 288, "SVPKBASE", "SVOFCEI", 104, "SVPKWHT", None, 0, True),         # the recess at its top: ATRIUM's door
    "E": (0, ROOM_CEIL, "SVPKBASE", "SVOFCEI", 144, "SVOFBLU", None, 0, False),     # elevator hall
    "B": (0, ROOM_CEIL, "SVPKBASE", "SVOFCEI", 144, "SVOFBLU", None, 0, False),     #   its opening
    "n": (0, ROOM_CEIL, "SVPKBASE", "SVOFCEI", 140, "SVOFBLU", None, 0, True),      #   the double doors' recess in its north wall
    "p": (0, ROOM_CEIL, "SVPKBASE", "SVOFCEI", 112, "SVOFWAL", None, 0, True),      #   what is behind them: the planks
    "A": (0, 112, "SVPKBASE", "SVOFCEI", 136, "SVTRIM", None, 0, True),             # elevator door alcoves
    "C": (0, 112, "SVELFLR", "SVELCEI", 144, "SVELCAR", None, 0, True),             # the working car (the arrival)
}
# how much of the windows' daylight reaches a room, 0-100 (UDMF user_daylight): all the light there is while the basement's
# generators are down (SurvDayNight.Unpowered). The elevator car has its own supply (user_ownpower).
DAYLIGHT = {"L": 100, "K": 100, "o": 70, "D": 70, "B": 55, "E": 40, "n": 40, "p": 32, "A": 30, "d": 60, "g": 10, "s": 10}
# the sky ceiling leans from the sill's height on y 0 up to the ceiling at y WINDOW_RUN: a x + b y + c z + d = 0
# (of unit length: the engine scales a, b and c to it but not d)
_L = math.hypot(WINDOW_RISE, WINDOW_RUN)
SLOPE = {"ceilingplane_a": 0.0, "ceilingplane_b": WINDOW_RISE / _L, "ceilingplane_c": -WINDOW_RUN / _L, "ceilingplane_d": SILL * WINDOW_RUN / _L}
SECTOR_EXTRA = {"v": SLOPE, "w": SLOPE}
# the stairwell, one floor up to ATRIUM's door (behind the key reader's door: SECURE): 16 steps of 12 high, 16 deep. "S0" floor level
# at the foot, "S1".."S7" west along the north wall, "S8" the landing in the north-west corner, "S9".."S15" south along the west
# wall, "S16" the top landing; open on the room's side (blocking lines, a railing on them), handrails on the walls.
STAIR_N = 504                           # flight 1: y STAIR_N..SECURE's north, its foot (S0) at x STAIR_FOOT
STAIR_FOOT = -976
STAIR_W = -1088                         # flight 2 and the landings: x SECURE's west..STAIR_W
STAIR_LANDING = 488                     # the corner landing reaches south to here
STAIR_TOP = 376                         # the top landing: y SECURE's south..STAIR_TOP
STAIR_UP = 12
STAIR_CEIL = 320                        # one ceiling over the whole stairwell
STAIR_DOOR = 296                        # south of the top landing: the recess "e" from here to SECURE's south, the door at its back
ATRIUM_LEVELNUM = 104                   # MAPINFO
STAIR_START = 1                         # player start 1, in both maps: in front of the stair door (arriving through it)
for _k in range(17):
    REGIONS["S%d" % _k] = (STAIR_UP * _k, STAIR_CEIL, "SVPKBASE", "SVOFCEI", 120, "SVPKWHT", "SVSTEP", 0, True)
    DAYLIGHT["S%d" % _k] = 10
SOLID = {"#": None, "|": "SVOFWAL"}     # solid cells: wall, column

OPEN = (-832, 832, WINDOW_RUN, 816)     # the open plan
CARPETS = ((-800, -256, 144, 768), (256, 800, 144, 672))
# south-west corners, 32 square (none at (-240, 448): it would stand in the way into the cubicles)
COLUMNS = [(x, y) for x in (-240, 208) for y in (160, 448, 736) if (x, y) != (-240, 448)]
FRONT = OPEN[3]                         # the glass rooms' and the hall's front line
NORTH = 1008                            # the rooms' back wall
# glass rooms: x0, x1 (multiples of 64 apart: whole glass panels), its door's x (64 wide), line id
ROOMS = [(-832, -576, -704, 1), (-560, -304, -432, 2), (304, 560, 368, 3), (576, 832, 704, 4)]
HALL = (-256, 256, FRONT, 1216)
HALL_GAP = (-128, 128)                  # its opening between the glass
# the blocked double doors, in the hall's north wall: half their width, their line (a recess this side of it), their id, and
# the space behind them (half its width, its back): the planks (props_exact.door_planks) reach across it from wall to wall
BLOCKED_HW = 64
BLOCKED_Y = HALL[3] + 8
BLOCKED_ID = 6
PLANKS_HW, PLANKS_BACK = 80, BLOCKED_Y + 16
# the elevators, in the hall's west wall: south y of each 64-wide, 32 deep alcove -> its door's look (SurvElevatorDoor arg0)
ELEV_ALCOVES = {832: 2, 928: 1, 1024: 0, 1120: 0}
ELEV_WALL = HALL[0]
ELEV_CAR_Y = 1024                       # the working one: its car lies behind the second office's back wall
ELEV_CAR_ID = 7
# the security room, through the open plan's west wall: its steel door is held by a key reader (security.zs)
KEY_DOOR = (424, 488)                   # y
KEY_DOOR_X = -848                       # the door's line, in the middle of a 32 deep doorway
KEY_DOOR_ID = 5
SECURE = (-1152, -864, 312, 568)
# glass front pieces that aren't whole: (x inside the piece) -> texture (every piece blocks, so never leave one empty)
GLASS_AT = [(-500, "SVOFGLC"), (500, "SVOFGLC"), (190, "SVOFGLC")]
GLASS, TRANSOM = "SVOFGLS", "SVOFGLT"


def region_at(x, y):
    cx, cy = x + CELL / 2, y + CELL / 2
    if OPEN[0] <= cx < OPEN[1]:
        if 0 <= cy < SILL_D:
            return "w"
        if SILL_D <= cy < WINDOW_RUN:
            return "v"
        if OPEN[2] <= cy < OPEN[3]:
            for x0, y0 in COLUMNS:
                if x0 <= cx < x0 + 32 and y0 <= cy < y0 + 32:
                    return "|"
            return "K" if any(x0 <= cx < x1 and y0 <= cy < y1 for x0, x1, y0, y1 in CARPETS) else "L"
    if KEY_DOOR[0] <= cy < KEY_DOOR[1] and SECURE[1] <= cx < OPEN[0]:
        return "g" if cx < KEY_DOOR_X else "d"
    if SECURE[0] <= cx < SECURE[1] and SECURE[2] <= cy < SECURE[3]:
        return stair_at(cx, cy)
    if SECURE[0] <= cx < STAIR_W and STAIR_DOOR <= cy < SECURE[2]:
        return "e"
    for x0, x1, door, _ in ROOMS:
        if x0 <= cx < x1 and FRONT <= cy < NORTH:
            return "D" if door <= cx < door + 64 and cy < FRONT + 16 else "o"
    if HALL[0] <= cx < HALL[1] and HALL[2] <= cy < HALL[3]:
        return "B" if HALL_GAP[0] <= cx < HALL_GAP[1] and cy < FRONT + 16 else "E"
    if HALL[3] <= cy < BLOCKED_Y and abs(cx) < BLOCKED_HW:
        return "n"
    if BLOCKED_Y <= cy < PLANKS_BACK and abs(cx) < PLANKS_HW:
        return "p"
    for ay in ELEV_ALCOVES:
        if ay <= cy < ay + 64 and ELEV_WALL - 32 <= cx < ELEV_WALL:
            return "A"
    if ELEV_CAR_Y <= cy < ELEV_CAR_Y + 64 and ELEV_WALL - 96 <= cx < ELEV_WALL - 32:
        return "C"
    return "#"


def stair_at(cx, cy):
    """A cell of the stairwell: the room "s" or a step / landing "S<k>" (k = its height in steps)."""
    if cy >= STAIR_N and cx < STAIR_FOOT + 16:
        return "S8" if cx < STAIR_W else "S%d" % (int((STAIR_FOOT - cx) // 16) + 1)
    if cx < STAIR_W:
        if cy >= STAIR_LANDING:
            return "S8"
        return "S%d" % (int((STAIR_LANDING - cy) // 16) + 9) if cy >= STAIR_TOP else "S16"
    return "s"


# --- things -----------------------------------------------------------------
PLAYER = 1
CORPSE, SCRAP, FOOD, CLEAN_WATER, CLOTH = 20003, 20010, 20014, 20015, 20011
WIRING, TRASH_CAN = 20019, 20022
OFFICE_CHAIR, LOBBY_CHAIR, COFFEE_TABLE, PLANT, SIGN = 20062, 20063, 20064, 20065, 20066
ELEV_DOOR, ELEV_PANEL, SWING_DOOR, ELEV_BUTTONS = 20067, 20068, 20073, 20106
MONITOR, ELECTRONICS, PLASTIC, BROKEN_GLASS = 20097, 20098, 20100, 20101
CEILING_LIGHT, LOBBY_LIGHT = 20107, 20108
DEAD_MARINE, GIBBED_MARINE, GIBS, BLOOD_POOL, BRAINS = 20109, 20110, 20111, 20112, 20113
SCIENTIST, GIBBED_SCIENTIST, SCIENTIST_CORPSE, FEMALE_SCIENTIST, FEMALE_SCIENTIST_CORPSE = 20144, 20145, 20146, 20147, 20148
OFFICE_DESK, CABINET, TASK_CHAIR, PANEL, COPIER, COOLER, WHITEBOARD, BOOKSHELF = range(20160, 20176, 2)
WINDOW = 20176
KEY_READER, KEY_CARD, DOOR_PLANKS = 20177, 20178, 20179
TRAVEL_DOOR = 20196                     # a door to another map: arg1 its LevelNum, arg2 the player start there
HANGING_SIGN, STAIR_RAIL = 20133, 20139
SIGN_LEVEL3 = 10
RAIL_MIRRORED, RAIL_OPEN_MIRRORED, RAIL_LANDING = 1, 3, 4         # SurvStairRail arg0
JANE = 20180                            # the armed scientist (actors/npc/jane.zs): fights by night, comes back here
DOOR_LOCKED, DOOR_STEEL, DOOR_GLASS, DOOR_BLOCKED = 1, 2, 8, 16     # SurvSwingDoor arg1
LAMP_PANEL, LAMP_EMERGENCY, LAMP_CAR = 0, 1, 2
LAMP_STEADY, LAMP_FLICKER, LAMP_OFF = 0, 1, 2
SIGN_ELEVATORS = 1
PANEL_TALL, PANEL_LOW, PANEL_FALLEN = 0, 1, 2
DESK_H = 26                             # a monitor's height on a desk


# Things: (x, y, angle, type, arg0[, height or None[, arg1[, arg2[, arg3]]]])
def lamp(x, y, kind, mode):
    return (x, y, 0, CEILING_LIGHT, kind, None, mode)


def light(x, y, broken=False):
    return (x, y, 0, LOBBY_LIGHT, 0, None, LAMP_FLICKER if broken else LAMP_STEADY)


def chair_row(x0, y0, dx, dy, n, angle):
    """n lobby chairs from (x0, y0) stepping (dx, dy), all facing angle; the one furthest to the right gets both armrests."""
    a = math.radians(angle)
    right = (-math.sin(a), math.cos(a))
    seats = [(x0 + i * dx, y0 + i * dy) for i in range(n)]
    end = max(seats, key=lambda p: p[0] * right[0] + p[1] * right[1])
    return [(x, y, angle, LOBBY_CHAIR, 1 if (x, y) == end else 0) for x, y in seats]


def elevator_things():
    t = [(ELEV_WALL - 64, ELEV_CAR_Y + 32, 0, PLAYER, 0)]
    for ay, variant in ELEV_ALCOVES.items():
        t.append((ELEV_WALL - 31, ay + 32, 0, ELEV_DOOR, variant, None, ELEV_CAR_ID if ay == ELEV_CAR_Y else 0))
        t.append((ELEV_WALL + 1, ay + 80, 0, ELEV_PANEL, 0, 40))
    t.append((ELEV_WALL - 48, ELEV_CAR_Y + 63, 270, ELEV_BUTTONS, 0, 36))
    t.append(lamp(ELEV_WALL - 64, ELEV_CAR_Y + 32, LAMP_CAR, LAMP_STEADY))
    t += [light(-128, 912), light(128, 912, True), light(-128, 1104), light(128, 1104)]
    t.append((0, FRONT - 1, 270, SIGN, SIGN_ELEVATORS, 137))         # over the opening, read from the office
    t += chair_row(236, 872, 0, 24, 4, 180) + chair_row(236, 1048, 0, 24, 4, 180)
    t += [(-156, 842, 45, PLANT, 0), (232, 1004, 225, PLANT, 1), (-96, HALL[3] - 24, 0, PLANT, 0), (96, HALL[3] - 24, 90, PLANT, 0),
          (-200, HALL[3] - 16, 270, TRASH_CAN, 0)]
    # the blocked double doors: a leaf hinged on either side (one faces the hall, the other away from it)
    t += [(-32, BLOCKED_Y, 270, SWING_DOOR, BLOCKED_ID, None, DOOR_GLASS | DOOR_BLOCKED),
          (32, BLOCKED_Y, 90, SWING_DOOR, BLOCKED_ID, None, DOOR_GLASS | DOOR_BLOCKED),
          (0, BLOCKED_Y, 270, DOOR_PLANKS, 0)]
    t += [(-168, 930, 0, SCIENTIST_CORPSE, 4), (-150, 900, 0, BLOOD_POOL, 1), (120, 860, 0, GIBS, 2)]
    return t


def cubicle_things(rng):
    """West: two blocks of eight cubicles, back to back along a spine of panels."""
    t = []
    x0, n = -768, 4
    for block, c in enumerate((288, 624)):
        for i in range(2 * n):
            t.append((x0 + 32 + 64 * i, c, 90, PANEL, PANEL_TALL))
        for s in (-1, 1):
            away, spine = (90, 270) if s > 0 else (270, 90)                # facing out of / into the block
            for k in range(n + 1):                                         # dividers: two panels deep
                x = x0 + 128 * k
                t.append((x, c + s * 36, 0, PANEL, PANEL_TALL))
                if rng.random() < 0.18 and 0 < k < n:
                    t.append((x + 30, c + s * 100, 0, PANEL, PANEL_FALLEN))
                else:
                    t.append((x, c + s * 100, 0, PANEL, PANEL_TALL))
            for k in range(n):
                x = x0 + 128 * k
                if rng.random() < 0.75:                                    # half a front: the other half is the way in
                    t.append((x + 96, c + s * 132, away, PANEL, PANEL_TALL))
                t.append((x + 41, c + s * 24, away, OFFICE_DESK, int(rng.random() < 0.5)))
                if rng.random() < 0.8:
                    t.append((x + 41, c + s * 18, spine, MONITOR, 0, DESK_H))
                if rng.random() < 0.3:
                    t.append((x + 50, c + s * 66, rng.randrange(360), TASK_CHAIR, 1))
                else:
                    t.append((x + 38 + rng.randrange(12), c + s * 56, spine + rng.randint(-35, 35), TASK_CHAIR, 0))
                if rng.random() < 0.7:
                    t.append((x + 86, c + s * 20, away, CABINET, 0))
    return t


def bench_things(rng):
    """East: three rows of linked desks, two sides each, a low screen down the middle."""
    t = []
    for row, c in enumerate((208, 400, 592)):
        for i in range(6):
            x = 352 + 64 * i
            t.append((x, c, 90, PANEL, PANEL_LOW))
            for s in (-1, 1):
                away, middle = (90, 270) if s > 0 else (270, 90)
                t.append((x, c + s * 18, away, OFFICE_DESK, int(rng.random() < 0.4)))
                if rng.random() < 0.8:
                    t.append((x, c + s * 13, middle, MONITOR, 0, DESK_H))
                r = rng.random()
                if r < 0.16:
                    t.append((x + 6, c + s * 58, rng.randrange(360), TASK_CHAIR, 1))
                elif r < 0.92:
                    t.append((x + rng.randint(-8, 8), c + s * 50, middle + rng.randint(-40, 40), TASK_CHAIR, 0))
        for s in (-1, 1):
            t.append((716, c + s * 12, 0, CABINET, 0))                    # at the rows' window-lit east ends
    return t


def open_plan_things():
    rng = random.Random(7)
    t = cubicle_things(rng) + bench_things(rng)
    # the windows: thirteen bays
    styles = {0: 1, 2: 1, 3: 1, 5: 2, 8: 1, 9: 2, 11: 1}
    for i in range(13):
        t.append((OPEN[0] + 64 + 128 * i, 1, 90, WINDOW, styles.get(i, 0)))
    for x in (-128, 384):                                                 # glass blown in from the two shot-out bays
        t += [(x - 20, 70, 0, BROKEN_GLASS, 0), (x + 24, 96, 0, BROKEN_GLASS, 0)]
    # the lounge by the windows, in the middle aisle
    t += chair_row(-36, 264, 24, 0, 4, 270)
    t += [(0, 204, 90, COFFEE_TABLE, 0)]
    t += chair_row(-100, 180, 0, 24, 2, 0) + chair_row(100, 180, 0, 24, 2, 180)
    t += [(x, y, a, PLANT, v) for x, y, a, v in ((-180, 176, 0, 0), (180, 176, 0, 0), (-224, 714, 90, 1), (184, 464, 30, 0),
                                                 (-812, 68, 0, 0), (812, 132, 0, 1), (812, 796, 0, 0))]
    # by the glass rooms: copier, cooler, cabinets, bins (the 64 wide walkway round the cubicles stays clear: a player needs 32)
    t += [(568, 799, 270, COPIER, 0), (280, 805, 270, COOLER, 0), (250, 720, 0, TRASH_CAN, 0),
          (-192, 752, 0, COOLER, 0), (192, 752, 180, CABINET, 0),
          (820, 560, 180, BOOKSHELF, 0), (820, 608, 180, BOOKSHELF, 0), (815, 704, 180, COPIER, 0), (820, 740, 180, CABINET, 0)]
    t += [(440, 734, 250, WHITEBOARD, 0), (0, 560, 90, WHITEBOARD, 0)]
    t.append((0, 639, 270, JANE, 0))                                 # Jane, at the whiteboard, looking at it
    # the battle came up here too
    t += [(-60, 420, 0, DEAD_MARINE, 3), (-30, 400, 0, BLOOD_POOL, 0), (60, 660, 0, DEAD_MARINE, 7), (90, 640, 0, BLOOD_POOL, 2),
          (-340, 456, 0, SCIENTIST, 2), (-320, 470, 0, BLOOD_POOL, 1), (520, 304, 0, FEMALE_SCIENTIST, 4), (540, 296, 0, BLOOD_POOL, 0),
          (660, 496, 0, SCIENTIST_CORPSE, 7), (120, 330, 0, GIBBED_MARINE, 1), (-600, 456, 0, GIBBED_SCIENTIST, 0),
          (760, 480, 0, GIBS, 1), (-130, 620, 0, CORPSE, 5), (-110, 600, 0, BLOOD_POOL, 2)]
    t += [(140, 560, 0, ELECTRONICS, 0), (-620, 452, 0, CLOTH, 0), (600, 700, 0, SCRAP, 0), (-150, 340, 0, PLASTIC, 0)]
    # ceiling lights
    for y, row in ((208, (-640, -384, 0, 384, 640)), (456, (-640, -384, 0, 384, 640)), (704, (-640, -384, 0, 384, 640))):
        for x in row:
            t.append(light(x, y, (x, y) in ((-384, 456), (640, 208), (0, 704), (384, 704))))
    return t


def room_things():
    t = []
    for x0, x1, door, line_id in ROOMS:
        t.append((door + 32, FRONT, 270, SWING_DOOR, line_id, None, DOOR_GLASS))
        t.append(light((x0 + x1) // 2, 912, x0 == -560))
    # west corner office
    t += [(-768, 944, 90, OFFICE_DESK, 1), (-768, 938, 270, MONITOR, 0, DESK_H), (-768, 982, 270, OFFICE_CHAIR, 0), (-660, 997, 270, BOOKSHELF, 0), (-612, 997, 270, BOOKSHELF, 0),
          (-590, 900, 180, CABINET, 0), (-816, 996, 0, PLANT, 1), (-770, 886, 90, TASK_CHAIR, 0)]
    t += [(-668, 900, 0, FEMALE_SCIENTIST_CORPSE, 2), (-650, 884, 0, BLOOD_POOL, 0)]
    # the office with its glass cracked: overturned
    t += [(-500, 960, 270, OFFICE_DESK, 1), (-500, 954, 90, MONITOR, 0, DESK_H), (-470, 900, 40, OFFICE_CHAIR, 1),
          (-330, 997, 270, BOOKSHELF, 0), (-546, 900, 0, CABINET, 0), (-330, 850, 120, PLANT, 2)]
    t += [(-530, 834, 0, BROKEN_GLASS, 0), (-480, 846, 0, BROKEN_GLASS, 0), (-500, 800, 0, BROKEN_GLASS, 0),
          (-400, 930, 0, DEAD_MARINE, 1), (-390, 910, 0, BLOOD_POOL, 1)]
    # the meeting room: four desks pushed together, chairs round them, the plan on the board
    for x in (400, 464):
        t += [(x, 928, 90, OFFICE_DESK, 1 if x == 464 else 0), (x, 896, 270, OFFICE_DESK, 0)]
        t += [(x, 964, 265, TASK_CHAIR, 0), (x + 4, 858, 95, TASK_CHAIR, 0)]
    t += [(350, 912, 5, TASK_CHAIR, 0), (514, 900, 170, TASK_CHAIR, 1), (546, 930, 180, WHITEBOARD, 0), (320, 992, 0, PLANT, 0),
          (440, 978, 0, GIBBED_SCIENTIST, 2)]
    # the east corner office: somebody held out in here
    t += [(700, 940, 90, OFFICE_DESK, 1), (700, 934, 270, MONITOR, 0, DESK_H), (700, 974, 270, OFFICE_CHAIR, 0),
          (820, 900, 180, BOOKSHELF, 0), (820, 948, 180, BOOKSHELF, 0), (592, 980, 0, CABINET, 0), (592, 956, 0, CABINET, 0),
          (600, 850, 0, PLANT, 0), (640, 860, 0, PANEL, PANEL_FALLEN)]
    t += [(790, 985, 0, CORPSE, 8), (770, 966, 0, BLOOD_POOL, 2), (650, 910, 0, BRAINS, 0), (780, 870, 0, FOOD, 0), (612, 900, 0, WIRING, 0)]
    return t


def security_things():
    """The stairwell behind the key reader's door: the door and reader, rails, lamps, a sign over the top landing, the door
    to ATRIUM at its top and player start 1 (back from ATRIUM) in front of it. Its card is with whoever held out in the east corner office."""
    mid = sum(KEY_DOOR) // 2
    x0, x1, y0, y1 = SECURE
    t = [(KEY_DOOR_X, mid, 0, SWING_DOOR, KEY_DOOR_ID, None, DOOR_STEEL | DOOR_LOCKED),
         (OPEN[0] + 1, KEY_DOOR[1] + 16, 0, KEY_READER, KEY_DOOR_ID, 35)]
    t.append((748, 986, 200, KEY_CARD, 0))
    lane = (x0 + STAIR_W) / 2                                         # flight 2 and the landings' middle
    t.append((lane, (y0 + STAIR_TOP) / 2, 90, PLAYER, STAIR_START))
    t.append((lane, STAIR_DOOR + 1, 90, TRAVEL_DOOR, 0, None, ATRIUM_LEVELNUM, STAIR_START))
    # each flight's rails: the middle of its 128 on the upper step there (whose floor is on the nosing line); seen from the
    # front the high ends are all on the left
    f1, f2 = (STAIR_FOOT + STAIR_W) / 2 - 0.5, (STAIR_LANDING + STAIR_TOP) / 2 - 0.5
    t += [(f1, y1 - 1, 270, STAIR_RAIL, RAIL_MIRRORED, None), (f1, STAIR_N + 1.5, 270, STAIR_RAIL, RAIL_OPEN_MIRRORED, None),
          (x0 + 1, f2, 0, STAIR_RAIL, RAIL_MIRRORED, None), (STAIR_W - 1.5, f2, 0, STAIR_RAIL, RAIL_OPEN_MIRRORED, None),
          (STAIR_W - 1.5, (y0 + STAIR_TOP) / 2, 0, STAIR_RAIL, RAIL_LANDING, None)]
    t.append((lane, STAIR_TOP - 16, 90, HANGING_SIGN, SIGN_LEVEL3))   # read coming up the second flight
    # one lamp, over the open floor, reaching far (arg2) at 75% (arg3): a second one by the stairs, or more strength, blew the
    # west wall out white (it is lit from close by, and the engine's fake contrast lightens walls facing east / west)
    t.append(light(x1 - 80, mid) + (255, 75))
    return t


# --- the view: CANYON below, as a 3D skybox far south of the map --------------------------
SKY_AT = (0, -12288)                    # the canyon's middle (y a multiple of 384: the painted parking stalls' tile)
EYE = (0, canyon.Y0 - 40, 600)          # from it: in front of the facade, as high as its windows (nothing of it is behind)
SKY_VIEWPOINT, DEAD_TREE, TRUCK = 9080, 20121, 20080


def sky_room():
    """(sectors, polygon edges): a list of (floor, ceiling, floor tex, light) and of (a, b, sector on the right, sector on
    the left or None, cliff texture offset or None)."""
    ox, oy = SKY_AT
    at = lambda p: (p[0] + ox, p[1] + oy)
    top = canyon.SKY_H
    sectors = [(0, top, canyon.SAND, canyon.SAND_LIGHT)]
    floors = canyon.RING_FLOOR
    for i, f in enumerate(floors):                                # the last one under a low sky: no wall shows behind it
        sectors.append((f, f + canyon.SKY_EDGE if i == len(floors) - 1 else top, canyon.CLIFF_FLOOR, 216))
    edges = []
    for k, r in enumerate([canyon.ARENA_R] + canyon.RING_R):
        pts = [at(p) for p in canyon.ring_points(r, k)]           # clockwise: the inner sector on the right
        u = 211.0 * k
        for a, b in zip(pts, pts[1:] + pts[:1]):
            edges.append((a, b, k, k + 1 if k < len(floors) else None, int(u) % 1024))
            u += math.dist(a, b)
    lx, (ly0, ly1), hw, pw, rw = canyon.LOT_X, canyon.LOT_Y, canyon.LANE_HW, canyon.PATH_HW, canyon.TUNNEL_HW
    polys = [(canyon.LOT_TEX, [(-lx, ly0), (-lx, ly1), (-hw, ly1), (-hw, ly0)]),
             (canyon.LOT_TEX, [(hw, ly0), (hw, ly1), (lx, ly1), (lx, ly0)]),
             (canyon.LANE_TEX, [(-hw, ly0), (-hw, ly1), (-pw, ly1), (pw, ly1), (hw, ly1), (hw, ly0), (rw, ly0), (-rw, ly0)]),
             (canyon.PATH_TEX, [(-pw, ly1), (-pw, 620), (pw, 620), (pw, ly1)]),
             (canyon.ROAD, [(-rw, -1456), (-rw, ly0), (rw, ly0), (rw, -1456)])]
    uses = {}
    for tex, pts in polys:
        sectors.append((0, top, tex, 224))
        for a, b in zip(pts, pts[1:] + pts[:1]):
            uses.setdefault(frozenset((a, b)), []).append((at(a), at(b), len(sectors) - 1))
    for u in uses.values():
        a, b, s = u[0]
        edges.append((a, b, s, u[1][2] if len(u) > 1 else 0, None))
    return sectors, edges


def sky_things():
    ox, oy = SKY_AT
    t = [(EYE[0] + ox, EYE[1] + oy, 0, SKY_VIEWPOINT, 0, EYE[2])]
    t += [(x + ox, y + oy, a, TRUCK, v) for x, y, a, v in canyon.TRUCKS]
    t += [(1100 + ox, 260 + oy, 0, DEAD_TREE, 0), (-1150 + ox, 120 + oy, 140, DEAD_TREE, 0)]
    rng = random.Random(3)
    for _ in range(26):                                           # boulders at the cliffs' foot
        a, r = rng.uniform(math.pi, 2 * math.pi), rng.uniform(1150, 1400)
        t.append((round(r * math.cos(a)) + ox, round(r * math.sin(a)) + oy, rng.randrange(360), canyon.BOULDER, rng.randrange(4)))
    return t


def build_things():
    return elevator_things() + open_plan_things() + room_things() + security_things() + sky_things()


def glass_for(x0, x1):
    """The texture of the glass front piece between x0 and x1."""
    for x, tex in GLASS_AT:
        if x0 <= x < x1:
            return tex
    return GLASS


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

    def painted(tex):
        return tex in ("SVOFWAL", "SVOFBLU")

    linedefs, sidedefs = [], []
    for front, back, a, b in lines:
        F = REGIONS[front]
        ld = {"v1": vert(a), "v2": vert(b), "sidefront": len(sidedefs)}
        sd = {"sector": sec_index[front], "offsetx": world_offset(a, b)}
        if solid(back):
            tex = SOLID[back] or F[5]
            if front in "LKvw" and a[0] == b[0] == OPEN[0]:
                tex = "SVOFBLU"                                 # the open plan's west wall
            sd["texturemiddle"] = tex
            if front == "e":
                sd["offsety"] = (STAIR_CEIL - F[1]) % 128           # the stairwell's concrete runs on
            if front == "s" or front[0] == "S" or front == "e":
                sd["nofakecontrast"] = True                         # every stairwell wall the same light, whichever way it faces
            if painted(tex):
                sd["offsety"] = WALL_H - F[1]                   # hangs from the ceiling: bring the skirting to the floor
            ld["blocking"] = True
            sidedefs.append(sd)
        else:
            B = REGIONS[back]

            def two_sided(S, O, side):
                if O[0] > S[0]:
                    side["texturebottom"] = O[6] or S[5]
                    if painted(side["texturebottom"]):
                        side["offsety_bottom"] = float(WALL_H - (O[0] - S[0]))
                if O[1] < S[1]:
                    side["texturetop"] = "SVOFBLU" if S is REGIONS["L"] and O is REGIONS["d"] else S[5]
                return side

            sidedefs.append(two_sided(F, B, sd))
            ld["twosided"] = True
            if F[1] != B[1]:
                ld["dontpegtop"] = True
            ld["sideback"] = len(sidedefs)
            sidedefs.append(two_sided(B, F, {"sector": sec_index[back], "offsetx": world_offset(b, a)}))
            pair = {front, back}
            if a[1] == b[1] == FRONT and pair & {"L", "K"}:
                x0, x1 = sorted((a[0], b[0]))
                tex = None
                if "D" in pair:                                  # a glass door: blocks while shut, a pane over it
                    ld.update({"id": next(i for _, _, door, i in ROOMS if door == x0), "blocking": True})
                    tex = TRANSOM
                elif pair & {"o", "E"}:
                    ld["blocking"] = True
                    tex = glass_for(x0, x1)
                if tex:                                          # whole panels from the piece's own end
                    for side in (sidedefs[ld["sidefront"]], sidedefs[ld["sideback"]]):
                        side["texturemiddle"] = tex
                        side["offsetx_mid"] = float(-side["offsetx"] % 64)
                    ld["renderstyle"] = "translucent"
            if pair == {"n", "p"}:                               # the blocked double doors, panes over them
                ld.update({"id": BLOCKED_ID, "blocking": True, "renderstyle": "translucent"})
                for side in (sidedefs[ld["sidefront"]], sidedefs[ld["sideback"]]):
                    side["texturemiddle"] = TRANSOM
                    side["offsetx_mid"] = float(-side["offsetx"] % 64)
            if "s" in pair and (pair - {"s"}).pop()[0] == "S" and not (pair == {"s", "S0"} and a[0] == b[0]):
                ld["blocking"] = True                            # the stairs' open side: a railing on it, nobody jumps off
                ld["dontpegbottom"] = True
                side = sidedefs[ld["sidefront"] if front == "s" else ld["sideback"]]
                side["texturebottom"] = "SVPKWHT"
            if pair == {"d", "g"}:                               # the security room's door: blocks while shut
                ld.update({"id": KEY_DOOR_ID, "blocking": True})
            if pair == {"A", "C"}:                               # the arrival car's doors: block while shut
                ld.update({"id": ELEV_CAR_ID, "blocking": True})
        linedefs.append(ld)

    # --- the sky room ---
    sky_sectors, sky_edges = sky_room()
    first = len(letters)
    for a, b, right, left, u in sky_edges:
        ld = {"v1": vert(a), "v2": vert(b), "sidefront": len(sidedefs), "dontdraw": True}
        sd = {"sector": first + right}
        if left is None:
            sd["texturemiddle"] = "SVROCKW"
            ld["blocking"] = True
            sidedefs.append(sd)
        else:
            if sky_sectors[left][0] > sky_sectors[right][0]:
                sd.update({"texturebottom": "SVROCKW", "offsetx": u})
            sidedefs.append(sd)
            ld.update({"twosided": True, "sideback": len(sidedefs)})
            sidedefs.append({"sector": first + left})
        linedefs.append(ld)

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
        if len(rest) > 3 and rest[3]:
            props["arg3"] = rest[3]
        block("thing", props)
    for x, y in vertices:
        block("vertex", {"x": float(x), "y": float(y)})
    for ld in linedefs:
        block("linedef", ld)
    for sd in sidedefs:
        block("sidedef", sd)
    for ch in letters:
        fl, ce, ft, ct, lit, wall, step, special, nospawn = REGIONS[ch]
        sec = {"heightfloor": fl, "heightceiling": ce, "texturefloor": ft, "textureceiling": ct, "lightlevel": lit}
        if special:
            sec["special"] = special
        if nospawn:
            sec["user_nospawn"] = 1
        if ch in DAYLIGHT:
            sec["user_daylight"] = DAYLIGHT[ch]
        if ch == "C":
            sec["user_ownpower"] = 1
        if ch[0] == "S":
            sec["user_noseam"] = 1                                # the steps: no contact shadow toward each one's floor
        sec.update(SECTOR_EXTRA.get(ch, {}))
        block("sector", sec)
    for fl, ce, tex, lit in sky_sectors:
        block("sector", {"heightfloor": fl, "heightceiling": ce, "texturefloor": tex, "textureceiling": "F_SKY1",
                         "lightlevel": lit, "user_nospawn": 1})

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
    print("wrote %s: %d sectors, %d lines, %d things" % (OUT, len(letters) + len(sky_sectors), len(linedefs), len(things)))
    if "--show" in sys.argv:
        for r in range(rows - 1, -1, -1):
            print("".join(grid[r]))


if __name__ == "__main__":
    main()
