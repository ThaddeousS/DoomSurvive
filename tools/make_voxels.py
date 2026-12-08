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
    m.save("svdoa", pivot_y=BD - 64)



# --------------------------------------------------------------------------
# Swing-top trash can (actor: radius 12, height 42). Square painted-steel bin
# with a hood; the front of the hood has a push flap on a horizontal hinge.
# Searching pushes the flap: its top swings into the bin, the bottom out.
# --------------------------------------------------------------------------
TC_BODY = (72, 84, 92)          # blue-grey painted steel
TC_BODY_D = shade(TC_BODY, 0.66)
TC_BODY_L = shade(TC_BODY, 1.2)
TC_HOOD = (44, 50, 56)
TC_HOOD_L = shade(TC_HOOD, 1.35)
TC_FLAP = (36, 40, 44)
TC_FLAP_IN = (24, 26, 28)
TC_LABEL = (196, 190, 168)
TC_LABEL_INK = (60, 56, 48)
TC_INSIDE = (18, 18, 17)
TC_PIN = (160, 160, 150)

TCW = 24                        # body / hood footprint (x and y)
TC_FM = 6                       # room in front of the hood for the swinging flap
TC_BODY_TOP = 29                # body z 0..29, hood z 30..41
TCH = 42
TC_FRONT = TCW - 1              # y of the hood front face
TC_OPEN = (6, 17, 32, 39)       # flap opening: x0, x1, z0, z1
TC_HINGE_Z = 35.5


def trash_can(name, angle):
    import math
    m = Model(TCW, TCW + TC_FM, TCH)
    # body, inset 1 under the hood, corners chamfered
    m.box(1, 1, 0, TCW - 2, TCW - 2, TC_BODY_TOP, TC_BODY)
    for x, y in ((1, 1), (TCW - 2, 1), (1, TCW - 2), (TCW - 2, TCW - 2)):
        m.box(x, y, 0, x, y, TC_BODY_TOP, None)
    m.paint(1, 1, 0, TCW - 2, TCW - 2, 2, TC_BODY_D)                       # kick band
    for i in (5, 11, 12, 18):                                              # pressed ribs, all four sides
        m.paint(i, TCW - 2, 5, i, TCW - 2, TC_BODY_TOP - 3, TC_BODY_L if i in (5, 12) else TC_BODY_D)
        m.paint(i, 1, 5, i, 1, TC_BODY_TOP - 3, TC_BODY_D)
        m.paint(1, i, 5, 1, i, TC_BODY_TOP - 3, TC_BODY_D)
        m.paint(TCW - 2, i, 5, TCW - 2, i, TC_BODY_TOP - 3, TC_BODY_L if i in (5, 12) else TC_BODY_D)
    # hood: overhanging lip, walls, bevelled top
    m.box(0, 0, TC_BODY_TOP + 1, TCW - 1, TCW - 1, TCH - 3, TC_HOOD)
    m.box(1, 1, TCH - 2, TCW - 2, TCW - 2, TCH - 2, TC_HOOD)
    m.box(2, 2, TCH - 1, TCW - 3, TCW - 3, TCH - 1, TC_HOOD_L)
    for x, y in ((0, 0), (TCW - 1, 0), (0, TCW - 1), (TCW - 1, TCW - 1)):
        m.box(x, y, TC_BODY_TOP + 1, x, y, TCH - 1, None)
    m.paint(0, 0, TC_BODY_TOP + 1, TCW - 1, TCW - 1, TC_BODY_TOP + 1, TC_HOOD_L)   # lip edge
    # cavity behind the opening, dark inside, a bit of rubbish on the floor
    x0, x1, z0, z1 = TC_OPEN
    m.box(3, 3, TC_BODY_TOP + 1, TCW - 4, TC_FRONT, TCH - 3, TC_INSIDE)
    m.box(4, 4, TC_BODY_TOP + 2, TCW - 5, TC_FRONT - 1, TCH - 4, None)
    m.box(x0, TC_FRONT, z0, x1, TC_FRONT, z1, None)                       # the opening
    m.paint(4, 4, TC_BODY_TOP + 1, TCW - 5, TC_FRONT - 1, TC_BODY_TOP + 1, TC_INSIDE)
    rng = random.Random(77)
    junk = [(200, 198, 188), (170, 168, 156), (150, 40, 32), (120, 110, 80), (90, 96, 104)]
    for _ in range(26):
        jx, jy = rng.randint(4, TCW - 5), rng.randint(4, TC_FRONT - 2)
        jz = TC_BODY_TOP + 2 + rng.randint(0, 1)
        m.box(jx, jy, jz, min(jx + rng.randint(0, 2), TCW - 5), jy, jz, rng.choice(junk))
    # rim around the opening and hinge pins
    for x in range(x0 - 1, x1 + 2):
        for z in (z0 - 1, z1 + 1):
            m.paint(x, TC_FRONT, z, x, TC_FRONT, z, TC_HOOD_L)
    for z in range(z0 - 1, z1 + 2):
        for x in (x0 - 1, x1 + 1):
            m.paint(x, TC_FRONT, z, x, TC_FRONT, z, TC_HOOD_L)
    hz = int(TC_HINGE_Z)
    m.box(x0 - 1, TC_FRONT, hz, x0 - 1, TC_FRONT, hz + 1, TC_PIN)
    m.box(x1 + 1, TC_FRONT, hz, x1 + 1, TC_FRONT, hz + 1, TC_PIN)
    # wear: bullet holes, a scorch, rust streaks
    for x, z in ((4, 20), (17, 14), (19, 22), (8, 9)):
        m.paint(x, TCW - 2, z, x, TCW - 2, z, (14, 12, 10))
    for x in range(12, 21):
        for z in range(3, 12):
            if (x - 16) ** 2 + (z - 7) ** 2 <= 14 + rng.randint(-4, 4):
                m.paint(x, TCW - 2, z, x, TCW - 2, z, (34, 30, 26))
    for x in (7, 15):
        for z in range(TC_BODY_TOP - 8, TC_BODY_TOP):
            if rng.random() < 0.7:
                m.paint(x, TCW - 2, z, x, TCW - 2, z, (110, 70, 40))
    m.noise(6, 76)
    # the flap: rotate about the hinge (x axis at y = front, z = HINGE_Z)
    a = math.radians(angle)
    half = (z1 - z0 + 1) / 2.0
    steps = int(half * 2 * 6)
    for x in range(x0, x1 + 1):
        for k in range(steps + 1):
            sv = -half + 0.5 + k * (2 * half - 1) / steps
            for t in (0.0, -0.6):
                y = TC_FRONT - sv * math.sin(a) + t * math.cos(a)
                z = TC_HINGE_Z + sv * math.cos(a) + t * math.sin(a)
                vy, vz = int(round(y)), int(round(z - 0.5))
                if t < 0:
                    c = TC_FLAP_IN
                elif 9 <= x <= 14 and 0.2 <= sv <= 2.6:
                    c = TC_LABEL_INK if (x in (10, 12) and 0.9 <= sv <= 1.9) else TC_LABEL   # "PUSH" plate
                elif abs(sv) > half - 1.0 or x in (x0, x1):
                    c = TC_HOOD_L
                else:
                    c = TC_FLAP
                if (x, vy, vz) not in m.v or t == 0:
                    m.v[(x, vy, vz)] = c
    m.save(name, pivot_y=TCW / 2)
    sprite_from(m, name.upper() + "0")


