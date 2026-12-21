"""The held pistol's sprites (sprites/pistol/), rendered from the repaired pistol's mesh (tools/generate/gen_props.py repaired_pistol: the seated
marine's broken pistol put back together by hand, wooden grip and parts, wire) in the olive gloved hands the old revolver sprites had.

  python tools/make/make_pistol.py [--fit] [--sheet FILE.png] [--redraw [LUMP ...]]
--redraw has ComfyUI paint the gun hand again in a black glove (see REDRAW_*); hand_mag / hand_rack draw the reload's other hand's
pictures again (HAND_PICTURES; drawn anyway when missing). Needs ComfyUI on port 8188.
numpy + scipy; references/ (git-ignored) holds the mesh and the old revolver sprites (references/sprites/revolver/).

Each old frame gives its hand: the glove and forearm (hand_mask: by colour) are kept pixel for pixel; the revolver round them goes.
The new pistol is posed to cover where the revolver was (fit: rotation, size and place found by matching silhouettes outside the
hand; --fit searches again, else POSES), rendered under the hand at the sprite's pixel size and finished with the old sprites' outline.

Frames (SurvPistol): SVPS A ready (posed pointing ahead: AHEAD), B firing (A kicked, KICK; an X of fire on the muzzle, cross(), in the old flame's colours);
SVPR A = SVPS A, B-E turning it on its side, F on its side, G its magazine out, H the slide back (it snaps forward once the new magazine is in). The reload's other hand
(overlay SVPH, ComfyUI pictures: HAND_PICTURES, other_hands()): A a left fist round the new magazine, B the open hand gripping over the
slide to cock it, C that magazine alone (drawn behind the gun, A and B in front); the magazine dropping out (overlay SVPM A-B). All on the weapon's 128x128 canvas with its offsets, so canvas points line up; the tool prints the points SurvPistol
needs (MAG_*, GRASP_*, PINCH_*, RACK_*, PULL_*).
"""
import math
import os
import struct
import sys

import numpy as np
from scipy import ndimage, optimize

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import ROOT, sprite_path  # noqa: E402

# the revolver's sprites as they were (copied there the first time: its hands are kept)
OLD = os.path.join(ROOT, "references", "sprites", "revolver")
SIZE = 128
GRAB = (-96, -31)
# which old frame lends each new frame its hand
HANDS = {"SVPSA0": "SVPSA0", "SVPSB0": "SVPSB0", "SVPRB0": "SVPRB0", "SVPRC0": "SVPRC0", "SVPRD0": "SVPRD0",
         "SVPRE0": "SVPRE0"}


def load(lump):
    path = os.path.join(OLD, lump + ".png")
    d = open(path, "rb").read()
    i = d.find(b"grAb")
    grab = struct.unpack(">ii", d[i + 4:i + 12]) if i > 0 else None
    return np.array(read_png(path)[2], float), grab


def hsv(a):
    rgb = a[..., :3] / 255
    mx, mn = rgb.max(-1), rgb.min(-1)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    hue = np.degrees(np.arctan2(np.sqrt(3) * (g - b), 2 * r - g - b)) % 360
    return hue, (mx - mn) / np.maximum(mx, 1e-6), mx


def hand_mask(a):
    """The glove and the bare forearm. Sure pixels first: olive and skin are the hand, light steel and wood the revolver;
    every other (dark) pixel goes to whichever of the two is nearer, so the glove's black cuff, pads and creases stay with it."""
    hue, sat, val = hsv(a)
    on = a[..., 3] > 100
    glove = on & (hue > 45) & (hue < 140) & (sat > 0.18)
    skin = on & (hue < 45) & (val > 0.55) & (sat > 0.15) & (sat < 0.65)
    hand = glove | skin
    steel = on & (sat < 0.22) & (val > 0.42)
    wood = on & (hue < 40) & (sat > 0.35) & (val < 0.55) & (val > 0.12)
    dh = ndimage.distance_transform_edt(~hand)
    gun = ((steel | wood) & ~ndimage.binary_dilation(hand, iterations=1)) | (on & (dh > 8))
    dg = ndimage.distance_transform_edt(~gun) if gun.any() else np.full(hand.shape, 1e9)
    out = on & (hand | ((dh < dg) & (dh <= 6) & ~gun))
    out = ndimage.binary_fill_holes(out) & on
    lab, n = ndimage.label(ndimage.binary_dilation(out, iterations=1))
    if n:                                                   # the hand and the forearm under it, no scraps of the revolver
        size = ndimage.sum(out, lab, range(1, n + 1))
        keep = {1 + int(np.argmax(size))} | set(int(v) for v in np.unique(lab[-1]) if v)
        out &= np.isin(lab, list(keep))
        lab, n = ndimage.label(out)
        size = ndimage.sum(out, lab, range(1, n + 1))
        out = np.isin(lab, 1 + np.nonzero(size >= 30)[0])
    # and near the glove's solid body or the forearm: the revolver's olive-tinted steel is thin, the glove isn't
    core = ndimage.binary_opening(glove & out, iterations=1) | ndimage.binary_opening(skin & out, iterations=1)
    lab, n = ndimage.label(core)
    if n:
        size = ndimage.sum(core, lab, range(1, n + 1))
        core = np.isin(lab, 1 + np.nonzero(size >= 25)[0])
        out &= ndimage.distance_transform_edt(~core) <= CORE_REACH
    return out


CORE_REACH = 5


def gun():
    from props_scans import scan
    return scan("repaired_pistol", (-5, 5), (0, 7), (-1.1, 1.1), turn=0, density=9)


def rot(yaw, pitch, roll):
    a, b, c = (math.radians(v) for v in (yaw, pitch, roll))
    ry = np.array(((math.cos(a), 0, math.sin(a)), (0, 1, 0), (-math.sin(a), 0, math.cos(a))))
    rx = np.array(((1, 0, 0), (0, math.cos(b), -math.sin(b)), (0, math.sin(b), math.cos(b))))
    rz = np.array(((math.cos(c), -math.sin(c), 0), (math.sin(c), math.cos(c), 0), (0, 0, 1)))
    return rz @ rx @ ry


def silhouette(pts, p, shape=(SIZE, SIZE)):
    yaw, pitch, roll, s, cx, cy = p
    H, W = shape
    q = pts @ rot(yaw, pitch, roll).T
    x = np.round(cx + q[:, 0] * s).astype(int)
    y = np.round(cy - q[:, 1] * s).astype(int)
    ok = (x >= 0) & (x < W) & (y >= 0) & (y < H)
    m = np.zeros((H, W), bool)
    m[y[ok], x[ok]] = True
    return ndimage.binary_closing(m, iterations=1)


def score(pts, p, old, hand):
    n = silhouette(pts, p, hand.shape) & ~hand
    return (n & old).sum() / max((n | old).sum(), 1)


def refine(pts, p, old, hand):
    step = np.array((10, 10, 10, p[3] * 0.08, 3, 3))
    simplex = np.vstack([p, np.array(p) + np.diag(step)])
    r = optimize.minimize(lambda v: -score(pts, v, old, hand), p, method="Nelder-Mead",
                          options={"initial_simplex": simplex, "maxiter": 800, "xatol": 0.1, "fatol": 1e-5})
    return -r.fun, tuple(r.x)


