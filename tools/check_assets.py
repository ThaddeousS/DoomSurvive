"""Find every reference to an asset the game doesn't have. Two modes:

  default   the game runs on Freedoom (freedoom2.wad, embedded in the standalone
            package): anything Freedoom provides counts as available (its textures,
            flats, sprites, music, the Doom sound names the engine maps onto its
            DS* lumps, Doom game classes and their editor numbers). What is left
            would only work with doom2.wad.
  --strict  only our own assets count (the long-term goal: replace Freedoom too).

Run:  python tools/check_assets.py [--strict] [--summary]
          [--engine D:/UZDoom/uzdoom.pk3] [--base D:/Freedoom/freedoom2.wad]
Exit code 1 while anything is left, 0 when clean.

"Ours" = files in this folder (textures/, flats/, graphics/, sprites/, sounds/, music/,
fonts/, meshes/), our SNDINFO / TEXTURES / GLDEFS / MAPINFO definitions and our ZScript
classes. Also allowed: generic engine content from uzdoom.pk3 (its own textures,
graphics, sprites, fonts, base classes). Not allowed: Doom / Heretic / Hexen / Strife /
Chex game classes, their editor numbers, and texture / sound / music / sprite / font
names that nothing of ours provides.

Checked:
  maps/*.wad         textures and flats on lines and sectors, thing types
  MAPINFO.txt        music, skies, cluster flats, title / border graphics
  zscript/**.zs      sounds (calls and *Sound properties), state sprites, inventory icons,
                     fonts, textures drawn by name, game classes (inherited or named)
  recipes.txt, loot.txt, waves.txt   item / monster classes
  GLDEFS, MODELDEF, MENUDEF          classes, sprites, meshes, graphics they name
"""
import argparse
import os
import re
import struct
import sys
import zipfile
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_ENGINE = "D:/UZDoom/uzdoom.pk3"
DEFAULT_BASE = "D:/Freedoom/freedoom2.wad"
GAME_ACTOR_DIRS = ("doom", "heretic", "hexen", "strife", "chex", "raven")
BASIC_EDNUMS = {1, 2, 3, 4, 11, 14, 4001, 4002, 4003, 4004}   # player / DM starts, teleport dest
EXEMPT_TEXTURES = {"-", "", "F_SKY1"}                           # no texture / the sky marker

problems = defaultdict(lambda: defaultdict(list))               # category -> name -> [where]


def flag(cat, name, where):
    problems[cat][name].append(where)


def lump_name(path):
    return os.path.splitext(os.path.basename(path))[0].upper()


