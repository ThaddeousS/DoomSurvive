// A group talk: a conversation between several NPCs that the player listens to. No map uses one at the moment.
//
// Its lines are an `npc <id>` of its own in dialogue.txt: each node one line, `by <Tag>` its speaker, `next <node>` the
// line after it (format and an example at the top of dialogue.txt). To play it: SurvGroupTalk.Start('<id>', npc, player), from an
// NPC's Used (before its own conversation: true = the talk is on) or anything else in the game. Everyone named in a `by` must
// be alive in the map.
//
// The player is held, the camera flies from their eyes out to where all of them are in view (from the player's side), and the
// talk screen opens. It doesn't pause: whoever speaks turns to the one they answer, the others to the speaker. When it closes
// the camera flies back and the player is let go. Heard to its last line (a node with no `next`), it's done for good
// (SurvNPCMemo '<id>' .moved: Heard); left early, Start plays it again. Meanwhile the clock, waves, hunger and thirst stand
// still (Holds) and the level is frozen but for them.
class SurvGroupTalk : EventHandler
{
	enum EGroup { GR_NONE, GR_OUT, GR_TALK, GR_BACK }
	const FLY_TICS = 45;			// the camera's flight out ...
	const BACK_TICS = 30;		// ... and back
	const DIST = 150;			// at least this far from their middle (more when they stand further apart) ...
	const HEIGHT = 62;			// ... this high ...
	const LOOK_Z = 40;			// ... looking at this height over their floor
	const TURN = 5;				// degrees a tic, turning to the speaker

	int group;
	int gt;						// tics in this phase
	Name talk;					// its dialogue.txt id
	Array<SurvNPC> who;			// everyone who speaks in it, in the order they first do
	SurvivorPlayer listener;
	SurvNPC used;				// the one the talk screen hangs on (SurvivorPlayer.openNPC)
	SurvNPC speaker, addressed;
	Actor cam;
	Vector3 eye, shot;
	double eyeAngle, eyePitch, shotAngle, shotPitch;

	static clearscope SurvGroupTalk Get() { return SurvGroupTalk(EventHandler.Find("SurvGroupTalk")); }

	// The camera is flying (a cutscene: no HUD, no keys). Not while its screen is up, which this would close.
	static clearscope bool Playing()
	{
		let h = Get();
		return h && (h.group == GR_OUT || h.group == GR_BACK);
	}

	// One is on, its screen too: the clock, waves, hunger and thirst stand still.
	static clearscope bool Holds()
	{
		let h = Get();
		return h && h.group != GR_NONE;
	}

	static clearscope bool Heard(Name id)
	{
		let m = SurvNPCMemo.Find(id);
		return m && m.moved;
	}

	static SurvNPC FindSpeaker(String tag)
	{
		let it = ThinkerIterator.Create("SurvNPC");
		SurvNPC n;
		while (n = SurvNPC(it.Next())) if (!n.dead && !n.dying && n.GetTag() ~== tag) return n;
		return null;
	}

	// True when the talk is on (or another one is); false when it has been heard already, or somebody in it isn't here.
	static bool Start(Name id, SurvNPC npc, SurvivorPlayer p)
	{
		let h = Get();
		let data = SurvData.Get();
		let d = data ? data.FindDialogue(id) : null;
		if (!h || !d || !p || !npc) return false;
		if (h.group != GR_NONE) return true;
		if (Heard(id) || SurvMarineScene.Playing()) return false;
		h.who.Clear();
		for (int i = 0; i < d.nodes.Size(); i++)
		{
			if (!d.nodes[i].speaker.Length()) continue;
			let n = FindSpeaker(d.nodes[i].speaker);
			if (!n) return false;
			if (h.who.Find(n) == h.who.Size()) h.who.Push(n);
		}
		if (h.who.Size() < 2) return false;
		h.talk = id;
		h.Begin(npc, p);
		return true;
	}

	void Freeze(bool on)
	{
		level.setFrozen(on);
		for (int i = 0; i < who.Size(); i++) if (who[i]) who[i].bNoTimeFreeze = on;
	}

