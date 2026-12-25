"""What stands in ATRIUM (tools/build/build_atrium.py calls build_things): the glazed slope's pieces, lamps, elevators, the
stations on the hall's floor and galleries, every room's furniture, and what the battle left.

A thing is (x, y, angle, type, arg0[, z[, arg1[, arg2]]]): z over the hall's floor (a storey k's floor is 256 k), None = on the
ground floor. Rooms are furnished in their own frame (Frame): u along the front, v away from it, angle 0 = facing the
front (out into the hall), 90 = facing toward +u, so one template serves any side of the building.
Each build checks that nothing solid stands in a wall, in the air or in something else (check).
"""
import math
import random

PLAYER = 1
LOCKER, COMPUTER, CORPSE, SCRAP, CHEMICALS, FOOD, CLEAN_WATER, BANDAGE, MEDKIT, WIRING, TRASH_CAN = 20002, 20008, 20003, 20010, 20012, 20014, 20015, 20016, 20017, 20019, 20022
LOBBY_CHAIR, COFFEE_TABLE, PLANT, SIGN, COUNTER = 20063, 20064, 20065, 20066, 20060
ELEV_DOOR, ELEV_PANEL, ELEV_BUTTONS = 20067, 20068, 20106
TRAVEL_DOOR = 20196                                     # a door to another map: arg1 its LevelNum, arg2 the player start there
STOOL, SHELF, SUPPLY_BOX = 20075, 20092, 20081
MONITOR, ELECTRONICS, PLASTIC, BROKEN_GLASS, COGS = 20097, 20098, 20100, 20101, 20102
CEILING_LIGHT, LOBBY_LIGHT = 20107, 20108
DEAD_MARINE, GIBBED_MARINE, GIBS, BLOOD_POOL, BRAINS = 20109, 20110, 20111, 20112, 20113
HANGING_SIGN, AMBIENCE = 20133, 20137
WILLARD = 20218                                         # SurvWillard (actors/npc/willard.zs)
RIFT_GATE, GATE_START = 20228, 2                       # SurvRiftGate (rift.zs) into the rift; player start 2 = back out of it
VAULT_DOOR = 20220                                      # SurvVaultDoor (actors/props/vault.zs): the east ground-floor rooms' doors
VAULT_TERMINAL = 20233                                  # SurvVaultTerminal: opens them; in the security floor's control room
SUN_LAMP = 20219                                        # SurvSunLamp (actors/props/sunlamp.zs): on, its cable to a floor socket behind it
BOTTLE, SCIENTIST, GIBBED_SCIENTIST, SCIENTIST_CORPSE, FEMALE_SCIENTIST, FEMALE_SCIENTIST_CORPSE = 20142, 20144, 20145, 20146, 20147, 20148
OFFICE_DESK, CABINET, TASK_CHAIR, PANEL, COPIER, COOLER, WHITEBOARD, BOOKSHELF = range(20160, 20176, 2)
BENCH, MICROSCOPE, CENTRIFUGE, RACK, CONSOLE, FUME_HOOD, CYLINDERS, ANALYZER, CHEM_CABINET, EXAM_TABLE, ROBOT, SCANNER, TANK, GLAZING = range(20182, 20196)
SWING_DOOR, KEY_READER = 20073, 20177                    # SurvSwingDoor (arg1 flags), SurvKeyReader (arg0 = its door's, arg1 0 = Jane's card)
DOOR_LOCKED, DOOR_GLASS, DOOR_POSTS = 1, 8, 32
KEY_DOOR_ID, READER_UP, READER_OUT = 10, 35, 7          # the first key door's number; a reader's foot over the floor; how far it stands off the wall (arg2)
MONITOR_WALL, SECURITY_CONSOLE, COMPUTER_PC = 20230, 20231, COMPUTER   # the security floor (actors/props/security.zs)
# the upper storeys' elevator doors, west to east (SurvElevatorDoor arg0: 2 pried apart, 3 off its track, 4 buckled and burnt): none works
BROKEN_DOORS = {1: (3, 4, 2, 3), 2: (4, 3, 4, 2), 3: (2, 4, 3, 4)}
BENCH_H, DESK_H = 34, 26
MONITOR_UP = 58                                         # a CCTV wall's foot over its floor
SIGN_LABS, SIGN_LEVEL3 = 9, 10
AIR, LAB_HUM = 1, 2
ROOM_D = 304                                            # a room's depth behind its front

# solid things: half their length across their front, half their depth, height (for check)
SIZE = {LOCKER: (12, 12, 60), TRASH_CAN: (10, 10, 30), LOBBY_CHAIR: (12, 12, 36), COFFEE_TABLE: (24, 14, 18), PLANT: (10, 10, 40), COUNTER: (16, 15, 44),
        STOOL: (9, 9, 32), SHELF: (18, 10, 64), SUPPLY_BOX: (16, 12, 24), OFFICE_DESK: (32, 16, 26), CABINET: (10, 10, 29), TASK_CHAIR: (10, 10, 36),
        PANEL: (32, 8, 48), COPIER: (15, 15, 50), COOLER: (9, 9, 64), WHITEBOARD: (31, 10, 72), BOOKSHELF: (20, 10, 78), BENCH: (32, 16, 34), RACK: (14, 14, 80),
        CONSOLE: (28, 15, 48), FUME_HOOD: (24, 15, 90), CYLINDERS: (17, 9, 56), ANALYZER: (26, 15, 50), CHEM_CABINET: (18, 9, 76), EXAM_TABLE: (36, 15, 28),
        ROBOT: (20, 20, 98), SCANNER: (42, 42, 92), TANK: (18, 18, 96), SECURITY_CONSOLE: (32, 15, 50), COMPUTER: (14, 14, 48), VAULT_TERMINAL: (15, 15, 69)}


