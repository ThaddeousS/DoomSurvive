// Placeable props built by crafting (crafting table, more later).
//
// The item sits in the inventory / on the hotbar. Using it (hotbar key, or Enter
// on the inventory screen) starts placement mode on the player (SurvivorPlayer.
// StartPlacing): a ghost of the prop follows the crosshair, green where it fits,
// red where it doesn't, with an arrow on the floor showing which way it faces.
// Mouse wheel rotates it, the attack button places it, alt attack (or the same
// hotbar key again) cancels. The input is caught in SurvEvents.InputProcess.

class SurvPlaceableItem : Inventory
{
	class<Actor> placeClass;	// what gets built
	class<Actor> ghostClass;	// its placement ghost (tinted model + facing arrow)
	int stackSize;			// items per inventory block

	property PlaceClass: placeClass;
	property GhostClass: ghostClass;
	property StackSize: stackSize;

	Default
	{
		Inventory.Amount 1;
		Inventory.MaxAmount 999;	// the real limit is inventory blocks
		Inventory.InterHubAmount 999;
		SurvPlaceableItem.StackSize 1;
		Inventory.PickupSound "surv/pickup";
	}

	override bool Use(bool pickup)
	{
		let p = SurvivorPlayer(Owner);
		if (pickup || !p) return false;
		p.StartPlacing(GetClass());
		return false;	// only used up once it's actually placed
	}
}

// Follows the crosshair while placing. Not solid, not in the blockmap; the
// player briefly makes it solid to test whether the spot is free.
class SurvPlaceGhost : Actor
{
	Default
	{
		RenderStyle "Translucent";
		Alpha 0.6;
		+NOBLOCKMAP
		+NOGRAVITY
		+NOTELEPORT
		+DONTSPLASH
		+NOTONAUTOMAP
	}
}

// --- crafting table -------------------------------------------------------------

class SurvCraftingTableKit : SurvPlaceableItem
{
	Default
	{
		Tag "Crafting Table";
		Inventory.Icon "SVCIICON";
		Inventory.PickupMessage "Picked up a crafting table (flat-packed).";
		SurvPlaceableItem.PlaceClass "SurvCraftingTable";
		SurvPlaceableItem.GhostClass "SurvCraftingTableGhost";
	}
	States
	{
	Spawn:
		SVCI A -1;
		Stop;
	}
}

class SurvCraftingTableGhost : SurvPlaceGhost
{
	States
	{
	Spawn:		// frame A = fits (green), B = blocked (red); set by the player
		SVCG A -1;
		Stop;
	}
}

// A workbench with BLOCKS item blocks on it. Using it opens SurvTableMenu (its blocks and
// result slot beside the player's inventory). Whatever recipe the items on it match
// (SurvData.MatchRecipe: exactly the recipe's item types, each amount at least the
// recipe's) shows in the result slot; a match the player doesn't know yet teaches it.
// Taking the result makes as many as the items allow; what's left over stays on the
// table. Recipes marked "table" in recipes.txt are only made here.
class SurvCraftingTable : Actor
{
	mixin SurvWearStore;

	const BLOCKS = 8;

	Array<class<Inventory> > contentClass;
	Array<int> contentAmount;

	Default
	{
		Tag "Crafting Table";
		Radius 22;
		Height 34;
		Mass 100000;
		+SOLID
		+DONTTHRUST
		+NOBLOOD
		+NOTAUTOAIMED
	}
	States
	{
	Spawn:
		SVCT A -1;
		Stop;
	}

