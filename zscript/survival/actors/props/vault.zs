// ATRIUM's vault doors (ednum 20220): a round steel door in a frame on a room's front wall (after references/science_door.jpg,
// its look only; a flat panel display in its middle). The thing stands on the wall's hall face, in the middle of the map's square
// opening (tools/build/build_atrium.py VAULT_W x VAULT_H, a person's door), facing the hall; its model SVVF is the frame, the leaf is
// SurvVaultLeaf (SVVD, its origin the hinge pin behind the wall: props_exact.py VAULT_HINGE), turned by it.
// Use opens it: the bolts go back (UNLOCK_TICS), the leaf swings into the room (SWING_SPEED); use again (or on the open leaf)
// swings it shut, unless someone stands in the doorway. Without power (SurvFacilityPower.MapPowered) it stays as it is and its
// display is dark. Collision: SurvTruckBlockers across the opening and the collar (shut), along the open leaf (open); they pass
// use and the look prompt on to it.
class SurvVaultDoor : SurvDeadFixture
{
	const HINGE_X = -51;		// props_exact VAULT_HINGE x VAULT_K: model x (right seen from the front = angle + 90) and z (forward)
	const HINGE_Z = -16;
	const HALF = 48;			// the opening's half width
	const UNLOCK_TICS = 35;		// the bolts going back, before it moves
	const SWING_SPEED = 0.9;	// degrees a tic (100 tics open)
	const SHUT_SOUND_AT = 24;	// degrees before it meets the frame: the shut sound's boom lands as it does
	const BLOCK_R = 12;
	const BLOCK_H = 108;
	const OUTER = 54;			// the blockers at +-OUTER stay: they cover the collar either side of the opening
	const LEAF_FROM = 8;		// the open leaf's blockers: from the pin into the room, and how far out of line with it
	const LEAF_TO = 98;
	const LEAF_SIDE = 22.5;
	const STEP = 18;			// between blockers
	const POWER_CHECK = 17;

	SurvVaultLeaf leaf;
	Array<Actor> shutBlockers, openBlockers;
	double swing, targetSwing;	// 0 shut, 90 open (into the room)
	int unlockLeft;
	bool powered, shutSounded;

	Default
	{
		Tag "Vault Door";
		Radius 8;
		RenderRadius 80;
		Height 108;
		-SOLID
		+NOGRAVITY
		SurvDeadFixture.Prompt "Open Vault Door";
	}
	States
	{
	Spawn:
		SVVF A -1;
		Stop;
	}

	Vector2 Dir(double a) const { return (cos(a), sin(a)); }

