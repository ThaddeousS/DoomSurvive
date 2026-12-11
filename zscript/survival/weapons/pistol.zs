// The pistol (SurvWeapon) and the rounds in its cylinder.

// The pistol: a crude revolver built from scrap (rusty pipe barrel, wire and tape).
// Our own weapon (editor number 20095), not the engine's Pistol (nothing replaces
// that; monsters never drop weapons, see monsters.zs). It fires from a 6-round cylinder (SurvPistolChamber, ammo 1)
// that the reload key (+reload, R) refills from your Bullets (Clip, ammo 2). Empty,
// the trigger dry-clicks.
// Sprites (tools/import_pistol.py): SVPS A-B held / firing, SVPG pickup, and for the
// reload SVPR A-V (A-G breaking open, H+k = open with k rounds loaded, O-V closing),
// SVPH the second hand (overlay HAND_LAYER, floating: no arm past the wrist's stub), SVPB a spent casing (overlays CASING_LAYER+).
// All are drawn on one 128x128 canvas, so CHAMBER_X / _Y and the hand's BULLET_TIP
// are canvas pixels (import_pistol.py prints the chamber centres).
class SurvPistol : SurvWeapon
{
	const CYLINDER = 6;
	const HAND_LAYER = 2;
	const CASING_LAYER = 10;			// .. + 5
	// canvas -> overlay offset units (the weapon is drawn at WeaponScaleX / Y)
	const SX = 0.8;
	const SY = 0.96;
	static const int CHAMBER_X[] = { 77, 77, 72, 66, 64, 71 };	// clockwise from the top
	static const int CHAMBER_Y[] = { 27, 34, 36, 32, 25, 23 };
	const CYL_X = 71;
	const CYL_Y = 29;
	const TIP_X = 70;				// the round's lower end in the hand sprite
	const TIP_Y = 40;
	// reload timeline (tics)
	const HAND_IN = 6;				// the hand comes up to the first chamber
	const ROUND_TICS = 5;				// per round: 3 moving over it, 2 pushing it in
	const HAND_OUT = 6;

	int reloadTic, toLoad, loaded;
	Vector2 handFrom;
	// spent casings flying out (overlay layers)
	Vector2 casePos[CYLINDER], caseVel[CYLINDER];
	int caseAge[CYLINDER];

	Default
	{
		Tag "Pistol";
		Inventory.Icon "SVPGA0";
		Weapon.SlotNumber 2;
		Weapon.SelectionOrder 1900;		// like the old pistol: picked after the bigger guns
		Weapon.WeaponScaleX 0.8;		// drawn at 80% (the engine's defaults are 1.0 / 1.2)
		Weapon.WeaponScaleY 0.96;
		Weapon.AmmoType1 "SurvPistolChamber";
		Weapon.AmmoUse1 1;
		Weapon.AmmoGive1 6;			// found loaded
		Weapon.AmmoType2 "Clip";		// the reserve: reloads take from it
		Weapon.AmmoUse2 0;
		Weapon.AmmoGive2 0;
		+WEAPON.AMMO_OPTIONAL			// stays in hand when empty: the trigger just clicks (DryFire)
		Inventory.PickupMessage "You picked up a hand-made pistol.";
		Obituary "%o was shot by %k's hand-made pistol.";
	}

	// Room in the cylinder and a round to put in it.
	clearscope bool CanReload() const
	{
		return Owner && Ammo1 && Ammo2 && Ammo1.Amount < Ammo1.MaxAmount && Ammo2.Amount > 0;
	}

