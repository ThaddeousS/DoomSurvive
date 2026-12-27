// The survivor: a Doom marine with hunger and thirst.

class SurvivorPlayer : DoomPlayer
{
	const STAT_MAX = 100.0;
	const STAMINA_MAX = 100.0;
	const STAMINA_RUN_DRAIN = 20.0;			// points per second; a full bar lasts 5 seconds
	const STAMINA_WALK_RECHARGE = 2.5;		// points per second
	const STAMINA_REST_RECHARGE = 10.0;		// standing still
	const STAMINA_SEATED_RECHARGE = 15.0;
	const STAMINA_RECOVERY = 25.0;			// running is re-enabled at 25%
	const STAMINA_EXHAUSTED_SPEED = 0.7;
	// full -> empty: this game's World Settings (SurvWorldConfig.HungerSeconds / ThirstSeconds;
	// 12 / 8 minutes by default)
	const STARVE_INTERVAL = 70;		// tics between damage while at 0
	const STARVE_DAMAGE = 2;
	const WEAK_LEVEL = 15.0;		// below this you move slower
	const WEAK_SPEED = 0.8;
	const CONTAINER_REACH = 96;		// how far you can walk from an open container
	const HOTBAR_SLOTS = 9;			// keys 1-9
	const PLACE_RANGE = 128.0;		// how far away a prop can be placed
	const PLACE_STEP = 15.0;		// degrees per mouse wheel notch
	const PLACE_MAX_STEP = 24.0;		// highest floor difference to the spot

	double hunger;
	double thirst;
	double runStamina;		// not "stamina": PlayerPawn has its own (Strife upgrades, added to max health)
	bool staminaExhausted;
	bool staminaInitialized;
	// the opening cutscene (intro.zs) holds the eye introEye above the feet while introCam is set
	bool introCam;
	String cameFrom;		// the map the player was in before this one (marinescene.zs)
	double introEye;
	int hungerBand;
	int thirstBand;
	String lookPrompt;	// what the crosshair is on, shown by the HUD
	SurvAcidPuddle lookPuddle;	// the acid puddle the view ends on (UpdateLookPrompt): use fills a bottle there
	Array<Name> knownRecipes;	// SurvRecipe.key of every recipe this survivor can craft
	bool recipeNews;			// a recipe learned since the player last had the crafting screen (C) open: the HUD's gear icon flashes
	SurvContainer openContainer;	// container whose loot screen is open
	SurvMachine openMachine;		// machine whose screen is open (machines.zs)
	Array<String> learnedPending;	// recipes learned at a machine or from an NPC, announced once its screen closes
	Array<Name> newRecipes;		// SurvRecipe.key of learned recipes not yet shown in a recipe grid, which marks them NEW
	SurvCraftingTableBase openTable;	// crafting table whose screen is open (placement.zs)
	SurvHandCraft handCraft;	// what the C screen crafts with (placement.zs)
	SurvNPC openNPC;			// who the player is talking to (actors/npc/npc.zs)
	Name openDialogue;			// the conversation open with it when not its own: a group talk (SurvGroupTalk); 'None' = its own
	// The weapon's layers while it's out of view (HideWeapon), and what each showed.
	Array<int> hiddenLayer;
	Array<int> hiddenSprite;
	Array<int> hiddenFrame;
	int hiddenTic;
	SurvElevatorButtons openButtons;	// elevator floor buttons whose screen is open (lobby.zs)
	// sitting on any SurvSeat: seated until StandUp
	bool seated;
	SurvSeat seat;
	int seatTic;			// when they sat down
	bool seatUseUp;			// the use key let go since sitting down: pressing it again stands up
	double sitBlend;		// 0 standing eye .. 1 seated eye (eases both ways)
	bool sitHinted;
	int nextFullMessage;
	// Hotbar: class name per slot ('None' = empty). Keys 1-9 use / select these
	// (see PickWeapon); the inventory screen drags items onto it. Each slot stores
	// one block of its item outside the inventory grid (see inventory.zs).
	Array<Name> hotbar;
	// The last hotbar slot selected by a key or the mouse wheel; -1 before selection.
	int hotbarSelection;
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
	// the Player Settings start (health, food, water) has been applied: once per game (ApplyStart)
	bool startApplied;
	// The attachment slot (attachments.zs): the equipped SurvAttachment's class ('None' = empty).
	// One of that item sits in the slot, outside the inventory grid.
	Name attachedName;

