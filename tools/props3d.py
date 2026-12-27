"""Turns the generated meshes of tools/generate/gen_props.py into the game's models: geometry, skin and maps. numpy + scipy.
tools/make/make_props.py says what is built with it.

Space: x left -> right seen from the front, y up, z back -> front, map units, the actor at the origin, y 0 = its floor
(the OBJ files' own space; drawn at their size in map units: MODELDEF's 1.2 undoes the engine's own shrinking).

A Shape is triangles with a texture position per corner and an Atlas with everything known about each texel: colour,
height, shine, roughness, glow, the point in space it lies on. Charts lie along the axes, so texels stay upright squares
like a sprite's pixels, DENSITY of them per unit: the marines' and zombies' pixel size.
"""
import json
import math
import os
import struct

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

from pngio import read_png, write_png
import toolpaths  # noqa: E402,F401  (gen_textures lives in tools/generate)

DENSITY = 1 / 0.38
AXES = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
# texture right and up for a face looking along each axis: as someone in front of it sees it
RIGHT = np.array([(0, 0, -1), (0, 0, 1), (1, 0, 0), (1, 0, 0), (1, 0, 0), (-1, 0, 0)], float)
UP = np.array([(0, 1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (0, 1, 0), (0, 1, 0)], float)


def picture(path):
    w, h, px = read_png(path)
    return np.array(px, np.uint8)


def load_glb(path):
    """(vertices, triangles, vertex colours 0-255 or None, uvs or None) of a one-mesh .glb."""
    d = open(path, "rb").read()
    n = struct.unpack("<I", d[12:16])[0]
    j, b = json.loads(d[20:20 + n]), d[28 + n:]
    kinds = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}

    def read(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        t, k = np.dtype(kinds[a["componentType"]]), {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.ndarray((a["count"], k), t, b, v.get("byteOffset", 0) + a.get("byteOffset", 0),
                          (v.get("byteStride", t.itemsize * k), t.itemsize)).copy()
    p = j["meshes"][0]["primitives"][0]
    at = p["attributes"]
    col = np.clip(read(at["COLOR_0"])[:, :3].astype(float), 0, 1) ** (1 / 2.2) * 255 if "COLOR_0" in at else None
    return (read(at["POSITION"]).astype(float), read(p["indices"]).reshape(-1, 3).astype(int), col,
            read(at["TEXCOORD_0"]).astype(float) if "TEXCOORD_0" in at else None)


def face_normals(v, f):
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    a = np.linalg.norm(n, axis=1)
    return n / np.maximum(a, 1e-12)[:, None], a / 2


def vertex_normals(v, f):
    n, a = face_normals(v, f)
    out = np.zeros_like(v)
    for k in range(3):
        np.add.at(out, f[:, k], n * a[:, None])
    return out / np.maximum(np.linalg.norm(out, axis=1), 1e-12)[:, None]


def weld(v, f, eps=1e-5):
    q, inv = np.unique(np.round(v / eps).astype(np.int64), axis=0, return_inverse=True)
    out = np.zeros((len(q), 3))
    out[inv.ravel()] = v
    f = inv.ravel()[f]
    return out, f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]


def outer_skin(v, f, views=64, size=420):
    """Only the triangles that can be seen from outside, all facing that way: such meshes have walls of two skins."""
    n, area = face_normals(v, f)
    rng = np.random.default_rng(3)
    m = np.ceil(area / area.sum() * 900000).astype(int) + 3
    who = np.repeat(np.arange(len(f)), m)
    u = rng.random((len(who), 2))
    u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
    t = v[f[who]]
    p = t[:, 0] + u[:, :1] * (t[:, 1] - t[:, 0]) + u[:, 1:] * (t[:, 2] - t[:, 0])
    c, r = (v.min(0) + v.max(0)) / 2, np.linalg.norm(np.ptp(v, axis=0)) / 2
    vote = np.zeros(len(f))
    for k in range(views):
        y = 1 - 2 * (k + 0.5) / views
        a = k * 2.399963
        d = np.array((np.cos(a) * (1 - y * y) ** 0.5, y, np.sin(a) * (1 - y * y) ** 0.5))
        right = np.cross((0, 1, 0), d)
        right /= np.linalg.norm(right)
        up = np.cross(d, right)
        x = (((p - c) @ right / r + 1) * size / 2).astype(int).clip(0, size - 1)
        w = (((p - c) @ up / r + 1) * size / 2).astype(int).clip(0, size - 1)
        best = np.full(size * size, -1)
        o = np.argsort(p @ d)
        best[(w * size + x)[o]] = who[o]
        seen = best[best >= 0]
        np.add.at(vote, seen, np.sign(n[seen] @ d))
    g = f[vote != 0].copy()
    g[vote[vote != 0] < 0] = g[vote[vote != 0] < 0][:, ::-1]
    return g


def thin_out(v, f, most):
    """Some meshes come back far heavier than asked for: the points of every cell of a grid become one, where the planes around
    them meet best. The grid is as fine as the number of triangles allows."""
    if len(f) <= most * 1.3:
        return v, f
    f = outer_skin(v, f)
    n, area = face_normals(v, f)
    plane = np.concatenate([n, -(n * v[f[:, 0]]).sum(1)[:, None]], 1)
    Q = np.zeros((len(v), 4, 4))
    for k in range(3):
        np.add.at(Q, f[:, k], plane[:, :, None] * plane[:, None, :] * area[:, None, None])
    weight = np.bincount(f.ravel(), np.repeat(area, 3), len(v)) + 1e-12

    def at(cell):
        _, inv = np.unique(np.floor((v - v.min(0)) / cell).astype(np.int64), axis=0, return_inverse=True)
        inv = inv.ravel()
        g = inv[f]
        g = g[(g[:, 0] != g[:, 1]) & (g[:, 1] != g[:, 2]) & (g[:, 0] != g[:, 2])]
        return inv, g[np.unique(np.sort(g, 1), axis=0, return_index=True)[1]]
    lo, hi = np.ptp(v, axis=0).max() / 600, np.ptp(v, axis=0).max() / 8
    for _ in range(14):
        mid = (lo * hi) ** 0.5
        lo, hi = (lo, mid) if len(at(mid)[1]) <= most else (mid, hi)
    inv, g = at(hi)
    m = inv.max() + 1
    q, w, mean = np.zeros((m, 4, 4)), np.bincount(inv, weight, m), np.zeros((m, 3))
    np.add.at(q, inv, Q)
    np.add.at(mean, inv, v * weight[:, None])
    mean /= w[:, None]
    A = q[:, :3, :3] + np.eye(3) * (0.05 * w)[:, None, None]
    x = np.linalg.solve(A, (-q[:, :3, 3] + mean * (0.05 * w)[:, None])[..., None])[..., 0]
    v = mean + np.clip(x - mean, -hi * 0.7, hi * 0.7)
    return v, g


def simplify(v, f, most, border=10.0):
    """Quadric edge collapse (Garland and Heckbert) down to at most `most` triangles: the cheapest edge first, each
    pair of points becoming the one point that keeps the planes around both best. Open edges are held in place by
    planes standing on them (`border` times as strong), and no collapse may turn a triangle over or squash one flat.
    The skin's colour and normal map come from the dense scan, so only the outline is lost."""
    import heapq
    if len(f) <= most:
        return v, f
    v, f = v.astype(float).copy(), [list(t) for t in f]
    n, area = face_normals(v, np.array(f))
    plane = np.concatenate([n, -(n * v[np.array(f)[:, 0]]).sum(1)[:, None]], 1)
    # each triangle's plane counts by the square root of its area, not the area: small parts (an armrest, a leaf) would
    # otherwise cost next to nothing to flatten away
    weight = np.sqrt(area / max(area.mean(), 1e-12))
    Q = np.zeros((len(v), 4, 4))
    for k in range(3):
        np.add.at(Q, np.array(f)[:, k], plane[:, :, None] * plane[:, None, :] * weight[:, None, None])
    edges = {}
    for i, t in enumerate(f):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            edges.setdefault((min(a, b), max(a, b)), []).append(i)
    for (a, b), fs in edges.items():                     # open edges: a plane through the edge, across its triangle
        if len(fs) != 1:
            continue
        e = v[b] - v[a]
        m = np.cross(e, n[fs[0]])
        L = np.linalg.norm(m)
        if L < 1e-12:
            continue
        m /= L
        p = np.append(m, -m @ v[a])
        K = np.outer(p, p) * border * (e @ e)
        Q[a] += K
        Q[b] += K
    faces_of = [set() for _ in range(len(v))]
    for i, t in enumerate(f):
        for a in t:
            faces_of[a].add(i)
    alive = [True] * len(f)
    keyed = {}
    for i, t in enumerate(f):
        if frozenset(t) in keyed:
            alive[i] = False
            for x in t:
                faces_of[x].discard(i)
        else:
            keyed[frozenset(t)] = i
    stamp = [0] * len(v)
    left = sum(alive)

    def best(a, b):
        """The places the pair may become, cheapest first: the plane-fitting point, either end, the middle."""
        q = Q[a] + Q[b]
        tries = [v[a], v[b], (v[a] + v[b]) / 2]
        try:
            x = np.linalg.solve(q[:3, :3] + np.eye(3) * 1e-12 * np.trace(q[:3, :3]), -q[:3, 3])
            if np.linalg.norm(x - tries[2]) <= np.linalg.norm(v[a] - v[b]) * 2:
                tries.append(x)
        except np.linalg.LinAlgError:
            pass
        return sorted(((max(float(np.append(p, 1) @ q @ np.append(p, 1)), 0.0), k, p) for k, p in enumerate(tries)),
                      key=lambda c: c[0])

    heap, tie = [], 0
    for a, b in edges:
        c = best(a, b)
        tie += 1
        heap.append((c[0][0], tie, a, b, 0, 0, c))
    heapq.heapify(heap)

    def normal(t, moved=None, to=None):
        p = [to if (moved is not None and x in moved) else v[x] for x in t]
        return np.cross(p[1] - p[0], p[2] - p[0])

    def keeps(a, b, p, around):
        """Nothing around turned over or squashed to a sliver."""
        for i in around:
            before, after = normal(f[i]), normal(f[i], (a, b), p)
            la, lb = np.linalg.norm(before), np.linalg.norm(after)
            if lb < 1e-4 * la or before @ after <= 0:
                return False
        return True

    while left > most and heap:
        c, _, a, b, sa, sb, cands = heapq.heappop(heap)
        if stamp[a] != sa or stamp[b] != sb:
            continue
        shared = faces_of[a] & faces_of[b]
        around = (faces_of[a] | faces_of[b]) - shared
        ok = [k for k, cand in enumerate(cands) if keeps(a, b, cand[2], around)]
        if not ok:
            continue
        k = ok[0]
        if k and heap and cands[k][0] > heap[0][0]:      # the cheap places don't work: wait its turn at the true cost
            tie += 1
            heapq.heappush(heap, (cands[k][0], tie, a, b, sa, sb, cands[k:]))
            continue
        p = cands[k][2]
        v[a] = p
        Q[a] += Q[b]

        def kill(i):
            nonlocal left
            alive[i] = False
            left -= 1
            if keyed.get(frozenset(f[i])) == i:
                del keyed[frozenset(f[i])]
            for x in f[i]:
                faces_of[x].discard(i)
        for i in shared:
            kill(i)
        for i in list(faces_of[b]):                      # the scans aren't closed, clean surfaces: a triangle that comes to
            if keyed.get(frozenset(f[i])) == i:          # lie on the same three points as another goes
                del keyed[frozenset(f[i])]
            f[i] = [a if x == b else x for x in f[i]]
            faces_of[b].discard(i)
            faces_of[a].add(i)
            if frozenset(f[i]) in keyed:
                alive[i] = False
                left -= 1
                for x in f[i]:
                    faces_of[x].discard(i)
            else:
                keyed[frozenset(f[i])] = i
        faces_of[b] = set()
        stamp[a] += 1
        stamp[b] += 1
        for x in {x for i in faces_of[a] for x in f[i]} - {a}:
            lo, hi = (a, x) if a < x else (x, a)
            c2 = best(lo, hi)
            tie += 1
            heapq.heappush(heap, (c2[0][0], tie, lo, hi, stamp[lo], stamp[hi], c2))
    g = np.array([t for t, ok in zip(f, alive) if ok], int)
    used = np.unique(g)
    remap = np.zeros(len(v), int)
    remap[used] = np.arange(len(used))
    return v[used], remap[g]


def tri_budget(size):
    """How many triangles a prop of this size (map units: width, height, depth) may have: a hand's width of item a few
    hundred, a chair or cabinet about a thousand, a vehicle more."""
    big = max(s for s in size if s)
    return int(min(max(MIN_TRIS, TRIS_PER_UNIT * big), MAX_TRIS if big < 150 else MAX_TRIS_LARGE))


MIN_TRIS, TRIS_PER_UNIT, MAX_TRIS, MAX_TRIS_LARGE = 300, 24, 1800, 3000


class Scan:
    """A generated mesh, turned and scaled to its size in the game."""

    def __init__(self, folder, name, size, turn=None, base=0.0, centre=(0, 0), most=None):
        """size: (width, height, depth) in map units; a None follows the others. turn: degrees about the upright axis, None =
        found by comparing it with its picture. most: its triangles at most (None: tri_budget of its size)."""
        p = os.path.join(folder, name)
        self.name, self.folder = name, folder
        self.v, self.f, _, _ = load_glb(p + "_dense.glb")
        lv, lf, _, uv = load_glb(p + "_light.glb")
        # the surface as a cloud of coloured points: every texel of the generator's own pictures
        n, _ = face_normals(lv, lf)
        colour = picture(p + "_colour.png")[..., :3].astype(float)
        H, W = colour.shape[:2]
        at, pts, nor = [], [], []
        for t, q, m in zip((uv * (W, H))[lf], lv[lf], n):
            x0, y0 = np.floor(t.min(0)).astype(int)
            x1, y1 = np.ceil(t.max(0)).astype(int) + 1
            gx, gy = np.meshgrid(np.arange(max(x0, 0), min(x1, W)) + 0.5, np.arange(max(y0, 0), min(y1, H)) + 0.5)
            a, b, c = t
            det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(det) < 1e-9 or not gx.size:
                continue
            w1 = ((gx - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (gy - a[1])) / det
            w2 = ((b[0] - a[0]) * (gy - a[1]) - (gx - a[0]) * (b[1] - a[1])) / det
            ok = (w1 >= 0) & (w2 >= 0) & (w1 + w2 <= 1)
            at.append(np.stack([gy[ok], gx[ok]], -1).astype(int))
            pts.append(q[0] + w1[ok][:, None] * (q[1] - q[0]) + w2[ok][:, None] * (q[2] - q[0]))
            nor.append(np.repeat(m[None], ok.sum(), 0))
        at, self.p, self.pn = np.concatenate(at), np.concatenate(pts), np.concatenate(nor)
        self.col = colour[at[:, 0], at[:, 1]]
        self.metal = picture(p + "_metal.png")[at[:, 0], at[:, 1], 0] / 255.0
        self.rough = picture(p + "_rough.png")[at[:, 0], at[:, 1], 0] / 255.0
        self.lv, self.lf = weld(lv, lf)
        self.lv, self.lf = thin_out(self.lv, self.lf, 8000 if "truck" in name else 5000)
        self.lv, self.lf = simplify(self.lv, self.lf, tri_budget(size) if most is None else most)
        self.match()
        turn = self.facing() if turn is None else turn
        self.turn = turn
        m = rotation(turn)
        lo, hi = (self.lv @ m.T).min(0), (self.lv @ m.T).max(0)
        have = [(s / d if s else None) for s, d in zip(size, hi - lo)]
        some = [h for h in have if h]
        k = np.array([h if h else sum(some) / len(some) for h in have])
        mid = np.array(((lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2))
        off = np.array((centre[0], base, centre[1]))
        self.v, self.lv, self.p = [(q @ m.T - mid) * k + off for q in (self.v, self.lv, self.p)]
        self.pn = self.pn @ m.T / k
        self.pn /= np.linalg.norm(self.pn, axis=1)[:, None]
        self.n = vertex_normals(self.v, self.f)
        self.tree, self.deep = cKDTree(self.p), cKDTree(self.v)

    def match(self):
        """The generator's colours come out too dark: brought to the brightness of the picture it worked from."""
        path = os.path.join(self.folder, "..", "cut", self.name + ".png")
        c = picture(path)[::4, ::4, :3].astype(float)
        c = c[c.max(-1) > 6]
        lum = lambda a: a @ (0.3, 0.59, 0.11)
        want, have = np.percentile(lum(c), (25, 50, 75, 95)), np.percentile(lum(self.col), (25, 50, 75, 95))
        g = np.clip(np.mean(want) / max(np.mean(have), 1), 0.8, 2.2)
        self.gain = g
        self.col = 255 * (1 - (1 - np.clip(self.col / 255, 0, 1)) ** g) if g > 1 else self.col * g

    def facing(self):
        """Which quarter turn makes it look like the picture it came from (drawn from yaw 32, pitch 24)."""
        cut = picture(os.path.join(self.folder, "..", "cut", self.name + ".png"))[..., :3].astype(float)
        ys, xs = np.nonzero(cut.max(-1) > 6)
        cut = cut[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        N = 48

        def small(img):
            s = max(img.shape[:2])
            sq = np.zeros((s, s, 3))
            y, x = (s - img.shape[0]) // 2, (s - img.shape[1]) // 2
            sq[y:y + img.shape[0], x:x + img.shape[1]] = img
            i = ((np.arange(N) + 0.5) * s / N).astype(int)
            return ndimage.gaussian_filter(sq, (s / N / 2, s / N / 2, 0))[i][:, i]
        want = small(cut)
        i = np.random.default_rng(1).integers(0, len(self.p), 150000)
        p, c = self.p[i], self.col[i]
        best = []
        for turn in range(0, 360, 90):
            q = p @ rotation(turn + 32, 24).T
            xy = (q[:, :2] - q[:, :2].min(0)) / np.ptp(q[:, :2], axis=0).max() * 199
            h, w = int(xy[:, 1].max()) + 1, int(xy[:, 0].max()) + 1
            img, o = np.zeros((h, w, 3)), np.argsort(q[:, 2])
            img[h - 1 - xy[o, 1].astype(int), xy[o, 0].astype(int)] = c[o]
            best.append((round(np.abs(small(img) - want).mean(), 1), turn))
        self.fits = sorted(best)
        return self.fits[0][1]

    def look(self, p, n, radius):
        """Colour, normal, metal, roughness at points p whose surface looks along n."""
        d, i = self.tree.query(p, k=16)
        w = np.exp(-(d / radius) ** 2) + 1e-9
        w *= np.clip((self.pn[i] * n[:, None]).sum(-1), 0, 1) ** 2 + 1e-4
        w /= w.sum(1, keepdims=True)
        col, metal, rough = [(a[i] * (w[..., None] if a.ndim == 2 else w)).sum(1) for a in (self.col, self.metal, self.rough)]
        d, i = self.deep.query(p, k=6)
        w = np.exp(-(d / radius) ** 2) + 1e-9
        w *= np.clip((self.n[i] * n[:, None]).sum(-1), 0, 1) ** 2 + 1e-4
        return col, (self.n[i] * w[..., None]).sum(1), metal, rough


def rotation(yaw, pitch=0):
    a, b = math.radians(yaw), math.radians(pitch)
    return np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]]) @ np.array(
        [[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])


class Shape:
    """Triangles (v, f), a texture position per triangle corner (uv, in texels of its atlas), the texels."""

    def __init__(self, v, f, paint, density=DENSITY):
        """paint(points, normals) -> dict of arrays per point: colour (0-255), and optionally normal, metal, rough, glow."""
        self.v, self.f = v, f
        n, area = face_normals(v, f)
        keep = area > 1e-9
        self.f, n = f[keep], n[keep]
        self.d = density
        self.part = np.zeros(len(self.f), int)          # for moving parts of it
        label = self.labels(n)
        self.axis = label
        charts = self.charts(label)
        self.uv = np.zeros((len(self.f), 3, 2))
        sizes = []
        for c in range(charts.max() + 1):
            m = charts == c
            a = label[m][0]
            q = v[self.f[m]]
            st = np.stack([q @ RIGHT[a], -(q @ UP[a])], -1) * density
            st -= np.floor(st.reshape(-1, 2).min(0))
            self.uv[m] = st
            sizes.append(np.ceil(st.reshape(-1, 2).max(0)).astype(int) + 1)
        self.place(charts, np.array(sizes))
        self.fill(paint, n)

    def labels(self, n):
        score = n @ AXES.T
        label = score.argmax(1)
        edges = self.neighbours()
        for _ in range(6):                                 # small patches join what surrounds them
            votes = np.zeros((len(n), 6))
            for a, b in (edges, edges[::-1]):
                np.add.at(votes, (a, label[b]), 1)
            votes[score < 0.35] = -1
            votes[np.arange(len(n)), label] += 0.9
            best = votes.argmax(1)
            if (best == label).all():
                break
            label = best
        return label

    def neighbours(self):
        e = np.sort(np.concatenate([self.f[:, [0, 1]], self.f[:, [1, 2]], self.f[:, [2, 0]]]), axis=1)
        who = np.tile(np.arange(len(self.f)), 3)
        o = np.lexsort((e[:, 1], e[:, 0]))
        e, who = e[o], who[o]
        same = (e[1:] == e[:-1]).all(1)
        return np.array([who[:-1][same], who[1:][same]])

    def charts(self, label):
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        a, b = self.neighbours()
        m = label[a] == label[b]
        g = coo_matrix((np.ones(m.sum()), (a[m], b[m])), (len(label),) * 2)
        return connected_components(g, directed=False)[1]

    def place(self, charts, sizes):
        pad = 1
        total = ((sizes + 2 * pad).prod(1)).sum()
        W = 32
        while W * W < total * 1.15 or W < sizes[:, 0].max() + 2 * pad:
            W *= 2
        x = y = shelf = 0
        at = np.zeros_like(sizes)
        for c in np.argsort(-sizes[:, 1], kind="stable"):
            w, h = sizes[c] + 2 * pad
            if x + w > W:
                x, y, shelf = 0, y + shelf, 0
            at[c] = x + pad, y + pad
            x += w
            shelf = max(shelf, h)
        H = 1
        while H < y + shelf:
            H *= 2
        self.W, self.H = W, H
        self.uv += at[charts][:, None]

    def fill(self, paint, n):
        """Finds each texel's triangle and point in space, then asks paint what is there."""
        W, H = self.W, self.H
        best = np.full((H, W), 9.0)                        # how far outside its triangle a texel lies
        self.point, self.normal = np.zeros((H, W, 3)), np.zeros((H, W, 3))
        self.face = np.full((H, W), -1)
        for i, (t, q) in enumerate(zip(self.uv, self.v[self.f])):
            x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0)
            x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 1, (W, H))
            gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
            a, b, c = t
            det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(det) < 1e-9:
                continue
            w1 = ((gx - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (gy - a[1])) / det
            w2 = ((b[0] - a[0]) * (gy - a[1]) - (gx - a[0]) * (b[1] - a[1])) / det
            w = np.stack([1 - w1 - w2, w1, w2], -1)
            cl = np.clip(w, 0, None)
            cl /= cl.sum(-1, keepdims=True)
            s = cl @ t
            out = np.hypot(s[..., 0] - gx, s[..., 1] - gy)
            sub = best[y0:y1, x0:x1]
            m = (out < sub - 1e-9) & (out < 1.5)
            sub[m] = out[m]
            self.point[y0:y1, x0:x1][m] = (cl @ q)[m]
            self.normal[y0:y1, x0:x1][m] = n[i]
            self.face[y0:y1, x0:x1][m] = i
        self.used = self.face >= 0
        got = paint(self.point[self.used], self.normal[self.used])
        self.colour, self.bump = np.zeros((H, W, 3)), self.normal.copy()
        self.metal, self.rough = np.zeros((H, W)), np.full((H, W), 0.7)
        self.glow = np.zeros((H, W))
        self.colour[self.used] = got["colour"]
        for key, to in (("normal", self.bump), ("metal", self.metal), ("rough", self.rough), ("glow", self.glow)):
            if key in got:
                to[self.used] = got[key]
        self.cut = np.zeros((H, W), bool)                  # texels left out (see-through)

    def copy(self):
        o = object.__new__(Shape)
        o.__dict__ = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in self.__dict__.items()}
        return o

    def where(self):
        """Points all over it, where it is now (parts move after their texels were found)."""
        t = self.v[self.f]
        area = face_normals(self.v, self.f)[1]
        n = np.maximum((area * 1.5).astype(int), 1)
        i = np.repeat(np.arange(len(t)), n)
        u = np.random.default_rng(3).random((len(i), 2))
        u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
        return t[i, 0] + u[:, :1] * (t[i, 1] - t[i, 0]) + u[:, 1:] * (t[i, 2] - t[i, 0])

    def moved(self, turn=None, at=(0, 0, 0), by=(0, 0, 0), scale=None):
        """turn: a matrix, about the point at; the atlas is shared."""
        o = object.__new__(Shape)
        o.__dict__ = dict(self.__dict__)
        v = self.v - at
        if scale is not None:
            v = v * scale
        if turn is not None:
            v = v @ np.asarray(turn).T
        o.v = v + at + np.asarray(by, float)
        return o

    def cut_by(self, n, d):
        """(the part where n . p > d, the rest): triangles split along the plane, the atlas shared."""
        n = np.asarray(n, float)
        h = self.v[self.f] @ n - d
        out = []
        for sign in (1, -1):
            q, uv = self.v[self.f], self.uv
            s = h * sign
            full = (s >= 0).all(1)
            V, U = [q[full]], [uv[full]]
            for i in np.nonzero(~full & (s > 0).any(1))[0]:
                pts, us = [], []
                for k in range(3):
                    a, b = k, (k + 1) % 3
                    if s[i, a] >= 0:
                        pts.append(q[i, a]); us.append(uv[i, a])
                    if (s[i, a] >= 0) != (s[i, b] >= 0):
                        t = s[i, a] / (s[i, a] - s[i, b])
                        pts.append(q[i, a] + t * (q[i, b] - q[i, a])); us.append(uv[i, a] + t * (uv[i, b] - uv[i, a]))
                for k in range(1, len(pts) - 1):
                    V.append(np.array([[pts[0], pts[k], pts[k + 1]]])); U.append(np.array([[us[0], us[k], us[k + 1]]]))
            o = object.__new__(Shape)
            o.__dict__ = dict(self.__dict__)
            q, o.uv = np.concatenate(V), np.concatenate(U)
            o.v, inv = np.unique(np.round(q.reshape(-1, 3), 5), axis=0, return_inverse=True)
            o.f = inv.ravel().reshape(-1, 3)
            out.append(o)
        return out

    def block(self, x=None, y=None, z=None):
        """(what lies inside the box of ranges, the list of pieces outside it)."""
        inside, rest = self, []
        for k, r in enumerate((x, y, z)):
            n = np.eye(3)[k]
            for lim, sign in ((r[0], 1), (r[1], -1)) if r else ():
                if lim is not None:
                    inside, out = inside.cut_by(n * sign, lim * sign)
                    if len(out.f):
                        rest.append(out)
        return inside, rest

    def without(self, x=None, y=None, z=None):
        return self.block(x, y, z)[1]


