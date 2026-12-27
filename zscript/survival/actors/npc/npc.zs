// People the player can talk to. Using one opens SurvTalkMenu with its conversation from
// dialogue.txt (SurvData.dialogues). They can't be searched, broken or hurt, and monsters
// ignore them.
//
// Short lines without a conversation: Say("...") puts yellow text in the world over the NPC's
// head (SurvSpeechGlyph: whatever stands in front hides it) that fades away after a moment.
// SurvNPC.Hint is one it says by itself when a player comes within HintRange, again HINT_DELAY
// tics after each time it has faded while they stay there, until they first talk.
//
// A new NPC: a SurvNPC (one that walks about: a SurvWalkingNPC; one that fights at night: a SurvArmedNPC) in a file of its own in this folder, with a Tag
// (its name on the screen), SurvNPC.Dialogue (its id in dialogue.txt), SurvNPC.Hint (optional), a sprite, an
// ednum in MAPINFO and an #include in zscript.zs after this file. Each NPC's file: seated_marine.zs, jane.zs, marine.zs.

// One thing an NPC says, and the player's replies.
class SurvDialogueNode
{
	Name key;
	String text;				// what the NPC says
	Array<String> replies;
	bool dies;					// its last words: the screen closes by itself and the NPC dies
	String speaker;				// `by <name>`: who says it, in a group talk (SurvGroupTalk; the name over the text); empty = the NPC
	Name next;					// `next <node>`: no replies, only "Continue" to that node (never remembered as a picked reply)
	Array<Name> targets;		// the node each reply leads to ('end' = close)
	Array<Name> items;			// `item <class> [n]`: given to the player the first time this node is shown ...
	Array<int> itemCounts;		// ... this many of each
	Name whenItem;				// `when item <class>`: a later conversation opens here while the player carries one
	Name whenDone;				// `when done <objective>`: every conversation opens here once that objective is done
	Array<Name> gives;			// `gives <objective>` in a node: given when it has been shown (before the first node: SurvDialogue.gives)
	Name takes;					// `takes <class>`: the player hands over one when it is shown ...
	Name completes;				// `completes <objective>`: ... and this is done (without the item: neither)
	Array<Name> teaches;		// `teaches <output class>`: recipes the player learns when it is shown
}

// One NPC's conversation.
class SurvDialogue
{
	Name key;
	Array<SurvDialogueNode> nodes;
	Array<Name> gives;			// objectives (objectives.txt) the player has once they've talked

	clearscope SurvDialogueNode Find(Name node) const
	{
		for (int i = 0; i < nodes.Size(); i++) if (nodes[i].key == node) return nodes[i];
		return null;
	}

	// Its `dies` node (the NPC's last words), or null if it has none.
	clearscope SurvDialogueNode LastWords() const
	{
		for (int i = 0; i < nodes.Size(); i++) if (nodes[i].dies) return nodes[i];
		return null;
	}
}

// One letter of a line an NPC says (SurvNPC.Say): a sprite that always faces the camera. All
// of a line's letters stand at the same point over its head, each shifted sideways along the
// view (SpriteOffset), so the line reads left to right from any side. The images are
// graphics/npctext/<hex code>.png, the big font in yellow (tools/make/make_fonts.py).
class SurvSpeechGlyph : Actor
{
	double lineX;				// its left edge from the line's middle, in font pixels

	Default
	{
		+NOINTERACTION
		+NOGRAVITY
		+NOBLOCKMAP
		+DONTSPLASH
		+NOTONAUTOMAP
		+FORCEXYBILLBOARD
		Radius 8;
		Height 12;
	}
	States
	{
	Spawn:
		SVHT A -1 Bright;		// any image: picnum is drawn instead
		Stop;
	}

	static TextureID Find(int c)
	{
		return TexMan.CheckForTexture(String.Format("graphics/npctext/%04X.png", c), TexMan.Type_Any);
	}

	void Place(Vector3 at, double size, double a)
	{
		if (at != pos) SetOrigin(at, true);
		scale = (size, size);
		SpriteOffset = (lineX * size, 0);
		A_SetRenderStyle(a, a < 1 ? STYLE_Translucent : STYLE_Normal);
	}
}

