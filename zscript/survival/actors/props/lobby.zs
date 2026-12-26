// Reception / lobby furniture (LOBBY). All 3D model props (meshes/,
// tools/make/make_models.py). Variants are picked with the map
// thing's first argument (arg0); each variant is its own state so GLDEFS lights
// can attach to it.

// Breakable (breakable.zs): Health, Drops, +SURVPROP.BREAKABLE, cracked looks.
class SurvProp : Actor
{
	mixin SurvBreakable;
	bool placedByPlayer;

	Default
	{
		+SOLID
		+DONTTHRUST
		+NOBLOOD
		+NOTAUTOAIMED
		+NOICEDEATH
		Health 100;
		PainChance 0;
		Mass 100000;
		SurvProp.DebrisColor "88 64 40";
		SurvProp.BreakSound "surv/break";
	}
	States
	{
	Broken:		// gone; its pieces are on the floor
		TNT1 A 1;
		Stop;
	}

	// State to show for arg0 (null = keep Spawn).
	virtual State VariantState(int v) { return null; }

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		bShootable = bBreakable;	// melee traces only hit shootable things
		let st = VariantState(args[0]);
		if (st) SetState(st);
	}

	override void Tick()
	{
		Super.Tick();
		if (bBreakable) UpdateCracks();
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		Array<class<Inventory> > cls;
		Array<int> amt;
		ParseDrops(BreakDrops(), cls, amt);
		BreakApart(cls, amt, source);
	}
}

class SurvSeat : SurvProp abstract
{
	const SIT_EYE = 30.;
	SurvivorPlayer sitter;

	virtual bool CanSit() const { return true; }

	String GetPrompt() const
	{
		return health > 0 && CanSit() && !sitter ? "Sit down" : "";
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p || health <= 0 || !CanSit() || sitter || p.seated) return false;
		p.SitOn(self);
		return true;
	}
}

// One 32-unit segment of the front desk; segments side by side make the counter.
// arg0: 0 middle, 1 left end, 2 right end (seen from the front). Monitors are their
// own props on top (SurvDeskMonitor).
class SurvReceptionCounter : SurvProp
{
	Default
	{
		SurvProp.CrackFrames "ABC";
		+SURVPROP.BREAKABLE
		Health 120;
		SurvProp.Drops "SurvWoodScrap 2-4";
		SurvProp.DebrisColor "120 96 70";
		SurvProp.CrackStart "E";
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
	}

	// The segment's box encloses the work surface, so a swing at a monitor standing
	// on it hits the segment: the monitor takes it (and breaks first).
	override int DamageMobj(Actor inflictor, Actor source, int damage, Name mod, int flags, double angle)
	{
		if (IsMeleeHit(source))
		{
			let it = BlockThingsIterator.Create(self, radius);
			while (it.Next())
			{
				let mon = SurvDeskMonitor(it.thing);
				if (mon && mon.health > 0 && mon.bShootable && Distance2D(mon) < radius)
					return mon.DamageMobj(inflictor, source, damage, mod, flags, angle);
			}
		}
		return Super.DamageMobj(inflictor, source, damage, mod, flags, angle);
	}

	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("LeftEnd");
		if (v == 2) return ResolveState("RightEnd");
		return null;
	}
}

// Monitor, keyboard and mouse on the front desk's work surface (staff side). Placed
// 8.5 units behind its segment's centre with UDMF height 31; not solid. GLDEFS: the
// screen glows (cracked copies too).
class SurvDeskMonitor : SurvProp
{
	Default
	{
		+SURVPROP.BREAKABLE
		-SOLID
		+NOGRAVITY
		Tag "Computer Monitor";
		Health 30;
		Radius 10;
		Height 20;
		SurvProp.Drops "SurvScrapMetal 1, SurvElectronicScrap 2-3, SurvPlasticScrap 1, SurvBrokenGlass 1";
		SurvProp.DebrisColor "50 50 56";
		SurvProp.CrackFrames "AH";		// on, off
		SurvProp.CrackStart "B";
	}
	States
	{
	Spawn:
		SVMN A -1;
		Stop;
	Off:
		SVMN H -1;
		Stop;
	}