	void Begin(SurvNPC npc, SurvivorPlayer p)
	{
		listener = p;
		used = npc;
		speaker = who[0];
		addressed = who[1];
		Vector2 mid = (0, 0);
		double z = 0;
		for (int i = 0; i < who.Size(); i++)
		{
			let n = who[i];
			n.scripted = true;
			n.ClearSpeech();
			if (n is "SurvArmedNPC") SurvArmedNPC(n).doing = -1;
			n.SetStateLabel("Spawn");
			mid += n.pos.xy / who.Size();
			z += n.pos.z / who.Size();
		}
		double spread = 0;
		for (int i = 0; i < who.Size(); i++) spread = max(spread, (who[i].pos.xy - mid).Length());
		// out from their middle toward the player, so the shot is from where the player stands
		Vector2 off = p.pos.xy - mid;
		double dir = off.Length() > 1 ? atan2(off.y, off.x) : p.angle + 180;
		double dist = max(DIST, spread * 3);
		shot = (mid + Actor.AngleToVector(dir, dist), z + HEIGHT);
		shotAngle = dir + 180;
		shotPitch = atan2(HEIGHT - LOOK_Z, dist);

		SurvSceneCamera.HoldPlayer(p, true);
		eye = (p.pos.xy, p.pos.z + p.player.viewheight);
		eyeAngle = p.angle;
		eyePitch = p.pitch;
		cam = Actor.Spawn("SurvSceneCamera", eye);
		cam.angle = eyeAngle;
		cam.pitch = eyePitch;
		p.player.camera = cam;
		Freeze(true);
		group = GR_OUT;
		gt = 0;
	}

	override void WorldTick()
	{
		if (group == GR_NONE) return;
		gt++;
		if (!listener || !cam) { End(); return; }
		if (group == GR_OUT)
		{
			Fly(double(gt) / FLY_TICS);
			if (gt < FLY_TICS) return;
			group = GR_TALK;
			listener.openNPC = used;
			listener.openDialogue = talk;
			if (listener.PlayerNumber() == consoleplayer) Menu.SetMenu('SurvTalkMenu');
			return;
		}
		if (group == GR_TALK)
		{
			for (int i = 0; i < who.Size(); i++)
			{
				let n = who[i];
				if (!n) continue;
				let look = n == speaker ? addressed : speaker;
				if (look && look != n) n.TurnTo(n.AngleTo(look), TURN);
			}
			return;
		}
		Fly(1 - double(gt) / BACK_TICS);		// GR_BACK
		if (gt >= BACK_TICS) End();
	}

	// f: 0 = the player's eyes, 1 = the shot of them all
	void Fly(double f)
	{
		f = clamp(f, 0., 1.);
		f = f * f * (3 - 2 * f);
		cam.SetOrigin(eye + (shot - eye) * f, true);
		cam.A_SetAngle(eyeAngle + Actor.DeltaAngle(eyeAngle, shotAngle) * f, SPF_INTERPOLATE);
		cam.A_SetPitch(eyePitch + (shotPitch - eyePitch) * f, SPF_INTERPOLATE);
	}

	// netevent surv_npc_seen in a group talk: a line of it is on the screen.
	static void NodeShown(SurvivorPlayer p, Name key)
	{
		let h = Get();
		let data = SurvData.Get();
		let d = data ? data.FindDialogue(p.openDialogue) : null;
		let node = d ? d.Find(key) : null;
		if (!h || !node) return;
		if (node.next == 'None') SurvNPCMemo.Get(p.openDialogue).moved = true;	// its last line: heard
		for (int i = 0; i < h.who.Size(); i++)
		{
			let n = h.who[i];
			if (!n || !(n.GetTag() ~== node.speaker) || n == h.speaker) continue;
			h.addressed = h.speaker;		// answering the one who spoke before
			h.speaker = n;
			break;
		}
	}

	// netevent surv_group_closed: the camera flies back.
	static void Closed(SurvivorPlayer p)
	{
		p.openDialogue = 'None';
		let h = Get();
		if (!h || h.group != GR_TALK) return;
		h.group = GR_BACK;
		h.gt = 0;
	}

	void End()
	{
		group = GR_NONE;
		Freeze(false);
		if (listener)
		{
			listener.player.camera = listener;
			SurvSceneCamera.HoldPlayer(listener, false);
			listener.openDialogue = 'None';
		}
		if (cam) cam.Destroy();
		for (int i = 0; i < who.Size(); i++)
		{
			let n = who[i];
			if (!n) continue;
			n.scripted = false;
			let a = SurvArmedNPC(n);
			if (a)
			{
				a.doing = -1;
				a.Begin(SurvArmedNPC.DO_POSE);
			}
			else n.SetStateLabel("Spawn");
		}
		who.Clear();
		listener = null;
	}

	override bool InputProcess(InputEvent e)
	{
		return (group == GR_OUT || group == GR_BACK) && SurvIntro.EatsKey(e);
	}
}
