"""Delete every image and mesh file under meshes/ that the game doesn't use.

Run:  python tools/clean/clean_meshes.py            (dry run: lists what would go)
      python tools/clean/clean_meshes.py --apply    (deletes them; build_ipk3.py runs this before packaging)

Used = what MODELDEF.txt loads (each block's Path + its Model / Skin / SurfaceSkin files), the
maps meshes/gldefs.txt gives those skins (normal / specular / brightmap ...), and any meshes/
path named in another game file (GLDEFS, ZScript, the other text lumps). Everything else with an
image or mesh extension under meshes/ is deleted: leftovers of models that were removed or
rebuilt, maps for skins no model uses. Other files (tool data like .skins sidecars) are left
alone. After deleting, it reruns make_models.py --defs-only so meshes/gldefs.txt no longer
names the deleted files.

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
ROOT = toolpaths.ROOT
MESHES = os.path.join(ROOT, "meshes")
MODELDEF = os.path.join(ROOT, "MODELDEF.txt")
MATERIALS = os.path.join(MESHES, "gldefs.txt")
ASSET_EXT = {".png", ".jpg", ".jpeg", ".tga", ".pcx", ".bmp", ".webp",
             ".obj", ".md2", ".md3", ".dmd", ".iqm", ".fbx", ".ue1", ".3d", ".vox", ".kvx"}
GAME_TEXT_EXT = {".txt", ".zs", ".zsc", ".acs", ".lmp", ".cfg", ".dec"}
SKIP_DIRS = {".git", ".vscode", "tools", "dist", "references", "__pycache__", ".claude"}


def norm(path):
    return path.replace("\\", "/").strip("/").lower()


def modeldef_files():
    """meshes/... paths MODELDEF loads."""
    used = set()
    path = ""
    with open(MODELDEF, encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.split("//")[0].strip()
            m = re.match(r'(?i)path\s+"([^"]*)"', s)
            if m:
                path = m.group(1)
                continue
            m = re.match(r'(?i)(model|skin|surfaceskin)\b.*"([^"]+)"', s)
            if m:
                used.add(norm(path + "/" + m.group(2)))
            if s.startswith("}"):
                path = ""
    return used


def material_maps(used):
    """The maps meshes/gldefs.txt names for textures in `used`."""
    out = set()
    if not os.path.exists(MATERIALS):
        return out
    text = open(MATERIALS, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r'(?is)material\s+texture\s+"([^"]+)"\s*\{(.*?)\}', text):
        if norm(m.group(1)) in used:
            out |= {norm(p) for p in re.findall(r'"([^"]+)"', m.group(2))}
    return out


def named_elsewhere():
    """meshes/... paths named in any other game text file."""
    out = set()
    pat = re.compile(r'(?i)meshes/[\w./-]+\.\w+')
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in names:
            p = os.path.join(base, n)
            if os.path.splitext(n)[1].lower() not in GAME_TEXT_EXT:
                continue
            if os.path.samefile(p, MODELDEF) or (os.path.exists(MATERIALS) and os.path.samefile(p, MATERIALS)):
                continue
            try:
                text = open(p, encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            out |= {norm(x) for x in pat.findall(text)}
    return out


def unused():
    if not os.path.exists(MODELDEF):
        raise SystemExit("MODELDEF.txt not found: run tools/make/make_models.py first")
    used = modeldef_files()
    used |= material_maps(used)
    used |= named_elsewhere()
    out, missing = [], sorted(u for u in used if u.startswith("meshes/")
                              and not os.path.exists(os.path.join(ROOT, u)))
    for base, _, names in os.walk(MESHES):
        for n in sorted(names):
            if os.path.splitext(n)[1].lower() not in ASSET_EXT:
                continue
            p = os.path.join(base, n)
            if norm(os.path.relpath(p, ROOT)) not in used:
                out.append(p)
    return out, missing


def clean(apply):
    files, missing = unused()
    for m in missing:
        print("warning: referenced but missing:", m)
    size = sum(os.path.getsize(p) for p in files)
    for p in files:
        print(("deleting " if apply else "unused   ") + os.path.relpath(p, ROOT).replace(os.sep, "/"))
        if apply:
            os.remove(p)
    verb = "deleted" if apply else "would delete"
    print("%s %d unused file(s) under meshes/ (%.1f MB)" % (verb, len(files), size / 1e6))
    if apply and files:
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make", "make_models.py"), "--defs-only"], check=True)
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--apply", action="store_true", help="delete the files (default: only list them)")
    clean(ap.parse_args().apply)


if __name__ == "__main__":
    main()
