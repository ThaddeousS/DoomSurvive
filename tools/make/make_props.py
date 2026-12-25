"""Builds the game's models (meshes/<object>/): props, item pickups, doors, counters, signs, fences. numpy + scipy.

  python tools/make/make_props.py [names] [--sheet FILE.png] [--dry]     names: entries of PROPS (none: all); --list
  --sheet: a picture of every frame built; --dry: nothing is written but the sheet
MODELDEF, the materials and the missing sprites are brought up to date at the end (make_models.py --defs-only).

Two sources, one finish (tools/props3d.py): generated meshes (tools/generate/gen_props.py, references/props/) for everything with
a shape of its own, and exact boxes / tubes / plates covered with drawn surfaces (tools/props/props_exact.py) for what has to
fit the maps or the next segment. Both at the marines' pixel size. A prop's states are cut from the same model (a
door, lid, drawer or flap is cut loose and turned), so nothing changes but the part that moves.

Space: x left -> right seen from the front, y up, z back -> front, map units, drawn 1:1 in the game.
A builder returns {frame letter: shape or list of shapes}; the cracked copies of breakable ones follow from them.
"""
import os
import subprocess
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
import props3d as P  # noqa: E402
from props_exact import EXACT  # noqa: E402
from props_scans import SCANNED, placed_ghosts  # noqa: E402
from sprite_dirs import ROOT, ITEM_DIRS, mesh_path, sprite_path  # noqa: E402

PROPS = {**SCANNED, **EXACT}

PLACEABLES = {
    "trash_can": ("SVTQ", "SVTG", 12),
    "toilet": ("SVUQ", "SVUG", 15),
    "sink": ("SVSQ", "SVSG", 9),
    "reception_counter": ("SVRQ", "SVRG", 16),
    "potted_plant": ("SVPQ", "SVPZ", 16),
    "microwave": ("SVMX", "SVMG", 8),
    "fridge": ("SVFQ", "SVFH", 8),
    "kitchen_chair": ("SVKX", "SVKY", 8),
    "break_table": ("SVBQ", "SVBG", 24),
    "crate": ("SVXQ", "SVXH", 8),
    "desk": ("SVDX", "SVDQ", 13),
    "pay_station": ("SVYQ", "SVYG", 10),
    "office_chair": ("SVOQ", "SVOH", 11),
    "lobby_chair": ("SVLQ", "SVLG", 13),
    "locker": ("SVKQ", "SVKH", 10),
    "janitor_cart": ("SVJQ", "SVJH", 11),
    "janitor_shelf": ("SVSH", "SVSY", 16),
    "office_desk": ("SVWQ", "SVWH", 17),
    "filing_cabinet": ("SVFX", "SVFY", 11),
    "task_chair": ("SVTX", "SVTZ", 12),
    "cubicle_panel": ("SVCQ", "SVCY", 7),
    "photocopier": ("SVCX", "SVCJ", 14),
    "water_cooler": ("SVWX", "SVWG", 9),
    "whiteboard": ("SVWZ", "SVWY", 11),
    "bookshelf": ("SVBW", "SVBY", 9),
    "coffee_table": ("SVYA", "SVYB", 15),
    "desk_monitor": ("SVYC", "SVYD", 7),
    "supply_box": ("SVYE", "SVYF", 13),
    "lab_bench": ("SVYH", "SVYI", 17),
    "microscope": ("SVYJ", "SVYK", 7),
    "centrifuge": ("SVYL", "SVYM", 9),
    "server_rack": ("SVYN", "SVYO", 15),
    "lab_console": ("SVYR", "SVYS", 16),
    "fume_hood": ("SVYT", "SVUF", 16),
    "gas_cylinders": ("SVYV", "SVYW", 10),
    "analyzer": ("SVYX", "SVYY", 16),
    "chem_cabinet": ("SVYZ", "SVUA", 10),
    "exam_table": ("SVUB", "SVUC", 16),
    "specimen_tank": ("SVUD", "SVUE", 19),
    "reception_drawers": ("SVUH", "SVUI", 16),
    "kitchen_counter": ("SVUJ", "SVUK", 16),
    "kitchen_cabinet": ("SVUL", "SVUM", 16),
    "mop_bucket": ("SVUN", "SVUO", 11),
    "wet_floor_sign": ("SVUP", "SVUR", 7),
    "computer": ("SVUS", "SVUT", 15),
    "security_console": ("SVQI", "SVQH", 15),
}


