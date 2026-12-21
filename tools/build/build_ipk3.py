"""Package the game as its own IWAD: dist/<IWAD_FILE> (a zip the engine loads with -iwad).

Run:  python tools/build/build_ipk3.py          (after tools/make/make_standalone.py)
Play: uzdoom.exe -iwad dist/aftermath.ipk3        (no doom2.wad, no separate Freedoom)

Takes the mod folder (the same content -file loads in the dev setup) minus the dev-only
files, adds standalone/ at the package root (IWADINFO, the marker lump), and embeds
Freedoom's assets: freedoom2.wad without its maps, demos and text patches, as
freedoom-assets.wad in the package root (the engine mounts a wad there). Freedoom's
licence and credits go in licenses/ (its BSD licence requires shipping the notice).
KEYCONF.txt goes in without the dev-only test keys (make_standalone.DEV_COMMANDS), MAPINFO.txt
with DisableCheats on every skill (no god / noclip / give / summon ... in the console).
Test maps (maps/TEST*.wad, TEST_BED) are left out, and their Map blocks out of MAPINFO.txt.
First it deletes every file the game doesn't use: images / meshes under meshes/ (tools/clean/clean_meshes.py),
textures (clean_textures.py), sounds (clean_sounds.py) and sprites (clean_sprites.py).
"""
import os
import re
import struct
import zipfile

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
import clean_meshes
import clean_sounds
import clean_sprites
import clean_textures
from make_standalone import FREEDOOM_WAD, IWAD_FILE, standalone_keyconf

ROOT = toolpaths.ROOT
DIST = os.path.join(ROOT, "dist")
SKIP_DIRS = {".git", ".vscode", "tools", "dist", "standalone", "__pycache__", ".claude", "references"}
SKIP_FILES = {"CLAUDE.md", "README.md", ".gitignore", ".gitattributes"}
MAP_LUMPS = {"THINGS", "LINEDEFS", "SIDEDEFS", "VERTEXES", "SEGS", "SSECTORS", "NODES", "SECTORS",
             "REJECT", "BLOCKMAP", "BEHAVIOR", "SCRIPTS", "TEXTMAP", "ZNODES", "DIALOGUE", "ENDMAP"}
# Freedoom's own game content: its levels and demos, its DeHackEd text / PrBoom data, its
# quit screen and big font (we have our own fonts).
TEST_MAP_PREFIX = "TEST"    # maps/TEST*.wad (TEST_BED ...) are dev-only: not in the package
DROP_LUMPS = {"DEHACKED", "PRBOOM", "ENDOOM", "DBIGFONT", "DEMO1", "DEMO2", "DEMO3", "DEMO4", "FREEDOOM"}


def files():
    for base, dirs, names in os.walk(ROOT):
        rel = os.path.relpath(base, ROOT)
        top = rel.split(os.sep)[0]
        if top in SKIP_DIRS:
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in sorted(names):
            if rel == "." and n in SKIP_FILES or n.endswith(".py"):
                continue
            if rel == "maps" and is_test_map(n):
                continue
            path = os.path.join(base, n)
            yield path, os.path.relpath(path, ROOT).replace(os.sep, "/")
    sroot = os.path.join(ROOT, "standalone")
    for base, _, names in os.walk(sroot):
        for n in sorted(names):
            path = os.path.join(base, n)
            yield path, os.path.relpath(path, sroot).replace(os.sep, "/")



def is_test_map(name):
    """A dev-only map (file or map name starting with TEST_MAP_PREFIX)."""
    return name.upper().startswith(TEST_MAP_PREFIX)


OWN_LUMP_DIRS = ("", "graphics", "sprites", "textures", "flats", "patches", "music", "sounds")


def own_lump_names(arcs):
    """Lump names our package defines. The embedded wad is mounted after the package and
    would win over a lump of ours with the same name (Freedoom's BRDR_* border, ...)."""
    out = set()
    for arc in arcs:
        folder, _, fname = arc.rpartition("/")
        if folder.split("/")[0] in OWN_LUMP_DIRS:             # sprites/<object>/ too
            out.add(os.path.splitext(fname)[0].upper()[:8])
    return out