def strip_comments(text):
    """Blank out // and /* */ comments (keeping line numbers), leave strings alone."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(c if c == "\n" else " " for c in text[i:j]))
            i = j
        elif text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


# --------------------------------------------------------------------------
# What exists
# --------------------------------------------------------------------------
def our_files(folder, exts=None):
    names = set()
    base = os.path.join(ROOT, folder)
    for d, _, fs in os.walk(base):
        for f in fs:
            if exts is None or os.path.splitext(f)[1].lower() in exts:
                names.add(lump_name(f))
    return names


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def gather_ours():
    o = {}
    o["textures"] = our_files("textures") | our_files("flats") | our_files("graphics") | our_files("patches") \
        | our_files("sprites") | our_files("standalone/flats")
    gl = os.path.join(ROOT, "GLDEFS.txt")
    if os.path.exists(gl):
        o["textures"] |= {m.upper() for m in re.findall(r'(?im)^\s*skybox\s+"?(\w+)', read(gl))}
    tx = os.path.join(ROOT, "TEXTURES.txt")
    if os.path.exists(tx):
        o["textures"] |= {m.upper() for m in re.findall(r'(?im)^\s*(?:wall|flat|texture|graphic|sprite)\s+"?(\w+)', read(tx))}
    o["sprites"] = {n[:4] for n in our_files("sprites")}
    md = os.path.join(ROOT, "MODELDEF.txt")
    if os.path.exists(md):  # a sprite may exist only as 3D models (the item pickups)
        o["sprites"] |= {m.upper() for m in re.findall(r'(?im)^\s*FrameIndex\s+(\w{4})\s', read(md))}
    o["fonts"] = {d.upper() for d in os.listdir(os.path.join(ROOT, "fonts"))} if os.path.isdir(os.path.join(ROOT, "fonts")) else set()
    o["music"] = our_files("music")
    o["sounds"] = set()
    sndinfo = os.path.join(ROOT, "SNDINFO.txt")
    if os.path.exists(sndinfo):
        for line in strip_comments(read(sndinfo)).splitlines():
            parts = line.split()
            if not parts:
                continue
            if parts[0].lower() == "$playersound" and len(parts) >= 4:
                o["sounds"].add(parts[3].lower())
            elif not parts[0].startswith("$") and len(parts) >= 2:
                o["sounds"].add(parts[0].lower())
            elif parts[0].lower() in ("$random", "$alias") and len(parts) >= 2:
                o["sounds"].add(parts[1].lower())
    o["classes"] = set()
    for d, _, fs in os.walk(os.path.join(ROOT, "zscript")):
        for f in fs:
            o["classes"] |= {m.lower() for m in re.findall(r"(?im)^\s*class\s+(\w+)", read(os.path.join(d, f)))}
    o["ednums"] = set()
    mi = read(os.path.join(ROOT, "MAPINFO.txt"))
    m = re.search(r"(?is)DoomEdNums\s*\{(.*?)\}", mi)
    if m:
        o["ednums"] = {int(x) for x in re.findall(r"(?m)^\s*(\d+)\s*=", m.group(1))}
    return o


def gather_engine(pk3):
    e = {"textures": set(), "sprites": set(), "fonts": set(), "classes": set(), "game_classes": set(), "sounds": set(),
         "doom_classes": set(), "doom_ednums": set(), "sndinfo": []}
    if not os.path.exists(pk3):
        print("warning: engine pk3 not found (%s); engine content counts as missing" % pk3)
        return e
    z = zipfile.ZipFile(pk3)
    for n in z.namelist():
        low = n.lower()
        top = low.split("/")[0]
        if n.endswith("/"):
            continue
        if top in ("textures", "graphics", "flats", "patches"):
            e["textures"].add(lump_name(n))
        elif top == "sprites":
            e["sprites"].add(lump_name(n)[:4])
            e["textures"].add(lump_name(n))
        elif top == "fonts" and low.count("/") >= 2:
            e["fonts"].add(low.split("/")[1].upper())
        elif low.startswith("zscript/") and low.endswith(".zs"):
            names = set(re.findall(r"(?im)^\s*class\s+(\w+)", z.read(n).decode("utf-8", "replace")))
            parts = low.split("/")
            if len(parts) > 3 and parts[1] == "actors" and parts[2] in GAME_ACTOR_DIRS:
                e["game_classes"] |= names                      # canonical spelling, matched exactly
                if parts[2] == "doom":
                    e["doom_classes"] |= names
            else:
                e["classes"] |= {x.lower() for x in names}
        elif low in ("sndinfo.txt", "filter/game-doomchex/sndinfo.txt"):
            e["sndinfo"].append(z.read(n).decode("utf-8", "replace"))
        elif low in ("mapinfo/doomitems.txt", "mapinfo/common.txt"):
            for m in re.finditer(r"(?is)DoomEdNums\s*\{(.*?)\}", z.read(n).decode("utf-8", "replace")):
                e["doom_ednums"] |= {int(x) for x in re.findall(r"(?m)^\s*(\d+)\s*=", m.group(1))}
    e["game_classes"] = {c for c in e["game_classes"] if c.lower() not in e["classes"]}
    return e


def wad_lumps(path):
    data = open(path, "rb").read()
    n, off = struct.unpack("<ii", data[4:12])
    out = []
    for i in range(n):
        pos, size, name = struct.unpack("<ii8s", data[off + 16 * i: off + 16 * i + 16])
        out.append((name.rstrip(b"\0").decode("latin1").upper(), data[pos:pos + size]))
    return out


def texture_names(lump):
    """Names in a TEXTURE1 / TEXTURE2 lump."""
    count = struct.unpack("<i", lump[:4])[0]
    offs = struct.unpack("<%di" % count, lump[4:4 + 4 * count])
    return {lump[o:o + 8].rstrip(b"\0").decode("latin1").upper() for o in offs}


def gather_base(path, eng):
    """What the Freedoom IWAD provides (merged into `ours`)."""
    b = {"textures": set(), "sprites": set(), "music": set(), "sounds": set()}
    if not os.path.exists(path):
        print("warning: base IWAD not found (%s); run with --base or --strict" % path)
        return b
    in_sprites = False
    lumps = set()
    for name, data in wad_lumps(path):
        lumps.add(name)
        if name in ("S_START", "SS_START"):
            in_sprites = True
        elif name in ("S_END", "SS_END"):
            in_sprites = False
        elif in_sprites:
            b["sprites"].add(name[:4])
        elif name in ("TEXTURE1", "TEXTURE2"):
            b["textures"] |= texture_names(data)
        if name.startswith("D_"):
            b["music"].add(name)
        b["textures"].add(name)                     # flats, patches, graphics by lump name
    for text in eng["sndinfo"]:                     # logical Doom sound names -> DS* lumps
        for line in strip_comments(text).splitlines():
            parts = line.split()
            if len(parts) >= 2 and not parts[0].startswith("$"):
                if parts[1].upper() in lumps:
                    b["sounds"].add(parts[0].lower())
            elif len(parts) >= 2 and parts[0].lower() in ("$random", "$alias"):
                b["sounds"].add(parts[1].lower())
            elif len(parts) >= 5 and parts[0].lower() == "$playersound" and parts[4].upper() in lumps:
                b["sounds"].add(parts[3].lower())
    return b


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------
def check_texture(name, where, ours, eng):
    if name.upper() in EXEMPT_TEXTURES or name.upper() in ours["textures"] or name.upper() in eng["textures"]:
        return
    flag("texture / flat / graphic", name.upper(), where)


def check_maps(ours, eng):
    for f in sorted(os.listdir(os.path.join(ROOT, "maps"))):
        if not f.lower().endswith(".wad"):
            continue
        data = open(os.path.join(ROOT, "maps", f), "rb").read()
        n, off = struct.unpack("<ii", data[4:12])
        textmap = None
        for i in range(n):
            pos, size, name = struct.unpack("<ii8s", data[off + 16 * i: off + 16 * i + 16])
            if name.rstrip(b"\0") == b"TEXTMAP":
                textmap = data[pos:pos + size].decode("latin1")
        if textmap is None:
            continue
        for m in re.finditer(r'texture(?:top|middle|bottom|floor|ceiling)\s*=\s*"([^"]*)"', textmap):
            check_texture(m.group(1), "maps/" + f, ours, eng)
        for block in re.finditer(r"thing\s*\{([^}]*)\}", textmap):
            t = re.search(r"\btype\s*=\s*(\d+)", block.group(1))
            if t:
                typ = int(t.group(1))
                if typ not in ours["ednums"] and typ not in BASIC_EDNUMS:
                    flag("thing type (editor number)", str(typ), "maps/" + f)


def check_mapinfo(ours, eng):
    path = os.path.join(ROOT, "MAPINFO.txt")
    text = strip_comments(read(path))
    for m in re.finditer(r'(?i)\b(Music|TitleMusic|FinaleMusic|IntermissionMusic)\s*=\s*"([^"]*)"', text):
        if m.group(2) and lump_name(m.group(2)) not in ours["music"]:
            flag("music", m.group(2), "MAPINFO.txt:%d" % line_of(text, m.start(2)))
    for m in re.finditer(r'(?i)\b(Sky1|Sky2|Flat|TitlePage|BorderFlat|FinaleFlat|FinalePage|InfoPage)\s*=\s*"([^"]*)"', text):
        if m.group(2):
            check_texture(m.group(2).split(",")[0], "MAPINFO.txt:%d" % line_of(text, m.start(2)), ours, eng)
    for m in re.finditer(r'(?i)\bPlayerClasses\s*=\s*"([^"]*)"', text):
        check_class(m.group(1), "MAPINFO.txt:%d" % line_of(text, m.start(1)), ours, eng)
    m = re.search(r"(?is)DoomEdNums\s*\{(.*?)\}", text)
    if m:
        for cm in re.finditer(r'=\s*"?(\w+)"?', m.group(1)):
            check_class(cm.group(1), "MAPINFO.txt DoomEdNums", ours, eng)


def check_class(name, where, ours, eng):
    """Game classes are matched as spelled: a class name is written the canonical way,
    while lower-case words are loot tables and the like."""
    if name in eng["game_classes"] and name.lower() not in ours["classes"]:
        flag("game class (Doom/Heretic/... actor)", name, where)


SOUND_CALL = re.compile(r'\b(?:A_StartSound|S_StartSound|A_PlaySound|MenuSound|A_StartSoundIf|PlaySound|A_Scream|'
                        r'S_Sound|A_SoundVolume)\s*\(\s*"([^"]+)"')
SOUND_PROP = re.compile(r'(?im)^\s*[\w.]*Sound\s+"([^"]+)"')
STATE_SPRITE = re.compile(r'(?m)^\s*(?:\w+:\s*)?([A-Z0-9_]{4})\s+[A-Z\[\]\\#"]+\s+-?\d')
ICON_PROP = re.compile(r'(?im)^\s*(?:Inventory\.Icon|Inventory\.AltHudIcon)\s+"([^"]+)"')
TEX_CALL = re.compile(r'\b(?:TexMan\.CheckForTexture|DrawImage|DrawTexture|TexMan\.GetName)\s*\(\s*"([^"]+)"')
FONT_USE = re.compile(r'\bFont\s+\w+\s*=\s*"([^"]+)"|Font\.GetFont\s*\(\s*"([^"]+)"|Font\.FindFont\s*\(\s*"([^"]+)"')
CLASS_DECL = re.compile(r'(?im)^\s*class\s+(\w+)\s*:\s*(\w+)')
CLASS_WORD = re.compile(r'"([A-Za-z_]\w*)"|\b([A-Z]\w+)\b')     # class names as strings / identifiers
TEXT_PROP = re.compile(r'(?i)^\s*(Tag|[\w.]*(Message|Prompt|Obituary|Name))\b')   # display text, not classes


def check_sound(name, where, ours):
    if name.lower() not in ours["sounds"]:
        flag("sound", name, where)


def check_zscript(ours, eng):
    for d, _, fs in os.walk(os.path.join(ROOT, "zscript")):
        for f in sorted(fs):
            path = os.path.join(d, f)
            rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
            text = strip_comments(read(path))

            def where(pos):
                return "%s:%d" % (rel, line_of(text, pos))
            for m in SOUND_CALL.finditer(text):
                check_sound(m.group(1), where(m.start(1)), ours)
            for m in SOUND_PROP.finditer(text):
                check_sound(m.group(1), where(m.start(1)), ours)
            for m in STATE_SPRITE.finditer(text):
                spr = m.group(1)
                if spr not in ("TNT1", "####", "----") and spr not in ours["sprites"] and spr.lower() not in eng["sprites"]:
                    flag("sprite", spr, where(m.start(1)))
            for m in ICON_PROP.finditer(text):
                check_texture(m.group(1), where(m.start(1)), ours, eng)
            for m in TEX_CALL.finditer(text):
                check_texture(m.group(1), where(m.start(1)), ours, eng)
            for m in FONT_USE.finditer(text):
                name = next(g for g in m.groups() if g)
                if name.upper() not in ours["fonts"] and name.upper() not in eng["fonts"]:
                    flag("font", name, where(m.start()))
            for m in CLASS_DECL.finditer(text):
                check_class(m.group(2), where(m.start(1)) + " (parent of %s)" % m.group(1), ours, eng)
            lines = text.splitlines()
            for m in CLASS_WORD.finditer(text):
                ln = line_of(text, m.start())
                if not TEXT_PROP.match(lines[ln - 1]):
                    check_class(m.group(1) or m.group(2), "%s:%d" % (rel, ln), ours, eng)


def check_data(ours, eng):
    for name in ("recipes.txt", "loot.txt", "waves.txt"):
        path = os.path.join(ROOT, name)
        if not os.path.exists(path):
            continue
        text = strip_comments(read(path))
        for m in re.finditer(r"\b([A-Za-z_]\w*)\b", text):
            check_class(m.group(1), "%s:%d" % (name, line_of(text, m.start())), ours, eng)


def check_defs(ours, eng):
    gl = os.path.join(ROOT, "GLDEFS.txt")
    if os.path.exists(gl):
        text = strip_comments(read(gl))
        for m in re.finditer(r"(?im)^\s*object\s+(\w+)", text):
            check_class(m.group(1), "GLDEFS.txt:%d" % line_of(text, m.start(1)), ours, eng)
    mdl = os.path.join(ROOT, "MODELDEF.txt")
    if os.path.exists(mdl):
        text = strip_comments(read(mdl))
        for m in re.finditer(r"(?im)^\s*Model\s+(\w+)\s*\{(.*?)\}", text, re.S):
            check_class(m.group(1), "MODELDEF.txt:%d" % line_of(text, m.start(1)), ours, eng)
            path = re.search(r'(?i)\bPath\s+"([^"]+)"', m.group(2))
            for f in re.findall(r'(?i)\b(?:Model|Skin)\s+\d+\s+"([^"]+)"', m.group(2)):
                if path and not os.path.isfile(os.path.join(ROOT, path.group(1), f)):
                    flag("mesh", path.group(1) + "/" + f, "MODELDEF.txt:%d" % line_of(text, m.start(1)))
    md = os.path.join(ROOT, "MENUDEF.txt")
    if os.path.exists(md):
        text = strip_comments(read(md))
        for m in re.finditer(r'(?i)\b(?:StaticPatch\s+-?\d+\s*,\s*-?\d+\s*,|Selector|PatchItem)\s*"([^"]+)"', text):
            check_texture(m.group(1), "MENUDEF.txt:%d" % line_of(text, m.start()), ours, eng)
        for m in re.finditer(r'(?i)\bFont\s+"([^"]+)"', text):
            if m.group(1).upper() not in ours["fonts"] and m.group(1).upper() not in eng["fonts"]:
                flag("font", m.group(1), "MENUDEF.txt:%d" % line_of(text, m.start()))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--engine", default=os.environ.get("UZDOOM_PK3", DEFAULT_ENGINE))
    ap.add_argument("--base", default=os.environ.get("FREEDOOM_WAD", DEFAULT_BASE), help="Freedoom IWAD")
    ap.add_argument("--strict", action="store_true", help="only our own assets count, not Freedoom's")
    ap.add_argument("--summary", action="store_true", help="names and counts only, no locations")
    args = ap.parse_args()
    ours, eng = gather_ours(), gather_engine(args.engine)
    if not args.strict:
        base = gather_base(args.base, eng)
        for k in base:
            ours[k] |= base[k]
        ours["ednums"] |= eng["doom_ednums"]
        eng["game_classes"] -= eng["doom_classes"]
    check_maps(ours, eng)
    check_mapinfo(ours, eng)
    check_zscript(ours, eng)
    check_data(ours, eng)
    check_defs(ours, eng)
    if not problems:
        print("clean: every asset reference is ours%s (or generic engine content)" % ("" if args.strict else " or Freedoom's"))
        return 0
    total = 0
    for cat in sorted(problems):
        names = problems[cat]
        total += len(names)
        print("\n%s: %d" % (cat, len(names)))
        for name in sorted(names, key=str.lower):
            places = sorted(set(names[name]))
            if args.summary:
                print("  %-24s %d use%s" % (name, len(names[name]), "" if len(names[name]) == 1 else "s"))
            else:
                shown = ", ".join(places[:4]) + (" (+%d more)" % (len(places) - 4) if len(places) > 4 else "")
                print("  %-24s %s" % (name, shown))
    print("\n%d names still need %s (see above)" % (total, "our own asset or class" if args.strict else "an asset Freedoom lacks"))
    return 1


if __name__ == "__main__":
    sys.exit(main())
