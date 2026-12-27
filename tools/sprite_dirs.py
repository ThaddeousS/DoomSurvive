"""Where each sprite and 3D model lives, one folder per object:
sprites/<object>/<NAME>.png and meshes/<object>/<name>.obj (+ its skin and maps).

The engine finds sprites in any subfolder of sprites/ by file name (the lump name),
so those folders are only for us; MODELDEF names each mesh by its full path.
Tools that write sprites call sprite_path(name), meshes mesh_path(name).
A new prefix must be added to DIRS (or ITEM_DIRS for an item pickup that is a mesh
only, no sprite images); both refuse unknown ones.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPRITES = os.path.join(ROOT, "sprites")

# sprite prefix (4 letters) -> folder under sprites/
DIRS = {
    # weapons
    "SVWN": "wrench", "SVWP": "wrench",                 # first person, pickup
    "SVNB": "nailboard", "SVNP": "nailboard",           # first person, pickup
    "SVPS": "pistol", "SVPG": "pistol",                 # first person, pickup
    "SVPR": "pistol", "SVPH": "pistol", "SVPB": "pistol", "SVPM": "pistol",  # reload: gun frames, left hand, casing, magazine
    "SVOA": "shotgun", "SVOI": "shotgun",               # first person (ready, shot), pickup
    "SVOB": "shotgun", "SVOE": "shotgun", "SVOG": "shotgun",  # reload: gun frames, spent shell, left hand with shells
    # (item pickups - materials, food, water, medical, kits - have no sprite images:
    #  see ITEM_DIRS)
    # fortifying / placing
    "SVBR": "barricade",                                # placed barricade
    "SVCT": "crafting_table", "SVCG": "crafting_table", # table, ghost
    "SVCI": "crafting_table",                           # crafting table kit (the table at half size)
    "SVTG": "trash_can_ghost", "SVUG": "toilet_ghost", "SVSG": "sink_ghost",
    "SVRG": "reception_counter_ghost", "SVPZ": "potted_plant_ghost",
    "SVMG": "microwave_ghost", "SVFH": "fridge_ghost", "SVKY": "kitchen_chair_ghost",
    "SVXH": "storage_crate_ghost",
    "SVBG": "break_room_table_ghost",
    "SVDQ": "security_desk_ghost", "SVYG": "parking_kiosk_ghost",
    "SVOH": "office_chair_ghost", "SVLG": "lobby_chair_ghost",
    "SVKH": "locker_ghost",
    "SVJH": "janitor_cart_ghost",
    "SVSY": "janitor_shelf_ghost",
    # containers
    "SVCR": "crate", "SVLK": "locker", "SVDK": "desk", "SVPC": "computer",
    "SVTC": "trash_can", "SVWT": "water_tank", "SVMB": "supply_box",
    # facility
    "SVDO": "blast_door", "SVXS": "exit_switch", "SVPP": "wall_pipe",
    # LOBBY lobby / restrooms / elevators
    "SVRC": "reception_counter", "SVRD": "reception_drawers", "SVOC": "office_chair",
    "SVLL": "lobby_light",
    # ATRIUM's laboratories (actors/props/lab.zs) and its glazed slope
    "SVAM": "microscope", "SVAF": "centrifuge", "SVAR": "server_rack", "SVAC": "lab_console", "SVAH": "fume_hood",
    "SVAG": "gas_cylinders", "SVAZ": "analyzer", "SVAB": "chem_cabinet", "SVAX": "exam_table", "SVAO": "robot_arm",
    "SVAQ": "scanner", "SVAL": "lab_bench", "SVAJ": "specimen_tank", "SVAU": "specimen_tank",   # the tank, its glass and fluid
    "SVVF": "vault_door", "SVVD": "vault_door",            # ATRIUM's vault doors: frame, leaf
    "SVGZ": "atrium_glazing", "SVGX": "atrium_glazing",                                         # frames / beams / ribs, panes
    "SVPV": "portal",                                   # monster portal, upright (standing / on a wall)
    "SVPF": "portal",                                   # portal lying on the floor or ceiling (a flat disc)
    "SVDM": "dead_marine",                              # dead marines / searchable corpse (one facing, 9 frames)
    "SVDG": "dead_marine",                              # gibbed marine (hacked-apart corpse, tools/import/import_gibbed_marine.py)
    "SVDS": "dead_scientist",                           # dead scientists (import_dead_marine.py --scientist, 9 frames)
    "SVDF": "dead_scientist",                           # dead woman scientists (import_dead_marine.py --female, 6 frames)
    "SVDJ": "dead_scientist",                           # gibbed scientist (import_gibbed_marine.py --scientist)
    "SVAP": "acid_puddle", "SVZA": "zombie", "SVZB": "zombie", "SVZC": "zombie", "SVZD": "zombie", "SVZE": "zombie",  # charger: wind-up O-Q, charge R-Y
    "SVXA": "zombie", "SVXB": "zombie", "SVXC": "zombie", "SVXD": "zombie", "SVXE": "zombie",  # ... and their deaths
    "SVIA": "zombie", "SVIB": "zombie", "SVIC": "zombie", "SVID": "zombie", "SVIE": "zombie",  # ... climbing out of the floor
    "SVQA": "spider", "SVQX": "spider", "SVQR": "spider", "SVQS": "spider",   # mutant spider: alive, deaths, climbing out, spit (tools/make/make_spider.py)
    "SVHN": "hound", "SVHX": "hound",   # hound: alive, deaths (tools/make/make_hound.py)
    "SVBE": "bear", "SVBA": "bear", "SVBV": "bear", "SVBI": "bear",   # mutant bear: alive, attacks, deaths (tools/make/make_bear.py), a tentacle's models
    "SVVU": "vulture", "SVVY": "vulture", "SVVO": "vulture",   # vulture: alive, deaths, its orb (tools/make/make_vulture.py)
    "SVMY": "seated_marine", "SVMQ": "seated_marine", "SVMZ": "seated_marine",  # + his pistol bursting
    "SVJN": "jane",                                     # Jane, the armed scientist (tools/make/make_jane.py)
    "SVJF": "jane",                                     # her shotgun's muzzle flash
    "SVJR": "jane",                                     # her run
    "SVNM": "marine",                                   # the marine in BASEMENT01's power room (tools/make/make_marine.py)
    "SVNR": "marine",                                   # his run
    "SVSU": "sun_lamp",                                 # the sun lamp (actors/props/sunlamp.zs, make_props.py sun_lamp)
    "SVWI": "willard",                                  # Willard in ATRIUM (tools/make/make_willard.py)
    "SVBZ": "broken_pistol",                                                     # his pistol, broken (make_props.py)                            # seated marine + muzzle flash (tools/import/import_seated_marine.py)
    "SVBF": "dead_marine",                              # pool of blood and flesh (tools/import/import_gibbed_marine.py)
    "SVBP": "dead_marine",                              # pool of blood (tools/import/import_gibbed_marine.py)
    "SVBN": "dead_marine",                              # pool of brains (tools/import/import_gibbed_marine.py)
    "SVMN": "desk_monitor", "SVLC": "lobby_chair", "SVCF": "coffee_table", "SVPL": "potted_plant", "SVRS": "sign",
    "SVEL": "elevator_door", "SVEF": "elevator_door", "SVEP": "elevator_panel", "SVEB": "elevator_buttons", "SVST": "toilet_stall",
    "SVTO": "toilet", "SVSK": "sink", "SVMR": "mirror", "SVSD": "swing_door",
    # LOBBY break room
    "SVBT": "break_table", "SVKC": "kitchen_chair", "SVKN": "kitchen_counter",
    "SVKB": "kitchen_cabinet", "SVMW": "microwave", "SVFR": "fridge",
    # LOBBY mechanical room
    "SVGN": "generator", "SVJC": "janitor_cart", "SVJS": "janitor_shelf",
    "SVMP": "mop_bucket", "SVWF": "wet_floor_sign",
    "SVVC": "vent_cover",                               # LOBBY ventilation duct cover
    # CANYON outdoors
    "SVTK": "military_truck", "SVTH": "tunnel_headwall", "SVFN": "fence", "SVFG": "fence",
    "SVFC": "facility",                                 # CANYON facility (tools/make/make_facility.py)
    "SVSR": "facility",                                 # its sloped roof alone, for the 3D skybox (same file)
    "SVDT": "dead_tree", "SVDR": "barrel", "SVWL": "work_lamp",
    "SVBO": "boulder", "SVRK": "rocks", "SVGR": "scrub_grass", "SVBU": "bush",
    # effects
    "CLIP": "ammo", "SHEL": "ammo",                     # the engine's ammo pickups, our pictures
    "PUFF": "impact", "BLUD": "impact",                 # the engine's bullet puff and blood, our pictures
    "SVSM": "smoke", "SVFL": "fire",
    # hints
    "SVHA": "search_hint", "SVHT": "search_hint",       # bouncing arrow (model), "SEARCH" label (sprite)
    "SVKT": "cooking_table", "SVKG": "cooking_table",   # cooking table, its placement ghost
    # BASEMENT01 parking garage
    "SVKR": "key_reader", "SVHS": "hanging_sign", "SVRL": "railing", "SVHR": "stair_rail", "SVEQ": "electrical_box", "SVEK": "electrical_box", "SVBL": "bollard", "SVTL": "tube_light",
    "SVCV": "car", "SVPY": "pay_station",
    # OFFICE: props, their placement ghosts, the slanted window wall (frame, glass)
    "SVWK": "office_desk", "SVWH": "office_desk_ghost", "SVFI": "filing_cabinet", "SVFY": "filing_cabinet_ghost",
    "SVTA": "task_chair", "SVTZ": "task_chair_ghost", "SVCU": "cubicle_panel", "SVCY": "cubicle_panel_ghost",
    "SVCZ": "photocopier", "SVCJ": "photocopier_ghost", "SVWC": "water_cooler", "SVWG": "water_cooler_ghost",
    "SVWB": "whiteboard", "SVWY": "whiteboard_ghost", "SVBS": "bookshelf", "SVBY": "bookshelf_ghost",
    "SVOW": "office_window", "SVOX": "office_window", "SVYP": "door_planks",
    # ATRIUM's breakable props' placement ghosts
    "SVYB": "coffee_table_ghost",
    "SVYD": "desk_monitor_ghost",
    "SVYF": "supply_box_ghost",
    "SVYI": "lab_bench_ghost",
    "SVYK": "microscope_ghost",
    "SVYM": "centrifuge_ghost",
    "SVYO": "server_rack_ghost",
    "SVYS": "lab_console_ghost",
    "SVUF": "fume_hood_ghost",
    "SVYW": "gas_cylinders_ghost",
    "SVYY": "analyzer_ghost",
    "SVUA": "chem_cabinet_ghost",
    "SVUC": "exam_table_ghost",
    "SVUE": "specimen_tank_ghost",
    "SVUI": "reception_drawers_ghost",
    "SVUK": "kitchen_counter_ghost",
    "SVUM": "kitchen_cabinet_ghost",
    "SVUO": "mop_bucket_ghost",
    "SVUR": "wet_floor_sign_ghost",
    "SVUT": "computer_ghost",
    # ATRIUM's security floor (actors/props/security.zs): the CCTV monitor wall, the operator console and its ghost
    "SVQW": "monitor_wall", "SVQK": "security_console", "SVQH": "security_console_ghost",
    "SVVT": "vault_terminal",                           # ... and the terminal that unlocks the vault doors (actors/props/vault.zs)
}

# item pickups: meshes (tools/make/make_models.py, icons in graphics/icons/); their sprite images are
# front views rendered from the meshes (make_models.py ensure_sprites), the engine needs them
ITEM_DIRS = {
    "SVSC": "scrap_metal", "SVCL": "cloth", "SVCH": "chemicals", "SVWD": "wood_planks",
    "SVWR": "wiring", "SVSP": "switch_part",
    # CANYON sky room (make_sky_portal.py)
    "SVVX": "sky_portal", "SVLZ": "lightning",
    "SVFD": "canned_food", "SVDW": "dirty_water", "SVCW": "clean_water",
    "SVBD": "bandage", "SVMK": "medkit", "SVBK": "barricade", "SVRM": "raw_meat",
    "SVEC": "electronic_scrap", "SVFB": "fiber_scrap", "SVPT": "plastic_scrap", "SVGL": "broken_glass",
    "SVWS": "wood_scrap", "SVMT": "metal_tubing",
    "SVCO": "metal_cogs", "SVKM": "cooked_meat",
    "SVBX": "backpack", "SVPN": "protein_bar",
    "SVOQ": "office_chair_kit", "SVLQ": "lobby_chair_kit",
    "SVKQ": "locker_kit",
    "SVJQ": "janitor_cart_kit",
    "SVSH": "janitor_shelf_kit",
    "SVBQ": "break_room_table_kit",
    "SVKI": "cooking_table", "SVSW": "meat_stew",
    "SVKU": "key_card", "SVGB": "glass_bottle", "SVPO": "plastic_bottle",
    "SVSJ": "specimen_jar",                             # the rift's specimens (rift.zs)
    "SVTQ": "trash_can_kit", "SVUQ": "toilet_kit", "SVSQ": "sink_kit",
    "SVRQ": "reception_counter_kit", "SVPQ": "potted_plant_kit",
    "SVMX": "microwave_kit", "SVFQ": "fridge_kit", "SVKX": "kitchen_chair_kit", "SVXQ": "storage_crate_kit",
    "SVDX": "security_desk_kit", "SVYQ": "parking_kiosk_kit",
    "SVCP": "cooked_protein_bar",
    "SVEA": "apple", "SVEN": "banana", "SVEH": "chips_small", "SVEI": "chips_medium", "SVEJ": "chips_large",
    "SVEO": "candy_small", "SVNA": "candy_medium", "SVNC": "candy_large",
    "SVWQ": "office_desk_kit", "SVFX": "filing_cabinet_kit", "SVTX": "task_chair_kit", "SVCQ": "cubicle_panel_kit",
    "SVCX": "photocopier_kit", "SVWX": "water_cooler_kit", "SVWZ": "whiteboard_kit", "SVBW": "bookshelf_kit",
    "SVYA": "coffee_table_kit",
    "SVYC": "desk_monitor_kit",
    "SVYE": "supply_box_kit",
    "SVYH": "lab_bench_kit",
    "SVYJ": "microscope_kit",
    "SVYL": "centrifuge_kit",
    "SVYN": "server_rack_kit",
    "SVYR": "lab_console_kit",
    "SVYT": "fume_hood_kit",
    "SVYV": "gas_cylinders_kit",
    "SVYX": "analyzer_kit",
    "SVYZ": "chem_cabinet_kit",
    "SVUB": "exam_table_kit",
    "SVUD": "specimen_tank_kit",
    "SVUH": "reception_drawers_kit",
    "SVUJ": "kitchen_counter_kit",
    "SVUL": "kitchen_cabinet_kit",
    "SVUN": "mop_bucket_kit",
    "SVUP": "wet_floor_sign_kit",
    "SVUS": "computer_kit",
    "SVQI": "security_console_kit",
}

MESHES = os.path.join(ROOT, "meshes")


def mesh_path(name):
    """Full path for mesh `name` (sprite + frame, e.g. 'svlka' -> meshes/locker/svlka.obj);
    creates its folder."""
    prefix = name[:4].upper()
    folder = DIRS.get(prefix) or ITEM_DIRS.get(prefix)
    if not folder:
        raise KeyError("mesh %s: add its prefix %s to DIRS or ITEM_DIRS in tools/sprite_dirs.py" % (name, prefix))
    d = os.path.join(MESHES, folder)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, name.lower() + ".obj")


def sprite_dir(name):
    prefix = name[:4].upper()
    folder = DIRS.get(prefix) or ITEM_DIRS.get(prefix)
    if not folder:
        raise KeyError("sprite %s: add its prefix %s to DIRS or ITEM_DIRS in tools/sprite_dirs.py" % (name, prefix))
    return os.path.join(SPRITES, folder)


def sprite_path(name):
    """Full path for sprite lump `name` (e.g. 'SVPSA0'); creates its folder."""
    d = sprite_dir(name)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, name + ".png")


TEXTURES = os.path.join(ROOT, "textures")
# texture name prefix -> textures/<folder>/: named after what the textures are for (like
# sprites/<object>/); a texture whose prefix isn't here is refused: add it.
TEXTURE_DIRS = {
    "SVCONC": "facility_wall",   # CANYON facade with windows (SVCONC1-3)
    "SVCONP": "facility_wall",   # plain facility concrete (SVCONP1-3)
    "SVROAD": "road",            # road with painted lines
    "SVASPH": "road",            # plain asphalt (the lot's lane)
    "SVPARK": "parking_lot",     # parking stalls
    "SVOF": "office",            # OFFICE: white and blue walls, ceiling, carpet, glass walls
    "SVPK": "garage",            # BASEMENT01 parking garage: walls, floor, stalls, crosswalk, walkway, ceiling, shutter
    "SVRF": "rift",              # the rift (build_rift.py): grimy, decayed walls, floors, ceilings
    "SVAT": "atrium",            # ATRIUM: white walls and gallery bands, terrazzo, slat ceiling, rail steel, balustrade glass
    "SVPAVE": "walkway",         # paving slabs from the front door
    "SVSTACK": "smoke_stack",    # stack rim
    "SVSOOT": "smoke_stack",     # sooty flue
    "SVDUCTF": "vent_duct",      # duct floor
    "SVDUCT": "vent_duct",       # duct walls / ceiling
    "SVELCAR": "elevator_car",   # car walls
    "SVELFLR": "elevator_car",   # car floor
    "SVELCEI": "elevator_car",   # car ceiling
    "SVLOBBY": "lobby_wall",     # LOBBY cast concrete
    "SVTILEW": "restroom_tiles", # wall tiles
    "SVTILEF": "restroom_tiles", # floor tiles (restrooms, break room)
    "SVDESERT": "desert_floor",  # CANYON canyon floor (tools/import/import_desert_floor.py)
    "SVCARPET": "lobby_floor",   # LOBBY lobby carpet (tools/import/import_lobby_floor.py)
    "SVCEIL": "ceiling",         # plain ceilings: A office tiles, B dark concrete, C tunnel
    "SVFLOOR": "floor",          # plain floors: 1 linoleum, 2 terrazzo, 3 industrial concrete
    "SVTRIM": "trim",            # door jambs
    "SVPLATE": "steel_wall",     # riveted plates (the halls behind the blast doors)
    "SVSTEP": "trim",            # step fronts
    "SVGRAVEL": "roof",          # flat roofs
    "SVDOOR": "door",            # sliding doors (test bed): 1 grey, 2 red (exit)
    "SVSLIME": "slime",          # chemical waste (test bed)
    "SVROCK": "cliff",           # CANYON cliffs: W wall, F ground
    "SVSKYP": "sky",             # CANYON plain sky, day / night (tools/make/make_plain_sky.py)
    "SVYD": "facility_sky",      # CANYON skybox with the giant facility roof, day (tools/make/make_facility_sky.py)
    "SVYN": "facility_sky",      # ... night
    "SVKD": "skybox",            # CANYON skybox faces, day (unused for now)
    "SVKN": "skybox",            # ... night
}


def texture_dir(name):
    """textures/<object>/ for texture `name` (TEXTURE_DIRS, longest matching prefix)."""
    n = name.upper()
    for prefix in sorted(TEXTURE_DIRS, key=len, reverse=True):
        if n.startswith(prefix):
            return os.path.join(TEXTURES, TEXTURE_DIRS[prefix])
    raise KeyError("texture %s: add its prefix to TEXTURE_DIRS in tools/sprite_dirs.py" % name)


def texture_path(name):
    """Full path for wall / flat texture `name` (e.g. 'SVLOBBY' -> textures/lobby_wall/svlobby.png);
    creates its folder. The engine finds a texture by file name anywhere under textures/."""
    d = texture_dir(name)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, name.lower() + ".png")


def texture_files():
    """{NAME: path} of every texture under textures/ (any folder)."""
    out = {}
    for d, _, fs in os.walk(TEXTURES):
        for f in fs:
            if f.lower().endswith(".png"):
                out[os.path.splitext(f)[0].upper()] = os.path.join(d, f)
    return out
