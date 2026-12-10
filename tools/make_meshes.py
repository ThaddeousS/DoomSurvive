"""Convert every voxel model (voxels/**/*.kvx) into an OBJ mesh with PBR maps, and
write the MODELDEF and GLDEFS material definitions that put them in the game.

Run from anywhere:  python tools/make_meshes.py [--vengi PATH] [--only NAME ...] [--jobs N]

Needs vengi-voxconvert (https://github.com/vengi-voxel/vengi): --vengi, else the
VENGI environment variable, else vengi-voxconvert on PATH, else
D:/vengi/voxconvert-install/voxconvert/vengi-voxconvert.exe. Otherwise pure standard
library.

For each voxels/<folder>/<name>.kvx it writes into meshes/<folder>/:
  <name>.obj    the mesh. vengi's "greedy texture" mesher (voxformat_meshmode 3): each
                merged face gets its own patch of a texture atlas holding its voxel
                colours, so a flat 40x36 crate side is two triangles. Triangles only
                (the engine's OBJ loader), no vertex colours or normals.
  <name>.png    that atlas: the diffuse texture (MODELDEF skin)
  <name>_n.png  normal map: a height field from the atlas's brightness (grooves, seams,
                rivets and bolt heads read as dents and bumps), OpenGL convention
  <name>_s.png  specular map: how shiny each texel is, from its colour: bare grey steel
                and glass shine, paint and plastic a little, wood, cloth, food, rust,
                dirt and dark gaps hardly at all (specular())
  <name>_b.png  brightmap: white where the model gives off light (lit displays, LEDs,
                screens, the running microwave, the placement ghost: EMISSIVE), else black
The .mtl vengi writes is deleted (the engine doesn't read it).

Definitions (both regenerated in full every run):
  MODELDEF.txt         one Model block per actor class and frame: every sprite frame that
                       VOXELDEF maps to a converted model, for every class whose states
                       (its own or inherited from our classes) use that sprite. All of a
                       sprite's frames are listed, not only the ones in its states: the
                       cracked (damaged) copies are picked by setting the frame in code.
                       VOXELDEF options carry over (Scale). Once a frame has a model, the
                       engine draws it instead of the voxel.
  meshes/gldefs.txt    a material per mesh texture (normal, specular, brightmap);
                       GLDEFS.txt includes it. Normal and specular maps show only with
                       dynamic lights on.

Mesh axes (vengi): x right, y up, z front (the KVX's back -> front). MESH_ANGLE_OFFSET,
MESH_Z_OFFSET and PIXEL_STRETCH line the meshes up with the voxels they replace.
"""
import argparse
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VOXELS = os.path.join(ROOT, "voxels")
MESHES = os.path.join(ROOT, "meshes")
VOXELDEF = os.path.join(ROOT, "VOXELDEF.txt")
MODELDEF = os.path.join(ROOT, "MODELDEF.txt")
GLDEFS = os.path.join(ROOT, "GLDEFS.txt")
MATERIALS = os.path.join(MESHES, "gldefs.txt")
ZSCRIPT = os.path.join(ROOT, "zscript")
DEFAULT_VENGI = "D:/vengi/voxconvert-install/voxconvert/vengi-voxconvert.exe"

VENGI_SETTINGS = {
    "voxformat_meshmode": "3",          # greedy texture: one atlas patch per merged face
    "voxformat_quads": "false",         # triangles
    "voxformat_withcolor": "false",     # colour comes from the atlas
    "voxformat_withnormals": "false",
    "voxformat_withtexcoords": "true",
    "voxformat_transform_mesh": "true",  # keep the KVX pivot
}

MESH_ANGLE_OFFSET = 90      # MODELDEF AngleOffset: turns the mesh to face like the voxel
MESH_Z_OFFSET = -1.0        # MODELDEF ZOffset: vengi puts the KVX's bottom at y = 1
PIXEL_STRETCH = 1.2         # voxels / sprites draw 1.2x tall (Doom's pixel ratio), OBJ models
                            # don't: Scale z by it so a mesh is as tall as its voxel
NORMAL_STRENGTH = 2.5       # height-field slope -> normal tilt
GLOSSINESS = 12.0           # material glossiness / specularlevel (engine defaults 10 / 0.2)
SPECULAR_LEVEL = 0.6


# --- PNG ------------------------------------------------------------------------

