// Searchable containers. Using one rolls its loot table (loot.txt) into the
// container's own contents the first time, then opens the loot screen
// (SurvLootMenu) where items are moved between the container and the player.
// Containers can also be used as storage: the player can put items in.
// RefillTics > 0 (water tanks): once emptied, the contents re-roll after a while.
//
// Breakable (breakable.zs): Health, Drops, +SURVCONTAINER.BREAKABLE, cracked looks.
// Breaking also spills the contents (rolled first if it was never searched).

class SurvContainer : Actor
{
	mixin SurvBreakable;
	mixin SurvWearStore;

	const BLOCKS = 16;	// container inventory blocks (2 rows on the loot screen)

	Name lootTable;
	Name extraLoot;		// a second table, also rolled (e.g. guaranteed food + water)
	String verb;
	int refillTics;
	bool placedByPlayer;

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
		+NOBLOOD
		+DONTTHRUST
		+NOTAUTOAIMED
		+NOICEDEATH
		Health 100;
		Mass 100000;
		PainChance 0;
		Radius 16;
		Height 32;
		SurvContainer.DebrisColor "88 64 40";
		SurvContainer.BreakSound "surv/break";
		SurvContainer.CrackFrames "AB";		// the closed and the searched look ...
		SurvContainer.CrackStart "";		// ... once a class has cracked models (set "C")
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "crate";
	}

	States
	{
	Broken:		// gone; its pieces are on the floor
		TNT1 A 1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		bShootable = bBreakable;	// melee traces only hit shootable things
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
			RollContents();
			SetStateLabel("Searched");
			A_StartSound("surv/search", CHAN_BODY);
		}
		p.openContainer = self;
		if (p.PlayerNumber() == consoleplayer) Menu.SetMenu('SurvLootMenu');
		return true;
	}

	void RollContents()
	{
		rolled = true;
		let data = SurvData.Get();
		if (data) data.RollLoot(lootTable, contentClass, contentAmount);
		if (data && extraLoot != 'None') data.RollLoot(extraLoot, contentClass, contentAmount);
	}

	void StartEmpty()
	{
		contentClass.Clear();
		contentAmount.Clear();
		rolled = true;
		refillAt = 0;
	}

	// --- breaking ------------------------------------------------------------

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		if (!rolled) RollContents();
		Array<class<Inventory> > cls;
		Array<int> amt;
		cls.Copy(contentClass);
		amt.Copy(contentAmount);
		contentClass.Clear();
		contentAmount.Clear();
		ParseDrops(BreakDrops(), cls, amt);
		BreakApart(cls, amt, source);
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
		GiveWear(p, cls, n);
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
		KeepWear(p, cls, n);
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
		if (bBreakable) UpdateCracks();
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
		+SURVCONTAINER.BREAKABLE
		Health 60;
		SurvContainer.Drops "SurvWoodScrap 2-4";
		SurvContainer.CrackFrames "AB";
		SurvContainer.CrackStart "C";
		Tag "Storage Crate";
		Radius 20;
		Height 36;
		SurvContainer.LootTable "crate";
	}

	override String BreakDrops()
	{
		return placedByPlayer ? drops .. ", SurvCrateKit 1" : drops;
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
		+SURVCONTAINER.BREAKABLE
		Health 100;
		SurvContainer.Drops "SurvScrapMetal 2-3";
		SurvContainer.DebrisColor "86 98 74";
		SurvContainer.CrackFrames "AB";
		SurvContainer.CrackStart "C";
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
		+SURVCONTAINER.BREAKABLE
		Health 90;
		SurvContainer.Drops "SurvScrapMetal 1-2, SurvWoodScrap 2-3";
		SurvContainer.DebrisColor "110 108 100";
		SurvContainer.CrackFrames "AB";
		SurvContainer.CrackStart "C";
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
		+SURVCONTAINER.BREAKABLE
		Health 40;
		SurvContainer.Drops "SurvScrapMetal 1, SurvElectronicScrap 2-4, SurvPlasticScrap 1, SurvBrokenGlass 1";
		SurvContainer.DebrisColor "170 166 150";
		SurvContainer.CrackFrames "AB";
		SurvContainer.CrackStart "C";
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
		+SURVCONTAINER.BREAKABLE
		Health 50;
		SurvContainer.Drops "SurvScrapMetal 1";
		SurvContainer.DebrisColor "90 96 92";
		SurvContainer.CrackFrames "AF";
		SurvContainer.CrackStart "G";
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

// A searchable dead marine: SurvDeadMarine's images (arg0 = its variant 0-8, see there).
// Breakable: hacking it apart leaves gibs (the IWAD's gibbed body) and some raw meat.
class SurvCorpse : SurvContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 40;
		SurvContainer.Drops "SurvRawMeat 1-2";
		SurvContainer.DebrisColor "120 10 8";
		SurvContainer.BreakSound "misc/gibbed";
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
		SVDM A -1;
		Stop;
	Broken:		// hacked apart: a pile of organs and blood stays (SVDG, frame from arg0)
		SVDG A -1;
		Stop;
	}

	const GIBS = 3;			// SVDG A-C (tools/import/import_gibbed_marine.py)
	const GIB_SCALE = 0.38;	// map units per pixel, the dead marines' (tools/import/import_gibbed_marine.py PIXEL)

	override void Tick()
	{
		Super.Tick();
		bool woman = sprite == GetSpriteIndex('SVDF');
		if (woman || sprite == GetSpriteIndex('SVDM') || sprite == GetSpriteIndex('SVDS'))	// a body (marine / scientist)
		{
			int count = woman ? SurvDeadFemaleScientist.FEMALE_VARIANTS : SurvDeadMarine.VARIANTS;
			int v = clamp(args[0], 0, count - 1);
			if (frame != v || scale.x != SurvDeadMarine.ScaleOf(v))
				SurvDeadMarine.Show(self, v, count);
		}
		else if (sprite == GetSpriteIndex('SVDG') || sprite == GetSpriteIndex('SVDJ'))	// its organ pile
		{
			int g = abs(args[0]) % GIBS;
			if (frame != g || scale.x != GIB_SCALE)
			{
				frame = g;
				scale = (GIB_SCALE, GIB_SCALE);
			}
		}
	}
}

// A dead scientist that can be searched (loot "scientist": lab odds and ends) and hacked apart: SurvCorpse with the
// scientists' images (SVDS A-I by arg0, like SurvDeadScientist) and their organ pile (SVDJ).
class SurvScientistCorpse : SurvCorpse
{
	Default
	{
		Tag "Dead Scientist";
		SurvContainer.LootTable "scientist";
	}
	States
	{
	Spawn:
	Searched:
		SVDS A -1;
		Stop;
	Broken:
		SVDJ A -1;
		Stop;
	}
}

// The woman scientist, searchable: SVDF A-F by arg0 (0-5, like SurvDeadFemaleScientist), the scientists' loot and pile.
class SurvFemaleScientistCorpse : SurvScientistCorpse
{
	States
	{
	Spawn:
	Searched:
		SVDF A -1;
		Stop;
	}
}

class SurvWaterTank : SurvContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 120;
		SurvContainer.Drops "SurvScrapMetal 2, SurvPlasticScrap 1-2";
		SurvContainer.DebrisColor "70 80 90";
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
