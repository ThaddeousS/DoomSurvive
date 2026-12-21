"""Delete every sprite image under sprites/ that the game doesn't use.

Run:  python tools/clean/clean_sprites.py            (dry run: lists what would go)
      python tools/clean/clean_sprites.py --apply    (deletes them; build_ipk3.py runs this before packaging)

Only our own sprites (SV....: a 4-letter prefix, then frame and rotation) are checked; the others
in sprites/ replace the engine's or Freedoom's (CLIP, PUFF, BLUD ...) and are always kept.
A sprite counts as used by its prefix: when the prefix is named in a game file (ZScript states
`SVCV A 1`, GetSpriteIndex('SVPF'), ...) or a full sprite lump name with it is (TexMan lookups
like "SVSMA0", HUD icons). Code picks frames at run time (variants, cracked copies), so every
frame of a used prefix is kept. MODELDEF.txt is left out of the search: make_models.py writes it
from the states, so it adds nothing, but it also names models of prefixes nothing uses any more.

Deleted files are gone from the working tree: git-tracked ones can be restored from git,
untracked ones can't (rerun the generator that made them).
"""
import argparse
import os
import re

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from clean_common import ROOT, delete, lump, tokens

SPRITES = os.path.join(ROOT, "sprites")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tga", ".pcx", ".bmp", ".webp"}
OURS = "SV"
SPRITE_LUMP = re.compile(r"^([A-Z0-9_]{4})[A-Z\[\]\\][0-9A-G]([A-Z\[\]\\][0-9A-G])?$")


def used_prefixes():
    out = set()
    for t in tokens(skip=("MODELDEF.txt",)):
        if len(t) == 4:
            out.add(t)
        m = SPRITE_LUMP.match(t)
        if m:
            out.add(m.group(1))
    return out


def unused():
    used = used_prefixes()
    out = []
    for base, _, names in os.walk(SPRITES):
        for n in sorted(names):
            p = os.path.join(base, n)
            name = lump(p)
            if (os.path.splitext(n)[1].lower() in IMAGE_EXT and name.startswith(OURS)
                    and name[:4] not in used):
                out.append(p)
    return out


def clean(apply):
    files = unused()
    delete(files, apply, "sprite image(s) under sprites/")
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="delete the files (default: only list them)")
    clean(ap.parse_args().apply)


if __name__ == "__main__":
    main()
