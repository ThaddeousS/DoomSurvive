"""The held pistol's sprites (sprites/pistol/): a dark steel semi-automatic (bright hammer, steel beavertail, green night sights) seen
from right behind, in two hands in the shotgun's black fingerless gloves with a buckled strap. The look follows
references/pistol/new_pistol.jpg (a reference only, never a source; its gloves aren't used).

  python tools/make/make_pistol.py [--sheet FILE.png] [--draw [NAME ...]]
--draw has ComfyUI draw the pictures again (PICTURES' names, default all; drawn anyway when missing). numpy + scipy; the pictures are in
references/sprites/pistol/ (git-ignored).

Everything shown is a ComfyUI picture, taken off its plain grey background (key()), placed on the shotgun's canvas and finished by
make_shotgun.py's own code (place, over, small), in the shotgun's glove wording: both weapons' hands are the same.
  hands   both hands round a pistol from behind, over a rough shape built here (pistol(), grips(): a depth map and a shaded render).
          Only its right hand with the grip is used (NEAR): ComfyUI draws a muzzle on its slide, and its left hand sits too high
  cup     the left hand, palm up under an upright bar: the grip's end stands in its palm, all of it behind the right hand, which hides
          its fingers
  rear    the pistol alone, the same view of the same shape: the slide, hammer and tail
  turn    the right hand with the pistol half turned; side: turned all the way, its slide a layer of its own (SLIDE)
  mag     the left hand with a magazine; rack: the left hand over a bar (the slide)
  pickup  the pistol lying on the ground

Frames (SurvPistol): SVPS A ready, B the shot (the slide back, Jane's muzzle flash picture). The reload, SVPR A-H: A = SVPS A, B the left
hand gone, C half turned, D-F on its side, G the magazine out, H the slide pulled back. SVPM A-B the magazine dropping out. The left hand:
SVPH A with a magazine at the grip's bottom, C that magazine alone (drawn behind the gun), B on the slide. SVPG A the pickup.
Every held one is on the shotgun's canvas with its offsets, so the points and ways printed (for SurvPistol's consts) are canvas pixels.
Every point below is in the pictures' own pixels (1024 x 1024): a new take (seed) needs them read off again.
"""
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
import make_shotgun as gun  # noqa: E402
from pngio import read_png, write_png  # noqa: E402

REF = os.path.join(toolpaths.ROOT, "references", "sprites", "pistol")
PIC = gun.PIC

# --- the pictures -----------------------------------------------------------------------------------------------------------------
STUDIO, GLOVE = gun.STUDIO, gun.GLOVE
SHOWN = "matte black steel semi-automatic pistol with a bright steel hammer and a steel beavertail"
PICTURES = {                        # name: (prompt, seed[, depth guide, source, control strength, denoise])
    "hands": ("First person view, exactly from behind, of a black semi-automatic pistol aimed straight away from the camera: the flat matte black"
              " rear end of the slide with a round firing pin hole, a serrated bright steel hammer below it, a steel beavertail, a rear sight on"
              " top with two small glowing green dots, the front sight behind it. A man holds it in a firm two-handed grip: his right hand round"
              " the grip, his left hand wrapped over it from the left, the bare thumbs lying forward along the left side, the bare fingertips of"
              " the left hand curled round on the right. Both hands wear a " + GLOVE + ". The bare forearms leave to the lower left and lower"
              " right." + STUDIO, 1, "hands", 0.6, 0.9),
    "rear": ("The rear end of a black steel semi-automatic pistol seen exactly from behind, pointing straight away from the camera: a dark"
             " gunmetal slide rear with bevelled edges, brushed metal highlights along the edges and worn corners, a small round firing pin hole,"
             " below it a serrated bright steel hammer standing up, a curved polished steel beavertail tang, small steel safety levers either"
             " side, on top a black rear sight with a notch and two glowing green dots, black textured grip below. No hands." + STUDIO,
             2, "rear", 0.75, 0.6),
    "cup": ("First person view of a man's own left hand held palm up in front of him, the forearm coming from the lower left corner, his hand"
            " cupped round the bottom end of a thick upright black cylinder standing in his palm, his bare thumb wrapped up round the left side"
            " of the cylinder, his bare fingers wrapped round the far side with the fingertips curling back on the right side. The hand wears a "
            + GLOVE + "." + STUDIO, 2),
    "turn": ("First-person shooter video game viewmodel, black pistol seen from behind and a little from the left, muzzle pointing away to the"
             " upper left, bright steel hammer, a man's right hand in a " + GLOVE + ", bare fingertips curled round the grip, plain light grey"
             " background, photorealistic, sharp focus.", 2),
    "side": ("Left side view of a " + SHOWN + ", muzzle pointing to the upper left, held in a man's right hand, his bare fingertips curled round"
             " the front of the grip, thumb along the frame, the magazine's base plate at the bottom of the grip. The hand wears a " + GLOVE +
             ". The bare forearm leaves to the lower right." + STUDIO, 2),
    "mag": ("The back of a man's left hand, the forearm coming straight up from the bottom of the picture, holding one black steel pistol"
            " magazine upright by its lower end between thumb and fingers, the top of the magazine with a brass cartridge pointing up. He wears"
            " a " + GLOVE + "." + STUDIO, 3),
    "rack": ("Close up of a man's left hand gripping a horizontal black steel bar from the front: the back of his hand faces the camera, his"
             " fingers go over the top of the bar and disappear behind it, his thumb points right along the bar. The hand wears a " + GLOVE +
             ". The bare forearm comes from the lower left corner." + STUDIO, 1),
    "pickup": ("Left side view of one " + SHOWN + " with a black textured grip lying flat, muzzle to the left, the whole pistol in the picture,"
               " no hands." + STUDIO, 1),
}


