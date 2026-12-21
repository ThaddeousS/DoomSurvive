"""Generate the charging zombie's concept and posed mesh with the local ComfyUI.

Run with ComfyUI's Python:  python tools/make/make_charger.py --concept
Then render its sprite animations: python tools/make/make_zombies.py e
"""
import io
import os

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
import comfy
from PIL import Image, ImageOps

from sprite_dirs import ROOT

REFERENCE = os.path.join(ROOT, "references", "zombie", "charger.jpg")
CONCEPT_DIR = os.path.join(ROOT, "references", "zombie", "concept")
MODEL_PATH = os.path.join(ROOT, "references", "zombie", "models", "zombie_e.glb")
POSE = os.path.join(CONCEPT_DIR, "pose_fat.png")
CONCEPT_PATH = os.path.join(CONCEPT_DIR, "zombie_e.png")
INPUT_PATH = os.path.join(CONCEPT_DIR, "charger_in.png")
SEED = 23
MODEL_SEED = 42

PROMPT = (
    "Full body front view 3D character render of an original muscular adult male zombie in a perfectly symmetrical, "
    "stationary A-pose. Stand upright, face forward, head centered, both arms evenly extended diagonally outward and "
    "down, elbows slightly bent, both hands visible, legs straight and apart, both feet flat on the floor. Do not run, "
    "do not lean, do not lift either leg. Use the supplied charging-zombie reference only for its pale grey-green skin, "
    "bruised purple-red mottling, muscular build, bare chest, damaged flesh and dark torn trousers; make the anatomy "
    "balanced and symmetric, with two clearly separate, equally sized muscular shoulders, arms, thighs and calves. "
    "A heavy brow, sunken cloudy eyes and an open snarling mouth. Wears shredded dark charcoal utility trousers and "
    "damaged boots, no armor, no weapons. Original survival-horror character, realistic but restrained, rough surface "
    "detail, subdued colors, plain even grey studio background, soft flat lighting, centered, no cropped body parts, "
    "no text."
)


def concept():
    if not os.path.isfile(REFERENCE):
        raise FileNotFoundError("missing charging zombie reference: " + REFERENCE)
    os.makedirs(CONCEPT_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)

    reference = Image.open(REFERENCE).convert("RGB")
    reference = ImageOps.contain(reference, (900, 1120), Image.Resampling.LANCZOS)
    source = Image.new("RGB", (1024, 1280), (112, 112, 112))
    source.paste(reference, ((1024 - reference.width) // 2, (1280 - reference.height) // 2))
    source_path = os.path.join(CONCEPT_DIR, "charger_source.png")
    source.save(source_path)

    comfy.free()
    open(CONCEPT_PATH, "wb").write(comfy.picture(
        PROMPT, 1024, 1280, seed=SEED, control=POSE, strength=1.0, source=source_path, denoise=0.97
    ))
    cutout = Image.open(io.BytesIO(comfy.cutout(CONCEPT_PATH))).convert("RGBA")
    cutout = cutout.crop(cutout.getbbox())
    side = int(max(cutout.size) * 1.1)
    square = Image.new("RGB", (side, side), (0, 0, 0))
    square.paste(cutout, ((side - cutout.width) // 2, (side - cutout.height) // 2), cutout)
    square.resize((1024, 1024), Image.Resampling.LANCZOS).save(INPUT_PATH)

    comfy.free()
    with open(MODEL_PATH, "wb") as out:
        out.write(comfy.model(INPUT_PATH, "charger", dense=400000, seed=MODEL_SEED, figure=True))
    comfy.free()
    print("wrote", CONCEPT_PATH, INPUT_PATH, MODEL_PATH)


if __name__ == "__main__":
    import sys

    if sys.argv[1:] != ["--concept"]:
        raise SystemExit("usage: python tools/make/make_charger.py --concept")
    concept()
