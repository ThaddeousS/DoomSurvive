// LOBBY's mechanical / janitor room (behind a locked steel swing door off the lobby):
// the elevators' wrecked emergency brake unit (spits sparks), lockers, janitorial gear.
// All 3D model props (meshes/, tools/make/make_models.py).

// Janitor's cart: grey plastic frame, a yellow trash bag at one end, spray bottles and
// rolls on the shelves. Searchable; searched = the bottles and rolls gone.
class SurvJanitorCart : SurvContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 60;
		SurvContainer.Drops "SurvScrapMetal 1-2, SurvFiberScrap 2, SurvPlasticScrap 1-2";
		SurvContainer.DebrisColor "96 98 100";
		SurvContainer.CrackFrames "AB";
		SurvContainer.CrackStart "C";
		Tag "Janitor's Cart";
		Radius 18;
		Height 38;
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "janitor";
	}
	States
	{
	Spawn:
		SVJC A -1;
		Stop;
	Searched:
		SVJC B -1;
		Stop;
	}
}

// Wire shelving against a wall, stacked with cleaning supplies. Searchable.
class SurvJanitorShelf : SurvContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 80;
		SurvContainer.Drops "SurvScrapMetal 2";
		SurvContainer.DebrisColor "96 98 100";
		SurvContainer.CrackFrames "AB";
		SurvContainer.CrackStart "C";
		Tag "Supply Shelf";
		Radius 20;
		Height 72;
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "janitor";
	}
	States
	{
	Spawn:
		SVJS A -1;
		Stop;
	Searched:
		SVJS B -1;
		Stop;
	}
}

// Yellow mop bucket on casters, wringer, the mop standing in it. Breakable: plastic bucket and
// wringer, the mop's wooden handle and cotton head.
class SurvMopBucket : SurvProp
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 40;
		SurvProp.Drops "SurvPlasticScrap 1-2, SurvWoodScrap 1, SurvFiberScrap 1";
		SurvProp.DebrisColor "206 160 40";
		SurvProp.CrackFrames "A";
		SurvProp.CrackStart "B";
		Tag "Mop Bucket";
		Radius 10;
		Height 20;
	}
	States
	{
	Spawn:
		SVMP A -1;
		Stop;
	}
}

// Folding "wet floor" A-frame sign. Not solid. Breakable: all plastic.
class SurvWetFloorSign : SurvProp
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 20;
		SurvProp.Drops "SurvPlasticScrap 1-2";
		SurvProp.DebrisColor "222 190 40";
		SurvProp.CrackFrames "A";
		SurvProp.CrackStart "B";
		Tag "Wet Floor Sign";
		Radius 6;
		Height 26;
		-SOLID
	}
	States
	{
	Spawn:
		SVWF A -1;
		Stop;
	}
}

// A duct cover lying on the floor, already pried off (LOBBY: in front of the lobby's open
// vent, a hint that the duct can be entered). Drawing only.
class SurvFallenVentCover : Actor
{
	Default
	{
		Radius 20;
		Height 4;
		+NOBLOCKMAP
		+NOTONAUTOMAP
	}
	States
	{
	Spawn:
		SVVC E -1;
		Stop;
	}
}

// Steel louvred cover over a ventilation duct opening (LOBBY: the duct from the lobby's
// west wall to the mechanical room). Breakable: a few wrench hits knock it in, and the
// duct (32 high: crouch) is open. What blocks the way is the opening's line (arg0 = its
// id, blocking until the cover breaks): the actor itself isn't solid, its box is only
// the melee target. It stands 24 units inside the duct facing out of the opening, so the
// box fills the duct's mouth; the model (VC_D deep, back at the actor) draws the grille
// at the front, flush with the wall.
class SurvVentCover : SurvProp
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 60;
		SurvProp.Drops "SurvScrapMetal 1-2";
		SurvProp.DebrisColor "146 150 154";
		SurvProp.BreakSound "surv/wrenchmetal";
		SurvProp.CrackFrames "A";
		SurvProp.CrackStart "B";
		Tag "Vent Cover";
		Radius 24;
		Height 32;
		-SOLID
	}
	States
	{
	Spawn:
		SVVC A -1;
		Stop;
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		let it = level.CreateLineIdIterator(args[0]);
		int n;
		while (args[0] && (n = it.Next()) >= 0) level.lines[n].flags &= ~Line.ML_BLOCKING;
		Super.Die(source, inflictor, dmgflags, MeansOfDeath);
	}
}
