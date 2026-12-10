"""Build maps/TEST_BED.wad (UDMF) for the vertical slice from a cell grid.

Run:  python tools/build_map.py

The map is laid out on a grid of 64x64 cells. Each cell holds a region
letter; connected cells with the same letter become one sector. '#' is
solid wall (void). 'D' cells are doors. Lines are generated on every
boundary between different regions. Things are placed by cell coordinate.

This is a stand-in until the map is reworked in Ultimate Doom Builder: once
you start editing TEST_BED in UDB, stop running this script (it would
overwrite your edits).
"""
import os
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "maps", "TEST_BED.wad")
MAP_NAME = "TEST_BED"   # the file name in maps/ is the map name

CELL = 64
W, H = 41, 26

# region -> sector properties and wall texture
REGIONS = {
    #     floor ceil  floor tex   ceil tex   light wall tex
    "B": (0, 128, "FLOOR4_8", "CEIL3_5", 160, "STARG3"),     # barracks
    "C": (0, 112, "FLOOR5_1", "CEIL5_1", 112, "GRAY1"),      # corridors (lit by SurvCeilingLights)
    "M": (0, 128, "FLAT19", "CEIL3_5", 176, "STARTAN3"),     # medbay
    "S": (0, 160, "FLAT5_4", "CEIL5_1", 136, "BROWN1"),      # storage
    "Y": (0, 256, "FLAT10", "F_SKY1", 200, "STONE2"),        # courtyard
    "R": (0, 256, "RROCK03", "F_SKY1", 144, "ROCK3"),        # breach zone
    "N": (-16, 256, "NUKAGE1", "F_SKY1", 176, "ROCK3"),      # nukage pool
    "X": (0, 128, "FLOOR0_6", "CEIL1_1", 112, "STARGR1"),     # exit room
    "D": (0, 0, "FLAT20", "FLAT20", 144, "DOORTRAK"),        # door slab
    "F": (0, 72, "FLAT20", "FLAT20", 144, "DOORTRAK"),       # doorway frame on each side of a door
}
# Doors: a 'D' cell becomes frame | slab | frame across the passage. The frame
# ceiling equals the door texture height (DOOR3 / EXITDOOR are 72 tall), so the
# door face never tiles; above the frame the room's own wall texture shows.
# (Door_Raise opens to the frame ceiling - 4, like the original Doom doors.)
SUBDIV = 8                    # each 64 cell is split into 8x8 sub-cells of 8 units
DOOR_SLAB = (3, 4)            # sub-cell rows/cols that are the door slab (16 units thick)
DOOR_FACE = "DOOR3"
EXIT_DOOR = (34, 14)          # this door gets the EXIT door face
EXIT_DOOR_FACE = "EXITDOOR"

# Editor numbers. Custom ones are declared in MAPINFO (DoomEdNums).
T = {
    "player": 1, "wrench": 20021, "pistol": 20095, "clip": 2007, "zombie": 3004, "shotgunner": 9, "imp": 3001, "demon": 3002,
    "barrel": 2035, "techlamp": 85, "floorlamp": 2028,
    "crate": 20001, "locker": 20002, "corpse": 20003, "watertank": 20004,
    "scrap": 20010, "cloth": 20011, "chem": 20012, "dirtywater": 20013,
    "food": 20014, "cleanwater": 20015, "bandage": 20016,
    "exitswitch": 20006, "ceilinglight": 20107, "wiring": 20019, "desk": 20007, "computer": 20008, "trashcan": 20022, "pipe": 20023, "planks": 20024,
    # aftermath: dead monsters (SurvDead*), Doom gore decorations
    "d_zombie": 20030, "d_shotgun": 20031, "d_chaingun": 20032, "d_imp": 20033, "d_demon": 20034,
    "d_caco": 20035, "d_knight": 20036, "d_baron": 20037, "d_revenant": 20038, "d_mancubus": 20039,
    "d_arachno": 20040,
    "gibbedmarine": 10, "gibs": 24, "colongibs": 79, "bloodpool": 80, "brainstem": 81,
}

