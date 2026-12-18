// Inventory rules shared by play and UI code.
//
// The survivor has SurvWorldConfig.InvBlocks() inventory blocks (Player Settings, 24 by default). Each item type
// fills blocks of up to StackSize() items (12 scrap with a stack size of 10 =
// 2 blocks). Each ammo type always takes exactly one block. Containers work the
// same way with SurvContainer.BLOCKS.
//
// Hotbar slots are extra storage: a slot holding an item class stores up to one
// block of it (StackSize; a weapon is one block). Slots fill first, in order, and
// whatever is left is in the inventory grid. Nothing is stored twice: the slot
// contents are worked out from the slot assignments and the item's amount.
//
// Right-clicking a stacked block in a grid splits one item off into a block of its
// own: SurvivorPlayer keeps a count of such singles per class (LooseCount), and they
// take a block each.

class SurvInvUtil
{
	const BIG_STACK = 1000000;

	// --- which items appear in the grids ---------------------------------------

	// Food and water aren't in the inventory grid and take no blocks: they have
	// their own box on the HUD (drink key), no carry limit.
	static clearscope bool IsSupply(readonly<Inventory> item)
	{
		return item is "SurvCleanWater";
	}

	static clearscope bool IsShown(readonly<Inventory> item)
	{
		if (!item || item.Amount <= 0 || IsSupply(item) || !IconFor((class<Inventory>)(item.GetClass())).IsValid()) return false;
		return item is "SurvResource" || item is "SurvConsumable" || item is "Ammo" || item is "Key" || item is "Weapon"
			|| item is "SurvBarricadeKit" || item is "SurvPlaceableItem" || item is "SurvAttachment";
	}

	static clearscope bool IsUsable(readonly<Inventory> item)
	{
		return item is "SurvConsumable" || item is "SurvBarricadeKit" || item is "SurvPlaceableItem";
	}

	// What can go on the hotbar (keys 1-9): weapons and usable items.
	static clearscope bool CanHotbar(readonly<Inventory> item)
	{
		return item is "Weapon" || IsUsable(item);
	}

	// Grid / HUD icon: the item's Icon, or for weapons without one, their pickup sprite.
	static clearscope TextureID IconFor(class<Inventory> cls)
	{
		TextureID none;
		if (!cls) return none;
		let def = GetDefaultByType(cls);
		if (def.Icon.IsValid()) return def.Icon;
		if (def is "Weapon" && def.SpawnState)
		{
			TextureID tex;
			bool flip;
			Vector2 scale;
			[tex, flip, scale] = def.SpawnState.GetSpriteTexture(0);
			return tex;
		}
		return none;
	}

	// Sort order: materials, consumables, tools, ammo, keys.
	static clearscope int Category(readonly<Inventory> item)
	{
		if (item is "SurvResource") return 0;
		if (item is "SurvConsumable") return 1;
		if (item is "Ammo") return 3;
		if (item is "Key") return 4;
		return 2;
	}

	static clearscope bool SortsBefore(readonly<Inventory> a, readonly<Inventory> b)
	{
		int ca = Category(a);
		int cb = Category(b);
		if (ca != cb) return ca < cb;
		return a.GetTag().CompareNoCase(b.GetTag()) < 0;
	}

	// The actor's displayable items in a stable order.
	static clearscope void Collect(Actor owner, out Array<Inventory> list)
	{
		list.Clear();
		if (!owner) return;
		for (let it = owner.Inv; it; it = it.Inv)
		{
			if (!IsShown(it) || GridAmount(owner, it) <= 0) continue;
			int pos = list.Size();
			while (pos > 0 && SortsBefore(it, list[pos - 1])) pos--;
			list.Insert(pos, it);
		}
	}

	// The player's inventory blocks: the Player Settings size plus the equipped attachment's
	// bonus (SurvAttachment.InvBlockBonus: the backpack).
	static clearscope int Capacity(Actor p)
	{
		int n = SurvWorldConfig.InvBlocks();
		let sp = SurvivorPlayer(p);
		let att = sp ? sp.Attachment() : null;
		if (att) n += att.invBlockBonus;
		return max(1, n);
	}

	static clearscope String Describe(readonly<Inventory> item, bool includePlacementInstructions = true)
	{
		let c = SurvConsumable(item);
		if (c)
		{
			String s = "";
			if (c.hungerGain > 0) s = s .. "+" .. c.hungerGain .. " food  ";
			if (c.thirstGain > 0) s = s .. "+" .. c.thirstGain .. " water  ";
			if (c.healAmount > 0) s = s .. "+" .. c.healAmount .. " health  ";
			if (c.sickChance > 0) s = s .. "(" .. c.sickChance .. "% chance to make you sick)";
			if (c.cooksInto) s = s .. "(cook it in a microwave)";
			return s;
		}
		let res = SurvResource(item);
		if (res) return res.desc.Length() ? res.desc : "Crafting material.";
		let att = SurvAttachment(item);
		if (att) return att.Description();
		if (item is "SurvBarricadeKit") return "Places a barricade in front of you.";
		let placeable = SurvPlaceableItem(item);
		if (placeable && !includePlacementInstructions) return placeable.itemDescription;
		if (placeable) return placeable.itemDescription.Length()
			? placeable.itemDescription .. " Put it on the hotbar to place it. Wheel: rotate."
			: "Put it on the hotbar to place it. Wheel: rotate.";
		if (item is "Ammo") return "Ammunition.";
		if (item is "SurvWeapon") return "Melee weapon / tool.";
		if (item is "Weapon") return "Weapon.";
		if (item is "Key") return "Opens locked doors.";
		return "";
	}

	// --- blocks and stacking -------------------------------------------------------

