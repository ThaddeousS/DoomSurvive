// Data-driven content: crafting recipes (recipes.txt), loot tables (loot.txt)
// and night demon waves (waves.txt). The lumps are parsed once at startup by
// SurvData, a StaticEventHandler.
// Every lump with the same name is read, so add-ons can append recipes/loot.

class SurvRecipe
{
	Name key;			// identifies the recipe in a player's known list (output class name)
	bool startKnown;	// "known" prefix in recipes.txt
	class<Inventory> output;
	int outCount;
	Array<class<Inventory> > inItems;
	Array<int> inCounts;
	bool needsTable;	// "table": only made on a crafting table (SurvCraftingTable's screen), not from C

	// From what the player carries (the C screen): never for a table recipe.
	clearscope bool CanCraft(Actor who) const
	{
		if (!who || needsTable) return false;
		for (int i = 0; i < inItems.Size(); i++)
		{
			if (who.CountInv(inItems[i]) < inCounts[i]) return false;
		}
		return true;
	}

	// How many times this recipe can be made from what the actor carries.
	clearscope int TimesCraftable(Actor who) const
	{
		if (!who || inItems.Size() == 0 || needsTable) return 0;
		int times = int.Max;
		for (int i = 0; i < inItems.Size(); i++)
		{
			times = min(times, who.CountInv(inItems[i]) / inCounts[i]);
		}
		return times;
	}

	// How many times the recipe can be made from these items: they must be exactly the
	// recipe's item types, each amount at least the recipe's (extra is left over).
	// 0 = it doesn't match.
	clearscope int MatchTimes(Array<class<Inventory> > items, Array<int> amounts) const
	{
		if (items.Size() != inItems.Size() || items.Size() == 0) return 0;
		int times = int.Max;
		for (int i = 0; i < inItems.Size(); i++)
		{
			int idx = items.Find(inItems[i]);
			if (idx == items.Size()) return 0;
			times = min(times, amounts[idx] / inCounts[i]);
		}
		return times;
	}

	clearscope int TotalInput() const
	{
		int n = 0;
		for (int i = 0; i < inCounts.Size(); i++) n += inCounts[i];
		return n;
	}

	// True if this recipe makes or uses the given item.
	clearscope bool Involves(class<Inventory> cls) const
	{
		if (output == cls) return true;
		return inItems.Find(cls) < inItems.Size();
	}

	// "2 Cloth, 1 Chemicals" for whatever the actor is short of, or "".
	clearscope String Missing(Actor who) const
	{
		String s = "";
		for (int i = 0; i < inItems.Size(); i++)
		{
			int short = inCounts[i] - (who ? who.CountInv(inItems[i]) : 0);
			if (short <= 0) continue;
			if (s.Length()) s = s .. ", ";
			s = s .. short .. " " .. GetDefaultByType(inItems[i]).GetTag();
		}
		return s;
	}

	clearscope String Describe() const
	{
		String s = "";
		for (int i = 0; i < inItems.Size(); i++)
		{
			if (i > 0) s = s .. ", ";
			s = s .. inCounts[i] .. " " .. GetDefaultByType(inItems[i]).GetTag();
		}
		if (needsTable) s = s .. ", on a Crafting Table";
		return s;
	}

	clearscope String OutputName() const
	{
		String label = GetDefaultByType(output).GetTag();
		if (outCount > 1) label = outCount .. " " .. label;
		return label;
	}
}

class SurvLootEntry
{
	class<Inventory> item;	// null = "nothing"
	int weight;
	int minAmount;
	int maxAmount;
}

class SurvLootTable
{
	Name tableName;
	int minRolls;
	int maxRolls;
	int totalWeight;
	Array<SurvLootEntry> entries;
}

// A number that changes each night: base on night 1, +perNight each night after,
// never past limit.
class SurvScaled
{
	int base, perNight, limit;

	static SurvScaled Make(int base, int perNight, int limit)
	{
		let s = new("SurvScaled");
		s.base = base;
		s.perNight = perNight;
		s.limit = limit;
		return s;
	}

	clearscope int OnNight(int night) const
	{
		int v = base + perNight * max(night - 1, 0);
		if (perNight < 0) v = max(v, limit);
		else if (perNight > 0) v = min(v, limit);
		return v;
	}
}

class SurvWaveMonster
{
	class<Actor> cls;
	int firstNight, weight, perNight, limit;

