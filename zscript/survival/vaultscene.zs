// The vault doors open: the cutscene the security terminal (SurvVaultTerminal, actors/props/vault.zs) starts. Its screen has gone
// green; after a moment the camera leaves the player's eyes, flies out over ATRIUM's hall and down to the middle vault door
// (PATH), whose display says ACCESS DENIED. Then it goes to OPEN, the bolts go back and the door swings open, and every other
// vault door with it (SurvVaultDoor.Unlock; the objective 'vault_doors' is done). The camera stays on the open door: Willard walks
// up from the side, stops in front of it and looks in at the rift; from then on that is his place (home), and his conversation is
// the one about the portal (dialogue.txt, node opened). Fade to black, and the player is back at the terminal. Meanwhile, as in every scene: no HUD, no keys, the clock, waves, hunger and thirst stand still
// (SurvMarineScene.Playing / Stopped ask Playing() here) and the level is frozen but for the doors.
class SurvVaultScene : EventHandler
{
	const LEAVE_AT = 28;			// tics at the green screen before the camera leaves
	const FLY_TICS = 135;
	const DENIED_TICS = 40;			// in front of the locked door
	const OPEN_TICS = 150;			// it opens (bolts 35, the swing 100)
	const WALK_SIDE = 150;			// then Willard comes from this far to the door's right (seen from inside it: the camera's left,
									// out of its view) ...
	const STAND_SIDE = 34;			// ... to here, clear of the opening's middle, so the rift stays in view ...
	const STAND_AHEAD = 36;			// ... this far in front of it (SurvVaultDoor.InTheWay: past 28 the door can still be shut)
	const WALK_TURN = 6;
	const WALK_MAX = 220;			// longer than the walk takes at his speed
	const LOOK_TICS = 70;			// he stands looking in, then the fade
	const FADE_OUT = 20;
	const FADE_IN = 20;
	const DOOR_CAM = 100;			// the flight ends this far in front of the door (past the hall's column, which stands 116 off it) ...
	const DOOR_CAM_Z = 62;			// ... this high, level with the display
	const TURN_FROM = 0.05;			// the share of the flight in which the view turns from the player's to the door
	const TURN_TO = 0.6;

	bool on;
	int tic;
	int fadeIn;
	SurvivorPlayer user;
	SurvVaultDoor door;				// the middle one
	SurvWillard willard;
	Vector2 stand;					// where he stops
	double standAngle;				// facing the rift through the doorway
	bool walked;					// he is there ...
	int looked;						// ... for this many tics
	int fadeAt;						// the tic the last fade begins; 0 = not known yet (he is still walking)
	Actor cam;
	const LAST = 4;					// path's last point
	Vector3 path[5];				// the player's eyes, two points over the hall, one beside the column, in front of the door
	double eyeAngle, eyePitch;

	static clearscope SurvVaultScene Get() { return SurvVaultScene(EventHandler.Find("SurvVaultScene")); }

	static clearscope bool Playing()
	{
		let h = Get();
		return h && h.on;
	}

	static void Start(SurvivorPlayer p)
	{
		let h = Get();
		if (h && h.on) return;
		if (!h || !h.Begin(p)) OpenAll(p);		// no vault door to show
	}

	static void OpenAll(SurvivorPlayer p)
	{
		SurvObjectives.Complete(p, 'vault_doors');
		let it = ThinkerIterator.Create("SurvVaultDoor");
		SurvVaultDoor d;
		while (d = SurvVaultDoor(it.Next())) d.Unlock();
	}

	// The vault door in the middle of them all.
	static SurvVaultDoor MiddleDoor()
	{
		Array<SurvVaultDoor> all;
		Vector2 mid = (0, 0);
		let it = ThinkerIterator.Create("SurvVaultDoor");
		SurvVaultDoor d, best;
		while (d = SurvVaultDoor(it.Next())) { all.Push(d); mid += d.pos.xy; }
		for (int i = 0; i < all.Size(); i++)
			if (!best || (all[i].pos.xy - mid / all.Size()).Length() < (best.pos.xy - mid / all.Size()).Length()) best = all[i];
		return best;
	}

	bool Begin(SurvivorPlayer p)
	{
		door = MiddleDoor();
		if (!door) return false;
		user = p;
		SurvSceneCamera.HoldPlayer(p, true);
		eyeAngle = p.angle;
		eyePitch = p.pitch;
		path[0] = (p.pos.xy, p.pos.z + p.player.viewheight);
		path[LAST] = (door.pos.xy + door.Dir(door.angle) * DOOR_CAM, door.pos.z + DOOR_CAM_Z);
		// ATRIUM (tools/build/build_atrium.py): out through the control room's glass front over the hall, then down inside the ring of
		// the curved east stair (CURVED: round (356, 884), inside radius 254) and under it and the galleries to the door,
		// round the north side of the column in front of it (COLUMNS: (844, 820), radius 20)
		path[1] = (90, 1130, path[0].z + 60);
		path[2] = (400, 900, 300);
		path[3] = (740, 915, 100);
		cam = Actor.Spawn("SurvSceneCamera", path[0]);
		cam.angle = eyeAngle;
		cam.pitch = eyePitch;
		p.player.camera = cam;
		level.setFrozen(true);
		let it = ThinkerIterator.Create("SurvVaultDoor");
		SurvVaultDoor d;
		while (d = SurvVaultDoor(it.Next())) Unfreeze(d, true);
		willard = SurvWillard(ThinkerIterator.Create("SurvWillard").Next());
		stand = Spot(STAND_SIDE);
		Vector2 into = door.pos.xy - door.Dir(door.angle) * door.args[1] - stand;		// the room's back wall, where the rift stands
		standAngle = atan2(into.y, into.x);
		walked = false;
		looked = 0;
		fadeAt = 0;
		on = true;
		tic = 0;
		return true;
	}