	const POWER_CHECK = 17;		// tics between looks at the power
	bool off;

	// Dark while the map has no power (SurvFacilityPower).
	void CheckPower()
	{
		if (SurvFacilityPower.MapPowered() != off) return;
		off = !off;
		if (off) SetStateLabel("Off");
		else SetStateLabel("Spawn");
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		CheckPower();
	}

	override void Tick()
	{
		Super.Tick();
		if (!IsFrozen() && health > 0 && level.maptime % POWER_CHECK == 0) CheckPower();
	}
}

// A searchable section of the front desk: a drawer pedestal on the staff side.
class SurvReceptionDrawers : SurvContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 100;
		SurvContainer.Drops "SurvWoodScrap 2-3, SurvScrapMetal 1-2";
		SurvContainer.DebrisColor "120 96 70";
		SurvContainer.CrackFrames "AB";
		SurvContainer.CrackStart "C";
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

class SurvCoffeeTable : SurvProp
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 50;
		SurvProp.Drops "SurvWoodScrap 2-4";
		SurvProp.DebrisColor "110 80 50";
		SurvProp.CrackFrames "A";
		SurvProp.CrackStart "B";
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
		+SURVPROP.BREAKABLE
		Health 20;
		SurvProp.DebrisColor "70 110 50";
		SurvProp.Drops "SurvFiberScrap 1-2";
		SurvProp.CrackFrames "ABC";
		SurvProp.CrackStart "D";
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

// Flat nameplate sign (model, 2 units thick, back at its position). Placed against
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

// --- elevator bank (out of service; the working one's brake is engaged) ---------

// Props the player can use for a message only (out of service, no water...).
class SurvDeadFixture : SurvProp
{
	String useMessage, prompt;
	property UseMessage: useMessage;
	property Prompt: prompt;

	virtual clearscope String GetPrompt() const { return health > 0 ? prompt : ""; }

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p || health <= 0) return false;	// broken (breakable fixtures)
		p.Notify(useMessage);
		return true;
	}
}

// Elevator doors at the back of an alcove (back of the model at its position, flush
// with the wall). Out of service: using one only gives a message. arg0: 0 shut, 1 a
// notice taped on, 2 pried apart, 3 one leaf torn off its track, 4 buckled and burnt (2-4: ATRIUM's upper storeys, where
// nothing works any more). arg1 = the working one: the id of the line between its
// alcove and the car behind it (blocking while shut). Using it slides its doors apart
// (SVEL D-I; on floor 3 L-Q, 2 SVEF A-F, B1 SVEF G-L; OPEN_TICS) and they stay open; the line is cleared and the car lights up
// (CAR_LIGHT, the sector across the line, and its SurvCeilingLight: SwitchOnIn). Its
// floor buttons stay locked until the emergency brake is released (SurvElevatorButtons).
class SurvElevatorDoor : SurvDeadFixture
{
	const OPEN_TICS = 42;		// the slide, over the frames D..I
	const CAR_LIGHT = 144;	// plus its SurvCeilingLight, switched on as the doors open
	const ARRIVAL_OPEN = 35;	// tics a player stands in the shut car (just arrived) before the doors open

	int openTic;				// 0 = shut; level.maptime the slide started
	int arrivalWait;			// tics a player has been in the shut car

