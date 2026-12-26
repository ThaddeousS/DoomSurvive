// Weapons: the base class and the wear helpers shared by every weapon.

// SurvWeapon: the base every weapon of ours inherits from (weapons/<name>.zs, one class per
// file; zscript.zs #includes each). What it gives every weapon:
//
// Several of one kind: Amount is how many (one inventory block or hotbar slot each, MaxAmount
// 999; never stacked: SurvInvUtil.StackSize is 1 for weapons); another one picked up, crafted
// or taken out of a container adds to it (HandlePickup). Each has its own durability in
// `units`, laid out like the blocks: [0 .. hotbar slots holding it) = those slots' ones in
// slot order, then the grid's in grid order (SurvivorPlayer.ReorderToolUnits keeps that when
// the hotbar changes). activeUnit = the one in hand (the hotbar slot it was chosen from).
//
// Wear: a +SURVWEAPON.BREAKABLE weapon loses WearAmount durability each time Wear() is
// called (melee weapons call it for every hit that lands; a gun could per shot); each starts
// at Durability (100) and at 0 that one breaks and is gone: the next one of its kind comes up
// in its place, or, the last, the weapon leaves the inventory. The inventory grids and the
// hotbar draw each one's durability as a bar under its icon (SurvWear.UnitFraction). A
// dropped one keeps it (CreateTossable hands its unit over); containers and the crafting
// table keep it for each one stored (SurvWearStore).
//
// A new weapon: a class deriving from SurvWeapon (a gun) or SurvMeleeWeapon (melee: swing,
// damage, reach; weapons/melee.zs), its states, sprites and Default properties, a file
// weapons/<name>.zs and an #include line for it in zscript.zs (after weapons/base.zs and
// weapons/melee.zs); an editor number in MAPINFO DoomEdNums to place it in maps, a recipe
// line in recipes.txt to craft it.
class SurvWeapon : Weapon
{
	int survWeaponFlags;
	flagdef Breakable: survWeaponFlags, 0;
	double durability;		// what each one starts at
	double wearAmount;		// durability lost per hit that lands
	property Durability: durability;
	property WearAmount: wearAmount;

	Array<double> units;		// durability of each one held (see above)
	int activeUnit;			// the one in hand
	bool broken;			// the last one wore out: removed on its next DoEffect

	Default
	{
		Inventory.MaxAmount 999;	// several of one kind (blocks are the real limit)
		Weapon.Kickback 100;		// as the engine's DoomWeapon
		SurvWeapon.Durability 100;
		SurvWeapon.WearAmount 0;
	}

	// One durability per tool held (new ones start full; extra entries come off the end).
	void SyncUnits()
	{
		while (units.Size() < Amount) units.Push(Default.durability);
		while (units.Size() > max(Amount, 0)) units.Pop();
		activeUnit = clamp(activeUnit, 0, max(0, Amount - 1));
	}

	clearscope double UnitDurability(int k) const
	{
		return (k >= 0 && k < units.Size()) ? units[k] : Default.durability;
	}

	// Rearranges the units: new[i] = old[perm[i]]; the one in hand follows.
	void Permute(Array<int> perm)
	{
		Array<double> old;
		old.Copy(units);
		for (int i = 0; i < perm.Size() && i < units.Size(); i++) units[i] = old[perm[i]];
		int a = perm.Find(activeUnit);
		activeUnit = a < perm.Size() ? a : 0;
	}

	// Puts unit k last (the one a drop or a store takes).
	void MoveUnitToEnd(int k)
	{
		SyncUnits();
		if (k < 0 || k >= units.Size() - 1) return;
		Array<int> perm;
		for (int i = 0; i < units.Size(); i++) if (i != k) perm.Push(i);
		perm.Push(k);
		Permute(perm);
	}

	// Whoever gets one, however (picked up, given, taken, crafted), knows how to make its ammo.
	override void AttachToOwner(Actor other)
	{
		Super.AttachToOwner(other);
		let p = SurvivorPlayer(other);
		if (p) p.LearnAmmoFor(GetClass());
	}

	// Another of the same tool: it adds to Amount and brings its durability along.
	override bool HandlePickup(Inventory item)
	{
		let other = SurvWeapon(item);
		if (!other || item.GetClass() != GetClass()) return Super.HandlePickup(item);
		SyncUnits();
		other.SyncUnits();
		int before = Amount;
		bool r = Super.HandlePickup(item);
		for (int i = 0; i < Amount - before; i++) units.Push(other.UnitDurability(i));
		return r;
	}

	// Drops one (Weapon's always tosses one): the last unit goes with it.
	override Inventory CreateTossable(int amt)
	{
		SyncUnits();
		double last = units.Size() ? units[units.Size() - 1] : Default.durability;
		let copy = SurvWeapon(Super.CreateTossable(amt));
		if (!copy) return null;
		if (copy != self)
		{
			SyncUnits();		// Amount went down: the last one comes off
			copy.units.Clear();
			copy.units.Push(last);
		}
		else
		{
			units.Clear();
			units.Push(last);
			activeUnit = 0;
		}
		return copy;
	}