# --- the shape the first two are drawn over (inches: x right, y up, z ahead, the slide's rear at z 0) -----------------------------
BLACK, STEEL, LEATHER, SKIN = (50, 52, 57), (150, 152, 156), (30, 28, 27), (205, 150, 125)
VIEW = (gun.rot(0, 3), (0, -1.3, 20)), 2750, (512, 130)         # pose, focal length, the view's centre (picture pixels)


def limb(points, n=22):
    """A rounded tube through points (x, y, z, radius)."""
    p = np.array(points, float)
    q = [p[-1]]
    for a, b in zip(p[-2::-1], p[:0:-1]):
        k = max(2, int(np.linalg.norm(a[:3] - b[:3]) / .2))
        q += [b + (a - b) * (i + 1) / k for i in range(k)]
    q = np.array(q[::-1])
    c, r = q[:, :3], q[:, 3]
    for _ in range(4):
        c[1:-1] = (c[:-2] + 2 * c[1:-1] + c[2:]) / 4
    d = np.gradient(c, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    caps = np.radians((20, 40, 60, 80))
    rings = ([(c[0] - d[0] * r[0] * math.sin(t), r[0] * math.cos(t), d[0]) for t in caps[::-1]] + list(zip(c, r, d))
             + [(c[-1] + d[-1] * r[-1] * math.sin(t), r[-1] * math.cos(t), d[-1]) for t in caps])
    v, f = [], []
    a = np.arange(n) * 2 * math.pi / n
    for at, rad, way in rings:
        s = np.cross(way, (0, 1, .01))
        s = s / np.linalg.norm(s) if np.linalg.norm(s) > .2 else np.array((1., 0, 0))
        v.append(at + rad * (np.outer(np.cos(a), s) + np.outer(np.sin(a), np.cross(s, way))))
    for j in range(len(rings) - 1):
        for i in range(n):
            k, m = j * n + i, j * n + (i + 1) % n
            f += [(k, m, k + n), (m, m + n, k + n)]
    m = len(rings) * n
    for e, j in enumerate((0, len(rings) - 1)):
        v.append(rings[j][0][None])
        f += [(m + e, j * n + i, j * n + (i + 1) % n) for i in range(n)]
    return np.concatenate(v), np.array(f)


def ball(centre, radii, n=28):
    v, f = gun.tube([(math.sin(a), 0, 0, math.cos(a) + 1e-3, math.cos(a) + 1e-3, 2) for a in np.linspace(-math.pi / 2, math.pi / 2, n)], n)
    return v * np.array(radii) + np.array(centre), f


def pistol():
    """name: (vertices, triangles, colour, False), as make_shotgun's parts."""
    t, fine, p = gun.tube, gun.fine, {}
    p["slide"] = t(fine([(0, 0, .02, .56, .6, 6), (7.4, 0, .02, .56, .6, 6)]), 40) + (BLACK, 0)
    p["frame"] = t(fine([(.25, 0, -.75, .42, .3, 6), (6.8, 0, -.72, .42, .28, 6)]), 30) + (BLACK, 0)
    p["plate"] = t([(-.03, 0, 0, .42, .46, 5), (-.05, 0, 0, .42, .46, 5)], 30) + ((78, 80, 86), 0)
    p["pin"] = t([(-.09, 0, .16, .12, .12, 2), (-.1, 0, .16, .12, .12, 2)], 16) + ((15, 15, 16), 0)
    p["hammer"] = t(fine([(-.62, 0, -.2, .22, .1, 5), (-.45, 0, -.2, .22, .2, 5), (-.1, 0, -.36, .22, .34, 5), (.2, 0, -.5, .22, .25, 5)]), 14) + (STEEL, 0)
    p["tail"] = t(fine([(-.85, 0, -.88, .26, .07, 3), (-.3, 0, -.85, .4, .16, 3), (.4, 0, -.95, .42, .35, 4)]), 20) + (STEEL, 0)
    p["ramp"] = t([(.15, 0, .66, .42, .09, 6), (.75, 0, .66, .42, .07, 6)], 16) + (BLACK, 0)
    p["bead"] = t([(6.9, 0, .7, .07, .14, 6), (7.1, 0, .7, .07, .14, 6)], 10) + (BLACK, 0)
    for s in (-1, 1):
        p["lever%d" % s] = t([(.5, s * .64, -.5, .12, .11, 4), (1.4, s * .64, -.42, .1, .09, 4)], 12) + ((120, 122, 126), 0)
        p["ear%d" % s] = t([(.15, s * .27, .78, .15, .15, 7), (.45, s * .27, .78, .15, .15, 7)], 16) + (BLACK, 0)
        p["dot%d" % s] = t([(.13, s * .27, .8, .07, .07, 2), (.11, s * .27, .8, .07, .07, 2)], 12) + ((60, 240, 90), 0)
    v, f = t([(y, 0, -(1 + .22 * (y + .8)), .55, .95, 3.5) for y in np.linspace(-.8, -4.1, 16)], 30)
    p["grip"] = np.stack((v[:, 0], v[:, 2], -v[:, 1]), 1), f, BLACK, 0
    return p


def grips():
    """The two hands round it, as balls and tubes."""
    p = {
        "palm": ball((.75, -2.05, .55), (.95, 1.5, 1.5)) + (LEATHER, 0),
        "web": limb([(.9, -1.5, -.35, .62), (.35, -1.28, -.55, .45), (-.35, -1.3, -.2, .42), (-.72, -1.35, .7, .4)]) + (LEATHER, 0),
        "thumb": limb([(-.75, -1.35, .8, .36), (-.8, -1.2, 1.8, .35), (-.78, -1.15, 2.7, .3)]) + (SKIN, 0),
        "heel": ball((.65, -2.7, -.15), (.95, 1.15, .95)) + (LEATHER, 0),
        "wrist": limb([(1.0, -2.5, -.1, 1.15), (1.7, -3.3, -1.1, 1.05), (2.05, -3.7, -1.7, 1.05)]) + (LEATHER, 0),
        "strap": limb([(1.85, -3.47, -1.35, 1.15), (2.05, -3.7, -1.7, 1.15)]) + (LEATHER, 0),
        "arm": limb([(2.05, -3.7, -1.7, .95), (4.2, -6.2, -5.5, 1.15)]) + (SKIN, 0),
        "palm2": ball((-1.05, -2.45, 1.3), (.85, 1.45, 1.5)) + (LEATHER, 0),
        "root2": limb([(-1.15, -2.0, .6, .55), (-1.12, -1.45, 1.6, .46), (-1.02, -1.05, 2.4, .4)]) + (LEATHER, 0),
        "thumb2": limb([(-1.0, -1.0, 2.5, .35), (-.9, -.75, 3.6, .33), (-.82, -.62, 4.3, .29)]) + (SKIN, 0),
        "heel2": ball((-.65, -3.0, .4), (1.05, 1.15, .95)) + (LEATHER, 0),
        "wrist2": limb([(-1.2, -2.9, .4, 1.1), (-2.0, -3.75, -.7, 1.02), (-2.4, -4.2, -1.3, 1.02)]) + (LEATHER, 0),
        "strap2": limb([(-2.2, -3.97, -.98, 1.12), (-2.4, -4.2, -1.3, 1.12)]) + (LEATHER, 0),
        "arm2": limb([(-2.4, -4.2, -1.3, .92), (-4.8, -6.9, -5.5, 1.15)]) + (SKIN, 0)}
    for k in range(4):
        y = -1.55 - .72 * k
        p["finger%d" % k] = limb([(-.6, y - .2, 3.1, .4), (.6, y - .1, 3.3, .42), (1.5, y, 2.7, .4)]) + (LEATHER, 0)
        p["tip%d" % k] = limb([(1.55, y, 2.6, .37), (1.78, y + .02, 1.9, .35), (1.75, y + .05, 1.2, .32)]) + (SKIN, 0)
    return p


def guides(name):
    """The shape's depth map and shaded render ("rear": the pistol, "hands": with the hands), for ComfyUI: file paths."""
    pose, focal, mid = VIEW
    parts = pistol()
    if name == "hands":
        parts.update(grips())
    _, view, tris, cols = gun.joined(parts, pose, 0)
    z = np.maximum(view[:, 2], .4)
    p = np.stack((mid[0] + focal * view[:, 0] / z, mid[1] - focal * view[:, 1] / z), -1)
    zb, ti, _ = gun.raster(p[tris], view[tris][:, :, 2], PIC, PIC)
    m = ti >= 0
    d = 1 / zb
    lo, hi = np.percentile(d[m], 1), np.percentile(d[m], 99)
    s = gun.shade(view, tris)[:, None]
    im = np.full((PIC, PIC, 3), 200.0)
    im[m] = (cols * (.4 + .8 * s) + 90 * s ** 10).clip(0, 255)[ti[m]]
    im = ndimage.gaussian_filter(im, (1.5, 1.5, 0))
    dep = ndimage.gaussian_filter(np.where(m, 50 + 205 * np.clip((d - lo) / (hi - lo), 0, 1), 0), 1.2)
    paths = os.path.join(REF, name + "_depth.png"), os.path.join(REF, name + "_shape.png")
    write_png(paths[0], np.repeat(dep.astype(int)[..., None], 3, 2).tolist())
    write_png(paths[1], im.astype(int).tolist())
    return paths


def draw(name):
    import comfy
    os.makedirs(REF, exist_ok=True)
    text, seed, *guide = PICTURES[name]
    k = {}
    if guide:
        depth, shape = guides(guide[0])
        k = dict(control=depth, strength=guide[1], source=shape, denoise=guide[2])
    data = comfy.picture(text, seed=seed, **k)
    path = os.path.join(REF, name + ".png")
    open(path, "wb").write(data)
    if name == "pickup":
        data = comfy.cutout(path)
        open(os.path.join(REF, "pickup_cut.png"), "wb").write(data)


# --- off the background -----------------------------------------------------------------------------------------------------------
def key(name):
    """A picture without its plain light grey background (RGBA float): what is darker than it, or has a colour; small gaps closed, the
    trigger guard's stays."""
    rgb = np.array(read_png(os.path.join(REF, name + ".png"))[2], float)[..., :3]
    border = np.concatenate((rgb[:40].reshape(-1, 3), rgb[:, :12].reshape(-1, 3)))
    base = np.median(border, 0)
    m = (rgb.mean(2) < base.mean() - 45) | ((rgb[..., 0] - rgb[..., 2]) - (base[0] - base[2]) > 22)
    m = ndimage.binary_closing(ndimage.binary_opening(m, iterations=1), iterations=2, border_value=0) | m
    lab, n = ndimage.label(~m)
    size = ndimage.sum(~m, lab, range(1, n + 1))
    m |= np.isin(lab, 1 + np.nonzero(size < 1500)[0])
    lab, n = ndimage.label(m)
    size = ndimage.sum(m, lab, range(1, n + 1))
    m = np.isin(lab, 1 + np.nonzero(size > 1500)[0])
    m = ndimage.binary_erosion(m, border_value=1)                   # the rim has the background's light in it
    return np.dstack([rgb, m * 255.0])


def inside(points):
    return gun.polygon(tuple(points), (PIC, PIC))


def only(a, mask):
    out = a.copy()
    out[~mask] = 0
    return out


STUB = 7                            # the skin left past a glove's cuff (canvas pixels): no forearm


def armless(a, arm, k):
    """Without the forearm: arm = its outline: the cuff's rim (or straight across it), then points outside the picture (k = the picture's scale)."""
    big = 60
    y, x = np.mgrid[0:PIC + 2 * big, 0:PIC + 2 * big] - big + .5
    m = np.zeros(y.shape, bool)
    for (x0, y0), (x1, y1) in zip(arm, arm[1:] + arm[:1]):
        if y0 != y1:
            m ^= ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
    past = ndimage.distance_transform_edt(m)[big:-big, big:-big]
    return only(a, past < STUB / k)


# "hands": the right hand with the grip; its palm and its thumb, moved left on the gun; the forearm
NEAR = ((372, 470), (380, 445), (400, 437), (440, 440), (480, 435), (530, 430), (560, 438), (590, 454), (612, 465), (628, 462), (655, 440), (690, 440),
        (725, 455), (755, 510), (805, 590), (870, 690), (910, 720), (1024, 850), (1024, 1024), (690, 1024), (630, 910), (632, 880), (592, 846), (580, 890),
        (445, 890), (442, 830), (455, 790), (450, 750), (425, 742), (410, 720), (410, 690), (400, 665), (398, 630), (408, 604), (408, 590), (402, 560), (404, 535), (413, 521), (395, 508),
        (378, 492))
PALM = ((560, 430), (1024, 430), (1024, 1024), (690, 1024), (630, 910), (600, 850), (592, 800), (585, 740), (565, 680), (545, 600), (520, 570), (500, 530))
THUMB = ((360, 425), (520, 425), (560, 430), (560, 520), (500, 530), (452, 530), (420, 522), (395, 512), (360, 500))
PALM_IN = 64                        # so far left (picture pixels): the gun flush with the palm and the knuckle, no gap right of the frame
RIGHT_ARM = ((976, 855), (742, 1008), (742, 1070), (1070, 1070), (1070, 855))
GRIP_END = 780                      # the grip's end in the left hand
# "cup": the left hand without the bar and the fingers, the shadowed leather where the bar was and beside the thumb, its forearm
CUP = ((280, 420), (492, 420), (492, 560), (600, 600), (660, 660), (720, 720), (720, 1024), (250, 1024))
CUP_SHADE = ((470, 500), (492, 470), (600, 470), (600, 690), (500, 690), (428, 628), (445, 590), (462, 545))
CUP_ARM = ((297, 836), (320, 848), (400, 874), (440, 888), (510, 925), (535, 950), (535, 1070), (-50, 1070), (-50, 836))
CUP_K = 0.2
CUP_SEAT, CUP_AT = (555, 677), (535, 770)       # the bar's end in the palm, and the point of the grip in "hands" it goes on
REAR_END = 470                      # "rear" is used down to here: its tail, over the web of the thumb
REAR_GAIN = 1.3                     # ... lighter: its steel is the darkest of the pictures
HANDS_K = 0.19                      # canvas pixels per picture pixel
SIGHT, SIGHT_AT = (512, 135), (110, 77)     # the front sight's top and where it is on the canvas (x: the crosshair's)
RECOIL, SLIDE_BIG = 1.05, 1.1       # the shot: all of it nearer, the slide more so (it has run back)

SIDE_ARM = ((1010, 728), (985, 745), (955, 780), (915, 830), (880, 890), (850, 945), (850, 1070), (1070, 1070), (1070, 728))
SIDE_K = 0.205
SEAT, SEAT_AT = (575, 836), (128, 172)      # the magazine's base plate in "side", and where it is on the canvas
UP = 15                             # the grip's way up leans this far to the right (degrees)
BASE_PLATE = ((470, 780), (508, 796), (560, 816), (640, 849), (670, 863), (668, 900), (470, 845))
SLIDE = ((112, 140), (150, 128), (195, 143), (440, 213), (540, 236), (700, 272), (742, 264), (764, 276), (758, 295), (803, 312), (797, 431), (700, 405),
         (560, 366), (300, 294), (190, 262), (172, 243), (98, 221), (104, 200))
PORT = ((436, 226), (524, 247), (512, 278), (500, 289), (418, 268), (410, 262), (412, 250))      # its ejection port
SLIDE_WAY, SLIDE_BACK = 16, 88      # the slide's way back: degrees below level (to the right), picture pixels
BARREL = ((104, 150), (560, 277), (560, 330), (104, 210))

TURN_ARM = ((1030, 878), (800, 1030), (800, 1070), (1070, 1070), (1070, 878))
TURN_K = 0.195
MAG = ((462, 170), (462, 100), (510, 100), (548, 155), (568, 220), (580, 330), (580, 405), (570, 420), (565, 450), (568, 500), (572, 545), (556, 570),
       (520, 570), (526, 545), (516, 525), (490, 470), (478, 440), (482, 400), (480, 382), (472, 300))
MAG_ROWS, MAG_LEAN = (166, 440), 5.4        # the rows showing all of it, its lean to the left (degrees)
MAG_BASE = (541, 562)               # where its base goes in the hand
MAG_ARM = ((645, 803), (600, 806), (550, 815), (500, 830), (440, 838), (440, 1070), (700, 1070), (700, 803))
MAG_K = 0.25
RACK = ((322, 352), (326, 343), (338, 345), (343, 300), (375, 270), (398, 280), (408, 268), (440, 259), (470, 272), (480, 260), (512, 251), (545, 260), (558, 285),
        (570, 266), (595, 262), (630, 283), (647, 310), (648, 330), (656, 332), (645, 400), (640, 425), (636, 480), (650, 478), (700, 430), (712, 438),
        (738, 406), (780, 401), (815, 401), (823, 415), (808, 436), (770, 470), (766, 500), (740, 532), (702, 580), (640, 627), (627, 655), (602, 690),
        (597, 772), (575, 800), (575, 1024), (300, 1024), (338, 760), (328, 690), (335, 640), (342, 520), (328, 490), (338, 450))
RACK_ARM = ((600, 772), (560, 780), (500, 790), (430, 788), (370, 768), (340, 755), (280, 755), (280, 1070), (600, 1070))
RACK_K = 0.175
RACK_GRIP, RACK_ON = (490, 305), (705, 283)     # the bar's top under the fingers, and the slide's top that takes its place ("side")


# --- the layers -------------------------------------------------------------------------------------------------------------------
def slide_step():
    t = math.radians(SLIDE_WAY)
    return np.array((math.cos(t), math.sin(t))) * SLIDE_BACK


def barrel_under(a):
    """"side" with the slide taken off: the barrel along it, dark metal round it."""
    y, x = np.mgrid[0:PIC, 0:PIC]
    out = a.copy()
    out[inside(SLIDE) & (a[..., 3] > 0)] = (26, 26, 28, 255)
    y, x = y.astype(float), x.astype(float)
    slope = (BARREL[1][1] - BARREL[0][1]) / (BARREL[1][0] - BARREL[0][0])
    t = (y - BARREL[0][1] - slope * (x - BARREL[0][0])) / (BARREL[3][1] - BARREL[0][1])
    m = inside(BARREL)
    out[m, :3] = (np.array((168, 163, 152)) * (.35 + .85 * np.exp(-((t[m] - .32) / .24) ** 2))[:, None])
    front = m & (a[..., 3] > 0) & ~inside(SLIDE)                    # the muzzle's own ring stays
    out[front] = a[front]
    out[m, 3] = 255
    return out


def loads():
    """Every layer by name: (picture, scale)."""
    a = key("hands")
    near = inside(NEAR)
    y = np.mgrid[0:PIC, 0:PIC][0]
    a = armless(only(a, near), RIGHT_ARM, HANDS_K)
    palm = inside(PALM) | inside(THUMB)
    out = {"palm": (only(a, palm), HANDS_K), "grip": (only(a, ~palm), HANDS_K), "grip_held": (only(a, ~palm & (y < GRIP_END)), HANDS_K)}
    a = only(key("cup"), inside(CUP))
    a[inside(CUP_SHADE)] = (22, 21, 21, 255)
    out["cup"] = armless(a, CUP_ARM, CUP_K), CUP_K
    a = key("rear")
    a[..., 3] = ndimage.binary_fill_holes(a[..., 3] > 0) * 255.0    # its bright steel is as light as the background
    a = only(a, y < REAR_END)
    sights = a[..., 1] - np.maximum(a[..., 0], a[..., 2]) > 40      # the only colour on it
    a[~sights, :3] = a[~sights, :3].mean(1, keepdims=True) * (1, 1.01, 1.05)
    a[..., :3] = np.clip(a[..., :3] * REAR_GAIN, 0, 255)
    out["rear"] = a, HANDS_K
    out["turn"] = armless(key("turn"), TURN_ARM, TURN_K), TURN_K
    a = armless(key("side"), SIDE_ARM, SIDE_K)
    out["side"] = a, SIDE_K
    a = only(a, ~inside(BASE_PLATE))
    out["empty"] = a, SIDE_K
    out["under"] = barrel_under(out["side"][0]), SIDE_K
    out["slide"] = only(out["side"][0], inside(SLIDE) & ~inside(PORT)), SIDE_K
    a = key("mag")
    hole = inside(MAG)
    x = np.mgrid[0:PIC, 0:PIC][1]
    hand = only(a, ~hole & ~((x < 500) & (y < 447)))               # not the forefinger's tip: it is behind the magazine, so behind the grip
    hand[hole & (y > 512)] = (22, 21, 21, 255)                      # the palm behind the magazine's end: shadowed leather
    out["mag_hand"] = armless(hand, MAG_ARM, MAG_K), MAG_K
    out["mag"] = magazine(only(a, hole)), MAG_K
    a = armless(only(key("rack"), inside(RACK)), RACK_ARM, RACK_K)
    lab, n = ndimage.label(a[..., 3] > 0)
    out["rack"] = only(a, lab == 1 + np.argmax(ndimage.sum(lab > 0, lab, range(1, n + 1)))), RACK_K
    return out


def magazine(a):
    """The whole magazine, its base plate's middle at MAG_BASE: the rows that show all of it, moved down along its lean, and a plate."""
    y0, y1 = MAG_ROWS
    down = MAG_BASE[1] - 12 - y1
    aside = round(down * math.tan(math.radians(MAG_LEAN)))
    out = np.zeros_like(a)
    out[y0 + down:y1 + down, aside:] = a[y0:y1, :PIC - aside]
    x0, x1 = MAG_BASE[0] - 56, MAG_BASE[0] + 54
    for y in range(MAG_BASE[1] - 14, MAG_BASE[1] + 12):
        tone = 74 if y < MAG_BASE[1] - 9 else 36
        out[y, x0:x1] = (tone, tone, tone + 2, 255)
    return out


_LAYERS = {}


def layer(name, turn, point, at, grow=1.0):
    if not _LAYERS:
        _LAYERS.update(loads())
    a, k = _LAYERS[name]
    return gun.place(a, k * grow, turn, point, at)


def side_point(q):
    """A point of "side" on the canvas, as in SVPR F."""
    return np.array(SEAT_AT, float) + (np.array(q, float) - SEAT) * SIDE_K


def aimed(at, rear, grow=1.0):
    """The gun in both hands, the front sight at `at`: the left hand under the grip's end, the slide (rear), the grip, the right hand over all."""
    k = HANDS_K * grow
    return [layer("cup", 0, CUP_SEAT, at + (np.array(CUP_AT, float) - SIGHT) * k, grow), rear, layer("grip_held", 0, SIGHT, at, grow),
            layer("palm", 0, SIGHT, at - (PALM_IN * k, 0), grow)]


def frame(lump):
    """One sprite, for build's workers."""
    at = np.array(SIGHT_AT, float)
    if lump in ("SVPSA0", "SVPRA0"):
        return gun.small(gun.over(*aimed(at, layer("rear", 0, SIGHT, at))))
    if lump == "SVPSB0":
        at += (0, -9)
        rear = layer("rear", 0, (512, 420), at + (0, (420 - SIGHT[1]) * HANDS_K * RECOIL), RECOIL * SLIDE_BIG)
        flash = gun.flash_layer(at + (0, -12))
        return gun.small(gun.over(flash, *aimed(at, rear, RECOIL)))
    if lump == "SVPRB0":
        return gun.small(gun.over(*[layer(n, -14, (560 + aside, 700), (124, 191)) for n, aside in (("rear", 0), ("grip", 0), ("palm", PALM_IN))]))
    if lump == "SVPRC0":
        return gun.small(layer("turn", 6, (600, 900), (128, 190)))
    if lump in ("SVPRD0", "SVPRE0"):
        turn, off = ((9, (0, 10)), (4, (0, 4)))[lump == "SVPRE0"]
        return gun.small(layer("side", turn, SEAT, np.array(SEAT_AT) + off))
    if lump == "SVPRF0":
        return gun.small(layer("side", 0, SEAT, SEAT_AT))
    if lump == "SVPRG0":
        return gun.small(layer("empty", 0, SEAT, SEAT_AT))
    if lump == "SVPRH0":
        return gun.small(gun.over(layer("under", 0, SEAT, SEAT_AT), layer("slide", 0, SEAT, np.array(SEAT_AT) + slide_step() * SIDE_K)))
    lean = UP + MAG_LEAN
    if lump in ("SVPMA0", "SVPHC0"):
        return gun.small(layer("mag", lean, MAG_BASE, SEAT_AT))
    if lump == "SVPMB0":
        return gun.small(layer("mag", lean + 38, (525, 420), side_point((620, 680))))
    if lump == "SVPHA0":
        return gun.small(layer("mag_hand", lean, MAG_BASE, SEAT_AT))
    if lump == "SVPHB0":
        return gun.small(layer("rack", SLIDE_WAY, RACK_GRIP, side_point(RACK_ON)))
    raise KeyError(lump)


HELD = ["SVPSA0", "SVPSB0"] + ["SVPR%s0" % c for c in "ABCDEFGH"] + ["SVPHA0", "SVPHB0", "SVPHC0", "SVPMA0", "SVPMB0"]
PICKUP_W = 105


def pickup():
    """SVPG A: the pistol on its side, muzzle left, PICKUP_W wide."""
    a = np.array(read_png(os.path.join(REF, "pickup_cut.png"))[2], float)      # cut out by BiRefNet: it lies in its own shadow
    a = only(a, a[..., 3] > 127)
    lab, n = ndimage.label(a[..., 3] > 0)
    a = only(a, lab == 1 + np.argmax(ndimage.sum(lab > 0, lab, range(1, n + 1))))
    ys, xs = np.nonzero(a[..., 3] > 0)
    out = gun.small(gun.place(a, (PICKUP_W - 2) / (np.ptp(xs) + 1), 0, (xs.min(), ys.min()), (1, 1)))
    return out[:int(np.nonzero(out[..., 3].any(1))[0].max()) + 2, :PICKUP_W]


def build(sheet_path=None, redo=()):
    for name in PICTURES:
        if name in redo or not os.path.exists(os.path.join(REF, name + ".png")):
            draw(name)
    with ProcessPoolExecutor(gun.WORKERS) as pool:
        out = dict(zip(HELD, pool.map(frame, HELD)))
    for lump, a in out.items():
        gun.save(lump, a, gun.GRAB)
    a = pickup()
    gun.save("SVPGA0", a, None)
    print("SVPGA0's size (gen_textures SPRITES / TEXTURES.txt):", a.shape[1::-1])
    t = math.radians(UP)
    print("for SurvPistol (canvas pixels): SEAT", SEAT_AT, " UP (%.3f, %.3f)" % (math.sin(t), -math.cos(t)), " RACK", side_point(RACK_ON).round(1),
          " PULL", (slide_step() * SIDE_K).round(1))
    if sheet_path:
        gun.sheet(sheet_path, list(out.values()))


if __name__ == "__main__":
    args = sys.argv[1:]
    again = ()
    if "--draw" in args:
        again = tuple(a for a in args[args.index("--draw") + 1:] if a in PICTURES) or tuple(PICTURES)
    build(args[args.index("--sheet") + 1] if "--sheet" in args else None, again)
