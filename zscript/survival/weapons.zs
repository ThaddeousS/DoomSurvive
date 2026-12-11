// Survivor weapons and tools.

// Base for hand tools that double as weapons. Tools will get more uses later
// (repairing, dismantling, prying things open...): give them a virtual here and
// override it per tool, e.g. from AltFire or from the player's Use.
class SurvTool : Weapon
{
	Default
	{
		+WEAPON.MELEEWEAPON
		+WEAPON.NOALERT			// swinging a tool doesn't wake the whole map
		+WEAPON.AMMO_OPTIONAL
		Weapon.AmmoUse 0;
		Weapon.Kickback 100;
	}
}

// A two-handed-style chop tool held in the floating glove: the wrench and the nail board.
// Its subclass gives the three poses (Ready / Chop / ChopEnd use its sprite: frames A ready,
// B mid-chop, C strike, all on the same 160x224 canvas with the glove in the same place),
// its damage and reach (properties) and the hit sounds; the swing itself is the same for
// every one.
class SurvChopTool : SurvTool
{
	int damage;		// every hit does exactly this, no random roll
	double reach;		// how far it hits, in map units
	property Damage: damage;
	property Reach: reach;

	// Swing timeline: per key the tic it's reached, the frame (0 A ready, 1 B mid,
	// 2 C strike), offset x / y (WEAPONTOP 32 = rest), rotation (degrees, + = counter-
	// clockwise) and scale. Linear in between; a frame holds until the next key.
	static const int CHOP_TIC[] =     {  0,   4,    8,   10,   14,   15,   17,  19, 20, 23,  26,  27, 33 };
	static const int CHOP_FRAME[] =   {  0,   0,    0,    0,    0,    0,    0,   1,  2,  2,   2,   0,  0 };
	static const double CHOP_X[] =    {  0,   6,   14,   18,   18,   -6,   -4,   0,  0,  0,   0,   0,  0 };
	static const double CHOP_Y[] =    { 32,   0,  -80, -190, -190, -120,  -40,  20, 32, 36, 120, 130, 32 };
	static const double CHOP_ROT[] =  {  0, -10,  -20,  -25,  -25,   20,   10,   4,  0,  0,   0,   0,  0 };
	static const double CHOP_SCALE[] ={  1, 1.1, 1.35,  1.6,  1.6,  1.7, 1.35, 1.1,  1,  1,   1,   1,  1 };
	// each frame turns / scales about its glove (fraction of the 160x224 canvas)
	static const double PIVOT_X[] = { 0.54, 0.53, 0.53 };
	static const double PIVOT_Y[] = { 0.72, 0.50, 0.54 };
	const SWING_TIC = 15;		// whoosh
	const HIT_TIC = 20;

	int chopTic;

	Default
	{
		Weapon.WeaponScaleX 0.8;		// drawn like the pistol (same gloved hand, same size)
		Weapon.WeaponScaleY 0.96;
		Weapon.SlotNumber 1;
		SurvChopTool.Damage 12;		// the wrench's: the defaults for a melee weapon
		SurvChopTool.Reach 80;		// a bit longer than a fist (64)
	}

	virtual Sound HitSound() { return "surv/wrenchhit"; }	// a creature (or anything not a wall)
	virtual Sound WallSound() { return "surv/wrenchmetal"; }	// a wall, floor or ceiling

	action void A_StartChop()
	{
		invoker.chopTic = 0;
		let psp = player.FindPSprite(PSP_WEAPON);
		if (psp) psp.bPivotPercent = true;
	}

	// An axe-style chop (CHOP keys): the floating hand lifts the tool and takes it back
	// over the shoulder, out of view behind the player, then brings it over the top, big
	// and close, and chops down to the crosshair (C, the hit). It drops away and the
	// ready hand comes back up from below.
	action void A_ChopTick()
	{
		let psp = player.FindPSprite(PSP_WEAPON);
		if (!psp) return;
		int t = invoker.chopTic++;
		int last = invoker.CHOP_TIC.Size() - 1;
		if (t == invoker.SWING_TIC) A_StartSound("surv/swing", CHAN_WEAPON);
		if (t == invoker.HIT_TIC) A_ChopHit();
		if (t >= invoker.CHOP_TIC[last])
		{
			psp.x = 0; psp.y = WEAPONTOP; psp.rotation = 0; psp.scale = (1, 1);
			player.SetPSprite(PSP_WEAPON, invoker.FindState("ChopEnd"));
			return;
		}
		int k = 0;
		while (invoker.CHOP_TIC[k + 1] <= t) k++;
		double f = double(t - invoker.CHOP_TIC[k]) / (invoker.CHOP_TIC[k + 1] - invoker.CHOP_TIC[k]);
		int fr = invoker.CHOP_FRAME[k];
		psp.Frame = fr;
		psp.pivot = (invoker.PIVOT_X[fr], invoker.PIVOT_Y[fr]);
		psp.x = invoker.CHOP_X[k] + (invoker.CHOP_X[k + 1] - invoker.CHOP_X[k]) * f;
		psp.y = invoker.CHOP_Y[k] + (invoker.CHOP_Y[k + 1] - invoker.CHOP_Y[k]) * f;
		psp.rotation = invoker.CHOP_ROT[k] + (invoker.CHOP_ROT[k + 1] - invoker.CHOP_ROT[k]) * f;
		double sc = invoker.CHOP_SCALE[k] + (invoker.CHOP_SCALE[k + 1] - invoker.CHOP_SCALE[k]) * f;
		psp.scale = (sc, sc);
	}

