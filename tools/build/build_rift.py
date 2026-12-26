"""Build maps/RIFTLAB1.wad, RIFTBAS1.wad, .. (UDMF): the rift, the alternate facility behind ATRIUM's big portal.

Run:  python tools/build/build_rift.py [MAP ...] [--seed N] [--rooms N] [--show]

Every map has one theme (MAPS: lab, basement, office or security; the game reads it from the map's name, RIFT<THEME><n>, and a run picks
a theme first, then one of its maps). It is pieced together only from the room templates of that theme in
tools/build/rift_rooms.txt (its format is at the top of that file), with the theme's textures (THEMES) and lamps (LAMPS): an arrival room, rooms and corridors grown from it connector to connector, an exit room at the far end. Rooms
meet wall to wall, so every doorway is 32 deep (both rooms' walls), 64 wide and 96 high; some get a swing door on the
line between the two rooms. Connectors that come to lie face to face by chance join too (loops), dead-end corridors are
taken out again, and connectors nothing meets stay wall.

The place has stood abandoned for years and it is always midnight there: most rooms (LIT_SHARE) have their red
emergency lamps lit, the others one flickering lamp, and the monsters are placed like an ordinary level's (no waves: waves.txt
no_waves), more and stronger the further a room is from the arrival (its depth). What the run is about is left to
the game: SurvRiftSpot markers (zscript/survival/rift.zs) say where specimens can lie and where the way out opens.

Every map is made from its own seed (SEEDS), so a rebuild gives the same maps; give --seed to try another.
The textures are the rift's own grimy set (THEMES: one place to change them).
"""
import math
import os
import random
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402,F401  (every tool folder on the path)

ROOT = toolpaths.ROOT
TEMPLATES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rift_rooms.txt")

CELL = 16
DOOR_CEIL = 96                          # doorways: a SurvSwingDoor leaf is 94 high
CONNECTOR = 4                           # cells: every connector is 64 wide
# the pool the run director picks from (MAPINFO LevelNum 110..): name -> seed, theme. The name carries the theme
# (RIFT + LAB / BAS / OFF / SEC + a digit: rift.zs SurvRift.ThemeOf)
# The seeds are picked so that a theme's four maps together use every one of its 16 room templates, none twice in a map:
# after adding or changing a template, look for new ones (compare the rooms layout() places).
MAPS = {"RIFTLAB1": (1151, "lab"), "RIFTLAB2": (1049, "lab"), "RIFTLAB3": (1126, "lab"), "RIFTLAB4": (1026, "lab"),
        "RIFTBAS1": (1130, "basement"), "RIFTBAS2": (1035, "basement"), "RIFTBAS3": (1036, "basement"),
        "RIFTBAS4": (1105, "basement"),
        "RIFTOFF1": (1124, "office"), "RIFTOFF2": (1119, "office"), "RIFTOFF3": (1081, "office"),
        "RIFTOFF4": (1139, "office"),
        "RIFTSEC1": (1250, "security"), "RIFTSEC2": (1361, "security"), "RIFTSEC3": (1378, "security"),
        "RIFTSEC4": (1618, "security")}
ROOMS = 8                               # rooms in a map, not counting corridors, the arrival and the exit
SPECIMEN_MIN = 4                        # spots: a map with fewer is made again
CORRIDOR_AFTER_ROOM = 0.5              # chance that a room grows a corridor rather than another room
CORRIDOR_AFTER_CORRIDOR = 0.2                 #   and a corridor another corridor
SPINE = 0.6                             # chance to grow from the newest room (a long main path) rather than any
LOOP_CHANCE = 0.7                       # connectors meeting by chance: joined this often
DOOR_CHANCE = 0.35                      # a doorway gets a swing door
STEEL_CHANCE = 0.5                      #   steel rather than the restroom leaf
LIT_SHARE = 0.85                        # rooms with their red lamps lit
FLICKER = 0.25                          #   of their lamps: shot up, flickering
DARK, LIT = (80, 96), (120, 144)        # sector light levels (the night's red tint is put on by daynight.zs)
DARK_LAMP = 1.0                         # a dark room gets one of its lamps lit, flickering, this often
TRIES = 400                             # layouts tried before giving up

# theme -> room type -> floor, second floor, ceiling, wall, column texture: the rift's own grimy set (gen_textures.py SVRF*,
# textures/rift/); "default" for a type the theme doesn't list
THEMES = {
    "lab": {
        "default":     ("SVRFLAF", "SVRFLAF", "SVRFLCE", "SVRFLAB", "SVRFPLT"),
        "corridor":    ("SVRFLAF", "SVRFLAF", "SVRFLCE", "SVRFLAB", "SVRFLAB"),
        "hall":        ("SVRFLAF", "SVRFTILF", "SVRFCEI2", "SVRFLAB", "SVRFPLT"),
        "lab":         ("SVRFLAF", "SVRFTILF", "SVRFLCE", "SVRFLAB", "SVRFPLT"),
        "containment": ("SVRFLAF", "SVRFGRT", "SVRFCEI2", "SVRFCLN", "SVRFPLT"),
        "server":      ("SVRFGRT", "SVRFGRT", "SVRFCEI2", "SVRFPLT", "SVRFPLT"),
        "office":      ("SVRFLAF", "SVRFLAF", "SVRFCEI1", "SVRFLAB", "SVRFLAB"),
        "store":       ("SVRFTILF", "SVRFTILF", "SVRFLCE", "SVRFTILW", "SVRFPLT"),
    },
    "office": {
        "default":     ("SVRFCAR", "SVRFFLR", "SVRFCEI1", "SVRFWAL2", "SVRFWAL2"),
        "corridor":    ("SVRFCAR", "SVRFCAR", "SVRFCEI1", "SVRFWPP", "SVRFWAL2"),
        "hall":        ("SVRFFLR", "SVRFCAR", "SVRFCEI2", "SVRFWPP", "SVRFWAL2"),
        "executive":   ("SVRFCAR", "SVRFCAR", "SVRFCEI1", "SVRFWDP", "SVRFWDP"),
        "records":     ("SVRFFLR", "SVRFFLR", "SVRFCEI1", "SVRFWAL1", "SVRFWAL1"),
        "kitchen":     ("SVRFTILF", "SVRFTILF", "SVRFCEI1", "SVRFTILW", "SVRFTILW"),
    },
    "security": {
        "default":     ("SVRFSCF", "SVRFFLR", "SVRFSCC", "SVRFSCW", "SVRFARM"),
        "corridor":    ("SVRFSCF", "SVRFSCF", "SVRFSCC", "SVRFSCW", "SVRFARM"),
        "control":     ("SVRFCAR", "SVRFSCF", "SVRFSCC", "SVRFSCW", "SVRFARM"),
        "office":      ("SVRFCAR", "SVRFSCF", "SVRFCEI1", "SVRFSCW", "SVRFARM"),
        "armory":      ("SVRFGRT", "SVRFSCF", "SVRFCEI2", "SVRFARM", "SVRFPLT"),
        "server":      ("SVRFGRT", "SVRFGRT", "SVRFSCC", "SVRFARM", "SVRFPLT"),
        "cells":       ("SVRFSCF", "SVRFFLR", "SVRFCEI2", "SVRFCEL", "SVRFCON"),
        "interview":   ("SVRFSCF", "SVRFCAR", "SVRFSCC", "SVRFFOM", "SVRFFOM"),
        "records":     ("SVRFFLR", "SVRFFLR", "SVRFCEI1", "SVRFWAL1", "SVRFWAL1"),
        "quarters":    ("SVRFTILF", "SVRFTILF", "SVRFCEI1", "SVRFCEL", "SVRFCEL"),
    },
    "basement": {
        "default":     ("SVRFPKF", "SVRFPKH", "SVRFCEI2", "SVRFPKW", "SVRFPKC"),
        "corridor":    ("SVRFFLR", "SVRFPKH", "SVRFCEI2", "SVRFCON", "SVRFPKC"),
        "plant":       ("SVRFGRT", "SVRFPKH", "SVRFCEI2", "SVRFPLT", "SVRFPKC"),
        "storage":     ("SVRFFLR", "SVRFPKH", "SVRFCEI2", "SVRFCON", "SVRFPLT"),
    },
}
PAINTED = {"SVRFPKW": 128, "SVRFCLN": 128, "SVRFSCW": 128}   # wall textures with a band at their bottom: their height (hung from the floor)