	// A point in front of the middle door, this far to the camera's left of its middle.
	Vector2 Spot(double side) { return door.pos.xy + door.Dir(door.angle) * STAND_AHEAD + door.Dir(door.angle - 90) * side; }

	// The door is open: Willard comes up to it and looks in. From the dais it would take him 15 seconds, so he starts just out
	// of the camera's view.
	void WillardWalk()
	{
		int t = tic - WalkAt();
		if (t < 0 || fadeAt) return;
		if (!willard)
		{
			fadeAt = tic;
			return;
		}
		if (t == 0)
		{
			willard.scripted = true;
			willard.bNoTimeFreeze = true;
			SurvAtriumScene.Put(willard, Spot(WALK_SIDE), door.angle + 90);
			willard.walking = false;
			willard.SetWalking(true);
		}
		if (!walked)
		{
			if (!SurvAtriumScene.WalkTo(willard, stand, willard.WALK_SPEED, WALK_TURN) && t < WALK_MAX) return;
			walked = true;
			willard.SetWalking(false);
		}
		willard.TurnTo(standAngle, WALK_TURN);
		if (++looked >= LOOK_TICS) fadeAt = tic;
	}

	// The scene is over: in front of the vault door is where he lives now.
	void SettleWillard()
	{
		if (!willard) return;
		if ((willard.pos.xy - stand).Length() > SurvAtriumScene.ARRIVE) SurvAtriumScene.Put(willard, stand, standAngle);
		willard.angle = standAngle;
		willard.bNoTimeFreeze = false;
		willard.scripted = false;
		willard.MoveHome();
		willard = null;
	}

	static void Unfreeze(SurvVaultDoor d, bool moves)
	{
		d.bNoTimeFreeze = moves;
		if (d.leaf) d.leaf.bNoTimeFreeze = moves;
	}

	// The flight: a smooth curve through PATH (Catmull-Rom), eased at both ends.
	Vector3 PathAt(double f)
	{
		double x = clamp(f, 0., 1.) * LAST;
		int i = min(int(x), LAST - 1);
		double t = x - i;
		Vector3 b = path[i], c = path[i + 1];
		Vector3 a = i > 0 ? path[i - 1] : b * 2 - c;
		Vector3 d = i < LAST - 1 ? path[i + 2] : c * 2 - b;
		return (b * 2 + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * (t * t) + (b * 3 - a - c * 3 + d) * (t * t * t)) * 0.5;
	}

	static double Ease(double f)
	{
		f = clamp(f, 0., 1.);
		return f * f * (3 - 2 * f);
	}

	void MoveCamera()
	{
		double f = Ease(double(tic - LEAVE_AT) / FLY_TICS);
		Vector3 at = PathAt(f);
		cam.SetOrigin(at, true);
		Vector3 to = (door.pos.xy, door.pos.z + SurvVaultDoor.MIDDLE_Z) - at;
		double w = Ease((f - TURN_FROM) / (TURN_TO - TURN_FROM));
		cam.A_SetAngle(eyeAngle + Actor.DeltaAngle(eyeAngle, atan2(to.y, to.x)) * w, SPF_INTERPOLATE);
		cam.A_SetPitch(eyePitch + (atan2(-to.z, max(1., to.xy.Length())) - eyePitch) * w, SPF_INTERPOLATE);
	}

	override void WorldTick()
	{
		if (fadeIn > 0) fadeIn--;
		if (!on) return;
		tic++;
		if (!user || !cam || !door) { Finish(); return; }
		if (tic >= LEAVE_AT && tic <= LEAVE_AT + FLY_TICS) MoveCamera();
		if (tic == LEAVE_AT + FLY_TICS + DENIED_TICS / 3) door.A_StartSound("surv/carddeny", CHAN_ITEM, attenuation: 0.6);
		if (tic == LEAVE_AT + FLY_TICS + DENIED_TICS)
		{
			door.A_StartSound("surv/cardok", CHAN_ITEM, attenuation: 0.6);
			OpenAll(user);
		}
		WillardWalk();
		if (fadeAt && tic >= fadeAt + FADE_OUT) Finish();
	}

	clearscope int WalkAt() const { return LEAVE_AT + FLY_TICS + DENIED_TICS + OPEN_TICS; }

	void Finish()
	{
		on = false;
		fadeIn = FADE_IN;
		if (!SurvObjectives.IsDone('vault_doors')) OpenAll(user);
		SettleWillard();
		level.setFrozen(false);
		let it = ThinkerIterator.Create("SurvVaultDoor");
		SurvVaultDoor d;
		while (d = SurvVaultDoor(it.Next())) Unfreeze(d, false);
		if (user)
		{
			user.player.camera = user;
			SurvSceneCamera.HoldPlayer(user, false);
		}
		if (cam) cam.Destroy();
		user = null;
	}

	override void RenderOverlay(RenderEvent e)
	{
		double a = 0;
		if (on) a = fadeAt ? (tic + e.FracTic - fadeAt) / FADE_OUT : 0;
		else if (fadeIn > 0) a = (fadeIn - e.FracTic) / FADE_IN;
		a = clamp(a, 0., 1.);
		if (a > 0) Screen.Dim(0, a * a * (3 - 2 * a), 0, 0, Screen.GetWidth(), Screen.GetHeight());
	}

	override bool InputProcess(InputEvent e)
	{
		return on && SurvIntro.EatsKey(e);
	}
}
