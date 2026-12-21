"""Delete every sound under sounds/ that the game doesn't use.

Run:  python tools/clean/clean_sounds.py            (dry run: lists what would go)
      python tools/clean/clean_sounds.py --apply    (deletes them; build_ipk3.py runs this before packaging)

Code plays logical names (surv/pistol); SNDINFO.txt maps them to lumps (svpist = sounds/svpist.wav).
A sound file is used when its lump name is
  - given in SNDINFO to a logical name that is used: one of ours (surv/...) named in another game
    file (ZScript, the other text lumps, a map), or a member of a used $random; any name not
    under surv/ is the engine's own (menu/cursor ...) and counts as used; or
  - named anywhere else in the game files (a lump played directly).
An SNDINFO line for a surv/ name nothing plays doesn't keep its file: the dry run lists those
names, so the line can be taken out too.

Deleted files are gone from the working tree: git-tracked ones can be restored from git,
untracked ones can't (rerun tools/generate/gen_sfx.py --finish on its take).
"""
import argparse
import os
import re

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from clean_common import ROOT, delete, lump, tokens

SOUNDS = os.path.join(ROOT, "sounds")
SNDINFO = "SNDINFO.txt"
SOUND_EXT = {".wav", ".ogg", ".flac", ".mp3", ".lmp", ".voc"}
OURS = "SURV/"


def sndinfo():
    """(mapping logical -> lump, randoms logical -> [members]), all upper-case."""
    mapping, randoms = {}, {}
    with open(os.path.join(ROOT, SNDINFO), encoding="utf-8", errors="replace") as f:
        text = re.sub(r"//[^\n]*", "", f.read())
    for m in re.finditer(r"(?i)\$random\s+(\S+)\s*\{([^}]*)\}", text):
        randoms[m.group(1).upper()] = m.group(2).upper().split()
    text = re.sub(r"(?i)\$random\s+\S+\s*\{[^}]*\}", "", text)
    for line in text.splitlines():
        w = line.split()
        if len(w) >= 2 and not w[0].startswith("$"):
            mapping[w[0].upper()] = w[1].upper()
    return mapping, randoms


def played_names():
    """Upper-cased surv/... names in the game files other than SNDINFO, and in the maps."""
    from clean_common import game_text_files, map_texts
    pat = re.compile(r"(?i)surv/[\w.-]+")
    texts = [open(p, encoding="utf-8", errors="replace").read() for p in game_text_files(skip=(SNDINFO,))]
    texts += list(map_texts())
    return {n.upper() for t in texts for n in pat.findall(t)}


def unused(report=False):
    mapping, randoms = sndinfo()
    played = played_names()
    used_names = {n for n in list(mapping) + list(randoms) if not n.startswith(OURS) or n in played}
    todo = list(used_names)
    while todo:
        for member in randoms.get(todo.pop(), ()):
            if member not in used_names:
                used_names.add(member)
                todo.append(member)
    used = {mapping[n] for n in used_names if n in mapping}
    used |= tokens(skip=(SNDINFO,))
    if report:
        for n in sorted(set(mapping) | set(randoms)):
            if n not in used_names:
                print("SNDINFO names %s, which nothing plays" % n.lower())
    out = []
    for base, _, names in os.walk(SOUNDS):
        for n in sorted(names):
            p = os.path.join(base, n)
            if os.path.splitext(n)[1].lower() in SOUND_EXT and lump(p) not in used:
                out.append(p)
    return out


def clean(apply):
    files = unused(report=True)
    delete(files, apply, "sound(s) under sounds/")
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="delete the files (default: only list them)")
    clean(ap.parse_args().apply)


if __name__ == "__main__":
    main()
