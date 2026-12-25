// ATRIUM's arrival cutscene: the first time the player comes up OFFICE's stairwell (through the key reader's door) into
// ATRIUM. As the level loads the player is held (frozen, unharmed, no HUD or keys) a little in front of the stairwell door,
// the view a scene camera at their eyes. Jane comes through the door behind them (the creak), walks past into the hall in
// front of them, stops and looks about. Fade to black; she stands beside Willard on the dais, the two facing each other.
// The working elevator's doors slide open with the marine from BASEMENT01's power room in the car, the camera pans over
// in front of the elevator and he steps out. Fade to black; the three stand together in a circle by the dais, turning to
// whoever is speaking, as if talking. Fade to black, and the player has control again where they were held.
// From then on Jane and the marine live in ATRIUM: their homes are where the circle left them, and the ones in OFFICE and
// BASEMENT01 are taken away whenever those maps load (SurvNPCMemo.moved). Their conversation state comes with them
// (SurvNPCMemo, saved when OFFICE / BASEMENT01 is left), and each has a new conversation here (TalkAnew: jane_atrium, marine_atrium).
//
// Meanwhile SurvMarineScene.Playing() / Stopped() are true (they ask Playing() here): no HUD, keys eaten, messages held,
// hunger, thirst, the clock and the waves stand still. The level is frozen (Freeze): monsters, portals, missiles; only the
// scene's people, the elevator door and the camera move (bNoTimeFreeze). Dev runs that start on ATRIUM: +surv_forceatrium 1.

class SurvAtriumScene : EventHandler
{
	enum EPhase { PH_NONE, PH_ENTER, PH_LOOK, PH_CUT1, PH_MEET, PH_ELEVATOR, PH_STEP, PH_CUT2, PH_TALK, PH_CUT3 }

	const PLAYER_AT = 72;			// the player is held this far in front of the stairwell door ...
	const PLAYER_SIDE = -28;		// ... and this far to its left (negative: right): the south side of the hallway it opens on
								// (y 128-240 in front of it, the raised planter south of it, the west rooms' front north)
	const JANE_AT = 24;				// Jane comes in here, behind them ...
	const JANE_SIDE = 16;			// ... in the door's left half
	const JANE_WALK = 345;			// she walks straight down the hallway to its end in front of the door (the side rooms end at
								// x -960, build_atrium SIDE; the door is at -1295), where the hall opens out ...
	const JANE_WALK_SIDE = 38;		// ... on its north side, clear of the player
	const COME_IN = 20;				// tics from the creak to her first step
	const WALK_MAX = 300;			// longer than JANE_WALK takes at her walking speed
	const LOOK_TURN = 4;			// degrees a tic, looking about
	const LOOK_LEFT = 40;			// tics of the look about: to her left ...
	const LOOK_RIGHT = 90;			// ... to her right ...
	const LOOK_END = 125;			// ... back ahead, and the fade
	const LOOK_WIDE = 65;			// how far she turns each way
	const BESIDE = 40;				// she stands this far to Willard's right
	const ARRIVE = 3;
	const MEET_TICS = 70;			// the two stand together, then the pan to the elevator
	const FLY_TICS = 80;			// the camera's pan to the elevator
	const DOOR_AT = 40;				// the doors open this far into it
	const STEP_AFTER = 105;			// the marine starts out this long after it began
	const CAR_DEPTH = 33;			// the car's middle behind its door
	const STEP_OUT = 56;			// he stops this far in front of the door
	const STEP_SPEED = 1.5;
	const STEP_MAX = 120;
	const HOLD_AFTER = 30;			// he stands there a moment
	const CIRCLE_R = 34;			// the three stand round a point this far west of Willard, 120 degrees apart
	const TALK_TICS = 280;			// the conversation, then the last fade
	const TALK_TURN = 70;			// tics each one speaks
	const TALK_RATE = 4;			// degrees a tic, turning to the speaker
	const FADE_OUT = 20;
	const FADE_IN = 20;