	Default
	{
		Tag "Elevator";
		Radius 32;
		Height 112;
		-SOLID			// the alcove's back wall blocks
		SurvDeadFixture.Prompt "Call Elevator";
		SurvDeadFixture.UseMessage "Nothing happens. This elevator is out of service.";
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
	OffTrack:
		SVEL J -1;
		Stop;
	Burnt:
		SVEL K -1;
		Stop;
	Opening:
		SVEL DEFGH 7;
	Open:
		SVEL I -1;
		Stop;
	Opening3:				// the same with the display reading this floor: ATRIUM 3, OFFICE 2, BASEMENT01 B1
		SVEL LMNOP 7;
		SVEL Q -1;
		Stop;
	Opening2:
		SVEF ABCDE 7;
		SVEF F -1;
		Stop;
	OpeningB1:
		SVEF GHIJK 7;
		SVEF L -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Notice");
		if (v == 2) return ResolveState("Pried");
		if (v == 3) return ResolveState("OffTrack");
		if (v == 4) return ResolveState("Burnt");
		return null;
	}

	bool IsOpen() const { return openTic > 0; }

	// The map's one working elevator door (null = none).
	static SurvElevatorDoor Working()
	{
		let it = ThinkerIterator.Create("SurvElevatorDoor");
		SurvElevatorDoor d;
		while (d = SurvElevatorDoor(it.Next())) { if (d.args[1]) return d; }
		return null;
	}

	// The working one: a player in its car while the doors are shut has just arrived by elevator
	// (the car is a player start); the doors slide open for them after ARRIVAL_OPEN tics.
	override void Tick()
	{
		Super.Tick();
		if (openTic || !args[1]) return;
		if (PlayerInCar()) { if (++arrivalWait >= ARRIVAL_OPEN) SlideOpen(); }
		else arrivalWait = 0;
	}

	bool PlayerInCar()
	{
		let it = level.CreateLineIdIterator(args[1]);
		int n = it.Next();
		if (n < 0) return false;
		let l = level.lines[n];
		Sector car = null;
		for (int s = 0; s < 2; s++)
		{
			let sec = l.sidedef[s] ? l.sidedef[s].sector : null;
			if (sec && sec != CurSector) car = sec;
		}
		for (int i = 0; car && i < MAXPLAYERS; i++)
		{
			if (playeringame[i] && players[i].mo && players[i].mo.health > 0 && players[i].mo.CurSector == car) return true;
		}
		return false;
	}

	override String GetPrompt() const
	{
		if (openTic > 0) return "";
		if (args[1]) return "Open Elevator";
		if (args[0] >= 2) return "Call Elevator (Broken)";
		return Super.GetPrompt();
	}

	void SlideOpen()
	{
		openTic = max(1, level.maptime);
		int floor = SurvElevatorButtons.CurrentFloor();		// what its display shows
		if (floor == 0) SetStateLabel("OpeningB1");
		else if (floor == 2) SetStateLabel("Opening2");
		else if (floor == 3) SetStateLabel("Opening3");
		else SetStateLabel("Opening");
		A_ChangeLinkFlags(1);	// open, nothing to use: its box (half of it in the car) stops catching look / use traces
		A_StartSound("surv/elevding", CHAN_VOICE);
		A_StartSound("surv/elevslide", CHAN_BODY);
		let it = level.CreateLineIdIterator(args[1]);
		int n;
		while ((n = it.Next()) >= 0)
		{
			let l = level.lines[n];
			l.flags &= ~Line.ML_BLOCKING;
			// the car is the sector on the far side from this door
			for (int s = 0; s < 2; s++)
			{
				let sec = l.sidedef[s] ? l.sidedef[s].sector : null;
				if (sec && sec != CurSector)
				{
					sec.SetLightLevel(CAR_LIGHT);
					SurvCeilingLight.SwitchOnIn(sec);
				}
			}
		}
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (openTic) return false;
		SurvElevatorButtons.NoticeBrake(p);
		if (p && args[1])			// the working one: its doors slide apart for you
		{
			SlideOpen();
			return true;
		}
		if (p && args[0] == 2)
		{
			p.Notify("Someone forced these open. Nothing but a dark, empty shaft.");
			return true;
		}
		if (p && args[0] >= 3)
		{
			p.Notify(args[0] == 3 ? "One door has come off its track and wedged against the other. It won't move."
				: "The doors are buckled and burnt. Something hit them hard from inside the shaft.");
			return true;
		}
		if (p && args[0] == 1)
		{
			p.Notify("A note taped to the doors: \"OUT OF SERVICE. Use the stairs.\"");
			return true;
		}
		return Super.Used(user);
	}
}

