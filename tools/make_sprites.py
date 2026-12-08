"""Generate the mod's placeholder sprites as PNGs (with grAb offsets).

Run from anywhere:  python tools/make_sprites.py
Writes into <mod>/sprites/. Pure standard library, no PIL needed.
These are programmer art meant to be replaced later.
"""
import math
import os
import random
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "sprites")


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [[(0, 0, 0, 0)] * w for _ in range(h)]

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            if len(c) == 3:
                c = (*c, 255)
            self.px[y][x] = c

    def get(self, x, y):
        return self.px[y][x]

    def rect(self, x0, y0, x1, y1, c):
        """Filled rectangle, inclusive corners."""
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.set(x, y, c)

    def frame(self, x0, y0, x1, y1, c):
        for x in range(x0, x1 + 1):
            self.set(x, y0, c)
            self.set(x, y1, c)
        for y in range(y0, y1 + 1):
            self.set(x0, y, c)
            self.set(x1, y, c)

    def line(self, x0, y0, x1, y1, c, thick=1):
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(n + 1):
            x = round(x0 + (x1 - x0) * i / n)
            y = round(y0 + (y1 - y0) * i / n)
            for dx in range(thick):
                self.set(x + dx, y, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            for x in range(int(cx - rx), int(cx + rx) + 1):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0:
                    self.set(x, y, c)

    def noise(self, amount, seed):
        """Darken/lighten opaque pixels a little so flat colours look worn."""
        rng = random.Random(seed)
        for y in range(self.h):
            for x in range(self.w):
                r, g, b, a = self.px[y][x]
                if a:
                    d = rng.randint(-amount, amount)
                    self.px[y][x] = (clamp(r + d), clamp(g + d), clamp(b + d), a)

    def outline(self, c=(16, 12, 8)):
        """1px dark outline around the opaque shape (reads better in-game)."""
        add = []
        for y in range(self.h):
            for x in range(self.w):
                if self.px[y][x][3]:
                    continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < self.w and 0 <= ny < self.h and self.px[ny][nx][3] == 255:
                        add.append((x, y))
                        break
        for x, y in add:
            self.set(x, y, c)

    def save(self, name, xoff=None, yoff=None):
        xoff = self.w // 2 if xoff is None else xoff
        yoff = self.h if yoff is None else yoff
        raw = b"".join(b"\0" + bytes(v for p in row for v in p) for row in self.px)

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 6, 0, 0, 0))
               + chunk(b"grAb", struct.pack(">ii", xoff, yoff))
               + chunk(b"IDAT", zlib.compress(raw, 9))
               + chunk(b"IEND", b""))
        with open(os.path.join(OUT, name + ".png"), "wb") as f:
            f.write(png)


def clamp(v):
    return max(0, min(255, v))


def shade(c, f):
    return tuple(clamp(int(v * f)) for v in c[:3])


# --------------------------------------------------------------------------
# Containers
# --------------------------------------------------------------------------
WOOD = (132, 92, 52)
WOOD_DARK = (84, 56, 30)
WOOD_LIGHT = (168, 124, 76)


def crate(opened):
    c = Canvas(40, 40)
    top = 8  # rows 0..7 are room for the open lid
    # top face (lighter), drawn as a band
    c.rect(1, top, 38, top + 5, WOOD_LIGHT)
    # front face
    c.rect(1, top + 6, 38, 39, WOOD)
    for y in range(top + 11, 39, 6):  # plank seams
        c.line(2, y, 37, y, WOOD_DARK)
    c.frame(1, top + 6, 38, 39, WOOD_DARK)
    c.frame(2, top + 7, 37, 38, WOOD_DARK)
    c.line(3, 38, 36, top + 8, WOOD_DARK, 2)  # diagonal brace
    for x, y in ((4, top + 9), (35, top + 9), (4, 36), (35, 36)):  # nails
        c.set(x, y, (200, 200, 190))
    if opened:
        c.rect(3, top + 1, 36, top + 5, (28, 18, 10))       # dark inside
        c.rect(3, top + 4, 12, top + 5, (110, 110, 105))    # a scrap of something
        # lid propped up behind the box
        for i in range(8):
            c.line(4, top - i, 35, top - i, WOOD_LIGHT if i % 3 else WOOD_DARK)
    else:
        c.line(1, top + 2, 38, top + 2, WOOD_DARK)
    c.noise(10, 1 if opened else 2)
    c.outline()
    c.save("SVCRB0" if opened else "SVCRA0")


