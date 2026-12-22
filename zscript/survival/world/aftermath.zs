// The aftermath of the marines' battle through the facility: walls scarred by
// gunfire, blood and monster fireballs, and dead monsters everywhere.
//
// SurvAftermath sprays wall decals procedurally when a map is first entered
// (any map, no mapping needed). SurvDeadBody actors are placed in maps: each
// spawns a real monster frozen in the last frame of its death (or gib) animation.

class SurvDecalSprayer : Actor
{
	Default
	{
		+NOINTERACTION
		+NOBLOCKMAP
		+NOGRAVITY
		+NOSECTOR
	}
	States
	{
	Spawn:
		TNT1 A 1;
		Stop;
	}
}

class SurvAftermath : EventHandler
{
	const CLUSTERS_PER_256 = 2.4;	// average damage clusters per 256 units of wall
	const MIN_WALL_HEIGHT = 40;

	double storey;		// height over the sector's floor whose 3D floor the current cluster belongs to

	override void WorldLoaded(WorldEvent e)
	{
		if (e.IsSaveGame || e.IsReopen) return;	// decals are saved with the map
		ScarWalls();
	}

	void ScarWalls()
	{
		for (int i = 0; i < level.Lines.Size(); i++)
		{
			Line l = level.Lines[i];
			if (l.sidedef[1] || !l.frontsector) continue;	// solid walls only
			double len = l.delta.Length();
			if (len < 24) continue;
			Sector s = l.frontsector;
			Vector2 mid = l.v1.p + l.delta / 2;
			double wallH = s.ceilingplane.ZatPoint(mid) - s.floorplane.ZatPoint(mid);
			if (wallH < MIN_WALL_HEIGHT) continue;

			Vector2 dir = l.delta / len;
			Vector2 normal = (dir.y, -dir.x);	// points out of the wall, into the front sector
			double expect = len / 256. * CLUSTERS_PER_256;
			int clusters = int(expect) + (FRandom[SurvScar](0, 1) < expect - int(expect) ? 1 : 0);
			for (int c = 0; c < clusters; c++)
			{
				double along = FRandom[SurvScar](12, len - 12);
				Cluster(l, s, l.v1.p + dir * along, dir, normal, along, len, min(wallH - 8, 100));
			}
		}
	}

	// Maps whose walls get no blood (ATRIUM: no bodies or gore there either, tools/build/build_atrium_things.py GORE).
	static bool NoGore() { return level.MapName ~== "ATRIUM"; }

	// One patch of damage: a burst of gunfire, a blood spatter, a fireball hit...
	void Cluster(Line l, Sector s, Vector2 at, Vector2 dir, Vector2 normal, double along, double len, double maxZ)
	{
		storey = 0;		// a wall running through several storeys (3D floors): any of them
		if (s.Get3DFloorCount()) storey = FRandom[SurvScar](0, s.ceilingplane.ZatPoint(at) - s.floorplane.ZatPoint(at));
		int kind = Random[SurvScar](1, 100);
		double baseZ = FRandom[SurvScar](20, max(24, maxZ - 10));
		if (kind <= 40)		// gunfire: a spray of bullet chips
		{
			for (int i = Random[SurvScar](3, 8); i > 0; i--)
				Spray(s, at, dir, normal, along, len, FRandom[SurvScar](-40, 40), baseZ + FRandom[SurvScar](-14, 14), "BulletChip");
		}
		else if (kind <= 65 && NoGore())	// a map without gore: only the gunfire
		{
			for (int i = Random[SurvScar](2, 5); i > 0; i--)
				Spray(s, at, dir, normal, along, len, FRandom[SurvScar](-30, 30), baseZ + FRandom[SurvScar](-14, 14), "BulletChip");
		}
		else if (kind <= 65)	// someone died here: splats, a smear running down, chips around
		{
			Spray(s, at, dir, normal, along, len, 0, baseZ, "BloodSplat");
			for (int i = Random[SurvScar](1, 3); i > 0; i--)
				Spray(s, at, dir, normal, along, len, FRandom[SurvScar](-18, 18), baseZ + FRandom[SurvScar](-10, 10), "BloodSplat");
			if (Random[SurvScar](0, 1)) Spray(s, at, dir, normal, along, len, FRandom[SurvScar](-6, 6), FRandom[SurvScar](8, 28), "BloodSmear");
			for (int i = Random[SurvScar](0, 3); i > 0; i--)
				Spray(s, at, dir, normal, along, len, FRandom[SurvScar](-30, 30), baseZ + FRandom[SurvScar](-20, 20), "BulletChip");
		}
		else if (kind <= 78)	// imp fireballs
		{
			for (int i = Random[SurvScar](1, 2); i > 0; i--)
				Spray(s, at, dir, normal, along, len, FRandom[SurvScar](-24, 24), baseZ + FRandom[SurvScar](-12, 12), "DoomImpScorch");
		}
		else if (kind <= 88)	// rocket hit
		{
			Spray(s, at, dir, normal, along, len, 0, baseZ, Random[SurvScar](0, 2) ? "Scorch" : "BigScorch");
			for (int i = Random[SurvScar](1, 3); i > 0; i--)
				Spray(s, at, dir, normal, along, len, FRandom[SurvScar](-30, 30), baseZ + FRandom[SurvScar](-20, 20), "BulletChip");
		}
		else if (kind <= 95)	// plasma rifle burst
		{
			for (int i = Random[SurvScar](3, 6); i > 0; i--)
				Spray(s, at, dir, normal, along, len, FRandom[SurvScar](-36, 36), baseZ + FRandom[SurvScar](-10, 10), "PlasmaScorchLower");
		}
		else			// cacodemon / baron fire
		{
			Spray(s, at, dir, normal, along, len, 0, baseZ, Random[SurvScar](0, 1) ? "CacoScorch" : "BaronScorch");
		}
	}

