// Searchable containers. Using one rolls its loot table (loot.txt) into the
// container's own contents the first time, then opens the loot screen
// (SurvLootMenu) where items are moved between the container and the player.
// Containers can also be used as storage: the player can put items in.
// RefillTics > 0 (water tanks): once emptied, the contents re-roll after a while.

class SurvContainer : Actor
{
	const BLOCKS = 16;	// container inventory blocks (2 rows on the loot screen)

	Name lootTable;
	Name extraLoot;		// a second table, also rolled (e.g. guaranteed food + water)
	String verb;
	int refillTics;

	property LootTable: lootTable;
	property ExtraLoot: extraLoot;
	property Verb: verb;
	property RefillTics: refillTics;

	bool rolled;		// loot generated (container has been searched)
	int refillAt;
	Array<class<Inventory> > contentClass;
	Array<int> contentAmount;

	Default
	{
		+SOLID
		Radius 16;
		Height 32;
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "crate";
	}

	clearscope bool IsEmpty() const
	{
		return contentClass.Size() == 0;
	}

	virtual String GetPrompt()
	{
		if (!rolled) return verb .. " " .. GetTag();
		if (IsEmpty()) return GetTag() .. " (empty)";
		return "Open " .. GetTag();
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p) return false;
		if (!rolled)
		{
			rolled = true;
			let data = SurvData.Get();
			if (data) data.RollLoot(lootTable, contentClass, contentAmount);
			if (data && extraLoot != 'None') data.RollLoot(extraLoot, contentClass, contentAmount);
			SetStateLabel("Searched");
			A_StartSound("surv/search", CHAN_BODY);
		}
		p.openContainer = self;
		if (p.PlayerNumber() == consoleplayer) Menu.SetMenu('SurvLootMenu');
		return true;
	}

	// --- contents ------------------------------------------------------------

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

	void RemoveAmount(int index, int amount)
	{
		contentAmount[index] -= amount;
		if (contentAmount[index] <= 0)
		{
			contentClass.Delete(index);
			contentAmount.Delete(index);
		}
	}

	// Moves up to 'amount' (0 = all) of content entry 'index' to the player.
	// Returns how many were moved; 'wanted' is how many were asked for.
	int, int TakeTo(SurvivorPlayer p, int index, int amount)
	{
		if (index < 0 || index >= contentClass.Size()) return 0, 0;
		let cls = contentClass[index];
		int wanted = amount <= 0 ? contentAmount[index] : min(amount, contentAmount[index]);
		int n = min(wanted, SurvInvUtil.PlayerRoomFor(p, cls));
		if (n <= 0) return 0, wanted;
		RemoveAmount(index, n);
		p.GiveInventory(cls, n);	// counts as a pickup (recipe unlock rolls)
		return n, wanted;
	}

	// Moves up to 'amount' (0 = all) of an item from the player into the container.
	int StoreFrom(SurvivorPlayer p, class<Inventory> cls, int amount)
	{
		let item = p.FindInventory(cls);
		if (!item || !SurvInvUtil.IsShown(item)) return 0;
		int n = amount <= 0 ? item.Amount : min(amount, item.Amount);
		n = min(n, RoomFor(cls));
		if (n <= 0) return 0;
		p.TakeInventory(cls, n);
		int idx = contentClass.Find(cls);
		if (idx == contentClass.Size())
		{
			contentClass.Push(cls);
			contentAmount.Push(n);
		}
		else contentAmount[idx] += n;
		return n;
	}

	override void Tick()
	{
		Super.Tick();
		if (refillTics <= 0 || !rolled) return;
		if (!IsEmpty())
		{
			refillAt = 0;
			return;
		}
		if (refillAt == 0) refillAt = level.time + refillTics;
		else if (level.time >= refillAt)
		{
			rolled = false;
			refillAt = 0;
			SetStateLabel("Spawn");
		}
	}
}

class SurvCrate : SurvContainer
{
	Default
	{
		Tag "Supply Crate";
		Radius 20;
		Height 36;
		SurvContainer.LootTable "crate";
	}
	States
	{
	Spawn:
		SVCR A -1;
		Stop;
	Searched:
		SVCR B -1;
		Stop;
	}
}

class SurvLocker : SurvContainer
{
	Default
	{
		Tag "Locker";
		Radius 12;
		Height 56;
		SurvContainer.LootTable "locker";
	}
	States
	{
	Spawn:
		SVLK A -1;
		Stop;
	Searched:
		SVLK B -1;
		Stop;
	}
}

// Office desk: search the drawers.
class SurvDesk : SurvContainer
{
	Default
	{
		Tag "Desk";
		Radius 24;
		Height 32;
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "desk";
	}
	States
	{
	Spawn:
		SVDK A -1;
		Stop;
	Searched:		// drawer left pulled out
		SVDK B -1;
		Stop;
	}
}

// Personal computer on a cart: strip it for wiring and parts.
class SurvComputer : SurvContainer
{
	Default
	{
		Tag "Computer";
		Radius 14;
		Height 48;
		SurvContainer.Verb "Strip";
		SurvContainer.LootTable "computer";
	}
	States
	{
	Spawn:
		SVPC A -1;		// screen still glowing (GLDEFS light)
		Stop;
	Searched:		// screen dead, case opened
		SVPC B -1;
		Stop;
	}
}

// Swing-top trash can: searching pushes the flap on the front of the hood, which
// swings in (overshoots, settles) and stays open.
class SurvTrashCan : SurvContainer
{
	Default
	{
		Tag "Trash Can";
		Radius 12;
		Height 42;
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "trashcan";
	}
	States
	{
	Spawn:
		SVTC A -1;
		Stop;
	Searched:		// flap angle 35, 70, 95, 65, then resting open at 80 degrees
		SVTC B 3;
		SVTC C 3;
		SVTC D 3;
		SVTC E 4;
		SVTC F -1;
		Stop;
	}
}

// Uses the Doom II dead marine sprite.
class SurvCorpse : SurvContainer
{
	Default
	{
		-SOLID
		Tag "Dead Marine";
		Radius 20;
		Height 16;
		SurvContainer.LootTable "corpse";
	}
	States
	{
	Spawn:
	Searched:
		PLAY N -1;
		Stop;
	}
}

class SurvWaterTank : SurvContainer
{
	Default
	{
		Tag "Rain Tank";
		Radius 18;
		Height 48;
		SurvContainer.Verb "Fill bottles at";
		SurvContainer.LootTable "watertank";
		SurvContainer.RefillTics 35 * 90;
	}

	override String GetPrompt()
	{
		if (rolled && IsEmpty()) return GetTag() .. " (refilling)";
		return Super.GetPrompt();
	}

	override void Tick()
	{
		Super.Tick();
		frame = (rolled && IsEmpty()) ? 1 : 0;	// B = empty sight glass
	}

	States
	{
	Spawn:
	Searched:
		SVWT A -1;
		Stop;
	}
}
