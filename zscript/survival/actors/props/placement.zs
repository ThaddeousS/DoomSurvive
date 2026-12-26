// Shared support for placeable props built by crafting.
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

// Shared crafting and break behavior for table props and the player's hand crafting. Nothing is
// stored on them: a recipe takes its items straight from the player's inventory (CraftFor).
// Concrete placeable tables are defined in craftable_props.zs.
class SurvCraftingTableBase : Actor
{
	mixin SurvBreakable;

	int timesUsed;			// how often a player has opened it (SurvTableHint)

	override void Tick()
	{
		Super.Tick();
		if (bBreakable) UpdateCracks();
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		Array<class<Inventory> > cls;
		Array<int> amt;
		ParseDrops(BreakDrops(), cls, amt);
		BreakApart(cls, amt, source);
	}

	clearscope String GetPrompt() const
	{
		return "Use " .. GetTag();
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p) return false;
		timesUsed++;
		LearnOwnKit(p);
		p.openTable = self;
		Discover(p);
		if (p.PlayerNumber() == consoleplayer) Menu.SetMenu(ScreenMenu());
		return true;
	}

	virtual clearscope Name ScreenMenu() const { return 'SurvTableMenu'; }
	virtual String CraftSound() const { return "surv/craft"; }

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

	// Carrying everything an unknown recipe needs teaches it (by hand: not the table-only ones), so it
	// appears in the grid. Checked when the screen opens and after each craft (what was made may be an ingredient).
	void Discover(SurvivorPlayer p)
	{
		let data = SurvData.Get();
		if (!data) return;
		bool learned = false;
		for (int i = 0; i < data.recipes.Size(); i++)
		{
			let rec = data.recipes[i];
			if (!CanMake(rec) || p.KnowsRecipe(rec) || rec.TimesFrom(p) <= 0) continue;
			p.LearnAtScreen(rec);	// marked NEW in the grid; announced when the screen closes
			learned = true;
		}
		if (learned) p.A_StartSound("misc/p_pkup", CHAN_AUTO, CHANF_UI);
	}

	// Makes recipe r (SurvData.recipes index) once: its items out of the player's inventory, the
	// output into it. Without room for the output nothing is used.
	void CraftFor(SurvivorPlayer p, int r)
	{
		let data = SurvData.Get();
		if (!data || r < 0 || r >= data.recipes.Size()) return;
		let rec = data.recipes[r];
		if (!CanMake(rec) || !p.KnowsRecipe(rec) || rec.TimesFrom(p) <= 0) return;

		// The ingredients go first: the blocks they free count as room for the output.
		for (int i = 0; i < rec.inItems.Size(); i++) p.TakeInventory(rec.inItems[i], rec.inCounts[i]);
		String label = GetDefaultByType(rec.output).GetTag();
		if (SurvInvUtil.PlayerRoomFor(p, rec.output) < rec.outCount)
		{
			for (int i = 0; i < rec.inItems.Size(); i++) p.GiveInventory(rec.inItems[i], rec.inCounts[i]);
			p.Notify("\cgNo room in your inventory for " .. label .. ".");
			return;
		}
		p.GiveInventory(rec.output, rec.outCount);
		A_StartSound(CraftSound(), CHAN_ITEM);
		p.Notify(String.Format("\cdCrafted %d %s.", rec.outCount, label));
		p.LearnAmmoFor(rec.output);		// a weapon teaches its ammo's recipe
		Discover(p);
	}
}

// Crafting by hand (the C key, SurvCraftMenu): an unseen crafting table of its own for the
// player that can't make "table" recipes. Opened by the surv_hands_open netevent.
class SurvHandCraft : SurvCraftingTableBase
{
	Default
	{
		Tag "Crafting";
		-SURVCRAFTINGTABLEBASE.BREAKABLE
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
		p.handCraft.Discover(p);
	}

	override bool CanMake(SurvRecipe r) const { return !r.needsTable && !r.needsCook; }
}
