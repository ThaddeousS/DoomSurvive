"""Jane's sprites: a scientist of the facility still alive, in scratched and bloodied field clothes, a sawed-off double
barrel in her left hand (SurvJane, zscript/survival/actors/npc/jane.zs).

Run from anywhere:  python tools/make/make_jane.py                  (numpy + scipy, ~3 minutes)
                    python tools/make/make_jane.py --sheet DIR      a contact sheet only, no sprites
                    <ComfyUI .venv python> tools/make/make_jane.py --concept SEED ...      pictures to pick from (ComfyUI)
                    <ComfyUI .venv python> tools/make/make_jane.py --mesh                  the picked ones into meshes (ComfyUI)

Sources (git-ignored): references/npc/jane/models/jane.glb and gun.glb, meshes with a colour per vertex made in the local
ComfyUI (tools/comfy.py): Z-Image Turbo drew her in an A-pose (concept/jane_<CONCEPT_SEED>.png, over the zombies' pose
map) and the shotgun from the side (concept/gun_<GUN_SEED>.png), TRELLIS.2 made the meshes. An original character:
references/npc/battle_scientist.jpg (another artist's painting) is a guide to the kind of clothes and the hand on hip pose
only, never copied.

She is rigged with make_zombies' thin skeleton, the gun fixed to her left hand, and drawn with its render / finish / save:
the marines' pixel size, light and outline, one palette.

Writes sprites/jane/:  SVJN  A-F idle, G-N walk, O-P her right hand going to her hip, Q-T resting there: 8 rotations
"""
import io
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # tools/: the shared modules
import toolpaths  # noqa: E402  (tools/make and tools/build on the path too)
import import_seated_marine as seated  # noqa: E402
import make_zombies as z  # noqa: E402
from pngio import read_png, write_png  # noqa: E402
from sprite_dirs import ROOT, sprite_path  # noqa: E402

FOLDER = os.path.join(ROOT, "references", "npc", "jane")
CONCEPTS, MODELS = os.path.join(FOLDER, "concept"), os.path.join(FOLDER, "models")
POSE = os.path.join(ROOT, "references", "zombie", "concept", "pose.png")
CONCEPT = ("A realistic full body photograph of an original character, an adult woman scientist and survivor, about thirty five, "
           "natural adult proportions, standing in an A-pose, seen straight from the front, arms held out away from her body, "
           "both hands closed in loose fists, legs apart. Auburn blonde hair tied up in a short ponytail with a blunt fringe, a "
           "tired stern weathered face with a small cut on the cheek. She wears a light grey utility field jacket that ends "
           "at the hips, with a short stand-up collar, thin black piping, hip pockets, long sleeves down to the wrists with "
           "black elbow patches, worn open over a buttoned light grey shirt with a charcoal undershirt, a black belt, light "
           "grey cargo trousers with flat black fabric knee patches, and grey work shoes. The clothes are battle worn: torn "
           "claw slashes across the jacket, sleeves and trousers, large dark dried red blood stains and splatter on the "
           "jacket, shirt and trousers, dirt smudges. Empty hands, no weapon, no holster, no straps. Plain light grey studio "
           "background, soft even lighting, the whole body in view, gritty realistic film still, no text.")
GUN = ("A sawed-off double barrel shotgun, exact side view, muzzle pointing left: two very short thick barrels of dark worn blued "
       "steel cut off just in front of the wooden fore-end, a scratched steel receiver with a trigger guard and trigger, and "
       "only a short rounded dark walnut pistol grip, the shoulder stock sawn off. The whole gun in view, centred, plain "
       "white background, soft even light, sharp product photograph, no text.")
CONCEPT_SEED, GUN_SEED = 4, 3

