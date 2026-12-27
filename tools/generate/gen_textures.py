"""Draws the wall / floor textures and the flat surfaces of the modular props anew in the local ComfyUI (Z-Image Turbo).

  python tools/generate/gen_textures.py texture [names]   references/textures/gen/<name>.png, then the game's texture from it
  python tools/generate/gen_textures.py build [names]     only the last step: textures/<object>/<name>.png + TEXTURES.txt
  python tools/generate/gen_textures.py surface [names]   references/textures/surface/<name>.png (tools/make/make_props.py uses them)
Without names: what is missing (texture, surface) or everything (build). --seed N. numpy + scipy; references/ is git-ignored.

A texture whose layout matters (panels, tiles, road lines) is drawn over a plan: the texture the game had before, tiled
and enlarged (kept in references/textures/plan/). The picture covers more than one repeat, and the surplus is blended
back over the start, so it joins up with itself. Textures have SCALE texels per map unit (0.4 units each, about the
marines' pixel size); TEXTURES.txt tells the engine.
"""
import os
import shutil
import sys
import time

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
import comfy  # noqa: E402
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import ROOT, sprite_path, texture_path, texture_files  # noqa: E402

DIR = os.path.join(ROOT, "references", "textures")
SCALE = 2.5
FLAT = (" Seamless texture photograph, seen perfectly straight on, flat, fills the whole frame edge to edge, even soft light,"
        " no shadows, no perspective, no objects, sharp, realistic, highly detailed, muted natural colours.")
OLD = " Old, grimy, scuffed and worn."
GRIM = " Abandoned for many decades, decayed, filthy, dark and gloomy, no text, no signs."

