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
	String itemDescription;		// inventory text describing the placed prop
	int stackSize;			// items per inventory block

	property PlaceClass: placeClass;
	property GhostClass: ghostClass;
	property Description: itemDescription;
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
// a 4x2 visible recipe grid beside the player's inventory). Known recipes with matching inputs
// can be selected in the grid; a match the player doesn't know yet teaches it. Taking
// the held result makes as many as the items allow; what's left over stays on the table.
// Recipes marked "table" in recipes.txt are only made here.
// Breakable (breakable.zs): comes apart into its kit, to be placed again, and spills
// what's on it.
class SurvCraftingTable : Actor
{
	mixin SurvBreakable;
	mixin SurvWearStore;

	const BLOCKS = 8;
	virtual clearscope int BlockCount() const { return BLOCKS; }

	Array<class<Inventory> > contentClass;
	Array<int> contentAmount;
	// what was crafted, waiting in its recipe cell until the player takes it (TakeResult)
	class<Inventory> resultClass;
	int resultAmount;

	Default
	{
		Tag "Crafting Table";
		+SURVCRAFTINGTABLE.BREAKABLE
		+SHOOTABLE
		+NOICEDEATH
		Health 100;
		PainChance 0;
		SurvCraftingTable.Drops "SurvCraftingTableKit 1";
		SurvCraftingTable.DebrisColor "130 92 54";
		SurvCraftingTable.BreakSound "surv/break";
		SurvCraftingTable.CrackFrames "A";
		SurvCraftingTable.CrackStart "B";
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
	Broken:
		TNT1 A 1;
		Stop;
	}

	override void Tick()
	{
		Super.Tick();
		if (bBreakable) UpdateCracks();
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		Array<class<Inventory> > cls;
		Array<int> amt;
		cls.Move(contentClass);
		amt.Move(contentAmount);
		if (resultAmount > 0)	// the crafted result spills too
		{
			cls.Push(resultClass);
			amt.Push(resultAmount);
			resultAmount = 0;
		}
		ParseDrops(BreakDrops(), cls, amt);
		BreakApart(cls, amt);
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
		if (p.PlayerNumber() == consoleplayer) Menu.SetMenu(ScreenMenu());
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
		return SurvInvUtil.RoomIn(have, SurvInvUtil.StackSize(cls), int.Max, BlockCount() - BlocksUsed());
	}

	// The recipe (index into SurvData.recipes) the items on the table make, and how
	// many times; -1 = none.
	virtual clearscope int, int Match() const
	{
		let data = SurvData.Get();
		if (!data) return -1, 0;
		int best = -1, bestTimes = 0;
		for (int i = 0; i < data.recipes.Size(); i++)
		{
			let rec = data.recipes[i];
			if (!CanMake(rec)) continue;
			int k = rec.MatchTimes(contentClass, contentAmount);
			if (k > 0 && (best < 0 || rec.TotalInput() > data.recipes[best].TotalInput()))
			{
				best = i;
				bestTimes = k;
			}
		}
		return best, bestTimes;
	}

	virtual clearscope Name ScreenMenu() const { return 'SurvTableMenu'; }
	virtual String CraftSound() const { return "surv/craft"; }

	virtual clearscope String FullText() const { return "The crafting table is full."; }

	// Up to 'amount' (0 = all) of an item from the player onto the table.
	int StoreFrom(SurvivorPlayer p, class<Inventory> cls, int amount)
	{
		let item = p.FindInventory(cls);
		if (!item || !SurvInvUtil.IsShown(item)) return 0;
		int n = amount <= 0 ? item.Amount : min(amount, item.Amount);
		n = min(n, RoomFor(cls));
		if (n <= 0)
		{
			p.Notify("\cg" .. FullText());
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
			if (!kit || GetClass() != kit.placeClass || p.KnowsRecipe(r)) continue;
			p.LearnAtScreen(r);	// announced when the table's screen closes
		}
	}

	// Can this recipe be made here at all? (the cooking table's are made only there)
	virtual clearscope bool CanMake(SurvRecipe r) const { return !r.needsCook; }

