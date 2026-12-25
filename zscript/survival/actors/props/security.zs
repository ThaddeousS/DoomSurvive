// Doors held by a key reader (OFFICE's stairwell, ATRIUM's security offices), and the facility power they need.
//
// The door is a SurvSwingDoor with arg1 LOCKED; the SurvKeyReader on the wall beside it holds it: scanning the right key
// card while the reader has power unlocks it for good. The power is the garage's power room: SurvFacilityPower counts
// the generators the player repairs there.

// How much of the facility's power the player has brought back. STAT_STATIC: kept between the maps and in saves.
// The maps in GRID_MAPS hang on it: until NEEDED generators are repaired (the objective 'basement_generators')
// nothing there works (MapPowered: the lamps,
// the rooms' light (SurvDayNight.Unpowered), computer monitors, key readers, microwaves). The elevators have a supply
// of their own, or nobody could get back down to the generators.
class SurvFacilityPower : Thinker
{
	const NEEDED = 4;		// repaired generators (SurvPowerGenerator) the offices' circuit takes: every one in BASEMENT01
							// that can be repaired (tools/build/build_basement01.py POWER_GEN_STATES: two stopped, two sparking)

	int repaired;

	static SurvFacilityPower GetOrCreate()
	{
		let it = ThinkerIterator.Create("SurvFacilityPower", STAT_STATIC);
		let f = SurvFacilityPower(it.Next());
		if (!f)
		{
			f = new("SurvFacilityPower");
			f.ChangeStatNum(STAT_STATIC);
		}
		return f;
	}

	// Is there power in this map? Anything electrical asks this.
	static bool MapPowered()
	{
		static const String GRID_MAPS[] = { "OFFICE", "ATRIUM" };
		for (int i = 0; i < GRID_MAPS.Size(); i++) if (level.MapName ~== GRID_MAPS[i]) return DoorsPowered();
		return true;
	}

	// `repaired` as well: saves from before the objectives have only that.
	static bool DoorsPowered() { return SurvObjectives.IsDone('basement_generators') || GetOrCreate().repaired >= NEEDED; }

	// A generator was brought back. Says so when that is the one the offices were waiting for.
	static void GeneratorRepaired(SurvivorPlayer p)
	{
		let f = GetOrCreate();
		f.repaired++;
		if (f.repaired < NEEDED)
		{
			if (p && !SurvObjectives.IsDone('basement_generators'))
				p.Notify(String.Format("Generators repaired: %d of %d.", f.repaired, NEEDED));
			return;
		}
		if (!SurvObjectives.Complete(p, 'basement_generators')) return;
		if (p) p.Notify("\cdSomewhere above, the lights and door locks have power again.");
	}
}

// Key cards: each reader takes one class of them (SurvKeyReader.CardFor). Never used up.
class SurvKeyCard : SurvResource abstract
{
	Default
	{
		SurvResource.StackSize 1;
		Radius 12;
		Height 8;
		Inventory.Icon "SVKUICON";
	}
	States
	{
	Spawn:
		SVKU A -1;
		Stop;
	}
}

class SurvSecurityCard : SurvKeyCard
{
	Default
	{
		Tag "Security Key Card";
		Inventory.PickupMessage "Picked up a security key card.";
		SurvResource.Desc "A security officer's key card. Opens the stairwell on the office floor and the security offices upstairs.";
	}
}

// A card reader on the wall (its back at its position, raised by the thing's height).
// arg0 = the door's id (the SurvSwingDoor's arg0), arg1 = which card it takes (CardFor), arg2 = how far in front of the wall
// it stands (drawn back against it: on a wall that is a 3D floor, ATRIUM's, the engine pushes an actor whose box is in it down
// under it). Its light bar: dark without
// power, red while it holds the door, green once the card has been read.
class SurvKeyReader : SurvDeadFixture
{
	const POWER_CHECK = 17;		// tics between looks at the power
	const DENY_TICS = 35;		// the least time between two refusals

	SurvSwingDoor door;
	bool powered;
	bool granted;
	int lastDeny;

	Default
	{
		Tag "Key Reader";
		Radius 6;
		Height 14;
		-SOLID
		+NOGRAVITY
		SurvDeadFixture.Prompt "Scan Key Card";
	}
	States
	{
	Spawn:
		SVKR A -1;
		Stop;
	Red:
		SVKR B -1;
		Stop;
	Green:
		SVKR C -1;
		Stop;
	}

	static clearscope class<SurvKeyCard> CardFor(int kind)
	{
		static const class<SurvKeyCard> CARDS[] = { "SurvSecurityCard" };
		return CARDS[clamp(kind, 0, CARDS.Size() - 1)];
	}

