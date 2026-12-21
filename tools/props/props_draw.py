"""Drawing on the finished texels of a Shape (tools/props3d.py): lettering, stains, bullet holes, rust, wire netting, glow.
Used by tools/make/make_props.py and tools/props/props_exact.py. numpy.

Everything is placed in model space (x right, y up, z front, map units), so it lands on whatever surface is there.
"""
import math

import numpy as np

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
import props3d as P

LETTERS = {     # strokes on a 4 wide, 6 high grid, y up
    "A": ["0,0 2,6 4,0", ".8,2.2 3.2,2.2"], "B": ["0,0 0,6 2.6,6 3.6,5.3 3.6,3.9 2.6,3.2 0,3.2", "2.6,3.2 4,2.5 4,.8 2.8,0 0,0"],
    "C": ["4,4.8 3,6 1,6 0,4.8 0,1.2 1,0 3,0 4,1.2"], "D": ["0,0 0,6 2.6,6 4,4.6 4,1.4 2.6,0 0,0"],
    "E": ["4,6 0,6 0,0 4,0", "0,3.1 3.2,3.1"], "H": ["0,0 0,6", "4,0 4,6", "0,3 4,3"], "I": ["2,0 2,6"],
    "L": ["0,6 0,0 3.8,0"], "M": ["0,0 0,6 2,2.4 4,6 4,0"], "N": ["0,0 0,6 4,0 4,6"],
    "O": ["1,0 0,1.2 0,4.8 1,6 3,6 4,4.8 4,1.2 3,0 1,0"], "P": ["0,0 0,6 3,6 4,5.2 4,3.6 3,2.8 0,2.8"],
    "R": ["0,0 0,6 3,6 4,5.2 4,3.8 3,3 0,3", "2,3 4,0"], "S": ["4,5 3,6 1,6 0,5 0,4 1,3.2 3,2.8 4,2 4,1 3,0 1,0 0,1"],
    "T": ["0,6 4,6", "2,6 2,0"], "U": ["0,6 0,1.2 1,0 3,0 4,1.2 4,6"], "V": ["0,6 2,0 4,6"], "W": ["0,6 1,0 2,4 3,0 4,6"],
    "Y": ["0,6 2,3 4,6", "2,3 2,0"], "1": [".8,4.8 2.2,6 2.2,0"], "2": ["0,4.8 1,6 3,6 4,4.8 4,3.8 0,0 4,0"],
    "3": ["0,6 4,6 1.8,3.6 3.2,3.4 4,2.4 4,1 3,0 1,0 0,1"], "4": ["3,0 3,6 0,1.8 4,1.8"], "5": ["4,6 .4,6 0,3.2 2.8,3.6 4,2.6 4,1 3,0 0,0"],
    "6": ["3.6,6 1,4 0,2 1,0 3,0 4,1.4 4,2.2 3,3.2 1,3.2 0,2"], "7": ["0,6 4,6 1.4,0"],
    "8": ["2,3.3 .4,4.2 .4,5.2 1.2,6 2.8,6 3.6,5.2 3.6,4.2 2,3.3 0,2 0,1 1,0 3,0 4,1 4,2 2,3.3"],
    "G": ["4,4.8 3,6 1,6 0,4.8 0,1.2 1,0 3,0 4,1.2 4,2.8 2.2,2.8"], "K": ["0,0 0,6", "4,6 0,2.4", "1.4,3.6 4,0"],
    "F": ["4,6 0,6 0,0", "0,3.1 3,3.1"], "X": ["0,0 4,6", "0,6 4,0"],
    "<": ["4,3 0,3", "1.8,5 0,3 1.8,1"], ">": ["0,3 4,3", "2.2,5 4,3 2.2,1"], "^": ["2,0 2,6", "0,4 2,6 4,4"], "v": ["2,6 2,0", "0,2 2,0 4,2"],
    "9": [".4,0 3,2 4,4 3,6 1,6 0,4.6 0,3.8 1,2.8 3,2.8 4,4"], "0": ["1,0 0,1.2 0,4.8 1,6 3,6 4,4.8 4,1.2 3,0 1,0"], " ": [],
}
ARROW = [(-3, 0, 3, 0), (-3, 0, 0, 4), (3, 0, 0, 4), (-1.5, 1, 1.5, 1), (-.7, 2, .7, 2), (0, 0, 0, 3.4)]


def strokes(text, height, gap=1.5, wide=1.0):
    """Line pieces of a text, centred on (0, 0); units."""
    k, out, x = height / 6, [], 0
    for ch in text:
        for line in LETTERS[ch]:
            q = [tuple(float(a) for a in p.split(",")) for p in line.split()]
            out += [((a[0] * wide + x) * k, a[1] * k, (b[0] * wide + x) * k, b[1] * k) for a, b in zip(q, q[1:])]
        x += 4 * wide + gap
    w = (x - gap) * k
    return [(a - w / 2, b - height / 2, c - w / 2, d - height / 2) for a, b, c, d in out]