	clearscope int WeightOn(int night) const
	{
		if (night < firstNight) return 0;
		int w = weight + perNight * (night - firstNight);
		if (perNight < 0) w = max(w, limit);
		else if (perNight > 0) w = min(w, limit);
		return max(w, 0);
	}
}

class SurvData : StaticEventHandler
{
	Array<SurvRecipe> recipes;
	Array<SurvLootTable> lootTables;

	// waves.txt
	SurvScaled firstWave, waveInterval, waveSize, maxAlive;	// seconds / seconds / demons / demons
	int minDistance;
	Array<String> noWaveMaps;	// maps (lower case) where no demons ever spawn

	clearscope bool WavesOff(String mapName) const
	{
		return noWaveMaps.Find(mapName.MakeLower()) != noWaveMaps.Size();
	}
	Array<SurvWaveMonster> waveMonsters;


	static clearscope SurvData Get()
	{
		return SurvData(StaticEventHandler.Find("SurvData"));
	}

	override void OnRegister()
	{
		int lump = -1;
		while ((lump = Wads.FindLump("RECIPES", lump + 1)) != -1)
		{
			ParseRecipes(Wads.ReadLump(lump));
		}
		lump = -1;
		while ((lump = Wads.FindLump("LOOT", lump + 1)) != -1)
		{
			ParseLoot(Wads.ReadLump(lump));
		}

		firstWave = SurvScaled.Make(20, 0, 20);
		waveInterval = SurvScaled.Make(80, -6, 40);
		waveSize = SurvScaled.Make(1, 1, 8);
		maxAlive = SurvScaled.Make(6, 2, 24);
		minDistance = 640;
		lump = -1;
		while ((lump = Wads.FindLump("WAVES", lump + 1)) != -1)
		{
			ParseWaves(Wads.ReadLump(lump));
		}
		if (waveMonsters.Size() == 0)
		{
			let m = new("SurvWaveMonster");
			m.cls = "ZombieMan";
			m.firstNight = 1;
			m.weight = 1;
			waveMonsters.Push(m);
		}
	}

	// ---------------------------------------------------------------------
	// Parsing helpers
	// ---------------------------------------------------------------------

	static String CleanLine(String line)
	{
		int cut = line.IndexOf("//");
		if (cut >= 0) line = line.Left(cut);
		cut = line.IndexOf("#");
		if (cut >= 0) line = line.Left(cut);
		line.Replace("\t", " ");
		line.Replace("\r", " ");
		return line;
	}

	static bool IsNumber(String s)
	{
		if (s.Length() == 0) return false;
		for (int i = 0; i < int(s.Length()); i++)
		{
			int c = s.ByteAt(i);
			if (c < 48 || c > 57) return false;
		}
		return true;
	}

	static class<Inventory> FindItemClass(String clsName, String where, int lineNo)
	{
		class<Inventory> cls = clsName;
		if (!cls) Console.Printf("\cg%s line %d: '%s' is not an inventory class", where, lineNo, clsName);
		return cls;
	}

	// ---------------------------------------------------------------------
	// recipes.txt:
	//   [known] <output> [count] = <input> [count], <input> [count] ... [table]
	// ---------------------------------------------------------------------

	void ParseRecipes(String text)
	{
		Array<String> lines;
		text.Split(lines, "\n");
		for (int ln = 0; ln < lines.Size(); ln++)
		{
			String line = CleanLine(lines[ln]);
			line.Replace("=", " = ");
			line.Replace(",", " ");
			Array<String> tok;
			line.Split(tok, " ", TOK_SKIPEMPTY);
			if (tok.Size() == 0) continue;

			int i = 0;
			let r = new("SurvRecipe");
			if (tok[i] ~== "known")
			{
				r.startKnown = true;
				i++;
			}
			if (i >= tok.Size()) continue;
			r.key = tok[i];
			r.output = FindItemClass(tok[i++], "recipes.txt", ln + 1);
			r.outCount = 1;
			if (i < tok.Size() && IsNumber(tok[i])) r.outCount = tok[i++].ToInt();
			if (i >= tok.Size() || tok[i] != "=")
			{
				Console.Printf("\cgrecipes.txt line %d: expected '='", ln + 1);
				continue;
			}
			i++;
			bool ok = r.output != null;
			while (i < tok.Size())
			{
				if (tok[i] ~== "table")
				{
					r.needsTable = true;
					i++;
					continue;
				}
				class<Inventory> item = FindItemClass(tok[i++], "recipes.txt", ln + 1);
				int count = 1;
				if (i < tok.Size() && IsNumber(tok[i])) count = tok[i++].ToInt();
				if (!item) { ok = false; continue; }
				r.inItems.Push(item);
				r.inCounts.Push(max(1, count));
			}
			if (ok && r.inItems.Size() > 0) recipes.Push(r);
			else Console.Printf("\cgrecipes.txt line %d: recipe skipped", ln + 1);
		}
	}

