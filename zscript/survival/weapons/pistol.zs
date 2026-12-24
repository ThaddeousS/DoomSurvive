// The pistol (SurvWeapon) and the rounds in its magazine.

// The pistol: the seated marine's broken semi-automatic put back together by hand (wooden grip and
// parts, wire). Our own weapon (editor number 20095), not the engine's Pistol (nothing replaces
// that; monsters never drop weapons, see monsters.zs). It fires from a MAG_SIZE-round magazine (SurvPistolChamber,
// ammo 1) that the reload key (+reload, R) refills from your Bullets (Clip, ammo 2). Empty, the trigger dry-clicks.
// R also cuts the shot's kick (or the dry click) short, once the shot is off: A_CheckReload.
// Sprites (tools/make/make_pistol.py, rendered from its mesh, held in a right hand in a black glove redrawn in ComfyUI): SVPS A-B
// held / firing, SVPG pickup, and for the reload SVPR A-H (A-E turning it on its side, F on its side, G the magazine out, H the
// slide pulled back), SVPM the magazine dropping out (overlay MAG_LAYER), SVPH the other (left) hand (overlay HAND_LAYER): A its
// fist round a fresh magazine, B gripping over the top of the slide (both ComfyUI pictures, cut out); C that magazine alone (overlay
// HELD_LAYER, moved with the hand). The hand pushes it into the grip's bottom, takes the slide from above, pulls it back (SVPR H) and lets it snap forward
// (F): cocked; then it drops away. The hand is drawn in front of the pistol, the magazines behind it, so they go into / come
// out of its grip. Every sprite of it is on one 128x128 canvas with the same offsets, so MAG_*, GRASP_*, PINCH_*, RACK_* and
// PULL_* are canvas pixels (make_pistol.py prints them).
class SurvPistol : SurvWeapon
{
	const MAG_SIZE = 15;
	const HAND_LAYER = 2;			// the other hand: in front of the weapon
	const HELD_LAYER = -2;			// the magazine in it: behind, so it goes into the grip
	const MAG_LAYER = -3;
	// canvas -> overlay offset units (the weapon is drawn at WeaponScaleX / Y)
	const SX = 0.8;
	const SY = 0.96;
	const MAG_X = 43.9;				// the magazine's base, seated in the grip (side pose, SVPR F)
	const MAG_Y = 111.1;
	const MAG_UP_X = 2.89;			// canvas pixels per unit up the grip
	const MAG_UP_Y = -10.32;
	const GRASP_X = 80;				// the magazine's base in the other hand's fist (SVPH A)
	const GRASP_Y = 96;
	const INSERT_FROM = 5.5;		// the new magazine starts this far (units) below its seat
	const SEAT_GAP = 2.0;			// the hand stops this far below the seat: the fist's top (palm) flush under the grip's base
	const PINCH_X = 60;				// the grip of the cocking hand (SVPH B: palm on the slide, fingers over it)
	const PINCH_Y = 64;
	const RACK_X = 47.1;			// the slide point it grips (side pose)
	const RACK_Y = 47.5;
	const PULL_X = -14.32;			// the slide's pull back (canvas pixels): SVPR H's slide
	const PULL_Y = 2.26;
	// reload timeline (tics)
	const DROP_WAIT = 5;			// the old magazine falls
	const HAND_IN = 8;				// the hand brings the new one under the grip
	const PUSH = 5;					// ... and pushes it in
	const SETTLE = 4;				// stays at the grip's bottom a moment
	const TO_SLIDE = 7;				// lets go (SVPH B) and goes up over the slide
	const PULL = 5;					// pulls the slide back
	const HOLD_BACK = 3;			// holds it there
	const RELEASE = 4;				// lets go: the slide snaps forward
	const HAND_OUT = 7;				// drops away
	const MAG_LIFE = 30;			// tics the dropped magazine is drawn
	const LIFT = 44;				// the reload raises the pistol this far (screen units): the grip's bottom clears the hotbar