	const EYE_FOLLOW = 0.08;		// the camera at the player's eyes turns this share toward Jane a tic
	const EYE_LIMIT = 55;			// at most this far from the player's facing
	const SHOT_DIR = 200;			// the shots of the people by the dais: from this direction (west-south-west) ...
	const SHOT_DIST = 130;			// ... this far out ...
	const SHOT_Z = 60;				// ... this high
	const LOOK_Z = 40;				// what the camera looks at, over their floors
	const ELEV_CAM = 150;			// in front of the elevator: this far out from the door ...
	const ELEV_Z = 52;				// ... this high
	const ELEV_LOOK_Z = 44;

	int phase;
	int pt;					// tics in this phase
	int fadeIn;				// tics left of the fade-in after it ended
	SurvJane jane;
	SurvMarine marine;
	SurvWillard willard;
	SurvElevatorDoor door;
	SurvTravelDoor stair;
	Actor cam;
	Vector2 walkGoal;		// her walk in
	double lookBase;
	Vector3 flyFrom;
	double flyAngle, flyPitch;
	Vector2 stepTo;
	double camAngle;		// at the player's eyes: the turn toward Jane
	bool stopped;			// the marine has stepped out
	int holdTics;
	Vector2 circle;			// the middle of the three

	static clearscope SurvAtriumScene Get()
	{
		return SurvAtriumScene(EventHandler.Find("SurvAtriumScene"));
	}

	static clearscope bool Playing()
	{
		let h = Get();
		return h && h.phase != PH_NONE;
	}

	override void WorldLoaded(WorldEvent e)
	{
		phase = PH_NONE;
		let memo = SurvNPCMemo.Find('jane');
		if (memo && memo.moved)
		{
			if (level.MapName != "ATRIUM") RemoveMoved();
			else TalkAnew();				// (a save from before they had conversations of their own here)
		}
		if (e.IsSaveGame || e.IsReopen || level.MapName != "ATRIUM") return;
		if (!surv_forceatrium && !FromOffice()) return;
		if (memo && memo.moved) return;
		willard = SurvWillard(ThinkerIterator.Create("SurvWillard").Next());
		door = SurvElevatorDoor.Working();
		stair = SurvTravelDoor(ThinkerIterator.Create("SurvTravelDoor").Next());
		if (!willard || !door || !stair || door.IsOpen()) return;
		// playing it means the player came through the key reader's door, which needs the power: a forced dev run gets it too
		if (surv_forceatrium && !SurvFacilityPower.DoorsPowered()) SurvFacilityPower.GetOrCreate().repaired = SurvFacilityPower.NEEDED;
		phase = PH_ENTER;
		pt = -1;
	}

	// Jane and the marine have moved to ATRIUM: the ones still standing in their old maps go.
	static void RemoveMoved()
	{
		Array<Actor> gone;
		let it = ThinkerIterator.Create("SurvArmedNPC");
		Actor a;
		while (a = Actor(it.Next())) if (a is "SurvJane" || a is "SurvMarine") gone.Push(a);
		for (int i = 0; i < gone.Size(); i++) gone[i].Destroy();
	}

	// Leaving a map: Jane's and the marine's conversation state is kept, for the ones the scene brings.
	override void WorldUnloaded(WorldEvent e)
	{
		let memo = SurvNPCMemo.Find('jane');
		if (memo && memo.moved) return;
		let it = ThinkerIterator.Create("SurvArmedNPC");
		SurvNPC n;
		while (n = SurvNPC(it.Next())) if (n is "SurvJane" || n is "SurvMarine") SurvNPCMemo.Remember(n);
	}

