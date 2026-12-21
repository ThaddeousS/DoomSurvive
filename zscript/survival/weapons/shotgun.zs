// The shotgun (SurvWeapon): a sawed-off over-under double barrel made from a cracked gun, the way Jane made hers
// (actors/npc/jane.zs). She teaches its recipe (dialogue.txt, node "weapon": `teaches SurvShotgun`); crafting
// it teaches the Shell recipe (SurvivorPlayer.LearnAmmoFor). Each shot fires one barrel (PELLETS); the two loaded
// shells are SurvShotgunChamber (ammo 1, like the pistol's magazine), the Shells carried ammo 2. After the second
// shot (or on R with a barrel spent) it is reloaded: turned up on its side in the hand, broken open, the spent shells
// fly out, the other hand pushes fresh ones in, and it is snapped shut and brought back down.
// Sprites (tools/make/make_shotgun.py: the sawed-off's mesh, gen_props.py sawed_off, in the pistol's black-gloved hand;
// the other hand a ComfyUI picture): SVOA A ready, B the shot; SVOB A-H the reload (A-C turning it onto its side,
// D breaking open, E open and empty, F loaded, G snapping shut, H shut); SVOE A-D a spent shell tumbling (overlays
// SHELL_LAYER, SHELL_LAYER + 1: as many as were spent), SVOG A the other hand with two shells, B empty (overlay HAND_LAYER); SVOI the pickup.
// Every held sprite is on one canvas with the same offsets: MOUTH_*, LOWER_* and EJECT are canvas points / ways
// (make_shotgun.py prints them). Sound: Jane's reload (surv/janereload: open, shells in, shut) timed to the frames.
class SurvShotgun : SurvWeapon
{
	const PELLETS = 10;			// one barrel
	const BARRELS = 2;
	const SPREAD = 11.25;			// degrees either side, at most
	const SPREAD_UP = 7.1;
	const HAND_LAYER = 2;			// the other hand: in front of the gun
	const SHELL_LAYER = 3;			// the two spent shells: in front too (they fly out toward the eye)
	// canvas -> overlay offset units (the weapon is drawn at WeaponScaleX / Y)
	const SX = 0.8;
	const SY = 0.96;
	const LIFT = 40;				// the reload raises the gun this far (screen units): the open breech clears the hotbar
	// make_shotgun.py's print: the chambers' mouths in SVOB E (canvas pixels) and the way out of them
	const MOUTH_X = 164.4;
	const MOUTH_Y = 106.1;
	const LOWER_X = 157.4;
	const LOWER_Y = 114.0;
	const EJECT_X = -1.0;
	const EJECT_Y = -0.09;
	const SHELL_SPEED = 4.5;		// canvas pixels a tic, out of the chambers ...
	const SHELL_UP = 3.0;			// ... and up
	const SHELL_FALL = 0.7;			// gravity, a tic
	const SHELL_LIFE = 24;
	// the other hand's way in and out (canvas pixels from where its shells meet the chambers), tics
	const HAND_FROM_X = -70;
	const HAND_FROM_Y = 90;
	const HAND_IN = 6;
	const HAND_OUT = 8;

	Vector2 shellPos[2], shellVel[2];
	int shellAge;
	int spent;				// barrels fired when the reload began: that many shells fly out
	int handTic, handPhase;			// 1 coming in, 2 pushing (empty hand), 3 going out