	action void A_ChopHit()
	{
		int dmg = invoker.damage;
		// A_CustomPunch only knows creature hit / not; trace first so a wall or floor sounds.
		FLineTraceData tr;
		LineTrace(angle, invoker.reach, pitch, TRF_THRUHITSCAN, player.viewz - pos.z, data: tr);
		if (tr.HitType == TRACE_HitWall || tr.HitType == TRACE_HitFloor || tr.HitType == TRACE_HitCeiling)
			A_StartSound(invoker.WallSound(), CHAN_WEAPON, CHANF_OVERLAP, 0.8);
		// a crate or other breakable container knocks hollow instead of thudding
		Sound hit = (tr.HitType == TRACE_HitActor && tr.HitActor is "SurvContainer") ? Sound("surv/knock") : invoker.HitSound();
		A_CustomPunch(dmg, true, CPF_NOTURN, "BulletPuff", invoker.reach, 0, 0, null, hit, "");
	}
}

// The survivor's starting weapon: a heavy adjustable wrench. Melee only.
// Sprites (tools/import_wrench.py): SVWN A-C the poses, SVWP the pickup.
class SurvWrench : SurvChopTool
{
	Default
	{
		Tag "Wrench";
		Inventory.Icon "SVWPA0";
		Weapon.SelectionOrder 3600;	// picked over the fist, after every gun
		Inventory.PickupMessage "You picked up a wrench.";
		Obituary "%o was bludgeoned by %k's wrench.";
	}

	States
	{
	Ready:
		SVWN A 1 A_WeaponReady;
		Loop;
	Deselect:
		SVWN A 1 A_Lower;
		Loop;
	Select:
		SVWN A 1 A_Raise;
		Loop;
	Fire:
		SVWN A 0 A_StartChop;
	Chop:
		SVWN A 1 A_ChopTick;
		Loop;
	ChopEnd:
		SVWN A 1 A_ReFire;
		Goto Ready;
	Spawn:
		SVWP A -1;
		Stop;
	}
}

// A wooden plank with rusty nails hammered through its end: crafted (1 Scrap Metal + 1
// Wood Plank, learned by putting those on a crafting table, then made anywhere). Swings
// like the wrench; twice its damage and reach, sounds of wood.
// Sprites (tools/import_nailboard.py): SVNB A-C the poses, SVNP the pickup.
class SurvNailBoard : SurvChopTool
{
	Default
	{
		Tag "Nail Board";
		Inventory.Icon "SVNPA0";
		Weapon.SelectionOrder 3500;	// over the wrench
		Inventory.PickupMessage "You picked up a nail board.";
		Obituary "%o was torn open by %k's nail board.";
		SurvChopTool.Damage 24;		// double the wrench's
		SurvChopTool.Reach 160;		// double the wrench's
	}

	override Sound HitSound() { return "surv/nailboardhit"; }
	override Sound WallSound() { return "surv/nailboardwall"; }

	States
	{
	Ready:
		SVNB A 1 A_WeaponReady;
		Loop;
	Deselect:
		SVNB A 1 A_Lower;
		Loop;
	Select:
		SVNB A 1 A_Raise;
		Loop;
	Fire:
		SVNB A 0 A_StartChop;
	Chop:
		SVNB A 1 A_ChopTick;
		Loop;
	ChopEnd:
		SVNB A 1 A_ReFire;
		Goto Ready;
	Spawn:
		SVNP A -1;
		Stop;
	}
}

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
class SurvPistol : DoomWeapon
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
			DynamicLight.LF_DONTLIGHTSELF, (24, 0, h));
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
