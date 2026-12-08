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

Restrooms (MAP02):
  SVTILEW  64x128 wall: grimy white 16x16 tiles, a blue band at waist height,
           dirtier toward the floor (bottom of the texture = floor, walls 128 high).
  SVTILEF  64x64 floor: small grey and white tiles, dirty grout.

Road (MAP01's blocked tunnel):
  SVPAVE   64x64 concrete paving slabs (32-unit), the walkway from the facility door.
  SVASPH   64x64 plain worn asphalt (MAP01 parking lot lane).
  SVPARK   96x384 parking lot: a double row of stalls with half an aisle each side.
  SVROAD   144x64 asphalt flat, one tile = the 144-wide road on world x = 0: a dashed
           yellow centre line (texture columns 143 and 0) and white edge lines at
           x = +-64, cracks and oil stains.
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


def tiles(t, size, colours, grout, seed, grime=0.0):
    rng = random.Random(seed)
    for ty in range(0, t.h, size):
        for tx in range(0, t.w, size):
            base = colours((tx // size, ty // size), rng)
            for y in range(ty, ty + size):
                for x in range(tx, tx + size):
                    n = rng.randint(-5, 5)
                    t.set(x, y, tuple(v + n for v in base))
            t.rect(tx, ty, tx + size - 1, ty, grout)                       # grout lines
            t.rect(tx, ty, tx, ty + size - 1, grout)
            if rng.random() < 0.08:                                        # a cracked tile
                x, y = tx + rng.randint(2, size - 3), ty + 1
                while y < ty + size:
                    t.set(x, y, shade3(grout, 0.8))
                    x += rng.choice((-1, 0, 1))
                    y += 1


def shade3(c, f):
    return tuple(v * f for v in c)


def restroom_wall(name):
    t = Tex(64, 128, (220, 220, 214))
    band = range(64, 80)                                                   # z 48..63 above the floor
    tiles(t, 16, lambda c, rng: (70, 100, 140) if c[1] * 16 in band else (214, 214, 206),
          (120, 118, 108), 501)
    rng = random.Random(502)
    for y in range(t.h):                                                   # grime rising from the floor
        f = 1 - 0.35 * max(0, (y - 80) / 48) ** 1.5
        for x in range(t.w):
            r, g, b = t.get(x, y)
            t.set(x, y, (r * f, g * f * 0.98, b * f * 0.92))
    for _ in range(6):                                                     # water stains running down
        x, w = rng.randrange(64), rng.randint(2, 5)
        for y in range(rng.randrange(40), 128):
            t.shade(x, y, x + w - 1, y, 0.93)
    t.save(name)


def restroom_floor(name):
    t = Tex(64, 64, (180, 180, 176))
    tiles(t, 8, lambda c, rng: (196, 196, 190) if (c[0] + c[1]) % 2 else (112, 116, 118),
          (70, 66, 58), 511)
    t.concrete(512, amount=4, pits=0.004)
    t.save(name)


def road(name):
    rng = random.Random(601)
    t = Tex(144, 64, (58, 58, 60))                                         # one tile = the road's width
    t.concrete(601, amount=7, pits=0.03)
    for y in range(0, 32):                                                 # centre dash
        for x in (143, 0):
            t.set(x, y, (196, 164, 52))
    for y in range(64):                                                    # edge lines, x = +-64
        for x in (64, 65, 78, 79):
            t.set(x, y, (186, 186, 180))
    for _ in range(5):                                                     # cracks
        x, y = rng.randrange(144), rng.randrange(64)
        for _ in range(rng.randint(12, 30)):
            t.shade(x, y, x, y, 0.55)
            x += rng.choice((-1, 0, 1))
            y += rng.choice((0, 1))
    for _ in range(2):                                                     # oil stains
        cx, cy, r = rng.randrange(144), rng.randrange(64), rng.uniform(4, 9)
        for y in range(int(cy - r), int(cy + r) + 1):
            for x in range(int(cx - r), int(cx + r) + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    t.shade(x, y, x, y, 0.8)
    t.save(name)


def asphalt(t, seed, stains):
    """Worn asphalt in place: grain, a few cracks and oil stains (cx, cy, r)."""
    rng = random.Random(seed)
    t.concrete(seed, amount=7, pits=0.03)
    for _ in range(t.w * t.h // 1400 + 1):                                 # cracks
        x, y = rng.randrange(t.w), rng.randrange(t.h)
        for _ in range(rng.randint(12, 30)):
            t.shade(x % t.w, y % t.h, x % t.w, y % t.h, 0.55)
            x += rng.choice((-1, 0, 1))
            y += rng.choice((0, 1))
    for cx, cy, r in stains:
        for y in range(int(cy - r), int(cy + r) + 1):
            for x in range(int(cx - r), int(cx + r) + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r and 0 <= x < t.w and 0 <= y < t.h:
                    t.shade(x, y, x, y, 0.8)


def plain_asphalt(name):
    t = Tex(64, 64, (58, 58, 60))
    asphalt(t, 611, [(40, 22, 6)])
    t.save(name)


def parking(name):
    """96x384: one stall wide, a double row of stalls back to back with half an aisle
    each side. Symmetric both ways (flats may be flipped against world y), lines on the
    tile edges: tiled from world (0, 0), stall dividers fall on multiples of 96 in x and
    the rows on multiples of 384 in y."""
    rng = random.Random(621)
    t = Tex(96, 384, (58, 58, 60))
    asphalt(t, 621, [(48 + rng.uniform(-10, 10), cy + rng.uniform(-14, 14), rng.uniform(5, 11))
                     for cy in (130, 254) if rng.random() < 0.8])
    paint = (190, 190, 182)

    def line(x, y):
        if rng.random() < 0.12:                                            # worn away in places
            return
        c = t.get(x, y)
        t.set(x, y, tuple(int(a * 0.25 + b * 0.75) for a, b in zip(c, paint)))
    for y in range(64, 320):                                               # stall dividers
        for x in (0, 1, 94, 95):
            line(x, y)
    for x in range(96):                                                    # the rows' shared back line
        for y in (191, 192):
            line(x, y)
    t.save(name)


def paving(name):
    """64x64 walkway: four 32-unit concrete slabs, darker joints on the tile edges and
    halfway, a few hairline cracks, one slab stained and one chipped at a corner."""
    rng = random.Random(631)
    t = Tex(64, 64, (138, 136, 128))
    t.concrete(631, amount=8, pits=0.02)
    for i, (sx, sy) in enumerate(((0, 0), (32, 0), (0, 32), (32, 32))):   # slab-to-slab tone
        t.shade(sx, sy, sx + 31, sy + 31, (0.94, 1.0, 0.97, 1.03)[i])
    for k in range(64):                                                    # joints
        for j in (0, 32):
            t.shade(j, k, j, k, 0.6)
            t.shade(k, j, k, j, 0.6)
    t.shade(33, 33, 50, 46, 0.88)                                         # stain
    for x in range(1, 7):                                                  # chipped corner
        for y in range(1, 7 - x):
            t.shade(x, y, x, y, 0.7)
    for _ in range(2):                                                     # hairline cracks
        x, y = rng.randrange(64), rng.randrange(64)
        for _ in range(rng.randint(10, 22)):
            t.shade(x % 64, y % 64, x % 64, y % 64, 0.65)
            x += rng.choice((-1, 0, 1))
            y += 1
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
    restroom_wall("SVTILEW")
    restroom_floor("SVTILEF")
    road("SVROAD")
    plain_asphalt("SVASPH")
    parking("SVPARK")
    paving("SVPAVE")


if __name__ == "__main__":
    main()
