"""The held shotgun's sprites (sprites/shotgun/), rendered from the sawed-off's mesh (tools/generate/gen_props.py sawed_off: an
over-under double barrel cut down and repaired by hand, the way Jane made hers; Z-Image Turbo drew it over the outlines of Jane's gun,
TRELLIS.2 made the mesh) in the pistol's black-gloved right hand.

  python tools/make/make_shotgun.py [--sheet FILE.png] [--draw]
--draw has ComfyUI draw the reload's other hand again (HAND_PICTURE, EMPTY_PICTURE; drawn anyway when missing). numpy + scipy;
references/ (git-ignored) holds the mesh and the hand pictures (references/sprites/shotgun/).

The gun hand is the pistol's (sprites/pistol/, the frames RELOAD names): its glove and forearm pixel for pixel, the mask
make_pistol's own build takes them by (pistol_hand), so it is the same black glove. Each pistol frame's pose, mirrored (mirrored():
the sprites are saved right-handed, the shotgun's muzzle is at +x), puts the shotgun's grip (GRIP) where the pistol's was in the fist;
it is rendered under the hand at the sprite's pixel size and finished like the pistol (make_pistol.finish: darkened steel, outline).

Frames (SurvShotgun): SVOA A ready (the pistol's own ready pose, pointing ahead into the screen, in perspective: EYE), B the shot (kicked, KICK;
Jane's muzzle flash picture, references/npc/jane/concept/flash.png, behind the gun at the muzzles). The reload, SVOB A-H (RELOAD): turned
onto its side in the pistol's reload hands (SVPR C, D, E and F-H's side pose), broken open about the hinge pin (HINGE: the receiver is
cut there, parts(); the barrels and fore-end drop, opened()) and turned toward the eye so the chambers show, empty (black bores) or
loaded (brass heads), snapped shut. SVOE A-D a spent shell tumbling, centred on the upper chamber's mouth in SVOB E; SVOG A the other
(left) hand holding two fresh shells, their tips at the chambers' mouths, B the same hand empty (ComfyUI pictures, cut out, levelled to
the gun hand's glove: other_hands()); SVOI A the pickup (TEXTURES.txt sizes it: gen_textures SPRITES). Every held sprite is on one
W x H canvas with the same offsets, so the canvas points it prints (MOUTH_*, EJECT) are SurvShotgun's.
"""
import math
import os
import pickle
import struct
import sys

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import ROOT, sprite_path  # noqa: E402

REF = os.path.join(ROOT, "references", "sprites", "shotgun")
W, H = 256, 208                     # the canvas (pixels): the pistol's 128 x 144 frame at PISTOL_AT in it
PISTOL_AT = (64, 64)                # where the pistol's frame (and so its hand) sits on this canvas
# the mesh's box (model units): muzzle at +x, grip at -x, up y, across z
BOX = ((-15, 15), (0, 11), (-1.6, 1.6))
HINGE = (-5.3, 7.15)                # the hinge pin (x, y): the barrels (everything past x HINGE[0]) turn about it
BORES = (8.1, 9.7)                  # the two barrels' axes (y), at z BORE_Z
BORE_Z = 0.1
BORE_R = 0.52
GRIP = (-12.6, 3.6, 0.0)            # the grip's middle (model space): goes where the pistol's grip was in the fist


def mesh():
    """The sawed-off's mesh (cached: the scan takes a while)."""
    from props_scans import scan
    cache = os.path.join(REF, "sawed_off.pkl")
    src = os.path.join(ROOT, "references", "props", "models", "sawed_off_dense.glb")
    if os.path.exists(cache) and os.path.getmtime(cache) > os.path.getmtime(src):
        return pickle.load(open(cache, "rb"))
    g = scan("sawed_off", *BOX, turn=0, density=9)
    os.makedirs(REF, exist_ok=True)
    pickle.dump(g, open(cache, "wb"))
    return g


def read_sprite(lump):
    path = sprite_path(lump)
    d = open(path, "rb").read()
    i = d.find(b"grAb")
    grab = struct.unpack(">ii", d[i + 4:i + 12]) if i > 0 else None
    return np.array(read_png(path)[2], float), grab


