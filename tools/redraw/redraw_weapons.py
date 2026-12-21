"""The held melee weapons' sprites (wrench SVWN A-C, nail board SVNB A-C) drawn again in the local ComfyUI (Z-Image Turbo), held in a
right hand in a black leather glove. Also the helpers make_pistol.py uses for the pistol's hands (blacken, match_colours).

  python tools/redraw/redraw_weapons.py draw [lumps]    references/sprites/weapons/<lump>.png (the pictures; --seed N)
  python tools/redraw/redraw_weapons.py build [lumps]   sprites/<object>/<lump>.png from them
  python tools/redraw/redraw_weapons.py all [lumps]
numpy + scipy; references/ is git-ignored. The plans (the sprites as they were, olive glove) are kept in
references/sprites/weapons/plan/ the first time: every picture is drawn over its plan with the glove made black (blacken), and the
sprite keeps the plan's outline, canvas and offsets, so the swing code (melee.zs PIVOT_*, the key tables) fits unchanged.
"""
import os
import shutil
import struct
import sys
import time

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import ROOT, sprite_path  # noqa: E402

DIR = os.path.join(ROOT, "references", "sprites", "weapons")
GLOVE = "a man's right hand in a worn black leather tactical glove with a bare forearm"
STYLE = (" Photograph, plain flat mid grey background, soft even light, sharp focus, realistic, highly detailed, muted natural colours,"
         " worn and dirty.")
# lump: (prompt, denoise, seed). One seed per weapon, so its frames hold together.
FRAMES = {
    "SVWNA0": ("First person view from behind of " + GLOVE + ", reaching in from the lower right, gripping a big adjustable spanner"
               " upright, a red painted handle and scratched steel jaws.", 0.5, 3),
    "SVWNB0": ("First person view from behind of " + GLOVE + ", gripping a big adjustable spanner swinging forward and down, a red"
               " painted handle and scratched steel jaws.", 0.5, 3),
    "SVWNC0": ("First person view from behind of " + GLOVE + ", gripping a big adjustable spanner at the end of a downward strike,"
               " a red painted handle and scratched steel jaws.", 0.5, 3),
    "SVNBA0": ("First person view from behind of " + GLOVE + ", reaching in from the lower right, gripping a pale brown wooden plank"
               " club upright, long thick steel nails with round heads sticking out of both sides of its upper end.", 0.45, 5),
    "SVNBB0": ("First person view from behind of " + GLOVE + ", gripping a pale brown wooden plank club swinging sideways, long thick"
               " steel nails with round heads sticking out of both sides of its upper end.", 0.45, 5),
    "SVNBC0": ("First person view from behind of " + GLOVE + ", gripping a pale brown wooden plank club at the end of a sideways"
               " swipe, long thick steel nails with round heads sticking out of both sides of its upper end.", 0.45, 5),
}
GROUND = 122
BLACK = (0.36, 0.37, 0.40)
FOREARM_MIN = 40
FOREARM_SHARE = 0.4                 # and at least this share of the biggest piece (the forearm itself): a skin-coloured patch in the glove isn't          # the glove's colour per unit of the olive glove's brightness: black leather, a little cool
SHARPEN = 0.5
OUTLINE = 0.4                       # the outline pixels' brightness


def hsv(a):
    rgb = a[..., :3] / 255
    mx, mn = rgb.max(-1), rgb.min(-1)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hue = np.degrees(np.arctan2(np.sqrt(3) * (g - b), 2 * r - g - b)) % 360
    return hue, (mx - mn) / np.maximum(mx, 1e-6), mx


def glove_of(a, within=None):
    """The olive glove's pixels (within the mask given, if any)."""
    hue, sat, val = hsv(a)
    m = (a[..., 3] > 100) & (hue > 40) & (hue < 150) & (sat > 0.12)
    return m & within if within is not None else m


def blacken(a, glove):
    """RGBA a with the glove's pixels turned to black leather, keeping their shading (and a little more of the highlights)."""
    out = a.copy()
    lum = a[glove, :3] @ np.array((0.3, 0.59, 0.11))
    lum = 255 * (lum / 255) ** 1.15
    out[glove, :3] = lum[:, None] * np.array(BLACK)
    return out


def forearm(a, within):
    """The bare forearm: skin-coloured pixels within the mask, in pieces of FOREARM_MIN pixels and FOREARM_SHARE of the biggest
    or more (smaller ones inside the glove are flecks: they go black with it)."""
    hue, sat, val = hsv(a)
    skin = within & (a[..., 3] > 100) & ((hue < 50) | (hue > 340)) & (sat > 0.12) & (val > 0.42)
    lab, n = ndimage.label(skin)
    if not n:
        return skin
    size = ndimage.sum(skin, lab, range(1, n + 1))
    return np.isin(lab, 1 + np.nonzero(size >= max(FOREARM_MIN, FOREARM_SHARE * size.max()))[0])


def glove_region(a):
    """The whole glove of a held melee weapon's sprite: its olive pixels, the gaps and holes between them closed up, the dark
    cuff and pads next to them; not the forearm or the weapon's red handle."""
    hue, sat, val = hsv(a)
    solid = a[..., 3] > 100
    olive = glove_of(a)
    reg = ndimage.binary_fill_holes(ndimage.binary_closing(olive, iterations=2) | olive)
    reg |= solid & (val < 0.3) & ndimage.binary_dilation(olive, iterations=3)
    red = ((hue < 20) | (hue > 330)) & (sat > 0.45) & (val > 0.3)
    return reg & solid & ~red & ~forearm(a, solid)


