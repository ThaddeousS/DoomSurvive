"""Redraws the flat sprites (held weapons, their pickups, portals, fire, smoke) in the look of the marines: each
old sprite is the plan for a new picture from the local ComfyUI (Z-Image Turbo), finished at the old canvas, frame letter and offsets, so
no code changes.

  python tools/redraw_sprites.py draw [names]    references/sprites/gen/<lump>.png (names: lumps or groups; --seed N)
  python tools/redraw_sprites.py build [names]   sprites/<object>/<lump>.png from it
  python tools/redraw_sprites.py all [names]
Without names: draw = what is missing, build = everything. numpy + scipy. references/ is git-ignored: the plans (the sprites as they were
before) are kept in references/sprites/plan/ the first time.

Frames of one animation share the seed and stay close to their plans (denoise), so they hold together. A frame can take most of
its picture from another one (same=): the loading revolver only changes where a round goes in.
"""
import os
import shutil
import struct
import sys
import time

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy  # noqa: E402
from gen_textures import resize  # noqa: E402
from pngio import read_png, write_png  # noqa: E402
from props3d import quantise  # noqa: E402
from sprite_dirs import ROOT, sprite_path  # noqa: E402

DIR = os.path.join(ROOT, "references", "sprites")
PHOTO = (" Photograph, plain flat mid grey background, soft even light, sharp focus, realistic, highly detailed, muted natural colours, worn and"
         " dirty.")
DARK = " On a pure black background, photograph, sharp, realistic, highly detailed."
GLOVE = "a hand in a worn olive green leather and cloth tactical glove with a bare forearm, "
GUN = "a heavy home made revolver pistol built from scrap, dark scratched steel, pipe barrel bound with wire and clamps, wooden grip"


def run(sprite, frames):
    return [sprite + f + "0" for f in frames]


# group: (lumps, prompt, options)
#   denoise: how far from the plan; alpha: cut (found in the new picture, within grow pixels of the plan's outline), plan (the
#   plan's own), light (as bright as the picture: additive effects); colours: palette size shared by the group; outline: dark rim
GROUPS = {
    "wrench": (run("SVWN", "ABC"), "First person view of " + GLOVE + "gripping a big adjustable spanner with a red painted handle and scratched steel jaws.", {"denoise": 0.55}),
    "wrench_pickup": (["SVWPA0"], "A big adjustable spanner with a chipped red painted handle and scratched steel jaws, lying on its side.", {"denoise": 0.65, "colours": 24}),
    "nailboard": (run("SVNB", "ABC"), "First person view of " + GLOVE + "gripping a pale brown wooden plank club, many long thick steel nails with round heads sticking out of both sides of its upper end.", {"denoise": 0.4}),
    "nailboard_pickup": (["SVNPA0"], "A rough wooden plank club with long rusty nails driven through its end, lying on its side.", {"denoise": 0.62, "colours": 24}),
    "pistol": (run("SVPS", "AB") + run("SVPR", "ABCDEFGHIJKLMNOPQRSTUV"), "First person view of " + GLOVE + "holding " + GUN + ".", {"denoise": 0.5, "colours": 72}),
    "pistol_hand": (["SVPHA0"], "A hand in a worn olive green leather and cloth tactical glove with black knuckle guards and a bare forearm, holding one brass cartridge between"
                    " finger and thumb.", {"denoise": 0.5}),
    "pistol_pickup": (["SVPGA0"], "A heavy home made revolver pistol built from scrap, dark scratched steel, wooden grip, seen from the side.", {"denoise": 0.6, "colours": 24}),
    "casing": (run("SVPB", "ABCD"), "One empty brass cartridge case, scratched, seen from the side.", {"denoise": 0.55, "colours": 12, "alpha": "plan", "outline": 0.6}),
    "fire": (["SVFLA0"], "One single tall flame tongue, orange and yellow, burning upward, wispy edges.", {"denoise": 0.75, "alpha": "light", "outline": 0, "dark": True}),
    "smoke": (["SVSMA0"], "One soft round puff of light grey smoke, billowing, wispy edges.", {"denoise": 0.75, "alpha": "light", "outline": 0, "dark": True}),
}
# frames drawn from one picture: the rest of the frame stays as in the first (the cylinder fills round by round)
# the open revolver stays closer to its plan: its cylinder has to show the same chambers in every frame
FINE = {"SVPR%s0" % f: (0.34, "a heavy home made break-open revolver swung open, dark scratched steel, the round end of its cylinder facing the viewer with six"
                        " round chambers in a ring, wooden grip") for f in "FGHIJKLMNOPQ"}
