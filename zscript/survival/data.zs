// Data-driven content: crafting recipes (recipes.txt), loot tables (loot.txt), NPC
// conversations (dialogue.txt) and night demon waves (waves.txt). The lumps are parsed once at startup by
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
	bool needsTable;	// "table": only made on a crafting table (SurvCraftingTable's screen), not by hand (C)
	bool needsCook;		// "cook": only made on a cooking table (SurvCookingTable), nowhere else

	// where it is made, for "needs a ..." lines
	clearscope String Station() const { return needsCook ? "Cooking Table" : "Crafting Table"; }

	// How many times the recipe can be made from what this actor carries; 0 = something is missing.
	clearscope int TimesFrom(Actor owner) const
	{
		if (!owner || inItems.Size() == 0) return 0;
		int times = int.Max;
		for (int i = 0; i < inItems.Size(); i++) times = min(times, owner.CountInv(inItems[i]) / inCounts[i]);
		return times;
	}

	// "4 Metal Scrap, on a Crafting Table" (where = false: without that)
	clearscope String Describe(bool where = true) const
	{
		String s = "";
		for (int i = 0; i < inItems.Size(); i++)
		{
			if (i > 0) s = s .. ", ";
			s = s .. inCounts[i] .. " " .. GetDefaultByType(inItems[i]).GetTag();
		}
		if ((needsTable || needsCook) && where) s = s .. ", on a " .. Station();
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

// A per-map wave setting (waves.txt enemies_per_wave / enemy_type_mult / enemy_wave_inter):
// each map's base value, "default" for maps not listed.
class SurvMapSetting
{
	Array<String> maps;		// lower case
	Array<double> values;
	double fallback;

	static SurvMapSetting Make(double fallback)
	{
		let s = new("SurvMapSetting");
		s.fallback = fallback;
		return s;
	}

	void Set(String mapName, double v)
	{
		String m = mapName.MakeLower();
		if (m == "default") { fallback = v; return; }
		int i = maps.Find(m);
		if (i == maps.Size()) { maps.Push(m); values.Push(v); }
		else values[i] = v;
	}

	clearscope double ValueFor(String mapName) const
	{
		int i = maps.Find(mapName.MakeLower());
		return i != maps.Size() ? values[i] : fallback;
	}
}

// A wave monster: its tier (1 = weakest) and base weight. How often it is picked
// depends on the map's enemy type multiplier (WeightAt): tiers at or below it keep most of
// their weight, tiers above it get a shrinking chance, so a higher multiplier brings
// bigger monsters more often. Tiers more than one above it never come (0 = tier 1 only).
class SurvWaveMonster
{
	class<Actor> cls;
	int tier;
	double weight;

	clearscope double WeightAt(double typeMult, double tierUp, double tierDown) const
	{
		if (tier > typeMult + 1) return 0;	// never more than one tier above the multiplier (0 = tier 1 only)
		double gap = tier - typeMult;
		if (gap > 0) return weight * tierUp ** gap;	// above the multiplier: rarer per tier above
		return weight * tierDown ** (-gap);		// below: fades slowly as the multiplier climbs
	}
}

// The world settings a game was started with (New Game's World Settings screen, CVARINFO
// surv_world_*; hud/worldsettings.zs). Copied from the CVars when a game starts (the first map
// load that finds none) into this STAT_STATIC thinker, so it is saved with the game, kept
// through the hub, and a later change on the screen only affects new games. Skill is the
// game's own skill (MAPINFO), not here. Read it through SurvWorldConfig.Get() (clearscope,
// null before the first map load: callers fall back to the defaults below).
class SurvWorldConfig : Thinker
{
	// defaults = the game before World Settings; the sliders' ranges are in MENUDEF
	const DAY_MINUTES = 10;			// real minutes for one 24h game day
	const HUNGER_MINUTES = 12.0;	// food full -> empty
	const THIRST_MINUTES = 8.0;		// water full -> empty
	const DEFAULT_STACK = 15;		// items per block, for every item that stacks
	// Player Settings (the second screen): what each survivor starts with
	const START_HEALTH = 100;
	const INV_BLOCKS = 24;			// inventory blocks (see inventory.zs)
	const START_WATER = 2;			// clean water
	const START_FOOD = 2;			// canned food

	int dayMinutes;
	double hungerMinutes;
	double thirstMinutes;
	int stackSize;
	int healthAtStart;
	int blockCount;
	int waterAtStart;
	int foodAtStart;

	static SurvWorldConfig GetOrCreate()
	{
		let it = ThinkerIterator.Create("SurvWorldConfig", STAT_STATIC);
		let c = SurvWorldConfig(it.Next());
		if (!c)
		{
			c = new("SurvWorldConfig");
			c.ChangeStatNum(STAT_STATIC);
			c.dayMinutes = clamp(ReadInt("surv_world_daymin", DAY_MINUTES), 1, 600);
			c.hungerMinutes = clamp(ReadInt("surv_world_hunger", int(HUNGER_MINUTES)), 1, 600);
			c.thirstMinutes = clamp(ReadInt("surv_world_thirst", int(THIRST_MINUTES)), 1, 600);
			c.stackSize = clamp(ReadInt("surv_world_stack", DEFAULT_STACK), 1, 999);
			c.healthAtStart = clamp(ReadInt("surv_player_health", START_HEALTH), 1, 999);
			c.blockCount = clamp(ReadInt("surv_player_invsize", INV_BLOCKS), 1, 99);
			c.waterAtStart = clamp(ReadInt("surv_player_water", START_WATER), 0, 999);
			c.foodAtStart = clamp(ReadInt("surv_player_food", START_FOOD), 0, 999);
		}
		return c;
	}

	static int ReadInt(Name cvarName, int fallback)
	{
		let cv = CVar.FindCVar(cvarName);
		return cv ? cv.GetInt() : fallback;
	}

	static clearscope SurvWorldConfig Get()
	{
		let d = SurvData.Get();
		return d ? d.config : null;
	}

	static clearscope int DayLengthTics()
	{
		let c = Get();
		return (c ? c.dayMinutes : DAY_MINUTES) * 60 * TICRATE;
	}

	static clearscope double HungerSeconds()
	{
		let c = Get();
		return (c ? c.hungerMinutes : HUNGER_MINUTES) * 60;
	}

	static clearscope double ThirstSeconds()
	{
		let c = Get();
		return (c ? c.thirstMinutes : THIRST_MINUTES) * 60;
	}

	static clearscope int ItemsPerBlock()
	{
		let c = Get();
		return c ? c.stackSize : DEFAULT_STACK;
	}

	// the survivor's inventory blocks (Player Settings "Inventory size")
	static clearscope int InvBlocks()
	{
		let c = Get();
		return c ? c.blockCount : INV_BLOCKS;
	}

	static clearscope int StartHealth()
	{
		let c = Get();
		return c ? c.healthAtStart : START_HEALTH;
	}

	static clearscope int StartWater()
	{
		let c = Get();
		return c ? c.waterAtStart : START_WATER;
	}

	static clearscope int StartFood()
	{
		let c = Get();
		return c ? c.foodAtStart : START_FOOD;
	}
}

// Which build is running: the standalone package (its IWAD has the SURVIWAD marker lump,
// standalone/surviwad.txt, never loaded in dev runs) or the dev folder. The package hides
// the dev tools: time-skip netevents, the position readout.
class SurvBuild
{
	static clearscope bool IsStandalone()
	{
		return Wads.CheckNumForFullName("surviwad.txt") >= 0;
	}
}

class SurvData : StaticEventHandler
{
	Array<SurvRecipe> recipes;
	Array<SurvLootTable> lootTables;
	Array<SurvDialogue> dialogues;	// actors/npc/npc.zs
	Array<SurvObjective> objectives;	// objectives.zs
	SurvWorldConfig config;		// this game's world settings (SurvWorldConfig.Get)

	// waves.txt
	int firstWave;			// seconds after dusk before the first wave
	int maxAlive;			// no new wave monsters while this many are alive
	SurvMapSetting perWave, typeMult, waveInter;	// enemies_per_wave / enemy_type_mult / enemy_wave_inter
	int minDistance;
	int maxDistance;		// wave spots are tried within this of a player first
	int stepMin, stepMax;		// distance_step: how much further each next monster of a wave comes in
	double tierUp, tierDown;	// monster weight factor per tier above / below the type multiplier
	double skillTypeStep;		// skill_type_step: type mult added per skill step (skill index 0-4)
	bool difficultyOverrideSet;
	String difficultyMap;
	int runtimeDifficulty;		// MAPINFO skill index, 0-4; used only on the map where it was set

	const MIN_INTERVAL = 5;		// seconds: the shortest a wave interval gets

	// Whether set_difficulty has overridden this map's MAPINFO skill for the current run.
	clearscope bool HasDifficultyOverride() const
	{
		return difficultyOverrideSet && difficultyMap ~== level.MapName;
	}

	// Current MAPINFO skill index, or the live per-map override (0-4).
	clearscope int DifficultyIndex() const
	{
		return HasDifficultyOverride() ? runtimeDifficulty : max(skill, 0);
	}

	// Set the live difficulty for this map without reloading it; 1-5 is the player-facing range.
	bool SetRuntimeDifficulty(int difficulty)
	{
		if (difficulty < 1 || difficulty > 5) return false;
		difficultyMap = level.MapName;
		runtimeDifficulty = difficulty - 1;
		difficultyOverrideSet = true;
		return true;
	}

	// What the current difficulty adds: property += property * (skill index / 4),
	// giving +0 / +25 / +50 / +75 / +100 % for difficulty 1-5.
	clearscope double SkillFactor() const
	{
		return DifficultyIndex() / 4.0;
	}

	// Monsters per wave on this map, raised by the skill.
	clearscope int EnemiesPerWave(String mapName) const
	{
		double v = perWave.ValueFor(mapName);
		return max(1, int(round(v + v * SkillFactor())));
	}

	// The chance of stronger monsters (SurvWaveMonster.WeightAt), raised by the skill: a fixed
	// skill_type_step per skill step, not a share of the map's value, so a map at 0 (tier 1 only)
	// still gets bigger monsters on higher skills.
	clearscope double EnemyTypeMult(String mapName) const
	{
		return typeMult.ValueFor(mapName) + skillTypeStep * DifficultyIndex();
	}

	// Seconds between waves, shortened by the skill.
	clearscope int WaveInterval(String mapName) const
	{
		double v = waveInter.ValueFor(mapName);
		return max(MIN_INTERVAL, int(round(v - v * SkillFactor())));
	}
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

	// the world settings first, before any handler reads them (a new game creates them)
	override void WorldLoaded(WorldEvent e)
	{
		config = SurvWorldConfig.GetOrCreate();
		if (!e.IsSaveGame)
		{
			difficultyOverrideSet = false;
			difficultyMap = "";
		}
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
		lump = -1;
		while ((lump = Wads.FindLump("OBJECTIV", lump + 1)) != -1)	// objectives.txt: short lump names have 8 letters
		{
			ParseObjectives(Wads.ReadLump(lump));
		}
		lump = -1;
		while ((lump = Wads.FindLump("DIALOGUE", lump + 1)) != -1)
		{
			ParseDialogue(Wads.ReadLump(lump));
		}
		CheckDialogue();

		firstWave = 20;
		maxAlive = 30;
		perWave = SurvMapSetting.Make(1);
		typeMult = SurvMapSetting.Make(1);
		waveInter = SurvMapSetting.Make(80);
		minDistance = 256;
		maxDistance = 768;
		stepMin = 32;
		stepMax = 96;
		tierUp = 0.25;
		tierDown = 0.8;
		skillTypeStep = 0.25;
		lump = -1;
		while ((lump = Wads.FindLump("WAVES", lump + 1)) != -1)
		{
			ParseWaves(Wads.ReadLump(lump));
		}
		if (waveMonsters.Size() == 0)
		{
			let m = new("SurvWaveMonster");
			m.cls = "SurvZombieShambler";
			m.tier = 1;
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
	// objectives.txt: objective <name> / title <text> / text <text>
	// ---------------------------------------------------------------------

	clearscope SurvObjective FindObjective(Name key) const
	{
		for (int i = 0; i < objectives.Size(); i++) if (objectives[i].key == key) return objectives[i];
		return null;
	}

	void ParseObjectives(String text)
	{
		Array<String> lines;
		text.Split(lines, "\n");
		SurvObjective o;
		for (int ln = 0; ln < lines.Size(); ln++)
		{
			String word, rest;
			[word, rest] = SplitWord(CleanLine(lines[ln]));
			if (word.Length() == 0) continue;
			if (word ~== "objective" && rest.Length())
			{
				o = new("SurvObjective");
				o.key = rest;
				o.title = rest;
				objectives.Push(o);
			}
			else if (word ~== "title" && o) o.title = rest;
			else if (word ~== "text" && o) o.text = rest;
			else Console.Printf("\cgobjectives.txt line %d: can't read '%s'", ln + 1, word);
		}
	}

	// ---------------------------------------------------------------------
	// dialogue.txt: npc <id> / gives <objective> / node <name> / say <text> / ask <node> <text> / item <class> [n] / teaches <class>
	// / by <speaker> / next <node> / when item <class> | done <objective> / takes <class> / completes <objective>
	// ---------------------------------------------------------------------

	clearscope SurvDialogue FindDialogue(Name key) const
	{
		for (int i = 0; i < dialogues.Size(); i++) if (dialogues[i].key == key) return dialogues[i];
		return null;
	}

	// The first word of s, and the rest after it.
	static String, String SplitWord(String s)
	{
		s.StripLeft();
		s.StripRight();
		int cut = s.IndexOf(" ");
		if (cut < 0) return s, "";
		String rest = s.Mid(cut + 1);
		rest.StripLeft();
		return s.Left(cut), rest;
	}

	void ParseDialogue(String text)
	{
		Array<String> lines;
		text.Split(lines, "\n");
		SurvDialogue d;
		SurvDialogueNode node;
		for (int ln = 0; ln < lines.Size(); ln++)
		{
			String word, rest;
			[word, rest] = SplitWord(CleanLine(lines[ln]));
			if (word.Length() == 0) continue;
			if (word ~== "npc" && rest.Length())
			{
				d = new("SurvDialogue");
				d.key = rest;
				dialogues.Push(d);
				node = null;
			}
			else if (word ~== "gives" && rest.Length() && d)
			{
				if (node) node.gives.Push(rest);
				else d.gives.Push(rest);
			}
			else if (word ~== "takes" && node && rest.Length()) node.takes = rest;
			else if (word ~== "completes" && node && rest.Length()) node.completes = rest;
			else if (word ~== "node" && rest.Length() && d)
			{
				node = new("SurvDialogueNode");
				node.key = rest;
				d.nodes.Push(node);
			}
			else if (word ~== "say" && node)
			{
				node.text = node.text .. (node.text.Length() ? "\n" : "") .. rest;
			}
			else if (word ~== "dies" && node) node.dies = true;
			else if (word ~== "by" && node && rest.Length()) node.speaker = rest;
			else if (word ~== "next" && node && rest.Length()) node.next = rest;
			else if (word ~== "when" && node && rest.Length())
			{
				String kind, what;
				[kind, what] = SplitWord(rest);
				if (kind ~== "item" && what.Length()) node.whenItem = what;
				else if (kind ~== "done" && what.Length()) node.whenDone = what;
				else Console.Printf("\cgdialogue.txt line %d: when item <class> or when done <objective>", ln + 1);
			}
			else if (word ~== "item" && node && rest.Length())
			{
				String cls, count;
				[cls, count] = SplitWord(rest);
				node.items.Push(cls);
				node.itemCounts.Push(count.Length() ? max(1, count.ToInt()) : 1);
			}
			else if (word ~== "teaches" && node && rest.Length()) node.teaches.Push(rest);
			else if (word ~== "ask" && node)
			{
				String target, reply;
				[target, reply] = SplitWord(rest);
				node.targets.Push(target);
				node.replies.Push(reply);
			}
			else Console.Printf("\cgdialogue.txt line %d: can't read '%s'", ln + 1, word);
		}
	}

	// Every reply must lead somewhere; a node without any gets a way out.
	void CheckDialogue()
	{
		for (int i = 0; i < dialogues.Size(); i++)
		{
			let d = dialogues[i];
			if (!d.Find('start')) Console.Printf("\cgdialogue.txt: npc '%s' has no node 'start'", d.key);
			for (int j = 0; j < d.gives.Size(); j++)
			{
				if (!FindObjective(d.gives[j])) Console.Printf("\cgdialogue.txt: npc '%s' gives '%s', which isn't in objectives.txt", d.key, d.gives[j]);
			}
			for (int j = 0; j < d.nodes.Size(); j++)
			{
				let node = d.nodes[j];
				for (int k = 0; k < node.items.Size(); k++)
				{
					class<Inventory> cls = node.items[k];
					if (!cls) Console.Printf("\cgdialogue.txt: npc '%s', node '%s': no item class '%s'", d.key, node.key, node.items[k]);
				}
				for (int k = 0; k < node.gives.Size(); k++)
				{
					if (!FindObjective(node.gives[k])) Console.Printf("\cgdialogue.txt: npc '%s', node '%s': '%s' isn't in objectives.txt", d.key, node.key, node.gives[k]);
				}
				if (node.completes != 'None' && !FindObjective(node.completes))
					Console.Printf("\cgdialogue.txt: npc '%s', node '%s': '%s' isn't in objectives.txt", d.key, node.key, node.completes);
				class<Inventory> taken = node.takes;
				if (node.takes != 'None' && !taken) Console.Printf("\cgdialogue.txt: npc '%s', node '%s': no item class '%s'", d.key, node.key, node.takes);
				class<Inventory> carried = node.whenItem;
				if (node.whenItem != 'None' && !carried) Console.Printf("\cgdialogue.txt: npc '%s', node '%s': no item class '%s'", d.key, node.key, node.whenItem);
				if (node.whenDone != 'None' && !FindObjective(node.whenDone))
					Console.Printf("\cgdialogue.txt: npc '%s', node '%s': '%s' isn't in objectives.txt", d.key, node.key, node.whenDone);
				for (int k = 0; k < node.teaches.Size(); k++)
				{
					bool found = false;
					for (int r = 0; r < recipes.Size() && !found; r++) found = recipes[r].key == node.teaches[k];
					if (!found) Console.Printf("\cgdialogue.txt: npc '%s', node '%s': no recipe for '%s'", d.key, node.key, node.teaches[k]);
				}
				if (node.next != 'None' && !d.Find(node.next))
					Console.Printf("\cgdialogue.txt: npc '%s', node '%s': no node '%s'", d.key, node.key, node.next);
				if (node.replies.Size() == 0 && !node.dies && node.next == 'None')
				{
					node.replies.Push("Leave.");
					node.targets.Push('end');
				}
				for (int k = 0; k < node.targets.Size(); k++)
				{
					if (node.targets[k] != 'end' && !d.Find(node.targets[k]))
						Console.Printf("\cgdialogue.txt: npc '%s', node '%s': no node '%s'", d.key, node.key, node.targets[k]);
				}
			}
		}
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
				if (tok[i] ~== "cook")
				{
					r.needsCook = true;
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
	//   first_wave <seconds>
	//   enemies_per_wave <map|default> <monsters>
	//   enemy_type_mult  <map|default> <multiplier>
	//   enemy_wave_inter <map|default> <seconds>
	//   max_alive <monsters>
	//   tier_up <factor>   tier_down <factor>   skill_type_step <multiplier>
	//   min_distance <units>   max_distance <units>   distance_step <min> <max>
	//   no_waves <map> [<map> ...]
	//   monster <class> <tier> <weight>
	// ---------------------------------------------------------------------

	void ParseWaves(String text)
	{
		Array<String> lines;
		text.Split(lines, "\n");
		for (int ln = 0; ln < lines.Size(); ln++)
		{
			Array<String> tok;
			String line = CleanLine(lines[ln]);
			line.Split(tok, " ", TOK_SKIPEMPTY);
			if (tok.Size() == 0) continue;
			String key = tok[0].MakeLower();

			if (key == "monster")
			{
				if (tok.Size() < 4) { Console.Printf("\cgwaves.txt line %d: monster needs class, tier, weight", ln + 1); continue; }
				class<Actor> cls = tok[1];
				if (!cls) { Console.Printf("\cgwaves.txt line %d: '%s' is not an actor class", ln + 1, tok[1]); continue; }
				let m = new("SurvWaveMonster");
				m.cls = cls;
				m.tier = max(1, tok[2].ToInt());
				m.weight = max(0, tok[3].ToDouble());
				waveMonsters.Push(m);
				continue;
			}
			if (key == "no_waves")
			{
				for (int i = 1; i < tok.Size(); i++) noWaveMaps.Push(tok[i].MakeLower());
				continue;
			}
			if (key == "enemies_per_wave" || key == "enemy_type_mult" || key == "enemy_wave_inter")
			{
				if (tok.Size() < 3) { Console.Printf("\cgwaves.txt line %d: %s needs a map (or default) and a value", ln + 1, tok[0]); continue; }
				let set = key == "enemies_per_wave" ? perWave : key == "enemy_type_mult" ? typeMult : waveInter;
				set.Set(tok[1], max(0, tok[2].ToDouble()));
				continue;
			}
			if (tok.Size() < 2) { Console.Printf("\cgwaves.txt line %d: '%s' needs a value", ln + 1, tok[0]); continue; }
			double v = tok[1].ToDouble();
			double lim = tok.Size() > 2 ? tok[2].ToDouble() : v;
			if (key == "min_distance") minDistance = max(0, int(v));
			else if (key == "max_distance") maxDistance = max(0, int(v));
			else if (key == "distance_step") { stepMin = max(0, int(v)); stepMax = max(stepMin, int(lim)); }
			else if (key == "first_wave") firstWave = max(0, int(v));
			else if (key == "tier_up") tierUp = v;
			else if (key == "tier_down") tierDown = v;
			else if (key == "skill_type_step") skillTypeStep = max(0, v);
			else if (key == "max_alive") maxAlive = max(1, int(v));
			else Console.Printf("\cgwaves.txt line %d: unknown setting '%s'", ln + 1, tok[0]);
		}
	}

	// The chance (0..1) that a wave monster picked at this type multiplier is above tier 1,
	// and the highest tier that can come (debug readout).
	clearscope double HigherTierChance(double typeMult, out int maxTier) const
	{
		double total = 0, higher = 0;
		maxTier = 0;
		for (int i = 0; i < waveMonsters.Size(); i++)
		{
			double w = waveMonsters[i].WeightAt(typeMult, tierUp, tierDown);
			if (w <= 0) continue;
			total += w;
			if (waveMonsters[i].tier > 1) higher += w;
			maxTier = max(maxTier, waveMonsters[i].tier);
		}
		return total > 0 ? higher / total : 0;
	}

	// Picks a monster for a wave at this enemy type multiplier, by weight (SurvWaveMonster.WeightAt).
	class<Actor> PickWaveMonster(double typeMult)
	{
		double total = 0;
		for (int i = 0; i < waveMonsters.Size(); i++) total += waveMonsters[i].WeightAt(typeMult, tierUp, tierDown);
		if (total <= 0) return null;
		double pick = FRandom[SurvWave](0, total);
		for (int i = 0; i < waveMonsters.Size(); i++)
		{
			pick -= waveMonsters[i].WeightAt(typeMult, tierUp, tierDown);
			if (pick <= 0) return waveMonsters[i].cls;
		}
		return waveMonsters[waveMonsters.Size() - 1].cls;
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
}
