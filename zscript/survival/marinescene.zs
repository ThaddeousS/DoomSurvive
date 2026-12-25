// The seated marine's cutscene: the first time the player walks from CANYON into LOBBY and it is
// night. It starts as the level loads: the player is held where they stand (holding: frozen, no HUD,
// no keys, unharmed; the view stays their own) while the world runs on and the first wave comes
// (SurvWaves.SpawnWave hands it over: WaveCame). At least WAVE_DELAY tics later,
// once its portals have closed (zombies take their time climbing out), the world freezes (level.setFrozen), the camera flies from the player's
// eyes to the seated marine, he raises his pistol, fires SHOTS times at the creatures behind the
// camera (a yellow flash each), every creature of that wave falls dead, the pistol bursts in his
// hand (BREAK_AT: SurvSeatedMarine.BreakGun) and he lowers the empty hand, and the camera flies back.
// Then the screen fades to black, and in the dark (Morning) the clock goes on to MORNING_HOUR, the
// night's creatures are gone, the pistol's wreck lies beside him (SurvBrokenPistol: using it teaches
// the pistol's recipe) and the player stands in front of the marine; it fades in again
// and their conversation opens (the talk screen). Coming in by day the first time, it never plays. Dev runs that start on LOBBY
// don't come from CANYON: surv_forcemarine 1 plays it there too.
//
// No wave within HOLD_MAX: the player is let go and nothing plays.
// Meanwhile SurvIntro.Playing() is true, as in the opening cutscene: no HUD, no keys, console
// messages wait. Hunger, thirst and the clock stand still (the skipped night costs no food or water).
// What still moves in the frozen world has bNoTimeFreeze: the marine, his flash, the camera,
// and the creatures once shot (they fall off camera).

class SurvMarineScene : EventHandler
{
	const HOLD_MAX = 35 * 30;		// the longest the player is held waiting for the wave
	const WAVE_DELAY = 65;			// the wave shows itself first
	const ZOOM_IN = 50;				// the flight to the marine
	const RAISE_AT = 45;			// he starts raising the gun
	const FIRST_SHOT = 80;
	const SHOT_GAP = 13;
	const SHOTS = 5;
	const BREAK_AT = 140;			// the pistol bursts, a little after the last shot (FIRST_SHOT + 4 * SHOT_GAP)
	const ZOOM_BACK = 185;			// the flight back starts (he has lowered the empty hand)
	const BACK_AT = 235;			// back at the player: the screen starts to fade
	const BLACK_AT = 275;			// all black: Morning()
	const LIGHT_AT = 310;			// starts to fade in again (the lamps have changed over by then)
	const END_AT = 365;
	const MORNING_HOUR = 8.0;
	const LOOK_DOWN = 12.0;			// looking a little down at him
	const STAND_DIST = 64.0;		// where the player then stands, in front of the marine: in reach to talk
	const CAM_DIST = 96.0;			// the camera's place in front of him ...
	const CAM_Z = 34.0;				// ... its height over his floor
	const LOOK_Z = 24.0;			// ... and what it looks at
	const ARC = 40.0;				// the flight rises this much halfway, over whatever stands there

	bool armed;				// this is the first visit, at night: waiting for the first wave
	bool holding;			// armed and the scene will play: the player is held until it starts
	int held;				// tics held so far
	int delay;				// tics until it starts once the wave is here
	int tic;				// tics since the start; -1 = not playing
	Array<Actor> wave;
	SurvSeatedMarine marine;
	Actor cams[MAXPLAYERS];

	static clearscope SurvMarineScene Get()
	{
		return SurvMarineScene(EventHandler.Find("SurvMarineScene"));
	}

	static clearscope bool Playing()
	{
		let h = Get();
		return (h && (h.tic >= 0 || h.holding)) || SurvAtriumScene.Playing() || SurvVaultScene.Playing() || SurvGroupTalk.Playing();	// the other scenes count too
	}

	// The world stands still (the scene proper, not the hold before it): no waves, no clock.
	static clearscope bool Stopped()
	{
		let h = Get();
		return (h && h.tic >= 0) || SurvAtriumScene.Playing() || SurvVaultScene.Playing() || SurvGroupTalk.Holds();
	}

	// The clock and hunger / thirst stand still: in any cutscene or group talk (Stopped), in this scene's hold too (the wave
	// still comes then: it is what the scene is about) and in the opening cutscene. (A plain conversation pauses the game.)
	static clearscope bool TimeStopped()
	{
		let h = Get();
		return Stopped() || (h && h.holding) || SurvIntro.IntroPlaying();
	}

	override void OnRegister()
	{
		tic = -1;
	}

	override void WorldLoaded(WorldEvent e)
	{
		if (e.IsSaveGame) return;
		tic = -1;
		delay = 0;
		wave.Clear();
		holding = false;
		held = 0;
		armed = !e.IsReopen && level.MapName == "LOBBY" && SurvDayNight.NightNow()
			&& (surv_forcemarine || FromCanyon());
		if (!armed) return;
		let it = ThinkerIterator.Create("SurvSeatedMarine");
		marine = SurvSeatedMarine(it.Next());
		armed = marine && marine.timesTalked == 0;
		holding = armed;
	}

