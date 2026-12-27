"""Build the game's 3D props and item pickups as OBJ meshes, with their textures and
material maps, and write the definitions that put them in the game.

Run from anywhere:
  python tools/make/make_models.py                 build every model in MODELS, then the definitions
  python tools/make/make_models.py lobby_light     build only these MODELS entries (+ definitions)
  python tools/make/make_models.py --defs-only     only rewrite MODELDEF.txt and meshes/gldefs.txt
Pure standard library.

A model is geometry written in Python: quads, boxes, cylinders, mitred square rings
(Mesh), each face given a Surface (colour, texture function, shine, glow). Saving one
(Mesh.save) bakes every face into its own patch of a texture atlas and writes into
meshes/<object>/ (sprite_dirs.mesh_path; the object folder comes from the sprite prefix):
  <name>.obj    the mesh: triangles, texture coordinates, normals
  <name>.png    the skin (diffuse texture atlas)
  <name>_n.png  normal map (OpenGL convention), from each face's height (Surface.height,
                default its brightness: grooves and seams read as dents)
  <name>_s.png  specular map: Surface.spec, default guessed from the colour (specular())
  <name>_b.png  brightmap: white where a Surface glows (only written when something glows)
<name> is the sprite frame it draws, e.g. "svlla" = sprite SVLL frame A. Options of save():
cracks (damaged copies on the next frame letters, for SurvBreakable's CrackFrames /
CrackStart), ghost (a placement-ghost tint), sprite (the fallback / editor sprite in
sprites/<object>/, a front view), icon (the 32x32 inventory icon in graphics/icons/).

Definitions, regenerated in full from every mesh on disk on each run:
  MODELDEF.txt        one Model block per actor class and frame: every meshes/**/<spr><f>.obj
                      for every class whose states (its own or inherited) use sprite <spr>.
                      All of a sprite's frames are listed, not only the ones in its states:
                      cracked copies are picked by setting the frame in code.
  meshes/gldefs.txt   a material per skin: SHADER, normal, specular, the shader's roughness /
                      AO maps (<normal>_r / _ao, written by make_mesh_maps.py, which this runs:
                      numpy) and brightmap (only with a lit texel); GLDEFS.txt includes it.

Model space (what builders use): x left -> right seen from the front, y back -> front,
z up; one unit = one map unit; the actor's position is the origin, z = 0 the bottom. The
front faces the actor's angle. OBJ files store x right, y up, z front (the engine's model
axes); MODELDEF turns them with AngleOffset 90 and stretches them PIXEL_STRETCH (1.2) tall,
like the engine draws sprites: every model, the older ones (first built as voxel models,
since baked to OBJ in map units) and the new ones alike, so props stacked on each other
(a monitor on a counter at a UDMF height) still line up.
"""
import argparse
import math
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
from pngio import hsv, read_png, write_png  # noqa: E402
from sprite_dirs import mesh_path, sprite_path  # noqa: E402

ROOT = toolpaths.ROOT
MESHES = os.path.join(ROOT, "meshes")
MODELDEF = os.path.join(ROOT, "MODELDEF.txt")
GLDEFS = os.path.join(ROOT, "GLDEFS.txt")
MATERIALS = os.path.join(MESHES, "gldefs.txt")
ZSCRIPT = os.path.join(ROOT, "zscript")
ICONS = os.path.join(ROOT, "graphics", "icons")

PIXEL_STRETCH = 1.2         # MODELDEF Scale z: models draw 1.2x tall, like sprites
ACTOR_PITCH = {"SurvBearTentacle"}   # classes whose model is pitched with the actor (MODELDEF USEACTORPITCH)
ANGLE_OFFSET = 90           # MODELDEF AngleOffset: OBJ z front -> the actor's angle
DENSITY = 4                 # texels per map unit on a face (Mesh(density=...) overrides)
MAX_ATLAS = 2048            # past this the density drops until the atlas fits
NORMAL_STRENGTH = 2.5       # height slope -> normal tilt
GLOSSINESS = 12.0           # material glossiness / specularlevel (engine defaults 10 / 0.2)
SPECULAR_LEVEL = 0.6
SHADER = "shaders/surv/surface.fp"  # every material's shader: depth, uneven specular (see the file)


def clamp(v, lo=0, hi=255):
    return max(lo, min(hi, int(round(v))))


def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def shade(c, f):
    return tuple(clamp(v * f) for v in c[:3])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def norm(a):
    ln = math.sqrt(dot(a, a)) or 1.0
    return (a[0] / ln, a[1] / ln, a[2] / ln)


def hash_noise(p, seed=0):
    """-1..1, fixed per (rounded) point: texel grain that matches across face seams."""
    x, y, z = (int(math.floor(v * 8)) for v in p)
    h = (x * 73856093) ^ (y * 19349663) ^ (z * 83492791) ^ (seed * 2654435761)
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 32767.5 - 1.0


def specular(c):
    """0..1 shininess guessed from a colour: unsaturated greys (steel, glass) shine,
    paint and plastic a little, browns / oranges (wood, rust, cardboard, food) hardly."""
    hue, s, v = hsv(c)
    if v < 0.12:
        return 0.03
    metal = (1 - min(1.0, s / 0.22)) * min(1.0, v / 0.55)
    warm = 1.0 if (15 <= hue <= 50 and s > 0.3) else 0.0
    shine = 0.12 + 0.7 * metal + 0.12 * s * (1 - warm)
    shine *= 1 - 0.75 * warm
    return max(0.02, min(0.9, shine * (0.4 + 0.6 * v)))


# --- surfaces -------------------------------------------------------------------

class Surface:
    """What a face looks like.
    colour   base (r, g, b)
    fn       optional fn(fu, fv, p) -> (r, g, b): fu / fv 0..1 across the face (u = its
             first edge), p the model-space point; overrides colour
    noise    +- grain per texel (steps of 255)
    spec     0..1 shininess; None = guessed from the colour
    glow     True: lit (brightmap), never darkened by the room
    height   optional fn(fu, fv, p) -> 0..1 for the normal map; None = brightness
    """

    def __init__(self, colour=(128, 128, 128), fn=None, noise=3, spec=None, glow=False, height=None, seed=0):
        self.colour, self.fn, self.noise, self.spec = colour, fn, noise, spec
        self.glow, self.height, self.seed = glow, height, seed

    def texel(self, fu, fv, p):
        c = self.fn(fu, fv, p) if self.fn else self.colour
        if self.noise:
            d = hash_noise(p, self.seed) * self.noise
            c = (c[0] + d, c[1] + d, c[2] + d)
        return tuple(clamp(v) for v in c[:3])


# --- geometry -------------------------------------------------------------------

class Quad:
    __slots__ = ("p", "surf")

    def __init__(self, p, surf):
        self.p, self.surf = p, surf          # 4 corners a, b, c, d (CCW seen from outside)

    def normal(self):
        a, b, c, d = self.p
        return norm(cross(sub(c, a), sub(d, b)))


