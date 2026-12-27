"""Draws the props and item pickups anew in the local ComfyUI: the sources tools/make/make_props.py builds the game's
models from. Same road as the zombies: Z-Image Turbo draws the thing, TRELLIS.2 turns the picture into a mesh.

  python tools/generate/gen_props.py guide            the shapes to follow, from the models in meshes/ (done once)
  python tools/generate/gen_props.py concept [names]  references/props/concept/<name>.png (--seed N)
  python tools/generate/gen_props.py model [names]    references/props/models/<name>_dense.glb, _light.glb, _colour / _metal / _rough.png
  python tools/generate/gen_props.py all [names]
Without names: whatever is missing. numpy; ComfyUI running (tools/comfy.py). references/ is git-ignored.

The guide is a depth picture of the model the prop had before (first built as voxels), seen from above its
front right, so the new one keeps its proportions and where its parts sit.
"""
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
import comfy  # noqa: E402
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import ROOT, mesh_path  # noqa: E402

DIR = os.path.join(ROOT, "references", "props")
YAW, PITCH = 32, 24
LOOK = (" A worn, real, used object from an abandoned military research facility after a battle: scuffed, grimy, scratched,"
        " muted natural colours. Photograph of the single object alone, seen from slightly above its front left corner, whole object"
        " in frame, plain flat mid grey studio background, soft even light, no strong shadows, sharp focus, realistic, highly detailed.")