class SurvNPC : Actor
{
	Name dialogue;
	bool dying;					// its last words are on the talk screen: dies when the game goes on
	bool dead;					// can't be talked to any more
	int lastWordsLeft;			// left its conversation early: saying its last words over its head, dies when they're done
	int timesTalked;			// conversations opened so far (saved, kept through the hub)
	Name openNode;				// where the conversation that is open began (Used: FirstNode)
	Array<Name> reached;		// nodes whose items it has handed over (saved): never given twice
	Array<String> askedReplies;	// replies the player has picked (lower case, saved): never offered again (SurvTalkMenu)
	Array<Name> seenNodes;		// nodes the player has been shown (saved): a later conversation offers their replies not yet asked
	bool scripted;				// a cutscene moves it (SurvAtriumScene): its own behaviour waits
	String hint;				// said by itself to a player nearby who hasn't talked to it yet
	double hintRange;
	property Dialogue: dialogue;
	property Hint: hint;
	property HintRange: hintRange;

	const CHECK_TICS = 5;		// how often it looks for players
	const SAY_TICS = 105;		// a line stays this long ...
	const SAY_FADE = 35;		// ... then fades over this long
	const HINT_DELAY = 175;		// from a hint fading away to the next one
	const SAY_SCALE = 0.55;		// the line's text size, map units per font pixel
	const SAY_SPACE = 8;		// a space, in font pixels (the big font has none)
	const SAY_LIFT = 14;		// the line's bottom above the NPC's height
	const TURN_RATE = 8;		// TurnTo's default, degrees a tic

	Array<SurvSpeechGlyph> glyphs;	// the line over its head
	int sayLeft;				// tics until it's gone
	int hintWait;				// tics until the hint may come again

	Default
	{
		Radius 20;
		Height 40;
		+SOLID
		+DONTTHRUST
		+NOTAUTOAIMED
		+NOTELEFRAG
		SurvNPC.HintRange 320;
	}

	// Players and NPCs walk through each other: neither can block the other's way. To everything else it is solid.
	override bool CanCollideWith(Actor other, bool passive)
	{
		return !(other is "PlayerPawn") && Super.CanCollideWith(other, passive);
	}

	// Says a short line: yellow text over its head for a moment.
	void Say(String text)
	{
		ClearSpeech();
		double w = 0;
		for (uint i = 0; i < text.Length(); i++)
		{
			int c = text.ByteAt(i);
			let tex = c > 32 ? SurvSpeechGlyph.Find(c) : TexMan.CheckForTexture("");
			if (!tex.IsValid()) { w += SAY_SPACE; continue; }
			let g = SurvSpeechGlyph(Spawn("SurvSpeechGlyph", pos));
			g.picnum = tex;
			g.lineX = w;
			glyphs.Push(g);
			w += TexMan.GetSize(tex) - 1;	// the last column is blank
		}
		for (int i = 0; i < glyphs.Size(); i++) glyphs[i].lineX -= w / 2;
		sayLeft = SAY_TICS + SAY_FADE;
		UpdateSpeech();
	}

	void ClearSpeech()
	{
		for (int i = 0; i < glyphs.Size(); i++) if (glyphs[i]) glyphs[i].Destroy();
		glyphs.Clear();
		sayLeft = 0;
	}

	// Keeps the line over its head and fades it.
	void UpdateSpeech()
	{
		for (int i = 0; i < glyphs.Size(); i++)
		{
			if (glyphs[i]) glyphs[i].Place((pos.xy, pos.z + height + SAY_LIFT), SAY_SCALE, min(1., double(sayLeft) / SAY_FADE));
		}
	}

	override void OnDestroy()
	{
		ClearSpeech();
		Super.OnDestroy();
	}

