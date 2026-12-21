// Jane, a scientist of the facility who is still alive: field clothes scratched and bloodied, a sawed-off double
// barrel in her left hand (sprites: tools/make/make_jane.py, 8 rotations). By day she stands at her spot in OFFICE (the
// whiteboard), right hand on her hip (raised O-P, held Q-T), facing a player who comes near. At night she fights the
// creatures with the shotgun (U aim, V-W the shot, X-Y reload), running to them along the navmesh (G-N), and walks
// back home (SurvWalkingNPC.StepHome) once the night is over or they're all dead.
class SurvJane : SurvWalkingNPC
{
	enum EMode { MODE_HOME, MODE_FIGHT, MODE_RETURN }
	enum EDoing { DO_STAND, DO_WALK, DO_RUN, DO_HIP, DO_AIM }

	const NEAR = 176;			// a player this close has her attention at home ...
	const NEAR_LOSE = 240;		// ... until they're this far
	const TURN = 8;				// degrees a tic, at home
	const WALK_SPEED = 1.4;		// map units a tic: her steps over the walk's 32 tics
	const RUN_SPEED = 2.6;		// going after a creature: the same steps, quicker (Run: 3 tics a frame)
	const RUN_TURN = 15;

	const FOE_CHECK = 10;		// tics between looks for the creature to fight
	const FOE_RANGE = 2048;
	const SHOOT_RANGE = 448;	// she shoots at a creature in sight within this; further, she goes closer
	const AIM_TURN = 20;		// degrees a tic, aiming
	const AIM_SLOP = 8;			// fires once she faces it this closely
	const SIDESTEP_SPEED = 1.6;	// shuffling out of a player's way (Sidestep)
	const SHELLS = 2;			// both barrels, then she reloads
	const BARREL_GAP = 12;		// tics between the barrels
	const FIRE_TICS = 14;		// the Fire state's length
	const RELOAD_TICS = 42;		// the Reload state's length
	const PELLETS = 10;
	const PELLET_LOW = 5;
	const PELLET_HIGH = 10;
	const SPREAD = 6.5;			// degrees either side
	const SPREAD_UP = 3;
	// where the muzzle is in the shot's frame (SVJN V): map units ahead of her, to her left, over the floor
	// (tools/make/make_jane.py prints them)
	const MUZZLE_FORWARD = 24.6;
	const MUZZLE_LEFT = -10.5;
	const MUZZLE_UP = 47.1;

	int mode;
	int doing;
	bool attentive;				// a player is near, at home
	Actor foe;
	int foeCheck;
	int loaded;					// shells in the barrels
	int shotWait;				// tics before the next shot may go
	int busy;					// tics left of a shot or a reload: nothing else until then
	int side;					// which way she sidesteps: 1 left, -1 right
	SurvClock clock;

	Default
	{
		Tag "Jane";
		SurvNPC.Dialogue "jane";
		Radius 16;
		Height 60;
		Scale 0.38;
		+NEVERTARGET			// shooting them doesn't turn creatures on her
	}
	States
	{
	Spawn:
		SVJN ABCDEF 9;
		Loop;
	Walk:
		SVJN GHIJKLMN 4;
		Loop;
	Run:
		SVJN GHIJKLMN 3;
		Loop;
	Hip:
		SVJN OP 4;
	HipHeld:
		SVJN QRST 12;
		Loop;
	HipDown:
		SVJN PO 4;
		Goto Spawn;
	Aim:
		SVJN U -1;
		Stop;
	Fire:							// FIRE_TICS
		SVJN V 3 Shoot();
		SVJN W 5;
		SVJN U 6;
		Goto Aim;
	Reload:							// RELOAD_TICS: broken open, two loaded in, snapped shut
		SVJN X 6 A_StartSound("surv/janereload", CHAN_BODY);
		SVJN Y 30;
		SVJN X 6;
		Goto Aim;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();			// home = where the map put her, facing the whiteboard in OFFICE
		loaded = SHELLS;
		doing = -1;
		Begin(DO_HIP);
	}

	void Begin(int what)
	{
		if (what == doing) return;
		bool handDown = doing == DO_HIP && what == DO_STAND;
		doing = what;
		if (what == DO_WALK) SetStateLabel("Walk");
		else if (what == DO_RUN) SetStateLabel("Run");
		else if (what == DO_HIP) SetStateLabel("Hip");
		else if (what == DO_AIM) SetStateLabel("Aim");
		else if (handDown) SetStateLabel("HipDown");
		else SetStateLabel("Spawn");
	}

	// A creature she can fight: alive, out of its portal (a held one is dormant and can't be hit).
	static bool Fightable(Actor a)
	{
		return a && a.bIsMonster && a.health > 0 && a.bShootable && !a.bDormant;
	}

	// The creature to fight: the nearest in sight, else the nearest at all.
	Actor FindFoe()
	{
		Actor seen, any;
		double seenDist = FOE_RANGE, anyDist = FOE_RANGE;
		let it = ThinkerIterator.Create("Actor");
		Actor a;
		while (a = Actor(it.Next()))
		{
			if (!Fightable(a)) continue;
			double d = Distance3D(a);
			if (d < anyDist) { anyDist = d; any = a; }
			if (d < seenDist && CheckSight(a)) { seenDist = d; seen = a; }
		}
		return seen ? seen : any;
	}

