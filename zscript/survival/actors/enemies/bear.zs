// The mutant bear (SurvBear "Mutant Bear", ednum 20242, waves.txt tier 4, in place of the stand-in Spectre): a huge dead bear,
// mostly bald, its head a bare skull. Not hunting, it ambles about (Stroll); once it sees a player it runs at them.
// Drops nothing.
//
// Its attacks (HuntStep picks the slam and the lash itself; the engine's chase only the close ones):
//   Melee, touching: the bite (SVBA A-D, BITE_LOW-HIGH) or two swipes of its claws, right then left (E-I, CLAW_LOW-HIGH each).
//   Slam, a target within SLAM_FROM, every SLAM_COOLDOWN tics, under a ceiling high enough: it rears up on its hind legs
//     (J-L, about 20 tics: the time to get out of the way), throws itself forward and comes down (M, N): everybody in front
//     of it within SLAM_REACH takes SLAM_DAMAGE and is thrown back (SLAM_SHOVE, SLAM_LIFT); the ground shakes.
//   Lash, a target in sight LASH_MIN..LASH_MAX away, every LASH_COOLDOWN tics: its jaws open wide (P, Q) and TENTACLES
//     tentacles shoot out (R, S), swing across in front of it one way and back, and are drawn in (T). Each swing hits its
//     target once (LASH_LOW-HIGH) and knocks it the way it swings.
//
// The tentacles are 3D models (SurvBearTentacle, SVBI: A a length of tentacle, B its tip), SEGMENTS end to end each, put along
// a curve every tic by LashTick (TentacleAt: the swing runs down them, the tips lagging behind).
//
// Sprites (tools/make/make_bear.py): SVBE, 8 rotations: A-D idle, E-L walk, M-T run, U pain; SVBA, 8 rotations: the attacks
// above; SVBV, one image: A-G death (falls on its side), H-O torn apart.
// Sounds (tools/generate/gen_sfx.py): surv/bearsight, /bearactive, /bearpain, /beardeath, /bearbite, /bearclaw, /bearrear,
// /bearslam, /beartentacle.

class SurvBear : Actor replaces Spectre
{
	mixin SurvPathChaser;

	const WALK_SPEED = 5;		// ambling, a step every 4 tics (the hunt: Speed every 2)
	const STROLL_CHANCE = 90;	// of 256, each idle breath: it goes for a walk
	const BITE_LOW = 14;
	const BITE_HIGH = 24;
	const CLAW_LOW = 8;
	const CLAW_HIGH = 15;

	const SLAM_FROM = 60;		// rears up at a target this much past touching
	const SLAM_REACH = 56;		// what it comes down on, past touching
	const SLAM_ARC = 70;		// degrees either side of its front
	const SLAM_DAMAGE = 30;
	const SLAM_SHOVE = 13.0;
	const SLAM_LIFT = 4.0;
	const SLAM_LUNGE = 6.0;
	const SLAM_COOLDOWN = 210;
	const UPRIGHT = 104;		// headroom it needs to stand up

	const LASH_MIN = 90;
	const LASH_MAX = 250;
	const LASH_COOLDOWN = 175;
	const LASH_LOW = 7;
	const LASH_HIGH = 12;
	const LASH_KNOCK = 7.0;		// sideways, the way the swing goes
	const LASH_TURN = 1.5;		// degrees a tic it follows its target meanwhile
	const LASH_OUT = 8;			// tics: they are all the way out ...
	const LASH_TURNS = 21;		// ... they swing back ...
	const LASH_BACK = 34;		// ... they are drawn in ...
	const LASH_END = 42;		// ... and gone
	const LASH_LAG = 6.0;		// tics the tips swing behind the roots
	const LASH_SWING = 58.0;	// degrees to either side
	const LASH_LENGTH = 245.0;	// along the curve
	const MOUTH_AHEAD = 36.0;	// its open mouth, from its middle and over its feet
	const MOUTH_Z = 33.0;
	const EYE_CLEAR = 24.0;		// no segment is drawn this close to the target player's eyes
	const TENTACLES = 5;
	const SEGMENTS = 18;
	const THICK = 0.56;			// Scale.x at the root ...
	const THIN = 0.24;			// ... and at the tip