	// Is a living player within range?
	bool PlayerNear(double range)
	{
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i]) continue;
			let mo = players[i].mo;
			if (mo && mo.health > 0 && Distance3D(mo) <= range) return true;
		}
		return false;
	}

	// The closest living player in sight within range (flat distance), or null.
	Actor NearestPlayer(double range)
	{
		Actor best;
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i]) continue;
			let mo = players[i].mo;
			if (!mo || mo.health <= 0 || Distance2D(mo) > range || !CheckSight(mo)) continue;
			range = Distance2D(mo);
			best = mo;
		}
		return best;
	}

	// Is a living player within range and in sight?
	bool SeesPlayer(double range) { return NearestPlayer(range) != null; }

	// Turns toward a direction, at most rate degrees.
	void TurnTo(double dir, double rate = TURN_RATE)
	{
		A_SetAngle(angle + clamp(deltaangle(angle, dir), -rate, rate), SPF_INTERPOLATE);
	}

	override void Tick()
	{
		Super.Tick();
		if (isFrozen()) return;
		if (dying && !dead)
		{
			dead = true;
			ClearSpeech();
			Perish();
		}
		if (dead) return;
		if (lastWordsLeft > 0)
		{
			if (--lastWordsLeft <= 0) dying = true;		// dies next tic
			if (sayLeft > 0 && --sayLeft > 0) UpdateSpeech();
			return;
		}
		if (sayLeft > 0)
		{
			if (--sayLeft > 0) UpdateSpeech();
			else ClearSpeech();
		}
		else if (hintWait > 0) hintWait--;
		else if (timesTalked == 0 && hint.Length() && level.maptime % CHECK_TICS == 0 && !SurvIntro.Playing() && PlayerNear(hintRange))
		{
			Say(hint);
			hintWait = HINT_DELAY;
		}
	}

	// It has just died (a `dies` node of its conversation): show it.
	virtual void Perish() {}

	// It walks about (SurvWalkingNPC): the navmesh builder's probe leaves it out of the obstacles. One that stays put is one.
	clearscope virtual bool Walks() const { return false; }

	clearscope String GetPrompt() const { return dead || lastWordsLeft > 0 ? "" : "Talk to " .. GetTag(); }

	// The player closed the conversation (Escape, walking off) before its end, and it has last words (a `dies`
	// node): it says them anyway, over its head, and dies once they've been up SAY_TICS.
	void LeftEarly()
	{
		if (dead || dying || lastWordsLeft > 0) return;
		let data = SurvData.Get();
		let d = data ? data.FindDialogue(dialogue) : null;
		let last = d ? d.LastWords() : null;
		if (!last) return;
		Say(last.text);
		lastWordsLeft = SAY_TICS;
	}

	// The conversation is over, however it ended (netevent surv_npc_talked). What it adds to p.learnedPending is announced next.
	virtual void TalkOver(SurvivorPlayer p)
	{
		GiveObjectives(p);
	}

	// The player knows what to do now.
	void GiveObjectives(SurvivorPlayer p)
	{
		let data = SurvData.Get();
		let d = data ? data.FindDialogue(dialogue) : null;
		for (int i = 0; d && i < d.gives.Size(); i++) SurvObjectives.Give(p, d.gives[i]);
	}

	// Where the conversation opens (read by the talk screen): what Used picked.
	clearscope Name FirstNode() const { return openNode != 'None' ? openNode : 'start'; }

	// Where a conversation opens: with the facility's power on (SurvFacilityPower.DoorsPowered) on node "power" if
	// it has one ("power_again" once "power" has been shown, if there is one), otherwise "start", from the second
	// time on "again" if there is one.
	// Before all of these: a node whose `when` holds (`when done` in any conversation, `when item` from the second on); the last
	// such one in the file wins. A node with both needs both, in any conversation.
	Name ChooseFirstNode(SurvivorPlayer p)
	{
		let data = SurvData.Get();
		let d = data ? data.FindDialogue(dialogue) : null;
		if (!d) return 'start';
		for (int i = d.nodes.Size() - 1; i >= 0; i--)
		{
			let n = d.nodes[i];
			if (n.whenDone == 'None' && n.whenItem == 'None') continue;
			if (n.whenDone != 'None' && !SurvObjectives.IsDone(n.whenDone)) continue;
			if (n.whenItem != 'None')
			{
				class<Inventory> cls = n.whenItem;
				if (!cls || p.CountInv(cls) <= 0 || (n.whenDone == 'None' && timesTalked <= 1)) continue;
			}
			return n.key;
		}
		if (d.Find('power') && SurvFacilityPower.DoorsPowered())
		{
			return reached.Find('power') < reached.Size() && d.Find('power_again') ? 'power_again' : 'power';
		}
		return timesTalked > 1 && d.Find('again') ? 'again' : 'start';
	}

	// The talk screen shows a node (netevent surv_npc_node): it teaches its recipes and, the first time, hands
	// over its items (one at a time through the room check; what doesn't fit is given the next time it is shown).
	// Both are announced when the screen closes (SurvivorPlayer.AnnounceLearned).
	void NodeShown(SurvivorPlayer p, Name key)
	{
		let data = SurvData.Get();
		let d = data ? data.FindDialogue(dialogue) : null;
		let node = d ? d.Find(key) : null;
		if (!node) return;
		for (int i = 0; i < node.teaches.Size(); i++)
		{
			for (int j = 0; j < data.recipes.Size(); j++) if (data.recipes[j].key == node.teaches[i]) p.LearnAtScreen(data.recipes[j]);
		}
		for (int i = 0; i < node.gives.Size(); i++) SurvObjectives.Give(p, node.gives[i]);
		HandOver(p, node);
		if (node.items.Size() == 0 || reached.Find(key) < reached.Size()) return;
		bool all = true;
		for (int i = 0; i < node.items.Size(); i++)
		{
			class<Inventory> cls = node.items[i];
			if (!cls) continue;
			int before = p.CountInv(cls);
			for (int n = 0; n < node.itemCounts[i]; n++)
			{
				int had = p.CountInv(cls);
				p.GiveInventory(cls, 1);
				if (p.CountInv(cls) <= had)
				{
					all = false;		// no room
					break;
				}
			}
			int given = p.CountInv(cls) - before;
			if (given <= 0) continue;
			if (cls is "Weapon") p.LearnWeapon(cls);
			String what = GetDefaultByType(cls).GetTag();
			p.learnedPending.Push(GetTag() .. " gave you " .. (given > 1 ? given .. " x " .. what : what) .. ".");
		}
		if (all) reached.Push(key);
	}

	// What the node takes from the player, and the objective that finishes (once: not when it is done already).
	void HandOver(SurvivorPlayer p, SurvDialogueNode node)
	{
		if (node.completes != 'None' && SurvObjectives.IsDone(node.completes)) return;
		class<Inventory> cls = node.takes;
		if (cls)
		{
			if (p.CountInv(cls) <= 0) return;
			p.TakeInventory(cls, 1);
			p.learnedPending.Push("You gave " .. GetTag() .. " a " .. GetDefaultByType(cls).GetTag() .. ".");
		}
		if (node.completes != 'None') SurvObjectives.Complete(p, node.completes);
	}

	// A reply picked / a node shown on the talk screen (netevents surv_npc_asked / surv_npc_seen, once the game goes on).
	void Asked(String reply)
	{
		reply = reply.MakeLower();
		if (askedReplies.Find(reply) == askedReplies.Size()) askedReplies.Push(reply);
	}

	void Seen(Name key)
	{
		if (seenNodes.Find(key) == seenNodes.Size()) seenNodes.Push(key);
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p || p.health <= 0 || dead || lastWordsLeft > 0) return false;
		p.openDialogue = 'None';
		timesTalked++;
		openNode = ChooseFirstNode(p);
		ClearSpeech();			// now: the talk screen pauses the game
		p.openNPC = self;
		p.HideWeapon();			// back once the talk screen closes
		if (p.PlayerNumber() == consoleplayer) Menu.SetMenu('SurvTalkMenu');
		return true;
	}
}