def locker(opened):
    c = Canvas(28, 60)
    body = (86, 98, 74)       # olive drab
    dark = shade(body, 0.6)
    light = shade(body, 1.25)
    c.rect(1, 0, 26, 59, body)
    c.frame(1, 0, 26, 59, dark)
    c.line(2, 1, 25, 1, light)
    if opened:
        c.rect(3, 3, 24, 56, (24, 24, 22))          # interior
        c.line(3, 18, 24, 18, (60, 60, 56))         # shelf
        c.line(3, 36, 24, 36, (60, 60, 56))
        c.rect(5, 12, 9, 17, (150, 140, 110))       # a forgotten box on the shelf
        # door swung open toward the viewer (thin slab on the left)
        c.rect(0, 2, 3, 57, light)
        c.line(0, 2, 0, 57, dark)
    else:
        c.rect(3, 3, 24, 56, body)
        c.frame(3, 3, 24, 56, dark)
        for y in (7, 10, 13, 48, 51):               # vents
            c.line(7, y, 20, y, dark)
        c.rect(20, 26, 22, 33, (170, 170, 160))     # handle
        c.rect(9, 20, 18, 24, (190, 180, 140))      # name tag
    c.noise(8, 3 if opened else 4)
    c.outline()
    c.save("SVLKB0" if opened else "SVLKA0")


def desk(searched):
    c = Canvas(60, 36)
    metal = (104, 112, 100)          # grey-green office steel
    dark, light = shade(metal, 0.6), shade(metal, 1.25)
    c.rect(0, 4, 59, 8, (120, 92, 60))         # wood-look top
    c.line(0, 4, 59, 4, (156, 122, 82))
    c.rect(2, 9, 22, 35, metal)                # drawer pedestal
    c.frame(2, 9, 22, 35, dark)
    c.rect(50, 9, 57, 35, metal)               # right panel
    c.frame(50, 9, 57, 35, dark)
    c.rect(23, 9, 49, 13, metal)               # pencil drawer
    c.frame(23, 9, 49, 13, dark)
    c.rect(23, 14, 49, 35, (20, 20, 22))       # kneehole shadow
    for i, y in enumerate((10, 19, 28)):       # three drawers
        c.frame(3, y, 21, y + 7, dark)
        c.rect(10, y + 3, 14, y + 4, (190, 190, 180))   # handle
    c.rect(34, 11, 38, 11, (190, 190, 180))
    c.line(3, 10, 21, 10, light)
    # papers and a mug on the desk top
    c.rect(28, 1, 38, 3, (225, 222, 210)); c.line(29, 2, 37, 2, (150, 150, 150))
    c.rect(44, 0, 47, 3, (170, 50, 40))
    if searched:                               # middle drawer pulled out, empty
        c.rect(1, 18, 25, 27, light)
        c.rect(3, 19, 23, 22, (24, 22, 20))
        c.frame(1, 18, 25, 27, dark)
        c.rect(10, 24, 14, 25, (190, 190, 180))
        c.rect(26, 1, 40, 3, (0, 0, 0, 0))     # papers taken
        c.set(30, 3, (225, 222, 210)); c.set(35, 3, (225, 222, 210))
    c.noise(7, 20 if searched else 21)
    c.outline()
    c.save("SVDKB0" if searched else "SVDKA0")


