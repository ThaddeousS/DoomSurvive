"""Tidy references/: delete the images nothing uses, move Python files into tools/.

Run from anywhere:  python tools/clean/clean_references.py            (dry run: only reports)
                    python tools/clean/clean_references.py --apply    (deletes / moves)

references/ is git-ignored source art: the game never loads it (build_ipk3.py leaves it out),
but the tools/import/import_*.py scripts read images from it and the docs / code name the PixelLab
style references kept there. An image counts as referenced, and is kept, when either:

  * traced: one of the TRACED tools opens it when it runs. Each is run in-process with an
    audit hook that records every file opened under references/. The tools rewrite game
    assets (sprites/, textures/, ...) as they run; those folders are snapshotted first and
    every file a tool changed or added is put back, so the game is left exactly as it was.
  * named: its path is written in a project file (tools/*.py, CLAUDE.md, README.md, zscript,
    the data lumps). After each "references/<dir>/" in a file, the next WINDOW characters are
    searched for the image's file name or stem, with the shorthands the docs use expanded:
    globs (floor_*.png), ranges (carpet_0..3.png) and alternatives (overhead_0 / _3.png).
    A file that points into a references folder also names every image of that folder (or
    its subfolders) whose full file name it writes anywhere.

Python files under references/ move to the tools/ folder their file name's prefix gives (toolpaths.FOLDERS:
make_ -> tools/make/ ...; tools/ itself for any other name), refused if a tool script has that name; their local
imports are fixed (IMPORT_FIXES: modules that were renamed; one landing in a subfolder finds tools/ one folder up)
and every mention of their old path in the project files is rewritten. Empty folders left behind are removed.
"""
import argparse
import fnmatch
import glob
import hashlib
import os
import re
import runpy
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
ROOT = toolpaths.ROOT
TOOLS = os.path.join(ROOT, "tools")
REFS = os.path.join(ROOT, "references")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tga"}
WINDOW = 400
# folders kept whole, whatever the trace and the name search find:
KEEP = [
    # sources whose file names the tools reading them build (gen_props / make_props, gen_textures, redraw_sprites,
    # make_facility)
    "props", "textures", "sprites", "facility/gen",
    # make_pistol.py's hand-painted fixes (<LUMP>_<kind>.png): it builds their file names at run time
    "pistol/marks",
    # the scientists' sources: import_dead_marine / import_gibbed_marine read them only with --scientist / --female,
    # which the trace doesn't run
    "npc/scientist", "npc/scientist_female",
    # the concept pictures: the takes the meshes were picked from
    "bear/concept", "hell/concept", "npc/jane/concept", "npc/marine/concept", "spider/concept", "vulture/concept", "zombie/concept",
]

# tools that read references/ when run (main() via runpy, from toolpaths.script: tools/import/<name>.py)
TRACED = ["import_pistol", "import_wrench", "import_desert_floor", "import_lobby_floor",
          "import_lobby_wall", "import_dead_marine", "import_gibbed_marine", "import_seated_marine", "import_portal", "import_nailboard"]
# folders a traced tool may write into: snapshotted and restored around the runs
GAME_DIRS = ["sprites", "textures", "materials", "meshes", "graphics"]
# project files searched for named references
TEXT_GLOBS = ["tools/**/*.py", "CLAUDE.md", "README.md", "zscript.zs", "zscript/**/*.zs", "*.txt",
              "materials/**/*.txt", "meshes/**/*.txt"]

# moved scripts' imports of modules that no longer exist: (old text, new text), regexes
IMPORT_FIXES = [
    # pngutil was replaced by tools/pngio.py: read() -> read_png(), write(p, w, h, px) -> write_png()
    (r"sys\.path\.insert\(0, '\.'\); import pngutil",
     "sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from pngio import read_png, write_png"),
    (r"^import sys, math, random$", "import math, os, random, sys"),
    (r"pngutil\.read\(", "read_png("),
    (r"pngutil\.write\(([^,]+), [^,]+, [^,]+, ([^)]+)\)", r"write_png(\1, \2, alpha=True)"),
]


