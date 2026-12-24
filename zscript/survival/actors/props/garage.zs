// BASEMENT01's parking garage (after references/garage/entrance.jpg: its look only): parked cars,
// the pay station, hanging direction signs, railings, bollards, fluorescent tube fixtures, the
// ventilation hum and the jammed exit shutter. 3D models in meshes/ (tools/make/make_props.py).

// A car left in a parking bay. arg0 the body: 0 two door coupe, 1 compact saloon, 2 long saloon (made-up
// designs, no badges); arg1 its paint: 0 white, 1 blue, 2 red, 3 gray, 4 black. Searchable (loot "car"): glovebox, boot, seats. Not solid
// itself: a square box can't cover a long car at an angle, so it spawns three SurvTruckBlockers along
// its length that pass use and the look prompt on to it.
class SurvParkedCar : SurvContainer
{
	static const int LENGTHS[] = { 160, 168, 176 };	// per arg0 (props_scans CAR_BODIES)
	const COLOURS = 5;								// per arg1 (props_scans CAR_COLOURS)
	const HALF_W = 33;
	Array<Actor> blockers;
	const CAR_H = 52;

	Default
	{
		Tag "Car";
		Radius 33;
		Height 52;
		-SOLID
		+NOBLOCKMAP
		SurvContainer.LootTable "car";
	}
	States
	{
	Spawn:
	Searched:
		SVCV A -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		double length = LENGTHS[clamp(args[0], 0, 2)];
		for (int i = -1; i <= 1; i++)		// both ends and the middle: no gap a player fits through
		{
			Vector2 at = pos.xy + (cos(angle), sin(angle)) * (i * (length / 2 - HALF_W));
			let b = SurvTruckBlocker(Spawn("SurvTruckBlocker", (at, pos.z)));
			if (!b) continue;
			b.A_SetSize(HALF_W, CAR_H);
			b.proxy = self;
			blockers.Push(b);
		}
	}

	// The rift's run director clears whole maps: the blockers go with the car.
	override void OnDestroy()
	{
		for (int i = 0; i < blockers.Size(); i++) if (blockers[i]) blockers[i].Destroy();
		Super.OnDestroy();
	}

	override void Tick()
	{
		Super.Tick();
		frame = clamp(args[0], 0, 2) * COLOURS + clamp(args[1], 0, COLOURS - 1);	// body and paint, in whatever state
	}
}

// A parking pay machine (searchable, loot "pay_station": coins are no use, its parts are).
class SurvPayStation : SurvContainer
{
	Default
	{
		// Breakable: steel cabinet, screen, card reader and ticket printer; spills its contents
		+SURVCONTAINER.BREAKABLE
		Health 120;
		SurvContainer.Drops "SurvScrapMetal 2-3, SurvElectronicScrap 1-2, SurvPlasticScrap 1, SurvBrokenGlass 1";
		SurvContainer.DebrisColor "90 96 104";
		SurvContainer.CrackFrames "A";
		SurvContainer.CrackStart "B";
		Tag "Pay Station";
		Radius 12;
		Height 60;
		SurvContainer.LootTable "pay_station";
	}
	States
	{
	Spawn:
	Searched:
		SVPY A -1;
		Stop;
	}
}

// A direction sign on two rods from the ceiling (lettering on both faces; the back has its
// arrows swapped, so they point the same way in the world). arg0: 0 ELEVATORS ^, 1 < PARKING,
// 2 PARKING >, 3 EXIT ^, 4 OFFICE, 5 LEVEL B1. Hangs itself under the ceiling.
class SurvHangingSign : SurvProp
{
	const MODEL_H = 43.2;		// 36 units of model, drawn 1.2 times as tall

	Default
	{
		Tag "Sign";
		Radius 16;
		Height 43;
		-SOLID
		+NOGRAVITY
		+NOBLOCKMAP
	}
	States
	{
	Spawn:
		SVHS A -1;
		Stop;
	Parking1:
		SVHS B -1;
		Stop;
	Parking2:
		SVHS C -1;
		Stop;
	Exit:
		SVHS D -1;
		Stop;
	Office:
		SVHS E -1;
		Stop;
	Level:
		SVHS F -1;
		Stop;
	Stairs:
		SVHS G -1;
		Stop;
	StairsUp:
		SVHS H -1;
		Stop;
	Power:
		SVHS I -1;
		Stop;
	Labs:
		SVHS J -1;
		Stop;
	Level3:
		SVHS K -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Parking1");
		if (v == 2) return ResolveState("Parking2");
		if (v == 3) return ResolveState("Exit");
		if (v == 4) return ResolveState("Office");
		if (v == 5) return ResolveState("Level");
		if (v == 6) return ResolveState("Stairs");
		if (v == 7) return ResolveState("StairsUp");
		if (v == 8) return ResolveState("Power");
		if (v == 9) return ResolveState("Labs");
		if (v == 10) return ResolveState("Level3");
		return null;
	}
	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		SetOrigin((pos.xy, ceilingz - MODEL_H), false);
	}
}

