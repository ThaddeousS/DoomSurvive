"""Build CANYON's canyon floor texture (textures/desert_floor/svdesert.png) from four
PixelLab desert-earth tiles.

Run from anywhere:  python tools/import/import_desert_floor.py
Pure standard library. Sources: references/desert/pixellab/floor_*.png (git-ignored, local
only), made with PixelLab create_image_pro from references/desert/floor.jpg (cracked dry
clay); SOURCES are the four picked for a matching plate size and light (the others came
out too coarse, too fine or too dark).

A single 128 tile would repeat every 128 units across a 3000-unit canyon, so:
  0. PixelLab draws a near-black outline on some edge rows / columns (always the last
     column and row): any edge line much darker than the tile takes its inner
     neighbour's texels;
  1. the cracks are softened: texels darker than CRACK_FLOOR x the tile's mean are lifted
     halfway towards it (PixelLab draws them near-black, which reads as thick black
     lines on the floor at eye level);
  2. the four variants get one colour: each channel's mean / spread moved to the
     four's average (they differ a little in tone, which would show as patches);
  3. each is made seamless with itself: blended with itself shifted half a tile, the
     shifted copy taking over towards the edges. The switch is per texel against
     noise, not a cross-fade, so no cracks show doubled;
  4. they fill a GRID x GRID board of 128 cells (1024x1024 = the texture), each cell
     a random variant, randomly mirrored (a mirrored seamless tile is still seamless);
  5. the cell borders are warped by smooth noise (WARP texels), so the cells meet along
     ragged lines rather than a grid, and a texel always shows one variant's crack
     network. The noise and the board wrap, so the big texture tiles too.
Fixed seed: rerunning gives the same texture.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import texture_path  # noqa: E402

ROOT = toolpaths.ROOT
SRC_DIR = os.path.join(ROOT, "references", "desert", "pixellab")
SOURCES = ["floor_a0.png", "floor_a1.png", "floor_b0.png", "floor_b2.png"]
NAME = "SVDESERT"
TILE = 128
GRID = 8                    # cells per side: 1024x1024, one tile = 128 map units
WARP = 22                   # how far (texels) the cell borders wander
SEAM_NOISE = 0.18           # how ragged the self-seamless blend switch is
SEED = 7
OUTLINE_DARK = 0.4          # an edge line darker than this x the tile's mean is outline
CRACK_FLOOR = 0.6           # cracks darker than this x the mean are lifted halfway towards it


def periodic_noise(size, cells, rng):
    """Smooth value noise on a size x size torus (cells x cells lattice), -1..1."""
    lat = [[rng.uniform(-1, 1) for _ in range(cells)] for _ in range(cells)]
    step = size / cells

    def s(t):
        return t * t * (3 - 2 * t)
    out = []
    for y in range(size):
        gy = y / step
        y0, ty = int(gy) % cells, s(gy - int(gy))
        y1 = (y0 + 1) % cells
        row = []
        for x in range(size):
            gx = x / step
            x0, tx = int(gx) % cells, s(gx - int(gx))
            x1 = (x0 + 1) % cells
            a = lat[y0][x0] + (lat[y0][x1] - lat[y0][x0]) * tx
            b = lat[y1][x0] + (lat[y1][x1] - lat[y1][x0]) * tx
            row.append(a + (b - a) * ty)
        out.append(row)
    return out


def strip_outline(t):
    """Edge rows / columns far darker than the tile (PixelLab's outline) copy the line
    inside them."""
    n = len(t)
    t = [list(r) for r in t]
    lum = lambda p: sum(p) / 3
    mean = sum(lum(p) for r in t for p in r) / (n * n)
    for edge, inner in ((0, 1), (n - 1, n - 2)):
        if sum(lum(t[edge][x]) for x in range(n)) / n < mean * OUTLINE_DARK:
            t[edge] = list(t[inner])
        if sum(lum(t[y][edge]) for y in range(n)) / n < mean * OUTLINE_DARK:
            for y in range(n):
                t[y][edge] = t[y][inner]
    return t


def soften_cracks(t):
    n = len(t)
    mean = sum(sum(p) / 3 for r in t for p in r) / (n * n)
    floor = mean * CRACK_FLOOR
    out = []
    for r in t:
        row = []
        for p in r:
            l = sum(p) / 3
            if l < floor:
                k = (l + (floor - l) * 0.5) / max(l, 1)
                p = tuple(min(255, round(v * k)) for v in p)
            row.append(p)
        out.append(row)
    return out


def harmonise(tiles):
    """Every tile's per-channel mean and spread moved to the tiles' average."""
    stats = []
    for t in tiles:
        px = [p for row in t for p in row]
        mean = [sum(p[c] for p in px) / len(px) for c in range(3)]
        sd = [math.sqrt(sum((p[c] - mean[c]) ** 2 for p in px) / len(px)) or 1 for c in range(3)]
        stats.append((mean, sd))
    tmean = [sum(s[0][c] for s in stats) / len(stats) for c in range(3)]
    tsd = [sum(s[1][c] for s in stats) / len(stats) for c in range(3)]
    out = []
    for t, (mean, sd) in zip(tiles, stats):
        out.append([[tuple(max(0, min(255, round(tmean[c] + (p[c] - mean[c]) * tsd[c] / sd[c]))) for c in range(3))
                     for p in row] for row in t])
    return out


def seamless(t, rng):
    """t blended with itself shifted half a tile: the shifted copy (whose edges wrap
    cleanly) shows near the borders, the original in the middle; picked per texel."""
    n = len(t)
    noise = periodic_noise(n, 8, rng)
    out = []
    for y in range(n):
        row = []
        for x in range(n):
            # 1 in the middle, 0 at the borders
            w = min(min(x, n - 1 - x), min(y, n - 1 - y)) / (n / 2)
            w = min(1.0, w * 2.2)
            pick = w + noise[y][x] * SEAM_NOISE > 0.5
            row.append(t[y][x] if pick else t[(y + n // 2) % n][(x + n // 2) % n])
        out.append(row)
    return out


def main():
    rng = random.Random(SEED)
    tiles = []
    for f in SOURCES:
        w, h, px = read_png(os.path.join(SRC_DIR, f))
        assert (w, h) == (TILE, TILE), (f, w, h)
        tiles.append(soften_cracks(strip_outline([[p[:3] for p in row] for row in px])))
    tiles = [seamless(t, rng) for t in harmonise(tiles)]

    size = TILE * GRID
    # each cell: variant, mirror x, mirror y; no variant twice in a row or column neighbour
    board = [[None] * GRID for _ in range(GRID)]
    for cy in range(GRID):
        for cx in range(GRID):
            near = {board[cy][(cx - 1) % GRID][0] if board[cy][(cx - 1) % GRID] else None,
                    board[(cy - 1) % GRID][cx][0] if board[(cy - 1) % GRID][cx] else None}
            if cx == GRID - 1 and board[cy][0]:
                near.add(board[cy][0][0])
            if cy == GRID - 1 and board[0][cx]:
                near.add(board[0][cx][0])
            choices = [i for i in range(len(tiles)) if i not in near] or list(range(len(tiles)))
            board[cy][cx] = (rng.choice(choices), rng.random() < 0.5, rng.random() < 0.5)

    wx = periodic_noise(size, 16, rng)
    wy = periodic_noise(size, 16, rng)
    out = []
    for y in range(size):
        row = []
        for x in range(size):
            cx = int((x + wx[y][x] * WARP) // TILE) % GRID
            cy = int((y + wy[y][x] * WARP) // TILE) % GRID
            v, fx, fy = board[cy][cx]
            sx, sy = x % TILE, y % TILE
            if fx:
                sx = TILE - 1 - sx
            if fy:
                sy = TILE - 1 - sy
            row.append(tiles[v][sy][sx])
        out.append(row)
    path = texture_path(NAME)
    write_png(path, out)
    print("wrote %s  %dx%d" % (os.path.relpath(path, ROOT), size, size))


if __name__ == "__main__":
    main()
