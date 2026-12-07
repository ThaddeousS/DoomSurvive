"""Generate the mod's voxel models (KVX) for 3D-looking props.

Run from anywhere:  python tools/make_voxels.py
Writes into <mod>/voxels/. Pure standard library.

VOXELDEF (mod root) maps sprite frames to these files, so the actors stay
ordinary actors (looting etc. unchanged); only the drawing becomes 3D.
The sprites in sprites/ remain as the fallback / editor preview.

Model space used below: x = left -> right seen from the front, y = back -> front,
z = bottom -> top. One voxel = one map unit.
"""
import os
import random
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "voxels")


class Model:
    def __init__(self, w, d, h):
        self.w, self.d, self.h = w, d, h
        self.v = {}  # (x, y, z) -> (r, g, b)

    def box(self, x0, y0, z0, x1, y1, z1, c):
        """Fill an inclusive box with colour c (None clears it)."""
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                for z in range(z0, z1 + 1):
                    if 0 <= x < self.w and 0 <= y < self.d and 0 <= z < self.h:
                        if c is None:
                            self.v.pop((x, y, z), None)
                        else:
                            self.v[(x, y, z)] = c

    def paint(self, x0, y0, z0, x1, y1, z1, c):
        """Recolour existing voxels only."""
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                for z in range(z0, z1 + 1):
                    if (x, y, z) in self.v:
                        self.v[(x, y, z)] = c

    def noise(self, amount, seed):
        rng = random.Random(seed)
        for k in sorted(self.v):
            r, g, b = self.v[k]
            dd = rng.randint(-amount, amount)
            self.v[k] = (clamp(r + dd), clamp(g + dd), clamp(b + dd))

    def save(self, name, pivot_y=None, pivot_x=None):
        """Write a single-mip KVX. Pivot (the actor's position): pivot_x / pivot_y,
        default the centre; always the bottom in z."""
        w, d, h = self.w, self.d, self.h
        # palette: every used colour (max 255; index 255 is left unused)
        colours = sorted(set(self.v.values()))
        if len(colours) > 255:
            colours = quantize(self, 255)
        index = {c: i for i, c in enumerate(colours)}

        def nearest(c):
            if c in index:
                return index[c]
            return min(range(len(colours)), key=lambda i: sum((a - b) ** 2 for a, b in zip(colours[i], c)))

        def solid(x, y, z):
            return (x, y, z) in self.v

        columns = []
        for x in range(w):
            col = []
            for y in range(d):
                slabs = b""
                # KVX z runs top -> bottom
                kz = 0
                while kz < h:
                    z = h - 1 - kz
                    if not solid(x, y, z):
                        kz += 1
                        continue
                    start = kz
                    cols = []
                    while kz < h and solid(x, y, h - 1 - kz):
                        cols.append(nearest(self.v[(x, y, h - 1 - kz)]))
                        kz += 1
                    for s in range(0, len(cols), 255):  # zleng is a byte
                        part = cols[s:s + 255]
                        slabs += struct.pack("<BBB", start + s, len(part), 0x3F) + bytes(part)
                col.append(slabs)
            columns.append(col)

        header_len = (w + 1) * 4 + w * (d + 1) * 2
        xoffset, xyoffset, data = [], [], b""
        for x in range(w):
            xoffset.append(header_len + len(data))
            rel = 0
            offs = []
            for y in range(d):
                offs.append(rel)
                rel += len(columns[x][y])
                data += columns[x][y]
            offs.append(rel)
            xyoffset.append(offs)
        xoffset.append(header_len + len(data))

        px = (w / 2) if pivot_x is None else pivot_x
        py = (d / 2) if pivot_y is None else pivot_y
        body = struct.pack("<iii", w, d, h)
        body += struct.pack("<iii", int(px * 256), int(py * 256), h * 256)
        body += struct.pack("<%di" % (w + 1), *xoffset)
        for offs in xyoffset:
            body += struct.pack("<%dh" % (d + 1), *offs)
        body += data
        out = struct.pack("<i", len(body)) + body
        pal = b""
        for i in range(256):
            r, g, b = colours[i] if i < len(colours) else (0, 0, 0)
            pal += bytes((r >> 2, g >> 2, b >> 2))
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, name + ".kvx"), "wb") as f:
            f.write(out + pal)
        print("wrote voxels/%s.kvx  %dx%dx%d  %d voxels  %d colours" % (name, w, d, h, len(self.v), len(colours)))