def black_glove(new, black, region):
    """The glove's colours from the new picture as black leather: only its brightness is kept (no stray hue: no skin-coloured
    flecks), levelled to the blackened glove's, then tinted like it."""
    out = new.copy()
    if region.sum() < 8:
        return out
    w = np.array((0.3, 0.59, 0.11))
    ln, lo = new[region, :3] @ w, black[region, :3] @ w
    lum = (ln - ln.mean()) / max(ln.std(), 1) * lo.std() + lo.mean()
    out[region, :3] = np.clip(lum, 0, 255)[:, None] * (np.array(BLACK) / np.mean(BLACK))
    return out


def match_colours(new, old, parts):
    """new's colours in each mask of parts moved to old's mean / spread there: the drawing is new, the look the old one's."""
    out = new.copy()
    for part in parts:
        if part.sum() < 8:
            continue
        o, n = old[part, :3], new[part, :3]
        out[part, :3] = (n - n.mean(0)) / np.maximum(n.std(0), 1) * o.std(0) + o.mean(0)
    return out


def square_of(a):
    """The square of the canvas the picture covers: (top, left, side), round the sprite with some air."""
    ys, xs = np.nonzero(a[..., 3] > 20)
    side = int(np.ceil(max(np.ptp(ys) + 1, np.ptp(xs) + 1) * 1.22))
    return int((ys.min() + ys.max() + 1 - side) // 2), int((xs.min() + xs.max() + 1 - side) // 2), side


def draw_over(a, prompt, path, seed, denoise, square=None):
    """ComfyUI draws RGBA sprite a again (image to image over it, blown up to 1024): the picture goes to path."""
    import comfy
    from gen_textures import resize
    y0, x0, side = square or square_of(a)
    sq = np.zeros((side, side, 4))
    ys, xs = np.mgrid[0:side, 0:side]
    ok = (ys + y0 >= 0) & (ys + y0 < a.shape[0]) & (xs + x0 >= 0) & (xs + x0 < a.shape[1])
    sq[ok] = a[(ys + y0)[ok], (xs + x0)[ok]]
    al = sq[..., 3:] / 255
    rgb = sq[..., :3] * al + GROUND * (1 - al)
    k = 1024 // side + 1
    big = ndimage.gaussian_filter(np.repeat(np.repeat(rgb, k, 0), k, 1), (k * 0.45, k * 0.45, 0))
    big = resize(big, 1024, 1024) + np.random.default_rng(seed).normal(0, 5, (1024, 1024, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    src = path[:-4] + "_source.png"
    write_png(src, np.clip(big, 0, 255).astype(int).tolist())
    open(path, "wb").write(comfy.picture(prompt + STYLE, seed=seed, source=src, denoise=denoise))


def picture_on(a, path, square=None):
    """The picture at path brought back onto sprite a's canvas (colour only, H x W x 3; zeros outside it)."""
    from gen_textures import resize
    y0, x0, side = square or square_of(a)
    pic = resize(np.array(read_png(path)[2], np.uint8)[..., :3].astype(float), side, side)
    out = np.zeros(a.shape[:2] + (3,))
    ys, xs = np.mgrid[0:side, 0:side]
    ok = (ys + y0 >= 0) & (ys + y0 < a.shape[0]) & (xs + x0 >= 0) & (xs + x0 < a.shape[1])
    out[(ys + y0)[ok], (xs + x0)[ok]] = pic[ok]
    return out


def sharpen(col, solid, inner):
    blur = np.stack([ndimage.gaussian_filter(col[..., k] * solid, 1) for k in range(3)], -1)
    blur /= np.maximum(ndimage.gaussian_filter(solid.astype(float), 1), 1e-6)[..., None]
    out = col.copy()
    out[inner] = np.clip(col + SHARPEN * (col - blur), 0, 255)[inner]
    return out


def plan(lump):
    path = os.path.join(DIR, "plan", lump + ".png")
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        shutil.copy(sprite_path(lump), path)
    d = open(path, "rb").read()
    i = d.find(b"grAb")
    grab = struct.unpack(">ii", d[i + 4:i + 12]) if i > 0 else None
    return np.array(read_png(path)[2], np.uint8).astype(float), grab


def draw(lump, seed=None):
    a, _ = plan(lump)
    text, denoise, s = FRAMES[lump]
    draw_over(blacken(a, glove_region(a)), text, os.path.join(DIR, lump + ".png"), s if seed is None else seed, denoise)


def build(lump):
    a, grab = plan(lump)
    path = os.path.join(DIR, lump + ".png")
    if not os.path.exists(path):
        return False
    glove = glove_region(a)
    black = blacken(a, glove)
    solid = a[..., 3] > 127
    inner = solid & ndimage.binary_erosion(solid, border_value=1)
    new = np.zeros(a.shape)
    new[..., :3] = picture_on(a, path)
    # the glove in the black glove's colours; the weapon and the forearm as drawn
    new = black_glove(new, black, inner & glove)
    col = sharpen(new[..., :3], solid, inner)
    out = np.zeros(a.shape)
    out[solid, :3] = col[solid]
    edge = solid & ~inner                                   # the plan's outline, darker
    out[edge, :3] = col[edge] * OUTLINE
    out[solid, 3] = 255
    write_png(sprite_path(lump), [[tuple(int(v) for v in px) for px in row] for row in np.clip(np.round(out), 0, 255).astype(int)],
              alpha=True, grab=grab)
    return True


if __name__ == "__main__":
    args = sys.argv[1:]
    seed = None
    if "--seed" in args:
        i = args.index("--seed")
        seed = int(args[i + 1])
        del args[i:i + 2]
    what, names = args[0], [n for n in args[1:]] or list(FRAMES)
    for n in names:
        plan(n)
        if what in ("draw", "all"):
            t = time.time()
            draw(n, seed)
            print(n, round(time.time() - t), "s", flush=True)
        if what in ("build", "all"):
            print(n, "built" if build(n) else "no picture", flush=True)
