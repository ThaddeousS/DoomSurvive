"""Build LOBBY's lobby carpet (textures/lobby_floor/svcarpet.png) from four PixelLab
carpet tiles.

Run from anywhere:  python tools/import/import_lobby_floor.py
Pure standard library. Sources: references/lobby_floor/pixellab/carpet_0..3.png
(git-ignored, local only), made with PixelLab create_image_pro from
references/lobby_floor/carpet.jpg: an office floor of grey loop-pile carpet planks laid
in staggered rows, each plank its own grey and stripe pattern.

  1. PixelLab's dark edge outline is stripped (import_desert_floor.strip_outline);
  2. the speckle is calmed: contrast around the mean scaled by CONTRAST and a soft
     blur along the stripes (left-right). At one texel per map unit the raw tiles'
     black / white speckle would shimmer;
  3. each design gets its own grey (TONES: charcoal to light, a touch cool), like the
     reference's mix of planks;
  4. planks of PLANK_L x PLANK_W texels (map units, stripes along the length) in rows
     with a random stagger, each plank a random design (never the one before it in
     its row), a random strip of its tile, sometimes mirrored; a slightly dark texel
     line (SEAM) marks the joints. The rows wrap, so the SIZE x SIZE texture tiles.
Fixed seed: rerunning gives the same texture.
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import texture_path  # noqa: E402
from import_desert_floor import strip_outline  # noqa: E402

ROOT = toolpaths.ROOT
SRC_DIR = os.path.join(ROOT, "references", "lobby_floor", "pixellab")
SOURCES = ["carpet_0.png", "carpet_1.png", "carpet_2.png", "carpet_3.png"]
NAME = "SVCARPET"
TILE = 128
SIZE = 512                  # the texture: 512 map units square
PLANK_L, PLANK_W = 128, 32  # plank size (map units); rows run along x
STAGGER = 16                # row offsets are multiples of this
TONES = [62, 88, 112, 138]  # each design's mean brightness, charcoal to light grey
TINT = (-2, 0, 3)           # a cool grey
CONTRAST = 0.35
SEAM = 0.8                  # brightness of the joint texels
SEED = 11


def lum(p):
    return 0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2]


def design(t, tone):
    """Grey carpet of mean `tone`: the tile's brightness, contrast scaled down and
    blurred a little along x (the stripes)."""
    n = len(t)
    l = [[lum(p) for p in r] for r in t]
    mean = sum(sum(r) for r in l) / (n * n)
    out = []
    for y in range(n):
        row = []
        for x in range(n):
            v = (l[y][(x - 1) % n] + 2 * l[y][x] + l[y][(x + 1) % n]) / 4
            g = tone + (v - mean) * CONTRAST
            row.append(tuple(max(0, min(255, round(g + d))) for d in TINT))
        out.append(row)
    return out


def main():
    rng = random.Random(SEED)
    designs = []
    order = list(range(len(SOURCES)))
    rng.shuffle(order)                                  # which source gets which grey
    for f, k in zip(SOURCES, order):
        w, h, px = read_png(os.path.join(SRC_DIR, f))
        assert (w, h) == (TILE, TILE), (f, w, h)
        designs.append(design(strip_outline([[p[:3] for p in r] for r in px]), TONES[k]))

    out = [[None] * SIZE for _ in range(SIZE)]
    per_row = SIZE // PLANK_L
    for row in range(SIZE // PLANK_W):
        y0 = row * PLANK_W
        shift = rng.randrange(0, PLANK_L, STAGGER)
        prev = None
        for i in range(per_row):
            choices = [d for d in range(len(designs)) if d != prev]
            if i == per_row - 1 and per_row > 1:        # the row wraps onto its first plank
                choices = [d for d in choices if d != first] or choices
            d = rng.choice(choices)
            if i == 0:
                first = d
            prev = d
            sy = rng.randrange(0, TILE - PLANK_W + 1)   # which strip of the tile
            mirror = rng.random() < 0.5
            src = designs[d]
            for ly in range(PLANK_W):
                for lx in range(PLANK_L):
                    sx = PLANK_L - 1 - lx if mirror else lx
                    p = src[sy + ly][sx % TILE]
                    if lx == 0 or ly == 0:
                        p = tuple(round(v * SEAM) for v in p)
                    out[y0 + ly][(shift + i * PLANK_L + lx) % SIZE] = p
    path = texture_path(NAME)
    write_png(path, out)
    print("wrote %s  %dx%d" % (os.path.relpath(path, ROOT), SIZE, SIZE))


if __name__ == "__main__":
    main()
