// The wrench (SurvMeleeWeapon).

// The survivor's starting weapon: a heavy adjustable wrench. Melee only.
// Sprites (tools/import/import_wrench.py): SVWN A-C the poses, SVWP the pickup.
class SurvWrench : SurvMeleeWeapon
{
	Default
	{
		Tag "Wrench";
		Inventory.Icon "SVWPA0";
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
		SVWN A 0 A_StartChop;
	Chop:
		SVWN A 1 A_ChopTick;
		Loop;
	ChopEnd:
		SVWN A 1 A_ReFire;
		Goto Ready;
	Spawn:
		SVWP A -1;
		Stop;
	}
}