def rel(p):
    return os.path.relpath(p, ROOT).replace("\\", "/")


def files_under(d):
    out = []
    for base, _, names in os.walk(d):
        out += [os.path.join(base, n) for n in names]
    return out


# ---------------------------------------------------------------- traced references
def trace_tools():
    """Run every TRACED tool; return (set of references/ files opened, failures)."""
    snapshot = {}
    for d in GAME_DIRS:
        for f in files_under(os.path.join(ROOT, d)):
            snapshot[f] = open(f, "rb").read()
    opened, failures = set(), []
    refs_norm = os.path.normcase(os.path.abspath(REFS))

    def hook(event, args):
        if event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
            try:
                p = os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
            except (TypeError, ValueError):
                return
            if p.startswith(refs_norm + os.sep):
                opened.add(p)
    sys.addaudithook(hook)       # can't be removed: it only records, so it's harmless after
    sys.path.insert(0, TOOLS)
    cwd, argv, stdout = os.getcwd(), sys.argv[:], sys.stdout
    for name in TRACED:
        sys.argv = [toolpaths.script(name + ".py")]
        sys.stdout = open(os.devnull, "w")
        try:
            runpy.run_path(sys.argv[0], run_name="__main__")
        except SystemExit as e:
            if e.code not in (None, 0):
                failures.append("%s: exit %s" % (name, e.code))
        except Exception as e:                     # a missing source shows up here
            failures.append("%s: %s: %s" % (name, type(e).__name__, e))
        finally:
            sys.stdout.close()
            sys.stdout = stdout
            os.chdir(cwd)
    sys.argv = argv
    # put the game assets back exactly as they were
    restored = removed = 0
    for d in GAME_DIRS:
        for f in files_under(os.path.join(ROOT, d)):
            if f not in snapshot:
                os.remove(f)
                removed += 1
    for f, data in snapshot.items():
        if not os.path.exists(f) or open(f, "rb").read() != data:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            open(f, "wb").write(data)
            restored += 1
    return {os.path.normcase(p) for p in opened}, failures, restored, removed


# ---------------------------------------------------------------- named references
def text_files():
    out = set()
    for g in TEXT_GLOBS:
        out.update(glob.glob(os.path.join(ROOT, g), recursive=True))
    return sorted(f for f in out if os.path.isfile(f))


def expand_names(window):
    """File names / stems written in a window of text, with the docs' shorthands expanded."""
    names = set(re.findall(r"[A-Za-z0-9_\-.*]+", window))
    for a, lo, hi, ext in re.findall(r"([A-Za-z0-9_\-]*?)(\d+)\.\.(\d+)(\.\w+)?", window):
        names.update("%s%d%s" % (a, i, ext) for i in range(int(lo), int(hi) + 1))
    for stem, first, rest in re.findall(r"([A-Za-z0-9\-]+_)(\d+)((?:\s*/\s*_\d+)+)", window):
        names.add(stem + first)
        names.update(stem + n for n in re.findall(r"_(\d+)", rest))
    return names


