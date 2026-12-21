"""Turn the pistol's source art (references/pistol/) into game sprites.

Run from anywhere:  python tools/import/import_pistol.py
Pure standard library. The sources were generated with PixelLab from
references/hand_made_pistol_with_a_plain.png:
  hand_ready.png  128x128  first-person view, gun pointing into the screen: the
                           first PixelLab version (v1_hand_ready.png) with scrap
                           details painted on by tools/scrapify.py
                           (rust, tape bands, copper wire, a weld bead)            -> SVPSA0
  hand_fire.png   128x160  hand_ready kicked up 6 px with v1_hand_fire.png's muzzle
                           flash moved onto the new muzzle; 32 rows of headroom
                           on top for the flash                                   -> SVPSB0
  flat.png        the reference rotated so the gun lies flat, barrel left   -> SVPGA0 (pickup)

Reload animation (references/pistol/reload/, all 128x128 on hand_ready's canvas):
  open_1..7.png   PixelLab animate_image from hand_ready to open.png: the gun is
                  lowered, turned side-on and broken open on its hinge       -> SVPR A-G
  open.png        broken open, six empty chambers (PixelLab create_image_pro) -> SVPR H
  loaded.png      open.png with all six chambers loaded (PixelLab edit_image);
                  its cylinder is cut into six chamber sectors, so SVPR H+k
                  shows k rounds loaded                                      -> SVPR I-N
  close_1..8.png  animate_image from loaded.png back to hand_ready          -> SVPR O-V
  left_hand.png   the second (left) hand pinching a round, 92x92 (PixelLab
                  edit_image_pixen redraw of left_hand_big.png, create_image_pro);
                  forearm cut off square at about the gun hand's length    -> SVPH A
  (drawn here)    a spent brass casing, 4 spin angles                       -> SVPB A-D
Prints the chamber centres and the hand's round tip (canvas pixels) for SurvPistol's
CHAMBER_X / _Y and TIP_X / _Y.
"""
import math
import os
import struct
import zlib

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from sprite_dirs import sprite_path

ROOT = toolpaths.ROOT
SRC = os.path.join(ROOT, "references", "pistol")

# Weapon sprites: the screen is 320x200 and the engine adds WEAPONTOP (32) to the
# y offset, so a sprite whose top-left should sit at screen (x, y) gets the
# grAb offset (-x, -(y - 32)), before SurvPistol's WeaponScale shrinks it. The
# muzzle (column 64, row 15) lands under the crosshair; the hand runs off the
# bottom of the screen.
READY_AT = (96, 63)
FIRE_AT = (96, 37)          # hand_fire = hand_ready 26 rows down its canvas (32 headroom - 6 kick)
PICKUP_W = 40               # pickup width in map units (wrench pickup: 40)


def read_png(path):
    d = open(path, "rb").read()
    pos, idat = 8, b""
    while pos < len(d):
        n, typ = struct.unpack(">I4s", d[pos:pos + 8])
        body = d[pos + 8:pos + 8 + n]
        pos += 12 + n
        if typ == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", body[:10])
            if depth != 8 or ctype != 6:
                raise ValueError("%s: expected 8-bit RGBA" % path)
        elif typ == b"IDAT":
            idat += body
    raw, bpp, stride = zlib.decompress(idat), 4, w * 4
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
    return w, h, [[tuple(r[x * 4:x * 4 + 4]) for x in range(w)] for r in rows]


def write_png(name, px, grab):
    h, w = len(px), len(px[0])
    raw = b"".join(b"\0" + bytes(v for p in row for v in p) for row in px)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
           + chunk(b"grAb", struct.pack(">ii", *grab))
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    with open(sprite_path(name), "wb") as f:
        f.write(png)


def weapon_frame(src, name, at):
    _, _, px = read_png(os.path.join(SRC, src))
    write_png(name, px, (-at[0], -(at[1] - 32)))


