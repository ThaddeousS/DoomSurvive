// Reception / lobby furniture (MAP02). All voxel props (models from
// tools/make_voxels.py, reception_props()). Variants are picked with the map
// thing's first argument (arg0); each variant is its own state so GLDEFS lights
// can attach to it.

class SurvProp : Actor
{
	Default
	{
		+SOLID
		+DONTTHRUST
		+NOBLOOD
		+NOTAUTOAIMED
		Mass 100000;
	}

	// State to show for arg0 (null = keep Spawn).
	virtual State VariantState(int v) { return null; }

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		let st = VariantState(args[0]);
		if (st) SetState(st);
	}
}

// One 32-unit segment of the front desk; segments side by side make the counter.
// arg0: 0 middle, 1 left end, 2 right end (seen from the front), 3 with a monitor.
class SurvReceptionCounter : SurvProp
{
	Default
	{
		Tag "Reception Desk";
		Radius 15;
		Height 44;
	}
	States
	{
	Spawn:
		SVRC A -1;
		Stop;
	LeftEnd:
		SVRC B -1;
		Stop;
	RightEnd:
		SVRC C -1;
		Stop;
	Monitor:
		SVRC D -1;		// GLDEFS: screen glow
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("LeftEnd");
		if (v == 2) return ResolveState("RightEnd");
		if (v == 3) return ResolveState("Monitor");
		return null;
	}
}

// A searchable section of the front desk: a drawer pedestal on the staff side.
class SurvReceptionDrawers : SurvContainer
{
	Default
	{
		Tag "Reception Desk";
		Radius 15;
		Height 44;
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "reception";
	}
	States
	{
	Spawn:
		SVRD A -1;
		Stop;
	Searched:		// top drawer pulled out
		SVRD B -1;
		Stop;
	}
}

// arg0: 0 upright, 1 tipped over on its back.
class SurvOfficeChair : SurvProp
{
	Default
	{
		Tag "Office Chair";
		Radius 10;
		Height 36;
	}
	States
	{
	Spawn:
		SVOC A -1;
		Stop;
	Tipped:
		SVOC B -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v != 1) return null;
		A_SetSize(-1, 20);
		return ResolveState("Tipped");
	}
}

// Waiting-room seat, 24 wide: a row of them joins up into a bench.
// arg0: 0 seat with one armrest (its left), 1 end seat (both armrests).
// One in four seats (picked from the position) has a torn, stained cushion.
class SurvLobbyChair : SurvProp
{
	Default
	{
		Tag "Lobby Chair";
		Radius 11;
		Height 32;
	}
	States
	{
	Spawn:
		SVLC A -1;
		Stop;
	End:
		SVLC B -1;
		Stop;
	Torn:
		SVLC C -1;
		Stop;
	TornEnd:
		SVLC D -1;
		Stop;
	}
	override State VariantState(int v)
	{
		bool torn = (int(floor(pos.x / 24)) * 7 + int(floor(pos.y / 24)) * 3) % 4 == 0;
		if (v == 1)
		{
			if (torn) return ResolveState("TornEnd");
			return ResolveState("End");
		}
		if (torn) return ResolveState("Torn");
		return null;
	}
}

class SurvCoffeeTable : SurvProp
{
	Default
	{
		Tag "Coffee Table";
		Radius 20;
		Height 16;
	}
	States
	{
	Spawn:
		SVCF A -1;
		Stop;
	}
}

// arg0: 0 alive, 1 wilted / dead, 2 knocked over (not solid).
class SurvPottedPlant : SurvProp
{
	Default
	{
		Tag "Potted Plant";
		Radius 9;
		Height 56;
	}
	States
	{
	Spawn:
		SVPL A -1;
		Stop;
	Dead:
		SVPL B -1;
		Stop;
	Fallen:
		SVPL C -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Dead");
		if (v == 2)
		{
			bSolid = false;
			A_SetSize(-1, 16);
			return ResolveState("Fallen");
		}
		return null;
	}
}

// Flat nameplate sign (voxel, 2 units thick, back at its position). Placed against
// a wall or the front of the desk, raised with the map thing's height (it doesn't
// fall). Not solid. arg0: 0 RECEPTION, 1 ELEVATORS, 2 RESTROOMS, 3 MEN, 4 WOMEN.
class SurvSign : SurvProp
{
	Default
	{
		Tag "Sign";
		Radius 16;
		Height 17;
		-SOLID
		+NOGRAVITY
		+NOBLOCKMAP
	}
	States
	{
	Spawn:
		SVRS A -1;
		Stop;
	Elevators:
		SVRS B -1;
		Stop;
	Restrooms:
		SVRS C -1;
		Stop;
	Men:
		SVRS D -1;
		Stop;
	Women:
		SVRS E -1;
		Stop;
	Employees:
		SVRS F -1;
		Stop;
	Mechanical:
		SVRS G -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Elevators");
		if (v == 2) return ResolveState("Restrooms");
		if (v == 3) return ResolveState("Men");
		if (v == 4) return ResolveState("Women");
		if (v == 5) return ResolveState("Employees");
		if (v == 6) return ResolveState("Mechanical");
		return null;
	}
}