# --- things -----------------------------------------------------------------
PLAYER, PORTAL, CEILING_LIGHT, SWING_DOOR, RIFT_SPOT, TUBE_LIGHT = 1, 20114, 20107, 20073, 20227, 20136
LOBBY_LIGHT = 20108
LAMPS = {"lab": CEILING_LIGHT, "basement": TUBE_LIGHT, "office": LOBBY_LIGHT,
         "security": TUBE_LIGHT}  # what hangs at a theme's L spots (all SurvCeilingLights)
SPOT_SPECIMEN, SPOT_EXIT = 0, 1         # SurvRiftSpot arg0
LAMP_EMERGENCY, LAMP_STEADY, LAMP_FLICKER = 1, 0, 1
DOOR_STEEL = 2
# name -> editor number, radius, half width (wide props: across their front) or 0, arg0 choices.
# Radius 0 = not solid (not checked).
THINGS = {
    "desk":             (20160, 16, 32, [0, 1]),
    "filing_cabinet":   (20162, 10, 0, [0]),
    "task_chair":       (20164, 10, 0, [0]),
    "cubicle_panel":    (20166, 8, 32, [0, 0, 1]),
    "photocopier":      (20168, 15, 0, [0]),
    "water_cooler":     (20170, 9, 0, [0]),
    "bookshelf":        (20174, 10, 20, [0]),
    "lab_bench":        (20182, 16, 32, [0, 1]),
    "server_rack":      (20185, 14, 0, [0]),
    "lab_console":      (20186, 15, 28, [0]),
    "fume_hood":        (20187, 15, 24, [0]),
    "gas_cylinders":    (20188, 9, 17, [0]),
    "analyzer":         (20189, 15, 26, [0]),
    "chem_cabinet":     (20190, 9, 18, [0]),
    "exam_table":       (20191, 15, 36, [0]),
    "specimen_tank":    (20194, 18, 0, [1, 1, 0]),          # mostly burst: years without anyone looking after them
    "crate":            (20001, 20, 0, [0]),
    "locker":           (20002, 12, 0, [0]),
    "trash_can":        (20022, 12, 0, [0]),
    "break_table":      (20074, 24, 0, [0]),
    "kitchen_chair":    (20075, 8, 0, [0, 1]),
    "kitchen_counter":  (20076, 15, 16, [0]),
    "kitchen_cupboard": (20077, 15, 16, [0]),
    "fridge":           (20079, 15, 0, [0]),
    "janitor_cart":     (20091, 18, 0, [0]),
    "mop_bucket":       (20093, 10, 0, [0]),
    "office_chair":     (20062, 10, 0, [0, 1]),
    "potted_plant":     (20065, 10, 0, [1, 2]),             # wilted or knocked over
    "microscope":       (20183, 0, 0, [0]),                 # bench instruments: only as a bench's `top`
    "centrifuge":       (20184, 0, 0, [0]),
    "robot_arm":        (20192, 20, 0, [0]),
    "scanner":          (20193, 42, 0, [0]),
    "computer":         (20008, 14, 0, [0]),
    "janitor_shelf":    (20092, 20, 0, [0]),
    "whiteboard":       (20172, 10, 31, [0]),
    "reception_counter": (20060, 15, 16, [0]),              # one 32-unit segment (a counter = a row of them)
    "reception_drawers": (20061, 15, 16, [0]),
    "lobby_chair":      (20063, 11, 0, [0, 0, 1]),
    "coffee_table":     (20064, 20, 0, [0]),
    "desk_monitor":     (20097, 0, 0, [0]),                 # only as a desk's `top`
    "security_console": (20231, 15, 32, [0]),
    "monitor_wall":     (20230, 0, 50, [0]),                # ON_WALL, HANGS_AT: the CCTV screens, 6 cells along a wall
    "supply_box":       (20081, 16, 0, [0]),
    "toilet":           (20070, 10, 0, [0]),
    # the basement's: a car is long along its facing (radius = half its length), its body arg0, its paint arg1 (ARG1)
    "car":              (20131, 88, 33, [0, 1, 2]),
    "pay_station":      (20132, 12, 0, [0]),
    "bollard":          (20135, 5, 0, [0]),
    "generator":        (20140, 50, 26, [0, 2, 3, 3]),      # long along its facing; stopped, smoking or sparking
    "electrical_box":   (20141, 30, 0, [0]),
    "barrel":           (20122, 10, 0, [0]),
    "work_lamp":        (20123, 10, 0, [0]),
    "wall_pipe":        (20023, 0, 0, [0]),                 # ON_WALL: its back on the wall
}
ARG1 = {"car": [0, 1, 2, 3, 4]}         # arg1 choices
ON_WALL = {"wall_pipe": 1, "monitor_wall": 1}             # things whose origin is their back: put this far off the wall behind them
HANGS_AT = {"monitor_wall": 56}         # things fixed this high over the floor
TOP_AT = {"lab_bench": 34, "desk": 26}  # a key's `top` thing stands on it at this height
TOP_FACING = {"desk_monitor"}           # tops that face the way their host does (the rest: any way)
# monsters: editor number, tier, weight, radius (MAPINFO DoomEdNums 20221+ for ours that had none)
MONSTERS = [
    (20221, 1, 20, 16),     # SurvZombieShambler
    (20222, 1, 20, 16),     # SurvZombieLimper
    (20223, 1, 20, 16),     # SurvZombieStalker
    (20226, 1, 30, 24),     # SurvSpider
    (20224, 2, 25, 24),     # SurvZombieBloater
    (20149, 2, 15, 20),     # SurvHound
    (20225, 3, 15, 29),     # SurvZombieCharger
    (20159, 3, 10, 22),     # SurvVulture
]
MONSTER_CHANCE = (0.35, 0.9)            # a monster spot is filled this often: at the arrival .. the deepest room
# pickups for item spots: editor number, weight
ITEMS = [(20010, 30), (20119, 15), (20098, 15), (20100, 15), (20099, 15), (20101, 10), (20012, 6), (20013, 8),
         (20014, 6), (20016, 5), (20019, 4), (20102, 3), (20125, 4)]