FACE = (71, 29, 10.5)       # the cylinder's end in frames H-N: centre, radius (SurvPistol.CYL_X / _Y): the plan's own, toned down
SAME = {"SVPR%s0" % f: "SVPRH0" for f in "IJKLMN"}
COPIES = {"SVPRA0": "SVPSA0"}


def where(kind, lump):
    folder = os.path.join(DIR, kind)
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, lump + ".png")


def plan(lump):
    path = where("plan", lump)
    if not os.path.exists(path):
        shutil.copy(sprite_path(lump), path)
    return np.array(read_png(path)[2], np.uint8).astype(float)


def offsets(path):
    d = open(path, "rb").read()
    i = d.find(b"grAb")
    return struct.unpack(">ii", d[i + 4:i + 12]) if i > 0 else None


def frame_of(a):
    """The square of the canvas a picture is drawn for: (top, left, side), all round the sprite with some air."""
    ys, xs = np.nonzero(a[..., 3] > 20)
    h, w = np.ptp(ys) + 1, np.ptp(xs) + 1
    s = int(np.ceil(max(h, w) * 1.22))
    return int((ys.min() + ys.max() + 1 - s) // 2), int((xs.min() + xs.max() + 1 - s) // 2), s


def draw(lump, text, o, seed):
    a = plan(lump)
    y0, x0, s = frame_of(a)
    ground = 0 if o.get("dark") else 122
    sq = np.zeros((s, s, 4))
    ys, xs = np.mgrid[0:s, 0:s]
    ok = (ys + y0 >= 0) & (ys + y0 < a.shape[0]) & (xs + x0 >= 0) & (xs + x0 < a.shape[1])
    sq[ok] = a[(ys + y0)[ok], (xs + x0)[ok]]
    al = sq[..., 3:] / 255
    rgb = sq[..., :3] * al + ground * (1 - al)
    k = 1024 // s + 1
    big = np.repeat(np.repeat(rgb, k, 0), k, 1)
    big = ndimage.gaussian_filter(big, (k * 0.45, k * 0.45, 0))
    big = resize(big, 1024, 1024) + np.random.default_rng(seed).normal(0, 5, (1024, 1024, 1))
    src = where("source", lump)
    write_png(src, np.clip(big, 0, 255).astype(int).tolist())
    data = comfy.picture(text + (DARK if o.get("dark") else PHOTO), seed=seed, source=src, denoise=o["denoise"])
    path = where("gen", lump)
    open(path, "wb").write(data)
    if o.get("alpha", "cut") == "cut":
        open(where("cut", lump), "wb").write(comfy.cutout(path))


def flash(seed):
    """The shot: fire from the muzzle, laid over where the plan has it."""
    path = where("gen", "flash")
    if not os.path.exists(path):
        open(path, "wb").write(comfy.picture("A gun's muzzle flash seen from right behind the gun, one short burst of white hot and orange fire with ragged wisps"
                                             " spreading outward from the middle." + DARK, seed=seed))
    return np.array(read_png(path)[2], np.uint8)[..., :3].astype(float)


def finished(lump, o):
    """(colour, alpha 0..1) at the plan's canvas, before the palette."""
    a = plan(lump)
    y0, x0, s = frame_of(a)
    mode = o.get("alpha", "cut")
    px = np.array(read_png(where("cut" if mode == "cut" else "gen", lump))[2], np.uint8).astype(float)
    al = px[..., 3:] / 255 if mode == "cut" else np.ones(px.shape[:2] + (1,))
    cov = resize(np.repeat(al, 3, -1), s, s)[..., 0]
    col = resize(px[..., :3] * al, s, s) / np.maximum(cov, 1e-3)[..., None]
    H, W = a.shape[:2]
    C, A = np.zeros((H, W, 3)), np.zeros((H, W))
    ys, xs = np.mgrid[0:s, 0:s]
    ok = (ys + y0 >= 0) & (ys + y0 < H) & (xs + x0 >= 0) & (xs + x0 < W)
    C[(ys + y0)[ok], (xs + x0)[ok]], A[(ys + y0)[ok], (xs + x0)[ok]] = col[ok], cov[ok]
    if mode == "plan":
        A = a[..., 3] / 255
    elif mode == "light":
        A = C.max(-1) / 255
        A = np.clip((A - 0.06) / 0.94, 0, 1)
        C = C / np.maximum(A, 0.05)[..., None]
        old = a[..., 3] / 255
        A *= np.clip(ndimage.gaussian_filter(ndimage.maximum_filter(old, 5), 1.5) * 1.3, 0, 1)
    else:
        A = np.where((A > 0.5) & ndimage.binary_dilation(a[..., 3] > 100, iterations=2), 1.0, 0.0)
        lab, n = ndimage.label(A)
        if n:
            size = ndimage.sum(A, lab, np.arange(1, n + 1))
            A *= np.isin(lab, 1 + np.nonzero(size > size.max() * 0.02)[0])
    if lump in SAME or lump in SAME.values():
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.hypot(yy - FACE[1], xx - FACE[0])
        face = (d < FACE[2]) & (a[..., 3] > 100)
        g = a[..., :3] @ (0.3, 0.59, 0.11)
        C[face] = np.clip(g[:, :, None] + (a[..., :3] - g[:, :, None]) * 0.8, 0, 255)[face] * 0.92
        A[face] = 1
    if lump == "SVPSB0":
        old = a[..., :3]
        hot = (a[..., 3] > 100) & (old[..., 0] > 190) & (old[..., 0] - old[..., 2] > 60) & (np.arange(H)[:, None] < H * 0.42)
        ys, xs = np.nonzero(ndimage.binary_opening(hot) | hot)
        cx = (xs.min() + xs.max()) / 2
        hot = (C[..., 0] > 120) & (C[..., 0] - C[..., 2] > 45) & (np.arange(H)[:, None] < ys.max() + 2)
        A[ndimage.binary_dilation(hot, iterations=2) & (np.arange(H)[:, None] < ys.max() + 2)] = 0
        f = np.rot90(flash(1), -1)                          # drawn burning to the left: its tip goes on the muzzle
        m = ndimage.binary_opening(f.max(-1) > 225, iterations=6)
        my, mx = np.nonzero(m)
        f = f[max(my.min() - 60, 0):my.max() + 10, max(mx.min() - 60, 0):mx.max() + 60]
        fh = ys.max() + 4
        fw = int(fh * f.shape[1] / f.shape[0])
        f = resize(f, fw, fh)
        y0, x0 = 0, int(cx - fw / 2)
        yy, xx = np.mgrid[0:fh, 0:fw]
        ok = (yy + y0 >= 0) & (yy + y0 < H) & (xx + x0 >= 0) & (xx + x0 < W) & (f.max(-1) > 150)
        C[(yy + y0)[ok], (xx + x0)[ok]] = np.maximum(C[(yy + y0)[ok], (xx + x0)[ok]] * 0.5, np.clip(f[ok] * 1.1, 0, 255))
        A[(yy + y0)[ok], (xx + x0)[ok]] = 1
    solid = A > 0.02
    blur = np.stack([ndimage.gaussian_filter(C[..., k] * solid, 1) for k in range(3)], -1)
    blur /= np.maximum(ndimage.gaussian_filter(solid.astype(float), 1), 1e-6)[..., None]
    C = np.clip(C + 0.55 * (C - blur), 0, 255)
    edge = solid & ~ndimage.binary_erosion(solid, border_value=1)
    C[edge] *= 1 - o.get("outline", 0.6)
    return C, A


# The monster portals: two pictures each (the open rift; hands reaching out of blackness), everything else is made from them:
# the opening (A-H) is the rift growing from a point, the idle frames (I-Q) let the flames lick and the hands come forward.
PORTALS = {
    "SVPV": ("A tall oval burning rift torn into the air, a ragged ring of roaring orange and yellow fire and embers with black smoke, inside the ring"
             " nothing but pure black emptiness.",
             "Seven thin grey rotten arms with long clawed fingers reaching forward out of pure black darkness toward the viewer, from all sides, only"
             " their front ends lit by faint orange firelight."),
    "SVPF": ("A ring of roaring orange and yellow flames burning round a black pit in the ground, seen from ground level straight from the side, very flat and"
             " wide, inside the ring pure black.",
             "Six thin grey rotten arms with long clawed fingers reaching straight up out of pure black darkness, side by side, lit by faint orange firelight"
             " from below."),
}


def draw_portals(seed, names=()):
    for spr, (rift, hands) in PORTALS.items():
        for lump, text, o in ((spr + "I0", rift, {"denoise": 0.66, "alpha": "plan", "dark": True}), (spr + "hands", hands, None)):
            if os.path.exists(where("gen", lump)) and not names:
                continue
            if o:
                draw(lump, text, o, seed)
            else:
                open(where("gen", lump), "wb").write(comfy.picture(hands + DARK, seed=seed))
            print(lump, flush=True)


def build_portals():
    for spr in PORTALS:
        ground = spr == "SVPF"
        a = plan(spr + "I0")
        C, A = finished(spr + "I0", {"alpha": "plan", "outline": 0})
        H, W = A.shape
        lum = C.max(-1)
        A = np.clip((lum - 14) / 50, 0, 1)                  # flames: as solid as they are bright
        hole = ndimage.gaussian_filter(a[..., :3].max(-1), 2) < 70
        hole &= a[..., 3] > 100
        lab, n = ndimage.label(hole)
        size = ndimage.sum(hole, lab, np.arange(1, n + 1))
        hole = ndimage.binary_fill_holes(ndimage.binary_dilation(lab == 1 + size.argmax(), iterations=3))
        reach = ndimage.binary_fill_holes(ndimage.binary_dilation(A > 0.4, iterations=2)) & (a[..., 3] > 100)
        A = np.maximum(A, (hole | reach) * 1.0)
        ys, xs = np.nonzero(hole)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        px = np.array(read_png(where("gen", spr + "hands"))[2], np.uint8)[..., :3].astype(float)
        hh, hw = y1 - y0 + 6, x1 - x0 + 6
        side = max(hh, hw)
        hand = resize(px, side, side)
        oy, ox = (side - hh) // 2 if not ground else 0, (side - hw) // 2
        hand = hand[oy:oy + hh, ox:ox + hw]
        if ground:
            hand = resize(px[int(px.shape[0] * 0.1):int(px.shape[0] * 0.9)], hw, hh + 8)[:hh]
        deep = np.zeros((H, W, 3))
        yy, xx = np.mgrid[0:hh, 0:hw]
        yy, xx = yy + y0 - 3, xx + x0 - 3
        ok = (yy >= 0) & (yy < H) & (xx >= 0) & (xx < W)
        deep[yy[ok], xx[ok]] = np.clip(hand[ok] - 10, 0, 255) * (0.8, 0.72, 0.66)
        soft = ndimage.gaussian_filter(ndimage.binary_erosion(hole, iterations=2).astype(float), 1.5)[..., None]
        cy, cx = (H - 1, W / 2) if ground else ((y0 + y1) / 2, (x0 + x1) / 2)
        gy, gx = np.mgrid[0:H, 0:W].astype(float)
        frames = {}
        for i, f in enumerate("IJKLMNOPQ"):                 # idle
            t = i / 8
            rng = np.random.default_rng(8)
            g = rng.random((3, 24, 16, 16))
            n = [ndimage.map_coordinates(g[k], [np.full(gy.shape, t * 7.9), gy / 7 + t * 9, gx / 7], order=1, mode="grid-wrap") - 0.5 for k in range(2)]
            rim = np.clip(np.hypot((gy - cy) / (H / 2), (gx - cx) / (W / 2)), 0, 1)
            sy, sx = gy + n[0] * 9 * rim, gx + n[1] * 5 * rim
            c = np.stack([ndimage.map_coordinates(C[..., k], [sy, sx], order=1, mode="constant") for k in range(3)], -1)
            al = ndimage.map_coordinates(A, [sy, sx], order=1, mode="constant")
            z = 0.82 + 0.18 * t                             # the hands come nearer
            hy, hx = (gy - cy) / z + cy + ((1 - t) * 10 if ground else 0), (gx - cx) / z + cx
            h = np.stack([ndimage.map_coordinates(deep[..., k], [hy, hx], order=1, mode="constant") for k in range(3)], -1)
            frames[f] = np.maximum(c, h * soft * t ** 0.7), np.maximum(al, soft[..., 0])
        for i, f in enumerate("ABCDEFGH"):                  # opening: the rift grows out of a point, blazing
            t = (0.05, 0.16, 0.3, 0.45, 0.6, 0.74, 0.87, 0.96)[i]
            c0, a0 = frames["IJKLMLKJ"[i]][0] if i > 5 else frames["I"][0], frames["I"][1]
            sy, sx = (gy - cy) / t + cy, (gx - cx) / (t if ground or i > 2 else t * 0.7) + cx
            c = np.stack([ndimage.map_coordinates(c0[..., k], [sy, sx], order=1, mode="constant") for k in range(3)], -1)
            frames[f] = np.clip(c * (1 + (1 - t) * 1.1) + (c.max(-1, keepdims=True) > 70) * (1 - t) * 50, 0, 255), ndimage.map_coordinates(a0, [sy, sx], order=1, mode="constant")
        every = np.concatenate([c[al > 0.5] for c, al in frames.values()])
        pal = np.unique(quantise(every, 64), axis=0)
        from scipy.spatial import cKDTree
        tree = cKDTree(pal)
        for f, (c, al) in frames.items():
            m = al > 0.5
            if not m.any():
                m[min(H - 1, int(cy)), int(cx)] = True
            out = np.zeros((H, W, 4))
            out[m, :3], out[m, 3] = pal[tree.query(c[m])[1]], 255
            grab = offsets(where("plan", spr + f + "0")) or (W // 2, H)
            q = [[tuple(p) for p in r] for r in np.round(out).astype(int).tolist()]
            write_png(sprite_path(spr + f + "0"), q, alpha=True, grab=grab)
            if ground:                                      # the ceiling's: upside down
                plan("SVPU" + f + "0")
                write_png(sprite_path("SVPU" + f + "0"), q[::-1], alpha=True, grab=offsets(where("plan", "SVPU" + f + "0")))


def ammo():
    """The engine's ammo pickups (cut-outs by tools/gen_props.py), bullet puff and blood. TEXTURES.txt gives their size."""
    from gen_textures import SPRITES, definitions
    K = 1 / 0.38
    for lump, src in (("CLIPA0", "bullets"), ("SHELA0", "shells"), ("SVWPA0", None), ("SVNPA0", None), ("SVPGA0", None)):
        path = os.path.join(ROOT, "references", "props", "cut", src + ".png") if src else where("cut", lump)
        if not os.path.exists(path):
            continue
        px = np.array(read_png(path)[2], np.uint8).astype(float)
        ys, xs = np.nonzero(px[..., 3] > 128)
        px = px[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        W, H = (round(v * K) for v in SPRITES[lump][:2])
        k = min(W / px.shape[1], H / px.shape[0])
        w, h = max(1, round(px.shape[1] * k)), max(1, round(px.shape[0] * k))
        al = np.repeat(px[..., 3:] / 255, 3, -1)
        cov = resize(al, w, h)[..., 0]
        col = resize(px[..., :3] * al, w, h) / np.maximum(cov, 1e-3)[..., None]
        m = cov > 0.5
        col[m & ~ndimage.binary_erosion(m)] *= 0.4
        out = np.zeros((H, W, 4))
        x = (W - w) // 2
        out[H - h:, x:x + w, :3] = col
        out[H - h:, x:x + w, 3] = m * 255
        put(lump, out)
    rng = np.random.default_rng(5)
    n = round(14 * K)
    gy, gx = np.mgrid[0:n, 0:n] - (n - 1) / 2
    r = np.hypot(gy, gx) / (n / 2)
    for i, f in enumerate("ABCD"):                          # a spark in stone dust that spreads and thins
        noise = ndimage.gaussian_filter(rng.normal(0, 1, (n, n)), 1.8)
        noise /= noise.std()
        size = (0.34, 0.5, 0.68, 0.85)[i]
        a = np.clip((size - r + noise * 0.1) * 5, 0, 1) * (1, 0.85, 0.6, 0.35)[i]
        c = np.clip(118 + noise * 20 - gy * 1.2, 40, 215)[..., None] * (1, 0.95, 0.87)
        if i < 2:
            hot = np.clip((0.2 - i * 0.08 - r + noise * 0.05) * 8, 0, 1)[..., None]
            c = c * (1 - hot) + np.array((255, 225, 140)) * hot
            a = np.maximum(a, hot[..., 0])
        for _ in range(9):                                  # chips
            t, d = rng.uniform(0, 6.28), rng.uniform(0.3, 1) * size * n / 2
            y, x = int(n / 2 + np.sin(t) * d), int(n / 2 + np.cos(t) * d)
            c[y:y + 2, x:x + 1], a[y:y + 2, x:x + 1] = (72, 68, 62), 1
        put("PUFF%s0" % f, np.dstack([c, a * 255]))
    for i, f in enumerate("CBA"):                           # the engine plays C, B, A: the splash flies apart
        c, a = np.zeros((n, n, 3)), np.zeros((n, n))
        for _ in range((18, 26, 22)[i]):
            t, d = rng.uniform(0, 6.28), rng.uniform(0, (0.3, 0.6, 0.85)[i]) * n / 2
            y, x, s = n / 2 + np.sin(t) * d, n / 2 + np.cos(t) * d, rng.uniform(0.8, (3.6, 2.6, 1.7)[i])
            m = (gy + n / 2 - y) ** 2 + (gx + n / 2 - x) ** 2 < s * s
            c[m], a[m] = np.array((120, 8, 8)) * rng.uniform(0.55, 1.15), 1
            hi = (gy + n / 2 - y + s * 0.4) ** 2 + (gx + n / 2 - x + s * 0.4) ** 2 < (s * 0.35) ** 2
            c[hi & m] = (176, 40, 34)
        put("BLUD%s0" % f, np.dstack([c, a * 255]))
    definitions()


def put(lump, a):
    write_png(sprite_path(lump), [[tuple(p) for p in r] for r in np.clip(np.round(a), 0, 255).astype(int).tolist()], alpha=True)


def build(group, names=None):
    lumps, _, o = GROUPS[group]
    have = [n for n in lumps if os.path.exists(where("gen", SAME.get(n, n))) or n in COPIES]
    pics = {}
    for n in have:
        if n not in COPIES:
            pics[n] = finished(n, o) if os.path.exists(where("gen", n)) else None
    for n, src in SAME.items():                             # only what differs between the two plans comes from its own picture
        if pics.get(n) is not None and pics.get(src) is not None:
            d = np.abs(plan(n) - plan(src)).max(-1) > 24
            d = ndimage.binary_dilation(ndimage.binary_opening(d) | d, iterations=1)
            C, A = pics[src][0].copy(), pics[src][1].copy()
            C[d], A[d] = pics[n][0][d], np.maximum(pics[n][1][d], A[d])
            pics[n] = C, A
    for n, src in COPIES.items():
        if n in lumps and src in pics:
            pics[n] = pics[src]
    pics = {n: p for n, p in pics.items() if p is not None}
    if not pics:
        return
    every = np.concatenate([C[A > 0.02] for C, A in pics.values()])
    k = o.get("colours", 48)
    from scipy.spatial import cKDTree
    pal = np.unique(quantise(every, k), axis=0)
    tree = cKDTree(pal)
    for n, (C, A) in pics.items():
        out = np.zeros(C.shape[:2] + (4,))
        m = A > 0.02
        out[m, :3] = pal[tree.query(C[m])[1]] if o.get("alpha") != "light" else C[m]
        if n == "SVPSB0":                                   # the palette has no fire in it
            hot = m & (C[..., 0] > 150) & (np.arange(C.shape[0])[:, None] < 64)
            out[hot, :3] = np.round(C[hot] / 12) * 12
        out[..., 3] = A * 255
        write_png(sprite_path(n), [[tuple(p) for p in r] for r in np.clip(np.round(out), 0, 255).astype(int).tolist()], alpha=True,
                  grab=offsets(where("plan", n)))


if __name__ == "__main__":
    args = sys.argv[1:]
    seed = 1
    if "--seed" in args:
        i = args.index("--seed")
        seed = int(args[i + 1])
        del args[i:i + 2]
    what, names = args[0], args[1:]
    if not names or "portal" in names:
        for spr in PORTALS:
            for f in "ABCDEFGHIJKLMNOPQ":
                plan(spr + f + "0")
        if what in ("draw", "all"):
            draw_portals(seed, names)
        if what in ("build", "all"):
            build_portals()
    if what in ("build", "all") and (not names or "ammo" in names):
        ammo()
    for g, (lumps, text, o) in GROUPS.items():
        mine = [n for n in lumps if not names or n in names or g in names]
        if not mine:
            continue
        for n in lumps:
            plan(n)
        if what in ("draw", "all"):
            for n in mine:
                if n in COPIES or (not names and os.path.exists(where("gen", n))):
                    continue
                t = time.time()
                fine = FINE.get(n)
                draw(n, text.replace(GUN, fine[1]) if fine else text, dict(o, denoise=fine[0]) if fine else o, seed)
                print(n, round(time.time() - t), "s", flush=True)
        if what in ("build", "all") and not g.endswith("_pickup"):      # those: ammo()
            build(g)
