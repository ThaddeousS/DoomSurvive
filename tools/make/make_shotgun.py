"""The held shotgun's sprites (sprites/shotgun/): an old side-by-side double barrel (blued barrels, steel receiver, walnut stock)
held in two bare-fingered hands in black fingerless gloves with a buckled strap, seen from above and behind. The look follows
references/shotgun.jpg (a reference only, never a source).

  python tools/make/make_shotgun.py [--sheet FILE.png] [--draw [NAME ...]]
--draw has ComfyUI draw the pictures again (PICTURES' names, default all; drawn anyway when missing). numpy + scipy; the pictures are in
references/sprites/shotgun/ (git-ignored).

The gun is a shape built here (gun(): tubes, x right, y up, z forward, the breech face at z 0, inches). ComfyUI painted one picture of
it (PICTURES "gun": over its shaded render, following its depth map: guides()), and that picture is projected back onto the shape
from where it was painted (PAINT), so every frame, the barrels broken open included, shows the same gun; what the picture doesn't
see (the breech faces, the undersides) gets its part's plain colour. The barrels turn about the hinge pin (HINGE).
The hands are ComfyUI pictures, cut out, floating like the other weapons' hands (the forearm cut off square past the strap):
"hold" the left one closed round the fore-end, in two pieces (hold_hand): the palm and thumb behind the gun at its near edge, the
fingertips in front, curled over its far edge; "grip" the right one round the stock's wrist (in
front), "shells" the left one bringing two shells.

Frames (SurvShotgun): SVOA A ready, B the shot (KICK, Jane's muzzle flash picture behind the muzzles). The reload, SVOB A-L (RELOAD):
the barrels snapped down, the gun tipped up so the empty chambers face the eye, loaded, snapped shut. SVOE A-D a spent shell tumbling,
centred on the left chamber's mouth in SVOB D; SVOG A-C the left hand with the shells at the mouths, half in, all in (empty hand); SVOI A
the pickup (TEXTURES.txt sizes it: gen_textures SPRITES). Every held sprite is on one W x H canvas with the same offsets
(GRAB), so the canvas points it prints (MOUTH_*, LOWER_*) are SurvShotgun's.
"""
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import sprite_path  # noqa: E402

ROOT = toolpaths.ROOT
REF = os.path.join(ROOT, "references", "sprites", "shotgun")
FLASH_SRC = os.path.join(ROOT, "references", "npc", "jane", "concept", "flash.png")
W, H = 352, 240                     # the canvas (pixels)
GRAB = (-50, 33)                    # its offsets
CROSS = (110.0, 76.0)               # the canvas point the engine draws on the crosshair: the view's centre
FOCAL = 300.0                       # canvas pixels: bigger = flatter perspective
OVER = 4                            # drawn this many times bigger, then averaged down


# --- the gun's shape --------------------------------------------------------------------------------------------------------------
def tube(path, n=28):
    """A closed tube through path: (z, centre x, y, radius x, y[, power: 2 = ellipse, more = squarer]) -> vertices, triangles."""
    v, f = [], []
    for z, cx, cy, rx, ry, power in path:
        for i in range(n):
            a = 2 * math.pi * i / n
            c, s = math.cos(a), math.sin(a)
            v.append((cx + rx * math.copysign(abs(c) ** (2 / power), c), cy + ry * math.copysign(abs(s) ** (2 / power), s), z))
    for j in range(len(path) - 1):
        for i in range(n):
            a, b = j * n + i, j * n + (i + 1) % n
            f += [(a, a + n, b), (b, a + n, b + n)]
    for j in (0, len(path) - 1):
        v.append((path[j][1], path[j][2], path[j][0]))
        f += [(len(v) - 1, j * n + i, j * n + (i + 1) % n) for i in range(n)]
    return np.array(v, float), np.array(f, int)


def fine(path, step=0.35):
    """The path cut into short pieces (each drawn with one depth order)."""
    path = [tuple(p) + ((2,) if len(p) == 5 else ()) for p in path]
    out = []
    for a, b in zip(path, path[1:]):
        k = max(1, int(abs(b[0] - a[0]) / step))
        out += [tuple(a[q] + (b[q] - a[q]) * i / k for q in range(6)) for i in range(k)]
    return out + [path[-1]]


BLUED, STEEL, BRIGHT, WOOD = (60, 68, 80), (150, 153, 158), (175, 178, 182), (62, 36, 22)
WOOD_SEEN = (58, 34, 22)            # the painted stock's mean colour
BORE_X, BORE_R, RIM_R = 0.56, 0.41, 0.47
HINGE = (-0.9, 1.6)                 # the hinge pin (y, z): the barrels' parts turn about it


