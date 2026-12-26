// Machines: props that work once the right item is put in them. Using one opens
// SurvMachineMenu: the machine's slots on top, your inventory below; drag items
// in and out. Each machine decides what it takes (Refuses). One that needs a
// specific parts (RequiredItems, one per slot) shows each one's icon ghosted in its empty slot;
// looking at a ghost tells you what it is; using the machine teaches their recipes.
// Breakable machines (+SURVPROP.BREAKABLE: the microwave) spill what's inside.
//
// The facility's power is on (the microwave just works). LOBBY's SurvGenerator asset is
// the elevators' emergency brake unit: repairing it releases the brake
// (SurvGenerator.BrakeReleased), which the elevator's floor buttons wait for.

class SurvMachine : SurvProp
{
	int slots;
	String requiredItems;
	String prompt;
	int machineFlags;
	property Slots: slots;
	property RequiredItems: requiredItems;	// "Class, Class": the part for each slot
	property Prompt: prompt;
	flagdef LocksIn: machineFlags, 0;	// what goes in stays in (the generator's parts)

	Array<class<Inventory> > contents;	// one item per slot

	Default
	{
		SurvMachine.Slots 1;
	}

	clearscope int SlotCount() const { return max(1, slots); }

	virtual clearscope String GetPrompt() const { return health > 0 ? prompt : ""; }

	// How far the machine reaches out from its position (long ones override).
	virtual clearscope double ReachRadius() const { return radius; }

	// The part slot 'slot' needs, or null.
	clearscope class<Inventory> RequiredFor(int slot) const
	{
		Array<String> names;
		requiredItems.Split(names, ",", TOK_SKIPEMPTY);
		if (slot < 0 || slot >= names.Size()) return null;
		String n = names[slot];
		n.StripLeftRight();
		class<Inventory> cls = n;
		return cls;
	}

	clearscope bool NeedsParts() const { return RequiredFor(0) != null; }
	clearscope bool HasPart(class<Inventory> cls) const { return contents.Find(cls) != contents.Size(); }

	// "Metal Cogs and Metal Tubing": the parts it needs (missingOnly: that aren't in it yet).
	clearscope String PartNames(bool missingOnly) const
	{
		String s;
		for (int i = 0; i < SlotCount(); i++)
		{
			let cls = RequiredFor(i);
			if (!cls || (missingOnly && HasPart(cls))) continue;
			if (s.Length()) s = s .. " and ";
			s = s .. GetDefaultByType(cls).GetTag();
		}
		return s;
	}

	// Why this item can't go in, or "" if it can.
	virtual clearscope String Refuses(class<Inventory> cls) const
	{
		if (!NeedsParts()) return "";
		for (int i = 0; i < SlotCount(); i++)
		{
			if (RequiredFor(i) != cls) continue;
			return HasPart(cls) ? "Already fitted: " .. GetDefaultByType(cls).GetTag() .. "." : "";
		}
		return "The " .. GetTag() .. " only takes " .. PartNames(false) .. ".";
	}

	// Line under the machine's slots on its screen.
	virtual clearscope String Status() const { return ""; }

