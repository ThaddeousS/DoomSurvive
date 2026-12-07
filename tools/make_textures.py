"""Generate the mod's wall textures as PNGs into <mod>/textures/.

Run from anywhere:  python tools/make_textures.py
Pure standard library. PNGs in textures/ are usable as wall textures by file
name (max 8 characters). Programmer art, meant to be replaced later.

Facility facade (MAP01): solid concrete; windows only on some sections.
  SVCONP1  128x64 plain concrete (no windows), same tone/seams as SVCONC1.
  SVCONP2  256x64 plain weathered concrete, same tone/seams as SVCONC2.
  SVCONC1  128x64: one window per tile -> a window every 128 units across and
           every 64 units up (one storey). Tier heights are multiples of 64, so
           the rows line up on every tier.
  SVCONC2  256x64, weathered darker concrete, two bays, one window smashed.
  SVCONC3  64x64 tower concrete: vertical ribs and narrow slit windows (above the door).
  SVCONP3  the same ribbed tower concrete without windows.
  SVSTACK  128x128 smoke stack: weathered concrete, steel bands, soot running down.
  SVSOOT   64x64 black soot (the inside of a stack, used as a flat).
"""
import os
import random
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "textures")


def clamp(v):
    return max(0, min(255, int(v)))


class Tex:
    def __init__(self, w, h, base):
        self.w, self.h = w, h
        self.px = [[base] * w for _ in range(h)]

    def set(self, x, y, c):
        self.px[y % self.h][x % self.w] = tuple(clamp(v) for v in c)

    def get(self, x, y):
        return self.px[y % self.h][x % self.w]

    def rect(self, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.set(x, y, c)

    def shade(self, x0, y0, x1, y1, f):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                r, g, b = self.get(x, y)
                self.set(x, y, (r * f, g * f, b * f))

    def concrete(self, seed, amount=10, pits=0.012):
        """Grainy, slightly blotchy concrete (tileable: blotches wrap)."""
        rng = random.Random(seed)
        blot = [[0.0] * self.w for _ in range(self.h)]
        for _ in range(18):
            cx, cy, r = rng.randrange(self.w), rng.randrange(self.h), rng.uniform(6, 18)
            d = rng.uniform(-7, 7)
            for y in range(int(cy - r), int(cy + r) + 1):
                for x in range(int(cx - r), int(cx + r) + 1):
                    if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                        blot[y % self.h][x % self.w] += d * (1 - ((x - cx) ** 2 + (y - cy) ** 2) / (r * r))
        for y in range(self.h):
            for x in range(self.w):
                r, g, b = self.px[y][x]
                n = rng.randint(-amount, amount) + blot[y][x]
                if rng.random() < pits:
                    n -= 30
                self.px[y][x] = (clamp(r + n), clamp(g + n), clamp(b + n))

    def save(self, name):
        raw = b"".join(b"\0" + bytes(v for p in row for v in p) for row in self.px)

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(raw, 9))
               + chunk(b"IEND", b""))
        os.makedirs(OUT, exist_ok=True)
        with open(os.path.join(OUT, name + ".png"), "wb") as f:
            f.write(png)
        print("wrote textures/%s.png  %dx%d" % (name, self.w, self.h))