ITEM_CHANCE = 1.0                       # every spot: the run director re-rolls each from loot.txt rift_floor (which has 'none')

SIDES = {"n": (0, 1), "s": (0, -1), "e": (1, 0), "w": (-1, 0)}
OPPOSITE = {"n": "s", "s": "n", "e": "w", "w": "e"}
FACING = {"e": 0, "n": 90, "w": 180, "s": 270}
FIXED = set("#.,^_oDLmiSXPR ")
RAISED, SUNKEN = 16, -16                # floor of "^" / "_" cells: one step up / down
PLAYER_HALF = 16                        # the walk-through check: a player's half width
WALK_STEP = 8                           #   tested on points this far apart
DOOR_CLEAR = 5                          # cells kept free of props inside every doorway (a swing door's leaf sweeps 64)
DOOR_SIDE = 1                           #   and this many cells either side of it
SOLID = set("#oD ")                     # for facing and fit checks inside a template (D: wall until joined)


# --- templates ----------------------------------------------------------------
class Template:
    def __init__(self, name):
        self.name, self.type, self.weight, self.max, self.ceils = name, None, 1.0, None, [128]
        self.themes = []
        self.keys, self.rows = {}, []

    def check(self):
        assert self.type, "%s: no type" % self.name
        assert self.themes, "%s: no theme" % self.name
        assert self.rows, "%s: no grid" % self.name
        w = max(len(r) for r in self.rows)
        self.rows = [r.ljust(w) for r in self.rows]
        for ch in {c for r in self.rows for c in r} - FIXED:
            assert ch in self.keys, "%s: '%s' is neither a grid character nor a key" % (self.name, ch)
        cells = Variant(self, 0, False).cells
        for (x, y), ch in cells.items():
            if ch in "#D ":
                continue
            for dx, dy in SIDES.values():
                n = cells.get((x + dx, y + dy), " ")
                assert n != " ", "%s: cell %d, %d ('%s') is open to the outside" % (self.name, x, len(self.rows) - 1 - y, ch)
        assert Variant(self, 0, False).connectors, "%s: no connectors" % self.name


def load_templates(path=TEMPLATES):
    out, t, in_grid = [], None, False
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.rstrip("\n")
            if in_grid:
                if line.strip() == "end":
                    in_grid = False
                    continue
                t.rows.append(line.rstrip())
                continue
            line = line.split("#", 1)[0].strip() if not line.lstrip().startswith("#") else ""
            if not line:
                continue
            word, *rest = line.split()
            if word == "room":
                t = Template(rest[0])
                out.append(t)
            elif word == "type":
                t.type = rest[0]
            elif word == "weight":
                t.weight = float(rest[0])
            elif word == "max":
                t.max = int(rest[0])
            elif word == "theme":
                t.themes = rest[0].split("|")
                assert all(th in THEMES for th in t.themes), "%s: unknown theme %s" % (t.name, rest[0])
            elif word == "ceiling":
                t.ceils = [int(c) for c in rest[0].split("|")]
            elif word == "key":
                ch, thing, opts = rest[0], rest[1], rest[2:]
                assert thing in THINGS, "%s: unknown thing %s" % (t.name, thing)
                key = {"thing": thing, "facing": None, "args": None, "chance": 1.0, "top": None}
                for k in range(0, len(opts), 2):
                    o, v = opts[k], opts[k + 1]
                    if o == "facing":
                        key["facing"] = FACING[v]
                    elif o == "arg":
                        key["args"] = [int(a) for a in v.split("|")]
                    elif o == "chance":
                        key["chance"] = float(v)
                    elif o == "top":
                        key["top"] = v.split("|")
                        assert all(n == "none" or n in THINGS for n in key["top"]), "%s: unknown top %s" % (t.name, v)
                    else:
                        raise ValueError("%s: unknown key option %s" % (t.name, o))
                t.keys[ch] = key
            elif word == "grid":
                in_grid = True
            else:
                raise ValueError("%s: unknown line %r" % (t.name if t else path, line))
    for t in out:
        t.check()
    return out


class Variant:
    """A template turned `turns` quarter turns counter-clockwise, after mirroring it left to right if `mirror`."""

    def __init__(self, t, turns, mirror):
        self.t, self.turns, self.mirror = t, turns, mirror
        h, w = len(t.rows), len(t.rows[0])
        cells = {}
        for r, row in enumerate(t.rows):
            for x, ch in enumerate(row):
                if ch != " ":
                    cells[(x, h - 1 - r)] = ch
        if mirror:
            cells = {(w - 1 - x, y): ch for (x, y), ch in cells.items()}
        for _ in range(turns):
            cells = {(h - 1 - y, x): ch for (x, y), ch in cells.items()}
            w, h = h, w
        self.cells, self.w, self.h = cells, w, h
        self.connectors = self.find_connectors()

    def angle(self, a):
        """A facing given in the template's own frame, in this variant's."""
        if self.mirror:
            a = 180 - a
        return (a + 90 * self.turns) % 360

    def find_connectors(self):
        """Every run of D cells along an outside edge: (side, cells), side = where the outside is. Any outside edge
        counts, so an L-shaped room can have one in its inner corner."""
        by_line = {}
        for p, ch in self.cells.items():
            if ch != "D":
                continue
            out = [side for side, (dx, dy) in SIDES.items() if (p[0] + dx, p[1] + dy) not in self.cells]
            assert len(out) == 1, "%s: connector cell %s faces %s outside sides" % (self.t.name, p, len(out) or "no")
            side = out[0]
            line = p[1] if side in "ns" else p[0]
            along = p[0] if side in "ns" else p[1]
            by_line.setdefault((side, line), []).append(along)
        out = []
        for (side, line), alongs in sorted(by_line.items(), key=lambda kv: ("nsew".index(kv[0][0]), kv[0][1])):
            alongs.sort()
            runs = [[alongs[0]]]
            for a in alongs[1:]:
                if a == runs[-1][-1] + 1:
                    runs[-1].append(a)
                else:
                    runs.append([a])
            for run in runs:
                assert len(run) == CONNECTOR, "%s: a connector %d cells long" % (self.t.name, len(run))
                out.append((side, [(a, line) if side in "ns" else (line, a) for a in run]))
        return out