	virtual void OnInserted(SurvivorPlayer p, class<Inventory> cls) {}
	virtual void OnRemoved(SurvivorPlayer p, class<Inventory> cls) {}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p || health <= 0) return false;
		p.openMachine = self;
		if (contents.Size() < SlotCount()) LearnRequired(p);	// seeing what it needs teaches how to make it
		if (p.PlayerNumber() == consoleplayer) Menu.SetMenu('SurvMachineMenu');
		return true;
	}

	// One of the player's items into the next free slot.
	bool Insert(SurvivorPlayer p, class<Inventory> cls)
	{
		if (!cls || p.CountInv(cls) <= 0) return false;
		if (contents.Size() >= SlotCount())
		{
			p.Notify("\cgThe " .. GetTag() .. " is full.");
			return false;
		}
		String why = Refuses(cls);
		if (why.Length())
		{
			p.Notify("\cg" .. why);
			return false;
		}
		p.TakeInventory(cls, 1);
		contents.Push(cls);
		OnInserted(p, cls);
		return true;
	}

	// Slot 'index' back to the player.
	bool TakeOut(SurvivorPlayer p, int index)
	{
		if (index < 0 || index >= contents.Size()) return false;
		let cls = contents[index];
		if (bLocksIn)
		{
			p.Notify("\cgAlready fitted: " .. GetDefaultByType(cls).GetTag() .. " can't come out again.");
			return false;
		}
		if (SurvInvUtil.PlayerRoomFor(p, cls) < 1)
		{
			p.Notify("\cgNo room in your inventory.");
			return false;
		}
		contents.Delete(index);
		p.GiveInventory(cls, 1);
		OnRemoved(p, cls);
		return true;
	}

	// Teaches the recipes that make the parts it needs (using it, or looking at a ghosted part).
	void LearnRequired(SurvivorPlayer p)
	{
		let data = SurvData.Get();
		if (!data) return;
		for (int s = 0; s < SlotCount(); s++)
		{
			let cls = RequiredFor(s);
			for (int i = 0; cls && i < data.recipes.Size(); i++)
			{
				let r = data.recipes[i];
				if (r.output == cls && !p.KnowsRecipe(r)) p.LearnAtScreen(r);	// announced when its screen closes
			}
		}
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		Array<class<Inventory> > cls;
		Array<int> amt;
		for (int i = 0; i < contents.Size(); i++)
		{
			int idx = cls.Find(contents[i]);
			if (idx == cls.Size()) { cls.Push(contents[i]); amt.Push(1); }
			else amt[idx]++;
		}
		contents.Clear();
		ParseDrops(BreakDrops(), cls, amt);
		BreakApart(cls, amt, source);
	}
}

// ---------------------------------------------------------------------------
// LOBBY mechanical room: the elevators' emergency brake unit (the generator-on-a-skid
// model), 48 wide x 96 long (front = the actor's angle). The brake is engaged: the unit's
// drive gear's teeth are stripped, its hydraulic line has burst and its control panel spits sparks,
// so the elevator's floor buttons are locked out. Fitting Metal Cogs and Metal Tubing (a slot each,
// either order) gets it running and releases the brake
// (BrakeReleased). Not solid itself: two SurvTruckBlockers along its length give it a long
// footprint and forward use / the look prompt to it. Not breakable.
// ---------------------------------------------------------------------------
class SurvGenerator : SurvMachine
{
	const LENGTH = 96;
	const PANEL_Y = 76;		// model space: the open control panel (sparks come out of it)
	const PANEL_Z = 40;
	const RUN_DELAY = 70;	// tics of the start-up sound before the running loop

	bool running;
	int runLoopAt;
	bool tableHinted;		// the hint over the crafting table has been shown (SurvTableHint) ...
	SurvCraftingTable hintTable;	// ... over this one

	Default
	{
		Tag "Elevator Emergency Brake";
		Radius 24;
		Height 60;
		-SOLID
		+SURVMACHINE.LOCKSIN
		SurvMachine.Slots 2;
		SurvMachine.RequiredItems "SurvMetalCogs, SurvMetalTubing";
		SurvMachine.Prompt "Repair Emergency Brake";
	}
	States
	{
	Spawn:
		SVGN A -1;
		Stop;
	}

	// Is the elevator brake released (a brake unit in this map repaired and running, or its objective done:
	// the dev command complete_objective)?
	static bool BrakeReleased()
	{
		if (SurvObjectives.IsDone('fix_elevator_break')) return true;
		let it = ThinkerIterator.Create("SurvGenerator");
		SurvGenerator g;
		while (g = SurvGenerator(it.Next()))
		{
			if (g.running) return true;
		}
		return false;
	}