CAR_LOOK = (' Clean, freshly washed, glossy and undamaged, no dirt, no dust, no rust, no dents. No badges, no logos, no emblems, no lettering, no number plates. Photograph of the whole car alone, seen from slightly above its front left corner, plain flat mid grey studio background, soft even light, no strong shadows, sharp focus, realistic, highly detailed.')
# name: (the old model that gives its shape, what it is[, options])  options: faces, strength, yaw, seed, look=False (plain view) / None (the prompt gives its own look), shape / edges
# (the control: gen_props CAR_SHAPES / another concept's outlines), ref=True (a picture only, never modelled),
# card=True (only cut out, not modelled)
PROPS = {
    # containers and furniture
    "locker": ("svlka", "A tall narrow olive green painted steel military locker, door closed, three louvre slots at the top and bottom of the door, a small blank name card holder and a steel latch handle, chipped paint and rust at the edges."),
    "crate": ("svcra", "A closed wooden shipping crate, its flat plank lid nailed shut on top, rough brown planks with a frame of battens, diagonal braces, nail heads, a small black steel handle on the front, scuffed and stained."),
    "fridge": ("svfra", "An old white enamelled fridge freezer with two closed doors, the small freezer door on top, chrome handles on the right side, a yellow paper note stuck to the lower door, yellowed enamel, rust spots and dirt."),
    "computer": ("svpca", "An old beige CRT computer monitor with a black glass screen and a beige keyboard on top of a small dark grey steel computer table, a beige desktop computer tower standing on the table's lower shelf."),
    "desk": ("svdka", "A steel office desk with a worn brown wooden top and grey green painted steel drawers on the left side, three closed drawers with small steel handles, on top an open black folder, a sheet of white paper and a red mug."),
    "supply_box": ("svmba", "A closed olive green military supply chest with rounded steel corners, two steel latches on the front, carrying handles at the sides, a plain flat lid with a faded yellow stencilled rectangle, chipped paint."),
    "trash_can": ("svtca", "A public litter bin of dark blue grey painted steel, square body with ribbed sides, a dark plastic hood on top with a closed swing flap in its front, rust at the bottom."),
    "janitor_cart": ("svjca", "A janitor's cleaning cart: dark grey plastic trolley on small black wheels with three shelves full of spray bottles, white towel rolls and boxes, a yellow vinyl waste bag hanging in a frame at its right end."),
    "janitor_cart_empty": ("svjcb", "An empty janitor's cleaning cart: dark grey plastic trolley on small black wheels with three empty shelves, a yellow vinyl waste bag hanging in a frame at its right end."),
    "janitor_shelf": ("svjsa", "A freestanding chrome wire shelving rack with four shelves full of brown cardboard boxes, white and coloured cleaning bottles, red and blue canisters and paper rolls."),
    "janitor_rack": ("svjsb", "A freestanding steel shelving rack with four nearly empty flat grey metal shelves and four corner posts, only a few red, white and blue cleaning bottles standing on it."),
    "toilet": ("svtoa", "A white ceramic toilet with a cistern tank behind it, the seat up, dirty water in the bowl, a chrome flush lever on the tank, limescale and grime."),
    "sink": ("svska", "A white ceramic pedestal wash basin with a chrome tap and two chrome handles, full height pedestal down to the floor, limescale and grime."),
    "break_table": ("svbta", "A square cafeteria table with a beige laminate top on one black steel centre post with a cross foot, on the top a white mug, an orange food tray, a sheet of paper and a spilled red paper cup."),
    "kitchen_chair": ("svkca", "A simple canteen chair, one moulded orange plastic seat and back, on four thin straight steel tube legs, no armrests."),
    "coffee_table": ("svcfa", "A low rectangular coffee table with a dark brown wooden top on four straight steel legs, on the top a few old crumpled magazines with red, white and blue covers."),
    "lobby_chair": ("svlca", "One waiting room seat without armrests, dark blue padded vinyl cushions on back and seat, on a grey steel frame with two flat feet.", {"strength": 0.5}),
    "office_chair": ("svoca", "A black fabric office swivel chair with padded armrests, a steel column and a five armed black base on castor wheels, worn and dusty."),
    "potted_plant": ("svpla", "A healthy green office rubber plant with many broad leaves in a round grey concrete planter.", {"faces": 5000}),
    "potted_dead": ("svplb", "A dead, dried out office plant with drooping brown shrivelled leaves in a round grey concrete planter.", {"faces": 5000}),
    "desk_monitor": ("svmna", "A black flat screen computer monitor on its stand seen from the front, dark switched off screen, a flat black keyboard lying before it and a black mouse beside the keyboard."),
    "microwave": ("svmwa", "A black microwave oven, door closed with a dark window on the left, a keypad with grey buttons and a small dark display on the right."),
    "mop_bucket": ("svmpa", "A yellow plastic mop bucket on small castor wheels with a wringer on top and a wooden mop standing upright in it."),
    "wet_floor_sign": ("svwfa", "A plain bright yellow plastic folding floor sign standing like an A, completely blank except for one black warning triangle pictogram of a slipping person, scuffed.", {"strength": 0.5, "seed": 2}),
    "generator": ("svgna", "A large industrial elevator brake machine: a yellow painted steel motor housing with cooling grilles on a black steel base frame, a big brake drum with a thick steel brake clamp, black pipes, an exhaust stack, a red control box with dark empty sockets, oil stains.", {"faces": 5000}),
    "crafting_table": ("svcta", "A sturdy workshop workbench with a thick worn wooden top on a grey steel frame, a wooden pegboard behind it with hanging hand tools, a blue steel bench vise at the right, a red toolbox on the lower shelf.", {"faces": 4500}),
    "barricade": (None, "A makeshift barricade wall, three rough horizontal wooden planks nailed across two sturdy upright timber posts with feet, reinforced with rusty sheet metal and bolts, seen from the front, as wide as one and a half times its height."),
    "water_tank": (None, "A round blue plastic rain water barrel with a steel lid and a brass tap near the bottom, steel hoops, dirt streaks, standing on a low wooden pallet."),
    "exit_switch": (None, "A freestanding industrial control pedestal: a grey steel box on a thick steel post with a floor plate, a big red lever handle on the front, a dark round signal lamp on top, yellow and black warning stripes, cables hanging out."),
    "truck": ("svtka", "A burnt military six wheel cargo truck with camouflage green and brown paint, black soot and rust, broken windscreen, scorched canvas cover over the cargo bed, seen from its front corner.", {"faces": 7000}),
    "truck_back": ("svtka", "The back of a burnt military six wheel cargo truck with camouflage green and brown paint, black soot and rust, the tailgate down, the open empty cargo bed under a scorched canvas cover, seen from its rear corner.", {"faces": 7000, "yaw": 148}),
    "truck_bare": ("svtkb", "A burnt military six wheel cargo truck with camouflage green and brown paint, black soot and rust, broken windscreen, the cargo bed open with only bare curved steel hoops over it, seen from its front corner.", {"faces": 7000}),
    "truck_bare_back": ("svtkb", "The back of a burnt military six wheel cargo truck with camouflage green and brown paint, black soot and rust, the tailgate down, the empty flat cargo bed with only bare curved steel hoops over it, seen from its rear corner.", {"faces": 7000, "yaw": 148}),
    # the canyon
    "boulder_a": ("svboa", "A large weathered red brown desert sandstone boulder with rough layered strata, cracks and dust.", {"look": False}),
    "boulder_b": ("svbob", "A rounded weathered red brown desert sandstone boulder, pitted surface, cracks and dust.", {"look": False}),
    "boulder_c": ("svboc", "A cluster of broken weathered red brown desert sandstone boulders fallen against each other, sharp broken faces.", {"look": False}),
    "boulder_d": ("svbod", "A small weathered red brown desert sandstone rock with a broken flat face, cracks and dust.", {"look": False}),
    "boulder_e": ("svboe", "A tall weathered red brown desert sandstone pillar, a rock outcrop with layered strata and deep cracks, a broken block at its foot.", {"look": False, "faces": 4000}),
    "boulder_f": ("svbof", "A tall standing slab of weathered red brown desert sandstone, layered strata, deep cracks.", {"look": False, "faces": 4000}),
    "rocks_a": ("svrka", "A handful of loose small red brown desert stones of different sizes lying on the ground, apart from each other.", {"look": False}),
    "rocks_b": ("svrkb", "Several loose broken red brown sandstone fragments lying flat on the ground.", {"look": False}),
    "rocks_c": ("svrkc", "Three loose rough red brown desert stones and some pebbles lying on the ground.", {"look": False}),
    "rocks_d": ("svrkd", "Many loose small angular red brown desert stones and pebbles lying scattered on the ground.", {"look": False}),
    "dead_tree": (None, "A small dead burnt desert tree, bare twisted charred trunk with a few broken thick branches, no leaves.", {"look": False, "faces": 4000}),
    "barrel": (None, "A steel oil drum painted dark red, a faded yellow band without text around its middle, two ribs, dents, rust, greenish chemical stains on the lid."),
    "cooking_table": (None, "A sturdy makeshift camp kitchen table: a worn wooden plank top on a frame of welded bare steel pipes with four legs, a two burner steel camp stove standing on the top with a blackened cooking pot on one burner, two small fuel canisters on a lower shelf, seen from its front.", {"faces": 4500}),
    "work_lamp": (None, "A portable construction site work light: one square LED floodlight head with a wire guard on a short yellow steel tube stand with a wide sturdy base, seen from the front."),
    "bush_a": ("svbua", "A dry desert sagebrush shrub with grey green dense small leaves and twisted brown woody stems.", {"look": False, "faces": 5000, "strength": 0.5}),
    "bush_b": ("svbub", "A low dense round desert saltbush shrub with grey green small leaves.", {"look": False, "faces": 5000, "strength": 0.5}),
    "bush_c": ("svbuc", "A dead leafless desert shrub, bare twisted dry brown branches.", {"look": False, "faces": 4000, "strength": 0.5}),
    # drawn on crossed cards instead of being modelled: too fine for a mesh
    "grass_a": (None, "One clump of dry pale straw coloured desert bunch grass, thin blades fanning out.", {"card": True}),
    "grass_b": (None, "One wide clump of dry yellow brown desert grass with a few seed heads, thin blades.", {"card": True}),
    "grass_c": (None, "One low sparse tuft of dry grey green desert grass, thin bent blades.", {"card": True}),
    "grass_d": (None, "One dense clump of dry golden desert grass, thin upright blades.", {"card": True}),
    # ammo: flat pictures (tools/redraw/redraw_sprites.py ammo)
    "bullets": (None, "A small open worn cardboard box full of brass revolver cartridges with lead tips, two cartridges lying before it, no text.", {"card": True, "look": False}),
    "shells": (None, "Four shotgun shells, short straight red plastic cylinders with flat crimped star shaped tops and brass bases, three standing close together and one lying before them.", {"card": True, "look": False}),
    # pickups
    "bandage": ("svbda", "A rolled up white gauze bandage, its end a little unrolled, slightly dirty."),
    "barricade_kit": ("svbka", "A bundle of short rough wooden planks tied together with two orange straps, a few long nails stuck under the strap."),
    "chemicals": ("svcha", "A green plastic chemical jug with a red screw cap and a side handle, a yellow hazard diamond label without text."),
    "cloth": ("svcla", "A neatly folded stack of coarse olive brown cloth."),
    "metal_cogs": ("svcoa", "Two steel gear wheels, a large one standing upright with a round hole in its middle and a small brass one lying in front of it, oily."),
    "clean_water": ("svcwa", "A clear blue plastic water bottle full of clean water, blue screw cap, plain blue and white label without text.", {"look": False}),
    "dirty_water": ("svdwa", "A used plastic bottle half full of murky brown water, grey screw cap, torn pale label without text."),
    "electronic_scrap": ("sveca", "A broken piece of green circuit board with black chips, orange capacitors, a blue capacitor, gold traces and torn off wires."),
    "fiber_scrap": ("svfba", "A small tangled bundle of brown plant fibres tied in the middle with a twist."),
    "canned_food": ("svfda", "A steel food can with a red and white paper label without text, a pull ring on its lid, a small dent."),
    "broken_glass": ("svgla", "A small pile of broken thick pale blue green glass shards with sharp edges.", {"strength": 0.4}),
    "cooked_meat": ("svkma", "A thick grilled steak with a bone, dark brown seared crust with grill marks, juicy.", {"look": False}),
    "raw_meat": ("svrma", "A thick raw red meat steak with white fat marbling and a bone, bloody.", {"look": False}),
    "medkit": ("svmka", "A white hard plastic first aid case with a black carrying handle on top, two grey clasps and a plain green cross printed on the front and on the lid, scuffed."),
    "metal_tubing": ("svmta", "Four short cut lengths of bare steel pipe lying in a small pile."),
    "plastic_scrap": ("svpta", "A small heap of broken plastic pieces, cream coloured shell fragments, one blue and one red piece, cracked edges."),
    "scrap_metal": ("svsca", "A small heap of scrap metal: a bent rusty steel plate, a short rusty pipe, a torn grey sheet and a big bolt."),
    "switch_part": ("svspa", "A small grey steel electrical switch box with a red lever on its front, two cable terminals on top, one red and one black, a thin base plate."),
    "wood_planks": ("svwda", "A neat small stack of four clean sawn pale brown wooden planks."),
    "wiring": ("svwra", "A coil of red and blue insulated electrical wire, its copper ends sticking out.", {"faces": 4000}),
    "backpack": (None, "A worn olive green canvas military rucksack, full, a flap closed with two buckled straps, a side pocket, padded shoulder straps, patched and dusty, standing upright."),
    "protein_bar": (None, "One rectangular protein bar in a plain silver and brown foil wrapper without text, one end torn open showing the brown oat bar, lying flat.", {"look": False}),
    "apple": (None, "One single whole ripe red apple with a little yellow green at the top and a short brown stem, slightly bruised skin, standing upright.", {"look": False}),
    "banana": (None, "One single whole ripe yellow banana, curved, with a brown stem end and a few brown spots, lying flat on its side.", {"look": False}),
    # three made up brands of crisps, small / medium / large; props_scans chips() writes the names on their blank bands
    "chips_small": (None, "One small sealed puffed up foil snack bag standing upright, seen straight from the front, bright orange with purple crimped top and bottom edges, a big plain blank purple band across its middle, a picture of round orange cheese puffs below the band. No text, no letters, no logo anywhere.", {"look": False}),
    "chips_medium": (None, "One sealed puffed up foil snack bag standing upright, seen straight from the front, glossy black with crimped top and bottom edges, a big plain blank red band across its middle, a picture of triangular tortilla chips and red chili peppers below the band. No text, no letters, no logo anywhere.", {"look": False}),
    "chips_large": (None, "One big full family size sealed puffed up foil potato chip bag standing upright, seen straight from the front, dark green with crimped top and bottom edges, a big plain blank cream coloured panel across its upper middle, a picture of a heap of golden ridged potato chips below the panel. No text, no letters, no logo anywhere.", {"look": False}),
    # three made up candy bars, small / medium / large; props_scans candy() writes the names on them
    "candy_small": (None, "One small short chocolate candy bar in a shiny pale blue and white foil wrapper, its middle a big plain blank white panel. The wrapper is sealed with flat crimped ends left and right, lying horizontally, seen straight from the front, filling the width. No text, no letters, no logo anywhere.", {"look": False}),
    "candy_medium": (None, "One chocolate caramel candy bar in a shiny bright red foil wrapper with thin gold stripes along its top and bottom edges, its middle a big plain blank red area. The wrapper is sealed with flat crimped ends left and right, lying horizontally, seen straight from the front, filling the width. No text, no letters, no logo anywhere.", {"look": False}),
    "candy_large": (None, "One big thick king size chocolate peanut candy bar in a shiny dark brown foil wrapper with a big plain blank bright yellow panel across its middle. The wrapper is sealed with flat crimped ends left and right, lying horizontally, seen straight from the front, filling the width. No text, no letters, no logo anywhere.", {"look": False}),
    "meat_stew": (None, "A dented steel camping bowl full of thick brown meat stew with chunks of meat and vegetables, a steel spoon resting in it."),
    "glass_bottle": (None, "One empty clear pale green glass bottle standing upright, round body, long neck, no cap, no label, dusty and smudged, a small chip on its lip."),
    # the seated marine's pistol, drawn whole: props_scans broken_pistol cuts it into three pieces
    "broken_pistol": (None, "One worn black semi-automatic military handgun alone, lying flat on its side, nothing else beside it, scratched black steel, soot and scorch marks on the slide, a chipped grip.", {"seed": 2}),
    # the player's pistol: the marine's broken one put back together by hand (its outlines: option "edges"); unused now:
    # tools/make/make_pistol.py draws the held sprites and the pickup from pictures of its own
    "repaired_pistol": (None, "One home made repaired black semi-automatic handgun lying on its side, crudely fixed by hand: rough carved pale wooden grip panels held on with screws,"
                        " a wooden block lashed under the barrel, the slide bound back together with twisted steel wire and a hose clamp, strips of black tape, scratched black steel,"
                        " nothing else beside it.", {"edges": "broken_pistol", "strength": 0.55, "seed": 3}),
    # the player's first shotgun (its held sprites; make_shotgun.py builds a side-by-side of its own now): a sawed-off over-under. jane_shotgun is
    # Jane's gun picture (references/npc/jane/concept/gun_3.png, padded square), only its outlines are used (a picture only)
    "jane_shotgun": (None, "", {"ref": True}),
    "sawed_off": (None, "One home made sawed-off over-under double barrel shotgun lying on its side, muzzle to the left, two short stacked black steel barrels"
                  " crudely cut down, a dark worn wooden fore-end and pistol grip, a cracked receiver repaired by hand: bound with twisted steel wire and a"
                  " steel hose clamp, strips of black tape on the grip, scratched blued steel, nothing else beside it.",
                  {"edges": "jane_shotgun", "strength": 0.55, "seed": 1}),
    "specimen_jar": (None, "One sealed cylindrical glass specimen jar standing upright, a heavy steel screw lid with a clamp, filled with murky yellow green preservative fluid, a dark grey twisted lump of organic tissue floating inside, a faded torn paper label, thick dust and grime on the glass."),
    "plastic_bottle": (None, "One empty clear plastic drinks bottle standing upright, slightly crumpled, white screw cap, no label, scuffed and dusty."),
    # BASEMENT01's parking garage
    # the garage's parked cars. The image model draws real
    # cars from words alone, so each follows a body shape of our own (CAR_SHAPES) and is called a made up car for a video game;
    # seeds picked for no badge or emblem anywhere. Every car is modelled white (the paints are repainted from it,
    # props_scans car_frames): a car first drawn in another colour (_ref, not modelled) is drawn again in white over its
    # own outlines (option "edges": an edge map of the _ref picture as the control), the same design
    "car_coupe": (None, "A generic unbranded made up modern 2020s two door sports coupe designed for a video game, smooth rounded body, one long door on each side and no rear doors, slim straight LED headlight strips, a plain smooth nose with a low wide black air intake, a thin LED light bar across the tail, five spoke silver alloy wheels, glossy pearl white paint, dark tinted windows, plain bare bonnet." + CAR_LOOK,
             {"faces": 6000, "look": None, "shape": "coupe", "strength": 0.8, "seed": 43}),
    "car_sport_ref": (None, "A generic unbranded made up modern 2020s compact four door saloon car designed for a video game, a sharply creased bonnet, narrow angular LED headlights, one wide low black mesh grille shaped like a flat rectangle with cut corners, black five spoke wheels, matte graphite grey paint, dark tinted windows, plain bare bonnet." + CAR_LOOK,
             {"faces": 6000, "look": None, "shape": "sport", "strength": 0.8, "ref": True, "seed": 43}),
    "car_sport": (None, "A generic unbranded made up modern 2020s compact four door saloon car designed for a video game, a sharply creased bonnet, narrow angular LED headlights, one wide low black mesh grille shaped like a flat rectangle with cut corners, black five spoke wheels, glossy pure white paint, dark tinted windows, plain bare bonnet." + CAR_LOOK,
             {"faces": 6000, "look": None, "strength": 0.7, "edges": "car_sport_ref", "seed": 43}),
    "car_luxury_ref": (None, "A generic unbranded made up modern 2020s long four door executive saloon car designed for a video game, a sleek smooth gently curved body, flush door handles, a wide low grille of thin horizontal silver bars, slim LED headlights joined by a thin light strip across the nose, a thin silver trim line around the side windows, large multi spoke silver wheels, glossy deep black metallic paint, dark tinted windows, plain bare bonnet, no bonnet ornament, no spoiler." + CAR_LOOK,
             {"faces": 6000, "look": None, "shape": "long", "strength": 0.8, "ref": True, "seed": 51}),
    "car_luxury": (None, "A generic unbranded made up modern 2020s long four door executive saloon car designed for a video game, a sleek smooth gently curved body, flush door handles, a wide low grille of thin horizontal silver bars, slim LED headlights joined by a thin light strip across the nose, a thin silver trim line around the side windows, large multi spoke silver wheels, glossy pure white paint, dark tinted windows, plain bare bonnet, no bonnet ornament, no spoiler." + CAR_LOOK,
             {"faces": 6000, "look": None, "strength": 0.7, "edges": "car_luxury_ref", "seed": 51}),
    "pay_station": (None, "A freestanding parking garage pay machine: a tall grey steel cabinet on a plinth with a slanted front panel, a small dark screen, a coin slot, a card slot, a few square buttons, a small receipt slot, a yellow top cap, no text, scratched and dusty.", {"faces": 4000}),
    # OFFICE; the desk, cubicle panel and whiteboard are props_exact's
    "filing_cabinet": (None, "A low white powder coated steel office drawer pedestal, three closed drawers with slim recessed handles, a small lock at the top right, flat top, light scuffs.", {"faces": 2500, "seed": 2}),
    "task_chair": (None, "A modern black office swivel chair with a curved black mesh backrest, slim black armrests, a thin black seat cushion, a steel column and a five armed black base on castor wheels.", {"faces": 4500, "seed": 2}),
    "photocopier": (None, "A large floor standing office photocopier printer, light grey and white plastic body, dark control panel with a small black screen, a closed scanner lid on top, a paper output slot in the middle, three paper trays below, no logos, no text, dusty.", {"faces": 4000, "seed": 2}),
    "water_cooler": (None, "A full length view of a tall freestanding white office water cooler standing on the floor, its whole tall slim white cabinet visible down to its four small feet, two small taps red and blue over a drip tray near the top of the cabinet, a small half full clear blue water bottle upside down on top, no text.", {"faces": 3000, "seed": 3}),
    "bookshelf": (None, "A tall pale oak office bookshelf with white side panels, five open shelves filled with grey, blue and white ring binders, books, folders and two cardboard archive boxes, no text.", {"faces": 4500, "seed": 2}),
    # ATRIUM's science stations. LAB: clean modern equipment, a little dusty
    "microscope": (None, "One modern white and black binocular laboratory microscope standing upright on its heavy base, two black eyepieces, a revolving nosepiece with steel lenses, a square black specimen stage, a focus knob on its side.", {"look": False, "seed": 1}),
    "centrifuge": (None, "One small white benchtop laboratory centrifuge, a rounded square white body with a round closed domed lid on top, a sloping front panel with a small dark display and two buttons, no text.", {"look": False, "seed": 1}),
    "server_rack": (None, "One tall narrow black steel server rack cabinet, its front filled with stacked black rack servers with many small green and blue indicator lights, a perforated steel frame, bundles of cables, no text, no logos.", {"faces": 3500, "look": False, "seed": 1}),
    "lab_console": (None, "One freestanding white scientific control console desk, a wide sloping control panel full of small buttons, dials and switches, two dark flat monitor screens standing above it on its back edge, a solid white cabinet base with side panels, no text, no logos.", {"faces": 5000, "look": False, "seed": 1}),
    "fume_hood": (None, "One tall white laboratory fume hood cabinet, the upper half an enclosed work chamber behind a half raised glass sash window with a few glass flasks standing inside, the lower half a white cupboard with two closed doors, small taps on the frame, no text.", {"faces": 4500, "look": False, "seed": 1}),
    "gas_cylinders": (None, "Three tall steel gas cylinders of different colours, one dark green, one grey, one dark red, standing side by side chained upright in a low steel frame rack, brass valves and pressure gauges on top, no text.", {"faces": 4500, "seed": 1}),
    "analyzer": (None, "One large floor standing scientific analysis machine, a mass spectrometer: a white and dark grey cabinet with rounded corners, a stainless steel cylindrical vacuum chamber with bolted flanges and thin steel pipes mounted on its top, a small dark screen on its front, no text, no logos.", {"faces": 5500, "look": False, "seed": 1}),
    "chem_cabinet": (None, "One tall white steel laboratory cabinet with two glass doors, its shelves full of brown and clear glass chemical bottles, flasks and small white plastic jars, no readable text.", {"faces": 4500, "look": False, "seed": 1}),
    "exam_table": (None, "One medical examination table on a stainless steel pedestal, a flat dark grey padded mattress top with the head end slightly raised, thin steel side rails, two loose leather restraint straps, a little dried blood on the padding.", {"faces": 4000, "seed": 1}),
    "robot_arm": (None, "One large industrial robot arm mounted on a round heavy black base, white painted curved arm segments with dark grey joints, bent in an arch, a steel gripper hand hanging down at its end, black cables along the arm, no text, no logos.", {"faces": 5500, "look": False, "seed": 1}),
    "scanner": (None, "One big white medical ring scanner machine seen from its front, a thick upright white doughnut shaped ring with a round opening through its middle, a thin glowing blue light line round the opening, standing on a solid white base, a narrow padded patient bed on a pedestal reaching out of the opening toward the front, no text, no logos.", {"faces": 5500, "look": False, "seed": 1}),
    "specimen": (None, "One strange alien larva specimen hanging upright, a pale grey green segmented grub like body curled at its tail, eight thin folded spider legs held against its belly, long trailing tendrils, a blunt eyeless head with a ring of small teeth, wet translucent wrinkled skin, an original monster design.", {"faces": 4000, "look": False, "seed": 3}),
    "cooked_protein_bar": (None, "A single toasted protein bar made from compressed grains and seeds, browned lightly on the surface, cut cleanly across both ends, no wrapper, no plate, no text, small compact rectangular bar, realistic food prop for a survival video game.", {"faces": 1800, "look": False}),
    # the sun lamp (actors/props/sunlamp.zs): flat smooth metal, a glowing rim ring round the hood and round windows in the base
    "sun_lamp": (None, "One tall freestanding sun lamp machine as tall as a man, made of flat smooth polished plain silver metal with clean"
                 " even surfaces: a wide smooth conical metal hood with a thin mast on top, one thin continuous glowing warm orange light ring"
                 " running round the hood's lower rim, a narrow plain steel neck, a smooth round plain silver metal sphere base with a few"
                 " round glowing warm orange circular windows set in it, standing on four short plain steel legs, no studs, no rivets, no bolts,"
                 " no bulbs, no spikes, no panels, no texture, nothing on the floor around it, no cable, no text.", {"faces": 5000, "look": False,
                 "seed": 4}),
    "wood_scrap": ("svwsa", "A small heap of broken splintered pale wood pieces with jagged ends and a bent nail."),
}
CARD = (" Photograph of the single plant alone, seen straight from the side at ground level, whole plant in frame, plain flat mid grey"
        " studio background, soft even light, no shadows, sharp focus, realistic, highly detailed.")