def far(p, lines):
    """Distance of 2D points to the nearest line piece."""
    best = np.full(len(p), 1e9)
    for a, b, c, d in lines:
        q, e = p - (a, b), np.array((c - a, d - b))
        t = np.clip(q @ e / max(e @ e, 1e-9), 0, 1)
        best = np.minimum(best, np.linalg.norm(q - t[:, None] * e, axis=1))
    return best


def on(s, facing, where=None):
    """The texels looking along an axis ('z+' etc.) as a mask, optionally only where(points) holds."""
    k, sign = "xyz".index(facing[0]), 1 if facing[1] == "+" else -1
    m = s.used & (s.normal[..., k] * sign > 0.6)
    if where is not None:
        m &= where(s.point)
    return m


def paint(s, mask, colour, amount=1.0, glow=None):
    """Colour over texels; amount 0..1, one or per masked texel."""
    a = np.broadcast_to(np.asarray(amount, float), (mask.sum(),))[:, None]
    s.colour[mask] = s.colour[mask] * (1 - a) + np.asarray(colour, float) * a
    if glow is not None:
        s.glow[mask] = np.maximum(s.glow[mask], a[:, 0] * glow)
    return s


def write_text(s, facing, text, centre, height, colour, weight=0.9, gap=1.5, wide=1.0, worn=0.25, glow=None, limit=None):
    """Letters on a flat side looking along z; centre: (across, up) in model units."""
    m = on(s, facing, limit)
    p = s.point[m]
    side = 1 if facing == "z+" else -1
    d = far(np.stack([(p[:, 0] - centre[0]) * side, p[:, 1] - centre[1]], -1), strokes(text, height, gap, wide))
    a = np.clip((weight - d) * s.d + 0.5, 0, 1)
    if worn:
        a = a * np.where(P.noise3(p, 1.6, 4) + 0.5 * P.noise3(p, 0.7, 5) < worn, 0.25, 1)
    return paint(s, m, colour, a, glow)


def blot(s, centre, r, colour=(14, 12, 10), amount=0.9, seed=1, facing=None):
    """A soft ragged stain round a point in space."""
    m = s.used if facing is None else on(s, facing)
    p = s.point[m]
    d = np.linalg.norm(p - np.array(centre, float), axis=1) / r + (P.noise3(p, r * 0.5, seed) - 0.5) * 0.9
    return paint(s, m, colour, amount * np.clip((1 - d) * 1.8, 0, 1))


def holes(s, n, facing, x, y, seed=1, r=0.7):
    """Bullet holes: a dark dot with a bright chipped rim."""
    rng = np.random.default_rng(seed)
    m = on(s, facing)
    p = s.point[m]
    for _ in range(n):
        c = np.array((rng.uniform(*x), rng.uniform(*y)))
        d = np.linalg.norm(p[:, :2] - c, axis=1)
        k = r * rng.uniform(0.8, 1.3)
        paint(s, m, (190, 180, 160), 0.45 * np.clip((k * 2.2 - d) * 1.5, 0, 1))
        paint(s, m, (10, 9, 8), np.clip((k - d) * 4, 0, 1))
    return s


def rust(s, seed, amount=0.62):
    p = s.point[s.used]
    n = P.noise3(p, 9, seed) * 0.6 + P.noise3(p, 3, seed + 1) * 0.4
    return paint(s, s.used, (122, 66, 34), np.clip((n - amount) * 6, 0, 0.75))


def net(s, faces, hole=None, pitch=4.2, thick=0.5, plane=(0, 1)):
    """Chain link: everything between the wires of these faces becomes see-through."""
    m = s.used & np.isin(s.face, faces)
    p = s.point[m]
    x, y = p[:, plane[0]], p[:, plane[1]]
    a = np.abs(((x + y) / pitch) % 1 - 0.5) * pitch / math.sqrt(2)
    b = np.abs(((x - y) / pitch) % 1 - 0.5) * pitch / math.sqrt(2)
    wire = (a < thick / 2) | (b < thick / 2)
    if hole:
        d = np.hypot(x - hole[0], (y - hole[1]) * 0.75) + (P.noise3(p, 5, 3) - 0.5) * 9
        wire &= d > 12
    s.cut[m] = ~wire
    c = s.colour[m]
    c[b < thick / 2] *= 0.82                               # the strands behind
    s.colour[m] = c
    return s


def turn(axis, degrees):
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    return np.array({"x": ((1, 0, 0), (0, c, -s), (0, s, c)), "y": ((c, 0, s), (0, 1, 0), (-s, 0, c)), "z": ((c, -s, 0), (s, c, 0), (0, 0, 1))}[axis])