// An NPC that walks about (SurvJane): it has a home (where the map placed it, and its angle there) and follows routes
// on the map's navigation mesh (SurvNavPath, nav.zs). The navmesh builder's probe leaves it out of the obstacles.
class SurvWalkingNPC : SurvNPC
{
	const HOME_NEAR = 4;		// this close to its spot = home
	const HOME_GIVE_UP = 64;	// can't get any closer (someone on its spot) within this: home is here for now

	Vector3 home;				// where the map placed it ...
	double homeAngle;			// ... facing
	SurvNavPath path;

	override bool Walks() const { return true; }

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		home = pos;
		homeAngle = angle;
	}

	override void Tick()
	{
		Super.Tick();
		if (!path && !bDestroyed) path = SurvNavPath.Create(self);
	}

	// One step back to its spot along the mesh, the last bit straight (the mesh stops its radius short of
	// things). True while it is still on its way; false once home (or as near as it gets).
	bool StepHome(double speed, double turn)
	{
		Vector2 off = home.xy - pos.xy;
		if (off.Length() <= HOME_NEAR) return false;
		int step = path.Step(self, home, speed, turn);
		if (step == SurvNavPath.STEP_MOVING || (step == SurvNavPath.STEP_BLOCKED && off.Length() > HOME_GIVE_UP)) return true;
		double dir = VectorAngle(off.x, off.y);
		TurnTo(dir, turn);
		return off.Length() <= HOME_GIVE_UP && TryMove(pos.xy + AngleToVector(dir, min(speed, off.Length())), 0);
	}
}

