"""Generate the mod's placeholder sprites as PNGs (with grAb offsets).

Run from anywhere:  python tools/make/make_sprites.py
Writes into <mod>/sprites/<object>/ (folder per sprite prefix: tools/sprite_dirs.py). Pure standard library, no PIL needed.
These are programmer art meant to be replaced later.
"""
import math
import os
import random
import struct
import zlib

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
from sprite_dirs import sprite_path

ROOT = toolpaths.ROOT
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
        with open(sprite_path(name), "wb") as f:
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
    """Fallback / editor preview for SurvBlastDoor (drawn as a 3D model in game)."""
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
# Exit switch console (the item pickups are 3D models only: meshes/, tools/make/make_models.py)
# --------------------------------------------------------------------------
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


def main():
    crate(False); crate(True)
    locker(False); locker(True)
    water_tank(True); water_tank(False)
    desk(False); desk(True)
    computer(False); computer(True)
    blast_door()
    barricade()
    smoke()
    flame()
    for f in "ABCD":
        exit_console(f)
    print("sprites written to", OUT)


if __name__ == "__main__":
    main()