def quantize(model, n):
    """Crude colour reduction: drop the low bits until the colours fit."""
    for bits in (1, 2, 3, 4):
        mask = 0xFF ^ ((1 << bits) - 1)
        for k, (r, g, b) in model.v.items():
            model.v[k] = (r & mask, g & mask, b & mask)
        colours = sorted(set(model.v.values()))
        if len(colours) <= n:
            return colours
    raise ValueError("too many colours")


def clamp(v):
    return max(0, min(255, v))


def shade(c, f):
    return tuple(clamp(int(v * f)) for v in c)


# --------------------------------------------------------------------------
# Locker
# --------------------------------------------------------------------------
OLIVE = (86, 98, 74)
OLIVE_DARK = shade(OLIVE, 0.62)
OLIVE_LIGHT = shade(OLIVE, 1.22)
STEEL = (170, 170, 160)
INSIDE = (30, 30, 28)
SHELF = (70, 70, 66)

LW, LD, LH = 24, 18, 58      # body size: width, depth, height
FRONT = LD - 1               # y of the front face


def locker_body(m):
    m.box(0, 0, 0, LW - 1, LD - 1, LH - 1, OLIVE)
    m.box(0, 0, 0, LW - 1, LD - 1, 1, OLIVE_DARK)                 # kick plate
    m.paint(0, 0, LH - 1, LW - 1, LD - 1, LH - 1, OLIVE_LIGHT)    # top
    for x in (0, LW - 1):                                          # vertical corner edges
        for y in (0, FRONT):
            m.paint(x, y, 0, x, y, LH - 1, OLIVE_DARK)
    m.paint(0, 0, LH - 1, LW - 1, 0, LH - 1, OLIVE_DARK)          # top edges
    m.paint(0, FRONT, LH - 1, LW - 1, FRONT, LH - 1, OLIVE_DARK)
    m.paint(0, 0, LH - 1, 0, LD - 1, LH - 1, OLIVE_DARK)
    m.paint(LW - 1, 0, LH - 1, LW - 1, LD - 1, LH - 1, OLIVE_DARK)
    for z in range(10, LH - 8, 3):                                  # side vents
        for x in (0, LW - 1):
            m.paint(x, 5, z, x, LD - 6, z, OLIVE_DARK)


def door_face(m, y, x0, x1, z0, z1, handle_x):
    """Door details painted on the voxels at depth y, spanning x0..x1, z0..z1."""
    m.paint(x0, y, z0, x1, y, z1, OLIVE)
    m.paint(x0, y, z0, x1, y, z0, OLIVE_DARK)
    m.paint(x0, y, z1, x1, y, z1, OLIVE_DARK)
    m.paint(x0, y, z0, x0, y, z1, OLIVE_DARK)
    m.paint(x1, y, z0, x1, y, z1, OLIVE_DARK)
    for z in (z1 - 5, z1 - 8, z1 - 11, z0 + 5, z0 + 8):            # vents
        m.paint(x0 + 4, y, z, x1 - 4, y, z, OLIVE_DARK)
    m.paint(x0 + 6, y, z1 - 20, x1 - 6, y, z1 - 17, (190, 180, 140))  # name tag
    m.paint(handle_x, y, 24, handle_x + 1, y, 31, STEEL)            # handle


def locker_closed():
    m = Model(LW, LD + 1, LH)
    locker_body(m)
    # door: recessed seam around it
    x0, x1, z0, z1 = 2, LW - 3, 3, LH - 3
    m.box(x0 - 1, FRONT, z0 - 1, x1 + 1, FRONT, z0 - 1, None)
    m.box(x0 - 1, FRONT, z1 + 1, x1 + 1, FRONT, z1 + 1, None)
    m.box(x0 - 1, FRONT, z0 - 1, x0 - 1, FRONT, z1 + 1, None)
    m.box(x1 + 1, FRONT, z0 - 1, x1 + 1, FRONT, z1 + 1, None)
    door_face(m, FRONT, x0, x1, z0, z1, x1 - 3)
    m.box(x1 - 3, FRONT + 1, 25, x1 - 3, FRONT + 1, 30, STEEL)      # handle sticks out
    m.noise(6, 31)
    m.save("svlka", pivot_y=LD / 2)