HEIGHT = 63                 # map units, standing (the zombies are 66)
COLOURS = 56
IDLE, WALK, RAISE, HOLD = 6, 8, 2, 4
SHOT = IDLE + WALK + RAISE + HOLD + 1          # the shot's frame (V): where the muzzle is goes to SurvJane.MUZZLE_*
# the gun, in the mesh's space (she is 1 tall): its length; where her left fist is, from the wrist, with the arm hanging; how
# far along it from the muzzle (0) to the butt (1) and up (0 bottom, 1 top) the fist holds it; the barrels' angle under level
GUN_LEN = 0.31
FIST = (0.0, -0.045, 0.012)
GRIP = (0.88, 0.42)
GUN_DOWN = 52
HIP = (-0.150, 0.080, -0.010)       # her right wrist, hand on hip, standing straight (mesh space: feet at -0.5)
# shooting, both hands on the gun close in front of her chest: her left wrist and the way its hand points (the barrels
# level); how far from the muzzle (0) to the butt (1) her right hand holds it from below; the shot's kick (her wrist up and
# back); the reload: the gun broken open across her waist, her right hand coming down onto the breech from BREECH_LIFT above
AIM_SPOT, AIM_POINT = (0.020, 0.235, 0.150), (0.0, -0.616, 0.788)
SUPPORT = 0.70
KICK = (0.0, 0.050, -0.030)
RELOAD_SPOT, RELOAD_POINT = (0.040, 0.060, 0.150), (-0.55, -0.80, 0.25)
BREECH, BREECH_LIFT = 0.80, 0.06
FLASH_PROMPT = ("A round burst of muzzle fire seen head on, a bright white hot core with short jagged orange and yellow flame "
                "tongues radiating out in a star shape and a few sparks, nothing else, isolated on a pure black background, no "
                "gun, no hands, no person, no text.")
FLASH_SEED = 1
FLASH_PX = 64                       # the flash sprite's width in pixels (its scale in the game: SurvJaneFlash)



def gun_plan(path):
    """What the shotgun is drawn over, or the picture model gives it a whole stock and long barrels: plain shapes."""
    from PIL import Image, ImageDraw, ImageFilter
    im = Image.new("RGB", (1280, 768), (240, 240, 240))
    d = ImageDraw.Draw(im)
    steel, dark, wood = (58, 60, 66), (34, 35, 40), (92, 52, 30)
    d.rectangle((190, 262, 800, 306), fill=steel)                                 # the barrels
    d.rectangle((190, 312, 800, 356), fill=dark)
    d.polygon([(420, 340), (760, 340), (760, 402), (450, 396), (420, 372)], fill=wood)      # the fore-end
    d.polygon([(760, 262), (930, 268), (960, 300), (950, 400), (760, 402)], fill=(96, 98, 104))    # the receiver
    d.arc((800, 370, 910, 470), 0, 180, fill=dark, width=12)                      # trigger guard, trigger
    d.line((856, 400, 848, 440), fill=dark, width=10)
    d.polygon([(925, 285), (985, 300), (1050, 370), (1095, 480), (1090, 540), (1040, 560), (1000, 540), (970, 460),
               (930, 400)], fill=wood)                                            # the grip
    im.filter(ImageFilter.GaussianBlur(3)).save(path)


def concept(seeds):
    import comfy
    os.makedirs(CONCEPTS, exist_ok=True)
    plan = os.path.join(CONCEPTS, "gun_plan.png")
    gun_plan(plan)
    comfy.free()
    for s in seeds:
        for name, data in (("jane", lambda: comfy.picture(CONCEPT, 1024, 1280, seed=s, control=POSE, strength=0.8)),
                           ("gun", lambda: comfy.picture(GUN, 1280, 768, seed=s, source=plan, denoise=0.8))):
            path = os.path.join(CONCEPTS, "%s_%d.png" % (name, s))
            open(path, "wb").write(data())
            print("wrote", path)


def flash_picture():
    """The muzzle flash's picture (ComfyUI), cut into SVJF by flash_frames() on every build."""
    import comfy
    os.makedirs(CONCEPTS, exist_ok=True)
    comfy.free()
    path = os.path.join(CONCEPTS, "flash.png")
    open(path, "wb").write(comfy.picture(FLASH_PROMPT, 512, 512, seed=FLASH_SEED))
    print("wrote", path)


def flash_frames():
    """SVJF A (the blast) and B (dying, smaller and dimmer) from concept/flash.png: brightness = alpha, its own colours,
    the grab point at the blast's middle: on the muzzle."""
    from scipy import ndimage
    src = os.path.join(CONCEPTS, "flash.png")
    if not os.path.exists(src):
        print("no", src, "(--flash draws it): SVJF left as it is")
        return
    w, h, rows = read_png(src)
    rgb = np.array(rows, float)[..., :3]
    alpha = np.clip((rgb.max(2) - 24) * 1.3, 0, 255)
    ys, xs = np.nonzero(alpha > 40)
    rgba = np.dstack([rgb, alpha])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    mid = (np.average(xs, weights=alpha[ys, xs]) - xs.min(), np.average(ys, weights=alpha[ys, xs]) - ys.min())
    for frame, share, dim in (("A", 1.0, 1.0), ("B", 0.6, 0.6)):
        k = FLASH_PX * share / rgba.shape[1]
        out = np.dstack([ndimage.zoom(rgba[..., c], k, order=1) for c in range(4)]).clip(0, 255)
        out[..., 3] *= dim
        write_png(sprite_path("SVJF%s0" % frame), [[tuple(int(v) for v in px) for px in row] for row in out],
                  alpha=True, grab=(int(round(mid[0] * k)), int(round(mid[1] * k))))
    print("flash: SVJF A-B")