	Default
	{
		Player.DisplayName "Survivor";
		// No weapon (the wrench lies on the ground by CANYON's start), no guns or ammo,
		// a little food and water: the Player Settings amounts replace these on the first
		// tic (ApplyStart). (Listing any StartItem here replaces DoomPlayer's pistol / fist / clip.)
		Player.StartItem "SurvCannedFood", 2;
		Player.StartItem "SurvCleanWater", 2;
	}

	override void BeginPlay()
	{
		Super.BeginPlay();
		hunger = 80;
		thirst = 70;
		runStamina = STAMINA_MAX;
		staminaExhausted = false;
		staminaInitialized = true;
		attachedName = 'None';
		hotbarSelection = -1;
		hotbar.Clear();
		for (int i = 0; i < HOTBAR_SLOTS; i++) hotbar.Push('None');

		// Recipes marked "known" in recipes.txt are known from the start.
		let data = SurvData.Get();
		for (int i = 0; data && i < data.recipes.Size(); i++)
		{
			if (data.recipes[i].startKnown) LearnRecipe(data.recipes[i]);
		}
		recipeNews = false;		// those aren't news
		newRecipes.Clear();
	}

	clearscope bool KnowsRecipe(SurvRecipe r) const
	{
		return r && knownRecipes.Find(r.key) < knownRecipes.Size();
	}

	void LearnRecipe(SurvRecipe r)
	{
		if (!r || KnowsRecipe(r)) return;
		knownRecipes.Push(r.key);
		newRecipes.Push(r.key);
		recipeNews = true;
		LearnAmmoFor(r.output);		// a weapon's: its ammo's too
	}

	// Learned at a machine or from an NPC: "Learned recipe: X" shows like a pickup
	// message once that screen closes (AnnounceLearned).
	void LearnAtScreen(SurvRecipe r)
	{
		if (!r || KnowsRecipe(r)) return;
		learnedPending.Push("Learned recipe: " .. r.OutputName());
		LearnRecipe(r);			// last: a weapon's ammo recipe is announced after it
	}

	// Every recipe that makes this item. Recipes are learned in four ways only: getting the
	// item itself for the first time (AddInventory), breaking a craftable prop the map placed
	// (SurvBreakable.BreakKit), an NPC teaching one or giving a weapon (SurvNPC, SurvSeatedMarine), and an objective's
	// device that needs a part (SurvMachine.LearnRequired, SurvExitSwitch).
	void LearnRecipesFor(class<Inventory> output)
	{
		let data = SurvData.Get();
		for (int i = 0; data && i < data.recipes.Size(); i++) if (data.recipes[i].output == output) LearnAtScreen(data.recipes[i]);
	}

	// The first of an item to come into the inventory (picked up, searched out of a container, given, taken out of a
	// machine) teaches how to make one. Not what the game starts with.
	override void AddInventory(Inventory item)
	{
		class<Inventory> cls = item ? item.GetClass() : null;
		Super.AddInventory(item);
		if (cls && startApplied) LearnRecipesFor(cls);
	}

	// An NPC gave the player this weapon: its recipe and its ammo's.
	void LearnWeapon(class<Inventory> weap)
	{
		LearnRecipesFor(weap);
		LearnAmmoFor(weap);
	}

	// A weapon's recipe (LearnRecipe) comes with the recipes for its ammo
	void LearnAmmoFor(class<Inventory> output)
	{
		class<Weapon> wcls = (class<Weapon>)(output);
		let data = SurvData.Get();
		if (!wcls || !data) return;
		let w = GetDefaultByType(wcls);
		for (int i = 0; i < data.recipes.Size(); i++)
		{
			let r = data.recipes[i];
			if (r.output && (r.output == w.AmmoType1 || r.output == w.AmmoType2)) LearnAtScreen(r);
		}
	}

