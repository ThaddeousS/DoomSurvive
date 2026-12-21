"""Build the game as players get it: dist/<Title>/ (double-click <Title>.exe) and
dist/<Title>-<version>-win64.zip.

Run:  python tools/build/build_release.py                (rebuilds the package first)
      python tools/build/build_release.py --no-package   (use dist/<IWAD_FILE> as it is)

The folder = our package (make_standalone.py + build_ipk3.py), the engine's own files from
UZDOOM_DIR, unchanged (ENGINE_FILES / ENGINE_DIRS: not its add-on packs, which hold other
games' content, nor its updater), the launcher (tools/launcher.cs, compiled with the C#
compiler that comes with Windows; icon from the sky portal's sprite), a README and the
licences. The folder is made anew each time; a played copy's userdata/ (settings, saves) is
set aside as dist/userdata-kept meanwhile and put back after: it's never in the zip. If it
holds saved games, the script first asks whether to delete them: yes = deleted at once, then
it builds; no (the default, and when there is no one to ask) = set aside and put back too; the settings and screenshots always stay.
Pure standard library; Windows only.
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
from make_standalone import FREEDOOM_WAD, GAME_TITLE, IWAD_FILE
from pngio import read_png, write_png

TOOLS = toolpaths.TOOLS
ROOT = os.path.dirname(TOOLS)
DIST = os.path.join(ROOT, "dist")
VERSION = "0.1.0"                 # the game's: raise it for each release
TITLE = GAME_TITLE.title()
UZDOOM_DIR = os.environ.get("UZDOOM_DIR", "D:/UZDoom")
ENGINE_FILES = ("uzdoom.exe", "uzdoom.pk3", "libcurl-x64.dll", "sndfile.dll", "soft_oal.dll")
ENGINE_DIRS = ("fm_banks", "soundfonts")
ENGINE_SOURCE = "https://github.com/UZDoom/UZDoom"
CSC = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Microsoft.NET/Framework64/v4.0.30319/csc.exe")

ICON_SOURCE = os.path.join(ROOT, "sprites", "sky_portal", "SVVXA0.png")
ICON_CROP = 0.62                  # the middle part of the swirl
ICON_SIZES = (16, 24, 32, 48, 64, 128, 256)

README = """{title} {version}

To play: unpack the whole folder, then double-click {title}.exe.

Your settings, saved games and screenshots are in the userdata folder here, or in
%LOCALAPPDATA%\\{title} if this folder can't be written to.

Needs 64-bit Windows 10 or 11.


Licences
--------
The game runs on the UZDoom engine {engine}, unmodified, which is free software under the
GNU General Public License, version 3 (licenses\\engine\\gpl.txt; its other components'
licences are beside it). Its source code: {source}

Some art, sounds and music come from the Freedoom project (licenses\\freedoom).
"""


def exe_version(path):
    """An exe's file version, from its VS_FIXEDFILEINFO."""
    data = open(path, "rb").read()
    at = data.index(struct.pack("<I", 0xFEEF04BD))
    ms, ls = struct.unpack("<II", data[at + 8:at + 16])
    return "%d.%d.%d" % (ms >> 16, ms & 0xFFFF, ls >> 16)