def pistol_hand(lump):
    """A pistol frame (as saved) and its hand's pixels: the mask make_pistol's own build takes the hand by (compose: the old
    revolver frame's hand, mirrored), on the saved frame's solid pixels. Also the pistol's pose there as one of ours (mirrored()) and
    its grip point (canvas pixels). "side" = SVPR F-H's pose (E's hand)."""
    import make_pistol as mp
    src = "SVPRE0" if lump == "side" else lump
    a, grab = read_sprite("SVPRF0" if lump == "side" else lump)
    g = mp.gun()
    p = mp.side_pose() if lump == "side" else mp.pose(lump)
    out, _ = mp.compose(src, [g, mp.magazine()], p)
    m = mp.mirrored(mp.HAND_PIXELS[id(out)])
    hand = np.zeros(a.shape[:2], bool)
    hand[:m.shape[0], :m.shape[1]] = m
    hand &= a[..., 3] > 127
    grip = mp.to_canvas(mp.GRIP, p)
    return a, hand, mirrored(p), np.array((mp.mirror_x(grip[0]), grip[1])), grab


FLIP = np.diag((-1.0, 1.0, 1.0))


def mirrored(p):
    """A pistol pose (make_pistol: yaw, pitch, roll, scale, x, y; drawn left-handed, muzzle at -x) as the turn that draws the
    shotgun (muzzle at +x) held the same way in the mirrored, right-handed sprite: S R S, S flipping x (the screen's mirror, and the
    gun turned end for end about its upright, which flips its across too: thin, so the same)."""
    import make_pistol as mp
    return FLIP @ mp.rot(*p[:3]) @ FLIP


def rot(yaw, pitch, roll):
    a, b, c = (math.radians(v) for v in (yaw, pitch, roll))
    ry = np.array(((math.cos(a), 0, math.sin(a)), (0, 1, 0), (-math.sin(a), 0, math.cos(a))))
    rx = np.array(((1, 0, 0), (0, math.cos(b), -math.sin(b)), (0, math.sin(b), math.cos(b))))
    rz = np.array(((math.cos(c), -math.sin(c), 0), (math.sin(c), math.cos(c), 0), (0, 0, 1)))
    return rz @ rx @ ry


# Held sprites are drawn in perspective (an orthographic gun pointing ahead would show only the back of its receiver): every point is
# pulled toward CROSS, the canvas point the engine draws on the crosshair (the canvas' left / top on the 320 x 200 screen are -grab x /
# 32 - grab y, the weapon is scaled 0.8 toward the screen's bottom middle), by EYE / (EYE + its depth behind the pose's own point).
CROSS = (110.0, 76.0)
EYE = 24.0                          # the eye's distance in front of the grip (model units): smaller = stronger perspective


def project(v, p):
    """View-space points (after the turn) -> canvas pixels, in perspective."""
    m, s, cx, cy, zref = p
    x, y = cx + v[..., 0] * s, cy - v[..., 1] * s
    f = EYE / np.maximum(EYE + (zref - v[..., 2]), 1.0)
    return np.stack((CROSS[0] + (x - CROSS[0]) * f, CROSS[1] + (y - CROSS[1]) * f), -1)


def to_canvas(pt, p):
    """Model point -> canvas pixels at pose p = (turn matrix, pixels per unit, origin x, origin y, the depth drawn unscaled)."""
    return project(np.asarray(pt, float) @ p[0].T, p)


def placed(m, s, at, pt=GRIP):
    """The pose with turn m and scale s that puts model point pt on canvas point at (drawn there unscaled)."""
    q = np.asarray(pt, float) @ np.asarray(m).T
    return (np.asarray(m), s, at[0] - q[0] * s, at[1] + q[1] * s, q[2])