# frames fitted near a given pose, not searched: the shot (the ready pose kicked), the turn's middle (between its neighbours)
NEAR = {"SVPSB0": (260.45, 29.85, 8.9, 13.5, 60, 128), "SVPRC0": (270, 26, 14, 10, 66, 94)}


def fit(pts, old, hand):
    """Rotation, size and place of the pistol that best covers the old gun outside the hand."""
    ys, xs = np.nonzero(old | hand & ndimage.binary_dilation(old, iterations=6))
    best = []
    for yaw in range(0, 360, 20):
        for pitch in range(-80, 81, 20):
            for roll in range(-90, 91, 20):
                q = pts @ rot(yaw, pitch, roll).T
                ext = max(np.ptp(q[:, 0]), np.ptp(q[:, 1]))
                for k in (0.9, 1.1, 1.3):
                    s = max(np.ptp(xs), np.ptp(ys)) / ext * k
                    cx = xs.mean() - q[:, 0].mean() * s
                    cy = ys.mean() + q[:, 1].mean() * s
                    p = (yaw, pitch, roll, s, cx, cy)
                    best.append((score(pts, p, old, hand), p))
    best.sort(key=lambda t: -t[0])
    return max(refine(pts, p, old, hand) for _, p in best[:6])


# fitted poses (--fit prints new ones): yaw, pitch, roll (degrees), pixels per unit, the model origin's canvas x, y
POSES = {
    "SVPSA0": (260.45, 29.85, 8.9, 12.71, 70.11, 123.98),
    "SVPSB0": (270.18, 27.46, -1.98, 13.61, 62.71, 127.93),
    "SVPRB0": (241.9, 38.85, 30.81, 9.24, 82.15, 88.98),
    "SVPRC0": (286.39, 18.62, 11.55, 10.23, 67.77, 89.68),
    "SVPRD0": (299.69, 13.36, -2.86, 11.09, 55.78, 100.34),
    "SVPRE0": (303.27, 16.92, 2.44, 10.81, 60.5, 95.93),
}
# held pointing ahead (the fitted ready / shot poses followed the revolver, whose barrel rose up the screen): turned to
# yaw, pitch, roll about the grip, which stays in the fist, then raised by up pixels so the slide shows over the fist
AHEAD = {"SVPSA0": ((265, 8, 6), 14)}
# fitted poses moved (canvas pixels, before the mirror) so the grip keeps its place in the fist from frame to frame: E's fit sat it
# ~4 px higher than D's, and the frame jumped out of line with the grip (F-H, from E's pose, with it)
NUDGE = {"SVPRE0": (0.8, 4.4)}
KICK = (5, 3)                       # the shot: the ready pose pitched up this much and raised this many pixels, moved with the old shot's glove
MUZZLE = (-5.0, 5.85, 0.0)          # the bore at the muzzle (model space)


def turned(p, angles, up=0):
    """Pose p turned to the given angles about the grip, which stays where it was, then moved up the canvas."""
    q = tuple(angles) + (p[3],)
    g = np.array(GRIP)
    at = lambda pp: np.array((pp[4], pp[5])) + (g @ rot(*pp[:3]).T)[:2] * (1, -1) * pp[3]
    d = at(p) - at(q + tuple(p[4:]))
    return q + (p[4] + d[0], p[5] + d[1] - up)


def glove_at(lump):
    a, _ = load(lump)
    hue, sat, val = hsv(a)
    m = hand_mask(a) & (hue > 45) & (hue < 140)
    ys, xs = np.nonzero(m)
    return np.array((xs.mean(), ys.mean()))


def pose(lump):
    if lump == "SVPSB0":
        a = pose("SVPSA0")
        d = glove_at("SVPSB0") - glove_at("SVPSA0")
        p = turned(a, (a[0], a[1] + KICK[0], a[2]), KICK[1])
        return p[:4] + (p[4] + d[0], p[5] + d[1])
    p = POSES[lump]
    if lump in NUDGE:
        p = p[:4] + (p[4] + NUDGE[lump][0], p[5] + NUDGE[lump][1])
    return turned(p, *AHEAD[lump]) if lump in AHEAD else p


# on its side for the magazine and the slide (SVPR F-H): E's hand, the pistol turned SIDE_TURN further about its grip (GRIP)
SIDE_TURN = 22
GRIP = (3.0, 1.6, 0.0)
# the magazine (model space: the grip's bottom at y 0, leaning MAG_LEAN back), the slide (above SLIDE_CUT) and how far it is pulled
MAG_LEAN = 16.0                     # the grip's own lean
MAG_AT = (3.4, -0.3)                # its base's centre: only the base plate shows under the grip
MAG_LEN = 4.3
SLIDE_CUT = 4.7
SLIDE_BACK = 1.6
STEEL = (1.3, 0.9)                  # the steel darkened: gamma, gain (the mesh's black comes out grey)


def magazine():
    """A black steel box magazine, base plate down, standing in the grip (no round showing at its lips: in the fist it read as a bullet)."""
    from props3d import Build
    b = Build(density=9)
    b.box((-0.95, 0.95), (0, 0.32), (-0.55, 0.55), (34, 34, 36))
    b.box((-0.7, 0.7), (0.32, MAG_LEN - 0.3), (-0.42, 0.42), (50, 50, 54))
    b.box((-0.6, 0.6), (MAG_LEN - 0.3, MAG_LEN), (-0.3, 0.3), (40, 40, 44))
    m = b.shape(colours=12)
    c, n = math.cos(math.radians(MAG_LEAN)), math.sin(math.radians(MAG_LEAN))
    return m.moved(turn=((c, -n, 0), (n, c, 0), (0, 0, 1)), by=(MAG_AT[0], MAG_AT[1], 0))


def mag_axis():
    """The magazine's way up the grip, model space."""
    a = math.radians(MAG_LEAN)
    return np.array((-math.sin(a), math.cos(a), 0))


def side_pose():
    """E's pose turned further onto its side about the grip, which stays in the hand."""
    p = pose("SVPRE0")
    return turned(p, (p[0] + SIDE_TURN,) + tuple(p[1:3]))


def to_canvas(pt, p):
    q = np.asarray(pt, float) @ rot(*p[:3]).T
    return np.array((p[4] + q[0] * p[3], p[5] - q[1] * p[3]))


def render_at(shapes, p, shape):
    """RGBA of the shapes in pose p on a canvas of shape (H, W)."""
    from props3d import render
    shapes = shapes if isinstance(shapes, (list, tuple)) else [shapes]
    yaw, pitch, roll, s, cx, cy = p
    m = rot(yaw, pitch, roll)
    turned = [q.moved(turn=m) for q in shapes]
    img = render(turned, front=True, scale=s).astype(float)
    pts = np.concatenate([q.v[q.f].reshape(-1, 3) for q in turned])
    lo, hi = pts.min(0), pts.max(0)
    mid = (lo + hi) / 2
    h, w = img.shape[:2]
    left, top = int(round(cx + mid[0] * s - w / 2)), int(round(cy - mid[1] * s - h / 2))
    out = np.zeros(shape + (4,))
    H, W = shape
    ys, xs = np.mgrid[0:h, 0:w]
    Y, X = ys + top, xs + left
    ok = (Y >= 0) & (Y < H) & (X >= 0) & (X < W)
    out[Y[ok], X[ok]] = img[ok]
    return out


