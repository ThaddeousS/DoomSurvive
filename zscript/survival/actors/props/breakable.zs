// Breakable world props: mixed into SurvContainer (loot containers), SurvProp
// (furniture) and SurvCraftingTableBase. Every such prop has a Health, a Drops list and a BREAKABLE flag. A
// breakable one can be smashed with a melee weapon or eaten away by a bloater's acid (other damage does
// nothing; bullets just stop on it). At 0 health it breaks apart (the class's Die calls
// BreakApart): its Drops (a container: and its contents) spill onto the floor.
//   +SURVCONTAINER.BREAKABLE / +SURVPROP.BREAKABLE
//   SurvContainer.Drops "SurvWoodScrap 2-4, SurvScrapMetal 1";   // class [n | min-max], ...
//   SurvContainer.DebrisColor "88 64 40";                         // splinters when it breaks
//   SurvContainer.BreakSound "surv/break";
// As it takes damage it shows cracked models: health <= 75 % slight cracks, <= 50 %
// more and bigger ones, <= 25 % lots of big cracks and holes. CrackFrames lists the
// sprite frames that have cracked copies; each gets three consecutive frames, the
// first at CrackStart (meshes/<object>/; make_models.py Mesh.save cracks). Empty CrackStart = no cracks.
//   SurvContainer.CrackFrames "AB"; SurvContainer.CrackStart "C";  // A -> C D E, B -> F G H
// The class needs a "Broken" state (what's left once it breaks; TNT1 = nothing).