	States
	{
	Ready:
		SVPS A 1 A_WeaponReady(WRF_ALLOWRELOAD);
		Loop;
	Deselect:
		SVPS A 1 A_Lower;
		Loop;
	Select:
		SVPS A 1 A_Raise;
		Loop;
	Fire:
		SVPS A 0 A_JumpIfNoAmmo("DryFire");
		SVPS A 2;
		SVPS B 3 Bright A_FireSurvPistol;
		SVPS A 3 A_WeaponOffset(0, 40);			// settling back down from the kick
		SVPS A 3 A_WeaponOffset(0, 34);
		SVPS A 3 A_WeaponOffset(0, 32);
		SVPS A 2 A_ReFire;
		Goto Ready;
	DryFire:
		SVPS A 2 A_StartSound("surv/pistoldry", CHAN_WEAPON);
		SVPS A 2 A_WeaponOffset(0, 34);			// the hammer snapping down nudges it
		SVPS A 3 A_WeaponOffset(0, 32);
		SVPS A 10;					// holding the trigger clicks about twice a second
		Goto Ready;
	// Lower the gun, turn it, break it open on the hinge; the spent casings fly out;
	// the second hand thumbs the rounds in (ReloadLoad, timed by A_ReloadTick); then
	// it snaps shut and comes back up.
	Reload:
		SVPS A 0 A_JumpIf(!invoker.CanReload(), "Ready");
		SVPR AB 2;
		SVPR C 2 A_StartSound("surv/cylopen", CHAN_WEAPON);
		SVPR DEFG 2;
		SVPR H 3 A_EjectCasings;
		SVPR H 4;
		SVPR H 0 A_StartLoading;
	ReloadLoad:
		SVPR H 1 A_ReloadTick;
		Loop;
	ReloadClose:
		SVPR O 2 A_StartSound("surv/cylclose", CHAN_WEAPON);
		SVPR PQRSTUV 2;
		Goto Ready;
	Flash:
		TNT1 A 3 A_MuzzleLight(true);		// a dynamic light at the muzzle (not A_Light1: that lights the whole level)
		TNT1 A 0 A_MuzzleLight(false);
		Goto LightDone;
	Hand:
		SVPH A -1;
		Stop;
	Casing:
		SVPB A -1;					// frame spun by DoEffect
		Stop;
	Spawn:
		SVPG A -1;
		Stop;
	}

	// Overlay offset that puts canvas point (x, y) of a canvas-aligned overlay sprite
	// on canvas point (tx, ty).
	static Vector2 CanvasMove(double x, double y, double tx, double ty)
	{
		return ((tx - x) * SX, (ty - y) * SY);
	}

	// The gun's frame: the open cylinder with as many rounds as are loaded.
	action void A_ShowLoaded()
	{
		let psp = player.FindPSprite(PSP_WEAPON);
		if (psp && invoker.Ammo1) psp.Frame = 7 + clamp(invoker.Ammo1.Amount, 0, invoker.CYLINDER);	// H + k
	}

	// The spent casings (empty chambers) pop out of the cylinder.
	action void A_EjectCasings()
	{
		A_ShowLoaded();
		int live = invoker.Ammo1 ? invoker.Ammo1.Amount : 0;
		for (int i = live; i < invoker.CYLINDER; i++)
		{
			int layer = invoker.CASING_LAYER + i;
			A_Overlay(layer, "Casing");
			invoker.casePos[i] = CanvasMove(invoker.CYL_X, invoker.CYL_Y, invoker.CHAMBER_X[i], invoker.CHAMBER_Y[i]);
			// out of the cylinder face (up toward the viewer), then falling
			invoker.caseVel[i] = ((invoker.CHAMBER_X[i] - invoker.CYL_X) * 0.5 + FRandom[SurvCase](-1.5, 1.5),
				FRandom[SurvCase](-6, -4));
			invoker.caseAge[i] = 1;
			A_OverlayOffset(layer, invoker.casePos[i].x, invoker.casePos[i].y);
		}
	}

	action void A_StartLoading()
	{
		invoker.reloadTic = 0;
		invoker.loaded = 0;
		int room = invoker.CYLINDER - invoker.Ammo1.Amount;
		invoker.toLoad = min(room, invoker.Ammo2.Amount);
		invoker.handFrom = (-50, 120);			// below the bottom-left of the screen
		A_Overlay(invoker.HAND_LAYER, "Hand");
		A_OverlayOffset(invoker.HAND_LAYER, invoker.handFrom.x, invoker.handFrom.y);
		A_ShowLoaded();
	}

	// Where the hand sits to put the round in chamber i (push = 0 above it, 1 in it).
	Vector2 HandAt(int i, double push)
	{
		return CanvasMove(TIP_X, TIP_Y, CHAMBER_X[i] + 2 * (1 - push), CHAMBER_Y[i] - 5 * (1 - push));
	}

