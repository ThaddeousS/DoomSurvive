// Melee weapons: the shared base (swing, hit, damage, reach).

// SurvMeleeWeapon: the base for melee weapons (SurvWeapon + a swing). The wrench and the nail
// board are held in the floating glove. Its subclass gives the three poses (Ready / Chop / ChopEnd use its sprite: frames A ready,
// B mid-chop, C strike, all on the same 160x224 canvas with the glove in the same place),
// its damage and reach (properties), the hit sounds and, if it doesn't chop like the wrench,
// its own swing (SwingKeys / SwingKey / SwingSoundTic / HitTic).
class SurvMeleeWeapon : SurvWeapon
{
	int damage;		// every hit does exactly this, no random roll
	double reach;		// how far it hits, in map units
	property Damage: damage;
	property Reach: reach;

	// Swing timeline (the default: the wrench's overhead chop): per key the tic it's
	// reached, the frame (0 A ready, 1 B mid, 2 C strike), offset x / y (WEAPONTOP 32 =
	// rest), rotation (degrees, + = counter-clockwise) and scale. Linear in between; a
	// frame holds until the next key. The last key ends the swing (back at rest).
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

	virtual int SwingKeys() { return CHOP_TIC.Size(); }
	virtual void SwingKey(int k, out int tic, out int frame, out double x, out double y, out double rot, out double sc)
	{
		tic = CHOP_TIC[k]; frame = CHOP_FRAME[k]; x = CHOP_X[k]; y = CHOP_Y[k]; rot = CHOP_ROT[k]; sc = CHOP_SCALE[k];
	}
	virtual int SwingSoundTic() { return SWING_TIC; }
	virtual int HitTic() { return HIT_TIC; }

	int chopTic;

	Default
	{
		+WEAPON.MELEEWEAPON
		+WEAPON.NOALERT			// swinging doesn't wake the whole map
		+WEAPON.AMMO_OPTIONAL
		Weapon.AmmoUse 0;
		Weapon.WeaponScaleX 0.8;		// drawn like the pistol (same gloved hand, same size)
		Weapon.WeaponScaleY 0.96;
		Weapon.SlotNumber 1;
		SurvMeleeWeapon.Damage 12;		// the wrench's: the defaults for a melee weapon
		SurvMeleeWeapon.Reach 80;		// a bit longer than a fist (64)
	}

	virtual Sound HitSound() { return "surv/wrenchhit"; }	// a creature (or anything not a wall)
	virtual Sound WallSound() { return "surv/wrenchmetal"; }	// a wall, floor or ceiling

	action void A_StartChop()
	{
		invoker.chopTic = 0;
		let psp = player.FindPSprite(PSP_WEAPON);
		if (psp) psp.bPivotPercent = true;
	}

	// Plays the swing keys. The default (the wrench's) is an axe-style chop: the floating
	// hand lifts the tool and takes it back over the shoulder, out of view behind the
	// player, then brings it over the top, big and close, and chops down to the crosshair
	// (C, the hit). It drops away and the ready hand comes back up from below.
	action void A_ChopTick()
	{
		let psp = player.FindPSprite(PSP_WEAPON);
		if (!psp) return;
		int t = invoker.chopTic++;
		int last = invoker.SwingKeys() - 1;
		if (t == invoker.SwingSoundTic()) A_StartSound("surv/swing", CHAN_WEAPON);
		if (t == invoker.HitTic()) A_ChopHit();
		int t0, t1, fr, fr1;
		double x0, y0, r0, s0, x1, y1, r1, s1;
		invoker.SwingKey(last, t1, fr1, x1, y1, r1, s1);
		if (t >= t1)
		{
			psp.x = 0; psp.y = WEAPONTOP; psp.rotation = 0; psp.scale = (1, 1);
			player.SetPSprite(PSP_WEAPON, invoker.FindState("ChopEnd"));
			return;
		}
		int k = 0;
		while (true)		// k = the key this tic follows
		{
			invoker.SwingKey(k + 1, t1, fr1, x1, y1, r1, s1);
			if (t1 > t) break;
			k++;
		}
		invoker.SwingKey(k, t0, fr, x0, y0, r0, s0);
		double f = double(t - t0) / (t1 - t0);
		psp.Frame = fr;
		psp.pivot = (invoker.PIVOT_X[fr], invoker.PIVOT_Y[fr]);
		psp.x = x0 + (x1 - x0) * f;
		psp.y = y0 + (y1 - y0) * f;
		psp.rotation = r0 + (r1 - r0) * f;
		double sc = s0 + (s1 - s0) * f;
		psp.scale = (sc, sc);
	}

	// The hit, done like A_CustomPunch (aim, then a melee line attack) but by hand, so we
	// know what it struck: LineAttack names its victim, and a trace from the same spot that
	// takes every actor finds what isn't shootable (a container that can't be broken).
	action void A_ChopHit()
	{
		double reach = invoker.reach;
		FTranslatedLineTarget aim;
		double ap = AimLineAttack(angle, reach, aim, 0., ALF_CHECK3D);
		double zofs = height * 0.5 - floorclip + player.mo.AttackZOffset * player.crouchFactor;	// the attack's height

		FLineTraceData tr;
		LineTrace(angle, reach, ap, TRF_ALLACTORS | TRF_THRUHITSCAN, zofs, data: tr);
		bool hitWall = tr.HitType == TRACE_HitWall || tr.HitType == TRACE_HitFloor || tr.HitType == TRACE_HitCeiling;
		bool hitContainer = tr.HitType == TRACE_HitActor && tr.HitActor is "SurvContainer";

		FTranslatedLineTarget victim;
		LineAttack(angle, reach, ap, invoker.damage, 'Melee', "BulletPuff", LAF_ISMELEEATTACK, victim);

		// a container (breakable or not) knocks hollow, a creature thuds, a wall clangs / clacks
		if (hitContainer || (victim.linetarget && victim.linetarget is "SurvContainer"))
			A_StartSound("surv/knock", CHAN_WEAPON, CHANF_OVERLAP);
		else if (victim.linetarget) A_StartSound(invoker.HitSound(), CHAN_WEAPON, CHANF_OVERLAP);
		else if (hitWall) A_StartSound(invoker.WallSound(), CHAN_WEAPON, CHANF_OVERLAP, 0.8);

		// wear: anything it damaged (creatures, breakable props / containers) or any container
		if ((victim.linetarget || hitContainer) && invoker.Wear())
			player.SetPSprite(PSP_WEAPON, invoker.FindState("Broken"));
	}
}
