"""Dead scientists: the source pictures for SurvDeadScientist / SurvScientistCorpse / SurvGibbedScientist.

  python tools/generate/gen_scientists.py [names] [--seed N] [--denoise D]

Each is drawn by Z-Image Turbo (local ComfyUI, tools/comfy.py) over the matching dead marine's picture
(references/marine/corpses/photo/<position>_<tone>.png, image-to-image), so the nine bodies keep the marines' poses
(head toward the camera / feet toward it / from the side) and skin tones (fair / olive / dark), and over the marines'
organ piles (references/marine/gore/pile_<a-c>.png) for the gibbed ones. Then cut out with BiRefNet.
Writes references/npc/scientist/corpses/<position>_<tone>.png and references/npc/scientist/gore/pile_<a-c>.png
(git-ignored), which tools/import/import_dead_marine.py --scientist and tools/import/import_gibbed_marine.py --scientist turn into
sprites. The look follows references/npc/scientist.jpg (a stock photo: its look only): a young man in a white lab coat
over a grey t-shirt, clear safety goggles, short dark hair.
Names: head_fair ... side_dark, pile_a ... pile_c; none = all.
"""
import argparse
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
import comfy  # noqa: E402
from sprite_dirs import ROOT  # noqa: E402

MARINES = os.path.join(ROOT, "references", "marine")
OUT = os.path.join(ROOT, "references", "npc", "scientist")
POSITIONS = ("head", "feet", "side")
TONES = ("fair", "olive", "dark")
GREY = (90, 90, 90)
BODY = ("Realistic photograph of a dead young male laboratory scientist lying motionless on his back on the floor, {pose}. "
        "He wears a long white lab coat, open, over a plain grey t-shirt, dark grey trousers and black leather shoes, bare hands, "
        "clear plastic safety goggles over his closed eyes, short dark brown hair, {skin}. The lab coat is scuffed and dusty. "
        "No blood, no wounds. {view} The whole body in frame, plain flat grey studio background, soft even light, "
        "sharp focus, highly detailed.")
# head / feet toward the camera: the camera on the floor, so the body is a thin foreshortened shape like the marines'
# (asked only for "floor level" the model drew them from above, the whole length showing)
FLAT = ("The camera lies on the floor at the body's own height, an extreme low angle, eye level with the floor, so the body "
        "looks strongly foreshortened and flat, a thin low shape along the floor; only the near end shows large.")
VIEWS = {"head": FLAT, "feet": FLAT, "side": "Seen from floor level."}
# the seed per picture (picked from takes: flat, clean clothes), else per position; --seed overrides
SEEDS = {"head": 7, "head_olive": 11, "head_dark": 11, "feet": 11, "side": 7}
POSES = {"head": "his head toward the camera, his arms spread out to the sides, his legs pointing away from the camera",
         "feet": "his feet toward the camera, the soles of his shoes facing the camera, his arms spread out to the sides, "
                 "his head away from the camera",
         "side": "seen from his side, lying flat, his head on the left, his feet on the right"}
# --female: a woman scientist (references/npc/female_scientist.jpg, a stock photo: its look only), drawn over the male
# scientist's finished pictures (so the same poses, tones and flat camera), into references/npc/scientist_female/corpses/
OUT_F = os.path.join(ROOT, "references", "npc", "scientist_female")
BODY_F = ("Realistic photograph of a dead woman laboratory scientist in her forties lying motionless on her back on the floor, {pose}. "
          "She wears a long white lab coat, open, over a short-sleeved royal blue knee-length dress, sheer nude tights, black low "
          "heeled court shoes, white latex gloves, a black stethoscope around her neck, brown hair tied back in a low ponytail, "
          "her eyes closed, {skin}. The lab coat is scuffed and dusty. No blood, no wounds. {view} The whole body in frame, plain "
          "flat grey studio background, soft even light, sharp focus, highly detailed.")
POSES_F = {"head": "her head toward the camera, her arms spread out to the sides, her legs pointing away from the camera",
           "side": "seen from her side, lying flat, her head on the left, her feet on the right"}
SKINS_F = {"fair": "a white woman with pale fair skin", "olive": "a woman with olive tanned skin",
           "dark": "a Black woman with dark brown skin"}
POSITIONS_F = ("head", "side")     # no feet-first women: that view looked up the dress
SEEDS_F = {"head_dark": 23, "head_olive": 11}   # picked from takes: with 7 she came out olive / seen from above
SKINS = {"fair": "a white man with pale fair skin", "olive": "a man with olive tanned skin", "dark": "a Black man with dark brown skin"}
GORE = ("Realistic photograph of a horror film prop: a pile of glossy wet animal offal lying on the floor, liver, coiled intestines, "
        "a heart and bits of bone, with torn scraps of a blood stained white lab coat mixed into the pile and a pair of clear plastic "
        "safety goggles lying beside it. Seen from floor level, plain flat grey studio background, soft even light, sharp focus, "
        "highly detailed.")


def flatten(src):
    """The cut-out on plain grey, as a temporary PNG for ComfyUI to redraw."""
    from pngio import read_png, write_png
    w, h, px = read_png(src)
    rows = []
    for row in px:
        out = []
        for r, g, b, a in row:
            f = a / 255
            out.append(tuple(int(c * f + GREY[k] * (1 - f)) for k, c in enumerate((r, g, b))))
        rows.append(out)
    path = os.path.join(tempfile.gettempdir(), "surv_scientist_src.png")
    write_png(path, rows)
    return path


def job(name, female=False):
    if female:
        pos, skin = name.split("_")
        return (os.path.join(OUT, "corpses", name + ".png"),
                BODY_F.format(pose=POSES_F[pos], skin=SKINS_F[skin], view=VIEWS[pos]), os.path.join(OUT_F, "corpses", name + ".png"))
    if name.startswith("pile_"):
        return os.path.join(MARINES, "gore", name + ".png"), GORE, os.path.join(OUT, "gore", name + ".png")
    pos, skin = name.split("_")
    return (os.path.join(MARINES, "corpses", "photo", name + ".png"),
            BODY.format(pose=POSES[pos], skin=SKINS[skin], view=VIEWS[pos]), os.path.join(OUT, "corpses", name + ".png"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--seed", type=int, default=None, help="default: SEEDS by name or position, 7 for the piles")
    ap.add_argument("--denoise", type=float, default=0.8)
    ap.add_argument("--female", action="store_true", help="the woman scientist (bodies only: the piles are shared)")
    ap.add_argument("--raw", action="store_true", help="also keep the picture before the cut-out (<name>_raw.png)")
    a = ap.parse_args()
    if a.female:
        names = a.names or ["%s_%s" % (p, t) for p in POSITIONS_F for t in TONES]
    else:
        names = a.names or ["%s_%s" % (p, t) for p in POSITIONS for t in TONES] + ["pile_a", "pile_b", "pile_c"]
    seeds = SEEDS_F if a.female else SEEDS
    for name in names:
        src, prompt, out = job(name, a.female)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        from pngio import read_png
        w, h, _ = read_png(src)
        seed = a.seed if a.seed is not None else seeds.get(name, seeds.get(name.split("_")[0], 7))
        pic = comfy.picture(prompt, width=w, height=h, seed=seed, source=flatten(src), denoise=a.denoise)
        raw = out[:-4] + "_raw.png"
        with open(raw, "wb") as f:
            f.write(pic)
        with open(out, "wb") as f:
            f.write(comfy.cutout(raw))
        if not a.raw:
            os.remove(raw)
        print(name, "->", os.path.relpath(out, ROOT))


if __name__ == "__main__":
    main()
