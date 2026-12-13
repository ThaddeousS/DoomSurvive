// The mutant spider: eight clawed legs, a twisted torn body, and a face that is all teeth. Ours, in place of the
// stand-in imp (waves.txt, tier 1) with the imp's strength: it bites up close and from afar spits a clot of blood
// and broken teeth. Drops nothing.
//
// Sprites (tools/make_spider.py): SVQA, 8 rotations: A-F idle, G-N walk, O-S bite, T-W spit, X pain; SVQX, one
// image: A-G death (over on its back), H-O torn apart; SVQR A-J climbing out of a floor portal (climber.zs);
// SVQS A-B the spit, C-F its burst.
//
// The walk: a full cycle of steps is 16 tics and 40 units of floor, which is Speed every 2 tics, so the feet
// stay where they stand. Only every other A_Chase may spit, or it would spit more often than the imp did.

class SurvSpider : SurvClimber replaces DoomImp
{
	Default
	{
		Health 60;
		GibHealth 10;
		Radius 24;
		Height 52;
		Mass 100;
		Speed 5;
		Scale 0.38;			// the marines' (make_zombies.py PIXEL)
		PainChance 200;
		Monster;
		+FLOORCLIP
		SeeSound "imp/sight";
		PainSound "imp/pain";
		DeathSound "imp/death";
		ActiveSound "imp/active";
		Tag "Mutant Spider";
		HitObituary "%o was chewed apart by a mutant spider.";
		Obituary "%o was spat full of teeth by a mutant spider.";
	}

	// The throat empties: from the mouth, which is low and in front.
	void Spit()
	{
		A_FaceTarget();
		A_SpawnProjectile("SurvSpiderSpit", 30, 0, 0);
	}

	States
	{
	Spawn:
		SVQA ABCDEF 6 A_Look;
		Loop;
	See:
		SVQA G 2 A_Chase;
		SVQA H 2 A_Chase("Melee", null);
		SVQA I 2 A_Chase;
		SVQA J 2 A_Chase("Melee", null);
		SVQA K 2 A_Chase;
		SVQA L 2 A_Chase("Melee", null);
		SVQA M 2 A_Chase;
		SVQA N 2 A_Chase("Melee", null);
		Loop;
	Melee:
		SVQA O 5 A_FaceTarget;
		SVQA P 7 A_FaceTarget;
		SVQA Q 3 Lunge(5);
		SVQA R 5 Claw(3, 24);
		SVQA S 5;
		Goto See;
	Missile:
		SVQA T 7 A_FaceTarget;
		SVQA U 8 A_FaceTarget;
		SVQA V 5 Spit();
		SVQA W 6;
		Goto See;
	Pain:
		SVQA X 2;
		SVQA X 3 A_Pain;
		Goto See;
	Death:
		SVQX A 4;
		SVQX B 5 A_Scream;
		SVQX C 5;
		SVQX D 5 A_NoBlocking;
		SVQX E 5;
		SVQX F 6;
		SVQX G -1;
		Stop;
	XDeath:
		SVQX H 3;
		SVQX I 4 A_XScream;
		SVQX J 4 A_NoBlocking;
		SVQX KLMN 4;
		SVQX O -1;
		Stop;
	Rise:
		SVQR A 7 ClimbStart();
		SVQR B 7;
		SVQR C 6 A_StartSound("imp/active", CHAN_VOICE);
		SVQR D 6;
		SVQR E 7 ClimbExposed();
		SVQR F 6 A_FaceTarget;
		SVQR G 6 A_StartSound("imp/sight", CHAN_VOICE);
		SVQR H 5 ClimbUp();
		SVQR I 4 A_FaceTarget;
		SVQR J 4 ClimbEnd();
		Goto See;
	LowDeath:
		SVQX D 5 A_Scream;
		SVQX E 5 A_NoBlocking;
		SVQX F 6;
		SVQX G -1;
		Stop;
	Raise:
		SVQX GFEDCBA 5;
		Goto See;
	}
}

// The clot it spits: the imp's ball in speed and damage. Bright, so it can be seen coming in the dark.
class SurvSpiderSpit : Actor
{
	Default
	{
		Radius 6;
		Height 8;
		Speed 10;
		FastSpeed 20;
		Damage 3;
		Scale 0.38;
		Projectile;
		+RANDOMIZE
		SeeSound "imp/attack";
		DeathSound "misc/gibbed";
		Decal "BloodSplat";
		Obituary "%o was spat full of teeth by a mutant spider.";
	}

	void Drip()
	{
		A_SpawnParticle("7A0C0A", 0, 18, 2.5, 0, FRandom(-3, 3), FRandom(-3, 3), FRandom(-2, 3), 0, 0, 0, 0, 0, -0.12);
	}

	States
	{
	Spawn:
		SVQS AABB 2 Bright Drip();
		Loop;
	Death:
		SVQS C 4 Bright;
		SVQS DEF 4;
		Stop;
	}
}