def render_at(shapes, p, shape=(H, W)):
    """The shapes at pose p, in perspective: each vertex moved to where project() draws it, then drawn straight on."""
    import make_pistol as mp
    m, s, cx, cy, zref = p
    from props3d import render
    turned = []
    for q in shapes:
        t = q.moved(turn=m)
        c = project(t.v, p)
        t.v = np.stack(((c[:, 0] - cx) / s, (cy - c[:, 1]) / s, t.v[:, 2]), -1)
        turned.append(t)
    img = render(turned, front=True, scale=s).astype(float)
    pts = np.concatenate([q.v[q.f].reshape(-1, 3) for q in turned])
    lo, hi = pts.min(0), pts.max(0)
    mid = (lo + hi) / 2
    h, w = img.shape[:2]
    left, top = int(round(cx + mid[0] * s - w / 2)), int(round(cy - mid[1] * s - h / 2))
    out = np.zeros(shape + (4,))
    Hh, Ww = shape
    ys, xs = np.mgrid[0:h, 0:w]
    Y, X = ys + top, xs + left
    ok = (Y >= 0) & (Y < Hh) & (X >= 0) & (X < Ww)
    out[Y[ok], X[ok]] = img[ok]
    return mp.finish(out)


# the ready pose is the pistol's own (SVPS A, pointing ahead into the screen, seen from behind: make_pistol AHEAD), mirrored,
# the grip in its fist (pose_of)
SCALE = 8.0
KICK = (7, 4)                       # the shot: pitched up this much, everything raised this many pixels
PISTOL_SCALE = 12.71                # the pistol's ready frame's pixels per unit: the reload frames' scale is theirs x SCALE / this
# the reload, SVOB: (the pistol frame whose hand and pose it takes ("side" = SVPR F-H's), the gun pitched toward the eye (degrees,
# the hand stays), the hinge open (degrees), chambers loaded). SurvShotgun plays A-H, then C-A back to the ready frame.
RELOAD = {
    "A": ("SVPRC0", 0, 0, False),
    "B": ("SVPRD0", 0, 0, False),
    "C": ("SVPRE0", 0, 0, False),
    "D": ("side", 12, 22, False),           # breaking open
    "E": ("side", 25, 42, False),           # open: the spent shells fly out (SVOE overlays)
    "F": ("side", 25, 42, True),            # the fresh ones pushed in (SVOG A, then B)
    "G": ("side", 12, 14, True),            # snapped shut
    "H": ("SVPRE0", 0, 0, True),
}
OPEN = "E"                          # the frame the overlays' points are taken from
STEEL_FACE = (62, 62, 66)
BORE = (10, 10, 12)
BRASS = (196, 152, 70)
PRIMER = (150, 120, 80)
HULL = (150, 28, 24)
SHELL_LEN = 2.8                     # a 12 gauge shell (model units: the barrels' bore is about 1)
SHELL_HEAD = 0.55                   # its brass head
FLASH_SRC = os.path.join(ROOT, "references", "npc", "jane", "concept", "flash.png")
FLASH_PX = 56


def parts(loaded):
    """(the receiver and grip, the barrels with fore-end): the mesh cut at the hinge, each cut face closed by a steel breech plate;
    the barrels' plate has the two chambers, empty (black bores) or loaded (brass heads)."""
    from props3d import Build
    barrels, frame = mesh().cut_by((1, 0, 0), HINGE[0])
    hx, hy = HINGE
    top = max(BORES) + 0.75
    f = Build(density=9)                                   # the standing breech: faces the muzzle
    f.quad((hx - 0.02, top, -0.85), (hx - 0.02, top, 0.85), (hx - 0.02, hy, -0.85), STEEL_FACE)
    for y in BORES:
        f.disc((hx - 0.01, y, BORE_Z), (1, 0, 0), 0.12, (150, 150, 150), sides=8)
    b = Build(density=9)                                   # the barrels' breech: faces the grip
    b.quad((hx + 0.02, top, 0.85), (hx + 0.02, top, -0.85), (hx + 0.02, hy, 0.85), STEEL_FACE)
    for y in BORES:
        if loaded:
            b.disc((hx + 0.01, y, BORE_Z), (-1, 0, 0), BORE_R + 0.08, BRASS, sides=12)
            b.disc((hx + 0.0, y, BORE_Z), (-1, 0, 0), 0.16, PRIMER, sides=8)
        else:
            b.disc((hx + 0.01, y, BORE_Z), (-1, 0, 0), BORE_R, BORE, sides=12)
    return [frame, f.shape(colours=12)], [barrels, b.shape(colours=12)]