def gun():
    """name: (vertices, triangles, colour, turns with the barrels)."""
    p = {}
    for s, n in ((-1, "left"), (1, "right")):
        p[n] = tube(fine([(0, s * BORE_X, 0, .60, .62), (2, s * .55, 0, .57, .58), (6, s * .52, 0, .5, .5), (14, s * .49, 0, .46, .46)])) + (BLUED, True)
    p["rib"] = tube(fine([(0, 0, .38, .22, .16, 4), (14, 0, .3, .16, .12, 4)]), 12) + (BLUED, True)
    p["bead"] = tube(fine([(13.6, 0, .42, .09, .12), (13.85, 0, .42, .09, .12)]), 10) + (BLUED, True)
    p["fore"] = tube(fine([(1.2, 0, -.42, 1.1, .75, 2.6), (7.5, 0, -.4, 1.0, .62, 2.4), (8.4, 0, -.3, .8, .4)])) + (WOOD, True)
    p["lump"] = tube(fine([(-.4, 0, -.95, .34, .42, 5), (1.5, 0, -.85, .34, .42, 5)]), 16) + (STEEL, True)     # the hinge's block
    p["receiver"] = tube(fine([(0, 0, -.35, 1.22, .98, 3.2), (-1.2, 0, -.36, 1.2, .97, 3), (-2.4, 0, -.42, 1.12, .93, 2.8),
                               (-3.0, 0, -.5, 1.04, .88, 2.6)]), 40) + (STEEL, False)
    p["stock"] = tube(fine([(-2.3, 0, -.46, 1.17, .95, 2.7), (-3.2, 0, -.55, 1.14, .93, 2.5), (-4.6, 0, -.8, .98, .86), (-6.2, 0, -1.15, .82, .86),
                            (-8, 0, -1.7, .86, 1.1), (-11, 0, -2.4, .95, 1.7), (-15, 0, -2.9, 1.0, 2.3)]), 40) + (WOOD, False)
    p["tang"] = tube(fine([(-1.6, 0, .42, .40, .22, 4), (-3.0, 0, .36, .36, .16, 4), (-5.0, 0, .0, .28, .14, 4)]), 12) + (STEEL, False)
    p["lever"] = tube(fine([(-1.1, 0, .60, .24, .07, 3), (-1.6, 0, .58, .30, .09, 3), (-3.0, .06, .44, .17, .09, 3), (-3.9, .1, .30, .22, .10, 3),
                            (-4.2, .12, .26, .12, .05, 3)]), 16) + (BRIGHT, False)
    return p


def plug(x, z, r, colour):
    """A thin disc on a chamber's mouth (turns with the barrels)."""
    return tube([(z, x, 0, r, r, 2), (z - 0.03, x, 0, r, r, 2)], 24) + (colour, True)


def chambers(loaded):
    """What the open breech shows: black bores, or the shells' brass heads with their primers."""
    p = {}
    for s in (-1, 1):
        k = "%d" % s
        p["rim" + k] = plug(s * BORE_X, -0.01, RIM_R + .05, (150, 154, 160))
        if loaded:
            p["brass" + k] = plug(s * BORE_X, -0.05, RIM_R, (205, 160, 74))
            p["seat" + k] = plug(s * BORE_X, -0.09, 0.17, (120, 92, 46))
            p["primer" + k] = plug(s * BORE_X, -0.13, 0.12, (214, 190, 140))
        else:
            p["bore" + k] = plug(s * BORE_X, -0.05, BORE_R, (9, 9, 11))
    return p


# --- drawing ----------------------------------------------------------------------------------------------------------------------
def rot(yaw, pitch, roll=0):
    """Degrees: yaw = the muzzle to the right, pitch = up, roll."""
    a, b, c = (math.radians(v) for v in (yaw, pitch, roll))
    ry = np.array(((math.cos(a), 0, math.sin(a)), (0, 1, 0), (-math.sin(a), 0, math.cos(a))))
    rx = np.array(((1, 0, 0), (0, math.cos(b), math.sin(b)), (0, -math.sin(b), math.cos(b))))
    rz = np.array(((math.cos(c), -math.sin(c), 0), (math.sin(c), math.cos(c), 0), (0, 0, 1)))
    return ry @ rx @ rz


PAINT = (rot(-7, 9), (2.8, -3.45, 14))      # the pose the picture was painted at: turn, where the breech is (inches from the eye: right, up,
                                            # ahead); another one needs the picture drawn again
BACK, ASIDE = 2.2, 1.04                     # every pose below is drawn this much further ahead, and further right / down


def posed(yaw, pitch, at):
    return rot(yaw, pitch), (at[0] * ASIDE, at[1] * ASIDE, at[2] + BACK)


READY = posed(-7, 9, (2.8, -3.45, 14))      # the ready pose


def opened(v, angle):
    """Barrel parts, the muzzles turned down by angle degrees about the hinge pin."""
    t = math.radians(angle)
    y, z = v[:, 1] - HINGE[0], v[:, 2] - HINGE[1]
    return np.stack((v[:, 0], HINGE[0] + y * math.cos(t) - z * math.sin(t), HINGE[1] + y * math.sin(t) + z * math.cos(t)), 1)


def seen(v, pose):
    return v @ pose[0].T + np.array(pose[1], float)


