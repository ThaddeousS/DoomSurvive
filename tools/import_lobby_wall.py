"""Turn the PixelLab lobby wall into the game texture textures/SVLOBBY.png.

Run from anywhere:  python tools/import_lobby_wall.py
Pure standard library. Source: references/walls/pixellab/concrete_lobby_0.png
(git-ignored, local only), made with PixelLab create_image_pro from
references/walls/concrete_lobby.jpg (a cast-in-place concrete gallery wall): a
128x128 tile of 2x2 formwork panels, 64 units each, four form-tie holes per panel.
So a 192-high wall shows exactly three panel rows.

Fixes made here:
  - the generator drew a near-black outline on the last column / row, which would
    show as a dark line every 128 units; they get the profile of the inner seam
    (column / row 63), so every seam looks the same and the tile repeats cleanly;
  - the colour moves from PixelLab's cool blue-grey to the reference's warm grey
    (TARGET), and the contrast is softened (CONTRAST) so it reads as concrete
    rather than steel plate.
"""
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "references", "walls", "pixellab", "concrete_lobby_0.png")
OUT = os.path.join(ROOT, "textures", "SVLOBBY.png")

TARGET = (148, 146, 141)    # mean colour of the result: warm light concrete
CONTRAST = 0.8              # deviations from the mean are scaled by this


def read_png(path):
    d = open(path, "rb").read()
    pos, idat = 8, b""
    while pos < len(d):
        n, typ = struct.unpack(">I4s", d[pos:pos + 8])
        body = d[pos + 8:pos + 8 + n]
        pos += 12 + n
        if typ == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", body[:10])
            if depth != 8 or ctype not in (2, 6):
                raise ValueError("%s: expected 8-bit RGB / RGBA" % path)
        elif typ == b"IDAT":
            idat += body
    bpp = 4 if ctype == 6 else 3
    raw, stride = zlib.decompress(idat), w * bpp
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(h):
        f = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line)
        prev = line
    return w, h, [[tuple(r[x * bpp:x * bpp + 3]) for x in range(w)] for r in rows]


def write_png(path, px):
    h, w = len(px), len(px[0])
    raw = b"".join(b"\0" + bytes(v for p in row for v in p) for row in px)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    w, h, px = read_png(SRC)
    assert (w, h) == (128, 128), (w, h)
    px = [list(r) for r in px]
    # the edge seam takes the inner seam's look (column first, so the row copy gets
    # a clean crossing at the corner)
    for y in range(h):
        px[y][w - 1] = px[y][w // 2 - 1]
    for x in range(w):
        px[h - 1][x] = px[h // 2 - 1][x]

    mean = [sum(p[i] for r in px for p in r) / (w * h) for i in range(3)]
    out = [[tuple(max(0, min(255, round(TARGET[i] + (p[i] - mean[i]) * CONTRAST))) for i in range(3)) for p in r] for r in px]
    write_png(OUT, out)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