def opened(barrels, angle):
    """The barrels turned down about the hinge pin by angle degrees (the muzzles drop)."""
    t = math.radians(angle)
    m = np.array(((math.cos(t), math.sin(t), 0), (-math.sin(t), math.cos(t), 0), (0, 0, 1)))
    return [q.moved(turn=m, at=(HINGE[0], HINGE[1], 0)) for q in barrels]


def shell(spent=False):
    """A shotgun shell along +x, its brass head at x 0."""
    from props3d import Build
    b = Build(density=12)
    b.tube((0, 0, 0), (SHELL_HEAD, 0, 0), BORE_R + 0.06, BRASS, sides=12)
    b.tube((SHELL_HEAD, 0, 0), (SHELL_LEN, 0, 0), BORE_R - 0.02, HULL, sides=12)
    if spent:
        b.disc((SHELL_LEN + 0.01, 0, 0), (1, 0, 0), BORE_R - 0.06, (60, 14, 12), sides=10)   # the burnt open crimp
    return b.shape(colours=12)


def flash():
    """Jane's muzzle flash picture: brightness = alpha, FLASH_PX wide, and its middle."""
    rgb = np.array(read_png(FLASH_SRC)[2], float)[..., :3]
    alpha = np.clip((rgb.max(2) - 24) * 1.3, 0, 255)
    ys, xs = np.nonzero(alpha > 40)
    rgba = np.dstack([rgb, alpha])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    mid = np.array((np.average(xs, weights=alpha[ys, xs]) - xs.min(), np.average(ys, weights=alpha[ys, xs]) - ys.min()))
    k = FLASH_PX / rgba.shape[1]
    out = np.dstack([ndimage.zoom(rgba[..., c], k, order=1) for c in range(4)]).clip(0, 255)
    return out, mid * k


def pistol_hands():
    """pistol_hand of every frame used (cached in REF: it scans and composes the pistol again)."""
    cache = os.path.join(REF, "pistol_hands.pkl")
    lumps = ["SVPSA0"] + sorted({v[0] for v in RELOAD.values()})
    srcs = [sprite_path(l) for l in ("SVPSA0", "SVPRC0", "SVPRD0", "SVPRE0", "SVPRF0")]
    if os.path.exists(cache) and all(os.path.getmtime(cache) > os.path.getmtime(f) for f in srcs):
        got = pickle.load(open(cache, "rb"))
        if all(l in got for l in lumps):
            return got
    got = {l: pistol_hand(l) for l in lumps}
    os.makedirs(REF, exist_ok=True)
    pickle.dump(got, open(cache, "wb"))
    return got


def on_canvas(a, hand):
    """A pistol frame and its hand mask moved onto this canvas (PISTOL_AT)."""
    ox, oy = PISTOL_AT
    img = np.zeros((H, W, 4))
    img[oy:oy + a.shape[0], ox:ox + a.shape[1]] = a
    mask = np.zeros((H, W), bool)
    mask[oy:oy + hand.shape[0], ox:ox + hand.shape[1]] = hand
    return img, mask


def held(hand, p, shapes):
    """The gun (shapes at pose p) under a hand (its pistol frame on this canvas, its mask)."""
    img, mask = hand
    out = render_at(shapes, p)
    out[mask] = img[mask]
    return out


def pose_of(lump, hands, pitch=0.0):
    """The shotgun in the hand of a pistol frame: that frame's pose mirrored, its grip in the fist, turned pitch degrees toward the
    eye (the hand stays)."""
    import make_pistol as mp
    a, hand, m, grip, grab = hands[lump]
    s = (mp.pose("SVPRE0") if lump == "side" else mp.pose(lump))[3] * SCALE / PISTOL_SCALE
    return placed(rot(0, pitch, 0) @ m, s, grip + np.array(PISTOL_AT, float))