def project(v):
    z = np.maximum(v[..., 2], 0.4)
    return np.stack((CROSS[0] + FOCAL * v[..., 0] / z, CROSS[1] - FOCAL * v[..., 1] / z), -1)


def canvas_point(q, pose, angle=None):
    q = np.array([q], float)
    return project(seen(opened(q, angle) if angle is not None else q, pose))[0]


def raster(tri, z, w, h):
    """Triangles (n, 3, 2) in pixels with depths (n, 3) -> per pixel: depth, triangle (-1 none), its corners' weights."""
    zb, ti, bc = np.full((h, w), 1e9), np.full((h, w), -1), np.zeros((h, w, 3))
    for i in np.nonzero(z.min(1) > 0.8)[0]:
        t, zz = tri[i], z[i]
        x0, y0 = np.maximum(np.floor(t.min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int), (w - 1, h - 1))
        a, b, c = t
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if x1 < x0 or y1 < y0 or abs(d) < 1e-9:
            continue
        x, y = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
        u = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / d
        v = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / d
        s = np.s_[y0:y1 + 1, x0:x1 + 1]
        q = 1 / np.maximum((1 - u - v) / zz[0] + u / zz[1] + v / zz[2], 1e-9)
        m = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (q < zb[s])
        zb[s][m], ti[s][m] = q[m], i
        bc[s][m] = np.stack(((1 - u - v) / zz[0] * q, u / zz[1] * q, v / zz[2] * q), -1)[m]
    return zb, ti, bc


LIGHT = np.array((-.4, .7, -.5)) / np.linalg.norm((-.4, .7, -.5))


def joined(parts, pose, angle):
    """All parts in one: vertices as built, as seen, triangles, a colour per triangle."""
    built, view, tris, cols, n = [], [], [], [], 0
    for v, f, colour, turns in parts.values():
        built.append(v)
        view.append(seen(opened(v, angle) if turns else v, pose))
        tris.append(f + n)
        cols += [colour] * len(f)
        n += len(v)
    return np.concatenate(built), np.concatenate(view), np.concatenate(tris), np.array(cols, float)


def shade(view, tris):
    n = np.cross(view[tris[:, 1]] - view[tris[:, 0]], view[tris[:, 2]] - view[tris[:, 0]])
    return np.abs(n @ LIGHT) / np.maximum(np.linalg.norm(n, axis=1), 1e-9)


# --- the pictures -----------------------------------------------------------------------------------------------------------------
PIC_AT, PIC_SIZE, PIC = (98, 80), 152, 1024     # the painted square: its corner and side on the canvas, its pixels
STUDIO = " Plain flat light grey studio background, soft even light, no shadows on the background, sharp focus, photorealistic, highly detailed."
GLOVE = ("worn black leather fingerless glove, bare fingers, a strap with a small steel buckle at the wrist")
PAINTED = ("gun", "side")           # pictures of the gun itself, over its shape
PICTURES = {                        # name: (prompt, seed)
    "gun": ("Close up from above and behind of an old side-by-side double barrel shotgun pointing away from the camera to the upper left: two"
            " parallel polished blued steel barrels next to each other with a rib between them and long bright highlights, a plain worn"
            " polished silver steel receiver with a few fine scratches, a thin flat tapered steel top lever lying along a long flat steel tang,"
            " a dark brown walnut stock with fine wood grain coming toward the camera. No hands. Plain flat light grey studio background, sharp"
            " focus, photorealistic, highly detailed.", 2),
    "side": ("Side view of one old side-by-side double barrel shotgun lying flat, muzzle to the left, short blued steel barrels, plain worn"
             " polished steel receiver with two triggers inside a steel trigger guard, dark brown walnut fore-end and butt stock with fine wood"
             " grain, black butt plate." + STUDIO, 2),
    "hold": ("Close up photograph of a man's left hand gripping a thick vertical black steel tube, seen from the open side of the grip: the palm"
             " is behind the tube, his four bare fingers wrap around the back of the tube and curl over its right edge so the bare fingertips"
             " with fingernails press on the front of the tube, his bare thumb lies upward along the left edge of the tube. The forearm comes in"
             " from the left. He wears a " + GLOVE + ". Plain flat light grey studio background, soft even light, sharp focus,"
             " photorealistic, highly detailed.", 2),
    "shells": ("The back of a man's left hand, the forearm coming straight up from the bottom of the picture, holding two red plastic shotgun"
               " shells side by side between thumb and fingertips, both shells pointing to the left, their brass bases in the fingers. He"
               " wears a " + GLOVE + "." + STUDIO, 2),
    "grip": ("Close up from above and behind of a man's right hand gripping the dark walnut wrist of a shotgun stock that runs from the lower right to"
             " the upper left, his bare thumb lying across the top of the wood, bare fingertips curling round underneath on the left side. He"
             " wears a " + GLOVE + ". The forearm leaves to the lower right." + STUDIO, 1),
}