	int slamWait, lashWait;		// cooldowns, tics
	int strollSteps;
	bool lashing;
	int lashTics;
	int lashHits;				// bit 0 / 1: the first / second swing has hit
	double lashAngle, lashPitch;
	Array<SurvBearTentacle> parts;		// TENTACLES x SEGMENTS while lashing

	Default
	{
		Health 240;
		GibHealth 50;
		Radius 28;
		Height 60;
		Mass 900;
		Speed 10;
		Scale 0.38;				// the marines' (make_zombies.py PIXEL)
		PainChance 50;
		MeleeRange 60;
		Monster;
		+FLOORCLIP
		SeeSound "surv/bearsight";
		ActiveSound "surv/bearactive";
		PainSound "surv/bearpain";
		DeathSound "surv/beardeath";
		Tag "Mutant Bear";
		Obituary "%o was torn apart by a mutant bear.";
		HitObituary "%o was mauled by a mutant bear.";
	}

	override void Tick()
	{
		Super.Tick();
		if (bDestroyed || IsFrozen() || bDormant) return;
		if (slamWait > 0) slamWait--;
		if (lashWait > 0) lashWait--;
		if (lashing) LashTick();
	}

	// ---- walking about

	void IdleStep()
	{
		State was = CurState;
		A_Look();
		if (CurState != was || random[bear](0, 255) >= STROLL_CHANCE) return;
		strollSteps = random[bear](8, 28);
		SetStateLabel("Stroll");
	}

	void StrollStep()
	{
		State was = CurState;
		A_Look();
		if (CurState != was) return;
		if (--strollSteps < 0)
		{
			SetState(SpawnState);
			return;
		}
		double hunt = Speed;
		Speed = WALK_SPEED;
		A_Wander();
		Speed = hunt;
	}

	// ---- hunting

	bool CanStrike()
	{
		return target && target.health > 0 && pos.z <= floorz + 1 && CheckSight(target)
			&& !SurvSwingDoor.ShutBetween(pos.xy, target.pos.xy);
	}

	bool WantsSlam()
	{
		return slamWait <= 0 && target && Distance2D(target) <= radius + target.radius + SLAM_FROM
			&& abs(target.pos.z - pos.z) < 40 && ceilingz - floorz >= UPRIGHT && CanStrike();
	}

	bool WantsLash()
	{
		if (lashWait > 0 || !target) return false;
		double d = Distance2D(target);
		return d >= LASH_MIN && d <= LASH_MAX && abs(target.pos.z - pos.z) < 72 && CanStrike();
	}

	void HuntStep()
	{
		if (WantsSlam()) SetStateLabel("Slam");
		else if (WantsLash()) SetStateLabel("Lash");
		else PathChase('Melee', null);
	}

	void Bite()
	{
		A_CustomMeleeAttack(random[bear](BITE_LOW, BITE_HIGH), "surv/bearbite", "surv/bearbite", 'Melee');
	}

	void Swipe()
	{
		A_CustomMeleeAttack(random[bear](CLAW_LOW, CLAW_HIGH), "surv/bearclaw", "surv/swing", 'Melee');
	}

	// ---- the slam

	void SlamLunge()
	{
		A_FaceTarget();
		slamWait = SLAM_COOLDOWN;
		vel.xy = AngleToVector(angle, SLAM_LUNGE);
	}

	void SlamDown()
	{
		vel.xy = (0, 0);
		A_StartSound("surv/bearslam", CHAN_WEAPON, 0, 1.0, 0.7);
		A_QuakeEx(3, 3, 3, 14, 0, 420, "");
		SlamDust();
		// every player in front of it, and whatever else it was after
		for (int i = 0; i < MAXPLAYERS; i++)
			if (playeringame[i]) SlamHit(players[i].mo);
		if (target && !target.player) SlamHit(target);
	}