def trash_cans():
    for frame, angle in zip("abcdef", (0, 35, 70, 95, 65, 80)):
        trash_can("svtc" + frame, angle)



# --------------------------------------------------------------------------
# Wall pipes (actor: SurvWallPipe, one 64-unit segment along a wall). A big
# painted steel pipe and a thinner copper line on brackets; segments butt
# together flange to flange. Models: a = with a valve wheel, b = plain,
# c = broken down (brackets and sheared stubs left on the wall).
# Model y = 0 is the wall; the actor stands right in front of it (pivot y = 0).
# --------------------------------------------------------------------------
PP_L, PP_D, PP_H = 64, 16, 66
PP_STEEL = (92, 100, 90)        # olive-grey paint
PP_COPPER = (150, 94, 60)
PP_VERDIGRIS = (86, 128, 108)
PP_RUST = (116, 66, 38)
PP_BRACKET = (58, 60, 62)
PP_BOLT = (150, 150, 140)
PP_VALVE = (150, 30, 26)
PP_BIG = (6.5, 56.0, 4.5)       # y, z, radius of the steel pipe
PP_SMALL = (6.5, 42.0, 2.6)     # copper line


def pipe_shade(c, dz, r):
    """Fake top lighting from where on the circumference the voxel is."""
    return shade(c, 0.78 + 0.32 * (dz / r))


def pipe_run(m, x0, x1, pipe, colour, rng, rust):
    cy, cz, r = pipe
    for x in range(x0, x1 + 1):
        for y in range(int(cy - r) - 1, int(cy + r) + 2):
            for z in range(int(cz - r) - 1, int(cz + r) + 2):
                dy, dz = y + 0.5 - cy, z + 0.5 - cz
                if dy * dy + dz * dz <= r * r:
                    c = colour
                    if rust and rng.random() < rust:
                        c = rust_for(colour)
                    m.v[(x, y, z)] = pipe_shade(c, dz, r)


def rust_for(colour):
    return PP_VERDIGRIS if colour == PP_COPPER else PP_RUST


def ring(m, x0, x1, pipe, extra, colour):
    cy, cz, r = pipe
    R = r + extra
    for x in range(x0, x1 + 1):
        for y in range(int(cy - R) - 1, int(cy + R) + 2):
            for z in range(int(cz - R) - 1, int(cz + R) + 2):
                dy, dz = y + 0.5 - cy, z + 0.5 - cz
                if dy * dy + dz * dz <= R * R and y >= 0:
                    m.v[(x, y, z)] = pipe_shade(colour, dz, R)


def brackets(m, broken):
    for bx in (12, 50):
        for pipe in (PP_BIG, PP_SMALL):
            cy, cz, r = pipe
            # wall plate + arm out to the pipe + a strap around it
            m.box(bx, 0, int(cz - r) - 3, bx + 2, 0, int(cz + r) + 3, PP_BRACKET)
            m.box(bx, 0, int(cz) - 1, bx + 2, int(cy - r), int(cz), PP_BRACKET)
            m.v[(bx + 1, 0, int(cz - r) - 2)] = PP_BOLT
            m.v[(bx + 1, 0, int(cz + r) + 2)] = PP_BOLT
            R = r + 1
            for y in range(0, int(cy + R) + 2):
                for z in range(int(cz - R) - 1, int(cz + R) + 2):
                    dy, dz = y + 0.5 - cy, z + 0.5 - cz
                    d2 = dy * dy + dz * dz
                    if r * r < d2 <= R * R:
                        if broken and dy > 0 and dz < 0:
                            continue            # strap torn open
                        m.box(bx, y, z, bx + 2, y, z, PP_BRACKET)


def flanges(m, stub):
    """Flanges at both ends (where segments meet); stub = sheared pipe ends."""
    for xs in ((0, 1), (PP_L - 2, PP_L - 1)):
        ring(m, xs[0], xs[1], PP_BIG, 1.6, shade(PP_STEEL, 0.8))
        ring(m, xs[0], xs[1], PP_SMALL, 1.2, shade(PP_COPPER, 0.85))
        cy, cz, r = PP_BIG
        for dy, dz in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            y, z = int(cy + dy * (r + 1)), int(cz + dz * (r + 1))
            m.v[(xs[0] if xs[0] == 0 else xs[1], y, z)] = PP_BOLT
    if stub:
        rng = random.Random(stub)
        for x0, x1, sgn in ((2, 5, 1), (PP_L - 6, PP_L - 3, -1)):
            for pipe, col in ((PP_BIG, PP_STEEL), (PP_SMALL, PP_COPPER)):
                pipe_run(m, x0, x1, pipe, col, rng, 0.2)
                cy, cz, r = pipe
                # jagged sheared edge: knock out random voxels on the cut end
                edge = x1 if sgn > 0 else x0
                for (x, y, z) in list(m.v):
                    if x == edge and (y - cy) ** 2 + (z - cz) ** 2 <= (r + 0.6) ** 2 and rng.random() < 0.55:
                        del m.v[(x, y, z)]
                # dark bore
                for y in range(int(cy - r) + 1, int(cy + r)):
                    for z in range(int(cz - r) + 1, int(cz + r)):
                        if (y + 0.5 - cy) ** 2 + (z + 0.5 - cz) ** 2 <= (r - 1.2) ** 2 and (edge, y, z) in m.v:
                            m.v[(edge, y, z)] = (20, 18, 16)


def valve(m):
    cy, cz, r = PP_BIG
    xc = 32
    ring(m, xc - 3, xc + 3, PP_BIG, 1.0, shade(PP_STEEL, 0.75))          # valve body collar
    m.box(xc, int(cy + r), int(cz), xc, PP_D - 3, int(cz), PP_BRACKET)   # stem out of the front
    yw = PP_D - 2
    import math
    for k in range(64):
        a = 2 * math.pi * k / 64
        x, z = int(round(xc + 4.6 * math.cos(a))), int(round(cz + 4.6 * math.sin(a)))
        m.box(x, yw, z, x, yw + 1, z, PP_VALVE)
    for x in range(xc - 4, xc + 5):
        m.v[(x, yw, int(cz))] = shade(PP_VALVE, 0.8)
    for z in range(int(cz) - 4, int(cz) + 5):
        m.v[(xc, yw, z)] = shade(PP_VALVE, 0.8)


def wall_pipe(name, kind):
    m = Model(PP_L, PP_D, PP_H)
    rng = random.Random(name)
    if kind != "broken":
        pipe_run(m, 0, PP_L - 1, PP_BIG, PP_STEEL, rng, 0.06)
        pipe_run(m, 0, PP_L - 1, PP_SMALL, PP_COPPER, rng, 0.10)
        # rust streak running down from a joint, grime along the underside
        for x in range(20, 26):
            for z in range(int(PP_BIG[1] - PP_BIG[2]) - 1, int(PP_BIG[1])):
                for y in range(PP_D):
                    if (x, y, z) in m.v and rng.random() < 0.6:
                        m.v[(x, y, z)] = shade(PP_RUST, 0.9)
        # weld seam / joint collars
        ring(m, 30 if kind == "plain" else 40, 30 if kind == "plain" else 40, PP_SMALL, 0.6, shade(PP_COPPER, 1.15))
        if kind == "valve":
            valve(m)
        else:
            ring(m, 38, 39, PP_BIG, 0.8, shade(PP_STEEL, 0.85))         # a coupling
    flanges(m, 9 if kind == "broken" else 0)
    brackets(m, kind == "broken")
    if kind == "broken":
        rng2 = random.Random(5)                                      # scrape marks where it hung
        for x in range(4, PP_L - 4):
            for cz in (PP_BIG[1], PP_SMALL[1]):
                if rng2.random() < 0.5:
                    m.v[(x, 0, int(cz) + rng2.randint(-1, 1))] = (40, 36, 32)
    m.save(name, pivot_y=0)
    sprite_from(m, name.upper() + "0")