def computer(searched):
    c = Canvas(34, 52)
    beige, beige_d = (196, 186, 160), (140, 132, 110)
    steel = (70, 72, 78)
    # cart: top shelf, legs, bottom shelf
    c.rect(1, 30, 32, 32, steel)
    c.rect(2, 33, 4, 51, steel); c.rect(29, 33, 31, 51, steel)
    c.rect(2, 48, 31, 49, steel)
    # CRT monitor
    c.rect(5, 2, 28, 23, beige)
    c.frame(5, 2, 28, 23, beige_d)
    c.rect(11, 24, 22, 26, beige_d)            # stand
    c.rect(4, 27, 29, 29, beige)               # keyboard
    for x in range(6, 28, 3):
        c.set(x, 28, beige_d)
    # tower on the bottom shelf
    c.rect(18, 35, 28, 47, beige)
    c.frame(18, 35, 28, 47, beige_d)
    if searched:
        c.rect(8, 5, 25, 19, (18, 20, 18))     # dead screen
        c.line(12, 7, 17, 15, (60, 64, 60))    # crack
        c.line(17, 15, 21, 12, (60, 64, 60))
        c.rect(19, 36, 27, 46, (30, 70, 40))   # side panel off: circuit board
        c.line(20, 38, 26, 38, (200, 170, 60))
        c.line(20, 42, 24, 42, (200, 170, 60))
        c.rect(21, 44, 23, 45, (24, 24, 24))   # empty slot
        c.line(28, 40, 31, 46, (190, 40, 40))  # cut wire hanging out
    else:
        c.rect(8, 5, 25, 19, (16, 60, 24))     # glowing green screen
        for i, y in enumerate((7, 9, 11, 13)):
            c.line(9, y, 9 + (14, 10, 15, 6)[i], y, (110, 240, 120))
        c.set(10, 16, (180, 255, 180)); c.set(11, 16, (180, 255, 180))   # cursor
        c.rect(20, 37, 26, 38, beige_d)        # drive bays
        c.rect(20, 40, 26, 41, beige_d)
        c.set(21, 45, (60, 220, 80))           # power LED
    c.noise(5, 22 if searched else 23)
    c.outline()
    c.save("SVPCB0" if searched else "SVPCA0")


