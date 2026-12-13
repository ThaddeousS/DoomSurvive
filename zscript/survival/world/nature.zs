// Canyon-floor scatter for CANYON (3D models in meshes/boulder, rocks, scrub_grass, bush).
// arg0 picks the model (the sprite frame); angle turns it, so a few models go a long way.

// Base: show frame arg0 (clamped to the model count).
class SurvScatter : Actor
{
	virtual int Variants() { return 1; }

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		frame = clamp(args[0], 0, Variants() - 1);
	}
}

// Sandstone boulder, solid. arg0: 0 split, 1 rounded, 2 two slabs leaning together, 3 small,
// 4 tall outcrop, 5 tall slab (4 and 5 are too tall to jump onto: use them as barriers).
class SurvBoulder : SurvScatter
{
	static const int RADII[] = { 28, 20, 38, 15, 30, 25 };
	static const int HEIGHTS[] = { 40, 28, 52, 20, 108, 94 };

	Default
	{
		Tag "Boulder";
		+SOLID
		+DONTTHRUST
		+NOBLOOD
		+NOTAUTOAIMED
		+SHOOTABLE
		+INVULNERABLE
		+NODAMAGETHRUST
		Mass 100000;
		Radius 28;
		Height 40;
	}
	override int Variants() { return 6; }
	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		A_SetSize(RADII[frame], HEIGHTS[frame]);
	}
	States
	{
	Spawn:
		SVBO A -1;
		Stop;
	}
}

// Drawing-only ground cover: nothing collides with or shoots these.
class SurvGroundCover : SurvScatter
{
	Default
	{
		+NOBLOCKMAP
		+NOINTERACTION
		Radius 8;
		Height 8;
	}
}

// Stones and pebbles in a 40-unit patch (arg0 0-3).
class SurvRocks : SurvGroundCover
{
	override int Variants() { return 4; }
	States
	{
	Spawn:
		SVRK A -1;
		Stop;
	}
}

// Dry bunchgrass, 1-3 tussocks (arg0 0-3).
class SurvScrubGrass : SurvGroundCover
{
	override int Variants() { return 4; }
	States
	{
	Spawn:
		SVGR A -1;
		Stop;
	}
}

// Desert shrub (arg0: 0 large, 1 small, 2 dead). Walk-through.
class SurvBush : SurvGroundCover
{
	override int Variants() { return 3; }
	States
	{
	Spawn:
		SVBU A -1;
		Stop;
	}
}

// A burnt, dead tree (CANYON), solid trunk.
class SurvDeadTree : Actor
{
	Default
	{
		Tag "Dead Tree";
		+SOLID
		+DONTTHRUST
		Radius 10;
		Height 80;
	}
	States
	{
	Spawn:
		SVDT A -1;
		Stop;
	}
}