# --- layout ---------------------------------------------------------------------
class Room:
    def __init__(self, v, ox, oy, index):
        self.v, self.ox, self.oy, self.index = v, ox, oy, index
        self.used = [None] * len(v.connectors)          # per connector: the connection joined there
        self.depth = 0

    def cells(self):
        return {(self.ox + x, self.oy + y): ch for (x, y), ch in self.v.cells.items()}

    def connector(self, k):
        side, run = self.v.connectors[k]
        return side, [(self.ox + x, self.oy + y) for x, y in run]


def fit(rooms_occupied, v, side, run):
    """Where variant v goes so that one of its connectors meets the connector (side, run): (ox, oy, k) or None."""
    dx, dy = SIDES[side]
    for k, (s, r) in enumerate(v.connectors):
        if s != OPPOSITE[side]:
            continue
        ox, oy = run[0][0] + dx - r[0][0], run[0][1] + dy - r[0][1]
        if any((ox + x, oy + y) in rooms_occupied for x, y in v.cells):
            continue
        return ox, oy, k
    return None


def layout(templates, rng, n_rooms):
    variants = {t.name: [Variant(t, k, m) for k in range(4) for m in (False, True)] for t in templates}
    by_type = {}
    for t in templates:
        by_type.setdefault(t.type, []).append(t)
    rooms, links, occupied, counts = [], [], set(), {}

    def place(v, ox, oy):
        room = Room(v, ox, oy, len(rooms))
        rooms.append(room)
        occupied.update(room.cells())
        counts[v.t.name] = counts.get(v.t.name, 0) + 1
        return room

    def join(a, ka, b, kb):
        link = [a, ka, b, kb, False]
        a.used[ka] = b.used[kb] = link
        links.append(link)

    def grow(src, k, choices):
        side, run = src.connector(k)
        pool = [t for t in choices if t.max is None or counts.get(t.name, 0) < t.max]
        while pool:
            t = rng.choices(pool, [p.weight for p in pool])[0]
            pool.remove(t)
            vs = variants[t.name][:]
            rng.shuffle(vs)
            for v in vs:
                f = fit(occupied, v, side, run)
                if f:
                    room = place(v, f[0], f[1])
                    join(src, k, room, f[2])
                    return room
        return None

    start = place(rng.choice(variants[rng.choice(by_type["arrival"]).name]), 0, 0)
    rooms_only = [t for t in templates if t.type not in ("arrival", "exit", "corridor")]
    corridors = by_type["corridor"]
    newest, made, tries = start, 0, 0
    while made < n_rooms and tries < 300:
        tries += 1
        src = newest if rng.random() < SPINE else rng.choice(rooms)
        free = [k for k, u in enumerate(src.used) if u is None]
        if not free:
            src = rng.choice(rooms)
            free = [k for k, u in enumerate(src.used) if u is None]
            if not free:
                continue
        corridor_next = rng.random() < (CORRIDOR_AFTER_CORRIDOR if src.v.t.type == "corridor" else CORRIDOR_AFTER_ROOM)
        room = grow(src, rng.choice(free), corridors if corridor_next else rooms_only)
        if room:
            newest = room
            made += room.v.t.type != "corridor"

    depth_of = depths(rooms, start)
    exit_room = None
    for src in sorted(rooms, key=lambda r: -depth_of[r.index]):
        for k in [k for k, u in enumerate(src.used) if u is None]:
            exit_room = grow(src, k, by_type["exit"])
            if exit_room:
                break
        if exit_room:
            break
    if not exit_room or made < n_rooms:
        return None

    # connectors that meet by chance
    for a in rooms:
        for ka, u in enumerate(a.used):
            if u is not None:
                continue
            side, run = a.connector(ka)
            dx, dy = SIDES[side]
            want = sorted((x + dx, y + dy) for x, y in run)
            for b in rooms:
                if b is a:
                    continue
                for kb, ub in enumerate(b.used):
                    if ub is None and b.connector(kb)[0] == OPPOSITE[side] and sorted(b.connector(kb)[1]) == want:
                        if rng.random() < LOOP_CHANCE:
                            join(a, ka, b, kb)

    # dead-end corridors out again
    pruned = True
    while pruned:
        pruned = False
        for r in rooms:
            if r.v.t.type == "corridor" and sum(u is not None for u in r.used) <= 1 and r.index >= 0:
                for k, u in enumerate(r.used):
                    if u is not None:
                        a, ka, b, kb, _ = u
                        a.used[ka] = b.used[kb] = None
                        links.remove(u)
                r.index = -1
                pruned = True
    rooms = [r for r in rooms if r.index >= 0]
    for i, r in enumerate(rooms):
        r.index = i
    depth_of = depths(rooms, rooms[0])
    deepest = max(depth_of.values()) or 1
    for r in rooms:
        r.depth = depth_of[r.index] / deepest
    for link in links:                                  # a door (its SurvSwingDoor arg1) or None
        link[4] = (DOOR_STEEL if rng.random() < STEEL_CHANCE else 0) if rng.random() < DOOR_CHANCE else None
    return rooms, links


def depths(rooms, start):
    """Doorways from the start to every room (breadth first)."""
    out, todo = {start.index: 0}, [start]
    while todo:
        r = todo.pop(0)
        for u in r.used:
            if u is None:
                continue
            other = u[2] if u[0] is r else u[0]
            if other.index not in out and other.index >= 0:
                out[other.index] = out[r.index] + 1
                todo.append(other)
    for r in rooms:
        out.setdefault(r.index, 0)
    return out


# --- things -------------------------------------------------------------------------
def components(v, ch):
    """The 4-connected blocks of character ch in variant v."""
    left, out = {p for p, c in v.cells.items() if c == ch}, []
    while left:
        todo, block = [left.pop()], []
        while todo:
            x, y = todo.pop()
            block.append((x, y))
            for dx, dy in SIDES.values():
                if (x + dx, y + dy) in left:
                    left.remove((x + dx, y + dy))
                    todo.append((x + dx, y + dy))
        out.append(block)
    return out