# name: ((width, height) in map units, what it is[, options])
#   plan: draw over the texture of the same name the game had, denoise = how freely (1 = not at all bound)
#   bright, level: finishing (gain; how far large light / dark patches are evened out 0..1); life: colourfulness; scale: texels per unit
TEXTURES = {
    "SVLOBBY": ((128, 128), "A wall of smooth warm grey cast concrete, square formwork panels with deep dark joints between them and small round dark tie holes near each panel's corners, faint stains." + OLD, {"plan": 0.62, "bright": 1.12}),
    "SVCONP1": ((128, 64), "A wall of light grey beige cast concrete panels with thin joints and small tie holes, pitted, water stains." + OLD, {"plan": 0.65}),
    "SVCONP2": ((256, 64), "A wall of olive grey cast concrete panels with thin joints and small tie holes, pitted, water stains." + OLD, {"plan": 0.65}),
    "SVCONP3": ((64, 64), "Grey cast concrete wall with two vertical joints, pitted, water stains." + OLD, {"plan": 0.65}),
    "SVCONC1": ((128, 64), "A wall of light grey beige cast concrete panels with a small dark window with a cracked pane and a concrete sill, water stains." + OLD, {"plan": 0.55}),
    "SVCONC2": ((256, 64), "A wall of olive grey cast concrete panels with two small dark windows, one broken, concrete sills, water stains." + OLD, {"plan": 0.55}),
    "SVCONC3": ((64, 64), "A grey cast concrete wall with two tall narrow dark windows with concrete sills, water stains." + OLD, {"plan": 0.55}),
    "SVTILEW": ((64, 128), "A washroom wall of glazed cream ceramic tiles with dark grout and one band of blue tiles, limescale, stains, a few cracked tiles.", {"plan": 0.55}),
    "SVTILEF": ((64, 64), "A floor of small square ceramic tiles in a checkerboard of off white and grey, dark dirty grout, worn, a few cracked.", {"plan": 0.55}),
    "SVCARPET": ((512, 512), "A floor of rectangular grey carpet planks laid in staggered rows, short loop pile with fine lines, each plank a different shade of grey, worn, a little dusty.", {"plan": 0.55, "scale": 2}),
    "SVDESERT": ((512, 512), "The bare dry ground of a desert canyon seen from straight above: an even network of many small shallow cracks all over pale tan brown clay, thin drifts of sand, gravel and small stones spread evenly.", {"level": 0.85, "life": 0.85, "seed": 3}),
    "SVROAD": ((144, 64), "An old asphalt road seen from straight above, a worn yellow line at the edge and white painted lines, cracks, tar patches, sand.", {"plan": 0.5}),
    "SVASPH": ((64, 64), "Old dark grey asphalt seen from straight above, fine gravel grain, thin cracks.", {"level": 0.8}),
    "SVPARK": ((96, 384), "An old asphalt car park seen from straight above with worn white painted stall lines, cracks, oil stains.", {"plan": 0.5}),
    "SVPAVE": ((64, 64), "Four square grey beige concrete paving slabs seen from straight above, dark joints with sand, a thin crack, chipped edges.", {"plan": 0.6}),
    "SVSTACK": ((128, 128), "The wall of an industrial smoke stack, weathered brown grey concrete with a steel band, long dark soot and rust streaks running down.", {"plan": 0.6}),
    "SVSOOT": ((64, 64), "Thick black soot on a concrete flue wall.", {"level": 0.7}),
    "SVDUCT": ((64, 64), "Galvanised sheet steel ventilation duct wall, riveted overlapping panels with straight seams, dust and scratches.", {"plan": 0.6}),
    "SVDUCTF": ((64, 64), "The floor of a galvanised sheet steel ventilation duct seen from straight above, four square riveted panels with straight seams, dust, scuff marks.", {"plan": 0.5}),
    "SVELCAR": ((64, 112), "The inside wall of a lift car, vertical brushed stainless steel panels, one horizontal steel handrail, a black rubber kick plate at the bottom, scratches.", {"plan": 0.5}),
    "SVELFLR": ((64, 64), "Black studded rubber floor, rows of small square studs, worn, dirty.", {"plan": 0.55}),
    "SVELCEI": ((64, 64), "A lift ceiling of four square softly glowing white light panels in a grey aluminium frame, a little dust.", {"plan": 0.45}),
    # in place of the Freedoom textures our maps had
    "SVCEILA": ((64, 64), "Plain off white mineral fibre acoustic board, fine pinholes and short worm marks, a faint yellow water stain, one uniform surface without seams.", {"level": 0.7, "grid": 64}),
    "SVCEILB": ((128, 128), "A dark grey bare concrete ceiling with formwork board marks, stains and hairline cracks." + OLD, {"level": 0.7}),
    "SVCEILC": ((128, 128), "The rough grey concrete lining of a road tunnel, soot stains, damp, hairline cracks." + OLD, {"level": 0.7}),
    "SVFLOOR1": ((128, 128), "Worn grey green linoleum floor, scuff marks, dull scratches, dirt.", {"level": 0.8}),
    "SVFLOOR2": ((128, 128), "Polished grey terrazzo floor with fine stone chips, scuffed, dirty.", {"level": 0.8}),
    "SVFLOOR3": ((128, 128), "Bare grey industrial concrete floor, oil stains, scratches, dust, hairline cracks.", {"level": 0.75}),
    "SVTRIM": ((64, 128), "A plain dark grey painted steel sheet, scratched, chipped paint, a little rust.", {"level": 0.85}),
    "SVPLATE": ((128, 128), "A wall of big dark grey riveted steel plates with straight seams, chipped paint, rust runs." + OLD, {"level": 0.6, "grid": 64}),
    "SVSTEP": ((64, 16), "The front edge of a step of dark grey painted wood with a scuffed steel edge strip along the top.", {"level": 0.6}),
    "SVGRAVEL": ((128, 128), "A flat industrial roof covered in grey gravel seen from straight above.", {"level": 0.8}),
    "SVDOOR1": ((64, 72), "The front of one closed industrial grey painted steel sliding door leaf, two big recessed panels, riveted frame, a small handle plate, scratched paint, rust at the bottom.", {"level": 0.4}),
    "SVDOOR2": ((64, 72), "The front of one closed industrial steel sliding door leaf painted faded red, two big recessed panels, riveted frame, a yellow and black warning stripe along the bottom, scratched paint, rust.", {"level": 0.4}),
    "SVSLIME": ((128, 128), "Murky toxic yellow green liquid seen from straight above, an even covering of small bubbles, patches of foam and oily film everywhere alike, no pattern, no vortex.", {"level": 0.85}),
    "SVROCKF": ((256, 256), "Bare weathered brown desert sandstone rock ground seen from straight above, many small cracks, sand in the hollows.", {"level": 0.85, "life": 0.42, "bright": 0.9}),
    "SVROCKW": ((1024, 512), "A wide cliff face of weathered brown desert sandstone, fine horizontal layered strata, irregular vertical cracks, rough broken rock.", {"level": 0.85, "life": 1.0, "bright": 0.95, "scale": 2, "seed": 2}),
    # more cliff faces for CANYON (build_canyon.py run_cliffs mixes them): coloured like SVROCKW, their ends are SVROCKW's ("ends")
    "SVROCKW2": ((1024, 512), "A wide cliff face of weathered brown desert sandstone, thick horizontal layered strata, rounded wind eroded hollows and small shallow caves, rough rock.", {"level": 0.85, "bright": 0.95, "scale": 2, "seed": 12, "ends": "SVROCKW"}),
    "SVROCKW3": ((1024, 512), "A wide cliff face of weathered brown desert sandstone broken into big angular blocks by deep vertical and diagonal cracks, small ledges of rubble, rough broken rock.", {"level": 0.85, "bright": 0.95, "scale": 2, "seed": 13, "ends": "SVROCKW"}),
    "SVROCKW4": ((1024, 512), "A wide cliff face of weathered brown desert sandstone with long dark desert varnish streaks running down it, fine horizontal layered strata, rough rock.", {"level": 0.85, "bright": 0.95, "scale": 2, "seed": 14, "ends": "SVROCKW"}),
    "SVROCKW5": ((1024, 512), "A wide cliff face of weathered brown desert sandstone with jutting ledges of harder rock layers and crumbling softer bands between them, scattered pits, rough rock.", {"level": 0.85, "bright": 0.95, "scale": 2, "seed": 15, "ends": "SVROCKW"}),
    # BASEMENT01's parking garage
    "SVPKWHT": ((128, 128), "A wall of smooth painted concrete, off white paint, faint horizontal formwork board lines, scuffs and grey dirt near the bottom, a few chips." + OLD, {"level": 0.75}),
    "SVPKORA": ((64, 128), "A wall of smooth concrete painted bright safety orange, even colour, scuffs, chips showing grey concrete, dirt near the bottom.", {"level": 0.8}),
    # the garage floors: one plain concrete base (also the landing and the exit ramp), the others are it with paint on
    # ("over": built from the base's finished texture by paint_over, no picture of their own). All repeat every 192 units,
    # world-aligned, so the concrete runs on across every edge between them and only the paint changes.
    "SVPKBASE": ((192, 192), "A smooth, clean, evenly sealed light grey concrete floor seen from straight above, one even colour all over, very fine uniform grain, no stains, no tyre marks, no cracks, no patches, no painted lines, no markings, no text.", {"level": 1.0, "seed": 31, "despeck": 18, "calm": 0.45, "tone": 158}),
    "SVPKFLR": ((192, 192), None, {"over": "SVPKBASE", "mark": "dashes"}),       # the drive aisle: a dashed white centre line on y = 96, gaps where the crosswalk meets it
    "SVPKSTL": ((192, 192), None, {"over": "SVPKBASE", "mark": "bays"}),         # stall rows: a bay line every 96 units, on x = 0 and 96
    "SVPKXWK": ((192, 192), None, {"over": "SVPKBASE", "mark": "zebra"}),        # crosswalk: 16-unit white stripes every 32, bare at its edges
    "SVPKWLK": ((192, 192), None, {"over": "SVPKBASE", "mark": "orange"}),       # the walkway, painted orange all over
    "SVPKLIN": ((192, 192), None, {"over": "SVPKBASE", "mark": "white"}),        # white all over: the ramp tunnel's centre-line dashes
    "SVPKGLS": ((64, 48), "A pane of plain window glass seen straight on, smooth pale blue grey, a film of dust, faint smudges and finger marks, soft diagonal reflections, no frame, no cracks.", {"level": 0.9, "seed": 7}),
    "SVPKGLC": ((64, 48), "A pane of window glass seen straight on, smooth pale blue grey and dusty, a bullet hole in it with a white spiderweb of long thin cracks running out from it across the whole pane, no frame.", {"level": 0.9, "seed": 8}),
    # six pictures of one smooth dark concrete (seeds picked from 41-58: the others drew a joint or slab edge across), each made seamless, levelled to one colour and laid 3 x 2 (128 units each), cross-faded
    # along noise-warped borders (tiled()): it repeats only every 384 x 256 units
    "SVPKCEI": ((384, 256), "A smooth dark grey poured concrete ceiling slab seen from straight below, evenly cast, one even dark charcoal grey colour all over, very fine uniform grain, a few faint tiny air pockets, clean and new, no stains, no cracks, no formwork lines, no joints, no markings, no text, no lights, no pipes.",
                {"tiles": (3, 2), "seeds": (41, 45, 47, 51, 55, 57), "despeck": 16, "calm": 0.85, "tone": 78, "level": 0.6, "blend": 20, "contrast": 6}),
    # OFFICE. Walls are 160 high = the room; "skirting": a painted board along the bottom
    "SVOFWAL": ((128, 160), "A wall of smooth plaster painted plain matt white, one even colour, very faint roller texture, a few light scuffs, no joints, no skirting board, no floor.", {"level": 0.95, "calm": 0.8, "tone": 205, "seed": 21, "skirting": (200, 202, 204)}),
    "SVOFBLU": ((128, 160), "A wall of smooth plaster painted plain matt dusty grey blue, one even colour, very faint roller texture, a few light scuffs, no joints, no skirting board, no floor.", {"level": 0.95, "calm": 0.8, "tone": 112, "seed": 22, "skirting": (200, 202, 204)}),
    "SVOFCEI": ((128, 128), "White mineral fibre ceiling board seen from straight below, one even off white colour, very fine tiny pinholes, clean, no joints, no grid, no lamps.", {"level": 1.0, "calm": 0.8, "tone": 200, "seed": 23, "grid": 64}),
    "SVOFCAR": ((192, 192), "Modern dark slate grey office carpet seen from straight above, short dense loop pile, a subtle woven pattern of thin broken paler grey lines all running the same way, evenly covering everything, clean.", {"level": 1.0, "seed": 24, "tone": 78}),
    # glass walls: the pane is see-through (alpha), the white frame opaque ("pane": frame left / right, top, bottom, alpha of the glass)
    "SVOFGLS": ((64, 128), "A pane of clean clear window glass seen straight on, smooth pale blue grey, soft faint diagonal reflections, no frame, no cracks.", {"level": 0.9, "seed": 25, "pane": (2, 4, 6, 0.2)}),
    "SVOFGLC": ((64, 128), "A tall pane of window glass seen straight on, smooth pale blue grey, two bullet holes in it, each with a white spiderweb of long thin cracks running out across the whole pane, no frame.", {"level": 0.9, "seed": 26, "pane": (2, 4, 6, 0.2)}),
    "SVOFGLT": ((64, 32), "A pane of clean clear window glass seen straight on, smooth pale blue grey, soft faint diagonal reflections, no frame, no cracks.", {"level": 0.9, "seed": 27, "pane": (2, 4, 3, 0.2)}),
    # ATRIUM (its galleries: smooth white bands). The storeys are 256 high and so is the wall
    "SVATWAL": ((128, 256), "A wall of large smooth satin white composite cladding, one even colour, extremely fine texture, no joints, no skirting board, no floor, no marks.", {"level": 1.0, "calm": 0.6, "tone": 206, "life": 0.3, "seed": 71, "grid": 128, "skirting": (120, 124, 130)}),
    "SVATFAS": ((128, 128), "Smooth seamless matt white mineral composite surface, one even colour, extremely fine texture, a few very faint scuffs, no joints, no marks.", {"level": 1.0, "calm": 0.6, "tone": 214, "seed": 72}),
    "SVATCEI": ((128, 128), "Smooth matt white painted metal ceiling panel seen from straight below, one even off white colour, extremely fine tiny perforations, clean, no joints, no lamps.", {"level": 1.0, "calm": 0.7, "tone": 188, "life": 0.4, "seed": 79, "grid": 64}),
    "SVATFLR": ((256, 256), "Polished pale grey terrazzo floor seen from straight above, tiny white, grey and black stone chips evenly scattered, smooth, clean, one even colour all over, no joints, no lines, no stains.", {"level": 1.0, "calm": 0.8, "tone": 160, "seed": 74, "grid": 128}),
    "SVATLAB": ((128, 128), "Smooth pale blue grey seamless laboratory vinyl floor seen from straight above, very fine tiny speckles, one even colour all over, no joints, no lines, clean.", {"level": 1.0, "calm": 0.7, "tone": 142, "seed": 75}),
    "SVATMET": ((64, 64), "Plain brushed stainless steel sheet, fine horizontal brushing, clean, one even colour, no marks.", {"level": 1.0, "calm": 0.8, "tone": 150, "seed": 76}),
    "SVATGLS": ((64, 64), "A pane of clean pale green tinted glass seen straight on, one even colour, soft very faint reflections, no frame, no cracks.", {"level": 1.0, "calm": 0.6, "tone": 176, "seed": 77}),
    "SVATCON": ((128, 128), "Smooth light grey cast concrete wall, one even colour, fine grain, a few tiny air holes, no joints, no cracks, clean.", {"level": 1.0, "calm": 0.8, "tone": 150, "seed": 78}),
    "SVPKSHT": ((128, 128), "A closed corrugated steel roller shutter door seen straight on, many narrow horizontal slats, grey galvanised steel, dents, rust streaks, dirt.", {"plan": 0.55}),
    # the rift (tools/build/build_rift.py THEMES): the facility abandoned for decades, darker, filthier, decayed (GRIM)
    "SVRFWAL1": ((128, 128), "A wall of painted concrete in an abandoned building, the dirty off white paint peeling off in big flakes showing dark grey concrete, black mould spreading up from the bottom, long brown water streaks running down, grime." + GRIM, {"level": 0.6, "tone": 88, "seed": 301}),
    "SVRFWAL2": ((128, 128), "A wall of rotten plaster in an abandoned office, grimy yellowed paint, large patches of black and green mould, brown water damage stains, plaster crumbled away in places showing the brick behind, cracks." + GRIM, {"level": 0.6, "tone": 84, "seed": 302}),
    "SVRFLAB": ((128, 128), "A wall of square laboratory cladding panels in an abandoned building, once white, now yellowed and filthy, dark dirty joints between the panels, rust stains from the screws, black mould, scratches." + GRIM, {"level": 0.6, "tone": 92, "seed": 303, "grid": 64}),
    "SVRFTILW": ((64, 128), "A wall of small square ceramic tiles in an abandoned washroom, once white, now yellow brown with grime, black mouldy grout, many tiles cracked and some fallen off showing grey mortar." + GRIM, {"level": 0.6, "tone": 90, "seed": 304}),
    "SVRFPLT": ((128, 128), "A wall of big riveted steel plates covered in thick flaking rust, orange brown and black, the old grey paint almost gone, streaks of dirt, corroded holes." + GRIM, {"level": 0.6, "tone": 70, "seed": 305, "grid": 64}),
    "SVRFCON": ((128, 128), "A wall of dark grey cast concrete panels in an abandoned building, deep dark joints, rusty tie holes, black soot and mould stains, long water streaks, cracks, crumbling edges." + GRIM, {"level": 0.6, "tone": 74, "seed": 306}),
    "SVRFFLR": ((192, 192), "The bare concrete floor of a building abandoned for decades seen from straight above, a thick layer of dust and dirt, dark stains, scattered grit and small debris, cracks, puddle marks." + GRIM, {"level": 0.6, "tone": 70, "seed": 307}),
    "SVRFCAR": ((192, 192), "Rotten old office carpet seen from straight above, short dense woven loop pile with fine fibres visible all over, faded dark blue grey, matted and flattened, large irregular brown water stains, patches of black mould, dust." + GRIM, {"level": 0.6, "tone": 62, "seed": 320}),
    "SVRFLAF": ((128, 128), "An old laboratory vinyl floor seen from straight above in a building abandoned for decades, once pale grey, now filthy brown grey, peeling and cracked, dark stains, chemical spill marks, thick dust." + GRIM, {"level": 0.6, "tone": 78, "seed": 309}),
    "SVRFTILF": ((64, 64), "A floor of small square ceramic tiles seen from straight above in an abandoned building, grey and off white, filthy black grout, many tiles cracked or broken, grime and dirt in the corners." + GRIM, {"level": 0.6, "tone": 76, "seed": 310}),
    "SVRFGRT": ((128, 128), "Rusty steel floor plate with a raised diamond tread pattern seen from straight above, heavy brown rust, black grime, scratches, a few corroded holes." + GRIM, {"level": 0.6, "tone": 64, "seed": 311}),
    "SVRFCEI1": ((128, 128), "Old mineral fibre ceiling tiles seen from straight below in a building abandoned for decades, square tiles in a thin rusty metal grid, sagging, brown water stain rings, speckles of black mould, every tile in place." + GRIM, {"level": 0.6, "tone": 72, "seed": 323, "grid": 64}),
    # the rift's laboratories and basement garage (build_rift.py THEMES)
    "SVRFLCE": ((128, 128), "An old laboratory suspended ceiling seen from straight below in a building abandoned for decades, square white metal ceiling panels in a rusty grid, one square fluorescent light panel with a cracked dusty diffuser among them, flat even light, no light beams, water stains, black mould spots, every panel in place." + GRIM, {"level": 0.6, "tone": 76, "seed": 371, "grid": 64}),
    "SVRFCLN": ((128, 128), "A wall of white enamelled steel cleanroom panels in an abandoned laboratory, once white, now grey and yellowed, rust bleeding from the joints and bolts, a faded yellow and black diagonal hazard stripe band along the bottom of the wall, black mould, scratches." + GRIM, {"level": 0.6, "tone": 84, "seed": 332, "grid": 64}),
    "SVRFPKW": ((128, 128), "A wall of an old underground parking garage abandoned for decades, grey concrete, the lower half painted safety orange, now faded, peeling and stained, black tyre scuffs, water streaks, mould, cracks." + GRIM, {"level": 0.6, "tone": 74, "seed": 333}),
    "SVRFPKC": ((64, 128), "A square concrete column of an old underground parking garage abandoned for decades, grey concrete, a band of faded yellow and black diagonal hazard stripes painted around its bottom, chipped and peeling, rust streaks, dirt." + GRIM, {"level": 0.6, "tone": 76, "seed": 334}),
    "SVRFPKF": ((192, 192), "The concrete floor of an old underground parking garage abandoned for decades seen from straight above, dark oil stains, faint black tyre marks, thick dust and grit, cracks, puddle marks." + GRIM, {"level": 0.6, "tone": 66, "seed": 335}),
    "SVRFPKH": ((128, 128), "An old concrete garage floor seen from straight above with faded yellow diagonal hatching stripes painted on it, the paint worn and flaking, oil stains, thick dust, cracks." + GRIM, {"level": 0.6, "tone": 70, "seed": 336}),
    # the rift's offices
    "SVRFWPP": ((128, 128), "An office wall covered in old wallpaper with a faint vertical pinstripe pattern in a building abandoned for decades, once beige, now brown and stained, peeling off in big curled strips showing grey plaster, long water stains, black mould." + GRIM, {"level": 0.6, "tone": 80, "seed": 391}),
    "SVRFWDP": ((128, 128), "A wall of old dark wood veneer panels in an executive office abandoned for decades, vertical panels with thin grooves between them, the varnish cracked and dull, water damage, warped and peeling veneer, mould spots." + GRIM, {"level": 0.6, "tone": 64, "seed": 382, "grid": 64}),
    # ... the security theme's
    "SVRFSCW": ((128, 128), "A wall of painted concrete in an old security station abandoned for decades, the lower half painted dark navy blue with a thin white line along its top edge, the upper half dirty pale grey, the paint peeling off in flakes, long water streaks, black mould, scratches." + GRIM, {"level": 0.6, "tone": 90, "seed": 401}),
    "SVRFARM": ((128, 128), "One sheet of gunmetal grey painted steel in an old armory abandoned for decades, the paint chipped and flaking all over, brown rust patches, long rust and dirt streaks running down, scratches, grime, no joints, no panels, no bolts, no lines." + GRIM, {"level": 0.6, "tone": 80, "seed": 422, "grid": 64}),
    "SVRFCEL": ((128, 128), "The wall of an old prison cell abandoned for decades, big concrete blocks thickly painted pale institutional green, the paint cracked and peeling, scratched, brown water stains, black mould in the joints." + GRIM, {"level": 0.6, "tone": 80, "seed": 403}),
    "SVRFFOM": ((128, 128), "Dark charcoal grey woven acoustic fabric stretched flat over a padded wall, filthy, big brown water stains, black mould, dust, frayed threads and worn thin patches, no joints, no seams, no lines." + GRIM, {"level": 0.6, "tone": 74, "seed": 424, "grid": 32}),
    "SVRFSCF": ((128, 128), "Dark grey rubber floor covering seen from straight above, evenly covered all over with a regular pattern of small round raised studs, worn, thick dust and dirt between the studs, no joints, no lines." + GRIM, {"level": 0.95, "tone": 76, "seed": 415, "grid": 64}),
    "SVRFSCC": ((128, 128), "One flat sheet of perforated dark grey metal seen straight on, evenly covered with tiny round holes in a regular pattern, dusty, faint rust stains and water marks, one even colour, no joints, no lines." + GRIM, {"level": 0.9, "tone": 70, "seed": 416, "grid": 64}),
    "SVRFCEI2": ((128, 128), "A dark bare concrete ceiling seen from straight below in a building abandoned for decades, black mould, brown water stains, rusty drips, cracks with crumbling edges, soot." + GRIM, {"level": 0.6, "tone": 58, "seed": 313}),
}
# the facility model's materials (tools/make/make_facility.py reads references/facility/gen/): name: (its plan, prompt, options)
FACILITY = {
    "concrete": ("concrete_0", "A wall of grey cast concrete slabs, four square panels with deep dark joints and steel anchor plates near the corners, long water streaks, cracks." + OLD, {"plan": 0.6, "life": 0.35, "bright": 1.08}),
    "metal": ("metal_0", "A wall clad in blue grey painted steel plates of different sizes with riveted edges and dark joints, rust stains, scorch marks." + OLD, {"plan": 0.6, "life": 0.7}),
    "windows": ("windows_0", "The facade of a concrete industrial building with a regular grid of narrow dark windows, concrete pillars and ledges, two windows lit with warm yellow light, a few broken ones." + OLD, {"plan": 0.55}),
    "vents": ("vents_0", "A wall of industrial machinery: two big louvred ventilation grilles, steel pipes, cables, junction boxes, rusty brown steel." + OLD, {"plan": 0.6}),
    "glass": ("glass_0", "Four big square window panes of dull blue grey glass in a dark steel frame, dusty, faint diagonal reflections.", {"plan": 0.55}),
}
FACILITY_SIZE = 384         # texels
for _n, (_p, _t, _o) in FACILITY.items():
    TEXTURES["facility_" + _n] = ((FACILITY_SIZE, FACILITY_SIZE), _t, dict(_o, scale=1, facility=_p))