	override String GetPrompt() const { return running ? "Emergency Brake (released)" : prompt; }
	override double ReachRadius() const { return LENGTH / 2; }

	// The first look at it points out the table where its parts can be made.
	override bool Used(Actor user)
	{
		if (!Super.Used(user)) return false;
		if (!tableHinted && !running)
		{
			hintTable = SurvTableHint.Nearest(self);
			SurvTableHint.Show(hintTable, false);
		}
		tableHinted = true;
		return true;
	}

	override String Status() const
	{
		if (running) return "\cdRunning. The elevator brake is released.";
		if (contents.Size()) return "Brake still engaged: the elevators are locked. It still needs " .. PartNames(true) .. ".";
		return "Brake engaged: the elevators are locked. It needs " .. PartNames(true) .. ".";
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		A_StartSound(running ? "surv/genrun" : "surv/hum", CHAN_7, CHANF_LOOPING, running ? 0.6 : 0.35, ATTN_STATIC);
		for (int i = -1; i <= 1; i += 2)
		{
			let b = SurvTruckBlocker(Spawn("SurvTruckBlocker", (pos.xy + (cos(angle), sin(angle)) * (i * 24), pos.z)));
			if (b)
			{
				b.A_SetSize(26, 58);
				b.proxy = self;
			}
		}
	}

	override void OnInserted(SurvivorPlayer p, class<Inventory> cls)
	{
		if (contents.Size() < SlotCount())	// one part in, the other still missing
		{
			A_StartSound("surv/wrenchmetal", CHAN_6, 0, 0.7, ATTN_STATIC);
			p.Notify(GetDefaultByType(cls).GetTag() .. " fitted. The brake unit still needs " .. PartNames(true) .. ".");
			return;
		}
		running = true;
		A_StopSound(CHAN_7);
		A_StartSound("surv/genstart", CHAN_6, 0, 1.0, ATTN_STATIC);
		runLoopAt = level.maptime + RUN_DELAY;
		A_RemoveLight('SurvSpark');
		SurvObjectives.Complete(p, 'fix_elevator_break');	// its flashing icon is the only message
		SurvTableHint.Show(hintTable, true);		// the table has done its work here: take it along
	}

	override void Tick()
	{
		Super.Tick();
		if (IsFrozen()) return;
		if (running)
		{
			if (runLoopAt && level.maptime >= runLoopAt)
			{
				runLoopAt = 0;
				A_StartSound("surv/genrun", CHAN_7, CHANF_LOOPING, 0.6, ATTN_STATIC);
			}
			return;
		}
		if (Random[SurvSpark](0, 99) < 5) Sparks();
		else if (GetAge() % 4 == 0) A_RemoveLight('SurvSpark');
	}

	// World position of a model-space point (y along the length from the back, z up).
	Vector3 PanelPos()
	{
		return (pos.xy + (cos(angle), sin(angle)) * (PANEL_Y - LENGTH / 2) + (cos(angle - 90), sin(angle - 90)) * 24,
			pos.z + PANEL_Z);
	}

	void Sparks()
	{
		Vector3 at = PanelPos();
		Vector2 dir = (cos(angle - 90), sin(angle - 90));		// the panel faces the generator's right side
		for (int i = Random[SurvSpark](5, 10); i > 0; i--)
		{
			double s = FRandom[SurvSpark](1, 3);
			A_SpawnParticle(Random[SurvSpark](0, 1) ? Color(255, 210, 60) : Color(255, 255, 230),
				SPF_FULLBRIGHT, Random[SurvSpark](12, 26), 2, 0,
				at.x - pos.x, at.y - pos.y, at.z - pos.z,
				dir.x * s + FRandom[SurvSpark](-1, 1), dir.y * s + FRandom[SurvSpark](-1, 1), FRandom[SurvSpark](0.5, 2.5),
				0, 0, -0.25);
		}
		// a brief flash on the walls and floor (not on itself: a model takes the light as a whole)
		A_AttachLight('SurvSpark', DynamicLight.PointLight, Color(255, 200, 90), Random[SurvSpark](48, 80), 0,
			DynamicLight.LF_DONTLIGHTSELF | DynamicLight.LF_DONTLIGHTACTORS | DynamicLight.LF_ATTENUATE, (PANEL_Y - LENGTH / 2, 0, PANEL_Z));
		if (Random[SurvSpark](0, 2) == 0) A_StartSound("surv/spark", CHAN_AUTO, volume: 0.6, attenuation: ATTN_STATIC);
	}
}