def finish(g, steel=True):
    """Rendered RGBA -> the sprites' look: solid or not, darkened steel, sharpened, a dark outline."""
    solid = g[..., 3] > 127
    col = g[..., :3].copy()
    if steel:
        hue, sat, val = hsv(g)
        grey = (sat < 0.25)[..., None]
        col = np.where(grey, 255 * (col / 255) ** STEEL[0] * STEEL[1], col)
    blur = np.stack([ndimage.gaussian_filter(col[..., k] * solid, 1) for k in range(3)], -1)
    blur /= np.maximum(ndimage.gaussian_filter(solid.astype(float), 1), 1e-6)[..., None]
    col = np.clip(col + 0.5 * (col - blur), 0, 255)
    edge = solid & ~ndimage.binary_erosion(solid, border_value=1)
    col[edge] *= 0.4
    out = np.zeros(g.shape)
    out[solid, :3], out[solid, 3] = col[solid], 255
    return out


# Hand-painted fixes, references/pistol/marks/<LUMP>_<kind>.png: a copy of the finished sprite (as saved, so mirrored) with
# pixels painted red. kind "cut": cut away; "hand": glove added (add_marked); "smooth": an even piece of glove (smooth_marked);
# "grip": not glove but pistol (the glove's gap filling, pressed(), covered the grip
# there and the hand looked webbed). A frame re-posed or redrawn needs its marks done again.
MARKS = os.path.join(ROOT, "references", "pistol", "marks")
ALIAS = {"SVPSA0": "SVPRA0"}        # SVPR A is the ready frame: its marks are SVPS A's
# grip marks carried onto other frames by the pistol's pose (the same place on the grip, wherever the frame holds it):
# marked lump -> the hand sources they go to (SVPR E's hand is also F-H's)
GRIP_SPREAD = {"SVPRD0": ("SVPRE0",), "SVPSA0": ("SVPSB0",)}     # the ready frame's to the shot (the same hand)


def plane_map(p_from, p_to):
    """The 2D affine map (canvas, before the mirror) taking where a grip point draws in pose p_from to where it draws in p_to:
    fitted to points over the grip's side."""
    pts = [(x, y, 0.0) for x in np.linspace(0, 6, 7) for y in np.linspace(-1, 5, 7)]
    a = np.array([to_canvas(q, p_from) for q in pts])
    b = np.array([to_canvas(q, p_to) for q in pts])
    m, *_ = np.linalg.lstsq(np.c_[a, np.ones(len(a))], b, rcond=None)
    return m


def spread_grip(hand_from, p, shape):
    """Grip marks of other frames (GRIP_SPREAD) moved onto this one by the pistol's pose, before the mirror."""
    got = np.zeros(shape[:2], bool)
    for src, targets in GRIP_SPREAD.items():
        if hand_from not in targets:
            continue
        red = marks(src, "grip")
        if red is None:
            continue
        if MIRROR:
            red = red[:, ::-1]
        m = plane_map(pose(src), p)
        ys, xs = np.nonzero(red)
        q = np.c_[xs, ys, np.ones(len(xs))] @ m
        inv = np.linalg.inv(np.r_[m.T, [[0, 0, 1]]])            # fill: every target pixel whose source is marked
        yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
        src_pt = np.c_[xx.ravel(), yy.ravel(), np.ones(xx.size)] @ inv.T
        sx, sy = np.round(src_pt[:, 0]).astype(int), np.round(src_pt[:, 1]).astype(int)
        ok = (sx >= 0) & (sx < red.shape[1]) & (sy >= 0) & (sy < red.shape[0])
        hit = np.zeros(xx.size, bool)
        hit[ok] = red[sy[ok], sx[ok]]
        got |= hit.reshape(shape[:2])
    return got


def marks(lump, kind, shape=None):
    """The red-painted pixels of lump's marks picture (bool, as saved: mirrored), or None; shape = the size it must be."""
    for name in (lump, ALIAS.get(lump)):
        path = name and os.path.join(MARKS, "%s_%s.png" % (name, kind))
        if path and os.path.exists(path):
            m = np.array(read_png(path)[2], np.uint8).astype(int)
            if shape is not None and m.shape[0] >= shape[0] and m.shape[1] == shape[1]:
                m = m[:shape[0]]                            # marked on the frame as saved, rows added under it (extended)
            if shape is not None and m.shape[:2] != tuple(shape[:2]):
                raise SystemExit("%s is %dx%d, the sprite %dx%d" % (path, m.shape[1], m.shape[0], shape[1], shape[0]))
            return (m[..., 3] > 0) & (m[..., 0] > 90) & (m[..., 1] < 60) & (m[..., 0] > m[..., 2] + 60)
    return None


def compose(hand_from, shapes, p):
    a, grab = load(hand_from)
    hand = hand_mask(a)
    out = finish(render_at(shapes, p, hand.shape))
    hand = pressed(hand, out[..., 3] > 127, a[..., 3] > 100)
    grip = marks(hand_from, "grip", hand.shape)
    if grip is not None:                                    # painted back to pistol (the marks are as saved: mirrored)
        hand &= ~(grip[:, ::-1] if MIRROR else grip)
    hand &= ~(spread_grip(hand_from, p, hand.shape) & (out[..., 3] > 127))
    _, (iy, ix) = ndimage.distance_transform_edt(~hand_mask(a) | (a[..., 3] <= 100), return_indices=True)
    out[hand] = a[iy[hand], ix[hand]]                       # the new pixels take the nearest old hand pixel's colour
    out[hand, 3] = 255
    if hand_from == "SVPSB0":                               # the shot: an X of fire centred on the muzzle, behind the gun
        x = cross(*flash(a, hand))
        at = to_canvas(MUZZLE, p).round().astype(int) + np.array(FLASH_NUDGE)
        c = np.array(x.shape[:2]) // 2
        H, W = out.shape[:2]
        ys, xs = np.nonzero(x[..., 3] > 0)
        Y, X = ys - c[0] + at[1], xs - c[1] + at[0]
        ok = (Y >= 0) & (Y < H) & (X >= 0) & (X < W)
        ok &= out[np.clip(Y, 0, H - 1), np.clip(X, 0, W - 1), 3] == 0     # the pistol and the hand hide it
        out[Y[ok], X[ok]] = x[ys[ok], xs[ok]]
    HAND_PIXELS[id(out)] = hand
    return out, grab


PRESS = 4                   # gaps up to about twice this wide between the hand and the gun are closed by the glove


WRAP = 11                   # the gun's pixels between parts of the hand up to about twice this apart are covered by the glove
PRESS_OLD = 7               # and where the old revolver was, within this many pixels of both the hand and the gun


