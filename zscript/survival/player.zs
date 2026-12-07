// The survivor: a Doom marine with hunger and thirst.

class SurvivorPlayer : DoomPlayer
{
	const STAT_MAX = 100.0;
	const THIRST_DRAIN_SECONDS = 480.0;	// full -> empty in 8 minutes
	const HUNGER_DRAIN_SECONDS = 720.0;	// full -> empty in 12 minutes
	const STARVE_INTERVAL = 70;		// tics between damage while at 0
	const STARVE_DAMAGE = 2;
	const WEAK_LEVEL = 15.0;		// below this you move slower
	const WEAK_SPEED = 0.8;
	const INV_BLOCKS = 24;			// inventory blocks (see inventory.zs)
	const CONTAINER_REACH = 96;		// how far you can walk from an open container

	double hunger;
	double thirst;
	int hungerBand;
	int thirstBand;
	String lookPrompt;	// what the crosshair is on, shown by the HUD
	Array<Name> knownRecipes;	// SurvRecipe.key of every recipe this survivor can craft
	SurvContainer openContainer;	// container whose loot screen is open
	int nextFullMessage;

	Default
	{
		Player.DisplayName "Survivor";
		Player.StartItem "Pistol";
		Player.StartItem "Fist";
		Player.StartItem "Clip", 30;
		Player.StartItem "SurvCannedFood", 1;
		Player.StartItem "SurvCleanWater", 1;
	}

	override void BeginPlay()
	{
		Super.BeginPlay();
		hunger = 80;
		thirst = 70;

		// Recipes marked "known" in recipes.txt are known from the start.
		let data = SurvData.Get();
		for (int i = 0; data && i < data.recipes.Size(); i++)
		{
			if (data.recipes[i].startKnown) LearnRecipe(data.recipes[i]);
		}
	}

	clearscope bool KnowsRecipe(SurvRecipe r) const
	{
		return r && knownRecipes.Find(r.key) < knownRecipes.Size();
	}

	void LearnRecipe(SurvRecipe r)
	{
		if (r && !KnowsRecipe(r)) knownRecipes.Push(r.key);
	}

	// Refuse items that don't fit in the inventory blocks (floor pickups, drops, transfers).
	override bool CanReceive(Inventory item)
	{
		if (!Super.CanReceive(item)) return false;
		if (!player || player.mo != self || !SurvInvUtil.IsShown(item)) return true;
		if (SurvInvUtil.PlayerRoomFor(self, (class<Inventory>)(item.GetClass())) >= item.Amount) return true;
		if (level.time >= nextFullMessage)
		{
			Notify("\cgNo room in your inventory for " .. item.GetTag() .. ".");
			nextFullMessage = level.time + TICRATE * 2;
		}
		return false;
	}

	// The open container, or null if it's gone or out of reach.
	clearscope SurvContainer ReachableContainer() const
	{
		if (!openContainer || health <= 0) return null;
		if (Distance2D(openContainer) > openContainer.radius + radius + CONTAINER_REACH) return null;
		return openContainer;
	}

	// Every item received (floor pickups, container loot, drops) is a chance
	// to work out a recipe that makes or uses it.
	override void HasReceived(Inventory item, class<Inventory> itemcls)
	{
		Super.HasReceived(item, itemcls);
		if (!player || player.mo != self || level.maptime < 1) return;	// skip starting items
		class<Inventory> cls = itemcls;
		if (!cls && item) cls = item.GetClass();
		let data = SurvData.Get();
		if (!cls || !data) return;

		let r = data.TryUnlockFrom(self, cls);
		if (r)
		{
			Notify("\cdYou figured out how to make " .. r.OutputName() .. "! (crafting)");
			A_StartSound("misc/secret", CHAN_AUTO, CHANF_UI);
		}
	}

	override void Tick()
	{
		Super.Tick();
		// Voodoo dolls and dead players don't get hungry.
		if (!player || player.mo != self || health <= 0) return;

		hunger = max(0., hunger - STAT_MAX / (HUNGER_DRAIN_SECONDS * TICRATE));
		thirst = max(0., thirst - STAT_MAX / (THIRST_DRAIN_SECONDS * TICRATE));
		CheckWarnings();

		if ((hunger <= 0 || thirst <= 0) && level.time % STARVE_INTERVAL == 0)
		{
			DamageMobj(null, null, STARVE_DAMAGE, thirst <= 0 ? 'Dehydration' : 'Starvation', DMG_NO_ARMOR);
		}

		if (level.time % 4 == 0) UpdateLookPrompt();
	}

	// 0 = fine, 1 = low, 2 = critical, 3 = empty
	static int Band(double v)
	{
		if (v <= 0) return 3;
		if (v <= WEAK_LEVEL) return 2;
		if (v <= 35) return 1;
		return 0;
	}

	void CheckWarnings()
	{
		int hb = Band(hunger);
		if (hb > hungerBand)
		{
			if (hb == 1) Notify("\cfYou are getting hungry.");
			else if (hb == 2) Notify("\cgYou are very hungry. Find something to eat.");
			else Notify("\cgYou are starving!");
		}
		hungerBand = hb;

		int tb = Band(thirst);
		if (tb > thirstBand)
		{
			if (tb == 1) Notify("\cfYou are getting thirsty.");
			else if (tb == 2) Notify("\cgYour mouth is parched. Find water.");
			else Notify("\cgYou are dying of thirst!");
		}
		thirstBand = tb;
	}

	override double, double TweakSpeeds(double forward, double side)
	{
		[forward, side] = Super.TweakSpeeds(forward, side);
		if (hunger < WEAK_LEVEL || thirst < WEAK_LEVEL)
		{
			forward *= WEAK_SPEED;
			side *= WEAK_SPEED;
		}
		return forward, side;
	}

	void UpdateLookPrompt()
	{
		lookPrompt = "";
		FLineTraceData t;
		if (LineTrace(angle, UseRange + 16, pitch, TRF_ALLACTORS, player.viewz - pos.z, data: t)
			&& t.HitType == TRACE_HitActor)
		{
			let c = SurvContainer(t.HitActor);
			let sw = SurvExitSwitch(t.HitActor);
			let door = SurvBlastDoor(t.HitActor);
			if (c) lookPrompt = c.GetPrompt();
			else if (sw) lookPrompt = sw.GetPrompt(self);
			else if (door) lookPrompt = door.GetPrompt();
		}
	}

	// Message in the notify area, only for this player.
	void Notify(String msg)
	{
		if (PlayerNumber() == consoleplayer) Console.Printf("%s", msg);
	}
}
