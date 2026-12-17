// A chair the survivor crafts (recipes.txt, on a crafting table) and places like the crafting
// table (SurvPlaceableItem). Using it sits the player down on it (SurvivorPlayer.SitOn): held on
// the seat, the eye lowered to SIT_EYE, facing the way the chair does (they can still look
// around and use their weapon); moving, jumping or using again stands them up in front of it
// (or beside / behind it, wherever there is room: StandUp). Breakable: comes apart into its kit.

class SurvChairKit : SurvPlaceableItem
{
	Default
	{
		Tag "Chair";
		Inventory.Icon "SVCYICON";
		Inventory.PickupMessage "Picked up a chair (folded).";
		SurvPlaceableItem.PlaceClass "SurvChair";
		SurvPlaceableItem.GhostClass "SurvChairGhost";
		SurvPlaceableItem.Description "A chair that can be sat on.";
	}
	States
	{
	Spawn:
		SVCY A -1;
		Stop;
	}
}

class SurvChairGhost : SurvPlaceGhost
{
	States
	{
	Spawn:		// frame A = fits (green), B = blocked (red); set by the player
		SVCU A -1;
		Stop;
	}
}

class SurvChair : SurvProp
{
	const SIT_EYE = 30.;		// the seated player's eye above the floor (standing: ViewHeight 41)

	SurvivorPlayer sitter;		// who sits on it

	Default
	{
		Tag "Chair";
		+SURVPROP.BREAKABLE
		Health 50;
		SurvProp.Drops "SurvChairKit 1";
		SurvProp.DebrisColor "120 112 96";
		SurvProp.CrackFrames "A";
		SurvProp.CrackStart "B";
		Radius 12;
		Height 34;		// the whole chair: too tall to step onto
	}
	States
	{
	Spawn:
		SVCJ A -1;
		Stop;
	}

	clearscope String GetPrompt() const
	{
		return sitter ? "" : "Sit down";
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p || sitter || p.seated) return false;
		p.SitOn(self);
		return true;
	}
}
