// The Charging Zombie replaces the tier-3 Demon: a broad, powerful zombie that
// lowers its shoulders, sprints in a straight line, smashes breakables, and hurls
// a player it hits backward. Sprite frames are built by tools/make/make_zombies.py.

class SurvZombieCharger : SurvZombie replaces Demon
{
	const CHARGE_MIN = 112;
	const CHARGE_MAX = 576;
	const CHARGE_SPEED = 16.0;
	const CHARGE_TICS = 40;
	const CHARGE_COOLDOWN = 140;
	const BREAK_DAMAGE = 55;
	const IMPACT_DAMAGE = 24;
	const PLAYER_SHOVE = 24.0;
	const PLAYER_LIFT = 5.0;
	const BLOCKED_MOVE = 4.0;		// moved less than this in a charge tic = ran into a wall

	bool charging;
	bool chargeHit;
	bool impactPlayed;
	int chargeTics;
	int chargeCooldown;
	double chargeAngle;
	Vector2 chargeLastPos;

	Default
	{
		Health 110;
		GibHealth 24;
		Radius 29;
		Height 72;
		Mass 420;
		Speed 4;
		Scale 0.48;
		PainChance 72;
		MaxTargetRange 720;
		MinMissileChance 255;
		SeeSound "surv/chargersight";
		ActiveSound "surv/chargeractive";
		PainSound "surv/chargerpain";
		DeathSound "surv/chargerdeath";
		Tag "Charging Zombie";
		HitObituary "%o was thrown back by a charging zombie.";
		Obituary "%o was crushed by a charging zombie.";
	}

	bool WantsCharge()
	{
		if (chargeCooldown > 0 || !target || target.health <= 0 || !SurvivorPlayer(target)
			|| pos.z > floorz + 1 || !CheckSight(target)) return false;
		double distance = Distance2D(target);
		return distance >= CHARGE_MIN && distance <= CHARGE_MAX;
	}

	void ChaseStep()
	{
		if (chargeCooldown > 0) chargeCooldown--;
		if (WantsCharge())
		{
			A_FaceTarget();
			SetStateLabel("Windup");
			return;
		}
		PathChase();
	}

	bool IsCharging() const
	{
		return charging;
	}

	void StartCharge()
	{
		chargeAngle = angle;
		charging = true;
		chargeHit = false;
		impactPlayed = false;
		chargeTics = 0;
		chargeLastPos = pos.xy;
		A_StartSound("surv/chargercharge", CHAN_7, CHANF_LOOPING, 0.85, ATTN_NORM);
	}

	bool IsBreakableActor(Actor obstacle)
	{
		let prop = SurvProp(obstacle);
		if (prop) return prop.bBreakable;
		let container = SurvContainer(obstacle);
		if (container) return container.bBreakable;
		let table = SurvCraftingTableBase(obstacle);
		if (table) return table.bBreakable;
		let barricade = SurvBarricade(obstacle);
		return barricade && barricade.bBreakable;
	}

	void SmashBreakables()
	{
		Vector2 forward = AngleToVector(chargeAngle, 1);
		Vector2 side = (-forward.y, forward.x);
		let it = BlockThingsIterator.Create(self, radius + CHARGE_SPEED + 64);
		while (it.Next())
		{
			Actor obstacle = it.thing;
			if (!obstacle || obstacle == self || obstacle == target || obstacle.health <= 0 || !IsBreakableActor(obstacle))
				continue;
			if (obstacle.pos.z >= pos.z + height || obstacle.pos.z + obstacle.height <= pos.z) continue;
			Vector2 offset = obstacle.pos.xy - pos.xy;
			double ahead = offset dot forward;
			double across = abs(offset dot side);
			if (ahead < -obstacle.radius * 0.5 || ahead > radius + obstacle.radius + CHARGE_SPEED
				|| across > radius + obstacle.radius) continue;
			obstacle.DamageMobj(self, self, BREAK_DAMAGE, 'Melee', DMG_NO_ARMOR | DMG_THRUSTLESS, chargeAngle);
			if (!impactPlayed)
			{
				A_StartSound("surv/chargerimpact", CHAN_BODY, CHANF_OVERLAP);
				impactPlayed = true;
			}
		}
	}

	void ShovePlayer(Actor victim, double direction, double force, double lift)
	{
		victim.vel.xy = AngleToVector(direction, force) + victim.vel.xy * 0.25;
		victim.vel.z = max(victim.vel.z, lift);
	}