// 64 units of yellow pipe railing (the elevator landing's edge). Drawing only: the map's
// blocking line under it is the collision.
class SurvRailing : SurvProp
{
	Default
	{
		Tag "Railing";
		Radius 16;
		Height 36;
		-SOLID
		+NOBLOCKMAP
	}
	States
	{
	Spawn:
		SVRL A -1;
		Stop;
	}
}

// A steel handrail along a stair wall, one flight long (BASEMENT01's stairwell). Its back at its position, the
// middle on the steps' nosing line; arg0 0 = the high end on its right seen from the front, 1 = on its left.
// arg0 2 / 3: the same, a free-standing railing with posts for a flight's open side (OFFICE's stairwell; the map's
// blocking line beside it is the collision); 4: half a flight's length of it, level, for a landing's edge.
// Drawing only.
class SurvStairRail : SurvProp
{
	Default
	{
		Tag "Handrail";
		Radius 2;
		Height 40;
		RenderRadius 96;	// the model reaches 74 either way: drawn when any of that is seen, not only its middle
		-SOLID
		+NOGRAVITY
		+NOBLOCKMAP
	}
	States
	{
	Spawn:
		SVHR A -1;
		Stop;
	Mirrored:
		SVHR B -1;
		Stop;
	Open:
		SVHR C -1;
		Stop;
	OpenMirrored:
		SVHR D -1;
		Stop;
	Landing:
		SVHR E -1;
		Stop;
	}
	override State VariantState(int v)
	{
		switch (v)
		{
		case 1:	return ResolveState("Mirrored");
		case 2:	return ResolveState("Open");
		case 3:	return ResolveState("OpenMirrored");
		case 4:	return ResolveState("Landing");
		}
		return null;
	}
}

// One of the generators in BASEMENT01's power room: the elevator brake unit's model (SVGN), solid through two blockers
// along its length (they forward use and the look prompt to it) like SurvGenerator. Not a SurvGenerator: any of those in
// a map engages the elevator brake there (SurvGenerator.BrakeReleased). arg0: 0 stopped, 1 running (its loop, a green
// panel lamp), 2 smoking (dark smoke from its top: wrecked, use only says so), 3 sparking (SurvGenerator's sparks from
// its panel). Stopped and sparking ones are repaired like the brake unit: a machine screen with two part slots
// (REPAIR_STOPPED / REPAIR_SPARKING), the parts stay in, and once both are fitted it starts and runs (Repaired). The
// SurvElectricalBox's pilot lamp for it turns green (IsRunning).
class SurvPowerGenerator : SurvMachine
{
	const LENGTH = 96;
	const STOPPED = 0;
	const RUNNING = 1;
	const SMOKING = 2;
	const SPARKING = 3;
	const SMOKE_EVERY = 3;		// tics between puffs
	const SMOKE_TOP = 62;		// where the smoke comes out, over its floor
	const LAMP_COLOR = 0x50ff70;
	const RUN_DELAY = 70;		// tics of the start-up sound before the running loop
	const REPAIR_STOPPED = "SurvMetalCogs, SurvMetalTubing";	// a stripped drive gear, a burst fuel line
	const REPAIR_SPARKING = "SurvWiring, SurvMetalCogs";		// burnt-out wiring, a stripped gear

	int mode;			// STOPPED .. SPARKING, from arg0; RUNNING once repaired
	Array<Actor> blockers;
	int runLoopAt;
	TextureID smoke;

	Default
	{
		Tag "Generator";
		Radius 24;
		Height 60;
		-SOLID
		+SURVMACHINE.LOCKSIN
		SurvMachine.Slots 2;
		SurvMachine.Prompt "Repair Generator";
	}
	States
	{
	Spawn:
		SVGN A -1;
		Stop;
	}

	clearscope bool IsRunning() const { return mode == RUNNING; }

