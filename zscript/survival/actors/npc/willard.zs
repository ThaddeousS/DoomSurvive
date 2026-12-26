// Willard, a senior scientist of the facility still alive in ATRIUM: unarmed and unhurt, in a clean lab coat (sprites:
// tools/make/make_willard.py, 8 rotations: SVWI A-F idle, G-N walk). He stands in front of the specimen tanks on the hall's
// dais, facing them, and now and then paces a few steps along them (PACE either side of his spot) and back, pausing at each
// end. A player who comes near (NEAR, in sight) has his attention: he stops and turns to them until they're NEAR_LOSE away.
// Once the vault doors are open (SurvVaultScene) his spot is in front of the middle one, facing the rift behind it.
// He doesn't fight; like every NPC nothing hurts or targets him.
class SurvWillard : SurvWalkingNPC
{
	const NEAR = 176;
	const NEAR_LOSE = 240;
	const TURN = 6;					// degrees a tic, standing
	const WALK_SPEED = 1.3;			// map units a tic: his steps over the walk's 32 tics (make_willard.py WALK_SPEED)
	const PACE = 72;				// how far he paces either side of his spot
	const WAIT_MIN = 210;			// tics he stands before pacing on (6-12 s)
	const WAIT_MAX = 420;
	const ARRIVE = 6;				// this close to where he paces to = there

	bool walking;
	bool attending;					// a player near: stands and faces them
	int waitLeft;
	Vector3 goal;					// where he paces to
	int lastSide;					// the side he went to last: the next time the other

	Default
	{
		Tag "Willard";
		SurvNPC.Dialogue "willard";
		Radius 16;
		Height 60;
		Scale 0.38;
		+NEVERTARGET
	}
	States
	{
	Spawn:
		SVWI ABCDEF 9;
		Loop;
	Walk:
		SVWI GHIJKLMN 4;
		Loop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();				// home = where the map put him, and his facing
		goal = home;
		lastSide = 1;
		waitLeft = random[Willard](WAIT_MIN, WAIT_MAX);
	}

	// Where he stands now is his spot from here on, facing as he does.
	void MoveHome()
	{
		home = goal = pos;
		homeAngle = angle;
		SetWalking(false);
		waitLeft = random[Willard](WAIT_MIN, WAIT_MAX);
		if (path) path.Reset();
	}

	void SetWalking(bool on)
	{
		if (on == walking) return;
		walking = on;
		if (on) SetStateLabel("Walk");
		else SetStateLabel("Spawn");
	}

	override void Tick()
	{
		Super.Tick();
		if (dead || isFrozen() || !path || scripted) return;
		let mo = NearestPlayer(attending ? NEAR_LOSE : NEAR);
		attending = mo != null;
		if (attending)
		{
			SetWalking(false);
			TurnTo(AngleTo(mo), TURN);
			return;
		}
		if (!walking)
		{
			TurnTo(homeAngle, TURN);
			if (--waitLeft > 0) return;
			// off to one end of his walk, or back to his spot from it
			if ((goal.xy - home.xy).Length() > 1) goal = home;
			else
			{
				lastSide = -lastSide;
				goal = home + (AngleToVector(homeAngle + 90 * lastSide, PACE), 0);
			}
			path.Reset();
			SetWalking(true);
		}
		Vector2 off = goal.xy - pos.xy;
		int step = off.Length() <= ARRIVE ? SurvNavPath.STEP_ARRIVED : path.Step(self, goal, WALK_SPEED, TURN);
		if (step == SurvNavPath.STEP_MOVING) return;
		if (step == SurvNavPath.STEP_ARRIVED && off.Length() > ARRIVE)		// the mesh stops short: the last bit straight
		{
			double dir = VectorAngle(off.x, off.y);
			TurnTo(dir, TURN);
			if (TryMove(pos.xy + AngleToVector(dir, min(WALK_SPEED, off.Length())), 0)) return;
		}
		SetWalking(false);			// there (or blocked on the way): from an end the next walk is back to his spot
		waitLeft = random[Willard](WAIT_MIN, WAIT_MAX);
	}
}
