"""Build maps/LOBBY.wad (UDMF): the facility's reception, right inside the entrance.

Run:  python tools/build/build_lobby.py

The player comes in from CANYON's blast door into a vestibule and steps into a big reception room: a lobby with rows of waiting
chairs, coffee tables and potted plants, and to the north the front desk (a long
counter of model segments) on a raised staff platform. Behind the desk an
EMPLOYEES ONLY swing door (the restrooms' SurvSwingDoor) opens on the staff break room:
a kitchen counter along the back wall (sink, searchable cupboards, a microwave, the
fridge) and a table with chairs (kitchen.zs).
The vestibule's south wall holds the same blast door as CANYON's entrance
(SurvBlastDoor, 128x128, facing in); behind it a short hall ends in a walk-over
Teleport_NewMap line back to CANYON, player start 1 (outside the facility door).
Two hallways lead off the lobby's north wall either side of the desk: left to a bank
of six elevators (out of service: shut doors in alcoves, dark call buttons, red
emergency light, one pair pried apart; one opens, its car's buttons locked by the
emergency brake), right to the men's and women's restrooms
(toilet stalls, toilets whose tanks can be searched, dry sinks, broken mirrors).
Stall partitions are 3D models; blocking lines inside the room (both sides the
same sector, no textures) give them collision.

All furniture is 3D model props (zscript/survival/actors/props/lobby.zs, ednums 20060-20065;
arg0 picks a variant). The battle came through here: dead monsters, blood, a dead
marine behind the desk, shot-out ceiling lights. Wall decals come from SurvAftermath.

Geometry is a grid of 32-unit cells, each tagged with a region letter (a sector).
Region boundaries become lines; collinear runs are merged and split wherever
another line meets them (no T-junctions).

Once LOBBY is edited in Ultimate Doom Builder, stop running this script.
"""
import os
import struct

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
ROOT = toolpaths.ROOT
OUT = os.path.join(ROOT, "maps", "LOBBY.wad")
MAP_NAME = "LOBBY"
CANYON_LEVELNUM = 100   # MAPINFO LevelNum of CANYON (not 1: Doom II's MAP01 keeps that one)

CELL = 16                     # grid cell; regions are mostly multiples of 32, the side hallways 80 wide
X0, X1 = -976, 640            # grid extent (map units); west of -640 only the mechanical room and the duct
Y0, Y1 = -416, 1408

