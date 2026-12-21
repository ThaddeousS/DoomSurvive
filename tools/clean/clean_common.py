"""Shared by clean_textures.py, clean_sounds.py and clean_sprites.py: what the game's own files name.

The game names textures, sounds and sprites by their lump name (the file name without its
extension, upper-case): in ZScript, the text lumps (SNDINFO, GLDEFS, MAPINFO, TEXTURES ...) and
the maps' TEXTMAP. `tokens()` gathers every word in those, upper-cased, so a lump counts as used
when its name appears anywhere (a comment too: it errs on the side of keeping).
"""
import os
import re
import struct

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
ROOT = toolpaths.ROOT
GAME_TEXT_EXT = {".txt", ".zs", ".zsc", ".acs", ".lmp", ".cfg", ".dec"}
SKIP_DIRS = {".git", ".vscode", "tools", "dist", "references", "__pycache__", ".claude"}
WORD = re.compile(r"[A-Za-z0-9_\[\]\\]+")


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def game_text_files(skip=()):
    """Every game text file (the files the package carries), minus the ones in `skip`
    (paths relative to ROOT, any case)."""
    skip = {s.lower() for s in skip}
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for n in sorted(names):
            p = os.path.join(base, n)
            if os.path.splitext(n)[1].lower() in GAME_TEXT_EXT and rel(p).lower() not in skip:
                yield p


def map_texts():
    """The TEXTMAP lump of every map wad in maps/."""
    folder = os.path.join(ROOT, "maps")
    for n in sorted(os.listdir(folder)):
        if not n.lower().endswith(".wad"):
            continue
        data = open(os.path.join(folder, n), "rb").read()
        count, offset = struct.unpack_from("<4xii", data)
        for i in range(count):
            pos, size, name = struct.unpack_from("<ii8s", data, offset + 16 * i)
            if name.rstrip(b"\0").upper() == b"TEXTMAP":
                yield data[pos:pos + size].decode("latin-1")


def tokens(skip=(), maps=True):
    """Upper-cased words of the game text files (minus `skip`) and, with maps, of the maps."""
    out = set()
    texts = [open(p, encoding="utf-8", errors="replace").read() for p in game_text_files(skip)]
    if maps:
        texts += list(map_texts())
    for t in texts:
        out |= {w.upper() for w in WORD.findall(t)}
    return out


def lump(path):
    return os.path.splitext(os.path.basename(path))[0].upper()


def delete(files, apply, what):
    size = sum(os.path.getsize(p) for p in files)
    for p in files:
        print(("deleting " if apply else "unused   ") + rel(p))
        if apply:
            os.remove(p)
    print("%s %d unused %s (%.1f MB)" % ("deleted" if apply else "would delete", len(files), what, size / 1e6))