def frame_shapes(frame):
    return list(frame) if isinstance(frame, (list, tuple)) else [frame]


def placeable_kit(source):
    def build_kit():
        shapes = frame_shapes(PROPS[source][1]()["A"])
        return {"A": [shape.moved(scale=0.5) for shape in shapes]}
    return build_kit


def placeable_ghost(source, front):
    def build_ghost():
        ghosts = {"A": [], "B": []}
        arrows = {}
        for shape in frame_shapes(PROPS[source][1]()["A"]):
            pair = placed_ghosts(shape, front)
            for frame in ("A", "B"):
                ghosts[frame].append(pair[frame][0])
                if frame not in arrows:
                    arrows[frame] = pair[frame][1]
        return {frame: ghosts[frame] + [arrows[frame]] for frame in ("A", "B")}
    return build_ghost


for source, prefixes in PLACEABLES.items():
    kit_sprite, ghost_sprite, front = prefixes
    PROPS[source + "_kit"] = (kit_sprite, placeable_kit(source), {})
    PROPS[source + "_ghost"] = (ghost_sprite, placeable_ghost(source, front), {})


def crack(shapes, stage, seed):
    """A damaged copy of every part; parts cut from one model share their cracks."""
    done, out = {}, []
    for s in shapes:
        k = id(s.colour)
        if k not in done:
            done[k] = P.cracks(s, stage, seed)
        out.append(s.moved())
        for a in ("colour", "glow", "rough", "dent"):
            setattr(out[-1], a, getattr(done[k], a))
    return out


def build(name, dry=False):
    sprite, f, damage = PROPS[name]
    frames = {k: (v if isinstance(v, list) else [v]) for k, v in f().items()}
    for base, first in damage.items():
        for stage in (1, 2, 3):
            frames[chr(ord(first) + stage - 1)] = crack(frames[base], stage, sum(map(ord, name)))
    if not dry:
        for k, shapes in frames.items():
            path = mesh_path((sprite + k).lower())[:-4]
            P.write(path, shapes)
            pic = P.render(shapes, front=True, scale=1)
            P.save_picture(sprite_path(sprite + k + "0"), pic, grab=(pic.shape[1] // 2, pic.shape[0]), hard=True)
        if sprite in ITEM_DIRS or name == "crafting_kit":
            P.save_picture(os.path.join(ROOT, "graphics", "icons", sprite + "ICON.png"), P.render(frames["A"], 32, 30, 25), hard=True)
    return frames


def sheet(path, built, cell=200):
    tiles = [P.render(s, cell, 32, 20) for fr in built.values() for _, s in sorted(fr.items())]
    cols = min(8, len(tiles))
    out = np.zeros((-(-len(tiles) // cols) * cell, cols * cell, 4)) + (74, 74, 78, 255)
    for i, t in enumerate(tiles):
        y, x = i // cols * cell, i % cols * cell
        a = t[..., 3:] / 255
        out[y:y + cell, x:x + cell, :3] = t[..., :3] * a + out[y:y + cell, x:x + cell, :3] * (1 - a)
    P.save_picture(path, np.round(out).astype(int))


def work(a):
    t = time.time()
    name, dry, show = a
    fr = build(name, dry)
    print(name, "".join(sorted(fr)), sum(len(s.f) for s in fr["A"]), "triangles,", round(time.time() - t), "s", flush=True)
    if show:
        sheet("%s_%s.png" % (show, name), {name: fr})


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--list" in args:
        print(" ".join(PROPS))
        sys.exit()
    dry, show = "--dry" in args, args[args.index("--sheet") + 1] if "--sheet" in args else None
    names = [a for a in args if not a.startswith("--") and a != show] or list(PROPS)
    with Pool(min(8, len(names))) as pool:
        for _ in pool.imap_unordered(work, [(n, dry, show) for n in names]):
            pass
    if not dry:
        subprocess.run([sys.executable, toolpaths.script("make_models.py"), "--defs-only"], check=True)