# the engine's own actors' sprites (tools/redraw/redraw_sprites.py ammo): width, height in map units, where the actor stands (0..1)
SPRITES = {"CLIPA0": (16, 12, 0.5, 1), "SHELA0": (14, 12, 0.5, 1), "SVWPA0": (40, 16, 0.5, 1), "SVNPA0": (40, 17, 0.5, 1), "SVPGA0": (40, 28, 0.5, 1), "SVOIA0": (56, 12, 0.5, 1),
           **{"PUFF%s0" % f: (14, 14, 0.5, 0.5) for f in "ABCD"}, **{"BLUD%s0" % f: (14, 14, 0.5, 0.5) for f in "ABC"}}
# in place of Freedoom's in the test bed and the canyon / reception maps
REPLACES = {"CEIL3_5": "SVCEILA", "CEIL1_1": "SVCEILB", "CEIL5_1": "SVCEILC", "FLOOR0_1": "SVFLOOR1", "FLOOR0_3": "SVFLOOR2",
            "FLOOR0_6": "SVFLOOR3", "DOORSTOP": "SVTRIM", "STARGR1": "SVPLATE", "STEP1": "SVSTEP", "FLAT5_8": "SVGRAVEL",
            "RROCK16": "SVROCKF", "TANROCK5": "SVROCKW"}