// An NPC who stands at its spot in a pose of its own by day and fights the creatures at night (SurvJane, SurvMarine). At home
// it faces what the map faced it to, or a player who comes near. At night it shoots at creatures in sight, runs to the
// others along the navmesh, reloads, and walks back home (StepHome) once the night is over or they're all dead.
// A subclass: the properties below, and the states Spawn (idle), Walk, Run, Pose (into it and held), PoseDown (out of it),
// Aim, Fire (FireTics long, calls Shoot(), ends in Aim) and Reload (ReloadTics long, ends in Aim).
class SurvArmedNPC : SurvWalkingNPC
{
	enum EMode { MODE_HOME, MODE_FIGHT, MODE_RETURN }
	enum EDoing { DO_STAND, DO_WALK, DO_RUN, DO_POSE, DO_AIM }

	const NEAR = 176;			// a player this close has its attention at home ...
	const NEAR_LOSE = 240;		// ... until they're this far
	const TURN = 8;				// degrees a tic, at home
	const RUN_TURN = 15;
	const FOE_CHECK = 10;		// tics between looks for the creature to fight
	const FOE_RANGE = 2048;
	const AIM_TURN = 20;		// degrees a tic, aiming
	const AIM_SLOP = 8;			// fires once it faces the creature this closely
	const SIDESTEP_SPEED = 1.6;	// shuffling out of a player's way (Sidestep)

	double walkSpeed;			// map units a tic: its steps over the Walk state's length
	double runSpeed;			// going after a creature
	double shootRange;			// it shoots at a creature in sight within this; further, it goes closer
	int magazine;				// shots, then it reloads
	int shotGap;				// tics between two shots, on top of FireTics
	int fireTics;				// the Fire state's length
	int reloadTics;				// the Reload state's length
	int pellets;				// a shot's, each doing pelletLow-pelletHigh
	int pelletLow, pelletHigh;
	double spread, spreadUp;	// degrees either side, up and down
	double muzzleForward, muzzleLeft, muzzleUp;	// in the shot's frame: map units ahead of it, to its left, over the floor
	sound shotSound;
	class<Actor> flashClass;
	bool poseAlone;				// drops its pose while it looks at a player
	bool nearbyOnly;			// leaves creatures alone that it neither sees nor can walk to (behind a shut door)
	property WalkSpeed: walkSpeed;
	property RunSpeed: runSpeed;
	property ShootRange: shootRange;
	property Magazine: magazine;
	property ShotTics: fireTics, shotGap;
	property ReloadTics: reloadTics;
	property Pellets: pellets, pelletLow, pelletHigh;
	property Spread: spread, spreadUp;
	property Muzzle: muzzleForward, muzzleLeft, muzzleUp;
	property ShotSound: shotSound;
	property Flash: flashClass;
	property PoseAlone: poseAlone;
	property NearbyOnly: nearbyOnly;

	int mode;
	int doing;
	bool attentive;				// a player is near, at home
	Actor foe;
	int foeCheck;
	int loaded;					// shots left before a reload
	int shotWait;				// tics before the next shot may go
	int busy;					// tics left of a shot or a reload: nothing else until then
	int side;					// which way it sidesteps: 1 left, -1 right
	SurvClock clock;

