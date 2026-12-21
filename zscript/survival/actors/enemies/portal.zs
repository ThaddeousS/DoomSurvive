// The burning rift the night creatures come through (replaces the old teleport fog).
// One actor, four ways it can sit (arg0 / surface):
//   0 SURF_STAND    upright, standing on the floor, always facing the camera (SVPV)
//   1 SURF_WALL     upright, flat on a wall (wall sprite, faces its angle, SVPV)
//   2 SURF_FLOOR    lying on the floor, seen at floor level like the dead marines (SVPF)
//   3 SURF_CEILING  on the ceiling (SVPU = SVPF upside down)
// Frames (tools/import/import_portal.py): A-I opening from a point to open (I), J-Q thin shadowed
// hands reaching out of the void. It opens, idles (I -> Q -> I, over and over), closes
// (I -> A) and is gone. Tick picks the frame; the states only hold the sprites.
//
// Placed in a map (ednum 20114): opens and stays open (hands reaching). The waves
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
	const LAST_FRAME = 16;		// Q: hands furthest out
	const OPEN_TICS = 3;		// per opening / closing frame
	const IDLE_TICS = 4;		// per hands frame
	const BASE_SCALE = 0.27;	// upright: 225 px * 0.27 * 1.2 = 73 units, a human-sized doorway
	const UPRIGHT_W = 160;		// sprite sizes in pixels (import_portal.py)
	const UPRIGHT_H = 225;
	const FLAT_W = 188;
	const BEHIND = 2.0;		// drawn this far behind a creature climbing out
	const SINK_TICS = 2;		// per frame of one sinking back in
	const LIGHT_RADIUS = 96;	// open, at BASE_SCALE

	enum EPhase { PH_OPENING, PH_IDLE, PH_RISING, PH_CLOSING }

	int surface;
	int phase;
	int t;			// tics in this phase
	int idleLeft;		// tics to idle once open; -1 = forever
	Actor cargo;		// the creature it brings or takes
	Vector3 home;		// where it opened (it shifts a little under a climbing creature)
	bool taking;		// true = cargo goes in (dawn), false = comes out

	Default
	{
		Radius 8;
		Height 8;
		Scale 0.27;
		RenderStyle "Normal";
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
	Sprites:	// never entered: loads the floor / ceiling sprites
		SVPF A -1 Bright;
		SVPU A -1 Bright;
		Stop;
	}

	// The upright portal's height in map units at scale s (sprites draw 1.2x tall).
	static double UprightHeight(double s) { return UPRIGHT_H * s * 1.2; }

	// Scale to fit a creature: bigger ones get a bigger rift.
	static double ScaleFor(int surf, Actor mo)
	{
		double s = BASE_SCALE;
		if (!mo) return s;
		if (surf == SURF_STAND || surf == SURF_WALL)
		{
			s = max(s, mo.height * 1.15 / (UPRIGHT_H * 1.2));
			s = max(s, mo.radius * 2.4 / UPRIGHT_W);
		}
		else s = max(s, mo.radius * 2.6 / FLAT_W);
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
		sprite = GetSpriteIndex(surface == SURF_FLOOR ? 'SVPF' : surface == SURF_CEILING ? 'SVPU' : 'SVPV');
		frame = 0;
		phase = PH_OPENING;
		t = 0;
	}

	override void Tick()
	{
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
			int k = (t / IDLE_TICS) % (2 * (LAST_FRAME - OPEN_FRAME));
			f = k <= LAST_FRAME - OPEN_FRAME ? OPEN_FRAME + k : 2 * LAST_FRAME - OPEN_FRAME - k;
			if (idleLeft >= 0 && t >= idleLeft && f == OPEN_FRAME)
			{
				StartClosing();
				t = 0;
			}
		}
		else if (phase == PH_RISING)
		{
			f = OPEN_FRAME;
			if (!Rising())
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
		// behind it as the nearest player sees it, or the two would be drawn at the same depth
		let prey = SurvWaves.ClosestPlayer(cargo);
		if (prey) SetOrigin(home + (Actor.AngleToVector(prey.AngleTo(cargo), BEHIND), 0), true);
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
				home = pos;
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
		A_AttachLight('SurvPortal', DynamicLight.PointLight, Color(255, 110, 30), r, r, DynamicLight.LF_ATTENUATE, ofs);
	}
}