# region -> floor, ceiling, floor tex, ceiling tex, light, wall tex, step tex, special, nospawn
# (SVLOBBY: cast concrete, 64-unit formwork panels: the 192-high lobby shows three rows; tools/import/import_lobby_wall.py)
REGIONS = {
    "V": (0, 128, "SVFLOOR2", "SVCEILA", 144, "SVCONP1", None, 0, True),      # vestibule
    "L": (0, 192, "SVCARPET", "SVCEILA", 160, "SVLOBBY", None, 0, False),    # lobby (carpet planks: tools/import/import_lobby_floor.py)
    "S": (8, 192, "SVFLOOR1", "SVCEILA", 160, "SVLOBBY", "SVSTEP", 0, False),  # staff platform
    "K": (0, 112, "SVTILEF", "SVCEILA", 144, "SVLOBBY", None, 0, False),     # staff break room
    "U": (0, 112, "SVFLOOR3", "SVCEILB", 88, "SVCONP1", None, 0, True),        # mechanical / janitor room (dark, shot-up lights flicker)
    "X": (16, 48, "SVDUCTF", "SVDUCT", 72, "SVDUCT", None, 0, True),          # ventilation duct (32 high: crouch)
    "W": (0, 96, "SVFLOOR3", "SVCEILA", 136, "SVTRIM", None, 0, True),       # its doorway, lobby half
    "Z": (0, 96, "SVFLOOR3", "SVCEILB", 88, "SVTRIM", None, 0, True),        #   room half
    "H": (0, 128, "SVFLOOR3", "SVCEILB", 96, "SVPLATE", None, 0, True),        # hall behind the blast door
    "O": (0, 128, "SVFLOOR3", "SVCEILB", 96, "SVPLATE", None, 0, True),        # its end (back to CANYON)
    # the side hallways off the lobby: its carpet and its light (no emergency tint), so
    # the floor runs on from the lobby with no visible line; the halls past them keep theirs
    "Y": (0, 128, "SVCARPET", "SVCEILA", 160, "SVLOBBY", None, 0, False),     # hallway to the elevators
    "J": (0, 128, "SVCARPET", "SVCEILA", 160, "SVLOBBY", None, 0, False),     # hallway to the restrooms
    "E": (0, 128, "SVCARPET", "SVCEILA", 128, "SVLOBBY", None, 0, False),     # elevator hall
    "A": (0, 112, "SVCARPET", "SVCEILA", 128, "SVTRIM", None, 0, True),       # elevator door alcoves
    "C": (0, 112, "SVELFLR", "SVELCEI", 64, "SVELCAR", None, 0, True),       # the working elevator's car (lit when its doors open)
    "R": (0, 128, "SVCARPET", "SVCEILA", 136, "SVLOBBY", None, 0, False),     # restroom hall
    "D": (0, 96, "SVTILEF", "SVCEILA", 136, "SVTRIM", None, 0, True),        # swing door doorways, outer half
    "G": (0, 96, "SVTILEF", "SVCEILA", 136, "SVTRIM", None, 0, True),        #   room half
    "M": (0, 128, "SVTILEF", "SVCEILA", 120, "SVTILEW", None, 0, False),       # men's room
    "N": (0, 128, "SVTILEF", "SVCEILA", 112, "SVTILEW", None, 0, False),       # women's room (its light flickers)
}
# extra sector properties: the elevators run on emergency lighting
SECTOR_EXTRA = {"E": {"lightcolor": 0xFFA494}, "A": {"lightcolor": 0xFFA494}}
VEST_S = -160
HALL_S = -416                 # the hall behind the blast door runs VEST_S..HALL_S (x -64..64)
LOBBY_N = 896                 # the lobby's north wall
ELEV_ALCOVES = (-576, -480, -384)   # west x of each 64-wide elevator alcove (north and south walls)
ELEV_S, ELEV_N = 1056, 1248   # the elevator hall
ELEV_CAR_X = -384             # the working elevator (north side): its car is 64x64 behind the alcove
ELEV_CAR_ID = 7               # line id between that alcove and the car: blocks until the doors open
REST_HALL = (1088, 1152)      # the restroom hall (y), from x 192 to 608
REST_S, REST_N = 1184, 1376   # the restrooms (y)
MENS, WOMENS = (192, 384), (416, 608)
MENS_DOOR, WOMENS_DOOR = (224, 288), (512, 576)
DOOR_LINE_Y = 1168            # the restroom doors close across the middle of their doorways
KITCHEN_DOOR = (-32, 32)      # the break room door, in the lobby's north wall behind the desk
KITCHEN_DOOR_Y = LOBBY_N + 16 # where it closes (its doorway runs LOBBY_N .. LOBBY_N + 32)
KITCHEN_X = (-160, 160)       # the break room
KITCHEN_S, KITCHEN_N = LOBBY_N + 32, 1216
MECH_DOOR = (-448, -384)      # the locked steel door to the mechanical room, lobby north wall
MECH_DOOR_Y = LOBBY_N + 16
MECH_X = (-880, -288)         # mechanical room: a strip behind the lobby wall (MECH_S..MECH_N) ...
MECH_S, MECH_N = LOBBY_N + 32, 1008
MECH_WEST = (-880, -656, 1200)  # ... and a bigger block at its west end, past the lobby's west wall, up to y 1200
DOOR_IDS = {MENS_DOOR: 1, WOMENS_DOOR: 2, KITCHEN_DOOR: 3, MECH_DOOR: 4}   # line id of each door's blocking line (SurvSwingDoor arg0)
SWING_LOCKED, SWING_STEEL = 1, 2  # SurvSwingDoor arg1 flags
MECH_DOOR_LOCKED = True          # nothing unlocks it: the way in is the ventilation duct (False = open, for testing)
# Ventilation duct, 48 wide, floor 16 / ceiling 48 (crouch): from the lobby's west wall (x -640,
# y DUCT_LOBBY) west to the column DUCT_COL, north, then east through the mechanical room's
# west wall (x -880, y DUCT_MECH). A breakable SurvVentCover in each opening.
DUCT_LOBBY = (752, 800)
DUCT_MECH = (992, 1040)
DUCT_COL = (-960, -912)        # the north-south run, 32 units of solid from the room's wall
VENT_IDS = {"U": 6}    # line id of each covered duct opening (X <-> room): blocks until its cover breaks
# the lobby end (L) stands open: its cover lies on the floor in front, a corpse beside it
ELEV_HALL_X = (-272, -192)    # the side hallways off the lobby: 80 wide
REST_HALL_X = (192, 272)
STALL_W, STALL_D = 64, 64