def pickup():
    """Box-filter the flat gun down to PICKUP_W wide; keep only mostly-covered pixels."""
    w, h, px = read_png(os.path.join(SRC, "flat.png"))
    f = w / PICKUP_W
    oh = round(h / f)
    out = []
    for oy in range(oh):
        row = []
        for ox in range(PICKUP_W):
            n = a = 0
            c = [0, 0, 0]
            for y in range(int(oy * f), min(h, int((oy + 1) * f))):
                for x in range(int(ox * f), int((ox + 1) * f)):
                    p = px[y][x]
                    n += 1
                    a += p[3]
                    for k in range(3):
                        c[k] += p[k] * p[3]
            row.append(tuple(int(v / a) for v in c) + (255,) if n and a / n > 110 else (0, 0, 0, 0))
        out.append(row)
    write_png("SVPGA0", out, (PICKUP_W // 2, oh))


RELOAD = os.path.join(SRC, "reload")
CYL_BOX = (60, 18, 86, 41)      # the open cylinder's face in open.png / loaded.png (x0, y0, x1, y1)
ARM_EXT = 20                    # left_hand.png's forearm is continued this many rows past its bottom edge
ARM_CUT = 78                    # ... and cut off where y - x = this: about 20 px past the cuff, like the gun hand
ARM_EDGE = (92, 48, 36, 255)    # the cut's outline (the skin's dark outline colour)


def weapon_grab(dx=0, dy=0):
    """grAb for a sprite drawn on hand_ready's canvas, its own (0, 0) at canvas (dx, dy)."""
    return (-(READY_AT[0] + dx), -(READY_AT[1] + dy - 32))


def reload_frames():
    rd = lambda n: read_png(os.path.join(RELOAD, n))[2]
    letters = "ABCDEFGHIJKLMNOPQRSTUV"
    frames = [rd("open_%d.png" % i) for i in range(1, 8)]
    opened, loaded = rd("open.png"), rd("loaded.png")
    # chamber sectors: pixels of the cylinder face that change when it's loaded,
    # split by angle round their centre, clockwise from the top
    x0, y0, x1, y1 = CYL_BOX
    changed = [(x, y) for y in range(y0, y1) for x in range(x0, x1)
               if loaded[y][x][3] > 128 and sum(abs(opened[y][x][k] - loaded[y][x][k]) for k in range(3)) > 60]
    cx = sum(x for x, _ in changed) / len(changed)
    cy = sum(y for _, y in changed) / len(changed)
    # six rounds: k-means from six points round the centre, then order the
    # clusters clockwise from the top (so each round shows up whole)
    r0 = sum(math.hypot(x - cx, y - cy) for x, y in changed) / len(changed)
    centres = [(cx + r0 * math.sin(math.radians(60 * i)), cy - r0 * math.cos(math.radians(60 * i))) for i in range(6)]
    for _ in range(20):
        groups = [[] for _ in range(6)]
        for x, y in changed:
            groups[min(range(6), key=lambda i: (x - centres[i][0]) ** 2 + (y - centres[i][1]) ** 2)].append((x, y))
        centres = [(sum(x for x, _ in g) / len(g), sum(y for _, y in g) / len(g)) if g else c
                   for g, c in zip(groups, centres)]
    order = sorted(range(6), key=lambda i: (math.degrees(math.atan2(centres[i][1] - cy, centres[i][0] - cx)) + 90) % 360)
    sector = {}
    for rank, i in enumerate(order):
        for p in groups[i]:
            sector[p] = rank
    for k in range(7):
        px = [row[:] for row in opened]
        for (x, y), s in sector.items():
            if s < k:
                px[y][x] = loaded[y][x]
        frames.append(px)
    frames += [rd("close_%d.png" % i) for i in range(1, 9)]
    for letter, px in zip(letters, frames):
        write_png("SVPR%s0" % letter, px, weapon_grab())
    centres = []
    for s in range(6):
        pts = [p for p, q in sector.items() if q == s]
        centres.append((round(sum(x for x, _ in pts) / len(pts)), round(sum(y for _, y in pts) / len(pts))))
    print("cylinder centre (%.1f, %.1f); chambers clockwise from the top:" % (cx, cy), centres)
    return (cx, cy), centres


def left_hand():
    """The second hand floats in on its own: the forearm (as much as the gun hand shows)
    ends in a clean cut square to the arm, outlined like the rest of the art."""
    w, h, px = read_png(os.path.join(RELOAD, "left_hand.png"))
    brass = [(x, y) for y in range(h) for x in range(w)
             if px[y][x][3] > 128 and px[y][x][0] > 170 and px[y][x][1] > 130 and px[y][x][2] < 120]
    tip = (round(sum(x for x, _ in brass) / len(brass)), max(y for _, y in brass))
    print("hand: the round's lower end at", tip)
    # continue the forearm ARM_EXT rows (it slopes about 1 px left per row), then cut
    # it off square to the arm (y - x = ARM_CUT, in left_hand.png's coordinates)
    P = ARM_EXT
    W, H = w + P, h + P
    out = [[(0, 0, 0, 0)] * W for _ in range(H)]
    for y in range(h):
        out[y][P:] = px[y]
    for k in range(1, P + 1):
        for x in range(w):
            if px[h - 1][x][3] > 0 and P + x - k >= 0:
                out[h - 1 + k][P + x - k] = px[h - 1][x]
    for y in range(H):
        for x in range(W):
            d = y - (x - P)
            if d > ARM_CUT:
                out[y][x] = (0, 0, 0, 0)
            elif d > ARM_CUT - 1.5 and out[y][x][3] > 128:
                out[y][x] = ARM_EDGE
    write_png("SVPHA0", out, weapon_grab(-ARM_EXT, 0))


def casing():
    """A spent brass casing, 4 x 9, spun to four angles (open mouth dark, rim lighter)."""
    body = []
    for y in range(9):
        for x in range(4):
            if y == 0:
                c = (60, 40, 20)                    # open mouth
            elif y == 8:
                c = (230, 190, 110)                 # rim / primer end
            else:
                c = [(150, 105, 40), (235, 185, 80), (205, 150, 55), (120, 80, 30)][x]
            body.append((x - 1.5, y - 4, c))
    for i, ang in enumerate((0, 45, 90, 135)):
        a = math.radians(ang)
        S = 12
        out = [[(0, 0, 0, 0)] * S for _ in range(S)]
        for sy in range(S * 3):
            for sx in range(S * 3):
                px, py = (sx + 0.5) / 3 - S / 2, (sy + 0.5) / 3 - S / 2
                lx = px * math.cos(a) + py * math.sin(a)
                ly = -px * math.sin(a) + py * math.cos(a)
                for bx, by, c in body:
                    if abs(lx - bx) <= 0.5 and abs(ly - by) <= 0.5:
                        out[sy // 3][sx // 3] = c + (255,)
                        break
        write_png("SVPB%s0" % "ABCD"[i], out, (S // 2, S // 2))


def main():
    weapon_frame("hand_ready.png", "SVPSA0", READY_AT)
    weapon_frame("hand_fire.png", "SVPSB0", FIRE_AT)
    pickup()
    reload_frames()
    left_hand()
    casing()
    print("pistol sprites written to", os.path.dirname(sprite_path("SVPSA0")))


if __name__ == "__main__":
    main()
