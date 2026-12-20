// People the player can talk to. Using one opens SurvTalkMenu with its conversation from
// dialogue.txt (SurvData.dialogues). They can't be searched, broken or hurt, and monsters
// ignore them.
//
// Short lines without a conversation: Say("...") puts yellow text in the world over the NPC's
// head (SurvSpeechGlyph: whatever stands in front hides it) that fades away after a moment.
// SurvNPC.Hint is one it says by itself when a player comes within HintRange, again HINT_DELAY
// tics after each time it has faded while they stay there, until they first talk.
//
// A new NPC: a SurvNPC with a Tag (its name on the screen), SurvNPC.Dialogue (its id in
// dialogue.txt), SurvNPC.Hint (optional), a sprite and an ednum in MAPINFO.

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
// graphics/npctext/<hex code>.png, the big font in yellow (tools/make_fonts.py).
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

	// Is a living player within range and in sight?
	bool SeesPlayer(double range)
	{
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i]) continue;
			let mo = players[i].mo;
			if (mo && mo.health > 0 && Distance2D(mo) <= range && CheckSight(mo)) return true;
		}
		return false;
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

// A survivor of the player's unit, slumped on the floor in front of LOBBY's front desk.
// One image that always faces the camera (tools/import_seated_marine.py). Until he has talked
// to the player he raises his pistol (SVMY A-D) when they come near, and lowers it once
// they've talked (the talk screen pauses the game, so it stays up through the first talk)
// or gone away again. He only ever fires in the cutscene of LOBBY's first night
// (marinescene.zs: RaiseGun, Shoot); after the last shot the pistol bursts in his hand
// (BreakGun: SVMY F-G, a SurvGunBurst, the empty hand lowered H-J) and from then on he has
// none (gunBroken: SVMY K, dead L); the scene leaves its wreck beside him (SurvBrokenPistol).
class SurvSeatedMarine : SurvNPC
{
	const RAISE_RANGE = 288;
	const LOWER_RANGE = 448;

	bool aiming;
	bool gunBroken;			// his pistol burst in the cutscene: no gun in his hand any more

	Default
	{
		Tag "Marine";
		SurvNPC.Dialogue "marine";
		SurvNPC.Hint "Hey, over here";
		Height 36;			// the top of his beret
		Scale 0.38;			// 112 pixels from boot to hand -> 42 map units: shoulders as wide as a dead marine's
	}
	States
	{
	Spawn:
		SVMY A -1;
		Stop;
	Raise:
		SVMY B 5;
		SVMY C 5;
		SVMY D -1;
		Stop;
	Lower:
		SVMY C 6;
		SVMY B 6;
		Goto Spawn;
	Dying:					// the gun hand falls, the head sinks on his chest
		SVMY C 3;
		SVMY B 3;
		SVMY A 12;
		SVMY E -1;
		Stop;
	Burst:					// the pistol bursts in his aimed hand; he looks at the empty hand, lowers it
		SVMY F 3;
		SVMY G 3;
		SVMY H 22;
		SVMY I 6;
		SVMY J 6;
	Bare:
		SVMY K -1;
		Stop;
	DyingBare:
		SVMY K 12;
		SVMY L -1;
		Stop;
	}

	// At the end of his conversation: he stays sitting there, dead.
	override void Perish()
	{
		aiming = false;
		A_StartSound("surv/marinedeath", CHAN_VOICE);
		if (gunBroken) SetStateLabel("DyingBare");
		else SetStateLabel("Dying");
	}

	override void Tick()
	{
		Super.Tick();
		if (dead || dying || gunBroken || isFrozen() || SurvMarineScene.Playing() || level.maptime % CHECK_TICS != 0) return;
		bool want = timesTalked == 0 && SeesPlayer(aiming ? LOWER_RANGE : RAISE_RANGE);
		if (want == aiming) return;
		aiming = want;
		if (want) SetStateLabel("Raise");
		else SetStateLabel("Lower");
	}

	void RaiseGun()
	{
		if (aiming) return;
		aiming = true;
		SetStateLabel("Raise");
	}

	// One shot (his gun is up): the bang and a yellow flash at the muzzle. Hurts nothing itself.
	void Shoot()
	{
		A_StartSound("surv/pistol", CHAN_WEAPON, CHANF_OVERLAP);
		Spawn("SurvMarineFlash", pos + (AngleToVector(angle, 2), 0));	// just in front of him
	}

	// After the last shot: the pistol bursts in his hand (sparks, a crack), and he has none from then on.
	void BreakGun()
	{
		if (gunBroken) return;
		gunBroken = true;
		aiming = false;
		A_StartSound("surv/toolbreak", CHAN_WEAPON, CHANF_OVERLAP);
		Spawn("SurvGunBurst", pos + (AngleToVector(angle, 3), 0));
		SetStateLabel("Burst");
	}

	// Where his broken pistol lies once the cutscene is over: on the floor by his gun hand
	// (his right, the viewer's left), a little in front of him.
	Vector2 GunSpot() const
	{
		return pos.xy + AngleToVector(angle - 90, GUN_SIDE) + AngleToVector(angle, GUN_FRONT);
	}
	const GUN_SIDE = 26.0;
	const GUN_FRONT = 12.0;
}

// Jane, a scientist of the facility who is still alive: field clothes scratched and bloodied, a sawed-off double
// barrel in her left hand (sprites: tools/make_jane.py, 8 rotations). She stands by OFFICE's elevators: shifts about
// (A-F), now and then paces a few steps round the spot she was placed on (G-N) or rests her right hand on her hip
// (raised O-P, held Q-T). With a player near she stops, faces them and puts her hand on her hip.
class SurvJane : SurvNPC
{
	enum EDoing { DO_STAND, DO_WALK, DO_HIP }