SIDE = (rot(-90, 0), (.4, 1.4, 60)), (30, 0), 160      # the pickup's view (muzzle left): pose, the square's corner and side on the canvas


def whole_gun():
    """The gun as it lies on the ground: with its butt plate, trigger guard and triggers."""
    p = gun()
    p["butt"] = tube([(-15, 0, -2.9, 1.0, 2.3, 2), (-15.4, 0, -2.95, 1.0, 2.3, 2)], 40) + ((24, 22, 22), False)
    p["guard"] = tube([(z, 0, y, .14, .13, 2) for z, y in ((-1.2, -1.25), (-1.5, -1.9), (-2.2, -2.3), (-3.2, -2.35), (-4.1, -2.1), (-4.8, -1.6))], 8) + (STEEL, False)
    for k, z in enumerate((-2.2, -3.1)):
        p["trigger%d" % k] = tube([(z, 0, -1.2, .1, .3, 2), (z - .2, 0, -1.7, .1, .3, 2)], 8) + (STEEL, False)
    return p


def depth_square(pose=PAINT, at=PIC_AT, size=PIC_SIZE, parts=None):
    """The shut gun as its picture sees it (PIC x PIC): raster's result, the joined parts."""
    j = joined(parts or gun(), pose, 0)
    p = (project(j[1]) - at) * PIC / size
    return raster(p[j[2]], j[1][j[2]][:, :, 2], PIC, PIC), j


def guides(name):
    """The gun's depth map and shaded render ("gun": the held view, "side": the pickup's), for ComfyUI: file paths."""
    (zb, ti, _), (_, view, tris, cols) = depth_square() if name == "gun" else depth_square(*SIDE, whole_gun())
    m = ti >= 0
    d = 1 / zb
    lo, hi = d[m].min(), np.percentile(d[m], 99.5)
    dep = np.where(m, 60 + 195 * np.clip((d - lo) / (hi - lo), 0, 1), 0)
    s = shade(view, tris)[:, None]
    im = np.full((PIC, PIC, 3), 190.0)
    im[m] = (cols * (.35 + .8 * s) + 200 * s ** 12 * (cols.min(1) > 50)[:, None]).clip(0, 255)[ti[m]]
    paths = os.path.join(REF, name + "_depth.png"), os.path.join(REF, name + "_shape.png")
    write_png(paths[0], np.repeat(dep.astype(int)[..., None], 3, 2).tolist())
    write_png(paths[1], im.astype(int).tolist())
    return paths


def load(name, draw=()):
    """A picture's pixels (RGBA float); drawn first if asked or missing. The hands are cut out (BiRefNet)."""
    path = os.path.join(REF, name + ".png")
    cut = path if name in PAINTED else path[:-4] + "_cut.png"
    if name in draw or not os.path.exists(path):
        import comfy
        os.makedirs(REF, exist_ok=True)
        text, seed = PICTURES[name]
        k = {}
        if name in PAINTED:
            depth, shape = guides(name)
            k = dict(control=depth, strength=0.8, source=shape, denoise=0.72)
        data = comfy.picture(text, seed=seed, **k)
        open(path, "wb").write(data)
    if not os.path.exists(cut) or (name in draw and name not in PAINTED):
        import comfy
        data = comfy.cutout(path)
        open(cut, "wb").write(data)
    return np.array(read_png(cut)[2], np.uint8).astype(float)


_SKIN = []


def skin():
    """The painted picture ready to project: its colours (spread outward over the background from the gun's outline) and its depths."""
    if not _SKIN:
        pic = load("gun")[..., :3]
        (zb, ti, _), _ = depth_square()
        inner = ndimage.binary_erosion(ti >= 0, iterations=5, border_value=1)
        near = ndimage.distance_transform_edt(~inner, return_distances=False, return_indices=True)
        pic = pic[near[0], near[1]]
        lum = pic.max(2, keepdims=True) / 255
        _SKIN.extend((pic * (1 - BRIGHT_DOWN * lum ** 3), zb))      # the receiver came out nearly white
    return _SKIN


