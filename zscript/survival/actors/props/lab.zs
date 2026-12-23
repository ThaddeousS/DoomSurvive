// ATRIUM's laboratories: benches, instruments, machines and specimen tanks, and the pieces of the hall's glazed slope.
// 3D models in meshes/ (tools/make/make_props.py). Breakable for scrap, some searchable. Each breakable one is craftable too (its kit
// in craftable_props.zs): breaking one the map placed teaches the recipe (SurvBreakable.BreakKit); one a player placed gives its kit back.

// A searchable prop longer than it is deep (SurvWideBody, office.zs).
class SurvWideContainer : SurvContainer abstract
{
	mixin SurvWideBody;

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		SpawnBlockers();
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		RemoveBlockers();
		Super.Die(source, inflictor, dmgflags, MeansOfDeath);
	}
}

// Laboratory bench, 64 wide, 32 deep, a reagent shelf along its back. arg0: 1 = left in use (flasks, bottles, papers).
// Instruments stand on it at UDMF height 34 (over the floor): a swing hits them first, and they drop when it breaks.
class SurvLabBench : SurvWideProp
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 100;
		SurvProp.Drops "SurvScrapMetal 2-3, SurvPlasticScrap 1-2";
		SurvProp.DebrisColor "206 208 206";
		SurvProp.CrackFrames "AB";
		SurvProp.CrackStart "C";
		SurvWideProp.HalfWidth 32;
		Tag "Lab Bench";
		Radius 16;
		Height 34;
		RenderRadius 40;
	}
	States
	{
	Spawn:
		SVAL A -1;
		Stop;
	Used:
		SVAL B -1;
		Stop;
	}

	override State VariantState(int v) { return v == 1 ? ResolveState("Used") : null; }

	override String BreakDrops() { return args[0] == 1 ? drops .. ", SurvBrokenGlass 1-2" : drops; }

	// The nearest thing standing on the bench, if any.
	SurvProp OnTop()
	{
		SurvProp best = null;
		let it = BlockThingsIterator.Create(self, halfWidth);
		while (it.Next())
		{
			let p = SurvProp(it.thing);
			if (!p || p == self || p.health <= 0 || !p.bShootable || !p.bNoGravity) continue;
			if (abs(p.pos.z - pos.z - height) > 4 || Distance2D(p) >= halfWidth) continue;
			if (!best || Distance2D(p) < Distance2D(best)) best = p;
		}
		return best;
	}

	override int DamageMobj(Actor inflictor, Actor source, int damage, Name mod, int flags, double angle)
	{
		let top = IsMeleeHit(source) ? OnTop() : null;
		if (top) return top.DamageMobj(inflictor, source, damage, mod, flags, angle);
		return Super.DamageMobj(inflictor, source, damage, mod, flags, angle);
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		for (let top = OnTop(); top; top = OnTop()) top.bNoGravity = false;
		Super.Die(source, inflictor, dmgflags, MeansOfDeath);
	}
}

// What stands on a bench.
class SurvBenchInstrument : SurvProp abstract
{
	Default
	{
		+SURVPROP.BREAKABLE
		-SOLID
		+NOGRAVITY
		SurvProp.DebrisColor "210 210 208";
		SurvProp.CrackFrames "A";
		SurvProp.CrackStart "B";
	}
}

class SurvMicroscope : SurvBenchInstrument
{
	Default
	{
		Health 25;
		SurvProp.Drops "SurvScrapMetal 1, SurvBrokenGlass 1-2, SurvElectronicScrap 1";
		Tag "Microscope";
		Radius 6;
		Height 17;
	}
	States
	{
	Spawn:
		SVAM A -1;
		Stop;
	}
}

class SurvCentrifuge : SurvBenchInstrument
{
	Default
	{
		Health 35;
		SurvProp.Drops "SurvPlasticScrap 1, SurvElectronicScrap 1, SurvMetalCogs 1";
		Tag "Centrifuge";
		Radius 8;
		Height 11;
	}
	States
	{
	Spawn:
		SVAF A -1;
		Stop;
	}
}

// Dark while the map has no power (SurvFacilityPower): its class has an Off state.
mixin class SurvPoweredLook
{
	const POWER_CHECK = 17;		// tics between looks at the power
	bool off;

	void CheckPower()
	{
		if (health <= 0 || SurvFacilityPower.MapPowered() != off) return;
		off = !off;
		if (off) SetStateLabel("Off");
		else SetStateLabel("Spawn");
	}
}

