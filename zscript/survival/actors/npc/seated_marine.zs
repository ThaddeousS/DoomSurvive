// A survivor of the player's unit, slumped on the floor in front of LOBBY's front desk.
// One image that always faces the camera (tools/import/import_seated_marine.py). Until he has talked
// to the player he raises his pistol (SVMY A-D) when they come near, and lowers it once
// they've talked (the talk screen pauses the game, so it stays up through the first talk)
// or gone away again. He only ever fires in the cutscene of LOBBY's first night
// (marinescene.zs: RaiseGun, Shoot); after the last shot the pistol bursts in his hand
// (BreakGun: SVMY F-G, a SurvGunBurst, the empty hand lowered H-J) and from then on he has
// none (gunBroken: SVMY K, dead L); the scene leaves its wreck beside him (SurvBrokenPistol).
class SurvSeatedMarine : SurvNPC
{
	const RAISE_RANGE = 288;
	const LOWER_RANGE = 448;

	bool aiming;
	bool gunBroken;			// his pistol burst in the cutscene: no gun in his hand any more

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
	Dying:					// the gun hand falls, the head sinks on his chest
		SVMY C 3;
		SVMY B 3;
		SVMY A 12;
		SVMY E -1;
		Stop;
	Burst:					// the pistol bursts in his aimed hand; he looks at the empty hand, lowers it
		SVMY F 3;
		SVMY G 3;
		SVMY H 22;
		SVMY I 6;
		SVMY J 6;
	Bare:
		SVMY K -1;
		Stop;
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
		if (gunBroken) SetStateLabel("DyingBare");
		else SetStateLabel("Dying");
	}

	override void Tick()
	{
		Super.Tick();
		if (dead || dying || gunBroken || isFrozen() || SurvMarineScene.Playing() || level.maptime % CHECK_TICS != 0) return;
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

	// One shot (his gun is up): the bang and a yellow flash at the muzzle. Hurts nothing itself.
	void Shoot()
	{
		A_StartSound("surv/pistol", CHAN_WEAPON, CHANF_OVERLAP);
		Spawn("SurvMarineFlash", pos + (AngleToVector(angle, 2), 0));	// just in front of him
	}

	// After the last shot: the pistol bursts in his hand (sparks, a crack), and he has none from then on.
	void BreakGun()
	{
		if (gunBroken) return;
		gunBroken = true;
		aiming = false;
		A_StartSound("surv/toolbreak", CHAN_WEAPON, CHANF_OVERLAP);
		Spawn("SurvGunBurst", pos + (AngleToVector(angle, 3), 0));
		SetStateLabel("Burst");
	}

	// Where his broken pistol lies once the cutscene is over: on the floor by his gun hand
	// (his right, the viewer's left), a little in front of him.
	Vector2 GunSpot() const
	{
		return pos.xy + AngleToVector(angle - 90, GUN_SIDE) + AngleToVector(angle, GUN_FRONT);
	}
	const GUN_SIDE = 26.0;
	const GUN_FRONT = 12.0;
}

// The seated marine's pistol bursting in his hand: sparks drawn like his muzzle flash (an image his size,
// its grab point on the pistol: tools/import/import_seated_marine.py SVMZ) and an orange light.
class SurvGunBurst : SurvMarineFlash
{
	States
	{
	Spawn:
		SVMZ A 2 Bright NoDelay A_AttachLight('SurvGunBurst', DynamicLight.PointLight, Color(255, 150, 40), 160, 160, DynamicLight.LF_ATTENUATE, (24, 0, 30));
		SVMZ B 3 Bright;
		SVMZ C 3 Bright A_RemoveLight('SurvGunBurst');
		Stop;
	}
}

// The seated marine's pistol, burst in his hand in LOBBY's cutscene (marinescene.zs puts it by him once the
// night is over). Lying on the floor, not solid, not breakable; looking at it and using it teaches the
// recipe for the scrap-built pistol (SurvPistol): working out how his was put together.
class SurvBrokenPistol : SurvDeadFixture
{
	Default
	{
		Tag "Broken Pistol";
		Radius 8;
		Height 8;
		-SOLID
		SurvDeadFixture.Prompt "Examine Broken Pistol";
	}
	States
	{
	Spawn:
		SVBZ A -1;
		Stop;
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p) return false;
		let data = SurvData.Get();
		bool learned = false;
		for (int i = 0; data && i < data.recipes.Size(); i++)
		{
			let r = data.recipes[i];
			if (r.key != 'SurvPistol' || p.KnowsRecipe(r)) continue;
			p.LearnRecipe(r);
			if (!learned) Inventory.PrintPickupMessage(p.CheckLocalView(), "Learned recipe: " .. r.OutputName());
			learned = true;
		}
		if (!learned) p.Notify("Burst apart. Beyond repair, but you know how one is put together.");
		return true;
	}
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
