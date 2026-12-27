// A survivor of the player's unit, slumped on the floor in front of LOBBY's front desk.
// One image that always faces the camera (tools/import/import_seated_marine.py). Until he has talked
// to the player he raises his pistol (SVMY A-D) when they come near, and lowers it once
// they've talked (the talk screen pauses the game, so it stays up through the first talk)
// or gone away again. He only ever fires in the cutscene of LOBBY's first night
// (marinescene.zs: RaiseGun, Shoot, LowerGun). When his conversation closes, however it ended, he gives
// the player his pistol and two clips (TalkOver -> GiveGun) and has none from then on (gunGiven: SVMY K, dead L).
class SurvSeatedMarine : SurvNPC
{
	const RAISE_RANGE = 288;
	const LOWER_RANGE = 448;

	bool aiming;
	bool gunGiven;			// the player has his pistol: no gun in his hand any more

	Default
	{
		Tag "Marine";
		SurvNPC.Dialogue "marine";
		SurvNPC.Hint "Hey, over here";
		Height 36;			// the top of his beret
		Scale 0.38;			// 112 pixels from boot to hand -> 42 map units: shoulders as wide as a dead marine's
	}
	States
	{
	Spawn:
		SVMY A -1;
		Stop;
	Raise:
		SVMY B 5;
		SVMY C 5;
		SVMY D -1;
		Stop;
	Lower:
		SVMY C 6;
		SVMY B 6;
		Goto Spawn;
	HandOver:				// the hand that held out the pistol, empty, sinks back to the floor
		SVMY I 6;
		SVMY J 6;
	Bare:
		SVMY K -1;
		Stop;
	Dying:					// the hand falls, the head sinks on his chest
		SVMY I 3;
		SVMY J 3;
	DyingBare:
		SVMY K 12;
		SVMY L -1;
		Stop;
	}

	// At the end of his conversation: he stays sitting there, dead.
	override void Perish()
	{
		aiming = false;
		A_StartSound("surv/marinedeath", CHAN_VOICE);
		if (CurState == FindState("Bare")) SetStateLabel("DyingBare");
		else SetStateLabel("Dying");
	}

	override void Tick()
	{
		Super.Tick();
		if (dead || dying || gunGiven || isFrozen() || SurvMarineScene.Playing() || level.maptime % CHECK_TICS != 0) return;
		bool want = timesTalked == 0 && SeesPlayer(aiming ? LOWER_RANGE : RAISE_RANGE);
		if (want == aiming) return;
		aiming = want;
		if (want) SetStateLabel("Raise");
		else SetStateLabel("Lower");
	}

	void RaiseGun()
	{
		if (aiming) return;
		aiming = true;
		SetStateLabel("Raise");
	}

	void LowerGun()
	{
		if (!aiming) return;
		aiming = false;
		SetStateLabel("Lower");
	}

	// One shot (his gun is up): the bang and a yellow flash at the muzzle. Hurts nothing itself.
	void Shoot()
	{
		A_StartSound("surv/pistol", CHAN_WEAPON, CHANF_OVERLAP);
		Spawn("SurvMarineFlash", pos + (AngleToVector(angle, 2), 0));	// just in front of him
	}

	override void TalkOver(SurvivorPlayer p)
	{
		Super.TalkOver(p);
		GiveGun(p);
	}

	// His pistol, loaded, and SPARE_ROUNDS go to the player: into the inventory, or what has no room there onto the floor by his hand.
	void GiveGun(SurvivorPlayer p)
	{
		if (gunGiven) return;
		gunGiven = true;
		aiming = false;
		if (!dead) SetStateLabel("HandOver");
		p.LearnWeapon("SurvPistol");
		int had = p.CountInv("SurvPistol");
		p.GiveInventory("SurvPistol", 1);
		if (p.CountInv("SurvPistol") > had)
		{
			p.learnedPending.Push(GetTag() .. " gave you his " .. GetDefaultByType("SurvPistol").GetTag() .. ".");
		}
		else Spawn("SurvPistol", HandSpot(GUN_FRONT));
		let spare = Inventory(Spawn("Clip", HandSpot(GUN_FRONT + 10)));
		spare.Amount = SPARE_ROUNDS;
		spare.bIgnoreSkill = true;		// exactly this many: the skill's AmmoFactor doesn't count
		String what = String.Format("%d x %s", SPARE_ROUNDS, spare.GetTag());
		if (spare.CallTryPickup(p)) p.learnedPending.Push(GetTag() .. " gave you " .. what .. ".");
	}

	// On the floor by his gun hand.
	Vector3 HandSpot(double front) const
	{
		Vector2 at = pos.xy + AngleToVector(angle - 90, GUN_SIDE) + AngleToVector(angle, front);
		return (at, level.PointInSector(at).floorplane.ZatPoint(at));
	}
	const SPARE_ROUNDS = SurvPistol.MAG_SIZE;	// the second clip; the first is in the pistol: 30 rounds in all
	const GUN_SIDE = 26.0;		// to his right (the viewer's left) ...
	const GUN_FRONT = 12.0;		// ... and a little in front of him
}

// The flash of the seated marine's pistol: an image the size of his own, its grab point set so
// that it sits on the raised gun's muzzle (tools/import/import_seated_marine.py), and a yellow light.
class SurvMarineFlash : SurvNPCFlash
{
	Default
	{
		+NOTIMEFREEZE		// the cutscene freezes the world while he fires
	}
	States
	{
	Spawn:
		SVMQ A 2 Bright NoDelay A_AttachLight('SurvMarineFlash', DynamicLight.PointLight, Color(255, 214, 70), 200, 200, DynamicLight.LF_ATTENUATE, (24, 0, 30));
		SVMQ B 2 Bright;
		Stop;
	}
}
