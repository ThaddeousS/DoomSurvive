// Survivor weapons and tools.

// Base for hand tools that double as weapons. Tools will get more uses later
// (repairing, dismantling, prying things open...): give them a virtual here and
// override it per tool, e.g. from AltFire or from the player's Use.
class SurvTool : Weapon
{
	Default
	{
		+WEAPON.MELEEWEAPON
		+WEAPON.NOALERT			// swinging a tool doesn't wake the whole map
		+WEAPON.AMMO_OPTIONAL
		Weapon.AmmoUse 0;
		Weapon.Kickback 100;
	}
}

// The survivor's starting weapon: a heavy adjustable wrench. Melee only.
class SurvWrench : SurvTool
{
	const DMG_MIN = 12;
	const DMG_MAX = 24;
	const REACH = 80;			// a bit longer than a fist (64)

	Default
	{
		Tag "Wrench";
		Inventory.Icon "SVWPA0";
		Weapon.SlotNumber 1;
		Weapon.SelectionOrder 3600;	// picked over the fist, after every gun
		Inventory.PickupMessage "You picked up a wrench.";
		Obituary "%o was bludgeoned by %k's wrench.";
	}

	States
	{
	Ready:
		SVWN A 1 A_WeaponReady;
		Loop;
	Deselect:
		SVWN A 1 A_Lower;
		Loop;
	Select:
		SVWN A 1 A_Raise;
		Loop;
	Fire:
		SVWN B 4;
		SVWN C 2;
		SVWN C 2 A_WrenchHit;
		SVWN D 5;
		SVWN B 3;
		SVWN A 5 A_ReFire;
		Goto Ready;
	Spawn:
		SVWP A -1;
		Stop;
	}

	action void A_WrenchHit()
	{
		// berserk triples the hit, like the fist
		int dmg = random[wrench](invoker.DMG_MIN, invoker.DMG_MAX);
		if (FindInventory("PowerStrength")) dmg *= 3;
		A_CustomPunch(dmg, true, CPF_NOTURN, "BulletPuff", invoker.REACH, 0, 0, null, "*fist", "");
	}
}
