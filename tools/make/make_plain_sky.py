"""Write CANYON's plain sky: textures/sky/svskypd.png (day) and svskypn.png (night).

Run from anywhere:  python tools/make/make_plain_sky.py
Pure standard library. A hazy grey sky after references/facility/facility.jpeg: a
vertical gradient (row 0 = the top of the sky, the last row = the horizon), faint
streaks of high haze by day, sparse stars by night. Tiles left to right.
SurvDayNight swaps SVSKYPD -> SVSKYPN after dusk. The skybox (SVSKYD / SVSKYN,
tools/make/make_skybox.py, GLDEFS) is kept for later but not used by any map now.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
from pngio import write_png  # noqa: E402
from sprite_dirs import texture_path  # noqa: E402

W, H = 1024, 256
SKIES = {
    # name: (top colour, horizon colour, haze streak strength, stars)
    "SVSKYPD": ((112, 124, 136), (200, 202, 200), 10.0, 0),
    "SVSKYPN": ((6, 8, 16), (34, 36, 48), 2.0, 260),
}


def wave_noise(x, y, rng_phases):
    """Smooth tiling noise from a few sine waves (x wraps at W)."""
    v = 0.0
    for kx, ky, ph, amp in rng_phases:
        v += amp * math.sin(2 * math.pi * (kx * x / W) + ky * y / H * 2 * math.pi + ph)
    return v


def make(name, top, horizon, haze, stars):
    rng = random.Random(sum(map(ord, name)))
    phases = [(rng.randint(1, 6), rng.uniform(0.5, 3), rng.uniform(0, 6.3), rng.uniform(0.3, 1)) for _ in range(6)]
    px = []
    for y in range(H):
        t = (y / (H - 1)) ** 1.6          # more of the horizon colour low down
        row = []
        for x in range(W):
            n = wave_noise(x, y, phases) * haze * (0.3 + t)
            row.append(tuple(max(0, min(255, round(top[c] + (horizon[c] - top[c]) * t + n))) for c in range(3)))
        px.append(row)
    for _ in range(stars):
        x, y = rng.randrange(W), rng.randrange(int(H * 0.8))
        b = rng.randint(60, 200) * (1 - y / H)
        for dx, dy, f in ((0, 0, 1.0), (1, 0, 0.3), (-1, 0, 0.3), (0, 1, 0.3), (0, -1, 0.3)):
            if f < 1 and b < 140:
                continue
            xx, yy = (x + dx) % W, min(H - 1, max(0, y + dy))
            px[yy][xx] = tuple(min(255, round(c + b * f)) for c in px[yy][xx])
    path = texture_path(name)
    write_png(path, px)
    print("wrote", os.path.relpath(path).replace(os.sep, "/"))


def main():
    for name, (top, horizon, haze, stars) in SKIES.items():
        make(name, top, horizon, haze, stars)


if __name__ == "__main__":
    main()
