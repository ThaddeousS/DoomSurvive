"""CANYON's sky portal: a swirling red rift in the storm clouds above the facility, after
references/portal/sky_portal.jpg (only its look: a bright core, red-orange spiral arms with
streaks and sparks, dark red fading out to black).

It lives in CANYON's 3D skybox room (build_canyon.py sky_room(): a SkyViewpoint far outside the
map, whose view every sky surface shows; the room's own sky still shows the cube skybox) over
SurvSkyRoof, the facility's sloped part alone (make_facility.py sky_roof()) scaled way up:
world/skyportal.zs spins these images as flat sprites lying in the portal's plane and flashes
the lightning bolts from it onto the roof.

Run from anywhere:  python tools/make/make_sky_portal.py   (a few seconds; numpy + scipy)
Writes sprites/sky_portal/SVVX[A-D]0.png and sprites/lightning/SVLZ[A-E]0.png:
  SVVX A  the main swirl (additive)          SVVX B  finer bright filaments (additive)
  SVVX C  the core glow (additive)           SVVX D  the dark cloud ring around it (alpha)
  SVLZ A-D  lightning bolts (additive)       SVLZ E  the glow a bolt lights in the clouds
make_facility_sky.py imports storm_sky() from here: the black storm clouds baked into the cube
faces around the portal's direction (PORTAL_DIR), lit red from below near it.
"""
import math
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
from pngio import write_png  # noqa: E402
from sprite_dirs import sprite_path  # noqa: E402

# --- the sky room (build_canyon.py builds it and places its things; zscript takes them from there) ---
ROOM = (-6500, -30000, 6500, -16500)     # x0, y0, x1, y1: far south of the canyon
ROOM_H = 24576                  # ceiling (floor 0)
EYE = (0, -29000)               # the SkyViewpoint (angle 0) ...
EYE_Z = 512                     # ... this high over the floor
ROOF_SCALE = 3.2                # SurvSkyRoof (the facility's sloped part alone) scaled up this much ...
ROOF_STRETCH = 2.0              # ... and twice that again up: evenly scaled, its ridge could never look steeper than
                                # the slope (51 degrees) and would hide behind the real roof (37 seen from the canyon)
ROOF_DIST = 2000                # its facade line (model D 0) this far north of the eye, eave on the horizon:
                                # it looks like the in-game roof 15x larger (30x up), 9400 units away (k / DIST);
                                # its ridge 59 degrees up
PORTAL_D = 1270                 # the portal over it, in roof model units: D north of the facade (the roof's middle),
PORTAL_Z = 2900                 # height over the eave (1200 over the ridge; high enough to clear it seen from the eye)
_d = np.array([0.0, ROOF_DIST + PORTAL_D * ROOF_SCALE, PORTAL_Z * ROOF_SCALE * ROOF_STRETCH])
PORTAL_DIR = _d / np.linalg.norm(_d)    # (about 72 degrees up, due north)

SIZE = 512                      # portal layer images (SIZE x SIZE, centred)
RAMP = [(0.00, (0, 0, 0)), (0.12, (40, 3, 2)), (0.28, (110, 10, 5)), (0.46, (190, 32, 10)),
        (0.64, (240, 92, 26)), (0.80, (255, 170, 80)), (0.92, (255, 228, 170)), (1.00, (255, 255, 240))]


# --- noise ---------------------------------------------------------------------------------------

def _hash(xi, yi, zi, seed):
    h = (xi.astype(np.uint32) * np.uint32(73856093)) ^ (yi.astype(np.uint32) * np.uint32(19349663)) \
        ^ (zi.astype(np.uint32) * np.uint32(83492791)) ^ np.uint32(seed * 2654435761 & 0xFFFFFFFF)
    h = (h ^ (h >> np.uint32(13))) * np.uint32(1274126177)
    h = h ^ (h >> np.uint32(16))
    return (h & np.uint32(0xFFFFFF)).astype(np.float64) / float(0x1000000)