	// Sprays one decal onto the wall, 'side' units along it from 'at', at height z above the floor.
	void Spray(Sector s, Vector2 at, Vector2 dir, Vector2 normal, double along, double len, double side, double z, String decal)
	{
		double pos = clamp(along + side, 6, len - 6) - along;
		Vector2 p = at + dir * pos + normal * 6;
		double floorZ = s.floorplane.ZatPoint(p);
		if (storey > 0) floorZ = s.NextLowestFloorAt(p.x, p.y, floorZ + storey);
		if (z + 8 > s.ceilingplane.ZatPoint(p) - floorZ) return;	// under a slope, close to it
		let sp = Actor.Spawn("SurvDecalSprayer", (p, floorZ + max(z, 3)));
		if (!sp) return;
		sp.A_SprayDecal(decal, 24, (0, 0, 0), (-normal.x, -normal.y, 0));
		sp.Destroy();
	}
}

// A monster killed in the battle. Spawns its monster and freezes it in the
// final frame of its death animation (sometimes the gib animation). Not a kill,
// not shootable, and an Arch-vile can't raise it.
class SurvDeadBody : Actor
{
	class<Actor> monster;
	int gibChance;	// percent

	property Monster: monster;
	property GibChance: gibChance;

	Default
	{
		+NOINTERACTION
		+NOBLOCKMAP
		SurvDeadBody.GibChance 0;
	}

	States
	{
	Spawn:
		TNT1 A 1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		if (monster)
		{
			let m = Actor.Spawn(monster, pos, NO_REPLACE);
			if (m) Freeze(m, FRandom[SurvScar](0, 360), Random[SurvScar](1, 100) <= gibChance);
		}
		Destroy();
	}

	static void Freeze(Actor m, double ang, bool gib)
	{
		m.ClearCounters();
		State st = gib ? m.FindState("XDeath") : null;
		if (!st) st = m.FindState("Death");
		if (!st)
		{
			m.Destroy();
			return;
		}
		// walk to the frame the death animation rests on (tics -1)
		for (int n = 0; n < 100 && st.tics != -1 && st.NextState; n++) st = st.NextState;
		if (st.tics != -1)	// this monster leaves no corpse
		{
			m.Destroy();
			return;
		}
		m.angle = ang;
		m.health = 0;
		m.bSolid = false;
		m.bShootable = false;
		m.bCountKill = false;
		m.bIsMonster = false;
		m.bCorpse = false;	// Arch-viles only raise CORPSE actors
		m.A_SetSize(-1, max(m.deathHeight, 4));
		m.SetState(st, true);	// no action functions: no death sounds, no drops
	}
}

class SurvDeadZombie : SurvDeadBody { Default { SurvDeadBody.Monster "ZombieMan"; SurvDeadBody.GibChance 30; } }
class SurvDeadShotgunner : SurvDeadBody { Default { SurvDeadBody.Monster "ShotgunGuy"; SurvDeadBody.GibChance 30; } }
class SurvDeadChaingunner : SurvDeadBody { Default { SurvDeadBody.Monster "ChaingunGuy"; SurvDeadBody.GibChance 30; } }
class SurvDeadImp : SurvDeadBody { Default { SurvDeadBody.Monster "DoomImp"; SurvDeadBody.GibChance 30; } }
class SurvDeadDemon : SurvDeadBody { Default { SurvDeadBody.Monster "Demon"; } }
class SurvDeadCaco : SurvDeadBody { Default { SurvDeadBody.Monster "Cacodemon"; } }
class SurvDeadKnight : SurvDeadBody { Default { SurvDeadBody.Monster "HellKnight"; } }
class SurvDeadBaron : SurvDeadBody { Default { SurvDeadBody.Monster "BaronOfHell"; } }
class SurvDeadRevenant : SurvDeadBody { Default { SurvDeadBody.Monster "Revenant"; } }
class SurvDeadMancubus : SurvDeadBody { Default { SurvDeadBody.Monster "Fatso"; } }
class SurvDeadArachnotron : SurvDeadBody { Default { SurvDeadBody.Monster "Arachnotron"; } }