def region_at(x, y):
    """Region letter of the cell whose lower-left corner is (x, y); '#' = solid."""
    cx, cy = x + CELL / 2, y + CELL / 2
    if -128 <= cx < 128 and VEST_S <= cy < 0:
        return "V"
    if KITCHEN_DOOR[0] <= cx < KITCHEN_DOOR[1] and LOBBY_N <= cy < KITCHEN_S:       # break room doorway
        return "D" if cy < KITCHEN_DOOR_Y else "G"
    if KITCHEN_X[0] <= cx < KITCHEN_X[1] and KITCHEN_S <= cy < KITCHEN_N:
        return "K"
    if MECH_DOOR[0] <= cx < MECH_DOOR[1] and LOBBY_N <= cy < MECH_S:              # mechanical room doorway
        return "W" if cy < MECH_DOOR_Y else "Z"
    if MECH_X[0] <= cx < MECH_X[1] and MECH_S <= cy < MECH_N:
        return "U"
    if MECH_WEST[0] <= cx < MECH_WEST[1] and MECH_N <= cy < MECH_WEST[2]:
        return "U"
    if DUCT_COL[0] <= cx < -640 and DUCT_LOBBY[0] <= cy < DUCT_LOBBY[1]:          # ventilation duct
        return "X"
    if DUCT_COL[0] <= cx < DUCT_COL[1] and DUCT_LOBBY[0] <= cy < DUCT_MECH[1]:
        return "X"
    if DUCT_COL[1] <= cx < MECH_X[0] and DUCT_MECH[0] <= cy < DUCT_MECH[1]:
        return "X"
    if -64 <= cx < 64 and HALL_S + 32 <= cy < VEST_S:
        return "H"
    if -64 <= cx < 64 and HALL_S <= cy < HALL_S + 32:
        return "O"
    if ELEV_HALL_X[0] <= cx < ELEV_HALL_X[1] and LOBBY_N <= cy < ELEV_S:           # hallway to the elevators
        return "Y"
    if -608 <= cx < -192 and ELEV_S <= cy < ELEV_N:
        return "E"
    for ax in ELEV_ALCOVES:
        if ax <= cx < ax + 64 and (ELEV_N <= cy < ELEV_N + 32 or ELEV_S - 32 <= cy < ELEV_S):
            return "A"
    if ELEV_CAR_X <= cx < ELEV_CAR_X + 64 and ELEV_N + 32 <= cy < ELEV_N + 96:
        return "C"
    if REST_HALL_X[0] <= cx < REST_HALL_X[1] and LOBBY_N <= cy < REST_HALL[0]:      # hallway to the restrooms
        return "J"
    if 192 <= cx < 608 and REST_HALL[0] <= cy < REST_HALL[1]:
        return "R"
    if REST_HALL[1] <= cy < REST_S and (MENS_DOOR[0] <= cx < MENS_DOOR[1] or WOMENS_DOOR[0] <= cx < WOMENS_DOOR[1]):
        return "D" if cy < DOOR_LINE_Y else "G"                # split where the door closes
    if REST_S <= cy < REST_N:
        if MENS[0] <= cx < MENS[1]:
            return "M"
        if WOMENS[0] <= cx < WOMENS[1]:
            return "N"
    if not (-640 <= cx < 640 and 0 <= cy < LOBBY_N):
        return "#"
    for px in (-352, 352):                                     # two pillars
        if px - 32 <= cx < px + 32 and 256 <= cy < 320:
            return "#"
    staff = -288 <= cx < 288 and 576 <= cy < 800
    return "S" if staff else "L"


# lobby ceiling lights, SurvLobbyLight fixtures under the flat ceiling (centre x, y, shot up?)
PANELS = [(x, y, (x, y) in ((224, 160), (-448, 384))) for x in (-448, -224, 0, 224, 448) for y in (160, 384)]
PANELS += [(x, 704, False) for x in (-192, 0, 192)]