def vnoise(x, y, z, seed=0):
    """3D value noise in 0..1."""
    xf, yf, zf = np.floor(x), np.floor(y), np.floor(z)
    xi, yi, zi = xf.astype(np.int64), yf.astype(np.int64), zf.astype(np.int64)
    u, v, w = x - xf, y - yf, z - zf
    u, v, w = u * u * (3 - 2 * u), v * v * (3 - 2 * v), w * w * (3 - 2 * w)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                wt = (u if dx else 1 - u) * (v if dy else 1 - v) * (w if dz else 1 - w)
                out = out + wt * _hash(xi + dx, yi + dy, zi + dz, seed)
    return out


def fbm(x, y, z, octaves=5, seed=0, gain=0.5):
    total, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        f = 2.0 ** o
        total = total + amp * vnoise(x * f, y * f, z * f, seed + o * 31)
        norm += amp
        amp *= gain
    return total / norm


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def ramp(v):
    v = np.clip(v, 0.0, 1.0)
    out = np.zeros(v.shape + (3,))
    for (a, ca), (b, cb) in zip(RAMP, RAMP[1:]):
        t = np.clip((v - a) / (b - a), 0.0, 1.0)[..., None]
        m = ((v >= a) & (v <= b))[..., None]
        out = np.where(m, np.array(ca) + (np.array(cb) - np.array(ca)) * t, out)
    return out


# --- the portal layers ---------------------------------------------------------------------------

def polar():
    c = (SIZE - 1) / 2
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    dx, dy = (x - c) / c, (y - c) / c
    r = np.sqrt(dx * dx + dy * dy)
    return r, np.arctan2(dy, dx)


def spiral_noise(r, th, twist, across, along, seed, octaves=5):
    """Noise streaked along log-spiral arms: constant along a = th + twist ln r, periodic in a."""
    lr = np.log(np.maximum(r, 1e-3))
    a = th + twist * lr
    return fbm(np.cos(a) * across, np.sin(a) * across, lr * along, octaves, seed), a


def sparks(rng, r, count, rmin, rmax):
    img = np.zeros((SIZE, SIZE))
    for _ in range(count):
        rr = rmin + (rmax - rmin) * rng.random() ** 0.8
        t = rng.random() * 2 * math.pi
        x = int(SIZE / 2 + math.cos(t) * rr * SIZE / 2)
        y = int(SIZE / 2 + math.sin(t) * rr * SIZE / 2)
        if 0 <= x < SIZE and 0 <= y < SIZE:
            img[y, x] = rng.uniform(0.5, 1.0)
    return np.maximum(img, gaussian_filter(img, 1.2) * 4)


def swirl_main():
    rng = np.random.default_rng(11)
    r, th = polar()
    streak, a = spiral_noise(r, th, 2.4, 7.0, 1.4, 1)
    warp = fbm(np.cos(a) * 2, np.sin(a) * 2, np.log(np.maximum(r, 1e-3)) * 0.8, 3, 7)
    arms = 0.5 + 0.5 * np.cos(3 * a + 5 * warp)
    body = (0.25 + 0.75 * arms) * smoothstep(0.35, 0.85, streak) ** 1.2
    radial = smoothstep(1.0, 0.55, r) * (0.35 + 0.65 * np.exp(-r * 1.6))
    core = np.exp(-(r / 0.09) ** 2) + 0.55 * np.exp(-r / 0.22)
    v = 0.85 * body * radial + core
    v = v + 0.5 * sparks(rng, r, 260, 0.08, 0.85) * smoothstep(1.0, 0.7, r)
    return ramp(v)


def swirl_fine():
    rng = np.random.default_rng(12)
    r, th = polar()
    streak, a = spiral_noise(r, th, 3.3, 13.0, 2.2, 21)
    fil = smoothstep(0.5, 0.82, streak) ** 1.5
    radial = smoothstep(0.95, 0.3, r) * smoothstep(0.02, 0.12, r)
    v = 1.1 * fil * radial
    v = v + 0.8 * sparks(rng, r, 180, 0.1, 0.7)
    return ramp(v)


def core_glow():
    r, _ = polar()
    v = np.exp(-(r / 0.25) ** 2) * 0.9 + np.exp(-r / 0.45) * 0.35
    return ramp(v * smoothstep(1.0, 0.8, r))