	// The right combination of an unknown recipe teaches it (by hand: not the table-only ones). Every
	// recipe the items make is learned (3 Fiber Scrap: the Protein Bar and Cloth), so it appears in the grid.
	void Discover(SurvivorPlayer p)
	{
		let data = SurvData.Get();
		if (!data) return;
		bool learned = false;
		for (int i = 0; i < data.recipes.Size(); i++)
		{
			let rec = data.recipes[i];
			if (!CanMake(rec) || p.KnowsRecipe(rec) || rec.MatchTimes(contentClass, contentAmount) <= 0) continue;
			p.LearnAtScreen(rec);	// NEW RECIPE under the result; announced when the screen closes
			learned = true;
		}
		if (learned) p.A_StartSound("misc/p_pkup", CHAN_AUTO, CHANF_UI);
	}

	// Its screen closed: the result and everything on it back into the player's inventory, as
	// far as it fits (the result first); what doesn't stays here for next time.
	void ReturnToPlayer(SurvivorPlayer p)
	{
		bool left = false;
		if (resultAmount > 0 && resultClass)
		{
			int n = min(resultAmount, SurvInvUtil.PlayerRoomFor(p, resultClass));
			if (n > 0)
			{
				p.GiveInventory(resultClass, n);
				resultAmount -= n;
			}
			if (resultAmount > 0) left = true;
			else resultClass = null;
		}
		for (int i = 0; i < contentClass.Size(); )
		{
			let cls = contentClass[i];
			int n = min(contentAmount[i], SurvInvUtil.PlayerRoomFor(p, cls));
			if (n > 0)
			{
				p.GiveInventory(cls, n);
				GiveWear(p, cls, n);
				contentAmount[i] -= n;
			}
			if (contentAmount[i] <= 0)
			{
				contentClass.Delete(i);
				contentAmount.Delete(i);
				continue;
			}
			left = true;
			i++;
		}
		if (left) p.Notify("\cg" .. LeftText());
	}

	virtual String LeftText() const { return "No room in your inventory: the rest stays on the " .. GetTag().MakeLower() .. "."; }

	// The crafted result into the player's inventory (as much as fits; the rest stays).
	void TakeResult(SurvivorPlayer p)
	{
		if (resultAmount <= 0 || !resultClass) return;
		int n = min(resultAmount, SurvInvUtil.PlayerRoomFor(p, resultClass));
		if (n <= 0)
		{
			p.Notify("\cgNo room in your inventory for " .. GetDefaultByType(resultClass).GetTag() .. ".");
			return;
		}
		p.GiveInventory(resultClass, n);
		resultAmount -= n;
		if (resultAmount <= 0) resultClass = null;
		p.A_StartSound("surv/pickup", CHAN_ITEM, CHANF_UI);
	}

	// Makes the chosen recipe (as many as the items allow), holding the output for the player
	// to take (TakeResult); leftovers stay on the table.
	// want: the chosen recipe (SurvData.recipes index), if the items make it; else the best match.
	void CraftFor(SurvivorPlayer p, int want = -1)
	{
		int r, times;
		[r, times] = Match();
		let data = SurvData.Get();
		if (!data) return;
		if (want >= 0 && want < data.recipes.Size() && CanMake(data.recipes[want]))
		{
			int k = data.recipes[want].MatchTimes(contentClass, contentAmount);
			if (k > 0) { r = want; times = k; }
		}
		if (r < 0) return;
		let rec = data.recipes[r];
		if (!p.KnowsRecipe(rec)) return;
		int n = rec.outCount * times;
		if (resultAmount > 0 && resultClass != rec.output)
		{
			p.Notify("\cgTake the result first.");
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
		resultClass = rec.output;
		resultAmount += n;
		A_StartSound(CraftSound(), CHAN_ITEM);
		p.Notify(String.Format("\cdCrafted %d %s.", n, GetDefaultByType(rec.output).GetTag()));
	}
}

// Crafting by hand (the C key, SurvCraftMenu): an unseen crafting table of its own for the
// player, with half the blocks, that can't make "table" recipes. Its items go back to the
// player when the screen closes (ReturnAll). Opened by the surv_hands_open netevent.
class SurvHandCraft : SurvCraftingTable
{
	Default
	{
		Tag "Crafting";
		-SURVCRAFTINGTABLE.BREAKABLE
		-SHOOTABLE
		Radius 1;
		Height 1;
		-SOLID
		+NOBLOCKMAP
		+NOSECTOR
		+NOGRAVITY
		+NOINTERACTION
	}
	States
	{
	Spawn:
		TNT1 A -1;
		Stop;
	}