# flat surfaces for the modular props: name: ((w, h) picture aspect in map units, prompt[, options])
SURFACES = {
    "blast_door": ((128, 128), "The front of a closed heavy square steel blast door of two thick leaves meeting in the middle, riveted reinforcing ribs, a small steel lock box in the middle, a yellow and black warning stripe band along the bottom, scratched grey paint, rust, bullet marks."),
    "elevator_leaf": ((24, 100), "One plain brushed stainless steel lift door leaf, vertical brushing, scratches, dents, dirt."),
    "steel_brushed": ((64, 64), "Plain brushed stainless steel sheet, horizontal brushing, scratches, smudges, dirt."),
    "cabinet_grey": ((64, 64), "Plain clean light grey powder coated sheet steel, smooth even satin finish, factory new, perfectly clean, no scratches, no rust, no dirt, no stains, no marks."),
    "acid_green": ((48, 48), "Close-up of thick glossy bright green toxic slime spread flat, a wet shiny gel surface with bright specular highlights, vivid neon lime green, a few small bubbles, slightly uneven blobby surface.", {"vivid": True}),
    "tentacle_flesh": ((48, 48), "Close-up of raw wet dark red and purple muscle flesh, slimy glistening skin with fine veins and faint sinewy ridges running across, uneven, organic."),
    "sign_yellow": ((64, 64), "Plain clean bright safety yellow enamelled steel sign plate, smooth glossy even colour, factory new, perfectly clean, no text, no marks, no dirt, no scratches."),
    "steel_grey": ((64, 64), "Plain mid grey painted steel sheet, scratches, chipped paint, small rust spots, dirt."),
    "steel_black": ((64, 64), "Plain black powder coated steel sheet, scuffed, dusty."),
    "steel_rust": ((64, 64), "Heavily rusted brown orange steel sheet with remains of grey paint."),
    "steel_galvanised": ((64, 64), "One flat smooth galvanised zinc plated steel sheet, faint grey spangle pattern, a few scratches, uniform dull grey, not corrugated."),
    "enamel_white": ((64, 64), "Plain off white enamelled sheet steel, yellowed, scratches, dirt, small rust spots."),
    "pipe_green": ((64, 64), "Plain dark green painted cast iron, chipped paint, rust, grime."),
    "laminate_cream": ((32, 32), "Plain cream coloured laminate board, yellowed, scuffed, greasy dirt."),
    "laminate_green": ((64, 72), "Plain pale grey green laminate board of a toilet cubicle, scuffed, scratched, dirt."),
    "granite_black": ((32, 32), "Plain polished black speckled granite worktop, dusty, scratches."),
    "stone_cream": ((32, 32), "Plain polished cream coloured stone worktop with faint veins, scratches, dust."),
    "wood_slats": ((32, 45), "Four vertical warm brown veneered wooden boards side by side with thin dark gaps, scratches, dents."),
    "wood_dark": ((32, 32), "Plain dark brown wooden board, straight horizontal grain, scratches."),
    "wood_inside": ((32, 32), "Plain raw pale brown plywood, dusty, stains."),
    "wood_door": ((61, 94), "The front of a plain brown veneered wooden swing door, a small steel push plate at the right edge at mid height, a steel kick plate at the bottom, scratches, scuffs."),
    "steel_door": ((61, 94), "The front of a grey painted steel service door, a louvre vent grille in its lower half, a yellow and black warning stripe along the bottom, a steel lock at the right edge, scratches, rust, no text."),
    "mirror_dusty": ((24, 30), "The surface of an old silvered glass mirror, pale blue grey, dull, dusty, streaks, black spots at the edges, empty reflection."),
    "mirror_cracked": ((24, 30), "The surface of a cracked mirror, pale blue grey glass with long black jagged cracks running from the middle to every edge and large broken pieces between them."),
    "mirror_shattered": ((24, 30), "A smashed rectangular wall mirror: the middle is bare dark brown chipboard, only a few large jagged pale blue grey glass shards still stick along the four edges and corners."),
    "sign_blue": ((61, 17), "Plain dark navy blue painted metal sign plate without any text, scratched, faded, dusty."),
    "concrete_old": ((128, 128), "Old grey beige cast concrete wall with horizontal formwork board marks, water stains, chips, cracks, black soot stain in the middle rising upward."),
    "acrylic_lit": ((32, 32), "Plain frosted white acrylic light cover, evenly glowing warm white."),
    "canvas": ((64, 64), "Plain olive green heavy canvas tarpaulin, folds, dust, scorched black burn marks."),
    "glass_dark": ((32, 32), "Plain black switched off screen glass, dusty, faint smudges."),
    "food_shelf": ((28, 40), "The inside of an old dirty refrigerator seen straight from the front: white plastic walls, three wire shelves, a few old jars and a green bottle, mould stains."),
    "locker_inside": ((20, 52), "The inside of a narrow dark olive green steel locker seen straight from the front: three steel shelves, a small brown cardboard box on the top shelf, dust, darkness at the back."),
    "box_rations": ((36, 20), "The inside of an open military supply crate seen from straight above, filled with brown ration boxes, a blue water bottle and brown packing paper."),
    "crate_inside": ((36, 36), "The inside of an open wooden crate seen from straight above, filled with dark brown straw and wood wool."),
    "sign_dark": ((64, 16), "Plain dark charcoal grey painted aluminium sign plate without any text, a thin red stripe along its top edge, scratched, dusty."),
    "paint_yellow": ((64, 64), "Plain bright safety yellow painted steel, scuffed, chipped paint, scratches, small rust spots."),
    # OFFICE's props
    "fabric_blue": ((64, 64), "Plain dusty grey blue woven office partition fabric, fine even weave, flat, one even colour, a little dusty."),
    "laminate_charcoal": ((64, 32), "Plain dark charcoal grey matt laminate desk top board, flat, one even colour, faint dust and small scratches."),
    "steel_white": ((64, 64), "Plain clean matt white powder coated sheet steel, smooth even satin finish, one even colour, no scratches, no rust, no marks."),
    "whiteboard_face": ((64, 36), "A white dry erase board covered in hand drawn marker sketches seen straight on, boxes joined by arrows, a graph curve, a big red circle drawn round one box, smeared blue and black marker, no words, no letters, no frame."),
    "blind_fabric": ((64, 64), "Plain pale warm grey roller blind fabric, flat, fine even weave, one even colour, soft."),
    "plank_rough": ((128, 64), "Plain rough sawn pale brown pine timber filling the whole picture, one continuous face of old dry wood, long straight horizontal grain running left to right, a few dark knots, small cracks, dirt stains, no gaps, no joints, no edges, no nails."),
    # ATRIUM's glazed slope and lab furniture
    "concrete_pale": ((64, 64), "Plain smooth light grey cast concrete, one even colour, fine grain, a few tiny air holes, no joints, no cracks, clean."),
    "epoxy_white": ((64, 32), "Plain matt white laboratory worktop board, flat, one even colour, faint small scratches and dust, no edges."),
    "drawer_inside": ((14, 18), "The inside of an open steel desk drawer seen from straight above, a few crumpled papers, a pencil, dust."),
    # ATRIUM's security floor: the camera feeds on its monitors (option scene: a view, not a flat surface)
    "cctv_hall": ((64, 48), "Grainy black and white security camera footage still, seen from a camera high up in a ceiling corner looking down, wide angle, low contrast, scan lines, a huge empty multi storey research atrium with curved white galleries and a glass roof, night, no people, no text, no timestamp, no letters, no numbers.", {"scene": True}),
    "cctv_corridor": ((64, 48), "Grainy black and white security camera footage still, seen from a camera high up in a ceiling corner looking down, wide angle, low contrast, scan lines, an empty white laboratory corridor with glass walls and doors, dim lights, no people, no text, no timestamp, no letters, no numbers.", {"scene": True}),
    "cctv_garage": ((64, 48), "Grainy black and white security camera footage still, seen from a camera high up in a ceiling corner looking down, wide angle, low contrast, scan lines, an empty underground parking garage with concrete columns and a few parked cars, dim, no people, no text, no timestamp, no letters, no numbers.", {"scene": True}),
    "cctv_stairs": ((64, 48), "Grainy black and white security camera footage still, seen from a camera high up in a ceiling corner looking down, wide angle, low contrast, scan lines, an empty concrete stairwell with steel handrails, one light on, no people, no text, no timestamp, no letters, no numbers.", {"scene": True}),
    "cctv_lobby": ((64, 48), "Grainy black and white security camera footage still, seen from a camera high up in a ceiling corner looking down, wide angle, low contrast, scan lines, an empty office building reception lobby with a front desk and lounge chairs, dark, no people, no text, no timestamp, no letters, no numbers.", {"scene": True}),
    "cctv_lab": ((64, 48), "Grainy black and white security camera footage still, seen from a camera high up in a ceiling corner looking down, wide angle, low contrast, scan lines, an empty laboratory with work benches and tall cylindrical glass tanks, dim, no people, no text, no timestamp, no letters, no numbers.", {"scene": True}),
}


