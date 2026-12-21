// The hound (SurvHound, waves.txt tier 2, in place of the stand-in LostSoul): a gaunt black beast with cracked skin
// glowing like embers inside. It runs you down and bites, spits fire from its mouth at range, and leaps at you from
// a middling distance. Drops nothing. First drafted by the local code model (tools/localcode.py), then fixed by hand.
//
// Its attacks:
//   Melee: the bite (M-P), BITE_LOW-BITE_HIGH.
//   Missile, from LEAP_MIN to LEAP_MAX away, one time in LEAP_CHANCE: the leap. It crouches (U) facing the target, then
//     launches (V) at it: up LEAP_UP, forward fast enough to come down where the target stood (LeapSpeed); in the air (W)
//     LeapTick bites once (LEAP_LOW-LEAP_HIGH) whatever it touches; back on the floor it lands (X).
//   Otherwise the spit (Q-T): it rears its head, throws it forward and a SurvHoundFireball flies from its jaws.
//
// Sprites (tools/make/make_hound.py): SVHN, 8 rotations: A-D idle, E-L run, M-P bite, Q-T spit fire, U-X leap (crouch,
// launch, in the air, landing), Y pain; SVHX, one image: A-G death (falls on its side), H-O torn apart.
// Sounds (tools/generate/gen_sfx.py): surv/houndsight, /houndactive, /houndpain, /hounddeath, /houndbite, /houndspit,
// /houndleap, /houndfirehit.
//
// The run: a cycle is 16 tics and about 64 units of floor: Speed 8 every 2 tics.

class SurvHound : Actor replaces LostSoul
{
	mixin SurvPathChaser;

	const BITE_LOW = 4;
	const BITE_HIGH = 14;
	const LEAP_LOW = 6;
	const LEAP_HIGH = 16;
	const LEAP_MIN = 128;		// leaps only at a target this far ...
	const LEAP_MAX = 384;		// ... to this far
	const LEAP_CHANCE = 3;		// one Missile in this many is a leap (in range)
	const LEAP_UP = 7.0;		// launch speed up (in the air ~2 * LEAP_UP / gravity tics)
	const LEAP_FAST = 22.0;		// the fastest it flies forward
	const LEAP_REACH = 14;		// how close its jaws must come in the air (past both radii)
	const LEAP_AIR_MIN = 4;		// tics in the air before it may land
	const LEAP_AIR_MAX = 50;	// gives up after this
	const SPIT_Z = 30;		// its mouth, over its feet

	Default
	{
		Health 80;
		GibHealth 15;
		Radius 20;
		Height 40;
		Mass 120;
		Speed 8;
		Scale 0.38;			// the marines' (make_zombies.py PIXEL)
		PainChance 120;
		MaxTargetRange 640;
		MinMissileChance 160;
		Monster;
		+FLOORCLIP
		SeeSound "surv/houndsight";
		ActiveSound "surv/houndactive";
		PainSound "surv/houndpain";
		DeathSound "surv/hounddeath";
		Tag "Hound";
		Obituary "%o was burned by a hound.";
		HitObituary "%o was mauled by a hound.";
	}

	int airTics;			// tics since the leap's launch
	bool leapBit;			// this leap has bitten

	// Leap now? Only from the floor, at a target in range, now and then.
	bool WantsLeap()
	{
		if (!target || pos.z > floorz + 1) return false;
		double d = Distance2D(target);
		return d >= LEAP_MIN && d <= LEAP_MAX && random[hound](1, LEAP_CHANCE) == 1;
	}

	// Forward speed that brings it down about where the target is (the time in the air: up and down at its gravity).
	double LeapSpeed()
	{
		double air = 2 * LEAP_UP / max(0.1, GetGravity());
		return target ? clamp(Distance2D(target) / air, 8, LEAP_FAST) : 12;
	}

	void Launch()
	{
		A_FaceTarget();
		vel.xy = AngleToVector(angle, LeapSpeed());
		vel.z = LEAP_UP;
		airTics = 0;
		leapBit = false;
		A_StartSound("surv/houndleap", CHAN_VOICE);
	}

	// One tic in the air: bite once whatever it reaches, land once back on the floor.
	void LeapTick()
	{
		airTics++;
		if (!leapBit && target && target.health > 0 && Distance2D(target) <= radius + target.radius + LEAP_REACH
			&& pos.z < target.pos.z + target.height && pos.z + height > target.pos.z)
		{
			leapBit = true;
			A_StartSound("surv/houndbite", CHAN_WEAPON);
			target.DamageMobj(self, self, random[hound](LEAP_LOW, LEAP_HIGH), 'Melee');
			vel.xy *= 0.3;			// stopped by what it hit
		}
		if ((airTics >= LEAP_AIR_MIN && pos.z <= floorz + 1 && vel.z <= 0) || airTics >= LEAP_AIR_MAX)
			SetStateLabel("Land");
	}

	void Bite()
	{
		A_CustomMeleeAttack(random[hound](BITE_LOW, BITE_HIGH), "surv/houndbite", "", 'Melee');
	}