mixin class SurvBreakable
{
	String drops;
	color debrisColor;
	Sound breakSound;
	String crackFrames;
	String crackStart;
	property Drops: drops;
	property DebrisColor: debrisColor;
	property BreakSound: breakSound;
	property CrackFrames: crackFrames;
	property CrackStart: crackStart;
	int breakFlags;
	flagdef Breakable: breakFlags, 0;

	int crackIntact;	// the uncracked frame the state (or the class's code) shows
	int crackShown;		// the frame UpdateCracks last set

	// What breaking it drops ("Class [n | min-max], ..."); a variant can add to it.
	virtual String BreakDrops() { return drops; }

	// 0 intact, 1-3 = cracked (health <= 75 / 50 / 25 %).
	clearscope int CrackStage() const
	{
		if (!bBreakable) return 0;
		double f = double(health) / max(1, SpawnHealth());
		if (f <= 0.25) return 3;
		if (f <= 0.5) return 2;
		if (f <= 0.75) return 1;
		return 0;
	}

	// Every tic: show the cracked copy of the current frame, if it has one. A frame
	// change made by anyone else (a new state, a variant) becomes the intact frame.
	void UpdateCracks()
	{
		if (crackStart.Length() == 0) return;
		if (frame != crackShown) crackIntact = frame;
		int k = crackFrames.IndexOf(String.Format("%c", 65 + crackIntact));
		int stage = CrackStage();
		frame = (stage > 0 && k >= 0) ? crackStart.ByteAt(0) - 65 + k * 3 + stage - 1 : crackIntact;
		crackShown = frame;
	}

	// Only player melee, bloater acid and an active charger attack can damage breakables.
	override int DamageMobj(Actor inflictor, Actor source, int damage, Name mod, int flags, double angle)
	{
		let charger = SurvZombieCharger(source);
		if (!bBreakable || !(IsMeleeHit(source) || inflictor is "SurvAcidSpit" || (charger && charger.IsCharging()))) return 0;
		return Super.DamageMobj(inflictor, source, damage, mod, flags, angle);
	}

	static bool IsMeleeHit(Actor source)
	{
		return source && source.player && source.player.ReadyWeapon && source.player.ReadyWeapon.bMeleeWeapon;
	}

	// Placed by a player (SurvivorPlayer's placement mode), not by the map.
	bool IsPlayerPlaced()
	{
		let prop = SurvProp(self);
		if (prop) return prop.placedByPlayer;
		let box = SurvContainer(self);
		return box && box.placedByPlayer;
	}

	// Its kit (the placeable whose recipe places exactly this class): one the map placed teaches the player who broke it
	// that recipe, if unknown; one a player placed gives the kit back (added to the drops, unless BreakDrops already has it).
	void BreakKit(Array<class<Inventory> > cls, Array<int> amt, Actor source)
	{
		SurvivorPlayer player = SurvivorPlayer(source);
		let data = SurvData.Get();
		bool mine = IsPlayerPlaced();
		for (int i = 0; data && i < data.recipes.Size(); i++)
		{
			let recipe = data.recipes[i];
			let kit = SurvPlaceableItem(GetDefaultByType(recipe.output));
			if (!kit || kit.placeClass != GetClass()) continue;
			if (mine)
			{
				if (cls.Find(recipe.output) == cls.Size())
				{
					cls.Push(recipe.output);
					amt.Push(1);
				}
				return;
			}
			if (!player || player.KnowsRecipe(recipe)) continue;
			player.LearnRecipe(recipe);
			Inventory.PrintPickupMessage(player.CheckLocalView(), "Learned recipe: " .. recipe.OutputName());
		}
	}

	// Spill the items, splinters, dust and the crash; then the Broken state.
	void BreakApart(Array<class<Inventory> > cls, Array<int> amt, Actor source)
	{
		BreakKit(cls, amt, source);

		for (int i = 0; i < cls.Size(); i++) SpawnDrop(cls[i], amt[i]);
		A_StartSound(breakSound, CHAN_BODY);
		for (int i = 0; i < 28; i++)		// splinters
		{
			A_SpawnParticle(debrisColor, 0, random[pbreak](25, 45), frandom[pbreak](2, 4.5), 0,
				frandom[pbreak](-radius, radius), frandom[pbreak](-radius, radius), frandom[pbreak](4, height),
				frandom[pbreak](-2.5, 2.5), frandom[pbreak](-2.5, 2.5), frandom[pbreak](1, 5),
				0, 0, -0.35);
		}
		for (int i = 0; i < 6; i++)		// dust
		{
			A_SpawnParticle(Color(150, 140, 120), 0, 40, 10, 0,
				frandom[pbreak](-radius, radius), frandom[pbreak](-radius, radius), frandom[pbreak](0, height * 0.6),
				frandom[pbreak](-0.4, 0.4), frandom[pbreak](-0.4, 0.4), frandom[pbreak](0.2, 0.8),
				0, 0, 0, 0.5, -1, -0.15);
		}
		bShootable = false;
		bSolid = false;
		SetStateLabel("Broken");
	}

	// Adds "Class [n | min-max], ..." to the lists.
	static void ParseDrops(String list, out Array<class<Inventory> > cls, out Array<int> amt)
	{
		Array<String> entries;
		list.Split(entries, ",", TOK_SKIPEMPTY);
		for (int i = 0; i < entries.Size(); i++)
		{
			Array<String> tok;
			entries[i].Split(tok, " ", TOK_SKIPEMPTY);
			if (tok.Size() == 0) continue;
			class<Inventory> c = tok[0];
			if (!c)
			{
				Console.Printf("\cgDrops: '%s' is not an inventory class", tok[0]);
				continue;
			}
			int n = 1;
			if (tok.Size() > 1)
			{
				Array<String> range;
				tok[1].Split(range, "-", TOK_SKIPEMPTY);
				n = range.Size() > 1 ? random[pbreak](range[0].ToInt(), range[1].ToInt()) : tok[1].ToInt();
			}
			if (n <= 0) continue;
			int idx = cls.Find(c);
			if (idx == cls.Size()) { cls.Push(c); amt.Push(n); }
			else amt[idx] += n;
		}
	}

	// 'amount' of an item scattered out of the wreck like a stack the player drops
	// (SurvivorPlayer.DropFromGrid): one-item pickups (picked up one by one), at most
	// SurvivorPlayer.MAX_DROP_PILES of them (past that the amount is shared out), thrown
	// all around at different distances. A pickup is wider than many props (radius 20):
	// one spawned against a wall overlaps it and can't move, so each is thrown in a
	// direction it has room in (TossSpot), away from the wall.
	void SpawnDrop(class<Inventory> cls, int amount)
	{
		int piles = min(amount, SurvivorPlayer.MAX_DROP_PILES);
		Vector3 base = pos + (0, 0, height * 0.5);
		for (int i = 0; i < piles; i++)
		{
			int share = amount / piles + (i < amount % piles ? 1 : 0);
			let it = Inventory(Spawn(cls, base));
			if (!it) return;
			it.Amount = share;
			it.bDropped = true;
			// a breakable tool stored in a container keeps its durability
			let tool = SurvWeapon(it);
			Actor me = self;
			let store = SurvContainer(me);
			if (tool && store)
			{
				double d = store.PopWear(cls);
				if (d >= 0) { tool.units.Clear(); for (int u = 0; u < share; u++) tool.units.Push(u == 0 ? d : tool.Default.durability); }
			}
			// Like Inventory.CreateTossable: no pickup for 30 tics, or whoever broke it, right
			// there (and in the throw: next to a wall it all flies out toward them), takes it all
			// at once.
			it.DropTime = 30;
			it.bSpecial = it.bSolid = false;
			Vector2 dir = TossSpot(it, base);
			it.Vel.XY = dir * frandom[pbreak](2, 6);
			it.Vel.Z = frandom[pbreak](1, 3);
		}
	}

	const TOSS_TRIES = 12;		// random directions tried per pickup
	const TOSS_REACH = 40;		// how far out from the middle a spot may be
	const TOSS_STEP = 4;

	// Room for the pickup at spot, at height z: no blocking line, and every floor it would
	// touch below z, every ceiling above it. (TestMobjLocation isn't enough: it compares with
	// the actor's old floor height, so a box overlapping a too-high step, e.g. a raised
	// sector beside a prop, passes, and then every move out of it is refused.)
	static bool Fits(Actor it, Vector2 spot, double z)
	{
		FCheckPosition tm;
		if (!it.CheckPosition(spot, false, tm)) return false;
		if (tm.floorz > z || tm.ceilingz < z + it.height) return false;
		return level.IsPointInLevel((spot, z));
	}

	// Puts the pickup at the first spot that fits (clear of walls), going out from base
	// in a random direction, and returns that direction to throw it in. None fits: it stays
	// at base and the last direction is returned.
	Vector2 TossSpot(Actor it, Vector3 base)
	{
		Vector2 dir = (1, 0);
		for (int k = 0; k < TOSS_TRIES; k++)
		{
			double ang = frandom[pbreak](0, 360);
			dir = Actor.AngleToVector(ang);
			// Never past the first wall that way (a spot behind a thin wall would fit too).
			FLineTraceData tr;
			double wall = TOSS_REACH + it.radius + 1;
			if (LineTrace(ang, wall, 0, TRF_THRUACTORS, height * 0.5, 0, 0, tr) && tr.HitType == TRACE_HitWall)
				wall = tr.Distance;
			for (double d = 0; d <= TOSS_REACH && d + it.radius < wall; d += TOSS_STEP)
			{
				Vector2 spot = base.xy + dir * d;
				if (Fits(it, spot, base.z))
				{
					it.SetOrigin((spot, base.z), false);
					return dir;
				}
			}
		}
		it.SetOrigin(base, false);
		return dir;
	}
}
