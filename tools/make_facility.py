"""Build MAP01's facility: one huge 3D model (SurvFacility) standing on the flat site
behind the canyon's north edge. An original concrete research complex taking its cues
from references/facility/lab.webp (general architecture only): a hip-roofed main hall
whose front slope is glazed in bands, two buttress ribs climbing it from a cantilevered
entrance canopy, long low wings with ribbon windows and a pipe run, setback plant blocks,
taller outer blocks with tanks and smoke stacks behind the cliffs, a back block.

Run from anywhere:  python tools/make_facility.py   (then python tools/make_models.py --defs-only)
Pure standard library. Writes:
  meshes/facility/svfc[a-e].obj      the model in five parts, one per material (concrete,
                                     windows, metal, vents, glazing: the engine takes at most
                                     32 surfaces per model), one OBJ surface (usemtl) per
                                     facing and haze step
  meshes/facility/svfc[a-e].skins    surface -> texture + maps (make_models.py reads them for
                                     MODELDEF SurfaceSkin lines and meshes/gldefs.txt materials)
  meshes/facility/svfc_<mat>_<o><h>.png  the surface textures (+ _n / _s / _b per material)
  sprites/facility/SVFCA0.png        a small front view: the map thing needs a sprite image
                                     (SVFCB0-E0: empty, for the other parts' frames)

Textures: five pictures by tools/gen_textures.py (references/facility/gen/*.png, git-ignored, made
with create_image_pro): cast concrete panels (the facade), steel plating, a window grid
(the lit ones recoloured red: brightmap), vent / pipe machinery, large glazing (2x2 tiles, a quarter of the panes lit red). Each is made seamless here and
baked once per facing
(<o>: f front / south, w west, e east, b back, u top, d underside) with a fixed light
factor (SHADE): the engine lights a model evenly, so without it the faces of one mass
would all read alike; and once per haze step (HAZE: faces further from the canyon fade
a little toward the sky's grey). Texture coordinates are planar in world units and tile
(TILE units per texture repeat; windows line up floor to floor); the glazed roof slope is
mapped along the slope.

World frame here: X east, D depth north of the facade line (build_map01 Y0), Z up from
the canyon floor; the site floor is BASE (320) high, which the facade's map wall covers
below. Nothing may come into the entrance (x +-128, D 0..352, Z < 320): the plinth skin
in front of the facade (D -SKIN..0) has a hole for the door recess. The model is written
with z / 1.2 (MODELDEF's Scale z 1.2 stretch) and front = +y (the thing faces south).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import mesh_path, sprite_path  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "references", "facility", "gen")
NAME = "svfca"
SEED = 1979
STRETCH = 1.2

# --- site (must match build_map01.py) -------------------------------------------------
BASE = 320                  # site floor (the facade's map wall covers 0..BASE)
HALF_W = 4080               # the model's half width (site: HALF_W + WING_W - LIP = 4096)
DEPTH = 3080                # the model's depth (site: 3136 - LIP)
SKIN = 4                    # plinth skin in front of the facade
DOOR_HW, DOOR_H = 64, 128   # the recess opening in the skin
HALL_HW, HALL_D = 128, 352  # keep out below BASE

# --- materials ------------------------------------------------------------------------
MATS = ("con", "win", "met", "vent", "glass")
SOURCES = {"con": "concrete.png", "win": "windows.png", "met": "metal.png", "vent": "vents.png",
           "glass": "glass.png"}
TILE = {"con": 384, "win": 256, "met": 320, "vent": 256, "glass": 640}   # glass: GLASS_REPEAT tiles of 320
TONE = {"con": 1.0, "win": 0.92, "met": 0.72, "vent": 0.95, "glass": 0.95}   # overall brightness per material
SPEC = {"con": 0.12, "win": 0.55, "met": 0.45, "vent": 0.35, "glass": 0.8}
ORIENTS = ("f", "w", "e", "b", "u", "d")
SHADE = {"f": 1.0, "w": 0.84, "e": 0.66, "b": 0.5, "u": 1.06, "d": 0.4}
SEAM = 4                    # texels blended across each wrap edge
# Lit windows glow red (emergency lighting): the window grid's lit (amber) panes are recoloured,
# and the glazing texture is GLASS_REPEAT x GLASS_REPEAT source tiles with GLASS_LIT of its panes
# lit (brightmap), so the lit ones don't repeat every tile.
LIT_RED = (112, 18, 12)     # a lit pane's colour at its brightest (dim, dark red)
NIGHT_MATS = ("win", "glass")   # materials with lit panes: day and night copies (SurvFacilityPart swaps)
GLASS_REPEAT = 2
GLASS_PANES = ((12, 117), (140, 245))   # pane interiors (texel spans, x and y alike) in a 256 source tile
GLASS_LIT = 0.25
# Distance haze, after the reference's misty depth: each face is blended toward HAZE_COLOUR
# by how far its centre is from VIEW (the canyon floor in front of the door, X, D, Z):
# (distance up to, blend). One texture per material, facing and haze step.
VIEW = (0, -1000, 41)
HAZE = ((2000, 0.0), (2800, 0.08), (3600, 0.16), (4600, 0.24), (1e9, 0.32), (math.inf, 0.55))
SKY_HAZE = 5                # the last step: never picked by distance, only the sky roof (svsr*) uses it
HAZE_COLOUR = (176, 180, 184)

# --- stacks on the outer blocks (no smoke: MAP01 places no SurvSmokeEmitter) ----------------
# (x, depth, roof z, stack height, radius)
STACKS = [(-3150, 1500, 1700, 520, 72), (-3600, 2100, 1700, 440, 60),
          (3150, 1700, 1700, 560, 72), (3600, 1250, 1700, 420, 60)]


# ======================================================================================
# textures
# ======================================================================================
def load(mat):
    w, h, px = read_png(os.path.join(SRC, SOURCES[mat]))
    return [[tuple(p[:3]) for p in row] for row in px]


def seamless(img):
    """Blend each wrap edge into the opposite one over SEAM texels, so the tile repeats
    without a hard line."""
    h, w = len(img), len(img[0])
    out = [list(r) for r in img]
    for y in range(h):
        for k in range(SEAM):
            t = 0.5 * (1 - k / SEAM)
            a, b = img[y][k], img[y][w - 1 - k]
            out[y][k] = tuple(round(a[c] * (1 - t) + b[c] * t) for c in range(3))
            out[y][w - 1 - k] = tuple(round(b[c] * (1 - t) + a[c] * t) for c in range(3))
    img = [list(r) for r in out]
    for x in range(w):
        for k in range(SEAM):
            t = 0.5 * (1 - k / SEAM)
            a, b = img[k][x], img[h - 1 - k][x]
            out[k][x] = tuple(round(a[c] * (1 - t) + b[c] * t) for c in range(3))
            out[h - 1 - k][x] = tuple(round(b[c] * (1 - t) + a[c] * t) for c in range(3))
    return out


def lit_window(p):
    r, g, b = p
    return r > 150 and r - b > 70 and g > 90


def lum(p):
    return (0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2]) / 255


def lit_red(p, fade=1.0):
    """A lit pane's texel: dim red, keeping the glass's streaks and frame shading; fade
    darkens it toward the pane's edges."""
    f = (0.25 + 0.75 * lum(p)) * fade
    return tuple(round(c * f) for c in LIT_RED)