	const NEAR = 176;			// a player this close has her attention ...
	const NEAR_LOSE = 240;		// ... until they're this far
	const PACE = 72;			// how far from her spot she goes
	const WALK_SPEED = 1.4;		// map units a tic: the length of her steps over the walk's 32 tics
	const WALK_LEAST = 24;		// shorter walks aren't worth it
	const TURN = 8;				// degrees a tic
	const REST_MIN = 105;		// tics she stays at one thing
	const REST_MAX = 280;

	int doing;
	int doLeft;					// tics until she does something else
	Vector2 home;				// where the map placed her
	Vector2 goal;				// where she is walking to
	bool attentive;				// a player is near

	Default
	{
		Tag "Jane";
		SurvNPC.Dialogue "jane";
		Radius 16;
		Height 60;
		Scale 0.38;
	}
	States
	{
	Spawn:
		SVJN ABCDEF 9;
		Loop;
	Walk:
		SVJN GHIJKLMN 4;
		Loop;
	Hip:
		SVJN OP 4;
	HipHeld:
		SVJN QRST 12;
		Loop;
	HipDown:
		SVJN PO 4;
		Goto Spawn;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		home = pos.xy;
		doLeft = random[jane](REST_MIN, REST_MAX);
	}

	void Begin(int what)
	{
		doLeft = random[jane](REST_MIN, REST_MAX);
		if (what == doing) return;
		bool handDown = doing == DO_HIP && what == DO_STAND;
		doing = what;
		if (what == DO_WALK) SetStateLabel("Walk");
		else if (what == DO_HIP) SetStateLabel("Hip");
		else if (handDown) SetStateLabel("HipDown");
		else SetStateLabel("Spawn");
	}

	// The closest living player in sight within range.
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

	void TurnTo(double dir)
	{
		A_SetAngle(angle + clamp(deltaangle(angle, dir), -TURN, TURN), SPF_INTERPOLATE);
	}

	override void Tick()
	{
		Super.Tick();
		if (dead || isFrozen()) return;
		let mo = NearestPlayer(attentive ? NEAR_LOSE : NEAR);
		if (mo)
		{
			attentive = true;
			if (doing != DO_HIP) Begin(DO_HIP);
			TurnTo(AngleTo(mo));
			return;
		}
		attentive = false;
		if (doing == DO_WALK)
		{
			Vector2 way = goal - pos.xy;
			double dir = VectorAngle(way.x, way.y);
			TurnTo(dir);
			if (abs(deltaangle(angle, dir)) > 60) return;		// still turning round
			if (way.Length() <= WALK_SPEED || !TryMove(pos.xy + AngleToVector(dir, WALK_SPEED), 0)) Begin(DO_STAND);
			return;
		}
		if (--doLeft > 0) return;
		if (doing == DO_HIP) Begin(DO_STAND);
		else if (random[jane](0, 2) == 0) Begin(DO_HIP);
		else
		{
			goal = home + AngleToVector(frandom[jane](0, 360), frandom[jane](0, PACE));
			if ((goal - pos.xy).Length() >= WALK_LEAST) Begin(DO_WALK);
		}
	}
}

// The seated marine's pistol bursting in his hand: sparks drawn like his muzzle flash (an image his size,
// its grab point on the pistol: tools/import_seated_marine.py SVMZ) and an orange light.
class SurvGunBurst : SurvMarineFlash
{
	States
	{
	Spawn:
		SVMZ A 2 Bright NoDelay A_AttachLight('SurvGunBurst', DynamicLight.PointLight, Color(255, 150, 40), 160, 160, DynamicLight.LF_ATTENUATE, (24, 0, 30));
		SVMZ B 3 Bright;
		SVMZ C 3 Bright A_RemoveLight('SurvGunBurst');
		Stop;
	}
}

// The seated marine's pistol, burst in his hand in LOBBY's cutscene (marinescene.zs puts it by him once the
// night is over). Lying on the floor, not solid, not breakable; looking at it and using it teaches the
// recipe for the scrap-built pistol (SurvPistol): working out how his was put together.
class SurvBrokenPistol : SurvDeadFixture
{
	Default
	{
		Tag "Broken Pistol";
		Radius 8;
		Height 8;
		-SOLID
		SurvDeadFixture.Prompt "Examine Broken Pistol";
	}
	States
	{
	Spawn:
		SVBZ A -1;
		Stop;
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p) return false;
		let data = SurvData.Get();
		bool learned = false;
		for (int i = 0; data && i < data.recipes.Size(); i++)
		{
			let r = data.recipes[i];
			if (r.key != 'SurvPistol' || p.KnowsRecipe(r)) continue;
			p.LearnRecipe(r);
			if (!learned) Inventory.PrintPickupMessage(p.CheckLocalView(), "Learned recipe: " .. r.OutputName());
			learned = true;
		}
		if (!learned) p.Notify("Burst apart. Beyond repair, but you know how one is put together.");
		return true;
	}
}

// The flash of the seated marine's pistol: an image the size of his own, its grab point set so
// that it sits on the raised gun's muzzle (tools/import_seated_marine.py), and a yellow light.
class SurvMarineFlash : Actor
{
	Default
	{
		+NOINTERACTION
		+NOGRAVITY
		+NOBLOCKMAP
		+NOTIMEFREEZE
		+NOTONAUTOMAP
		Radius 1;
		Height 1;
		Scale 0.38;			// the marine's
		RenderStyle "Add";
	}
	States
	{
	Spawn:
		SVMQ A 2 Bright NoDelay A_AttachLight('SurvMarineFlash', DynamicLight.PointLight, Color(255, 214, 70), 200, 200, DynamicLight.LF_ATTENUATE, (24, 0, 30));
		SVMQ B 2 Bright;
		Stop;
	}
}
