// The vulture (SurvVulture "Vulture", ednum 20159, waves.txt tier 3, in place of the stand-in ChaingunGuy): a gaunt crimson bird creature with
// blue-violet wings and a gnarled staff. It flies, keeping HOVER above its target, casts slow purple orbs from its staff
// that follow the player, and dives at the player when close. Drops nothing.
//
// Flight: +FLOAT +NOGRAVITY with FloatSpeed 0, so the engine's own float (which holds a floater at its target's
// height) does nothing; Steer() climbs or sinks it toward HOVER over the target (or over the floor with no target),
// at most CLIMB a tic, between the floor and the ceiling. A wave brings it out of a ceiling portal in a low room
// (SurvWaves.ArriveByPortal: bFloat), otherwise out of the floor or a wall.
//
// Its attacks:
//   The dive (M-P), at a target in sight within DIVE_MIN..DIVE_RANGE, after DIVE_COOLDOWN: it draws its wings up (M),
//     stoops (N: DiveTick every tic flies it at the target, DIVE_SPEED, turning at most DIVE_TURN a tic), and once
//     within DIVE_REACH strikes (O: talons, DIVE_LOW-DIVE_HIGH, surv/vulturehit), then flares its wings and climbs
//     back up (P). A dive that reaches nothing in DIVE_TICS, or meets the floor, pulls up.
//   The cast (Missile, I-L), every CAST_COOLDOWN + up to CAST_JITTER tics at a target in sight CAST_MIN or further: raises its staff (surv/vulturecast, purple sparks gather at its head) and thrusts it: a
//     SurvVultureOrb flies from the staff's head (CAST_Z, CAST_SIDE).
//   Right over its target (within DIVE_MIN), no dive cooling down: a swipe (Melee: the strike alone).
//   Between dives (DIVE_COOLDOWN) it backs off to RETREAT, so it casts from range.
//
// Sprites (tools/make/make_vulture.py): SVVU, 8 rotations: A-D hover, E-H fly, I-L cast, M-P dive, Q pain;
// SVVY, one image: A-G death (falls, lies on its back), H-O torn apart; SVVO the orb.
// Sounds (tools/generate/gen_sfx.py): surv/vulturesight, /vultureactive, /vultureflap, /vulturecast, /vulturedive,
// /vulturehit, /vulturepain, /vulturedeath; the orb's /vultureorb (loop), /vultureorbpop.

class SurvVulture : Actor replaces ChaingunGuy
{
	mixin SurvPathChaser;

	const HOVER = 56;		// how high over its target's feet it flies
	const CLIMB = 3.0;		// the fastest it climbs or sinks, units a tic
	const DIVE_MIN = 48;		// dives only at a target this far ...
	const DIVE_RANGE = 288;		// ... to this far (2D)
	const DIVE_COOLDOWN = 105;	// tics after a dive before the next
	const DIVE_SPEED = 15.0;
	const DIVE_TURN = 6.0;		// degrees a tic it bends its dive toward the target
	const DIVE_TICS = 40;		// gives up a dive after this
	const DIVE_REACH = 20;		// how close (past both radii) its talons must come
	const DIVE_LOW = 10;
	const DIVE_HIGH = 22;
	const CAST_Z = 50;		// the staff's head when it thrusts, over its feet ...
	const CAST_SIDE = -14;		// ... and to its right
	const CAST_MIN = 96;		// casts only at a target at least this far
	const CAST_COOLDOWN = 70;	// tics after a cast before the next (plus up to CAST_JITTER)
	const CAST_JITTER = 70;
	const DIVE_BLOCKED = 3.0;	// a stoop moving less than this in a tic hit something: it pulls up
	const RETREAT = 224;		// between dives it backs off to this far, to cast from there ...
	const RETREAT_SPEED = 6.0;	// ... this fast
	const DRAG = 0.85;		// what is left of its sideways speed each tic out of a dive (floaters get no air friction)

	int diveTics;
	int diveCooldown;
	int castCooldown;
	Vector3 lastPos;
	bool diveHit;