def away_from_wall(v, block, rng):
    """The facing of a block's front: away from the nearest wall (a random quarter if none is near)."""
    xs, ys = [x for x, _ in block], [y for _, y in block]
    best = []
    for side, (dx, dy) in SIDES.items():
        for d in range(1, 7):
            if side in "ns":
                y = (max(ys) if dy > 0 else min(ys)) + dy * d
                hit = any(v.cells.get((x, y), " ") in SOLID for x in range(min(xs), max(xs) + 1))
            else:
                x = (max(xs) if dx > 0 else min(xs)) + dx * d
                hit = any(v.cells.get((x, y), " ") in SOLID for y in range(min(ys), max(ys) + 1))
            if hit:
                best.append((d, side))
                break
    if not best:
        return rng.choice([0, 90, 180, 270])
    d = min(b[0] for b in best)
    near = [s for e, s in best if e == d]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    longest = max(w if s in "ns" else h for s in near)       # a corner: its back on the wall along its long side
    return FACING[OPPOSITE[rng.choice([s for s in near if (w if s in "ns" else h) == longest])]]


def box(x, y, angle, radius, half_w):
    """The footprint (x0, y0, x1, y1) of a thing: half_w across its front, radius along it."""
    across = half_w or radius
    if angle % 180 == 0:                # facing east or west: its width runs north-south
        return x - radius, y - across, x + radius, y + across
    return x - across, y - radius, x + across, y + radius


def fits(b, cells, boxes):
    """Footprint b clear of walls (cells: a room's) and of the boxes so far."""
    x0, y0, x1, y1 = b
    for cx in range(math.floor(x0 / CELL), math.ceil(x1 / CELL)):
        for cy in range(math.floor(y0 / CELL), math.ceil(y1 / CELL)):
            if cells.get((cx, cy), " ") in SOLID:
                return False
    return not any(x0 < a1 and a0 < x1 and y0 < b1 and b0 < y1 for (a0, b0, a1, b1), _ in boxes)


def room_things(room, rng, problems, solids):
    """The room's things; its props' boxes (not the monsters') go into `solids` for map_walk_check."""
    v, out, boxes = room.v, [], []
    lit = room.lit
    lamps = sorted(p for p, ch in v.cells.items() if ch == "L")
    dim = rng.choice(lamps) if lamps and not lit and rng.random() < DARK_LAMP else None   # a dark room's one lamp

    def mid(block):
        return ((room.ox + sum(x for x, _ in block) / len(block) + 0.5) * CELL,
                (room.oy + sum(y for _, y in block) / len(block) + 0.5) * CELL)

    clear = door_zones(room)
    for ch, key in v.t.keys.items():
        ednum, radius, half_w, args = THINGS[key["thing"]]
        for block in components(v, ch):
            if rng.random() >= key["chance"]:
                continue
            x, y = mid(block)
            angle = v.angle(key["facing"]) if key["facing"] is not None else away_from_wall(v, block, rng)
            b = box(x, y, angle, radius or 8, half_w)
            if any(b[0] < z[2] and z[0] < b[2] and b[1] < z[3] and z[1] < b[3] for z in clear):
                continue                                    # in a doorway's way: left out
            name = key["thing"]
            if name in ON_WALL:                             # back on the wall behind it, not in its block's middle
                depth = (max(p[0] for p in block) - min(p[0] for p in block) + 1 if angle % 180 == 0 else
                         max(p[1] for p in block) - min(p[1] for p in block) + 1) * CELL
                back = depth / 2 - ON_WALL[name]
                x -= math.cos(math.radians(angle)) * back
                y -= math.sin(math.radians(angle)) * back
            out.append((x, y, angle, ednum, rng.choice(key["args"] or args), HANGS_AT.get(name),
                        rng.choice(ARG1[name]) if name in ARG1 else 0))
            if key["top"]:
                top = rng.choice(key["top"])
                if top != "none":
                    out.append((x, y, angle if top in TOP_FACING else rng.randrange(0, 360, 15), THINGS[top][0],
                                rng.choice(THINGS[top][3]), TOP_AT.get(name, 34)))
            if radius:
                boxes.append((box(x, y, angle, radius, half_w), "%s %s" % (v.t.name, key["thing"])))
    for p, ch in v.cells.items():
        x, y = (room.ox + p[0] + 0.5) * CELL, (room.oy + p[1] + 0.5) * CELL
        if ch == "L" and (lit or p == dim):
            out.append((x, y, 0, LAMPS[room.theme], LAMP_EMERGENCY, None,
                        LAMP_FLICKER if p == dim or rng.random() < FLICKER else LAMP_STEADY))
        elif ch == "m":
            if rng.random() < MONSTER_CHANCE[0] + (MONSTER_CHANCE[1] - MONSTER_CHANCE[0]) * room.depth:
                top = 1 + round(2 * room.depth)                     # tier 1 by the arrival .. tier 3 deepest
                pool = [m for m in MONSTERS if m[1] <= top]
                while pool:                                         # one that fits here (else a smaller one, or none)
                    m = rng.choices(pool, [w for _, _, w, _ in pool])[0]
                    b = box(x, y, 0, m[3], 0)
                    if fits(b, room.cells(), boxes):
                        out.append((x, y, rng.randrange(0, 360, 45), m[0], 0))
                        boxes.append((b, "%s monster" % v.t.name))
                        break
                    pool = [o for o in pool if o[3] < m[3]]
        elif ch == "i" and rng.random() < ITEM_CHANCE:
            out.append((x, y, rng.randrange(360), rng.choices([e for e, _ in ITEMS], [w for _, w in ITEMS])[0], 0))
        elif ch == "S":
            out.append((x, y, 0, RIFT_SPOT, SPOT_SPECIMEN))
        elif ch == "X":
            out.append((x, y, 0, RIFT_SPOT, SPOT_EXIT))
    if v.t.type == "arrival":
        (px, py), = [(room.ox + x, room.oy + y) for (x, y), c in v.cells.items() if c == "P"]
        (rx, ry), = [(room.ox + x, room.oy + y) for (x, y), c in v.cells.items() if c == "R"]
        a = math.degrees(math.atan2(py - ry, px - rx))
        x, y = (px + 0.5) * CELL, (py + 0.5) * CELL
        out += [(x, y, a, PLAYER, 0), (x, y, a, PLAYER, 1)]                 # start 0 (+map), start 1 (through the gate)
        out.append(((rx + 0.5) * CELL, (ry + 0.5) * CELL, a, PORTAL, 0))    # the rift they came through, standing open
    # nothing solid in a wall or in another
    cells = room.cells()
    props = [b for b, what in boxes if not what.endswith("monster")]
    solids += props
    walk_check(room, props, out, problems)
    for k, ((x0, y0, x1, y1), what) in enumerate(boxes):
        for cx in range(math.floor(x0 / CELL), math.ceil(x1 / CELL)):
            for cy in range(math.floor(y0 / CELL), math.ceil(y1 / CELL)):
                if cells.get((cx, cy), " ") in SOLID:
                    problems.add("%s stands in a wall" % what)
        for (a0, b0, a1, b1), other in boxes[:k]:
            if x0 < a1 and a0 < x1 and y0 < b1 and b0 < y1:
                problems.add("%s overlaps %s" % (what, other))
    return out