def read_png(path):
    """(w, h, rows of (r, g, b, a)) for an 8-bit RGB / RGBA / palette PNG."""
    d = open(path, "rb").read()
    pos, idat, plte, trns = 8, b"", None, b""
    while pos < len(d):
        n, typ = struct.unpack(">I4s", d[pos:pos + 8])
        body = d[pos + 8:pos + 8 + n]
        pos += 12 + n
        if typ == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", body[:10])
            if depth != 8 or ctype not in (2, 3, 6):
                raise ValueError("%s: unsupported PNG (depth %d, colour type %d)" % (path, depth, ctype))
        elif typ == b"PLTE":
            plte = body
        elif typ == b"tRNS":
            trns = body
        elif typ == b"IDAT":
            idat += body
    bpp = {2: 3, 3: 1, 6: 4}[ctype]
    raw, stride = zlib.decompress(idat), w * bpp
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(h):
        f = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line)
        prev = line
    out = []
    for r in rows:
        if ctype == 6:
            out.append([tuple(r[x * 4:x * 4 + 4]) for x in range(w)])
        elif ctype == 2:
            out.append([tuple(r[x * 3:x * 3 + 3]) + (255,) for x in range(w)])
        else:
            out.append([tuple(plte[r[x] * 3:r[x] * 3 + 3]) + ((trns[r[x]] if r[x] < len(trns) else 255),) for x in range(w)])
    return w, h, out


def write_png(path, px, alpha=False):
    h, w = len(px), len(px[0])
    n = 4 if alpha else 3
    raw = b"".join(b"\0" + bytes(v for p in row for v in p[:n]) for row in px)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if alpha else 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


# --- material maps ----------------------------------------------------------------

def hsv(c):
    r, g, b = (v / 255.0 for v in c[:3])
    mx, mn = max(r, g, b), min(r, g, b)
    s = 0.0 if mx == 0 else (mx - mn) / mx
    if mx == mn:
        hue = 0.0
    elif mx == r:
        hue = ((g - b) / (mx - mn)) % 6 * 60
    elif mx == g:
        hue = ((b - r) / (mx - mn) + 2) * 60
    else:
        hue = ((r - g) / (mx - mn) + 4) * 60
    return hue, s, mx


def near(*colours, tol=12):
    """Matches texels within tol (per channel) of one of these colours (make_voxels.py's
    voxel noise shifts them a few steps)."""
    return lambda c: any(max(abs(c[i] - k[i]) for i in range(3)) <= tol for k in colours)


def warm_glow(c):
    hue, s, v = hsv(c)
    return 25 <= hue <= 50 and 0.25 <= s <= 0.7 and v >= 0.55


# What gives off light, by model: (folder, frames ("" = all), texel test). Colours are
# the ones make_voxels.py paints the lit parts with; a model not listed has an all-black
# brightmap. Colour alone can't tell a lit amber display from yellow paint, so this is a
# list rather than a guess.
EMISSIVE = [
    ("computer", "", near((16, 64, 26), (60, 220, 80))),                       # glowing screen, LEDs
    ("desk_monitor", "", near((70, 130, 175))),                                # screen
    ("elevator_door", "", near((255, 170, 40), (120, 220, 120))),              # lit floor display, arrow
    ("elevator_buttons", "", near((255, 176, 40), (190, 60, 52), (196, 196, 190))),   # backlit buttons
    ("microwave", "bfgh", lambda c: warm_glow(c) or near((90, 255, 120))(c)),  # running: oven light, display
    ("crafting_table", "", None),                                              # placement ghost (SVCG): all of it
]


def emissive_test(folder, name):
    """Texel test for this model, or None (nothing lit)."""
    for f, frames, test in EMISSIVE:
        if f == folder and (not frames or name[-1] in frames):
            if test is None:
                return (lambda c: True) if name.startswith("svcg") else None
            return test
    return None


def specular(c):
    """0..1 shininess from the colour alone (the voxels carry no material)."""
    hue, s, v = hsv(c)
    if v < 0.12:
        return 0.03                                  # gaps, holes, soot
    metal = (1 - min(1.0, s / 0.22)) * min(1.0, v / 0.55)     # unsaturated mid/bright greys: steel, glass
    warm = 1.0 if (15 <= hue <= 50 and s > 0.3) else 0.0      # browns / oranges: wood, rust, cardboard, food
    shine = 0.12 + 0.7 * metal + 0.12 * s * (1 - warm)        # paint and plastic a little
    shine *= 1 - 0.75 * warm
    return max(0.02, min(0.9, shine * (0.4 + 0.6 * v)))


