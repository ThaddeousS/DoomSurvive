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
	const HOTBAR_SLOTS = 9;			// keys 1-9
	const PLACE_RANGE = 128.0;		// how far away a prop can be placed
	const PLACE_STEP = 15.0;		// degrees per mouse wheel notch
	const PLACE_MAX_STEP = 24.0;		// highest floor difference to the spot

	double hunger;
	double thirst;
	int hungerBand;
	int thirstBand;
	String lookPrompt;	// what the crosshair is on, shown by the HUD
	Array<Name> knownRecipes;	// SurvRecipe.key of every recipe this survivor can craft
	SurvContainer openContainer;	// container whose loot screen is open
	SurvMachine openMachine;		// machine whose screen is open (machines.zs)
	SurvCraftingTable openTable;	// crafting table whose screen is open (placement.zs)
	SurvElevatorButtons openButtons;	// elevator floor buttons whose screen is open (lobby.zs)
	int nextFullMessage;
	// Hotbar: class name per slot ('None' = empty). Keys 1-9 use / select these
	// (see PickWeapon); the inventory screen drags items onto it. Each slot stores
	// one block of its item outside the inventory grid (see inventory.zs).
	Array<Name> hotbar;
	// Single items split off a stack (right-click in a grid): per class, how many of
	// its grid items sit in blocks of one (see inventory.zs). looseSeen = the amount
	// held last tic, so whatever is used up / moved away comes off the singles first.
	Array<class<Inventory> > looseClass;
	Array<int> looseNum;
	Array<int> looseSeen;
	// Placement mode (placement.zs): the item being placed ('None' = not placing),
	// the rotation chosen with the mouse wheel, the ghost and whether it fits.
	Name placingItem;
	double placeYaw;
	Actor placeGhost;
	bool placeOk;

	Default
	{
		Player.DisplayName "Survivor";
		// No weapon (the wrench lies on the ground by MAP01's start), no guns or ammo,
		// a little food and water. (Listing any StartItem here replaces DoomPlayer's
		// pistol / fist / clip.)
		Player.StartItem "SurvCannedFood", 2;
		Player.StartItem "SurvCleanWater", 2;
	}

	override void BeginPlay()
	{
		Super.BeginPlay();
		hunger = 80;
		thirst = 70;
		hotbar.Clear();
		for (int i = 0; i < HOTBAR_SLOTS; i++) hotbar.Push('None');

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

	// --- hotbar ---------------------------------------------------------------------

	clearscope class<Inventory> HotbarClass(int slot) const
	{
		if (slot < 0 || slot >= hotbar.Size() || hotbar[slot] == 'None') return null;
		String n = hotbar[slot];
		class<Inventory> cls = n;
		return cls;
	}

	// Move a block of `cls` from the inventory grid into the slot (null = move the
	// slot's contents back into the grid). Whatever the slot held goes back to the
	// grid; refused if that doesn't fit.
	void HotbarSet(int slot, class<Inventory> cls)
	{
		if (slot < 0 || slot >= hotbar.Size()) return;
		if (cls && SurvInvUtil.GridAmount(self, FindInventory(cls)) <= 0) return;	// nothing in the grid to move
		Name old = hotbar[slot];
		int before = SurvInvUtil.BlocksUsed(self);
		hotbar[slot] = cls ? cls.GetClassName() : 'None';
		if (SurvInvUtil.BlocksUsed(self) > max(before, INV_BLOCKS))
		{
			hotbar[slot] = old;
			Notify("\cgNo room in your inventory for that.");
		}
	}

	// Slots whose item ran out (eaten, crafted with, stored) become empty.
	void ClearEmptyHotbarSlots()
	{
		for (int i = 0; i < hotbar.Size(); i++)
		{
			if (hotbar[i] != 'None' && SurvInvUtil.HotbarAmount(self, i) <= 0) hotbar[i] = 'None';
		}
	}

	// Throws up to `amount` of an inventory-grid item out in front (dragged off the
	// inventory screen). Hotbar-stored items stay: only what's in the grid can go.
	// A stack scatters as separate pickups of one item each (so they can be picked up
	// one at a time), at most MAX_DROP_PILES of them: past that the amount is shared
	// out between that many piles (a block of bullets).
	const MAX_DROP_PILES = 20;

	void DropFromGrid(class<Inventory> cls, int amount)
	{
		let item = FindInventory(cls);
		if (!item || !SurvInvUtil.IsShown(item)) return;
		int n = min(amount, SurvInvUtil.GridAmount(self, item));
		if (n <= 0) return;
		if (placingItem == cls.GetClassName() && item.Amount <= n) StopPlacing();
		String tag = item.GetTag();
		int piles = min(n, MAX_DROP_PILES);
		int dropped = 0;
		for (int i = 0; i < piles; i++)
		{
			item = FindInventory(cls);
			if (!item) break;
			int share = n / piles + (i < n % piles ? 1 : 0);
			let drop = DropInventory(item, share);
			if (!drop) break;
			dropped += share;
			if (piles > 1)
			{
				// spread out in a cone in front, at different distances
				drop.Vel.XY = Vel.XY + Actor.AngleToVector(angle + frandom(-35, 35), frandom(2, 6));
				drop.Vel.Z = frandom(1, 3);
			}
		}
		if (dropped > 0) Notify(dropped > 1 ? String.Format("Dropped %d %s.", dropped, tag) : "Dropped " .. tag .. ".");
	}

	// --- split stacks ------------------------------------------------------------------

	clearscope int LooseCount(class<Inventory> cls) const
	{
		int i = looseClass.Find(cls);
		return i < looseClass.Size() ? looseNum[i] : 0;
	}

	static clearscope bool CanSplit(class<Inventory> cls)
	{
		if (!cls) return false;
		let def = GetDefaultByType(cls);
		return !(def is "Ammo") && !(def is "Weapon") && SurvInvUtil.StackSize(cls) > 1;
	}

	void SetLoose(class<Inventory> cls, int n)
	{
		int i = looseClass.Find(cls);
		if (i == looseClass.Size())
		{
			if (n <= 0) return;
			looseClass.Push(cls);
			looseNum.Push(n);
			looseSeen.Push(CountInv(cls));
			return;
		}
		if (n <= 0)
		{
			looseClass.Delete(i);
			looseNum.Delete(i);
			looseSeen.Delete(i);
		}
		else looseNum[i] = n;
	}

	// Takes one item off a stack into a block of its own.
	void SplitOne(class<Inventory> cls)
	{
		if (!CanSplit(cls)) return;
		int grid = SurvInvUtil.GridAmount(self, FindInventory(cls));
		int loose = min(LooseCount(cls), grid);
		if (grid - loose < 2) return;		// no stack of two or more left to split
		SetLoose(cls, loose + 1);
		if (SurvInvUtil.BlocksUsed(self) > INV_BLOCKS)
		{
			SetLoose(cls, loose);
			Notify("\cgNo room in your inventory to split that.");
		}
	}

	// Puts a single item back onto its stack.
	void MergeOne(class<Inventory> cls)
	{
		int grid = SurvInvUtil.GridAmount(self, FindInventory(cls));
		SetLoose(cls, min(LooseCount(cls), grid) - 1);
	}

	// Items used up or moved away come off the singles first; none left = no entry.
	void UpdateLoose()
	{
		for (int i = looseClass.Size() - 1; i >= 0; i--)
		{
			let cls = looseClass[i];
			int have = CountInv(cls);
			if (have < looseSeen[i]) looseNum[i] -= looseSeen[i] - have;
			looseSeen[i] = have;
			looseNum[i] = min(looseNum[i], SurvInvUtil.GridAmount(self, FindInventory(cls)));
			if (looseNum[i] <= 0)
			{
				looseClass.Delete(i);
				looseNum.Delete(i);
				looseSeen.Delete(i);
			}
		}
	}

	void HotbarSwap(int a, int b)
	{
		if (a < 0 || b < 0 || a >= hotbar.Size() || b >= hotbar.Size()) return;
		Name t = hotbar[a];
		hotbar[a] = hotbar[b];
		hotbar[b] = t;
	}

	// Key 1-9 / clicking a hotbar slot: select the weapon or use the item.
	void UseHotbar(int slot)
	{
		let cls = HotbarClass(slot);
		if (placingItem != 'None')
		{
			// another slot cancels placing; the same slot again just cancels
			bool same = cls && cls.GetClassName() == placingItem;
			StopPlacing();
			if (same) return;
		}
		if (!cls) return;
		let item = FindInventory(cls);
		if (!item)
		{
			Notify("You don't have " .. GetDefaultByType(cls).GetTag() .. ".");
			return;
		}
		if (item is "Weapon") A_SelectWeapon((class<Weapon>)(cls));
		else if (SurvInvUtil.IsUsable(item)) UseInventory(item);
	}

	// The engine's "slot N" command (keys 1-9) asks this which weapon to switch to.
	// Here the keys mean hotbar slots: weapons are returned (the engine selects
	// them), anything else is used through a network event.
	override Weapon PickWeapon(int slot, bool checkammo)
	{
		let cls = HotbarClass(slot - 1);
		if (cls)
		{
			let w = Weapon(FindInventory(cls));
			if (w)
			{
				StopPlacing();
				return w;
			}
			EventHandler.SendNetworkEvent("surv_slot", slot);
		}
		return player.ReadyWeapon;
	}

	// Refuse items that don't fit in the inventory blocks (floor pickups, drops, transfers).
	override bool CanReceive(Inventory item)
	{
		if (!Super.CanReceive(item)) return false;
		if (!player || player.mo != self || !SurvInvUtil.IsShown(item)) return true;
		if (item is "Weapon" && FindInventory(item.GetClass())) return true;	// a second copy only gives ammo
		if (SurvInvUtil.PlayerRoomFor(self, (class<Inventory>)(item.GetClass())) >= item.Amount) return true;
		if (level.time >= nextFullMessage)
		{
			Notify("\cgNo room in your inventory for " .. item.GetTag() .. ".");
			nextFullMessage = level.time + TICRATE * 2;
		}
		return false;
	}

	// The open crafting table, or null if it's gone or out of reach.
	clearscope SurvCraftingTable ReachableTable() const
	{
		if (!openTable || health <= 0) return null;
		if (Distance2D(openTable) > openTable.radius + radius + CONTAINER_REACH) return null;
		return openTable;
	}

	// The elevator buttons whose screen is open, or null if out of reach.
	clearscope SurvElevatorButtons ReachableButtons() const
	{
		if (!openButtons || health <= 0) return null;
		if (Distance2D(openButtons) > openButtons.radius + radius + CONTAINER_REACH) return null;
		return openButtons;
	}

	// The open machine, or null if it's gone, broken or out of reach.
	clearscope SurvMachine ReachableMachine() const
	{
		if (!openMachine || health <= 0 || openMachine.health <= 0) return null;
		if (Distance2D(openMachine) > openMachine.ReachRadius() + radius + CONTAINER_REACH) return null;
		return openMachine;
	}

	// The open container, or null if it's gone or out of reach.
	clearscope SurvContainer ReachableContainer() const
	{
		if (!openContainer || health <= 0) return null;
		if (Distance2D(openContainer) > openContainer.radius + radius + CONTAINER_REACH) return null;
		return openContainer;
	}

	// New weapons go to the hotbar.
	override void HasReceived(Inventory item, class<Inventory> itemcls)
	{
		Super.HasReceived(item, itemcls);
		if (!player || player.mo != self) return;
		class<Inventory> cls = itemcls;
		if (!cls && item) cls = item.GetClass();

		// New weapons go to the first free hotbar slot.
		if (cls && GetDefaultByType(cls) is "Weapon" && SurvInvUtil.IconFor(cls).IsValid()
			&& hotbar.Find(cls.GetClassName()) == hotbar.Size())
		{
			int free = hotbar.Find('None');
			if (free < hotbar.Size()) hotbar[free] = cls.GetClassName();
		}
	}

	override void Tick()
	{
		Super.Tick();
		// Voodoo dolls and dead players don't get hungry.
		if (player && player.mo == self && health <= 0) StopPlacing();
		if (!player || player.mo != self || health <= 0) return;

		ClearEmptyHotbarSlots();
		UpdateLoose();
		UpdatePlacement();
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
			let blocker = SurvTruckBlocker(t.HitActor);	// a truck's rear: its supply box; the generator
			let c = SurvContainer(blocker ? blocker.proxy : t.HitActor);
			let sw = SurvExitSwitch(t.HitActor);
			let door = SurvBlastDoor(t.HitActor);
			let pipe = SurvWallPipe(t.HitActor);
			let table = SurvCraftingTable(t.HitActor);
			let fixture = SurvDeadFixture(blocker ? blocker.proxy : t.HitActor);
			let machine = SurvMachine(blocker ? blocker.proxy : t.HitActor);
			let sdoor = SurvSwingDoor(t.HitActor);
			if (c) lookPrompt = c.GetPrompt();
			else if (sdoor) lookPrompt = sdoor.GetPrompt();
			else if (machine) lookPrompt = machine.GetPrompt();
			else if (fixture) lookPrompt = fixture.GetPrompt();
			else if (pipe) lookPrompt = pipe.GetPrompt();
			else if (table) lookPrompt = table.GetPrompt();
			else if (sw) lookPrompt = sw.GetPrompt(self);
			else if (door) lookPrompt = door.GetPrompt();
		}
	}

	// --- placement mode (placement.zs) ------------------------------------------------

	clearscope class<SurvPlaceableItem> PlacingClass() const
	{
		if (placingItem == 'None') return null;
		String n = placingItem;
		class<SurvPlaceableItem> cls = n;
		return cls;
	}

	void StartPlacing(class<Inventory> itemCls)
	{
		let def = SurvPlaceableItem(GetDefaultByType(itemCls));
		if (!def || !def.placeClass || !def.ghostClass) return;
		StopPlacing();
		let pdef = GetDefaultByType(def.placeClass);
		placeGhost = Spawn(def.ghostClass, pos, NO_REPLACE);
		if (!placeGhost) return;
		placeGhost.A_SetSize(pdef.radius, pdef.height);
		placingItem = itemCls.GetClassName();
		placeYaw = 0;
		placeOk = false;
		UpdatePlacement();
	}

	void StopPlacing()
	{
		if (placeGhost) placeGhost.Destroy();
		placeGhost = null;
		placingItem = 'None';
		placeOk = false;
	}

	void RotatePlacement(int dir)
	{
		if (placingItem == 'None') return;
		placeYaw = (placeYaw + dir * PLACE_STEP) % 360;
		UpdatePlacement();
	}

	// Move the ghost to where the crosshair points (on the floor, in front of the
	// first wall, within PLACE_RANGE) and check that the prop fits there.
	void UpdatePlacement()
	{
		if (placingItem == 'None') return;
		let cls = PlacingClass();
		if (!cls || CountInv(cls) <= 0 || !placeGhost)
		{
			StopPlacing();
			return;
		}
		let pdef = GetDefaultByType(GetDefaultByType(cls).placeClass);
		double r = pdef.radius;

		FLineTraceData t;
		LineTrace(angle, PLACE_RANGE, pitch, TRF_THRUACTORS, player.viewz - pos.z, data: t);
		double d = (t.HitLocation.xy - pos.xy).Length();
		if (t.HitType != TRACE_HitFloor) d -= r;	// keep it in front of the wall
		d = clamp(d, radius + r + 6, PLACE_RANGE);

		Vector2 xy = Vec2Angle(d, angle);
		placeGhost.SetOrigin((xy, pos.z), false);
		placeGhost.SetOrigin((xy, placeGhost.floorz), false);
		placeGhost.angle = angle + 180 + placeYaw;	// faces the player until rotated

		bool ok = abs(placeGhost.floorz - floorz) <= PLACE_MAX_STEP
			&& placeGhost.ceilingz - placeGhost.floorz >= pdef.height;
		if (ok)
		{
			// no wall between the player and the spot
			FLineTraceData w;
			LineTrace(angle, d + r, 0, TRF_THRUACTORS, PLACE_MAX_STEP + 4, data: w);
			ok = w.HitType != TRACE_HitWall;
		}
		if (ok)
		{
			placeGhost.bSolid = true;
			ok = placeGhost.TestMobjLocation();
			placeGhost.bSolid = false;
		}
		placeOk = ok;
		placeGhost.frame = ok ? 0 : 1;
	}

	void ConfirmPlacement()
	{
		let cls = PlacingClass();
		if (!cls || !placeGhost) return;
		UpdatePlacement();
		if (!placeOk)
		{
			Notify("\cgThere's no room to put it there.");
			A_StartSound("*usefail", CHAN_VOICE);
			return;
		}
		let a = Spawn(GetDefaultByType(cls).placeClass, placeGhost.pos, ALLOW_REPLACE);
		if (!a) return;
		a.angle = placeGhost.angle;
		a.A_StartSound("plats/pt1_stop", CHAN_BODY);
		Notify(a.GetTag() .. " placed.");
		TakeInventory(cls, 1);
		StopPlacing();
	}

	override void PreTravelled()
	{
		StopPlacing();		// the ghost belongs to the map being left
		Super.PreTravelled();
	}

	// Message in the notify area, only for this player.
	void Notify(String msg)
	{
		if (PlayerNumber() == consoleplayer) Console.Printf("%s", msg);
	}
}