def pressed(hand, gun, old):
    """The hand grown into the gaps between it and the gun (where the old revolver was and the new pistol isn't: old = the old
    sprite's solid pixels), so the pistol sits pressed in the hand instead of floating in it."""
    both = hand | gun
    pad = PRESS + 2
    closed = ndimage.binary_fill_holes(ndimage.binary_closing(np.pad(both, pad), iterations=PRESS))[pad:-pad, pad:-pad]
    gap = closed & ~both & ndimage.binary_dilation(hand, iterations=PRESS)
    pocket = old & ~both & ndimage.binary_dilation(hand, iterations=PRESS_OLD) & ndimage.binary_dilation(gun, iterations=PRESS_OLD)
    pad = WRAP + 2                                          # the grip between the palm and the fingers: the fingers wrap it
    wrap = ndimage.binary_closing(np.pad(hand, pad), iterations=WRAP)[pad:-pad, pad:-pad] & gun
    return hand | gap | pocket | wrap


FLASH_ARM = 36              # each arm of the X: pixels from the centre to its tip
FLASH_ANGLES = (45, -45, 135, -135)     # the arms (screen degrees from straight up, clockwise)
FLASH_CORE = 5.0            # the white-hot middle's radius
FLASH_NUDGE = (0, 1)        # the X's centre from the muzzle point (pixels)
FLASH_WIDTH = 9.0           # an arm's half width at its root (pixels)


def cross(f, foot):
    """The shot's flash as an X: four diagonal arms (FLASH_ANGLES), tapering to ragged tips, coloured
    by heat from the old flame's own colours (its pixels sorted by brightness: white-hot at the middle, orange at the tips); a
    fixed-seed noise frays the edges. Nearest pixel, so it stays pixel art."""
    hue, sat, val = hsv(f)
    on = f[..., 3] > 0
    cols = f[on][:, :3]
    cols = cols[np.argsort(val[on] + 0.3 * (1 - sat[on]))]      # coolest (deep orange) .. hottest (white)
    n = 2 * (FLASH_ARM + 4) + 1
    c = n // 2
    gy, gx = np.mgrid[0:n, 0:n].astype(float)
    dx, dy = gx - c, gy - c
    rng = np.random.default_rng(7)
    fray = ndimage.gaussian_filter(rng.normal(0, 1, (n, n)), 0.8)
    fray /= np.abs(fray).max()
    heat = np.zeros((n, n))
    for ang in FLASH_ANGLES:
        t = math.radians(ang)
        along = dx * math.sin(t) - dy * math.cos(t)
        across = dx * math.cos(t) + dy * math.sin(t)
        u = along / FLASH_ARM                               # 0 root .. 1 tip
        w = FLASH_WIDTH * np.clip(1 - u, 0, 1) ** 0.8 + 0.6
        h = (1 - u) * (1 - np.abs(across) / w) + 0.35 * fray
        heat = np.maximum(heat, np.where((u >= -0.2) & (u <= 1) & (np.abs(across) <= w), h, 0))
    r = np.hypot(dx, dy)
    heat = np.maximum(heat, np.clip(1.2 - r / (FLASH_CORE * 1.8), 0, 1.2))
    out = np.zeros((n, n, 4))
    lit = heat > 0.08
    q = np.clip(heat[lit] / 1.0, 0, 1)
    out[lit, :3] = cols[np.round(q * (len(cols) - 1)).astype(int)]
    out[lit, 3] = 255
    out[r <= FLASH_CORE] = (255, 250, 225, 255)
    return out


def flash(a, hand):
    """The old shot's fire alone, and its foot (where it left the revolver's muzzle: the bottom middle)."""
    hue, sat, val = hsv(a)
    on = (a[..., 3] > 100) & ~hand & (np.arange(a.shape[0])[:, None] < 72)
    hot = on & (((hue < 65) & (val > 0.55) & (sat > 0.25)) | (val > 0.85))
    hot = ndimage.binary_fill_holes(ndimage.binary_closing(hot, iterations=2)) & on
    lab, n = ndimage.label(hot)
    if n:
        size = ndimage.sum(hot, lab, range(1, n + 1))
        hot = lab == 1 + int(np.argmax(size))
    f = np.zeros_like(a)
    f[hot] = a[hot]
    ys, xs = np.nonzero(hot)
    low = ys >= ys.max() - 2
    return f, np.array((int(round(xs[low].mean())), int(ys.max())))


