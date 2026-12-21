"""Delete every texture under textures/ that the game doesn't use.

Run:  python tools/clean/clean_textures.py            (dry run: lists what would go)
      python tools/clean/clean_textures.py --apply    (deletes them; build_ipk3.py runs this before packaging)

A texture is used when its lump name (file name without .png, upper-case) appears in a map
(TEXTMAP) or in a game text file: ZScript (TexMan lookups, sky pairs), MAPINFO (skies), GLDEFS
(skybox faces), ... The generated lists that name every texture there is don't count:
TEXTURES.txt (gen_textures.py: each texture's scale) and materials/gldefs.txt (make_materials.py).
After deleting, it drops the deleted textures' blocks from TEXTURES.txt and reruns
make_materials.py, which deletes their material maps and rewrites materials/gldefs.txt.

Deleted files are gone from the working tree: git-tracked ones can be restored from git,
untracked ones can't (rerun the generator that made them).
"""
import argparse
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from clean_common import ROOT, delete, lump, rel, tokens

TEXTURES = os.path.join(ROOT, "textures")
TEXTURES_TXT = os.path.join(ROOT, "TEXTURES.txt")
GENERATED = ("TEXTURES.txt", "materials/gldefs.txt")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tga", ".pcx", ".bmp", ".webp"}


def unused():
    used = tokens(skip=GENERATED)
    out = []
    for base, _, names in os.walk(TEXTURES):
        for n in sorted(names):
            p = os.path.join(base, n)
            if os.path.splitext(n)[1].lower() in IMAGE_EXT and lump(p) not in used:
                out.append(p)
    return out


def drop_definitions(files):
    """Remove the TEXTURES.txt blocks whose patch is one of `files`."""
    if not files or not os.path.exists(TEXTURES_TXT):
        return
    gone = {rel(p).lower() for p in files}
    with open(TEXTURES_TXT, encoding="utf-8", newline="") as f:
        text = f.read()
    block = re.compile(r'(?ms)^\w+\s+"[^"]*"[^\n]*\n\{.*?^\}[ \t]*\r?\n')

    def keep(m):
        patches = re.findall(r'(?i)patch\s+"([^"]+)"', m.group(0))
        return "" if any(p.lower() in gone for p in patches) else m.group(0)
    with open(TEXTURES_TXT, "w", encoding="utf-8", newline="") as f:
        f.write(block.sub(keep, text))


def clean(apply):
    files = unused()
    delete(files, apply, "texture(s) under textures/")
    if apply and files:
        drop_definitions(files)
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make", "make_materials.py")], check=True)
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="delete the files (default: only list them)")
    clean(ap.parse_args().apply)


if __name__ == "__main__":
    main()
