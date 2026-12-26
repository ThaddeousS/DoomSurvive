// Hints: a yellow 3D arrow bouncing over something the player should use, a word above it.
// SurvSearchHint = the first steps in CANYON, SurvTableHint = the crafting table by LOBBY's emergency brake.

// The arrow and its label over target_. A subclass has a Spawn state with the model (SVHA A), picks the target
// and decides when to go on (its Tick calls Animate).
class SurvHintArrow : Actor abstract
{
	const ABOVE = 10;		// gap between the target's top and the arrow's tip
	const BOUNCE = 6;		// bounce height
	const BOUNCE_SPEED = 6;		// degrees of the bounce per tic (60 tics a bounce)
	const SPIN = 2;			// degrees a tic
	const ARROW_H = 50;		// the model's drawn height (42 units x the 1.2 stretch)
	const LABEL_GAP = 4;
	const LABEL_H = 17;		// the word's drawn height
	const LABEL_SCALE = 0.75;

	Actor target_;			// what the arrow points at now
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

	// Shows this word (a SurvSearchHintLabel state) over the target.
	void ShowLabel(StateLabel word)
	{
		bInvisible = false;
		if (!label) label = SurvSearchHintLabel(Spawn("SurvSearchHintLabel", pos));
		if (label) label.SetStateLabel(word);
		Place(false);
	}

	// The arrow tip's height at the bottom of its bounce.
	virtual double TipZ() const { return target_.pos.z + target_.height * 1.2 + ABOVE; }

	// Its size: a subclass standing under a low ceiling makes it smaller.
	virtual double Size() const { return 1; }

	void Animate()
	{
		angle += SPIN;
		Place(true);
	}

	void Place(bool moving)
	{
		double k = Size();
		double bob = k * BOUNCE * abs(sin(GetAge() * BOUNCE_SPEED));	// up and back down onto the bottom
		Vector3 at = (target_.pos.xy, TipZ() + bob);
		scale = (k, k);
		SetOrigin(at, moving);
		if (!label) return;
		label.scale = (k, k) * LABEL_SCALE;
		label.SetOrigin(at + (0, 0, (ARROW_H + LABEL_GAP) * k), moving);
	}

	void Remove()
	{
		if (label) label.Destroy();
		Destroy();
	}
}

// Over the crafting table nearest the elevators' emergency brake (SurvGenerator): "CRAFT" from the first time the player
// uses the brake until they use the table, and "BREAK" from the brake's repair until the table is broken (into its kit).
class SurvTableHint : SurvHintArrow
{
	SurvCraftingTable table;
	int usesBefore;			// the table's uses when the hint came up
	bool breaking;

	States
	{
	Spawn:
		SVHA A -1;
		Stop;
	}

	// The crafting table nearest to an actor, or null.
	static SurvCraftingTable Nearest(Actor from)
	{
		SurvCraftingTable best;
		let it = ThinkerIterator.Create("SurvCraftingTable");
		SurvCraftingTable t;
		while ((t = SurvCraftingTable(it.Next())) != null)
		{
			if (t.GetClass() != "SurvCraftingTable" || t.health <= 0) continue;	// not a cooking table
			if (!best || from.Distance2D(t) < from.Distance2D(best)) best = t;
		}
		return best;
	}

	// Puts the hint over the table, in place of the one there. No table (or a broken one): no hint.
	static void Show(SurvCraftingTable over, bool toBreak)
	{
		let old = SurvTableHint(ThinkerIterator.Create("SurvTableHint").Next());
		if (old) old.Remove();
		if (!over || over.health <= 0) return;
		let h = SurvTableHint(Spawn("SurvTableHint", over.pos));
		h.table = over;
		h.target_ = over;
		h.usesBefore = over.timesUsed;
		h.breaking = toBreak;
		if (toBreak) h.ShowLabel("BreakIt");
		else h.ShowLabel("Craft");
	}

	// Arrow and word fit under the room's ceiling.
	override double Size() const
	{
		return clamp((target_.ceilingz - TipZ()) / (BOUNCE + ARROW_H + LABEL_GAP + LABEL_H), 0.4, 1.);
	}

	override void Tick()
	{
		if (!table || table.health <= 0 || (!breaking && table.timesUsed > usesBefore)) Remove();
		else Animate();
	}
}

// The first-steps hint: a fresh standalone game (CANYON's first load, not a save) shows a
// yellow 3D arrow (model SVHA) bouncing over the wrench lying in front of the player
// with "PICK UP" (sprite SVHT B) above it. Once the wrench is picked up, the arrow moves
// to the military supply box nearest the player's start, now with "SEARCH" (SVHT A).
// Once that's searched (or broken open), to the trash can on the left of the facility's
// front door (seen from outside), "BREAK" (SVHT C). Both go once it's broken. A target
// already done (box searched, can broken) is skipped; nothing left to do = no arrow. SurvEvents.WorldLoaded spawns it;
// in dev runs only with surv_forcehint 1.

class SurvSearchHint : SurvHintArrow
{
	const BOX_CLEAR = 128;		// a box's arrow tip at least this far over the floor: CANYON's boxes sit under truck canvas (drawn 115 high)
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
	Actor wrench, can;		// the three targets, in order
	SurvContainer box;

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
		Animate();
	}

	// Moves the arrow (and its label) to the target for a new stage.
	void Point(int newStage)
	{
		stage = newStage;
		if (stage == STAGE_BOX) ShowLabel("Search");
		else if (stage == STAGE_CAN) ShowLabel("BreakIt");
		else ShowLabel("PickUp");
	}

	override double TipZ() const
	{
		double tip = Super.TipZ();
		return stage == STAGE_BOX ? max(tip, target_.floorz + BOX_CLEAR) : tip;
	}
}

// The word over the arrow (frame A "SEARCH", B "PICK UP", C "BREAK", D "CRAFT"): a camera-facing sprite, always lit.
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
	Craft:
		SVHT D -1 Bright;
		Stop;
	}
}