# angle: 0 = east, 90 = north, 180 = west, 270 = south
# (col, row, thing, angle, dx, dy)  dx/dy nudge within the cell (y up)
# No monsters: demons only teleport in at night (zscript/survival/waves.zs).
THINGS = [
    # Barracks (start)
    (3, 4, "player", 0, 0, 0),
    (4, 4, "pistol", 0, 8, 0), (4, 4, "clip", 0, 16, -20),     # test: SurvPistol + ammo
    (4, 4, "wrench", 0, 8, 24),                                 # test: SurvWrench
    (2, 1, "locker", 270, 0, 18), (4, 1, "locker", 270, 0, 18), (6, 1, "locker", 270, 0, 18),
    (8, 7, "crate", 180, 0, -8),
    (8, 1, "floorlamp", 0, 0, 0), (1, 7, "techlamp", 0, 0, 0),
    # Corridors
    (11, 8, "corpse", 0, 0, 0),
    (22, 6, "dirtywater", 0, 0, 0),
    # Medbay
    (14, 4, "locker", 270, 0, 18), (16, 4, "locker", 270, 0, 18), (18, 4, "locker", 270, 0, 18),
    (19, 7, "corpse", 0, 0, 0),
    (15, 6, "bandage", 0, 0, 0),
    (13, 7, "techlamp", 0, 0, 0),
    # Storage
    (26, 1, "crate", 270, 0, 8), (27, 1, "crate", 270, 0, 8), (33, 1, "locker", 270, 0, 18),
    (26, 6, "crate", 0, 0, 0), (32, 6, "crate", 0, 0, 0), (32, 5, "crate", 0, 0, 0),
    (30, 2, "scrap", 0, 0, 0), (28, 6, "chem", 0, 0, 0),
    (25, 7, "floorlamp", 0, 0, 0),
    # Courtyard
    (5, 12, "watertank", 270, 0, 0), (31, 17, "watertank", 90, 0, 0),
    (10, 13, "barrel", 0, 0, 0), (24, 12, "barrel", 0, 0, 0), (25, 12, "barrel", 0, 0, 0),
    (20, 15, "corpse", 0, 0, 0),
    (2, 16, "crate", 0, 0, 0), (3, 17, "crate", 0, 0, 0),
    (30, 10, "crate", 0, 0, 0),
    (15, 12, "food", 0, 0, 0), (12, 16, "cloth", 0, 0, 0),
    # Breach zone
    (12, 20, "corpse", 0, 0, 0), (5, 20, "crate", 0, 0, 0), (28, 24, "crate", 0, 0, 0),
    (19, 19, "chem", 0, 0, 0),
    # Wiring (also in crates/lockers) for the exit switch
    (30, 5, "wiring", 0, 0, 0), (17, 6, "wiring", 0, 0, 0), (6, 20, "wiring", 0, 0, 0),
    # Desks and computers
    (5, 7, "desk", 90, 0, -8), (6, 7, "computer", 90, 8, -10),          # barracks
    (16, 7, "desk", 90, 0, -8), (17, 7, "computer", 90, 8, -10),        # medbay
    (31, 7, "desk", 90, 0, -8), (32, 7, "computer", 90, 8, -10),        # storage (door is at 29,8)
    (36, 16, "desk", 90, 0, -8), (38, 12, "computer", 270, 0, 10),     # exit room
    # --- Aftermath of the battle -------------------------------------------
    # Barracks: he started here
    (6, 3, "d_zombie", 0, 0, 0), (2, 6, "d_imp", 0, 0, 0), (6, 4, "bloodpool", 0, 10, -6),
    (7, 5, "corpse", 0, 0, 0),
    # Corridors
    (14, 1, "d_zombie", 0, 0, 0), (20, 2, "d_shotgun", 0, 0, 0), (11, 5, "d_imp", 0, 0, 0),
    (22, 7, "d_zombie", 0, 0, 0), (17, 9, "gibs", 0, 0, 0), (13, 2, "bloodpool", 0, 0, 0),
    (23, 3, "gibbedmarine", 0, 0, 0), (10, 2, "brainstem", 0, 8, 8),
    # Medbay
    (14, 6, "d_imp", 0, 0, 0), (18, 6, "d_shotgun", 0, 0, 0), (15, 5, "bloodpool", 0, 0, 0),
    (20, 5, "gibbedmarine", 0, 0, 0),
    # Storage
    (28, 3, "d_demon", 0, 0, 0), (31, 3, "d_chaingun", 0, 0, 0), (26, 4, "d_imp", 0, 0, 0),
    (30, 3, "colongibs", 0, 0, 0), (33, 4, "bloodpool", 0, 0, 0),
    # Courtyard: the big fight
    (12, 14, "d_caco", 0, 0, 0), (20, 13, "d_knight", 0, 0, 0), (6, 14, "d_demon", 0, 0, 0),
    (17, 16, "d_zombie", 0, 0, 0), (26, 15, "d_zombie", 0, 0, 0), (9, 16, "d_shotgun", 0, 0, 0),
    (29, 13, "d_imp", 0, 0, 0), (4, 15, "d_imp", 0, 0, 0), (23, 16, "d_revenant", 0, 0, 0),
    (32, 14, "d_chaingun", 0, 0, 0),
    (14, 12, "corpse", 0, 0, 0), (27, 12, "corpse", 0, 0, 0),
    (21, 14, "gibs", 0, 0, 0), (7, 12, "bloodpool", 0, 0, 0), (25, 14, "bloodpool", 0, 0, 0),
    (16, 13, "colongibs", 0, 0, 0), (11, 15, "gibbedmarine", 0, 0, 0), (28, 16, "brainstem", 0, 0, 0),
    # Breach zone: where the worst of it came through
    (17, 22, "d_baron", 0, 0, 0), (25, 23, "d_mancubus", 0, 0, 0), (7, 20, "d_arachno", 0, 0, 0),
    (13, 23, "d_caco", 0, 0, 0), (20, 20, "d_imp", 0, 0, 0), (9, 24, "d_imp", 0, 0, 0),
    (27, 19, "d_zombie", 0, 0, 0), (4, 22, "d_zombie", 0, 0, 0), (22, 24, "d_knight", 0, 0, 0),
    (14, 19, "d_revenant", 0, 0, 0), (29, 21, "d_shotgun", 0, 0, 0),
    (15, 20, "gibbedmarine", 0, 0, 0), (18, 23, "gibs", 0, 0, 0), (24, 19, "bloodpool", 0, 0, 0),
    (11, 23, "colongibs", 0, 0, 0), (3, 22, "corpse", 0, 0, 0),
    # Exit room: a marine who died trying to get the switch working
    (38, 15, "corpse", 0, 0, 0), (37, 14, "bloodpool", 0, 0, 0),
    # Exit room: the broken exit switch against the east wall
    (39, 14, "exitswitch", 180, 12, 0),
    (35, 12, "techlamp", 0, 0, 0), (35, 16, "techlamp", 0, 0, 0),
    # Trash cans against the walls
    (7, 1, "trashcan", 270, 0, 18),       # barracks, beside the lockers
    (19, 4, "trashcan", 270, 0, 18),      # medbay
    (10, 6, "trashcan", 0, -20, 0),       # corridor, west wall
    (36, 12, "trashcan", 270, 0, 18),     # exit room
]
# Wood planks lying around (also in crates, desks, trash cans): crafting tables
THINGS += [(4, 6, "planks", 0, 0, 0), (29, 4, "planks", 0, 0, 0), (8, 12, "planks", 0, 10, 0),
           (21, 16, "planks", 0, 0, 0)]