	// One tic of loading: the hand comes in, each round is moved over its chamber and
	// pushed in, the hand leaves, then the gun closes.
	action void A_ReloadTick()
	{
		A_ShowLoaded();
		int t = invoker.reloadTic++;
		int first = invoker.Ammo1.Amount - invoker.loaded;	// chambers already full
		Vector2 at;
		if (t < invoker.HAND_IN)
		{
			double f = double(t + 1) / invoker.HAND_IN;
			at = invoker.handFrom + (invoker.HandAt(first, 0) - invoker.handFrom) * (f * (2 - f));
		}
		else
		{
			t -= invoker.HAND_IN;
			int r = t / invoker.ROUND_TICS;
			int k = t % invoker.ROUND_TICS;
			if (r < invoker.toLoad && invoker.CanReload())
			{
				int ch = first + r;
				Vector2 from = r > 0 ? invoker.HandAt(ch - 1, 0) : invoker.HandAt(ch, 0);
				if (k < 3) at = from + (invoker.HandAt(ch, 0) - from) * ((k + 1) / 3.0);
				else at = invoker.HandAt(ch, k == 3 ? 0.6 : 1);
				if (k == invoker.ROUND_TICS - 1)
				{
					invoker.Ammo2.Amount--;
					invoker.Ammo1.Amount++;
					invoker.loaded++;
					A_StartSound("surv/roundin", CHAN_WEAPON, CHANF_OVERLAP);
				}
			}
			else
			{
				// done (or out of bullets): the hand drops away, then close up
				if (invoker.loaded < invoker.toLoad) invoker.toLoad = invoker.loaded;	// ran out early
				int o = t - invoker.toLoad * invoker.ROUND_TICS;
				int last = max(first + invoker.loaded - 1, 0);
				double f = double(o + 1) / invoker.HAND_OUT;
				at = invoker.HandAt(last, 0) + (invoker.handFrom - invoker.HandAt(last, 0)) * (f * f);
				if (o + 1 >= invoker.HAND_OUT)
				{
					A_ClearOverlays(invoker.HAND_LAYER, invoker.HAND_LAYER);
					player.SetPSprite(PSP_WEAPON, invoker.FindState("ReloadClose"));
					return;
				}
			}
		}
		A_OverlayOffset(invoker.HAND_LAYER, at.x, at.y);
		A_ShowLoaded();
	}

	// Spent casings: fly, fall, spin, and go away once off the bottom of the screen.
	override void DoEffect()
	{
		Super.DoEffect();
		let p = Owner ? Owner.player : null;
		if (!p) return;
		for (int i = 0; i < CYLINDER; i++)
		{
			if (caseAge[i] <= 0) continue;
			let psp = p.FindPSprite(CASING_LAYER + i);
			if (!psp || p.ReadyWeapon != self || ++caseAge[i] > 40)
			{
				caseAge[i] = 0;
				if (psp) psp.Destroy();
				continue;
			}
			caseVel[i].y += 0.7;
			casePos[i] += caseVel[i];
			psp.x = casePos[i].x;
			psp.y = casePos[i].y;
			psp.Frame = (caseAge[i] / 2) % 4;
		}
	}

	// A_FirePistol with our own shot sound (the engine's plays weapons/pistol).
	// The shot's flash: a short warm light just in front of the shooter at gun height.
	action void A_MuzzleLight(bool on)
	{
		if (!on)
		{
			A_RemoveLight('SurvMuzzle');
			return;
		}
		double h = player ? player.viewheight - 10 : 40;
		A_AttachLight('SurvMuzzle', DynamicLight.PointLight, Color(255, 196, 120), 128, 0,
			DynamicLight.LF_DONTLIGHTSELF | DynamicLight.LF_ATTENUATE, (24, 0, h));
	}

	action void A_FireSurvPistol()
	{
		let weap = player ? player.ReadyWeapon : null;
		if (!weap || invoker != weap) return;
		if (!weap.DepleteAmmo(weap.bAltFire, true)) return;
		player.SetPsprite(PSP_FLASH, weap.FindState('Flash'), true);
		player.mo.PlayAttacking2();
		A_StartSound("surv/pistol", CHAN_WEAPON);
		GunShot(!player.refire, "BulletPuff", BulletSlope());
	}
}

// The rounds loaded in the pistol's cylinder. Not an inventory item: no icon, so it
// never shows in the grids or takes a block; the HUD shows it next to the Bullets.
class SurvPistolChamber : Ammo
{
	Default
	{
		Tag "Chamber";
		Inventory.Amount 1;
		Inventory.MaxAmount 6;			// SurvPistol.CYLINDER
		Inventory.InterHubAmount 6;
		Ammo.BackpackAmount 0;
		Ammo.BackpackMaxAmount 6;
		+INVENTORY.UNDROPPABLE
		+INVENTORY.UNTOSSABLE
	}
}