PLAIN = (" Photograph of the single object alone, seen from slightly above, whole object in frame, plain flat mid grey studio background,"
         " soft even light, no strong shadows, sharp focus, realistic, highly detailed.")


def where(kind, name):
    folder = os.path.join(DIR, kind)
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, name)


def old_triangles(mesh):
    """The old model's triangles: model space, x right, y up, z front."""
    v, f = [], []
    for line in open(mesh_path(mesh)):
        a = line.split()
        if a and a[0] == "v":
            v.append([float(x) for x in a[1:4]])
        elif a and a[0] == "f":
            f.append([int(c.split("/")[0]) - 1 for c in a[1:4]])
    return np.array(v)[np.array(f)]


def depth_picture(tris, size=1024, fill=0.80, yaw=YAW):
    """Near = white, far = dark, nothing = black; the stretch the engine draws models with included."""
    t = tris * (1, 1.2, 1)
    a, b = math.radians(yaw), math.radians(PITCH)
    turn = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]]) @ np.array(
        [[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    t = t @ turn.T
    lo, hi = t.reshape(-1, 3).min(0), t.reshape(-1, 3).max(0)
    k = size * fill / max(hi[0] - lo[0], hi[1] - lo[1])
    t = (t - (lo + hi) / 2) * k
    z = np.full((size, size), -1e9)
    area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
    for tri, n in zip(t, area):
        m = int(n * 3) + 8
        u = np.random.default_rng(1).random((m, 2))
        u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
        p = tri[0] + u[:, :1] * (tri[1] - tri[0]) + u[:, 1:] * (tri[2] - tri[0])
        x, y = (p[:, 0] + size / 2).astype(int), (size / 2 - p[:, 1]).astype(int)
        np.maximum.at(z, (np.clip(y, 0, size - 1), np.clip(x, 0, size - 1)), p[:, 2])
    from scipy import ndimage
    z = ndimage.grey_closing(z, 3)
    solid = z > -1e8
    d = (z - z[solid].min()) / max(np.ptp(z[solid]), 1e-6)
    return np.where(solid, 70 + 185 * d, 0)


def edge_guide(name, source):
    """The outlines of another prop's concept picture (white on black): the control that redraws the same design.
    """
    from scipy import ndimage
    a = np.array(read_png(where("concept", source + ".png"))[2], float)[..., :3]
    lum = ndimage.gaussian_filter(a @ (0.3, 0.59, 0.11), 1.2)
    mag = np.hypot(ndimage.sobel(lum, 0), ndimage.sobel(lum, 1))
    edge = ndimage.binary_opening(mag > np.percentile(mag, 88), np.ones((2, 2)))
    for x0, y0, x1, y1 in options(name).get("blank", ()):              # parts of the picture left out (fractions of it)
        h, w = edge.shape
        edge[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = False
    path = where("guide", name + ".png")
    write_png(path, [[(255,) * 3 if v else (0,) * 3 for v in row] for row in edge])
    return path


def shape_guide(name, shape):
    path = where("guide", name + ".png")
    g = depth_picture(car_triangles(CAR_SHAPES[shape]), yaw=YAW)
    write_png(path, [[(int(v),) * 3 for v in row] for row in g])
    return path


def guide(name):
    path = where("guide", name + ".png")
    if not os.path.exists(path):
        g = depth_picture(old_triangles(PROPS[name][0]), yaw=options(name).get("yaw", YAW))
        write_png(path, [[(int(v),) * 3 for v in row] for row in g])
    return path


# body shapes for props with no old model to follow (option "shape"): a car's side profile, z (back -> front) and its height,
# for the body (belt line) and the glasshouse, and the half widths; drawn as a smooth height field, so the picture gets the
# proportions of our own design and not those of a car the image model has seen
CAR_SHAPES = {
    # a two door coupe: long low nose, fastback roof running down into a short tail
    "coupe": {"len": 80, "w": 32, "cab_w": 24,
              "body": ((-80, 22), (-74, 26), (-40, 27), (20, 25), (60, 21), (76, 17), (80, 12)),
              "cab": ((-62, 26), (-30, 33), (-8, 38), (6, 38), (34, 26))},
    # a compact sports saloon: short boot, upright cabin, short sharp nose
    "sport": {"len": 84, "w": 33, "cab_w": 26,
              "body": ((-84, 26), (-78, 31), (-50, 31), (30, 29), (66, 26), (80, 22), (84, 16)),
              "cab": ((-52, 31), (-34, 40), (-24, 43), (14, 43), (40, 30))},
    # a long saloon: long bonnet, long flat roof, long boot
    "long": {"len": 92, "w": 34, "cab_w": 27,
             "body": ((-92, 27), (-86, 32), (-60, 32), (30, 31), (72, 28), (88, 24), (92, 18)),
             "cab": ((-58, 32), (-40, 41), (-26, 44), (16, 44), (36, 31))},
}


def car_triangles(s, step=2.0):
    """The car shape as a height field over its footprint (x right, y up, z front), rounded across."""
    def prof(pts, z):
        zs, hs = zip(*pts)
        return np.interp(z, zs, hs, left=0, right=0)
    xs = np.arange(-s["w"] - 6, s["w"] + 6 + step, step)
    zs = np.arange(-s["len"] - 6, s["len"] + 6 + step, step)
    X, Z = np.meshgrid(xs, zs)
    def round_off(half):
        r = np.clip(1 - (np.abs(X) / half) ** 6, 0, 1)
        return np.sqrt(r)
    body = prof(s["body"], Z) * round_off(s["w"])
    zc = np.array([p[0] for p in s["cab"]])
    cab = np.where((Z > zc.min()) & (Z < zc.max()), prof(s["cab"], Z), 0) * round_off(s["cab_w"])
    H = np.maximum(body, cab)
    P = np.stack([X, H, Z], -1)
    t = []
    for i in range(len(zs) - 1):
        for j in range(len(xs) - 1):
            a, b_, c, d = P[i, j], P[i, j + 1], P[i + 1, j], P[i + 1, j + 1]
            if max(a[1], b_[1], c[1], d[1]) > 0.5:          # the car only, not the ground round it
                t += [(a, b_, d), (a, d, c)]
    return np.array(t)


def options(name):
    p = PROPS[name]
    return p[2] if len(p) > 2 else {}


def concept(name, seed=1):
    o = options(name)
    g = (guide(name) if PROPS[name][0] else shape_guide(name, o["shape"]) if o.get("shape") else
         edge_guide(name, o["edges"]) if o.get("edges") else None)
    text = PROPS[name][1] + ("" if "look" in o and o["look"] is None else CARD if o.get("card") and o.get("look") is not False else PLAIN if o.get("look") is False else LOOK)
    data = comfy.picture(text, seed=o.get("seed", seed), control=g, strength=o.get("strength", 0.7), end=0.8)
    open(where("concept", name + ".png"), "wb").write(data)


def model(name):
    path = where("concept", name + ".png")
    cut = where("cut", name + ".png")
    open(cut, "wb").write(comfy.cutout(path))
    if options(name).get("card"):
        return
    w, h, px = read_png(cut)
    a = np.array(px, np.uint8)
    ys, xs = np.nonzero(a[..., 3] > 128)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(float)
    rgb = a[..., :3] * (a[..., 3:] / 255)
    s = int(max(rgb.shape[:2]) * 1.1)
    sq = np.zeros((s, s, 3))
    y, x = (s - rgb.shape[0]) // 2, (s - rgb.shape[1]) // 2
    sq[y:y + rgb.shape[0], x:x + rgb.shape[1]] = rgb
    write_png(cut, sq.astype(int).tolist())
    parts = comfy.model(cut, name, options(name).get("faces", 3000))
    for data, end in zip(parts, ("_dense.glb", "_light.glb", "_colour.png", "_metal.png", "_rough.png")):
        open(where("models", name + end), "wb").write(data)


if __name__ == "__main__":
    args = sys.argv[1:]
    seed = 1
    if "--seed" in args:
        i = args.index("--seed")
        seed = int(args[i + 1])
        del args[i:i + 2]
    what, names = args[0], args[1:]
    names = [n for a in names for n in PROPS if n == a or a.endswith("*") and n.startswith(a[:-1])] if names else None
    if what == "guide":
        for n in [n for n in names or PROPS if PROPS[n][0]]:
            guide(n)
    for step, work, done in (("concept", lambda n: concept(n, seed), "concept/%s.png"), ("model", model, "models/%s_rough.png")):
        todo = [n for n in names or PROPS if names or not os.path.exists(os.path.join(DIR, done % n)) and not (step == "model" and options(n).get("ref")) and not (step == "model" and options(n).get("card") and os.path.exists(where("cut", n + ".png")))] if what in (step, "all") else []
        if todo:
            comfy.free()
        for n in todo:
            t = time.time()
            work(n)
            print(step, n, round(time.time() - t), "s", flush=True)