def chamber_mouths(p, hinge):
    """The chambers' mouths (upper, lower; canvas pixels) and the barrels' way from them (a unit canvas vector), barrels open."""
    t = math.radians(hinge)
    out = []
    for y in sorted(BORES, reverse=True):
        v = np.array((0.0, y - HINGE[1]))
        q = np.array((HINGE[0] + v[1] * math.sin(t), HINGE[1] + v[1] * math.cos(t), BORE_Z))
        out.append(to_canvas(q, p))
    axis = to_canvas((HINGE[0] + math.cos(t), HINGE[1] - math.sin(t), BORE_Z), p) - to_canvas((HINGE[0], HINGE[1], BORE_Z), p)
    return out, axis / np.linalg.norm(axis)


# The reload's other (left) hand: one ComfyUI picture of a black-gloved left hand holding two shells upright (HAND_PICTURE), and one
# of the same hand open and empty (EMPTY_PICTURE), cut out (BiRefNet), turned so the shells point into the chambers (forearm off to
# the left: the left arm reaching across), scaled to HAND_W across, the glove levelled to the gun hand's (make_pistol.finish_hand),
# the forearm cut ARM_LEN past the cuff (make_pistol.float_hand). SVOG A holds the shells, their tips at the chambers' mouths (the
# overlay at 0, 0); B is the empty hand in the same place.
HAND_PICTURE = ("A man's left hand in a worn black leather tactical glove with a bare forearm, seen from the side, the forearm coming up"
                " from the bottom of the picture, the hand holding two red plastic shotgun shells with short brass bases upright side by"
                " side between its thumb and fingers, the shells' red ends sticking out above the fingers.", 1)
EMPTY_PICTURE = ("A man's left hand in a worn black leather tactical glove with a bare forearm, seen from the side, the forearm coming up"
                 " from the bottom of the picture, the hand open and relaxed, fingers together and slightly bent, thumb pressing forward,"
                 " empty.", 1)
HAND_W = 44                         # the hand's width on the canvas (pixels): about the gun hand's
HAND_TURN = 50                      # the hand turned this much further (counter-clockwise) about the shells' tips: its forearm comes from
                                    # the lower left (along the barrels it came from above: an arm out of nowhere)
TIP_IN = 2.0                        # the shells' tips this far (pixels) into the chambers in SVOG A


def hand_picture(name, text, seed, draw):
    """RGBA (0..255 float) of a hand picture, cut out; drawn first if asked or missing."""
    import comfy
    path = os.path.join(REF, name + ".png")
    cut = path[:-4] + "_cut.png"
    if draw or not os.path.exists(cut):
        from redraw_weapons import STYLE
        os.makedirs(REF, exist_ok=True)
        open(path, "wb").write(comfy.picture(text + STYLE.replace(" worn and dirty.", ""), seed=seed))
        open(cut, "wb").write(comfy.cutout(path))
    return np.array(read_png(cut)[2], np.uint8).astype(float)


def shells_in(pic):
    """The red hulls in the shells picture: their mask, the tips' middle (picture pixels, x y) and the shells' way to their tips."""
    import make_pistol as mp
    hue, sat, val = mp.hsv(pic)
    red = (pic[..., 3] > 128) & ((hue < 18) | (hue > 340)) & (sat > 0.5) & (val > 0.3)
    lab, n = ndimage.label(red)
    size = ndimage.sum(red, lab, range(1, n + 1))
    red = np.isin(lab, 1 + np.argsort(size)[-2:])
    ys, xs = np.nonzero(red)
    pts = np.stack((xs, ys), 1).astype(float)
    c = pts.mean(0)
    w, v = np.linalg.eigh(np.cov((pts - c).T))
    d = v[:, -1]
    if d[1] > 0:                                            # toward the tips: up the picture
        d = -d
    along = (pts - c) @ d
    tip = c + d * along.max()
    return red, tip, d