// --- elevator bank (powered down) ---------------------------------------------

// Props the player can use for a message only (no power, no water...).
class SurvDeadFixture : SurvProp
{
	String useMessage, prompt;
	property UseMessage: useMessage;
	property Prompt: prompt;

	clearscope String GetPrompt() const { return prompt; }

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p) return false;
		p.Notify(useMessage);
		return true;
	}
}

// Elevator doors at the back of an alcove (back of the model at its position, flush
// with the wall). Shut, no power. arg0: 0 shut, 1 a notice taped on, 2 pried apart.
class SurvElevatorDoor : SurvDeadFixture
{
	Default
	{
		Tag "Elevator";
		Radius 32;
		Height 112;
		-SOLID			// the alcove's back wall blocks
		SurvDeadFixture.Prompt "Call Elevator";
		SurvDeadFixture.UseMessage "Nothing happens. The elevators have no power.";
	}
	States
	{
	Spawn:
		SVEL A -1;
		Stop;
	Notice:
		SVEL B -1;
		Stop;
	Pried:
		SVEL C -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Notice");
		if (v == 2) return ResolveState("Pried");
		return null;
	}
	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (p && args[0] == 2)
		{
			p.Notify("Someone forced these open. Nothing but a dark, empty shaft.");
			return true;
		}
		if (p && args[0] == 1)
		{
			p.Notify("A note taped to the doors: \"OUT OF SERVICE - main power down. Use the stairs.\"");
			return true;
		}
		return Super.Used(user);
	}
}

// Elevator call buttons on the wall (back at its position, raised by the thing's height).
class SurvElevatorPanel : SurvDeadFixture
{
	Default
	{
		Tag "Call Buttons";
		Radius 6;
		Height 18;
		-SOLID
		+NOGRAVITY
		SurvDeadFixture.Prompt "Press Call Button";
		SurvDeadFixture.UseMessage "You press the button. It stays dark.";
	}
	States
	{
	Spawn:
		SVEP A -1;
		Stop;
	}
}

// --- restrooms --------------------------------------------------------------------

// Toilet stall, 64x64: back of the model at its position (the wall), front with the
// door toward the thing's angle. Drawing only: the map has blocking lines under the
// partitions. arg0: 0 door shut, 1 door swung in, 2 door torn off.
class SurvToiletStall : SurvProp
{
	Default
	{
		Tag "Toilet Stall";
		Radius 32;
		Height 72;
		-SOLID
	}
	States
	{
	Spawn:
		SVST A -1;
		Stop;
	Open:
		SVST B -1;
		Stop;
	Torn:
		SVST C -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Open");
		if (v == 2) return ResolveState("Torn");
		return null;
	}
}

// Toilet: the tank still holds (dirty) water, and sometimes something hidden in it.
class SurvToilet : SurvContainer
{
	Default
	{
		Tag "Toilet Tank";
		Radius 10;
		Height 30;
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "toilet";
	}
	States
	{
	Spawn:
		SVTO A -1;
		Stop;
	Searched:		// tank lid off, dropped on the seat
		SVTO B -1;
		Stop;
	}
}

// Pedestal sink (dry). arg0: 1 = cracked basin.
class SurvSink : SurvDeadFixture
{
	Default
	{
		Tag "Sink";
		Radius 10;
		Height 32;
		SurvDeadFixture.Prompt "Use Sink";
		SurvDeadFixture.UseMessage "The taps cough and rattle. No water.";
	}
	States
	{
	Spawn:
		SVSK A -1;
		Stop;
	Cracked:
		SVSK B -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Cracked");
		return null;
	}
}

// Wall mirror (back at its position, raised by the thing's height). Not solid.
// arg0: 0 dusty, 1 cracked, 2 shattered.
class SurvMirror : SurvProp
{
	Default
	{
		Tag "Mirror";
		Radius 12;
		Height 30;
		-SOLID
		+NOGRAVITY
		+NOBLOCKMAP
	}
	States
	{
	Spawn:
		SVMR A -1;
		Stop;
	Cracked:
		SVMR B -1;
		Stop;
	Shattered:
		SVMR C -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Cracked");
		if (v == 2) return ResolveState("Shattered");
		return null;
	}
}

// Restroom door: a push door that swings away from whoever opens it and swings shut
// behind them. The thing sits in the middle of the doorway, angle = the push side
// (front of the leaf). arg0 = id of the blocking line across the doorway (the door's
// collision: blocking while shut). The leaf is a separate voxel actor turned about
// the hinge (left jamb seen from the front). Opens on use, when a player walks into
// it, or when a monster bumps it; closes once nobody has been near for a second.
class SurvSwingDoor : Actor
{
	const HALF_W = 31;		// hinge to the middle of the doorway
	const SWING_SPEED = 6;		// degrees per tic
	const CLOSE_DELAY = 35;		// tics with nobody near before it swings shut
	const NEAR = 72;		// "near" = within this of the doorway centre
	// arg1 flags
	const LOCKED = 1;		// won't open for anyone (use: "Locked.")
	const STEEL = 2;		// steel service-door leaf instead of the restroom one