def named_references(images):
    keep = set()
    by_dir = {}
    for f in images:
        by_dir.setdefault(os.path.dirname(rel(f)), []).append(f)
    for tf in text_files():
        text = open(tf, encoding="utf-8", errors="replace").read().replace("\\", "/")
        # os.path.join(ROOT, "references", "a", "b") spelled in code counts as "references/a/b/"
        text = re.sub(r'"references"((?:\s*,\s*"[^"]+")+)',
                      lambda m: "references/" + "/".join(re.findall(r'"([^"]+)"', m.group(1))) + "/", text)
        for m in re.finditer(r"references/([A-Za-z0-9_\-./]*)", text):
            path = m.group(1)
            window = text[m.start():m.end() + WINDOW]
            names = expand_names(window)
            # the directory the mention points into, and the file if it names one
            target = "references/" + path.rstrip("/.")
            for d, fs in by_dir.items():
                if not (d == target or d.startswith(target + "/") or target.startswith(d + "/") or d == os.path.dirname(target)):
                    continue
                for f in fs:
                    r, base = rel(f), os.path.basename(f)
                    stem = os.path.splitext(base)[0]
                    if r == target or base in names or stem in names:
                        keep.add(os.path.normcase(f))
                    elif any("*" in n and fnmatch.fnmatch(base, n) for n in names):
                        keep.add(os.path.normcase(f))
        # a file that points into a references folder and writes an image's full file name
        # anywhere (e.g. a source listed further down a docstring) names that image too
        words = set(re.findall(r"[A-Za-z0-9_\-.]+\.\w+", text))
        for m in re.finditer(r"references/([A-Za-z0-9_\-/]*)", text):
            target = ("references/" + m.group(1)).rstrip("/")
            for d, fs in by_dir.items():
                if d == target or d.startswith(target + "/"):
                    keep.update(os.path.normcase(f) for f in fs if os.path.basename(f) in words)
    return keep


# ---------------------------------------------------------------- python files
def move_python(apply):
    moves = []
    for f in files_under(REFS):
        if not f.endswith(".py"):
            continue
        dest = toolpaths.script(os.path.basename(f))
        if os.path.exists(dest):
            print("  REFUSED (a tool script already has that name): %s" % rel(f))
            continue
        moves.append((f, dest))
    for src, dest in moves:
        print("  move %s -> %s" % (rel(src), rel(dest)))
        if not apply:
            continue
        code = open(src, encoding="utf-8").read()
        for a, b in IMPORT_FIXES:
            code = re.sub(a, b, code, flags=re.M)
        if os.path.dirname(dest) != TOOLS:
            code = re.sub(r'sys\.path\.insert\(0, os\.path\.dirname\(os\.path\.abspath\(__file__\)\)\)',
                         r'sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import toolpaths',
                         code)
        open(dest, "w", encoding="utf-8", newline="").write(code)
        os.remove(src)
        old, new = rel(src), rel(dest)
        for tf in text_files() + [dest]:
            t = open(tf, encoding="utf-8", errors="strict").read()
            if old in t:
                open(tf, "w", encoding="utf-8", newline="").write(t.replace(old, new))
                print("    updated mention in %s" % rel(tf))
    return moves


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--apply", action="store_true", help="delete / move (default: dry run)")
    args = ap.parse_args()
    if not os.path.isdir(REFS):
        print("no references/ folder")
        return
    images = [f for f in files_under(REFS) if os.path.splitext(f)[1].lower() in IMAGE_EXT]
    print("tracing %d tools..." % len(TRACED))
    traced, failures, restored, removed = trace_tools()
    for fl in failures:
        print("  TOOL FAILED: " + fl)
    if failures:
        print("a traced tool failed, so its sources can't be known: nothing deleted")
        return
    print("  game assets put back: %d restored, %d removed" % (restored, removed))
    named = named_references(images)
    keep = {os.path.normcase(f) for f in images} & (traced | named)
    keep |= {os.path.normcase(f) for f in images if rel(f).startswith(tuple("references/%s/" % k for k in KEEP))}
    unused = sorted(f for f in images if os.path.normcase(f) not in keep)
    print("%d images: %d traced, %d named, %d kept, %d unused" % (
        len(images), len({os.path.normcase(f) for f in images} & traced),
        len({os.path.normcase(f) for f in images} & named), len(keep), len(unused)))
    for f in unused:
        print("  delete " + rel(f))
        if args.apply:
            os.remove(f)
    print("python files:")
    move_python(args.apply)
    if args.apply:
        for base, dirs, files in sorted(os.walk(REFS), key=lambda t: -len(t[0])):
            if base != REFS and not os.listdir(base):
                os.rmdir(base)
                print("  removed empty folder " + rel(base))
    else:
        print("dry run: rerun with --apply to delete / move")


if __name__ == "__main__":
    main()