	override String GetPrompt() const
	{
		if (mode == RUNNING) return "Generator (running)";
		if (mode == SMOKING) return "Inspect Generator";
		return prompt;
	}

	override double ReachRadius() const { return LENGTH / 2; }

	override String Status() const
	{
		if (mode == RUNNING) return "\cdRunning.";
		String why = mode == SPARKING ? "Its wiring has burnt out and the panel spits sparks." : "It has seized: the drive gear is stripped.";
		if (contents.Size()) return "Still dead. It still needs " .. PartNames(true) .. ".";
		return why .. " It needs " .. PartNames(true) .. ".";
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p) return false;
		if (mode == SMOKING)
		{
			p.Notify("\cgThis generator is wrecked: its engine has burnt out and the casing is split. It can't be repaired.");
			return true;
		}
		if (mode == RUNNING && !contents.Size())
		{
			p.Notify("This generator is running.");
			return true;
		}
		return Super.Used(user);
	}

	override void OnDestroy()		// the rift's run director clears whole maps: the blockers go with it
	{
		for (int i = 0; i < blockers.Size(); i++) if (blockers[i]) blockers[i].Destroy();
		Super.OnDestroy();
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		mode = args[0];
		requiredItems = mode == SPARKING ? REPAIR_SPARKING : REPAIR_STOPPED;
		for (int i = -1; i <= 1; i += 2)
		{
			let b = SurvTruckBlocker(Spawn("SurvTruckBlocker", (pos.xy + (cos(angle), sin(angle)) * (i * 24), pos.z)));
			if (b)
			{
				b.A_SetSize(26, 58);
				b.proxy = self;
				blockers.Push(b);
			}
		}
		if (mode == RUNNING) StartRunning();
		smoke = TexMan.CheckForTexture("SVSMA0", TexMan.Type_Any);
	}

	void StartRunning()
	{
		A_StartSound("surv/genrun", CHAN_7, CHANF_LOOPING, 0.5, ATTN_STATIC);
		A_AttachLight('SurvGenLamp', DynamicLight.PointLight, LAMP_COLOR, 28, 0,
			DynamicLight.LF_DONTLIGHTSELF | DynamicLight.LF_DONTLIGHTACTORS | DynamicLight.LF_ATTENUATE,
			(SurvGenerator.PANEL_Y - LENGTH / 2, -24, SurvGenerator.PANEL_Z));
	}

	override void OnInserted(SurvivorPlayer p, class<Inventory> cls)
	{
		if (contents.Size() < SlotCount())	// one part in, the other still missing
		{
			A_StartSound("surv/wrenchmetal", CHAN_6, 0, 0.7, ATTN_STATIC);
			p.Notify(GetDefaultByType(cls).GetTag() .. " fitted. The generator still needs " .. PartNames(true) .. ".");
			return;
		}
		mode = RUNNING;
		A_RemoveLight('SurvSpark');
		A_StartSound("surv/genstart", CHAN_6, 0, 1.0, ATTN_STATIC);
		runLoopAt = level.maptime + RUN_DELAY;
		p.Notify("The generator coughs, catches and settles into a steady drone.");
		SurvFacilityPower.GeneratorRepaired(p);		// the key readers upstairs run off these
	}

	override void Tick()
	{
		Super.Tick();
		if (IsFrozen()) return;
		if (runLoopAt && level.maptime >= runLoopAt)
		{
			runLoopAt = 0;
			StartRunning();
		}
		if (mode == SPARKING)
		{
			if (Random[SurvSpark](0, 99) < 5) Sparks();
			else if (GetAge() % 4 == 0) A_RemoveLight('SurvSpark');
		}
		else if (mode == SMOKING && GetAge() % SMOKE_EVERY == 0)
		{
			// fullbright in a fixed dim grey: lit by the dark room it would be all but black against the walls
			A_SpawnParticleEx(Color(104, 100, 96), smoke, STYLE_Translucent, SPF_ROLL | SPF_FULLBRIGHT, Random[SurvSmoke](110, 150),
				FRandom[SurvSmoke](30, 48), 0,
				FRandom[SurvSmoke](-10, 10), FRandom[SurvSmoke](-6, 6), SMOKE_TOP,
				FRandom[SurvSmoke](-0.15, 0.15), FRandom[SurvSmoke](-0.15, 0.15), FRandom[SurvSmoke](0.5, 0.9),
				startalphaf: 0.7, fadestepf: -1, sizestep: 0.5, startroll: FRandom[SurvSmoke](0, 360),
				rollvel: FRandom[SurvSmoke](-1.5, 1.5));
		}
	}

	// SurvGenerator's sparks, from the same panel (model space: PANEL_Y along the length, on its right side).
	void Sparks()
	{
		Vector3 at = (pos.xy + (cos(angle), sin(angle)) * (SurvGenerator.PANEL_Y - LENGTH / 2)
			+ (cos(angle - 90), sin(angle - 90)) * 24, pos.z + SurvGenerator.PANEL_Z);
		Vector2 dir = (cos(angle - 90), sin(angle - 90));
		for (int i = Random[SurvSpark](5, 10); i > 0; i--)
		{
			double s = FRandom[SurvSpark](1, 3);
			A_SpawnParticle(Random[SurvSpark](0, 1) ? Color(255, 210, 60) : Color(255, 255, 230),
				SPF_FULLBRIGHT, Random[SurvSpark](12, 26), 2, 0,
				at.x - pos.x, at.y - pos.y, at.z - pos.z,
				dir.x * s + FRandom[SurvSpark](-1, 1), dir.y * s + FRandom[SurvSpark](-1, 1), FRandom[SurvSpark](0.5, 2.5),
				0, 0, -0.25);
		}
		A_AttachLight('SurvSpark', DynamicLight.PointLight, Color(255, 200, 90), Random[SurvSpark](48, 80), 0,
			DynamicLight.LF_DONTLIGHTSELF | DynamicLight.LF_DONTLIGHTACTORS | DynamicLight.LF_ATTENUATE,
			(SurvGenerator.PANEL_Y - LENGTH / 2, 0, SurvGenerator.PANEL_Z));
		if (Random[SurvSpark](0, 2) == 0) A_StartSound("surv/spark", CHAN_AUTO, volume: 0.6, attenuation: ATTN_STATIC);
	}
}