// Elevator call buttons on the wall (back at its position, raised by the thing's height).
// Every one in a map calls the same car: it opens the working door (the SurvElevatorDoor with
// arg1 set), wherever in the hall it is, just as using that door does. arg0 1 = smashed (ATRIUM's
// upper storeys): it does nothing.
class SurvElevatorPanel : SurvDeadFixture
{
	Default
	{
		Tag "Call Buttons";
		Radius 6;
		Height 18;
		-SOLID
		+NOGRAVITY
		SurvDeadFixture.Prompt "Call Elevator";
		SurvDeadFixture.UseMessage "You press the button. It stays dark: these elevators are out of service.";	// a map with no working one
	}
	States
	{
	Spawn:
		SVEP A -1;
		Stop;
	Smashed:
		SVEP B -1;
		Stop;
	}
	override State VariantState(int v) { return v == 1 ? ResolveState("Smashed") : null; }

	override String GetPrompt() const { return args[0] == 1 ? "Call Elevator (Broken)" : Super.GetPrompt(); }

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (p && args[0] == 1)
		{
			p.Notify("The call buttons are smashed, their wires hanging out. Nothing happens.");
			return true;
		}
		SurvElevatorButtons.NoticeBrake(p);
		let door = SurvElevatorDoor.Working();
		if (!p || !door) return Super.Used(user);
		if (door.IsOpen())
		{
			A_StartSound("surv/elevding", CHAN_VOICE);
			p.Notify("An elevator is already here, its doors open.");
		}
		else
		{
			door.SlideOpen();
			p.Notify("A chime sounds. One of the elevators opens.");
		}
		return true;
	}
}

// Floor buttons inside the working elevator's car (back at its position on the car's
// wall, raised by the thing's height). Use = SurvElevatorMenu: B1, B2 and 1-10, this map's floor
// (CurrentFloor: LOBBY 1, BASEMENT01 B1, OFFICE 2, ATRIUM 3) lit. While the emergency brake is engaged
// (SurvGenerator.BrakeReleased: the brake unit in LOBBY's mechanical room not yet repaired)
// every button is locked (red); a map without a brake unit has none to wait for. Once it's
// released, B1, 1 and 2 answer (Answers): B1 = BASEMENT01 (its start in the car), 1 = LOBBY
// (player start 2, in its car), 2 = OFFICE (its start in the car). The
// current floor only says you're there and the rest stay dead (red).
class SurvElevatorButtons : SurvDeadFixture
{
	const LOBBY_CAR_START = 2;	// LOBBY's player start (arg0) in its elevator car
	const LEVEL_B2 = 100;		// B2's floor number: a button that never answers, brake or not
	const BRAKE_CHECK = 17;		// tics between brake checks

	bool braked;				// the emergency brake is on: every button locked

	Default
	{
		Tag "Floor Buttons";
		Radius 8;
		Height 40;
		-SOLID
		+NOGRAVITY
		SurvDeadFixture.Prompt "Choose a Floor";
	}
	States
	{
	Spawn:
		SVEB A -1;		// the brake on: every button red
		Stop;
	Released:			// this floor amber, the others that answer white, the rest red
		SVEB BCDEFGH -1;	// on floor 1 / B1 / 2 / 3, then 1 / B1 / 2 again with 3 working (ShowLit)
		Stop;
	}