	override String GetPrompt() const
	{
		if (!powered) return "Key Reader (no power)";
		return granted ? "Key Reader (unlocked)" : prompt;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		let it = ThinkerIterator.Create("SurvSwingDoor");
		SurvSwingDoor d;
		while (d = SurvSwingDoor(it.Next())) if (d.args[0] == args[0]) door = d;
		if (door) door.reader = self;
		if (args[2]) WorldOffset = (-AngleToVector(angle, args[2]), 0);
		CheckPower();
	}

	override void Tick()
	{
		Super.Tick();
		if (!IsFrozen() && level.maptime % POWER_CHECK == 0) CheckPower();
	}

	void CheckPower()
	{
		bool now = SurvFacilityPower.DoorsPowered();
		if (now == powered) return;
		powered = now;
		ShowState();
	}

	void ShowState()
	{
		A_RemoveLight('SurvReader');
		if (!powered) SetStateLabel("Spawn");
		else if (granted) SetStateLabel("Green");
		else SetStateLabel("Red");
		if (powered) A_AttachLight('SurvReader', DynamicLight.PointLight, granted ? 0x30ff50 : 0xff2818, 20, 0,
			DynamicLight.LF_DONTLIGHTSELF | DynamicLight.LF_ATTENUATE, (6, 0, 12));
	}

	static bool HasAnyCard(Actor p)
	{
		for (let it = p.Inv; it; it = it.Inv) if (it is "SurvKeyCard") return true;
		return false;
	}

	// What the locked door says when it is tried.
	String DoorMessage() const
	{
		return powered ? "\cgLocked. It wants a key card: scan one at the reader beside it."
			: "\cgLocked. The key reader beside it is dead: no power.";
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p) return false;
		if (!powered)
		{
			p.Notify("\cgThe reader is dead, like everything on this floor. Its power comes from the generators down in the garage.");
			return true;
		}
		if (granted)
		{
			p.Notify("The door is unlocked.");
			return true;
		}
		let card = CardFor(args[1]);
		if (p.CountInv(card) <= 0)
		{
			if (lastDeny && level.maptime < lastDeny + DENY_TICS) return true;
			lastDeny = level.maptime;
			A_StartSound("surv/carddeny", CHAN_BODY);
			p.Notify(HasAnyCard(p) ? "\cgAccess denied. This is the wrong key card."
				: "\cgAccess denied. You need a " .. GetDefaultByType(card).GetTag() .. ".");
			return true;
		}
		granted = true;
		ShowState();
		A_StartSound("surv/cardok", CHAN_BODY);
		if (door) door.args[1] &= ~SurvSwingDoor.LOCKED;
		p.Notify("\cdAccess granted.");
		// Every reader in ATRIUM is on a security office's door: the first one opened is the way in (Complete does nothing again).
		if (level.MapName ~== "ATRIUM") SurvObjectives.Complete(p, 'security_office');
		return true;
	}
}

// --- ATRIUM's security floor (floor 5, its storey 2): the guards' offices watching the facility ------------------------

// The CCTV wall: six screens in two rows (tools/props/props_exact.py monitor_wall), its back on the wall, hung at the map
// thing's UDMF height. A wall fitting: not solid, not breakable, nothing to use. Dark without power (SVQW B).
class SurvMonitorWall : SurvProp
{
	mixin SurvPoweredLook;

	Default
	{
		Tag "Camera Monitors";
		Radius 8;
		Height 44;
		-SOLID
		+NOGRAVITY
		RenderRadius 56;
	}
	States
	{
	Spawn:
		SVQW A -1;
		Stop;
	Off:
		SVQW B -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		CheckPower();
	}

	override void Tick()
	{
		Super.Tick();
		if (!IsFrozen() && level.maptime % POWER_CHECK == 0) CheckPower();
	}
}

// The operators' console: a long desk with three feed screens on a riser, keyboards, a camera joystick, a phone. Its front
// is the side it is worked from. Breakable, craftable (SurvSecurityConsoleKit); dark without power (SVQK H, cracked E-G).
class SurvSecurityConsole : SurvWideProp
{
	mixin SurvPoweredLook;

	Default
	{
		+SURVPROP.BREAKABLE
		Health 110;
		SurvProp.Drops "SurvElectronicScrap 2-4, SurvPlasticScrap 1-2, SurvScrapMetal 1-2, SurvBrokenGlass 1";
		SurvProp.DebrisColor "70 72 76";
		SurvProp.CrackFrames "AH";
		SurvProp.CrackStart "B";
		SurvWideProp.HalfWidth 32;
		Tag "Security Console";
		Radius 15;
		Height 50;
		RenderRadius 40;
	}
	States
	{
	Spawn:
		SVQK A -1;
		Stop;
	Off:
		SVQK H -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		CheckPower();
	}

	override void Tick()
	{
		Super.Tick();
		if (!IsFrozen() && level.maptime % POWER_CHECK == 0) CheckPower();
	}
}
