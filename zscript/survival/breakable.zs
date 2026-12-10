// Breakable world props: mixed into SurvContainer (loot containers) and SurvProp
// (furniture). Every such prop has a Health, a Drops list and a BREAKABLE flag. A
// breakable one can be smashed with a melee weapon (other damage does nothing;
// bullets just stop on it). At 0 health it breaks apart (the class's Die calls
// BreakApart): its Drops (a container: and its contents) spill onto the floor.
//   +SURVCONTAINER.BREAKABLE / +SURVPROP.BREAKABLE
//   SurvContainer.Drops "SurvWoodPlank 1-2, SurvScrapMetal 1";   // class [n | min-max], ...
//   SurvContainer.DebrisColor "88 64 40";                         // splinters when it breaks
//   SurvContainer.BreakSound "surv/break";
// As it takes damage it shows cracked models: health <= 75 % slight cracks, <= 50 %
// more and bigger ones, <= 25 % lots of big cracks and holes. CrackFrames lists the
// sprite frames that have cracked copies; each gets three consecutive frames, the
// first at CrackStart (meshes/<object>/; make_models.py Mesh.save cracks). Empty CrackStart = no cracks.
//   SurvContainer.CrackFrames "AB"; SurvContainer.CrackStart "C";  // A -> C D E, B -> F G H
// The class needs a "Broken" state (what's left once it breaks; TNT1 = nothing).

mixin class SurvBreakable
{
	String drops;
	color debrisColor;
	Sound breakSound;
	String crackFrames;
	String crackStart;
	property Drops: drops;
	property DebrisColor: debrisColor;
	property BreakSound: breakSound;
	property CrackFrames: crackFrames;
	property CrackStart: crackStart;
	int breakFlags;
	flagdef Breakable: breakFlags, 0;

	int crackIntact;	// the uncracked frame the state (or the class's code) shows
	int crackShown;		// the frame UpdateCracks last set

	// What breaking it drops ("Class [n | min-max], ..."); a variant can add to it.
	virtual String BreakDrops() { return drops; }

	// 0 intact, 1-3 = cracked (health <= 75 / 50 / 25 %).
	clearscope int CrackStage() const
	{
		if (!bBreakable) return 0;
		double f = double(health) / max(1, SpawnHealth());
		if (f <= 0.25) return 3;
		if (f <= 0.5) return 2;
		if (f <= 0.75) return 1;
		return 0;
	}

	// Every tic: show the cracked copy of the current frame, if it has one. A frame
	// change made by anyone else (a new state, a variant) becomes the intact frame.
	void UpdateCracks()
	{
		if (crackStart.Length() == 0) return;
		if (frame != crackShown) crackIntact = frame;
		int k = crackFrames.IndexOf(String.Format("%c", 65 + crackIntact));
		int stage = CrackStage();
		frame = (stage > 0 && k >= 0) ? crackStart.ByteAt(0) - 65 + k * 3 + stage - 1 : crackIntact;
		crackShown = frame;
	}

	// Only melee hits from a player count (a wrench, the fist), and only on breakable props.
	override int DamageMobj(Actor inflictor, Actor source, int damage, Name mod, int flags, double angle)
	{
		if (!bBreakable || !IsMeleeHit(source)) return 0;
		return Super.DamageMobj(inflictor, source, damage, mod, flags, angle);
	}

	static bool IsMeleeHit(Actor source)
	{
		return source && source.player && source.player.ReadyWeapon && source.player.ReadyWeapon.bMeleeWeapon;
	}

	// Spill the items, splinters, dust and the crash; then the Broken state.
	void BreakApart(Array<class<Inventory> > cls, Array<int> amt)
	{
		for (int i = 0; i < cls.Size(); i++) SpawnDrop(cls[i], amt[i]);
		A_StartSound(breakSound, CHAN_BODY);
		for (int i = 0; i < 28; i++)		// splinters
		{
			A_SpawnParticle(debrisColor, 0, random[pbreak](25, 45), frandom[pbreak](2, 4.5), 0,
				frandom[pbreak](-radius, radius), frandom[pbreak](-radius, radius), frandom[pbreak](4, height),
				frandom[pbreak](-2.5, 2.5), frandom[pbreak](-2.5, 2.5), frandom[pbreak](1, 5),
				0, 0, -0.35);
		}
		for (int i = 0; i < 6; i++)		// dust
		{
			A_SpawnParticle(Color(150, 140, 120), 0, 40, 10, 0,
				frandom[pbreak](-radius, radius), frandom[pbreak](-radius, radius), frandom[pbreak](0, height * 0.6),
				frandom[pbreak](-0.4, 0.4), frandom[pbreak](-0.4, 0.4), frandom[pbreak](0.2, 0.8),
				0, 0, 0, 0.5, -1, -0.15);
		}
		bShootable = false;
		bSolid = false;
		SetStateLabel("Broken");
	}

	// Adds "Class [n | min-max], ..." to the lists.
	static void ParseDrops(String list, out Array<class<Inventory> > cls, out Array<int> amt)
	{
		Array<String> entries;
		list.Split(entries, ",", TOK_SKIPEMPTY);
		for (int i = 0; i < entries.Size(); i++)
		{
			Array<String> tok;
			entries[i].Split(tok, " ", TOK_SKIPEMPTY);
			if (tok.Size() == 0) continue;
			class<Inventory> c = tok[0];
			if (!c)
			{
				Console.Printf("\cgDrops: '%s' is not an inventory class", tok[0]);
				continue;
			}
			int n = 1;
			if (tok.Size() > 1)
			{
				Array<String> range;
				tok[1].Split(range, "-", TOK_SKIPEMPTY);
				n = range.Size() > 1 ? random[pbreak](range[0].ToInt(), range[1].ToInt()) : tok[1].ToInt();
			}
			if (n <= 0) continue;
			int idx = cls.Find(c);
			if (idx == cls.Size()) { cls.Push(c); amt.Push(n); }
			else amt[idx] += n;
		}
	}

	// One pickup of 'amount', tossed out of the wreck.
	void SpawnDrop(class<Inventory> cls, int amount)
	{
		let it = Inventory(Spawn(cls, pos + (frandom[pbreak](-radius, radius) * 0.5, frandom[pbreak](-radius, radius) * 0.5, height * 0.5)));
		if (!it) return;
		it.Amount = amount;
		it.bDropped = true;
		it.Vel = (frandom[pbreak](-2.5, 2.5), frandom[pbreak](-2.5, 2.5), frandom[pbreak](2, 4));
	}
}