def place(pic, k, turn, pic_pt, at):
    """The picture scaled by k, turned by turn degrees (counter-clockwise on screen) about pic_pt, which goes to canvas point at."""
    al = pic[..., 3:] / 255
    t = math.radians(turn)
    r = np.array(((math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t))))   # canvas (x, y down) <- picture, counter-clockwise
    inv = np.linalg.inv(r * k)
    off = np.asarray(pic_pt, float) - inv @ np.asarray(at, float)
    m_yx = inv[::-1, ::-1]
    out = np.zeros((H, W, 4))
    src = np.concatenate([pic[..., :3] * al, al * 255], -1)
    for c in range(4):
        out[..., c] = ndimage.affine_transform(src[..., c], m_yx, offset=off[::-1], output_shape=(H, W), order=1)
    a = np.clip(out[..., 3] / 255, 0, 1)
    out[..., :3] = out[..., :3] / np.maximum(a, 1e-3)[..., None]
    out[..., 3] = a * 255
    return out


def other_hands(mouths, axis, ref, ref_hand, draw=False):
    """SVOG A (with the shells) and B (empty), on the canvas."""
    import make_pistol as mp
    pic = hand_picture("hand_shells", *HAND_PICTURE, draw)
    empty = hand_picture("hand_empty", *EMPTY_PICTURE, draw)
    red, tip, d = shells_in(pic)
    hue, sat, val = mp.hsv(pic)
    brass = (pic[..., 3] > 128) & (hue > 28) & (hue < 62) & (sat > 0.35) & (val > 0.35)
    brass &= ndimage.binary_dilation(red, iterations=40)     # only at the shells
    solid = pic[..., 3] > 128
    xs = np.nonzero((solid & ~red).any(0))[0]
    k = HAND_W / max(xs.max() - xs.min(), 1)
    # turn the shells' way (d, picture) onto the barrels' way (axis, canvas): counter-clockwise angle on screen
    ang = math.degrees(math.atan2(-axis[1], axis[0]) - math.atan2(-d[1], d[0])) + HAND_TURN
    at = (mouths[0] + mouths[1]) / 2 + axis * TIP_IN
    a = mp.float_hand(mp.finish_hand(keep_shells(place(pic, k, ang, tip, at), place(red_mask(red | brass), k, ang, tip, at)), ref, ref_hand))
    # the empty hand: its fingertips where the shells' bases were
    es = empty[..., 3] > 128
    ys, xs = np.nonzero(es)
    top = np.array((xs[ys < ys.min() + 30].mean(), ys.min()))
    ke = HAND_W / max(np.ptp(xs), 1)
    t = math.radians(HAND_TURN)
    way = np.array((axis[0] * math.cos(t) + axis[1] * math.sin(t), -axis[0] * math.sin(t) + axis[1] * math.cos(t)))
    back = at - way * (SHELL_LEN * SCALE * 0.5)
    b = mp.float_hand(mp.finish_hand(place(empty, ke, ang, top, back), ref, ref_hand))
    return a, b


def red_mask(red):
    m = np.zeros(red.shape + (4,))
    m[red] = 255
    return m


def keep_shells(a, red):
    """finish_hand takes every non-skin pixel for glove: the shells' pixels (red[..., 3]) and colours are kept to be put back after it."""
    KEEP.append((red[..., 3] > 127, a[..., :3].copy()))
    return a


KEEP = []


def finish_with_shells(a):
    """The shells' own colours back on a finished hand (finish_hand made them glove), with their dark outline kept."""
    for m, col in KEEP:
        inner = m & (a[..., 3] > 127) & ndimage.binary_erosion(a[..., 3] > 127)
        a[inner, :3] = col[inner]
    return a