def blast_door():
    """Fallback / editor preview for SurvBlastDoor (drawn as a voxel in game)."""
    c = Canvas(128, 128)
    c.rect(0, 0, 127, 127, (118, 122, 128))
    c.rect(63, 0, 64, 127, (30, 30, 32))
    for x in range(0, 128):
        for y in range(108, 124):
            c.set(x, y, (200, 170, 40) if ((x + y) // 8) % 2 == 0 else (30, 30, 30))
    c.noise(6, 70)
    c.save("SVDOA0", 64, 128)


def water_tank(full):
    c = Canvas(36, 48)
    metal = (92, 104, 116)
    dark = shade(metal, 0.6)
    light = shade(metal, 1.3)
    c.rect(3, 4, 32, 47, metal)
    for x in range(3, 33):  # cylindrical shading
        f = 0.7 + 0.6 * (1 - abs((x - 14) / 18.0))
        for y in range(4, 48):
            c.set(x, y, shade(metal, f))
    c.ellipse(17.5, 4, 15, 3, light)
    c.ellipse(17.5, 4, 11, 2, dark)
    for y in (12, 30, 44):  # bands
        c.line(3, y, 32, y, dark)
    # sight glass
    c.rect(24, 15, 27, 40, (20, 24, 28))
    level = 17 if full else 37
    c.rect(25, level, 26, 39, (60, 120, 200))
    # tap
    c.rect(8, 36, 14, 38, (150, 150, 150))
    c.rect(8, 39, 9, 41, (150, 150, 150))
    c.noise(6, 5 if full else 6)
    c.outline()
    c.save("SVWTA0" if full else "SVWTB0")


def barricade():
    c = Canvas(64, 40)
    for i, y in enumerate((6, 15, 24)):  # planks
        col = WOOD if i % 2 else WOOD_LIGHT
        c.rect(2, y, 61, y + 7, col)
        c.line(2, y + 7, 61, y + 7, WOOD_DARK)
    for x in (6, 55):  # posts
        c.rect(x, 0, x + 4, 39, WOOD_DARK)
    c.rect(20, 10, 42, 30, (110, 112, 118))  # scrap metal plate
    c.frame(20, 10, 42, 30, (70, 70, 76))
    for x, y in ((22, 12), (40, 12), (22, 28), (40, 28)):
        c.set(x, y, (200, 200, 200))
    c.rect(36, 18, 41, 23, (130, 70, 40))  # rust
    c.noise(10, 7)
    c.outline()
    c.save("SVBRA0")


# --------------------------------------------------------------------------
# Small pickups (also used as HUD icons)
# --------------------------------------------------------------------------
def scrap():
    c = Canvas(20, 12)
    c.rect(1, 6, 9, 11, (120, 122, 128))
    c.line(5, 2, 16, 9, (150, 150, 156), 2)
    c.rect(10, 7, 18, 11, (100, 96, 92))
    c.rect(13, 8, 16, 9, (140, 80, 40))
    c.noise(12, 8)
    c.outline()
    c.save("SVSCA0")


def cloth():
    c = Canvas(18, 10)
    base = (176, 160, 124)
    c.rect(1, 2, 16, 9, base)
    for y in (4, 7):
        c.line(1, y, 16, y, shade(base, 0.75))
    c.line(1, 2, 16, 2, shade(base, 1.15))
    c.noise(8, 9)
    c.outline()
    c.save("SVCLA0")


def chemicals():
    c = Canvas(12, 18)
    c.rect(2, 4, 9, 17, (70, 150, 60))             # jug
    c.rect(4, 1, 7, 3, (40, 40, 40))               # cap
    c.rect(3, 8, 8, 13, (230, 210, 60))            # hazard label
    c.set(5, 10, (20, 20, 20)); c.set(6, 10, (20, 20, 20)); c.set(5, 11, (20, 20, 20))
    c.line(2, 5, 2, 16, (110, 190, 100))
    c.noise(6, 10)
    c.outline()
    c.save("SVCHA0")


def bottle(name, liquid):
    c = Canvas(10, 20)
    glass = (180, 200, 210)
    c.rect(1, 6, 8, 19, glass)
    c.rect(3, 2, 6, 5, glass)
    c.rect(3, 0, 6, 1, (200, 60, 50) if name == "SVCWA0" else (90, 90, 90))  # cap
    c.rect(2, 9, 7, 18, liquid)
    c.line(2, 7, 2, 17, (240, 250, 255))  # highlight
    c.noise(4, sum(map(ord, name)))
    c.outline()
    c.save(name)


def canned_food():
    c = Canvas(12, 14)
    metal = (170, 170, 175)
    c.rect(1, 1, 10, 13, metal)
    c.rect(1, 4, 10, 10, (170, 50, 40))   # label
    c.line(1, 6, 10, 6, (230, 200, 120))
    c.line(1, 1, 10, 1, shade(metal, 1.2))
    c.line(1, 13, 10, 13, shade(metal, 0.7))
    c.noise(6, 11)
    c.outline()
    c.save("SVFDA0")


def bandage():
    c = Canvas(14, 10)
    c.rect(1, 1, 12, 9, (230, 226, 214))
    c.ellipse(4, 5, 3, 4, (210, 205, 192))
    c.ellipse(4, 5, 1, 1.5, (160, 150, 130))
    c.line(7, 2, 12, 2, (200, 195, 180))
    c.noise(5, 12)
    c.outline()
    c.save("SVBDA0")


def medkit():
    c = Canvas(20, 14)
    c.rect(1, 2, 18, 13, (220, 220, 210))
    c.rect(7, 0, 12, 2, (120, 120, 120))  # handle
    c.rect(8, 4, 11, 11, (40, 140, 60))   # green cross (not the Doom red one)
    c.rect(5, 6, 14, 9, (40, 140, 60))
    c.noise(5, 13)
    c.outline()
    c.save("SVMKA0")


def barricade_kit():
    c = Canvas(24, 12)
    for i, y in enumerate((2, 5, 8)):
        c.rect(1, y, 22, y + 2, WOOD_LIGHT if i % 2 else WOOD)
    c.rect(6, 1, 8, 11, (90, 90, 96))   # straps
    c.rect(15, 1, 17, 11, (90, 90, 96))
    c.noise(8, 14)
    c.outline()
    c.save("SVBKA0")


def wiring():
    c = Canvas(18, 14)
    copper = (200, 110, 50)
    red, blue = (190, 40, 40), (50, 80, 190)
    c.ellipse(9, 7, 7, 6, red)            # coil of red wire
    c.ellipse(9, 7, 4, 3, (0, 0, 0, 0))
    for i in range(0, 14, 3):
        c.line(2 + i // 2, 2, 2 + i // 2, 12, shade(red, 0.75))
    c.ellipse(9, 7, 4, 3, (0, 0, 0, 0))
    c.line(9, 7, 17, 3, blue, 1)          # loose blue lead
    c.set(17, 2, copper); c.set(16, 2, copper)
    c.noise(6, 15)
    c.outline()
    c.save("SVWRA0")


def switch_part():
    c = Canvas(16, 18)
    c.rect(1, 6, 14, 17, (90, 92, 100))   # housing
    c.frame(1, 6, 14, 17, (60, 60, 66))
    c.rect(6, 1, 9, 9, (200, 40, 30))      # lever
    c.rect(4, 9, 11, 11, (40, 40, 44))
    c.rect(3, 13, 5, 15, (60, 200, 70))    # status light
    c.line(10, 14, 13, 14, (200, 110, 50)) # copper contacts
    c.line(10, 16, 13, 16, (200, 110, 50))
    c.noise(6, 16)
    c.outline()
    c.save("SVSPA0")


def exit_console(frame):
    """A: broken, B: repaired (light off), C: repaired (red light on), D: thrown (green)."""
    c = Canvas(32, 52)
    body, dark = (96, 100, 108), (58, 60, 66)
    c.rect(4, 22, 27, 51, body)            # pedestal
    c.frame(4, 22, 27, 51, dark)
    c.rect(8, 30, 23, 46, shade(body, 0.85))
    c.line(8, 38, 23, 38, dark)
    c.rect(2, 4, 29, 22, (80, 84, 92))     # head panel
    c.frame(2, 4, 29, 22, dark)
    c.rect(6, 8, 25, 18, (30, 32, 36))     # switch plate
    c.rect(6, 0, 25, 3, (180, 160, 40))    # hazard strip with black stripes
    for x in range(6, 26, 4):
        c.line(x, 0, x + 2, 3, (30, 30, 30))
    if frame == "A":
        c.rect(14, 9, 17, 17, (24, 24, 26))      # empty socket
        c.line(15, 13, 11, 20, (190, 40, 40))    # hanging wires
        c.line(16, 13, 20, 21, (50, 80, 190))
        c.line(17, 14, 22, 19, (200, 110, 50))
        c.rect(23, 9, 24, 10, (60, 20, 20))      # dead light
        for x, y in ((8, 10), (9, 16), (21, 15)):
            c.set(x, y, (60, 50, 40))            # scorch
    else:
        lever_up = frame != "D"
        c.rect(13, 12, 18, 15, (60, 60, 64))     # lever base
        if lever_up:
            c.rect(14, 6, 17, 12, (200, 40, 30))
        else:
            c.rect(14, 15, 17, 21, (200, 40, 30))
        light = {"B": (90, 20, 20), "C": (255, 40, 30), "D": (60, 255, 80)}[frame]
        c.rect(22, 9, 24, 11, light)
    c.rect(10, 24, 21, 27, (40, 40, 44))         # "EXIT" label plate
    for x in (11, 13, 16, 19):
        c.line(x, 25, x, 26, (220, 60, 50))
    c.noise(6, 17)
    c.outline()
    c.save("SVXS" + frame + "0")


def smoke():
    """SVSMA0: a soft grey puff with a translucent edge (smoke stack particles)."""
    rng = random.Random(77)
    c = Canvas(64, 64)
    blobs = [(32 + rng.uniform(-10, 10), 32 + rng.uniform(-10, 10), rng.uniform(10, 18)) for _ in range(7)]
    for y in range(64):
        for x in range(64):
            d = 0.0
            for bx, by, r in blobs:
                q = 1 - ((x - bx) ** 2 + (y - by) ** 2) / (r * r)
                if q > 0:
                    d += q
            edge = 1 - min(1, ((x - 32) ** 2 + (y - 32) ** 2) / (31 * 31))
            a = min(1.0, d) * edge
            if a > 0.02:
                v = int(clamp(118 + 40 * min(1.0, d - 0.3) + rng.randint(-8, 8)))
                c.set(x, y, (v, v, int(clamp(v - 4)), int(255 * a)))
    c.save("SVSMA0", 32, 32)


def flame():
    """SVFLA0: a soft flame tongue, white-yellow core to orange edge, alpha falloff
    (burning-vehicle fire particles, drawn additive)."""
    import math
    c = Canvas(32, 48)
    for y in range(48):
        t = y / 47                                  # 0 top (tip) .. 1 bottom
        half = 14 * math.sin(math.pi * min(1.0, 0.15 + 0.85 * t)) ** 0.8 * (0.35 + 0.65 * t)
        for x in range(32):
            if half <= 0:
                continue
            u = abs(x - 15.5) / half
            if u >= 1:
                continue
            core = (1 - u) * (0.4 + 0.6 * t)
            a = (1 - u * u) * min(1.0, 1.6 * t + 0.1)
            r = 255
            g = int(clamp(90 + 165 * core))
            b = int(clamp(20 + 150 * core * core))
            c.set(x, y, (r, g, b, int(255 * clamp(a * 255) / 255)))
    c.save("SVFLA0", 16, 24)


# --------------------------------------------------------------------------
# Wrench (weapon): first-person frames SVWNA0-D0 and the pickup SVWPA0.
# Drawn with a tiny shaded renderer (signed distances + lighting), not flat
# colours: a forged combination wrench and a shaded hand in a sleeve.
# Local space: the grip axis is x = 0, y runs up the wrench, z towards the viewer.
# --------------------------------------------------------------------------
STEEL = (176, 180, 186)
STEEL_DARK = (52, 54, 58)
SKIN = (212, 160, 128)
SKIN_SHADOW = (118, 70, 54)
NAIL = (230, 196, 182)
CLOTH = (86, 90, 64)


def v_norm(x, y, z):
    l = math.sqrt(x * x + y * y + z * z) or 1.0
    return x / l, y / l, z / l


def hnoise(n):
    n = (n * 374761393) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFF) / 255.0


JAW = math.radians(15)


def wrench_sd(x, y):
    """Signed distance (positive inside) of a combination wrench: open end up top
    (angled 15 deg), ring end at the bottom, tapered shaft between."""
    w = 6.6 - y / 108 * 1.4
    shaft = min(w - abs(x), y + 6, 110 - y)
    hw = 7 + (y - 98) / 14 * 8
    neck = min(hw - abs(x), y - 98, 114 - y)
    hx, hy = x, y - 121
    head = 19.5 - math.hypot(hx, hy)
    a = hx * math.sin(JAW) + hy * math.cos(JAW)
    b = hx * math.cos(JAW) - hy * math.sin(JAW)
    slot = max(min(7.6 - abs(b), a + 1), 7.6 - math.hypot(a + 1, b))
    top = min(max(head, neck), -slot)
    d = math.hypot(x, y + 18)
    ring = min(12.5 - d, d - 7)
    return max(shaft, top, ring)


def shade_wrench(x, y, L):
    sd = wrench_sd(x, y)
    if sd < 0:
        return None
    BEV = 2.2
    if sd < BEV:                                     # machined bevel round the edges
        gx = wrench_sd(x + 0.4, y) - wrench_sd(x - 0.4, y)
        gy = wrench_sd(x, y + 0.4) - wrench_sd(x, y - 0.4)
        k = 1 - sd / BEV
        n = v_norm(-gx * k, -gy * k, max(0.05, 1 - k * k))
    else:
        n = v_norm(x * 0.02, 0, 1)
    base = STEEL
    if 48 < y < 96 and abs(x) < 3.4:                 # recessed channel down the shaft
        base = shade(STEEL, 0.78)
        if x < -2.6:
            n = v_norm(0.6, 0, 0.8)
        elif x > 2.6:
            n = v_norm(-0.6, 0, 0.8)
    streak = (hnoise(int(x * 3) + 7) - 0.5) * 0.07 + (hnoise(int(y * 0.5) * 31) - 0.5) * 0.03
    diff = max(0.0, n[0] * L[0] + n[1] * L[1] + n[2] * L[2])
    rz = 2 * diff * n[2] - L[2]                      # reflection . view (0, 0, 1)
    spec = max(0.0, rz) ** 22
    f = 0.32 + 0.68 * diff + streak
    return tuple(STEEL_DARK[i] + (base[i] - STEEL_DARK[i]) * f + 255 * 0.5 * spec for i in range(3))


def capsule(px, py, ax, ay, bx, by, r):
    """Distance info for a capsule: (signed distance, outward x, y, along t)."""
    vx, vy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy)))
    dx, dy = px - (ax + vx * t), py - (ay + vy * t)
    d = math.hypot(dx, dy)
    return d - r, (dx / d if d else 0), (dy / d if d else 0), t, d / r


