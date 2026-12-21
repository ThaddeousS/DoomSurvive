"""Render CANYON's cube skybox: the plain hazy sky (as tools/make/make_plain_sky.py, CANYON's sky
before, still kept) under the black storm clouds around the sky portal
(make_sky_portal.storm_sky). The facility's giant sloped roof and the portal itself are not
in it: they are actors in CANYON's 3D skybox room (SurvSkyRoof / SurvSkyPortal), drawn over
this cube sky.

Run from anywhere:  python tools/make/make_facility_sky.py   (a few seconds; numpy + scipy)
Writes textures/facility_sky/svyd[neswtb].png (day) and svyn[neswtb].png (night); GLDEFS
defines the skyboxes SVSKYF / SVSKYFN from them, MAPINFO gives CANYON Sky1 = "SVSKYF" and
SurvDayNight swaps in SVSKYFN after dusk. Rerun it after moving the portal (make_sky_portal.py
ROOF_* / PORTAL_*: the clouds gather round PORTAL_DIR).
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
import make_sky_portal as P  # noqa: E402
from pngio import write_png  # noqa: E402
from sprite_dirs import texture_path  # noqa: E402

ROOT = toolpaths.ROOT
FACE = 1024
SKY = {False: ((112, 124, 136), (200, 202, 200)),     # top, horizon (make_plain_sky SVSKYPD / SVSKYPN)
       True: ((6, 8, 16), (34, 36, 48))}
STARS = 70 / 65536              # share of night-sky texels with a star (above the horizon)

FACES = {                       # forward, right, up (GLDEFS skybox order N E S W T B)
    "N": ((0, 1, 0), (1, 0, 0), (0, 0, 1)),
    "E": ((1, 0, 0), (0, -1, 0), (0, 0, 1)),
    "S": ((0, -1, 0), (-1, 0, 0), (0, 0, 1)),
    "W": ((-1, 0, 0), (0, 1, 0), (0, 0, 1)),
    "T": ((0, 0, 1), (1, 0, 0), (0, 1, 0)),     # image top edge meets the north face
    "B": ((0, 0, -1), (1, 0, 0), (0, 1, 0)),
}


def plain_sky(d, night):
    """The hazy gradient (horizon -> top), stars at night."""
    e = d[..., 2]
    top, hor = (np.array(c, dtype=float) for c in SKY[night])
    t = (np.clip(e, 0, None) / 0.85).clip(0, 1) ** 0.75
    c = hor + (top - hor) * t[..., None]
    if night:
        q = np.floor(d * 900).astype(np.int64)
        h = P._hash(q[..., 0], q[..., 1], q[..., 2], 5)
        star = (h < STARS) & (e > 0.05)
        b = 80 + (h / STARS * 150) % 150
        sc = np.stack([b, b, np.minimum(255, b + 20)], -1)
        c = np.where(star[..., None], c + (sc - c) * 0.9, c)
    return c


def render(name, night):
    f, r, u = (np.array(v, dtype=float) for v in FACES[name])
    k = (np.arange(FACE) + 0.5) * 2 / FACE - 1
    su, sv = np.meshgrid(k, -k)
    d = f + r * su[..., None] + u * sv[..., None]
    d = d / np.linalg.norm(d, axis=-1, keepdims=True)
    return P.storm_sky(d, plain_sky(d, night), night)


def main():
    for night in (False, True):
        for name in FACES:
            img = np.clip(np.round(render(name, night)), 0, 255).astype(np.uint8)
            tex = ("SVYN" if night else "SVYD") + name
            path = texture_path(tex)
            write_png(path, [[tuple(int(v) for v in px) for px in row] for row in img])
            print("wrote %s" % os.path.relpath(path, ROOT).replace(os.sep, "/"))


if __name__ == "__main__":
    main()