# Metal pipe runs along walls (SurvWallPipe, one 64-unit segment per cell, 1 unit off
# the wall, facing into the room). Breakable for scrap metal.
THINGS += [(c, 1, "pipe", 270, 0, 31) for c in range(12, 18)]       # corridor, north wall
THINGS += [(c, 9, "pipe", 90, 0, -31) for c in range(17, 23)]       # corridor, south wall (door at 16)
THINGS += [(c, 1, "pipe", 270, 0, 31) for c in range(28, 33)]       # storage, north wall
# Corridor lights (SurvCeilingLight, args kind 0 panel, mode 0 steady / 1 flickering): shot up,
# so most of them flicker. Optional 7th element = the thing's args.
THINGS += [(c, 1, "ceilinglight", 0, 0, -32, (0, m)) for c, m in ((12, 1), (15, 0), (18, 1), (21, 1))]
THINGS += [(10, r, "ceilinglight", 0, 32, 0, (0, m)) for r, m in ((4, 0), (7, 1))]
THINGS += [(22, r, "ceilinglight", 0, 32, 0, (0, m)) for r, m in ((4, 1), (7, 0))]
THINGS += [(c, 9, "ceilinglight", 0, 0, 0, (0, m)) for c, m in ((14, 1), (19, 0))]


def build_grid():
    g = [["#"] * W for _ in range(H)]

    def fill(c0, r0, c1, r1, ch):
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                g[r][c] = ch

    fill(1, 1, 8, 7, "B")          # barracks
    fill(10, 1, 23, 2, "C")        # corridor ring around the medbay
    fill(10, 1, 11, 9, "C")
    fill(22, 1, 23, 9, "C")
    fill(10, 9, 23, 9, "C")
    fill(13, 4, 20, 7, "M")        # medbay
    fill(25, 1, 33, 7, "S")        # storage
    fill(25, 9, 33, 10, "Y")       # courtyard nook below storage
    fill(1, 11, 33, 17, "Y")       # courtyard
    fill(13, 18, 20, 18, "R")      # the breach in the courtyard wall
    fill(4, 19, 30, 24, "R")       # breach zone
    fill(2, 21, 3, 23, "R")
    fill(20, 21, 23, 22, "N")      # nukage pool
    for c, r in ((10, 22), (11, 22), (26, 22), (13, 18), (31, 19)):
        g[r][c] = "#"              # rubble pillars / ragged breach edge
    fill(35, 12, 39, 16, "X")      # exit room, east of the courtyard
    for c, r in ((9, 3), (12, 6), (24, 3), (29, 8), (16, 10), EXIT_DOOR):
        g[r][c] = "D"              # doors
    return g