	Default
	{
		Health 110;
		GibHealth 25;
		Radius 22;
		Height 56;
		Mass 200;
		Speed 9;
		FloatSpeed 0;			// its height is Steer()'s, not the engine's float
		Scale 0.38;			// the marines' (make_zombies.py PIXEL)
		PainChance 90;
		MaxTargetRange 900;
		Monster;
		+FLOAT
		+NOGRAVITY
		SeeSound "surv/vulturesight";
		ActiveSound "surv/vultureactive";
		PainSound "surv/vulturepain";
		DeathSound "surv/vulturedeath";
		Tag "Vulture";
		Obituary "%o was struck down by a vulture's magic.";
		HitObituary "%o was torn apart by a vulture.";
	}

	override void BeginPlay()
	{
		Super.BeginPlay();
		castCooldown = CAST_COOLDOWN;		// not the moment it arrives
	}

	// Holds it HOVER over its target (or over the floor), within the room.
	void Steer()
	{
		double want = (target && target.health > 0 ? target.pos.z : floorz) + HOVER;
		want = clamp(want, floorz + 4, max(floorz + 4, ceilingz - height - 4));
		vel.z = clamp((want - pos.z) * 0.2, -CLIMB, CLIMB);
	}

	bool WantsDive()
	{
		if (diveCooldown > 0 || !target || target.health <= 0 || !CheckSight(target)) return false;
		double d = Distance2D(target);
		return d >= DIVE_MIN && d <= DIVE_RANGE;
	}

	bool CanCast()
	{
		return castCooldown <= 0 && target && target.health > 0 && Distance2D(target) >= CAST_MIN
			&& Distance2D(target) <= MaxTargetRange && CheckSight(target);
	}

	// The flying chase: a wing beat now and then, keeps its height. It chooses its own attacks (A_Chase gets neither a
	// melee nor a missile state): a dive or a cast when either is ready (both: one at random), a swipe when right over
	// its target. Between dives it backs off to RETREAT, where it casts.
	void FlyChase()
	{
		bool dive = WantsDive(), cast = CanCast();
		if (dive && cast) { if (random[vulture](0, 1)) cast = false; else dive = false; }
		if (dive)
		{
			SetStateLabel("Dive");
			return;
		}
		if (cast)
		{
			SetStateLabel("Missile");
			return;
		}
		double d = target ? Distance2D(target) : 99999;
		if (target && target.health > 0 && d < DIVE_MIN && diveCooldown <= 0)
		{
			SetStateLabel("Melee");
			return;
		}
		if (target && target.health > 0 && diveCooldown > 0 && d < RETREAT)
		{
			A_FaceTarget();
			vel.xy = AngleToVector(angle + 180, RETREAT_SPEED);
			A_Chase(null, null, CHF_DONTMOVE | CHF_NODIRECTIONTURN);
		}
		else PathChase(null, null);
		Steer();
	}

	void HoverLook()
	{
		A_Look();
		Steer();
	}

	void Flap()
	{
		A_StartSound("surv/vultureflap", CHAN_BODY, CHANF_OVERLAP, 0.7);
	}

	void StartDive()
	{
		A_FaceTarget();
		diveTics = 0;
		diveHit = false;
		lastPos = pos;
		A_StartSound("surv/vulturedive", CHAN_VOICE);
	}

	// One tic of the stoop: fly at the target's middle, bending toward it; strike once in reach.
	void DiveTick()
	{
		diveTics++;
		if (!target || target.health <= 0)
		{
			EndDive();
			return;
		}
		// at the head: coming in from above keeps it clear of low things in the way
		Vector3 to = target.pos + (0, 0, target.height * 0.85) - (pos + (0, 0, height * 0.4));
		double want = VectorAngle(to.x, to.y);
		angle += clamp(DeltaAngle(angle, want), -DIVE_TURN, DIVE_TURN);
		double pitchTo = -atan2(to.z, to.xy.Length());
		Vector3 dir = (AngleToVector(angle, cos(pitchTo)), -sin(pitchTo));
		vel = dir * DIVE_SPEED;
		if (Distance2D(target) <= radius + target.radius + DIVE_REACH
			&& pos.z < target.pos.z + target.height && pos.z + height > target.pos.z)
		{
			SetStateLabel("Strike");
			return;
		}
		bool blocked = diveTics > 2 && (pos - lastPos).Length() < DIVE_BLOCKED;
		lastPos = pos;
		if (diveTics >= DIVE_TICS || blocked || (pos.z <= floorz + 1 && vel.z <= 0)) EndDive();
	}