	void SlamHit(Actor who)
	{
		if (!who || who.health <= 0) return;
		double d = Distance2D(who), touch = radius + who.radius;
		if (d > touch + SLAM_REACH || who.pos.z > pos.z + 48 || who.pos.z + who.height < pos.z) return;
		double way = d > 1 ? AngleTo(who) : angle;
		if (d > touch + 4 && absangle(way, angle) > SLAM_ARC) return;
		if (!CheckSight(who) || SurvSwingDoor.ShutBetween(pos.xy, who.pos.xy)) return;
		who.DamageMobj(self, self, SLAM_DAMAGE, 'Melee', DMG_THRUSTLESS, way);
		if (!who || who.bDontThrust) return;
		who.vel.xy = who.vel.xy * 0.25 + AngleToVector(way, SLAM_SHOVE);
		who.vel.z = max(who.vel.z, SLAM_LIFT);
	}

	void SlamDust()
	{
		Vector2 at = pos.xy + AngleToVector(angle, radius + 16);
		FSpawnParticleParams p;
		p.texture = TexMan.CheckForTexture("SVSMA0", TexMan.Type_Any);
		p.color1 = Color(150, 140, 125);
		p.style = STYLE_Translucent;
		p.fadestep = -1;
		for (int i = 0; i < 26; i++)
		{
			Vector2 away = AngleToVector(frandom[bear](0, 360), 1);
			p.pos = (at + away * frandom[bear](4, 30), floorz + 3);
			p.vel = (away * frandom[bear](1.5, 4.5), frandom[bear](0.2, 1.2));
			p.accel = (-away * 0.08, 0);
			p.lifetime = random[bear](18, 34);
			p.size = frandom[bear](14, 30);
			p.sizestep = 0.6;
			p.startalpha = 0.4;
			p.startroll = frandom[bear](0, 360);
			p.rollvel = frandom[bear](-2, 2);
			p.flags = SPF_ROLL;
			Level.SpawnParticle(p);
		}
	}

	// ---- the tentacles

	void LashStart()
	{
		A_FaceTarget();
		lashing = true;
		lashTics = 0;
		lashHits = 0;
		lashWait = LASH_COOLDOWN;
		lashAngle = angle;
		lashPitch = 0;
		A_StartSound("surv/beartentacle", CHAN_WEAPON);
	}

	void LashStop()
	{
		lashing = false;
		for (int i = 0; i < parts.Size(); i++)
			if (parts[i]) parts[i].Destroy();
		parts.Clear();
	}

	static double Ease(double t)
	{
		t = clamp(t, 0.0, 1.0);
		return t * t * (3 - 2 * t);
	}

	// How far to its left (+) or right (-) the tentacles are swung at a moment, -1 to 1.
	static double SwingAt(double t)
	{
		if (t < LASH_OUT) return -Ease(t / LASH_OUT);
		if (t < LASH_TURNS) return -1 + 2 * Ease((t - LASH_OUT) / (LASH_TURNS - LASH_OUT));
		if (t < LASH_BACK) return 1 - 2 * Ease((t - LASH_TURNS) / (LASH_BACK - LASH_TURNS));
		return -1 + Ease((t - LASH_BACK) / (LASH_END - LASH_BACK));
	}

	void LashTick()
	{
		if (health <= 0 || ++lashTics >= LASH_END)
		{
			LashStop();
			return;
		}
		if (target)
		{
			angle += clamp(deltaangle(angle, AngleTo(target)), -LASH_TURN, LASH_TURN);
			double drop = pos.z + MOUTH_Z - (target.pos.z + target.height * 0.55);
			lashPitch = clamp(atan2(drop, max(48, Distance2D(target) - MOUTH_AHEAD)), -40, 40);
		}
		lashAngle = angle;
		if (!parts.Size()) parts.Resize(TENTACLES * SEGMENTS);
		double reach = Ease(lashTics / double(LASH_OUT)) * (1 - Ease((lashTics - LASH_BACK) / double(LASH_END - LASH_BACK)));
		for (int k = 0; k < TENTACLES; k++) TentacleAt(k, reach);
	}

