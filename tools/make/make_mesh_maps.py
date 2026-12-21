"""Roughness and ambient-occlusion maps for every mesh material (meshes/gldefs.txt).

Run:  python tools/make/make_mesh_maps.py [--force]
(make_models.py runs it after writing meshes/gldefs.txt, so it rarely needs running alone.)

shaders/surv/surface.fp reads two maps on top of a material's normal and specular maps:
  texture roughmap "<...>_r.png"   roughness: 0 polished .. 1 matte. Glossiness follows it, and the
                                   roughest surfaces (concrete, stone) get their normal-map relief
                                   exaggerated, so their faces read rough
  texture aomap    "<...>_ao.png"  ambient occlusion: grooves, seams and panel gaps darken
Both sit next to the material's normal map (<x>_n.png -> <x>_r.png / <x>_ao.png). Several
skins sharing one normal map (the facility's per-facing / per-haze textures) share these too,
derived from the first skin listed.

Derived from the skin and its specular map, nothing painted:
  - AO: how far a texel's brightness sits below the average around it, at two radii (fine
    cracks and pits, broad seams and panel gaps); CONCRETE materials get it stronger.
  - Roughness: the inverse of the specular map's shine (make_materials.py builds specular from
    roughness the same way), plus cavities rougher. CONCRETE materials: at least CONCRETE_ROUGH,
    the fine grain varying it, so the shader roughs them up.
A map is rewritten when missing or older than its skin (--force: all). numpy (like
make_sky_portal.py); build_ipk3.py leaves it out of the package.
"""
import argparse
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
from pngio import read_png, write_png  # noqa: E402

ROOT = toolpaths.ROOT
MATERIALS = os.path.join(ROOT, "meshes", "gldefs.txt")

# concrete / stone: skins whose path matches one of these get the rough profile
CONCRETE = (r"meshes/facility/svfc_con_", r"meshes/tunnel_headwall/", r"meshes/boulder/", r"meshes/rocks/")
CONCRETE_ROUGH = 0.86
AO_FINE, AO_WIDE = 2, 7          # neighbourhood radii (texels)
AO_STR = 2.2                     # AO from depth below the surroundings
AO_STR_CONCRETE = 3.4
AO_MIN = 0.3


def load(path):
    w, h, px = read_png(path)
    return np.array(px, dtype=np.float32)[:, :, :4] / 255.0


def save_grey(path, a):
    g = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    write_png(path, [[(int(v), int(v), int(v)) for v in row] for row in g])


def box(a, r, wrap):
    """Mean over a (2r+1)^2 box; wrap for tiling textures, edge padding for atlases."""
    p = np.pad(a, r, mode="wrap" if wrap else "edge")
    c = np.cumsum(np.cumsum(p, 0), 1)
    c = np.pad(c, ((1, 0), (1, 0)))
    n = 2 * r + 1
    h, w = a.shape
    return (c[n:n + h, n:n + w] - c[:h, n:n + w] - c[n:n + h, :w] + c[:h, :w]) / (n * n)


def derive(skin, spec, concrete, wrap):
    rgba = load(skin)
    lum = rgba[:, :, 0] * 0.3 + rgba[:, :, 1] * 0.59 + rgba[:, :, 2] * 0.11
    height = 0.5 * lum + 0.5 * box(lum, 1, wrap)
    fine = np.maximum(box(height, AO_FINE, wrap) - height, 0)
    wide = np.maximum(box(height, AO_WIDE, wrap) - height, 0)
    s = AO_STR_CONCRETE if concrete else AO_STR
    ao = np.clip(1 - (fine * 1.2 + wide) * s, AO_MIN, 1.0)

    shine = np.zeros_like(lum)
    if spec and os.path.isfile(spec):
        sp = load(spec)
        if sp.shape[:2] == lum.shape:
            shine = sp[:, :, :3].max(axis=2)
    depth = box(height, AO_FINE, wrap) - height
    rough = 1 - np.clip(shine / np.maximum(ao, 0.3), 0, 1) ** (2 / 3) + np.clip(depth * 1.5, -0.1, 0.25)
    if concrete:
        grain = height - box(height, AO_WIDE, wrap)          # fine grain: pits rougher, tops a bit less
        rough = np.maximum(rough, CONCRETE_ROUGH) - grain * 0.6
    if rgba.shape[2] == 4:                                    # fully transparent texels: neutral
        clear = rgba[:, :, 3] < 0.05
        ao[clear] = 1.0
    return np.clip(rough, 0.04, 1.0), ao


def materials(text):
    """(texture, normal, specular) per material block of meshes/gldefs.txt, repo-relative."""
    for m in re.finditer(r'(?is)material\s+texture\s+"([^"]+)"\s*\{(.*?)\}', text):
        body = m.group(2)
        n = re.search(r'(?i)\bnormal\s+"([^"]+)"', body)
        s = re.search(r'(?i)\bspecular\s+"([^"]+)"', body)
        if n:
            yield m.group(1), n.group(1), s.group(1) if s else None


def map_paths(normal):
    base = normal[:-len("_n.png")] if normal.endswith("_n.png") else normal[:-4]
    return base + "_r.png", base + "_ao.png"


def update(force=False, quiet=False):
    text = open(MATERIALS, encoding="utf-8").read()
    done, made = set(), 0
    for tex, normal, spec in materials(text):
        if normal in done:
            continue
        done.add(normal)
        rpath, aopath = (os.path.join(ROOT, p) for p in map_paths(normal))
        skin = os.path.join(ROOT, tex)
        if not os.path.isfile(skin):
            continue
        t = os.path.getmtime(skin)
        if not force and all(os.path.isfile(p) and os.path.getmtime(p) >= t for p in (rpath, aopath)):
            continue
        concrete = any(re.search(c, tex) for c in CONCRETE)
        wrap = tex.startswith("meshes/facility/")              # tiling textures, not atlases
        rough, ao = derive(skin, os.path.join(ROOT, spec) if spec else None, concrete, wrap)
        save_grey(rpath, rough)
        save_grey(aopath, ao)
        made += 1
        if not quiet:
            print("%-48s%s" % (os.path.relpath(rpath, ROOT), "  concrete" if concrete else ""))
    print("mesh roughness / AO maps: %d written, %d materials" % (made, len(done)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--force", action="store_true", help="rewrite every map")
    update(ap.parse_args().force)


if __name__ == "__main__":
    main()
