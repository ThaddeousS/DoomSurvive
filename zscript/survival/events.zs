// Player commands sent from keys and menus as network events. (Demon waves: waves.zs)

class SurvEvents : EventHandler
{
	// A fresh game (the first map's first load, not a save or a hub return): the opening
	// cutscene (intro.zs), then the first-steps hint (hint.zs). Standalone only; dev runs with
	// surv_forceintro 1 (cutscene, then hint) or surv_forcehint 1 (the hint at once).
	override void WorldLoaded(WorldEvent e)
	{
		if (e.IsSaveGame || e.IsReopen || level.MapName != "CANYON") return;
		if (SurvBuild.IsStandalone() || surv_forceintro) SurvIntro.Start(true);
		else if (surv_forcehint) SurvIntro.ShowHint();
	}

	// Placement mode uses the wheel to rotate its ghost; otherwise the wheel cycles
	// through hotbar slots. Attack places a ghost, alt attack cancels placement.
	override bool InputProcess(InputEvent e)
	{
		if (e.Type != InputEvent.Type_KeyDown || gamestate != GS_LEVEL || Menu.GetCurrentMenu()) return false;
		let p = SurvivorPlayer(players[consoleplayer].mo);
		if (!p) return false;
		if (e.KeyScan == InputEvent.Key_MWheelUp || e.KeyScan == InputEvent.Key_MWheelDown)
		{
			int direction = e.KeyScan == InputEvent.Key_MWheelUp ? 1 : -1;
			if (p.placingItem != 'None') SendNetworkEvent("surv_place_rotate", direction);
			else SendNetworkEvent("surv_hotbar_cycle", direction);
			return true;
		}
		if (p.placingItem == 'None') return false;
		String b = Bindings.GetBinding(e.KeyScan);
		if (b ~== "+attack")
		{
			SendNetworkEvent("surv_place_confirm");
			return true;
		}
		if (b ~== "+altattack")
		{
			SendNetworkEvent("surv_place_cancel");
			return true;
		}
		return false;
	}

	// -----------------------------------------------------------------------
	// Commands: "netevent surv_drink" etc. (bound in KEYCONF), and the craft menu.
	// -----------------------------------------------------------------------

	// A store of one tool (surv_store): the dragged one (its unit) goes.
	static void PickToolUnit(SurvivorPlayer p, class<Inventory> cls, int unit)
	{
		let t = SurvWeapon(p.FindInventory(cls));
		if (t && unit >= 0) t.MoveUnitToEnd(unit);
	}

	// Dev console command "give_item <name> [amount]" (KEYCONF alias -> netevent surv_give_item:<name> <amount>; off in the
	// package, like spawn_enemy): gives the player that many (GIVE_MAX at most) of an item, through the inventory's room
	// check (one at a time: what doesn't fit isn't given, and the count says so). name: the item's name with _ for spaces
	// (metal_scrap, glass_bottle, clean_water), case ignored, or its class name (SurvScrapMetal, Clip). None or unknown: lists the names.
	const GIVE_MAX = 999;

	// Includes placeable kits and consumables when they have an inventory icon and appear in the grids.
	static bool Givable(class<Actor> c)
	{
		let ic = (class<Inventory>)(c);
		if (!ic || ic.IsAbstract()) return false;
		String cn = ic.GetClassName();
		if (!(cn.Left(4) ~== "Surv") && !(ic is "Ammo")) return false;
		if (!SurvInvUtil.IconFor(ic).IsValid()) return false;
		if (GetDefaultByType(ic).GetTag() ~== cn) return false;	// no tag: a base class (SurvWeapon), never in play
		return ic is "SurvResource" || ic is "SurvConsumable" || ic is "Ammo" || ic is "Weapon"
			|| ic is "SurvBarricadeKit" || ic is "SurvPlaceableItem" || ic is "SurvAttachment";
	}

	// The name give_item shows and accepts: the tag, lower case, _ for spaces.
	static String ShortName(class<Inventory> c)
	{
		String t = GetDefaultByType(c).GetTag();
		t = t.MakeLower();
		t.Replace(" ", "_");
		return t;
	}

