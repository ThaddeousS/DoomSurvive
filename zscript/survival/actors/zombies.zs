// The zombies: the weakest creatures of the night (waves.txt, tier 1), our own in place of the stand-in
// ZombieMan. One man in three versions, each with its own rags, gait, idle and attack:
//
//   SurvZombieShambler  torn undershirt: a slow, slack lurch; claws down overhand with one arm
//   SurvZombieLimper    half a jacket: drags a stiff leg, one arm held out; throws himself at you with both
//   SurvZombieStalker   bare chest, rags: low and quick; springs with both claws, hits softer but sooner
//
// Melee only: they have no Missile state, so they can do nothing but walk up to you. They drop nothing.
//
// Sprites (tools/make_zombies.py): SVZA / SVZB / SVZC, 8 rotations: A-F idle, G-N walk, O-S attack, T pain;
// SVXA / SVXB / SVXC, one image: A-G death, H-O torn apart. A blow that leaves one GibHealth or more below 0
// tears it apart: in practice a nail board finishing off a wounded one.
//
// Out of a floor portal they climb: Rise (SVIA / SVIB / SVIC, one image facing the camera, the floor hides
// what is still under it), started by SurvPortal, which stays open until it is over. First only hands and a
// head show and nothing can hit them; from ClimbExposed on they can be killed on the way out, and then crumple
// where they are (LowDeath: the death from where he is already low) instead of standing up to fall.
//
// The walk: A_Chase every 2-3 tics with a small Speed, not one long step every 4, so they glide between the
// frames; Speed is matched to the length of their steps, so the feet don't slide much.

class SurvZombie : Actor abstract
{
	bool low;		// climbing out of the floor, not on his feet yet

	Default
	{
		Health 20;
		GibHealth 10;
		Radius 20;
		Height 56;
		Mass 100;
		Scale 0.38;			// the marines' (make_zombies.py PIXEL)
		PainChance 200;
		Monster;
		+FLOORCLIP
		SeeSound "grunt/sight";
		PainSound "grunt/pain";
		DeathSound "grunt/death";
		ActiveSound "grunt/active";
		Tag "Zombie";
		HitObituary "%o was torn apart by a zombie.";
		Obituary "%o was torn apart by a zombie.";
	}

	// Climbing out of the floor. Nothing stops or moves him meanwhile.
	void ClimbStart()
	{
		low = true;
		bShootable = false;
		bNoPain = true;
		bDontThrust = true;
		A_FaceTarget();
	}

	// Enough of him is out to be hit.
	void ClimbExposed()
	{
		bShootable = true;
	}

	void ClimbUp()
	{
		low = false;
	}

	void ClimbEnd()
	{
		bNoPain = Default.bNoPain;
		bDontThrust = Default.bDontThrust;
		A_FaceTarget();
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		bool crumple = low;
		low = false;
		bDontThrust = Default.bDontThrust;
		Super.Die(source, inflictor, dmgflags, MeansOfDeath);
		if (crumple && !bDestroyed && InStateSequence(CurState, FindState("Death"))) SetState(FindState("LowDeath"));
	}

	// The claws land, if the target is still in reach.
	void Claw(int low, int high)
	{
		A_CustomMeleeAttack(random(low, high), "imp/melee", "surv/swing");
	}

	// Throws itself at its target.
	void Lunge(double speed)
	{
		A_FaceTarget();
		if (target && pos.z <= floorz) Thrust(speed, angle);
	}
}

class SurvZombieShambler : SurvZombie replaces ZombieMan
{
	Default
	{
		Speed 3;
	}
	States
	{
	Spawn:
		SVZA ABCDEF 9 A_Look;
		Loop;
	See:
		SVZA GGHHIIJJKKLLMMNN 2 A_Chase;
		Loop;
	Melee:
		SVZA O 7 A_FaceTarget;
		SVZA P 6 A_FaceTarget;
		SVZA Q 3 Lunge(2);
		SVZA R 5 Claw(6, 12);
		SVZA S 7;
		Goto See;
	Pain:
		SVZA T 3;
		SVZA T 4 A_Pain;
		Goto See;
	Death:
		SVXA A 4;
		SVXA B 5 A_Scream;
		SVXA C 6 A_NoBlocking;
		SVXA DEF 5;
		SVXA G -1;
		Stop;
	XDeath:
		SVXA H 3;
		SVXA I 4 A_XScream;
		SVXA J 4 A_NoBlocking;
		SVXA KLMN 4;
		SVXA O -1;
		Stop;
	Rise:
		SVIA A 7 ClimbStart();
		SVIA B 9;
		SVIA C 6;
		SVIA D 7 A_StartSound("grunt/active", CHAN_VOICE);
		SVIA E 7;
		SVIA F 6 ClimbExposed();
		SVIA GH 7 A_FaceTarget;
		SVIA I 6;
		SVIA J 7 A_FaceTarget;
		SVIA K 6;
		SVIA L 6 ClimbUp();
		SVIA M 6 A_FaceTarget;
		SVIA N 5 ClimbEnd();
		Goto See;
	LowDeath:
		SVXA C 5 A_Scream;
		SVXA D 5 A_NoBlocking;
		SVXA EF 5;
		SVXA G -1;
		Stop;
	Raise:
		SVXA GFEDCBA 5;
		Goto See;
	}
}