// Server cabinet, its lights blinking away. Searched for its parts.
class SurvServerRack : SurvContainer
{
	mixin SurvPoweredLook;

	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 130;
		SurvContainer.Drops "SurvElectronicScrap 2-4, SurvScrapMetal 2-3";
		SurvContainer.DebrisColor "36 38 42";
		SurvContainer.CrackFrames "AH";		// on, off
		SurvContainer.CrackStart "B";
		Tag "Server Rack";
		Radius 14;
		Height 80;
		SurvContainer.LootTable "server_rack";
	}
	States
	{
	Spawn:
		SVAR A -1;
		Stop;
	Off:
		SVAR H -1;
		Stop;
	Searched:
		"####" "#" -1;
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

// Control console: two screens over a sloping panel. Its front is the side it is worked from.
class SurvLabConsole : SurvWideProp
{
	mixin SurvPoweredLook;

	Default
	{
		+SURVPROP.BREAKABLE
		Health 110;
		SurvProp.Drops "SurvElectronicScrap 2-4, SurvPlasticScrap 1-2, SurvScrapMetal 1-2, SurvBrokenGlass 1";
		SurvProp.DebrisColor "206 208 206";
		SurvProp.CrackFrames "AH";
		SurvProp.CrackStart "B";
		SurvWideProp.HalfWidth 28;
		Tag "Control Console";
		Radius 15;
		Height 48;
		RenderRadius 36;
	}
	States
	{
	Spawn:
		SVAC A -1;
		Stop;
	Off:
		SVAC H -1;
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

class SurvFumeHood : SurvWideContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 120;
		SurvContainer.Drops "SurvScrapMetal 2-3, SurvBrokenGlass 2-3";
		SurvContainer.DebrisColor "206 204 198";
		SurvContainer.CrackFrames "A";
		SurvContainer.CrackStart "B";
		SurvWideContainer.HalfWidth 24;
		Tag "Fume Hood";
		Radius 15;
		Height 90;
		RenderRadius 32;
		SurvContainer.LootTable "fume_hood";
	}
	States
	{
	Spawn:
	Searched:
		SVAH A -1;
		Stop;
	}
}

class SurvGasCylinders : SurvWideProp
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 90;
		SurvProp.Drops "SurvScrapMetal 3-5, SurvMetalCogs 1";
		SurvProp.DebrisColor "120 124 120";
		SurvProp.CrackFrames "A";
		SurvProp.CrackStart "B";
		SurvWideProp.HalfWidth 17;
		Tag "Gas Cylinders";
		Radius 9;
		Height 56;
	}
	States
	{
	Spawn:
		SVAG A -1;
		Stop;
	}
}

// Mass spectrometer: worth taking apart.
class SurvAnalyzer : SurvWideContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 140;
		SurvContainer.Drops "SurvElectronicScrap 2-3, SurvScrapMetal 2-3, SurvPlasticScrap 1-2";
		SurvContainer.DebrisColor "200 200 200";
		SurvContainer.CrackFrames "A";
		SurvContainer.CrackStart "B";
		SurvWideContainer.HalfWidth 26;
		Tag "Analyzer";
		Radius 15;
		Height 50;
		RenderRadius 36;
		SurvContainer.LootTable "analyzer";
	}
	States
	{
	Spawn:
	Searched:
		SVAZ A -1;
		Stop;
	}
}

class SurvChemCabinet : SurvWideContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 80;
		SurvContainer.Drops "SurvBrokenGlass 2-4, SurvScrapMetal 1-2";
		SurvContainer.DebrisColor "210 208 200";
		SurvContainer.CrackFrames "A";
		SurvContainer.CrackStart "B";
		SurvWideContainer.HalfWidth 18;
		Tag "Chemical Cabinet";
		Radius 9;
		Height 76;
		SurvContainer.LootTable "chem_cabinet";
	}
	States
	{
	Spawn:
	Searched:
		SVAB A -1;
		Stop;
	}
}

// Examination table with straps on it. Its length lies across its front.
class SurvExamTable : SurvWideProp
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 80;
		SurvProp.Drops "SurvScrapMetal 1-3, SurvFiberScrap 1-3";
		SurvProp.DebrisColor "60 60 64";
		SurvProp.CrackFrames "A";
		SurvProp.CrackStart "B";
		SurvWideProp.HalfWidth 36;
		Tag "Examination Table";
		Radius 15;
		Height 28;
		RenderRadius 44;
	}
	States
	{
	Spawn:
		SVAX A -1;
		Stop;
	}
}

// Too heavy to break: an industrial arm on its base, and a ring scanner with its bed reaching out of the front.
class SurvRobotArm : SurvProp
{
	Default
	{
		Tag "Robot Arm";
		Radius 20;
		Height 98;
		RenderRadius 48;
	}
	States
	{
	Spawn:
		SVAO A -1;
		Stop;
	}
}

class SurvScanner : SurvProp
{
	Default
	{
		Tag "Ring Scanner";
		Radius 42;
		Height 92;
		RenderRadius 60;
	}
	States
	{
	Spawn:
		SVAQ A -1;
		Stop;
	}
}

// A tank of glowing fluid with something grown in it, on cells of its own (it glows without the facility's power too).
// Smashing it bursts the glass: the fluid and shards fly, the light goes out, and the thing lies in the drained base.
// arg0: 1 = burst long ago, in the battle.
class SurvSpecimenTank : SurvProp
{
	const FLUID_LO = 14;
	const FLUID_HI = 82;

