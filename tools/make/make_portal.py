"""The rift's sprites: the red swirl the monsters come through and the rift's gates show (SurvPortal,
zscript/survival/actors/enemies/portal.zs), CANYON's sky portal brought down to the ground.

  python tools/make/make_portal.py                 every frame (numpy + scipy, seconds)
  python tools/make/make_portal.py --sheet FILE    only a contact sheet of them, on grey
  python tools/make/make_portal.py --pictures      draws the two source pictures again (ComfyUI, Z-Image Turbo)

Sources: references/portal/swirl/ streaks.png (thin curved streaks) and dust.png (a dusty spiral), git-ignored: PICTURES. Only
their brightness is used, coloured by the sky portal's RAMP. The swirl is made to repeat every 120 degrees (threefold(): one third
blended into itself along its arms), so FRAMES frames turning it by 120 degrees in all loop without a jump. It turns the way that
draws the arms inward.

Writes sprites/portal/, real alpha (the actor is Translucent):
  SVPV A-X  upright (standing / on a wall): A-H opening from a point, I-X one loop of the open swirl
  SVPF A-X  the same, round, seen straight on: the actor lays it flat on the floor or ceiling (+FLATSPRITE), so the engine gives it
            its perspective. No dark rim, which looked like the shadow of something floating: its arms thin out into the floor
The canvas sizes are SurvPortal's UPRIGHT_W / _H and FLAT_W. grAb at the bottom centre; SVPF's lies FLAT_ORIGIN pixels right of its
middle (SurvPortal.FLAT_ORIGIN): the engine sorts sprites by their origin, and the actor keeps that on the far side (SortBehind).
"""
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (the other tool folders on the path too)
from make_sky_portal import ramp, smoothstep  # noqa: E402
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import sprite_path  # noqa: E402

SRC = os.path.join(toolpaths.ROOT, "references", "portal", "swirl")
PICTURES = {        # name: (seed, prompt)
    "streaks": (2, "A spiral vortex of glowing deep red energy seen exactly head-on, perfectly circular and centred, many fine curved"
                " streaks of crimson and scarlet gas winding tightly inward to a small blazing white-hot core, dark blood red gaps"
                " between the arms, tiny bright sparks, the outer arms fading into pure black. Symmetrical, on a pure black"
                " background, astronomical photograph, sharp, highly detailed."),
    "dust": (3, "A swirling red spiral galaxy seen exactly face-on from above, perfectly round and centred, sweeping crimson and"
             " scarlet arms of motion-blurred glowing dust and streaks, orange-white burning centre, black and dark red outer"
             " edges, scattered tiny sparks, black background, sharp, highly detailed."),
}
OPENING, FRAMES = 8, 16         # SurvPortal.OPEN_FRAME; its idle loop
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWX"
UPRIGHT = (160, 225)
FLAT = (256, 256)
FLAT_ORIGIN = 256               # SurvPortal.FLAT_ORIGIN
THIRD = 2 * np.pi / 3
RADII, ANGLES = 512, 1024       # the polar picture: ln r from R_MIN to 1, one third of a turn
R_MIN = 0.012
REACH = 0.8                     # the part of the source pictures' half width that fills the portal
SS = 3                          # supersampling


def brightness(name):
    """The picture's brightness over (ln r, angle), a whole turn."""
    px = np.array(read_png(os.path.join(SRC, name + ".png"))[2], np.uint8)[..., :3].astype(float).max(-1) / 255
    c = (px.shape[0] - 1) / 2
    r = np.exp(np.linspace(np.log(R_MIN), 0, RADII))[:, None] * c * REACH
    th = np.arange(ANGLES * 3)[None, :] * THIRD / ANGLES
    return map_coordinates(px, [c + r * np.sin(th), c + r * np.cos(th)], order=1, mode="nearest")


def unwind(p, twist, back=False):
    """Turns each radius so that the arms (angle + twist * ln r = constant) stand straight."""
    lr = np.linspace(np.log(R_MIN), 0, RADII)
    out = np.empty_like(p)
    n = p.shape[1]
    for i, v in enumerate(lr):
        k = twist * v / THIRD * ANGLES * (1 if back else -1)
        out[i] = np.interp(np.arange(n) + k, np.arange(-n, 2 * n), np.tile(p[i], 3))
    return out


def find_twist(p):
    """The twist that lines the arms up best: the most contrast left once the radii are averaged."""
    part = p[int(RADII * 0.55):] - p[int(RADII * 0.55):].mean(1, keepdims=True)
    full = np.zeros_like(p)
    full[int(RADII * 0.55):] = part
    tries = [t for t in np.arange(-4, 4.01, 0.1) if abs(t) > 0.3]
    return max(tries, key=lambda t: unwind(full, t).mean(0).std())


def threefold(p, twist):
    """One third of the turn, its end blended into its start along the arms, so three of them make the swirl."""
    s = unwind(p, twist)
    w = smoothstep(0, 0.4, np.arange(ANGLES) / ANGLES)
    third = s[:, :ANGLES] * w + s[:, ANGLES:2 * ANGLES] * (1 - w)
    return unwind(np.tile(third, 3), twist, back=True)[:, :ANGLES]


def even(p):
    """The same strength of detail from the core to the rim (the pictures fade out early), 0..1."""
    mean = gaussian_filter(p.mean(1), 12)[:, None]
    return np.clip((p / (mean + 0.03)) * 0.42, 0, 1.4)