def mesh():
    import comfy
    from PIL import Image
    os.makedirs(MODELS, exist_ok=True)
    for name, seed, dense in (("jane", CONCEPT_SEED, 400000), ("gun", GUN_SEED, 60000)):
        comfy.free()
        cut = Image.open(io.BytesIO(comfy.cutout(os.path.join(CONCEPTS, "%s_%d.png" % (name, seed))))).convert("RGBA")
        cut = cut.crop(cut.getbbox())
        side = int(max(cut.size) * 1.1)
        square = Image.new("RGB", (side, side), (0, 0, 0))
        square.paste(cut, ((side - cut.width) // 2, (side - cut.height) // 2), cut)
        path = os.path.join(CONCEPTS, name + "_in.png")
        square.resize((1024, 1024), Image.LANCZOS).save(path)
        comfy.free()
        data = comfy.model(path, "jane_" + name, dense=dense, figure=True)
        open(os.path.join(MODELS, name + ".glb"), "wb").write(data)
        print("wrote", name + ".glb")
    comfy.free()


# claw slashes through her clothes, each three cuts side by side: front (1) or back (-1), from, to (x, y in the mesh's space),
# the step from one cut to the next
SLASHES = [(1, (-0.105, 0.265), (-0.035, 0.165), (0.022, 0.010)), (1, (0.105, -0.085), (0.065, -0.130), (-0.006, -0.026)),
           (1, (-0.120, -0.285), (-0.085, -0.320), (0.005, -0.025)), (1, (0.125, 0.275), (0.175, 0.205), (0.014, 0.012)),
           (-1, (0.085, 0.265), (-0.045, 0.125), (-0.026, 0.012)), (-1, (-0.105, -0.100), (-0.065, -0.145), (0.006, -0.027))]
CUT = 0.0034                # half a cut's width: about one sprite pixel across


# ---------------------------------------------------------------- the mesh

class Jane(z.Body):
    soft = True                                             # lit by smoothed normals: no grain on the cloth

    def __init__(self):
        z.use_rig("a")
        self.v, self.f, col = z.load_glb(os.path.join(MODELS, "jane.glb"))
        self.v[:, 1] -= self.v[:, 1].min()
        self.v /= self.v[:, 1].max()
        self.v[:, 1] -= 0.5
        self.w = self.weights()
        head = (self.v[:, 1] > 0.3) & (col[:, 0] - col[:, 2] > 40)      # the mesh's hair and face are too red
        col[head, 1] += 0.30 * (col[head, 0] - col[head, 1])
        col[head] += 0.15 * (col[head].mean(1, keepdims=True) - col[head])
        v, f, c = z.load_glb(os.path.join(MODELS, "gun.glb"))
        self.f = np.r_[self.f, f + len(self.v)]
        self.v = np.r_[self.v, self.hung(v)]
        w = np.zeros((len(v), len(z.BONES)))
        w[:, z.BONES.index(("hand", 1))] = 1
        self.w = np.r_[self.w, w]
        self.gun, self.gunfaces = len(v), len(f)
        # the gun's axis at rest (hung()'s barrels, turned out with the arm): points along it, muzzle 0 .. butt 1
        a = math.radians(GUN_DOWN)
        axis = z.turn(0, 0, z.ARM_REST) @ np.array((0, -math.sin(a), math.cos(a)))
        gv = self.v[-self.gun:]
        middle = gv.mean(0)
        along = (gv - middle) @ axis
        self.muzzle = len(self.v) - self.gun + int(along.argmax())
        global gun_point
        gun_point = lambda t: middle + axis * (along.max() + t * (along.min() - along.max()))     # noqa: E731
        col = np.r_[col, c]
        rng = np.random.default_rng(7)
        t = self.v[self.f]
        area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
        self.tri = rng.choice(len(self.f), z.POINTS, p=area / area.sum())
        u = rng.random((z.POINTS, 2))
        u[u.sum(1) > 1] = 1 - u[u.sum(1) > 1]
        self.bary = np.c_[1 - u.sum(1), u]
        self.col = (col[self.f[self.tri]] * self.bary[..., None]).sum(1)
        self.part = self.w.argmax(1)
        self.slash(t)

    def slash(self, t):
        """Paints SLASHES on the surface points (t: the triangles' corners): a dark cut, blood soaked in round it."""
        p = (t[self.tri] * self.bary[..., None]).sum(1)
        # front or back by depth (the mesh has double walls, so its normals don't tell); the legs stand further back
        facing = np.where(p[:, 2] > np.where(p[:, 1] > -0.1, 0.0, -0.035), 1, -1)
        hers = self.tri < len(self.f) - self.gunfaces
        for side, a, b, step in SLASHES:
            for k in range(3):
                o = np.array(a) + np.array(step) * k
                d = np.array(b) - a
                q = p[:, :2] - o
                along = np.clip(q @ d / (d @ d), 0, 1)
                off = np.linalg.norm(q - along[:, None] * d, axis=1) / (CUT * (1.25 - np.abs(along - 0.4)))
                on = hers & (facing == side)
                soak = on & (off < 2.3)
                self.col[soak] += (np.array((118, 34, 30)) - self.col[soak]) * 0.4
                self.col[on & (off < 1)] = (44, 10, 10)

    @staticmethod
    def hung(v):
        """The gun's vertices (its mesh: muzzle at +z, top up) in her left fist, barrels forward and down."""
        low, high = v.min(0), v.max(0)
        size = high - low
        v = (v - low - size * (0.5, GRIP[1], 1 - GRIP[0])) * GUN_LEN / size[2]
        a = math.radians(GUN_DOWN)
        ahead, up = np.array((0, -math.sin(a), math.cos(a))), np.array((0, math.cos(a), math.sin(a)))
        v = v[:, 2:] * ahead + v[:, 1:2] * up + v[:, :1] * (1, 0, 0)
        # so far as if the arm hung straight down; in the mesh it is held out
        return (v + FIST) @ z.turn(0, 0, z.ARM_REST).T + z.JOINTS["hand"]

    def posed(self, pose):
        out = super().posed(pose)
        out[:, 1] -= np.percentile(out[:-self.gun, 1], 0.02)        # her feet on the floor, not the gun
        return out


# ---------------------------------------------------------------- the animations

sin = z.sin


def gun_arm(o, swing=0.0, elbow=14.0):
    """Her left arm hanging, the gun pointing at the floor in front of her; the wrist keeps it at its angle."""
    z.arms(o, 1, swing, elbow, 9)
    o["hand", 1] = (-swing + elbow - 14, 0, 0)


def idle(p):
    """Breathing, the weight shifting a little from foot to foot, a look around."""
    o = {}
    z.trunk(o, 3 + 1.2 * sin(p), yaw=2 * sin(p, 0.1), side=1.5 * sin(p), head=-2 + 1.5 * sin(p, 0.2), look=11 * sin(p, 0.05),
            tilt=1.5 * sin(p, 0.3))
    z.legs(o, 1, -5, 7, 1)
    z.legs(o, -1, 3, 5, 1)
    gun_arm(o, -6 + 1.5 * sin(p, 0.2), 16 + 2 * sin(p))
    z.arms(o, -1, -3 - 1.5 * sin(p, 0.2), 14 + 2 * sin(p), 7, 4)
    return o


def walk(p):
    """An even, upright walk; the gun arm swings less."""
    o = {}
    z.trunk(o, 6 + 1.2 * sin(2 * p), yaw=7 * sin(p), side=1.5 * sin(p, 0.25), head=-4, look=-5 * sin(p), hips=-5 * sin(p))
    for s in (1, -1):
        z.walk_legs(o, p, s, 23, 6, 40, -4, 0)
    gun_arm(o, -8 + 8 * sin(p), 20)
    z.arms(o, -1, -4 - 22 * sin(p), 22 - 8 * sin(p), 5, 4)
    return o


def hip(t, p=0.0):
    """Her right hand on her hip, elbow out, the weight on that leg, head a little aside; t = how far the hand is up (0..1)."""
    o = {}
    b = sin(p)
    z.trunk(o, 1 + 1.2 * b, yaw=-5 * t, side=-3 * t, head=-2 + 1.2 * sin(p, 0.2), look=5 * t + 2 * b, tilt=4 * t, hips=4 * t)
    z.legs(o, 1, -5 - 5 * t, 7 + 5 * t, 1 + 4 * t)
    z.legs(o, -1, 3, 4, 1)
    gun_arm(o, -6 + 1.5 * b, 16 + 2 * b)
    z.arms(o, -1, 22, 95, 50, 0)
    r, at = z.joints(o)["pelvis", 0]                                # the spot goes with her hips
    z.plant(o, ("hand", -1), r @ (np.array(HIP) - z.JOINTS["pelvis"]) + at, (0.55, -0.55, 0.6))
    if t < 1:                                                       # on the way: between hanging and there
        there = {k: np.array(o[k, -1]) for k in ("arm", "fore", "hand")}
        z.arms(o, -1, -3, 14, 7, 4)
        for k, v in there.items():
            o[k, -1] = tuple(np.array(o[k, -1]) * (1 - t) + v * t)
    return o


gun_point = None                    # set by Jane(): a point along the gun at rest, muzzle 0 .. butt 1


def on_gun(o, t):
    """Where the point t along the gun (muzzle 0 .. butt 1) is in pose o: it moves with her left hand."""
    r, at = z.joints(o)["hand", 1]
    return r @ (gun_point(t) - z.at(z.JOINTS, ("hand", 1))) + at


def aim(kick=0.0):
    """Both hands on the gun in front of her chest, the barrels level; kick 1 = the shot's recoil (wrists up and back,
    head and shoulders rocked back)."""
    o = {}
    z.trunk(o, 4 - 7 * kick, yaw=-6, head=-1 + 4 * kick, look=4, tilt=-2)
    z.legs(o, 1, -14, 10, 3)                                        # the left foot forward, braced
    z.legs(o, -1, 9, 7, 3)
    z.arms(o, 1, -60, 60, 10)
    z.arms(o, -1, -50, 80, 10)
    spot = np.array(AIM_SPOT) + np.array(KICK) * kick
    tip = np.array(AIM_POINT) + (0, 0.35 * kick, 0)                 # the kick tips the barrels up
    z.plant(o, ("hand", 1), spot, tip)
    z.plant(o, ("hand", -1), on_gun(o, SUPPORT) + (0, -0.028, 0), (0.25, -0.35, 1))
    return o


def reload(t):
    """The gun broken open, barrels down across her waist, head bent to it; her right hand comes down onto the breech
    (t = 0 above it, 1 on it)."""
    o = {}
    z.trunk(o, 10, yaw=-4, head=14, look=-6, tilt=3)
    z.legs(o, 1, -6, 8, 2)
    z.legs(o, -1, 4, 6, 2)
    z.arms(o, 1, -30, 70, 5)
    z.arms(o, -1, -35, 80, 5)
    z.plant(o, ("hand", 1), np.array(RELOAD_SPOT), RELOAD_POINT)
    z.plant(o, ("hand", -1), on_gun(o, BREECH) + (0, BREECH_LIFT * (1 - t) + 0.012, 0), (0.5, -0.6, 0.4))
    return o


def poses():
    return ([idle(k / IDLE) for k in range(IDLE)] + [walk(k / WALK) for k in range(WALK)]
            + [hip((k + 1) / (RAISE + 1)) for k in range(RAISE)] + [hip(1, k / HOLD) for k in range(HOLD)]
            + [aim(0), aim(1), aim(0.35), reload(0), reload(1)])


def build(sheet=None):
    z.PX_X = HEIGHT / z.PIXEL
    z.PX_Y = z.PX_X / 1.2
    jane, pics = Jane(), []
    for n, pose in enumerate(poses()):
        v = z.centred(jane.posed(pose), 1.0)
        if n == SHOT:
            m = v[jane.muzzle] * HEIGHT
            print("MUZZLE forward %.1f left %.1f up %.1f" % (m[2], m[0], m[1]))
        for rot in range(8):
            if sheet and rot % 2 and rot != 1:
                continue
            # rotation 1 = facing the viewer, 3 = facing the viewer's left, 5 = away
            pics.append(("SVJN%s%d" % (chr(65 + n), rot + 1),) + z.finish(*z.render(jane, v, -45 * rot)))
    if sheet:
        return z.contact(pics, os.path.join(sheet, "jane.png"))
    rng = np.random.default_rng(3)
    some = np.concatenate([i[s][rng.integers(0, s.sum(), 400)] for _, i, s in pics])
    colours = seated.palette(some, COLOURS)
    for name, img, solid in pics:
        z.save(name, img, solid, colours)
    print("jane: %d sprites" % len(pics))
    flash_frames()


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--concept"]:
        concept([int(a) for a in args[1:]] or [CONCEPT_SEED])
    elif args == ["--mesh"]:
        mesh()
    elif args == ["--flash"]:
        flash_picture()
    else:
        build(args[1] if args[:1] == ["--sheet"] else None)