	SurvTankGlass glass;

	Default
	{
		+SURVPROP.BREAKABLE
		Health 50;
		SurvProp.Drops "SurvBrokenGlass 2-4, SurvChemicals 1-2";
		SurvProp.DebrisColor "190 224 208";
		SurvProp.BreakSound "surv/tankburst";
		Tag "Specimen Tank";
		Radius 18;
		Height 96;
	}
	States
	{
	Spawn:
		SVAJ A -1;
		Stop;
	Drained:
		SVAJ B -1;
		Stop;
	}

	override State VariantState(int v) { return v == 1 ? ResolveState("Drained") : null; }

	override void OnDestroy()		// the rift's run director clears whole maps: its glass goes with it
	{
		if (glass) glass.Destroy();
		Super.OnDestroy();
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		glass = SurvTankGlass(Spawn("SurvTankGlass", pos));
		if (!glass) return;
		glass.angle = angle;
		if (args[0] != 1) return;
		bShootable = false;
		glass.SetStateLabel("Broken");
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		Array<class<Inventory> > cls;
		Array<int> amt;
		ParseDrops(BreakDrops(), cls, amt);
		if (placedByPlayer)			// a player's tank comes apart whole: its kit back, no drained base left
		{
			if (glass) glass.Destroy();
			BreakApart(cls, amt, source);
			return;
		}
		BreakKit(cls, amt, source);
		for (int i = 0; i < cls.Size(); i++) SpawnDrop(cls[i], amt[i]);
		A_StartSound(breakSound, CHAN_BODY);
		for (int i = 0; i < 70; i++)		// the fluid
		{
			double a = frandom[pbreak](0, 360);
			A_SpawnParticle(Color(random[pbreak](70, 130), 235, random[pbreak](140, 180)), SPF_FULLBRIGHT, random[pbreak](18, 34), frandom[pbreak](2, 5), 0,
				cos(a) * 16, sin(a) * 16, frandom[pbreak](FLUID_LO, FLUID_HI), cos(a) * frandom[pbreak](1, 4), sin(a) * frandom[pbreak](1, 4),
				frandom[pbreak](-1, 2), 0, 0, -0.35, 0.9);
		}
		for (int i = 0; i < 40; i++)		// the glass
		{
			double a = frandom[pbreak](0, 360);
			A_SpawnParticle(debrisColor, 0, random[pbreak](25, 45), frandom[pbreak](1, 3), 0,
				cos(a) * 17, sin(a) * 17, frandom[pbreak](FLUID_LO, FLUID_HI), cos(a) * frandom[pbreak](1, 5), sin(a) * frandom[pbreak](1, 5),
				frandom[pbreak](0, 3), 0, 0, -0.35);
		}
		bShootable = false;			// the base and cap stay, still solid
		if (glass) glass.SetStateLabel("Broken");
		SetStateLabel("Drained");
	}
}

class SurvTankGlass : Actor
{
	Default
	{
		RenderStyle "Translucent";
		Alpha 0.42;
		Radius 8;
		Height 8;
		RenderRadius 24;
		+NOINTERACTION
		+NOGRAVITY
		+NOBLOCKMAP
		+NOTONAUTOMAP
	}
	States
	{
	Spawn:
		SVAU A -1;
		Stop;
	Broken:
		SVAU B -1;
		Stop;
	}
}

// --- the glazed slope --------------------------------------------------------------------------
// One piece of ATRIUM's slope (props_exact.py glazing), at its lower edge on the map's sloped sky ceiling, facing the hall.
// Drawing only: that ceiling is the collision. arg0 (kind): 0 a band of glass, 256 wide, 1 the same with panes shot out,
// 2 the concrete beam between two bands, 3 the short glass band at the top, 4 / 5 a quarter of a big rib (leaning to its
// right / left seen from the hall).
class SurvAtriumGlazing : Actor
{
	enum EKind { KIND_GLASS, KIND_SHOT, KIND_BEAM, KIND_TOP, KIND_RIB_R, KIND_RIB_L }

	Default
	{
		Radius 8;
		Height 8;
		RenderRadius 450;
		+NOINTERACTION
		+NOGRAVITY
		+NOBLOCKMAP
		+NOTONAUTOMAP
	}
	States
	{
	Spawn:
		SVGZ ABCDE -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		static const int FRAMES[] = { 0, 0, 1, 2, 3, 4 };
		int kind = clamp(args[0], 0, FRAMES.Size() - 1);
		frame = FRAMES[kind];
		if (kind > KIND_TOP || kind == KIND_BEAM) return;
		let pane = Spawn("SurvGlazePane", pos);
		if (!pane) return;
		pane.angle = angle;
		pane.frame = kind == KIND_GLASS ? 0 : kind == KIND_SHOT ? 1 : 2;
	}
}

class SurvGlazePane : SurvGlassPane
{
	Default
	{
		Alpha 0.16;
		RenderRadius 450;
	}
	States
	{
	Spawn:
		SVGX ABC -1;
		Stop;
	}
}
