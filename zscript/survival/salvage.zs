// Salvageable fixtures: world props the player breaks down with the use key
// for materials.

// Metal piping along a wall: one 64-unit segment (voxel models SVPP, built by
// tools/make_voxels.py). Segments placed side by side join into long runs.
// Using one breaks it down into scrap metal; the brackets and sheared stubs stay
// on the wall. Nothing breaks if the scrap won't fit in the inventory.
class SurvWallPipe : Actor
{
	const SCRAP_MIN = 2;
	const SCRAP_MAX = 3;

	bool broken;

	Default
	{
		Tag "Pipes";
		// The box covers the whole segment along the wall, so the use key finds it
		// anywhere along the run. Not solid: the pipes are only 16 units deep.
		Radius 31;
		Height 64;
		+DONTTHRUST
		+NOBLOOD
		+NOTAUTOAIMED
	}

	States
	{
	Spawn:		// with a valve wheel
		SVPP A -1;
		Stop;
	Plain:
		SVPP B -1;
		Stop;
	Broken:
		SVPP C -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		// Mostly plain runs, a valve every few segments (picked from the position
		// so it doesn't change between plays).
		int cell = int(floor(pos.x / 64) + floor(pos.y / 64));
		if (cell % 3 != 0) SetStateLabel("Plain");
	}

	clearscope String GetPrompt() const
	{
		return broken ? "" : "Break down " .. GetTag();
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p || broken) return false;
		int n = min(random[SurvSalvage](SCRAP_MIN, SCRAP_MAX), SurvInvUtil.PlayerRoomFor(p, "SurvScrapMetal"));
		if (n <= 0)
		{
			p.Notify("\cgNo room in your inventory for Scrap Metal.");
			return true;
		}
		broken = true;
		SetStateLabel("Broken");
		A_StartSound("surv/wrenchmetal", CHAN_BODY);
		p.GiveInventory("SurvScrapMetal", n);	// counts as receiving it (recipe unlock rolls)
		p.Notify(String.Format("You break down the pipes. +%d Scrap Metal", n));
		return true;
	}
}