def where(kind, name):
    folder = os.path.join(DIR, kind)
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, name + ".png")


def load(path):
    return np.array(read_png(path)[2], np.uint8)[..., :3].astype(float)


def save(path, a):
    write_png(path, np.clip(np.round(a), 0, 255).astype(int).tolist())


def resize(a, w, h):
    """Area average down, smooth up."""
    H, W = a.shape[:2]
    if w < W or h < H:
        a = ndimage.gaussian_filter(a, (max(0, H / h - 1) * 0.42, max(0, W / w - 1) * 0.42, 0), mode="wrap")
    y, x = (np.arange(h) + 0.5) * H / h - 0.5, (np.arange(w) + 0.5) * W / w - 0.5
    g = np.meshgrid(y, x, indexing="ij")
    return np.stack([ndimage.map_coordinates(a[..., k], g, order=1, mode="grid-wrap") for k in range(3)], -1)


def canvas(size, margin):
    """Picture size for a texture of that shape with the margin round it: about a megapixel, multiples of 16."""
    w, h = size[0] * (1 + margin), size[1] * (1 + margin)
    long = min(1536, max(1024, 1024 * (max(w, h) / min(w, h)) ** 0.5))
    k = long / max(w, h)
    if min(w, h) * k < 384:
        k = 384 / min(w, h)
    return [int(round(v * k / 16)) * 16 for v in (w, h)]