def normal_map(w, h, px):
    """Normals from a brightness height field, OpenGL style (green = up in the texture).
    Transparent texels and patch borders (big jumps in colour) stay flat."""
    lum = [[(0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2]) / 255.0 if p[3] else None for p in row] for row in px]

    def height(x, y, ref):
        if 0 <= x < w and 0 <= y < h:
            v = lum[y][x]
            if v is not None and abs(v - ref) < 0.35:
                return v
        return ref

    out = []
    for y in range(h):
        row = []
        for x in range(w):
            c = lum[y][x]
            if c is None:
                row.append((128, 128, 255))
                continue
            dx = height(x + 1, y, c) - height(x - 1, y, c)
            dy = height(x, y + 1, c) - height(x, y - 1, c)
            nx, ny, nz = -dx * NORMAL_STRENGTH, dy * NORMAL_STRENGTH, 1.0
            ln = math.sqrt(nx * nx + ny * ny + nz * nz)
            row.append(tuple(int(round((v / ln * 0.5 + 0.5) * 255)) for v in (nx, ny, nz)))
        out.append(row)
    return out


def make_maps(png, folder, name):
    w, h, px = read_png(png)
    emissive = emissive_test(folder, name)
    base = png[:-4]
    write_png(base + "_n.png", normal_map(w, h, px))
    spec = []
    bright = []
    lit = 0
    for row in px:
        srow, brow = [], []
        for p in row:
            s = int(round(specular(p) * 255)) if p[3] else 0
            e = bool(p[3] and emissive and emissive(p))
            lit += 1 if e else 0
            srow.append((s, s, s))
            brow.append((255, 255, 255) if e else (0, 0, 0))
        spec.append(srow)
        bright.append(brow)
    write_png(base + "_s.png", spec)
    write_png(base + "_b.png", bright)
    return lit


# --- conversion -------------------------------------------------------------------

def find_vengi(arg):
    for cand in (arg, os.environ.get("VENGI"), shutil.which("vengi-voxconvert"), DEFAULT_VENGI):
        if cand and os.path.isfile(cand):
            return cand
    sys.exit("vengi-voxconvert not found: pass --vengi PATH or set VENGI "
             "(download: https://github.com/vengi-voxel/vengi/releases, win-voxconvert.zip)")


def convert(vengi, kvx):
    rel = os.path.relpath(kvx, VOXELS)
    folder, name = os.path.split(rel)
    name = os.path.splitext(name)[0].lower()
    out_dir = os.path.join(MESHES, folder)
    os.makedirs(out_dir, exist_ok=True)
    obj = os.path.join(out_dir, name + ".obj")
    cmd = [vengi, "-f", "--input", kvx, "--output", obj]
    for k, v in VENGI_SETTINGS.items():
        cmd += ["-set", k, v]
    r = subprocess.run(cmd, capture_output=True, text=True)
    png = os.path.join(out_dir, name + ".png")
    if r.returncode != 0 or not os.path.isfile(obj) or not os.path.isfile(png):
        return rel, None, (r.stdout + r.stderr).strip().splitlines()[-3:]
    mtl = os.path.join(out_dir, name + ".mtl")
    if os.path.isfile(mtl):
        os.remove(mtl)
    # the engine reads only v / vt / f; drop the mtllib / usemtl lines that name the deleted .mtl
    with open(obj) as f:
        lines = [ln for ln in f if not ln.startswith(("mtllib", "usemtl"))]
    with open(obj, "w") as f:
        f.writelines(lines)
    lit = make_maps(png, folder.replace("\\", "/"), name)
    return rel, (folder.replace("\\", "/"), name, lit), None


# --- definitions ------------------------------------------------------------------

def parse_voxeldef():
    """sprite frame name (e.g. SVCRA) -> (kvx path relative to voxels/, scale)."""
    frames = {}
    for line in open(VOXELDEF):
        m = re.match(r'\s*(\w{5})\s*=\s*"voxels/([^"]+\.kvx)"\s*\{([^}]*)\}', line, re.I)
        if not m:
            continue
        opts = m.group(3)
        sc = re.search(r"Scale\s*=\s*([\d.]+)", opts, re.I)
        frames[m.group(1).upper()] = (m.group(2), float(sc.group(1)) if sc else 1.0)
    return frames


def parse_zscript():
    """class -> (parent, set of sprites used in its States)."""
    classes = {}
    cur = None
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


