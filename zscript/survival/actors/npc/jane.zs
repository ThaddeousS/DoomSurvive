// Jane, a scientist of the facility who is still alive: field clothes scratched and bloodied, a sawed-off double
// barrel in her left hand (sprites: tools/make/make_jane.py, 8 rotations). By day she stands at her spot in OFFICE (the
// whiteboard), right hand on her hip (raised O-P, held Q-T), facing a player who comes near. At night she fights the
// creatures with the shotgun (U aim, V-W the shot, X-Y reload), running to them along the navmesh (G-N), and walks
// back home once the night is over or they're all dead: all SurvArmedNPC's doing (npc.zs).
class SurvJane : SurvArmedNPC
{
	Default
	{
		Tag "Jane";
		SurvNPC.Dialogue "jane";
		SurvArmedNPC.WalkSpeed 1.4;			// her steps over the walk's 32 tics (make_jane.py WALK_SPEED: the sprites' feet keep this pace)
		SurvArmedNPC.RunSpeed 2.6;			// her run's steps over its 24 tics (make_jane.py RUN_SPEED)
		SurvArmedNPC.ShootRange 448;
		SurvArmedNPC.Magazine 2;			// both barrels
		SurvArmedNPC.ShotTics 14, 12;
		SurvArmedNPC.ReloadTics 42;
		SurvArmedNPC.Pellets 10, 5, 10;
		SurvArmedNPC.Spread 6.5, 3;
		SurvArmedNPC.Muzzle 24.6, -10.5, 39.3;	// SVJN V's: tools/make/make_jane.py prints them
		SurvArmedNPC.ShotSound "surv/janeshot";
		SurvArmedNPC.Flash "SurvJaneFlash";
	}
	States
	{
	Spawn:
		SVJN ABCDEF 9;
		Loop;
	Walk:
		SVJN GHIJKLMN 4;
		Loop;
	Run:							// her own run (SVJR): both feet off the floor between steps
		SVJR ABCDEFGH 3;
		Loop;
	Pose:							// her hand on her hip
		SVJN OP 4;
	PoseHeld:
		SVJN QRST 12;
		Loop;
	PoseDown:
		SVJN PO 4;
		Goto Spawn;
	Aim:
		SVJN U -1;
		Stop;
	Fire:							// ShotTics
		SVJN V 3 Shoot();
		SVJN W 5;
		SVJN U 6;
		Goto Aim;
	Reload:							// ReloadTics: broken open, two loaded in, snapped shut
		SVJN X 6 A_StartSound("surv/janereload", CHAN_BODY);
		SVJN Y 30;
		SVJN X 6;
		Goto Aim;
	}
}

// Jane's muzzle flash: a burst on the muzzle (tools/make/make_jane.py SVJF, from a ComfyUI picture) and a bright light that
// lights the room for the moment.
class SurvJaneFlash : SurvNPCFlash
{
	States
	{
	Spawn:
		SVJF A 2 Bright NoDelay A_AttachLight('SurvJaneFlash', DynamicLight.PointLight, Color(255, 190, 90), 280, 280,
			DynamicLight.LF_ATTENUATE);
		SVJF B 2 Bright A_AttachLight('SurvJaneFlash', DynamicLight.PointLight, Color(220, 120, 40), 160, 160,
			DynamicLight.LF_ATTENUATE);
		Stop;
	}
}