def pickup(shapes):
    """SVPGA0: the pistol on its side (muzzle left), filling the old pickup's canvas (TEXTURES.txt sizes it)."""
    W, H = 105, 47
    from props3d import render
    img = render(shapes, front=True, scale=1).astype(float)
    k = min((W - 2) / img.shape[1], (H - 2) / img.shape[0])
    img = render(shapes, front=True, scale=k).astype(float)
    out = np.zeros((H, W, 4))
    h, w = img.shape[:2]
    out[H - h:, (W - w) // 2:(W - w) // 2 + w] = img
    return finish(out)


# Held right-handed: everything above is built as the old revolver's left-handed sprites were, then mirrored left to right
# as it is saved (the canvas is centred on the screen, x 96..224 of 320, so the offsets stay). The pickup isn't mirrored.
MIRROR = True


def mirrored(a):
    return a[:, ::-1] if MIRROR else a


def mirror_x(x):
    """A canvas point's x after the mirror."""
    return SIZE - 1 - x if MIRROR else x


# Redrawn hands: ComfyUI (Z-Image) paints each frame's mirrored hand again as a right hand in a black leather glove (the reload's
# other hand a left one), over the sprite with its glove made black (redraw_weapons.blacken), denoise REDRAW_DENOISE, one seed for
# all, so the frames hold together. Only the hand's own pixels take the new picture, its colours matched to the blackened glove's,
# its dark parts' and the skin's: the gun, the outline and every canvas point stay. --redraw draws them
# (references/sprites/pistol_black/, git-ignored); a build uses whatever is there.
HAND_PIXELS = {}
REDRAW_DIR = os.path.join(ROOT, "references", "sprites", "pistol_black")
REDRAW_DENOISE = 0.5
REDRAW_SEED = 7
REDRAW_SEED_OF = {}         # a frame whose picture came out better on another seed
REDRAW_SAME = {"SVPRF0": "SVPRE0", "SVPRG0": "SVPRE0", "SVPRH0": "SVPRE0"}    # the same hand (SVPRE0's): one picture, no flicker
GLOVE_TEXT = "a worn black leather tactical glove with a bare forearm"
REDRAW_TEXT = {
    "gun": "First person view from behind of a man's right hand in " + GLOVE_TEXT + ", reaching in from the lower right, gripping a"
           " dark scratched steel semi-automatic pistol with wooden grip panels, held out in front.",
    "side": "First person view from behind of a man's right hand in " + GLOVE_TEXT + ", reaching in from the lower right, holding a"
            " dark scratched steel semi-automatic pistol turned on its side, wooden grip panels.",
}
REDRAW_KIND = {"SVPSA0": "gun", "SVPSB0": "gun", "SVPRB0": "gun", "SVPRC0": "side", "SVPRD0": "side", "SVPRE0": "side",
               "SVPRF0": "side", "SVPRG0": "side", "SVPRH0": "side"}
def glove_in(a, hand):
    """The glove: all of the hand but the bare forearm (any odd pixel inside it, a bit of the old revolver's wood, goes black)."""
    from redraw_weapons import forearm
    return hand & ~forearm(a, hand)


def draw_hand(lump, a, hand):
    """Has ComfyUI draw sprite a (mirrored, RGBA; hand = its hand's pixels) again with a black glove."""
    from redraw_weapons import blacken, draw_over
    seed = int(os.environ.get("REDRAW_SEED", REDRAW_SEED_OF.get(lump, REDRAW_SEED)))
    draw_over(blacken(a, glove_in(a, hand)), REDRAW_TEXT[REDRAW_KIND[lump]], os.path.join(REDRAW_DIR, lump + ".png"), seed,
              REDRAW_DENOISE)


def with_redrawn_hand(lump, a, hand, square):
    """Sprite a (mirrored) with its hand (mask, mirrored) black-gloved and taken from the redrawn picture, if there is one;
    square = where on the canvas that picture was drawn (the square of the frame it was drawn for)."""
    from redraw_weapons import black_glove, blacken, match_colours, picture_on, sharpen
    glove = glove_in(a, hand)
    black = blacken(a, glove)
    path = os.path.join(REDRAW_DIR, REDRAW_SAME.get(lump, lump) + ".png")
    if not os.path.exists(path) or not hand.any():
        return black
    solid = a[..., 3] > 127
    inner = hand & solid & ndimage.binary_erosion(solid, border_value=1)    # the outline stays
    new = black.copy()
    new[..., :3] = picture_on(a, path, square)
    new = black_glove(new, black, inner & glove)
    new = match_colours(new, black, [inner & ~glove])     # the forearm: the old skin's colours
    out = black.copy()
    out[inner, :3] = sharpen(new[..., :3], solid, inner)[inner]
    return out



# The reload's other (left) hand, two ComfyUI pictures of a black-gloved hand, cut out (BiRefNet), not drawn over anything:
# SVPH A its fist round an upright magazine (the magazine sticking out above it is erased: SVPH C, our own magazine, is drawn
# there behind the pistol, so it goes into the grip), B gripping a bar from above (the bar outside the hand erased): the
# overhand grip that pulls the slide back. Each is scaled to HAND_FIST_W across, turned to the grip's / slide's way, its
# forearm drawn on out of the picture (extrude), put on a HAND_W x HAND_H canvas (same offsets as the others, only bigger) and
# then cut off ARM_LEN past the cuff (float_hand): a floating hand, like the melee weapons'.
HAND_PICTURES = {
    "mag": ("A man's left hand in a worn black leather tactical glove with a bare forearm, seen from the side, the forearm coming up from"
            " the bottom of the picture, the hand closed in a loose grip round a thin black pistol magazine held upright, the magazine's"
            " top sticking out above the fist.", 2),
    "rack": ("Side view of a man's left hand in a worn black leather tactical glove with a bare forearm, the forearm coming up from the"
             " lower right, the hand reaching over the top of a long horizontal square black steel bar and gripping it from above, palm"
             " resting on top of the bar, fingers bent down over its far side, thumb along its near side, pulling it toward the left.", 2),
}
HAND_W, HAND_H = 256, 320
HAND_LEFT = 96                      # SVPH B's canvas reaches this much further left (its own offsets; its forearm goes that way)
HAND_FIST_W = 58                    # the hand's width on the canvas (pixels): about the gun hand's
ARM_FLARE = 0.004                   # the drawn-on forearm widens by this much per pixel
ARM_LEN = 18                        # a floating hand like the melee weapons': the forearm cut square this far past the cuff (pixels)
GRASP_AT = (80, 96)                 # where SVPH A's magazine base goes on its canvas
GRIP_AT = (60, 64)                  # where SVPH B's grip (the bar's middle under the palm) goes on its canvas
RACK_AT = (1.6, 1.15)               # the slide point the hand grips: back from the slide's rear end, down from its top (model units)


def hand_picture(kind, draw):
    """RGBA (0..255 float, 1024 square) of a hand picture, cut out; drawn first if asked or missing."""
    import comfy
    path = os.path.join(REDRAW_DIR, "hand_" + kind + ".png")
    cut = path[:-4] + "_cut.png"
    if draw or not os.path.exists(cut):
        from redraw_weapons import STYLE
        text, seed = HAND_PICTURES[kind]
        open(path, "wb").write(comfy.picture(text + STYLE.replace(" worn and dirty.", ""), seed=seed))
        open(cut, "wb").write(comfy.cutout(path))
    return np.array(read_png(cut)[2], np.uint8).astype(float)


def runs_span(row):
    xs = np.nonzero(row)[0]
    return (xs.min(), xs.max()) if len(xs) else None


def mag_picture(pic):
    """The magazine hand's picture with the magazine above the fist erased. Returns it, the magazine's up direction and top point
    (picture pixels) and its width."""
    solid = pic[..., 3] > 128
    ys = np.nonzero(solid.any(1))[0]
    top = ys.min()
    spans = {y: runs_span(solid[y]) for y in range(top, ys.max())}
    width = np.median([spans[y][1] - spans[y][0] for y in range(top + 20, top + 140)])
    fist = next(y for y in range(top + 20, ys.max()) if spans[y][1] - spans[y][0] > 1.6 * width)
    rows = np.arange(top + 20, fist - 5)
    cx = np.array([(spans[y][0] + spans[y][1]) / 2 for y in rows])
    slope = np.polyfit(rows, cx, 1)[0]                      # x per row down the magazine
    up = np.array((-slope, -1.0))
    up /= np.linalg.norm(up)
    tip = np.array((np.polyval(np.polyfit(rows, cx, 1), top + 20), top + 20.0))
    out = pic.copy()
    yy, xx = np.mgrid[0:pic.shape[0], 0:pic.shape[1]]
    axis_x = np.polyval(np.polyfit(rows, cx, 1), yy)
    out[(yy < fist) & (np.abs(xx - axis_x) < width * 0.75 + 6)] = 0
    hand = solid & (yy >= fist)
    xs = np.nonzero(hand.any(0))[0]
    return out, up, tip, width, xs.max() - xs.min()


def rack_picture(pic):
    """The racking hand's picture, mirrored (its forearm to the lower left, like the magazine hand's), the bar outside the hand
    erased. Returns it, the grip point (picture pixels) and the hand's width."""
    pic = pic[:, ::-1].copy()
    solid = pic[..., 3] > 128
    span = solid.sum(1)
    bar = np.nonzero(span > 0.8 * pic.shape[1])[0]
    b0, b1 = bar.min(), bar.max()
    near = np.zeros_like(solid)
    near[max(b0 - 60, 0):b0 - 3] = solid[max(b0 - 60, 0):b0 - 3]
    near[b1 + 3:b1 + 60] = solid[b1 + 3:b1 + 60]
    xs = np.nonzero(near.any(0))[0]
    lo, hi = xs.min(), xs.max()
    pic[b0 - 3:b1 + 4, :max(lo - 2, 0)] = 0
    pic[b0 - 3:b1 + 4, hi + 3:] = 0
    return pic, np.array(((lo + hi) / 2, (b0 + b1) / 2)), hi - lo


def place_hand(pic, k, turn, pic_pt, at, width=HAND_W):
    """The picture scaled by k, turned by turn degrees (screen, clockwise) about pic_pt, which goes to canvas point at; its forearm
    drawn on out of the picture (extrude). RGBA on a HAND_W x HAND_H canvas."""
    from gen_textures import resize
    al = pic[..., 3:] / 255
    h, w = int(round(pic.shape[0] * k)), int(round(pic.shape[1] * k))
    small = np.concatenate([resize(pic[..., :3] * al, w, h), resize(np.repeat(al, 3, -1), w, h)[..., :1]], -1)
    small = extrude(small)
    pad = (small.shape[0] - h) // 2
    t = math.radians(turn)
    R = np.array(((math.cos(t), -math.sin(t)), (math.sin(t), math.cos(t))))
    P0 = np.asarray(pic_pt, float) * k + pad
    Ri = R.T
    off = P0 - Ri @ np.asarray(at, float)
    m_yx = Ri[::-1, ::-1]
    out = np.zeros((HAND_H, width, 4))
    for c in range(4):
        out[..., c] = ndimage.affine_transform(small[..., c], m_yx, offset=off[::-1], output_shape=(HAND_H, width), order=1)
    a = np.clip(out[..., 3], 0, 1)
    out[..., :3] = out[..., :3] / np.maximum(a, 1e-3)[..., None]
    out[..., 3] = a * 255
    return out


def extrude(small, reach=None):
    """The forearm drawn on: cut square across its own way (from the hand to where it leaves the picture) just before it first
    touches the picture's edge, then continued from that cross-section until it is past any canvas, widening ARM_FLARE per pixel
    (nearer the eye). Premultiplied RGB + alpha 0..1; returns it padded by reach on every side."""
    h, w = small.shape[:2]
    pad = reach or max(HAND_W, HAND_H) + HAND_LEFT
    big = np.zeros((h + 2 * pad, w + 2 * pad, 4))
    solid = small[..., 3] > 0.5
    edge = np.zeros_like(solid)
    edge[-2:], edge[:, :2], edge[:, -2:] = solid[-2:], solid[:, :2], solid[:, -2:]
    if not edge.any():
        big[pad:pad + h, pad:pad + w] = small
        return big
    ys, xs = np.nonzero(solid)
    ey, ex = np.nonzero(edge)
    hc = np.array((xs.mean(), ys.mean()))
    d = np.array((ex.mean(), ey.mean())) - hc
    d /= np.linalg.norm(d)
    n = np.array((-d[1], d[0]))
    sy_, sx_ = np.mgrid[0:h, 0:w].astype(float)
    a_small = (sx_ - hc[0]) * d[0] + (sy_ - hc[1]) * d[1]
    cut = ((ex - hc[0]) * d[0] + (ey - hc[1]) * d[1]).min() - 3
    kept = small.copy()
    kept[a_small > cut] = 0
    big[pad:pad + h, pad:pad + w] = kept
    yy, xx = np.mgrid[0:big.shape[0], 0:big.shape[1]].astype(float)
    rx, ry = xx - pad - hc[0], yy - pad - hc[1]
    along = rx * d[0] + ry * d[1]
    across = rx * n[0] + ry * n[1]
    out = along > cut
    k = 1 + ARM_FLARE * (along[out] - cut)
    src = hc[None, :] + d[None, :] * (cut - 1) + n[None, :] * (across[out] / k)[:, None]
    sx, sy = np.round(src[:, 0]).astype(int), np.round(src[:, 1]).astype(int)
    ok = (sx >= 0) & (sx < w) & (sy >= 0) & (sy < h)
    oy, ox = np.nonzero(out)
    oy, ox, sx, sy = oy[ok], ox[ok], sx[ok], sy[ok]
    take = small[sy, sx, 3] > 0.5
    big[oy[take], ox[take]] = small[sy[take], sx[take]]
    return big


def finish_hand(a, ref, ref_hand):
    """A placed hand picture in the gun hand's look: solid or not, the glove as black leather levelled to the gun hand's glove,
    the forearm to its skin, sharpened, the dark outline."""
    from redraw_weapons import black_glove, forearm, match_colours, sharpen
    solid = a[..., 3] > 127
    lab, n = ndimage.label(solid)
    if n:
        size = ndimage.sum(solid, lab, range(1, n + 1))
        solid = lab == 1 + int(np.argmax(size))
    inner = solid & ndimage.binary_erosion(solid, border_value=1)
    arm = forearm(a, solid)
    rarm = forearm(ref, ref_hand)
    out = np.zeros(a.shape)
    out[..., :3] = a[..., :3]
    pad = np.zeros(a.shape)                                 # the reference, on this canvas size, for the colour levels
    pad[:ref.shape[0], :ref.shape[1]] = ref
    rglove = np.zeros(a.shape[:2], bool)
    rglove[:ref.shape[0], :ref.shape[1]] = ref_hand & ~rarm
    rskin = np.zeros(a.shape[:2], bool)
    rskin[:ref.shape[0], :ref.shape[1]] = rarm
    glove = inner & ~arm
    w = np.array((0.3, 0.59, 0.11))
    ln, lo = out[glove, :3] @ w, pad[rglove, :3] @ w
    from redraw_weapons import BLACK
    out[glove, :3] = np.clip((ln - ln.mean()) / max(ln.std(), 1) * lo.std() + lo.mean(), 0, 255)[:, None] * (np.array(BLACK) / np.mean(BLACK))
    sk = inner & arm
    if sk.sum() > 8 and rskin.sum() > 8:
        o, nn = pad[rskin, :3], out[sk, :3]
        out[sk, :3] = (nn - nn.mean(0)) / np.maximum(nn.std(0), 1) * o.std(0) + o.mean(0)
    out[..., :3] = sharpen(np.clip(out[..., :3], 0, 255), solid, inner)
    edge = solid & ~inner
    out[edge, :3] = np.clip(out[edge, :3], 0, 255) * 0.4
    out[~solid] = 0
    out[solid, 3] = 255
    return out


def float_hand(a):
    """A floating hand, like the wrench's and nail board's: the forearm cut off square ARM_LEN past the cuff (its skin's end
    nearest the glove), across the arm's own way, with the outline along the cut."""
    from redraw_weapons import forearm
    solid = a[..., 3] > 127
    arm = forearm(a, solid)
    glove = solid & ~arm
    if not arm.any() or not glove.any():
        return a
    ys, xs = np.mgrid[0:a.shape[0], 0:a.shape[1]].astype(float)
    g = np.array((xs[glove].mean(), ys[glove].mean()))
    d = np.array((xs[arm].mean(), ys[arm].mean())) - g
    d /= np.linalg.norm(d)
    along = (xs - g[0]) * d[0] + (ys - g[1]) * d[1]
    cut = along[arm].min() + ARM_LEN
    out = a.copy()
    out[solid & (along > cut)] = 0
    keep = solid & (along <= cut)
    lab, n = ndimage.label(keep)
    if n > 1:
        keep = lab == 1 + int(np.argmax(ndimage.sum(keep, lab, range(1, n + 1))))
        out[~keep] = 0
    edge = keep & (along > cut - 1.5)
    out[edge, :3] *= 0.4
    return out


def erase_marked(a, lump):
    """Cut away what marks(lump, "cut") paints red (SVPH B: the bar's ends beside the racking hand's fingers), with the dark
    outline along the new edge."""
    red = marks(lump, "cut", a.shape)
    if red is None:
        return a
    out = a.copy()
    out[red] = 0
    solid = out[..., 3] > 127
    edge = solid & ndimage.binary_dilation(red)
    out[edge, :3] *= 0.4
    return out


def add_marked(a, lump):
    """Grow the hand where marks(lump, "hand") paints red (SVPH B: the thumb's tip, which the bar's erasing had cut off): each
    pixel takes the nearest glove pixel's colour inside the old outline, the old outline there goes, the new edge gets it."""
    red = marks(lump, "hand", a.shape)
    if red is None:
        return a
    out = a.copy()
    solid = out[..., 3] > 127
    inner = solid & ndimage.binary_erosion(solid)
    redo = red | (solid & ~inner & ndimage.binary_dilation(red))     # the new pixels and the old edge they cover
    src = inner & ~redo
    _, (iy, ix) = ndimage.distance_transform_edt(~src, return_indices=True)
    out[redo] = out[iy[redo], ix[redo]]
    out[redo, 3] = 255
    solid = out[..., 3] > 127
    edge = redo & ~ndimage.binary_erosion(solid)
    out[edge, :3] *= 0.4
    return out


SMOOTH_KEEP = 0.3                   # how much of a smoothed patch's own shading stays (blurred), round its mean colour


def smooth_marked(a, lump):
    """Make what marks(lump, "smooth") paints red one even piece of glove (SVPS B's thumb, crinkled like the fingers): its mean
    colour with SMOOTH_KEEP of its blurred shading, the dark outline where it meets nothing."""
    red = marks(lump, "smooth", a.shape)
    if red is None or not red.any():
        return a
    out = a.copy()
    red &= out[..., 3] > 127
    col = out[..., :3] * red[..., None]
    w = ndimage.gaussian_filter(red.astype(float), 2)
    blur = np.stack([ndimage.gaussian_filter(col[..., k], 2) for k in range(3)], -1) / np.maximum(w, 1e-6)[..., None]
    mean = out[red, :3].mean(0)
    out[red, :3] = mean + SMOOTH_KEEP * (blur[red] - mean)
    edge = red & ndimage.binary_dilation(out[..., 3] <= 127)
    out[edge, :3] = mean * 0.4
    return out


def angle_of(v):
    return math.degrees(math.atan2(v[1], v[0]))


def other_hands(side, mag, slide, ref, ref_hand, draw=()):
    """SVPH A (the magazine hand), C (its magazine), B (the racking hand) and the points SurvPistol needs."""
    base = to_canvas((MAG_AT[0], MAG_AT[1], 0), side)
    up_c = to_canvas(np.array((MAG_AT[0], MAG_AT[1], 0)) + mag_axis(), side) - base
    up_c = np.array((-up_c[0] if MIRROR else up_c[0], up_c[1]))
    mag_len = np.linalg.norm(to_canvas(np.array((MAG_AT[0], MAG_AT[1], 0)) + mag_axis() * MAG_LEN, side)
                             - to_canvas((MAG_AT[0], MAG_AT[1], 0), side))
    # A: the fist, the magazine's base GRASP_AT
    pic, up_p, tip, mag_w, fist_w = mag_picture(hand_picture("mag", "mag" in draw))
    k = HAND_FIST_W / fist_w
    turn = angle_of(up_c) - angle_of(up_p)
    base_p = tip - up_p * (mag_len / k)
    ha = float_hand(finish_hand(place_hand(pic, k, turn, base_p, GRASP_AT), ref, ref_hand))
    # C: our magazine, its base on GRASP_AT, behind the hand (it shows above the fist)
    m = mirrored(finish(render_at(mag, side, (SIZE, SIZE))))
    b = np.array((mirror_x(base[0]), base[1]))
    dy, dx = (np.array(GRASP_AT) - b)[::-1].round().astype(int)
    hc = np.roll(np.roll(m, dy, 0), dx, 1)
    # B: the overhand grip on the slide
    pic, grip, hand_w = rack_picture(hand_picture("rack", "rack" in draw))
    rack, pull = rack_points(slide, side)
    kb = HAND_FIST_W / hand_w
    turn_b = angle_of(-pull) - 0.0                          # the bar's way (+x in the picture) = the slide's way forward
    at = (GRIP_AT[0] + HAND_LEFT, GRIP_AT[1])              # on B's own canvas, HAND_LEFT wider on the left
    hb = float_hand(finish_hand(place_hand(pic, kb, turn_b, grip, at, HAND_W + HAND_LEFT), ref, ref_hand))
    return ha, hc, hb, rack, pull


def clip_to_ready(shot, ready):
    """The shot frame's canvas reaches lower on the screen than the ready frame's, which cuts off the grip's bottom end: cut the
    shot's at the same screen row, or that black end shows for one frame each shot."""
    (a, ga), (b, gb) = ready, shot
    last = a.shape[0] - 1 - ga[1] + gb[1]
    b[last + 1:] = 0
    m = HAND_PIXELS.get(id(b))
    if m is not None:
        m[last + 1:] = False


EXTEND = 16                         # rows added under the ready / shot frames: the grip's end (the 128-row canvas cut it off)


def extended(a, p, shapes, last):
    """Held frame a (as saved: mirrored), cut after row `last` (the canvas end, or the ready frame's bottom screen row), made
    EXTEND rows taller: under `last` the pistol drawn at pose p, so the grip's end and the magazine's base show."""
    h, w = a.shape[:2]
    out = np.zeros((h + EXTEND, w, 4))
    out[:last + 1] = a[:last + 1]
    g = finish(render_at(shapes, p, (h + EXTEND, w)))
    g = mirrored(g) if MIRROR else g
    out[last + 1:] = g[last + 1:]
    return out


def float_held(a, hand, p, shapes):
    """Held frame a (as saved: mirrored) with its forearm cut off square ARM_LEN past the cuff, a floating hand like the melee
    weapons' and the reload's other hand; the pistol rendered at pose p shows where the forearm covered it. Returns it and the
    hand mask left."""
    from redraw_weapons import forearm
    arm = forearm(a, hand) & hand
    glove = hand & ~arm
    if not arm.any() or not glove.any():
        return a, hand
    ys, xs = np.mgrid[0:a.shape[0], 0:a.shape[1]].astype(float)
    c = np.array((xs[glove].mean(), ys[glove].mean()))
    d = np.array((xs[arm].mean(), ys[arm].mean())) - c
    d /= np.linalg.norm(d)
    along = (xs - c[0]) * d[0] + (ys - c[1]) * d[1]
    cut = along[arm].min() + ARM_LEN
    gone = hand & (along > cut)
    g = finish(render_at(shapes, p, a.shape[:2]))
    g = mirrored(g) if MIRROR else g
    out = a.copy()
    out[gone] = g[gone]
    left = hand & ~gone
    edge = left & ndimage.binary_dilation(gone) & (along > cut - 1.5)
    out[edge, :3] *= 0.4
    return out, left


def rack_points(slide, side):
    """The slide's rear where the fingers pinch it, and its pull back (canvas pixels, after the mirror)."""
    v = slide.v
    at = np.array((v[:, 0].max() - RACK_AT[0], v[:, 1].max() - RACK_AT[1], 0))
    a = to_canvas(at, side)
    pull = to_canvas(at + (SLIDE_BACK, 0, 0), side) - a
    return np.array((mirror_x(a[0]), a[1])), np.array((-pull[0] if MIRROR else pull[0], pull[1]))


AIM_SHIFT = 18                      # every held sprite moved this many pixels right (offsets), so the muzzle points at the crosshair


def save(lump, a, grab=GRAB, mirror=True):
    if mirror:
        a = mirrored(a)
    if grab is not None:
        grab = (grab[0] - AIM_SHIFT, grab[1])
    q = [[tuple(int(v) for v in px) for px in row] for row in np.clip(np.round(a), 0, 255).astype(int)]
    write_png(sprite_path(lump), q, alpha=True, grab=grab)


def build(sheet_path=None, redraw=()):
    g = gun()
    mag = magazine()
    slide, frame = g.cut_by((0, 1, 0), SLIDE_CUT)
    back = slide.moved(by=(SLIDE_BACK, 0, 0))
    out = {}
    for lump in POSES:
        out[lump] = compose(lump, [g, mag], pose(lump))
    out["SVPRA0"] = out["SVPSA0"]
    clip_to_ready(out["SVPSB0"], out["SVPSA0"])
    side = side_pose()
    out["SVPRF0"] = compose("SVPRE0", [g, mag], side)
    out["SVPRG0"] = compose("SVPRE0", [g], side)
    out["SVPRH0"] = compose("SVPRE0", [frame, back, mag], side)
    masks = {lump: HAND_PIXELS.get(id(a)) for lump, (a, grab) in out.items()}
    held = dict(out)
    from redraw_weapons import square_of
    squares = {lump: square_of(mirrored(held[lump][0])) for lump in REDRAW_KIND}
    for lump in REDRAW_KIND:                                # mirrored, then the redrawn hand in
        a = mirrored(held[lump][0])
        if lump in redraw and lump not in REDRAW_SAME:
            print("drawing", lump, flush=True)
            draw_hand(lump, a, mirrored(masks[lump]))
        square = squares[REDRAW_SAME.get(lump, lump)]
        held[lump] = (with_redrawn_hand(lump, a, mirrored(masks[lump]), square), held[lump][1])
    drawn = {lump: (pose(lump), [g, mag]) for lump in POSES}
    drawn.update({"SVPRF0": (side, [g, mag]), "SVPRG0": (side, [g]), "SVPRH0": (side, [frame, back, mag])})
    for lump in REDRAW_KIND:                                # floating hands: the forearm cut off past the cuff
        a, grab = held[lump]
        a, masks[lump] = float_held(a, mirrored(masks[lump]), *drawn[lump])
        masks[lump] = mirrored(masks[lump])
        held[lump] = (a, grab)
    for lump in ("SVPSA0", "SVPSB0"):                       # the grip's end past the old canvas' bottom
        a, grab = held[lump]
        last = int(np.nonzero((a[..., 3] > 0).any(1))[0].max())
        held[lump] = (extended(a, *drawn[lump], last), grab)
    held = {lump: (smooth_marked(a, lump), grab) for lump, (a, grab) in held.items()}
    held["SVPRA0"] = held["SVPSA0"]
    for lump, (a, grab) in held.items():
        save(lump, a, grab, mirror=lump not in REDRAW_KIND and lump != "SVPRA0")
    ref = held["SVPRF0"][0]
    ha, hc, hb, rack, pull = other_hands(side, mag, slide, ref, mirrored(masks["SVPRF0"]),
                                         [k for k in ("mag", "rack") if "hand_" + k in redraw])
    save("SVPHA0", ha, mirror=False)
    save("SVPHB0", add_marked(erase_marked(hb, "SVPHB0"), "SVPHB0"), (GRAB[0] + HAND_LEFT, GRAB[1]), mirror=False)
    print("GRASP_X / _Y (the magazine's base in SVPH A)", GRASP_AT)
    print("PINCH_X / _Y (the grip in SVPH B)", GRIP_AT)
    print("RACK_X / _Y (the slide point it grips)", rack.round(1))
    print("PULL_X / _Y (the slide's pull back, canvas pixels)", pull.round(2))
    # the magazine falling out: as it stood in the side pose, and tumbled
    m0 = finish(render_at(mag, side, (SIZE, SIZE)))
    tilt = side[:2] + (side[2] + 35,) + side[3:]
    base = to_canvas((MAG_AT[0], MAG_AT[1], 0), side)
    m1 = finish(render_at(mag, tilt, (SIZE, SIZE)))
    shift = (base - to_canvas((MAG_AT[0], MAG_AT[1], 0), tilt)).round().astype(int)
    m1 = np.roll(np.roll(m1, shift[1], 0), shift[0], 1)
    save("SVPMA0", m0)
    save("SVPMB0", m1)
    save("SVPHC0", hc, mirror=False)
    save("SVPGA0", pickup([g, mag]), None, mirror=False)
    # the points SurvPistol moves its overlays by (weapon canvas pixels)
    up = to_canvas(np.array((MAG_AT[0], MAG_AT[1], 0)) + mag_axis(), side) - base
    print("MAG_X / _Y (the magazine's base, in the pistol)", (mirror_x(base[0]), base[1]))
    print("MAG_UP (canvas pixels per unit up the grip)", (-up[0] if MIRROR else up[0], up[1]))
    if sheet_path:
        order = ["SVPSA0", "SVPSB0", "SVPRB0", "SVPRC0", "SVPRD0", "SVPRE0", "SVPRF0", "SVPRG0", "SVPRH0"]
        sheet(sheet_path, [held[n][0] for n in order] + [mirrored(x) for x in (m0, m1)] + [ha, hb, hc])


def sheet(path, pics):
    h = max(p.shape[0] for p in pics)
    row = []
    for p in pics:
        c = np.full((h, p.shape[1] + 4, 3), 70.0)
        al = p[..., 3:] / 255
        c[:p.shape[0], :p.shape[1]] = p[..., :3] * al + 70 * (1 - al)
        row.append(c)
    o = np.concatenate(row, 1).repeat(2, 0).repeat(2, 1)
    write_png(path, [[tuple(int(v) for v in q) + (255,) for q in r] for r in o], alpha=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--fit" in args:
        g = gun()
        pts = g.where()
        pts = pts[np.random.default_rng(1).choice(len(pts), min(len(pts), 30000), replace=False)]
        for new, src in HANDS.items():
            if len(args) > 1 and new not in args:
                continue
            a, _ = load(src)
            hand = hand_mask(a)
            old = (a[..., 3] > 100) & ~hand
            hue, sat, val = hsv(a)
            if src == "SVPSB0":
                old &= ~((hue < 60) & (val > 0.7) & (sat > 0.3))        # not the flash
            sc, p = refine(pts, NEAR[new], old, hand) if new in NEAR else fit(pts, old, hand)
            print('    "%s": (%s),  # %.3f' % (new, ", ".join("%.2f" % v for v in p), sc), flush=True)
        sys.exit()
    redraw = ()
    if "--redraw" in args:
        names = [a for a in args if a in REDRAW_KIND or a in ("hand_mag", "hand_rack")]
        redraw = names or list(REDRAW_KIND)
    build(args[args.index("--sheet") + 1] if "--sheet" in args else None, redraw)