def door_zones(room):
    """World rectangles (x0, y0, x1, y1) inside each joined doorway of the room that no prop may touch: the doorway's
    width plus DOOR_SIDE cells either side, DOOR_CLEAR cells deep from the wall."""
    out = []
    for k, u in enumerate(room.used):
        if u is None:
            continue
        side, run = room.connector(k)
        dx, dy = SIDES[side]
        xs, ys = [p[0] for p in run], [p[1] for p in run]
        if side in "ns":
            x0, x1 = min(xs) - DOOR_SIDE, max(xs) + 1 + DOOR_SIDE
            y0, y1 = (ys[0] - DOOR_CLEAR, ys[0]) if dy > 0 else (ys[0] + 1, ys[0] + 1 + DOOR_CLEAR)
        else:
            y0, y1 = min(ys) - DOOR_SIDE, max(ys) + 1 + DOOR_SIDE
            x0, x1 = (xs[0] - DOOR_CLEAR, xs[0]) if dx > 0 else (xs[0] + 1, xs[0] + 1 + DOOR_CLEAR)
        out.append((x0 * CELL, y0 * CELL, x1 * CELL, y1 * CELL))
    return out


def check_doorways(templates, problems):
    """No column anywhere in a connector's clear zone (door_zones' rectangle) and no wall straight in front of it, in
    the template's own frame (turns and mirrors move them with the connector): a column there leaves a gap a player
    only just fits through, and a swing door's leaf swings through it."""
    for t in templates:
        v = Variant(t, 0, False)
        for side, run in v.connectors:
            dx, dy = SIDES[side]
            for depth in range(1, DOOR_CLEAR + 1):
                for k in range(-DOOR_SIDE, CONNECTOR + DOOR_SIDE):
                    x, y = run[0]
                    p = (x - dx * depth + (k if side in "ns" else 0), y - dy * depth + (k if side in "ew" else 0))
                    ch = v.cells.get(p, " ")
                    if ch == "o" or (ch == "#" and 0 <= k < CONNECTOR):
                        problems.add("%s: %s in front of its %s doorway at %s (column %d, row %d)" % (
                            t.name, "a column" if ch == "o" else "a wall", side, run[0], p[0], len(t.rows) - 1 - p[1]))


def floor_kind(cells, p):
    """A floor cell's kind: ".", "," (second floor), "^" raised, "_" sunken. A thing or spot character takes the kind of
    the nearest floor cell, so props and spots drawn on a raised or sunken area stand on it."""
    seen, todo = {p}, [p]
    while todo:
        q = todo.pop(0)
        ch = cells.get(q, " ")
        if ch in ".,^_":
            return ch
        for dx, dy in SIDES.values():
            n = (q[0] + dx, q[1] + dy)
            if n not in seen and cells.get(n, " ") not in SOLID:
                seen.add(n)
                todo.append(n)
    return "."


def walk_check(room, boxes, things, problems):
    """A player (PLAYER_HALF) can walk from a doorway to every other doorway and to every spot (specimens, the exit,
    items, the arrival) past the props: points WALK_STEP apart, free where the player's box touches no wall and no prop."""
    cells = room.cells()
    doors = {p for k, u in enumerate(room.used) if u is not None for p in room.connector(k)[1]}
    xs, ys = [p[0] for p in cells], [p[1] for p in cells]
    x0, x1, y0, y1 = min(xs) * CELL, (max(xs) + 1) * CELL, min(ys) * CELL, (max(ys) + 1) * CELL
    h = PLAYER_HALF

    def free(px, py):
        for cx in range(math.floor((px - h) / CELL), math.ceil((px + h) / CELL)):
            for cy in range(math.floor((py - h) / CELL), math.ceil((py + h) / CELL)):
                if (cx, cy) not in doors and cells.get((cx, cy), " ") in SOLID:
                    return False
        return not any(px - h < a1 and a0 < px + h and py - h < b1 and b0 < py + h for a0, b0, a1, b1 in boxes)

    pts = {(px, py) for px in range(int(x0), int(x1) + 1, WALK_STEP) for py in range(int(y0), int(y1) + 1, WALK_STEP)
           if free(px, py)}

    def near(x, y, reach=24):
        return [q for q in pts if abs(q[0] - x) <= reach and abs(q[1] - y) <= reach]

    targets = []
    for k, u in enumerate(room.used):
        if u is not None:
            run = room.connector(k)[1]
            targets.append(("doorway %d" % k, sum(c[0] for c in run) / 4 * CELL + CELL / 2, sum(c[1] for c in run) / 4 * CELL + CELL / 2))
    for x, y, _, typ, *_ in things:
        if typ in (RIFT_SPOT, PLAYER) or typ in {e for e, _ in ITEMS}:
            targets.append(("spot %d" % typ, x, y))
    if len(targets) < 2:
        return
    start = near(*targets[0][1:], reach=12)
    seen, todo = set(start), list(start)
    while todo:
        x, y = todo.pop()
        for dx, dy in ((WALK_STEP, 0), (-WALK_STEP, 0), (0, WALK_STEP), (0, -WALK_STEP)):
            q = (x + dx, y + dy)
            if q in pts and q not in seen:
                seen.add(q)
                todo.append(q)
    for what, x, y in targets[1:]:
        if not any(q in seen for q in near(x, y, 12 if what.startswith("doorway") else 24)):
            problems.add("%s: %s at (%d, %d) can't be walked to from %s" % (room.v.t.name, what, x, y, targets[0][0]))


PLAYER_H = 56                           # a player's height: headroom the whole-map check needs
STEP_UP = 24                            # the highest step a player walks up