def draw_gun(pose, angle=0, loaded=None, parts=None, painted=True):
    """The gun at a pose, OVER times the canvas: RGBA. angle = the barrels turned down; loaded: None shut (nothing drawn in the
    breech), False empty chambers, True shells in."""
    parts = dict(parts or gun())
    if loaded is not None:
        parts.update(chambers(loaded))
    built, view, tris, cols = joined(parts, pose, angle)
    zb, ti, bc = raster(project(view)[tris] * OVER, view[tris][:, :, 2], W * OVER, H * OVER)
    m = ti >= 0
    t = ti[m]
    out = np.zeros((H * OVER, W * OVER, 4))
    s = shade(view, tris)[t][:, None]
    col = cols[t] * (.4 + .7 * s)
    where = (built[tris[t]] * bc[m][..., None]).sum(1)      # on the gun as built
    wood = (cols[t] == WOOD).all(1)
    if painted:                                             # wood the picture doesn't show: its mean colour, with a grain along it
        x, y, z = where.T
        grain = np.sin(x * 9 + np.sin(z * .7) + 2 * np.sin(y * 3 + z * .35)) * .5 + np.sin(y * 23 + x * 17 + np.sin(z * 1.3) * 2) * .5
        col[wood] = (np.array(WOOD_SEEN) * (.62 + .5 * s) * (1 + .07 * grain[:, None]))[wood]
    if painted:
        pic, depth = skin()
        q = seen(where, PAINT)
        at = (project(q) - PIC_AT) * PIC / PIC_SIZE - .5
        x, y = np.round(at[:, 0]).astype(int), np.round(at[:, 1]).astype(int)
        ok = (x >= 0) & (y >= 0) & (x < PIC) & (y < PIC)
        x, y = x.clip(0, PIC - 1), y.clip(0, PIC - 1)
        ok &= q[:, 2] < ndimage.maximum_filter(np.where(depth > 1e8, 0, depth), 5)[y, x] + 0.12
        col[ok] = np.stack([ndimage.map_coordinates(pic[..., c], at[ok].T[::-1], order=1, mode="nearest") for c in range(3)], 1)
    out[m, :3], out[m, 3] = col, 255
    return out


def place(pic, k, turn, pic_pt, at, squash=1.0, narrow=1.0):
    """A picture on the OVER-sized canvas: k canvas pixels per picture pixel, turned (degrees, clockwise) about pic_pt, which goes to
    canvas point at. squash, narrow: the shares of its height and width kept (before the turn)."""
    t = math.radians(turn)
    r = np.array(((math.cos(t), -math.sin(t)), (math.sin(t), math.cos(t)))) @ np.diag((narrow, squash)) * k * OVER     # canvas (x, y down) <- picture
    inv = np.linalg.inv(r)
    off = np.asarray(pic_pt, float) - inv @ (np.asarray(at, float) * OVER)
    al = pic[..., 3:] / 255
    src = np.concatenate([pic[..., :3] * al, pic[..., 3:]], -1)
    s = max(0.0, 0.45 / (k * OVER) - 0.4)
    out = np.stack([ndimage.affine_transform(ndimage.gaussian_filter(src[..., c], s), inv[::-1, ::-1], offset=off[::-1],
                                             output_shape=(H * OVER, W * OVER), order=1) for c in range(4)], -1)
    out[..., :3] /= np.maximum(out[..., 3:] / 255, 1e-3)
    return out


def over(*layers):
    """Layers laid on each other, the first at the back."""
    out = np.zeros((H * OVER, W * OVER, 4))
    for a in layers:
        if a is None:
            continue
        al = a[..., 3:] / 255
        keep = out[..., 3:] / 255 * (1 - al)
        new = al + keep
        out[..., :3] = (a[..., :3] * al + out[..., :3] * keep) / np.maximum(new, 1e-3)
        out[..., 3:] = new * 255
    return out


BRIGHT_DOWN = 0.24                  # the painted steel's highlights this much darker
TONE = (1.08, 1.0)                 # gamma and level of the pictures' colours: the other weapons are drawn darker


def small(a, tone=TONE):
    """An OVER-sized picture as a sprite: averaged down, solid or not, sharpened, a dark outline."""
    h, w = a.shape[0] // OVER, a.shape[1] // OVER
    al = a[..., 3:] / 255
    p = np.concatenate([a[..., :3] * al, al], -1).reshape(h, OVER, w, OVER, 4).mean((1, 3))
    solid = p[..., 3] > 0.5
    col = p[..., :3] / np.maximum(p[..., 3:], 1e-3)
    col = 255 * (np.clip(col, 0, 255) / 255) ** tone[0] * tone[1]
    n = np.maximum(ndimage.gaussian_filter(solid.astype(float), 1), 1e-6)[..., None]
    blur = np.stack([ndimage.gaussian_filter(col[..., c] * solid, 1) for c in range(3)], -1) / n
    col = np.clip(col + 0.55 * (col - blur), 0, 255)
    edge = solid & ~ndimage.binary_erosion(solid, border_value=1)
    col[edge] *= 0.45
    out = np.zeros((h, w, 4))
    out[solid, :3], out[solid, 3] = col[solid], 255
    return out


# --- the hands --------------------------------------------------------------------------------------------------------------------
# Every point below is in the hand pictures' own pixels (1024 x 1024), so a new take (seed) needs them read off again.
SHELLS_CUT = 925                    # its forearm is cut square here, just past the strap
GRIP_K, GRIP_TURN, GRIP_AT, STOCK_AT = 0.26, 8, (545, 440), (0.2, 0.1, -4.5)   # the thumb's root: on top of the stock's wrist
# the right hand's outline in its picture (the stock behind it is cut away with the rest): thumb, back of the hand, a short wrist
GRIP_OUTLINE = ((498, 384), (516, 377), (538, 382), (572, 405), (602, 398), (642, 414), (690, 452), (745, 466), (788, 532), (816, 586),
                (842, 655), (868, 702), (912, 738), (912, 760), (946, 800), (764, 948), (728, 906), (690, 908), (672, 872), (655, 822),
                (604, 788), (590, 752), (566, 738), (612, 700), (624, 640), (612, 560), (596, 520), (552, 474), (520, 446), (500, 420))