	clearscope String GetPrompt() const
	{
		return "Use " .. GetTag();
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p) return false;
		LearnOwnKit(p);
		p.openTable = self;
		if (p.PlayerNumber() == consoleplayer) Menu.SetMenu('SurvTableMenu');
		return true;
	}

	clearscope int BlocksUsed() const
	{
		int used = 0;
		for (int i = 0; i < contentClass.Size(); i++) used += SurvInvUtil.BlocksFor(contentClass[i], contentAmount[i]);
		return used;
	}

	clearscope int RoomFor(class<Inventory> cls) const
	{
		int idx = contentClass.Find(cls);
		int have = idx < contentClass.Size() ? contentAmount[idx] : 0;
		return SurvInvUtil.RoomIn(have, SurvInvUtil.StackSize(cls), int.Max, BLOCKS - BlocksUsed());
	}

	// The recipe (index into SurvData.recipes) the items on the table make, and how
	// many times; -1 = none.
	clearscope int, int Match() const
	{
		let data = SurvData.Get();
		if (!data) return -1, 0;
		int r, times;
		[r, times] = data.MatchRecipe(contentClass, contentAmount);
		return r, times;
	}

	// Up to 'amount' (0 = all) of an item from the player onto the table.
	int StoreFrom(SurvivorPlayer p, class<Inventory> cls, int amount)
	{
		let item = p.FindInventory(cls);
		if (!item || !SurvInvUtil.IsShown(item)) return 0;
		int n = amount <= 0 ? item.Amount : min(amount, item.Amount);
		n = min(n, RoomFor(cls));
		if (n <= 0)
		{
			p.Notify("\cgThe crafting table is full.");
			return 0;
		}
		KeepWear(p, cls, n);
		p.TakeInventory(cls, n);
		int idx = contentClass.Find(cls);
		if (idx == contentClass.Size())
		{
			contentClass.Push(cls);
			contentAmount.Push(n);
		}
		else contentAmount[idx] += n;
		Discover(p);
		return n;
	}

	// Up to 'amount' (0 = all) of entry 'index' back to the player.
	int TakeTo(SurvivorPlayer p, int index, int amount)
	{
		if (index < 0 || index >= contentClass.Size()) return 0;
		let cls = contentClass[index];
		int n = amount <= 0 ? contentAmount[index] : min(amount, contentAmount[index]);
		n = min(n, SurvInvUtil.PlayerRoomFor(p, cls));
		if (n <= 0)
		{
			p.Notify("\cgNo room in your inventory.");
			return 0;
		}
		contentAmount[index] -= n;
		if (contentAmount[index] <= 0)
		{
			contentClass.Delete(index);
			contentAmount.Delete(index);
		}
		p.GiveInventory(cls, n);
		GiveWear(p, cls, n);
		Discover(p);
		return n;
	}

	// Using a table shows how it's put together: learn the recipe for the kit that builds
	// one (a placeable item whose PlaceClass is this class).
	void LearnOwnKit(SurvivorPlayer p)
	{
		let data = SurvData.Get();
		for (int i = 0; data && i < data.recipes.Size(); i++)
		{
			let r = data.recipes[i];
			let kit = SurvPlaceableItem(GetDefaultByType(r.output));
			if (!kit || !(GetClass() is kit.placeClass) || p.KnowsRecipe(r)) continue;
			p.LearnRecipe(r);
			p.Notify(String.Format("\cdLooking it over, you work out how to build one: %s (%s).", r.OutputName(), r.Describe()));
		}
	}

	// The right combination of an unknown recipe teaches it.
	void Discover(SurvivorPlayer p)
	{
		int r, times;
		[r, times] = Match();
		let data = SurvData.Get();
		if (r < 0 || !data || p.KnowsRecipe(data.recipes[r])) return;
		let rec = data.recipes[r];
		p.LearnRecipe(rec);
		p.Notify(String.Format("\cdYou worked out a recipe: %s (%s).", GetDefaultByType(rec.output).GetTag(), rec.Describe()));
		p.A_StartSound("misc/p_pkup", CHAN_AUTO, CHANF_UI);
	}

	// Makes what the table shows (as many as the items allow); leftovers stay on the table.
	void CraftFor(SurvivorPlayer p)
	{
		int r, times;
		[r, times] = Match();
		let data = SurvData.Get();
		if (r < 0 || !data) return;
		let rec = data.recipes[r];
		if (!p.KnowsRecipe(rec)) return;
		int n = rec.outCount * times;
		if (SurvInvUtil.PlayerRoomFor(p, rec.output) < n)
		{
			p.Notify("\cgNo room in your inventory for " .. n .. " " .. GetDefaultByType(rec.output).GetTag() .. ".");
			return;
		}
		for (int i = 0; i < rec.inItems.Size(); i++)
		{
			int idx = contentClass.Find(rec.inItems[i]);
			if (idx == contentClass.Size()) continue;
			contentAmount[idx] -= rec.inCounts[i] * times;
			if (contentAmount[idx] <= 0)
			{
				contentClass.Delete(idx);
				contentAmount.Delete(idx);
			}
		}
		p.GiveInventory(rec.output, n);
		A_StartSound("surv/craft", CHAN_ITEM);
		p.Notify(String.Format("\cdCrafted %d %s.", n, GetDefaultByType(rec.output).GetTag()));
	}
}
