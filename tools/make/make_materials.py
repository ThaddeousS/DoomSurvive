"""Material maps for the 2D textures in textures/ (walls and flats).

Run:  python tools/make/make_materials.py [--only SVLOBBY ...] [--workflow specular|pbr]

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
numpy + scipy. After changing a texture, rerun this. Radii are in map units: TEXTURES.txt (tools/generate/gen_textures.py)
says how many texels a unit has.
"""
import argparse
import os
import re
import sys

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import texture_files, texture_dir  # noqa: E402

ROOT = toolpaths.ROOT
OUT = os.path.join(ROOT, "materials")
GLDEFS = os.path.join(ROOT, "GLDEFS.txt")
INCLUDE = '#include "materials/gldefs.txt"'
SKIP = ("SVKD", "SVKN", "SVSKYP", "SVYD", "SVYN")   # skybox faces, plain skies: never lit

# name prefix -> (metallic, roughness, normal strength, AO strength, glass?, grout?[, smooth 0..1])
#   glass: windows (blue-grey, darker than the wall) are smooth
#   grout: texels clearly darker than their tile are grout (rough)
#   smooth: how much fine grain / pitting leaves the relief (normals, AO): a clean face keeping only its larger forms
PROFILES = [
    # concrete: rough, strong relief and AO (shaders/surv/surface.fp exaggerates the roughest more)
    ("SVCONC", (0.0, 0.88, 4.2, 1.8, True, False)),      # facility concrete with windows
    ("SVCONP", (0.0, 0.9, 4.2, 1.8, False, False)),      # plain facility concrete
    ("SVLOBBY", (0.0, 0.55, 1.8, 1.4, False, False, 0.85)),   # clean cast concrete panels: smooth face, the seams kept
    ("SVPAVE", (0.0, 0.9, 3.8, 1.7, False, False)),      # paving slabs
    ("SVSTACK", (0.0, 0.92, 3.5, 1.5, False, False)),     # smoke stack rim
    ("SVSOOT", (0.0, 1.0, 1.5, 0.8, False, False)),      # sooty flue
    ("SVDESERT", (0.0, 0.95, 1.8, 0.8, False, False)),   # cracked desert clay (CANYON canyon floor)
    ("SVCARPET", (0.0, 1.0, 1.5, 0.9, False, False)),   # loop-pile carpet planks (LOBBY lobby)
    ("SVASPH", (0.0, 0.93, 2.0, 1.0, False, False)),     # asphalt
    ("SVROAD", (0.0, 0.9, 2.0, 1.0, False, False)),      # road (painted lines a little smoother)
    ("SVPARK", (0.0, 0.9, 2.0, 1.0, False, False)),
    ("SVOFGL", (0.0, 0.1, 0.3, 0.2, False, False)),       # OFFICE: glass walls
    ("SVOFCAR", (0.0, 1.0, 1.4, 0.8, False, False)),      # its carpet
    ("SVOFCEI", (0.0, 0.8, 1.2, 0.9, False, False, 0.6)),  # its ceiling boards
    ("SVOF", (0.0, 0.6, 0.7, 0.4, False, False, 0.85)),   # its painted walls
    ("SVATGLS", (0.0, 0.1, 0.3, 0.2, False, False)),      # ATRIUM: glass railings and laboratory fronts
    ("SVATMET", (0.85, 0.35, 0.8, 0.5, False, False, 0.6)),   # brushed steel rails and mullions
    ("SVATFLR", (0.0, 0.35, 0.6, 0.4, False, False, 0.8)),    # polished terrazzo
    ("SVATLAB", (0.0, 0.45, 0.5, 0.4, False, False, 0.85)),   # laboratory vinyl
    ("SVATCON", (0.0, 0.7, 1.4, 1.1, False, False, 0.6)),     # its big concrete faces
    ("SVAT", (0.0, 0.5, 0.7, 0.6, False, False, 0.9)),        # smooth white plaster, panels, soffits
    ("SVPKGL", (0.0, 0.1, 0.3, 0.2, False, False)),       # the garage office's window glass
    ("SVPKSHT", (0.6, 0.5, 2.6, 1.4, False, False)),     # BASEMENT01 garage: steel roller shutter
    ("SVPKWHT", (0.0, 0.7, 1.6, 1.2, False, False, 0.6)),   # painted concrete walls
    ("SVPKORA", (0.0, 0.7, 1.6, 1.2, False, False, 0.6)),
    ("SVPKCEI", (0.0, 0.6, 0.9, 0.6, False, False, 0.85)),   # smooth dark cast concrete ceiling: soft relief, little grain
    ("SVPK", (0.0, 0.6, 0.8, 0.5, False, False, 0.9)),   # smooth sealed concrete floors (SVPKBASE and its painted copies)
    ("SVDUCT", (1.0, 0.45, 2.5, 1.0, False, False)),     # sheet-steel duct (and SVDUCTF)
    ("SVELCAR", (0.85, 0.35, 2.0, 1.0, False, False)),   # brushed steel elevator car
    ("SVELCEI", (0.2, 0.4, 1.5, 0.8, False, False)),     # light-panel ceiling
    ("SVELFLR", (0.0, 0.95, 2.5, 1.0, False, False)),    # rubber floor
    ("SVCEILA", (0.0, 0.95, 1.6, 1.2, False, False)),    # acoustic tiles
    ("SVCEIL", (0.0, 0.92, 3.2, 1.5, False, False)),     # bare concrete ceilings
    ("SVFLOOR1", (0.0, 0.45, 1.2, 0.8, False, False)),   # linoleum
    ("SVFLOOR2", (0.0, 0.4, 1.2, 0.8, False, False)),    # terrazzo
    ("SVFLOOR3", (0.0, 0.8, 2.4, 1.2, False, False)),    # industrial concrete
    ("SVTRIM", (0.3, 0.6, 1.8, 1.0, False, False)),      # painted steel door jambs
    ("SVPLATE", (0.4, 0.6, 2.6, 1.6, False, False)),     # riveted plates
    ("SVGRAVEL", (0.0, 1.0, 2.5, 1.2, False, False)),
    ("SVDOOR", (0.4, 0.55, 2.4, 1.4, False, False)),     # painted steel doors
    ("SVSLIME", (0.0, 0.15, 1.2, 0.4, False, False)),    # wet
    ("SVROCK", (0.0, 0.95, 3.0, 1.6, False, False)),     # sandstone cliffs
    ("SVTILE", (0.0, 0.22, 2.5, 1.3, False, True)),      # glazed ceramic tiles (SVTILEW / SVTILEF)
    # the rift (build_rift.py): decayed, filthy, nothing shines much
    ("SVRFTIL", (0.0, 0.45, 2.5, 1.5, False, True)),     # grimy cracked tiles (walls / floor)
    ("SVRFPLT", (0.6, 0.85, 3.0, 1.6, False, False)),    # rusted riveted plates
    ("SVRFGRT", (0.6, 0.85, 3.0, 1.5, False, False)),    # rusted tread plate floor
    ("SVRFCAR", (0.0, 1.0, 1.4, 0.9, False, False)),     # rotten carpet
    ("SVRFLAF", (0.0, 0.7, 1.6, 1.1, False, False)),     # peeling lab vinyl
    ("SVRFCEI1", (0.0, 0.95, 1.6, 1.3, False, False)),   # stained ceiling tiles
    ("SVRFARM", (0.5, 0.8, 2.6, 1.6, False, False)),     # chipped steel plates
    ("SVRFSCC", (0.4, 0.85, 1.8, 1.4, False, False)),    # perforated metal ceiling
    ("SVRFSCF", (0.0, 0.8, 2.2, 1.3, False, False)),     # studded rubber floor
    ("SVRFFOM", (0.0, 1.0, 2.0, 1.4, False, False)),     # padded fabric panels
    ("SVRF", (0.0, 0.92, 3.4, 1.6, False, False)),       # mouldy concrete, plaster, cladding, floors, ceilings
]
DEFAULT = (0.0, 0.8, 2.5, 1.0, False, False)

