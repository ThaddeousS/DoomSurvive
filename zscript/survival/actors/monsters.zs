// Monster tweaks. The stand-in monsters are the engine's; these replace them only
// to change what they drop. Monsters never drop weapons here, only (rarely) ammo.
// Replacements reach map things and night waves (SurvWaves spawns with
// ALLOW_REPLACE); the frozen SurvDead* bodies spawn the originals and never die.
//
// A DropItem in a subclass replaces the whole inherited list. Its chance is out
// of 255; a dropped Clip / Shell gives half its usual amount (5 bullets / 2 shells).

class SurvZombieMan : ZombieMan replaces ZombieMan
{
	Default
	{
		DropItem "Clip", 24;			// ~9%, no pistol
	}
}

class SurvShotgunGuy : ShotgunGuy replaces ShotgunGuy
{
	Default
	{
		DropItem "Shell", 24;			// ~9%, no shotgun
	}
}

class SurvChaingunGuy : ChaingunGuy replaces ChaingunGuy
{
	Default
	{
		DropItem "Clip", 24;			// ~9%, no chaingun
	}
}

class SurvWolfensteinSS : WolfensteinSS replaces WolfensteinSS
{
	Default
	{
		DropItem "Clip", 24;			// ~9%
	}
}