def map_walk_check(grid, sector, solid, solids, things, rooms, links, problems):
    """The whole built map, walked from the player start: points WALK_STEP apart where a player's box touches no wall,
    column or prop, has PLAYER_H of headroom and is reached by steps of at most STEP_UP. Every doorway, specimen spot,
    the exit spot and every pickup spot must be reached (walk_check only looks inside one room at a time)."""
    h = PLAYER_HALF
    xs, ys = [p[0] for p in grid], [p[1] for p in grid]
    info = {}

    def at(px, py):
        """(floor, ceiling) under a player's box at (px, py), or None if it touches anything solid."""
        if (px, py) in info:
            return info[(px, py)]
        res, floor, ceil = None, -1e9, 1e9
        ok = True
        for cx in range(math.floor((px - h) / CELL), math.ceil((px + h) / CELL)):
            for cy in range(math.floor((py - h) / CELL), math.ceil((py + h) / CELL)):
                key = grid.get((cx, cy))
                if key is None or solid(key):
                    ok = False
                    break
                S = sector(key)
                floor, ceil = max(floor, S["heightfloor"]), min(ceil, S["heightceiling"])
            if not ok:
                break
        if ok and ceil - floor >= PLAYER_H and not any(px - h < a1 and a0 < px + h and py - h < b1 and b0 < py + h
                                                       for a0, b0, a1, b1 in solids):
            res = (floor, ceil)
        info[(px, py)] = res
        return res

    def snap(v):
        return int(round(v / WALK_STEP)) * WALK_STEP

    (sx, sy), = [(t[0], t[1]) for t in things if t[3] == PLAYER and t[4] == 0]
    start = [(snap(sx) + dx, snap(sy) + dy) for dx in range(-24, 25, WALK_STEP) for dy in range(-24, 25, WALK_STEP)
             if at(snap(sx) + dx, snap(sy) + dy)]
    seen, todo = set(start), list(start)
    while todo:
        x, y = todo.pop()
        here = at(x, y)
        for dx, dy in ((WALK_STEP, 0), (-WALK_STEP, 0), (0, WALK_STEP), (0, -WALK_STEP)):
            q = (x + dx, y + dy)
            if q in seen:
                continue
            there = at(*q)
            if there and there[0] - here[0] <= STEP_UP and min(here[1], there[1]) - max(here[0], there[0]) >= PLAYER_H:
                seen.add(q)
                todo.append(q)

    def reached(x, y, reach):
        return any((snap(x) + dx, snap(y) + dy) in seen for dx in range(-reach, reach + 1, WALK_STEP)
                   for dy in range(-reach, reach + 1, WALK_STEP))

    for a, ka, b, kb, _ in links:
        run = a.connector(ka)[1]
        x = sum(c[0] for c in run) / len(run) * CELL + CELL / 2
        y = sum(c[1] for c in run) / len(run) * CELL + CELL / 2
        if not reached(x, y, 8):
            problems.add("map: the doorway %s / %s at (%d, %d) can't be walked to" % (a.v.t.name, b.v.t.name, x, y))
    items = {e for e, _ in ITEMS}
    for x, y, _, typ, arg0, *_ in things:
        if typ == RIFT_SPOT or typ in items:
            what = "pickup spot" if typ in items else "exit spot" if arg0 == SPOT_EXIT else "specimen spot"
            if not reached(x, y, 24):
                problems.add("map: the %s at (%d, %d) can't be walked to" % (what, x, y))