	static class<Inventory> FindGivable(String what)
	{
		if (!what.Length()) return null;
		class<Actor> exact = what;
		if (exact && Givable(exact)) return (class<Inventory>)(exact);
		String w = what.MakeLower();
		w.Replace(" ", "_");
		for (int i = 0; i < AllActorClasses.Size(); i++)
		{
			let c = AllActorClasses[i];
			if (Givable(c) && ShortName((class<Inventory>)(c)) == w) return (class<Inventory>)(c);
		}
		return null;
	}

	void GiveItemCommand(SurvivorPlayer p, String what, int amount)
	{
		amount = clamp(amount > 0 ? amount : 1, 1, GIVE_MAX);
		let cls = FindGivable(what);
		if (!cls)
		{
			Array<String> names;
			for (int i = 0; i < AllActorClasses.Size(); i++)
			{
				let c = AllActorClasses[i];
				if (!Givable(c)) continue;
				String n = ShortName((class<Inventory>)(c));
				if (names.Find(n) == names.Size()) names.Push(n);
			}
			String list = "";
			for (int i = 0; i < names.Size(); i++) list = list .. (i ? ", " : "") .. names[i];
			Console.Printf("Usage: give_item <name> [amount 1-%d]. %sNames: %s (or a class name).", GIVE_MAX,
				what.Length() ? String.Format("No item called '%s'. ", what) : "", list);
			return;
		}
		int before = p.CountInv(cls);
		for (int i = 0; i < amount; i++)
		{
			int had = p.CountInv(cls);
			p.GiveInventory(cls, 1);
			if (p.CountInv(cls) <= had) break;	// no room (or at its limit)
		}
		int given = p.CountInv(cls) - before;
		Console.Printf("Gave %d of %d %s%s.", given, amount, GetDefaultByType(cls).GetTag(), given < amount ? " (no room for the rest)" : "");
	}

	// Dev console command give_recipe <name>: the output tag with underscores or its output class name.
	static String RecipeShortName(SurvRecipe recipe)
	{
		String recipeName = GetDefaultByType(recipe.output).GetTag().MakeLower();
		recipeName.Replace(" ", "_");
		return recipeName;
	}

	static SurvRecipe FindRecipe(String what)
	{
		if (!what.Length()) return null;
		String shortName = what.MakeLower();
		shortName.Replace(" ", "_");
		let data = SurvData.Get();
		for (int i = 0; data && i < data.recipes.Size(); i++)
		{
			let recipe = data.recipes[i];
			String className = recipe.output.GetClassName();
			if (className ~== what || RecipeShortName(recipe) == shortName) return recipe;
		}
		return null;
	}

	void GiveRecipeCommand(SurvivorPlayer p, String what)
	{
		let data = SurvData.Get();
		if (what ~== "all")
		{
			if (!data)
			{
				Console.Printf("No recipes are loaded.");
				return;
			}
			bool learnedAny = false;
			for (int i = 0; i < data.recipes.Size(); i++)
			{
				let recipe = data.recipes[i];
				if (!p.KnowsRecipe(recipe))
				{
					p.LearnRecipe(recipe);
					learnedAny = true;
				}
			}
			Console.Printf(learnedAny ? "Learned every recipe." : "Already know every recipe.");
			return;
		}
		let recipe = FindRecipe(what);
		if (!recipe)
		{
			Array<String> names;
			for (int i = 0; data && i < data.recipes.Size(); i++)
			{
				String recipeName = RecipeShortName(data.recipes[i]);
				if (names.Find(recipeName) == names.Size()) names.Push(recipeName);
			}
			String list = "";
			for (int i = 0; i < names.Size(); i++) list = list .. (i ? ", " : "") .. names[i];
			Console.Printf("Usage: give_recipe <name>. %sRecipes: %s (or an output class name).",
				what.Length() ? String.Format("No recipe called '%s'. ", what) : "", list);
			return;
		}
		if (p.KnowsRecipe(recipe))
		{
			Console.Printf("Already know the %s recipe.", recipe.OutputName());
			return;
		}
		p.LearnRecipe(recipe);
		Console.Printf("Learned recipe: %s.", recipe.OutputName());
	}

