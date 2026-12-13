// The first-steps hint: a fresh standalone game (CANYON's first load, not a save) shows a
// yellow 3D arrow (model SVHA) bouncing over the wrench lying in front of the player
// with "PICK UP" (sprite SVHT B) above it. Once the wrench is picked up, the arrow moves
// to the military supply box nearest the player's start, now with "SEARCH" (SVHT A).
// Once that's searched (or broken open), to the trash can on the left of the facility's
// front door (seen from outside), "BREAK" (SVHT C). Both go once it's broken. A target
// already done (box searched, can broken) is skipped; nothing left to do = no arrow. SurvEvents.WorldLoaded spawns it;
// in dev runs only with surv_forcehint 1.

class SurvSearchHint : Actor
{
	const ABOVE = 10;		// gap between the target's top and the arrow's tip
	const BOX_CLEAR = 128;		// a box's arrow tip at least this far over the floor: CANYON's boxes sit under truck canvas (drawn 115 high)
	const BOUNCE = 6;		// bounce height
	const BOUNCE_SPEED = 6;		// degrees of the bounce per tic (60 tics a bounce)
	const SPIN = 2;			// degrees a tic
	const ARROW_H = 50;		// the model's drawn height (42 units x the 1.2 stretch)
	const LABEL_GAP = 4;
	const FIND_TICS = 2;		// the trucks spawn their boxes after the map loads: wait this long before looking

	enum EStage
	{
		STAGE_FIND,		// picking the targets
		STAGE_WRENCH,		// over the wrench: PICK UP
		STAGE_BOX,		// over the supply box: SEARCH
		STAGE_CAN		// over the trash can by the front door: BREAK
	}

	const DOOR_REACH = 256;		// the trash cans by the front door are within this of it

	int stage;
	Vector2 home;			// the player's start: the box nearest it is the one
	Actor target_;			// what the arrow points at now
	Actor wrench, can;		// the three targets, in order
	SurvContainer box;
	SurvSearchHintLabel label;

	Default
	{
		+NOINTERACTION
		+NOGRAVITY
		+NOBLOCKMAP
		+DONTSPLASH
		+NOTONAUTOMAP
		Radius 8;
		Height 50;
	}

	States
	{
	Spawn:
		SVHA A -1;
		Stop;
	}

	static void Show(Vector3 from)
	{
		Actor.Spawn("SurvSearchHint", from);
	}

	// The wrench lying nearest (not picked up).
	Actor NearestWrench()
	{
		Actor best;
		double bestDist = 0;
		let it = ThinkerIterator.Create("SurvWrench");
		Inventory w;
		while ((w = Inventory(it.Next())) != null)
		{
			if (w.owner) continue;
			double d = Distance2D(w);
			if (!best || d < bestDist) { best = w; bestDist = d; }
		}
		return best;
	}

	// The supply box nearest the player's start (where the hint was spawned).
	SurvContainer NearestBox()
	{
		SurvContainer best;
		double bestDist = 0;
		let it = ThinkerIterator.Create("SurvMilitarySupplyBox");
		SurvContainer c;
		while ((c = SurvContainer(it.Next())) != null)
		{
			double d = (c.pos.xy - home).Length();
			if (!best || d < bestDist) { best = c; bestDist = d; }
		}
		return best;
	}

	// The trash can on the left of the front door (SurvBlastDoor) as seen walking up to it.
	Actor DoorTrashCan()
	{
		let door = Actor(ThinkerIterator.Create("SurvBlastDoor").Next());
		if (!door) return null;
		double facing = door.angle + 180;			// walking up to the door
		Vector2 left = (cos(facing + 90), sin(facing + 90));
		Actor best;
		double bestSide = 0;
		let it = ThinkerIterator.Create("SurvTrashCan");
		Actor c;
		while ((c = Actor(it.Next())) != null)
		{
			if (door.Distance2D(c) > DOOR_REACH) continue;
			double side = (c.pos.xy - door.pos.xy) dot left;
			if (!best || side > bestSide) { best = c; bestSide = side; }
		}
		return best;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		bInvisible = true;	// until it has found what to point at
		home = pos.xy;
	}

	// Done with: the wrench picked up, the box searched / broken, the can broken (or gone).
	bool Done(int s, Actor t)
	{
		if (!t) return true;
		if (s == STAGE_WRENCH) return Inventory(t).owner != null;
		if (s == STAGE_BOX) return SurvContainer(t).rolled || t.health <= 0;
		return t.health <= 0;
	}

	// Goes to the first stage from `s` on that still has something to do (a stage whose
	// target is already done is skipped); past the last one the hint is gone.
	void Advance(int s)
	{
		for (; s <= STAGE_CAN; s++)
		{
			Actor t = s == STAGE_WRENCH ? wrench : s == STAGE_BOX ? Actor(box) : can;
			if (!Done(s, t)) { target_ = t; Point(s); return; }
		}
		Remove();
	}

	override void Tick()
	{
		if (stage == STAGE_FIND)
		{
			if (GetAge() < FIND_TICS) return;	// the trucks spawn their boxes on their first tic
			// the three targets, picked once: one already done later on is skipped, never
			// swapped for another box / can
			wrench = NearestWrench();
			box = NearestBox();
			can = DoorTrashCan();
			Advance(STAGE_WRENCH);
			return;
		}
		if (Done(stage, target_)) { Advance(stage + 1); return; }
		angle += SPIN;
		Place(true);
	}

	// Moves the arrow (and its label) to the target for a new stage.
	void Point(int newStage)
	{
		stage = newStage;
		bInvisible = false;
		if (!label) label = SurvSearchHintLabel(Spawn("SurvSearchHintLabel", pos));
		if (label)
		{
			if (stage == STAGE_BOX) label.SetStateLabel("Search");
			else if (stage == STAGE_CAN) label.SetStateLabel("BreakIt");
			else label.SetStateLabel("PickUp");
		}
		Place(false);
	}

	void Place(bool moving)
	{
		double bob = BOUNCE * abs(sin(GetAge() * BOUNCE_SPEED));	// up and back down onto the bottom
		double tip = target_.pos.z + target_.height * 1.2 + ABOVE;
		if (stage == STAGE_BOX) tip = max(tip, target_.floorz + BOX_CLEAR);
		Vector3 at = (target_.pos.xy, tip + bob);
		SetOrigin(at, moving);
		if (label) label.SetOrigin(at + (0, 0, ARROW_H + LABEL_GAP), moving);
	}

	void Remove()
	{
		if (label) label.Destroy();
		Destroy();
	}
}

// The word over the arrow (frame A "SEARCH", B "PICK UP", C "BREAK"): a camera-facing sprite, always lit.
class SurvSearchHintLabel : Actor
{
	Default
	{
		+NOINTERACTION
		+NOGRAVITY
		+NOBLOCKMAP
		+DONTSPLASH
		+NOTONAUTOMAP
		+FORCEXYBILLBOARD
		Scale 0.75;
		Radius 8;
		Height 12;
	}

	States
	{
	Spawn:
	Search:
		SVHT A -1 Bright;
		Stop;
	PickUp:
		SVHT B -1 Bright;
		Stop;
	BreakIt:
		SVHT C -1 Bright;
		Stop;
	}
}