class Swirl:
    def __init__(self):
        a, b = brightness("streaks"), brightness("dust")
        self.twist = find_twist(a)
        self.p = 0.62 * even(threefold(a, self.twist)) + 0.38 * even(threefold(b, find_twist(b)))
        around = gaussian_filter(np.tile(self.p, 3), (10, 22))[:, ANGLES:2 * ANGLES]
        self.soft = np.concatenate([around, around[:, :1]], 1)
        self.turn = -np.sign(self.twist)        # the way that draws the arms in

    def at(self, r, th, angle, flat=False):
        """(colour 0..255, alpha 0..1) at polar coordinates r (1 = the rim) / th, the swirl turned by `angle` radians."""
        lr = (np.log(np.clip(r, R_MIN, 1)) / -np.log(R_MIN) + 1) * (RADII - 1)
        a = ((th - self.turn * angle) % THIRD) / THIRD * ANGLES
        p = map_coordinates(np.concatenate([self.p, self.p[:, :1]], 1), [lr, a], order=1, mode="nearest")
        fade = 0.4 + 0.75 * np.exp(-r * 1.9)
        core = np.exp(-(r / 0.065) ** 2) + np.exp(-r / 0.2) * (0.25 + 0.95 * p)
        v = 1.15 * p ** 1.25 * fade * smoothstep(1.02, 0.6, r) + core
        rgb = ramp(v)
        rgb = np.maximum(rgb, np.array((30, 3, 3)))                 # the gaps: the dark behind it, not the room
        # the rim: thinning out into dark cloud, the arms reaching a little further out than the gaps between them
        soft = map_coordinates(self.soft, [lr, a], order=1, mode="nearest")
        alpha = smoothstep(1.0, 0.62, r + (0.42 - soft) * 0.45) * smoothstep(1.0, 0.86, r)
        if flat:                                        # outside the middle only what glows is there, never a dark edge
            glow = np.clip(rgb.max(-1) / 150, 0, 1) ** 1.2
            alpha = smoothstep(1.0, 0.6, r) * (glow + (1 - glow) * smoothstep(0.55, 0.25, r))
            rgb = rgb * (1 + 0.6 * smoothstep(0.35, 0.8, r))[..., None]
        return rgb, alpha


def shrink(rgb, alpha):
    h, w = alpha.shape[0] // SS, alpha.shape[1] // SS
    a = alpha.reshape(h, SS, w, SS).mean((1, 3))
    c = (rgb * alpha[..., None]).reshape(h, SS, w, SS, 3).mean((1, 3)) / np.maximum(a, 1e-4)[..., None]
    return c, a


def draw(swirl, size, k, flat):
    """Frame k of a set as an RGBA array."""
    w, h = size
    y, x = np.mgrid[0:h * SS, 0:w * SS]
    x, y = (x + 0.5) / SS, (y + 0.5) / SS
    t = 1.0 if k >= OPENING else (0.06, 0.18, 0.33, 0.49, 0.65, 0.79, 0.9, 0.97)[k]
    step = THIRD / FRAMES
    angle = (k - OPENING) * step if k >= OPENING else -step * (OPENING - k) * (1 + 0.35 * (OPENING - k))    # faster at first
    dx, dy = (x - w / 2) / (w / 2 * t), (y - h / 2) / (h / 2 * t)
    r = np.hypot(dx, dy)
    rgb, alpha = swirl.at(r, np.arctan2(dy, dx), angle, flat)
    rgb = rgb + (1 - t) * np.array((120, 60, 30)) * smoothstep(1, 0.2, r)[..., None]     # blazing as it tears open
    c, a = shrink(rgb, alpha)
    return np.dstack([np.clip(c, 0, 255), a * 255])


def frames():
    s = Swirl()
    print("twist %.1f" % s.twist)
    for spr, size, flat in (("SVPV", UPRIGHT, False), ("SVPF", FLAT, True)):
        for k, f in enumerate(LETTERS):
            yield spr, f, np.round(draw(s, size, k, flat)).astype(int)


def pictures():
    import comfy
    os.makedirs(SRC, exist_ok=True)
    for name, (seed, text) in PICTURES.items():
        open(os.path.join(SRC, name + ".png"), "wb").write(comfy.picture(text, seed=seed))
    comfy.free()


def save(name, a, grab):
    write_png(sprite_path(name + "0"), [[tuple(p) for p in r] for r in a.tolist()], alpha=True, grab=grab)


def main():
    if "--pictures" in sys.argv:
        pictures()
    if "--sheet" in sys.argv:
        rows = []
        for spr, (w, h) in (("SVPV", UPRIGHT), ("SVPF", FLAT)):
            tiles = [a for s, f, a in frames() if s == spr and f in "BDFHILOR"]
            rows.append(np.concatenate([np.pad(a, ((0, 6), (0, 260 - w), (0, 0))) for a in tiles], 1))
        a = np.concatenate(rows, 0).astype(float)
        k = a[..., 3:] / 255
        out = np.round(a[..., :3] * k + np.array((120, 120, 122)) * (1 - k)).astype(int)
        write_png(sys.argv[sys.argv.index("--sheet") + 1], [[tuple(p) for p in r] for r in out.tolist()])
        return
    for spr, f, a in frames():
        h, w = a.shape[:2]
        save(spr + f, a, (w // 2 + FLAT_ORIGIN, h // 2) if spr == "SVPF" else (w // 2, h))
    print("wrote sprites/portal/SVPV, SVPF %s-%s" % (LETTERS[0], LETTERS[-1]))


if __name__ == "__main__":
    main()