// A big electrical cabinet against a wall (BASEMENT01's power room), its back 8 behind its position, conduits
// running from its top up the wall into the ceiling (the model reaches 224 up: rooms that tall). Six pilot lamps
// (SurvBoxLamps in the bezels on its right door), one per SurvPowerGenerator within GEN_RANGE: the top row the
// generators on its left seen from the front, the bottom row those on its right, each row left to right (as seen from the front); red, green
// while that generator runs. arg0 1: also a conduit along the floor from each of the room's six generators into its
// sides. Solid; drawing only.
class SurvElectricalBox : SurvProp
{
	const GEN_RANGE = 512;
	const LAMP_CHECK = 17;		// tics between lamp updates
	static const double LAMP_X[] = { 12, 19.5, 27 };	// model space, as props_exact LAMPS
	static const double LAMP_Y[] = { 64, 58 };

	Array<SurvPowerGenerator> gens;		// one per lamp (null = none)
	Array<SurvBoxLamp> lamps;

	Default
	{
		Tag "Electrical Cabinet";
		Radius 30;
		Height 90;
		RenderRadius 288;	// variant 1's conduits reach 250 out along the wall
	}
	States
	{
	Spawn:
		SVEQ A -1;
		Stop;
	Feeds:		// arg0 1: with BASEMENT01's power room conduits from the generators (props_exact power_feeds)
		SVEQ B -1;
		Stop;
	}
	override State VariantState(int v) { return v == 1 ? ResolveState("Feeds") : null; }

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		Vector2 right = (-sin(angle), cos(angle));		// model +x: the viewer's right, seen from the front
		// the generators either side, each side ordered left to right as seen from the front
		Array<SurvPowerGenerator> leftGens, rightGens;
		Array<double> leftX, rightX;
		let it = BlockThingsIterator.Create(self, GEN_RANGE);
		while (it.Next())
		{
			let g = SurvPowerGenerator(it.thing);
			if (!g || Distance2D(g) > GEN_RANGE) continue;
			double x = (g.pos.xy - pos.xy) dot right;
			if (x < 0) AddSorted(leftGens, leftX, g, x);
			else AddSorted(rightGens, rightX, g, x);
		}
		for (int row = 0; row < 2; row++)
		{
			for (int col = 0; col < 3; col++)
			{
				SurvPowerGenerator g = null;
				if (row == 0 && col < leftGens.Size()) g = leftGens[col];
				if (row == 1 && col < rightGens.Size()) g = rightGens[col];
				gens.Push(g);
				Vector3 at = (pos.xy + right * LAMP_X[col], pos.z + LAMP_Y[row]);
				let l = SurvBoxLamp(Spawn("SurvBoxLamp", at));
				if (l) l.angle = angle;
				lamps.Push(l);
			}
		}
		UpdateLamps();
	}

	override void OnDestroy()		// the rift's run director clears whole maps: the lamps go with it
	{
		for (int i = 0; i < lamps.Size(); i++) if (lamps[i]) lamps[i].Destroy();
		Super.OnDestroy();
	}

	static void AddSorted(out Array<SurvPowerGenerator> gs, out Array<double> xs, SurvPowerGenerator g, double x)
	{
		int at = 0;
		while (at < xs.Size() && xs[at] < x) at++;
		gs.Insert(at, g);
		xs.Insert(at, x);
	}

	override void Tick()
	{
		Super.Tick();
		if (GetAge() % LAMP_CHECK == 0) UpdateLamps();
	}

	void UpdateLamps()
	{
		for (int i = 0; i < lamps.Size(); i++)
		{
			if (lamps[i]) lamps[i].frame = gens[i] && gens[i].IsRunning() ? 1 : 0;
		}
	}
}