	Default
	{
		Tag "Shotgun";
		Inventory.Icon "SVOIA0";
		Weapon.SlotNumber 3;
		Weapon.SelectionOrder 400;
		Weapon.WeaponScaleX 0.8;		// like the pistol: the same hand at the same size
		Weapon.WeaponScaleY 0.96;
		Weapon.AmmoType1 "SurvShotgunChamber";
		Weapon.AmmoUse1 1;
		Weapon.AmmoGive1 0;			// crafted empty
		Weapon.AmmoType2 "Shell";		// the reserve: reloads take from it
		Weapon.AmmoUse2 0;
		Weapon.AmmoGive2 0;
		+WEAPON.AMMO_OPTIONAL			// stays in hand when empty
		Inventory.PickupMessage "You picked up a sawed-off shotgun.";
		Obituary "%o was blasted by %k's sawed-off shotgun.";
	}
	States
	{
	Ready:
		SVOA A 1 A_WeaponReady(WRF_ALLOWRELOAD);
		Loop;
	Deselect:
		SVOA A 1 A_Lower;
		Loop;
	Select:
		SVOA A 1 A_Raise;
		Loop;
	Fire:
		SVOA A 0 A_JumpIf(!invoker.Ammo1 || invoker.Ammo1.Amount <= 0, "Empty");
		SVOA A 2;
		SVOA B 3 Bright A_FireSurvShotgun;
		SVOA A 3 A_WeaponOffset(0, 44);			// the kick settling
		SVOA A 3 A_WeaponOffset(0, 36);
		SVOA A 3 A_WeaponOffset(0, 32);
		SVOA A 0 A_JumpIf(invoker.Ammo1 && invoker.Ammo1.Amount <= 0 && invoker.CanReload(), "Reload");	// both fired
		SVOA A 2 A_ReFire;
		Goto Ready;
	// both barrels spent: reload if there are shells, else the trigger clicks
	Empty:
		SVOA A 0 A_JumpIf(invoker.CanReload(), "Reload");
		SVOA A 2 A_StartSound("surv/pistoldry", CHAN_WEAPON);
		SVOA A 2 A_WeaponOffset(0, 34);
		SVOA A 3 A_WeaponOffset(0, 32);
		SVOA A 10;
		Goto Ready;
	// up on its side, broken open, shells out, two in, snapped shut, back down (surv/janereload: open at D, shells in at
	// tic 14 after it (F), shut at tic 27 (G))
	Reload:
		SVOA A 0 A_JumpIf(!invoker.CanReload(), "Ready");
		SVOB A 2 A_WeaponOffset(0, 32 - invoker.LIFT * 0.3);
		SVOB B 2 A_WeaponOffset(0, 32 - invoker.LIFT * 0.6);
		SVOB C 2 A_WeaponOffset(0, 32 - invoker.LIFT * 0.85);
		SVOB D 2 A_OpenBreech;
		SVOB E 6 A_EjectShells;
		SVOB E 6 A_HandIn;
		SVOB F 5 A_ShellsIn;
		SVOB F 8 A_HandOut;
		SVOB G 2 A_SnapShut;
		SVOB H 3;
		SVOB C 2 A_WeaponOffset(0, 32 - invoker.LIFT * 0.85);
		SVOB B 2 A_WeaponOffset(0, 32 - invoker.LIFT * 0.6);
		SVOB A 2 A_WeaponOffset(0, 32 - invoker.LIFT * 0.3);
		SVOA A 3 A_WeaponOffset(0, 32);
		Goto Ready;
	Flash:
		TNT1 A 4 A_MuzzleLight(true);		// a light at the muzzle (A_Light1 would light the whole level)
		TNT1 A 0 A_MuzzleLight(false);
		Goto LightDone;
	Hand:
		SVOG A -1;
		Stop;
	Shell:
		SVOE A -1;
		Stop;
	Spawn:
		SVOI A -1;
		Stop;
	}

	// A barrel spent and a shell to put in it.
	clearscope bool CanReload() const
	{
		return Owner && Ammo1 && Ammo2 && Ammo1.Amount < Ammo1.MaxAmount && Ammo2.Amount > 0;
	}

	// Overlay offset that puts canvas point (x, y) of a canvas-aligned overlay on canvas point (tx, ty).
	static Vector2 CanvasMove(double x, double y, double tx, double ty)
	{
		return ((tx - x) * SX, (ty - y) * SY);
	}

	action void A_OpenBreech()
	{
		A_WeaponOffset(0, 32 - invoker.LIFT);
		A_StartSound("surv/janereload", CHAN_WEAPON);
		invoker.spent = invoker.Ammo1 ? invoker.Ammo1.MaxAmount - invoker.Ammo1.Amount : invoker.BARRELS;
	}

	// The spent shells fly out of the chambers, up and back over the shoulder.
	action void A_EjectShells()
	{
		Vector2 way = (invoker.EJECT_X, invoker.EJECT_Y);
		for (int i = 0; i < min(invoker.spent, 2); i++)
		{
			A_Overlay(invoker.SHELL_LAYER + i, "Shell");
			invoker.shellPos[i] = i == 0 ? (0, 0) : (invoker.LOWER_X - invoker.MOUTH_X, invoker.LOWER_Y - invoker.MOUTH_Y);
			invoker.shellVel[i] = way * (invoker.SHELL_SPEED - i * 0.8) + (frandom(-0.4, 0.4), -invoker.SHELL_UP + i * 0.6);
		}
		invoker.shellAge = 1;
	}

	action void A_HandIn()
	{
		A_Overlay(invoker.HAND_LAYER, "Hand");
		invoker.handPhase = 1;
		invoker.handTic = 0;
		A_OverlayOffset(invoker.HAND_LAYER, invoker.HAND_FROM_X * invoker.SX, invoker.HAND_FROM_Y * invoker.SY);
	}