class Mesh:
    def __init__(self, density=DENSITY):
        self.quads = []
        self.density = density
        self.marks = []          # (point, radius, colour, strength): scorch / hole decals

    # building blocks ------------------------------------------------------------
    def quad(self, a, b, c, d, surf, out=None):
        """Corners a -> b (the texture's u) -> c -> d. out: a point or direction the face
        looks toward (outward normal); the corners are reordered to face it."""
        q = Quad([tuple(map(float, v)) for v in (a, b, c, d)], surf)
        if out is not None:
            if dot(q.normal(), out) < 0:
                q.p = [q.p[0], q.p[3], q.p[2], q.p[1]]
        self.quads.append(q)
        return q

    def box(self, x0, y0, z0, x1, y1, z1, surf, faces="lrbftd", surfs=None):
        """Axis-aligned box. faces: l(eft) r(ight) b(ack) f(ront) t(op) d(own). surfs: per
        face letter, overrides surf."""
        x0, x1 = min(x0, x1), max(x0, x1)
        y0, y1 = min(y0, y1), max(y0, y1)
        z0, z1 = min(z0, z1), max(z0, z1)
        s = surfs or {}
        if "l" in faces:
            self.quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), s.get("l", surf), (-1, 0, 0))
        if "r" in faces:
            self.quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), s.get("r", surf), (1, 0, 0))
        if "b" in faces:
            self.quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), s.get("b", surf), (0, -1, 0))
        if "f" in faces:
            self.quad((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), s.get("f", surf), (0, 1, 0))
        if "t" in faces:
            self.quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), s.get("t", surf), (0, 0, 1))
        if "d" in faces:
            self.quad((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0), s.get("d", surf), (0, 0, -1))

    def cylinder(self, cx, cy, z0, z1, r, surf, sides=12, caps=True, cap_surf=None):
        """Upright cylinder (a prism of `sides`)."""
        ring = [(cx + r * math.cos(2 * math.pi * i / sides), cy + r * math.sin(2 * math.pi * i / sides))
                for i in range(sides)]
        for i in range(sides):
            (ax, ay), (bx, by) = ring[i], ring[(i + 1) % sides]
            mid = ((ax + bx) / 2 - cx, (ay + by) / 2 - cy, 0)
            self.quad((ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1), surf, mid)
        if caps:
            cs = cap_surf or surf
            for i in range(0, sides, 2):   # a fan of quads (the last may repeat a corner)
                p = [ring[(i + k) % sides] for k in range(3)]
                for z, up in ((z1, 1), (z0, -1)):
                    self.quad((cx, cy, z), (p[0][0], p[0][1], z), (p[1][0], p[1][1], z), (p[2][0], p[2][1], z),
                              cs, (0, 0, up))

    def square_ring(self, outer, inner, z0, z1, surfs, sides=(0, 1, 2, 3)):
        """A square frame centred on the z axis: `outer` / `inner` half-widths, z0..z1,
        mitred corners. surfs: 'top', 'outer' (outside walls), 'inner' (inside walls) and
        'bottom', a list of (fraction, Surface) strips from the outer edge in (fractions
        sum to 1), e.g. a lit strip along each edge. sides: which to build (0 front, 1 left,
        2 back, 3 right)."""
        for k in sides:
            def rot(x, y, k=k):
                for _ in range(k):
                    x, y = -y, x
                return x, y

            def at(t, s, z):
                """t 0 = outer edge .. 1 = inner edge, s -1..1 along the side (front side, y +)."""
                w = outer + (inner - outer) * t
                x, y = rot(w * s, w)
                return (x, y, z)
            fx, fy = rot(0, 1)
            self.quad(at(0, 1, z0), at(0, -1, z0), at(0, -1, z1), at(0, 1, z1), surfs["outer"], (fx, fy, 0))
            self.quad(at(1, -1, z0), at(1, 1, z0), at(1, 1, z1), at(1, -1, z1), surfs["inner"], (-fx, -fy, 0))
            self.quad(at(0, -1, z1), at(0, 1, z1), at(1, 1, z1), at(1, -1, z1), surfs["top"], (0, 0, 1))
            t = 0.0
            for frac, srf in surfs["bottom"]:
                self.quad(at(t, -1, z0), at(t, 1, z0), at(t + frac, 1, z0), at(t + frac, -1, z0), srf, (0, 0, -1))
                t += frac

    # transforms (on quads from index `start` on) ---------------------------------
    def move(self, start, dx=0, dy=0, dz=0):
        for q in self.quads[start:]:
            q.p = [(x + dx, y + dy, z + dz) for x, y, z in q.p]

    def rotate(self, start, axis, degrees, origin=(0, 0, 0)):
        """Turn quads about a line through `origin` parallel to axis 'x', 'y' or 'z'."""
        a = math.radians(degrees)
        c, s = math.cos(a), math.sin(a)
        ox, oy, oz = origin
        for q in self.quads[start:]:
            pts = []
            for x, y, z in q.p:
                x, y, z = x - ox, y - oy, z - oz
                if axis == "x":
                    y, z = y * c - z * s, y * s + z * c
                elif axis == "y":
                    x, z = x * c + z * s, -x * s + z * c
                else:
                    x, y = x * c - y * s, x * s + y * c
                pts.append((x + ox, y + oy, z + oz))
            q.p = pts

    def mark(self, point, radius, colour=(30, 26, 22), strength=1.0):
        """A round decal baked into every face texel within radius of point (bullet hole,
        scorch): fully `colour` at the centre, fading out at the edge."""
        self.marks.append((point, radius, colour, strength))

    def bounds(self):
        pts = [p for q in self.quads for p in q.p]
        return [(min(p[i] for p in pts), max(p[i] for p in pts)) for i in range(3)]

    # baking ------------------------------------------------------------------------
    def bake(self):
        """Lay every quad's patch into an atlas and fill it: (w, h, skin, spec, glow,
        height, uvs) with uvs[i] = the 4 corners' (u, v) of quad i."""
        dens = self.density
        while True:
            sizes = []
            for q in self.quads:
                a, b, c, d = q.p
                ul = max(math.dist(a, b), math.dist(d, c))
                vl = max(math.dist(a, d), math.dist(b, c))
                sizes.append((max(2, int(math.ceil(ul * dens))), max(2, int(math.ceil(vl * dens)))))
            area = sum((w + 2) * (h + 2) for w, h in sizes)
            width = 64
            while width * width < area * 1.3:
                width *= 2
            width = max(width, max(w for w, _ in sizes) + 2)
            # shelf packing, tallest first
            order = sorted(range(len(sizes)), key=lambda i: -sizes[i][1])
            place, x, y, shelf = {}, 0, 0, 0
            for i in order:
                w, h = sizes[i]
                if x + w + 2 > width:
                    x, y, shelf = 0, y + shelf, 0
                place[i] = (x + 1, y + 1)
                x += w + 2
                shelf = max(shelf, h + 2)
            height = y + shelf
            if width <= MAX_ATLAS and height <= MAX_ATLAS:
                break
            dens *= 0.75
        H = 1
        while H < height:
            H *= 2
        W = width
        skin = [[(0, 0, 0)] * W for _ in range(H)]
        spec = [[0.0] * W for _ in range(H)]
        glow = [[False] * W for _ in range(H)]
        hgt = [[0.5] * W for _ in range(H)]
        uvs = []
        for i, q in enumerate(self.quads):
            pw, ph = sizes[i]
            px, py = place[i]
            a, b, c, d = q.p
            s = q.surf
            for r in range(-1, ph + 1):              # one texel of padding all round
                fv = min(1.0, max(0.0, 1 - (r + 0.5) / ph))
                for col in range(-1, pw + 1):
                    fu = min(1.0, max(0.0, (col + 0.5) / pw))
                    p = tuple(a[k] * (1 - fu) * (1 - fv) + b[k] * fu * (1 - fv) + c[k] * fu * fv + d[k] * (1 - fu) * fv
                              for k in range(3))
                    t = s.texel(fu, fv, p)
                    lit = s.glow
                    for mp, mr, mc, ms in self.marks:
                        dd = math.dist(p, mp)
                        if dd < mr:
                            f = ms * min(1.0, (1 - dd / mr) * 1.6)
                            t = tuple(clamp(t[k] + (mc[k] - t[k]) * f) for k in range(3))
                            if f > 0.5:
                                lit = False
                    X, Y = px + col, py + r
                    skin[Y][X] = t
                    spec[Y][X] = s.spec if s.spec is not None else specular(t)
                    glow[Y][X] = lit
                    hgt[Y][X] = s.height(fu, fv, p) if s.height else (0.3 * t[0] + 0.59 * t[1] + 0.11 * t[2]) / 255
            u0, u1 = px / W, (px + pw) / W
            v0, v1 = 1 - (py + ph) / H, 1 - py / H
            uvs.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        return W, H, skin, spec, glow, hgt, uvs, sizes, place

    def save(self, name, sprite=False, icon=False, cracks="", ghost=None):
        """Write meshes/<object>/<name>.obj + skin + maps. cracks: frame letters of damaged
        copies (light, medium, heavy: SurvBreakable's three health steps). ghost: an
        (r, g, b) tint: a see-through glowing copy for placement (all of it lit)."""
        W, H, skin, spec, glow, hgt, uvs, sizes, place = self.bake()
        if ghost:
            skin = [[shade(lerp(p, ghost, 0.7), 1.0) for p in row] for row in skin]
            glow = [[True] * W for _ in range(H)]
        path = mesh_path(name)
        base = path[:-4]
        self.write_obj(path, name, uvs)
        write_maps(base, skin, spec, glow, hgt, sizes, place)
        shown = path[len(ROOT) + 1:] if path.startswith(ROOT) else path
        print("wrote %s  %d faces  atlas %dx%d" % (shown.replace(os.sep, "/"), len(self.quads) * 2, W, H))
        if cracks:
            rects = [(place[i][0], place[i][1], sizes[i][0], sizes[i][1]) for i in range(len(sizes))]
            skins, masks = progressive_cracks(skin, rects, self.baked_density, seed=sum(map(ord, name)) * 7,
                                              stages=len(cracks))
            for letter, cracked, mask in zip(cracks, skins, masks):
                cname = name[:4] + letter
                cpath = mesh_path(cname)
                self.write_obj(cpath, cname, uvs)
                cglow = [[g and not m for g, m in zip(gr, mr)] for gr, mr in zip(glow, mask)]
                write_maps(cpath[:-4], cracked, spec, cglow, [[(0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2]) / 255
                                                               for p in row] for row in cracked], sizes, place)
        if sprite:
            img = self.render(skin, uvs, view="front")
            write_png(sprite_path(name.upper() + "0"), img, alpha=True, grab=(len(img[0]) // 2, len(img)))
        if icon:
            img = self.render(skin, uvs, view="icon", size=32)
            os.makedirs(ICONS, exist_ok=True)
            write_png(os.path.join(ICONS, name[:4].upper() + "ICON.png"), img, alpha=True)

    def write_obj(self, path, name, uvs):
        out = ["# %s: generated by tools/make/make_models.py; map units, x right, y up (base 0), z front" % name,
               "o %s" % name]
        vi = 1
        for q, uv in zip(self.quads, uvs):
            n = q.normal()
            # model (x right, y front, z up) -> OBJ (x right, y up, z front)
            pts = [(x, z, y) for x, y, z in q.p]
            on = (n[0], n[2], n[1])
            for p in pts:
                out.append("v %.4f %.4f %.4f" % p)
            for u, v in uv:
                out.append("vt %.6f %.6f" % (u, v))
            out.append("vn %.4f %.4f %.4f" % on)
            tris = [(0, 1, 2), (0, 2, 3)]
            # counter-clockwise from outside in OBJ space (the axis swap mirrors the order)
            if dot(cross(sub(pts[1], pts[0]), sub(pts[2], pts[0])), on) < 0:
                tris = [(0, 2, 1), (0, 3, 2)]
            ni = (vi - 1) // 4 + 1
            for t in tris:
                out.append("f " + " ".join("%d/%d/%d" % (vi + k, vi + k, ni) for k in t))
            vi += 4
        with open(path, "w", newline="\n") as f:
            f.write("\n".join(out) + "\n")

    # pictures ------------------------------------------------------------------------
    def render(self, skin, uvs, view="front", size=None, scale=1.0):
        """Draw the model into an RGBA image. front: orthographic from the front at
        `scale` pixels per unit (bottom-anchored, for a fallback sprite). icon: from above
        the front-right, fitted into size x size (4x supersampled)."""
        faces = []
        for q, uv in zip(self.quads, uvs):
            n = q.normal()
            for t in ((0, 1, 2), (0, 2, 3)):
                faces.append(([q.p[k] for k in t], [uv[k] for k in t], n, q.surf.glow))
        return render_faces(faces, skin, view, size, scale)


def load_obj(path):
    """An OBJ written by this script (or baked from the old voxel models) as render faces:
    ([3 model-space points], [3 uvs], normal, glow False)."""
    v, vt, vn, faces = [], [], [], []
    for line in open(path):
        a = line.split()
        if not a:
            continue
        if a[0] == "v":
            x, y, z = map(float, a[1:4])
            v.append((x, z, y))                      # OBJ (x, y up, z front) -> model (x, y front, z up)
        elif a[0] == "vt":
            vt.append(tuple(map(float, a[1:3])))
        elif a[0] == "vn":
            x, y, z = map(float, a[1:4])
            vn.append((x, z, y))
        elif a[0] == "f":
            idx = [[int(i) if i else 0 for i in c.split("/")] + [0, 0] for c in a[1:4]]
            pts = [v[i[0] - 1] for i in idx]
            uvs = [vt[i[1] - 1] if i[1] else (0, 0) for i in idx]
            n = vn[idx[0][2] - 1] if idx[0][2] else norm(cross(sub(pts[1], pts[0]), sub(pts[2], pts[0])))
            faces.append((pts, uvs, n, False))
    return faces


def render_faces(faces, skin, view="front", size=None, scale=1.0):
    """Rasterise faces ([3 model points], [3 uvs], normal, glow) with the skin: see Mesh.render."""
    if True:
        H, W = len(skin), len(skin[0])
        light = norm((-0.4, 0.6, 0.8))
        if view == "front":
            def proj(p):
                return (p[0], -p[2], -p[1])       # screen x, screen y (down), depth (smaller = nearer)
        else:
            yaw, pitch = math.radians(35), math.radians(32)

            def proj(p):
                x, y, z = p
                x, y = x * math.cos(yaw) - y * math.sin(yaw), x * math.sin(yaw) + y * math.cos(yaw)
                y, z = y * math.cos(pitch) + z * math.sin(pitch), -y * math.sin(pitch) + z * math.cos(pitch)
                return (x, -z, -y)
        tris = []
        for pts, uv, n, glow in faces:
            f = 1.0 if glow else 0.55 + 0.45 * max(0.0, dot(n, light))
            tris.append(([proj(p) for p in pts], uv, f))
        xs = [v[0] for t in tris for v in t[0]]
        ys = [v[1] for t in tris for v in t[0]]
        if view == "front":
            ss = scale
            ox, oy = -min(xs) * ss, -min(ys) * ss
            w, h = max(1, int(math.ceil((max(xs) - min(xs)) * ss))), max(1, int(math.ceil((max(ys) - min(ys)) * ss)))
        else:
            ss_out = size
            span = max(max(xs) - min(xs), max(ys) - min(ys))
            k = 4
            ss = (ss_out - 2) * k / span
            w = h = ss_out * k
            ox = (w - (max(xs) - min(xs)) * ss) / 2 - min(xs) * ss
            oy = (h - (max(ys) - min(ys)) * ss) / 2 - min(ys) * ss
        img = [[None] * w for _ in range(h)]
        zb = [[1e9] * w for _ in range(h)]
        for pts, uv, f in tris:
            P = [(x * ss + ox, y * ss + oy, z) for x, y, z in pts]
            area = (P[1][0] - P[0][0]) * (P[2][1] - P[0][1]) - (P[2][0] - P[0][0]) * (P[1][1] - P[0][1])
            if abs(area) < 1e-9:
                continue
            x0, x1 = max(0, int(min(p[0] for p in P))), min(w - 1, int(max(p[0] for p in P)) + 1)
            y0, y1 = max(0, int(min(p[1] for p in P))), min(h - 1, int(max(p[1] for p in P)) + 1)
            for yy in range(y0, y1 + 1):
                for xx in range(x0, x1 + 1):
                    cx, cy = xx + 0.5, yy + 0.5
                    w0 = ((P[1][0] - cx) * (P[2][1] - cy) - (P[2][0] - cx) * (P[1][1] - cy)) / area
                    w1 = ((P[2][0] - cx) * (P[0][1] - cy) - (P[0][0] - cx) * (P[2][1] - cy)) / area
                    w2 = 1 - w0 - w1
                    if w0 < -1e-6 or w1 < -1e-6 or w2 < -1e-6:
                        continue
                    z = w0 * P[0][2] + w1 * P[1][2] + w2 * P[2][2]
                    if z >= zb[yy][xx]:
                        continue
                    zb[yy][xx] = z
                    u = w0 * uv[0][0] + w1 * uv[1][0] + w2 * uv[2][0]
                    v = w0 * uv[0][1] + w1 * uv[1][1] + w2 * uv[2][1]
                    c = skin[min(H - 1, max(0, int((1 - v) * H)))][min(W - 1, max(0, int(u * W)))]
                    img[yy][xx] = shade(c, f)
        if view == "front":
            return [[(p + (255,)) if p else (0, 0, 0, 0) for p in row] for row in img]
        out = []
        for Y in range(size):
            row = []
            for X in range(size):
                acc, n = [0, 0, 0], 0
                for yy in range(Y * 4, Y * 4 + 4):
                    for xx in range(X * 4, X * 4 + 4):
                        if img[yy][xx]:
                            n += 1
                            for c in range(3):
                                acc[c] += img[yy][xx][c]
                row.append((acc[0] // n, acc[1] // n, acc[2] // n, n * 255 // 16) if n else (0, 0, 0, 0))
            out.append(row)
        return out


# --- maps -------------------------------------------------------------------------

def write_brightmap(path, px):
    """A brightmap only if something glows (an all-black one is never loaded: the material
    names a brightmap only when it has lit texels); a stale one is removed."""
    if any(c for row in px for p in row for c in p[:3]):
        write_png(path, px)
    elif os.path.exists(path):
        os.remove(path)


def read_brightmap(path, w, h):
    """A skin's brightmap, or all black if it has none."""
    if os.path.isfile(path):
        return read_png(path)[2]
    return [[(0, 0, 0)] * w for _ in range(h)]


def write_maps(base, skin, spec, glow, hgt, sizes, place):
    H, W = len(skin), len(skin[0])
    write_png(base + ".png", skin)
    write_png(base + "_s.png", [[(clamp(s * 255),) * 3 for s in row] for row in spec])
    write_brightmap(base + "_b.png", [[(255, 255, 255) if g else (0, 0, 0) for g in row] for row in glow])
    # per patch (with its 1-texel padding): no slopes across patch borders
    rects = [(place[i][0], place[i][1], sizes[i][0], sizes[i][1]) for i in range(len(sizes))]
    write_png(base + "_n.png", normal_from_height(hgt, rects))


def normal_from_height(hgt, rects, pad=1):
    """Normal map (OpenGL convention) from a 0..1 height field, slopes only inside each
    patch rect (x, y, w, h) plus `pad` texels round it; elsewhere flat."""
    H, W = len(hgt), len(hgt[0])
    nm = [[(128, 128, 255)] * W for _ in range(H)]
    for px, py, pw, ph in rects:
        for y in range(max(0, py - pad), min(H, py + ph + pad)):
            for x in range(max(0, px - pad), min(W, px + pw + pad)):
                def h(xx, yy):
                    xx = min(px + pw - 1 + pad, max(px - pad, xx), W - 1)
                    yy = min(py + ph - 1 + pad, max(py - pad, yy), H - 1)
                    return hgt[max(0, yy)][max(0, xx)]
                dx = h(x + 1, y) - h(x - 1, y)
                dy = h(x, y + 1) - h(x, y - 1)
                n = norm((-dx * NORMAL_STRENGTH, dy * NORMAL_STRENGTH, 1.0))
                nm[y][x] = tuple(clamp((v * 0.5 + 0.5) * 255) for v in n)
    return nm


CRACK_START = (0.32, 0.33, 0.35)   # share of a face's cracks that first show at stage 1 / 2 / 3
CRACK_AREA = 120                   # one crack per this many square map units of a face (+1, often +2)
CRACK_LENGTH = (6, 15)             # a crack's full length, map units
BRANCH_LENGTH = (3, 8)
CRACK_DARK = 0.1                   # crack line: this much of the colour left
CRACK_EDGE = 0.3                   # its widened sides


def crack_growth(stage, first, stages):
    """Share of a crack's path showing at `stage`: 40 % when it appears, all of it at the
    last stage."""
    if stage >= stages or first >= stages:
        return 1.0
    return 0.4 + 0.6 * (stage - first) / (stages - first)


def progressive_cracks(skin, rects, density, seed, stages=3):
    """Damaged copies of a skin, one per stage, that only ever add damage: stage k has
    everything stage k-1 has, plus more. Every crack is planned once (start, wandering
    path, branches) from one seed; a crack appears at its start stage and grows along its
    path with each later stage (40 %, 70 %, all of it for one from stage 1: crack_growth),
    widening a texel per stage after it appears (up to 3), chipped (lighter) along one edge from the
    stage after they appear. rects: the atlas patches (x, y, w, h) cracks stay inside;
    density: texels per map unit (counts and lengths are in map units). Returns
    (skins, masks): masks[k][y][x] True where stage k+1 darkened a texel."""
    rng = random.Random(seed)
    plan = []                    # (first stage, [texels along the path], widens?)
    for px, py, pw, ph in rects:
        if pw < 2 * density or ph < 2 * density:
            continue
        area = pw * ph / (density * density)
        n = int(area / CRACK_AREA) + 1 + (1 if rng.random() < 0.5 else 0)
        for _ in range(n):
            r = rng.random()
            first = 1 if r < CRACK_START[0] else 2 if r < CRACK_START[0] + CRACK_START[1] else 3
            x, y = rng.uniform(px + 1, px + pw - 1), rng.uniform(py + 1, py + ph - 1)
            a = rng.uniform(0, 2 * math.pi)
            path = []
            for _ in range(int(rng.uniform(*CRACK_LENGTH) * density) + 2):
                a += rng.uniform(-0.55, 0.55)
                x, y = x + math.cos(a), y + math.sin(a)
                if not (px <= x < px + pw and py <= y < py + ph):
                    break
                if not path or path[-1] != (int(x), int(y)):
                    path.append((int(x), int(y)))
            if len(path) < 2:
                continue
            plan.append((first, path, first == 1, (px, py, pw, ph)))
            # a branch off its middle, one stage later (not past the last)
            if first < stages and len(path) > 4:
                bx, by = path[len(path) // 2]
                ba = a + rng.choice((-1, 1)) * rng.uniform(0.6, 1.2)
                bpath, fx, fy = [], bx + 0.5, by + 0.5
                for _ in range(int(rng.uniform(*BRANCH_LENGTH) * density) + 1):
                    ba += rng.uniform(-0.5, 0.5)
                    fx, fy = fx + math.cos(ba), fy + math.sin(ba)
                    if not (px <= fx < px + pw and py <= fy < py + ph):
                        break
                    bpath.append((int(fx), int(fy)))
                if bpath:
                    plan.append((first + 1, bpath, False, (px, py, pw, ph)))
    H, W = len(skin), len(skin[0])
    skins, masks = [], []
    for stage in range(1, stages + 1):
        out = [list(row) for row in skin]
        mask = [[False] * W for _ in range(H)]

        def darken(x, y, f, rect):
            px, py, pw, ph = rect
            if px <= x < px + pw and py <= y < py + ph and not mask[y][x]:
                out[y][x] = shade(skin[y][x], f)
                mask[y][x] = True
        for first, path, widens, rect in plan:
            if stage < first:
                continue
            frac = crack_growth(stage, first, stages)
            shown = path[:max(2, int(math.ceil(len(path) * frac)))]
            for x, y in shown:
                darken(x, y, CRACK_DARK, rect)
            # widens a step per stage after it appears (the stage-1 cracks the most)
            width = min(3, 1 + stage - first + (1 if widens and stage == stages else 0))
            if width >= 2:
                for x, y in shown[: max(2, len(shown) * 3 // 4)]:
                    darken(x + 1, y, CRACK_EDGE, rect)
            if width >= 3:
                for x, y in shown[: max(2, len(shown) // 2)]:
                    darken(x, y + 1, CRACK_EDGE, rect)
        for first, path, widens, rect in plan:          # chipped edges, after the dark lines
            if stage <= first:
                continue
            frac = crack_growth(stage, first, stages)
            px, py, pw, ph = rect
            for x, y in path[:max(2, int(math.ceil(len(path) * frac)))]:
                if px <= x < px + pw and py <= y + 1 < py + ph and not mask[y + 1][x]:
                    out[y + 1][x] = shade(skin[y + 1][x], 1.12)
        skins.append(out)
        masks.append(mask)
    return skins, masks


# --- definitions -------------------------------------------------------------------

def parse_zscript():
    """class -> (parent, set of sprites used in its States)."""
    classes, cur = {}, None
    state_re = re.compile(r'^\s*(?:\w+:\s*)?([A-Z0-9_]{4})\s+(?:[A-Z\[\]\\#]+|"[^"]+")\s+-?\d+', re.I)
    for dirpath, _, files in os.walk(ZSCRIPT):
        for fn in files:
            if not fn.endswith(".zs"):
                continue
            for line in open(os.path.join(dirpath, fn), encoding="utf-8", errors="replace"):
                code = line.split("//")[0]
                m = re.match(r"\s*class\s+(\w+)(?:\s*:\s*(\w+))?", code)
                if m:
                    cur = m.group(1)
                    classes[cur] = (m.group(2), set())
                    continue
                m = state_re.match(code)
                if m and cur and m.group(1).upper() not in ("TNT1", "GOTO", "STOP", "LOOP", "WAIT"):
                    classes[cur][1].add(m.group(1).upper())
    return classes


def sprites_of(cls, classes, seen=None):
    seen = seen or set()
    if cls not in classes or cls in seen:
        return set()
    seen.add(cls)
    parent, own = classes[cls]
    return own | sprites_of(parent, classes, seen)


def all_meshes():
    """(folder, name) of every meshes/<folder>/<name>.obj with its skin (<name>.png) or its
    surface list (<name>.skins: several textures, see read_skins)."""
    out = []
    for dirpath, _, files in os.walk(MESHES):
        for fn in files:
            if fn.endswith(".obj") and len(fn) == 9 and (
                    os.path.isfile(os.path.join(dirpath, fn[:-4] + ".png")) or
                    os.path.isfile(os.path.join(dirpath, fn[:-4] + ".skins"))):
                out.append((os.path.relpath(dirpath, MESHES).replace("\\", "/"), fn[:-4]))
    return sorted(out)


def read_skins(folder, name):
    """A multi-surface mesh's <name>.skins (tools/make/make_facility.py): one line per OBJ surface
    (usemtl group, in order): index, texture, normal map, specular map[, brightmap], file
    names in the mesh's folder. None for a mesh with one skin."""
    path = os.path.join(MESHES, folder, name + ".skins")
    if not os.path.isfile(path):
        return None
    rows = []
    for line in open(path):
        a = line.split("#")[0].split()
        if a:
            rows.append((int(a[0]), a[1], a[2], a[3], a[4] if len(a) > 4 else None))
    return rows


def sprite_lumps():
    """Upper-case names of every sprite image under sprites/."""
    out = set()
    for _, _, files in os.walk(os.path.join(ROOT, "sprites")):
        out |= {os.path.splitext(f)[0].upper() for f in files}
    return out


def has_frame(lumps, spr, frame):
    """Sprite lumps name a frame as SPRF<rot>[F<rot>] (e.g. SVCRA0, POSSA2A8)."""
    return any(n[:4] == spr and (n[4:5] == frame or n[6:7] == frame) for n in lumps)


def ensure_sprites(meshes):
    """A mesh's sprite frame must exist as an image too: the engine replaces a map thing
    whose sprite has no frames with its red '!' Unknown actor (the model is never looked
    up). Writes a front view (1 pixel per map unit, bottom-centre offsets) for every mesh
    frame that has no image: the item pickups and new models without sprite=True. It is
    also what the map editor shows."""
    lumps = sprite_lumps()
    made = []
    for folder, name in meshes:
        spr, frame = name[:4].upper(), name[4].upper()
        if has_frame(lumps, spr, frame) or read_skins(folder, name):   # multi-surface: its tool writes one
            continue
        base = os.path.join(MESHES, folder, name)
        _, _, skin = read_png(base + ".png")
        img = render_faces(load_obj(base + ".obj"), [[p[:3] for p in row] for row in skin], "front")
        write_png(sprite_path(spr + frame + "0"), img, alpha=True, grab=(len(img[0]) // 2, len(img)))
        made.append(spr + frame + "0")
    if made:
        print("wrote %d missing sprite frames: %s" % (len(made), " ".join(made)))


def write_definitions():
    meshes = all_meshes()
    ensure_sprites(meshes)
    by_sprite = {}
    for folder, name in meshes:
        by_sprite.setdefault(name[:4].upper(), []).append((name[4].upper(), folder, name))
    classes = parse_zscript()
    out = ["// Generated by tools/make/make_models.py: do not edit (rerun the script).",
           "// Every mesh meshes/<folder>/<spr><frame>.obj, for every class whose states use that",
           "// sprite (materials in meshes/gldefs.txt). Meshes are in map units; Scale z = the",
           "// 1.2 pixel stretch sprites get, AngleOffset turns the OBJ's front (z) to the actor's angle.", ""]
    blocks = 0
    for cls in sorted(classes):
        for spr in sorted(sprites_of(cls, classes)):
            for frame, folder, name in sorted(by_sprite.get(spr, ())):
                skins = read_skins(folder, name)
                out += ["Model %s" % cls, "{",
                        '\tPath "meshes/%s"' % folder,
                        '\tModel 0 "%s.obj"' % name]
                if skins:
                    out += ['\tSurfaceSkin 0 %d "%s"' % (i, tex) for i, tex, _, _, _ in skins]
                else:
                    out.append('\tSkin 0 "%s.png"' % name)
                if cls in ACTOR_PITCH:
                    out.append("\tUSEACTORPITCH")
                out += ["\tScale 1 1 %g" % PIXEL_STRETCH,
                        "\tAngleOffset %g" % ANGLE_OFFSET,
                        "\tFrameIndex %s %s 0 0" % (spr, frame),
                        "}", ""]
                blocks += 1
    with open(MODELDEF, "w", newline="\n") as f:
        f.write("\n".join(out))
    mats = ["// Generated by tools/make/make_models.py: do not edit (rerun the script).",
            "// Material for every mesh skin in meshes/ (included from GLDEFS.txt).", ""]
    lit = []
    for folder, name in meshes:
        skins = read_skins(folder, name)
        if skins:
            for _, tex, nrm, spc, brt in skins:
                p = "meshes/%s/" % folder
                mats += ['material texture "%s%s"' % (p, tex), "{",
                         '\tshader "%s"' % SHADER,
                         '\tnormal "%s%s"' % (p, nrm),
                         '\tspecular "%s%s"' % (p, spc),
                         "\tglossiness %g" % GLOSSINESS,
                         "\tspecularlevel %g" % SPECULAR_LEVEL] + shader_maps(p + nrm)
                if brt:
                    mats.append('\tbrightmap "%s%s"' % (p, brt))
                mats += ["}", ""]
            continue
        p = "meshes/%s/%s" % (folder, name)
        mats += ['material texture "%s.png"' % p, "{",
                 '\tshader "%s"' % SHADER,
                 '\tnormal "%s_n.png"' % p,
                 '\tspecular "%s_s.png"' % p,
                 "\tglossiness %g" % GLOSSINESS,
                 "\tspecularlevel %g" % SPECULAR_LEVEL] + shader_maps(p + "_n.png")
        b = os.path.join(MESHES, folder, name + "_b.png")
        if os.path.isfile(b) and any(px[0] for row in read_png(b)[2] for px in row):
            mats.append('\tbrightmap "%s_b.png"' % p)
            lit.append(name)
        mats += ["}", ""]
    with open(MATERIALS, "w", newline="\n") as f:
        f.write("\n".join(mats))
    inc = '#include "meshes/gldefs.txt"'
    raw = open(GLDEFS, newline="").read()
    if inc not in raw:
        nl = "\r\n" if "\r\n" in raw else "\n"
        with open(GLDEFS, "w", newline="") as f:
            f.write(raw.rstrip("\r\n") + nl + nl + "// mesh materials (tools/make/make_models.py)" + nl + inc + nl)
    print("%d meshes, %d MODELDEF frames, %d with a brightmap" % (len(meshes), blocks, len(lit)))
    try:                                    # the shader's roughness / AO maps (numpy)
        import make_mesh_maps
    except ImportError:
        print("numpy missing: run tools/make/make_mesh_maps.py where it is (the shader needs its maps)")
    else:
        make_mesh_maps.update(quiet=True)


def shader_maps(normal):
    """SHADER's extra maps for a material whose normal map is `normal` (make_mesh_maps.py)."""
    base = normal[:-len("_n.png")] if normal.endswith("_n.png") else normal[:-4]
    return ['\ttexture roughmap "%s_r.png"' % base, '\ttexture aomap "%s_ao.png"' % base]


# =================================================================================
# Models. Each builder saves its frames; register it in MODELS.
# =================================================================================

# --- Lobby ceiling light (SurvLobbyLight, LOBBY) --------------------------------------
# A square LED flush mount: two nested square
# rings of white powder-coated aluminium, the smaller hanging below the bigger on four
# rods, their edges glowing warm white acrylic, a mounting plate against the ceiling.
# 56 units across, 8 high; the pivot is its bottom (the actor hangs it under the ceiling).
#   a lit     b off (flickering out)     c shot up, lit     d shot up, off
# Shot up: bullet holes scorched round, the inner ring hanging askew off two rods, a run
# of the outer ring's LEDs dead. Colours sampled from PixelLab renders of the reference
# (references/lobby_light/pixellab/overhead_0 / _3.png, git-ignored): the housing whites
# and the glow's profile from the white core out to the amber edge.
LL_HOUSING = (232, 231, 226)
LL_SHADOW = (200, 200, 197)
LL_GLOW = ((255, 251, 228), (254, 249, 175), (252, 226, 124), (238, 159, 60))   # core -> edge
LL_DULL = ((214, 211, 201), (206, 203, 192), (198, 195, 184), (190, 186, 174))  # the acrylic, unlit


def profile(colours, t):
    """Colour at t 0..1 along a gradient of colours."""
    t = max(0.0, min(1.0, t)) * (len(colours) - 1)
    i = min(len(colours) - 2, int(t))
    return lerp(colours[i], colours[i + 1], t - i)


def lobby_light(lit, shot):
    m = Mesh(density=6)
    g = LL_GLOW if lit else LL_DULL
    housing = Surface(LL_HOUSING, noise=2, spec=0.35)
    shadow = Surface(LL_SHADOW, noise=2, spec=0.25)
    # the lit acrylic: brightest along the middle of a strip / the bottom of a wall
    strip = Surface(fn=lambda fu, fv, p: profile(g[:3], abs(fv - 0.5) * 2), noise=1, spec=0.5, glow=lit,
                    height=lambda fu, fv, p: 0.5)
    wall = Surface(fn=lambda fu, fv, p: profile(g, fv * 0.9), noise=1, spec=0.5, glow=lit,
                   height=lambda fu, fv, p: 0.5)
    dead = Surface(fn=lambda fu, fv, p: profile(LL_DULL, fv * 0.9), noise=1, spec=0.5)
    m.box(-15, -15, 7, 15, 15, 8, shadow, faces="lrbfd")                     # mounting plate
    outer = {"top": shadow, "outer": wall, "inner": wall,
             "bottom": [(0.18, strip), (0.64, housing), (0.18, strip)]}
    if shot:
        # a run of dead LEDs: the outer ring's left side stays dark. Built the same way
        # lit or not, so both frames have the same faces in the same order and the
        # bullet holes below land in the same spots (the flicker swaps the frames)
        m.square_ring(28, 21, 4, 7, outer, sides=(0, 2, 3))
        dull = Surface(LL_DULL[1], noise=1, spec=0.5)
        m.square_ring(28, 21, 4, 7, {"top": shadow, "outer": dead, "inner": dead,
                                     "bottom": [(0.18, dull), (0.64, housing), (0.18, dull)]}, sides=(1,))
    else:
        m.square_ring(28, 21, 4, 7, outer)                                   # outer ring
    rods = [(0, 15), (0, -15), (15, 0), (-15, 0)]
    if shot:
        rods = [(0, -15), (-15, 0)]    # the two on the front-right side have pulled out
    for x, y in rods:
        m.box(x - 0.4, y - 0.4, 3.5, x + 0.4, y + 0.4, 7, shadow, faces="lrbf")
    start = len(m.quads)
    inner = {"top": shadow, "outer": wall, "inner": wall,
             "bottom": [(0.2, strip), (0.6, housing), (0.2, strip)]}
    m.square_ring(18, 12, 1, 3.5, inner)                                     # inner ring
    if shot:
        m.rotate(start, "x", -9, origin=(0, -18, 3.5))                        # sags at the front
        m.rotate(start, "y", 6, origin=(-18, 0, 3.5))                         # ... and the right
        rng = random.Random(911)
        for _ in range(8):                                                    # bullet holes
            q = rng.choice([q for q in m.quads if q.normal()[2] < -0.5])
            fu, fv = rng.uniform(0.2, 0.8), rng.uniform(0.2, 0.8)
            a, b, c, d = q.p
            p = tuple(a[k] * (1 - fu) * (1 - fv) + b[k] * fu * (1 - fv) + c[k] * fu * fv + d[k] * (1 - fu) * fv
                      for k in range(3))
            m.mark(p, rng.uniform(2.2, 3.2), (52, 44, 36), 0.85)              # scorch
            m.mark(p, 0.9, (12, 10, 10), 1.0)                                 # the hole
    return m


def lobby_lights():
    for frame, lit, shot in (("a", True, False), ("b", False, False), ("c", True, True), ("d", False, True)):
        lobby_light(lit, shot).save("svll" + frame, sprite=True)


# --- First-search hint (hint.zs) --------------------------------------------------
# A yellow arrow pointing down, bouncing and turning over CANYON's first supply box, all
# lit so it reads at night: an extruded arrow, tip at z 0. The labels above it ("SEARCH"
# SVHTA0, "PICK UP" SVHTB0, "BREAK" SVHTC0, "CRAFT" SVHTD0) are sprites put together from our big font's glyphs, recoloured yellow.
HA_FACE = (255, 214, 48)
HA_EDGE = (226, 150, 22)
HA_HALF = 3.5            # half thickness
HA_HEAD = (15, 18)       # head half width, height
HA_SHAFT = (6, 42)       # shaft half width, top


def search_arrow():
    m = Mesh(density=4)
    flat = lambda fu, fv, p: 0.5
    face = Surface(HA_FACE, noise=2, spec=0.4, glow=True, height=flat)
    edge = Surface(HA_EDGE, noise=2, spec=0.4, glow=True, height=flat)
    hw, hh = HA_HEAD
    sw, top = HA_SHAFT
    t = HA_HALF
    for y in (t, -t):                                        # front and back faces
        m.quad((-hw, y, hh), (hw, y, hh), (0, y, 0), (0, y, 0), face, (0, y, 0))     # head
        m.quad((-sw, y, hh), (sw, y, hh), (sw, y, top), (-sw, y, top), face, (0, y, 0))  # shaft
    m.box(-sw, -t, hh, sw, t, top, edge, faces="lrt")        # shaft sides, top
    for sx in (-1, 1):
        m.quad((sx * sw, -t, hh), (sx * hw, -t, hh), (sx * hw, t, hh), (sx * sw, t, hh), edge, (0, 0, 1))  # ledge
        m.quad((sx * hw, -t, hh), (0, -t, 0), (0, t, 0), (sx * hw, t, hh), edge, (sx, 0, -0.8))       # slant
    m.save("svhaa", sprite=True)
    search_labels()


SPACE_W = 7              # the big font has no space glyph


def search_labels():
    search_label("SEARCH", "A")
    search_label("PICK UP", "B")
    search_label("BREAK", "C")
    search_label("CRAFT", "D")


def search_label(text, frame):
    font = os.path.join(ROOT, "fonts", "bigfont")
    glyphs = [(SPACE_W, 1, None) if c == " " else read_png(os.path.join(font, "%04X.png" % ord(c))) for c in text]
    w = sum(g[0] for g in glyphs) - (len(glyphs) - 1)          # the outlines overlap a pixel
    h = max(g[1] for g in glyphs)
    img = [[None] * w for _ in range(h)]
    x = 0
    for gw, gh, px in glyphs:
        for r in range(gh if px else 0):
            for c in range(gw):
                p = px[r][c]
                if len(p) > 3 and p[3] < 128:
                    continue
                v = p[0]                                       # 255 face, 169 shade, 24 outline
                col = (255, 232, 64) if v > 200 else (232, 168, 28) if v > 100 else (36, 24, 6)
                if img[r][x + c] is None or v > 100:
                    img[r][x + c] = col + (255,)
        x += gw - 1
    write_png(sprite_path("SVHT%s0" % frame), [[p if p else (0, 0, 0, 0) for p in row] for row in img], alpha=True,
              grab=(w // 2, h))
    print("wrote sprite SVHT%s0 %r (%dx%d)" % (frame, text, w, h))


# --- Damaged copies of the older breakable props ----------------------------------
# The models first built as voxels have no builder, but their damage frames are made
# here from the intact mesh: the same geometry with progressive_cracks drawn into its
# skin, so each health step adds cracks and grows the old ones (SurvBreakable's
# CrackFrames / CrackStart pick them). intact mesh -> frame letter of its first cracked
# copy (the next two letters are the heavier stages).
LEGACY_CRACKS = {
    "svcra": "c", "svcrb": "f",          # crate closed / open
    "svdka": "c", "svdkb": "f",          # desk
    "svpca": "c", "svpcb": "f",          # computer
    "svtca": "g", "svtcf": "j",          # trash can closed / resting open
    "svmba": "c", "svmbb": "f",          # military supply box
    "svjca": "c", "svjcb": "f",          # janitor cart
    "svlka": "c", "svlkb": "f",          # locker closed / door open
    "svfra": "c", "svfrb": "f",          # fridge
    "svtoa": "c", "svtob": "f",          # toilet
    "svjsa": "c", "svjsb": "f",          # janitor shelf
    "svrca": "e", "svrcb": "h", "svrcc": "k",                 # reception counter segments
    "svrda": "c", "svrdb": "f",          # reception drawers
    "svmna": "b",                        # desk monitor (+ keyboard, mouse)
    "svoca": "c", "svocb": "f",          # office chair upright / tipped
    "svlca": "e", "svlcb": "h", "svlcc": "k", "svlcd": "n",   # lobby chairs
    "svcfa": "b",                        # coffee table
    "svpla": "d", "svplb": "g", "svplc": "j",                 # potted plant alive / dead / fallen
    "svkna": "c", "svknb": "f",          # kitchen counter plain / sink
    "svkba": "c", "svkbb": "f",          # kitchen cupboard closed / drawer out
    "svvca": "b",                        # vent cover
    "svmpa": "b", "svwfa": "b",          # mop bucket, wet floor sign
    "svcta": "b",                        # crafting table
    "svmwa": "c", "svmwb": "f",          # microwave off / running
    "svbta": "b",                        # break room table
    "svkca": "c", "svkcb": "f",          # kitchen chair upright / knocked over
}
LEGACY_DENSITY = 1                       # their atlases: one texel per map unit


def obj_rects(obj, W, H):
    """The atlas patches (x, y, w, h) an OBJ's faces use: each face's texture rect."""
    vt, rects = [], set()
    for line in open(obj):
        a = line.split()
        if not a:
            continue
        if a[0] == "vt":
            vt.append((float(a[1]) * W, (1 - float(a[2])) * H))
        elif a[0] == "f":
            pts = [vt[int(c.split("/")[1]) - 1] for c in a[1:4]]
            x0 = int(math.floor(min(p[0] for p in pts) + 1e-3))
            x1 = int(math.ceil(max(p[0] for p in pts) - 1e-3))
            y0 = int(math.floor(min(p[1] for p in pts) + 1e-3))
            y1 = int(math.ceil(max(p[1] for p in pts) - 1e-3))
            if x1 > x0 and y1 > y0:
                rects.add((x0, y0, x1 - x0, y1 - y0))
    return sorted(rects)


def legacy_cracks():
    meshes = dict((name, folder) for folder, name in all_meshes())
    for intact, first in sorted(LEGACY_CRACKS.items()):
        folder = meshes[intact]
        base = os.path.join(MESHES, folder, intact)
        W, H, px = read_png(base + ".png")
        skin = [[p[:3] for p in row] for row in px]
        bpx = read_brightmap(base + "_b.png", W, H)
        _, _, spx = read_png(base + "_s.png")
        rects = obj_rects(base + ".obj", W, H)
        skins, masks = progressive_cracks(skin, rects, LEGACY_DENSITY, seed=sum(map(ord, intact)) * 7)
        obj = open(base + ".obj").read().splitlines()
        for k, (cracked, mask) in enumerate(zip(skins, masks)):
            cname = intact[:4] + chr(ord(first) + k)
            cbase = os.path.join(MESHES, folder, cname)
            with open(cbase + ".obj", "w", newline="\n") as f:
                f.write("\n".join(("o %s" % cname) if ln.startswith("o ") else
                                  ("# %s: %s with damage stage %d drawn into its skin (make_models.py legacy_cracks)"
                                   % (cname, intact, k + 1)) if ln.startswith("#") else ln for ln in obj) + "\n")
            write_png(cbase + ".png", cracked)
            write_png(cbase + "_s.png", [[p[:3] for p in row] for row in spx])
            write_brightmap(cbase + "_b.png", [[(0, 0, 0) if m else p[:3] for p, m in zip(br, mr)] for br, mr in zip(bpx, mask)])
            hgt = [[(0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2]) / 255 for p in row] for row in cracked]
            write_png(cbase + "_n.png", normal_from_height(hgt, rects, pad=0))
            # its sprite (front view) shows the same damage
            img = render_faces(load_obj(cbase + ".obj"), cracked, "front")
            write_png(sprite_path(cname.upper() + "0"), img, alpha=True, grab=(len(img[0]) // 2, len(img)))
        print("cracks %s -> %s" % (intact, "".join(chr(ord(first) + k) for k in range(3))))


# --- Wood Scrap (SurvWoodScrap, item pickup) ------------------------------------------
# A little heap of snapped boards: short pieces with jagged, pale broken ends lying across
# each other, loose splinters round them and a bent nail still in one.
WS_WOODS = ((172, 120, 66), (122, 80, 44), (158, 142, 116), (190, 140, 82))      # board colours
WS_BREAK = (236, 206, 150)       # fresh wood where it snapped


def wood_surface(colour, seed, broken=False):
    def fn(fu, fv, p):
        if broken:                                           # a tip: pale, darkening back to the board
            return lerp(colour, WS_BREAK, 0.35 + 0.65 * fu)
        wave = math.sin(fv * 17 + seed + 1.3 * math.sin(fu * 5 + seed * 2))
        streak = math.sin(fv * 41 + seed * 3 + 0.8 * math.sin(fu * 9))
        return shade(colour, 0.94 + 0.13 * wave + (-0.2 if streak > 0.86 else 0))
    return Surface(colour, fn=fn, noise=5, spec=0.06, seed=seed)


def broken_board(m, rng, length, width, thick, colour, seed, strips=3):
    """A snapped piece of board along x, its middle at the origin, bottom at z 0: strips side by
    side, each ending in its own splinter at both ends."""
    wood, tip = wood_surface(colour, seed), wood_surface(colour, seed + 5, broken=True)
    cuts = [-width / 2] + sorted(rng.uniform(-0.3, 0.3) * width / strips + width * (i / strips - 0.5)
                                 for i in range(1, strips)) + [width / 2]
    for y0, y1 in zip(cuts, cuts[1:]):
        ends = [length / 2 + rng.uniform(-0.12, 0.06) * length for _ in (0, 1)]
        xa, xb = -ends[0], ends[1]
        m.quad((xa, y0, thick), (xb, y0, thick), (xb, y1, thick), (xa, y1, thick), wood, (0, 0, 1))
        # (corners in the order that faces out, so u runs along the board and the grain with it)
        m.quad((xa, y1, 0), (xb, y1, 0), (xb, y0, 0), (xa, y0, 0), wood, (0, 0, -1))
        m.quad((xb, y1, 0), (xa, y1, 0), (xa, y1, thick), (xb, y1, thick), wood, (0, 1, 0))
        m.quad((xa, y0, 0), (xb, y0, 0), (xb, y0, thick), (xa, y0, thick), wood, (0, -1, 0))
        for x, s in ((xa, -1), (xb, 1)):                     # the splinter: four sides to a point
            t = (x + s * rng.uniform(0.8, 2.6), rng.uniform(y0, y1), rng.uniform(0.15, 0.95) * thick)
            for a, b, out in (((x, y0, thick), (x, y1, thick), (s, 0, 2)), ((x, y0, 0), (x, y1, 0), (s, 0, -2)),
                              ((x, y1, 0), (x, y1, thick), (s, 2, 0)), ((x, y0, 0), (x, y0, thick), (s, -2, 0))):
                q = Quad([a, t, t, b], tip)
                m.quad(*((a, t, t, b) if dot(q.normal(), out) > 0 else (b, t, t, a)), tip)


def wood_scrap():
    m = Mesh(density=8)
    rng = random.Random(2)
    # length, width, thickness, colour, turn, tilt along it, where (x, y, z)
    for n, (ln, wd, th, col, yaw, pitch, at) in enumerate((
            (11.5, 3.2, 1.1, 0, 12, 0, (-1.0, 2.6, 0)),
            (9.5, 2.8, 1.0, 1, -24, 0, (0.8, -2.2, 0)),
            (8.5, 2.6, 0.9, 2, 62, 4, (-2.6, 0.4, 1.4)),
            (7.0, 2.2, 0.9, 3, -50, -5, (2.8, 1.2, 1.5)),
            (4.2, 0.8, 0.5, 3, 20, 0, (5.6, -3.4, 0)),
            (3.6, 0.7, 0.5, 0, -50, 0, (-6.2, -2.4, 0)),
            (3.0, 0.7, 0.5, 3, 75, 0, (6.6, 2.6, 0)))):
        start = len(m.quads)
        broken_board(m, rng, ln, wd, th, WS_WOODS[col], n, strips=3 if wd > 2 else 1)
        if n == 2:                                           # the bent nail
            rust = Surface((112, 92, 78), noise=6, spec=0.45)
            m.box(1.6, -0.15, th, 1.9, 0.15, th + 1.5, rust)
            k = len(m.quads)
            m.box(1.6, -0.15, th + 1.3, 1.9, 0.15, th + 2.4, rust)
            m.box(1.4, -0.35, th + 2.3, 2.1, 0.35, th + 2.5, rust)
            m.rotate(k, "y", 48, origin=(1.75, 0, th + 1.4))
        m.rotate(start, "y", pitch)
        m.rotate(start, "z", yaw)
        m.move(start, *at)
    m.save("svwsa", sprite=True, icon=True)


# --- Metal Tubing (SurvMetalTubing, item pickup) ---------------------------------------
# Three cut lengths of steel tube, hollow, two side by side and one across them, with threaded ends.
def tube_surface(colour, seed, length, thread=1.5):
    def fn(fu, fv, p):
        x = (fu - 0.5) * length
        end = length / 2 - abs(x)
        c = shade(colour, 1 + 0.06 * math.sin(x * 2.3 + seed) + 0.05 * math.sin(fv * 9 + seed))
        if end < thread:                                     # cut thread: bright crests, dark grooves
            return shade(c, 1.22 if int(end * 4) % 2 else 0.62)
        if math.sin(x * 1.7 + seed * 2.1) + math.sin(p[1] * 2.9 + p[2] * 2.3 + seed) > 1.45:
            return lerp(c, (124, 78, 48), 0.6)               # rust bloom
        return c
    return Surface(colour, fn=fn, noise=5, spec=0.6, seed=seed)


def tube(m, length, r, wall, colour, seed, sides=12):
    """A hollow tube along x, its middle at the origin."""
    bore = Surface(shade(colour, 0.32), noise=4, spec=0.15, seed=seed)
    rim = Surface(shade(colour, 1.3), noise=5, spec=0.75, seed=seed)
    h = length / 2
    ring = [(math.cos(2 * math.pi * i / sides), math.sin(2 * math.pi * i / sides)) for i in range(sides)]
    for i in range(sides):
        (ay, az), (by, bz) = ring[i], ring[(i + 1) % sides]
        n = (0, ay + by, az + bz)
        # (the engine lights a model evenly: the roundness is in the skin, a bright line along the top)
        lit = 0.5 + 0.28 * (n[2] / 2 + 1) + (0.3 if n[2] > 1.6 and n[1] > 0 else 0)
        out = tube_surface(shade(colour, lit), seed, length)
        ri = r - wall
        m.quad((-h, ay * r, az * r), (h, ay * r, az * r), (h, by * r, bz * r), (-h, by * r, bz * r), out, n)
        m.quad((-h, ay * ri, az * ri), (h, ay * ri, az * ri), (h, by * ri, bz * ri), (-h, by * ri, bz * ri),
               bore, (0, -n[1], -n[2]))
        for x in (-h, h):
            m.quad((x, ay * ri, az * ri), (x, ay * r, az * r), (x, by * r, bz * r), (x, by * ri, bz * ri), rim, (x, 0, 0))


def metal_tubing():
    m = Mesh(density=8)
    r = 1.6
    for n, (length, colour, yaw, at) in enumerate((
            (14.0, (138, 142, 146), 4, (0.6, 2.5, r)),
            (12.5, (118, 124, 134), -5, (-0.8, -2.3, r)),
            (13.0, (156, 158, 158), 32, (0.2, 0.0, 3 * r)))):
        start = len(m.quads)
        tube(m, length, r, 0.4, colour, n + 1)
        m.rotate(start, "z", yaw)
        m.move(start, *at)
    m.save("svmta", sprite=True, icon=True)


# --- Fiber Scrap (SurvFiberScrap, item pickup) ----------------------------------------
# A hank of rough brown fibres: strands gathered in the middle, twisted and fraying out at both
# ends, a few more wound round its waist and loose ones curling off onto the floor.
FS_BROWNS = ((146, 102, 60), (112, 74, 42), (178, 134, 84), (88, 58, 34), (160, 114, 66), (198, 156, 104))


def strand(m, pts, r, colour, seed):
    """A three-sided fibre along a polyline, thinning to its ends."""
    n = len(pts)
    rings = []
    for i, p in enumerate(pts):
        d = norm(sub(pts[min(i + 1, n - 1)], pts[max(i - 1, 0)]))
        side = norm(cross(d, (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0)))
        up = cross(side, d)
        w = r * (0.45 + 0.55 * math.sin(math.pi * (i + 0.5) / n))
        rings.append([tuple(p[k] + w * (math.cos(a) * side[k] + math.sin(a) * up[k]) for k in range(3))
                      for a in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6)])
    for i in range(n - 1):
        mid = tuple((pts[i][k] + pts[i + 1][k]) / 2 for k in range(3))
        for j in range(3):
            q = (rings[i][j], rings[i + 1][j], rings[i + 1][(j + 1) % 3], rings[i][(j + 1) % 3])
            c = tuple(sum(v[k] for v in q) / 4 for k in range(3))
            lit = 0.62 + 0.09 * min(c[2], 4.5)               # darker down in the heap
            m.quad(*q, Surface(shade(colour, lit), noise=12, spec=0.04, seed=seed), sub(c, mid))


def fiber_scrap():
    m = Mesh(density=8)
    rng = random.Random(7)
    for n in range(34):                                      # the hank
        a, rad = rng.uniform(0, 2 * math.pi), math.sqrt(rng.random())
        twist, ends = rng.uniform(0.7, 1.3), (rng.uniform(5.5, 8), rng.uniform(5.5, 8))
        pts = []
        for i in range(8):
            t = i / 7 * 2 - 1
            spread = 1.0 + 2.5 * abs(t) ** 1.5
            b = a + twist * t
            y = math.cos(b) * rad * spread + rng.uniform(-0.25, 0.25)
            z = 1.7 - 0.5 * abs(t) + math.sin(b) * rad * spread * 0.62 + rng.uniform(-0.2, 0.2)
            pts.append((t * ends[t > 0], y, max(z, 0.25)))
        strand(m, pts, rng.uniform(0.26, 0.42), rng.choice(FS_BROWNS), n)
    for n in range(4):                                       # wound round the waist
        x = -0.75 + 0.5 * n
        pts = [(x + 0.35 * math.sin(i), 1.55 * math.cos(2 * math.pi * i / 9), max(1.7 + 1.35 * math.sin(2 * math.pi * i / 9), 0.2))
               for i in range(10)]
        strand(m, pts, 0.36, FS_BROWNS[(3, 1)[n % 2]], 50 + n)
    for n in range(7):                                       # loose ones
        x, y, d = rng.uniform(-6, 6), rng.choice((-1, 1)) * rng.uniform(2, 3.6), rng.uniform(0, 2 * math.pi)
        turn, pts = rng.uniform(-0.7, 0.7), []
        for i in range(7):
            pts.append((x, y, 0.25 + 0.5 * math.sin(math.pi * i / 6)))
            x, y, d = x + 0.95 * math.cos(d), y + 0.95 * math.sin(d), d + turn
        strand(m, pts, 0.28, rng.choice(FS_BROWNS), 70 + n)
    m.rotate(0, "z", 12)
    m.save("svfba", sprite=True, icon=True)


MODELS = {
    "fiber_scrap": fiber_scrap,
    "metal_tubing": metal_tubing,
    "wood_scrap": wood_scrap,
    "lobby_light": lobby_lights,
    "search_hint": search_arrow,         # first-search hint arrow + its "SEARCH" label sprite
    "cracks": legacy_cracks,             # damage frames of the older breakable props
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("models", nargs="*", help="MODELS entries to build (default: all)")
    ap.add_argument("--defs-only", action="store_true", help="only rewrite MODELDEF.txt and meshes/gldefs.txt")
    ap.add_argument("--list", action="store_true", help="list the MODELS entries")
    args = ap.parse_args()
    if args.list:
        print("\n".join(sorted(MODELS)))
        return
    if not args.defs_only:
        for name in args.models or sorted(MODELS):
            if name not in MODELS:
                sys.exit("no model %r (--list shows them)" % name)
            MODELS[name]()
    write_definitions()


if __name__ == "__main__":
    main()
