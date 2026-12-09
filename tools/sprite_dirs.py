"""Where each sprite lives: sprites/<object>/<NAME>.png, one folder per object.

The engine finds sprites in any subfolder of sprites/ by file name (the lump name),
so folders are only for us. Tools that write sprites call sprite_path(name).
A new sprite prefix must be added to DIRS (sprite_path refuses unknown ones).
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPRITES = os.path.join(ROOT, "sprites")

# sprite prefix (4 letters) -> folder under sprites/
DIRS = {
    # weapons
    "SVWN": "wrench", "SVWP": "wrench",                 # first person, pickup
    "SVPS": "pistol", "SVPG": "pistol",                 # first person, pickup
    "SVPR": "pistol", "SVPH": "pistol", "SVPB": "pistol",  # reload: gun frames, left hand, casing
    # materials
    "SVSC": "scrap_metal", "SVCL": "cloth", "SVCH": "chemicals", "SVWD": "wood_planks",
    "SVWR": "wiring", "SVSP": "switch_part",
    # consumables
    "SVFD": "canned_food", "SVDW": "dirty_water", "SVCW": "clean_water",
    "SVBD": "bandage", "SVMK": "medkit",
    # fortifying / placing
    "SVBK": "barricade", "SVBR": "barricade",           # kit, placed barricade
    "SVCI": "crafting_table", "SVCT": "crafting_table", "SVCG": "crafting_table",  # kit, table, ghost
    # containers
    "SVCR": "crate", "SVLK": "locker", "SVDK": "desk", "SVPC": "computer",
    "SVTC": "trash_can", "SVWT": "water_tank", "SVMB": "supply_box",
    # facility
    "SVDO": "blast_door", "SVXS": "exit_switch", "SVPP": "wall_pipe",
    # MAP02 lobby / restrooms / elevators
    "SVRC": "reception_counter", "SVRD": "reception_drawers", "SVOC": "office_chair",
    "SVLC": "lobby_chair", "SVCF": "coffee_table", "SVPL": "potted_plant", "SVRS": "sign",
    "SVEL": "elevator_door", "SVEP": "elevator_panel", "SVST": "toilet_stall",
    "SVTO": "toilet", "SVSK": "sink", "SVMR": "mirror", "SVSD": "swing_door",
    # MAP02 break room
    "SVBT": "break_table", "SVKC": "kitchen_chair", "SVKN": "kitchen_counter",
    "SVKB": "kitchen_cabinet", "SVMW": "microwave", "SVFR": "fridge",
    # MAP02 mechanical room
    "SVGN": "generator", "SVJC": "janitor_cart", "SVJS": "janitor_shelf",
    "SVMP": "mop_bucket", "SVWF": "wet_floor_sign",
    # MAP01 outdoors
    "SVTK": "military_truck", "SVTH": "tunnel_headwall", "SVFN": "fence", "SVFG": "fence",
    "SVBO": "boulder", "SVRK": "rocks", "SVGR": "scrub_grass", "SVBU": "bush",
    # effects
    "SVSM": "smoke", "SVFL": "fire",
}


def sprite_dir(name):
    prefix = name[:4].upper()
    if prefix not in DIRS:
        raise KeyError("sprite %s: add its prefix %s to DIRS in tools/sprite_dirs.py" % (name, prefix))
    return os.path.join(SPRITES, DIRS[prefix])


def sprite_path(name):
    """Full path for sprite lump `name` (e.g. 'SVPSA0'); creates its folder."""
    d = sprite_dir(name)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, name + ".png")