// ---------------------------------------------------------------------------
// LOBBY break room: microwave on the counter (NOGRAVITY: its height comes from the map
// thing). Takes one food item that isn't in a metal can and cooks it (SurvConsumable.CooksInto: raw meat -> cooked meat) in
// COOK_TICS. Breakable: steel casing, circuit boards, wiring, the door's glass window,
// plastic keypad; spills what's inside.
// ---------------------------------------------------------------------------
class SurvMicrowave : SurvMachine
{
	const COOK_TICS = 6 * TICRATE;

	int cookTics;
	bool noPower;		// the map has none (SurvFacilityPower)

	Default
	{
		+SURVPROP.BREAKABLE
		Health 40;
		SurvProp.Drops "SurvScrapMetal 1-2, SurvElectronicScrap 2-3, SurvBrokenGlass 1, SurvPlasticScrap 1";
		SurvProp.DebrisColor "60 60 64";
		SurvProp.CrackFrames "AB";		// off, running
		SurvProp.CrackStart "C";
		Tag "Microwave";
		Radius 10;
		Height 12;
		-SOLID
		+NOGRAVITY
		SurvMachine.Prompt "Open Microwave";
	}
	States
	{
	Spawn:
		SVMW A -1;
		Stop;
	Cooking:		// lit window, display on (GLDEFS light)
		SVMW B -1;
		Stop;
	}

	override String Refuses(class<Inventory> cls) const
	{
		let food = (class<SurvConsumable>)(cls);
		let def = food ? GetDefaultByType(food) : null;
		if (!def || def.hungerGain <= 0) return "Only food goes in the microwave.";
		if (def.bMetal) return "Metal can or foil: that goes nowhere near a microwave.";
		return "";
	}

	// The item being cooked, if any.
	clearscope class<Inventory> CookResult() const
	{
		if (contents.Size() == 0) return null;
		let food = (class<SurvConsumable>)(contents[0]);
		return food ? GetDefaultByType(food).cooksInto : null;
	}

	override String Status() const
	{
		if (noPower && (contents.Size() == 0 || CookResult())) return "\cgNo power: it won't cook until this floor has some.";
		if (contents.Size() == 0) return "Put in food to cook it (nothing in a metal can).";
		if (CookResult()) return String.Format("\cfCooking... %d s", int(ceil((COOK_TICS - cookTics) / double(TICRATE))));
		return "\cdDone. Take it out.";
	}

	override void Tick()
	{
		Super.Tick();
		if (IsFrozen() || health <= 0) return;
		noPower = !SurvFacilityPower.MapPowered();
		let result = CookResult();
		if (result && !noPower)
		{
			if (cookTics == 0)
			{
				SetStateLabel("Cooking");
				A_StartSound("surv/mwhum", CHAN_7, CHANF_LOOPING, 0.5, ATTN_STATIC);
			}
			if (++cookTics >= COOK_TICS)
			{
				contents[0] = result;
				StopCooking();
				A_StartSound("surv/mwding", CHAN_6, 0, 0.8, ATTN_STATIC);
			}
		}
		else if (cookTics > 0) StopCooking();
	}

	void StopCooking()
	{
		cookTics = 0;
		A_StopSound(CHAN_7);
		SetStateLabel("Spawn");
	}
}
