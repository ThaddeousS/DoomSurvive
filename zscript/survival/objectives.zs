// The player's objectives: what NPCs (dialogue.txt `gives`) and the code have told them to do, listed on the
// objectives screen (Q, SurvObjectivesMenu in hud/menus.zs). Their names and texts are in objectives.txt.
//
// Give(p, name) lists one, Complete(p, name) ticks it off, IsDone(name) is what anything blocked by it asks
// (SurvFacilityPower: 'basement_generators' = the offices' power). Dev console: complete_objective <name>.

// One entry of objectives.txt (SurvData.objectives).
class SurvObjective
{
	Name key;
	String title;
	String text;
}

// Which ones the player has and which are done. STAT_STATIC: kept between the maps and in saves.
class SurvObjectives : Thinker
{
	Array<Name> given;		// in the order they were given
	Array<Name> done;
	bool news;				// something changed since the player last looked: the HUD's quest icon flashes

	static clearscope SurvObjectives Get()
	{
		let it = ThinkerIterator.Create("SurvObjectives", STAT_STATIC);
		return SurvObjectives(it.Next());
	}

	static SurvObjectives GetOrCreate()
	{
		let o = Get();
		if (!o)
		{
			o = new("SurvObjectives");
			o.ChangeStatNum(STAT_STATIC);
		}
		return o;
	}

	static clearscope bool IsGiven(Name key)
	{
		let o = Get();
		return o && o.given.Find(key) != o.given.Size();
	}

	static clearscope bool IsDone(Name key)
	{
		let o = Get();
		return o && o.done.Find(key) != o.done.Size();
	}

	static clearscope SurvObjective Find(Name key)
	{
		let data = SurvData.Get();
		return data ? data.FindObjective(key) : null;
	}

	// No HUD message for objectives: the quest icon flashes (SurvStatusBar.DrawQuestIcon) until the objectives
	// screen has been opened. The console log gets a line.
	void Changed(String logLine)
	{
		news = true;
		Console.PrintfEx(PRINT_HIGH | PRINT_NONOTIFY, "%s", logLine);
	}

	// Lists an objective. Nothing happens if the player has it (or has done it) already.
	static void Give(SurvivorPlayer p, Name key)
	{
		let def = Find(key);
		if (!def || IsGiven(key)) return;
		let o = GetOrCreate();
		o.given.Push(key);
		o.Changed("New objective: " .. def.title);
	}

	// Ticks an objective off; one done before anybody gave it is listed as done. False = no such one, or done already.
	static bool Complete(SurvivorPlayer p, Name key)
	{
		let def = Find(key);
		if (!def || IsDone(key)) return false;
		let o = GetOrCreate();
		if (!IsGiven(key)) o.given.Push(key);
		o.done.Push(key);
		o.Changed("Objective complete: " .. def.title);
		return true;
	}

	// Dev console command complete_objective <name> (KEYCONF alias -> netevent surv_complete_objective:<name>;
	// off in the package).
	static void CompleteCommand(SurvivorPlayer p, String what)
	{
		let data = SurvData.Get();
		if (!data) return;
		Name key = what.MakeLower();
		if (!what.Length() || !Find(key))
		{
			String list = "";
			for (int i = 0; i < data.objectives.Size(); i++) list = list .. (i ? ", " : "") .. data.objectives[i].key;
			Console.Printf("Usage: complete_objective <name>. %sObjectives: %s.",
				what.Length() ? String.Format("No objective called '%s'. ", what) : "", list);
			return;
		}
		if (!Complete(p, key)) Console.Printf("Objective '%s' is done already.", key);
	}
}
