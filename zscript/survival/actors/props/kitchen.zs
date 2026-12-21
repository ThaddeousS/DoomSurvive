// Employee break room behind LOBBY's front desk: a kitchen counter run with a sink, a
// microwave and a fridge, a table with chairs. All 3D model props (meshes/,
// tools/make/make_models.py); arg0 picks a variant (SurvProp).

// Square break-room table (48x48), a few mugs and papers left on it. Breakable:
// laminated particleboard top (wood scrap, plastic), steel pedestal. A player-placed
// table returns its kit when broken; the map-placed table keeps its salvage drops.
class SurvBreakTable : SurvProp
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 70;
		SurvProp.Drops "SurvWoodScrap 2-4, SurvPlasticScrap 1, SurvScrapMetal 1";
		SurvProp.DebrisColor "186 176 152";
		SurvProp.CrackFrames "A";
		SurvProp.CrackStart "B";
		Tag "Break Room Table";
		Radius 24;
		Height 30;
	}
	States
	{
	Spawn:
		SVBT A -1;
		Stop;
	}

	override String BreakDrops()
	{
		return placedByPlayer ? drops .. ", SurvBreakTableKit 1" : drops;
	}
}

// Plastic stacking chair; the front faces the actor's angle. arg0: 1 = knocked over.
// Breakable: plastic shell on steel legs. A player-placed chair returns its kit.
class SurvKitchenChair : SurvSeat
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 40;
		SurvProp.Drops "SurvPlasticScrap 1-2, SurvScrapMetal 1";
		SurvProp.DebrisColor "176 84 52";
		SurvProp.CrackFrames "AB";
		SurvProp.CrackStart "C";
		Tag "Plastic Chair";
		Radius 8;
		Height 32;		// the whole chair: as a 18-high seat it would be a step up onto the table
	}
	States
	{
	Spawn:
		SVKC A -1;
		Stop;
	Tipped:
		SVKC B -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Tipped");
		return null;
	}
	override bool CanSit() const { return args[0] != 1; }

	override String BreakDrops()
	{
		return placedByPlayer ? drops .. ", SurvKitchenChairKit 1" : drops;
	}
}

// One 32-unit segment of the kitchen counter (cupboard doors under a drawer row, dark
// worktop); segments side by side make the run, back against the wall. arg0: 1 = the sink.
// Breakable: particleboard carcass (wood scrap), laminate worktop (plastic), steel pulls and
// hinges; the sink segment adds its steel basin and tap.
class SurvKitchenCounter : SurvProp
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 100;
		SurvProp.Drops "SurvWoodScrap 2-4, SurvPlasticScrap 1, SurvScrapMetal 1";
		SurvProp.DebrisColor "150 130 100";
		SurvProp.CrackFrames "AB";
		SurvProp.CrackStart "C";
		Tag "Counter";
		Radius 15;
		Height 36;
	}
	States
	{
	Spawn:
		SVKN A -1;
		Stop;
	Sink:
		SVKN B -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Sink");
		return null;
	}
	override String BreakDrops()
	{
		if (args[0] == 1) return drops .. ", SurvScrapMetal 2";
		return drops;
	}

	// A swing at the microwave standing on this segment hits the segment's box first:
	// the microwave takes it (and breaks first).
	override int DamageMobj(Actor inflictor, Actor source, int damage, Name mod, int flags, double angle)
	{
		if (IsMeleeHit(source))
		{
			let it = BlockThingsIterator.Create(self, radius + 16);
			while (it.Next())
			{
				let mw = SurvMicrowave(it.thing);
				if (mw && mw.health > 0 && mw.bShootable && Distance2D(mw) < radius + 4)
					return mw.DamageMobj(inflictor, source, damage, mod, flags, angle);
			}
		}
		return Super.DamageMobj(inflictor, source, damage, mod, flags, angle);
	}
}

// A counter segment that can be searched (looks like the others until its drawer is out).
// Breakable: the counter's carcass and worktop, plus its drawer's steel runners; spills
// what's inside.
class SurvKitchenCabinet : SurvContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 100;
		SurvContainer.Drops "SurvWoodScrap 2-4, SurvPlasticScrap 1, SurvScrapMetal 1-2";
		SurvContainer.DebrisColor "150 130 100";
		SurvContainer.CrackFrames "AB";
		SurvContainer.CrackStart "C";
		Tag "Kitchen Cupboard";
		Radius 15;
		Height 36;
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "kitchen";
	}
	States
	{
	Spawn:
		SVKB A -1;
		Stop;
	Searched:		// drawer pulled out
		SVKB B -1;
		Stop;
	}
}

// Fridge, back against the wall. Searched: door swung open.
class SurvFridge : SurvContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 120;
		SurvContainer.Drops "SurvScrapMetal 2-3, SurvElectronicScrap 2, SurvPlasticScrap 1-2, SurvBrokenGlass 1";
		SurvContainer.DebrisColor "214 212 204";
		SurvContainer.CrackFrames "AB";
		SurvContainer.CrackStart "C";
		Tag "Fridge";
		Radius 15;
		Height 72;
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "fridge";
	}

	override String BreakDrops()
	{
		return placedByPlayer ? drops .. ", SurvFridgeKit 1" : drops;
	}

	States
	{
	Spawn:
		SVFR A -1;
		Stop;
	Searched:
		SVFR B -1;
		Stop;
	}
}