	// However it was learned and whether or not it can be made now: new until a recipe grid that showed it has closed.
	clearscope bool IsNewRecipe(SurvRecipe r) const
	{
		return r && newRecipes.Find(r.key) < newRecipes.Size();
	}

	void RecipeSeen(SurvRecipe r)
	{
		if (IsNewRecipe(r)) newRecipes.Delete(newRecipes.Find(r.key));
	}

	void AnnounceLearned()
	{
		for (int i = 0; i < learnedPending.Size(); i++) Inventory.PrintPickupMessage(CheckLocalView(), learnedPending[i]);
		learnedPending.Clear();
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
	// gridUnit: for a tool, which of its grid blocks moves (0 = the first; -1 = the first).
	void HotbarSet(int slot, class<Inventory> cls, int gridUnit = -1)
	{
		if (slot < 0 || slot >= hotbar.Size()) return;
		if (cls && SurvInvUtil.GridAmount(self, FindInventory(cls)) <= 0) return;	// nothing in the grid to move
		Array<Name> oldHot;
		oldHot.Copy(hotbar);
		Name old = hotbar[slot];
		int before = SurvInvUtil.BlocksUsed(self);
		hotbar[slot] = cls ? cls.GetClassName() : 'None';
		if (SurvInvUtil.BlocksUsed(self) > max(before, SurvInvUtil.Capacity(self)))
		{
			hotbar[slot] = old;
			Notify("\cgNo room in your inventory for that.");
			return;
		}
		Array<int> from;
		for (int i = 0; i < hotbar.Size(); i++) from.Push(i == slot ? -1 : i);
		ReorderToolUnits(oldHot, from, cls, gridUnit);
	}

	// Keeps each tool's units (SurvWeapon.units) with their blocks after the hotbar changed:
	// from[s] = the old slot whose content is now in slot s, -1 = it came from the grid
	// (the pickClass tool's grid block pickUnit, else the first grid one). A tool that left
	// a slot goes to the front of the grid.
	void ReorderToolUnits(Array<Name> oldHot, Array<int> from, class<Inventory> pickClass = null, int pickUnit = -1)
	{
		for (let it = Inv; it; it = it.Inv)
		{
			let t = SurvWeapon(it);
			if (!t) continue;
			t.SyncUnits();
			Name cn = t.GetClassName();
			int n = t.units.Size();
			Array<int> oldSlots;
			for (int s = 0; s < oldHot.Size(); s++) if (oldHot[s] == cn) oldSlots.Push(s);
			int h0 = min(oldSlots.Size(), n);
			Array<bool> used;
			for (int i = 0; i < n; i++) used.Push(false);
			Array<int> perm;
			for (int s = 0; s < hotbar.Size() && perm.Size() < n; s++)
			{
				if (hotbar[s] != cn) continue;
				int k = -1;
				int src = from[s];
				if (src >= 0 && src < oldHot.Size() && oldHot[src] == cn) k = oldSlots.Find(src);
				if (k < 0 || k >= h0 || used[k])
				{
					// from the grid: the chosen block, else the first one left
					k = (t.GetClass() == pickClass && pickUnit >= 0) ? h0 + pickUnit : h0;
					if (k >= n || used[k]) { k = h0; while (k < n && used[k]) k++; }
					if (k >= n) { k = 0; while (k < n && used[k]) k++; }
				}
				if (k >= n) break;
				perm.Push(k);
				used[k] = true;
			}
			for (int i = 0; i < n; i++) if (!used[i]) perm.Push(i);	// released slots' first, then the grid
			t.Permute(perm);
		}
	}

	// Tool t's unit k wore out (more of them left): it's gone. On a hotbar slot, the first
	// one from the grid takes its place, or with none there the slot empties.
	void ToolUnitGone(SurvWeapon t, int k)
	{
		t.SyncUnits();
		Name cn = t.GetClassName();
		Array<int> slots;
		for (int s = 0; s < hotbar.Size(); s++) if (hotbar[s] == cn) slots.Push(s);
		int h = min(slots.Size(), t.units.Size());
		if (k < h && t.units.Size() > h)
		{
			t.units[k] = t.units[h];		// the grid's first fills the slot
			t.units.Delete(h);
		}
		else
		{
			if (k < h) hotbar[slots[k]] = 'None';
			t.units.Delete(k);
			if (k < h || k >= t.units.Size()) t.activeUnit = 0;
		}
		t.Amount--;
		t.SyncUnits();
	}

	// Which of its kind a hotbar slot's tool is (its index in SurvWeapon.units).
	clearscope int SlotUnit(int slot) const
	{
		let cls = HotbarClass(slot);
		if (!cls) return -1;
		int k = 0;
		for (int i = 0; i < slot; i++) if (HotbarClass(i) == cls) k++;
		return k;
	}

	// The tool chosen from a hotbar slot is the one in hand.
	void ChooseToolFromSlot(int slot)
	{
		let cls = HotbarClass(slot);
		let t = cls ? SurvWeapon(FindInventory(cls)) : null;
		if (t) t.activeUnit = clamp(SlotUnit(slot), 0, max(0, t.Amount - 1));
	}

	// Slots whose item ran out (eaten, crafted with, stored) become empty.
	// --- attachment slot (attachments.zs) -------------------------------------------

	clearscope class<SurvAttachment> AttachedClass() const
	{
		if (attachedName == 'None') return null;
		String n = attachedName;
		class<SurvAttachment> cls = n;
		return cls;
	}

	// the equipped attachment (the class's item in the inventory), or null
	clearscope SurvAttachment Attachment() const
	{
		let cls = AttachedClass();
		return cls ? SurvAttachment(FindInventory(cls)) : null;
	}

	// Equip one of `cls` from the grid (null = take the equipped one off, back into the grid).
	// The one it replaces goes back into the grid; refused if that doesn't fit.
	void SetAttachment(class<SurvAttachment> cls)
	{
		if (cls && SurvInvUtil.GridAmount(self, FindInventory(cls)) <= 0) return;	// none in the grid
		let old = Attachment();
		if (cls && old && old.GetClass() == cls) return;
		Name before = attachedName;
		int used = SurvInvUtil.BlocksUsed(self);
		attachedName = cls ? cls.GetClassName() : 'None';
		if (SurvInvUtil.BlocksUsed(self) > max(used, SurvInvUtil.Capacity(self)))
		{
			attachedName = before;
			Notify("\cgNo room in your inventory for that.");
			return;
		}
		if (old) old.Detached(self);
		let att = Attachment();
		if (att) att.Attached(self);
		int maxHp = GetMaxHealth(true);
		if (health > maxHp) A_SetHealth(maxHp);		// a max health boost taken off
		A_StartSound("surv/pickup", CHAN_ITEM, CHANF_UI);
	}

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

	// unit: for a tool, which of its kind (SurvWeapon.units) the dragged block is: it goes.
	void DropFromGrid(class<Inventory> cls, int amount, int unit = -1)
	{
		let item = FindInventory(cls);
		if (!item || !SurvInvUtil.IsShown(item)) return;
		let tool = SurvWeapon(item);
		if (tool && unit >= 0) tool.MoveUnitToEnd(unit);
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
		if (SurvInvUtil.BlocksUsed(self) > SurvInvUtil.Capacity(self))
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
		Array<Name> oldHot;
		oldHot.Copy(hotbar);
		Name t = hotbar[a];
		hotbar[a] = hotbar[b];
		hotbar[b] = t;
		Array<int> from;
		for (int i = 0; i < hotbar.Size(); i++) from.Push(i == a ? b : i == b ? a : i);
		ReorderToolUnits(oldHot, from);
	}

	// Key 1-9 / clicking a hotbar slot: select the weapon or use the item.
	void UseHotbar(int slot)
	{
		if (slot >= 0 && slot < HOTBAR_SLOTS) hotbarSelection = slot;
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
		if (item is "Weapon")
		{
			ChooseToolFromSlot(slot);
			A_SelectWeapon((class<Weapon>)(cls));
		}
		else if (SurvInvUtil.IsUsable(item)) UseInventory(item);
	}

	// Mouse-wheel selection advances through every slot, including empty ones.
	// Weapons are equipped, placeables enter placement mode, and other items are
	// only highlighted without being consumed.
	void CycleHotbar(int direction)
	{
		if (direction == 0) return;
		int current = hotbarSelection;
		if (current < 0 || current >= HOTBAR_SLOTS)
			current = direction > 0 ? HOTBAR_SLOTS - 1 : 0;
		hotbarSelection = (current + (direction > 0 ? 1 : -1) + HOTBAR_SLOTS) % HOTBAR_SLOTS;

		let cls = HotbarClass(hotbarSelection);
		let item = cls ? FindInventory(cls) : null;
		if (item is "Weapon")
		{
			ChooseToolFromSlot(hotbarSelection);
			A_SelectWeapon((class<Weapon>)(cls));
		}
		else if (item is "SurvPlaceableItem") UseInventory(item);
		else if (!item) UnequipWeapon();
	}

	// Lower the current weapon without choosing another one.
	void UnequipWeapon()
	{
		if (!player) return;
		player.PendingWeapon = null;
		if (player.ReadyWeapon) DropWeapon();
	}

	// The engine's "slot N" command (keys 1-9) asks this which weapon to switch to.
	// Here the keys mean hotbar slots: weapons are returned (the engine selects
	// them), anything else is used through a network event.
	override Weapon PickWeapon(int slot, bool checkammo)
	{
		int selected = slot - 1;
		if (selected < 0 || selected >= HOTBAR_SLOTS) return player.ReadyWeapon;
		hotbarSelection = selected;
		let cls = HotbarClass(selected);
		if (cls)
		{
			let w = Weapon(FindInventory(cls));
			if (w)
			{
				StopPlacing();
				ChooseToolFromSlot(selected);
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
		if (SurvInvUtil.PlayerRoomFor(self, (class<Inventory>)(item.GetClass())) >= item.Amount) return true;
		if (level.time >= nextFullMessage)
		{
			Notify("\cgNo room in your inventory for " .. item.GetTag() .. ".");
			nextFullMessage = level.time + TICRATE * 2;
		}
		return false;
	}

	// The open crafting table, or null if it's gone or out of reach.
	clearscope SurvCraftingTableBase ReachableTable() const
	{
		if (!openTable || health <= 0) return null;
		if (openTable == handCraft) return openTable;	// crafting by hand: always in reach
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

	// The NPC being talked to, or null if out of reach.
	clearscope SurvNPC ReachableNPC() const
	{
		if (!openNPC || openNPC.dead || health <= 0) return null;
		if (Distance2D(openNPC) > openNPC.radius + radius + CONTAINER_REACH) return null;
		return openNPC;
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

	// Max health = the Player Settings "Starting health" (SurvWorldConfig; 100 by default): what
	// food, medkits and the start fill up to.
	override int GetMaxHealth(bool withupgrades) const
	{
		int ret = SurvWorldConfig.StartHealth();
		let att = Attachment();
		if (att) ret += att.maxHealthBonus;
		if (withupgrades) ret += stamina + BonusHealth;
		return ret;
	}

	// A new game's first tic (the pawn travels through the hub and is saved, so once per game):
	// the Player Settings start. StartItem gives the default food / water; this sets the
	// amounts chosen (0 takes them away) and the starting health (also the max: GetMaxHealth).
	void ApplyStart()
	{
		startApplied = true;
		A_SetHealth(SurvWorldConfig.StartHealth());
		A_SetInventory("SurvCannedFood", SurvWorldConfig.StartFood());
		A_SetInventory("SurvCleanWater", SurvWorldConfig.StartWater());
	}

	override void CalcHeight()
	{
		Super.CalcHeight();
		if (introCam && player) player.viewz = pos.z + introEye;
		else if (sitBlend > 0 && player)
		{
			double t = sitBlend * sitBlend * (3 - 2 * sitBlend);
			player.viewz += (pos.z + SurvSeat.SIT_EYE - player.viewz) * t;
		}
	}

	// --- sitting ---------------------------------------------------------------------

	const SIT_EASE = 1. / 8;		// sitBlend per tic

	void SitOn(SurvSeat c)
	{
		if (!c || seated) return;
		StopPlacing();
		seated = true;
		seat = c;
		seatTic = level.maptime;
		seatUseUp = false;
		c.sitter = self;
		c.bSolid = false;		// the player stands inside its box meanwhile
		SetOrigin((c.pos.xy, c.floorz), true);
		vel = (0, 0, 0);
		angle = c.angle;
		A_StartSound("surv/creak", CHAN_BODY, CHANF_DEFAULT, 0.5);
		if (!sitHinted) Notify("You sit down. Move, jump or use to get up.");
		sitHinted = true;
	}

	// Gets up: in front of the chair, else to its left, right or back, wherever there's room.
	// Stays seated if there's none.
	void StandUp()
	{
		let c = seat;
		if (!c || c.health <= 0)
		{
			LeaveSeat();
			return;
		}
		double d = c.radius + radius + 2;
		static const double turns[] = { 0, 90, -90, 180 };
		for (int i = 0; i < 4; i++)
		{
			double a = c.angle + turns[i];
			FLineTraceData t;		// no wall between the seat and the spot
			if (LineTrace(a, d + radius, 0, TRF_THRUACTORS, 20, data: t) && t.HitType != TRACE_HitNone) continue;
			if (TryMove(c.pos.xy + AngleToVector(a, d), 1))
			{
				LeaveSeat();
				return;
			}
		}
		Notify("\cgNo room to get up.");
	}

	void LeaveSeat()
	{
		if (seat)
		{
			seat.sitter = null;
			if (seat.health > 0) seat.bSolid = true;
		}
		seat = null;
		seated = false;
	}

	// Every tic while seated: held on the seat; moving, jumping or using again gets up.
	void UpdateSeat()
	{
		if (seated && (!seat || seat.health <= 0)) LeaveSeat();	// the chair is gone
		sitBlend = clamp(sitBlend + (seated ? SIT_EASE : -SIT_EASE), 0., 1.);
		if (!seated || !player) return;
		int buttons = player.cmd.buttons;
		if (!(buttons & BT_USE)) seatUseUp = true;
		bool wantsUp = player.cmd.forwardmove || player.cmd.sidemove || (buttons & BT_JUMP)
			|| (seatUseUp && (buttons & BT_USE));
		if (wantsUp && level.maptime > seatTic + 4)
		{
			StandUp();
			if (!seated) return;
		}
		SetOrigin((seat.pos.xy, pos.z), true);
		vel.xy = (0, 0);
	}

	// Takes the weapon (hand, flash, overlays) out of view for a conversation. The talk screen
	// pauses the game, so the first tic after it brings the weapon back (Tick -> ShowWeapon).
	void HideWeapon()
	{
		if (!player) return;
		hiddenTic = level.maptime;
		SpriteID none = GetSpriteIndex('TNT1');
		for (let psp = player.psprites; psp; psp = psp.Next)
		{
			if (psp.Sprite == none) continue;
			int i = hiddenLayer.Find(psp.ID);
			if (i == hiddenLayer.Size())
			{
				hiddenLayer.Push(psp.ID);
				hiddenSprite.Push(0);
				hiddenFrame.Push(0);
			}
			hiddenSprite[i] = int(psp.Sprite);
			hiddenFrame[i] = psp.Frame;
			psp.Sprite = none;
			psp.Frame = 0;
		}
	}

	void ShowWeapon()
	{
		SpriteID none = GetSpriteIndex('TNT1');
		for (int i = 0; i < hiddenLayer.Size(); i++)
		{
			let psp = player.FindPSprite(hiddenLayer[i]);
			if (!psp || psp.Sprite != none) continue;	// it has moved on to another image
			psp.Sprite = SpriteID(hiddenSprite[i]);
			psp.Frame = hiddenFrame[i];
		}
		hiddenLayer.Clear();
		hiddenSprite.Clear();
		hiddenFrame.Clear();
	}

	// Nothing an NPC causes hurts a player: its shots, or the blast of something it shot (the shooter is the blast's source).
	override int DamageMobj(Actor inflictor, Actor source, int damage, Name mod, int flags, double angle)
	{
		if (source is "SurvNPC" || inflictor is "SurvNPC") return 0;
		return Super.DamageMobj(inflictor, source, damage, mod, flags, angle);
	}

	override void Tick()
	{
		Super.Tick();
		if (hiddenLayer.Size() && player && player.mo == self)
		{
			if (SurvMarineScene.Playing() || SurvGroupTalk.Holds()) HideWeapon();	// it fades in on the conversation
			else if (level.maptime > hiddenTic) ShowWeapon();
		}
		// Voodoo dolls and dead players don't get hungry.
		if (player && player.mo == self && health <= 0) StopPlacing();
		if (!player || player.mo != self || health <= 0) return;

		if (!staminaInitialized)
		{
			runStamina = STAMINA_MAX;
			staminaExhausted = false;
			staminaInitialized = true;
		}
		if (!startApplied) ApplyStart();
		if (learnedPending.Size() && !openTable && !openMachine) AnnounceLearned();	// learned without a screen that announces it
		if (SurvMarineScene.Playing() || SurvMarineScene.TimeStopped()) return;	// a cutscene or group talk: no hunger or thirst
		ClearEmptyHotbarSlots();
		let att = Attachment();
		if (!att && attachedName != 'None') attachedName = 'None';	// it's gone (taken away, used up)
		if (att) att.AttachedTick(self);
		UpdateLoose();
		UpdatePlacement();
		UpdateSeat();
		UpdateStamina();
		double hungerMult = att ? att.hungerMult : 1.;
		double thirstMult = att ? att.thirstMult : 1.;
		hunger = max(0., hunger - hungerMult * STAT_MAX / (SurvWorldConfig.HungerSeconds() * TICRATE));
		thirst = max(0., thirst - thirstMult * STAT_MAX / (SurvWorldConfig.ThirstSeconds() * TICRATE));
		CheckWarnings();

		if ((hunger <= 0 || thirst <= 0) && level.time % STARVE_INTERVAL == 0)
		{
			DamageMobj(null, null, STARVE_DAMAGE, thirst <= 0 ? 'Dehydration' : 'Starvation', DMG_NO_ARMOR);
		}

		if (level.time % 4 == 0) UpdateLookPrompt();
		// use pressed with the view on an acid puddle: fill a bottle (the engine's use reaches no NOBLOCKMAP actor)
		if (lookPuddle && !seated && PlacingClass() == null && (player.cmd.buttons & BT_USE) && !(player.oldbuttons & BT_USE))
		{
			let pud = lookPuddle;
			lookPuddle = null;
			pud.Collect(self);
			UpdateLookPrompt();
		}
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

	// Running drains stamina; walking, standing still and sitting recover it at
	// progressively faster rates. Exhaustion stays active until 25% is restored.
	void UpdateStamina()
	{
		bool moving = player.cmd.forwardmove != 0 || player.cmd.sidemove != 0;
		bool running = moving && (player.cmd.buttons & BT_SPEED) && !seated;
		if (seated) runStamina += STAMINA_SEATED_RECHARGE / TICRATE;
		else if (staminaExhausted)
			runStamina += (moving ? STAMINA_WALK_RECHARGE : STAMINA_REST_RECHARGE) / TICRATE;
		else if (running) runStamina -= STAMINA_RUN_DRAIN / TICRATE;
		else if (moving) runStamina += STAMINA_WALK_RECHARGE / TICRATE;
		else runStamina += STAMINA_REST_RECHARGE / TICRATE;

		runStamina = clamp(runStamina, 0., STAMINA_MAX);
		if (runStamina <= 0.) staminaExhausted = true;
		else if (staminaExhausted && runStamina >= STAMINA_RECOVERY) staminaExhausted = false;
	}

	override double, double TweakSpeeds(double forward, double side)
	{
		if (staminaExhausted)
		{
			forward = clamp(forward, -gameinfo.normforwardmove[0] * 256, gameinfo.normforwardmove[0] * 256);
			side = clamp(side, -gameinfo.normsidemove[0] * 256, gameinfo.normsidemove[0] * 256);
		}
		[forward, side] = Super.TweakSpeeds(forward, side);
		if (hunger < WEAK_LEVEL || thirst < WEAK_LEVEL)
		{
			forward *= WEAK_SPEED;
			side *= WEAK_SPEED;
		}
		if (staminaExhausted)
		{
			forward *= STAMINA_EXHAUSTED_SPEED;
			side *= STAMINA_EXHAUSTED_SPEED;
		}
		return forward, side;
	}

	void UpdateLookPrompt()
	{
		lookPrompt = "";
		lookPuddle = null;
		FLineTraceData t;
		bool hit = LineTrace(angle, UseRange + 16, pitch, TRF_ALLACTORS, player.viewz - pos.z, data: t);
		if (hit && t.HitType == TRACE_HitFloor)	// looking down at the floor: an acid puddle there?
		{
			lookPuddle = SurvAcidPuddle.At(t.HitLocation);
			if (lookPuddle) lookPrompt = lookPuddle.GetPrompt(self);
		}
		if (hit && t.HitType == TRACE_HitActor)
		{
			let blocker = SurvTruckBlocker(t.HitActor);	// a truck's rear: its supply box; the generator
			let c = SurvContainer(blocker ? blocker.proxy : t.HitActor);
			let sw = SurvExitSwitch(t.HitActor);
			let door = SurvBlastDoor(t.HitActor);
			let pipe = SurvWallPipe(t.HitActor);
			let table = SurvCraftingTableBase(t.HitActor);
			let fixture = SurvDeadFixture(blocker ? blocker.proxy : t.HitActor);
			let machine = SurvMachine(blocker ? blocker.proxy : t.HitActor);
			let sdoor = SurvSwingDoor(blocker ? blocker.proxy : t.HitActor);
			let npc = SurvNPC(t.HitActor);
			let chair = SurvSeat(t.HitActor);
			if (c) lookPrompt = c.GetPrompt();
			else if (npc) lookPrompt = npc.GetPrompt();
			else if (sdoor) lookPrompt = sdoor.GetPrompt();
			else if (machine) lookPrompt = machine.GetPrompt();
			else if (fixture) lookPrompt = fixture.GetPrompt();
			else if (pipe) lookPrompt = pipe.GetPrompt();
			else if (table) lookPrompt = table.GetPrompt();
			else if (sw) lookPrompt = sw.GetPrompt(self);
			else if (door) lookPrompt = door.GetPrompt();
			else if (chair) lookPrompt = chair.GetPrompt();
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
			double hw = SurvWideProp.HalfWidthOf(pdef) - r;		// a long prop: its ends need room too
			Vector3 mid = placeGhost.pos;
			for (int side = -1; ok && hw > 0 && side <= 1; side += 2)
			{
				Vector2 end = mid.xy + (cos(placeGhost.angle - 90), sin(placeGhost.angle - 90)) * (hw * side);
				FLineTraceData e;		// no wall between its middle and its end
				placeGhost.LineTrace(placeGhost.angle - 90 * side, hw + r, 0, TRF_THRUACTORS, PLACE_MAX_STEP + 4, data: e);
				placeGhost.SetOrigin((end, mid.z), false);
				ok = e.HitType != TRACE_HitWall && placeGhost.TestMobjLocation() && placeGhost.floorz == mid.z;
			}
			placeGhost.SetOrigin(mid, false);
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
		let prop = SurvProp(a);
		if (prop) prop.placedByPlayer = true;
		let container = SurvContainer(a);
		if (container)
		{
			container.placedByPlayer = true;
			container.StartEmpty();
		}
		a.A_StartSound("plats/pt1_stop", CHAN_BODY);
		Notify(a.GetTag() .. " placed.");
		TakeInventory(cls, 1);
		StopPlacing();
	}

	override void PreTravelled()
	{
		StopPlacing();		// the ghost belongs to the map being left
		LeaveSeat();		// so does the chair
		sitBlend = 0;
		if (handCraft) handCraft.Destroy();	// so does this
		handCraft = null;
		openTable = null;
		Super.PreTravelled();
		cameFrom = level.MapName;
	}

	// Message at the top centre of the screen (SurvStatusBar.ProcessNotify), only for this player.
	void Notify(String msg)
	{
		if (PlayerNumber() == consoleplayer) Console.Printf("%s", msg);
	}
}