def locker_open():
    door_len = LW - 2
    m = Model(LW, LD + door_len, LH)
    locker_body(m)
    # hollow it out: 2-voxel walls, open front
    m.box(2, 2, 2, LW - 3, FRONT, LH - 3, None)
    m.paint(2, 1, 2, LW - 3, 1, LH - 3, INSIDE)                     # back wall inside
    m.paint(1, 2, 2, 1, FRONT, LH - 3, shade(INSIDE, 1.2))          # side walls inside
    m.paint(LW - 2, 2, 2, LW - 2, FRONT, LH - 3, shade(INSIDE, 1.2))
    m.paint(2, 2, 1, LW - 3, FRONT, 1, shade(INSIDE, 1.4))          # floor
    m.paint(2, 2, LH - 2, LW - 3, FRONT, LH - 2, shade(INSIDE, 0.8))  # ceiling
    for z in (20, 40):                                               # shelves
        m.box(2, 2, z, LW - 3, FRONT - 1, z, SHELF)
        m.paint(2, FRONT - 1, z, LW - 3, FRONT - 1, z, shade(SHELF, 1.3))
    m.box(4, 5, 41, 9, 11, 46, (150, 128, 90))                      # a forgotten box
    m.paint(4, 11, 41, 9, 11, 46, (176, 152, 108))
    m.box(13, 6, 21, 15, 8, 27, (60, 90, 50))                       # empty bottle
    # door swung open 90 degrees on the left hinge, sticking out toward the viewer
    y0 = LD
    m.box(0, y0, 3, 1, y0 + door_len - 1, LH - 3, OLIVE)
    # outer face of the door now faces -x (left); inner face +x
    for x in (0, 1):
        m.paint(x, y0, 3, x, y0 + door_len - 1, 3, OLIVE_DARK)
        m.paint(x, y0, LH - 3, x, y0 + door_len - 1, LH - 3, OLIVE_DARK)
        m.paint(x, y0 + door_len - 1, 3, x, y0 + door_len - 1, LH - 3, OLIVE_DARK)
    for z in (LH - 8, LH - 11, LH - 14, 8, 11):                     # vents, outer side
        m.paint(0, y0 + 4, z, 0, y0 + door_len - 5, z, OLIVE_DARK)
    m.paint(1, y0 + 2, 6, 1, y0 + door_len - 3, LH - 6, shade(OLIVE, 0.85))  # inner panel
    m.box(0, y0 + door_len - 4, 24, 0, y0 + door_len - 3, 31, STEEL)  # handle
    m.noise(6, 32)
    m.save("svlkb", pivot_y=LD / 2)


# --------------------------------------------------------------------------
# Supply crate (actor: radius 20, height 36)
# --------------------------------------------------------------------------
WOOD = (132, 92, 52)
WOOD_DARK = (84, 56, 30)
WOOD_LIGHT = (168, 124, 76)
NAIL = (200, 200, 190)

CW, CH = 40, 36


def crate_shell(m):
    m.box(0, 0, 0, CW - 1, CW - 1, CH - 1, WOOD)
    # plank seams on all four sides and the top
    for z in range(6, CH - 1, 7):
        m.paint(0, 0, z, CW - 1, 0, z, WOOD_DARK)
        m.paint(0, CW - 1, z, CW - 1, CW - 1, z, WOOD_DARK)
        m.paint(0, 0, z, 0, CW - 1, z, WOOD_DARK)
        m.paint(CW - 1, 0, z, CW - 1, CW - 1, z, WOOD_DARK)
    # frame boards along every edge (3 wide, lighter)
    e = 3
    for x0, x1 in ((0, e - 1), (CW - e, CW - 1)):
        for y0, y1 in ((0, e - 1), (CW - e, CW - 1)):
            m.paint(x0, y0, 0, x1, y1, CH - 1, WOOD_LIGHT)
    for z0, z1 in ((0, e - 1), (CH - e, CH - 1)):
        m.paint(0, 0, z0, CW - 1, e - 1, z1, WOOD_LIGHT)
        m.paint(0, CW - e, z0, CW - 1, CW - 1, z1, WOOD_LIGHT)
        m.paint(0, 0, z0, e - 1, CW - 1, z1, WOOD_LIGHT)
        m.paint(CW - e, 0, z0, CW - 1, CW - 1, z1, WOOD_LIGHT)
    # diagonal braces on the four sides
    for i in range(e, CW - e):
        z = e + int((i - e) * (CH - 2 * e - 1) / (CW - 2 * e - 1))
        for dz in (0, 1):
            m.paint(i, CW - 1, z + dz, i, CW - 1, z + dz, WOOD_LIGHT)      # front
            m.paint(CW - 1 - i, 0, z + dz, CW - 1 - i, 0, z + dz, WOOD_LIGHT)  # back
            m.paint(0, CW - 1 - i, z + dz, 0, CW - 1 - i, z + dz, WOOD_LIGHT)  # left
            m.paint(CW - 1, i, z + dz, CW - 1, i, z + dz, WOOD_LIGHT)          # right
    for x, z in ((1, 1), (CW - 2, 1), (1, CH - 2), (CW - 2, CH - 2)):       # nails
        m.paint(x, CW - 1, z, x, CW - 1, z, NAIL)
        m.paint(x, 0, z, x, 0, z, NAIL)
    # stencil on the front: a grey "supply" mark
    m.paint(14, CW - 1, 15, 25, CW - 1, 20, (60, 60, 56))
    m.paint(16, CW - 1, 17, 23, CW - 1, 18, (150, 140, 110))