	override void Tick()
	{
		Super.Tick();
		if (dead || isFrozen()) return;
		if (!clock) clock = SurvClock.GetOrCreate();
		if (shotWait > 0) shotWait--;
		if (busy > 0)
		{
			busy--;
			if (Fightable(foe)) TurnTo(AngleTo(foe), AIM_TURN);
			return;
		}
		if (!clock.IsNight()) foe = null;
		else if (--foeCheck <= 0 || !Fightable(foe))
		{
			foe = FindFoe();
			foeCheck = FOE_CHECK;
		}
		if (foe)
		{
			if (mode != MODE_FIGHT) path.Reset();
			mode = MODE_FIGHT;
			Fight();
			return;
		}
		if (mode == MODE_FIGHT)			// the night is over or they're all dead: reload, then home
		{
			mode = MODE_RETURN;
			path.Reset();
			if (loaded < SHELLS)
			{
				Reload();
				return;
			}
		}
		if (mode == MODE_RETURN)
		{
			GoHome();
			return;
		}
		AtHome();
	}

	void Fight()
	{
		bool seen = CheckSight(foe);
		if (seen && Distance3D(foe) <= SHOOT_RANGE)
		{
			Begin(DO_AIM);
			double dir = AngleTo(foe);
			TurnTo(dir, AIM_TURN);
			if (shotWait > 0 || abs(deltaangle(angle, dir)) > AIM_SLOP) return;
			if (!loaded) Reload();
			else if (ClearShot()) Fire();
			else Sidestep(dir);
			return;
		}
		if (!seen && loaded < SHELLS)		// out of sight: a moment to reload
		{
			Reload();
			return;
		}
		if (path.Step(self, foe.pos, RUN_SPEED, RUN_TURN) == SurvNavPath.STEP_MOVING)
		{
			Begin(DO_RUN);
			return;
		}
		Begin(DO_AIM);						// as near as she gets: she waits for it there
		TurnTo(AngleTo(foe), AIM_TURN);
	}

	// A player in her line of fire: she shuffles sideways, aiming, until it's clear (the other way if she can't).
	void Sidestep(double dir)
	{
		if (!side) side = random[jane](0, 1) ? 1 : -1;
		if (TryMove(pos.xy + AngleToVector(dir + 90 * side, SIDESTEP_SPEED), 0)) return;
		side = -side;
		TryMove(pos.xy + AngleToVector(dir + 90 * side, SIDESTEP_SPEED), 0);
	}

	// The pitch from her muzzle to the middle of what she shoots at.
	double AimPitch()
	{
		if (!foe) return 0;
		double dz = foe.pos.z + foe.height * 0.5 - (pos.z + MUZZLE_UP);
		return -VectorAngle(max(1, Distance2D(foe)), dz);
	}

	// Nobody (a player) between her and the creature.
	bool ClearShot()
	{
		FLineTraceData tr;
		LineTrace(angle, Distance3D(foe) + foe.radius, AimPitch(), TRF_ALLACTORS | TRF_THRUHITSCAN, MUZZLE_UP, data: tr);
		return !(tr.HitType == TRACE_HitActor && tr.HitActor && tr.HitActor.player);
	}

	void Fire()
	{
		loaded--;
		busy = FIRE_TICS;
		shotWait = FIRE_TICS + BARREL_GAP;
		SetStateLabel("Fire");
		doing = DO_AIM;
	}

	void Reload()
	{
		loaded = SHELLS;
		busy = RELOAD_TICS;
		SetStateLabel("Reload");
		doing = DO_AIM;
	}

	// The shot (Fire's first frame): one barrel's pellets from the muzzle, its flash and light there.
	void Shoot()
	{
		A_StartSound("surv/janeshot", CHAN_WEAPON, CHANF_OVERLAP);
		Vector3 muzzle = pos + (AngleToVector(angle, MUZZLE_FORWARD) + AngleToVector(angle + 90, MUZZLE_LEFT), MUZZLE_UP);
		Spawn("SurvJaneFlash", muzzle);
		double pitch = AimPitch();
		// LineAttack starts a non-player's shot 8 over its middle; offsetside goes to its right
		double zofs = MUZZLE_UP - height * 0.5 - 8;
		FTranslatedLineTarget hit;
		for (int i = 0; i < PELLETS; i++)
		{
			LineAttack(angle + frandom[jane](-SPREAD, SPREAD), SHOOT_RANGE * 2, pitch + frandom[jane](-SPREAD_UP, SPREAD_UP),
				random[jane](PELLET_LOW, PELLET_HIGH), 'Hitscan', "BulletPuff", 0, hit, zofs, MUZZLE_FORWARD, -MUZZLE_LEFT);
		}
	}

	// Back to her spot along the mesh, then she turns to the whiteboard.
	void GoHome()
	{
		if (StepHome(WALK_SPEED, TURN))
		{
			Begin(DO_WALK);
			return;
		}
		mode = MODE_HOME;
		Begin(DO_HIP);
	}

	// At her spot: hand on hip, looking at the whiteboard, or at a player who comes up to her.
	void AtHome()
	{
		let mo = NearestPlayer(attentive ? NEAR_LOSE : NEAR);
		attentive = mo != null;
		Begin(DO_HIP);
		TurnTo(mo ? AngleTo(mo) : homeAngle, TURN);
	}
}

// Jane's muzzle flash: a burst on the muzzle (tools/make/make_jane.py SVJF, from a ComfyUI picture) and a bright light that
// lights the room for the moment.
class SurvJaneFlash : SurvNPCFlash
{
	States
	{
	Spawn:
		SVJF A 2 Bright NoDelay A_AttachLight('SurvJaneFlash', DynamicLight.PointLight, Color(255, 190, 90), 280, 280,
			DynamicLight.LF_ATTENUATE);
		SVJF B 2 Bright A_AttachLight('SurvJaneFlash', DynamicLight.PointLight, Color(220, 120, 40), 160, 160,
			DynamicLight.LF_ATTENUATE);
		Stop;
	}
}