def cloud_ring():
    """RGBA: dark spiralling cloud bands, clear in the middle (the portal shows), fading out."""
    r, th = polar()
    dens, a = spiral_noise(r, th, 1.6, 4.0, 1.1, 41, 6)
    detail = fbm(np.cos(th) * 9 * r, np.sin(th) * 9 * r, r * 3, 4, 43)
    d = smoothstep(0.38, 0.7, dens * 0.8 + detail * 0.35)
    ring = smoothstep(0.2, 0.42, r) * smoothstep(1.0, 0.6, r)
    alpha = np.clip(d * ring * 1.15, 0, 1)
    shade = 12 + 34 * (1 - d) * detail                  # lighter, thinner edges
    red = np.exp(-np.maximum(r - 0.22, 0) / 0.1) * (0.4 + 0.6 * (1 - d))
    rgb = np.stack([shade + 150 * red, shade * 0.85 + 22 * red, shade * 0.9 + 10 * red], -1)
    return np.concatenate([rgb, alpha[..., None] * 255], -1)


# --- lightning -------------------------------------------------------------------------------------

BOLT_W, BOLT_H = 256, 768


def bolt_path(rng, a, b, rough, depth):
    if depth == 0:
        return [a, b]
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    length = math.hypot(b[0] - a[0], b[1] - a[1])
    nx, ny = -(b[1] - a[1]) / length, (b[0] - a[0]) / length
    off = rng.normal(0, rough * length)
    m = (min(BOLT_W - 16, max(16, mx + nx * off)), my + ny * off)
    return bolt_path(rng, a, m, rough, depth - 1)[:-1] + bolt_path(rng, m, b, rough, depth - 1)


def stroke(img, pts, width, value):
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) * 2))
        for k in range(n + 1):
            x, y = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
            ix0, ix1 = int(x - width), int(x + width) + 1
            iy0, iy1 = int(y - width), int(y + width) + 1
            for iy in range(max(0, iy0), min(BOLT_H, iy1)):
                for ix in range(max(0, ix0), min(BOLT_W, ix1)):
                    dd = math.hypot(ix - x, iy - y)
                    if dd <= width:
                        img[iy, ix] = max(img[iy, ix], value * (1 - 0.5 * dd / width))


