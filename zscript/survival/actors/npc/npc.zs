// People the player can talk to. Using one opens SurvTalkMenu with its conversation from
// dialogue.txt (SurvData.dialogues). They can't be searched, broken or hurt, and monsters
// ignore them.
//
// Short lines without a conversation: Say("...") puts yellow text in the world over the NPC's
// head (SurvSpeechGlyph: whatever stands in front hides it) that fades away after a moment.
// SurvNPC.Hint is one it says by itself when a player comes within HintRange, again HINT_DELAY
// tics after each time it has faded while they stay there, until they first talk.
//
// A new NPC: a SurvNPC (one that walks about: a SurvWalkingNPC) in a file of its own in this folder, with a Tag
// (its name on the screen), SurvNPC.Dialogue (its id in dialogue.txt), SurvNPC.Hint (optional), a sprite, an
// ednum in MAPINFO and an #include in zscript.zs after this file. Each NPC's file: seated_marine.zs, jane.zs.

// One thing an NPC says, and the player's replies.
class SurvDialogueNode
{
	Name key;
	String text;				// what the NPC says
	Array<String> replies;
	bool dies;					// its last words: the screen closes by itself and the NPC dies
	Array<Name> targets;		// the node each reply leads to ('end' = close)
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

	// The conversation is over, however it ended (netevent surv_npc_talked): the player knows what to do now.
	void GiveObjectives(SurvivorPlayer p)
	{
		let data = SurvData.Get();
		let d = data ? data.FindDialogue(dialogue) : null;
		for (int i = 0; d && i < d.gives.Size(); i++) SurvObjectives.Give(p, d.gives[i]);
	}

	// Where the conversation opens.
	clearscope Name FirstNode() const
	{
		let data = SurvData.Get();
		let d = data ? data.FindDialogue(dialogue) : null;
		return timesTalked > 1 && d && d.Find('again') ? 'again' : 'start';
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p || p.health <= 0 || dead || lastWordsLeft > 0) return false;
		timesTalked++;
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