MARGIN = 0.125


def draw(name, seed):
    size, text = TEXTURES[name][:2]
    o = TEXTURES[name][2] if len(TEXTURES[name]) > 2 else {}
    if o.get("tiles"):                                     # one picture per tile: <name>_<k>.png, each its own seed ("seeds" or seed + k)
        cols, rows = o["tiles"]
        w, h = canvas((size[0] / cols, size[1] / rows), MARGIN)
        for k in range(cols * rows):
            data = comfy.picture(text + FLAT, width=w, height=h, seed=o["seeds"][k] if o.get("seeds") else o.get("seed", seed) + k)
            open(where("gen", "%s_%d" % (name.lower(), k)), "wb").write(data)
        return
    w, h = canvas(size, MARGIN)
    src = None
    if o.get("plan"):
        plan = where("plan", name.lower())
        if not os.path.exists(plan):
            if o.get("facility"):
                shutil.copy(os.path.join(ROOT, "references", "facility", "pixellab", o["facility"] + ".png"), plan)
            else:
                shutil.copy(texture_files()[name], plan)
        a = load(plan)
        n = int(round(a.shape[1] * (1 + MARGIN))), int(round(a.shape[0] * (1 + MARGIN)))
        a = a[np.arange(n[1]) % a.shape[0]][:, np.arange(n[0]) % a.shape[1]]
        big = resize(np.pad(a, ((2, 2), (2, 2), (0, 0)), "edge"), int(w * (n[0] + 4) / n[0]), int(h * (n[1] + 4) / n[1]))
        dy, dx = (big.shape[0] - h) // 2, (big.shape[1] - w) // 2
        big = big[dy:dy + h, dx:dx + w]
        big = ndimage.gaussian_filter(big, (2, 2, 0)) + np.random.default_rng(seed).normal(0, 6, big.shape[:2])[..., None]
        src = where("plan", name.lower() + "_big")
        save(src, big)
    data = comfy.picture(text + FLAT, width=w, height=h, seed=o.get("seed", seed), source=src, denoise=o.get("plan", 1))
    open(where("gen", name.lower()), "wb").write(data)


def loop(a, margin=MARGIN):
    """Blends the surplus at the right / bottom over the start."""
    for axis in (1, 0):
        n = a.shape[axis]
        keep = int(round(n / (1 + margin)))
        a = np.moveaxis(a, axis, 0)
        m = n - keep
        t = np.clip((np.arange(m) + 0.5) / m, 0, 1)
        t = (t * t * (3 - 2 * t))[:, None, None]
        b = a[:keep].copy()
        b[:m] = a[keep:] * (1 - t) + a[:m] * t
        a = np.moveaxis(b, 0, axis)
    return a


PAINT_WHITE, PAINT_ORANGE = (226, 226, 218), (222, 110, 36)


