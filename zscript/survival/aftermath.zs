// The aftermath of the Doom guy's rampage through the base: walls scarred by
// gunfire, blood and demon fireballs, and dead demons everywhere.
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

	// One patch of damage: a burst of gunfire, a blood spatter, a fireball hit...
	void Cluster(Line l, Sector s, Vector2 at, Vector2 dir, Vector2 normal, double along, double len, double maxZ)
	{
		int kind = Random[SurvScar](1, 100);
		double baseZ = FRandom[SurvScar](20, max(24, maxZ - 10));
		if (kind <= 40)		// gunfire: a spray of bullet chips
		{
			for (int i = Random[SurvScar](3, 8); i > 0; i--)
				Spray(s, at, dir, normal, along, len, FRandom[SurvScar](-40, 40), baseZ + FRandom[SurvScar](-14, 14), "BulletChip");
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
		let sp = Actor.Spawn("SurvDecalSprayer", (p, floorZ + max(z, 3)));
		if (!sp) return;
		sp.A_SprayDecal(decal, 24, (0, 0, 0), (-normal.x, -normal.y, 0));
		sp.Destroy();
	}
}

// A demon the Doom guy already killed. Spawns its monster and freezes it in the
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