class SurvZombieLimper : SurvZombie
{
	Default
	{
		Speed 2.4;
	}
	States
	{
	Spawn:
		SVZB A 14 A_Look;
		SVZB B 12 A_Look;
		SVZB C 3 A_Look;		// a twitch
		SVZB D 3 A_Look;
		SVZB E 5 A_Look;
		SVZB F 12 A_Look;
		Loop;
	See:
		SVZB GGHHIIJJ 2 A_Chase;	// the good leg steps ...
		SVZB KKLLMMNN 3 A_Chase;	// ... and the bad one is dragged after it
		Loop;
	Melee:
		SVZB O 6 A_FaceTarget;
		SVZB P 8 A_FaceTarget;
		SVZB Q 4 Lunge(5);
		SVZB R 8 Claw(5, 11);
		SVZB S 9;
		Goto See;
	Pain:
		SVZB T 3;
		SVZB T 5 A_Pain;
		Goto See;
	Death:
		SVXB A 4;
		SVXB B 4 A_Scream;
		SVXB C 4 A_NoBlocking;
		SVXB DEF 4;
		SVXB G -1;
		Stop;
	XDeath:
		SVXB H 3;
		SVXB I 4 A_XScream;
		SVXB J 4 A_NoBlocking;
		SVXB KLMN 4;
		SVXB O -1;
		Stop;
	Rise:
		SVIB A 8 ClimbStart();
		SVIB B 9;
		SVIB C 6;
		SVIB D 8 A_StartSound("grunt/active", CHAN_VOICE);
		SVIB E 7;
		SVIB F 6 ClimbExposed();
		SVIB G 8 A_FaceTarget;
		SVIB H 9;
		SVIB I 9 A_FaceTarget;
		SVIB J 8;
		SVIB K 8;
		SVIB L 7 ClimbUp();
		SVIB M 6 A_FaceTarget;
		SVIB N 5 ClimbEnd();
		Goto See;
	LowDeath:
		SVXB D 5 A_Scream;
		SVXB E 4 A_NoBlocking;
		SVXB F 4;
		SVXB G -1;
		Stop;
	Raise:
		SVXB GFEDCBA 5;
		Goto See;
	}
}

class SurvZombieStalker : SurvZombie
{
	Default
	{
		Speed 7;
		PainChance 160;
	}
	States
	{
	Spawn:
		SVZC ABCDEF 6 A_Look;
		Loop;
	See:
		SVZC GHIJKLMN 3 A_Chase;
		Loop;
	Melee:
		SVZC O 5 A_FaceTarget;
		SVZC P 4 A_FaceTarget;
		SVZC Q 3 Lunge(4);
		SVZC R 4 Claw(4, 8);
		SVZC S 5;
		Goto See;
	Pain:
		SVZC T 2;
		SVZC T 3 A_Pain;
		Goto See;
	Death:
		SVXC A 3;
		SVXC B 4 A_Scream;
		SVXC C 4 A_NoBlocking;
		SVXC DEF 4;
		SVXC G -1;
		Stop;
	XDeath:
		SVXC H 3;
		SVXC I 4 A_XScream;
		SVXC J 4 A_NoBlocking;
		SVXC KLMN 4;
		SVXC O -1;
		Stop;
	Rise:
		SVIC A 6 ClimbStart();
		SVIC B 5 A_StartSound("grunt/sight", CHAN_VOICE);
		SVIC C 5;
		SVIC D 4 ClimbExposed();
		SVIC E 3;
		SVIC F 3 A_FaceTarget;
		SVIC G 3;
		SVIC H 7 A_FaceTarget;
		SVIC I 4 ClimbUp();
		SVIC J 5 ClimbEnd();
		Goto See;
	LowDeath:
		SVXC C 4 A_Scream;
		SVXC D 4 A_NoBlocking;
		SVXC EF 4;
		SVXC G -1;
		Stop;
	Raise:
		SVXC GFEDCBA 5;
		Goto See;
	}
}