def unlit_window(p):
    """A window grid pane that is lit at night, by day: dark glass like the others."""
    l = lum(p)
    return (round(24 + 40 * l), round(28 + 44 * l), round(36 + 52 * l))


def glass_texture():
    """(day image, night image, glow) of the glazing: GLASS_REPEAT x GLASS_REPEAT seamless
    source tiles; at night a fixed random GLASS_LIT share of the panes lit dim red, darker
    toward their edges."""
    tile = seamless(load("glass"))
    n = len(tile)
    size = n * GLASS_REPEAT
    panes = [[v * n // 256 for v in span] for span in GLASS_PANES]
    day = [[tile[y % n][x % n] for x in range(size)] for y in range(size)]
    img = [list(r) for r in day]
    glow = [[False] * size for _ in range(size)]
    rng = random.Random(SEED + 7)
    for ty in range(GLASS_REPEAT):
        for tx in range(GLASS_REPEAT):
            for y0, y1 in panes:
                for x0, x1 in panes:
                    if rng.random() >= GLASS_LIT:
                        continue
                    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
                    for y in range(ty * n + y0, ty * n + y1):
                        for x in range(tx * n + x0, tx * n + x1):
                            r2 = ((x - tx * n - cx) / hx) ** 2 + ((y - ty * n - cy) / hy) ** 2
                            img[y][x] = lit_red(img[y][x], 1.0 - 0.45 * min(1.0, r2 / 2))
                            glow[y][x] = True
    return day, img, glow


def normal_map(img, strength=3.0):
    h, w = len(img), len(img[0])
    hg = [[lum(p) for p in row] for row in img]
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            dx = hg[y][(x + 1) % w] - hg[y][(x - 1) % w]
            dy = hg[(y + 1) % h][x] - hg[(y - 1) % h][x]
            nx, ny, nz = -dx * strength, dy * strength, 1.0
            l = math.sqrt(nx * nx + ny * ny + nz * nz)
            row.append(tuple(max(0, min(255, round((v / l * 0.5 + 0.5) * 255))) for v in (nx, ny, nz)))
        out.append(row)
    return out


def lit_textures(mat):
    """(day image, night image, glow mask) of a material with windows: by day the lit panes
    are plain glass (the window grid's: dark), at night dim, shaded dark red (LIT_RED)."""
    if mat == "glass":
        return glass_texture()
    img = seamless(load(mat))
    glow = [[mat == "win" and lit_window(p) for p in row] for row in img]
    day = [[unlit_window(p) if g else p for p, g in zip(row, grow)] for row, grow in zip(img, glow)]
    night = [[lit_red(p) if g else p for p, g in zip(row, grow)] for row, grow in zip(img, glow)]
    return day, night, glow


def make_textures(used):
    """Write every used <mat>_<o><haze> texture and each material's maps (deleting the
    ones no face uses any more); for the NIGHT_MATS also the night copies <mat>n_<o><haze>
    with their lit panes and brightmap <mat>n_b."""
    folder = os.path.dirname(mesh_path(NAME))
    for fn in os.listdir(folder):
        if fn.startswith("svfc_") and fn.endswith(".png"):
            os.remove(os.path.join(folder, fn))
    for mat in MATS:
        if not any(m == mat for m, _ in used):
            continue
        if mat in NIGHT_MATS:
            img, night, glow = lit_textures(mat)
            variants = [(mat, img, None), (mat + "n", night, glow)]
            write_png(os.path.join(folder, "svfc_%sn_b.png" % mat),
                      [[(255, 255, 255) if g else (0, 0, 0) for g in row] for row in glow])
        else:
            img = seamless(load(mat))
            variants = [(mat, img, None)]
        tone = TONE[mat]
        write_png(os.path.join(folder, "svfc_%s_n.png" % mat), normal_map(img))
        write_png(os.path.join(folder, "svfc_%s_s.png" % mat),
                  [[(max(0, min(255, round(SPEC[mat] * (0.5 + lum(p)) * 255))),) * 3 for p in row] for row in img])
        for name, src, glow in variants:
            for o in ORIENTS:
                for step, (_, hz) in enumerate(HAZE):
                    if (mat, o + str(step)) not in used:
                        continue
                    f = SHADE[o] * tone
                    px = []
                    for y, row in enumerate(src):
                        out = []
                        for x, p in enumerate(row):
                            g = glow is not None and glow[y][x]
                            c = p if g else tuple(c * f for c in p)
                            h = hz * (0.5 if g else 1.0)       # lit panes shine through the haze
                            out.append(tuple(max(0, min(255, round(c[k] + (HAZE_COLOUR[k] - c[k]) * h))) for k in range(3)))
                        px.append(out)
                    write_png(os.path.join(folder, "svfc_%s_%s%d.png" % (name, o, step)), px)


def average(mat):
    img = load(mat)
    n = len(img) * len(img[0])
    return tuple(sum(p[c] for row in img for p in row) / n for c in range(3))


# ======================================================================================
# geometry
# ======================================================================================
def vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vcross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def vnorm(a):
    l = math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2) or 1.0
    return (a[0] / l, a[1] / l, a[2] / l)


def orient(n):
    """Facing of a normal (X east, D north, Z up)."""
    if n[2] > 0.7:
        return "u"
    if n[2] < -0.7:
        return "d"
    if abs(n[1]) >= abs(n[0]):
        return "f" if n[1] < 0 else "b"
    return "w" if n[0] < 0 else "e"


class Model:
    def __init__(self, haze=None):
        # (mat, orient + haze step, [4 points], normal, (offu, offv), explicit uvs or None)
        self.quads = []
        self.haze = haze            # one haze step for every face (None: by distance from VIEW)

    def quad(self, pts, n, mat, off=(0, 0), uvs=None):
        c = [sum(p[k] for p in pts) / 4 for k in range(3)]
        dist = math.dist(c, VIEW)
        step = self.haze if self.haze is not None else next(i for i, (d, _) in enumerate(HAZE) if dist <= d)
        self.quads.append((mat, orient(n) + str(step), pts, vnorm(n), off, uvs))

    def box(self, x0, x1, d0, d1, z0, z1, mat, faces="fbweud", off=None, mats=None):
        """Axis-aligned box. faces: f front (-D), b back, w west, e east, u top, d bottom.
        mats: per-face material overrides {face: mat}."""
        if x1 - x0 < 0.5 or d1 - d0 < 0.5 or z1 - z0 < 0.5:
            return
        off = off or (0, 0)
        m = lambda k: (mats or {}).get(k, mat)
        if "f" in faces:
            self.quad([(x0, d0, z0), (x1, d0, z0), (x1, d0, z1), (x0, d0, z1)], (0, -1, 0), m("f"), off)
        if "b" in faces:
            self.quad([(x1, d1, z0), (x0, d1, z0), (x0, d1, z1), (x1, d1, z1)], (0, 1, 0), m("b"), off)
        if "w" in faces:
            self.quad([(x0, d1, z0), (x0, d0, z0), (x0, d0, z1), (x0, d1, z1)], (-1, 0, 0), m("w"), off)
        if "e" in faces:
            self.quad([(x1, d0, z0), (x1, d1, z0), (x1, d1, z1), (x1, d0, z1)], (1, 0, 0), m("e"), off)
        if "u" in faces:
            self.quad([(x0, d0, z1), (x1, d0, z1), (x1, d1, z1), (x0, d1, z1)], (0, 0, 1), m("u"), off)
        if "d" in faces:
            self.quad([(x0, d1, z0), (x1, d1, z0), (x1, d0, z0), (x0, d0, z0)], (0, 0, -1), m("d"), off)

    def beam(self, p0, p1, w, mat="met"):
        """Square beam w wide from p0 to p1 (no end caps)."""
        a = vnorm(vsub(p1, p0))
        up = (0, 0, 1) if abs(a[2]) < 0.9 else (1, 0, 0)
        u = vnorm(vcross(a, up))
        v = vcross(u, a)
        h = w / 2
        c = []
        for su, sv in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
            c.append(tuple(u[k] * h * su + v[k] * h * sv for k in range(3)))
        for i in range(4):
            j = (i + 1) % 4
            q0 = tuple(p0[k] + c[i][k] for k in range(3))
            q1 = tuple(p0[k] + c[j][k] for k in range(3))
            q2 = tuple(p1[k] + c[j][k] for k in range(3))
            q3 = tuple(p1[k] + c[i][k] for k in range(3))
            n = tuple((c[i][k] + c[j][k]) for k in range(3))
            self.quad([q0, q1, q2, q3], n, mat)

    def cylinder(self, cx, cd, z0, z1, r, mat="met", sides=12, cap="u", cap_mat=None):
        pts = [(cx + r * math.cos(2 * math.pi * i / sides), cd + r * math.sin(2 * math.pi * i / sides))
               for i in range(sides)]
        for i in range(sides):
            (xa, da), (xb, db) = pts[i], pts[(i + 1) % sides]
            n = ((xa + xb) / 2 - cx, (da + db) / 2 - cd, 0)
            self.quad([(xa, da, z0), (xb, db, z0), (xb, db, z1), (xa, da, z1)], n, mat)
        if cap:
            cm = cap_mat or mat
            for i in range(0, sides, 2):     # fan as quads (centre, i, i+1, i+2)
                a, b, c2 = pts[i], pts[(i + 1) % sides], pts[(i + 2) % sides]
                self.quad([(cx, cd, z1), (c2[0], c2[1], z1), (b[0], b[1], z1), (a[0], a[1], z1)], (0, 0, 1), cm)

    def ring_top(self, cx, cd, z, r0, r1, mat, sides=12):
        """Flat annulus (a stack's rim)."""
        for i in range(sides):
            t0, t1 = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
            p = [(cx + r1 * math.cos(t0), cd + r1 * math.sin(t0), z), (cx + r1 * math.cos(t1), cd + r1 * math.sin(t1), z),
                 (cx + r0 * math.cos(t1), cd + r0 * math.sin(t1), z), (cx + r0 * math.cos(t0), cd + r0 * math.sin(t0), z)]
            self.quad(p, (0, 0, 1), mat)

    def tube(self, cx, cd, z0, z1, r, mat, sides=12):
        """Inside wall of a hollow cylinder (normals inward)."""
        for i in range(sides):
            t0, t1 = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
            xa, da = cx + r * math.cos(t0), cd + r * math.sin(t0)
            xb, db = cx + r * math.cos(t1), cd + r * math.sin(t1)
            n = (cx - (xa + xb) / 2, cd - (da + db) / 2, 0)
            self.quad([(xb, db, z0), (xa, da, z0), (xa, da, z1), (xb, db, z1)], n, mat)


# --- building blocks -------------------------------------------------------------------
def mast(m, rng, x, d, z0, h, s=32):
    """Square lattice mast, s wide, with a tip."""
    c = [(x - s / 2, d - s / 2), (x + s / 2, d - s / 2), (x + s / 2, d + s / 2), (x - s / 2, d + s / 2)]
    for cx, cd in c:
        m.beam((cx, cd, z0), (cx, cd, z0 + h), 5)
    step = s * 1.6
    z = z0
    k = 0
    while z + step <= z0 + h:
        for i in range(4):
            a, b = c[i], c[(i + 1) % 4]
            m.beam((a[0], a[1], z), (b[0], b[1], z), 3)
            if (i + k) % 2 == 0:
                m.beam((a[0], a[1], z), (b[0], b[1], z + step), 3)
        z += step
        k += 1
    m.beam((x, d, z0 + h), (x, d, z0 + h + h * 0.25), 4)


def pipe_x(m, x0, x1, d, z, r, mat="met", sides=8, brackets=256):
    """A horizontal pipe along X at depth d, height z, with brackets back to the wall
    (at D 0 when d < 0)."""
    for i in range(sides):
        t0, t1 = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
        a = (d + r * math.cos(t0), z + r * math.sin(t0))
        b = (d + r * math.cos(t1), z + r * math.sin(t1))
        n = (0, math.cos((t0 + t1) / 2), math.sin((t0 + t1) / 2))
        m.quad([(x1, a[0], a[1]), (x0, a[0], a[1]), (x0, b[0], b[1]), (x1, b[0], b[1])], n, mat)
    if brackets:
        x = x0 + brackets / 2
        while x < x1:
            m.box(x - 6, x + 6, d - 4, 0 if d < 0 else d + 4, z - r - 10, z - r + 4, mat, "fweud")
            x += brackets


def prism(m, p0, p1, wv, hv, mat="con"):
    """A beam of rectangular section from p0 to p1: wv spans its width (centred), hv its
    depth (from the p0 / p1 line). Ends capped."""
    c = [(-0.5, 0), (0.5, 0), (0.5, 1), (-0.5, 1)]
    A = [tuple(p0[k] + wv[k] * a + hv[k] * b for k in range(3)) for a, b in c]
    B = [tuple(p1[k] + wv[k] * a + hv[k] * b for k in range(3)) for a, b in c]
    mid = tuple((p0[k] + p1[k]) / 2 + hv[k] / 2 for k in range(3))
    for i in range(4):
        j = (i + 1) % 4
        q = [A[i], A[j], B[j], B[i]]
        cq = [sum(p[k] for p in q) / 4 for k in range(3)]
        m.quad(q, vsub(cq, mid), mat)
    ca = [sum(p[k] for p in A) / 4 for k in range(3)]
    cb = [sum(p[k] for p in B) / 4 for k in range(3)]
    m.quad(A[::-1], vsub(ca, cb), mat)
    m.quad(B, vsub(cb, ca), mat)


def slope_bands(m, bl, br, tl, tr, bands, n):
    """Split the sloped quad bottom-left / bottom-right / top-left / top-right into
    horizontal bands [(t0, t1, mat)], textured along the slope (u = X, v = distance up it)."""
    length = math.dist(((bl[0] + br[0]) / 2, (bl[1] + br[1]) / 2, (bl[2] + br[2]) / 2),
                       ((tl[0] + tr[0]) / 2, (tl[1] + tr[1]) / 2, (tl[2] + tr[2]) / 2))
    L = lambda a, b, t: tuple(a[k] + (b[k] - a[k]) * t for k in range(3))
    for t0, t1, mat in bands:
        q = [L(bl, tl, t0), L(br, tr, t0), L(br, tr, t1), L(bl, tl, t1)]
        tile = TILE[mat]
        uvs = [(q[0][0] / tile, t0 * length / tile), (q[1][0] / tile, t0 * length / tile),
               (q[2][0] / tile, t1 * length / tile), (q[3][0] / tile, t1 * length / tile)]
        m.quad(q, n, mat, uvs=uvs)


def rounded_slab(m, hw, d_front, d_back, r, z0, z1, mat="con", segs=6):
    """A slab X -hw..hw, D d_front..d_back, its front corners rounded (radius r): the
    entrance canopy. No back face (it meets the wall)."""
    outline = [(-hw, d_back)]
    for cx, a0 in ((-hw + r, 180), (hw - r, 270)):
        for i in range(segs + 1):
            a = math.radians(a0 + 90 * i / segs)
            outline.append((cx + r * math.cos(a), d_front + r + r * math.sin(a)))
    outline.append((hw, d_back))
    for i in range(len(outline) - 1):
        (xa, da), (xb, db) = outline[i], outline[i + 1]
        n = (db - da, -(xb - xa), 0)
        m.quad([(xa, da, z0), (xb, db, z0), (xb, db, z1), (xa, da, z1)], n, mat)   # n points out
    # top and underside: fan from the back middle
    c = (0, d_back)
    for i in range(len(outline) - 1):
        (xa, da), (xb, db) = outline[i], outline[i + 1]
        m.quad([(c[0], c[1], z1), (xb, db, z1), (xa, da, z1), (c[0], c[1], z1)], (0, 0, 1), mat)
        m.quad([(c[0], c[1], z0), (xa, da, z0), (xb, db, z0), (c[0], c[1], z0)], (0, 0, -1), mat)


def hvac(m, rng, x0, x1, d0, d1, z, n):
    """Rooftop plant: units, ducts, a few masts."""
    for _ in range(n):
        w, dd = rng.choice((96, 128, 160, 224)), rng.choice((96, 128, 192))
        if x1 - x0 < w + 64 or d1 - d0 < dd + 64:
            continue
        a, b = rng.uniform(x0 + 32, x1 - w - 32), rng.uniform(d0 + 32, d1 - dd - 32)
        h = rng.choice((48, 64, 96))
        m.box(a, a + w, b, b + dd, z, z + h, "met", "fbweu", None, {"f": "vent"})
        m.box(a + 8, a + w - 8, b + 8, b + dd - 8, z + h, z + h + 8, "met", "fbweu")


# ======================================================================================
# the facility
# ======================================================================================
# An original concrete research complex taking its cues from references/facility/lab.webp:
# a big hip-roofed main hall whose front roof slope is glazed in bands, two concrete
# buttress ribs climbing that slope from the entrance canopy; long low wings either side
# with ribbon windows and a pipe run along the facade; setback plant blocks on the wings;
# taller outer blocks behind the cliffs with the smoke stacks; a back block behind it all.
MAIN_HW, MAIN_D = 1300, 2480         # main hall footprint (X +-, D 0..)
EAVE = 1150                           # its front wall's top; the hip roof starts there
RIDGE_HW, RIDGE_D, RIDGE_Z = 950, (1450, 2150), 2850
CANOPY = (620, -300, 150, 300, 360)  # half width, front D, corner radius, bottom, top
RIB_X, RIB_W = 380, 140              # buttress ribs: centre X, width
PIPE_Z = 600                          # the pipe run along the facade


def RIB_KNEE(sx):
    """Where a buttress rib turns from the facade onto the roof slope."""
    return (sx * RIB_X, -50, EAVE + 70)


def hip_roof(m, rng, rib_depth=300, rib_start=None):
    """The main hall's sloped part: the hip roof (front slope glazed in bands, concrete sides
    and back), the ridge with its skylight, plant and masts, and the buttress ribs' upper
    runs (rib_depth deep, from RIB_KNEE or rib_start(sx)). sky_roof() builds it alone again:
    the mesh MAP01's 3D skybox shows scaled way up (SurvSkyRoof)."""
    d0, d1 = 60, MAIN_D - 60
    bl, br = (-MAIN_HW, d0, EAVE), (MAIN_HW, d0, EAVE)
    tl, tr = (-RIDGE_HW, RIDGE_D[0], RIDGE_Z), (RIDGE_HW, RIDGE_D[0], RIDGE_Z)
    bands = [(0, 0.06, "con"), (0.06, 0.26, "glass"), (0.26, 0.31, "con"), (0.31, 0.51, "glass"),
             (0.51, 0.56, "con"), (0.56, 0.76, "glass"), (0.76, 0.81, "con"), (0.81, 0.95, "glass"),
             (0.95, 1.0, "con")]
    fn = vcross(vsub(br, bl), vsub(tl, bl))
    slope_bands(m, bl, br, tl, tr, bands, (fn[0], fn[1], fn[2]) if fn[2] > 0 else (-fn[0], -fn[1], -fn[2]))
    for sx in (-1, 1):   # side slopes (concrete, one glass band)
        b0, b1 = (sx * MAIN_HW, d0, EAVE), (sx * MAIN_HW, d1, EAVE)
        t0, t1 = (sx * RIDGE_HW, RIDGE_D[0], RIDGE_Z), (sx * RIDGE_HW, RIDGE_D[1], RIDGE_Z)
        m.quad([b0, b1, t1, t0], (sx, 0, (MAIN_HW - RIDGE_HW) / (RIDGE_Z - EAVE)), "con")
    m.quad([(MAIN_HW, d1, EAVE), (-MAIN_HW, d1, EAVE), (-RIDGE_HW, RIDGE_D[1], RIDGE_Z), (RIDGE_HW, RIDGE_D[1], RIDGE_Z)],
           (0, 1, (d1 - RIDGE_D[1]) / (RIDGE_Z - EAVE)), "con")
    m.box(-RIDGE_HW, RIDGE_HW, RIDGE_D[0], RIDGE_D[1], RIDGE_Z - 1, RIDGE_Z, "con", "u", (0, 0))
    m.box(-RIDGE_HW - 20, RIDGE_HW + 20, RIDGE_D[0] - 20, RIDGE_D[1] + 20, RIDGE_Z, RIDGE_Z + 24, "con", "fbweu")
    # ridge skylight (a glazed pitched lantern) and plant
    m.box(-500, 500, 1650, 1950, RIDGE_Z + 24, RIDGE_Z + 80, "con", "fbweu")
    for sd, n in ((1650, (0, -1, 1.2)), (1950, (0, 1, 1.2))):
        m.quad([(-480, sd, RIDGE_Z + 80), (480, sd, RIDGE_Z + 80), (480, 1800, RIDGE_Z + 200), (-480, 1800, RIDGE_Z + 200)],
               n, "glass")
    for sx in (-1, 1):
        m.quad([(sx * 480, 1650, RIDGE_Z + 80), (sx * 480, 1950, RIDGE_Z + 80), (sx * 480, 1800, RIDGE_Z + 200),
                (sx * 480, 1800, RIDGE_Z + 200)], (sx, 0, 0), "met")
    hvac(m, rng, 520, RIDGE_HW, RIDGE_D[0], RIDGE_D[1], RIDGE_Z + 24, 3)
    hvac(m, rng, -RIDGE_HW, -520, RIDGE_D[0], RIDGE_D[1], RIDGE_Z + 24, 3)
    mast(m, rng, -760, 1600, RIDGE_Z + 24, 520, 36)
    mast(m, rng, 760, 2000, RIDGE_Z + 24, 380, 28)

    for sx in (-1, 1):
        prism(m, (rib_start or RIB_KNEE)(sx), (sx * (RIB_X - 40), RIDGE_D[0] - 30, RIDGE_Z + 70), (RIB_W, 0, 0),
              (0, 0, -rib_depth), "con")


def build():
    rng = random.Random(SEED)
    m = Model()

    # --- plinth skin in front of the facade (D -SKIN..0), door hole -----------------------
    sw = 2440
    m.box(-sw, -DOOR_HW, -SKIN, 0, 0, BASE, "con", "fu", (0, 0))
    m.box(DOOR_HW, sw, -SKIN, 0, 0, BASE, "con", "fu", (0, 0))
    m.box(-DOOR_HW, DOOR_HW, -SKIN, 0, DOOR_H, BASE, "con", "fud")
    m.box(-sw, -DOOR_HW - 56, -SKIN - 8, -SKIN, 0, 20, "con", "fweu")
    m.box(DOOR_HW + 56, sw, -SKIN - 8, -SKIN, 0, 20, "con", "fweu")
    # steel door frame
    for sx in (-1, 1):
        a, b = sorted((sx * DOOR_HW, sx * (DOOR_HW + 40)))
        m.box(a, b, -SKIN - 10, -SKIN, 0, DOOR_H + 32, "met", "fweu")
    m.box(-DOOR_HW - 40, DOOR_HW + 40, -SKIN - 10, -SKIN, DOOR_H, DOOR_H + 32, "met", "fud")
    # utility cabinets right of the door, flush (the player stops 16 from the wall anyway)
    for x in (230, 330):
        m.box(x, x + 92, -SKIN - 12, -SKIN, 0, 150, "met", "fweu", None, {"f": "vent"})
    m.box(-300, -230, -SKIN - 10, -SKIN, 70, 150, "met", "fweud")      # a junction box on the left

    # --- the main hall ------------------------------------------------------------------------
    m.box(-MAIN_HW, MAIN_HW, 0, MAIN_D, BASE, EAVE, "con", "fbwe", (0, 0))
    # ribbon window and cornice on its front wall
    m.box(-MAIN_HW + 40, MAIN_HW - 40, -6, 0, 820, 1000, "glass", "f", (0, 0))
    m.box(-MAIN_HW + 40, MAIN_HW - 40, -14, 0, 800, 820, "con", "fud")
    m.box(-MAIN_HW + 40, MAIN_HW - 40, -14, 0, 1000, 1016, "con", "fud")
    m.box(-MAIN_HW - 30, MAIN_HW + 30, -40, MAIN_D + 30, EAVE - 30, EAVE, "con", "fbweud")
    hip_roof(m, rng)

    # --- entrance canopy and the two buttress ribs -------------------------------------------
    hw, dfront, r, cz0, cz1 = CANOPY
    rounded_slab(m, hw, dfront, -SKIN, r, cz0, cz1, "con")
    m.box(-hw + 20, hw - 20, dfront + 20, -SKIN, cz0 - 8, cz0, "met", "fwed")      # steel soffit
    for sx in (-1, 1):
        p0 = (sx * RIB_X, dfront + 70, cz1)
        p1 = RIB_KNEE(sx)
        prism(m, p0, p1, (RIB_W, 0, 0), (0, 170, 0), "con")    # (the rest climbs the roof: hip_roof)
    # the pipe run along the facade (main hall and wings), and a second, thinner one
    for sx in (-1, 1):
        a, b = sorted((sx * (hw + 30), sx * 2720))
        pipe_x(m, a, b, -26, PIPE_Z, 20)
        pipe_x(m, a, b, -20, PIPE_Z + 52, 10, brackets=0)

    # --- wings --------------------------------------------------------------------------------
    for sx in (-1, 1):
        a, b = sorted((sx * MAIN_HW, sx * 2750))
        m.box(a, b, 0, 2100, BASE, 1000, "con", "fbweu", (0, 0))
        m.box(a + 40, b - 40, -6, 0, 760, 900, "glass", "f", (0, 0))           # ribbon window
        m.box(a + 40, b - 40, -14, 0, 740, 760, "con", "fud")
        m.box(a + 40, b - 40, -14, 0, 900, 914, "con", "fud")
        m.box(a - 20, b + 20, -24, 2120, 980, 1000, "con", "fbweud")            # roof edge
        x = a + 200
        while x < b - 100:                                                       # expansion joints
            m.box(x - 6, x + 6, -10, 0, BASE, 740, "con", "fwe")
            x += 384
        # setback plant block with its own ribbon window
        ua, ub = sorted((sx * 1500, sx * 2560))
        m.box(ua, ub, 520, 1850, 1000, 1460, "con", "fbweu", (0, 0))
        m.box(ua + 40, ub - 40, 514, 520, 1180, 1340, "glass", "f", (0, 0))
        m.box(ua - 16, ub + 16, 504, 1866, 1440, 1460, "con", "fbweud")
        hvac(m, rng, a + 40, b - 40, 60, 480, 1000, 4)
        hvac(m, rng, ua + 20, ub - 20, 560, 1800, 1460, 4)
        mast(m, rng, sx * 2300, 1500, 1460, 420, 32)

    # --- outer blocks (mostly behind the cliffs), smoke stacks on them ------------------------
    for sx in (-1, 1):
        a, b = sorted((sx * 2750, sx * HALF_W))
        m.box(a, b, 160, 3000, BASE, 1300, "con", "fbweu", (0, 0), {"f": "win"})
        m.box(a - 20, b + 20, 140, 3020, 1280, 1300, "con", "fbweud")
        ua, ub = sorted((sx * 2900, sx * 3900))
        m.box(ua, ub, 900, 2700, 1300, 1700, "con", "fbweu", (0, 0), {"f": "win", "w": "win", "e": "win"})
        m.box(ua - 16, ub + 16, 884, 2716, 1680, 1700, "con", "fbweud")
        hvac(m, rng, a + 40, b - 40, 220, 860, 1300, 5)
        # tanks
        for k in range(2):
            cx, cd = sx * (3050 + 420 * k), 520
            m.cylinder(cx, cd, 1300, 1560, 140, "met", 16, cap="u")
            m.cylinder(cx, cd, 1560, 1580, 150, "met", 16, cap="u")

    # --- back block ---------------------------------------------------------------------------
    m.box(-1900, 1900, 2480, 3060, BASE, 2150, "con", "fbweu", (0, 0), {"f": "win"})
    m.box(-1920, 1920, 2460, 3080, 2130, 2150, "con", "fbweud")
    hvac(m, rng, -1880, 1880, 2500, 3040, 2150, 8)

    # --- smoke stacks ----------------------------------------------------------------------
    for x, d, roof, h, r in STACKS:
        m.box(x - r - 40, x + r + 40, d - r - 40, d + r + 40, roof, roof + 30, "met", "fbweud")
        m.cylinder(x, d, roof + 30, roof + h, r, "con", 14, cap=None)
        m.ring_top(x, d, roof + h, r - 10, r, "met", 14)
        m.tube(x, d, roof + h - 96, roof + h, r - 10, "vent", 14)
        m.cylinder(x, d, roof + h - 96, roof + h - 96 + 1, r - 10, "vent", 14, cap="u", cap_mat="vent")
        for k in range(3):    # bands
            zb = roof + h * (k + 1) / 4
            m.cylinder(x, d, zb, zb + 12, r + 4, "met", 14, cap=None)
    return m


# ======================================================================================
# output
# ======================================================================================
def uv(p, o, mat, off):
    t = TILE[mat]
    X, D, Z = p
    ou, ov = off
    if mat == "win":
        Z -= BASE
    if o[0] in "fb":
        return ((X + ou) / t, (Z + ov) / t)
    if o[0] in "we":
        return ((D + ou) / t, (Z + ov) / t)
    return ((X + ou) / t, (D + ov) / t)


def check_entrance(m):
    """Nothing in the door recess / hall below the site floor."""
    for mat, o, pts, n, off, _ in m.quads:
        xs, ds, zs = zip(*pts)
        if min(zs) < BASE - 0.5 and max(ds) > 0.5 and min(xs) < HALL_HW - 0.5 and max(xs) > -HALL_HW + 0.5 \
                and min(ds) < HALL_D:
            raise SystemExit("geometry inside the entrance: %r" % (pts,))


def sky_roof():
    """The sloped part alone (hip_roof, the in-game one's exact geometry and scale), for MAP01's 3D
    skybox: SurvSkyRoof shows it scaled way up, with the sky portal above it. Every face takes the
    SKY_HAZE step (far away in the haze). Written with its origin at the eave's height (Z - EAVE),
    so the actor stands with the eave on the horizon."""
    m = Model(haze=SKY_HAZE)
    hip_roof(m, random.Random(SEED))
    return m


def write(m, name=NAME, label="MAP01 facility", zoff=0):
    """One OBJ per material (svfca concrete, svfcb windows, svfcc metal, svfcd vents, svfce
    glazing): the engine takes at most 32 surfaces (SurfaceSkin indices) per model, and each
    material has up to 6 facings x 5 haze steps = 30. SurvFacility shows part A and spawns
    the others. The NIGHT_MATS get a night copy too (svfcf windows, svfcg glazing: the same
    geometry, the <mat>n textures with lit panes and a brightmap); their parts swap to it
    while the night sky is up."""
    folder = os.path.dirname(mesh_path(name))
    for fn in os.listdir(folder):
        if fn.startswith(name[:4]) and not fn.startswith(name[:4] + "_") and fn.endswith((".obj", ".skins")):
            os.remove(os.path.join(folder, fn))
    groups = {}
    for q in m.quads:
        groups.setdefault((q[0], q[1]), []).append(q)
    used = set()
    parts = [(p, mat, False) for p, mat in zip("abcde", MATS)]
    parts += [(p, mat, True) for p, mat in zip("fg", NIGHT_MATS)]
    written = []
    for part, mat, night in parts:
        pname = name[:4] + part
        tex = mat + ("n" if night else "")
        keys = [(mat, o + str(h)) for o in ORIENTS for h in range(len(HAZE)) if (mat, o + str(h)) in groups]
        if not keys:
            continue
        assert len(keys) <= 32, "%s: %d surfaces (the engine takes 32)" % (pname, len(keys))
        out = ["# %s: %s (%s), generated by tools/make_facility.py. OBJ x right, y up, z front;" % (pname, label, mat),
               "# z written / %g (MODELDEF Scale z %g)" % (STRETCH, STRETCH), "o facility_%s" % mat]
        vi = vn = 1
        tris = 0
        for _, o in keys:
            out.append("usemtl svfc_%s_%s" % (tex, o))
            for _, _, pts, n, off, uvs in groups[(mat, o)]:
                # world (X east, D north, Z up) -> model (x, y front = south, z up) -> OBJ (x, z, y)
                obj = [(X, (Z + zoff) / STRETCH, -D) for X, D, Z in pts]
                on = (n[0], n[2], -n[1])
                for p in obj:
                    out.append("v %.2f %.2f %.2f" % p)
                for k, p in enumerate(pts):
                    out.append("vt %.4f %.4f" % (uvs[k] if uvs else uv(p, o, mat, off)))
                out.append("vn %.4f %.4f %.4f" % on)
                order = [(0, 1, 2), (0, 2, 3)]
                c = vcross(vsub(obj[1], obj[0]), vsub(obj[2], obj[0]))
                if c[0] * on[0] + c[1] * on[1] + c[2] * on[2] < 0:
                    order = [(0, 2, 1), (0, 3, 2)]
                for t in order:
                    out.append("f " + " ".join("%d/%d/%d" % (vi + k, vi + k, vn) for k in t))
                vi += 4
                vn += 1
                tris += 2
        with open(os.path.join(folder, pname + ".obj"), "w", newline="\n") as f:
            f.write("\n".join(out) + "\n")
        lines = ["# surface index, texture, normal, specular[, brightmap]: tools/make_facility.py"]
        for i, (_, o) in enumerate(keys):
            row = "%d svfc_%s_%s.png svfc_%s_n.png svfc_%s_s.png" % (i, tex, o, mat, mat)
            if night:
                row += " svfc_%s_b.png" % tex
            lines.append(row)
        with open(os.path.join(folder, pname + ".skins"), "w", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        print("wrote meshes/facility/%s.obj: %d triangles, %d surfaces" % (pname, tris, len(keys)))
        used |= set(keys)
        written.append(part)
    return used, written


def preview(m, scale=1 / 16):
    """Front view, flat colours, painter's order (far first): sprites/facility/SVFCA0."""
    W = int(2 * HALF_W * scale) + 2
    H = int(4800 * scale) + 2
    img = [[(0, 0, 0, 0)] * W for _ in range(H)]
    avg = {mat: average(mat) for mat in MATS}
    quads = [q for q in m.quads if q[1][0] in "fweu"]
    quads.sort(key=lambda q: -sum(p[1] for p in q[2]) / 4)
    for mat, o, pts, n, off, _ in quads:
        f, hz = SHADE[o[0]] * TONE[mat], HAZE[int(o[1:])][1]
        col = tuple(max(0, min(255, round(c * f + (HAZE_COLOUR[k] - c * f) * hz))) for k, c in enumerate(avg[mat])) + (255,)
        poly = [((X + HALF_W) * scale, H - 1 - Z * scale) for X, D, Z in pts]
        ys = [p[1] for p in poly]
        for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
            yc = y + 0.5
            xs = []
            for i in range(4):
                (xa, ya), (xb, yb) = poly[i], poly[(i + 1) % 4]
                if (ya <= yc < yb) or (yb <= yc < ya):
                    xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
            if len(xs) >= 2:
                for x in range(max(0, int(min(xs) + 0.5)), min(W, int(max(xs) + 0.5))):
                    img[y][x] = col
    write_png(sprite_path("SVFCA0"), img, alpha=True, grab=(W // 2, H - 1))
    for part in "BCDEFG":    # the other parts' frames need an image too (nothing to see: A shows it all)
        write_png(sprite_path("SVFC%s0" % part), [[(0, 0, 0, 0)]], alpha=True, grab=(0, 0))
    print("wrote sprites/facility/SVFCA0.png (%dx%d)" % (W, H))


def main():
    m = build()
    check_entrance(m)
    used, _ = write(m)
    sky_used, sky_parts = write(sky_roof(), "svsra", "MAP01 sky roof", -EAVE)
    make_textures(used | sky_used)
    preview(m)
    for part in "ABCDEFG":   # SurvSkyRoof's frames: placeholders (the map thing needs images; the model shows)
        write_png(sprite_path("SVSR%s0" % part), [[(0, 0, 0, 0)]], alpha=True, grab=(0, 0))
    print("sky roof parts:", "".join(sky_parts))


if __name__ == "__main__":
    main()