	Line doorLine;
	Actor leaf;
	double swing, targetSwing;	// leaf angle relative to shut: +90 = swung to the back
	int clearTics;

	Default
	{
		Tag "Door";
		Radius 30;
		Height 94;
		+NOGRAVITY
		+DONTTHRUST
		+NOTAUTOAIMED
		+NOBLOOD
		-SOLID
	}
	States
	{
	Spawn:
		TNT1 A -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		let it = level.CreateLineIdIterator(args[0]);
		int i = it.Next();
		if (i >= 0) doorLine = level.lines[i];
		Vector2 hinge = pos.xy + HALF_W * (cos(angle - 90), sin(angle - 90));
		leaf = Spawn("SurvSwingDoorLeaf", (hinge, pos.z), ALLOW_REPLACE);
		if (leaf)
		{
			leaf.angle = angle;
			if (args[1] & STEEL) leaf.SetStateLabel("Steel");
		}
	}

	clearscope bool IsLocked() const { return args[1] & LOCKED; }

	clearscope String GetPrompt() const
	{
		if (IsLocked()) return "Open Door (Locked)";
		return (targetSwing == 0 && swing == 0) ? "Open Door" : "Close Door";
	}

	// Signed distance of a point in front of the door (push side positive), and along it.
	double FrontDist(Vector2 p) const { return (p - pos.xy) dot (cos(angle), sin(angle)); }
	double SideDist(Vector2 p) const { return (p - pos.xy) dot (cos(angle - 90), sin(angle - 90)); }

	void OpenFor(Actor by)
	{
		if (targetSwing != 0) return;
		if (swing != 0) targetSwing = swing > 0 ? 90 : -90;		// caught while closing
		else
		{
			targetSwing = FrontDist(by.pos.xy) >= 0 ? 90 : -90;		// away from them
			A_StartSound("plats/pt1_stop", CHAN_BODY, volume: 0.35);
		}
		if (doorLine) doorLine.flags &= ~Line.ML_BLOCKING;
		clearTics = 0;
	}

	void Shut()
	{
		targetSwing = 0;
	}

	override bool Used(Actor user)
	{
		if (IsLocked())
		{
			let p = SurvivorPlayer(user);
			if (p) p.Notify("\cgLocked. It won't budge.");
			user.A_StartSound("*usefail", CHAN_VOICE);
			A_StartSound("doors/dr1_clos", CHAN_BODY, volume: 0.25);	// the latch rattles
			return true;
		}
		if (targetSwing == 0) OpenFor(user);
		else Shut();
		return true;
	}

	// Would this actor walk into the shut door?
	bool Pushing(Actor a)
	{
		double f = FrontDist(a.pos.xy);
		if (abs(SideDist(a.pos.xy)) > HALF_W || abs(f) > a.radius + 6) return false;
		if (!a.player) return true;					// monsters just shove through
		Vector2 toward = (cos(angle), sin(angle)) * (f >= 0 ? -1 : 1);
		return a.vel.xy dot toward > 0.3;
	}

	override void Tick()
	{
		Super.Tick();
		// who's around
		bool someoneNear = false;
		let it = BlockThingsIterator.Create(self, NEAR);
		while (it.Next())
		{
			let a = it.thing;
			if (a == self || a.health <= 0 || !(a.player || a.bIsMonster)) continue;
			if ((a.pos.xy - pos.xy).Length() > NEAR) continue;
			someoneNear = true;
			if (targetSwing == 0 && !IsLocked() && Pushing(a)) OpenFor(a);
		}
		// close behind them
		if (targetSwing != 0)
		{
			clearTics = someoneNear ? 0 : clearTics + 1;
			if (clearTics > CLOSE_DELAY) Shut();
		}
		// swing the leaf
		if (swing != targetSwing)
		{
			double step = clamp(targetSwing - swing, -SWING_SPEED, SWING_SPEED);
			swing += step;
			if (swing == 0)
			{
				if (doorLine) doorLine.flags |= Line.ML_BLOCKING;
				A_StartSound("doors/dr1_clos", CHAN_BODY, volume: 0.5);
			}
		}
		if (leaf) leaf.angle = angle + swing;
	}
}

// The visible door leaf (voxel SVSD, pivot on the hinge edge). Turned by SurvSwingDoor.
class SurvSwingDoorLeaf : Actor
{
	Default
	{
		Radius 2;
		Height 94;
		+NOINTERACTION
		+NOGRAVITY
	}
	States
	{
	Spawn:
		SVSD A -1;
		Stop;
	Steel:
		SVSD B -1;
		Stop;
	}
}