def freedoom_assets(own):
    """freedoom2.wad as a PWAD minus the lumps above (maps: the MAPxx marker and the
    lumps that follow it) and any lump we provide ourselves."""
    data = open(FREEDOOM_WAD, "rb").read()
    n, off = struct.unpack("<ii", data[4:12])
    keep, in_map = [], False
    for i in range(n):
        pos, size, name = struct.unpack("<ii8s", data[off + 16 * i: off + 16 * i + 16])
        name = name.rstrip(b"\0").decode("latin1")
        if re.fullmatch(r"MAP\d\d|E\dM\d", name):
            in_map = True
            continue
        if in_map and name in MAP_LUMPS:
            continue
        in_map = False
        if name in DROP_LUMPS or name in own:
            continue
        keep.append((name, data[pos:pos + size]))
    body, directory = b"", b""
    for name, lump in keep:
        directory += struct.pack("<ii8s", 12 + len(body), len(lump), name.encode("latin1"))
        body += lump
    return struct.pack("<4sii", b"PWAD", len(keep), 12 + len(body)) + body + directory, n, len(keep)


def standalone_mapinfo():
    """MAPINFO.txt as the package ships it: every skill gets DisableCheats, so the engine's
    cheat console commands (god, noclip, give, summon, ...) and cheat codes do nothing.
    Dev runs load the folder's MAPINFO as it is and keep them."""
    text = open(os.path.join(ROOT, "MAPINFO.txt"), encoding="utf-8").read()
    out, n = re.subn(r"(?mi)^(\s*Skill\s+\w+\s*\n\s*\{[ \t]*\n)", r"\1\tDisableCheats\n", text)
    assert n == text.lower().count("\nskill "), "a Skill block didn't get DisableCheats"
    # the dev-only test maps aren't in the package: drop their Map blocks (and the comment lines above them)
    out, n = re.subn(r'(?mi)(^[ \t]*//[^\n]*\n)*^[ \t]*Map[ \t]+(\w+)[^\n]*\n[ \t]*\{.*?^\}[ \t]*\n\s*',
                     lambda m: "" if is_test_map(m.group(2)) else m.group(0), out, flags=re.S)
    assert not re.search(r'(?mi)^\s*Map\s+' + TEST_MAP_PREFIX, out), "a test map's MAPINFO block is left"
    return out


def main():
    # unused files out of the working tree first
    clean_meshes.clean(apply=True)       # meshes / images under meshes/
    clean_textures.clean(apply=True)     # textures/ (+ their TEXTURES.txt blocks and material maps)
    clean_sounds.clean(apply=True)       # sounds/
    clean_sprites.clean(apply=True)      # our SV sprites under sprites/
    os.makedirs(DIST, exist_ok=True)
    out = os.path.join(DIST, IWAD_FILE)
    seen = set()
    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path, arc in files():
            assert arc.lower() not in seen, "two files at " + arc
            seen.add(arc.lower())
            if arc.lower() == "keyconf.txt":
                z.writestr(arc, standalone_keyconf())    # dev test keys left out
            elif arc.lower() == "mapinfo.txt":
                z.writestr(arc, standalone_mapinfo())    # cheats off
            else:
                z.write(path, arc)
            count += 1
        wad, total, kept = freedoom_assets(own_lump_names(seen))
        z.writestr("freedoom-assets.wad", wad)
        fd = os.path.dirname(FREEDOOM_WAD)
        for lic in ("COPYING.txt", "CREDITS.txt", "CREDITS-MUSIC.txt"):
            z.write(os.path.join(fd, lic), "licenses/freedoom-" + lic)
    print("wrote dist/%s  %d files + Freedoom assets (%d of %d lumps)  %.1f MB"
          % (IWAD_FILE, count, kept, total, os.path.getsize(out) / 1e6))


if __name__ == "__main__":
    main()