	// How many of this item fit in one block.
	static clearscope int StackSize(class<Inventory> cls)
	{
		if (!cls) return 1;
		let def = GetDefaultByType(cls);
		// every item that stacks at all (its own StackSize > 1) stacks to the World Settings
		// "Stack size" (SurvWorldConfig.ItemsPerBlock, 15 by default); StackSize 1 stays one per block
		let res = SurvResource(def);
		if (res) return res.stackSize > 1 ? SurvWorldConfig.ItemsPerBlock() : 1;
		let con = SurvConsumable(def);
		if (con) return con.stackSize > 1 ? SurvWorldConfig.ItemsPerBlock() : 1;
		let kit = SurvBarricadeKit(def);
		if (kit) return kit.stackSize > 1 ? SurvWorldConfig.ItemsPerBlock() : 1;
		let pl = SurvPlaceableItem(def);
		if (pl) return max(1, pl.stackSize);
		if (def is "Ammo") return BIG_STACK;
		if (def is "Weapon" || def is "SurvAttachment") return 1;		// one block each, however many are held
		return max(1, def.MaxAmount);
	}

	static clearscope int BlocksFor(class<Inventory> cls, int amount)
	{
		if (amount <= 0) return 0;
		int stack = StackSize(cls);
		return (amount + stack - 1) / stack;
	}

	// Of a player's `gridAmount` grid items of this class, how many sit in single-item
	// blocks split off a stack (SurvivorPlayer.SplitOne).
	static clearscope int LooseIn(Actor owner, class<Inventory> cls, int gridAmount)
	{
		let sp = SurvivorPlayer(owner);
		return sp ? clamp(sp.LooseCount(cls), 0, gridAmount) : 0;
	}

	// Blocks the grid items of a class fill: full stacks, the rest, and split-off singles.
	static clearscope int GridBlocksFor(Actor owner, class<Inventory> cls, int gridAmount)
	{
		int loose = LooseIn(owner, cls, gridAmount);
		return loose + BlocksFor(cls, gridAmount - loose);
	}

	static clearscope int BlocksUsed(Actor owner)
	{
		if (!owner) return 0;
		int used = 0;
		for (let it = owner.Inv; it; it = it.Inv)
		{
			if (IsShown(it)) used += GridBlocksFor(owner, (class<Inventory>)(it.GetClass()), GridAmount(owner, it));
		}
		return used;
	}

	// How many more fit, given what's held, the stack size, the item's cap and free blocks.
	static clearscope int RoomIn(int have, int stack, int maxAmount, int freeBlocks)
	{
		int partial = (have % stack == 0) ? 0 : stack - have % stack;
		int room = partial + max(0, freeBlocks) * stack;
		return max(0, min(room, maxAmount - have));
	}

	// How many more of this item the player can carry (hotbar slots holding it,
	// free inventory blocks and the item cap).
	static clearscope int PlayerRoomFor(Actor p, class<Inventory> cls)
	{
		if (!p || !cls) return 0;
		let item = p.FindInventory(cls);
		int have = item ? item.Amount : 0;
		int maxAmount = item ? item.MaxAmount : GetDefaultByType(cls).MaxAmount;
		let sp = SurvivorPlayer(p);
		if (!sp || !IsShown(GetDefaultByType(cls))) return max(0, maxAmount - have);
		int stack = StackSize(cls);
		int hotCap = HotbarSlotsFor(p, cls) * stack;
		int grid = item ? GridAmount(p, item) : 0;	// leaves out the hotbar's and the attachment slot's
		// new items go onto the stacks, not the split-off singles
		int room = max(0, hotCap - have)
			+ RoomIn(grid - LooseIn(p, cls, grid), stack, int.Max, Capacity(p) - BlocksUsed(p));
		// a new weapon goes straight to a free hotbar slot (SurvivorPlayer.HasReceived)
		if (have == 0 && GetDefaultByType(cls) is "Weapon" && sp.hotbar.Find('None') < sp.hotbar.Size()) room = max(room, 1);
		return max(0, min(room, maxAmount - have));
	}

	// --- hotbar storage ----------------------------------------------------------

	// How many of its item hotbar slot `slot` (0-8) holds.
	static clearscope int HotbarAmount(Actor owner, int slot)
	{
		let sp = SurvivorPlayer(owner);
		let cls = sp ? sp.HotbarClass(slot) : null;
		if (!cls) return 0;
		int stack = StackSize(cls);
		int left = owner.CountInv(cls);
		for (int i = 0; i < slot; i++) if (sp.HotbarClass(i) == cls) left -= stack;
		return clamp(left, 0, stack);
	}

	static clearscope int HotbarSlotsFor(Actor owner, class<Inventory> cls)
	{
		let sp = SurvivorPlayer(owner);
		int n = 0;
		for (int i = 0; sp && i < SurvivorPlayer.HOTBAR_SLOTS; i++) if (sp.HotbarClass(i) == cls) n++;
		return n;
	}

	// How many of this item are in the inventory grid (not stored on the hotbar).
	static clearscope int GridAmount(Actor owner, readonly<Inventory> item)
	{
		if (!item) return 0;
		class<Inventory> cls = item.GetClass();
		int hotCap = HotbarSlotsFor(owner, cls) * StackSize(cls);
		let sp = SurvivorPlayer(owner);
		if (sp && sp.AttachedClass() == cls) hotCap += 1;	// the one in the attachment slot
		return max(0, item.Amount - hotCap);
	}

	// Display name of the first key bound to a console command ("I"), or "".
	static ui String KeyFor(String command)
	{
		int k1, k2;
		[k1, k2] = Bindings.GetKeysForCommand(command);
		if (!k1) return "";
		String keyName = KeyBindings.NameKeys(k1, 0, false);
		return keyName.Filter();
	}
}
