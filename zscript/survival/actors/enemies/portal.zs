// The rift the night creatures come through, a turning red swirl like the sky portal over CANYON (world/skyportal.zs).
// One actor, four ways it can sit (arg0 / surface):
//   0 SURF_STAND    upright, standing on the floor, always facing the camera (SVPV)
//   1 SURF_WALL     upright, flat on a wall (wall sprite, faces its angle, SVPV)
//   2 SURF_FLOOR    a disc lying flat on the floor (+FLATSPRITE, SVPF), so its perspective is the view's own
//   3 SURF_CEILING  the same under the ceiling
// Frames (tools/make/make_portal.py): A-H opening from a point, I-X the open swirl turning, a loop without a
// jump (I follows X). It opens, turns (I .. X, over and over), closes (I -> A, from I only, or the swirl would
// jump) and is gone. Tick picks the frame; the states only hold the sprites.
//
// Always drawn behind the creatures at it (SortBehind): the engine draws see-through sprites in the order of their
// origins' distance, not of what is really in front.
//
// Placed in a map (ednum 20114): opens and stays open. The waves
// (waves.zs) spawn it with Bring (a creature comes out once it's open) or Take (dawn:
// the creature, living or dead, goes into it); either way it closes right after (the
// opening played backwards) and removes itself.
//
// A creature with a Rise state (the zombies) doesn't just appear out of a floor portal: it climbs out
// (PH_RISING), and the portal stays open under it until it has. Dawn coming meanwhile, it sinks back.
class SurvPortal : Actor
{
	enum ESurface { SURF_STAND, SURF_WALL, SURF_FLOOR, SURF_CEILING }

	const OPEN_FRAME = 8;		// I: fully open
	const LOOP_FRAMES = 16;		// I-X: the swirl turning
	const OPEN_TICS = 3;		// per opening / closing frame
	const IDLE_TICS = 2;		// per frame of the turning swirl
	const BASE_SCALE = 0.27;	// upright: 225 px * 0.27 * 1.2 = 73 units, a human-sized doorway
	const UPRIGHT_W = 160;		// sprite sizes in pixels (make_portal.py)
	const UPRIGHT_H = 225;
	const FLAT_W = 256;
	const FLAT_WIDTH = 72.0;	// the floor / ceiling disc, map units across (its arms thin out toward the rim)
	const FLAT_LIFT = 0.6;		// drawn this far off its floor / ceiling, or the two would flicker through each other
	const FLAT_ORIGIN = 256;	// SVPF's origin lies this many pixels to the side of the disc's middle (SortBehind)
	const ORIGIN_DIR = -90;	// the way from the middle to that origin, at angle 0
	const STAND_BACK = 2.0;		// an upright one is drawn this far behind where it stands
	const SINK_TICS = 2;		// per frame of one sinking back in
	const LIGHT_RADIUS = 96;	// open, at BASE_SCALE

	enum EPhase { PH_OPENING, PH_IDLE, PH_RISING, PH_CLOSING }

	int surface;
	int phase;
	int t;			// tics in this phase
	int idleLeft;		// tics to idle once open; -1 = forever
	Actor cargo;		// the creature it brings or takes
	bool taking;		// true = cargo goes in (dawn), false = comes out

	Default
	{
		Radius 8;
		Height 8;
		Scale 0.27;
		RenderStyle "Translucent";	// its rim thins out
		+NOBLOCKMAP
		+NOGRAVITY
		+NOINTERACTION
		+DONTSPLASH
		+NOTONAUTOMAP
	}

	States
	{
	Spawn:
		SVPV A -1 Bright;
		Stop;
	Sprites:	// never entered: loads the floor / ceiling sprite
		SVPF A -1 Bright;
		Stop;
	}

	// The upright portal's height in map units at scale s (sprites draw 1.2x tall).
	static double UprightHeight(double s) { return UPRIGHT_H * s * 1.2; }

	// Scale to fit a creature: bigger ones get a bigger rift.
	static double ScaleFor(int surf, Actor mo)
	{
		bool lying = surf == SURF_FLOOR || surf == SURF_CEILING;
		double s = lying ? FLAT_WIDTH / FLAT_W : BASE_SCALE;
		if (!mo) return s;
		if (surf == SURF_STAND || surf == SURF_WALL)
		{
			s = max(s, mo.height * 1.15 / (UPRIGHT_H * 1.2));
			s = max(s, mo.radius * 2.4 / UPRIGHT_W);
		}
		else s = max(FLAT_WIDTH, mo.radius * 3.4) / FLAT_W;
		return s;
	}