	// The hand's shells are in: the empty hand pushes them home. The chambers fill from the Shells carried.
	action void A_ShellsIn()
	{
		let ch = invoker.Ammo1, res = invoker.Ammo2;
		if (ch && res)
		{
			int take = min(ch.MaxAmount - ch.Amount, res.Amount);
			res.Amount -= take;
			ch.Amount += take;
		}
		let psp = player.FindPSprite(invoker.HAND_LAYER);
		if (psp) psp.Frame = 1;
		invoker.handPhase = 2;
		A_OverlayOffset(invoker.HAND_LAYER, 0, 0);
	}

	action void A_HandOut()
	{
		invoker.handPhase = 3;
		invoker.handTic = 0;
	}

	action void A_SnapShut()
	{
		A_WeaponOffset(0, 32 - invoker.LIFT * 0.92);		// the flick that snaps it shut
		A_ClearOverlays(invoker.HAND_LAYER, invoker.HAND_LAYER);
		invoker.handPhase = 0;
	}

	// 0..1 over n tics, slowing at the end.
	static double Ease(int k, int n)
	{
		double f = clamp(double(k) / n, 0., 1.);
		return f * (2 - f);
	}

	// The other hand coming in / going out, and the spent shells flying.
	override void DoEffect()
	{
		Super.DoEffect();
		let p = Owner ? Owner.player : null;
		if (!p) return;
		bool mine = p.ReadyWeapon == self;
		let hand = p.FindPSprite(HAND_LAYER);
		if (hand && (!mine || handPhase == 0))
		{
			hand.Destroy();
			handPhase = 0;
		}
		else if (hand)
		{
			Vector2 from = (HAND_FROM_X * SX, HAND_FROM_Y * SY);
			handTic++;
			if (handPhase == 1)
			{
				Vector2 at = from * (1 - Ease(handTic, HAND_IN));
				hand.x = at.x;
				hand.y = at.y;
			}
			else if (handPhase == 3)
			{
				double f = clamp(double(handTic) / HAND_OUT, 0., 1.);
				hand.x = from.x * f * f;
				hand.y = from.y * f * f;
			}
		}
		if (shellAge <= 0) return;
		if (!mine || ++shellAge > SHELL_LIFE)
		{
			shellAge = 0;
			for (int i = 0; i < 2; i++)
			{
				let psp = p.FindPSprite(SHELL_LAYER + i);
				if (psp) psp.Destroy();
			}
			return;
		}
		for (int i = 0; i < 2; i++)
		{
			let psp = p.FindPSprite(SHELL_LAYER + i);
			if (!psp) continue;
			shellVel[i].y += SHELL_FALL;
			shellPos[i] += shellVel[i];
			psp.x = shellPos[i].x * SX;
			psp.y = shellPos[i].y * SY;
			psp.Frame = (shellAge / 2 + i * 2) % 4;		// tumbling
		}
	}

	action void A_MuzzleLight(bool on)
	{
		if (!on)
		{
			A_RemoveLight('SurvMuzzle');
			return;
		}
		double h = player ? player.viewheight - 10 : 40;
		A_AttachLight('SurvMuzzle', DynamicLight.PointLight, Color(255, 180, 100), 192, 0,
			DynamicLight.LF_DONTLIGHTSELF | DynamicLight.LF_ATTENUATE, (24, 0, h));
	}

	action void A_FireSurvShotgun()
	{
		let weap = player ? player.ReadyWeapon : null;
		if (!weap || invoker != weap) return;
		if (!weap.DepleteAmmo(weap.bAltFire, true)) return;
		player.SetPsprite(PSP_FLASH, weap.FindState('Flash'), true);
		player.mo.PlayAttacking2();
		A_StartSound("surv/janeshot", CHAN_WEAPON);
		A_WeaponOffset(0, 32);
		double pitch = BulletSlope();
		for (int i = 0; i < invoker.PELLETS; i++)
		{
			int damage = 5 * random[SurvShotgun](1, 3);
			double ang = angle + Random2[SurvShotgun]() * (invoker.SPREAD / 256);
			LineAttack(ang, PLAYERMISSILERANGE, pitch + Random2[SurvShotgun]() * (invoker.SPREAD_UP / 256), damage, 'Hitscan', "BulletPuff");
		}
	}
}

// The shotgun's two barrels: the shells loaded (SurvShotgun's ammo 1). No icon: never in the grids, takes no block.
class SurvShotgunChamber : Ammo
{
	Default
	{
		Tag "Barrels";
		Inventory.Amount 1;
		Inventory.MaxAmount 2;			// SurvShotgun.BARRELS
		Inventory.InterHubAmount 2;
		Ammo.BackpackAmount 0;
		Ammo.BackpackMaxAmount 2;
		+INVENTORY.UNDROPPABLE
		+INVENTORY.UNTOSSABLE
	}
}