	static void Open(SurvivorPlayer p)
	{
		if (!p.handCraft) p.handCraft = SurvHandCraft(Spawn("SurvHandCraft", p.pos));
		if (!p.handCraft) return;
		p.handCraft.SetOrigin(p.pos, false);	// its sounds
		p.openTable = p.handCraft;
	}

	override int BlockCount() const { return BLOCKS / 2; }
	override bool CanMake(SurvRecipe r) const { return !r.needsTable && !r.needsCook; }
	override String FullText() const { return "The crafting spots are full."; }
	override String LeftText() const { return "No room in your inventory: the rest stays in your crafting spots (C)."; }

	// Leaving the map (PreTravelled): everything back to the player; what there's no room for
	// lies at their feet (this store stays in the map being left).
	void ReturnAll(SurvivorPlayer p)
	{
		if (resultAmount > 0)	// a result not taken goes back too
		{
			contentClass.Push(resultClass);
			contentAmount.Push(resultAmount);
			resultClass = null;
			resultAmount = 0;
		}
		for (int i = 0; i < contentClass.Size(); i++)
		{
			let cls = contentClass[i];
			int n = min(contentAmount[i], SurvInvUtil.PlayerRoomFor(p, cls));
			if (n > 0)
			{
				p.GiveInventory(cls, n);
				GiveWear(p, cls, n);
			}
			int left = contentAmount[i] - n;
			if (left <= 0) continue;
			let tool = (class<SurvWeapon>)(cls);
			for (int k = tool ? left : 1; k > 0; k--)
			{
				let it = Inventory(Spawn(cls, p.pos));
				if (!it) break;
				it.Amount = tool ? 1 : left;
				it.bDropped = true;
				double d = tool ? PopWear(cls) : -1.;
				if (d >= 0) { SurvWeapon(it).units.Clear(); SurvWeapon(it).units.Push(d); }
			}
			p.Notify("\cgNo room in your inventory: dropped " .. left .. " " .. GetDefaultByType(cls).GetTag() .. ".");
		}
		contentClass.Clear();
		contentAmount.Clear();
	}
}

// --- cooking table ----------------------------------------------------------------

// A camp stove on a table (recipes.txt, on a crafting table). Works like the crafting table
// (items on it, a recipe ghost, click to cook, take the result) but makes only the recipes
// marked "cook": grilled meat, boiled water and dishes. Using it teaches its own kit.
class SurvCookingTableKit : SurvPlaceableItem
{
	Default
	{
		Tag "Cooking Table";
		Inventory.Icon "SVKIICON";
		Inventory.PickupMessage "Picked up a cooking table (flat-packed).";
		SurvPlaceableItem.PlaceClass "SurvCookingTable";
		SurvPlaceableItem.GhostClass "SurvCookingTableGhost";
		SurvPlaceableItem.Description "A cooking table for preparing food and complex dishes.";
	}
	States
	{
	Spawn:
		SVKI A -1;
		Stop;
	}
}

class SurvCookingTableGhost : SurvPlaceGhost
{
	States
	{
	Spawn:		// frame A = fits (green), B = blocked (red); set by the player
		SVKG A -1;
		Stop;
	}
}

class SurvCookingTable : SurvCraftingTable
{
	Default
	{
		Tag "Cooking Table";
		SurvCraftingTable.Drops "SurvCookingTableKit 1";
		SurvCraftingTable.DebrisColor "120 100 80";
	}
	States
	{
	Spawn:
		SVKT A -1;
		Stop;
	}

	override bool CanMake(SurvRecipe r) const { return r.needsCook; }
	override Name ScreenMenu() const { return 'SurvCookingMenu'; }
	override String CraftSound() const { return "surv/cook"; }
}