// A dead marine (ednum 20109), Doom-corpse style: one image that always faces the camera
// (SVDM, tools/import/import_dead_marine.py, from photo-like art drawn from ground level, the
// wounds added by the script). arg0 = variant 0-8 = position * 3 + skin tone:
// positions 0 head toward the camera, 1 feet toward it, 2 side; tones 0 fair, 1 olive,
// 2 dark. SCALES = each image's scale in the world. Drawing only, like the SurvDead* bodies. SurvCorpse uses the same images.
class SurvDeadMarine : Actor
{
	const VARIANTS = 9;

	Default
	{
		Radius 20;
		Height 16;
		+NOBLOCKMAP
		+MOVEWITHSECTOR
		+NOTONAUTOMAP
		+DONTSPLASH
	}
	States
	{
	Spawn:
		SVDM A -1;
		Stop;
	}

	// SVDM A-I: import_dead_marine.py's SCALES (its image's width -> the body's width in map units)
	static double ScaleOf(int variant)
	{
		static const double SCALES[] = { 0.380, 0.380, 0.380, 0.380, 0.380, 0.380, 0.380, 0.380, 0.380 };
		return SCALES[clamp(variant, 0, VARIANTS - 1)];
	}

	// Shows variant v (of count) on any actor whose state uses SVDM / SVDS / SVDF.
	static void Show(Actor a, int v, int count = VARIANTS)
	{
		v = clamp(v, 0, count - 1);
		a.frame = v;
		double s = ScaleOf(v);
		a.scale = (s, s);
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		Show(self, args[0]);
	}
}

// A dead scientist from the facility's staff: the dead marines' nine poses and tones (tools/generate/gen_scientists.py,
// import_dead_marine.py --scientist: SVDS A-I, same frames and scales), a white lab coat and safety goggles.
// arg0 = variant 0-8 like SurvDeadMarine. Drawing only; SurvScientistCorpse is the searchable one.
class SurvDeadScientist : SurvDeadMarine
{
	States
	{
	Spawn:
		SVDS A -1;
		Stop;
	}
}

// A dead woman scientist (references/npc/female_scientist.jpg, its look only: lab coat over a blue dress, stethoscope,
// gloves): tools/generate/gen_scientists.py --female over the male scientist's pictures, import_dead_marine.py --female.
// Only two positions: SVDF A-C head toward the camera, D-F on her side, each fair / olive / dark;
// arg0 = variant 0-5 = position * 3 + tone. Drawing only; SurvFemaleScientistCorpse is the searchable one.
class SurvDeadFemaleScientist : SurvDeadMarine
{
	const FEMALE_VARIANTS = 6;

	States
	{
	Spawn:
		SVDF A -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Actor.PostBeginPlay();
		Show(self, args[0], FEMALE_VARIANTS);
	}
}

// A marine hacked apart: a pile of organs and blood (the same images a broken SurvCorpse
// leaves: SVDG A-C, tools/import/import_gibbed_marine.py). arg0 picks the pile (% GIBS). Drawing only;
// replaces the Freedoom gibbed-marine things (Doom 10 / 12) in our maps.
class SurvGibbedMarine : Actor
{
	Default
	{
		Radius 16;
		Height 8;
		+NOBLOCKMAP
		+MOVEWITHSECTOR
		+NOTONAUTOMAP
		+DONTSPLASH
	}
	States
	{
	Spawn:
		SVDG A -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		frame = abs(args[0]) % SurvCorpse.GIBS;
		scale = (SurvCorpse.GIB_SCALE, SurvCorpse.GIB_SCALE);
	}
}

// A scientist hacked apart: an organ pile with scraps of a lab coat and goggles (SVDJ A-C, import_gibbed_marine.py
// --scientist; a broken SurvScientistCorpse leaves the same). arg0 picks the pile (% 3). Drawing only.
class SurvGibbedScientist : SurvGibbedMarine
{
	States
	{
	Spawn:
		SVDJ A -1;
		Stop;
	}
}

// A pool of blood and flesh: torn scraps of meat and gut lying in blood (SVBF A-C,
// tools/import/import_gibbed_marine.py, same look and scale as the organ piles). arg0 picks one (% 3).
// Drawing only; replaces Freedoom's pool of blood and flesh (Doom 24) in our maps.
class SurvBloodFlesh : SurvGibbedMarine
{
	States
	{
	Spawn:
		SVBF A -1;
		Stop;
	}
}

// A pool of blood (SVBP A-C): seen from the floor, a wet ragged sliver. Replaces Freedoom's
// pools of blood (Doom 79 / 80) in our maps. arg0 picks one (% 3).
class SurvBloodPool : SurvGibbedMarine
{
	States
	{
	Spawn:
		SVBP A -1;
		Stop;
	}
}

// A pool of brains (SVBN A-B): a burst lump of brain, bits and a skull chip in blood.
// Replaces Freedoom's pool of brains (Doom 81). arg0 picks one (% 2).
class SurvBrains : SurvGibbedMarine
{
	States
	{
	Spawn:
		SVBN A -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		frame = abs(args[0]) % 2;
	}
}