def wall_pipes():
    wall_pipe("svppa", "valve")
    wall_pipe("svppb", "plain")
    wall_pipe("svppc", "broken")


# --------------------------------------------------------------------------
# Crafting table (actor SurvCraftingTable: radius 22, height 34). A steel-legged
# workbench with a plank top, a vise, a lower shelf and a pegboard of tools.
# The placement ghosts (svcga valid, svcgb blocked) are the same model tinted,
# with a flat arrow on the floor in front showing which way the table faces.
# --------------------------------------------------------------------------
CT_W, CT_D, CT_H = 48, 32, 58
CT_TOP = (146, 104, 62)
CT_TOP_D = shade(CT_TOP, 0.66)
CT_LEG = (104, 108, 112)
CT_LEG_D = shade(CT_LEG, 0.7)
CT_PEG = (176, 150, 112)
CT_ARROW = (250, 226, 70)
CT_ARROW_LEN = 16


def crafting_table_model():
    m = Model(CT_W, CT_D + CT_ARROW_LEN + 2, CT_H)
    td = 28                                                         # top depth (y 0..27), vise jaws stick out past it
    # legs (angle iron) and frame rails
    for x0 in (1, CT_W - 4):
        for y0 in (1, td - 4):
            m.box(x0, y0, 0, x0 + 2, y0 + 2, 29, CT_LEG)
            m.box(x0 + 1, y0 + 1, 0, x0 + 2, y0 + 2, 29, None)      # L section
            m.box(x0, y0, 0, x0 + 2, y0 + 2, 0, CT_LEG_D)          # feet
    m.box(1, 1, 26, CT_W - 2, 3, 29, CT_LEG)                         # back rail
    m.box(1, td - 4, 26, CT_W - 2, td - 2, 29, CT_LEG)               # front rail
    m.box(1, 1, 26, 3, td - 2, 29, CT_LEG)
    m.box(CT_W - 4, 1, 26, CT_W - 2, td - 2, 29, CT_LEG)
    # lower shelf with junk on it
    m.box(2, 2, 7, CT_W - 3, td - 3, 8, CT_LEG_D)
    m.box(6, 6, 9, 17, 14, 14, (150, 34, 28))                       # red toolbox
    m.box(6, 6, 15, 17, 14, 15, (120, 26, 22))
    m.box(10, 10, 16, 13, 10, 17, (40, 40, 40))                     # its handle
    m.box(24, 8, 9, 34, 18, 10, (120, 122, 128))                    # sheet of scrap
    m.box(37, 5, 9, 41, 22, 12, CT_TOP)                             # offcut of plank
    # plank top: boards along x, seams every 7 in y, a darker front edge
    m.box(0, 0, 30, CT_W - 1, td - 1, 33, CT_TOP)
    for y in range(6, td - 1, 7):
        m.paint(0, y, 33, CT_W - 1, y, 33, CT_TOP_D)
        m.paint(0, y, 30, 0, y, 33, CT_TOP_D)
        m.paint(CT_W - 1, y, 30, CT_W - 1, y, 33, CT_TOP_D)
    m.paint(0, td - 1, 30, CT_W - 1, td - 1, 33, shade(CT_TOP, 0.82))
    rng = random.Random(31)
    for _ in range(40):                                              # stains, burns, gouges
        x, y = rng.randint(1, CT_W - 2), rng.randint(1, td - 2)
        m.paint(x, y, 33, x + rng.randint(0, 2), y, 33, shade(CT_TOP, rng.choice((0.5, 0.7, 0.75))))
    # vise on the front right corner
    m.box(34, td - 8, 34, 44, td - 2, 37, (66, 92, 120))             # body
    m.box(36, td - 2, 34, 42, td + 2, 39, (66, 92, 120))             # front jaw
    m.box(36, td - 8, 38, 42, td - 6, 39, (66, 92, 120))             # back jaw
    m.box(38, td + 2, 36, 40, td + 2, 37, (170, 170, 164))           # screw
    m.box(35, td + 3, 36, 43, td + 3, 36, (170, 170, 164))           # handle bar
    # tools lying on the top
    m.box(8, 12, 34, 20, 13, 34, (120, 84, 46))                      # hammer handle
    m.box(20, 10, 34, 22, 15, 35, (150, 150, 146))                   # hammer head
    for x, y in ((26, 18), (28, 20), (25, 21), (30, 17)):            # bolts
        m.box(x, y, 34, x, y, 34, (180, 176, 160))
    # pegboard at the back with hanging tools
    m.box(2, 0, 34, CT_W - 3, 1, CT_H - 2, CT_PEG)
    m.box(2, 0, CT_H - 1, CT_W - 3, 1, CT_H - 1, shade(CT_PEG, 0.7))
    for x in range(4, CT_W - 4, 4):
        for z in range(37, CT_H - 2, 4):
            m.paint(x, 1, z, x, 1, z, (70, 58, 42))                  # holes
    m.box(8, 2, 42, 9, 2, 54, (150, 150, 146))                       # hanging wrench
    m.box(7, 2, 52, 10, 2, 55, (150, 150, 146))
    m.box(15, 2, 40, 16, 2, 50, (130, 40, 30))                       # screwdriver handle
    m.box(15, 2, 51, 15, 2, 55, (170, 170, 164))
    m.box(22, 2, 39, 36, 2, 47, (176, 178, 182))                     # saw blade
    m.box(36, 2, 39, 40, 2, 50, (120, 84, 46))                       # saw handle
    for x in range(23, 36, 2):
        m.v[(x, 2, 39)] = (110, 110, 112)                            # teeth
    m.noise(6, 32)
    return m


def tinted(m, tint, amount):
    t = Model(m.w, m.d, m.h)
    for k, c in m.v.items():
        t.v[k] = tuple(clamp(int(a * (1 - amount) + b * amount)) for a, b in zip(c, tint))
    return t


def arrow(m, y0, colour):
    """Flat arrow on the floor pointing +y (the way the table faces)."""
    xc = CT_W // 2
    for y in range(y0, y0 + CT_ARROW_LEN):
        k = y - y0
        half = 2 if k < CT_ARROW_LEN - 7 else (CT_ARROW_LEN - 1 - k) + 1
        m.box(xc - half, y, 0, xc + half - 1, y, 1, colour)


def crafting_tables():
    table = crafting_table_model()
    table.d = CT_D                                                   # no arrow room on the real one
    table.save("svcta", pivot_y=14)
    sprite_from(table, "SVCTA0")
    sprite_from(table, "SVCIA0", scale=2)                            # inventory icon
    for name, tint in (("svcga", (60, 230, 100)), ("svcgb", (240, 50, 40))):
        g = tinted(table, tint, 0.55)
        g.d = CT_D + CT_ARROW_LEN + 2
        arrow(g, CT_D + 1, CT_ARROW)
        g.save(name, pivot_y=14)
        sprite_from(g, name.upper() + "0")


# ==========================================================================
# MAP02 reception / lobby props
# ==========================================================================

