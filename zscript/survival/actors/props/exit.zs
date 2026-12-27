// The exit console. It starts broken (sparking); using it with a Switch
// Assembly (crafted, see recipes.txt) repairs it, and using it once repaired
// ends the level (goes to the map's Next in MAPINFO).

class SurvExitSwitch : Actor
{
	bool repaired;

	Default
	{
		Tag "Exit Switch";
		Radius 16;
		Height 48;
		+SOLID
		+NOGRAVITY
		+DONTTHRUST
		+NOBLOOD
		+NOTAUTOAIMED
	}

	States
	{
	Spawn:		// broken: dead panel, sparking now and then
		SVXS A 1;
		Loop;
	Ready:		// repaired: red "ready" light blinks
		SVXS C 18 Bright;
		SVXS B 18;
		Loop;
	Thrown:
		SVXS D -1 Bright;
		Stop;
	}

	clearscope String GetPrompt(Actor user) const
	{
		if (repaired) return "Activate exit switch";
		if (user && user.CountInv("SurvSwitchPart") > 0) return "Repair exit switch";
		return "Exit switch (broken: needs a Switch Assembly)";
	}

	override void Tick()
	{
		Super.Tick();
		if (!repaired && !IsFrozen() && Random[SurvSpark](0, 99) < 6) Sparks();
	}

	void Sparks()
	{
		for (int i = Random[SurvSpark](3, 7); i > 0; i--)
		{
			A_SpawnParticle(Random[SurvSpark](0, 1) ? Color(255, 210, 60) : Color(255, 255, 230),
				SPF_FULLBRIGHT | SPF_RELATIVE, Random[SurvSpark](12, 24), 2,
				0, 8, FRandom[SurvSpark](-6, 6), 38,
				FRandom[SurvSpark](0.5, 2), FRandom[SurvSpark](-1.5, 1.5), FRandom[SurvSpark](0.5, 2.5),
				0, 0, -0.25);
		}
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p || p.health <= 0) return false;

		if (!repaired)
		{
			if (p.CountInv("SurvSwitchPart") <= 0)
			{
				p.LearnRecipesFor("SurvSwitchPart");		// seeing what it needs teaches how to make it
				p.Notify("\cgThe exit switch is broken. Craft a Switch Assembly to repair it.");
				p.A_StartSound("*usefail", CHAN_VOICE);
				return true;
			}
			p.TakeInventory("SurvSwitchPart", 1);
			repaired = true;
			SetStateLabel("Ready");
			A_StartSound("switches/normbutn", CHAN_BODY);
			p.Notify("\cdYou fit the new switch assembly. The exit is working again.");
			return true;
		}

		SetStateLabel("Thrown");
		A_StartSound("switches/exitbutn", CHAN_BODY);
		level.ExitLevel(0, false);
		return true;
	}
}