	bool HitPlayer()
	{
		if (chargeHit || !target || target.health <= 0 || !SurvivorPlayer(target)
			|| Distance2D(target) > radius + target.radius + 12
			|| target.pos.z >= pos.z + height || target.pos.z + target.height <= pos.z) return false;
		chargeHit = true;
		A_StartSound("surv/chargerimpact", CHAN_BODY, CHANF_OVERLAP);
		target.DamageMobj(self, self, IMPACT_DAMAGE, 'Melee', DMG_NO_ARMOR | DMG_THRUSTLESS, chargeAngle);
		ShovePlayer(target, chargeAngle, PLAYER_SHOVE, PLAYER_LIFT);
		StopCharge();
		return true;
	}

	void ChargeStep()
	{
		if (!charging) return;
		chargeTics++;
		SmashBreakables();
		if (HitPlayer()) return;
		// out of time, off the floor, or a wall stopped it (after the first tic, which starts it moving)
		bool blocked = chargeTics > 1 && (pos.xy - chargeLastPos).Length() < BLOCKED_MOVE;
		if (chargeTics >= CHARGE_TICS || pos.z > floorz + 1 || blocked)
		{
			if (blocked && !impactPlayed) A_StartSound("surv/chargerimpact", CHAN_BODY, CHANF_OVERLAP);
			StopCharge();
			return;
		}
		chargeLastPos = pos.xy;
		vel.xy = AngleToVector(chargeAngle, CHARGE_SPEED);
	}

	// Ends a charge without changing state: pain and death interrupt one (else it would keep
	// breaking props as IsCharging and its run sound would loop on). Starts the cooldown.
	void CancelCharge()
	{
		if (!charging) return;
		charging = false;
		chargeCooldown = CHARGE_COOLDOWN;
		vel.xy = (0, 0);
		A_StopSound(CHAN_7);
	}

	void StopCharge()
	{
		CancelCharge();
		SetStateLabel("Recover");
	}

	void BodySlam()
	{
		if (!target || target.health <= 0 || Distance2D(target) > radius + target.radius + 12) return;
		target.DamageMobj(self, self, IMPACT_DAMAGE / 2, 'Melee', DMG_NO_ARMOR | DMG_THRUSTLESS, angle);
		if (SurvivorPlayer(target)) ShovePlayer(target, angle, PLAYER_SHOVE * 0.5, 2.0);
		A_StartSound("surv/chargerimpact", CHAN_BODY, CHANF_OVERLAP);
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		CancelCharge();
		Super.Die(source, inflictor, dmgflags, MeansOfDeath);
	}

	States
	{
	Spawn:
		SVZE ABCDEF 7 A_Look;
		Loop;
	See:
		SVZE GHIJ 2 ChaseStep;
		SVZE KLMN 2 ChaseStep;
		Loop;
	Melee:
		SVZE O 0 A_JumpIf(WantsCharge(), "Windup");
		SVZE O 4 A_FaceTarget;
		SVZE P 5 BodySlam;
		SVZE Q 5;
		Goto See;
	Windup:
		SVZE O 4 { A_FaceTarget(); A_StartSound("surv/chargerwindup", CHAN_VOICE); }
		SVZE P 4 A_FaceTarget;
		SVZE Q 4 { A_FaceTarget(); StartCharge(); }
		Goto ChargeRun;
	ChargeRun:
		SVZE R 1 ChargeStep;
		SVZE S 1 ChargeStep;
		SVZE T 1 ChargeStep;
		SVZE U 1 ChargeStep;
		SVZE V 1 ChargeStep;
		SVZE W 1 ChargeStep;
		SVZE X 1 ChargeStep;
		SVZE Y 1 ChargeStep;
		Loop;
	Recover:
		SVZE N 9;
		Goto See;
	Pain:
		SVZE Z 3 CancelCharge;
		SVZE Z 4 A_Pain;
		Goto See;
	Death:
		SVXE A 4;
		SVXE B 5 A_Scream;
		SVXE C 6 A_NoBlocking;
		SVXE DEF 5;
		SVXE G -1;
		Stop;
	XDeath:
		SVXE H 3;
		SVXE I 4 A_XScream;
		SVXE J 4 A_NoBlocking;
		SVXE KLMN 4;
		SVXE O -1;
		Stop;
	Rise:
		SVIE A 7 ClimbStart();
		SVIE B 9;
		SVIE C 6;
		SVIE D 7 A_StartSound("surv/chargeractive", CHAN_VOICE);
		SVIE E 7;
		SVIE F 6 ClimbExposed();
		SVIE G 7 A_FaceTarget;
		SVIE H 7;
		SVIE I 7 A_FaceTarget;
		SVIE J 5 { ClimbUp(); ClimbEnd(); }
		Goto See;
	LowDeath:
		SVXE C 5 A_Scream;
		SVXE D 5 A_NoBlocking;
		SVXE EF 5;
		SVXE G -1;
		Stop;
	Raise:
		SVXE GFEDCBA 5;
		Goto See;
	}
}