	Default
	{
		Radius 16;
		Height 60;
		Scale 0.38;
		+NEVERTARGET			// shooting them doesn't turn creatures on it
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();			// home = where the map put it, and its facing
		loaded = magazine;
		doing = -1;
		Begin(DO_POSE);
	}

	void Begin(int what)
	{
		if (what == doing) return;
		bool handDown = doing == DO_POSE && what == DO_STAND;
		doing = what;
		if (what == DO_WALK) SetStateLabel("Walk");
		else if (what == DO_RUN) SetStateLabel("Run");
		else if (what == DO_POSE) SetStateLabel("Pose");
		else if (what == DO_AIM) SetStateLabel("Aim");
		else if (handDown) SetStateLabel("PoseDown");
		else SetStateLabel("Spawn");
	}

	// A creature it can fight: alive, out of its portal (a held one is dormant and can't be hit).
	static bool Fightable(Actor a)
	{
		return a && a.bIsMonster && a.health > 0 && a.bShootable && !a.bDormant;
	}

	// In sight, and not through a shut door.
	bool SeesFoe(Actor a) { return CheckSight(a) && !SurvSwingDoor.ShutBetween(pos.xy, a.pos.xy); }

	// The creature to fight: the nearest in sight, else the nearest at all (NearbyOnly: that it can walk to).
	Actor FindFoe()
	{
		Actor seen, any;
		double seenDist = FOE_RANGE, anyDist = FOE_RANGE;
		let it = ThinkerIterator.Create("Actor");
		Actor a;
		while (a = Actor(it.Next()))
		{
			if (!Fightable(a)) continue;
			double d = Distance3D(a);
			if (d >= anyDist && d >= seenDist) continue;
			if (d < seenDist && SeesFoe(a)) { seenDist = d; seen = a; }
			if (d < anyDist && (!nearbyOnly || a == seen || (path && path.Reaches(self, a.pos)))) { anyDist = d; any = a; }
		}
		return seen ? seen : any;
	}

	override void Tick()
	{
		Super.Tick();
		if (dead || isFrozen() || scripted) return;
		if (!clock) clock = SurvClock.GetOrCreate();
		if (shotWait > 0) shotWait--;
		if (busy > 0)
		{
			busy--;
			if (Fightable(foe)) TurnTo(AngleTo(foe), AIM_TURN);
			return;
		}
		if (!clock.IsNight()) foe = null;
		else if (--foeCheck <= 0 || !Fightable(foe))
		{
			foe = FindFoe();
			foeCheck = FOE_CHECK;
		}
		if (foe)
		{
			if (mode != MODE_FIGHT) path.Reset();
			mode = MODE_FIGHT;
			Fight();
			return;
		}
		if (mode == MODE_FIGHT)			// the night is over or they're all dead: reload, then home
		{
			mode = MODE_RETURN;
			path.Reset();
			if (loaded < magazine)
			{
				Reload();
				return;
			}
		}
		if (mode == MODE_RETURN)
		{
			GoHome();
			return;
		}
		AtHome();
	}

	void Fight()
	{
		bool seen = SeesFoe(foe);
		if (seen && Distance3D(foe) <= shootRange)
		{
			Begin(DO_AIM);
			double dir = AngleTo(foe);
			TurnTo(dir, AIM_TURN);
			if (shotWait > 0 || abs(deltaangle(angle, dir)) > AIM_SLOP) return;
			if (!loaded) Reload();
			else if (ClearShot()) Fire();
			else Sidestep(dir);
			return;
		}
		if (!seen && loaded < magazine)		// out of sight: a moment to reload
		{
			Reload();
			return;
		}
		if (path.Step(self, foe.pos, runSpeed, RUN_TURN) == SurvNavPath.STEP_MOVING)
		{
			Begin(DO_RUN);
			return;
		}
		Begin(DO_AIM);						// as near as it gets: it waits for the creature there
		TurnTo(AngleTo(foe), AIM_TURN);
	}

	// A player in its line of fire: it shuffles sideways, aiming, until it's clear (the other way if it can't).
	void Sidestep(double dir)
	{
		if (!side) side = random[npcfight](0, 1) ? 1 : -1;
		if (TryMove(pos.xy + AngleToVector(dir + 90 * side, SIDESTEP_SPEED), 0)) return;
		side = -side;
		TryMove(pos.xy + AngleToVector(dir + 90 * side, SIDESTEP_SPEED), 0);
	}