	// SurvWaves: these creatures have just come.
	static void WaveCame(Array<Actor> came)
	{
		let h = Get();
		if (!h || !h.armed || came.Size() == 0) return;
		h.armed = false;
		h.wave.Copy(came);
		h.delay = WAVE_DELAY;
	}

	static bool FromCanyon()
	{
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			let p = SurvivorPlayer(playeringame[i] ? players[i].mo : null);
			if (p && p.cameFrom == "CANYON") return true;
		}
		return false;
	}

	override void WorldTick()
	{
		if (holding) Hold();
		if (delay > 1 || (delay == 1 && !PortalsOpen()))
		{
			if (--delay == 0) Begin();
		}
		else if (tic >= 0) Step();
	}

	// Before the scene: the player stays put, seeing the wave come, and nothing can hurt them.
	void Hold()
	{
		if (!marine || (armed && ++held > HOLD_MAX)) { ReleasePlayers(); return; }
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i] || !players[i].mo) continue;
			players[i].cheats |= CF_TOTALLYFROZEN;
			players[i].mo.bNoDamage = true;
			players[i].mo.vel.xy = (0, 0);
			players[i].vel = (0, 0);
		}
	}

	void ReleasePlayers()
	{
		holding = armed = false;
		delay = 0;
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i]) continue;
			players[i].cheats &= ~CF_TOTALLYFROZEN;
			if (players[i].mo) players[i].mo.bNoDamage = false;
		}
	}

	// Creatures still on their way out (or their portals still closing)?
	static bool PortalsOpen()
	{
		let it = ThinkerIterator.Create("SurvPortal");
		SurvPortal p;
		while ((p = SurvPortal(it.Next())) != null)
		{
			if (p.fromCode) return true;
		}
		return false;
	}

	void Begin()
	{
		bool anyone = false;
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (playeringame[i] && players[i].mo && players[i].mo.health > 0) anyone = true;
		}
		if (!marine || !anyone) { ReleasePlayers(); return; }
		holding = false;
		tic = 0;
		level.setFrozen(true);
		marine.bNoTimeFreeze = true;
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i] || !players[i].mo) continue;
			players[i].cheats |= CF_TOTALLYFROZEN;
			players[i].mo.vel = (0, 0, 0);
			players[i].vel = (0, 0);
			cams[i] = Actor.Spawn("SurvSceneCamera", (players[i].mo.pos.xy, players[i].viewz));
			if (cams[i]) players[i].camera = cams[i];
		}
		MoveCameras(0);
	}

	void Step()
	{
		tic++;
		if (!marine || tic >= END_AT) { Finish(); return; }

		if (tic <= ZOOM_IN) MoveCameras(double(tic) / ZOOM_IN);
		else if (tic > ZOOM_BACK && tic <= BACK_AT) MoveCameras(double(BACK_AT - tic) / (BACK_AT - ZOOM_BACK));
		if (tic == BLACK_AT) Morning();

		if (tic == RAISE_AT) marine.RaiseGun();
		if (tic == BREAK_AT) marine.BreakGun();
		int shot = tic - FIRST_SHOT;
		if (shot >= 0 && shot % SHOT_GAP == 0 && shot / SHOT_GAP < SHOTS)
		{
			shot /= SHOT_GAP;
			marine.Shoot();
			if (shot < SHOTS - 1) Kill(shot);		// one creature a shot ...
			else for (int i = shot; i < wave.Size(); i++) Kill(i);	// ... the last takes what's left
		}
	}

	void Kill(int i)
	{
		if (i >= wave.Size()) return;
		let mo = wave[i];
		if (!mo || mo.health <= 0) return;
		mo.bNoTimeFreeze = true;		// so it falls now, not when the game goes on
		mo.DamageMobj(marine, marine, mo.health, 'None', DMG_FORCED | DMG_THRUSTLESS);
	}

	// f: 0 = each player's own view, 1 = in front of the marine
	void MoveCameras(double f)
	{
		f = f * f * (3 - 2 * f);
		Vector3 there = marine.pos + (Actor.AngleToVector(marine.angle, CAM_DIST), CAM_Z);
		double a1 = marine.angle + 180;
		double p1 = atan2(CAM_Z - LOOK_Z, CAM_DIST);
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!cams[i] || !playeringame[i] || !players[i].mo) continue;
			let mo = players[i].mo;
			Vector3 here = (mo.pos.xy, players[i].viewz);
			Vector3 at = here + (there - here) * f;
			at.z += ARC * 4 * f * (1 - f);
			cams[i].SetOrigin(at, true);
			cams[i].A_SetAngle(mo.angle + Actor.DeltaAngle(mo.angle, a1) * f, SPF_INTERPOLATE);
			cams[i].A_SetPitch(mo.pitch + (p1 - mo.pitch) * f, SPF_INTERPOLATE);
		}
	}

	// The screen is black: the night passes.
	void Morning()
	{
		ClearMissiles();
		wave.Clear();
		// the creatures are gone by dawn, bodies too (here without the portals that take them)
		Array<Actor> gone;
		let it = ThinkerIterator.Create("Actor", Thinker.STAT_DEFAULT);
		Actor a;
		while ((a = Actor(it.Next())) != null)
		{
			if (a.FindInventory("SurvNightSpawn")) gone.Push(a);
		}
		for (int i = 0; i < gone.Size(); i++)
		{
			gone[i].ClearCounters();
			gone[i].Destroy();
		}
		SurvClock.GetOrCreate().SkipToHour(MORNING_HOUR);
		if (marine.gunBroken)			// his pistol's wreck, by his hand
		{
			Vector2 at = marine.GunSpot();
			let gun = Actor.Spawn("SurvBrokenPistol", (at, level.PointInSector(at).floorplane.ZatPoint(at)));
			if (gun) gun.angle = marine.angle + 200;
		}
		let w = SurvWaves(EventHandler.Find("SurvWaves"));
		if (w) w.wasNight = false;		// nobody left to send home

		int n = 0;
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i] || !players[i].mo) continue;
			let mo = players[i].mo;
			// side by side when there are more: 0, 1, -1, 2 ... places to the side
			double side = ((n + 1) / 2) * (n % 2 ? 1 : -1) * 40;
			n++;
			Vector2 at = marine.pos.xy + Actor.AngleToVector(marine.angle, STAND_DIST) + Actor.AngleToVector(marine.angle + 90, side);
			mo.SetOrigin((at, level.PointInSector(at).floorplane.ZatPoint(at)), false);
			mo.ClearInterpolation();
			mo.vel = (0, 0, 0);
			mo.A_SetAngle(mo.AngleTo(marine));
			mo.A_SetPitch(LOOK_DOWN);
			let p = SurvivorPlayer(mo);
			if (p) p.HideWeapon();		// the conversation is next
		}
		ReleaseCameras();
		level.setFrozen(false);			// the world runs again in the dark, so its lamps go over to day
		marine.bNoTimeFreeze = false;
	}

	void ReleaseCameras()
	{
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!cams[i]) continue;
			if (playeringame[i]) players[i].camera = players[i].mo;
			cams[i].Destroy();
		}
	}

	override void RenderOverlay(RenderEvent e)
	{
		if (tic < BACK_AT) return;
		double t = tic + e.FracTic;
		double a = t < LIGHT_AT ? (t - BACK_AT) / (BLACK_AT - 2 - BACK_AT) : 1 - (t - LIGHT_AT) / (END_AT - LIGHT_AT);
		a = clamp(a, 0., 1.);
		if (a > 0) Screen.Dim(0, a * a * (3 - 2 * a), 0, 0, Screen.GetWidth(), Screen.GetHeight());
	}

	void Finish()
	{
		if (marine) marine.bNoTimeFreeze = false;
		ReleaseCameras();
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i]) continue;
			players[i].cheats &= ~CF_TOTALLYFROZEN;
			if (players[i].mo) players[i].mo.bNoDamage = false;
		}
		wave.Clear();
		tic = -1;
		level.setFrozen(false);

		// straight into the conversation, as if the player had used him
		for (int i = 0; marine && i < MAXPLAYERS; i++)
		{
			if (playeringame[i] && players[i].mo) marine.Used(players[i].mo);
		}
	}

	// What the wave had already thrown at the player goes with it.
	void ClearMissiles()
	{
		Array<Actor> gone;
		let it = ThinkerIterator.Create("Actor");
		Actor a;
		while ((a = Actor(it.Next())) != null)
		{
			if (a.bMissile && a.target && wave.Find(a.target) != wave.Size()) gone.Push(a);
		}
		for (int i = 0; i < gone.Size(); i++) gone[i].Destroy();
	}

	override bool InputProcess(InputEvent e)
	{
		return tic >= 0 && SurvIntro.EatsKey(e);
	}
}

class SurvSceneCamera : Actor
{
	// Holds a player for a scene whose camera leaves from (or cuts away from) their eyes: still, unharmed, unseen (the camera
	// would be inside their body), the weapon down. Off: lets them go.
	static void HoldPlayer(SurvivorPlayer p, bool on)
	{
		if (!p || !p.player) return;
		if (on)
		{
			p.vel = (0, 0, 0);
			p.player.vel = (0, 0);
			p.player.cheats |= CF_TOTALLYFROZEN;
			p.HideWeapon();
		}
		else p.player.cheats &= ~CF_TOTALLYFROZEN;
		p.bNoDamage = on;
		p.bInvisible = on;
	}

	Default
	{
		+NOINTERACTION
		+NOGRAVITY
		+NOBLOCKMAP
		+NOTIMEFREEZE
		+NOTONAUTOMAP
		Radius 1;
		Height 1;
		CameraHeight 0;
	}
	States
	{
	Spawn:
		TNT1 A -1;
		Stop;
	}
}