# hand parts, back to front: (name, a, b, radius, colour)
HAND = [
    ("sleeve", (24, -130), (17, -36), 21, CLOTH),
    ("wrist", (18, -44), (11, -4), 14, SKIN),
    ("back", (11, -4), (9, 30), 15, SKIN),
    ("knuckle", (21, 2), (22, 26), 5.4, SKIN),
    ("finger", (16, 1), (-8, 3), 4.4, SKIN),         # little finger
    ("finger", (16, 11), (-8.5, 13), 5.0, SKIN),
    ("finger", (16, 21), (-9, 23), 5.3, SKIN),
    ("finger", (16, 31), (-9, 33), 5.2, SKIN),       # index
    ("thumb", (19, 28), (1, 42), 5.8, SKIN),
    ("tip", (1, 42), (-5.5, 47), 5.0, SKIN),
]


def shade_hand(x, y, L):
    hits = [capsule(x, y, a[0], a[1], b[0], b[1], r) for (_, a, b, r, _) in HAND]
    top = None
    for k in range(len(HAND) - 1, -1, -1):
        if hits[k][0] <= 0:
            top = k
            break
    if top is None:
        return None, min(h[0] for h in hits)
    name, _, _, r, col = HAND[top]
    _, ox, oy, t, q = hits[top]
    q = min(1.0, q)
    n = v_norm(ox * q, oy * q, math.sqrt(1 - q * q) + 0.05)
    diff = max(0.0, n[0] * L[0] + n[1] * L[1] + n[2] * L[2])
    if name == "sleeve":
        fold = math.sin((y + x * 0.5) / 4.5) * 0.07 + (hnoise(int(x) * 13 + int(y) * 7) - 0.5) * 0.05
        c = tuple(col[i] * (0.38 + 0.62 * diff + fold) for i in range(3))
    else:
        c = mix_c(SKIN_SHADOW, col, min(1.0, 0.2 + 0.85 * diff))
        rz = 2 * diff * n[2] - L[2]
        c = tuple(c[i] + 255 * 0.12 * max(0.0, rz) ** 10 for i in range(3))
        if name == "finger" and abs(x - 4) < 0.9:                     # middle joint crease
            c = shade(c, 0.82)
        if name == "tip" and t > 0.3 and abs(x * math.cos(0.8) - (y - 44) * math.sin(0.8) + 1) < 3.4 \
                and hits[top][0] < -1.2:                               # thumbnail
            c = mix_c(c, NAIL, 0.75)
        c = tuple(c[i] * (0.97 + (hnoise(int(x * 2) * 17 + int(y * 2) * 3) - 0.5) * 0.04) for i in range(3))
    # contact shadow from parts drawn in front of this one
    for k in range(top + 1, len(HAND)):
        if -2.4 < hits[k][0] <= 0.6:
            c = shade(c, 0.62 + 0.38 * max(0.0, -hits[k][0]) / 2.4)
            break
    return c, 0