	// Puts one tentacle's segments along its curve. reach: how far out it is, 0-1. What would go through a wall, the floor or
	// the ceiling isn't drawn and hits nothing.
	void TentacleAt(int k, double reach)
	{
		static const int ARCH[] = { -8, -24, 10, -15, 4 };	// how each one bends: up (-) or down first
		double mid = k - (TENTACLES - 1) * 0.5;			// -2 .. 2
		double len = LASH_LENGTH * reach * (1 - 0.06 * ((k * 2) % TENTACLES)) / SEGMENTS;
		Vector2 side = AngleToVector(lashAngle + 90, 1);
		Vector3 p = (pos.xy + AngleToVector(lashAngle, MOUTH_AHEAD) + side * mid * 1.6, pos.z + MOUTH_Z + ((k & 1) ? 2.0 : -1.0));
		bool open = len > 0.4;
		for (int i = 0; i < SEGMENTS; i++)
		{
			double u = (i + 0.5) / SEGMENTS;
			double a = lashAngle + mid * 13 * (1 - u) + LASH_SWING * u * (0.6 + 0.4 * u) * 1.25 * SwingAt(lashTics - LASH_LAG * u - (k % 3))
				+ 9 * u * sin(lashTics * 23 + k * 80 - u * 300);
			double pit = lashPitch + ARCH[k] * cos(u * 180) + 10 * u * sin(lashTics * 17 + k * 130 - u * 260);
			Vector3 step = (AngleToVector(a, cos(pit)), -sin(pit)) * len;
			Vector3 to = p + step;
			to.z = max(to.z, floorz + 3);
			if (open) open = Clear(to);
			int n = k * SEGMENTS + i;
			// (nor what sweeps through the player's own eyes: from inside, it would fill the screen)
			bool inEye = target && target.player && ((p + to) * 0.5 - (target.pos.xy, target.player.viewz)).Length() < EYE_CLEAR;
			if (!open || inEye)
			{
				if (parts[n]) parts[n].Destroy();
				if (open)
				{
					if (u > 0.2) LashHit(to);
					p = to;
				}
				continue;
			}
			bool fresh = !parts[n];
			if (fresh)
			{
				parts[n] = SurvBearTentacle(Spawn("SurvBearTentacle", p, NO_REPLACE));
				if (!parts[n]) continue;
				if (i == SEGMENTS - 1) parts[n].SetStateLabel("Tip");
			}
			parts[n].Put(self, p, a, pit, THICK + (THIN - THICK) * u, len, fresh);
			if (u > 0.2) LashHit(to);
			p = to;
		}
	}

	static bool Clear(Vector3 p)
	{
		if (!level.IsPointInLevel(p)) return false;
		Sector s = level.PointInSector(p.xy);
		return p.z < s.ceilingplane.ZAtPoint(p.xy) && p.z > s.floorplane.ZAtPoint(p.xy);
	}

	// A point of a tentacle: does it touch the target? Once a swing.
	void LashHit(Vector3 p)
	{
		if (!target || target.health <= 0) return;
		int swing = lashTics < LASH_TURNS + 2 ? 1 : 2;
		if ((lashHits & swing) || (p.xy - target.pos.xy).Length() > target.radius + 6
			|| p.z < target.pos.z - 4 || p.z > target.pos.z + target.height + 4) return;
		if (!CheckSight(target) || SurvSwingDoor.ShutBetween(pos.xy, target.pos.xy)) return;
		lashHits |= swing;
		target.A_StartSound("surv/bearclaw", CHAN_BODY, CHANF_OVERLAP);
		target.DamageMobj(self, self, random[bear](LASH_LOW, LASH_HIGH), 'Melee', DMG_THRUSTLESS, angle);
		if (target && !target.bDontThrust)
			target.vel.xy += AngleToVector(angle + (swing == 1 ? 90 : -90), LASH_KNOCK);
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		LashStop();
		Super.Die(source, inflictor, dmgflags, MeansOfDeath);
	}