	int reloadTic;
	bool reloadWanted;				// R pressed since the trigger was pulled
	Vector2 handFrom;
	// the dropped magazine (overlay MAG_LAYER)
	Vector2 magPos, magVel;
	int magAge;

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
		Weapon.AmmoGive1 15;			// found loaded
		Weapon.AmmoType2 "Clip";		// the reserve: reloads take from it
		Weapon.AmmoUse2 0;
		Weapon.AmmoGive2 0;
		+WEAPON.AMMO_OPTIONAL			// stays in hand when empty: the trigger just clicks (DryFire)
		Inventory.PickupMessage "You picked up a hand-made pistol.";
		Obituary "%o was shot by %k's hand-made pistol.";
	}

	// Room in the magazine and a round to put in it.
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
		SVPS A 0 { invoker.reloadWanted = false; }
		SVPS AA 1 A_CheckReload(false);			// R this early waits for the shot
		SVPS B 1 Bright
		{
			A_FireSurvPistol();
			A_CheckReload(false);
		}
		SVPS BB 1 Bright A_CheckReload;			// from here on R cuts the rest short
		SVPS A 0 A_WeaponOffset(0, 40);			// settling back down from the kick
		SVPS AAA 1 A_CheckReload;
		SVPS A 0 A_WeaponOffset(0, 34);
		SVPS AAA 1 A_CheckReload;
		SVPS A 0 A_WeaponOffset(0, 32);
		SVPS AAA 1 A_CheckReload;
		SVPS A 1 A_ReFire;
		SVPS A 1 A_CheckReload;
		Goto Ready;
	DryFire:
		SVPS A 0 { invoker.reloadWanted = false; }
		SVPS A 0 A_StartSound("surv/pistoldry", CHAN_WEAPON);
		SVPS AA 1 A_CheckReload;
		SVPS A 0 A_WeaponOffset(0, 34);			// the hammer snapping down nudges it
		SVPS AA 1 A_CheckReload;
		SVPS A 0 A_WeaponOffset(0, 32);
		SVPS AAAAAAAAAAAAA 1 A_CheckReload;		// holding the trigger clicks about twice a second
		Goto Ready;
	// Turn it on its side, the magazine drops out of the grip, the other hand pushes a full one
	// into the grip's bottom and the slide snaps forward (all timed by A_ReloadTick), then it turns back up.
	Reload:
		SVPS A 0 A_JumpIf(!invoker.CanReload(), "Ready");
		SVPR B 2 A_WeaponOffset(0, 32 - invoker.LIFT * 0.25);	// raised as it turns, so the hand under the grip is in view
		SVPR C 2 A_WeaponOffset(0, 32 - invoker.LIFT * 0.55);
		SVPR D 2 A_WeaponOffset(0, 32 - invoker.LIFT * 0.85);
		SVPR E 2 A_WeaponOffset(0, 32 - invoker.LIFT);
		SVPR F 3;
		SVPR G 0 A_DropMag;
		SVPR G 0 A_StartLoading;
	ReloadLoad:
		SVPR G 1 A_ReloadTick;
		Loop;
	ReloadClose:
		SVPR E 2 A_WeaponOffset(0, 32 - invoker.LIFT * 0.85);
		SVPR D 2 A_WeaponOffset(0, 32 - invoker.LIFT * 0.55);
		SVPR C 2 A_WeaponOffset(0, 32 - invoker.LIFT * 0.25);
		SVPR B 2 A_WeaponOffset(0, 32);
		Goto Ready;
	Flash:
		TNT1 A 3 A_MuzzleLight(true);		// a dynamic light at the muzzle (not A_Light1: that lights the whole level)
		TNT1 A 0 A_MuzzleLight(false);
		Goto LightDone;
	Hand:
		SVPH A -1;
		Stop;
	Held:
		SVPH C -1;					// the new magazine in the hand, until it is in
		Stop;
	Magazine:
		SVPM A -1;					// B once it tumbles: DoEffect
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

	// The magazine's seat, d units further down the grip.
	static Vector2 MagSeat(double d)
	{
		return (MAG_X - MAG_UP_X * d, MAG_Y - MAG_UP_Y * d);
	}

	// Every tic of the shot and the dry click: notes R being pressed, and with `cancel` cuts the animation short
	// and starts the reload (nothing to reload: it plays on).
	action state A_CheckReload(bool cancel = true)
	{
		if (!player) return null;
		if (player.cmd.buttons & BT_RELOAD) invoker.reloadWanted = true;
		if (!cancel || !invoker.reloadWanted || !invoker.CanReload()) return null;
		invoker.reloadWanted = false;
		player.refire = 0;
		return ResolveState("Reload");
	}

	action void A_SetGunFrame(int frame)
	{
		let psp = player.FindPSprite(PSP_WEAPON);
		if (psp) psp.Frame = frame;
	}

	// The magazine drops out of the grip and falls away.
	action void A_DropMag()
	{
		A_StartSound("surv/magout", CHAN_WEAPON, CHANF_OVERLAP);	// doesn't cut off the shot it may follow
		A_Overlay(invoker.MAG_LAYER, "Magazine");
		invoker.magPos = (0, 0);
		Vector2 down = (-invoker.MAG_UP_X, -invoker.MAG_UP_Y);
		invoker.magVel = down.Unit() * 3;
		invoker.magAge = 1;
		A_OverlayOffset(invoker.MAG_LAYER, 0, 0);
	}

	action void A_StartLoading()
	{
		invoker.reloadTic = 0;
		invoker.handFrom = (-45, 160);			// below the screen, down its forearm
		A_Overlay(invoker.HAND_LAYER, "Hand");
		A_OverlayOffset(invoker.HAND_LAYER, invoker.handFrom.x, invoker.handFrom.y);
		A_Overlay(invoker.HELD_LAYER, "Held");
		A_OverlayOffset(invoker.HELD_LAYER, invoker.handFrom.x, invoker.handFrom.y);
	}

	// One tic of the reload, after the old magazine dropped: the other hand brings the new one under the
	// grip and pushes it in, then pinches the slide's rear, pulls it back and lets it snap forward (cocking it),
	// then drops away.
	action void A_ReloadTick()
	{
		int t = invoker.reloadTic++;
		Vector2 low = MagSeat(invoker.INSERT_FROM);
		Vector2 under = CanvasMove(invoker.GRASP_X, invoker.GRASP_Y, low.x, low.y);
		Vector2 base = MagSeat(invoker.SEAT_GAP);
		Vector2 seated = CanvasMove(invoker.GRASP_X, invoker.GRASP_Y, base.x, base.y);
		// SVPH B, the open hand, first round the magazine's seat, then on the slide
		Vector2 open = CanvasMove(invoker.PINCH_X, invoker.PINCH_Y, base.x, base.y);
		Vector2 rack = CanvasMove(invoker.PINCH_X, invoker.PINCH_Y, invoker.RACK_X, invoker.RACK_Y);
		Vector2 pulled = CanvasMove(invoker.PINCH_X, invoker.PINCH_Y, invoker.RACK_X + invoker.PULL_X, invoker.RACK_Y + invoker.PULL_Y);
		Vector2 at;
		int t1 = invoker.DROP_WAIT, t2 = t1 + invoker.HAND_IN, t3 = t2 + invoker.PUSH;
		int t4 = t3 + invoker.SETTLE, t5 = t4 + invoker.TO_SLIDE, t6 = t5 + invoker.PULL;
		int t7 = t6 + invoker.HOLD_BACK, t8 = t7 + invoker.RELEASE, t9 = t8 + invoker.HAND_OUT;
		int gunFrame = -1;							// 5 = F (magazine in, slide forward), 7 = H (slide back)
		if (t < t1) at = invoker.handFrom;
		else if (t < t2) at = invoker.handFrom + (under - invoker.handFrom) * Ease(t - t1 + 1, invoker.HAND_IN);
		else if (t < t3)
		{
			at = under + (seated - under) * Ease(t - t2 + 1, invoker.PUSH);
			if (t == t3 - 1)						// in: a full magazine
			{
				A_StartSound("surv/magin", CHAN_WEAPON, CHANF_OVERLAP);
				int take = min(invoker.Ammo1.MaxAmount - invoker.Ammo1.Amount, invoker.Ammo2.Amount);
				invoker.Ammo2.Amount -= take;
				invoker.Ammo1.Amount += take;
				A_ClearOverlays(invoker.HELD_LAYER, invoker.HELD_LAYER);
			}
		}
		else if (t < t4) at = seated;
		else if (t < t5)
		{
			if (t == t4) A_SetHandFrame(1);			// lets go of the magazine and reaches over the slide
			at = open + (rack - open) * Ease(t - t4 + 1, invoker.TO_SLIDE);
		}
		else if (t < t6)
		{
			double f = double(t - t5 + 1) / invoker.PULL;
			at = rack + (pulled - rack) * f;
			if (f >= 0.5) gunFrame = 7;
		}
		else if (t < t7)
		{
			at = pulled;
			gunFrame = 7;
		}
		else if (t < t8)
		{
			if (t == t7) A_StartSound("surv/rack", CHAN_WEAPON, CHANF_OVERLAP);
			at = pulled;						// the slide snaps forward out of the fingers
		}
		else if (t < t9)
		{
			double f = double(t - t8 + 1) / invoker.HAND_OUT;
			at = pulled + (invoker.handFrom - pulled) * (f * f);
		}
		else
		{
			A_ClearOverlays(invoker.HAND_LAYER, invoker.HAND_LAYER);
			A_ClearOverlays(invoker.HELD_LAYER, invoker.HELD_LAYER);
			player.SetPSprite(PSP_WEAPON, invoker.FindState("ReloadClose"));
			return;
		}
		// the gun: magazine out (G) until it is in, then F, H while the slide is pulled back
		if (t >= t3 - 1) A_SetGunFrame(gunFrame >= 0 ? gunFrame : 5);
		A_OverlayOffset(invoker.HAND_LAYER, at.x, at.y);
		if (t < t3 - 1) A_OverlayOffset(invoker.HELD_LAYER, at.x, at.y);
	}

	action void A_SetHandFrame(int frame)
	{
		let psp = player.FindPSprite(invoker.HAND_LAYER);
		if (psp) psp.Frame = frame;
	}

	// 0..1 over n tics, slowing at the end.
	static double Ease(int k, int n)
	{
		double f = clamp(double(k) / n, 0., 1.);
		return f * (2 - f);
	}

	// The dropped magazine: out of the grip, falling, tumbling, gone off the bottom of the screen.
	override void DoEffect()
	{
		Super.DoEffect();
		let p = Owner ? Owner.player : null;
		if (!p || magAge <= 0) return;
		let psp = p.FindPSprite(MAG_LAYER);
		if (!psp || p.ReadyWeapon != self || ++magAge > MAG_LIFE)
		{
			magAge = 0;
			if (psp) psp.Destroy();
			return;
		}
		magVel.y += 0.9;
		magPos += magVel;
		psp.x = magPos.x * SX;
		psp.y = magPos.y * SY;
		psp.Frame = magAge > 5 ? 1 : 0;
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

// The rounds loaded in the pistol's magazine. Not an inventory item: no icon, so it
// never shows in the grids or takes a block; the HUD shows it next to the Bullets.
class SurvPistolChamber : Ammo
{
	Default
	{
		Tag "Chamber";
		Inventory.Amount 1;
		Inventory.MaxAmount 15;			// SurvPistol.MAG_SIZE
		Inventory.InterHubAmount 15;
		Ammo.BackpackAmount 0;
		Ammo.BackpackMaxAmount 15;
		+INVENTORY.UNDROPPABLE
		+INVENTORY.UNTOSSABLE
	}
}