def mix_c(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def wrench_frame(name, w, h, grip, angle, draw_hand=True, scale=1.0, ss=3):
    """Render the wrench rotated by angle (deg, 0 = straight up, + = leaning right)
    with its grip at canvas point grip. ss x ss supersampled, soft edges."""
    c = Canvas(w, h)
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)
    Ls = v_norm(-0.5, 0.6, 0.75)                     # light: upper left, in front
    L = (Ls[0] * ca - Ls[1] * sa, Ls[0] * sa + Ls[1] * ca, Ls[2])
    offs = [(k + 0.5) / ss for k in range(ss)]
    for py in range(h):
        for px in range(w):
            dx0, dy0 = px + 0.5 - grip[0], grip[1] - (py + 0.5)
            lx0 = (dx0 * ca - dy0 * sa) / scale
            ly0 = (dx0 * sa + dy0 * ca) / scale
            if abs(lx0) > 50 or ly0 < -140 or ly0 > 150:
                continue
            acc, cols = 0, [0.0, 0.0, 0.0]
            for sy in offs:
                for sx in offs:
                    dx, dy = px + sx - grip[0], grip[1] - (py + sy)
                    lx = (dx * ca - dy * sa) / scale
                    ly = (dx * sa + dy * ca) / scale
                    col, near = (shade_hand(lx, ly, L) if draw_hand else (None, 99))
                    if col is None:
                        col = shade_wrench(lx, ly, L)
                        if col is not None and draw_hand and near < 2.4:
                            col = shade(col, 0.55 + 0.45 * near / 2.4)  # the hand's shadow on the steel
                    if col is not None:
                        acc += 1
                        for k in range(3):
                            cols[k] += col[k]
            if acc:
                c.set(px, py, (int(clamp(cols[0] / acc)), int(clamp(cols[1] / acc)),
                               int(clamp(cols[2] / acc)), int(255 * acc / (ss * ss))))
    return c