	static bool FromOffice()
	{
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			let p = SurvivorPlayer(playeringame[i] ? players[i].mo : null);
			if (p && p.cameFrom == "OFFICE") return true;
		}
		return false;
	}

	override void WorldTick()
	{
		if (fadeIn > 0) fadeIn--;
		if (phase == PH_NONE) return;
		pt++;
		if (pt == 0 && phase == PH_ENTER) { Begin(); return; }
		if (!jane || !marine || !willard || !cam) { Finish(); return; }
		switch (phase)
		{
		case PH_ENTER:		Enter(); break;
		case PH_LOOK:		LookAbout(); break;
		case PH_CUT1:		if (pt >= FADE_OUT) { ToWillard(); Go(PH_MEET); } break;
		case PH_MEET:		Meet(); break;
		case PH_ELEVATOR:	Elevator(); break;
		case PH_STEP:		StepOut(); break;
		case PH_CUT2:		if (pt >= FADE_OUT) { ToCircle(); Go(PH_TALK); } break;
		case PH_TALK:		Talk(); break;
		case PH_CUT3:		if (pt >= FADE_OUT) Finish(); break;
		}
	}

	void Go(int p)
	{
		phase = p;
		pt = 0;
	}

	static Vector3 OnFloor(Vector2 at) { return (at, level.PointInSector(at).floorplane.ZatPoint(at)); }

	void Begin()
	{
		double a = stair.angle;
		Vector2 fwd = Actor.AngleToVector(a), left = Actor.AngleToVector(a + 90);
		Vector2 held = stair.pos.xy + fwd * PLAYER_AT + left * PLAYER_SIDE;
		Vector3 eye;
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i] || !players[i].mo) continue;
			let mo = players[i].mo;
			mo.SetOrigin(OnFloor(held), false);
			mo.ClearInterpolation();
			mo.vel = (0, 0, 0);
			players[i].vel = (0, 0);
			mo.A_SetAngle(a);
			mo.A_SetPitch(0);
			players[i].cheats |= CF_TOTALLYFROZEN;
			mo.bNoDamage = true;
			mo.bInvisible = true;		// the camera starts at their eyes: it would be inside their own body
			let p = SurvivorPlayer(mo);
			if (p) p.HideWeapon();
			eye = (mo.pos.xy, mo.pos.z + players[i].viewheight);
		}
		cam = Actor.Spawn("SurvSceneCamera", eye);
		cam.angle = a;
		camAngle = 0;
		for (int i = 0; i < MAXPLAYERS; i++) if (playeringame[i]) players[i].camera = cam;

		// Jane, coming through the stairwell door behind the player; not solid until she's past them
		jane = SurvJane(Actor.Spawn("SurvJane", OnFloor(stair.pos.xy + fwd * JANE_AT + left * JANE_SIDE)));
		if (jane)
		{
			jane.angle = a;
			jane.scripted = true;
			jane.bSolid = false;
			jane.SetStateLabel("Spawn");
			SurvNPCMemo.Restore(jane);
		}
		walkGoal = stair.pos.xy + fwd * JANE_WALK + left * JANE_WALK_SIDE;
		stair.A_StartSound("surv/creak", CHAN_BODY, volume: 0.6, pitch: 0.88);

		// the marine, waiting in the shut car
		Vector2 car = door.pos.xy - Actor.AngleToVector(door.angle, CAR_DEPTH);
		marine = SurvMarine(Actor.Spawn("SurvMarine", OnFloor(car)));
		if (marine)
		{
			marine.angle = door.angle;
			marine.scripted = true;
			marine.SetStateLabel("Spawn");
			SurvNPCMemo.Restore(marine);
		}
		stepTo = door.pos.xy + Actor.AngleToVector(door.angle, STEP_OUT);

		willard.scripted = true;
		willard.SetStateLabel("Spawn");
		Freeze(true, jane, willard, marine, door);
		circle = willard.pos.xy + Actor.AngleToVector(willard.angle - 90, CIRCLE_R);
		pt = 0;
	}

	// One step of a walk straight to a point; true once there.
	static bool WalkTo(Actor mo, Vector2 to, double speed, double turn)
	{
		Vector2 off = to - mo.pos.xy;
		double d = off.Length();
		if (d <= ARRIVE) return true;
		double dir = atan2(off.y, off.x);
		mo.A_SetAngle(mo.angle + clamp(Actor.DeltaAngle(mo.angle, dir), -turn, turn), SPF_INTERPOLATE);
		Vector2 next = mo.pos.xy + Actor.AngleToVector(dir, min(speed, d));
		if (!mo.TryMove(next, 0)) mo.SetOrigin(OnFloor(next), true);
		return false;
	}

	static void Put(Actor mo, Vector2 at, double facing)
	{
		mo.SetOrigin(OnFloor(at), false);
		mo.ClearInterpolation();
		mo.vel = (0, 0, 0);
		mo.angle = facing;
	}

	void Enter()
	{
		EyeCamera();
		if (pt < COME_IN) return;
		if (pt == COME_IN) jane.SetStateLabel("Walk");
		if (WalkTo(jane, walkGoal, jane.walkSpeed, 6) || pt > COME_IN + WALK_MAX)
		{
			jane.bSolid = true;
			jane.SetStateLabel("Spawn");
			lookBase = jane.angle;
			Go(PH_LOOK);
		}
	}

	void LookAbout()
	{
		EyeCamera();
		double to = pt < LOOK_LEFT ? lookBase + LOOK_WIDE : pt < LOOK_RIGHT ? lookBase - LOOK_WIDE : lookBase;
		jane.TurnTo(to, LOOK_TURN);
		if (pt >= LOOK_END) Go(PH_CUT1);
	}

	// In the dark: Jane beside Willard, the two facing each other; the camera on them.
	void ToWillard()
	{
		Vector2 at = willard.pos.xy + Actor.AngleToVector(willard.angle - 90, BESIDE);
		Put(jane, at, atan2(willard.pos.y - at.y, willard.pos.x - at.x));
		willard.angle = jane.angle + 180;
		ShotOf((jane.pos.xy + willard.pos.xy) / 2, willard.pos.z, true);
	}

	// The camera SHOT_DIST out from a point toward SHOT_DIR, looking at it; cut there, or eased toward it.
	void ShotOf(Vector2 mid, double floorZ, bool cut)
	{
		Vector3 at = (mid + Actor.AngleToVector(SHOT_DIR, SHOT_DIST), floorZ + SHOT_Z);
		if (!cut) at = cam.pos + (at - cam.pos) * 0.05;
		cam.SetOrigin(at, !cut);
		if (cut) cam.ClearInterpolation();
		Vector3 d = (mid, floorZ + LOOK_Z) - at;
		cam.A_SetAngle(atan2(d.y, d.x), cut ? 0 : SPF_INTERPOLATE);
		cam.A_SetPitch(atan2(-d.z, max(1., d.xy.Length())), cut ? 0 : SPF_INTERPOLATE);
	}

	void Meet()
	{
		if (pt < MEET_TICS) return;
		flyFrom = cam.pos;
		flyAngle = cam.angle;
		flyPitch = cam.pitch;
		Go(PH_ELEVATOR);
	}

	// The pan over to the elevator; its doors open and the marine starts out.
	void Elevator()
	{
		double f = min(1., double(pt) / FLY_TICS);
		f = f * f * (3 - 2 * f);
		Vector3 there = OnFloor(door.pos.xy + Actor.AngleToVector(door.angle, ELEV_CAM));
		there.z += ELEV_Z;
		double a1 = door.angle + 180;
		double p1 = atan2(ELEV_Z - ELEV_LOOK_Z, ELEV_CAM - CAR_DEPTH);
		cam.SetOrigin(flyFrom + (there - flyFrom) * f, true);
		cam.A_SetAngle(flyAngle + Actor.DeltaAngle(flyAngle, a1) * f, SPF_INTERPOLATE);
		cam.A_SetPitch(flyPitch + (p1 - flyPitch) * f, SPF_INTERPOLATE);
		if (pt == DOOR_AT) door.SlideOpen();
		if (pt < STEP_AFTER) return;
		marine.SetStateLabel("Walk");
		Go(PH_STEP);
	}

	void StepOut()
	{
		if (pt <= STEP_MAX && !WalkTo(marine, stepTo, STEP_SPEED, 6)) return;
		if (!stopped)
		{
			stopped = true;
			marine.SetStateLabel("Spawn");
		}
		marine.TurnTo(door.angle, 6);
		if (++holdTics >= HOLD_AFTER) Go(PH_CUT2);
	}

	// In the dark: the three in a circle by the dais, each facing its middle; the camera on them.
	void ToCircle()
	{
		double w = atan2(willard.pos.y - circle.y, willard.pos.x - circle.x);
		Vector2 ja = circle + Actor.AngleToVector(w + 120, CIRCLE_R);
		Vector2 ma = circle + Actor.AngleToVector(w - 120, CIRCLE_R);
		Put(jane, ja, w + 120 + 180);
		Put(marine, ma, w - 120 + 180);
		willard.angle = w + 180;
		ShotOf(circle, willard.pos.z, true);
	}

	// They take turns speaking: the others turn to the one who speaks, who looks from one to the other; Jane rests her
	// hand on her hip while she speaks.
	void Talk()
	{
		static const int ORDER[] = { 0, 1, 2, 0 };
		SurvNPC who[3];
		who[0] = willard;
		who[1] = jane;
		who[2] = marine;
		int turn = min(pt / TALK_TURN, ORDER.Size() - 1);
		int speaker = ORDER[turn];
		for (int i = 0; i < 3; i++)
		{
			if (i == speaker)
			{
				int to = (i + 1 + (pt % TALK_TURN < TALK_TURN / 2 ? 0 : 1)) % 3;
				who[i].TurnTo(who[i].AngleTo(who[to]), TALK_RATE);
			}
			else who[i].TurnTo(who[i].AngleTo(who[speaker]), TALK_RATE);
		}
		if (pt % TALK_TURN == 0)
		{
			if (speaker == 1) jane.SetStateLabel("Pose");
			else if (turn > 0 && ORDER[turn - 1] == 1) jane.SetStateLabel("PoseDown");
		}
		if (pt >= TALK_TICS) Go(PH_CUT3);
	}

	// At the player's eyes, turning a little after Jane once she's in front.
	void EyeCamera()
	{
		let mo = players[consoleplayer].mo;
		if (!mo) return;
		double want = 0;
		if (jane)
		{
			double d = Actor.DeltaAngle(mo.angle, mo.AngleTo(jane));
			if (abs(d) < 110) want = clamp(d, -EYE_LIMIT, EYE_LIMIT);
		}
		camAngle += (want - camAngle) * EYE_FOLLOW;
		cam.SetOrigin((mo.pos.xy, mo.pos.z + mo.player.viewheight), true);
		cam.A_SetAngle(mo.angle + camAngle, SPF_INTERPOLATE);
		cam.A_SetPitch(0, SPF_INTERPOLATE);
	}

	// The level stands still (level.setFrozen: monsters, their portals and missiles); what the scene moves goes on.
	void Freeze(bool on, Actor a = null, Actor b = null, Actor c = null, Actor d = null)
	{
		level.setFrozen(on);
		if (cam) cam.bNoTimeFreeze = true;
		if (a) a.bNoTimeFreeze = on;
		if (b) b.bNoTimeFreeze = on;
		if (c) c.bNoTimeFreeze = on;
		if (d) d.bNoTimeFreeze = on;
	}

	void Finish()
	{
		phase = PH_NONE;
		Freeze(false, jane, willard, marine, door);
		fadeIn = FADE_IN;
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i]) continue;
			players[i].camera = players[i].mo;
			players[i].cheats &= ~CF_TOTALLYFROZEN;
			if (players[i].mo)
			{
				players[i].mo.bNoDamage = false;
				players[i].mo.bInvisible = false;
			}
		}
		if (cam) cam.Destroy();
		// they live here now: home is where they stand
		if (jane) Settle(jane);
		if (marine) Settle(marine);
		if (willard) willard.scripted = false;
		SurvNPCMemo.Get('jane').moved = true;
		TalkAnew();
	}

	// Jane and the marine have a conversation of their own in ATRIUM (dialogue.txt), begun afresh. The replies picked before
	// stay picked (askedReplies, by their words), so what they already told isn't offered again.
	static void TalkAnew()
	{
		let it = ThinkerIterator.Create("SurvArmedNPC");
		SurvNPC n;
		while (n = SurvNPC(it.Next()))
		{
			Name talk = n is "SurvJane" ? 'jane_atrium' : n is "SurvMarine" ? 'marine_atrium' : 'None';
			if (talk == 'None' || n.dialogue == talk) continue;
			n.dialogue = talk;
			n.openNode = 'None';
			n.timesTalked = 0;
			n.reached.Clear();
			n.seenNodes.Clear();
		}
	}

	static void Settle(SurvArmedNPC n)
	{
		n.bSolid = true;
		n.scripted = false;
		n.home = n.pos;
		n.homeAngle = n.angle;
		if (n.path) n.path.Reset();
		n.mode = SurvArmedNPC.MODE_HOME;
		n.doing = -1;
		n.Begin(SurvArmedNPC.DO_POSE);
	}

	override void RenderOverlay(RenderEvent e)
	{
		double t = pt + e.FracTic, a = 0;
		if (phase == PH_CUT1 || phase == PH_CUT2 || phase == PH_CUT3) a = t / FADE_OUT;
		else if (phase == PH_MEET || phase == PH_TALK) a = 1 - t / FADE_IN;
		else if (phase == PH_NONE && fadeIn > 0) a = (fadeIn - e.FracTic) / FADE_IN;
		a = clamp(a, 0., 1.);
		if (a > 0) Screen.Dim(0, a * a * (3 - 2 * a), 0, 0, Screen.GetWidth(), Screen.GetHeight());
	}

	override bool InputProcess(InputEvent e)
	{
		return phase != PH_NONE && SurvIntro.EatsKey(e);
	}
}