	// A portal at pos that lets mo out once it's open. mo is held (hidden, frozen) till then.
	static SurvPortal Bring(Actor mo, int surf, Vector3 pos, double ang = 0)
	{
		let p = Make(surf, pos, ang, ScaleFor(surf, mo));
		if (!p) return null;
		p.cargo = mo;
		p.taking = false;
		p.idleLeft = 0;		// closes as soon as the creature is out
		Hold(mo, true);
		return p;
	}

	// A portal that takes mo away: it freezes now and is gone once the portal is open.
	static SurvPortal Take(Actor mo, int surf, Vector3 pos, double ang = 0)
	{
		let p = Make(surf, pos, ang, ScaleFor(surf, mo));
		if (!p) return null;
		p.cargo = mo;
		p.taking = true;
		p.idleLeft = 0;		// closes as soon as the creature is gone
		Hold(mo, false);
		return p;
	}

	static SurvPortal Make(int surf, Vector3 pos, double ang, double s)
	{
		let p = SurvPortal(Actor.Spawn("SurvPortal", pos, NO_REPLACE));
		if (!p) return null;
		p.args[0] = surf;
		p.fromCode = true;
		p.angle = ang;
		p.scale = (s, s);
		p.Setup();
		p.A_StartSound("surv/portalopen", CHAN_BODY);
		return p;
	}

	bool fromCode;

	// Freeze a creature in place: a living one stops acting (dormant); hidden = invisible
	// and not shootable too (one that hasn't come out yet).
	static void Hold(Actor mo, bool hidden)
	{
		if (!mo) return;
		if (mo.health > 0) mo.Deactivate(null);
		if (hidden)
		{
			mo.bInvisible = true;
			mo.bShootable = false;
		}
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		if (fromCode) return;
		if (args[0] == SURF_FLOOR || args[0] == SURF_CEILING) scale *= FLAT_WIDTH / FLAT_W / BASE_SCALE;
		// Placed in a map: sit on its surface (wall: the map thing's height) and stay open.
		idleLeft = -1;
		Setup();
		if (surface == SURF_FLOOR || surface == SURF_STAND) SetZ(floorz);
		else if (surface == SURF_CEILING) SetZ(ceilingz);
	}

	void Setup()
	{
		surface = clamp(args[0], SURF_STAND, SURF_CEILING);
		bWallSprite = surface == SURF_WALL;
		bFlatSprite = surface == SURF_FLOOR || surface == SURF_CEILING;
		sprite = GetSpriteIndex(bFlatSprite ? 'SVPF' : 'SVPV');
		SortBehind();
		frame = 0;
		phase = PH_OPENING;
		t = 0;
	}

	// Puts its origin further from the viewer than anything on or in front of it, without moving the picture, so that
	// it is drawn first and a creature climbing out or walking over it isn't covered by it.
	// Lying: SVPF's origin is FLAT_ORIGIN beside the disc's middle, more than the disc's width, and the swirl repeats
	// every 120 degrees: of those three turns, which look the same, the one with the origin furthest back is taken
	// (at least half of FLAT_ORIGIN back = the disc's radius), and the actor is drawn that much to the side.
	// Only the drawing changes (WorldOffset, the angle of a round thing), so the local player's view may decide it.
	void SortBehind()
	{
		let cam = players[consoleplayer].camera;
		double view = cam ? cam.angle : 0;
		if (bFlatSprite)
		{
			double a = 120 * floor(Actor.Normalize180(view - ORIGIN_DIR + 60) / 120);
			if (absangle(a, angle) > 1)
			{
				angle = a;
				ClearInterpolation();		// or it would be seen turning there
			}
			WorldOffset = (Actor.AngleToVector(a + ORIGIN_DIR, FLAT_ORIGIN * scale.x), surface == SURF_FLOOR ? FLAT_LIFT : -FLAT_LIFT);
		}
		else if (surface == SURF_STAND) WorldOffset = (Actor.AngleToVector(view, STAND_BACK), 0);
	}