def crate_closed():
    m = Model(CW, CW, CH)
    crate_shell(m)
    for y in range(7, CW - 3, 8):                                    # lid plank seams
        m.paint(3, y, CH - 1, CW - 4, y, CH - 1, WOOD_DARK)
    m.noise(10, 41)
    m.save("svcra")


def crate_open():
    back = 4                                   # room behind the crate for the lid
    m = Model(CW, CW + back, CH + 8)
    shell = Model(CW, CW, CH)
    crate_shell(shell)
    for (x, y, z), c in shell.v.items():
        m.v[(x, y + back, z)] = c
    y0 = back
    m.box(3, y0 + 3, 3, CW - 4, y0 + CW - 4, CH - 1, None)           # hollow, open top
    m.paint(3, y0 + 2, 3, CW - 4, y0 + 2, CH - 1, (40, 26, 14))      # inner walls
    m.paint(3, y0 + CW - 3, 3, CW - 4, y0 + CW - 3, CH - 1, (40, 26, 14))
    m.paint(2, y0 + 3, 3, 2, y0 + CW - 4, CH - 1, (52, 34, 18))
    m.paint(CW - 3, y0 + 3, 3, CW - 3, y0 + CW - 4, CH - 1, (52, 34, 18))
    m.box(3, y0 + 3, 3, CW - 4, y0 + CW - 4, 8, (110, 90, 60))       # straw at the bottom
    m.box(6, y0 + 8, 9, 14, y0 + 16, 12, (110, 112, 118))             # leftover scrap
    # lid stood up behind the crate, leaning back against it, top showing above
    lid_h = CH + 7
    for z in range(lid_h):
        y = back - 1 - int(z * (back - 1) / lid_h)
        col = WOOD_DARK if z % 8 == 0 else (WOOD_LIGHT if z < 3 or z > lid_h - 4 else WOOD)
        m.box(2, y, z, CW - 3, y, z, col)
        m.box(2, y, z, 4, y, z, WOOD_LIGHT)                           # lid frame boards
        m.box(CW - 5, y, z, CW - 3, y, z, WOOD_LIGHT)
    m.noise(10, 42)
    m.save("svcrb", pivot_y=back + CW / 2)


# --------------------------------------------------------------------------
# Desk (actor: radius 24, height 32)
# --------------------------------------------------------------------------
DESK_STEEL = (104, 112, 100)
DESK_TOP = (120, 92, 60)
DW, DD, DH = 48, 26, 30
HANDLE = (190, 190, 180)


