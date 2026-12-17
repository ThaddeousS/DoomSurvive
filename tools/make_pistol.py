"""The held pistol's sprites (sprites/pistol/), rendered from the repaired pistol's mesh (tools/gen_props.py repaired_pistol: the seated
marine's broken pistol put back together by hand, wooden grip and parts, wire) in the olive gloved hands the old revolver sprites had.

  python tools/make_pistol.py [--fit] [--sheet FILE.png]
numpy + scipy; references/ (git-ignored) holds the mesh and the old revolver sprites (references/sprites/revolver/).

Each old frame gives its hand: the glove and forearm (hand_mask: by colour) are kept pixel for pixel; the revolver round them goes.
The new pistol is posed to cover where the revolver was (fit: rotation, size and place found by matching silhouettes outside the
hand; --fit searches again, else POSES), rendered under the hand at the sprite's pixel size and finished with the old sprites' outline.

Frames (SurvPistol): SVPS A ready (posed pointing ahead: AHEAD), B firing (A kicked, KICK; an X of fire on the muzzle, cross(), in the old flame's colours);
SVPR A = SVPS A, B-E turning it on its side, F on its side, G its magazine out, H the slide back (it snaps forward once the new magazine is in). The reload's other hand
(overlay SVPH): A the gun hand's fist mirrored, wrapped round the new magazine (fist()), C that magazine alone (drawn behind the gun,
A in front); the magazine dropping out (overlay SVPM A-B). All on the weapon's 128x128 canvas with its offsets, so canvas points line up; the tool prints the points SurvPistol
needs (MAG_*, GRASP_*).
"""
import math
import os
import struct
import sys

import numpy as np
from scipy import ndimage, optimize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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
    p = POSES["SVPRE0"]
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


def compose(hand_from, shapes, p):
    a, grab = load(hand_from)
    hand = hand_mask(a)
    out = finish(render_at(shapes, p, hand.shape))
    out[hand] = a[hand]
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
    return out, grab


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


def fist(p, mag):
    """The reload's other hand with the new magazine: the gun hand's fist round the revolver's grip in SVPRE0, mirrored into a left hand
    and turned so the grip's way through it is the magazine's in pose p, the magazine behind it where the grip was, all fingers round it.
    Returns the hand, the magazine (drawn apart: the hand goes in front of the gun, the magazine behind it, into the grip) and the
    magazine base's point (canvas)."""
    a, _ = load("SVPRE0")
    a[~hand_mask(a)] = 0
    a = a[:, ::-1]
    e = POSES["SVPRE0"]
    up = lambda pp: to_canvas(np.array((MAG_AT[0], 0, 0)) + mag_axis(), pp) - to_canvas((MAG_AT[0], 0, 0), pp)
    ang = lambda d: math.degrees(math.atan2(d[0], -d[1]))
    grip = to_canvas((MAG_AT[0], MAG_AT[1] + FIST_DOWN, 0), e)
    held = np.array((SIZE - 1 - grip[0], grip[1]))                     # mirrored
    turn = ang(up(p)) - (-ang(up(e)))                                   # screen degrees, clockwise
    # turn about the held point, nearest pixel (keeps the pixel art)
    ys, xs = np.mgrid[0:SIZE, 0:SIZE].astype(float)
    t = math.radians(-turn)
    sx = held[0] + (xs - held[0]) * math.cos(t) - (ys - held[1]) * math.sin(t)
    sy = held[1] + (xs - held[0]) * math.sin(t) + (ys - held[1]) * math.cos(t)
    ix, iy = np.round(sx).astype(int), np.round(sy).astype(int)
    ok = (ix >= 0) & (ix < SIZE) & (iy >= 0) & (iy < SIZE)
    hand = np.zeros((SIZE, SIZE, 4))
    hand[ok] = a[iy[ok], ix[ok]]
    base = to_canvas((MAG_AT[0], MAG_AT[1], 0), p)
    m = finish(render_at(mag, p, (SIZE, SIZE)))
    dy, dx = (held - base)[::-1].round().astype(int)
    m = np.roll(np.roll(m, dy, 0), dx, 1)
    k = np.round(FIST_SHIFT).astype(int)
    hand = np.roll(np.roll(hand, -k[1], 0), -k[0], 1)
    m[hand[..., 3] > 100] = 0                                           # the fingers are in front of it
    return hand, m, held.round().astype(int)


FIST_SHIFT = np.array((12.0, 0.0))  # the magazine this far right of where the revolver's grip went through the fist (pixels)
FIST_DOWN = 2.4             # how far below the old grip's bottom (units) the fist holds the magazine's base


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


def save(lump, a, grab=GRAB):
    q = [[tuple(int(v) for v in px) for px in row] for row in np.clip(np.round(a), 0, 255).astype(int)]
    write_png(sprite_path(lump), q, alpha=True, grab=grab)


def build(sheet_path=None):
    g = gun()
    mag = magazine()
    slide, frame = g.cut_by((0, 1, 0), SLIDE_CUT)
    back = slide.moved(by=(SLIDE_BACK, 0, 0))
    out = {}
    for lump in POSES:
        out[lump] = compose(lump, [g, mag], pose(lump))
    out["SVPRA0"] = out["SVPSA0"]
    side = side_pose()
    out["SVPRF0"] = compose("SVPRE0", [g, mag], side)
    out["SVPRG0"] = compose("SVPRE0", [g], side)
    out["SVPRH0"] = compose("SVPRE0", [frame, back, mag], side)
    for lump, (a, grab) in out.items():
        save(lump, a, grab)
    # the magazine falling out: as it stood in the side pose, and tumbled
    m0 = finish(render_at(mag, side, (SIZE, SIZE)))
    tilt = side[:2] + (side[2] + 35,) + side[3:]
    base = to_canvas((MAG_AT[0], MAG_AT[1], 0), side)
    m1 = finish(render_at(mag, tilt, (SIZE, SIZE)))
    shift = (base - to_canvas((MAG_AT[0], MAG_AT[1], 0), tilt)).round().astype(int)
    m1 = np.roll(np.roll(m1, shift[1], 0), shift[0], 1)
    save("SVPMA0", m0)
    save("SVPMB0", m1)
    ha, hc, grasp = fist(side, mag)
    save("SVPHA0", ha)
    save("SVPHC0", hc)
    save("SVPGA0", pickup([g, mag]), None)
    # the points SurvPistol moves its overlays by (weapon canvas pixels)
    up = to_canvas(np.array((MAG_AT[0], MAG_AT[1], 0)) + mag_axis(), side) - base
    print("MAG_X / _Y (the magazine's base, in the pistol)", base.round(1))
    print("MAG_UP (canvas pixels per unit up the grip)", up.round(2))
    print("GRASP_X / _Y (the magazine's base in the fist, SVPH A)", grasp)
    if sheet_path:
        order = ["SVPSA0", "SVPSB0", "SVPRB0", "SVPRC0", "SVPRD0", "SVPRE0", "SVPRF0", "SVPRG0", "SVPRH0"]
        sheet(sheet_path, [out[n][0] for n in order] + [m0, m1, ha, hc])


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
    build(args[args.index("--sheet") + 1] if "--sheet" in args else None)