def bolt(seed):
    rng = np.random.default_rng(seed)
    core = np.zeros((BOLT_H, BOLT_W))
    top = (BOLT_W / 2 + rng.uniform(-20, 20), 0.0)
    bottom = (BOLT_W / 2 + rng.uniform(-40, 40), BOLT_H - 1.0)
    main = bolt_path(rng, top, bottom, 0.1, 7)
    stroke(core, main, 2.2, 1.0)
    for _ in range(rng.integers(3, 6)):                 # branches, forking off downward
        i = int(rng.integers(len(main) // 8, len(main) * 3 // 4))
        s = main[i]
        ln = rng.uniform(80, 260)
        ang = math.radians(rng.uniform(20, 60)) * rng.choice((-1, 1))
        e = (min(BOLT_W - 16, max(16, s[0] + math.sin(ang) * ln)), s[1] + math.cos(ang) * ln)
        br = bolt_path(rng, s, e, 0.14, 5)
        stroke(core, br, 1.2, rng.uniform(0.45, 0.75))
        if rng.random() < 0.5:
            j = len(br) // 2
            e2 = (br[j][0] + math.sin(ang * 1.6) * ln * 0.5, br[j][1] + math.cos(ang * 0.6) * ln * 0.5)
            stroke(core, bolt_path(rng, br[j], e2, 0.22, 4), 0.9, 0.35)
    glow = gaussian_filter(core, 6) * 3.0 + gaussian_filter(core, 18) * 4.0
    fade = np.ones(BOLT_H)
    fade[:60] = np.linspace(0, 1, 60)                  # out of the cloud base
    fade = fade[:, None]
    white = np.clip(core, 0, 1)[..., None] * np.array([255, 245, 255])
    halo = np.clip(glow, 0, 1)[..., None] * np.array([255, 70, 90]) * 0.85
    return np.clip((white + halo) * fade[..., None], 0, 255)


def bolt_glow():
    n = 256
    y, x = np.mgrid[0:n, 0:n]
    r = np.hypot(x - (n - 1) / 2, y - (n - 1) / 2) / ((n - 1) / 2)
    v = np.exp(-(r / 0.5) ** 2) * smoothstep(1.0, 0.75, r)
    return v[..., None] * np.array([200, 90, 110])


# --- the storm clouds baked into the cube faces ----------------------------------------------------

STORM_FULL = 50                 # degrees from the portal's centre: full cloud cover inside this ...
STORM_EDGE = 98                 # ... thinning out to none here
STORM_TWIST = 1.1               # radians the cloud pattern turns around the portal, centre to edge
GLOW_DEG = 20                   # the portal's red light on the clouds falls off over this
CLOUD = {False: ((16, 14, 17), (78, 72, 78)),     # day: dark cores, lighter thin edges
         True: ((5, 4, 7), (26, 22, 28))}         # night
UNDERGLOW = {False: (150, 26, 12), True: (120, 18, 8)}


def _rotate_about(d, axis, ang):
    """Rodrigues: rotate unit vectors d (..., 3) about unit axis by ang (...)."""
    c, s = np.cos(ang)[..., None], np.sin(ang)[..., None]
    k = np.broadcast_to(axis, d.shape)
    return d * c + np.cross(k, d) * s + k * (np.sum(k * d, -1, keepdims=True)) * (1 - c)


def storm_sky(dirs, base, night):
    """dirs: (..., 3) view directions (map axes: x east, y north, z up); base: (..., 3) the plain
    sky there. Returns the sky with the storm clouds over it."""
    d = dirs / np.linalg.norm(dirs, axis=-1, keepdims=True)
    cosang = np.clip(np.sum(d * PORTAL_DIR, -1), -1, 1)
    ang = np.degrees(np.arccos(cosang))
    cover = smoothstep(STORM_EDGE, STORM_FULL, ang)
    tw = _rotate_about(d, PORTAL_DIR, STORM_TWIST * (1 - ang / 180) ** 2 * 3)
    p = tw * 3.2
    n = fbm(p[..., 0], p[..., 1], p[..., 2], 6, 77)
    m = fbm(p[..., 0] * 3.1, p[..., 1] * 3.1, p[..., 2] * 3.1, 4, 91)
    dens = smoothstep(0.62 - 0.42 * cover, 0.8 - 0.3 * cover, n * 0.75 + m * 0.3) * cover
    lo, hi = (np.array(c, dtype=float) for c in CLOUD[night])
    thin = np.clip(1 - dens, 0, 1)[..., None]
    col = lo + (hi - lo) * (thin * 0.7 + m[..., None] * 0.3)
    glow = np.exp(-ang / GLOW_DEG)[..., None] * (0.35 + 0.65 * thin)
    col = col + np.array(UNDERGLOW[night], dtype=float) * glow
    hole = np.exp(-(ang / 9) ** 2)[..., None]           # under the portal: deep red-black for its light to add on
    col = col * (1 - hole) + np.array((40, 4, 2)) * hole
    a = np.clip(dens * 1.25, 0, 1)[..., None]
    a = np.maximum(a, hole)
    return base * (1 - a) + col * a


# --- writing ----------------------------------------------------------------------------------------

def save(name, arr, grab, alpha=False):
    arr = np.clip(np.round(arr), 0, 255).astype(np.uint8)
    rows = [[tuple(int(v) for v in px) for px in row] for row in arr]
    path = sprite_path(name)
    write_png(path, rows, alpha=alpha, grab=grab)
    print("wrote", os.path.relpath(path).replace(os.sep, "/"))


def main():
    c = (SIZE // 2, SIZE // 2)
    save("SVVXA0", swirl_main(), c)
    save("SVVXB0", swirl_fine(), c)
    save("SVVXC0", core_glow(), c)
    save("SVVXD0", cloud_ring(), c, alpha=True)
    for k in range(4):
        save("SVLZ%s0" % "ABCD"[k], bolt(100 + k), (BOLT_W // 2, BOLT_H - 1))
    save("SVLZE0", bolt_glow(), (128, 128))


if __name__ == "__main__":
    main()