	override void NetworkProcess(ConsoleEvent e)
	{
		if (e.Player < 0 || e.Player >= MAXPLAYERS || !playeringame[e.Player]) return;
		let p = SurvivorPlayer(players[e.Player].mo);
		if (!p || p.health <= 0) return;

		if (e.Name ~== "surv_set_difficulty")
		{
			if (SurvBuild.IsStandalone()) return;
			int difficulty = e.Args[0];
			if (difficulty < 1 || difficulty > 5)
			{
				Console.Printf("Usage: set_difficulty <1-5>.");
				return;
			}
			let data = SurvData.Get();
			if (!data || !data.SetRuntimeDifficulty(difficulty))
			{
				Console.Printf("Could not set the current map difficulty.");
				return;
			}
			let waves = SurvWaves(EventHandler.Find("SurvWaves"));
			if (waves) waves.DifficultyChanged();
			Console.Printf("Current map difficulty set to %d (subsequent wave scaling +%d%%). Engine damage and ammo factors are unchanged.",
				difficulty, (difficulty - 1) * 25);
		}
		else if (e.Name.Left(15) ~== "surv_give_item:")	// dev console command give_item (KEYCONF alias)
		{
			if (!SurvBuild.IsStandalone()) GiveItemCommand(p, e.Name.Mid(15), e.Args[0]);
		}
		else if (e.Name.Left(17) ~== "surv_give_recipe:")
		{
			if (!SurvBuild.IsStandalone()) GiveRecipeCommand(p, e.Name.Mid(17));
		}
		else if (e.Name.Left(24) ~== "surv_complete_objective:")	// dev console command complete_objective
		{
			if (!SurvBuild.IsStandalone()) SurvObjectives.CompleteCommand(p, e.Name.Mid(24));
		}
		else if (e.Name ~== "surv_objectives_seen")	// the objectives screen is open: the HUD's icon stops flashing
		{
			let o = SurvObjectives.Get();
			if (o) o.news = false;
		}
		else if (e.Name ~== "surv_recipes_seen")	// the crafting screen (C) is open: the HUD's gear stops flashing
		{
			p.recipeNews = false;
		}
		else if (e.Name ~== "surv_recipe_shown")	// a recipe grid that showed this one (SurvData.recipes index) closed: not NEW any more
		{
			let data = SurvData.Get();
			if (data && e.Args[0] >= 0 && e.Args[0] < data.recipes.Size()) p.RecipeSeen(data.recipes[e.Args[0]]);
		}
		else if (e.Name ~== "surv_hands_open")		// C: crafting by hand (then surv_table_craft)
		{
			SurvHandCraft.Open(p);
		}
		else if (e.Name ~== "surv_take")		// loot screen: args = content index, amount (0 = all)
		{
			let c = p.ReachableContainer();
			if (!c) return;
			int moved, wanted;
			[moved, wanted] = c.TakeTo(p, e.Args[0], e.Args[1]);
			if (moved < wanted) p.Notify("\cgNo room in your inventory.");
		}
		else if (e.Name ~== "surv_takeall")
		{
			let c = p.ReachableContainer();
			if (c) TakeAll(p, c);
		}
		else if (e.Name.Left(11) ~== "surv_store:")	// "surv_store:<class>", args = amount (0 = all), tool unit (-1 = any)
		{
			let c = p.ReachableContainer();
			class<Inventory> cls = e.Name.Mid(11);
			if (!c || !cls) return;
			PickToolUnit(p, cls, e.Args[1]);
			if (c.StoreFrom(p, cls, e.Args[0]) <= 0) p.Notify("\cgThe " .. c.GetTag() .. " is full.");
		}
		else if (e.Name ~== "surv_table_craft")	// arg = the recipe (SurvData.recipes index), made once
		{
			let t = p.ReachableTable();
			if (t) t.CraftFor(p, e.Args[0]);
		}
		else if (e.Name.Left(17) ~== "surv_machine_put:")	// machine screen: "surv_machine_put:<class>" (one item)
		{
			let m = p.ReachableMachine();
			class<Inventory> cls = e.Name.Mid(17);
			if (m && cls) m.Insert(p, cls);
		}
		else if (e.Name ~== "surv_machine_take")	// arg = slot
		{
			let m = p.ReachableMachine();
			if (m) m.TakeOut(p, e.Args[0]);
		}
		else if (e.Name ~== "surv_machine_closed" || e.Name ~== "surv_table_closed")	// its screen closed:
		{										// announce what was learned there
			if (e.Name ~== "surv_machine_closed") p.openMachine = null;
			else p.openTable = null;
			p.AnnounceLearned();
		}
		else if (e.Name ~== "surv_machine_learn")	// looking at a machine's ghosted part
		{
			let m = p.ReachableMachine();
			if (m) m.LearnRequired(p);
		}
		else if (e.Name.Left(9) ~== "surv_use:")	// from the inventory screen: "surv_use:<class>", arg = tool unit (-1 = any)
		{
			class<Inventory> cls = e.Name.Mid(9);
			let item = cls ? p.FindInventory(cls) : null;
			let tool = SurvWeapon(item);
			if (tool && e.Args[0] >= 0) tool.activeUnit = clamp(e.Args[0], 0, max(0, tool.Amount - 1));
			if (item is "Weapon") p.A_SelectWeapon((class<Weapon>)(cls));
			else if (item && SurvInvUtil.IsUsable(item)) p.UseInventory(item);
		}
		else if (e.Name ~== "surv_slot")		// key 1-9 (via PickWeapon) or a hotbar click: arg = slot 1-9
		{
			p.UseHotbar(e.Args[0] - 1);
		}
		else if (e.Name ~== "surv_hotbar_cycle")	// mouse wheel: arg = direction (+1 / -1)
		{
			p.CycleHotbar(e.Args[0]);
		}
		else if (e.Name.Left(16) ~== "surv_hotbar_set:")	// "surv_hotbar_set:<class>", arg = slot 0-8
		{
			class<Inventory> cls = e.Name.Mid(16);
			let def = cls ? GetDefaultByType(cls) : null;
			if (def && SurvInvUtil.CanHotbar(def)) p.HotbarSet(e.Args[0], cls, e.Args[1]);	// arg 2 = which grid block of a tool
		}
		else if (e.Name ~== "surv_npc_talked")		// the talk screen closed, whatever was said: its objectives and parting gifts
		{
			if (p.openNPC && p.openDialogue == 'None') p.openNPC.TalkOver(p);
			p.AnnounceLearned();						// what it gave and taught (SurvNPC.NodeShown)
		}
		else if (e.Name.Left(14) ~== "surv_npc_node:")	// the talk screen shows a node that gives or teaches something
		{
			if (p.openNPC && p.openDialogue == 'None') p.openNPC.NodeShown(p, e.Name.Mid(14));	// handled once the game goes on: the screen may be closed
		}
		else if (e.Name.Left(15) ~== "surv_npc_asked:")	// a reply picked on the talk screen: never offered again
		{
			if (p.openNPC && p.openDialogue == 'None') p.openNPC.Asked(e.Name.Mid(15));
		}
		else if (e.Name.Left(14) ~== "surv_npc_seen:")	// a node shown on the talk screen
		{
			if (p.openDialogue != 'None') SurvGroupTalk.NodeShown(p, e.Name.Mid(14));	// a group talk: whose turn it is
			else if (p.openNPC) p.openNPC.Seen(e.Name.Mid(14));
		}
		else if (e.Name ~== "surv_npc_left")			// the talk screen closed before its `dies` node: last words anyway
		{
			if (p.openNPC && p.openDialogue == 'None') p.openNPC.LeftEarly();	// not ReachableNPC: walking off closes it too
		}
		else if (e.Name ~== "surv_group_closed")		// a group talk's screen closed
		{
			SurvGroupTalk.Closed(p);
		}
		else if (e.Name ~== "surv_npc_dies")			// the talk screen shows a `dies` node (dialogue.txt)
		{
			let npc = p.ReachableNPC();
			if (npc) npc.dying = true;
		}
		else if (e.Name ~== "surv_elevator")			// arg = floor (0 = B1, 1..10, SurvElevatorButtons.LEVEL_B2)
		{
			let b = p.ReachableButtons();
			if (b) b.Press(p, e.Args[0]);
		}
		else if (e.Name.Left(10) ~== "surv_drop:")	// drag off the inventory: "surv_drop:<class>", arg = amount
		{
			class<Inventory> cls = e.Name.Mid(10);
			if (cls) p.DropFromGrid(cls, e.Args[0], e.Args[1]);	// arg 2 = tool unit
		}
		else if (e.Name.Left(11) ~== "surv_split:")	// right-click a stack: "surv_split:<class>"
		{
			class<Inventory> cls = e.Name.Mid(11);
			if (cls) p.SplitOne(cls);
		}
		else if (e.Name.Left(11) ~== "surv_merge:")	// right-click a single: "surv_merge:<class>"
		{
			class<Inventory> cls = e.Name.Mid(11);
			if (cls) p.MergeOne(cls);
		}
		else if (e.Name ~== "surv_hotbar_swap")		// args = slot, slot (0-8)
		{
			p.HotbarSwap(e.Args[0], e.Args[1]);
		}
		else if (e.Name ~== "surv_place_rotate")	// placement mode: arg = +1 / -1 (mouse wheel)
		{
			p.RotatePlacement(e.Args[0]);
		}
		else if (e.Name ~== "surv_place_confirm")
		{
			p.ConfirmPlacement();
		}
		else if (e.Name ~== "surv_place_cancel")
		{
			p.StopPlacing();
		}
		else if (e.Name ~== "surv_hotbar_clear")	// arg = slot (0-8)
		{
			p.HotbarSet(e.Args[0], null);
		}
		else if (e.Name.Left(12) ~== "surv_attach:")	// "surv_attach:<class>": equip an attachment from the grid
		{
			class<SurvAttachment> cls = e.Name.Mid(12);
			if (cls) p.SetAttachment(cls);
		}
		else if (e.Name ~== "surv_detach")		// take the equipped attachment off, back into the grid
		{
			p.SetAttachment(null);
		}
		else if (e.Name ~== "surv_learnall")	// debug: console "netevent surv_learnall"
		{
			if (SurvBuild.IsStandalone()) return;	// dev only: not in the package
			let data = SurvData.Get();
			for (int i = 0; data && i < data.recipes.Size(); i++) p.LearnRecipe(data.recipes[i]);
			p.Notify("You know every recipe.");
		}
		else if (e.Name ~== "surv_drink")
		{
			if (!UseFirst(p, "SurvCleanWater", "SurvDirtyWater")) p.Notify("You have nothing to drink.");
		}
	}