	void Spit()
	{
		A_SpawnProjectile("SurvHoundFireball", SPIT_Z);
		Vector2 fwd = AngleToVector(angle, 14);
		for (int i = 0; i < 8; i++)
			SurvHoundFireball.Flame((pos.xy + fwd, pos.z + SPIT_Z), (fwd * 0.2 + (frandom[hound](-1, 1), frandom[hound](-1, 1)), frandom[hound](-0.5, 1.5)));
	}

	States
	{
	Spawn:
		SVHN ABCD 8 A_Look;
		Loop;
	See:
		SVHN EFGHIJKL 2 PathChase;
		Loop;
	Melee:
		SVHN M 4 A_FaceTarget;
		SVHN N 4 A_FaceTarget;
		SVHN O 5 Bite;
		SVHN P 5;
		Goto See;
	Missile:
		SVHN Q 0 A_JumpIf(WantsLeap(), "Leap");
		SVHN Q 8 A_FaceTarget;
		SVHN R 7 { A_FaceTarget(); A_StartSound("surv/houndspit", CHAN_WEAPON); }
		SVHN S 6 Spit;
		SVHN T 6;
		Goto See;
	Leap:
		SVHN U 8 A_FaceTarget;
		SVHN V 3 Launch;
	Flying:
		SVHN W 1 LeapTick;
		Loop;
	Land:
		SVHN X 7 { vel.xy *= 0.2; }
		Goto See;
	Pain:
		SVHN Y 3;
		SVHN Y 4 A_Pain;
		Goto See;
	Death:
		SVHX A 4;
		SVHX B 5 A_Scream;
		SVHX C 5;
		SVHX D 5 A_NoBlocking;
		SVHX EF 5;
		SVHX G -1;
		Stop;
	XDeath:
		SVHX H 3;
		SVHX I 4 A_XScream;
		SVHX J 4 A_NoBlocking;
		SVHX KLMN 4;
		SVHX O -1;
		Stop;
	Raise:
		SVHX GFEDCBA 5;
		Goto See;
	}
}

// The hound's spit: an invisible missile drawn only by the flames it streams, with an orange light; it bursts where it hits.
class SurvHoundFireball : Actor
{
	const DAMAGE = 9;
	const FLAMES = 6;		// trail flames per tic

	static color FireColour(int k)
	{
		switch (k)
		{
		case 0: return Color(255, 210, 90);
		case 1: return Color(255, 150, 40);
		case 2: return Color(240, 90, 20);
		}
		return Color(200, 50, 10);
	}

	Default
	{
		Radius 6;
		Height 8;
		Speed 15;
		Projectile;
		DamageFunction (DAMAGE);
		DamageType "Fire";
		RenderStyle "None";
		+BLOODLESSIMPACT
		DeathSound "surv/houndfirehit";
		Obituary "%o was burned by a hound.";
	}

	// One flame: an additive fullbright particle that rises a little, shrinks and fades; now and then dark smoke.
	static void Flame(Vector3 where, Vector3 vel, double size = 0)
	{
		FSpawnParticleParams p;
		p.color1 = FireColour(random[hound](0, 3));
		p.style = STYLE_Add;
		p.flags = SPF_FULLBRIGHT;
		p.lifetime = random[hound](10, 18);
		p.size = size > 0 ? size : frandom[hound](3, 6);
		p.sizestep = -0.2;
		p.pos = where;
		p.vel = vel;
		p.accel = (0, 0, 0.06);
		p.startalpha = frandom[hound](0.7, 1);
		p.fadestep = -1;
		Level.SpawnParticle(p);
		if (random[hound](0, 5) == 0)
		{
			FSpawnParticleParams s;
			s.color1 = Color(36, 30, 28);
			s.style = STYLE_Translucent;
			s.lifetime = random[hound](18, 30);
			s.size = frandom[hound](4, 7);
			s.sizestep = 0.15;
			s.pos = where;
			s.vel = vel * 0.3 + (0, 0, 0.5);
			s.startalpha = 0.45;
			s.fadestep = -1;
			Level.SpawnParticle(s);
		}
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		A_AttachLight('SurvHoundFire', DynamicLight.PointLight, Color(255, 120, 30), 64, 64, DynamicLight.LF_ATTENUATE);
	}

	override void Tick()
	{
		Super.Tick();
		if (bDestroyed || !bMissile) return;
		for (int i = 0; i < FLAMES; i++)
			Flame(pos + (0, 0, height * 0.5) - vel * frandom[hound](0, 1),
				vel * frandom[hound](0.05, 0.25) + (frandom[hound](-0.5, 0.5), frandom[hound](-0.5, 0.5), frandom[hound](-0.3, 0.5)));
	}

	override int DoSpecialDamage(Actor victim, int damage, Name damagetype)
	{
		if (victim && victim.player) victim.A_SetBlend("255 110 20", 0.28, 12);
		return damage;
	}

	// Where it hits: a burst of flames and sparks, the light goes.
	void Burst()
	{
		A_RemoveLight('SurvHoundFire');
		for (int i = 0; i < 18; i++)
			Flame(pos + (0, 0, height * 0.5), (frandom[hound](-2.5, 2.5), frandom[hound](-2.5, 2.5), frandom[hound](-1, 3)), frandom[hound](3, 7));
	}

	States
	{
	Spawn:
		TNT1 A -1;
		Stop;
	Death:
		TNT1 A 1 Burst;
		Stop;
	}
}