def desk_body(m, pulled):
    steel_d, steel_l = shade(DESK_STEEL, 0.6), shade(DESK_STEEL, 1.25)
    front = DD - 1
    m.box(0, 0, DH - 3, DW - 1, DD - 1, DH - 1, DESK_TOP)             # top
    m.paint(0, 0, DH - 1, DW - 1, DD - 1, DH - 1, shade(DESK_TOP, 1.15))
    m.paint(0, front, DH - 3, DW - 1, front, DH - 3, shade(DESK_TOP, 0.7))
    m.box(1, 1, 0, 17, front - 1, DH - 4, DESK_STEEL)                 # drawer pedestal
    m.box(DW - 6, 1, 0, DW - 2, front - 1, DH - 4, DESK_STEEL)        # right panel
    m.box(18, 2, 6, DW - 7, 3, DH - 4, shade(DESK_STEEL, 0.8))        # modesty panel
    m.box(18, 4, DH - 7, DW - 7, front - 1, DH - 4, DESK_STEEL)       # pencil drawer
    m.paint(18, front - 1, DH - 7, DW - 7, front - 1, DH - 7, steel_d)
    m.paint(30, front - 1, DH - 6, 35, front - 1, DH - 6, HANDLE)
    for x in (1, 17, DW - 6, DW - 2):                                  # vertical edges
        m.paint(x, front - 1, 0, x, front - 1, DH - 4, steel_d)
    # three drawers on the pedestal front
    fy = front - 1
    for i, (z0, z1) in enumerate(((1, 7), (9, 15), (17, 24))):
        if pulled and i == 1:
            continue
        m.paint(2, fy, z0, 16, fy, z1, steel_l if i == 2 else DESK_STEEL)
        m.paint(2, fy, z0, 16, fy, z0, steel_d)
        m.paint(2, fy, z1, 16, fy, z1, steel_d)
        m.paint(7, fy, (z0 + z1) // 2, 11, fy, (z0 + z1) // 2, HANDLE)
    if pulled:                                                         # middle drawer out, empty
        out = 9
        m.box(2, fy - 12, 9, 16, fy + out, 15, steel_l)
        m.box(4, fy - 10, 11, 14, fy + out - 2, 15, None)
        m.paint(4, fy - 10, 10, 14, fy + out - 2, 10, (26, 24, 22))
        m.paint(2, fy + out, 9, 16, fy + out, 9, steel_d)
        m.paint(7, fy + out, 12, 11, fy + out, 12, HANDLE)


def desk_items(m, searched):
    z = DH
    if not searched:
        m.box(22, 10, z, 31, 17, z, (225, 222, 210))                  # papers
        m.box(23, 11, z + 1, 30, 16, z + 1, (235, 232, 222))
        m.paint(24, 12, z + 1, 29, 12, z + 1, (150, 150, 150))
        m.paint(24, 14, z + 1, 28, 14, z + 1, (150, 150, 150))
    else:
        m.box(30, 14, z, 33, 17, z, (225, 222, 210))                  # one stray sheet
    m.box(38, 6, z, 41, 9, z + 4, (170, 50, 40))                      # mug
    m.box(39, 7, z + 1, 40, 8, z + 4, None)
    m.box(4, 5, z, 13, 12, z + 1, (60, 60, 64))                       # in-tray
    m.box(5, 6, z + 1, 12, 11, z + 1, None)


def desk(searched):
    out = 9 if searched else 0
    m = Model(DW, DD + out, DH + 5)
    desk_body(m, searched)
    desk_items(m, searched)
    m.noise(6, 51 if searched else 50)
    m.save("svdkb" if searched else "svdka", pivot_y=DD / 2)


# --------------------------------------------------------------------------
# Computer on a cart (actor: radius 14, height 48)
# --------------------------------------------------------------------------
BEIGE = (196, 186, 160)
BEIGE_D = (140, 132, 110)
CART = (70, 72, 78)
PW, PD, PH = 28, 24, 48


def computer(searched):
    m = Model(PW + (3 if searched else 0), PD, PH)
    # cart
    m.box(0, 0, 25, PW - 1, PD - 1, 26, CART)                          # top shelf
    m.box(1, 1, 3, PW - 2, PD - 2, 4, CART)                            # bottom shelf
    for x in (0, PW - 2):
        for y in (0, PD - 2):
            m.box(x, y, 0, x + 1, y + 1, 24, shade(CART, 0.8))         # legs
    # CRT monitor
    m.box(11, 9, 27, 16, 14, 28, BEIGE_D)                              # stand
    m.box(4, 6, 29, 23, 18, 46, BEIGE)                                 # body
    m.box(8, 2, 32, 19, 5, 43, BEIGE_D)                                # tube back
    m.paint(4, 18, 29, 23, 18, 29, BEIGE_D)
    m.paint(4, 18, 46, 23, 18, 46, BEIGE_D)
    m.paint(4, 18, 29, 4, 18, 46, BEIGE_D)
    m.paint(23, 18, 29, 23, 18, 46, BEIGE_D)
    m.box(7, 18, 32, 20, 18, 44, None)                                 # screen recess
    if searched:
        m.box(7, 17, 32, 20, 17, 44, (18, 20, 18))                     # dead screen
        for i in range(6):                                              # crack
            m.paint(10 + i, 17, 41 - i * 2, 10 + i, 17, 42 - i * 2, (70, 74, 70))
    else:
        m.box(7, 17, 32, 20, 17, 44, (16, 64, 26))                     # glowing screen
        for i, z in enumerate((42, 40, 38, 36)):
            m.paint(8, 17, z, 8 + (11, 7, 12, 4)[i], 17, z, (120, 245, 130))
        m.paint(8, 17, 34, 9, 17, 34, (190, 255, 190))                 # cursor
    m.paint(20, 18, 30, 21, 18, 30, (60, 220, 80) if not searched else (40, 50, 40))  # power LED
    # keyboard
    m.box(4, 19, 27, 23, 22, 27, BEIGE)
    for x in range(5, 23, 2):
        for y in (20, 21):
            m.paint(x, y, 27, x, y, 27, BEIGE_D)
    # tower on the bottom shelf
    m.box(14, 3, 5, 24, 20, 20, BEIGE)
    m.paint(14, 20, 5, 24, 20, 20, shade(BEIGE, 0.95))
    m.paint(16, 20, 16, 22, 20, 17, BEIGE_D)                           # drive bays
    m.paint(16, 20, 13, 22, 20, 14, BEIGE_D)
    if searched:
        m.box(24, 4, 6, 24, 19, 19, None)                              # side panel off
        m.paint(23, 4, 6, 23, 19, 19, (30, 70, 40))                    # circuit board
        m.paint(23, 6, 9, 23, 16, 9, (200, 170, 60))
        m.paint(23, 8, 14, 23, 14, 14, (200, 170, 60))
        m.box(23, 10, 11, 23, 12, 12, (24, 24, 24))                    # empty slot
        for i in range(6):                                              # cut wire hanging out
            m.box(25 + i // 2, 12, 15 - i * 2, 25 + i // 2, 12, 16 - i * 2, (190, 40, 40))
        m.box(PW - 2, 0, 0, PW - 1, 1, 24, shade(CART, 0.8))           # (keep the leg)
    else:
        m.paint(17, 20, 8, 17, 20, 8, (60, 220, 80))                   # tower LED
    m.noise(5, 61 if searched else 60)
    m.save("svpcb" if searched else "svpca", pivot_x=PW / 2)


# --------------------------------------------------------------------------
# Blast door (actor: radius 64, height 128). The model is a 16-thick slab at the
# FRONT edge of the actor's 128x128 box, so its pivot lies 48 units behind it.
# --------------------------------------------------------------------------
def blast_door():
    BW, BD, BH = 128, 16, 128
    steel, dark, light = (118, 122, 128), (70, 72, 78), (160, 164, 170)
    m = Model(BW, BD, BH)
    m.box(0, 0, 0, BW - 1, BD - 1, BH - 1, steel)
    front = BD - 1
    m.box(4, front, 4, BW - 5, front, BH - 5, None)            # recessed panel field
    m.paint(4, front - 1, 4, BW - 5, front - 1, BH - 5, shade(steel, 0.9))
    for x0 in (8, 68):                                          # two raised leaf panels
        m.box(x0, front - 1, 24, x0 + 51, front, BH - 12, steel)
        m.paint(x0, front, BH - 12, x0 + 51, front, BH - 12, light)
        m.paint(x0, front, 24, x0 + 51, front, 24, dark)
        m.paint(x0 + 51, front, 24, x0 + 51, front, BH - 12, dark)
        for z in range(36, BH - 16, 16):                        # horizontal ribs
            m.paint(x0 + 4, front, z, x0 + 47, front, z, shade(steel, 0.8))
    m.paint(63, front - 1, 0, 64, front, BH - 1, (30, 30, 32))  # centre seam
    for i in range(0, BW, 16):                                  # hazard stripes along the bottom
        for z in range(4, 20):
            for x in range(i, min(i + 16, BW)):
                stripe = ((x - z) // 8) % 2 == 0
                if (x, front, z) in m.v or (x, front - 1, z) in m.v:
                    yy = front if (x, front, z) in m.v else front - 1
                    m.v[(x, yy, z)] = (200, 170, 40) if stripe else (30, 30, 30)
    for x in (6, 121):                                          # rivets down the edges
        for z in range(10, BH - 6, 12):
            m.box(x, front, z, x, front, z, None)
            m.v[(x, front - 1, z)] = light
    m.box(54, front, 70, 73, front, 82, (40, 40, 40))           # stencil plate
    m.paint(57, front, 74, 70, front, 78, (210, 200, 160))
    m.paint(0, 0, 0, BW - 1, 0, BH - 1, dark)                   # back face
    m.noise(6, 71)
    m.save("svbda", pivot_y=BD - 64)


def main():
    blast_door()
    locker_closed()
    locker_open()
    crate_closed()
    crate_open()
    desk(False)
    desk(True)
    computer(False)
    computer(True)


if __name__ == "__main__":
    main()