def write_modeldef(converted):
    """converted: kvx rel path (folder/name.kvx, '/' separated) -> (folder, name)."""
    frames = parse_voxeldef()
    classes = parse_zscript()
    by_sprite = {}
    for fr, (kvx, scale) in sorted(frames.items()):
        mesh = converted.get(kvx.lower())
        if mesh:
            by_sprite.setdefault(fr[:4], []).append((fr[4], mesh, scale))
    out = ["// Generated by tools/make_meshes.py: do not edit (rerun the script).",
           "// Every sprite frame VOXELDEF maps to a voxel model, drawn as its OBJ mesh instead",
           "// (meshes/<folder>/<name>.obj, skin <name>.png; materials in meshes/gldefs.txt).", ""]
    blocks = 0
    for cls in sorted(classes):
        for spr in sorted(sprites_of(cls, classes)):
            for frame, (folder, name), scale in by_sprite.get(spr, ()):
                out += ["Model %s" % cls, "{",
                        '\tPath "meshes/%s"' % folder,
                        '\tModel 0 "%s.obj"' % name,
                        '\tSkin 0 "%s.png"' % name,
                        "\tScale %g %g %g" % (scale, scale, scale * PIXEL_STRETCH),
                        "\tAngleOffset %g" % MESH_ANGLE_OFFSET,
                        "\tZOffset %g" % (MESH_Z_OFFSET * scale * PIXEL_STRETCH),
                        "\tFrameIndex %s %s 0 0" % (spr, frame),
                        "}", ""]
                blocks += 1
    with open(MODELDEF, "w", newline="\n") as f:
        f.write("\n".join(out))
    return blocks


def write_materials(meshes):
    out = ["// Generated by tools/make_meshes.py: do not edit (rerun the script).",
           "// PBR material for every mesh texture in meshes/ (included from GLDEFS.txt).", ""]
    for folder, name, lit in sorted(meshes):
        p = "meshes/%s/%s" % (folder, name)
        out += ['material texture "%s.png"' % p, "{",
                '\tnormal "%s_n.png"' % p,
                '\tspecular "%s_s.png"' % p,
                "\tglossiness %g" % GLOSSINESS,
                "\tspecularlevel %g" % SPECULAR_LEVEL]
        if lit:
            out.append('\tbrightmap "%s_b.png"' % p)
        out += ["}", ""]
    with open(MATERIALS, "w", newline="\n") as f:
        f.write("\n".join(out))
    inc = '#include "meshes/gldefs.txt"'
    raw = open(GLDEFS, newline="").read()
    if inc not in raw:
        nl = "\r\n" if "\r\n" in raw else "\n"
        with open(GLDEFS, "w", newline="") as f:
            f.write(raw.rstrip("\r\n") + nl + nl + "// mesh materials (tools/make_meshes.py)" + nl + inc + nl)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--vengi", help="path to vengi-voxconvert")
    ap.add_argument("--only", nargs="*", help="convert only these models (kvx base names, e.g. svcra); "
                                             "definitions still cover every mesh already in meshes/")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--defs-only", action="store_true", help="only rewrite MODELDEF.txt and meshes/gldefs.txt")
    args = ap.parse_args()
    kvxs = []
    for dirpath, _, files in os.walk(VOXELS):
        for fn in files:
            if fn.lower().endswith(".kvx") and (not args.only or os.path.splitext(fn)[0].lower() in args.only):
                kvxs.append(os.path.join(dirpath, fn))
    kvxs.sort()
    if args.defs_only:
        kvxs = []
    else:
        vengi = find_vengi(args.vengi)
        print("converting %d voxel models with %s" % (len(kvxs), vengi))
    failed = []
    with ThreadPoolExecutor(args.jobs) as ex:
        for rel, mesh, err in ex.map(lambda k: convert(vengi, k), kvxs):
            if mesh is None:
                failed.append(rel)
                print("FAILED %s: %s" % (rel, " | ".join(err or [])))

    # definitions cover every mesh on disk (so --only doesn't drop the others)
    converted, meshes = {}, []
    for dirpath, _, files in os.walk(MESHES):
        for fn in files:
            if fn.endswith(".obj"):
                folder = os.path.relpath(dirpath, MESHES).replace("\\", "/")
                name = fn[:-4]
                png = os.path.join(dirpath, name + ".png")
                if not os.path.isfile(png):
                    continue
                converted["%s/%s.kvx" % (folder, name)] = (folder, name)
                _, _, bpx = read_png(os.path.join(dirpath, name + "_b.png"))
                meshes.append((folder, name, any(p[0] for row in bpx for p in row)))
    blocks = write_modeldef(converted)
    write_materials(meshes)
    lit = [("%s/%s" % (f, n)) for f, n, l in meshes if l]
    print("%d meshes, %d MODELDEF frames, %d with a brightmap: %s" % (len(meshes), blocks, len(lit), ", ".join(lit)))
    if failed:
        print("%d failed" % len(failed))
        sys.exit(1)


if __name__ == "__main__":
    main()