// An NPC's conversation state kept outside its map (STAT_STATIC: saved, kept through the hub), by its dialogue id: for one
// that moves to another map (SurvAtriumScene: Jane and the marine), so it remembers what was said and given.
// `moved` (on Jane's): the scene has played and they live in ATRIUM; the elevator goes to floor 3 from then on
// (SurvElevatorButtons.ShaftClear).
class SurvNPCMemo : Thinker
{
	Name key;
	bool moved;				// Jane's: the arrival scene has played. A group talk's (SurvGroupTalk, by its id): it has been heard to the end
	int timesTalked;
	Array<Name> reached;
	Array<String> askedReplies;
	Array<Name> seenNodes;

	static clearscope SurvNPCMemo Find(Name key)
	{
		let it = ThinkerIterator.Create("SurvNPCMemo", STAT_STATIC);
		SurvNPCMemo m;
		while (m = SurvNPCMemo(it.Next())) if (m.key == key) return m;
		return null;
	}

	static SurvNPCMemo Get(Name key)
	{
		let m = Find(key);
		if (m) return m;
		m = new("SurvNPCMemo");
		m.ChangeStatNum(STAT_STATIC);
		m.key = key;
		return m;
	}

	static void Remember(SurvNPC n)
	{
		let m = Get(n.dialogue);
		m.timesTalked = n.timesTalked;
		m.reached.Copy(n.reached);
		m.askedReplies.Copy(n.askedReplies);
		m.seenNodes.Copy(n.seenNodes);
	}

	static void Restore(SurvNPC n)
	{
		let m = Find(n.dialogue);
		if (!m) return;
		n.timesTalked = m.timesTalked;
		n.reached.Copy(m.reached);
		n.askedReplies.Copy(m.askedReplies);
		n.seenNodes.Copy(m.seenNodes);
	}
}