	// A hit landed: wear down the one in hand. Returns true if that broke the last one
	// (the weapon then goes); a worn-out one with more left is replaced at once.
	bool Wear()
	{
		if (!bBreakable || broken) return false;
		SyncUnits();
		int k = activeUnit;
		units[k] = max(0, units[k] - wearAmount);
		if (units[k] > 0) return false;
		if (Owner)
		{
			Owner.A_StartSound("surv/toolbreak", CHAN_ITEM, CHANF_OVERLAP);
			let sp = SurvivorPlayer(Owner);
			if (sp) sp.Notify("\cgYour " .. GetTag() .. " broke!");
		}
		if (Amount > 1)
		{
			let sp = SurvivorPlayer(Owner);
			if (sp) sp.ToolUnitGone(self, k);
			else { units.Delete(k); Amount--; SyncUnits(); }
			return false;
		}
		broken = true;
		return true;
	}

	// Keeps the units in step with Amount; the broken last one leaves the inventory and
	// the next weapon comes up (or none).
	override void DoEffect()
	{
		Super.DoEffect();
		if (!broken) SyncUnits();
		if (!broken || !Owner) return;
		let pm = PlayerPawn(Owner);
		let pl = Owner.player;
		if (pl && pl.ReadyWeapon == self) pl.ReadyWeapon = null;
		if (pl && pl.PendingWeapon == self) pl.PendingWeapon = WP_NOCHANGE;
		Destroy();
		if (pm) pm.PickNewWeapon(null);
	}

	States
	{
	Broken:				// the weapon layer while a broken tool waits to be removed
		TNT1 A -1;
		Stop;
	}
}

// Durability for drawing: a breakable tool's share of its starting durability (0..1),
// -1 for anything else.
class SurvWear
{
	// Tool `item`'s unit k (see SurvWeapon.units).
	static clearscope double UnitFraction(readonly<Inventory> item, int k)
	{
		let t = SurvWeapon(item);
		if (!t || !t.bBreakable) return -1;
		return FractionOf(t.GetClass(), t.UnitDurability(k));
	}

	static clearscope Color BarColor(double frac)
	{
		if (frac > 0.5) return Color(255, 90, 200, 70);
		if (frac > 0.25) return Color(255, 230, 190, 50);
		return Color(255, 220, 60, 40);
	}

	static clearscope double FractionOf(class<Inventory> cls, double durability)
	{
		let def = (class<SurvWeapon>)(cls) ? GetDefaultByType((class<SurvWeapon>)(cls)) : null;
		if (!def || !def.bBreakable) return -1;
		return def.durability > 0 ? clamp(durability / def.durability, 0, 1) : 0;
	}
}

// For things that store items (containers): remembers the durability of
// each breakable tool put in, and gives it back with it. One entry per stored tool, newest
// last; taking one out gets the newest of its class.
mixin class SurvWearStore
{
	Array<class<Inventory> > wornClass;
	Array<double> wornLeft;

	// Before n of the player's tools go in (TakeInventory takes the last units).
	void KeepWear(Actor p, class<Inventory> cls, int n)
	{
		let t = SurvWeapon(p.FindInventory(cls));
		if (!t || !t.bBreakable) return;
		t.SyncUnits();
		for (int i = max(0, t.units.Size() - n); i < t.units.Size(); i++)
		{
			wornClass.Push(cls);
			wornLeft.Push(t.units[i]);
		}
	}

	// The newest stored durability of cls, removed from the list; -1 if none.
	double PopWear(class<Inventory> cls)
	{
		for (int i = wornClass.Size() - 1; i >= 0; i--)
		{
			if (wornClass[i] != cls) continue;
			double d = wornLeft[i];
			wornClass.Delete(i);
			wornLeft.Delete(i);
			return d;
		}
		return -1;
	}

	// After n stored tools went back to the player (they came in as new ones, last).
	void GiveWear(Actor p, class<Inventory> cls, int n)
	{
		let t = SurvWeapon(p.FindInventory(cls));
		if (!t) return;
		t.SyncUnits();
		for (int i = 0; i < n; i++)
		{
			double d = PopWear(cls);
			int k = t.units.Size() - 1 - i;
			if (d >= 0 && k >= 0) t.units[k] = d;
		}
	}

	// For the grid: the k-th stored cls (newest last) as a fraction; -1 = not breakable.
	clearscope double StoredWear(class<Inventory> cls, int k) const
	{
		if (SurvWear.FractionOf(cls, 0) < 0) return -1;
		int seen = 0;
		for (int i = 0; i < wornClass.Size(); i++)
		{
			if (wornClass[i] != cls) continue;
			if (seen++ == k) return SurvWear.FractionOf(cls, wornLeft[i]);
		}
		return 1;	// loot rolled into it: new
	}
}