def window(t, x0, y0, w, h, rng, broken=False):
    """A recessed window: dark frame, glass, a sill, and a rain stain under it."""
    frame = (58, 58, 56)
    t.rect(x0 - 2, y0 - 2, x0 + w + 1, y0 + h + 1, frame)            # frame / reveal
    t.shade(x0 - 2, y0 - 2, x0 + w + 1, y0 - 1, 0.7)                  # shadow under the lintel
    glass_top, glass_bot = (52, 66, 80), (28, 34, 44)
    for y in range(h):
        f = y / max(1, h - 1)
        c = tuple(glass_top[i] + (glass_bot[i] - glass_top[i]) * f for i in range(3))
        for x in range(w):
            t.set(x0 + x, y0 + y, c)
    for i in range(min(w, h)):                                         # sky reflection streak
        x = x0 + 3 + i
        if x < x0 + w - 1 and y0 + i < y0 + h:
            t.set(x, y0 + i, (110, 124, 136))
            if x + 1 < x0 + w:
                t.set(x + 1, y0 + i, (88, 102, 116))
    t.rect(x0 + w // 2, y0, x0 + w // 2, y0 + h - 1, frame)            # mullion
    if broken:
        t.rect(x0, y0, x0 + w - 1, y0 + h - 1, (10, 10, 12))           # dark hole
        for x, y in ((x0, y0), (x0 + 1, y0), (x0, y0 + 1), (x0 + w - 1, y0 + h - 1),
                     (x0 + w - 2, y0 + h - 1), (x0 + w - 1, y0 + h - 2), (x0 + w - 1, y0),
                     (x0 + 3, y0 + h - 1), (x0 + 4, y0 + h - 1), (x0 + 3, y0 + h - 2)):
            t.set(x, y, (80, 94, 104))                                 # glass shards left in the frame
    sill = (178, 176, 168)
    t.rect(x0 - 3, y0 + h + 2, x0 + w + 2, y0 + h + 3, sill)
    t.shade(x0 - 3, y0 + h + 4, x0 + w + 2, y0 + h + 4, 0.75)          # sill shadow
    for x in range(x0, x0 + w, 2):                                     # stain streaks below
        run = rng.randint(4, 14)
        for y in range(y0 + h + 5, min(y0 + h + 5 + run, t.h)):
            t.shade(x, y, x, y, 0.9)


def facade(name, base, seed, broken, windows=True):
    """One 128-wide bay per entry in 'broken' (True = that window is smashed).
    windows=False: the same concrete with no windows (the plain sections)."""
    rng = random.Random(seed)
    t = Tex(128 * len(broken), 64, base)
    t.concrete(seed)
    # formwork seams: a horizontal joint per storey, vertical joints every 64
    t.shade(0, 63, t.w - 1, 63, 0.78)
    t.shade(0, 62, t.w - 1, 62, 1.06)
    for x in range(0, t.w, 64):
        t.shade(x, 0, x, 63, 0.86)
    for bay, smashed in enumerate(broken):
        bx = bay * 128
        for x, y in ((8, 8), (56, 8), (72, 8), (120, 8), (8, 54), (56, 54), (72, 54), (120, 54)):
            t.rect(bx + x, y, bx + x + 1, y + 1, tuple(v * 0.6 for v in base))   # form tie holes
        if windows:
            window(t, bx + 44, 18, 40, 24, rng, broken=smashed)
    t.save(name)


def tower(name, base, seed, windows=True):
    rng = random.Random(seed)
    t = Tex(64, 64, base)
    t.concrete(seed, amount=8)
    for x0 in (0, 32):                                                 # vertical ribs
        t.shade(x0, 0, x0 + 3, 63, 1.12)
        t.shade(x0 + 4, 0, x0 + 4, 63, 0.72)
    t.shade(0, 63, 63, 63, 0.8)
    if windows:
        window(t, 14, 16, 8, 30, rng)                                  # slit windows
        window(t, 46, 16, 8, 30, rng)
    t.save(name)


def stack(name):
    rng = random.Random(311)
    t = Tex(128, 128, (112, 106, 98))
    t.concrete(311, amount=9)
    for y0 in (0, 64):                                                 # steel bands every 64
        t.rect(0, y0, 127, y0 + 4, (78, 76, 74))
        t.shade(0, y0 + 5, 127, y0 + 5, 0.7)
        t.shade(0, y0, 127, y0, 1.25)
        for x in range(4, 128, 16):                                    # bolts
            t.set(x, y0 + 2, (140, 136, 130))
    for _ in range(26):                                                # soot streaks (tile vertically)
        x, w, d = rng.randrange(128), rng.randint(2, 7), rng.uniform(0.55, 0.85)
        y = rng.randrange(128)
        for yy in range(rng.randint(30, 128)):
            t.shade(x, y + yy, x + w - 1, y + yy, d + (1 - d) * yy / 128)
    t.save(name)


def soot(name):
    t = Tex(64, 64, (20, 18, 17))
    t.concrete(312, amount=6, pits=0.0)
    t.save(name)


def main():
    facade("SVCONP1", (150, 148, 140), 101, [False], windows=False)
    facade("SVCONP2", (128, 126, 118), 102, [False, False], windows=False)
    facade("SVCONC1", (150, 148, 140), 101, [False])
    facade("SVCONC2", (128, 126, 118), 102, [False, True])
    stack("SVSTACK")
    soot("SVSOOT")
    tower("SVCONC3", (140, 138, 132), 103)
    tower("SVCONP3", (140, 138, 132), 103, windows=False)


if __name__ == "__main__":
    main()