class Frame:
    """A room seen from its front: put(u, v, angle, type, arg0, height over its floor)."""

    def __init__(self, A, room, out):
        self.r, self.out, self.z = room, out, A.at(room.k)
        self.w = (room.x1 - room.x0) if room.side == "n" else (room.y1 - room.y0)
        self.doors = [self.along(d) for d in room.doors]

    def along(self, d):
        r = self.r
        return d - r.x0 if r.side == "n" else d - r.y0 if r.side == "w" else r.y1 - d

    def put(self, u, v, angle, typ, arg0=0, up=None, *more):
        r = self.r
        x, y, turn = {"n": (r.x0 + u, r.y0 + 8 + v, 270), "w": (r.x1 - 8 - v, r.y0 + u, 0), "e": (r.x0 + 8 + v, r.y1 - u, 180)}[r.side]
        z = None if self.z == 0 and up is None else self.z + (up or 0)
        self.out.append((round(x, 1), round(y, 1), angle + turn, typ, arg0, z, *more))

    def clear(self, u, half):
        """Is this stretch of the front free of doorways?"""
        return all(abs(u - d) > half + 50 for d in self.doors)


FRONT, RIGHT, BACK, LEFT = 0, 90, 180, 270


def along(lo, hi, size, gap=0):
    """Middles of as many things of this size as fit from lo to hi, spread out."""
    n = int((hi - lo + gap) // (size + gap))
    if n < 1:
        return []
    step = (hi - lo - n * size) / n + size
    return [lo + step * (i + 0.5) for i in range(n)]


ROOM_LAMP, GALLERY_LAMP, LOBBY_LAMP = 60, 55, 38        # how strong the lamps are, percent (white walls)


def lamps(f, rng, n=None):
    """Ceiling fixtures; only the middle one casts light (each one costs frame time, and the hall sees many rooms)."""
    at = along(0, f.w, 250)
    for i, u in enumerate(at):
        real = i == len(at) // 2
        f.put(u, 150, 0, LOBBY_LIGHT, 0, 120, 1 if rng.random() < 0.16 else 0, 176, ROOM_LAMP if real else -1)


def bench_pair(f, u, v, rng, busy=0.6):
    """Two benches back to back, something on each, a stool or two."""
    for side, face in ((-1, FRONT), (1, BACK)):
        f.put(u, v + side * 17, face, BENCH, int(rng.random() < busy))
        x = rng.random()
        at = u + rng.choice((-14, 14)) * (-1 if side < 0 else 1)
        if x < 0.38:
            f.put(at, v + side * 24, face, MICROSCOPE, 0, BENCH_H)
        elif x < 0.62:
            f.put(at, v + side * 22, face, CENTRIFUGE, 0, BENCH_H)
        elif x < 0.8:
            f.put(at, v + side * 18, face + 180, MONITOR, 0, BENCH_H)
        if rng.random() < 0.6:
            f.put(u + rng.randint(-14, 14), v + side * 48, face + 180 + rng.randint(-35, 35), STOOL, 0)


def back_row(f, kinds, rng, lo=24, hi=None):
    """Things along the back wall, in the order of kinds until it is full."""
    u, hi, i = lo, hi or f.w - 24, 0
    while True:
        typ = kinds[i % len(kinds)]
        half, deep, _ = SIZE[typ]
        if u + 2 * half > hi:
            return
        f.put(u + half, ROOM_D - deep - 3, FRONT, typ)
        u += 2 * half + rng.choice((4, 8, 26))
        i += 1


def side_row(f, kinds, right, lo=100, hi=250):
    """Things along a side wall."""
    v, i = lo, 0
    while True:
        typ = kinds[i % len(kinds)]
        half, deep, _ = SIZE[typ]
        if v + 2 * half > hi:
            return
        f.put(f.w - deep - 8 if right else deep + 8, v + half, LEFT if right else RIGHT, typ)
        v += 2 * half + 6
        i += 1


def wet_lab(f, rng):
    for u in along(70, f.w - 70, 64, 2):
        if rng.random() < 0.88:
            bench_pair(f, u, 160, rng)
    back_row(f, (FUME_HOOD, FUME_HOOD, CHEM_CABINET, ANALYZER, CHEM_CABINET, COOLER), rng)
    side_row(f, (CYLINDERS, CHEM_CABINET), True)
    f.put(30, 60, 0, AMBIENCE, LAB_HUM, 40)


def bio_lab(f, rng):
    us = along(40, f.w - 40, 52, 34)
    for i, u in enumerate(us):
        f.put(u, ROOM_D - 26, FRONT, TANK, int(rng.random() < 0.3))
    for u in along(80, f.w - 80, 76, 60):
        f.put(u, 176, FRONT, EXAM_TABLE)
        f.put(u + rng.choice((-1, 1)) * 14, 142, BACK, STOOL)
    side_row(f, (CHEM_CABINET, CHEM_CABINET, CABINET), True)
    side_row(f, (CONSOLE, CABINET, CHEM_CABINET), False)
    f.put(40, 60, 0, AMBIENCE, LAB_HUM, 40)


def server_room(f, rng):
    for v, face in ((130, FRONT), (222, BACK)):
        for u in along(84, f.w - 84, 28, 0.5):
            if rng.random() < 0.93:
                f.put(u, v, face, RACK)
    side_row(f, (CONSOLE, CABINET), False, 60, 200)
    f.put(66, 90 + 15, RIGHT + 180, TASK_CHAIR)
    f.put(f.w / 2, 176, 0, AMBIENCE, LAB_HUM, 40)


def imaging(f, rng):
    mid = f.w / 2
    f.put(mid, ROOM_D - 62, FRONT, SCANNER)
    for s in (-1, 1):
        f.put(mid + s * 104, 236, FRONT, CYLINDERS if s > 0 else TANK, 0)
    for u in (mid - 80, mid + 80):
        if f.clear(u, 30):
            f.put(u, 62, FRONT, CONSOLE)
            f.put(u, 24, BACK, TASK_CHAIR)
    side_row(f, (CABINET, LOCKER, LOCKER, LOCKER), False)
    side_row(f, (CHEM_CABINET, ANALYZER), True)


def robotics(f, rng):
    for i, u in enumerate(along(60, f.w - 60, 170)):
        f.put(u, 214, FRONT + (20 if i % 2 else -25), ROBOT)
        f.put(u + 62, 120, BACK, CONSOLE)
        f.put(u + 58, 84, FRONT + 170, TASK_CHAIR, int(rng.random() < 0.3))
    back_row(f, (SHELF, CABINET, LOCKER, SHELF, CYLINDERS), rng)
    side_row(f, (BENCH,), True, 90, 230)


def offices(f, rng):
    for i, u in enumerate(along(56, f.w - 56, 130)):
        f.put(u, 200, BACK, OFFICE_DESK, int(rng.random() < 0.6))
        if rng.random() < 0.8:
            f.put(u, 194, FRONT, MONITOR, 0, DESK_H)
        f.put(u + rng.randint(-6, 6), 234, FRONT + rng.randint(-30, 30), TASK_CHAIR, int(rng.random() < 0.15))
        f.put(u + 46, 206, FRONT, CABINET)
    back_row(f, (BOOKSHELF, BOOKSHELF, PLANT, CABINET, COOLER, BOOKSHELF), rng)
    f.put(f.w - 24, 110, LEFT, COPIER)
    f.put(24, 80, 0, PLANT, int(rng.random() < 0.4))


def meeting(f, rng):
    mid = f.w / 2
    for u in (mid - 66, mid, mid + 66):
        f.put(u, 150, FRONT, OFFICE_DESK, int(rng.random() < 0.5))
        f.put(u, 183, BACK, OFFICE_DESK, 0)
        f.put(u + rng.randint(-8, 8), 118, BACK + rng.randint(-20, 20), TASK_CHAIR)
        f.put(u + rng.randint(-8, 8), 216, FRONT + rng.randint(-20, 20), TASK_CHAIR, int(rng.random() < 0.25))
    f.put(mid, ROOM_D - 26, FRONT, WHITEBOARD)
    back_row(f, (BOOKSHELF, PLANT), rng, 24, mid - 60)
    back_row(f, (BOOKSHELF, COOLER, CABINET), rng, mid + 60)


def storage(f, rng):
    back_row(f, (LOCKER, LOCKER, SHELF, CHEM_CABINET, SHELF, CYLINDERS, LOCKER), rng)
    for u in along(70, f.w - 70, 44, 40):
        f.put(u, 150, FRONT, SHELF)
        f.put(u, 172, BACK, SHELF)
    side_row(f, (CYLINDERS, SHELF), True)
    f.put(30, 190, RIGHT, SUPPLY_BOX)
    f.put(60, 224, 0, MEDKIT)


# --- storey 2 (the elevator's floor 5): the security offices. Nothing of the labs' up here: desks, computers, screens, filing,
# lockers, and the camera monitors watching the facility
def monitor_bank(f, u, n=2, up=MONITOR_UP):
    """n CCTV walls side by side on the back wall, centred on u (each 100 wide), a console in front of each, its chair."""
    for i in range(n):
        x = u + (i - (n - 1) / 2) * 100
        f.put(x, 311, FRONT, MONITOR_WALL, 0, up)
        f.put(x, 222, FRONT, SECURITY_CONSOLE)
        f.put(x + 4, 186, BACK, TASK_CHAIR)


def desk_row(f, rng, v, lo, hi):
    """Bench desks along u at v, each with a monitor on it (computer screens) and a chair, worked from the back side."""
    for u in along(lo, hi, 64, 30):
        f.put(u, v, BACK, OFFICE_DESK, int(rng.random() < 0.5))
        f.put(u + rng.choice((-12, 12)), v - 6, FRONT, MONITOR, 0, DESK_H)
        f.put(u + rng.randint(-6, 6), v + 34, FRONT + rng.randint(-30, 30), TASK_CHAIR)


def security_office(f, rng):
    monitor_bank(f, f.w / 2, 1 if f.w < 500 else 2)
    desk_row(f, rng, 96, 70, f.w - 70)
    side_row(f, (CABINET, CABINET, COMPUTER_PC, CABINET), False, 150, 280)
    side_row(f, (CABINET, LOCKER, LOCKER, COOLER), True, 150, 280)
    f.put(30, 40, 0, PLANT, int(rng.random() < 0.3))


def control_room(f, rng):
    """The monitoring room, the elevators in its back wall (build_atrium ELEV: u 262..730 of it kept clear): CCTV walls and
    consoles either side of them, a desk by each door, and in the middle, seen from the gallery, the vault doors' terminal."""
    f.put(f.w / 2, 170, FRONT, VAULT_TERMINAL)
    monitor_bank(f, 160)
    monitor_bank(f, f.w - 160)
    for u in (150, f.w - 150):
        f.put(u, 70, BACK, OFFICE_DESK, 1)
        f.put(u - 14, 64, FRONT, MONITOR, 0, DESK_H)
        f.put(u + 16, 64, FRONT, MONITOR, 0, DESK_H)
        f.put(u, 104, FRONT, TASK_CHAIR)
    f.put(24, 140, RIGHT, COOLER)


def armory(f, rng):
    """The guards' locker room and store."""
    back_row(f, (LOCKER, LOCKER, LOCKER, SHELF), rng)
    side_row(f, (LOCKER, LOCKER, LOCKER), True, 100, 280)
    for u in along(90, f.w - 90, 32, 70):
        f.put(u, 150, rng.choice((0, 90, 180)), SUPPLY_BOX)
    f.put(60, 70, RIGHT, OFFICE_DESK, 0)
    f.put(60, 70, RIGHT, MONITOR, 0, DESK_H)
    f.put(96, 66, LEFT, TASK_CHAIR)


def interview(f, rng):
    """An interview room and its observation desk."""
    mid = f.w / 2
    f.put(mid, 190, FRONT, OFFICE_DESK, 0)
    f.put(mid, 224, FRONT, TASK_CHAIR)
    f.put(mid, 156, BACK, TASK_CHAIR)
    monitor_bank(f, 120, 1)
    side_row(f, (CABINET, CABINET), True, 120, 240)
    f.put(f.w - 40, 60, 0, COOLER)


def records(f, rng):
    """Case files: rows of filing cabinets, shelves, a desk with its computer, the copier."""
    for v in (150, 200):
        for u in along(100, f.w - 100, 20, 4):
            f.put(u, v, FRONT if v == 150 else BACK, CABINET)
    back_row(f, (BOOKSHELF, BOOKSHELF, CABINET), rng)
    desk_row(f, rng, 70, 60, 200)
    f.put(f.w - 26, 80, LEFT, COPIER)


def rift_gate(f, rng):
    """The vault room with the big rift (SurvRiftGate) at its back, nothing else in it; coming back out of the rift, the
    player stands in front of it facing the vault door, just past where the vault's leaf swings (unswept would take it out)."""
    f.put(f.w / 2, 230, FRONT, RIFT_GATE)
    f.put(f.w / 2, 150, FRONT, PLAYER, GATE_START)


KINDS = {("w", 0): (wet_lab, server_room, bio_lab), ("e", 0): (imaging, rift_gate, wet_lab), ("n", 0): (offices, None, storage),
         ("w", 1): (wet_lab, offices), ("e", 1): (bio_lab, server_room), ("n", 1): (storage, meeting, wet_lab),
         ("w", 2): (security_office, armory), ("e", 2): (security_office, interview), ("n", 2): (records, control_room, security_office),
         ("w", 3): (bio_lab,), ("e", 3): (wet_lab,), ("n", 3): (imaging, offices, storage)}


def room_things(A):
    out = []
    for r in A.ROOMS:
        make = KINDS[r.side, r.k][r.i]
        if not make:
            continue
        rng = random.Random("%s%d%d" % r[:3])
        f = Frame(A, r, out)
        make(f, rng)
        lamps(f, rng)
        # the battle went through here as well
        for typ, n, p in ((SCIENTIST, 9, 0.22), (FEMALE_SCIENTIST, 6, 0.2), (SCIENTIST_CORPSE, 9, 0.18), (FEMALE_SCIENTIST_CORPSE, 6, 0.14), (DEAD_MARINE, 9, 0.18),
                          (GIBBED_SCIENTIST, 3, 0.12), (GIBS, 3, 0.2)):
            if rng.random() < p:
                u, v = rng.uniform(70, f.w - 70), rng.choice((rng.uniform(40, 84), rng.uniform(60, 90)))
                f.put(u, v, 0, typ, rng.randrange(n))
                f.put(u + rng.uniform(-14, 14), v - 8, 0, BLOOD_POOL, rng.randrange(3))
        for typ, p in ((BROKEN_GLASS, 0.5), (ELECTRONICS, 0.18), (CHEMICALS, 0.16), (WIRING, 0.12), (FOOD, 0.1), (CLEAN_WATER, 0.1), (BANDAGE, 0.1), (BOTTLE, 0.14), (PLASTIC, 0.15)):
            if rng.random() < p:
                f.put(rng.uniform(60, f.w - 60), rng.uniform(24, 90), 0, typ)
    return out


# --- the hall -----------------------------------------------------------------------
def glazing(A):
    """The slope: ten bays of glass bands and concrete beams, and the two ribs over them. A few bays are shot out."""
    out = []
    shot = {(0, 3), (1, 6), (0, 7), (2, 2)}

    def piece(x, t, kind):
        y = max(A.RUN * t, 1)
        out.append((x, round(y, 2), 90, GLAZING, kind, round(A.SILL + A.RISE * y / A.RUN, 2)))
    for i in range(2 * A.HW // A.BAY):
        x = -A.HW + A.BAY * (i + 0.5)
        for t in (0.0, *(b[1] for b in A.BANDS)):
            piece(x, t, 2)
        for n, (t, _) in enumerate(A.BANDS):
            piece(x, t, 3 if n == 3 else 1 if (n, i) in shot else 0)
    for s in (-1, 1):                                    # model +x is west here: they face north
        for q in range(4):
            piece(s * (375 - 10 * q), q / 4, 4 if s > 0 else 5)
    return out


def elevators(A):
    N = A.NORTH
    t = [(A.ELEV_CAR + 32, N + 64, 270, PLAYER, 0)]
    t.append((-A.HW + 32, sum(A.STAIR_DOOR) / 2, 0, PLAYER, A.STAIR_START))     # come up OFFICE's stairs: by the door, facing in
    t.append((-A.HW - A.STAIR_DOOR_D + 1, sum(A.STAIR_DOOR) / 2, 0, TRAVEL_DOOR, 0, None, A.OFFICE_LEVELNUM, A.STAIR_START))
    for k in (0, *A.LEVELS):                             # the elevators' doors on every storey; upstairs they are all broken
        z = A.at(k)
        for i, (ax, look) in enumerate(A.ELEV.items()):
            car = not k and ax == A.ELEV_CAR
            t.append((ax + 32, N + 31, 270, ELEV_DOOR, BROKEN_DOORS[k][i] if k else look, z or None, A.ELEV_CAR_ID if car else 0))
        for px in (-144, 112):
            t.append((px, N - 1, 270, ELEV_PANEL, int(k > 0), z + 40))
    t += [(A.ELEV_CAR + 63, N + 48, 180, ELEV_BUTTONS, 0, 36), (A.ELEV_CAR + 32, N + 64, 0, CEILING_LIGHT, 2)]
    t += [(x, y, 0, LOBBY_LIGHT, 0, 120, 1 if (x, y) == (130, 1700) else 0, 200, LOBBY_LAMP) for x in (-130, 130) for y in (1550, 1700)]
    t += [(s * 238, 1520 + 25 * i, 0 if s < 0 else 180, LOBBY_CHAIR, 0) for s in (-1, 1) for i in range(4)]
    t += [(s * 236, 1640, 0, PLANT, int(s > 0)) for s in (-1, 1)] + [(236, 1770, 180, TRASH_CAN, 0)]
    t += [(0, 1500, 270, HANGING_SIGN, SIGN_LABS), (0, 1440, 90, HANGING_SIGN, SIGN_LEVEL3), (0, A.FRONT - 1, 270, SIGN, 1, 190)]
    t += [(-60, 1600, 0, DEAD_MARINE, 4), (-40, 1590, 0, BLOOD_POOL, 0), (150, 1590, 0, SCIENTIST_CORPSE, 7), (40, 1530, 0, GIBS, 1)]
    return t


def islands(xs, ys, rng, z=None):
    """Rows of bench pairs in the open: worked at from the south and the north."""
    t = []
    for y in ys:
        for x in xs:
            for s, a in ((-1, 270), (1, 90)):
                t.append((x, y + s * 17, a, BENCH, int(rng.random() < 0.6), z))
                r = rng.random()
                top = (z or 0) + BENCH_H
                at = x + rng.choice((-14, 14))
                if r < 0.4:
                    t.append((at, y + s * 24, a, MICROSCOPE, 0, top))
                elif r < 0.65:
                    t.append((at, y + s * 22, a, CENTRIFUGE, 0, top))
                elif r < 0.85:
                    t.append((at, y + s * 18, a + 180, MONITOR, 0, top))
                if rng.random() < 0.5:
                    t.append((x + rng.randint(-14, 14), y + s * 50, a + 180 + rng.randint(-35, 35), STOOL, 0, z))
    return t


def ground(A):
    rng = random.Random(11)
    t = []
    # the middle: an industrial arm on a round dais, ringed by specimen tanks. The rest of the open floor has no laboratory
    # equipment: the wet lab, computing, examination and scanner stations that stood here are gone (the labs are in the rooms
    # and up on the galleries)
    dx, dy, dr, dh = A.DAIS
    t.append((dx, dy, 90, ROBOT, 0, dh))
    t.append((dx, dy + dr + 42, 270, WILLARD, 0))        # Willard, on the floor in front of the tanks, facing them
    t.append((dx, dy + dr + 104, 270, SUN_LAMP, 0))      # right behind him, facing the tanks too: the sun lamp, on
    for i in range(6):
        a = 30 + 60 * i
        t.append((dx + 116 * math.cos(math.radians(a)), dy + 116 * math.sin(math.radians(a)), a, TANK, int(i in (1, 4)), dh))
    # rolled as before and thrown away, so the random numbers of everything after (plant variants, angles) stay as they were
    for a in (0, 90, 180, 270):
        rng.randint(-25, 25)
    islands([-640 + 68 * i for i in range(5)], (400, 540), rng)
    # coming from the elevators: a desk, seats, plants
    t += [(-64 + 32 * i, 1120, 90, COUNTER, 1 if i == 4 else 2 if i == 0 else 0) for i in range(5)]
    t += [(-30, 1114, 270, MONITOR, 0, 31), (40, 1114, 270, MONITOR, 0, 31), (0, 1080, 90, TASK_CHAIR, 0)]
    for s in (-1, 1):
        t += [(s * 196 + 25 * i, 1290, 90, LOBBY_CHAIR, 0) for i in range(-2, 3)] + [(s * 196, 1330, 90, COFFEE_TABLE, 0)]
        t += [(s * 110, 1130, 0, PLANT, 0), (s * 270, 1290, 0, PLANT, 0)]
    # by the glass: seats looking out over the canyon, planters
    t += [(-60 + 25 * i, 170, 270, LOBBY_CHAIR, 0) for i in range(6)] + [(0, 120, 270, COFFEE_TABLE, 0)]
    for x, y, r in A.POOLS:
        t += [(x + r * 0.55 * math.cos(a), y + r * 0.55 * math.sin(a), rng.randrange(360), PLANT, int(rng.random() < 0.35), 18) for a in (0.4, 1.7, 2.9, 4.1, 5.3)]
        t.append((x, y, 0, PLANT, 0, 18))
    for s in (-1, 1):
        t += [(s * (1010 + 44 * i), 88, rng.randrange(360), PLANT, int(rng.random() < 0.3), 18) for i in range(6)]
        if s > 0:
            t += [(s * 1120 + 25 * i, 180, 270, LOBBY_CHAIR, 0) for i in range(-2, 3)]     # the west row is gone
    # under the galleries, along the room fronts
    t += [(-930, 700, 0, COOLER, 0), (930, 700, 180, COOLER, 0), (930, 480, 180, TRASH_CAN, 0), (-930, 1100, 0, TRASH_CAN, 0), (-700, 1440, 270, WHITEBOARD, 0),
          (700, 1448, 270, COPIER, 0), (-510, 1452, 270, COOLER, 0), (510, 1452, 270, CABINET, 0)]
    t += [(s * x, y, 0, PLANT, v) for s in (-1, 1) for x, y, v in ((844, 340, 0), (844, 1120, 1), (640, 1384, 0))]
    # the battle
    t += [(-120, 480, 0, DEAD_MARINE, 0), (-96, 470, 0, BLOOD_POOL, 1), (160, 440, 0, DEAD_MARINE, 5), (180, 430, 0, BLOOD_POOL, 0), (60, 980, 0, CORPSE, 7),
          (90, 966, 0, BLOOD_POOL, 2), (-560, 1160, 0, DEAD_MARINE, 6), (600, 1180, 0, GIBBED_MARINE, 0), (-590, 700, 0, SCIENTIST, 1), (-570, 690, 0, BLOOD_POOL, 0),
          (640, 690, 0, FEMALE_SCIENTIST, 3), (-500, 470, 0, FEMALE_SCIENTIST_CORPSE, 1), (-486, 466, 0, BLOOD_POOL, 2), (560, 470, 0, SCIENTIST_CORPSE, 2),
          (840, 230, 0, DEAD_MARINE, 3), (330, 360, 0, GIBBED_SCIENTIST, 1), (-860, 900, 0, GIBS, 2), (870, 1240, 0, SCIENTIST, 8), (884, 1230, 0, BLOOD_POOL, 1),
          (20, 330, 0, BRAINS, 1), (-240, 1000, 0, GIBS, 0)]
    t += [(-128 + 25 * i, 40 + 9 * (i % 3), 0, BROKEN_GLASS, 0) for i in range(0, 5, 2)] + [(-300, 600, 0, BROKEN_GLASS, 0), (170, 620, 0, BROKEN_GLASS, 0)]
    t += [(-220, 700, 0, CHEMICALS, 0), (640, 620, 0, WIRING, 0), (260, 300, 0, ELECTRONICS, 0), (-890, 1240, 0, BANDAGE, 0), (120, 1240, 0, FOOD, 0), (690, 1000, 0, SCRAP, 0),
          (-700, 260, 0, CLEAN_WATER, 0), (610, 390, 0, COGS, 0)]
    t += [(0, 620, 0, AMBIENCE, AIR, 500)]           # no lab hum down here: no machines
    t.append((690, 1200, 0, PLANT, 0))
    return t


def gallery_lamps(A):
    """Under every gallery, over the walkway below."""
    t = []
    for k in range(3):
        z = A.at(k) + 120
        n = 0
        for s in (-1, 1):
            for y in (430, 690, 950, 1232):
                if y > A.SOUTH[k + 1] + 40:
                    n += 1
                    t.append((s * 890, y, 0, LOBBY_LIGHT, 0, z, 1 if (n * 7 + k) % 9 == 0 else 0, 170, GALLERY_LAMP if y in (690, 1232) else -1))
            t.append((s * 450, 1420, 0, LOBBY_LIGHT, 0, z, 0, 225, -1))
        t.append((0, 1420, 0, LOBBY_LIGHT, 0, z, 0, 170, GALLERY_LAMP))
    return t


def galleries(A):
    """Stations up on the walkways: in their widest places, clear of the way along them."""
    rng = random.Random(5)
    t = []
    z1, z2, z3 = A.at(1), A.at(2), A.at(3)
    # storey 1: the corners behind the curves, wide enough for laboratories of their own
    for s in (-1, 1):
        t += [(s * 712, 1240, 225 if s < 0 else 315, TANK, 0, z1), (s * 752, 1190, 225 if s < 0 else 315, TANK, int(s > 0), z1), (s * 650, 1294, 225 if s < 0 else 315, TANK, 0, z1)]
        t += [(s * 710, 1356, 270, CONSOLE, 0, z1), (s * 710, 1318, 90, TASK_CHAIR, 0, z1)]
        t += [(s * 930, y, 180 if s > 0 else 0, kind, 0, z1) for y, kind in ((900, COOLER), (950, CHEM_CABINET), (640 if s < 0 else 1250, PLANT))]
    t += [(x, 1334, 90, BENCH, int(x != 0), z1) for x in (-68, 0, 68)] + [(x, 1376, 270 + rng.randint(-30, 30), STOOL, 0, z1) for x in (-60, 14)]
    t += [(-54, 1330, 90, MICROSCOPE, 0, z1 + BENCH_H), (10, 1330, 90, CENTRIFUGE, 0, z1 + BENCH_H), (72, 1334, 270, MONITOR, 0, z1 + BENCH_H)]
    t += [(s * 450, 1450, 270, WHITEBOARD, 0, z1) for s in (-1, 1)]
    # storey 2: the middle swells out over the hall: consoles looking down on it
    t += [(x, 1202 if x else 1186, 90, CONSOLE, 0, z2) for x in (-66, 0, 66)] + [(x + 3, 1240, 270 + rng.randint(-30, 30), TASK_CHAIR, 0, z2) for x in (-66, 0, 66)]
    t += islands((-204, 204), (1330,), rng, z2)
    t += [(x, 1300, 270, RACK, 0, z2) for x in (-42, -14, 14, 42)]
    for s in (-1, 1):
        t += [(s * 690, 1200, 0, TANK, int(s < 0), z2), (s * 640, 1330, 270, ANALYZER, 0, z2)]
        t += [(s * 930, y, 180 if s > 0 else 0, kind, 0, z2) for y, kind in ((700, PLANT), (860, COOLER), (1140, CABINET))]
    # storey 3: great corners under the roof
    for s in (-1, 1):
        t += [(s * x, y, 225 if s < 0 else 315, TANK, int((s, x) == (1, 700)), z3) for x, y in ((700, 1220), (750, 1170), (650, 1266))]
        t += islands((s * 708,), (1356,), rng, z3)
        t += [(s * 930, y, 180 if s > 0 else 0, kind, 0, z3) for y, kind in ((1100, CHEM_CABINET), (1190, COOLER))]
        t += [(s * 90 + 25 * i, 1440, 270, LOBBY_CHAIR, 0, z3) for i in range(-1, 2)]
    t += [(x, 1366, 90, CONSOLE, 0, z3) for x in (-32, 32)]
    # the terraces, on the roofs of the rooms below: plants, seats in the sun
    for k in (1, 2, 3):
        z, y0, y1 = A.at(k), A.SOUTH[k], A.S[k]
        mid = (y0 + y1) / 2 + 20
        for s in (-1, 1):
            t += [(s * (1000 + 60 * i), y0 + 40, rng.randrange(360), PLANT, int(rng.random() < 0.35), z) for i in range(5)]
            t += [(s * 1120 + 25 * i, mid + 40, 270, LOBBY_CHAIR, 0, z) for i in range(-2, 3)] + [(s * 1120, mid, 270, COFFEE_TABLE, 0, z)]
            t += [(s * 1230, mid, 0, PLANT, 0, z)]
    # what happened up here
    for x, y, typ, v, z in ((-850, 500, DEAD_MARINE, 2, z1), (860, 700, SCIENTIST, 5, z1), (-300, 1440, DEAD_MARINE, 8, z1), (420, 1350, FEMALE_SCIENTIST_CORPSE, 4, z1),
                            (880, 1120, GIBBED_MARINE, 2, z1), (0, 770, DEAD_MARINE, 1, z2), (-420, 735, SCIENTIST_CORPSE, 6, z2), (850, 560, FEMALE_SCIENTIST, 1, z2),
                            (-880, 960, CORPSE, 4, z2), (380, 1440, GIBBED_SCIENTIST, 2, z2), (-860, 1130, SCIENTIST, 3, z3), (880, 900, DEAD_MARINE, 7, z3),
                            (100, 1440, CORPSE, 1, z3), (-420, 1430, FEMALE_SCIENTIST, 5, z3), (1050, 760, SCIENTIST_CORPSE, 0, z3), (-1060, 350, DEAD_MARINE, 6, z1)):
        t += [(x, y, 0, typ, v, z), (x + 18, y - 10, 0, BLOOD_POOL, rng.randrange(3), z)]
    t += [(x, y, 0, typ, 0, z) for x, y, typ, z in ((-880, 720, CHEMICALS, z1), (870, 420, FOOD, z1), (560, 1440, WIRING, z1), (-870, 700, BANDAGE, z2), (300, 1440, CLEAN_WATER, z2),
                                                     (870, 1000, ELECTRONICS, z2), (-1060, 560, FOOD, z2), (870, 1200, MEDKIT, z3), (-880, 860, COGS, z3), (1180, 720, CLEAN_WATER, z3))]
    return t


# --- the view -------------------------------------------------------------------------
def sky(A):
    """OFFICE's canyon (its 3D skybox), seen from a storey higher."""
    ox, oy = A.office.SKY_AT
    out = []
    for x, y, a, typ, arg0, *rest in A.office.sky_things():
        out.append((x, y, a, typ, arg0, 760 if typ == A.office.SKY_VIEWPOINT else rest[0] if rest else None))
    return out


def check(A, things):
    """Solid things in walls, in the air or in each other."""
    boxes, bad = [], 0
    for x, y, ang, typ, arg0, *rest in things:
        if typ not in SIZE or y < -100 or (typ == STOOL and arg0 == 1) or (typ == PLANT and arg0 == 2):
            continue
        half, deep, h = SIZE[typ]
        c, s = abs(math.cos(math.radians(ang))), abs(math.sin(math.radians(ang)))
        bx, by = half * s + deep * c, half * c + deep * s                  # its length lies across its angle
        z = rest[0] if rest and rest[0] is not None else 0
        why = None
        for r in A.ROOMS:                                                    # someone must get through every doorway
            if A.at(r.k) != z and not (r.k == 0 and z < 20):
                continue
            for d in r.doors:
                fx, fy = (d, A.FRONT + 4) if r.side == "n" else (r.x1 - 4 if r.side == "w" else r.x0 + 4, d)
                far = 68 if A.reader_side(r) else 52                         # a key door's leaf swings this far
                hx, hy = (32, far) if r.side == "n" else (far, 32)
                if abs(x - fx) < hx + bx and abs(y - fy) < hy + by:
                    why = "in a doorway"
        for px, py in ((0, 0), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            col = A.column_at((x + px * (bx - 1.5) + 0.013, y + py * (by - 1.5) + 0.017))
            if col.base is None:
                why = "in rock"
                break
            floor = A.BASES[col.base][0]
            under = max([floor] + [b.z1 for b in col.blocks if b.z1 <= z + 1])
            if any(b.z0 < z + h - 1 and b.z1 > z + 1 for b in col.blocks) or floor > z + 1:
                why = "in a wall or floor"
            elif under < z - 1:
                why = "over the edge"
        for q in boxes:
            if abs(q[0] - x) < q[2] + bx - 1 and abs(q[1] - y) < q[3] + by - 1 and q[4] < z + h and z < q[5]:
                why = "in thing %d at (%d, %d)" % q[6:]
        boxes.append((x, y, bx, by, z, z + h, typ, x, y))
        if why:
            bad += 1
            print("  thing %d at (%d, %d, %d): %s" % (typ, x, y, z, why))
    return bad


# ATRIUM is the players' base: room to build in, and every placed prop is a model drawn on its own (~2000 of them took half the
# frame on the top floor, whatever their triangles). So only KEEP_SHARE of each kind of furniture / equipment stays, picked at
# random (THIN_SEED); what stood on one that went (a microscope on a bench, a monitor on a desk) goes with it. The dais in the
# middle (Willard, the tanks, the robot arm, the sun lamp) and the reception desk stay whole; bodies, gore, pickups, lamps, signs,
# doors and the glazing aren't props.
THINNED = {PLANT, RACK, BENCH, LOBBY_CHAIR, SHELF, CHEM_CABINET, STOOL, CABINET, TANK, TASK_CHAIR, BOOKSHELF, MICROSCOPE, LOCKER, CYLINDERS,
           COOLER, MONITOR, FUME_HOOD, CONSOLE, OFFICE_DESK, CENTRIFUGE, ANALYZER, EXAM_TABLE, COFFEE_TABLE, COPIER, WHITEBOARD, TRASH_CAN,
           ROBOT, SCANNER, SUPPLY_BOX}
SUPPORTS = {BENCH, OFFICE_DESK}
KEEP_SHARE, THIN_SEED = 0.4, 31
ON_TOP = 48                     # how near a support's middle something on top of it stands


def elevator_fronts(A, things):
    """Upstairs the elevators open on the middle north rooms: nothing solid (nor bodies or pickups) in front of their alcoves."""
    x0, x1 = min(A.ELEV) - 16, max(A.ELEV) + 64 + 16
    keep = {ELEV_DOOR, ELEV_PANEL, ELEV_BUTTONS, CEILING_LIGHT, LOBBY_LIGHT, PLAYER}

    def blocks(t):
        z = t[5] if len(t) > 5 and t[5] is not None else 0
        return t[3] not in keep and z >= A.at(1) - 1 and x0 < t[0] < x1 and A.NORTH - 72 < t[1] < A.NORTH
    return [t for t in things if not blocks(t)]


def security_floor(A, t):
    """In one of storey 2's rooms (the security offices, furnished whole: not thinned)."""
    z = t[5] if len(t) > 5 and t[5] is not None else 0
    in_room = t[1] >= A.FRONT or abs(t[0]) >= A.SIDE
    return in_room and A.at(A.SECURITY_LEVEL) - 1 <= z < A.at(A.SECURITY_LEVEL + 1) - 40


def thinned(A, things):
    def storey_floor(t):
        z = t[5] if len(t) > 5 and t[5] is not None else 0
        return max(A.at(k) for k in (0, *A.LEVELS) if A.at(k) <= z + 0.5)

    def on_dais(t):
        x, y, r, _ = A.DAIS
        return storey_floor(t) == 0 and math.hypot(t[0] - x, t[1] - y) < r + 60

    def raised(t):
        return len(t) > 5 and t[5] is not None and t[5] - storey_floor(t) > 4
    rng = random.Random(THIN_SEED)
    drop = set()
    for typ in sorted(THINNED):
        mine = [i for i, t in enumerate(things) if t[3] == typ and t[1] > -100 and not on_dais(t) and not security_floor(A, t)]
        rng.shuffle(mine)
        drop.update(mine[round(len(mine) * KEEP_SHARE):])
    supports = [(i, t) for i, t in enumerate(things) if t[3] in SUPPORTS]
    for i, t in enumerate(things):                       # what stood on a support that went
        if i in drop or not raised(t) or t[3] in (GLAZING, LOBBY_LIGHT, CEILING_LIGHT, SIGN, HANGING_SIGN, ELEV_BUTTONS, ELEV_PANEL, ELEV_DOOR, MONITOR_WALL):
            continue
        under = [j for j, s in supports if storey_floor(s) == storey_floor(t) and math.hypot(s[0] - t[0], s[1] - t[1]) < ON_TOP]
        if under and all(j in drop for j in under):
            drop.add(i)
    return [t for i, t in enumerate(things) if i not in drop]


PROPS = THINNED | {COUNTER}


def bare(A, things):
    """No furniture or equipment outside the rooms: the walkways, terraces and the hall's floor are left for players to build on.
    Only the dais group (Willard, the tanks, the robot arm, the sun lamp) stays; bodies, gore and pickups stay everywhere."""
    x, y, r, _ = A.DAIS
    return [t for t in things if t[3] not in PROPS
            or (math.hypot(t[0] - x, t[1] - y) < r + 60 and (t[5] if len(t) > 5 and t[5] is not None else 0) < A.at(1))]


# the vault doors: the thing on the front wall's hall face in the opening's middle, facing the hall; its leaf swings into the room
# about a pin VAULT_PIN behind the wall (props_exact.py VAULT_HINGE x VAULT_K: model x right seen from the front, z forward), VAULT_SWEEP
# long: nothing may stand where it swings
VAULT_PIN, VAULT_SWEEP = (-51, -16), 106


def vaults(A):
    out = []
    for r in A.ROOMS:
        if r[:3] in A.VAULT_ROOMS:
            d = r.doors[0]                               # args 1-3: the room behind it (SurvVaultDoor.LockedIn), as key_doors
            sides = (r.y1 - d, d - r.y0) if r.side == "e" else (d - r.y0, r.y1 - d)
            out.append((r.x0, d, 180 if r.side == "e" else 0, VAULT_DOOR, 0, None, r.x1 - r.x0, *(int(q) for q in sides)))
    return out


def key_doors(A):
    """The security offices' doors: locked glass ones, a key reader beside each. The door faces the gallery, in the middle of the
    front wall; args 2-4 tell it its room (SurvSwingDoor.LockedIn; a room with two doors is shared out halfway)."""
    out, n = [], KEY_DOOR_ID
    for r in A.ROOMS:
        side = A.reader_side(r)
        if not side:
            continue
        z = A.at(r.k)
        lo, hi = (r.x0, r.x1) if r.side == "n" else (r.y0, r.y1)
        edges = [lo] + [(a + b) / 2 for a, b in zip(r.doors, r.doors[1:])] + [hi]
        for d, a, b in zip(r.doors, edges, edges[1:]):
            card = d + side * (A.KEYDOOR_W + A.READER_W) / 2
            door, reader, ang = {"n": ((d, A.FRONT + 4), (card, A.FRONT - READER_OUT), 270), "w": ((r.x1 - 4, d), (r.x1 + READER_OUT, card), 0),
                                 "e": ((r.x0 + 4, d), (r.x0 - READER_OUT, card), 180)}[r.side]
            depth = A.NORTH - A.FRONT if r.side == "n" else r.x1 - r.x0
            # the door's angle - 90: down x or y on the north and west rooms, up y on the east ones
            sides = (b - d, d - a) if r.side == "e" else (d - a, b - d)
            out.append((*door, ang, SWING_DOOR, n, z, DOOR_LOCKED | DOOR_GLASS | DOOR_POSTS, depth, *(int(q) for q in sides)))
            out.append((*reader, ang, KEY_READER, n, z + READER_UP, 0, READER_OUT))
            n += 1
    return out


def unswept(A, things):
    """Everything out of the vault leaves' way (bodies and pickups too: the leaf would sweep through them); lamps stay."""
    pins = []
    for x, y, ang, typ, *_ in things:
        if typ == VAULT_DOOR:
            a = math.radians(ang)
            right, fwd = (math.cos(a + math.pi / 2), math.sin(a + math.pi / 2)), (math.cos(a), math.sin(a))
            pins.append(((x + right[0] * VAULT_PIN[0] + fwd[0] * VAULT_PIN[1], y + right[1] * VAULT_PIN[0] + fwd[1] * VAULT_PIN[1]), right, fwd))

    def swept(t):
        if t[3] in (VAULT_DOOR, CEILING_LIGHT, LOBBY_LIGHT) or (len(t) > 5 and t[5] is not None and t[5] > 20):
            return False
        half, deep, _ = SIZE.get(t[3], (12, 12, 0))
        for (px, py), right, fwd in pins:
            d = (t[0] - px, t[1] - py)
            across, back = d[0] * right[0] + d[1] * right[1], -(d[0] * fwd[0] + d[1] * fwd[1])
            reach = max(half, deep) + 8
            if across > -reach and back > -reach and math.hypot(max(across, 0), max(back, 0)) < VAULT_SWEEP + reach:
                return True
        return False
    return [t for t in things if not swept(t)]


# no bodies or gore anywhere in ATRIUM (the hall is the players' base); world/aftermath.zs leaves its walls without blood too
GORE = {DEAD_MARINE, GIBBED_MARINE, GIBS, BLOOD_POOL, BRAINS, CORPSE, SCIENTIST, GIBBED_SCIENTIST, SCIENTIST_CORPSE, FEMALE_SCIENTIST,
        FEMALE_SCIENTIST_CORPSE}


def build_things(A):
    things = glazing(A) + elevators(A) + bare(A, ground(A)) + gallery_lamps(A) + bare(A, galleries(A)) + room_things(A) + sky(A) + vaults(A) + key_doors(A)
    things = [t for t in elevator_fronts(A, unswept(A, thinned(A, things))) if t[3] not in GORE]
    n = check(A, things)
    if n:
        print("%d things stand wrong" % n)
    return things