def icon_image(size):
    """size x size RGBA rows: the portal on a dark disc, area-averaged."""
    w, h, px = read_png(ICON_SOURCE)
    side = w * ICON_CROP
    x0, y0, step = (w - side) / 2, (h - side) / 2, side / size
    n = max(2, int(step + 0.999))                            # samples per pixel and axis
    gain = 1.35 if size >= 64 else 1.8                       # small ones need brighter arms
    out = []
    for y in range(size):
        row = []
        for x in range(size):
            acc, cover = [0.0] * 3, 0
            for j in range(n):
                for i in range(n):
                    u, v = x + (i + 0.5) / n, y + (j + 0.5) / n
                    if (u - size / 2) ** 2 + (v - size / 2) ** 2 > (size / 2) ** 2:
                        continue
                    cover += 1
                    r, g, b, a = px[int(y0 + v * step)][int(x0 + u * step)]
                    for k, (c, base) in enumerate(zip((r, g, b), (24, 8, 10))):
                        acc[k] += min(255, base + c * a / 255 * gain)
            row.append(tuple(int(c / cover) for c in acc) + (255 * cover // (n * n),) if cover else (0, 0, 0, 0))
        out.append(row)
    return out


def write_icon(path, tmp):
    """A Windows .ico: plain 32-bit bitmaps, PNG for the 256 one."""
    images = []
    for size in ICON_SIZES:
        px = icon_image(size)
        if size == 256:
            png = os.path.join(tmp, "icon.png")
            write_png(png, px, alpha=True)
            images.append(open(png, "rb").read())
            continue
        body = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
        for row in reversed(px):
            body += b"".join(bytes((b, g, r, a)) for r, g, b, a in row)
        images.append(body + b"\0" * ((size + 31) // 32 * 4 * size))     # empty AND mask
    head, at = struct.pack("<HHH", 0, 1, len(images)), 6 + 16 * len(images)
    for size, img in zip(ICON_SIZES, images):
        head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(img), at)
        at += len(img)
    with open(path, "wb") as f:
        f.write(head + b"".join(images))


def build_launcher(out):
    with open(os.path.join(TOOLS, "launcher.cs"), encoding="utf-8") as f:
        code = f.read()
    for key, value in (("@TITLE@", TITLE), ("@IWAD@", IWAD_FILE), ("@VERSION@", VERSION + ".0")):
        code = code.replace(key, value)
    with tempfile.TemporaryDirectory() as tmp:
        src, ico = os.path.join(tmp, "launcher.cs"), os.path.join(tmp, "game.ico")
        with open(src, "w", encoding="utf-8") as f:
            f.write(code)
        write_icon(ico, tmp)
        run = subprocess.run([CSC, "/nologo", "/target:winexe", "/platform:x64", "/optimize+",
                              "/codepage:65001", "/r:System.Windows.Forms.dll", "/win32icon:" + ico,
                              "/out:" + out, src], capture_output=True, text=True)
    if run.returncode:
        sys.exit("the launcher didn't compile:\n" + run.stdout + run.stderr)


def ask_delete_saves(saves):
    """True if the player's saved games in this folder should go (asked only if there are any)."""
    n = len(os.listdir(saves)) if os.path.isdir(saves) else 0
    if not n:
        return False
    print("%s holds %d saved game%s from an earlier build." % (saves, n, "" if n == 1 else "s"))
    print("Old saves may behave weirdly in the new build.")
    if not sys.stdin.isatty():
        print("Keeping them (nobody to ask).")
        return False
    while True:
        try:
            answer = input("Delete them? [y/N] ").strip().lower()
        except EOFError:
            answer = ""
        if answer in ("y", "yes"):
            return True
        if answer in ("", "n", "no"):
            return False


def main():
    folder = os.path.join(DIST, TITLE)
    missing = [p for p in [CSC] + [os.path.join(UZDOOM_DIR, n) for n in ENGINE_FILES + ENGINE_DIRS + ("licenses.zip",)]
               if not os.path.exists(p)]
    if missing:
        sys.exit("missing: " + ", ".join(missing))
    saves = os.path.join(folder, "userdata", "saves")
    if ask_delete_saves(saves):
        shutil.rmtree(saves)
        print("deleted the old saved games")
    if "--no-package" not in sys.argv:
        for tool in ("make_standalone.py", "build_ipk3.py"):
            subprocess.run([sys.executable, toolpaths.script(tool)], check=True, cwd=ROOT)

    played, kept = os.path.join(folder, "userdata"), os.path.join(DIST, "userdata-kept")
    if os.path.exists(played):
        if os.path.exists(kept):
            sys.exit("%s is left from a build that stopped: move it away first." % kept)
        os.rename(played, kept)
    try:
        if os.path.exists(folder):
            shutil.rmtree(folder)
        os.makedirs(folder)
        build_folder(folder)
    finally:
        if os.path.exists(kept):
            os.makedirs(folder, exist_ok=True)
            os.rename(kept, played)


def build_folder(folder):
    shutil.copy2(os.path.join(DIST, IWAD_FILE), folder)
    for n in ENGINE_FILES:
        shutil.copy2(os.path.join(UZDOOM_DIR, n), folder)
    for n in ENGINE_DIRS:
        shutil.copytree(os.path.join(UZDOOM_DIR, n), os.path.join(folder, n))
    build_launcher(os.path.join(folder, TITLE + ".exe"))

    with zipfile.ZipFile(os.path.join(UZDOOM_DIR, "licenses.zip")) as z:
        z.extractall(os.path.join(folder, "licenses", "engine"))
    os.makedirs(os.path.join(folder, "licenses", "freedoom"))
    for n in ("COPYING.txt", "CREDITS.txt", "CREDITS-MUSIC.txt"):
        shutil.copy2(os.path.join(os.path.dirname(FREEDOOM_WAD), n), os.path.join(folder, "licenses", "freedoom"))
    engine = exe_version(os.path.join(UZDOOM_DIR, "uzdoom.exe"))
    with open(os.path.join(folder, "README.txt"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write(README.format(title=TITLE, version=VERSION, engine=engine, source=ENGINE_SOURCE))

    out = os.path.join(DIST, "%s-%s-win64.zip" % (TITLE, VERSION))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, names in os.walk(folder):
            for n in sorted(names):
                path = os.path.join(base, n)
                z.write(path, os.path.relpath(path, DIST))
    size = sum(os.path.getsize(os.path.join(b, n)) for b, _, ns in os.walk(folder) for n in ns)
    print("wrote dist/%s/ (%.1f MB, engine %s) and dist/%s (%.1f MB)"
          % (TITLE, size / 1e6, engine, os.path.basename(out), os.path.getsize(out) / 1e6))


if __name__ == "__main__":
    main()
