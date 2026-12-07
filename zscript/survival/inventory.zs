// Inventory rules shared by play and UI code.
//
// The survivor has SurvivorPlayer.INV_BLOCKS inventory blocks. Each item type
// fills blocks of up to StackSize() items (12 scrap with a stack size of 10 =
// 2 blocks). Each ammo type always takes exactly one block. Containers work the
// same way with SurvContainer.BLOCKS.

class SurvInvUtil
{
	const BIG_STACK = 1000000;

	// --- which items appear in the grids ---------------------------------------

	static clearscope bool IsShown(readonly<Inventory> item)
	{
		if (!item || item.Amount <= 0 || !item.Icon.IsValid()) return false;
		return item is "SurvResource" || item is "SurvConsumable" || item is "Ammo"
			|| item is "Key" || item.bInvBar;
	}

	static clearscope bool IsUsable(readonly<Inventory> item)
	{
		return item is "SurvConsumable" || item is "SurvBarricadeKit";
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
			if (!IsShown(it)) continue;
			int pos = list.Size();
			while (pos > 0 && SortsBefore(it, list[pos - 1])) pos--;
			list.Insert(pos, it);
		}
	}

	static clearscope String Describe(readonly<Inventory> item)
	{
		let c = SurvConsumable(item);
		if (c)
		{
			String s = "";
			if (c.hungerGain > 0) s = s .. "+" .. c.hungerGain .. " food  ";
			if (c.thirstGain > 0) s = s .. "+" .. c.thirstGain .. " water  ";
			if (c.healAmount > 0) s = s .. "+" .. c.healAmount .. " health  ";
			if (c.sickChance > 0) s = s .. "(" .. c.sickChance .. "% chance to make you sick)";
			return s;
		}
		if (item is "SurvResource") return "Crafting material.";
		if (item is "SurvBarricadeKit") return "Places a barricade in front of you.";
		if (item is "Ammo") return "Ammunition.";
		if (item is "Key") return "Opens locked doors.";
		return "";
	}

	// --- blocks and stacking -------------------------------------------------------

	// How many of this item fit in one block.
	static clearscope int StackSize(class<Inventory> cls)
	{
		if (!cls) return 1;
		let def = GetDefaultByType(cls);
		let res = SurvResource(def);
		if (res) return max(1, res.stackSize);
		let con = SurvConsumable(def);
		if (con) return max(1, con.stackSize);
		let kit = SurvBarricadeKit(def);
		if (kit) return max(1, kit.stackSize);
		if (def is "Ammo") return BIG_STACK;
		return max(1, def.MaxAmount);
	}

	static clearscope int BlocksFor(class<Inventory> cls, int amount)
	{
		if (amount <= 0) return 0;
		int stack = StackSize(cls);
		return (amount + stack - 1) / stack;
	}

	static clearscope int BlocksUsed(Actor owner)
	{
		if (!owner) return 0;
		int used = 0;
		for (let it = owner.Inv; it; it = it.Inv)
		{
			if (IsShown(it)) used += BlocksFor((class<Inventory>)(it.GetClass()), it.Amount);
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

	// How many more of this item the player can carry (blocks and item cap).
	static clearscope int PlayerRoomFor(Actor p, class<Inventory> cls)
	{
		if (!p || !cls) return 0;
		let item = p.FindInventory(cls);
		int have = item ? item.Amount : 0;
		int maxAmount = item ? item.MaxAmount : GetDefaultByType(cls).MaxAmount;
		if (!(p is "SurvivorPlayer") || !IsShown(GetDefaultByType(cls))) return max(0, maxAmount - have);
		return RoomIn(have, StackSize(cls), maxAmount, SurvivorPlayer.INV_BLOCKS - BlocksUsed(p));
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