	override void Tick()
	{
		SortBehind();
		if (IsFrozen()) return;
		Super.Tick();
		if (bDestroyed) return;

		t++;
		int f;
		if (phase == PH_OPENING)
		{
			f = min(t / OPEN_TICS, OPEN_FRAME);
			if (f == OPEN_FRAME && t >= (OPEN_FRAME + 1) * OPEN_TICS)
			{
				Opened();
				t = 0;
				if (phase == PH_RISING) {}		// stays open under it
				else if (idleLeft == 0) StartClosing();	// brought / took its creature: close at once
				else phase = PH_IDLE;
			}
		}
		else if (phase == PH_IDLE)
		{
			f = OPEN_FRAME + (t / IDLE_TICS) % LOOP_FRAMES;
			if (idleLeft >= 0 && t >= idleLeft && f == OPEN_FRAME)
			{
				StartClosing();
				t = 0;
			}
		}
		else if (phase == PH_RISING)
		{
			f = OPEN_FRAME + (t / IDLE_TICS) % LOOP_FRAMES;
			if (!Rising() && f == OPEN_FRAME)	// done with it: closes once the swirl comes round
			{
				StartClosing();
				t = 0;
			}
		}
		else
		{
			f = OPEN_FRAME - t / OPEN_TICS;
			if (f < 0)
			{
				A_RemoveLight('SurvPortal');
				Destroy();
				return;
			}
		}
		frame = f;
		UpdateLight(f);
	}

	// The creature is climbing out; false once it's done (out, dead, or sunk back in).
	bool Rising()
	{
		State rise = cargo ? cargo.FindState("Rise") : null;
		if (!cargo || cargo.health <= 0)
		{
			cargo = null;
			return false;
		}
		if (taking)		// dawn: back down the way it came, frame by frame
		{
			if (!cargo.bDormant)
			{
				cargo.Deactivate(null);
				cargo.bShootable = false;
				if (!cargo.InStateSequence(cargo.CurState, rise)) cargo.SetState(rise);
				cargo.tics = -1;
			}
			if (t % SINK_TICS) return true;
			if (cargo.frame > 0)
			{
				cargo.frame--;
				return true;
			}
			cargo.ClearCounters();
			cargo.Destroy();
			cargo = null;
			return false;
		}
		if (!cargo.InStateSequence(cargo.CurState, rise))
		{
			SurvWaves.Awaken(cargo);
			cargo = null;
			return false;
		}
		return true;
	}

	// Closing = the opening frames backwards (I -> A), then the portal removes itself.
	void StartClosing()
	{
		phase = PH_CLOSING;
		A_StartSound("surv/portalclose", CHAN_VOICE);	// own channel: the opening's tail plays out
	}

	// Open: the creature steps out, or is taken.
	void Opened()
	{
		if (!cargo) return;
		if (taking)
		{
			cargo.ClearCounters();
			cargo.Destroy();
		}
		else
		{
			let def = GetDefaultByType(cargo.GetClass());
			cargo.bInvisible = def.bInvisible;
			cargo.bShootable = def.bShootable;
			if (cargo.health > 0) cargo.Activate(null);
			State rise = surface == SURF_FLOOR && cargo.health > 0 ? cargo.FindState("Rise") : null;
			if (rise)
			{
				cargo.target = SurvWaves.ClosestPlayer(cargo);
				cargo.SetState(rise);
				phase = PH_RISING;
				return;			// still its cargo, until it's out
			}
			SurvWaves.Awaken(cargo);
		}
		cargo = null;
	}

	void UpdateLight(int f)
	{
		if (level.time % 2) return;
		double open = min(f, OPEN_FRAME) / double(OPEN_FRAME);
		int r = int(LIGHT_RADIUS * scale.x / BASE_SCALE * open * FRandom(0.85, 1.0));
		if (r < 4)
		{
			A_RemoveLight('SurvPortal');
			return;
		}
		double h = UprightHeight(scale.y) * 0.5;
		Vector3 ofs = surface == SURF_FLOOR ? (0, 0, 8)
			: surface == SURF_CEILING ? (0, 0, -8)
			: surface == SURF_WALL ? (12, 0, h)
			: (0, 0, h);
		A_AttachLight('SurvPortal', DynamicLight.PointLight, Color(165, 22, 12), r, r, DynamicLight.LF_ATTENUATE, ofs);
	}
}