	void Strike()
	{
		vel *= 0.2;
		if (diveHit || !target || target.health <= 0) return;
		if (Distance2D(target) > radius + target.radius + DIVE_REACH + 8) return;
		diveHit = true;
		A_StartSound("surv/vulturehit", CHAN_WEAPON);
		target.DamageMobj(self, self, random[vulture](DIVE_LOW, DIVE_HIGH), 'Melee');
	}

	void EndDive()
	{
		diveCooldown = DIVE_COOLDOWN;
		vel.xy *= 0.3;
		SetStateLabel("PullUp");
	}

	// Purple sparks gathering at the raised staff's head.
	void Gather()
	{
		A_FaceTarget();
		Vector2 side = AngleToVector(angle - 90, -CAST_SIDE);
		for (int i = 0; i < 6; i++)
		{
			Vector3 at = (pos.xy + side + AngleToVector(angle, 6), pos.z + CAST_Z + 16);
			Vector3 off = (frandom[vulture](-12, 12), frandom[vulture](-12, 12), frandom[vulture](-12, 12));
			SurvVultureOrb.Spark(at + off, -off * 0.08);
		}
	}

	void Cast()
	{
		A_FaceTarget();
		castCooldown = CAST_COOLDOWN + random[vulture](0, CAST_JITTER);
		let orb = A_SpawnProjectile("SurvVultureOrb", CAST_Z, CAST_SIDE);
		if (orb) orb.tracer = target;
	}

	override void Tick()
	{
		Super.Tick();
		if (bDestroyed || health <= 0 || isFrozen()) return;
		if (diveCooldown > 0) diveCooldown--;
		if (castCooldown > 0) castCooldown--;
		// out of the dive it holds its height (also in pain and casting), and its leftover speed dies away
		if (!InStateSequence(CurState, FindState("Dive")) && !InStateSequence(CurState, FindState("Stoop"))
			&& !InStateSequence(CurState, FindState("Strike")))
		{
			Steer();
			vel.xy *= DRAG;
		}
	}

	// It falls when it dies.
	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		bNoGravity = false;
		bFloat = false;
		Super.Die(source, inflictor, dmgflags, MeansOfDeath);
	}

	States
	{
	Spawn:
		SVVU A 5 { HoverLook(); Flap(); }
		SVVU BCD 5 HoverLook;
		Loop;
	See:
		SVVU E 3 { FlyChase(); Flap(); }
		SVVU FGH 3 FlyChase;
		Loop;
	Missile:
		SVVU I 8 { A_FaceTarget(); A_StartSound("surv/vulturecast", CHAN_WEAPON); }
		SVVU J 4 Gather;
		SVVU J 4 Gather;
		SVVU K 6 Cast;
		SVVU L 8 A_FaceTarget;
		Goto See;
	Melee:				// right over its target: a swipe of the talons
		SVVU O 4 { A_FaceTarget(); diveHit = false; }
		SVVU O 0 Strike;
		SVVU P 8 { diveCooldown = DIVE_COOLDOWN; }
		Goto See;
	Dive:
		SVVU M 7 { StartDive(); Flap(); vel.z = 2; }
	Stoop:
		SVVU N 1 DiveTick;
		Loop;
	Strike:
		SVVU O 6 Strike;
		Goto PullUp;
	PullUp:
		SVVU P 8 { vel.xy *= 0.5; Flap(); diveCooldown = DIVE_COOLDOWN; }
		Goto See;
	Pain:
		SVVU Q 3;
		SVVU Q 4 A_Pain;
		Goto See;
	Death:
		SVVY A 4 A_Scream;
		SVVY B 4;
	Falling:
		SVVY C 1 A_JumpIf(pos.z <= floorz + 1, "Landed");
		Loop;
	Landed:
		SVVY D 4 A_NoBlocking;
		SVVY EF 5;
		SVVY G -1;
		Stop;
	XDeath:
		SVVY H 1 A_JumpIf(pos.z <= floorz + 1, "Splat");
		Loop;
	Splat:
		SVVY H 3;
		SVVY I 4 A_XScream;
		SVVY J 4 A_NoBlocking;
		SVVY KLMN 4;
		SVVY O -1;
		Stop;
	Raise:
		SVVY GFEDCBA 5;
		Goto See;
	}
}