# --- things -----------------------------------------------------------------
PLAYER = 1
BLAST_DOOR = 20009
COUNTER, DRAWERS, OFFICE_CHAIR, LOBBY_CHAIR, COFFEE_TABLE, PLANT = 20060, 20061, 20062, 20063, 20064, 20065
MONITOR = 20097                                               # SurvDeskMonitor (on the desk)
SIGN, ELEV_DOOR, ELEV_PANEL, STALL, TOILET, SINK, MIRROR = 20066, 20067, 20068, 20069, 20070, 20071, 20072
SWING_DOOR = 20073
ELEV_BUTTONS = 20106                                          # SurvElevatorButtons (inside the working car)
BREAK_TABLE, KITCHEN_CHAIR, KITCHEN_COUNTER, KITCHEN_CABINET, MICROWAVE, FRIDGE = range(20074, 20080)
SIGN_RECEPTION, SIGN_ELEVATORS, SIGN_RESTROOMS, SIGN_MEN, SIGN_WOMEN, SIGN_EMPLOYEES, SIGN_MECHANICAL = range(7)
LOCKER = 20002
GENERATOR, JANITOR_CART, JANITOR_SHELF, MOP_BUCKET, WET_FLOOR_SIGN = range(20090, 20095)
VENT_COVER = 20104
FALLEN_VENT_COVER = 20105
CEILING_LIGHT = 20107                                         # SurvCeilingLight: arg0 kind, arg1 mode
LOBBY_LIGHT = 20108                                           # SurvLobbyLight: the visible lobby fixture, arg1 mode
LAMP_PANEL, LAMP_EMERGENCY, LAMP_CAR = 0, 1, 2
LAMP_STEADY, LAMP_FLICKER, LAMP_OFF = 0, 1, 2     # SurvCeilingLight arg1 (LAMP_OFF: until switched on)
CRAFTING_TABLE = 20025
SEATED_MARINE = 20118                                         # SurvSeatedMarine (NPC, dialogue.txt "marine")
SCRAP = 20010
TRASH_CAN, CORPSE, PLANKS, ELECTRONICS, FOOD = 20022, 20003, 20024, 20098, 20014
GIBBED_MARINE, GIBS, BLOOD_POOL = 20110, 20111, 20112   # SurvGibbedMarine (organ pile), SurvBloodFlesh, SurvBloodPool
# dead staff: SurvDeadScientist / SurvScientistCorpse (arg0 0-8: head first / feet first / side x fair / olive / dark) and
# SurvDeadFemaleScientist / SurvFemaleScientistCorpse (arg0 0-5: head first / side x fair / olive / dark); *_CORPSE searchable
SCIENTIST, SCIENTIST_CORPSE, FEMALE_SCIENTIST, FEMALE_SCIENTIST_CORPSE = 20144, 20146, 20147, 20148


def chair_row(x0, y0, dx, dy, n, angle):
    """n lobby chairs from (x0, y0) stepping (dx, dy), all facing angle. Each seat has
    an armrest on its own left; the seat furthest to the right gets both."""
    import math
    a = math.radians(angle)
    right = (-math.sin(a), math.cos(a))          # seat's right, seen from its front
    seats = [(x0 + i * dx, y0 + i * dy) for i in range(n)]
    end = max(seats, key=lambda p: p[0] * right[0] + p[1] * right[1])
    return [(x, y, angle, LOBBY_CHAIR, 1 if (x, y) == end else 0) for x, y in seats]