	// The pitch from its muzzle to the middle of what it shoots at.
	double AimPitch()
	{
		if (!foe) return 0;
		double dz = foe.pos.z + foe.height * 0.5 - (pos.z + muzzleUp);
		return -VectorAngle(max(1, Distance2D(foe)), dz);
	}

	// Nobody (a player) between it and the creature.
	bool ClearShot()
	{
		FLineTraceData tr;
		LineTrace(angle, Distance3D(foe) + foe.radius, AimPitch(), TRF_ALLACTORS | TRF_THRUHITSCAN, muzzleUp, data: tr);
		return !(tr.HitType == TRACE_HitActor && tr.HitActor && tr.HitActor.player);
	}

	void Fire()
	{
		loaded--;
		busy = fireTics;
		shotWait = fireTics + shotGap;
		SetStateLabel("Fire");
		doing = DO_AIM;
	}

	void Reload()
	{
		loaded = magazine;
		busy = reloadTics;
		SetStateLabel("Reload");
		doing = DO_AIM;
	}

	// The shot (Fire's first frame): its pellets (a pistol: one bullet) from the muzzle, the flash and light there.
	void Shoot()
	{
		A_StartSound(shotSound, CHAN_WEAPON, CHANF_OVERLAP);
		Vector3 muzzle = pos + (AngleToVector(angle, muzzleForward) + AngleToVector(angle + 90, muzzleLeft), muzzleUp);
		if (flashClass) Spawn(flashClass, muzzle);
		double pitch = AimPitch();
		// LineAttack starts a non-player's shot 8 over its middle; offsetside goes to its right
		double zofs = muzzleUp - height * 0.5 - 8;
		FTranslatedLineTarget hit;
		// Its shots go through players, to what is behind them: a trace only finds shootable actors. (SurvivorPlayer.DamageMobj
		// refuses whatever else an NPC causes, such as a drum it blew up.)
		int wasShootable;		// a bit per player (a local bool array loses its values)
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i] || !players[i].mo) continue;
			if (players[i].mo.bShootable) wasShootable |= 1 << i;
			players[i].mo.bShootable = false;
		}
		for (int i = 0; i < pellets; i++)
		{
			LineAttack(angle + frandom[npcfight](-spread, spread), shootRange * 2, pitch + frandom[npcfight](-spreadUp, spreadUp),
				random[npcfight](pelletLow, pelletHigh), 'Hitscan', "BulletPuff", 0, hit, zofs, muzzleForward, -muzzleLeft);
		}
		for (int i = 0; i < MAXPLAYERS; i++)
			if ((wasShootable & (1 << i)) && players[i].mo) players[i].mo.bShootable = true;
	}

	// Back to its spot along the mesh, then it turns to what it was looking at.
	void GoHome()
	{
		if (StepHome(walkSpeed, TURN))
		{
			Begin(DO_WALK);
			return;
		}
		mode = MODE_HOME;
		Begin(DO_POSE);
	}

	// At its spot: looking at what the map faced it to, in its pose, or at a player who comes up to it (still in the pose,
	// or with PoseAlone standing straight until it has turned back).
	void AtHome()
	{
		let mo = NearestPlayer(attentive ? NEAR_LOSE : NEAR);
		attentive = mo != null;
		double dir = mo ? AngleTo(mo) : homeAngle;
		TurnTo(dir, TURN);
		Begin(poseAlone && (mo || abs(deltaangle(angle, dir)) > 1) ? DO_STAND : DO_POSE);
	}
}

// A muzzle flash or spark burst an NPC's weapon makes: an image drawn additively over the world (its own sprite
// and light in each subclass's Spawn state). Scaled like the NPCs' sprites.
class SurvNPCFlash : Actor
{
	Default
	{
		+NOINTERACTION
		+NOGRAVITY
		+NOBLOCKMAP
		+NOTONAUTOMAP
		Radius 1;
		Height 1;
		Scale 0.38;
		RenderStyle "Add";
	}
}