	override void OnDestroy()
	{
		LashStop();
		Super.OnDestroy();
	}

	States
	{
	Spawn:
		SVBE ABCD 9 IdleStep;
		Loop;
	Stroll:
		SVBE EFGHIJKL 4 StrollStep;
		Loop;
	See:
		SVBE MNOPQRST 2 HuntStep;
		Loop;
	Melee:
		SVBA A 0 A_Jump(128, "Swipes");
		SVBA A 6 A_FaceTarget;
		SVBA B 4 A_FaceTarget;
		SVBA C 5 Bite;
		SVBA D 6;
		Goto See;
	Swipes:
		SVBA E 7 A_FaceTarget;
		SVBA F 3 Swipe;
		SVBA G 4;
		SVBA H 6 A_FaceTarget;
		SVBA I 3 Swipe;
		SVBA G 5;
		Goto See;
	Slam:
		SVBA J 5 { A_FaceTarget(); A_StartSound("surv/bearrear", CHAN_VOICE); }
		SVBA K 5 A_FaceTarget;
		SVBA L 10 A_FaceTarget;
		SVBA M 4 SlamLunge;
		SVBA N 9 SlamDown;
		SVBA O 9;
		Goto See;
	Lash:
		SVBA P 7 A_FaceTarget;
		SVBA Q 5 A_FaceTarget;
		SVBA R 4 LashStart;
		SVBA SRSRSRSRS 4;
		SVBA T 7 LashStop;
		Goto See;
	Pain:
		SVBE U 3 LashStop;
		SVBE U 5 A_Pain;
		Goto See;
	Death:
		SVBV A 5;
		SVBV B 6 A_Scream;
		SVBV C 6;
		SVBV D 6 A_NoBlocking;
		SVBV EF 6;
		SVBV G -1;
		Stop;
	XDeath:
		SVBV H 3;
		SVBV I 4 A_XScream;
		SVBV J 4 A_NoBlocking;
		SVBV KLMN 4;
		SVBV O -1;
		Stop;
	Raise:
		SVBV GFEDCBA 6;
		Goto See;
	}
}

// One length of a tentacle, only ever drawn: a model standing along its z, SEG_LENGTH long and SEG_R round at scale 1
// (tools/props/props_exact.py bear_tentacle), pitched over to lie along the curve. The bear puts it there every tic.
class SurvBearTentacle : Actor
{
	const SEG_LENGTH = 12.0;

	Actor owner;

	Default
	{
		Radius 2;
		Height 2;
		RenderRadius 24;
		+NOBLOCKMAP
		+NOGRAVITY
		+NOINTERACTION
		+DONTSPLASH
	}

	void Put(Actor bear, Vector3 where, double ang, double pit, double thick, double len, bool fresh)
	{
		owner = bear;
		SetOrigin(where, !fresh);
		A_SetAngle(ang, fresh ? 0 : SPF_INTERPOLATE);
		A_SetPitch(pit + 90, fresh ? 0 : SPF_INTERPOLATE);
		A_SetScale(thick, len * 1.12 / SEG_LENGTH);		// a little over: no gaps where the curve bends
	}

	// Never outlives its bear (one taken by a portal or removed by a cutscene).
	override void Tick()
	{
		if (!owner) Destroy();
	}

	States
	{
	Spawn:
		SVBI A -1;
		Stop;
	Tip:
		SVBI B -1;
		Stop;
	}
}