SHELLS_K, SHELLS_TIP = 0.2, (481, 246)        # mirrored picture: the middle between the two shells' ends
SHELLS = (((408, 236), (468, 236), (472, 398), (480, 438), (434, 444), (438, 425), (430, 385), (412, 360)),     # their outlines
          ((505, 236), (567, 236), (558, 350), (554, 380), (557, 400), (554, 426), (562, 437), (545, 446), (484, 440), (484, 428), (496, 400)))
HULL = 150                          # the hulls' length in it (picture pixels): what goes into the chambers


def polygon(points, shape):
    """Mask of the pixels inside a polygon (even-odd)."""
    y, x = np.mgrid[0:shape[0], 0:shape[1]] + .5
    m = np.zeros(shape, bool)
    for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
        if y0 != y1:
            m ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    return m


# "hold": the tube's edges in it (what the gun's edges take the place of) and how far up the hand holds; canvas pixels per picture pixel;
# the hand is seen along the barrels, so shorter (squash); the palm this much further under the gun, the fingers'
# width kept (wrapped round, they are seen end on) and how much further out they are; the wrist's cut line (two points along the strap)
# and how much skin stays past it
HOLD_LEFT, HOLD_RIGHT, HOLD_Y, HOLD_K, HOLD_SQUASH = 486, 656, 560, 0.15, 0.85
HOLD_UNDER, HOLD_NARROW, HOLD_OUT = 4, 0.55, 2
HOLD_Z = 2.3                        # where on the barrels the fingertips are (inches from the breech: lower would be on the receiver)
HOLD_PALM = 0.5                     # and the palm with the thumb: lower, so the thumb stays well clear of the muzzle and its flash
HOLD_LIMIT = 75                     # the hand turns with the barrels at most this far (degrees): the wrist's reach
HOLD_CUT, HOLD_STUB = ((190, 590), (330, 820)), 80


def hold_hand():
    """The gripping hand's two pieces: the palm with the thumb (behind the gun), the fingertips (in front). The cutout keeps the glove and
    the tube only, so the skin is found by its colour."""
    rgb = np.array(read_png(os.path.join(REF, "hold.png"))[2], float)[..., :3]
    glove = load("hold")[..., 3] > 127
    y, x = np.mgrid[0:PIC, 0:PIC]
    skin = ndimage.binary_opening(rgb[..., 0] - rgb[..., 2] > 22, iterations=2)
    lab, n = ndimage.label(skin)
    skin = np.isin(lab, 1 + np.nonzero(ndimage.sum(skin, lab, range(1, n + 1)) > 1500)[0])
    skin = ndimage.binary_fill_holes(ndimage.binary_closing(skin, iterations=4))
    (x0, y0), (x1, y1) = HOLD_CUT
    past = ((x - x0) * (y0 - y1) + (y - y0) * (x1 - x0)) / math.hypot(x1 - x0, y1 - y0)
    palm = ((glove & (y > 285)) | skin) & (x < HOLD_LEFT) & (past < HOLD_STUB)
    tips = (skin & (x > HOLD_LEFT)) | (glove & (x > HOLD_RIGHT + 2) & (y > 600) & (y < 780))
    out = []
    for m in (palm, tips):
        lab, n = ndimage.label(m)
        m = np.isin(lab, 1 + np.nonzero(ndimage.sum(m, lab, range(1, n + 1)) > 1500)[0])
        out.append(np.dstack([rgb, m * 255.0]))
    return out


def edges(pose, angle, z):
    """The gun's near and far edge, z inches up the barrels (canvas points)."""
    a = np.linspace(0, 2 * math.pi, 48)
    ring = [np.stack((s * .53 + .52 * np.cos(a), .52 * np.sin(a)), 1) for s in (-1, 1)] + [np.stack((1.02 * np.cos(a), -.41 + .66 * np.sin(a)), 1)]
    ring = np.concatenate(ring)
    pts = project(seen(opened(np.column_stack((ring, np.full(len(ring), z))), angle), pose))
    way = canvas_point((0, 0, HOLD_Z + 2), pose, angle) - canvas_point((0, 0, HOLD_Z - 2), pose, angle)
    far = np.array((-way[1], way[0])) / np.linalg.norm(way)         # across, to the right of the barrels' way
    mid, d = pts.mean(0), (pts - pts.mean(0)) @ far
    return mid + far * d.min(), mid + far * d.max(), far


