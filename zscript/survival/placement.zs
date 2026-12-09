// Placeable props built by crafting (crafting table, more later).
//
// The item sits in the inventory / on the hotbar. Using it (hotbar key, or Enter
// on the inventory screen) starts placement mode on the player (SurvivorPlayer.
// StartPlacing): a ghost of the prop follows the crosshair, green where it fits,
// red where it doesn't, with an arrow on the floor showing which way it faces.
// Mouse wheel rotates it, the attack button places it, alt attack (or the same
// hotbar key again) cancels. The input is caught in SurvEvents.InputProcess.

class SurvPlaceableItem : Inventory
{
	class<Actor> placeClass;	// what gets built
	class<Actor> ghostClass;	// its placement ghost (tinted model + facing arrow)
	int stackSize;			// items per inventory block

	property PlaceClass: placeClass;
	property GhostClass: ghostClass;
	property StackSize: stackSize;

	Default
	{
		Inventory.Amount 1;
		Inventory.MaxAmount 999;	// the real limit is inventory blocks
		Inventory.InterHubAmount 999;
		SurvPlaceableItem.StackSize 1;
		Inventory.PickupSound "surv/pickup";
	}

	override bool Use(bool pickup)
	{
		let p = SurvivorPlayer(Owner);
		if (pickup || !p) return false;
		p.StartPlacing(GetClass());
		return false;	// only used up once it's actually placed
	}
}

// Follows the crosshair while placing. Not solid, not in the blockmap; the
// player briefly makes it solid to test whether the spot is free.
class SurvPlaceGhost : Actor
{
	Default
	{
		RenderStyle "Translucent";
		Alpha 0.6;
		+NOBLOCKMAP
		+NOGRAVITY
		+NOTELEPORT
		+DONTSPLASH
		+NOTONAUTOMAP
	}
}

// --- crafting table -------------------------------------------------------------

class SurvCraftingTableKit : SurvPlaceableItem
{
	Default
	{
		Tag "Crafting Table";
		Inventory.Icon "SVCIICON";
		Inventory.PickupMessage "Picked up a crafting table (flat-packed).";
		SurvPlaceableItem.PlaceClass "SurvCraftingTable";
		SurvPlaceableItem.GhostClass "SurvCraftingTableGhost";
	}
	States
	{
	Spawn:
		SVCI A -1;
		Stop;
	}
}

class SurvCraftingTableGhost : SurvPlaceGhost
{
	States
	{
	Spawn:		// frame A = fits (green), B = blocked (red); set by the player
		SVCG A -1;
		Stop;
	}
}

// A workbench. Using it opens the crafting screen.
class SurvCraftingTable : Actor
{
	Default
	{
		Tag "Crafting Table";
		Radius 22;
		Height 34;
		Mass 100000;
		+SOLID
		+DONTTHRUST
		+NOBLOOD
		+NOTAUTOAIMED
	}
	States
	{
	Spawn:
		SVCT A -1;
		Stop;
	}

	clearscope String GetPrompt() const
	{
		return "Use " .. GetTag();
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p) return false;
		if (p.PlayerNumber() == consoleplayer) Menu.SetMenu('SurvCraftMenu');
		return true;
	}
}