def build(sheet_path=None, draw=False):
    import make_pistol as mp
    hands = pistol_hands()
    canvas = {l: on_canvas(v[0], v[1]) for l, v in hands.items()}
    grab = (hands["SVPSA0"][4][0] + PISTOL_AT[0], hands["SVPSA0"][4][1] + PISTOL_AT[1])
    out = {}
    frame0, barrels0 = parts(True)
    ready_hand = canvas["SVPSA0"]
    grip = hands["SVPSA0"][3] + np.array(PISTOL_AT, float)
    out["SVOAA0"] = held(ready_hand, pose_of("SVPSA0", hands), frame0 + barrels0)
    # the shot: kicked up, the flash behind the gun at the muzzles
    up = np.array((0, -KICK[1]))
    kicked = (np.roll(ready_hand[0], -KICK[1], 0), np.roll(ready_hand[1], -KICK[1], 0))
    p_shot = placed(rot(0, KICK[0], 0) @ hands["SVPSA0"][2], SCALE, grip + up)
    shot = held(kicked, p_shot, frame0 + barrels0)
    fl, mid = flash()
    at = to_canvas((BOX[0][1] + 0.3, sum(BORES) / 2, BORE_Z), p_shot)
    y0, x0 = int(round(at[1] - mid[1])), int(round(at[0] - mid[0]))
    for (y, x), px in np.ndenumerate(fl[..., 3]):
        Y, X = y + y0, x + x0
        if px > 8 and 0 <= Y < H and 0 <= X < W and shot[Y, X, 3] < 128:
            shot[Y, X, :3], shot[Y, X, 3] = fl[y, x, :3], min(255, px * 1.4)
    out["SVOAB0"] = shot
    open_pose = None
    for k, (lump, pitch, hinge, loaded) in RELOAD.items():
        frame, barrels = parts(loaded)
        p = pose_of(lump, hands, pitch)
        out["SVOB%s0" % k] = held(canvas[lump], p, frame + opened(barrels, hinge))
        if k == OPEN:
            open_pose, open_hinge = p, hinge
    mouths, axis = chamber_mouths(open_pose, open_hinge)
    # the spent shell tumbling, its middle at the upper chamber's mouth (SurvShotgun moves the overlays from there)
    sp = shell(spent=True)
    for i, f in enumerate("ABCD"):
        m = rot(0, 0, 90 * i) @ open_pose[0]
        q = placed(m, open_pose[1], mouths[0], pt=(SHELL_LEN / 2, 0, 0))
        out["SVOE%s0" % f] = render_at([sp], q)
    ref, ref_hand = hands["side"][0], hands["side"][1]
    KEEP.clear()
    ha, hb = other_hands(mouths, axis, ref, ref_hand, draw)
    out["SVOGA0"] = finish_with_shells(ha)
    out["SVOGB0"] = hb
    out["SVOIA0"] = mp.finish(pickup_of(frame0 + barrels0))
    for lump, a in out.items():
        save(lump, a, None if lump == "SVOIA0" else grab)
    print("grab", grab)
    print("MOUTH_X / _Y (the upper chamber in SVOB %s; canvas pixels)" % OPEN, mouths[0].round(1), "lower", mouths[1].round(1))
    print("EJECT (the barrels' way there, reversed: where the shells fly)", (-axis).round(2))
    if sheet_path:
        sheet(sheet_path, [out[l] for l in out if l != "SVOIA0"])
    return out


def pickup_of(shapes):
    """SVOI A: the shotgun on its side, muzzle left, PICKUP_W wide."""
    from props3d import render
    img = render([q.moved(turn=FLIP @ np.diag((1.0, 1.0, -1.0))) for q in shapes], front=True, scale=1).astype(float)
    k = (PICKUP_W - 2) / img.shape[1]
    return render([q.moved(turn=FLIP @ np.diag((1.0, 1.0, -1.0))) for q in shapes], front=True, scale=k).astype(float)


PICKUP_W = 140


def save(lump, a, grab):
    q = [[tuple(int(v) for v in px) for px in row] for row in np.clip(np.round(a), 0, 255).astype(int)]
    write_png(sprite_path(lump), q, alpha=True, grab=grab)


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
    build(args[args.index("--sheet") + 1] if "--sheet" in args else None, "--draw" in args)