# ---------------------------------------------------------------- exact geometry with drawn surfaces

class Build:
    """Boxes, tubes and plates in map units, each covered with a drawn surface (references/textures/surface/, tools/
    gen_textures.py) at the same texel size as the scans."""
    # surface: (metal, roughness)
    FEEL = {"steel_brushed": (0.8, 0.35), "steel_grey": (0.3, 0.55), "steel_black": (0.3, 0.6), "steel_rust": (0.3, 0.95),
            "steel_galvanised": (0.8, 0.5), "enamel_white": (0.1, 0.3), "pipe_green": (0.3, 0.6), "granite_black": (0, 0.25),
            "stone_cream": (0, 0.3), "elevator_leaf": (0.8, 0.35), "blast_door": (0.5, 0.6), "steel_door": (0.3, 0.55),
            "mirror_dusty": (0.6, 0.12), "mirror_cracked": (0.6, 0.12), "mirror_shattered": (0.4, 0.3), "sign_blue": (0.2, 0.45),
            "acrylic_lit": (0, 0.3), "glass_dark": (0, 0.15), "laminate_cream": (0, 0.45), "laminate_green": (0, 0.45),
            "cabinet_grey": (0.3, 0.45), "steel_white": (0.1, 0.4), "fabric_blue": (0, 0.95), "laminate_charcoal": (0, 0.5),
            "whiteboard_face": (0, 0.25), "blind_fabric": (0, 0.9), "sign_yellow": (0.1, 0.35), "acid_green": (0, 0.08),
            "epoxy_white": (0, 0.35), "concrete_pale": (0, 0.8), "tentacle_flesh": (0, 0.25)}
    # the part of the picture that is the surface itself (u0, v0, u1, v1): the generator likes to show edges and walls around it
    CROP = {"acrylic_lit": (.14, .14, .86, .86), "blast_door": (.045, .045, .945, .985), "glass_dark": (.1, .1, .9, .9), "granite_black": (0, .5, 1, .9),
            "laminate_green": (.2, .05, .5, .9), "locker_inside": (.22, .02, .82, .95), "pipe_green": (.14, .14, .84, .84), "steel_black": (.1, .1, .9, .9),
            "steel_door": (.045, .01, .975, .98), "wood_door": (.055, .035, .945, .98), "enamel_white": (.1, .1, .9, .9), "steel_grey": (.12, .12, .88, .88),
            "mirror_dusty": (.05, .05, .95, .95), "crate_inside": (.12, .12, .88, .88), "drawer_inside": (.16, .12, .84, .88), "box_rations": (.13, .12, .88, .9),
            "food_shelf": (.1, .05, .9, 1), "elevator_leaf": (.1, .02, .9, .98), "stone_cream": (0, 0, 1, .92), "steel_rust": (0, .25, 1, 1),
            "cabinet_grey": (.1, .1, .9, .9), "steel_white": (.06, .05, .95, .95), "laminate_charcoal": (.02, .05, .98, .9), "sign_yellow": (.08, .08, .92, .92),
            "acid_green": (.02, .04, .40, .42), "epoxy_white": (.04, .06, .7, .85), "tentacle_flesh": (.08, .08, .92, .92), "concrete_pale": (.05, .05, .95, .95)}   # the drawing's glossy edge, away from the swirl it puts in the middle
    # plain sheets: light and dark sides evened out, or every plate cut from them would shade differently
    EVEN = ("acrylic_lit", "granite_black", "laminate_green", "laminate_cream", "pipe_green", "steel_black", "enamel_white", "steel_grey", "steel_brushed",
            "steel_galvanised", "stone_cream", "steel_rust", "cabinet_grey", "sign_yellow", "steel_white", "laminate_charcoal", "fabric_blue", "blind_fabric", "epoxy_white", "concrete_pale", "tentacle_flesh")
    # smooth liquids: (blur, contrast): the picture blurred (sigma = blur x its size) down to soft light and dark patches,
    # their difference from the mean colour then scaled by contrast; streaks and highlights drawn into it go
    CALM = {"acid_green": (0.07, 1.8)}
    pictures = {}

    def __init__(self, density=DENSITY):
        self.d, self.patches = density, []
        self.seed = 1

    @classmethod
    def surface(cls, name):
        if name not in cls.pictures:
            from sprite_dirs import ROOT
            folder = os.path.join(ROOT, "references", "textures", "surface")
            a = picture(os.path.join(folder, name + ".png"))[..., :3].astype(float)
            if name in cls.CROP:
                u0, v0, u1, v1 = cls.CROP[name]
                a = a[int(v0 * a.shape[0]):int(v1 * a.shape[0]), int(u0 * a.shape[1]):int(u1 * a.shape[1])]
            if name in cls.EVEN:
                lum = a @ (0.3, 0.59, 0.11)
                big = ndimage.gaussian_filter(lum, min(lum.shape) / 8, mode="mirror")
                a = np.clip(a * (lum.mean() / np.maximum(big, 4))[..., None], 0, 255)
            if name in cls.CALM:
                blur, contrast = cls.CALM[name]
                a = ndimage.gaussian_filter(a, (blur * min(a.shape[:2]),) * 2 + (0,), mode="wrap")
                mean = a.reshape(-1, 3).mean(0)
                a = np.clip(mean + (a - mean) * contrast, 0, 255)
            cls.pictures[name] = a
        return cls.pictures[name]

    def patch(self, at, w, h, skin, nu=1, nv=1, span=None, part=None, gain=1.0, tint=None, glow=0.0, normal=None, flip=False):
        """at(u, v) -> points: u 0..1 left to right, v 0..1 top to bottom as seen from outside; w x h units big.
        skin: a surface's name or a colour; span: units its picture covers (None = fitted to the patch);
        part: (u0, v0, u1, v1) of the picture to use when fitted."""
        self.patches.append(dict(at=at, w=w, h=h, skin=skin, nu=nu, nv=nv, span=span, part=part, gain=gain, tint=tint, glow=glow, flip=flip))
        return self

    def quad(self, a, b, c, skin, **k):
        """Corners: top left, top right, bottom left, seen from outside."""
        a, b, c = [np.array(q, float) for q in (a, b, c)]
        return self.patch(lambda u, v: a + u[..., None] * (b - a) + v[..., None] * (c - a), np.linalg.norm(b - a), np.linalg.norm(c - a), skin, **k)

    def box(self, x, y, z, skin, span=40, front=None, back=None, top=None, bottom=None, sides=None, skip="", **k):
        """x, y, z: ranges. A side's own skin is fitted to it (or a (skin, options) pair)."""
        (x0, x1), (y0, y1), (z0, z1) = x, y, z
        for key, own, q in (("f", front, ((x0, y1, z1), (x1, y1, z1), (x0, y0, z1))), ("b", back, ((x1, y1, z0), (x0, y1, z0), (x1, y0, z0))),
                            ("t", top, ((x0, y1, z0), (x1, y1, z0), (x0, y1, z1))), ("u", bottom, ((x0, y0, z1), (x1, y0, z1), (x0, y0, z0))),
                            ("l", sides, ((x0, y1, z0), (x0, y1, z1), (x0, y0, z0))), ("r", sides, ((x1, y1, z1), (x1, y1, z0), (x1, y0, z1)))):
            if key in skip:
                continue
            o = dict(k)
            if own is None:
                o.update(skin=skin, span=span)
            elif isinstance(own, tuple):
                o.update(skin=own[0], **own[1])
            else:
                o.update(skin=own, span=None)
            self.quad(*q, **o)
        return self

    def tube(self, a, b, r, skin, r2=None, sides=10, caps=True, span=24, **k):
        """A cylinder from a to b (r2: radius at b)."""
        a, b = np.array(a, float), np.array(b, float)
        r2 = r if r2 is None else r2
        ax = (b - a) / np.linalg.norm(b - a)
        s = np.cross(ax, (0, 0, 1) if abs(ax[2]) < 0.9 else (0, 1, 0))
        s /= np.linalg.norm(s)
        t = np.cross(ax, s)

        def at(u, v):
            w = u * 2 * math.pi
            rr = (r2 + (r - r2) * v)[..., None]
            return b + v[..., None] * (a - b) + rr * (np.cos(w)[..., None] * s + np.sin(w)[..., None] * t)
        self.patch(at, 2 * math.pi * max(r, r2), np.linalg.norm(b - a), skin, nu=sides, span=span, **k)
        if caps:
            for c, rr, d in ((b, r2, 1), (a, r, -1)):
                if rr > 0:
                    self.disc(c, ax * d, rr, skin, sides, span, **k)
        return self

    def disc(self, c, n, r, skin, sides=10, span=24, **k):
        c, n = np.array(c, float), np.array(n, float)
        s = np.cross(n, (0, 0, 1) if abs(n[2]) < 0.9 else (0, 1, 0))
        s /= np.linalg.norm(s)
        t = np.cross(n, s)

        def at(u, v):                                      # a square grid pushed onto the disc's outline
            x, y = u * 2 - 1, v * 2 - 1
            m = np.maximum(np.maximum(abs(x), abs(y)), 1e-9)
            f = r * m / np.maximum(np.hypot(x, y), 1e-9)
            return c + (x * f)[..., None] * s - (y * f)[..., None] * -t * -1
        n4 = max(2, sides // 4)
        return self.patch(at, 2 * r, 2 * r, skin, nu=n4, nv=n4, span=span, **k)

    def shape(self, colours=64, sharp=0.5, seed=None):
        """The Shape of it all."""
        from gen_textures import resize
        d, s = self.d, object.__new__(Shape)
        s.d = d
        rng = np.random.default_rng(self.seed if seed is None else seed)
        sizes = np.array([(max(1, round(p["w"] * d)), max(1, round(p["h"] * d))) for p in self.patches])
        s.uv = np.zeros((0, 3, 2))
        holder = object.__new__(Shape)
        holder.uv = np.zeros((len(sizes), 3, 2))
        holder.place(np.arange(len(sizes)), sizes)
        at = holder.uv[:, 0].astype(int)
        W, H = s.W, s.H = holder.W, holder.H
        s.point, s.normal, s.colour = np.zeros((H, W, 3)), np.zeros((H, W, 3)), np.zeros((H, W, 3))
        s.metal, s.rough, s.glow = np.zeros((H, W)), np.full((H, W), 0.7), np.zeros((H, W))
        s.used, s.cut, s.face = np.zeros((H, W), bool), np.zeros((H, W), bool), np.full((H, W), -1)
        V, F, U, count, nf = [], [], [], 0, 0
        big = {}
        for i, (p, (w, h), (x, y)) in enumerate(zip(self.patches, sizes, at)):
            u, v = np.meshgrid(np.linspace(0, 1, p["nu"] + 1), np.linspace(0, 1, p["nv"] + 1))
            q = p["at"](u, v).reshape(-1, 3)
            uv = np.stack([x + u * w, y + v * h], -1).reshape(-1, 2)
            n = p["nu"] + 1
            k = (np.arange(p["nv"])[:, None] * n + np.arange(p["nu"])).ravel()
            f = np.concatenate([np.stack([k, k + n, k + n + 1], 1), np.stack([k, k + n + 1, k + 1], 1)])
            V.append(q); F.append(f + count); U.append(uv[f]); count += len(q)
            gu, gv = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
            sl = (slice(y, y + h), slice(x, x + w))
            s.point[sl] = p["at"](gu, gv)
            e = 0.01
            du = p["at"](np.clip(gu + e, 0, 1), gv) - p["at"](np.clip(gu - e, 0, 1), gv)
            dv = p["at"](gu, np.clip(gv + e, 0, 1)) - p["at"](gu, np.clip(gv - e, 0, 1))
            nn = np.cross(dv, du)
            s.normal[sl] = nn / np.maximum(np.linalg.norm(nn, axis=-1), 1e-9)[..., None]
            s.used[sl], s.face[sl] = True, nf
            nf += 1
            if isinstance(p["skin"], str):
                src = self.surface(p["skin"])
                if p["part"]:
                    a, b, c, e2 = p["part"]
                    src = src[int(b * src.shape[0]):int(e2 * src.shape[0]), int(a * src.shape[1]):int(c * src.shape[1])]
                if p["span"]:
                    key = (p["skin"], p["span"])
                    if key not in big:
                        m = max(8, round(p["span"] * d))
                        c = resize(src, m, max(8, round(m * src.shape[0] / src.shape[1])))
                        big[key] = c + (c - ndimage.gaussian_filter(c, (1.2, 1.2, 0))) * sharp
                    c = big[key]
                    c = np.concatenate([c, c[:, ::-1]], 1)                   # mirrored: no seam
                    c = np.concatenate([c, c[::-1]], 0)
                    oy, ox = rng.integers(0, c.shape[0]), rng.integers(0, c.shape[1])
                    c = c[(np.arange(h) + oy) % c.shape[0]][:, (np.arange(w) + ox) % c.shape[1]]
                else:
                    c = resize(src, w, h)
                    c = c + (c - ndimage.gaussian_filter(c, (1.2, 1.2, 0))) * sharp
                s.metal[sl], s.rough[sl] = self.FEEL.get(p["skin"], (0.0, 0.8))
            else:
                c = np.zeros((h, w, 3)) + p["skin"] + rng.normal(0, 3, (h, w, 1))
            if p["flip"]:
                c = c[:, ::-1]
            if p["tint"] is not None:
                c = c * np.array(p["tint"], float)
            s.colour[sl] = np.clip(c * p["gain"], 0, 255)
            s.glow[sl] = p["glow"]
        s.v, s.f, s.uv = np.concatenate(V), np.concatenate(F), np.concatenate(U)
        ok = face_normals(s.v, s.f)[1] > 1e-7
        s.f, s.uv = s.f[ok], s.uv[ok]
        s.axis = np.arange(nf) % 6
        s.bump = s.normal.copy()
        if colours:
            s.colour[s.used] = quantise(s.colour[s.used], colours)
        return s


def scanned(scan, density=DENSITY, change=None):
    """A Shape of a generated mesh."""
    def paint(p, n):
        col, nn, metal, rough = scan.look(p, n, 0.45 / density)
        nn /= np.maximum(np.linalg.norm(nn, axis=1), 1e-9)[:, None]
        return {"colour": col, "normal": nn, "metal": metal, "rough": rough}
    return Shape(scan.lv, scan.lf, paint, density)


# ---------------------------------------------------------------- finishing

def crispen(s, sharp=0.6, colours=64, gain=1.0, life=1.10):
    """The marines' finish on a skin: sharpened, a touch more contrast and colour, few colours."""
    c, u = s.colour, s.used.astype(float)
    same = s.axis[np.maximum(s.face, 0)]
    blur = np.zeros_like(c)
    for a in range(6):                                     # not across chart edges of another direction
        m = (s.used & (same == a)).astype(float)
        if not m.any():
            continue
        w = ndimage.gaussian_filter(m, 1.2)
        g = np.stack([ndimage.gaussian_filter(c[..., k] * m, 1.2) for k in range(3)], -1) / np.maximum(w, 1e-6)[..., None]
        blur[m > 0] = g[m > 0]
    c = c + (c - blur) * sharp
    grey = c.mean(-1, keepdims=True)
    c = np.clip((grey + (c - grey) * life) * gain, 0, 255)
    px = c[s.used]
    if colours:
        c[s.used] = quantise(px, colours)
    s.colour = np.where(s.used[..., None], c, s.colour)
    return s


def quantise(px, n):
    rng = np.random.default_rng(5)
    some = px[rng.integers(0, len(px), min(6000, len(px) * 2))]
    k = some[rng.choice(len(some), min(n, len(some)), replace=False)].copy()
    for _ in range(12):
        i = cKDTree(k).query(some)[1]
        for j in range(len(k)):
            m = i == j
            if m.any():
                k[j] = some[m].mean(0)
    return k[cKDTree(k).query(px)[1]]


def noise3(p, scale, seed):
    """Smooth noise 0..1 in space."""
    g = np.random.default_rng(seed).random((20, 20, 20))
    return ndimage.map_coordinates(g, (p / scale).T, order=1, mode="grid-wrap")


def cracks(s, stage, seed, size=None, dark=0.42):
    """Damage (stage 1-3) drawn into a copy: fracture lines that keep their place, spread and widen stage by stage."""
    o = s.copy()
    p = s.point[s.used]
    span = np.ptp(s.v, axis=0).max()
    size = size or max(6.0, span * 0.24)
    rng = np.random.default_rng(seed)
    q = p + (np.stack([noise3(p, size * 0.22, seed + k) for k in range(3)], -1) - 0.5) * size * 0.8
    lo, hi = p.min(0) - size, p.max(0) + size
    cells = rng.random((max(12, int(np.prod((hi - lo) / size))), 3)) * (hi - lo) + lo
    d = cKDTree(cells).query(q, k=2)[0]
    edge = (d[:, 1] - d[:, 0]) / 2 * s.d                    # texels to the nearest fracture line
    where = noise3(p, size * 0.9, seed + 9) * 0.65 + noise3(p, size * 0.3, seed + 10) * 0.35
    rank = np.searchsorted(np.sort(where), where) / len(where)
    reach = (0.30, 0.52, 0.80)[stage - 1] - rank
    half = np.clip(reach * 4, 0, 1) * (0.40, 0.48, 0.60)[stage - 1]
    deep = np.clip((half + 0.35 - edge) / 0.5, 0, 1) * (half > 0.05)
    lip = np.clip(1.6 - edge, 0, 1) * (reach > 0.05) * (1 - deep)
    c = o.colour[s.used]
    c = c * (1 + 0.14 * lip)[:, None]
    c = c * (1 - (1 - dark) * deep)[:, None] * (1 - 0.35 * (edge < half * 0.5))[:, None]
    o.colour[s.used] = np.clip(c, 0, 255)
    o.glow[s.used] = o.glow[s.used] * (1 - deep)
    o.rough[s.used] = np.maximum(o.rough[s.used], deep)
    o.dent = np.zeros(s.used.shape)
    o.dent[s.used] = deep
    return o


def shade_of(s, around=None):
    """Ambient occlusion per texel: how much of the thing itself stands before the surface."""
    p, n = s.point[s.used], s.normal[s.used]
    everything = p if around is None else around
    span = np.ptp(everything, axis=0).max()
    cell = span / 56
    lo = everything.min(0) - 6 * cell
    dims = (np.ptp(everything, axis=0) / cell).astype(int) + 13
    g = np.zeros(dims)
    i = ((everything - lo) / cell).astype(int)
    g[tuple(i.T)] = 1
    out = np.zeros(len(p))
    for r, w in ((1.5, 0.45), (3.5, 0.35)):
        b = ndimage.gaussian_filter(g, r * 0.8)
        near = ndimage.map_coordinates(b, ((p + n * r * cell * 1.3 - lo) / cell - 0.5).T, order=1)
        out += w * np.clip(near / 0.30, 0, 1)
    ao = np.ones(s.used.shape)
    ao[s.used] = np.clip(1 - out, 0.25, 1)
    return ao


def grown(a, used, steps=3):
    """Fills the gaps between charts with their edge colours."""
    i = ndimage.distance_transform_edt(~used, return_distances=False, return_indices=True)
    return a[i[0], i[1]]


def maps(s, around=None):
    """The pictures of a Shape: skin, normal, specular, roughness, ao, glow."""
    lum = s.colour @ (0.3, 0.59, 0.11) / 255
    lum = grown(lum, s.used)
    h = lum - ndimage.gaussian_filter(lum, 3)
    if hasattr(s, "dent"):
        h = h - 0.6 * s.dent
    gx, gy = ndimage.sobel(h, 1) / 8, ndimage.sobel(h, 0) / 8
    a = s.axis[np.maximum(s.face, 0)]
    base = s.normal
    # how the true surface leans from the flat triangle, in the texture's own directions
    t, b = RIGHT[a], UP[a]
    t = t - (t * base).sum(-1, keepdims=True) * base
    t /= np.maximum(np.linalg.norm(t, axis=-1), 1e-6)[..., None]
    b = b - (b * base).sum(-1, keepdims=True) * base - 0
    b = b - (b * t).sum(-1, keepdims=True) * t
    b /= np.maximum(np.linalg.norm(b, axis=-1), 1e-6)[..., None]
    nx, ny = (s.bump * t).sum(-1) * 0.8 - gx * 3.0, (s.bump * b).sum(-1) * 0.8 + gy * 3.0
    nx, ny = np.clip(nx, -0.8, 0.8), np.clip(ny, -0.8, 0.8)
    nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0.1, 1))
    n = np.stack([nx, ny, nz], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    spec = np.clip(0.10 + 0.55 * s.metal + 0.45 * np.clip(0.75 - s.rough, 0, 1), 0.02, 0.9) * (0.45 + 0.55 * np.clip(lum * 1.6, 0, 1))
    grey = lambda v: np.repeat((np.clip(v, 0, 1) * 255)[..., None], 3, -1)
    return {"": s.colour, "_n": (n * 0.5 + 0.5) * 255, "_s": grey(spec), "_r": grey(s.rough), "_ao": grey(shade_of(s, around)),
            "_b": grey(s.glow) if s.glow.any() else None}


def corner_normals(v, f, crease=50):
    """A normal per triangle corner: smooth over gentle bends, hard at edges."""
    n, a = face_normals(v, f)
    _, inv = np.unique(np.round(v * 500).astype(np.int64), axis=0, return_inverse=True)
    g = inv.ravel()[f]
    order = np.argsort(g.ravel(), kind="stable")
    ids, face = g.ravel()[order], order // 3
    out = np.zeros((len(f) * 3, 3))
    cut = math.cos(math.radians(crease))
    for s, e in zip(*(lambda b: (b[:-1], b[1:]))(np.r_[0, np.nonzero(np.diff(ids))[0] + 1, len(ids)])):
        fs = face[s:e]
        m = (n[fs] @ n[fs].T > cut) * a[fs]
        out[order[s:e]] = m @ n[fs]
    out /= np.maximum(np.linalg.norm(out, axis=1), 1e-12)[:, None]
    return out.reshape(-1, 3, 3)


def write(path, shapes):
    """One model from Shapes: <path>.obj + pictures (their atlases stacked into one)."""
    shapes = list(shapes) if isinstance(shapes, (list, tuple)) else [shapes]
    first = {}                                             # parts cut from one scan share its atlas
    for s in shapes:
        first.setdefault(id(s.colour), s)
    atlases = list(first.values())
    around = np.concatenate([s.where() for s in shapes])
    pics = [maps(s, around if len(atlases) > 1 else None) for s in atlases]
    W = max(s.W for s in atlases)
    H, at = 0, {}
    for s in atlases:
        at[id(s.colour)] = H
        H += s.H
    HH = 1
    while HH < H:
        HH *= 2
    name = os.path.basename(path)
    for end in ("", "_n", "_s", "_r", "_ao", "_b"):
        if end == "_b" and all(p["_b"] is None for p in pics):
            if os.path.exists(path + "_b.png"):
                os.remove(path + "_b.png")
            continue
        out = np.zeros((HH, W, 3))
        see = np.ones((HH, W), bool)
        for s, p in zip(atlases, pics):
            y = at[id(s.colour)]
            if p[end] is not None:
                out[y:y + s.H, :s.W] = grown(p[end], s.used)
            see[y:y + s.H, :s.W] = grown(~s.cut, s.used)
        out = np.clip(np.round(out), 0, 255).astype(int)
        if end == "" and not see.all():
            write_png(path + ".png", [[tuple(c) + (255 if a else 0,) for c, a in zip(r, q)] for r, q in zip(out.tolist(), see)], alpha=True)
        else:
            write_png(path + end + ".png", out.tolist())
    lines = ["# %s: built by tools/make/make_props.py; map units, x right, y up (base 0), z front" % name, "o %s" % name]
    vi = 1
    for s in shapes:
        y = at[id(s.colour)]
        n = corner_normals(s.v, s.f)
        uv = (s.uv + (0, y)) / (W, HH)
        key = np.concatenate([s.v[s.f].reshape(-1, 3), uv.reshape(-1, 2), n.reshape(-1, 3)], 1).round(5)
        q, inv = np.unique(key, axis=0, return_inverse=True)
        lines += ["v %.3f %.3f %.3f" % tuple(r[:3]) for r in q]
        lines += ["vt %.5f %.5f" % (r[3], 1 - r[4]) for r in q]
        lines += ["vn %.3f %.3f %.3f" % tuple(r[5:]) for r in q]
        for t in inv.ravel().reshape(-1, 3) + vi:
            lines.append("f " + " ".join("%d/%d/%d" % (i, i, i) for i in t))
        vi += len(q)
    with open(path + ".obj", "w", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return sum(len(s.f) for s in shapes), W, HH


# ---------------------------------------------------------------- pictures of models

def render(shapes, size=256, yaw=30, pitch=20, front=False, scale=None, over=3, light=(-0.45, 0.62, 0.64)):
    """RGBA picture. front: straight on at scale pixels per unit (the fallback sprites), else fitted into size."""
    shapes = shapes if isinstance(shapes, (list, tuple)) else [shapes]
    a, b = (0, 0) if front else (math.radians(-yaw), math.radians(pitch))
    m = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]]) @ np.array(
        [[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    st = np.array((1, 1 if front else 1.2, 1))
    pts = np.concatenate([s.v[s.f].reshape(-1, 3) for s in shapes]) * st @ m.T
    lo, hi = pts.min(0), pts.max(0)
    k = (scale or (size - 4) / max(hi[0] - lo[0], hi[1] - lo[1])) * over
    if front:
        w, h = [max(1, int(math.ceil((hi[i] - lo[i]) * k / over))) * over for i in (0, 1)]
    else:
        w = h = size * over
    img, z = np.zeros((h, w, 3)), np.full((h, w), -1e9)
    L = np.array(light) / np.linalg.norm(light)
    for s in shapes:
        n = corner_normals(s.v, s.f).mean(1)
        lit = 0.5 + 0.6 * np.clip(n @ L, 0, 1)
        q = (s.v * st @ m.T)[s.f]
        X = (q[..., 0] - (lo[0] + hi[0]) / 2) * k + w / 2
        Y = h / 2 - (q[..., 1] - (lo[1] + hi[1]) / 2) * k
        for i in range(len(s.f)):
            x0, x1 = max(0, int(X[i].min())), min(w, int(X[i].max()) + 2)
            y0, y1 = max(0, int(Y[i].min())), min(h, int(Y[i].max()) + 2)
            if x1 <= x0 or y1 <= y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
            det = (X[i, 1] - X[i, 0]) * (Y[i, 2] - Y[i, 0]) - (X[i, 2] - X[i, 0]) * (Y[i, 1] - Y[i, 0])
            if abs(det) < 1e-9:
                continue
            w1 = ((gx - X[i, 0]) * (Y[i, 2] - Y[i, 0]) - (X[i, 2] - X[i, 0]) * (gy - Y[i, 0])) / det
            w2 = ((X[i, 1] - X[i, 0]) * (gy - Y[i, 0]) - (gx - X[i, 0]) * (Y[i, 1] - Y[i, 0])) / det
            w0 = 1 - w1 - w2
            dz = w0 * q[i, 0, 2] + w1 * q[i, 1, 2] + w2 * q[i, 2, 2]
            ok = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6) & (dz > z[y0:y1, x0:x1])
            if not ok.any():
                continue
            t = w0[ok][:, None] * s.uv[i, 0] + w1[ok][:, None] * s.uv[i, 1] + w2[ok][:, None] * s.uv[i, 2]
            tx, ty = np.clip(t[:, 0].astype(int), 0, s.W - 1), np.clip(t[:, 1].astype(int), 0, s.H - 1)
            see = ~s.cut[ty, tx]
            yy, xx = np.nonzero(ok)
            yy, xx, tx, ty = yy[see] + y0, xx[see] + x0, tx[see], ty[see]
            g = np.maximum(s.glow[ty, tx], 0)[:, None]
            img[yy, xx] = s.colour[ty, tx] * (lit[i] * (1 - g) + g)
            z[yy, xx] = dz[ok][see]
    solid = (z > -1e8).astype(float)
    down = lambda x: x.reshape(h // over, over, w // over, over, *x.shape[2:]).mean((1, 3))
    cov = down(solid)
    rgb = down(img * solid[..., None]) / np.maximum(cov, 1e-6)[..., None]
    out = np.concatenate([np.clip(rgb, 0, 255), (cov * 255)[..., None]], -1)
    return np.round(out).astype(int)


def save_picture(path, px, grab=None, hard=False):
    if hard:
        px = px.copy()
        px[..., 3] = np.where(px[..., 3] >= 115, 255, 0)
        px[px[..., 3] == 0] = 0
    write_png(path, [[tuple(p) for p in r] for r in px.tolist()], alpha=True, grab=grab)