# --- geometry -------------------------------------------------------------------
def build(name, seed, map_theme, n_rooms, show=False):
    templates = [t for t in load_templates() if map_theme in t.themes]
    rng = random.Random(seed)
    for attempt in range(TRIES):
        made = layout(templates, rng, n_rooms)
        if made and sum(ch == "S" for r in made[0] for ch in r.v.cells.values()) >= SPECIMEN_MIN:
            break
    else:
        raise SystemExit("%s: no layout after %d tries" % (name, TRIES))
    rooms, links = made
    for r in rooms:
        r.lit = r.v.t.type == "arrival" or rng.random() < LIT_SHARE
        r.light = rng.randint(*(LIT if r.lit else DARK))
        r.ceil = rng.choice(r.v.t.ceils)
        r.theme = map_theme

    # the cells: solid ("#" walls, "o" columns, keyed by room for their texture) or a sector (room, kind)
    grid = {}
    for r in rooms:
        for p, ch in r.cells().items():
            grid[p] = ("#", r.index) if ch in "#D" else ("o", r.index) if ch == "o" else (r.index, floor_kind(r.cells(), p))
    door_ids, next_id = {}, 1
    for link in links:
        a, ka, b, kb, door = link
        for room, k in ((a, ka), (b, kb)):
            for p in room.connector(k)[1]:
                grid[p] = (room.index, "d")
        if door is not None:
            door_ids[(a.index, b.index)] = door_ids[(b.index, a.index)] = (next_id, door, link)
            next_id += 1

    def solid(key):
        return isinstance(key[0], str)

    def theme(room_index):
        looks = THEMES[rooms[room_index].theme]
        return looks.get(rooms[room_index].v.t.type, looks["default"])

    def sector(key):
        ri, kind = key
        room = rooms[ri]
        floor, floor2, ceil_tex, wall, _ = theme(ri)
        return {"heightfloor": RAISED if kind == "^" else SUNKEN if kind == "_" else 0,
                "heightceiling": DOOR_CEIL if kind == "d" else room.ceil,
                "texturefloor": floor2 if kind in ",^" else floor, "textureceiling": ceil_tex, "lightlevel": room.light}

    def reg(p):
        return grid.get(p, ("#", None))

    xs, ys = [p[0] for p in grid], [p[1] for p in grid]
    vert_edges, horz_edges = {}, {}
    for cy in range(min(ys), max(ys) + 1):
        for cx in range(min(xs), max(xs) + 2):
            a, b = reg((cx - 1, cy)), reg((cx, cy))
            if a == b or (solid(a) and solid(b)):
                continue
            x, y0, y1 = cx * CELL, cy * CELL, (cy + 1) * CELL
            vert_edges[(x, y0)] = (b, a, (x, y0), (x, y1)) if not solid(b) else (a, b, (x, y1), (x, y0))
    for cy in range(min(ys), max(ys) + 2):
        for cx in range(min(xs), max(xs) + 1):
            a, b = reg((cx, cy - 1)), reg((cx, cy))
            if a == b or (solid(a) and solid(b)):
                continue
            y, x0, x1 = cy * CELL, cx * CELL, (cx + 1) * CELL
            horz_edges[(y, x0)] = (a, b, (x0, y), (x1, y)) if not solid(a) else (b, a, (x1, y), (x0, y))

    def same(e, f):
        # a solid side merges only with the same wall texture (one room's walls), so each room keeps its own
        return e[:2] == f[:2]

    vpts = {p for e in vert_edges.values() for p in (e[2], e[3])}
    hpts = {p for e in horz_edges.values() for p in (e[2], e[3])}
    lines = []
    for (x, y0), e in sorted(vert_edges.items()):
        if (x, y0 - CELL) in vert_edges and same(vert_edges[(x, y0 - CELL)], e) and (x, y0) not in hpts:
            continue
        y1 = y0 + CELL
        while (x, y1) in vert_edges and same(vert_edges[(x, y1)], e) and (x, y1) not in hpts:
            y1 += CELL
        front, back = e[:2]
        lines.append((front, back, (x, y0), (x, y1)) if e[2][1] < e[3][1] else (front, back, (x, y1), (x, y0)))
    for (y, x0), e in sorted(horz_edges.items()):
        if (y, x0 - CELL) in horz_edges and same(horz_edges[(y, x0 - CELL)], e) and (x0, y) not in vpts:
            continue
        x1 = x0 + CELL
        while (y, x1) in horz_edges and same(horz_edges[(y, x1)], e) and (x1, y) not in vpts:
            x1 += CELL
        front, back = e[:2]
        lines.append((front, back, (x0, y), (x1, y)) if e[2][0] < e[3][0] else (front, back, (x1, y), (x0, y)))

    sectors = sorted({k for k in grid.values() if not solid(k)}, key=lambda k: (k[0], k[1]))
    sec_index = {k: i for i, k in enumerate(sectors)}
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

    things, problems = [], set()
    linedefs, sidedefs = [], []
    for front, back, a, b in lines:
        F = sector(front)
        ld = {"v1": vert(a), "v2": vert(b), "sidefront": len(sidedefs)}
        sd = {"sector": sec_index[front], "offsetx": world_offset(a, b)}
        if solid(back):
            _, _, _, wall, column = theme(back[1] if back[1] is not None else front[0])
            tex = column if back[0] == "o" else theme(front[0])[3]
            sd["texturemiddle"] = tex
            if tex in PAINTED:
                sd["offsety"] = PAINTED[tex] - F["heightceiling"]           # the skirting down to the floor
            ld["blocking"] = True
            sidedefs.append(sd)
        else:
            B = sector(back)

            def two_sided(S, O, side, own):
                if O["heightceiling"] < S["heightceiling"]:
                    side["texturetop"] = theme(own)[3]
                if O["heightfloor"] > S["heightfloor"]:
                    side["texturebottom"] = theme(own)[4]           # a step's face: the column texture
                return side

            sidedefs.append(two_sided(F, B, sd, front[0]))
            ld["twosided"] = True
            if F["heightceiling"] != B["heightceiling"]:
                ld["dontpegtop"] = True
            ld["sideback"] = len(sidedefs)
            sidedefs.append(two_sided(B, F, {"sector": sec_index[back], "offsetx": world_offset(b, a)}, back[0]))
            door = door_ids.get((front[0], back[0])) if front[1] == back[1] == "d" else None
            if door:
                ld.update({"id": door[0], "blocking": True})
        linedefs.append(ld)
    for (ra, rb), (lid, kind, link) in door_ids.items():
        if ra > rb:
            continue
        a, ka, _, _, _ = link
        side, run = a.connector(ka)
        dx, dy = SIDES[side]
        xs_, ys_ = [p[0] for p in run], [p[1] for p in run]
        x = (min(xs_) + max(xs_) + 1) / 2 * CELL + dx * CELL / 2
        y = (min(ys_) + max(ys_) + 1) / 2 * CELL + dy * CELL / 2
        things.append((x, y, FACING[OPPOSITE[side]], SWING_DOOR, lid, None, kind))   # faces room a: pushed from there
    check_doorways(templates, problems)
    solids = []
    for r in rooms:
        things += room_things(r, rng, problems, solids)
    map_walk_check(grid, sector, solid, solids, things, rooms, links, problems)
    for p in sorted(problems):
        print("  check: " + p)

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

    for x, y, ang, typ, arg0, *rest in things:
        props = {"x": round(float(x), 3) + 0.0, "y": round(float(y), 3) + 0.0, "type": typ, "angle": int(round(ang)) % 360,
                 "skill1": True, "skill2": True, "skill3": True, "skill4": True, "skill5": True,
                 "single": True, "coop": True, "dm": True}
        if rest and rest[0]:
            props["height"] = float(rest[0])
        if arg0:
            props["arg0"] = arg0
        if len(rest) > 1 and rest[1]:
            props["arg1"] = rest[1]
        block("thing", props)
    for x, y in vertices:
        block("vertex", {"x": float(x), "y": float(y)})
    for ld in linedefs:
        block("linedef", ld)
    for sd in sidedefs:
        block("sidedef", sd)
    for k in sectors:
        block("sector", sector(k))

    textmap = "\n".join(out).encode("ascii")
    lumps = [(name, b""), ("TEXTMAP", textmap), ("ENDMAP", b"")]
    data, directory, offset = b"", b"", 12
    for lump, content in lumps:
        directory += struct.pack("<ii8s", offset, len(content), lump.encode())
        data += content
        offset += len(content)
    path = os.path.join(ROOT, "maps", name + ".wad")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"PWAD" + struct.pack("<ii", len(lumps), offset) + data + directory)
    kinds = {}
    for r in rooms:
        kinds[r.v.t.type] = kinds.get(r.v.t.type, 0) + 1
    print("wrote %s (%s, seed %d): %d rooms (%s), %d doorways (%d doors), %d sectors, %d lines, %d things, %d monsters" % (
        path, map_theme, seed, len(rooms), ", ".join("%d %s" % (n, k) for k, n in sorted(kinds.items())), len(links),
        len(door_ids) // 2, len(sectors), len(linedefs), len(things),
        sum(t[3] in {m[0] for m in MONSTERS} for t in things)))
    if show:
        for cy in range(max(ys), min(ys) - 1, -1):
            row = ""
            for cx in range(min(xs), max(xs) + 1):
                k = grid.get((cx, cy))
                row += " " if k is None else "#" if k[0] == "#" else "o" if k[0] == "o" else "+" if k[1] == "d" else \
                    chr(ord("a") + k[0] % 26) if rooms[k[0]].lit else chr(ord("A") + k[0] % 26)
            print(row.rstrip())


def main():
    args = sys.argv[1:]
    seed = int(args[args.index("--seed") + 1]) if "--seed" in args else None
    n_rooms = int(args[args.index("--rooms") + 1]) if "--rooms" in args else ROOMS
    names = [a.upper() for a in args if a.upper() in MAPS] or list(MAPS)
    for name in names:
        build(name, seed if seed is not None else MAPS[name][0], MAPS[name][1], n_rooms, "--show" in args)


if __name__ == "__main__":
    main()