def build_things():
    t = [(0, -96, 90, PLAYER, 0)]
    # the facility's front door seen from inside: same SurvBlastDoor as CANYON, its 128x128
    # box in the hall, the door slab (front edge of the box) flush with the vestibule wall
    t.append((0, VEST_S - 64, 90, BLAST_DOOR, 0))
    # front desk: 14 counter segments facing the lobby (south), the staff platform behind
    for i in range(14):
        x = -208 + 32 * i
        if i in (5, 9):
            t.append((x, 560, 270, DRAWERS, 0))
        else:
            v = 1 if i == 0 else 2 if i == 13 else 0
            t.append((x, 560, 270, COUNTER, v))
            if i in (3, 7, 11):                        # a monitor on the staff-side work surface
                t.append((x, 568.5, 270, MONITOR, 0, 31))
    t.append((0, 546, 270, SIGN, SIGN_RECEPTION, 8))   # on the desk's front face, middle, under the band
    t += [(-144, 604, 265, OFFICE_CHAIR, 0), (-16, 600, 280, OFFICE_CHAIR, 0),
          (112, 620, 200, OFFICE_CHAIR, 1), (190, 606, 250, OFFICE_CHAIR, 0)]
    # a survivor to talk to, slumped on the floor against the front of the desk
    t.append((-112, 516, 270, SEATED_MARINE, 0))
    # the reception staff, dead behind their desk (staff platform, back of it): a man (searchable) and a woman
    t += [(-200, 724, 0, SCIENTIST_CORPSE, 1), (168, 716, 0, FEMALE_SCIENTIST, 5), (150, 690, 0, BLOOD_POOL, 2)]
    # lobby seating: a group either side of the aisle, two rows facing each other
    for side in (-1, 1):
        xs = -560 if side < 0 else 488
        t += chair_row(xs, 176, 24, 0, 4, 90)
        t += chair_row(xs, 288, 24, 0, 4, 270)
        t.append((xs + 36, 232, 90, COFFEE_TABLE, 0))
    # chairs along the side walls, a table in front
    t += chair_row(-624, 416, 0, 24, 5, 0)
    t.append((-572, 464, 0, COFFEE_TABLE, 0))
    t += chair_row(624, 416, 0, 24, 5, 180)
    t.append((572, 464, 180, COFFEE_TABLE, 0))
    # plants
    t += [(-604, 36, 45, PLANT, 0), (604, 36, 135, PLANT, 1), (-604, 860, 315, PLANT, 1),
          (604, 860, 225, PLANT, 0), (-316, 560, 0, PLANT, 0), (316, 560, 0, PLANT, 1),
          (-352, 352, 0, PLANT, 0), (352, 224, 0, PLANT, 1), (430, 540, 30, PLANT, 2),
          (-96, 860, 0, PLANT, 0), (96, 860, 0, PLANT, 1)]
    t += [(-400, 16, 90, TRASH_CAN, 0), (400, 16, 90, TRASH_CAN, 0), (ELEV_HALL_X[0] - 18, LOBBY_N - 16, 270, TRASH_CAN, 0)]   # last: against the wall, left of the elevator hallway
    # the battle came through here
    t += [(90, 440, 0, BLOOD_POOL, 0), (-40, 650, 0, BLOOD_POOL, 1),
          (-500, 700, 0, GIBBED_MARINE, 0), (300, 230, 0, GIBS, 0), (40, 650, 0, CORPSE, 6),
          (-180, 120, 0, BLOOD_POOL, 2)]
    # a few pickups
    t += [(520, 700, 0, PLANKS, 0), (-150, 660, 0, ELECTRONICS, 0), (560, 340, 0, FOOD, 0)]
    # signs over the two hallways (on the lobby's north wall, above the 128-high openings)
    t += [(sum(ELEV_HALL_X) // 2, LOBBY_N - 1, 270, SIGN, SIGN_ELEVATORS, 150),
          (sum(REST_HALL_X) // 2, LOBBY_N - 1, 270, SIGN, SIGN_RESTROOMS, 150)]
    t += elevator_things() + restroom_things() + kitchen_things() + mech_things() + light_things()
    return t


def lamp(x, y, kind, mode):
    return (x, y, 0, CEILING_LIGHT, kind, None, mode)


def light_things():
    """Dynamic lights under the light fixtures (SurvCeilingLight hangs itself under the ceiling)."""
    t = [(x, y, 0, LOBBY_LIGHT, 0, None, LAMP_FLICKER if broken else LAMP_STEADY) for x, y, broken in PANELS]
    # elevators: emergency lighting (none in the hallway: it would shine through into the
    # mechanical room; the hall's lamps hang on its north side, away from that room)
    t += [lamp(-512, 1200, LAMP_EMERGENCY, LAMP_STEADY), lamp(-336, 1200, LAMP_EMERGENCY, LAMP_STEADY)]
    t.append(lamp(ELEV_CAR_X + 32, ELEV_N + 64, LAMP_CAR, LAMP_OFF))            # the car: on as its doors open
    t.append(lamp(sum(MENS) // 2, 1264, LAMP_PANEL, LAMP_STEADY))
    t.append(lamp(sum(WOMENS) // 2, 1264, LAMP_PANEL, LAMP_FLICKER))
    t += [lamp(-480, 968, LAMP_PANEL, LAMP_FLICKER), lamp(-768, 1104, LAMP_PANEL, LAMP_FLICKER)]   # mechanical room, shot up
    return t


def elevator_things():
    """Six elevators facing each other across the hall, all dead."""
    t = []
    variants = {(-576, "n"): 0, (-480, "n"): 1, (-384, "n"): 0, (-576, "s"): 2, (-480, "s"): 0, (-384, "s"): 0}
    for ax in ELEV_ALCOVES:
        working = ax == ELEV_CAR_X                                               # the player can open it (its buttons wait for the brake)
        t.append((ax + 32, ELEV_N + 31, 270, ELEV_DOOR, variants[(ax, "n")], None, ELEV_CAR_ID if working else 0))
        t.append((ax + 32, ELEV_S - 31, 90, ELEV_DOOR, variants[(ax, "s")]))
        px = ax + 80                                                             # buttons right of each door
        t.append((px, ELEV_N - 1, 270, ELEV_PANEL, 0, 40))
        t.append((px - 96, ELEV_S + 1, 90, ELEV_PANEL, 0, 40))                   # (right as seen from the north)
    t.append((ELEV_CAR_X + 63, ELEV_N + 48, 180, ELEV_BUTTONS, 0, 36))         # on the car's east wall, by the door
    t.append((ELEV_CAR_X + 32, ELEV_N + 64, 270, PLAYER, 2))                  # back up from BASEMENT01 (SurvElevatorButtons.LOBBY_CAR_START)
    t += [(-592, ELEV_N - 16, 315, PLANT, 1), (-592, ELEV_S + 16, 45, PLANT, 2), (-224, ELEV_N - 16, 270, TRASH_CAN, 0)]
    t += [(-548, ELEV_S + 44, 120, CORPSE, 1), (-530, ELEV_S + 70, 0, BLOOD_POOL, 0)]
    return t


def stalls(x0, variants, t, lines, region):
    """A row of stalls along a restroom's north wall from x0, one per variant (0 shut,
    1 open, 2 door torn off); toilets in the ones that can be entered. Blocking lines
    for the partitions and the front pilasters (and a shut door)."""
    front = REST_N - STALL_D
    for i, v in enumerate(variants):
        sx = x0 + i * STALL_W
        t.append((sx + STALL_W // 2, REST_N - 1, 270, STALL, v))
        if v:
            t.append((sx + STALL_W // 2, REST_N - 16, 270, TOILET, 0))
    x1 = x0 + len(variants) * STALL_W
    for i in range(1, len(variants)):                                        # partitions
        lines.append(((x0 + i * STALL_W, front), (x0 + i * STALL_W, REST_N - 1), region))
    for i, v in enumerate(variants):                                         # fronts
        sx, ex = x0 + i * STALL_W, x0 + (i + 1) * STALL_W
        a = sx + 1 if sx == x0 else sx
        b = ex - 1 if ex == x1 else ex
        if v == 0:
            lines.append(((a, front), (b, front), region))
        else:
            lines.append(((a, front), (sx + 12, front), region))
            lines.append(((sx + 52, front), (b, front), region))


def restroom_things():
    t, lines = [], []
    stalls(MENS[0], (1, 2, 0), t, lines, "M")
    stalls(WOMENS[0], (0, 1, 1), t, lines, "N")
    for y, sv, mv in ((1216, 0, 1), (1264, 1, 2)):                          # men's: sinks on the west wall
        t.append((MENS[0] + 9, y, 0, SINK, sv))
        t.append((MENS[0] + 1, y, 0, MIRROR, mv, 44))
    for y, sv, mv in ((1216, 1, 0), (1264, 0, 1)):                          # women's: on the east wall
        t.append((WOMENS[1] - 9, y, 180, SINK, sv))
        t.append((WOMENS[1] - 1, y, 180, MIRROR, mv, 44))
    t += [(MENS_DOOR[1] + 48, REST_HALL[1] - 1, 270, SIGN, SIGN_MEN, 60),
          (WOMENS_DOOR[0] - 40, REST_HALL[1] - 1, 270, SIGN, SIGN_WOMEN, 60)]
    t += [(360, REST_S + 16, 90, TRASH_CAN, 0), (440, REST_S + 16, 90, TRASH_CAN, 0)]
    for door in (MENS_DOOR, WOMENS_DOOR):                                    # swing doors, push side = hall
        t.append((sum(door) // 2, DOOR_LINE_Y, 270, SWING_DOOR, DOOR_IDS[door]))
    t += [(300, 1250, 0, BLOOD_POOL, 1), (560, 1260, 0, GIBS, 1)]
    STALL_LINES[:] = lines
    return t


STALL_LINES = []        # filled by restroom_things(): (a, b, region) blocking lines


def mech_things():
    """The mechanical / janitor room behind a locked steel swing door: the elevators'
    wrecked emergency brake unit (SurvGenerator, the generator model) in the west block
    (control panel facing into the room, sparking), lockers at the strip's east end, the
    janitor's shelf, cart, mop bucket, a wet floor sign and a crafting table someone set up
    by the brake unit."""
    t = []
    t.append((sum(MECH_DOOR) // 2, MECH_DOOR_Y, 270, SWING_DOOR, DOOR_IDS[MECH_DOOR], None,
              (SWING_LOCKED if MECH_DOOR_LOCKED else 0) | SWING_STEEL))
    t.append((sum(MECH_DOOR) // 2, LOBBY_N - 1, 270, SIGN, SIGN_MECHANICAL, 100))
    gx = (MECH_WEST[0] + MECH_WEST[1]) // 2 - 16
    t.append((gx, 1104, 90, GENERATOR, 0))                    # length north-south, panel on its east side
    t += [(gx + 44, 1060, 0, SCRAP, 0), (gx + 52, 1150, 0, SCRAP, 0)]   # bits blown off it
    for x in (MECH_X[1] - 12, MECH_X[1] - 36, MECH_X[1] - 60):          # lockers on the north wall
        t.append((x, MECH_N - 13, 270, LOCKER, 0))
    t.append((-540, MECH_N - 1, 270, JANITOR_SHELF, 0))       # back against the north wall
    t.append((-704, 1156, 0, JANITOR_CART, 0))                # in the west block, clear of the strip
    t.append((-787, 944, 90, CRAFTING_TABLE, 0))              # set up already: back to the south wall
    # duct covers: 24 inside each opening, facing out (the grille is drawn at the wall)
    # the lobby end is open: the pried-off cover on the floor, a dead marine slumped beside it
    t += [(-612, sum(DUCT_LOBBY) / 2 + 10, 20, FALLEN_VENT_COVER, 0),
          (-614, DUCT_LOBBY[0] - 30, 150, CORPSE, 5), (-600, DUCT_LOBBY[0] - 40, 0, BLOOD_POOL, 2)]
    t.append((MECH_X[0] - 24, sum(DUCT_MECH) / 2, 0, VENT_COVER, VENT_IDS["U"]))
    t.append((-700, 1120, 30, MOP_BUCKET, 0))                 # beside the cart (just south of it)
    t.append((-352, MECH_S + 18, 200, WET_FLOOR_SIGN, 0))
    return t


def kitchen_things():
    """The staff break room: counter run along the north wall (sink, two searchable
    cupboards, the microwave on the counter), the fridge in the north-east corner, a
    table with four chairs (one knocked over), and the fighting that reached it."""
    t = []
    cy = KITCHEN_N - 12                                       # counter segments: back to the wall
    for i, x in enumerate(range(KITCHEN_X[0] + 16, KITCHEN_X[1] - 32, 32)):
        if x in (-112, 48):
            t.append((x, cy, 270, KITCHEN_CABINET, 0))
        else:
            t.append((x, cy, 270, KITCHEN_COUNTER, 1 if x == -48 else 0))
    t.append((80, KITCHEN_N - 13, 270, MICROWAVE, 0, 36))      # on the counter, near the back
    t.append((KITCHEN_X[1] - 16, KITCHEN_N - 14, 270, FRIDGE, 0))
    tx, ty = -8, 1056                                         # table, chairs facing it
    t.append((tx, ty, 0, BREAK_TABLE, 0))
    t += [(tx, ty - 34, 90, KITCHEN_CHAIR, 0), (tx + 34, ty + 4, 180, KITCHEN_CHAIR, 0),
          (tx - 30, ty + 2, 10, KITCHEN_CHAIR, 0), (tx + 14, ty + 50, 250, KITCHEN_CHAIR, 1)]
    t.append((KITCHEN_X[0] + 18, KITCHEN_S + 18, 0, TRASH_CAN, 0))
    # the fighting reached in here too
    t += [(40, 1110, 0, BLOOD_POOL, 0), (-120, 1000, 0, GIBS, 2),
          (100, 980, 0, FOOD, 0)]
    # two of the staff caught on their break: a woman (searchable) by the fridge, a man by the sink
    t += [(100, 1140, 0, FEMALE_SCIENTIST_CORPSE, 0), (-96, 1136, 0, SCIENTIST, 8)]
    # the door: push side = the lobby; EMPLOYEES ONLY over it on the lobby side
    t.append((0, KITCHEN_DOOR_Y, 270, SWING_DOOR, DOOR_IDS[KITCHEN_DOOR]))
    t.append((0, LOBBY_N - 1, 270, SIGN, SIGN_EMPLOYEES, 100))
    return t


# --- geometry -----------------------------------------------------------------
def main():
    cols, rows = (X1 - X0) // CELL, (Y1 - Y0) // CELL
    grid = [[region_at(X0 + c * CELL, Y0 + r * CELL) for c in range(cols)] for r in range(rows)]

    def reg(c, r):
        return grid[r][c] if 0 <= c < cols and 0 <= r < rows else "#"

    # unit edges: (axis, fixed coord, start, end) -> (front region, back region, v1, v2)
    vert_edges, horz_edges = {}, {}
    for r in range(rows):
        for c in range(cols + 1):
            a, b = reg(c - 1, r), reg(c, r)                  # west, east
            if a == b:
                continue
            x, y0, y1 = X0 + c * CELL, Y0 + r * CELL, Y0 + (r + 1) * CELL
            vert_edges[(x, y0)] = (b, a, (x, y0), (x, y1)) if b != "#" else (a, b, (x, y1), (x, y0))
    for r in range(rows + 1):
        for c in range(cols):
            a, b = reg(c, r - 1), reg(c, r)                  # south, north
            if a == b:
                continue
            y, x0, x1 = Y0 + r * CELL, X0 + c * CELL, X0 + (c + 1) * CELL
            horz_edges[(y, x0)] = (a, b, (x0, y), (x1, y)) if a != "#" else (b, a, (x1, y), (x0, y))

    # points where lines meet: a run may not pass through one (no T-junctions)
    vpts = {p for e in vert_edges.values() for p in (e[2], e[3])}
    hpts = {p for e in horz_edges.values() for p in (e[2], e[3])}

    lines = []
    for (x, y0), e in sorted(vert_edges.items()):
        if (x, y0 - CELL) in vert_edges and vert_edges[(x, y0 - CELL)][:2] == e[:2] and (x, y0) not in hpts:
            continue                                           # continues the run below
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

    letters = sorted({ch for row in grid for ch in row if ch != "#"})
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
        if (front, back) == ("O", "H"):        # Teleport_NewMap only fires from the front side
            front, back, a, b = back, front, b, a
        F = REGIONS[front]
        ld = {"v1": vert(a), "v2": vert(b), "sidefront": len(sidedefs)}
        sd = {"sector": sec_index[front], "offsetx": world_offset(a, b)}
        if back == "#":
            sd["texturemiddle"] = F[5]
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
                # the wall strip above an opening (upper texture) is drawn from the higher
                # ceiling down, like the solid walls around it, so the panels line up
                ld["dontpegtop"] = True
            ld["sideback"] = len(sidedefs)
            sidedefs.append(two_sided(B, F, {"sector": sec_index[back], "offsetx": world_offset(b, a)}))
            if {front, back} in ({"D", "G"}, {"W", "Z"}):      # a swing door's line: blocks while it's shut
                ld.update({"id": next(i for (x0, x1), i in DOOR_IDS.items() if x0 <= a[0] <= x1), "blocking": True})
            if "X" in (front, back):                           # a duct opening
                # the wall strips above and below the opening are drawn from the room's
                # ceiling down like the solid wall around them, so they line up with it
                ld.update({"dontpegtop": True, "dontpegbottom": True})
                room = back if front == "X" else front
                if room in VENT_IDS:                           # covered: blocks while the cover is on
                    ld.update({"id": VENT_IDS[room], "blocking": True})
            if {front, back} == {"A", "C"}:                    # the working elevator's doors: block while shut
                ld.update({"id": ELEV_CAR_ID, "blocking": True})
            if {front, back} == {"H", "O"}:                    # Teleport_NewMap CANYON, start 1
                ld.update({"special": 74, "arg0": CANYON_LEVELNUM, "arg1": 1, "playercross": True, "repeatspecial": True})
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
    for x, y, ang, typ, arg0, *rest in things:    # optional: height above the floor (or None), arg1
        props = {"x": float(x), "y": float(y), "type": typ, "angle": int(ang) % 360,
                 "skill1": True, "skill2": True, "skill3": True, "skill4": True, "skill5": True,
                 "single": True, "coop": True, "dm": True}
        if rest and rest[0]:
            props["height"] = float(rest[0])
        if arg0:
            props["arg0"] = arg0
        if len(rest) > 1 and rest[1]:
            props["arg1"] = rest[1]
        block("thing", props)
    for a, b, region in STALL_LINES:                  # stall partitions: blocking, invisible
        linedefs.append({"v1": vert(a), "v2": vert(b), "sidefront": len(sidedefs), "sideback": len(sidedefs) + 1,
                         "twosided": True, "blocking": True})
        sidedefs += [{"sector": sec_index[region]}, {"sector": sec_index[region]}]
    for x, y in vertices:
        block("vertex", {"x": float(x), "y": float(y)})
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
            sec["user_nospawn"] = 1      # night waves don't teleport in here
        sec.update(SECTOR_EXTRA.get(ch, {}))
        block("sector", sec)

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
    print("wrote %s: %d sectors, %d lines, %d things" % (OUT, len(letters), len(linedefs), len(things)))
    for r in range(rows - 1, -1, -1):
        print("".join(grid[r]))


if __name__ == "__main__":
    main()
