// MAP02's mechanical / janitor room (behind a locked steel swing door off the lobby):
// a wrecked backup generator that still spits sparks, lockers, janitorial gear.
// All voxel props (models from tools/make_voxels.py, utility_props()).

// Janitor's cart: grey plastic frame, a yellow trash bag at one end, spray bottles and
// rolls on the shelves. Searchable; searched = the bottles and rolls gone.
class SurvJanitorCart : SurvContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 60;
		SurvContainer.Drops "SurvScrapMetal 1-2, SurvCloth 1, SurvPlasticScrap 1-2";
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

// Yellow mop bucket on casters, wringer, the mop standing in it.
class SurvMopBucket : SurvProp
{
	Default
	{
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

// Folding "wet floor" A-frame sign. Not solid.
class SurvWetFloorSign : SurvProp
{
	Default
	{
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