// One of the electrical box's pilot lamps: a glowing lens (SVEK, frame A red / B green, set by its box), standing in
// front of its bezel (the model sits 8.8 out from the box's position, along the box's angle).
class SurvBoxLamp : Actor
{
	Default
	{
		Radius 1;
		Height 2;
		+NOGRAVITY
		+NOBLOCKMAP
		+NOINTERACTION
		+DONTSPLASH
	}
	States
	{
	Spawn:
		SVEK A -1;
		Stop;
	Green:
		SVEK B -1;
		Stop;
	}
}

// A yellow steel bollard.
class SurvBollard : SurvProp
{
	Default
	{
		Tag "Bollard";
		Radius 5;
		Height 36;
	}
	States
	{
	Spawn:
		SVBL A -1;
		Stop;
	}
}

// A fluorescent batten fixture under the ceiling with its light (a SurvCeilingLight: arg1
// mode; flickering ones are shot up: one tube gone, the housing bent).
class SurvTubeLight : SurvCeilingLight
{
	const MODEL_H = 4.8;		// 4 units of model, drawn 1.2 times as tall

	Default
	{
		Radius 26;
		Height 5;
		RenderStyle "Normal";
	}
	States
	{
	Spawn:
		SVTL A -1;
		Stop;
	Off:
		SVTL B -1;
		Stop;
	ShotLit:
		SVTL C -1;
		Stop;
	ShotOff:
		SVTL D -1;
		Stop;
	}

	override Color LightColor() const { return Color(226, 238, 255); }

	override void Place()
	{
		SetOrigin((pos.xy, ceilingz - MODEL_H), false);
	}

	override double LightDrop() const
	{
		return pos.z - min(ceilingz - MODEL_H - 4, floorz + MAX_HANG);
	}

	override void LightChanged(bool on)
	{
		bool shot = args[1] == MODE_FLICKER;
		if (shot) SetState(on ? FindState('ShotLit') : FindState('ShotOff'));
		else SetState(on ? FindState('Spawn') : FindState('Off'));
	}
}

// A looping background sound where it stands (arg0: 0 the garage's ventilation hum).
class SurvAmbience : Actor
{
	static const Sound SOUNDS[] = { "surv/garagehum", "surv/atriumair", "surv/labhum" };

	Default
	{
		+NOINTERACTION
		+NOBLOCKMAP
		+NOGRAVITY
		+NOTONAUTOMAP
		RenderStyle "None";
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
		A_StartSound(SOUNDS[clamp(args[0], 0, SOUNDS.Size() - 1)], CHAN_BODY, CHANF_LOOPING, 0.7, 1.4);
	}
}

// The garage's vehicle exit, a steel roller shutter (the wall texture), jammed: using it only
// tells so. An invisible box in front of it.
class SurvJammedShutter : SurvDeadFixture
{
	Default
	{
		Tag "Roller Shutter";
		Radius 48;
		Height 96;
		-SOLID
		+NOGRAVITY
		RenderStyle "None";
		SurvDeadFixture.Prompt "Open Shutter";
		SurvDeadFixture.UseMessage "The shutter won't budge. Something heavy has buckled it from the outside.";
	}
	States
	{
	Spawn:
		TNT1 A -1;
		Stop;
	}
	override bool Used(Actor user)
	{
		A_StartSound("surv/locked", CHAN_AUTO);
		return Super.Used(user);
	}
}