	// The floor this map is on (0 = B1).
	static clearscope int CurrentFloor()
	{
		if (level.MapName == "BASEMENT01") return 0;
		if (level.MapName == "ATRIUM") return 3;
		return level.MapName == "OFFICE" ? 2 : 1;
	}
	// floor: 0 = B1, 1..10, LEVEL_B2
	static clearscope String FloorName(int floor) { return floor == 0 ? "B1" : floor == LEVEL_B2 ? "B2" : String.Format("%d", floor); }
	// The floors the elevator goes to: B1, 1, 2, and 3 once the marine has cleared the shaft up to it. 4 and up never answer.
	static clearscope bool Answers(int floor) { return floor >= 0 && floor <= 2 || floor == 3 && ShaftClear(); }
	// Has ATRIUM's arrival cutscene played, in which the marine rides up to floor 3 (atriumscene.zs)?
	static clearscope bool ShaftClear()
	{
		let memo = SurvNPCMemo.Find('jane');
		return memo && memo.moved;
	}
	// Does this floor's button answer now?
	clearscope bool Works(int floor) const { return !braked && floor != CurrentFloor() && Answers(floor); }

	static bool BrakeEngaged()
	{
		let it = ThinkerIterator.Create("SurvGenerator");
		return it.Next() && !SurvGenerator.BrakeReleased();
	}

	// The player used an elevator (doors, call buttons, floor buttons): with the brake on, they learn it has to come off.
	static void NoticeBrake(SurvivorPlayer p)
	{
		if (p && BrakeEngaged()) SurvObjectives.Give(p, 'fix_elevator_break');
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		braked = BrakeEngaged();
		ShowLit();
	}

	override void Tick()
	{
		Super.Tick();
		if (level.maptime % BRAKE_CHECK) return;
		if (braked) braked = BrakeEngaged();
		ShowLit();
	}

