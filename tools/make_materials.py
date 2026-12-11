"""Material maps for the 2D textures in textures/ (walls and flats).

Run:  python tools/make_materials.py [--only SVLOBBY ...] [--workflow specular|pbr]

For every texture (not the skies: skybox faces SVKD* / SVKN* / SVYD* / SVYN*, plain SVSKYP*) it writes, into
materials/<object>/: the same folder as the texture's textures/<object>/ (named after what
it is for, sprite_dirs.TEXTURE_DIRS), so textures/lobby_wall/svlobby.png gets
materials/lobby_wall/svlobby_n.png ... (the texture itself stays in textures/, where the
engine looks for wall textures):
  <name>_n.png    normal map (OpenGL style: green = up in the texture)
  <name>_s.png    specular map (specular / glossiness workflow)
  <name>_m.png    metallic map (PBR)
  <name>_r.png    roughness map (PBR)
  <name>_ao.png   ambient occlusion map (PBR)
and materials/gldefs.txt, the GLDEFS material blocks (GLDEFS.txt #includes it). The
engine runs one lighting model per material: with a specular map it uses that and
ignores metallic / roughness / ao, so the blocks name the maps of one workflow
(--workflow, default specular: the blocks then also name shaders/surv/surface.fp, which
builds on the specular model; pbr names no shader); all five maps are always written.

Nothing is painted by hand: the maps come from the texture itself.
  - Height = brightness, a little smoothed; dark grooves (seams, grout, cracks) are low.
    All neighbourhood sums wrap around the edges, since the textures tile.
  - Normals from the height field's slope (PROFILES strength).
  - AO: how far a texel sits below the average height around it (cavities darken).
  - Metallic / roughness: the texture's PROFILES entry, varied per texel: crevices are
    rougher, and three texel tests override it: GLASS (windows: smooth), GROUT (the
    lines between ceramic tiles: rough) and RUST (on metal: rough, not metallic).
  - Specular: from roughness and metallic (metal reflects its own colour), times AO.
Pure standard library (PNG code in pngio.py). After changing a texture,
rerun this.
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pngio import read_png, write_png, hsv  # noqa: E402
from sprite_dirs import texture_files, texture_dir  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "materials")
GLDEFS = os.path.join(ROOT, "GLDEFS.txt")
INCLUDE = '#include "materials/gldefs.txt"'
SKIP = ("SVKD", "SVKN", "SVSKYP", "SVYD", "SVYN")   # skybox faces, plain skies: never lit

# name prefix -> (metallic, roughness, normal strength, AO strength, glass?, grout?)
#   glass: windows (blue-grey, darker than the wall) are smooth
#   grout: texels clearly darker than their tile are grout (rough)
PROFILES = [
    # concrete: rough, strong relief and AO (shaders/surv/surface.fp exaggerates the roughest more)
    ("SVCONC", (0.0, 0.88, 4.2, 1.8, True, False)),      # facility concrete with windows
    ("SVCONP", (0.0, 0.9, 4.2, 1.8, False, False)),      # plain facility concrete
    ("SVLOBBY", (0.0, 0.86, 4.5, 2.0, False, False)),    # cast concrete panels, deep seams
    ("SVPAVE", (0.0, 0.9, 3.8, 1.7, False, False)),      # paving slabs
    ("SVSTACK", (0.0, 0.92, 3.5, 1.5, False, False)),     # smoke stack rim
    ("SVSOOT", (0.0, 1.0, 1.5, 0.8, False, False)),      # sooty flue
    ("SVDESERT", (0.0, 0.95, 1.8, 0.8, False, False)),   # cracked desert clay (MAP01 canyon floor)
    ("SVCARPET", (0.0, 1.0, 1.5, 0.9, False, False)),   # loop-pile carpet planks (MAP02 lobby)
    ("SVASPH", (0.0, 0.93, 2.0, 1.0, False, False)),     # asphalt
    ("SVROAD", (0.0, 0.9, 2.0, 1.0, False, False)),      # road (painted lines a little smoother)
    ("SVPARK", (0.0, 0.9, 2.0, 1.0, False, False)),
    ("SVDUCT", (1.0, 0.45, 2.5, 1.0, False, False)),     # sheet-steel duct (and SVDUCTF)
    ("SVELCAR", (0.85, 0.35, 2.0, 1.0, False, False)),   # brushed steel elevator car
    ("SVELCEI", (0.2, 0.4, 1.5, 0.8, False, False)),     # light-panel ceiling
    ("SVELFLR", (0.0, 0.95, 2.5, 1.0, False, False)),    # rubber floor
    ("SVTILE", (0.0, 0.22, 2.5, 1.3, False, True)),      # glazed ceramic tiles (SVTILEW / SVTILEF)
]
DEFAULT = (0.0, 0.8, 2.5, 1.0, False, False)

MAP_KINDS = ("n", "s", "m", "r", "ao")
SMOOTH_R = 1        # height smoothing radius (texels)
AO_R = 3            # AO neighbourhood radius
GLOSSINESS = 10.0   # specular workflow constants (engine defaults 10 / 0.2)
SPECULAR_LEVEL = 0.5
SHADER = "shaders/surv/surface.fp"  # specular workflow: depth, uneven specular, wall-floor seams


def profile(name):
    for prefix, p in PROFILES:
        if name.startswith(prefix):
            return p
    return DEFAULT


def box(field, w, h, r):
    """Mean over a (2r+1)^2 box, wrapping (the texture tiles)."""
    rows = [[sum(field[y][(x + d) % w] for d in range(-r, r + 1)) for x in range(w)] for y in range(h)]
    n = (2 * r + 1) ** 2
    return [[sum(rows[(y + d) % h][x] for d in range(-r, r + 1)) / n for x in range(w)] for y in range(h)]


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def grey(v):
    g = int(round(clamp(v) * 255))
    return (g, g, g)


def is_glass(c, local):
    hue, s, v = hsv(c)
    return 170 <= hue <= 250 and s > 0.12 and v < local + 0.05


def is_rust(c):
    hue, s, v = hsv(c)
    return 8 <= hue <= 40 and s > 0.35 and v > 0.15


def maps(name, px, w, h):
    metal0, rough0, nstr, aostr, glass, grout = profile(name)
    lum = [[(0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2]) / 255.0 for p in row] for row in px]
    height = box(lum, w, h, SMOOTH_R) if SMOOTH_R else lum
    # the fine detail matters for pixel art: mix the raw brightness back in
    height = [[0.5 * height[y][x] + 0.5 * lum[y][x] for x in range(w)] for y in range(h)]
    around = box(height, w, h, AO_R)

    normal, ao, metal, rough, spec = [], [], [], [], []
    for y in range(h):
        rn, ra, rm, rr, rs = [], [], [], [], []
        for x in range(w):
            c = px[y][x]
            dx = height[y][(x + 1) % w] - height[y][(x - 1) % w]
            dy = height[(y + 1) % h][x] - height[(y - 1) % h][x]
            nx, ny, nz = -dx * nstr, dy * nstr, 1.0
            ln = math.sqrt(nx * nx + ny * ny + nz * nz)
            rn.append(tuple(int(round((v / ln * 0.5 + 0.5) * 255)) for v in (nx, ny, nz)))

            depth = around[y][x] - height[y][x]            # > 0: below its surroundings
            occ = clamp(1 - max(0.0, depth) * 2.5 * aostr, 0.3, 1.0)
            ra.append(grey(occ))

            m, r = metal0, rough0 + clamp(depth * 1.5, -0.1, 0.25)
            if glass and is_glass(c, around[y][x]):
                m, r = 0.0, 0.15
            elif grout and depth > 0.06:
                r = 0.9
            elif metal0 > 0.5 and is_rust(c):
                m, r = metal0 * 0.25, 0.85
            m, r = clamp(m), clamp(r, 0.04, 1.0)
            rm.append(grey(m))
            rr.append(grey(r))

            # specular: dielectrics reflect a little white, metals their own colour
            shine = (1 - r) ** 1.5 * occ
            if m > 0.5:
                rs.append(tuple(int(round(clamp(shine * (0.35 + 0.65 * v / 255.0)) * 255)) for v in c[:3]))
            else:
                rs.append(grey(shine * (0.25 + 0.75 * m)))
        normal.append(rn)
        ao.append(ra)
        metal.append(rm)
        rough.append(rr)
        spec.append(rs)
    return {"n": normal, "s": spec, "m": metal, "r": rough, "ao": ao}


def map_path(name, k):
    """materials/<object>/<name>_<k>.png (the texture's own folder name), relative to the mod folder."""
    return "materials/%s/%s_%s.png" % (os.path.basename(texture_dir(name)), name.lower(), k)


def material_block(name, workflow):
    path = lambda k: '"%s"' % map_path(name, k)
    lines = ["material texture %s" % name, "{", "\tnormal %s" % path("n")]
    if workflow == "specular":
        lines += ['\tshader "%s"' % SHADER,
                  "\tspecular %s" % path("s"), "\tglossiness %g" % GLOSSINESS,
                  "\tspecularlevel %g" % SPECULAR_LEVEL,
                  "\ttexture roughmap %s" % path("r"), "\ttexture aomap %s" % path("ao")]
    else:
        lines += ["\tmetallic %s" % path("m"), "\troughness %s" % path("r"), "\tao %s" % path("ao")]
    return lines + ["}", ""]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", nargs="*", help="texture names to (re)make; the GLDEFS lists all")
    ap.add_argument("--workflow", choices=("pbr", "specular"), default="specular")
    args = ap.parse_args()

    files = texture_files()                         # textures/<name>/<name>.png
    names = sorted(n for n in files if not n.startswith(SKIP))
    os.makedirs(OUT, exist_ok=True)
    for name in names:
        if args.only and name not in args.only:
            continue
        w, h, px = read_png(files[name])
        for k, img in maps(name, px, w, h).items():
            path = os.path.join(ROOT, map_path(name, k))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            write_png(path, img)
        print("%-8s %dx%d" % (name, w, h))

    # maps no texture writes any more (an older layout, a removed or moved texture) go,
    # and so do the folders that leaves empty
    keep = {os.path.normcase(os.path.join(ROOT, map_path(n, k))) for n in names for k in MAP_KINDS}
    for d, _, fs in os.walk(OUT, topdown=False):
        for f in fs:
            p = os.path.join(d, f)
            if f.lower().endswith(".png") and os.path.normcase(p) not in keep:
                os.remove(p)
        if d != OUT and not os.listdir(d):
            os.rmdir(d)
    with open(os.path.join(OUT, "gldefs.txt"), "w", newline="\n") as f:
        f.write("// Generated by tools/make_materials.py (%s workflow): materials for the textures\n"
                "// in textures/. Don't edit by hand.\n\n" % args.workflow)
        for name in names:
            f.write("\n".join(material_block(name, args.workflow)) + "\n")
    g = open(GLDEFS, encoding="utf-8").read()
    if INCLUDE not in g:
        with open(GLDEFS, "a", encoding="utf-8") as f:
            f.write("\n// texture materials (tools/make_materials.py)\n" + INCLUDE + "\n")
    print("%d textures, materials/gldefs.txt (%s)" % (len(names), args.workflow))


if __name__ == "__main__":
    main()
