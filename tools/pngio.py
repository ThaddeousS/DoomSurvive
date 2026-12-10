"""PNG reading / writing and colour helpers shared by the generator tools
(pure standard library).

read_png(path)                 -> (w, h, rows of (r, g, b, a)); 8-bit RGB / RGBA / palette
write_png(path, px, alpha)     rows of (r, g, b[, a]) -> PNG; grab=(x, y) adds a grAb chunk
                               (sprite offsets)
hsv(c)                         -> (hue 0..360, saturation 0..1, value 0..1)
"""
import struct
import zlib


def read_png(path):
    """(w, h, rows of (r, g, b, a)) for an 8-bit RGB / RGBA / palette PNG."""
    d = open(path, "rb").read()
    pos, idat, plte, trns = 8, b"", None, b""
    while pos < len(d):
        n, typ = struct.unpack(">I4s", d[pos:pos + 8])
        body = d[pos + 8:pos + 8 + n]
        pos += 12 + n
        if typ == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", body[:10])
            if depth != 8 or ctype not in (2, 3, 6):
                raise ValueError("%s: unsupported PNG (depth %d, colour type %d)" % (path, depth, ctype))
        elif typ == b"PLTE":
            plte = body
        elif typ == b"tRNS":
            trns = body
        elif typ == b"IDAT":
            idat += body
    bpp = {2: 3, 3: 1, 6: 4}[ctype]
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
    out = []
    for r in rows:
        if ctype == 6:
            out.append([tuple(r[x * 4:x * 4 + 4]) for x in range(w)])
        elif ctype == 2:
            out.append([tuple(r[x * 3:x * 3 + 3]) + (255,) for x in range(w)])
        else:
            out.append([tuple(plte[r[x] * 3:r[x] * 3 + 3]) + ((trns[r[x]] if r[x] < len(trns) else 255),) for x in range(w)])
    return w, h, out


def write_png(path, px, alpha=False, grab=None):
    h, w = len(px), len(px[0])
    n = 4 if alpha else 3
    raw = b"".join(b"\0" + bytes(v for p in row for v in p[:n]) for row in px)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if alpha else 2, 0, 0, 0))
    if grab is not None:
        png += chunk(b"grAb", struct.pack(">ii", *grab))
    png += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def hsv(c):
    r, g, b = (v / 255.0 for v in c[:3])
    mx, mn = max(r, g, b), min(r, g, b)
    s = 0.0 if mx == 0 else (mx - mn) / mx
    if mx == mn:
        hue = 0.0
    elif mx == r:
        hue = ((g - b) / (mx - mn)) % 6 * 60
    elif mx == g:
        hue = ((b - r) / (mx - mn) + 2) * 60
    else:
        hue = ((r - g) / (mx - mn) + 4) * 60
    return hue, s, mx