def subdivide(g):
    """Fine grid of SUBDIV x SUBDIV sub-cells per cell; doors become frame/slab/frame."""
    fg = [[None] * (W * SUBDIV) for _ in range(H * SUBDIV)]
    for r in range(H):
        for c in range(W):
            ch = g[r][c]
            across_x = ch == "D" and g[r][c - 1] != "#" and g[r][c + 1] != "#"  # passage runs east-west
            for sr in range(SUBDIV):
                for sc in range(SUBDIV):
                    v = ch
                    if ch == "D":
                        i = sc if across_x else sr
                        v = "D" if i in DOOR_SLAB else "F"
                    fg[r * SUBDIV + sr][c * SUBDIV + sc] = v
    return fg


def components(g):
    """Label connected regions; returns comp[r][c] (-1 for wall) and comp->letter."""
    H, W = len(g), len(g[0])
    comp = [[-1] * W for _ in range(H)]
    letters = []
    for r in range(H):
        for c in range(W):
            if g[r][c] == "#" or comp[r][c] != -1:
                continue
            idx = len(letters)
            letters.append(g[r][c])
            stack = [(r, c)]
            comp[r][c] = idx
            while stack:
                cr, cc = stack.pop()
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nr, nc = cr + dr, cc + dc
                    if 0 <= nr < H and 0 <= nc < W and comp[nr][nc] == -1 and g[nr][nc] == g[r][c]:
                        comp[nr][nc] = idx
                        stack.append((nr, nc))
    return comp, letters


def cell_xy(c, r):
    """World coordinates of a cell's top-left corner (y grows north)."""
    return c * CELL, (H - r) * CELL


