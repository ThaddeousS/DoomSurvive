"""Paint scrap-built details onto the v1 first-person pistol (keeps its viewpoint)."""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from pngio import read_png, write_png
w, h, px = read_png(sys.argv[1])
out = [r[:] for r in px]
TOP, BOT = 14, 63                         # rows that are gun metal (the hand starts below)
random.seed(7)
G = [[random.random() for _ in range(40)] for _ in range(40)]
def vnoise(x, y, s):
    fx, fy = x / s, y / s
    ix, iy = int(fx), int(fy); tx, ty = fx - ix, fy - iy
    a = G[iy % 40][ix % 40]; b = G[iy % 40][(ix + 1) % 40]
    c = G[(iy + 1) % 40][ix % 40]; d = G[(iy + 1) % 40][(ix + 1) % 40]
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty
def lum(p): return (p[0] * 0.3 + p[1] * 0.59 + p[2] * 0.11)
def grey(p): return max(p[:3]) - min(p[:3]) < 34
def tint(l, col, k=1.0):
    return tuple(max(0, min(255, int(col[i] * (l / 128) * k))) for i in range(3)) + (255,)
RUST, RUST2 = (150, 78, 44), (112, 66, 44)
COPPER = (176, 108, 62)
TAPE = (40, 40, 44)
for y in range(TOP, BOT + 1):
    xs = [x for x in range(w) if px[y][x][3] > 128]
    if not xs: continue
    x0, x1 = xs[0], xs[-1]
    for x in range(x0, x1 + 1):
        p = px[y][x]
        if p[3] < 128 or not grey(p): continue
        l = lum(p)
        if l < 38 and not (23 <= y <= 27 or 39 <= y <= 46): continue                       # keep the dark outline
        edge = x - x0 < 1 or x1 - x < 1
        n = vnoise(x, y, 5) * 0.6 + vnoise(x + 17, y + 9, 2.2) * 0.4
        q = p
        # rust blotches
        if n > 0.55: q = tint(l, RUST, 0.95)
        elif n > 0.46: q = tuple(int(p[i] * 0.5 + tint(l, RUST2)[i] * 0.5) for i in range(3)) + (255,)
        # black electrical tape: one band round the barrel, a wide one over the frame
        if 23 <= y <= 27 or 39 <= y <= 46:
            top = y in (23, 39)
            q = (92, 92, 98, 255) if top else (34 + (x * 7 + y * 3) % 9, 34 + (x * 7 + y * 3) % 9, 38, 255)
            if edge or y in (27, 46): q = (14, 14, 16, 255)
            if y == 43 and (x - x0) in (3, 4): q = (190, 190, 180, 255)   # a bolt through the tape
        # copper wire wrapped round the cylinder: diagonal strands
        if 48 <= y <= 58 and not edge:
            k = (x + y) % 4
            if k == 0: q = tint(150, COPPER)
            elif k == 1: q = tint(95, COPPER)
        # weld bead along the frame's right seam
        if 29 <= y <= 60 and x == x1 - 2 and y % 2 == 0:
            q = (200, 190, 170, 255) if y % 4 == 0 else (120, 110, 100, 255)
        out[y][x] = q
# a bolt head on each side of the tape band
for bx in (x for x in range(w) if px[43][x][3] > 128):
    pass
write_png(sys.argv[2], out, alpha=True)
bg = (40, 40, 48, 255)
big = [[(p if p[3] > 128 else bg) for q in (px, out) for p in q[y] + [bg] * 4 for _ in range(4)] for y in range(h) for _ in range(4)]
write_png(sys.argv[3], big, alpha=True)
