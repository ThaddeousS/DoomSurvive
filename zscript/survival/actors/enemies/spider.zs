// The mutant spider: eight clawed legs, a twisted torn body, and a face that is all teeth. Ours, in place of the
// stand-in imp (waves.txt, tier 1) with the imp's strength. Melee only, like the zombies: no Missile state, so it can
// only run up and bite. Drops nothing.
//
// Sprites (tools/make/make_spider.py): SVQA, 8 rotations: A-F idle, G-N walk, O-S bite, T-W spit, X pain; SVQX, one
// image: A-G death (over on its back), H-O torn apart; SVQR A-J climbing out of a floor portal (climber.zs);
// SVQS A-B the spit, C-F its burst. The spit frames (SVQA T-W, SVQS) are unused since it lost its spit.
//
// The walk: a full cycle of steps is 16 tics and 40 units of floor, which is Speed every 2 tics, so the feet
// stay where they stand.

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
	}

	States
	{
	Spawn:
		SVQA ABCDEF 6 A_Look;
		Loop;
	See:
		SVQA GHIJKLMN 2 PathChase;
		Loop;
	Melee:
		SVQA O 5 A_FaceTarget;
		SVQA P 7 A_FaceTarget;
		SVQA Q 3 Lunge(5);
		SVQA R 5 Claw(3, 24);
		SVQA S 5;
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
