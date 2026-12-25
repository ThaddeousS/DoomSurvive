// Steve: one of the player's unit, still alive in BASEMENT01's power room, a pistol in his right hand (sprites:
// tools/make/make_marine.py, 8 rotations). By day he stands at the electrical cabinet, looking at its red lamps and rubbing
// his chin (raised O-P, rubbed Q-T); he drops the hand to face a player who comes near. At night he fights the creatures he
// sees or can walk to (U aim, V-W the shot, X-Y reload), running to them along the navmesh (G-N), and walks back home once
// there are none: all SurvArmedNPC's doing (npc.zs). The room's doors keep him in (the navmesh ends at a shut door).
class SurvMarine : SurvArmedNPC
{
	Default
	{
		Tag "Steve";
		SurvNPC.Dialogue "power_marine";
		SurvArmedNPC.WalkSpeed 1.5;			// his steps over the walk's 32 tics (make_marine.py WALK_SPEED: the sprites' feet keep this pace)
		SurvArmedNPC.RunSpeed 2.8;			// his run's steps over its 24 tics (make_marine.py RUN_SPEED)
		SurvArmedNPC.ShootRange 640;
		SurvArmedNPC.Magazine 10;
		SurvArmedNPC.ShotTics 12, 4;
		SurvArmedNPC.ReloadTics 40;
		SurvArmedNPC.Pellets 1, 10, 16;
		SurvArmedNPC.Spread 2.5, 1.5;
		SurvArmedNPC.Muzzle 23.8, -2.3, 47.9;	// SVNM V's: tools/make/make_marine.py prints them
		SurvArmedNPC.ShotSound "surv/pistol";
		SurvArmedNPC.Flash "SurvPistolFlash";
		SurvArmedNPC.PoseAlone true;
		SurvArmedNPC.NearbyOnly true;
	}
	States
	{
	Spawn:
		SVNM ABCDEF 9;
		Loop;
	Walk:
		SVNM GHIJKLMN 4;
		Loop;
	Run:							// his own run (SVNR)
		SVNR ABCDEFGH 3;
		Loop;
	Pose:							// his left hand at his chin
		SVNM OP 4;
	PoseHeld:						// a couple of strokes, then still for a while, thinking
		SVNM QRSTQRST 7;
		SVNM Q 50;
		Loop;
	PoseDown:
		SVNM PO 4;
		Goto Spawn;
	Aim:
		SVNM U -1;
		Stop;
	Fire:							// ShotTics
		SVNM V 2 Shoot();
		SVNM W 4;
		SVNM U 6;
		Goto Aim;
	Reload:							// ReloadTics: the magazine out, a full one in, the slide racked
		SVNM X 12 A_StartSound("surv/magout", CHAN_BODY);
		SVNM Y 12 A_StartSound("surv/magin", CHAN_BODY);
		SVNM X 8 A_StartSound("surv/rack", CHAN_BODY);
		SVNM U 8;
		Goto Aim;
	}
}

// His pistol's muzzle flash: Jane's burst, smaller, and its light.
class SurvPistolFlash : SurvNPCFlash
{
	Default
	{
		Scale 0.2;
	}
	States
	{
	Spawn:
		SVJF A 2 Bright NoDelay A_AttachLight('SurvPistolFlash', DynamicLight.PointLight, Color(255, 200, 100), 180, 180,
			DynamicLight.LF_ATTENUATE);
		SVJF B 2 Bright A_AttachLight('SurvPistolFlash', DynamicLight.PointLight, Color(220, 130, 50), 100, 100,
			DynamicLight.LF_ATTENUATE);
		Stop;
	}
}