def holding(pose, angle, pieces):
    """The gripping hand on the barrels: its layer behind the gun and the one in front, each lying along its edge."""
    _, away, far = edges(pose, angle, HOLD_Z)
    near = edges(pose, angle, HOLD_PALM)[0]
    turns = []
    for a, b in zip(edges(pose, angle, HOLD_Z - 2)[:2], edges(pose, angle, HOLD_Z + 2)[:2]):
        turns.append(-max(-HOLD_LIMIT, min(HOLD_LIMIT, math.degrees(math.atan2(a[0] - b[0], a[1] - b[1])))))
    return (place(pieces[0], HOLD_K, turns[0], (HOLD_LEFT, HOLD_Y), near + far * HOLD_UNDER, HOLD_SQUASH),
            place(pieces[1], HOLD_K, turns[1], (HOLD_RIGHT, HOLD_Y), away + far * HOLD_OUT, HOLD_SQUASH, HOLD_NARROW))


def grip_hand():
    a = load("grip")
    a[~polygon(GRIP_OUTLINE, a.shape[:2])] = 0
    return a


def shell_hands():
    """The left hand with the shells (mirrored: drawn as a right one), the same without them, and the mask of the shells and all
    above the fingers."""
    a = load("shells")[:, ::-1].copy()
    a[SHELLS_CUT:] = 0
    y = np.mgrid[0:PIC, 0:PIC][0]
    shells = polygon(SHELLS[0], a.shape[:2]) | polygon(SHELLS[1], a.shape[:2])
    a[(y < SHELLS_TIP[1])] = 0                              # the rounded ends: flat, like a folded crimp
    bare = a.copy()
    bare[shells] = 0
    bare[shells & (y > 392)] = (22, 21, 21, 255)            # the palm behind the shells' heads: shadowed leather
    hulls = shells | (y < 320)
    return a, bare, hulls


# --- the frames -------------------------------------------------------------------------------------------------------------------
KICK = posed(-7, 16, (2.8, -3.0, 13.4))         # the shot
# the reload, SVOB: (yaw, pitch), the breech's place, the barrels open (degrees), chambers (None shut, False empty, True loaded),
# the left hand on the fore-end (None = away: the reload's shells come in the overlay SVOG)
RELOAD = {
    "A": ((-10, 11), (2.7, -3.1, 14), 0, None, None),
    "B": ((-15, 10), (2.65, -2.8, 14), 14, False, None),            # the lever opens it: the barrels drop ...
    "C": ((-20, 10), (2.6, -2.5, 14), 29, False, None),
    "D": ((-22, 9), (2.6, -2.35, 14), 37, False, None),             # ... snapped down: the spent shells fly out
    "E": ((-21, 13), (2.5, -2.3, 14), 36, False, None),
    "F": ((-18, 27), (2.1, -2.25, 14), 37, False, None),            # tipped up: the empty chambers toward the eye
    "G": ((-15, 40), (1.75, -2.2, 14), 37, False, None),
    "H": ((-15, 40), (1.75, -2.2, 14), 37, True, None),             # two fresh ones in
    "I": ((-15, 28), (2.2, -2.3, 14), 28, True, None),              # the barrels snapped up ...
    "J": ((-11, 17), (2.6, -2.6, 14), 10, True, None),
    "K": ((-7, 16), (2.75, -2.6, 13.6), 0, None, True),             # ... shut: the jolt, the left hand back on the fore-end
    "L": ((-7, 12), (2.8, -3.1, 14), 0, None, True),
}
SPENT_FAR = 1.3                     # the spent shells this much further off than the breech: the size of the fresh ones in the hand
EJECT, LOAD = "D", "G"              # the frames the overlays' points are taken from: the spent shells', the other hand's
SHELLS_TURN = 6                    # the hand with the shells, clockwise
FLASH_PX = 78


def flash_layer(at):
    """Jane's muzzle flash picture, its middle at a canvas point: brightness = alpha."""
    rgb = np.array(read_png(FLASH_SRC)[2], float)[..., :3]
    al = np.clip((rgb.max(2) - 24) * 1.5, 0, 255)
    ys, xs = np.nonzero(al > 40)
    mid = np.average(xs, weights=al[ys, xs]), np.average(ys, weights=al[ys, xs])
    return place(np.dstack([rgb, al]), FLASH_PX / np.ptp(xs), 0, mid, at)


def held(pose, angle, loaded, left, hands, back=None):
    """One frame: the left hand (left: gripping the fore-end or not there),
    the gun, the right hand on the stock."""
    under = tips = None
    if left:
        under, tips = holding(pose, angle, hands[1])
    right = place(hands[0], GRIP_K, GRIP_TURN, GRIP_AT, canvas_point(STOCK_AT, pose))
    return over(back, under, draw_gun(pose, angle, loaded), tips, right)


def shell():
    """A spent shell: brass head, red hull, burnt open end; its middle at the origin, along z."""
    return {"head": tube(fine([(-1.3, 0, 0, .43, .43), (-.75, 0, 0, .43, .43)]), 18) + ((205, 160, 74), False),
            "hull": tube(fine([(-.75, 0, 0, .39, .39), (1.3, 0, 0, .39, .39)]), 18) + ((176, 30, 26), False),
            "end": tube([(1.3, 0, 0, .3, .3, 2), (1.33, 0, 0, .3, .3, 2)], 14) + ((40, 14, 12), False)}