def paint_over(name, o):
    """A texture that is another's finished texture with markings painted on it: worn paint that keeps the concrete's
    grain (shading follows the base's brightness, scuffed thin in noisy patches). Sizes in map units, SCALE texels each."""
    a = load(texture_path(o["over"].lower()))
    h, w = a.shape[:2]
    k = w / TEXTURES[name][0][0]
    x, y = np.meshgrid(np.arange(w) / k, np.arange(h) / k)            # map units across the tile
    rng = np.random.default_rng(sum(map(ord, name)))
    wear = ndimage.gaussian_filter(rng.random((h, w)), 3 * k, mode="wrap") + 0.5 * ndimage.gaussian_filter(rng.random((h, w)), 0.8 * k, mode="wrap")
    wear = (wear - wear.min()) / np.ptp(wear)
    edge = lambda d: np.clip(d * k + 0.5, 0, 1)                         # inside a shape by d units: soft one-texel edge
    mark, colour = o["mark"], PAINT_WHITE
    if mark == "dashes":
        d = (x + 48) % 96                                               # gaps on x = 24..72 (mod 96): the crosswalk's edges (+-64)
        cover = edge(2 - abs(y - 96)) * edge(np.minimum(d - 24, 72 - d))
    elif mark == "bays":
        cover = edge(2 - np.minimum(x % 96, 96 - x % 96))
    elif mark == "zebra":
        d = x % 32                                                      # 16-wide stripes on x = 8..24 (mod 32): bare concrete
        cover = edge(np.minimum(d - 8, 24 - d))                         #   at the crosswalk's edges (+-64), none cut there
    elif mark == "white":                                               # all paint: the tunnel's centre-line dashes are
        cover = np.ones((h, w))                                         #   floor pieces of their own (build_basement01)
    else:
        cover, colour = np.ones((h, w)), PAINT_ORANGE
    cover = cover * np.clip(1.25 - wear * 0.9, 0, 0.94)
    lum = a @ (0.3, 0.59, 0.11)
    shade = (lum / lum.mean()) ** 0.7
    painted = np.array(colour, float) * shade[..., None]
    out = a * (1 - cover[..., None]) + painted * cover[..., None]
    save(texture_path(name.lower()), out)
    return w, h