	// ---------------------------------------------------------------------
	// loot.txt:
	//   table <name> <min rolls> <max rolls>
	//     <item class | none> <weight> <min amount> <max amount>
	// ---------------------------------------------------------------------

	void ParseLoot(String text)
	{
		Array<String> lines;
		text.Split(lines, "\n");
		SurvLootTable cur = null;
		for (int ln = 0; ln < lines.Size(); ln++)
		{
			Array<String> tok;
			String line = CleanLine(lines[ln]);
			line.Split(tok, " ", TOK_SKIPEMPTY);
			if (tok.Size() == 0) continue;

			if (tok[0] ~== "table")
			{
				if (tok.Size() < 2) { Console.Printf("\cgloot.txt line %d: table needs a name", ln + 1); continue; }
				cur = FindTable(tok[1]);
				if (!cur)
				{
					cur = new("SurvLootTable");
					cur.tableName = tok[1];
					lootTables.Push(cur);
				}
				cur.minRolls = tok.Size() > 2 ? tok[2].ToInt() : 1;
				cur.maxRolls = tok.Size() > 3 ? tok[3].ToInt() : cur.minRolls;
				continue;
			}
			if (!cur) { Console.Printf("\cgloot.txt line %d: entry outside a table", ln + 1); continue; }

			let e = new("SurvLootEntry");
			if (!(tok[0] ~== "none"))
			{
				e.item = FindItemClass(tok[0], "loot.txt", ln + 1);
				if (!e.item) continue;
			}
			e.weight = tok.Size() > 1 ? max(1, tok[1].ToInt()) : 1;
			e.minAmount = tok.Size() > 2 ? max(1, tok[2].ToInt()) : 1;
			e.maxAmount = tok.Size() > 3 ? max(e.minAmount, tok[3].ToInt()) : e.minAmount;
			cur.entries.Push(e);
			cur.totalWeight += e.weight;
		}
	}

	// ---------------------------------------------------------------------
	// waves.txt:
	//   <first_wave|wave_interval|wave_size|max_alive> <night 1> <per night> <limit>
	//   min_distance <units>
	//   no_waves <map> [<map> ...]
	//   monster <class> <first night> <weight> [per night] [limit]
	// ---------------------------------------------------------------------