	// The model whose buttons are lit as they answer now.
	void ShowLit()
	{
		int floor = CurrentFloor();
		if (braked) frame = 0;
		else if (floor == 3) frame = 4;
		else frame = (floor == 0 ? 2 : floor == 2 ? 3 : 1) + (ShaftClear() ? 4 : 0);
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p) return false;
		NoticeBrake(p);
		p.openButtons = self;
		if (p.PlayerNumber() == consoleplayer) Menu.SetMenu('SurvElevatorMenu');
		return true;
	}

	// A button pressed (netevent surv_elevator). One that doesn't answer gives no message: the screen says why, under
	// its buttons (SurvElevatorMenu.DrawDetails).
	void Press(SurvivorPlayer p, int floor)
	{
		if (floor == CurrentFloor()) return;
		if (!Works(floor))
		{
			A_StartSound("surv/locked", CHAN_AUTO);
			return;
		}
		A_StartSound("surv/elevding", CHAN_AUTO);
		p.Notify(String.Format("The doors close. The car lurches %s.", floor < CurrentFloor() ? "down" : "up"));
		if (floor == 0) level.ChangeLevel("BASEMENT01", 0, CHANGELEVEL_NOINTERMISSION);
		else if (floor == 1) level.ChangeLevel("LOBBY", LOBBY_CAR_START, CHANGELEVEL_NOINTERMISSION);
		else if (floor == 2) level.ChangeLevel("OFFICE", 0, CHANGELEVEL_NOINTERMISSION);
		else level.ChangeLevel("ATRIUM", 0, CHANGELEVEL_NOINTERMISSION);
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
		+SURVCONTAINER.BREAKABLE
		Health 70;
		SurvContainer.Drops "SurvScrapMetal 1, SurvPlasticScrap 1";
		SurvContainer.DebrisColor "226 226 220";
		SurvContainer.CrackFrames "AB";
		SurvContainer.CrackStart "C";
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
		// Breakable: porcelain basin (shards like glass), chrome tap and handles, the pipes under it
		+SURVPROP.BREAKABLE
		Health 90;
		SurvProp.Drops "SurvScrapMetal 1-2, SurvBrokenGlass 1-2, SurvPlasticScrap 1";
		SurvProp.DebrisColor "226 224 216";
		SurvProp.CrackFrames "AB";
		SurvProp.CrackStart "C";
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
// collision: blocking while shut). The leaf is a separate model actor turned about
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
	const FENCE = 4;		// a chain-link gate leaf (a fenced enclosure's gate: "Open Gate")
	const GLASS = 8;		// a white framed glass leaf (OFFICE's glass walls), with a see-through pane of its own
	const BLOCKED = 16;		// boarded up from its other side: never opens
	const POSTS = 32;		// no blocking line (one blocks at every height: ATRIUM's storeys): a row of invisible posts holds the
							// doorway shut on this storey only. arg0 is then only its key reader's number for it
	const POST_R = 4;		// their radius: 64 / 8 of them across the doorway
	// arg2 / arg3 / arg4: the room it closes off, behind it (away from its push side): how deep, how far to its angle - 90 side
	// and to the other (0 = not given). No wave creature comes in there while it is locked (LockedIn)

	Line doorLine;
	Actor leaf;
	Actor pane;					// GLASS: the leaf's glass, turned with it
	Array<Actor> postList;			// POSTS: solid while shut
	SurvKeyReader reader;		// the key reader holding it, if any (security.zs): scanning the card takes LOCKED off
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
		if (args[1] & POSTS) SpawnPosts();
		else if (i >= 0) doorLine = level.lines[i];
		Vector2 hinge = pos.xy + HALF_W * (cos(angle - 90), sin(angle - 90));
		leaf = Spawn("SurvSwingDoorLeaf", (hinge, pos.z), ALLOW_REPLACE);
		if (leaf)
		{
			leaf.angle = angle;
			if (args[1] & FENCE) leaf.SetStateLabel("Fence");
			else if (args[1] & STEEL) leaf.SetStateLabel("Steel");
			else if (args[1] & GLASS)
			{
				leaf.SetStateLabel("Glass");
				pane = Spawn("SurvGlassPane", leaf.pos, ALLOW_REPLACE);
				if (pane) pane.SetStateLabel("Door");
			}
		}
	}

	void SpawnPosts()
	{
		for (double d = -32 + POST_R; d < 32; d += 2 * POST_R)
		{
			let b = SurvTruckBlocker(Spawn("SurvTruckBlocker", (pos.xy + AngleToVector(angle - 90, d), pos.z), ALLOW_REPLACE));
			if (!b) continue;
			b.A_SetSize(POST_R, height);
			b.bShootable = false;		// as a blocking line: shots go through the doorway
			b.proxy = self;				// use and the look prompt: the door's
			postList.Push(b);
		}
	}

	// The doorway itself: its line, or its posts.
	void Block(bool on)
	{
		if (doorLine)
		{
			if (on) doorLine.flags |= Line.ML_BLOCKING;
			else doorLine.flags &= ~Line.ML_BLOCKING;
		}
		for (int i = 0; i < postList.Size(); i++) if (postList[i]) postList[i].bSolid = on;
	}

	// Is p in a room behind a locked door (one that says how big its room is: args 2-4)?
	static bool LockedIn(Vector3 p)
	{
		let it = ThinkerIterator.Create("SurvSwingDoor");
		SurvSwingDoor d;
		while (d = SurvSwingDoor(it.Next()))
		{
			if (!d.args[2] || !d.IsLocked() || abs(p.z - d.pos.z) > d.height) continue;
			double back = -d.FrontDist(p.xy), side = d.SideDist(p.xy);
			if (back > 0 && back < d.args[2] && side < d.args[3] && side > -d.args[4]) return true;
		}
		return false;
	}

	clearscope bool IsLocked() const { return args[1] & (LOCKED | BLOCKED); }

	clearscope String GetPrompt() const
	{
		String what = (args[1] & FENCE) ? "Gate" : "Door";
		if (args[1] & BLOCKED) return "Open " .. what .. " (Blocked)";
		if (IsLocked()) return "Open " .. what .. " (Locked)";
		return ((targetSwing == 0 && swing == 0) ? "Open " : "Close ") .. what;
	}

	// Signed distance of a point in front of the door (push side positive), and along it.
	double FrontDist(Vector2 p) const { return (p - pos.xy) dot (cos(angle), sin(angle)); }
	double SideDist(Vector2 p) const { return (p - pos.xy) dot (cos(angle - 90), sin(angle - 90)); }

	void OpenFor(Actor by)
	{
		if (targetSwing != 0) return;
		if (swing != 0) targetSwing = swing > 0 ? 90 : -90;		// caught while closing
		else targetSwing = FrontDist(by.pos.xy) >= 0 ? 90 : -90;		// away from them
		if (args[1] & GLASS) A_StartSound("surv/glassdoor", CHAN_BODY, volume: 0.8);
		else A_StartSound("surv/creak", CHAN_BODY, volume: 0.6, pitch: HingePitch());	// (cuts a closing squeal short)
		Block(false);
		clearTics = 0;
	}

	void Shut()
	{
		if (targetSwing == 0) return;
		targetSwing = 0;
		// squeaks as it swings back; the thud comes when it gets there (Tick)
		if (!(args[1] & GLASS)) A_StartSound("surv/doorsqueak", CHAN_BODY, volume: 0.6, pitch: HingePitch());
	}

	// The steel service door's heavier leaf squeals lower.
	double HingePitch() const
	{
		if (args[1] & FENCE) return 1.12;		// a light wire gate
		return (args[1] & STEEL) ? 0.88 : frandom[door](0.95, 1.05);
	}

	override bool Used(Actor user)
	{
		if (IsLocked())
		{
			let p = SurvivorPlayer(user);
			if (p && (args[1] & BLOCKED)) p.Notify("\cgBlocked. It's boarded up from the other side.");
			else if (p) p.Notify(reader ? reader.DoorMessage() : "\cgLocked. It won't budge.");
			user.A_StartSound("*usefail", CHAN_VOICE);
			A_StartSound("surv/locked", CHAN_BODY, volume: 0.7);	// the latch rattles
			return true;
		}
		if (targetSwing == 0) OpenFor(user);
		else Shut();
		return true;
	}

	// Is a shut door that can't be seen through (not a gate or a glass one) between two points? The engine's sight checks
	// and shots don't know: a door is only a model on a blocking line.
	static bool ShutBetween(Vector2 a, Vector2 b)
	{
		let it = ThinkerIterator.Create("SurvSwingDoor");
		SurvSwingDoor d;
		while (d = SurvSwingDoor(it.Next()))
		{
			if (d.targetSwing != 0 || (d.args[1] & (FENCE | GLASS))) continue;
			double fa = d.FrontDist(a), fb = d.FrontDist(b);
			if ((fa >= 0) == (fb >= 0)) continue;
			double sa = d.SideDist(a);
			if (abs(sa + (d.SideDist(b) - sa) * fa / (fa - fb)) <= HALF_W + 1) return true;
		}
		return false;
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
			if ((a.pos.xy - pos.xy).Length() > NEAR || a.pos.z >= pos.z + height || a.pos.z + a.height <= pos.z) continue;	// (another storey)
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
				Block(true);
				if (args[1] & GLASS) A_StartSound("surv/glassdoorshut", CHAN_BODY, volume: 0.7);
				else A_StartSound("surv/doorshut", CHAN_BODY, volume: 0.6, pitch: HingePitch());	// cuts the squeak: it's in the frame
			}
		}
		if (leaf) leaf.angle = angle + swing;
		if (pane) pane.angle = angle + swing;
	}
}

// The visible door leaf (model SVSD, pivot on the hinge edge). Turned by SurvSwingDoor.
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
	Fence:
		SVSD C -1;
		Stop;
	Glass:
		SVSD D -1;
		Stop;
	}
}
