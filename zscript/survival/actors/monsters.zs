// Monster tweaks (our own monsters: zombies.zs, spider.zs). The stand-in monsters are the engine's; these replace the ones that drop
// something, only to stop that: monsters never drop weapons or ammo (ammo is only crafted).
// Replacements reach map things and night waves (SurvWaves spawns with
// ALLOW_REPLACE); the frozen SurvDead* bodies spawn the originals and never die.
//
// A DropItem in a subclass replaces the whole inherited list; "None" = drops nothing.

class SurvShotgunGuy : ShotgunGuy replaces ShotgunGuy
{
	Default
	{
		DropItem "None";
	}
}

class SurvChaingunGuy : ChaingunGuy replaces ChaingunGuy
{
	Default
	{
		DropItem "None";
	}
}

class SurvWolfensteinSS : WolfensteinSS replaces WolfensteinSS
{
	Default
	{
		DropItem "None";
	}
}