	void ParseWaves(String text)
	{
		Array<String> lines;
		text.Split(lines, "
");
		for (int ln = 0; ln < lines.Size(); ln++)
		{
			Array<String> tok;
			String line = CleanLine(lines[ln]);
			line.Split(tok, " ", TOK_SKIPEMPTY);
			if (tok.Size() == 0) continue;
			String key = tok[0].MakeLower();

			if (key == "monster")
			{
				if (tok.Size() < 4) { Console.Printf("\cgwaves.txt line %d: monster needs class, first night, weight", ln + 1); continue; }
				class<Actor> cls = tok[1];
				if (!cls) { Console.Printf("\cgwaves.txt line %d: '%s' is not an actor class", ln + 1, tok[1]); continue; }
				let m = new("SurvWaveMonster");
				m.cls = cls;
				m.firstNight = max(1, tok[2].ToInt());
				m.weight = max(0, tok[3].ToInt());
				m.perNight = tok.Size() > 4 ? tok[4].ToInt() : 0;
				m.limit = tok.Size() > 5 ? tok[5].ToInt() : m.weight;
				waveMonsters.Push(m);
				continue;
			}
			if (key == "no_waves")
			{
				for (int i = 1; i < tok.Size(); i++) noWaveMaps.Push(tok[i].MakeLower());
				continue;
			}
			if (key == "min_distance")
			{
				if (tok.Size() > 1) minDistance = max(0, tok[1].ToInt());
				continue;
			}

			int base = tok.Size() > 1 ? tok[1].ToInt() : 0;
			int perNight = tok.Size() > 2 ? tok[2].ToInt() : 0;
			int limit = tok.Size() > 3 ? tok[3].ToInt() : base;
			let v = SurvScaled.Make(base, perNight, limit);
			if (key == "first_wave") firstWave = v;
			else if (key == "wave_interval") waveInterval = v;
			else if (key == "wave_size") waveSize = v;
			else if (key == "max_alive") maxAlive = v;
			else Console.Printf("\cgwaves.txt line %d: unknown setting '%s'", ln + 1, tok[0]);
		}
	}

	// Picks a demon for a wave on the given night, by weight. Null if none is allowed yet.
	class<Actor> PickWaveMonster(int night)
	{
		int total = 0;
		for (int i = 0; i < waveMonsters.Size(); i++) total += waveMonsters[i].WeightOn(night);
		if (total <= 0) return null;
		int pick = Random[SurvWave](1, total);
		for (int i = 0; i < waveMonsters.Size(); i++)
		{
			pick -= waveMonsters[i].WeightOn(night);
			if (pick <= 0) return waveMonsters[i].cls;
		}
		return null;
	}

	clearscope SurvLootTable FindTable(Name n) const
	{
		for (int i = 0; i < lootTables.Size(); i++)
		{
			if (lootTables[i].tableName == n) return lootTables[i];
		}
		return null;
	}

	// ---------------------------------------------------------------------
	// Gameplay
	// ---------------------------------------------------------------------

	// Rolls a loot table into a container's contents (same item merged).
	void RollLoot(Name tableName, out Array<class<Inventory> > items, out Array<int> amounts)
	{
		let t = FindTable(tableName);
		if (!t || t.totalWeight <= 0)
		{
			Console.Printf("\cgNo loot table named '%s'", tableName);
			return;
		}

		int rolls = Random[SurvLoot](t.minRolls, t.maxRolls);
		for (int r = 0; r < rolls; r++)
		{
			int pick = Random[SurvLoot](1, t.totalWeight);
			SurvLootEntry e = null;
			for (int i = 0; i < t.entries.Size(); i++)
			{
				pick -= t.entries[i].weight;
				if (pick <= 0) { e = t.entries[i]; break; }
			}
			if (!e || !e.item) continue;
			int amount = Random[SurvLoot](e.minAmount, e.maxAmount);
			int idx = items.Find(e.item);
			if (idx == items.Size()) { items.Push(e.item); amounts.Push(amount); }
			else amounts[idx] += amount;
		}
	}

	// The recipe these items make (crafting table), and how many times; -1 = none. When
	// several match (same item types, e.g. bullets and shells), the one using the most
	// items per craft wins.
	clearscope int, int MatchRecipe(Array<class<Inventory> > items, Array<int> amounts) const
	{
		int best = -1, bestTimes = 0;
		for (int i = 0; i < recipes.Size(); i++)
		{
			int k = recipes[i].MatchTimes(items, amounts);
			if (k > 0 && (best < 0 || recipes[i].TotalInput() > recipes[best].TotalInput()))
			{
				best = i;
				bestTimes = k;
			}
		}
		return best, bestTimes;
	}

	// Returns a message for the player. Room is checked before the inputs are
	// used up, so a full inventory can block a craft that would free space.
	String Craft(int index, Actor who)
	{
		if (index < 0 || index >= recipes.Size()) return "";
		let r = recipes[index];
		let sp = SurvivorPlayer(who);
		if (sp && !sp.KnowsRecipe(r)) return "\cgYou don't know how to make that yet.";
		if (r.needsTable) return "\cgMake " .. r.OutputName() .. " on a Crafting Table: use one and put the materials on it.";
		if (!r.CanCraft(who)) return "\cgMissing materials for " .. r.OutputName() .. ".";
		if (SurvInvUtil.PlayerRoomFor(who, r.output) < r.outCount) return "\cgYou can't carry any more " .. GetDefaultByType(r.output).GetTag() .. ".";
		for (int i = 0; i < r.inItems.Size(); i++)
		{
			who.TakeInventory(r.inItems[i], r.inCounts[i]);
		}
		who.GiveInventory(r.output, r.outCount);
		who.A_StartSound("surv/craft", CHAN_ITEM, CHANF_UI);
		return "\cdCrafted " .. r.OutputName() .. ".";
	}
}