def shifted(m, dx=0, dy=0, dz=0, w=None, d=None, h=None):
    """Copy of m moved by (dx, dy, dz) into a model of the given size."""
    t = Model(w or m.w, d or m.d, h or m.h)
    for (x, y, z), c in m.v.items():
        t.v[(x + dx, y + dy, z + dz)] = c
    return t


# --------------------------------------------------------------------------
# Reception counter (SurvReceptionCounter, radius 15, height 44): one 32-unit
# segment; placed side by side they make the front desk. Front (+y) faces the
# visitors: wood veneer panel with a steel band under a stone transaction ledge.
# Behind it (staff side, -y) a lower work surface.
# Variants: a middle, b left end, c right end (seen from the front), d with a
# monitor and keyboard facing the staff.
# --------------------------------------------------------------------------
RC_W, RC_D, RC_H = 32, 28, 52
RC_VENEER = (168, 128, 86)
RC_LEDGE = (204, 200, 190)
RC_STEEL = (150, 154, 160)
RC_WORK = (78, 72, 66)
RC_KICK = (44, 42, 40)


def counter_model(kind, seed):
    m = Model(RC_W, RC_D, RC_H)
    f = RC_D - 1
    m.box(0, f - 5, 4, RC_W - 1, f, 41, RC_VENEER)                       # front panel
    m.box(0, f - 5, 0, RC_W - 1, f - 2, 3, RC_KICK)                      # recessed kick plate
    for x in range(0, RC_W, 8):                                          # veneer joints
        m.paint(x, f, 4, x, f, 41, shade(RC_VENEER, 0.82))
    m.paint(0, f, 27, RC_W - 1, f, 29, RC_STEEL)                         # steel band
    m.paint(0, f, 28, RC_W - 1, f, 28, shade(RC_STEEL, 1.2))
    m.box(0, f - 9, 42, RC_W - 1, f, 44, RC_LEDGE)                       # transaction ledge
    m.paint(0, f, 42, RC_W - 1, f, 42, shade(RC_LEDGE, 0.8))
    m.box(0, f - 9, 31, RC_W - 1, f - 6, 41, shade(RC_VENEER, 0.7))     # ledge riser, staff side
    m.box(0, 0, 28, RC_W - 1, f - 6, 30, RC_WORK)                        # work surface
    m.paint(0, 0, 28, RC_W - 1, 0, 30, shade(RC_WORK, 1.25))            # its front lip
    m.box(0, f - 9, 0, RC_W - 1, f - 6, 27, shade(RC_VENEER, 0.55))     # modesty panel
    m.box(1, 1, 0, 2, 2, 27, RC_STEEL)                                   # work-surface leg
    if kind == "left":
        m.box(0, 0, 0, 1, f, 44, RC_VENEER)
        m.paint(0, 0, 0, 0, f, 44, shade(RC_VENEER, 0.85))
    if kind == "right":
        m.box(RC_W - 2, 0, 0, RC_W - 1, f, 44, RC_VENEER)
        m.paint(RC_W - 1, 0, 0, RC_W - 1, f, 44, shade(RC_VENEER, 0.85))
    if kind == "monitor":
        m.box(12, 5, 31, 19, 9, 31, (40, 40, 44))                         # foot
        m.box(15, 8, 32, 16, 9, 36, (40, 40, 44))                         # neck
        m.box(5, 7, 35, 26, 9, 51, (36, 36, 40))                          # screen housing
        m.box(6, 6, 36, 25, 6, 50, (70, 130, 175))                        # screen (faces the staff)
        for z in range(38, 50, 3):
            m.paint(8, 6, z, 8 + (z * 7) % 14, 6, z, (150, 200, 230))     # lines of text
        m.box(8, 1, 31, 23, 4, 31, (54, 54, 58))                          # keyboard
        m.box(24, 2, 31, 26, 4, 31, (54, 54, 58))                         # mouse
    rng = random.Random(seed)                                            # bullet holes and a scorch
    for _ in range(rng.randint(1, 4)):
        x, z = rng.randint(2, RC_W - 3), rng.randint(6, 39)
        m.paint(x, f, z, x, f, z, (20, 16, 12))
    if rng.random() < 0.5:
        cx, cz = rng.randint(6, RC_W - 7), rng.randint(10, 30)
        for x in range(cx - 5, cx + 6):
            for z in range(cz - 5, cz + 6):
                if (x - cx) ** 2 + (z - cz) ** 2 < 20 + rng.randint(-6, 6):
                    m.paint(x, f, z, x, f, z, shade(RC_VENEER, 0.35))
    m.noise(5, seed)
    return m


def reception_counters():
    for frame, kind in zip("abcd", ("middle", "left", "right", "monitor")):
        m = counter_model(kind, 200 + ord(frame))
        m.save("svrc" + frame)
        sprite_from(m, "SVRC" + frame.upper() + "0")
    # searchable section: a drawer pedestal under the work surface (staff side);
    # searched = the top drawer pulled out (8 more units of room behind)
    for frame, pulled in (("a", False), ("b", True)):
        base = counter_model("middle", 220)
        m = shifted(base, dy=8, d=RC_D + 8)
        grey, dark = (110, 114, 120), (70, 72, 78)
        m.box(5, 8 + 1, 0, 26, 8 + 15, 27, grey)                          # pedestal
        for z0 in (2, 11, 19):                                            # three drawer fronts
            m.paint(6, 9, z0, 25, 9, z0 + 6, shade(grey, 1.1))
            m.paint(13, 9, z0 + 3, 18, 9, z0 + 3, dark)                   # handles
        if pulled:
            m.box(6, 1, 19, 25, 9, 25, shade(grey, 1.1))                  # drawer out 8 units
            m.box(7, 2, 21, 24, 9, 25, None)                              # open top
            m.box(7, 2, 20, 24, 8, 20, (40, 40, 42))                      # drawer bottom
            m.box(9, 3, 21, 14, 6, 21, (210, 206, 190))                   # a few papers left
        m.noise(5, 230 + pulled)
        m.save("svrd" + frame, pivot_y=8 + RC_D / 2)
        sprite_from(m, "SVRD" + frame.upper() + "0")


# --------------------------------------------------------------------------
# Office chair (SurvOfficeChair): five-star base on casters, gas lift, padded
# seat and back. a = upright, b = tipped over on its back.
# --------------------------------------------------------------------------
OC_W, OC_D, OC_H = 22, 22, 38
OC_FABRIC = (44, 46, 54)
OC_BASE = (60, 62, 66)


def office_chair_model():
    import math
    m = Model(OC_W, OC_D, OC_H)
    cx, cy = OC_W / 2, OC_D / 2
    for k in range(5):                                                    # star base + casters
        a = 2 * math.pi * k / 5 + 0.3
        for t in range(0, 10):
            x, y = int(cx + math.cos(a) * t), int(cy + math.sin(a) * t)
            m.box(x, y, 2, x, y, 3, OC_BASE)
        x, y = int(cx + math.cos(a) * 9.5), int(cy + math.sin(a) * 9.5)
        m.box(x, y, 0, x, y, 1, (24, 24, 26))
    m.box(10, 10, 4, 11, 11, 15, (150, 150, 150))                         # gas lift
    m.box(3, 4, 16, 18, 20, 19, OC_FABRIC)                                # seat
    m.paint(3, 20, 16, 18, 20, 19, shade(OC_FABRIC, 1.2))
    for z in range(20, OC_H):                                             # back, leaning back a little
        y = 3 - (z - 20) // 7
        m.box(4, y, z, 17, y + 2, z, OC_FABRIC)
    m.box(9, 3, 16, 12, 4, 22, OC_BASE)                                   # back support
    for x in (1, 20):                                                     # armrests
        m.box(x, 12, 16, x + 1, 13, 22, OC_BASE)
        m.box(x, 7, 23, x + 1, 16, 24, (30, 30, 34))
    m.noise(5, 41)
    return m