// The vulture's orb: a slow purple ball of magic that follows its target (tracer). It can be shot or hit with a melee
// weapon (SHOOTABLE, Health 1: it bursts harmlessly); it bursts on what it hits (DAMAGE), and after LIFE tics on its
// own, hurting what is within SPLASH_RADIUS (SPLASH). A purple light, a trail of sparks, a hum (surv/vultureorb).
class SurvVultureOrb : Actor
{
	const DAMAGE = 12;
	const LIFE = 280;		// 8 s, then it bursts by itself
	const SPLASH = 10;
	const SPLASH_RADIUS = 56;
	const TURN = 5;			// degrees a tic it bends toward its target (A_SeekerMissile)

	int age;

	Default
	{
		Radius 8;
		Height 16;
		Speed 5;
		Health 1;
		Scale 0.5;
		Projectile;
		-NOBLOCKMAP			// hitscans and swings only find what is in the blockmap
		+SHOOTABLE			// shot or hit, it bursts
		+NOBLOOD
		+DONTTHRUST
		+NOTARGET			// monsters don't fight it
		+SEEKERMISSILE
		+BRIGHT
		RenderStyle "Add";
		Alpha 0.95;
		DamageFunction (DAMAGE);
		DamageType "Magic";
		Obituary "%o was struck down by a vulture's magic.";
	}

	static void Spark(Vector3 where, Vector3 vel)
	{
		FSpawnParticleParams p;
		p.color1 = random[vulture](0, 2) == 0 ? Color(240, 190, 255) : Color(170, 70, 255);
		p.style = STYLE_Add;
		p.flags = SPF_FULLBRIGHT;
		p.lifetime = random[vulture](10, 20);
		p.size = frandom[vulture](2, 4);
		p.sizestep = -0.12;
		p.pos = where;
		p.vel = vel;
		p.startalpha = frandom[vulture](0.6, 1);
		p.fadestep = -1;
		Level.SpawnParticle(p);
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		A_AttachLight('SurvVultureOrb', DynamicLight.PointLight, Color(170, 60, 255), 56, 56, DynamicLight.LF_ATTENUATE);
		A_StartSound("surv/vultureorb", CHAN_BODY, CHANF_LOOPING, 0.6);
	}

	override void Tick()
	{
		Super.Tick();
		if (bDestroyed || !bMissile || isFrozen()) return;
		age++;
		if (age % 2 == 0) A_SeekerMissile(0, TURN, SMF_PRECISE);
		Spark(pos + (0, 0, height * 0.5) + (frandom[vulture](-3, 3), frandom[vulture](-3, 3), frandom[vulture](-3, 3)),
			-vel * 0.2 + (0, 0, frandom[vulture](-0.2, 0.4)));
		if (age >= LIFE) SetStateLabel("TimeUp");
	}

	// Orbs pass through each other (shootable, they would otherwise burst each other) and their caster.
	override bool CanCollideWith(Actor other, bool passive)
	{
		return !(other is 'SurvVultureOrb');
	}

	override int DoSpecialDamage(Actor victim, int damage, Name damagetype)
	{
		if (victim && victim.player) victim.A_SetBlend("170 60 255", 0.3, 14);
		return damage;
	}

	// Shot or hit: it bursts, harmless; flying on would hit what was behind it.
	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		if (bMissile)
		{
			bMissile = false;
			vel = (0, 0, 0);
			bShootable = false;
			SetStateLabel("Pop");
			return;
		}
		Super.Die(source, inflictor, dmgflags, MeansOfDeath);
	}

	void Burst(bool hurt)
	{
		bMissile = false;
		bShootable = false;
		vel = (0, 0, 0);
		A_StopSound(CHAN_BODY);
		A_RemoveLight('SurvVultureOrb');
		A_StartSound("surv/vultureorbpop", CHAN_VOICE);
		if (hurt) A_Explode(SPLASH, SPLASH_RADIUS, XF_NOSPLASH, false, SPLASH_RADIUS);
		for (int i = 0; i < 24; i++)
			Spark(pos + (0, 0, height * 0.5), (frandom[vulture](-3, 3), frandom[vulture](-3, 3), frandom[vulture](-2, 3)));
	}

	States
	{
	Spawn:
		SVVO ABCD 3;
		Loop;
	Death:				// hit something
		SVVO E 3 Burst(false);
		SVVO FGH 3;
		Stop;
	TimeUp:				// out of time: bursts where it is, hurting what is near
		SVVO E 3 Burst(true);
		SVVO FGH 3;
		Stop;
	Pop:				// shot down
		SVVO E 3 Burst(false);
		SVVO FGH 3;
		Stop;
	}
}