	// Takes everything that fits, in container order, and reports what was left.
	static void TakeAll(SurvivorPlayer p, SurvContainer c)
	{
		String took = "";
		String left = "";
		int i = 0;
		while (i < c.contentClass.Size())
		{
			let cls = c.contentClass[i];
			String tag = GetDefaultByType(cls).GetTag();
			int moved, wanted;
			[moved, wanted] = c.TakeTo(p, i, 0);
			if (moved > 0) took = took .. (took.Length() ? ", " : "") .. moved .. " " .. tag;
			if (moved < wanted) left = left .. (left.Length() ? ", " : "") .. (wanted - moved) .. " " .. tag;
			// TakeTo deletes the entry when it's emptied; otherwise move on.
			if (i < c.contentClass.Size() && c.contentClass[i] == cls) i++;
		}
		if (took.Length()) p.Notify("Took " .. took .. ".");
		if (left.Length()) p.Notify("\cgNo room for " .. left .. ".");
	}

	// Uses the first item the player has. Returns false if they had none.
	// (If they had one but didn't need it, the item prints why and we return true.)
	static bool UseFirst(Actor p, class<Inventory> a, class<Inventory> b = null)
	{
		let item = p.FindInventory(a);
		if (!item && b) item = p.FindInventory(b);
		if (!item) return false;
		p.UseInventory(item);
		return true;
	}
}