def office_chairs():
    up = office_chair_model()
    up.save("svoca")
    sprite_from(up, "SVOCA0")
    # tipped onto its back: the top of the back goes to y = 0, the seat's back edge to the floor
    t = Model(OC_W, OC_H, OC_D)
    for (x, y, z), c in up.v.items():
        t.v[(x, OC_H - 1 - z, y)] = c
    t.save("svocb")
    sprite_from(t, "SVOCB0")


# --------------------------------------------------------------------------
# Lobby chair (SurvLobbyChair): beam-mounted waiting-room seat, 24 wide so a row
# of them joins up. Armrest on its left; the end seat of a row (b) has both.
# c / d = a / b with a torn, stained cushion.
# --------------------------------------------------------------------------
LC_W, LC_D, LC_H = 24, 26, 34
LC_VINYL = (52, 92, 118)
LC_CHROME = (176, 178, 184)


def lobby_chair_model(both_arms, torn, seed):
    m = Model(LC_W, LC_D, LC_H)
    m.box(0, 11, 6, LC_W - 1, 13, 8, LC_CHROME)                           # shared beam
    m.box(0, 11, 0, 2, 13, 5, LC_CHROME)                                  # leg
    m.box(0, 5, 0, 2, 19, 0, LC_CHROME)                                   # foot
    m.box(10, 11, 9, 13, 13, 13, shade(LC_CHROME, 0.8))                   # seat mount
    m.box(2, 4, 14, LC_W - 3, LC_D - 3, 17, LC_VINYL)                     # seat
    m.paint(2, LC_D - 3, 14, LC_W - 3, LC_D - 3, 17, shade(LC_VINYL, 1.2))
    m.box(2, 4, 13, LC_W - 3, LC_D - 3, 13, (40, 40, 44))                 # seat shell
    for z in range(18, LC_H):                                             # back, tilted back
        y = 3 - (z - 18) // 6
        m.box(2, max(0, y), z, LC_W - 3, max(0, y) + 2, z, LC_VINYL)
    m.box(10, 1, 13, 13, 3, 20, (40, 40, 44))                             # back spine
    arms = [0] + ([LC_W - 2] if both_arms else [])
    for x in arms:
        m.box(x, 18, 9, x + 1, 19, 21, LC_CHROME)                         # post
        m.box(x, 6, 22, x + 1, 20, 23, (30, 30, 34))                      # pad
    if torn:
        rng = random.Random(seed)
        for _ in range(3):                                                # rips showing foam
            x, y = rng.randint(4, LC_W - 7), rng.randint(6, LC_D - 7)
            m.box(x, y, 17, x + rng.randint(1, 3), y + rng.randint(1, 4), 17, (214, 196, 120))
        for x in range(4, 16):                                            # dark stain on the back
            for z in range(22, 31):
                if rng.random() < 0.55:
                    yb = max(0, 3 - (z - 18) // 6) + 2
                    m.paint(x, yb, z, x, yb, z, (60, 22, 18))
    m.noise(5, seed)
    return m


def lobby_chairs():
    for frame, both, torn in (("a", False, False), ("b", True, False), ("c", False, True), ("d", True, True)):
        m = lobby_chair_model(both, torn, 300 + ord(frame))
        m.save("svlc" + frame)
        sprite_from(m, "SVLC" + frame.upper() + "0")


# --------------------------------------------------------------------------
# Coffee table (SurvCoffeeTable): low wooden table on chrome legs, magazines.
# --------------------------------------------------------------------------
def coffee_table():
    W, D, H = 48, 28, 18
    m = Model(W, D, H)
    wood = (96, 64, 40)
    m.box(0, 0, 13, W - 1, D - 1, 15, wood)
    m.paint(0, 0, 15, W - 1, D - 1, 15, shade(wood, 1.15))
    for x in (2, W - 4):
        for y in (2, D - 4):
            m.box(x, y, 0, x + 1, y + 1, 12, LC_CHROME)
    m.box(3, 3, 4, W - 4, D - 4, 4, shade(wood, 0.7))                     # lower shelf
    rng = random.Random(64)
    for x, y, c in ((6, 5, (190, 60, 50)), (15, 14, (70, 110, 170)), (30, 6, (220, 210, 120)), (8, 17, (230, 230, 225))):
        m.box(x, y, 16, x + 8, y + 10, 16, c)                             # magazines
        m.paint(x + 1, y + 2, 16, x + 7, y + 3, 16, shade(c, 0.6))        # their titles
    m.box(38, 18, 16, 41, 21, 19, (226, 224, 216))                        # a cup
    m.box(39, 19, 19, 40, 20, 19, (60, 40, 24))
    m.box(10, 6, 5, 20, 20, 5, (150, 146, 136))                           # papers on the shelf
    m.noise(5, 65)
    m.save("svcfa")
    sprite_from(m, "SVCFA0")


# --------------------------------------------------------------------------
# Potted plant (SurvPottedPlant): a tall dracaena in a grey planter.
# a = alive (dusty), b = wilted / dead, c = knocked over with the soil spilled.
# --------------------------------------------------------------------------
PL_W, PL_H = 32, 62


def potted_plant_model(dead, seed):
    import math
    m = Model(PL_W, PL_W, PL_H)
    c = PL_W / 2
    pot, rim, soil = (88, 90, 94), (120, 122, 126), (62, 44, 30)
    for x in range(PL_W):
        for y in range(PL_W):
            r = math.hypot(x + 0.5 - c, y + 0.5 - c)
            for z in range(0, 18):
                rr = 6.5 + z * 0.09                                        # flares out to the top
                if r <= rr:
                    m.v[(x, y, z)] = soil if (z == 17 and r < rr - 1.2) else (rim if z >= 16 else pot)
    rng = random.Random(seed)
    stems = [(-2, -1, 42), (2, 1, 52), (0, 2, 36), (-1, -3, 47), (3, -2, 32)]
    leaf_greens = [(48, 100, 42), (62, 122, 48), (82, 142, 56), (110, 150, 66)]
    leaf_dead = [(120, 96, 50), (140, 112, 60), (96, 78, 44), (150, 130, 80)]
    for sx, sy, top in stems:
        x0, y0 = int(c + sx), int(c + sy)
        if dead:
            top -= 6
        m.box(x0, y0, 17, x0, y0, top, (104, 86, 60))                      # cane
        for tier, (zt, nleaves) in enumerate(((top, 11), (top - 7, 8))):   # two rosettes per cane
            n = nleaves if not dead else nleaves // 2 + 1
            for k in range(n):
                a = 2 * math.pi * k / n + rng.random() * 0.7 + tier * 0.4
                length = rng.uniform(10, 15) - tier * 2
                droop = rng.uniform(0.18, 0.4) if not dead else rng.uniform(0.9, 1.5)
                col = rng.choice(leaf_dead if dead else leaf_greens)
                for t10 in range(int(length * 2)):
                    t = t10 / 2.0
                    lx = x0 + math.cos(a) * t
                    ly = y0 + math.sin(a) * t
                    lz = zt + 1 + t * 0.45 - (t * t) * droop / 10
                    if lz < 1:
                        break
                    width = 1.4 if 2 < t < length - 3 else 0.6                 # leaves are wider mid-blade
                    for wv in (-width, 0.0, width):
                        px, py = lx - math.sin(a) * wv, ly + math.cos(a) * wv
                        if 0 <= px < PL_W and 0 <= py < PL_W and lz < PL_H:
                            m.v[(int(px), int(py), int(lz))] = col if wv == 0 else shade(col, 0.82)
    if dead:
        for _ in range(10):                                                # fallen leaves on the floor
            x, y = rng.randint(0, PL_W - 3), rng.randint(0, PL_W - 3)
            if (x - c) ** 2 + (y - c) ** 2 > 60:
                m.box(x, y, 0, x + rng.randint(1, 3), y, 0, rng.choice(leaf_dead))
    m.noise(4, seed)
    return m


def potted_plants():
    a = potted_plant_model(False, 71)
    a.save("svpla")
    sprite_from(a, "SVPLA0")
    b = potted_plant_model(True, 72)
    b.save("svplb")
    sprite_from(b, "SVPLB0")
    # knocked over: lying along +x (pot base at x = 0), the plant on the floor, soil spilled
    up = potted_plant_model(False, 73)
    t = Model(PL_H + 6, PL_W, PL_W // 2 + 2)
    c = PL_W / 2
    for (x, y, z), col in up.v.items():
        nz = int(x - c + 7)                                                # pot axis lies 7 above the floor
        if 0 <= nz < t.h:
            t.v[(z, y, nz)] = col
    rng = random.Random(74)
    for _ in range(140):                                                   # soil spill around the mouth
        x = 16 + int(abs(rng.gauss(0, 6)))
        y = int(c + rng.gauss(0, 5))
        if 0 <= y < PL_W and (x, y, 0) not in t.v:
            t.v[(x, y, 0)] = (62 + rng.randint(-8, 8), 44, 30)
    t.noise(4, 75)
    t.save("svplc", pivot_x=8)
    sprite_from(t, "SVPLC0")


# --------------------------------------------------------------------------
# Signs (SurvSign): flat nameplates, 2 units thick, back (y 0) against whatever
# they are fixed to; front (+y) faces the viewer. White 5x7 block letters (and an
# optional pictogram) on a navy panel in a brushed steel frame, with screw heads,
# a couple of bullet holes and a scorched corner.
#   a RECEPTION (front of the desk)   b ELEVATORS   c RESTROOMS   d MEN   e WOMEN
# --------------------------------------------------------------------------
FONT5x7 = {
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "man": ["..#..", ".....", ".###.", "#.#.#", "..#..", ".#.#.", ".#.#."],
    "woman": ["..#..", ".....", ".###.", "#.#.#", ".###.", "#####", ".#.#."],
}
SIGN_STEEL, SIGN_NAVY, SIGN_WHITE = (168, 172, 178), (28, 40, 70), (232, 234, 236)


def sign_model(glyphs, seed):
    W, D, H = len(glyphs) * 6 - 1 + 8, 2, 17
    m = Model(W, D, H)
    rng = random.Random(seed)
    y = D - 1                                                            # front face
    m.box(0, 0, 0, W - 1, y, H - 1, SIGN_STEEL)                           # frame / backing plate
    m.paint(0, y, H - 1, W - 1, y, H - 1, shade(SIGN_STEEL, 1.15))
    m.paint(0, y, 0, W - 1, y, 0, shade(SIGN_STEEL, 0.8))
    for sx in (1, W - 2):                                                 # screw heads
        for sz in (1, H - 2):
            m.paint(sx, y, sz, sx, y, sz, shade(SIGN_STEEL, 0.55))
    m.paint(2, y, 2, W - 3, y, H - 3, SIGN_NAVY)                          # face
    x0 = 4
    for g in glyphs:
        for r, row in enumerate(FONT5x7[g]):
            for c, bit in enumerate(row):
                if bit == "#":
                    m.paint(x0 + c, y, H - 5 - r, x0 + c, y, H - 5 - r, SIGN_WHITE)
        x0 += 6
    m.paint(2, y, 4, W - 3, y, 4, shade(SIGN_NAVY, 1.5))                  # thin rule under the text
    for _ in range(rng.randint(1, 2)):                                    # bullet holes
        hx, hz = rng.randint(4, W - 5), rng.randint(4, H - 4)
        m.paint(hx, y, hz, hx, y, hz, (16, 14, 12))
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            m.paint(hx + dx, y, hz + dz, hx + dx, y, hz + dz, (60, 60, 64))
    cx = W if rng.random() < 0.5 else 0                                   # scorched corner
    for (x, yy, z), c in list(m.v.items()):
        if (x - cx) ** 2 + z ** 2 < rng.randint(30, 80):
            m.v[(x, yy, z)] = shade(c, 0.35)
    m.noise(4, seed)
    return m


def signs():
    for frame, glyphs in (("a", list("RECEPTION")), ("b", list("ELEVATORS")), ("c", list("RESTROOMS")),
                          ("d", ["man"] + list("MEN")), ("e", ["woman"] + list("WOMEN"))):
        m = sign_model(glyphs, 66 + ord(frame))
        m.save("svrs" + frame, pivot_y=0)
        sprite_from(m, "SVRS" + frame.upper() + "0")


# --------------------------------------------------------------------------
# Elevator doors (SurvElevatorDoor), powered down: a 64x112 stainless frame with
# two closed leaves and a transom over them whose floor display and arrows are
# dark. Back (y 0) against the alcove's back wall. Behind the leaves, the shaft
# (black). a closed, b closed with a notice taped on, c leaves pried apart.
# --------------------------------------------------------------------------
EL_W, EL_D, EL_H = 64, 4, 112
EL_STEEL = (150, 155, 160)


def brushed(m, x0, x1, y, z0, z1, base, rng):
    for x in range(x0, x1 + 1):
        m.box(x, y[0], z0, x, y[1], z1, shade(base, 0.9 + 0.12 * rng.random()))


def elevator_door(kind, seed):
    m = Model(EL_W, EL_D, EL_H)
    rng = random.Random(seed)
    m.box(4, 0, 0, EL_W - 5, 0, 95, (10, 10, 12))                        # the shaft, dark
    gap = (24, 39) if kind == "pried" else None
    lx1, rx0 = (gap[0] - 1, gap[1] + 1) if gap else (31, 32)
    brushed(m, 4, lx1, (1, 2), 0, 95, EL_STEEL, rng)                      # leaves
    brushed(m, rx0, EL_W - 5, (1, 2), 0, 95, EL_STEEL, rng)
    m.paint(lx1, 2, 0, lx1, 2, 95, shade(EL_STEEL, 0.6))                  # leaf edges
    m.paint(rx0, 2, 0, rx0, 2, 95, shade(EL_STEEL, 0.6))
    for x0, x1 in ((0, 3), (EL_W - 4, EL_W - 1)):                         # jambs
        m.box(x0, 0, 0, x1, 3, EL_H - 1, shade(EL_STEEL, 0.8))
        m.paint(x0, 3, 0, x0, 3, EL_H - 1, shade(EL_STEEL, 1.1))
    m.box(4, 0, 96, EL_W - 5, 3, EL_H - 1, shade(EL_STEEL, 0.85))         # transom
    m.paint(4, 3, 96, EL_W - 5, 3, 96, shade(EL_STEEL, 0.55))
    m.paint(25, 3, 100, 38, 3, 108, (14, 14, 16))                          # floor display, dark
    m.paint(27, 3, 102, 28, 3, 106, (30, 26, 26))                          # unlit segments
    m.paint(31, 3, 102, 32, 3, 106, (30, 26, 26))
    for ax, up in ((18, True), (44, False)):                               # arrows, unlit
        for r in range(3):
            z = 102 + (r if not up else 2 - r) + 1
            m.paint(ax - r, 3, z, ax + r, 3, z, (64, 64, 62))
    m.box(4, 3, 0, EL_W - 5, 3, 0, (90, 90, 92))                           # sill
    if kind == "notice":                                                   # a sheet of paper taped on
        m.box(10, 3, 58, 22, 3, 74, (222, 218, 200))
        for z in range(62, 72, 2):
            m.paint(12, 3, z, 12 + (z * 5) % 9, 3, z, (70, 70, 80))
        m.paint(10, 3, 74, 11, 3, 74, (200, 190, 130))
        m.paint(21, 3, 74, 22, 3, 74, (200, 190, 130))
    if kind == "pried":
        for z in range(10, 90, 7):                                         # gouges where it was forced
            m.paint(gap[0] - 1, 2, z, gap[0] - 1, 2, z + 2, (80, 80, 84))
            m.paint(gap[1] + 1, 2, z + 3, gap[1] + 1, 2, z + 5, (80, 80, 84))
        for z in range(20, 60):                                            # a bloody hand smear
            if rng.random() < 0.7:
                m.paint(gap[1] + 2, 2, z, gap[1] + 2 + rng.randint(0, 3), 2, z, (96, 14, 12))
    for _ in range(rng.randint(2, 5)):                                     # bullet dents
        x, z = rng.randint(6, EL_W - 7), rng.randint(10, 90)
        m.paint(x, 2, z, x, 2, z, (40, 40, 44))
    m.noise(3, seed)
    return m


def elevator_panel():
    """SurvElevatorPanel: call buttons beside the doors, unlit. Back (y 0) on the wall."""
    m = Model(10, 2, 18)
    m.box(0, 0, 0, 9, 1, 17, shade(EL_STEEL, 0.9))
    m.paint(0, 1, 17, 9, 1, 17, shade(EL_STEEL, 1.1))
    for z in (11, 4):
        m.paint(3, 1, z, 6, 1, z + 3, (40, 40, 42))                       # button rings
        m.paint(4, 1, z + 1, 5, 1, z + 2, (70, 68, 64))                   # buttons, no light
    m.noise(3, 77)
    return m


def elevators():
    for frame, kind in (("a", "closed"), ("b", "notice"), ("c", "pried")):
        m = elevator_door(kind, 300 + ord(frame))
        m.save("svel" + frame, pivot_y=0)
        sprite_from(m, "SVEL" + frame.upper() + "0")
    m = elevator_panel()
    m.save("svepa", pivot_y=0)
    sprite_from(m, "SVEPA0")


# --------------------------------------------------------------------------
# Restrooms.
# Toilet stall (SurvToiletStall): 64 wide, 64 deep; back (y 0) at the wall, the
# front with its door faces the room. Side panels raised off the floor, front
# pilasters with chrome feet, a headrail. a door shut, b door swung in, c door
# torn off (hinge brackets left).
# --------------------------------------------------------------------------
ST_W, ST_D, ST_H = 64, 64, 72
ST_PANEL = (126, 138, 132)
CHROME = (186, 190, 194)
PORCELAIN = (222, 220, 210)


def toilet_stall(kind, seed):
    m = Model(ST_W, ST_D, ST_H)
    rng = random.Random(seed)
    f = ST_D - 1
    for x0 in (0, ST_W - 2):                                               # side panels
        m.box(x0, 1, 10, x0 + 1, f - 2, 69, ST_PANEL)
        m.box(x0, 0, 30, x0 + 1, 0, 34, CHROME)                            # wall bracket
    for x0, x1 in ((0, 11), (52, ST_W - 1)):                              # pilasters
        m.box(x0, f - 1, 4, x1, f, 69, shade(ST_PANEL, 1.05))
        m.box(x0, f - 1, 0, x1, f, 3, CHROME)                              # feet
    m.box(0, f - 1, 70, ST_W - 1, f, 71, CHROME)                           # headrail
    for z in (16, 60):                                                     # hinge brackets
        m.box(12, f - 2, z, 13, f, z + 3, CHROME)
    if kind == "shut":
        m.box(14, f - 1, 10, 51, f, 69, shade(ST_PANEL, 0.95))
        m.box(48, f, 40, 50, f, 41, CHROME)                                # latch
    elif kind == "open":                                                   # swung in on its hinge
        m.box(13, f - 39, 10, 14, f - 2, 69, shade(ST_PANEL, 0.95))
    for (x, y, z), c in list(m.v.items()):                                 # graffiti and grime
        if c == ST_PANEL and rng.random() < 0.01:
            m.v[(x, y, z)] = (40, 40, 46)
    for _ in range(rng.randint(2, 4)):
        x, z = rng.choice((rng.randint(0, 11), rng.randint(52, 63))), rng.randint(8, 66)
        m.paint(x, f, z, x, f, z, (30, 28, 26))                            # bullet holes
    m.noise(4, seed)
    return m


def toilet(searched, seed):
    """SurvToilet: back (tank) toward the wall, bowl toward +y. Searched: the tank
    lid is off (dropped on the seat) and the tank is open."""
    W, D, H = 18, 30, 32
    m = Model(W, D, H)
    cx = (W - 1) / 2
    for y in range(4, 26):                                                 # bowl
        t = (y - 4) / 21
        hw = 7.5 * (1 - (2 * t - 1) ** 6) ** 0.5 if y > 4 else 4
        for x in range(W):
            if abs(x - cx) <= hw:
                m.box(x, y, 12, x, y, 15, PORCELAIN)
    m.box(5, 9, 0, 12, 22, 11, shade(PORCELAIN, 0.95))                    # pedestal
    for y in range(7, 23):                                                 # the water inside
        for x in range(W):
            if (x - cx) ** 2 / 25 + (y - 15) ** 2 / 49 < 1:
                m.box(x, y, 13, x, y, 15, None)
                m.v[(x, y, 12)] = (120, 116, 82)
    for y in range(4, 26):                                                 # seat ring
        for x in range(W):
            if (x, y, 15) in m.v:
                m.v[(x, y, 16)] = (214, 212, 204)
    m.box(1, 0, 12, W - 2, 6, 30, PORCELAIN)                               # tank
    if searched:
        m.box(3, 1, 27, W - 4, 5, 30, None)                                # open top
        m.box(3, 1, 27, W - 4, 5, 27, (70, 78, 60))                        # stale water
        m.box(2, 8, 17, W - 3, 15, 18, shade(PORCELAIN, 0.97))             # lid dropped on the seat
    else:
        m.box(0, 0, 31, W - 1, 7, 31, shade(PORCELAIN, 1.02))              # lid
    m.box(W - 3, 7, 27, W - 2, 8, 27, CHROME)                              # flush handle
    for (x, y, z), c in list(m.v.items()):                                 # stains
        if c == PORCELAIN and random.Random(x * 97 + y * 13 + z).random() < 0.02:
            m.v[(x, y, z)] = (176, 160, 116)
    m.noise(4, seed)
    return m


def sink(cracked, seed):
    """SurvSink: pedestal basin, back (y 0) against the wall. Dry. b = basin cracked
    with a corner broken off."""
    W, D, H = 22, 18, 34
    m = Model(W, D, H)
    m.box(8, 3, 0, 13, 9, 24, PORCELAIN)                                   # pedestal
    m.box(1, 0, 25, W - 2, D - 1, 31, PORCELAIN)                           # basin
    m.box(4, 3, 27, W - 5, D - 4, 31, None)                                # bowl
    m.box(4, 3, 26, W - 5, D - 4, 26, shade(PORCELAIN, 0.75))
    m.box(10, 9, 26, 11, 10, 26, (40, 40, 40))                             # drain
    m.box(9, 0, 32, 12, 2, 33, CHROME)                                     # tap
    m.box(10, 3, 33, 11, 6, 33, CHROME)
    m.box(4, 1, 32, 5, 1, 33, CHROME)                                      # handles
    m.box(16, 1, 32, 17, 1, 33, CHROME)
    if cracked:
        for x in range(W):
            for y in range(D):
                if (x - W) ** 2 + (y - D) ** 2 < 40:
                    m.box(x, y, 25, x, y, 31, None)                        # broken corner
        for i in range(10):
            m.paint(12 + i // 2, D - 1, 25 + i % 7, 12 + i // 2, D - 1, 25 + i % 7, (90, 88, 84))
    m.noise(4, seed)
    return m


def mirror(kind, seed):
    """SurvMirror: 24x30 wall mirror, back (y 0) on the wall. a dusty, b cracked
    (spider web from a bullet), c mostly shattered (dark backing, shards left)."""
    import math
    W, D, H = 24, 2, 30
    m = Model(W, D, H)
    rng = random.Random(seed)
    m.box(0, 0, 0, W - 1, 1, H - 1, CHROME)                                # frame
    for x in range(1, W - 1):
        for z in range(1, H - 1):
            g = 0.85 + 0.25 * (((x + z) % 11) < 2) + 0.1 * rng.random()   # glass with streaks
            m.v[(x, 1, z)] = shade((132, 150, 160), g)
    if kind in ("cracked", "shattered"):
        hx, hz = rng.randint(8, 15), rng.randint(10, 20)
        for a in range(0, 360, 40 if kind == "cracked" else 25):
            r = math.radians(a + rng.randint(-8, 8))
            for d in range(1, 18):
                x, z = int(round(hx + d * math.cos(r))), int(round(hz + d * math.sin(r)))
                if 1 <= x < W - 1 and 1 <= z < H - 1:
                    m.v[(x, 1, z)] = (54, 58, 62)
        for x in range(1, W - 1):
            for z in range(1, H - 1):
                d = math.hypot(x - hx, z - hz)
                if d < 2.2 or (kind == "shattered" and d < 6 + 6 * rng.random()):
                    m.v[(x, 1, z)] = (26, 26, 28)                         # bare backing
    m.noise(2, seed)
    return m


def swing_door():
    """SurvSwingDoorLeaf: a restroom door leaf, 62 wide x 94 high. The hinge edge is
    x 0 (left, seen from the front) and the pivot sits on it, so turning the actor
    swings the door. Front (+y) = push side: steel push plate; back: pull handle.
    Kick plates both sides, hinge knuckles, a few bullet holes."""
    W, D, H = 62, 5, 94
    m = Model(W, D, H)
    rng = random.Random(440)
    wood = (118, 84, 54)
    for x in range(W):                                                     # veneer, vertical grain
        c = shade(wood, 0.9 + 0.12 * rng.random())
        m.box(x, 1, 0, x, 3, H - 1, c)
    m.paint(0, 1, 0, W - 1, 3, 0, shade(wood, 0.6))
    m.paint(W - 1, 1, 0, W - 1, 3, H - 1, shade(wood, 0.75))               # latch edge
    m.box(0, 0, 0, W - 1, 0, 9, CHROME)                                    # kick plates
    m.box(0, 4, 0, W - 1, 4, 9, CHROME)
    m.box(44, 4, 40, 50, 4, 60, CHROME)                                    # push plate (front)
    m.box(48, 0, 38, 49, 0, 58, CHROME)                                    # pull handle (back)
    for z in (10, 50, 84):                                                 # hinge knuckles
        m.box(0, 1, z, 1, 3, z + 5, shade(CHROME, 0.8))
    for _ in range(4):                                                     # bullet holes, through
        x, z = rng.randint(6, W - 7), rng.randint(14, 86)
        m.box(x, 1, z, x, 3, z, (24, 18, 12))
    for x in range(W):                                                     # grime near the floor
        for z in range(10, 22):
            for y in (1, 3):
                if (x, y, z) in m.v and rng.random() < 0.3:
                    m.v[(x, y, z)] = shade(m.v[(x, y, z)], 0.8)
    m.noise(3, 441)
    m.save("svsda", pivot_y=2.5, pivot_x=0.5)
    sprite_from(m, "SVSDA0")


def restroom_props():
    swing_door()
    for frame, kind in (("a", "shut"), ("b", "open"), ("c", "torn")):
        m = toilet_stall(kind, 400 + ord(frame))
        m.save("svst" + frame, pivot_y=0)
        sprite_from(m, "SVST" + frame.upper() + "0")
    for frame, searched in (("a", False), ("b", True)):
        m = toilet(searched, 410)
        m.save("svto" + frame)
        sprite_from(m, "SVTO" + frame.upper() + "0")
    for frame, cracked in (("a", False), ("b", True)):
        m = sink(cracked, 420)
        m.save("svsk" + frame)
        sprite_from(m, "SVSK" + frame.upper() + "0")
    for frame, kind in (("a", "dusty"), ("b", "cracked"), ("c", "shattered")):
        m = mirror(kind, 430 + ord(frame))
        m.save("svmr" + frame, pivot_y=0)
        sprite_from(m, "SVMR" + frame.upper() + "0")


def reception_props():
    signs()
    elevators()
    restroom_props()
    reception_counters()
    office_chairs()
    lobby_chairs()
    coffee_table()
    potted_plants()

def sprite_from(m, name, scale=1):
    """Fallback / editor sprite: the model seen from the front (orthographic),
    lit from above. Written to sprites/<name>.png with grAb offsets.
    scale = 2 halves it (every other voxel), for small icons."""
    import zlib
    w, h = m.w, m.h
    px = [[(0, 0, 0, 0)] * w for _ in range(h)]
    front = {}
    for (x, y, z), c in m.v.items():
        if (x, z) not in front or y > front[(x, z)][0]:
            front[(x, z)] = (y, c)
    for (x, z), (y, c) in front.items():
        f = 0.75 + 0.25 * (y / max(1, m.d - 1))
        if (x, y, z + 1) not in m.v:
            f *= 1.15
        px[h - 1 - z][x] = tuple(clamp(int(v * f)) for v in c) + (255,)
    if scale > 1:
        px = [row[::scale] for row in px[scale - 1::scale]]
        w, h = len(px[0]), len(px)
    raw = b"".join(b"\0" + bytes(v for p in row for v in p) for row in px)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
           + chunk(b"grAb", struct.pack(">ii", w // 2, h)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    with open(os.path.join(ROOT, "sprites", name + ".png"), "wb") as f:
        f.write(png)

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
    trash_cans()
    wall_pipes()
    crafting_tables()
    reception_props()


if __name__ == "__main__":
    main()