def main():
    g = build_grid()
    for r in (0, H - 1):
        assert all(ch == "#" for ch in g[r]), "map border must be wall"
    fg = subdivide(g)
    comp, letters = components(fg)
    exit_door = comp[EXIT_DOOR[1] * SUBDIV + SUBDIV // 2][EXIT_DOOR[0] * SUBDIV + SUBDIV // 2]
    assert letters[exit_door] == "D"
    FH, FW, SUB = len(fg), len(fg[0]), CELL // SUBDIV

    vertices, vindex = [], {}

    def vert(x, y):
        if (x, y) not in vindex:
            vindex[(x, y)] = len(vertices)
            vertices.append((x, y))
        return vindex[(x, y)]

    # Collect unit edges: (p1, p2, front_comp, back_comp) with p1->p2 having front on the right.
    edges = []

    def add_edge(a, b, p_ab, p_ba):
        """a, b: comps on the two sides. p_ab is the point pair oriented so the
        right side is a; p_ba oriented so the right side is b."""
        if a == b:
            return
        la = letters[a] if a >= 0 else "#"
        lb = letters[b] if b >= 0 else "#"
        # front side: the non-void one; between a room and a door, the room.
        if a < 0 or (b >= 0 and la == "D" and lb != "D"):
            edges.append((p_ba, b, a))
        else:
            edges.append((p_ab, a, b))

    for r in range(FH):
        for c in range(FW):
            x, y = c * SUB, (FH - r) * SUB
            a = comp[r][c]
            if c + 1 < FW:  # east neighbour: vertical edge at x+SUB
                b = comp[r][c + 1]
                ex = x + SUB
                # going south (y down) has the west cell (a) on the right
                add_edge(a, b, ((ex, y), (ex, y - SUB)), ((ex, y - SUB), (ex, y)))
            if r + 1 < FH:  # south neighbour: horizontal edge at y-SUB
                b = comp[r + 1][c]
                ey = y - SUB
                # going west has the north cell (a) on the right
                add_edge(a, b, ((x + SUB, ey), (x, ey)), ((x, ey), (x + SUB, ey)))

    # Merge collinear consecutive edges with the same sides.
    by_key = {}
    for (p1, p2), f, b in edges:
        by_key.setdefault((f, b), []).append([p1, p2])
    lines = []
    for (f, b), segs in by_key.items():
        merged = True
        while merged:
            merged = False
            ends = {tuple(s[0]): i for i, s in enumerate(segs)}
            for i, s in enumerate(segs):
                j = ends.get(tuple(s[1]))
                if j is None or j == i:
                    continue
                t = segs[j]
                d1 = (s[1][0] - s[0][0], s[1][1] - s[0][1])
                d2 = (t[1][0] - t[0][0], t[1][1] - t[0][1])
                if d1[0] * d2[1] - d1[1] * d2[0] == 0:  # collinear
                    s[1] = t[1]
                    segs.pop(j)
                    merged = True
                    break
        for s in segs:
            lines.append((s[0], s[1], f, b))

    # Emit UDMF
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

    SOLID = {"crate", "locker", "watertank", "desk", "computer", "barrel", "techlamp", "floorlamp", "exitswitch"}
    for c, r, kind, ang, dx, dy, *args in THINGS:
        assert g[r][c] not in "#D", "thing %s at (%d,%d) is inside a wall/door" % (kind, c, r)
        if kind in SOLID:
            for nc, nr in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
                assert g[nr][nc] != "D", "%s at (%d,%d) blocks the door at (%d,%d)" % (kind, c, r, nc, nr)
        x, y = cell_xy(c, r)
        block("thing", {
            "x": float(x + CELL // 2 + dx), "y": float(y - CELL // 2 + dy),
            "type": T[kind], "angle": ang,
            "skill1": True, "skill2": True, "skill3": True, "skill4": True, "skill5": True,
            "single": True, "coop": True, "dm": True,
            **{"arg%d" % i: a for i, a in enumerate(args[0] if args else ()) if a},
        })

    sidedefs = []
    linedefs = []
    for p1, p2, f, b in lines:
        lf = letters[f]
        lb = letters[b] if b >= 0 else None
        v1, v2 = vert(*p1), vert(*p2)
        ld = {"v1": v1, "v2": v2}
        front = {"sector": f}
        if b < 0:
            ld["blocking"] = True
            front["texturemiddle"] = REGIONS[lf][5]
            if lf in "DF":
                ld["dontpegbottom"] = True  # door track stays put
        else:
            ld["twosided"] = True
            back = {"sector": b}
            front["texturetop"] = REGIONS[lf][5]
            front["texturebottom"] = REGIONS[lf][5]
            back["texturetop"] = REGIONS[lb][5]
            back["texturebottom"] = REGIONS[lb][5]
            if lb == "D":
                front["texturetop"] = EXIT_DOOR_FACE if b == exit_door else DOOR_FACE
                ld.update({"special": 12, "arg0": 0, "arg1": 16, "arg2": 150,
                           "playeruse": True, "monsteruse": True, "repeatspecial": True})
        ld["sidefront"] = len(sidedefs)
        sidedefs.append(front)
        if b >= 0:
            ld["sideback"] = len(sidedefs)
            sidedefs.append(back)
        linedefs.append(ld)

    for x, y in vertices:
        block("vertex", {"x": float(x), "y": float(y)})
    for ld in linedefs:
        block("linedef", ld)
    for sd in sidedefs:
        block("sidedef", sd)
    for letter in letters:
        fh, ch, ft, ct, light, _ = REGIONS[letter]
        sec = {"heightfloor": fh, "heightceiling": ch, "texturefloor": ft,
               "textureceiling": ct, "lightlevel": light}
        if letter == "N":
            sec.update({"damageamount": 5, "damageinterval": 32, "damagetype": "Slime"})
        block("sector", sec)

    textmap = "\n".join(out).encode("ascii")

    # PWAD: map marker, TEXTMAP, ENDMAP (UZDoom builds nodes on load)
    lumps = [(MAP_NAME, b""), ("TEXTMAP", textmap), ("ENDMAP", b"")]
    data = b""
    directory = b""
    offset = 12
    for name, content in lumps:
        directory += struct.pack("<ii8s", offset, len(content), name.encode())
        data += content
        offset += len(content)
    wad = b"PWAD" + struct.pack("<ii", len(lumps), offset) + data + directory
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(wad)
    print("wrote %s: %d sectors, %d lines, %d things" % (OUT, len(letters), len(linedefs), len(THINGS)))
    for r in range(H):
        print("".join(g[r]))


if __name__ == "__main__":
    main()