def tiled(name, o, k):
    """The texture of a "tiles" entry: its pictures, each finished on its own (prepared), levelled to one mean colour and
    contrast and laid in a cols x rows board in a fixed random order. A picture covers its cell and REACH map units round it
    (real picture, not wrapped), and fades out over `blend` map units either side of the cell's border, which a low noise
    bends so no straight line shows; the mix keeps the grain's contrast (no smoother band where they meet), then the grain
    is set to `contrast` (its standard deviation in grey levels). The board wraps: it tiles."""
    cols, rows = o["tiles"]
    size = TEXTURES[name][0]
    tw, th = int(size[0] / cols * k), int(size[1] / rows * k)
    e = int(TILE_REACH * k)
    tiles = [resize(prepared(load(where("gen", "%s_%d" % (name.lower(), i))), o), tw + 2 * e, th + 2 * e) for i in range(cols * rows)]
    mean = np.mean([t.mean((0, 1)) for t in tiles], 0)
    std = np.mean([t.std((0, 1)) for t in tiles], 0)
    tiles = [(t - t.mean((0, 1))) / np.maximum(t.std((0, 1)), 1e-6) * std + mean for t in tiles]
    rng = np.random.default_rng(sum(map(ord, name)))
    tiles = [tiles[i] for i in rng.permutation(len(tiles))]
    W, H = tw * cols, th * rows
    yi, xi = np.mgrid[0:H, 0:W]
    b = o.get("blend", 16) * k
    bend = lambda seed: ndimage.gaussian_filter(np.random.default_rng(seed).random((H, W)), b * 1.5, mode="wrap") - 0.5
    wx, wy = bend(1), bend(2)
    wx, wy = wx / np.abs(wx).max() * b * 0.8, wy / np.abs(wy).max() * b * 0.8
    assert b * 1.8 < e, "TILE_REACH too short for the blend"
    acc, wsum, w2 = np.zeros((H, W, 3)), np.zeros((H, W)), np.zeros((H, W))
    step = lambda d: (lambda t: t * t * (3 - 2 * t))(np.clip((d + b) / (2 * b), 0, 1))
    for i, t in enumerate(tiles):
        x0, y0 = (i % cols) * tw, (i // cols) * th
        rx = (xi - x0 - tw // 2 + W // 2) % W - W // 2 + tw // 2                          # texels from the cell's corner, wrapped
        ry = (yi - y0 - th // 2 + H // 2) % H - H // 2 + th // 2                          #   about the cell's middle
        d = lambda r, bent, n: np.minimum(r + bent, n - (r + bent))                       # + inside the (bent) cell
        w = step(d(rx, wx, tw)) * step(d(ry, wy, th))
        ok = (rx >= -e) & (rx < tw + e) & (ry >= -e) & (ry < th + e)
        w = np.where(ok, w, 0)
        acc += w[..., None] * (t[np.clip(ry + e, 0, th + 2 * e - 1), np.clip(rx + e, 0, tw + 2 * e - 1)] - mean)
        wsum += w
        w2 += w * w
    out = acc / np.sqrt(np.maximum(w2, 1e-12))[..., None]
    if o.get("contrast"):
        out = out * (o["contrast"] / max(out.std(), 1e-6))
    return mean + out


TILE_REACH = 48      # map units a "tiles" picture reaches past its cell (blend + bend must fit inside)


def prepared(a, o):
    """A drawn picture's clean-up before it is scaled to texels: blemishes, blotches, brightness, evened out."""
    if o.get("despeck"):                                   # blemishes: texels far brighter or darker than the floor round them
        lum = a @ (0.3, 0.59, 0.11)
        spot = ndimage.binary_dilation(abs(lum - ndimage.gaussian_filter(lum, 12, mode="wrap")) > o["despeck"], iterations=4)
        fill = ndimage.median_filter(a, size=(25, 25, 1), mode="wrap")
        a = np.where(spot[..., None], fill, a)
    if o.get("calm"):                                      # an even surface: no large blotches, the fine grain toned down
        low = ndimage.gaussian_filter(a, (min(a.shape[:2]) / 6,) * 2 + (0,), mode="wrap")
        a = low.mean((0, 1)) + (a - low) * o["calm"]
        for axis in (0, 1):                                # no streaks or bands running across the whole tile
            a = a - (a.mean(axis, keepdims=True) - a.mean((0, 1)))
    if o.get("tone"):                                      # its brightness (mean grey level)
        a = a * (o["tone"] / (a @ (0.3, 0.59, 0.11)).mean())
    lum = a @ (0.3, 0.59, 0.11)
    if o.get("level"):
        s = min(a.shape[:2]) / 7
        big = ndimage.gaussian_filter(lum, s, mode="wrap")
        a = a * (1 + (lum.mean() / np.maximum(big, 4) - 1) * o["level"])[..., None]
    return a


def build(name):
    size = TEXTURES[name][0]
    o = TEXTURES[name][2] if len(TEXTURES[name]) > 2 else {}
    if o.get("over"):
        return paint_over(name, o)
    k = o.get("scale", SCALE)
    if o.get("tiles"):
        a = tiled(name, o, k)
        h, w = a.shape[:2]
    else:
        w, h = int(size[0] * k), int(size[1] * k)
        a = resize(prepared(loop(load(where("gen", name.lower()))), o), w, h)
    if o.get("grid"):                                      # joints every so many units
        g = int(o["grid"] * k)
        d = np.minimum(np.minimum(np.arange(w) % g, g - 1 - np.arange(w) % g)[None], np.minimum(np.arange(h) % g, g - 1 - np.arange(h) % g)[:, None])
        a = a * np.select([d < 1, d < 2, d < 3], [0.35, 0.7, 1.12], 1.0)[..., None]
    blur = ndimage.gaussian_filter(a, (1, 1, 0), mode="wrap")
    a = (a + (a - blur) * 0.6) * o.get("bright", 1)
    grey = a @ (0.3, 0.59, 0.11)
    a = grey[..., None] + (a - grey[..., None]) * o.get("life", 1)
    if o.get("ends"):
        a = shared_ends(a, o["ends"], k)
    if o.get("skirting"):
        a = skirted(a, o["skirting"], k)
    if o.get("pane"):
        rgba = np.clip(np.round(framed(a, o, k)), 0, 255).astype(int)
        write_png(texture_path(name.lower()), [[tuple(c) for c in r] for r in rgba.tolist()], alpha=True)
    elif o.get("facility"):
        folder = os.path.join(ROOT, "references", "facility", "gen")
        os.makedirs(folder, exist_ok=True)
        save(os.path.join(folder, name[9:] + ".png"), a)
    else:
        save(texture_path(name.lower()), a)
    return w, h


ROCK_END, ROCK_RAMP = 128, 64     # map units: "ends" textures are the other one's within ROCK_END of the seam, then blend over ROCK_RAMP


def shared_ends(a, other, k):
    """Colours a like the texture `other` and makes it that texture near its left / right seam (build_canyon.py CLIFF_END),
    so a wall can change from one to the other at a vertex there without a break."""
    b = load(texture_path(other.lower()))
    assert b.shape == a.shape, (other, b.shape, a.shape)
    a = (a - a.mean((0, 1))) / a.std((0, 1)) * b.std((0, 1)) + b.mean((0, 1))
    w = a.shape[1]
    d = np.minimum(np.arange(w), w - np.arange(w)) / k - ROCK_END         # units past the shared band
    t = np.clip(d / ROCK_RAMP, 0, 1)
    t = (t * t * (3 - 2 * t))[None, :, None]
    return b * (1 - t) + a * t


def skirted(a, colour, k, high=7):
    """A painted skirting board along the bottom of a wall texture: a lit top edge, a dark joint at the floor."""
    n = int(high * k)
    lum = a[-n:] @ (0.3, 0.59, 0.11)
    a[-n:] = np.array(colour, float) * (lum / lum.mean())[..., None]
    a[-n] = np.minimum(a[-n] * 1.15, 255)
    a[-n - 1] *= 0.72
    a[-1] *= 0.55
    return a


def framed(a, o, k):
    """A glass wall panel: an opaque white aluminium frame round a see-through pane -> RGBA. Cracks and glints (brighter
    than the pane round them) are less see-through; a pair of frosted strips at eye height, as offices stick on glass walls."""
    side, top, bottom, clear = o["pane"]
    h, w = a.shape[:2]
    lum = a @ (0.3, 0.59, 0.11)
    bright = np.clip((lum - ndimage.gaussian_filter(lum, 6 * k, mode="wrap")) / 70, 0, 1)
    alpha = np.clip(clear + bright * 1.1, 0, 1)
    y, x = np.mgrid[0:h, 0:w] / k
    W, H = w / k, h / k
    if H > 64:
        frost = ((y > H - 52) & (y < H - 48)) | ((y > H - 46) & (y < H - 44))
        a = np.where(frost[..., None], 222, a)
        alpha = np.where(frost, np.maximum(alpha, 0.55), alpha)
    d = np.minimum(np.minimum(x + 0.5 / k - side, W - side - x - 0.5 / k), np.minimum(y + 0.5 / k - top, H - bottom - y - 0.5 / k))
    frame = d < 0
    shade = np.select([d > -0.45, d < -10], [0.55, 0.9], 1.0)
    shade = np.where((x < 0.4) | (x > W - 0.4), 0.7, shade)
    a = np.where(frame[..., None], np.array((206, 209, 212)) * shade[..., None], a)
    return np.concatenate([a, (np.where(frame, 1, alpha) * 255)[..., None]], -1)


def definitions():
    """TEXTURES.txt: how large each texture is drawn."""
    out = ["// Generated by tools/generate/gen_textures.py: textures with more than one texel per map unit. Don't edit by hand.", ""]
    for name, t in TEXTURES.items():
        if name.startswith("facility_"):
            continue
        path = texture_path(name.lower())
        if not os.path.exists(path):
            continue
        w, h = read_size(path)
        k = w / t[0][0]
        if k == 1:
            continue
        rel = os.path.relpath(path, ROOT).replace("\\", "/")
        out += ['Texture "%s", %d, %d' % (name, w, h), "{", "\tXScale %g" % k, "\tYScale %g" % (h / t[0][1]), "\tWorldPanning",
                '\tPatch "%s", 0, 0' % rel, "}"]
    for name, (w, h, gx, gy) in SPRITES.items():           # map units; the offset is in texels
        path = sprite_path(name)
        if os.path.exists(path):
            tw, th = read_size(path)
            out += ['Sprite "%s", %d, %d' % (name, tw, th), "{", "\tXScale %g" % (tw / w), "\tYScale %g" % (th / h),
                    "\tOffset %d, %d" % (gx * tw, gy * th), '\tPatch "%s", 0, 0' % os.path.relpath(path, ROOT).replace("\\", "/"), "}"]
    open(os.path.join(ROOT, "TEXTURES.txt"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")


def read_size(path):
    import struct
    return struct.unpack(">II", open(path, "rb").read(24)[16:24])


def surface(name, seed):
    size, text = SURFACES[name][:2]
    o = SURFACES[name][2] if len(SURFACES[name]) > 2 else {}
    w, h = canvas(size, 0)
    tail = FLAT.replace("Seamless texture photograph", "Photograph")
    if o.get("scene"):                                     # a picture of a place (a camera feed), not a flat sheet
        tail = " Realistic, sharp."
    if o.get("vivid"):                                     # a bright colour of its own (acid), not muted
        tail = tail.replace(" muted natural colours.", " vivid saturated colours.")
    open(where("surface", name), "wb").write(comfy.picture(text + tail, width=w, height=h, seed=seed))


if __name__ == "__main__":
    args = sys.argv[1:]
    seed = 1
    if "--seed" in args:
        i = args.index("--seed")
        seed = int(args[i + 1])
        del args[i:i + 2]
    what, names = args[0], args[1:]
    table = SURFACES if what == "surface" else TEXTURES
    kind = "surface" if what == "surface" else "gen"
    if what != "build":
        for n in names or [n for n in table if not os.path.exists(where(kind, n.lower() + ("_0" if what != "surface" and len(table[n]) > 2 and table[n][2].get("tiles") else "")))]:
            if what != "surface" and len(table[n]) > 2 and table[n][2].get("over"):
                continue                                   # painted over another: nothing to draw
            t = time.time()
            (surface if what == "surface" else draw)(n, seed)
            print(what, n, round(time.time() - t), "s", flush=True)
    if what != "surface":
        for n in names or TEXTURES:
            o = TEXTURES[n][2] if len(TEXTURES[n]) > 2 else {}
            if (os.path.exists(where("gen", n.lower())) or o.get("over") and os.path.exists(texture_path(o["over"].lower()))
                    or o.get("tiles") and os.path.exists(where("gen", n.lower() + "_0"))):
                build(n)
        definitions()