def wrench():
    W, H = 260, 190
    # (frame, grip point on the canvas, angle): idle, wind-up, mid swing, follow-through.
    # The canvas sits at the bottom right of the 320x200 screen (offsets below).
    frames = [("A", (180, 202), -20), ("B", (192, 190), 12), ("C", (135, 196), -60), ("D", (100, 182), -84)]
    for f, grip, ang in frames:
        c = wrench_frame("SVWN" + f, W, H, grip, ang, scale=1.35)
        # weapon offsets: left edge at screen x 60, top at screen y 10 (at WEAPONTOP 32)
        c.save("SVWN%s0" % f, -(320 - W), -(200 - H - 32))
    # pickup: the bare wrench lying at an angle, small
    c = wrench_frame("SVWPA0", 40, 26, (8, 18), 64, draw_hand=False, scale=0.22)
    c.save("SVWPA0")



def planks():
    """Wood Planks pickup: three short boards stacked."""
    c = Canvas(22, 13)
    for i, (y, x0, x1) in enumerate(((8, 0, 19), (4, 2, 21), (0, 1, 18))):
        base = shade((150, 104, 60), 0.9 + 0.08 * i)
        c.rect(x0, y, x1, y + 4, base)
        c.line(x0, y, x1, y, shade(base, 1.18))                   # lit top edge
        c.line(x0, y + 4, x1, y + 4, shade(base, 0.62))           # shadowed bottom edge
        for gx in range(x0 + 3, x1 - 1, 5):                       # grain
            c.line(gx, y + 2, gx + 2, y + 2, shade(base, 0.8))
        c.set(x0 + 1, y + 2, (190, 190, 180))                     # nail heads
        c.set(x1 - 1, y + 2, (190, 190, 180))
    c.noise(8, 21)
    c.outline()
    c.save("SVWDA0")

def main():
    os.makedirs(OUT, exist_ok=True)
    crate(False); crate(True)
    locker(False); locker(True)
    water_tank(True); water_tank(False)
    desk(False); desk(True)
    computer(False); computer(True)
    blast_door()
    barricade()
    scrap(); cloth(); chemicals()
    bottle("SVDWA0", (110, 96, 60))    # dirty water
    bottle("SVCWA0", (90, 150, 220))   # clean water
    canned_food(); bandage(); medkit(); barricade_kit()
    wiring(); switch_part(); planks()
    smoke()
    flame()
    wrench()
    for f in "ABCD":
        exit_console(f)
    print("sprites written to", OUT)


if __name__ == "__main__":
    main()