def frame(job):
    """One held sprite, for build's workers: (pose, angle, chambers, left hand, flash)."""
    pose, angle, loaded, turn, fired = job
    if not _HANDS:
        _HANDS.extend((grip_hand(), hold_hand()))
    back = flash_layer(canvas_point((0, 0, 14.6), pose)) if fired else None
    return small(held(pose, angle, loaded, turn, _HANDS, back))


_HANDS = []
WORKERS = min(6, max(1, (os.cpu_count() or 2) - 2))


def build(sheet_path=None, draw=()):
    for name in PICTURES:                                   # drawn here, before the workers read them
        if name in draw or not os.path.exists(os.path.join(REF, name + ".png")):
            load(name, draw)
    jobs = {"SVOAA0": (READY, 0, None, True, False), "SVOAB0": (KICK, 0, None, True, True)}
    for f, (turn, at, angle, loaded, hand) in RELOAD.items():
        jobs["SVOB%s0" % f] = (posed(*turn, at), angle, loaded, hand, False)
    with ProcessPoolExecutor(WORKERS) as pool:
        out = dict(zip(jobs, pool.map(frame, jobs.values())))
    points = {}
    for f in (EJECT, LOAD):
        turn, at, angle = RELOAD[f][:3]
        points[f] = [canvas_point((s * BORE_X, 0, -.1), posed(*turn, at), angle) for s in (-1, 1)]
    mouths, mid = points[EJECT], sum(points[LOAD]) / 2
    eye = np.array(((mouths[0][0] - CROSS[0]) / FOCAL, (CROSS[1] - mouths[0][1]) / FOCAL, 1)) * (15 + BACK) * SPENT_FAR
    for i, f in enumerate("ABCD"):
        out["SVOE%s0" % f] = small(draw_gun((rot(35, 40 + 90 * i), eye), parts=shell(), painted=False))
    full, bare, hulls = shell_hands()
    y = np.mgrid[0:PIC, 0:PIC][0]
    for f, inside in (("A", 0), ("B", HULL // 2), ("C", HULL)):         # the hulls' part already in the chambers isn't drawn
        a = (bare if f == "C" else full).copy()
        a[hulls & (y < SHELLS_TIP[1] + inside)] = 0
        out["SVOG%s0" % f] = small(place(a, SHELLS_K, SHELLS_TURN, (SHELLS_TIP[0], SHELLS_TIP[1] + inside), mid))
    for lump, a in out.items():
        save(lump, a, GRAB)
    out["SVOIA0"] = pickup()
    save("SVOIA0", out["SVOIA0"], None)
    print("SVOIA0's size (gen_textures SPRITES / TEXTURES.txt):", out["SVOIA0"].shape[1::-1])
    print("MOUTH_X / _Y, LOWER_X / _Y (the left and right chamber in SVOB %s; canvas pixels)" % EJECT, *[m.round(1) for m in mouths])
    if sheet_path:
        sheet(sheet_path, [out[k] for k in out if k != "SVOIA0"])
    return out


PICKUP_W = 138


def pickup():
    """SVOI A: the whole gun on its side, muzzle left, PICKUP_W wide: its painted side view, inside the shape's outline."""
    pic = load("side")
    (_, ti, _), _ = depth_square(*SIDE, whole_gun())
    pic[..., :3] *= 1 - BRIGHT_DOWN * (pic[..., :3].max(2, keepdims=True) / 255) ** 3
    pic[..., 3] = np.where(ti >= 0, 255, 0)
    ys, xs = np.nonzero(ti >= 0)
    k = (PICKUP_W - 2) / (np.ptp(xs) + 1)
    a = small(place(pic, k, 0, (xs.min(), ys.min()), (1, 1)))
    return a[:int(np.nonzero(a[..., 3].any(1))[0].max()) + 2, :PICKUP_W]


def save(lump, a, grab):
    q = [[tuple(int(v) for v in px) for px in row] for row in np.clip(np.round(a), 0, 255).astype(int)]
    write_png(sprite_path(lump), q, alpha=True, grab=grab)


def sheet(path, pics, cols=5):
    rows = -(-len(pics) // cols)
    o = np.full((rows * H, cols * W, 3), 84.0)
    for i, p in enumerate(pics):
        s = np.s_[i // cols * H:i // cols * H + H, i % cols * W:i % cols * W + W]
        al = p[..., 3:] / 255
        o[s] = p[..., :3] * al + o[s] * (1 - al)
    write_png(path, o.astype(int).tolist())


if __name__ == "__main__":
    args = sys.argv[1:]
    redo = ()
    if "--draw" in args:
        redo = tuple(a for a in args[args.index("--draw") + 1:] if a in PICTURES) or tuple(PICTURES)
    build(args[args.index("--sheet") + 1] if "--sheet" in args else None, redo)