MAP_KINDS = ("n", "s", "m", "r", "ao")
RELIEF, SHADOW = 0.8, 0.55    # the drawn textures carry stains and shading of their own: not every dark texel is a hole
AO_R = 3            # AO neighbourhood radius (map units)
GLOSSINESS = 10.0   # specular workflow constants (engine defaults 10 / 0.2)
SPECULAR_LEVEL = 0.5
SHADER = "shaders/surv/surface.fp"  # specular workflow: depth, uneven specular, wall-floor seams


def profile(name):
    for prefix, p in PROFILES:
        if name.startswith(prefix):
            return p
    return DEFAULT


def grey(v):
    return np.repeat(np.clip(v, 0, 1)[..., None] * 255, 3, -1)


def hsv(c):
    """Hue 0..360, saturation, value of an array of colours."""
    c = c / 255.0
    hi, lo = c.max(-1), c.min(-1)
    d = np.maximum(hi - lo, 1e-6)
    r, g, b = np.moveaxis(c, -1, 0)
    h = np.where(hi == r, ((g - b) / d) % 6, np.where(hi == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return np.where(hi - lo < 1e-6, 0, h), (hi - lo) / np.maximum(hi, 1e-6), hi


def maps(name, c, texels):
    """c: the texture (h, w, 3); texels per map unit."""
    metal0, rough0, nstr, aostr, glass, grout, *more = profile(name)
    smooth = more[0] if more else 0                          # 0..1: how much of the fine grain and pitting leaves the relief
    c = c.astype(float)
    lum = c @ (0.3, 0.59, 0.11) / 255
    soft = lambda f, r: ndimage.uniform_filter(f, 2 * r + 1, mode="wrap")
    k = max(1, round(texels))
    height = 0.35 * lum + 0.35 * soft(lum, 1) + 0.3 * soft(lum, k)      # grain, detail and the larger forms
    if smooth:                                              # a clean face: only the larger forms (panel seams, tie holes)
        height = height * (1 - smooth) + (0.5 * soft(lum, k) + 0.5 * soft(lum, 2 * k)) * smooth
    around = soft(soft(height, AO_R * k // 2 + 1), AO_R * k // 2 + 1)
    dx = np.roll(height, -1, 1) - np.roll(height, 1, 1)
    dy = np.roll(height, -1, 0) - np.roll(height, 1, 0)
    n = np.stack([-dx * nstr * RELIEF, dy * nstr * RELIEF, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    depth = around - height                                 # > 0: below its surroundings
    occ = np.clip(1 - np.maximum(0, depth) * 2.5 * aostr * SHADOW, 0.3, 1)
    m, r = np.full(lum.shape, metal0), rough0 + np.clip(depth * 1.5, -0.1, 0.25)
    hue, sat, val = hsv(c)
    if glass:
        g = (hue >= 170) & (hue <= 250) & (sat > 0.10) & (val < np.minimum(around + 0.05, 0.35))
        m[g], r[g] = 0, 0.15
    if grout:
        r[depth > 0.06] = 0.9
    if metal0 > 0.5:
        g = (hue >= 8) & (hue <= 40) & (sat > 0.35) & (val > 0.15)
        m[g], r[g] = metal0 * 0.25, 0.85
    r = np.clip(r, 0.04, 1)
    # specular: dielectrics reflect a little white, metals their own colour
    shine = (1 - r) ** 1.5 * occ
    spec = np.where((m > 0.5)[..., None], shine[..., None] * (0.35 + 0.65 * c / 255) * 255, grey(shine * (0.25 + 0.75 * m)))
    return {"n": (n * 0.5 + 0.5) * 255, "s": spec, "m": grey(m), "r": grey(r), "ao": grey(occ)}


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
    sized = os.path.join(ROOT, "TEXTURES.txt")
    scale = {n: float(k) for n, k in re.findall(r'Texture "(\w+)"[^{]*\{\s*XScale ([\d.]+)', open(sized).read())} if os.path.exists(sized) else {}
    os.makedirs(OUT, exist_ok=True)
    for name in names:
        if args.only and name not in args.only:
            continue
        w, h, px = read_png(files[name])
        px = np.array(px, np.uint8)[..., :3]
        for k, img in maps(name, px, scale.get(name, 1)).items():
            path = os.path.join(ROOT, map_path(name, k))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            write_png(path, np.clip(np.round(img), 0, 255).astype(int).tolist())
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
        f.write("// Generated by tools/make/make_materials.py (%s workflow): materials for the textures\n"
                "// in textures/. Don't edit by hand.\n\n" % args.workflow)
        for name in names:
            f.write("\n".join(material_block(name, args.workflow)) + "\n")
    g = open(GLDEFS, encoding="utf-8").read()
    if INCLUDE not in g:
        with open(GLDEFS, "a", encoding="utf-8") as f:
            f.write("\n// texture materials (tools/make/make_materials.py)\n" + INCLUDE + "\n")
    print("%d textures, materials/gldefs.txt (%s)" % (len(names), args.workflow))


if __name__ == "__main__":
    main()