	// A point in the frame's model space (x right seen from the front, z toward the hall) in the world.
	Vector2 ModelPoint(double x, double z) const { return pos.xy + Dir(angle + 90) * x + Dir(angle) * z; }

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		powered = SurvFacilityPower.MapPowered();
		leaf = SurvVaultLeaf(Spawn("SurvVaultLeaf", (ModelPoint(HINGE_X, HINGE_Z), pos.z), ALLOW_REPLACE));
		if (leaf)
		{
			leaf.angle = angle;
			leaf.Show(powered, false);
		}
		for (double y = -OUTER; y <= OUTER + 0.5; y += STEP)
		{
			let b = Blocker(ModelPoint(y, 0));
			if (b && abs(y) < OUTER - 1) shutBlockers.Push(b);
		}
	}

	Actor Blocker(Vector2 at)
	{
		let b = SurvTruckBlocker(Spawn("SurvTruckBlocker", (at, pos.z), ALLOW_REPLACE));
		if (!b) return null;
		b.A_SetSize(BLOCK_R, BLOCK_H);
		b.proxy = self;
		return b;
	}

	void Clear(out Array<Actor> list)
	{
		for (int i = 0; i < list.Size(); i++) if (list[i]) list[i].Destroy();
		list.Clear();
	}

	bool IsShut() const { return targetSwing == 0 && swing == 0; }

	override String GetPrompt() const
	{
		return (targetSwing == 0 ? "Open " : "Close ") .. "Vault Door";
	}

	// Anyone standing in the doorway or where the leaf swings?
	bool InTheWay()
	{
		let it = BlockThingsIterator.Create(self, LEAF_TO + 32);
		while (it.Next())
		{
			let a = it.thing;
			if (a == self || a.health <= 0 || !(a.player || a.bIsMonster || a is "SurvNPC")) continue;
			Vector2 d = a.pos.xy - pos.xy;
			double across = d dot Dir(angle + 90), ahead = d dot Dir(angle);
			if (abs(across) < HALF + a.radius && ahead > -(LEAF_TO + a.radius) && ahead < BLOCK_R + a.radius) return true;
		}
		return false;
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p) return false;
		if (!powered)
		{
			p.Notify("\cgThe vault door has no power.");
			A_StartSound("surv/locked", CHAN_BODY, volume: 0.6, pitch: 0.7);
			return true;
		}
		if (unlockLeft > 0 || swing != targetSwing) return true;		// already moving
		if (targetSwing == 0)
		{
			targetSwing = 90;
			unlockLeft = UNLOCK_TICS;
			if (leaf) leaf.Show(powered, true);
			A_StartSound("surv/vaultopen", CHAN_BODY, attenuation: 0.6);
			return true;
		}
		if (InTheWay())
		{
			p.Notify("\cgSomething is in the way.");
			return true;
		}
		targetSwing = 0;
		shutSounded = false;
		Clear(openBlockers);
		return true;
	}

	override void Tick()
	{
		Super.Tick();
		if (level.maptime % POWER_CHECK == 0 && SurvFacilityPower.MapPowered() != powered)
		{
			powered = !powered;
			if (leaf) leaf.Show(powered, targetSwing != 0);
		}
		if (unlockLeft > 0)
		{
			if (--unlockLeft == 0) Clear(shutBlockers);		// the bolts are back: it moves
			return;
		}
		if (swing == targetSwing) return;
		swing = clamp(targetSwing, swing - SWING_SPEED, swing + SWING_SPEED);
		if (leaf) leaf.angle = angle + swing;
		if (targetSwing == 0 && !shutSounded && swing <= SHUT_SOUND_AT)
		{
			shutSounded = true;
			A_StartSound("surv/vaultshut", CHAN_BODY, attenuation: 0.6);
		}
		if (swing == 90)						// open: the leaf stands in the room
		{
			for (double d = LEAF_FROM; d <= LEAF_TO; d += STEP)
			{
				Vector2 at = ModelPoint(HINGE_X + LEAF_SIDE, HINGE_Z - d);
				let b = Blocker(at);
				if (b) openBlockers.Push(b);
			}
		}
		else if (swing == 0)					// shut: across the opening again
		{
			if (leaf) leaf.Show(powered, false);
			for (double y = -OUTER + STEP; y < OUTER - 1; y += STEP)
			{
				let b = Blocker(ModelPoint(y, 0));
				if (b) shutBlockers.Push(b);
			}
		}
	}

	override void OnDestroy()
	{
		if (leaf) leaf.Destroy();
		Clear(shutBlockers);
		Clear(openBlockers);
		Super.OnDestroy();
	}
}

// The vault door's leaf (model SVVD, its origin the hinge pin): A powered and shut (its display SEALED), B without power,
// C powered and open (OPEN).
class SurvVaultLeaf : Actor
{
	Default
	{
		Radius 2;
		Height 108;
		RenderRadius 110;
		+NOINTERACTION
		+NOGRAVITY
	}
	States
	{
	Spawn:
		SVVD A -1;
		Stop;
	Off:
		SVVD B -1;
		Stop;
	Open:
		SVVD C -1;
		Stop;
	}

	void Show(bool powered, bool open)
	{
		if (!powered) SetStateLabel('Off');
		else if (open) SetStateLabel('Open');
		else SetStateLabel('Spawn');
	}
}
