// Survival HUD: health, hunger/thirst/stamina bars, the watch, ammo, the hotbar (keys 1-9),
// selected item and the "press Use" prompt for containers.

class SurvStatusBar : BaseStatusBar
{
	HUDFont mNumFont;
	HUDFont mSmall;
	HUDFont mBig;
	HUDFont mWatch, mWatchSmall;

	// Every message (pickups, and whatever else the game prints) is taken from the engine's
	// top-left notify lines (ProcessNotify) and drawn big at the top centre of the screen instead: stored oldest first, each with its gametic and a repeat
	// count; drawn newest on top, sliding down in and pushing the older ones down.
	const PICKUP_MAX = 3;		// messages shown at once
	const PICKUP_TICS = 70;		// how long one stays (2 s)
	const PICKUP_READ = 30;		// longer than this many letters: it stays 1.5 tics more for each
	const PICKUP_W = 0.6;		// widest line, as a part of the screen's width (longer ones wrap)
	const PICKUP_FADE = 20;		// fading out over its last tics
	const PICKUP_Y = 8;		// top line, from the top of the screen
	const PICKUP_SCALE = 0.64;	// of the big font
	const PICKUP_SLIDE = 6;		// tics a new line takes to slide down into place
	Array<String> pickupText;
	Array<String> introHeld;		// messages held back while the opening cutscene plays
	Array<int> pickupTic;
	Array<int> pickupCount;
	Array<int> pickupAdded;		// gametic the line first appeared (its slide-in; repeats don't redo it)

	override void Init()
	{
		Super.Init();
		SetSize(0, 320, 200);
		Font fnt = "SurvHudNum";
		mNumFont = HUDFont.Create(fnt, fnt.GetCharWidth("0"), Mono_CellLeft, 1, 1);
		mSmall = HUDFont.Create(SmallFont);
		mBig = HUDFont.Create(BigFont);
		mWatch = HUDFont.Create("SurvWatch");
		mWatchSmall = HUDFont.Create("SurvWatchSm");
	}

	override void Draw(int state, double TicFrac)
	{
		if (SurvIntro.Playing()) return;		// the opening cutscene: no HUD, no crosshair
		for (int i = 0; i < introHeld.Size(); i++) AddNotice(introHeld[i]);
		introHeld.Clear();
		Super.Draw(state, TicFrac);
		if (state == HUD_None || state == HUD_AltHud) return;
		BeginHUD();

		let p = SurvivorPlayer(CPlayer.mo);
		bool gridOpen = Menu.GetCurrentMenu() is "SurvGridMenu";	// screens draw their own item info
		DrawVitals();
		DrawWatch();
		DrawPosition();
		if (p) DrawSurvivalBars(p);
		DrawAmmo();
		if (gridOpen) return;
		if (p) DrawHotbar(p);
		if (p) DrawSupplies(p);
		if (p && p.placingItem != 'None') DrawPlacingHint(p);
		else if (p && p.lookPrompt.Length()) DrawPrompt(p.lookPrompt);
		DrawNews(p);
		DrawPickups();
	}

	// Nothing goes to the top-left notify lines: all messages show at the top centre
	// (DrawPickups; on a grid screen SurvGridMenu.DrawNotices). Only chat prints as usual.
	override bool ProcessNotify(EPrintLevel printlevel, String outline)
	{
		int type = printlevel & PRINT_TYPES;
		if (type == PRINT_CHAT || type == PRINT_TEAMCHAT) return false;
		String s = outline;
		s.StripRight();
		if (s.Length() == 0) return true;
		if (SurvIntro.Playing()) introHeld.Push(s);	// shown once the cutscene ends (Draw)
		else AddNotice(s);
		return true;
	}

	void AddNotice(String s)
	{
		int last = pickupText.Size() - 1;
		if (last >= 0 && pickupText[last] == s && TicsLeft(last) > 0)
		{
			pickupCount[last]++;		// the same message again: count it on one line
			pickupTic[last] = gametic;
			return;
		}
		pickupText.Push(s);
		pickupTic.Push(gametic);
		pickupCount.Push(1);
		pickupAdded.Push(gametic);
		while (pickupText.Size() > PICKUP_MAX) DeleteNotice(0);
	}

	void DeleteNotice(int i)
	{
		pickupText.Delete(i);
		pickupTic.Delete(i);
		pickupCount.Delete(i);
		pickupAdded.Delete(i);
	}

	int TicsLeft(int i)
	{
		int stay = PICKUP_TICS + max(0, int(pickupText[i].Length()) - PICKUP_READ) * 3 / 2;
		return stay - (gametic - pickupTic[i]);
	}

	// The messages showing now as lines of at most `width` (of the big font, unscaled), newest
	// message first, each line with its alpha. Returns how many lines the newest one takes.
	int NoticeLines(int width, out Array<String> lines, out Array<double> alphas)
	{
		for (int i = pickupText.Size() - 1; i >= 0; i--) if (TicsLeft(i) <= 0) DeleteNotice(i);
		int first = 0;
		for (int i = pickupText.Size() - 1; i >= 0; i--)
		{
			String s = pickupText[i];
			if (pickupCount[i] > 1) s = String.Format("%s  x%d", s, pickupCount[i]);
			double alpha = clamp(TicsLeft(i) / double(PICKUP_FADE), 0., 1.);
			let broken = mBig.mFont.BreakLines(s, width);
			for (int k = 0; k < broken.Count(); k++)
			{
				lines.Push(broken.StringAt(k));
				alphas.Push(alpha);
			}
			if (i == pickupText.Size() - 1) first = lines.Size();
		}
		return first;
	}

	override void FlushNotify()
	{
		pickupText.Clear();
		pickupTic.Clear();
		pickupCount.Clear();
		pickupAdded.Clear();
	}

	void DrawPickups()
	{
		Array<String> lines;
		Array<double> alphas;
		Vector2 hudScale = GetHUDScale();
		int first = NoticeLines(int(Screen.GetWidth() / hudScale.x * PICKUP_W / PICKUP_SCALE), lines, alphas);
		if (lines.Size() == 0) return;
		double lineH = mBig.mFont.GetHeight() * PICKUP_SCALE + 2;
		// The newest message slides down from above; the rest ease down with it.
		double slide = clamp((gametic - pickupAdded[pickupAdded.Size() - 1]) / double(PICKUP_SLIDE), 0., 1.);
		double shift = (1 - slide) * lineH * first;
		for (int i = 0; i < lines.Size(); i++)
		{
			DrawString(mBig, lines[i], (0, PICKUP_Y + i * lineH - shift), DI_SCREEN_CENTER_TOP | DI_TEXT_ALIGN_CENTER, Font.CR_GOLD,
				i < first ? alphas[i] * slide : alphas[i], scale: (PICKUP_SCALE, PICKUP_SCALE));
		}
	}

	// Top left while there is news the player hasn't looked at: a flashing icon and the key that opens its screen. A scroll
	// for objectives given or done (SurvObjectives.news), under it (or in its place) a gear for recipes learned
	// (SurvivorPlayer.recipeNews). Images: tools/make/make_quest_icon.py.
	const QUEST_D = 22;
	const QUEST_RES = 6.;		// its texels per HUD unit
	const QUEST_FLASH = 35;		// tics per flash
	const QUEST_PITCH = 38;		// from one icon down to the next

	void DrawNews(SurvivorPlayer p)
	{
		double y = 6;
		let o = SurvObjectives.Get();
		if (o && o.news)
		{
			DrawNewsIcon("SVQUEST", y, "surv_objectives", "Q", "to open");
			y += QUEST_PITCH;
		}
		if (p && p.recipeNews) DrawNewsIcon("SVGEAR", y, "surv_crafting", "C", "Recipe");
	}

	void DrawNewsIcon(String image, double y, String command, String defaultKey, String label)
	{
		double alpha = 0.55 + 0.45 * cos(360. * (gametic % QUEST_FLASH) / QUEST_FLASH);
		DrawImage(image, (6, y), DI_SCREEN_LEFT_TOP | DI_ITEM_LEFT_TOP, alpha, (-1, -1), (1 / QUEST_RES, 1 / QUEST_RES));
		String key = SurvInvUtil.KeyFor(command);
		if (key.Length() == 0) key = defaultKey;
		DrawString(mSmall, String.Format("[%s] %s", key.MakeUpper(), label), (6, y + 2 + QUEST_D), DI_SCREEN_LEFT_TOP, Font.CR_GOLD);
	}

	const VITALS_SCALE = 0.7;      // the health number, relative to the HUD number font

	void DrawVitals()
	{
		DrawString(mSmall, "HEALTH", (6, -30), DI_SCREEN_LEFT_BOTTOM, Font.CR_GRAY);
		int hcol = CPlayer.health <= (CPlayer.mo ? CPlayer.mo.GetMaxHealth(true) : 100) / 4 ? Font.CR_RED : Font.CR_UNTRANSLATED;
		DrawString(mNumFont, FormatNumber(CPlayer.health, 3), (6, -20), DI_SCREEN_LEFT_BOTTOM, hcol, scale: (VITALS_SCALE, VITALS_SCALE));
	}

	// Frames per second for the readout below, averaged over FPS_WINDOW: called once each frame drawn.
	const FPS_WINDOW = 500;		// ms
	double fps;
	uint fpsStart, fpsLast;
	int fpsFrames;

	void CountFrame()
	{
		uint now = MSTime();
		if (!fpsStart || now - fpsLast > 2 * FPS_WINDOW)	// the first frame, or the HUD wasn't drawn for a while: start over
		{
			fpsStart = now;
			fpsFrames = 0;
		}
		else
		{
			fpsFrames++;
			if (now - fpsStart >= FPS_WINDOW)
			{
				fps = fpsFrames * 1000. / (now - fpsStart);
				fpsStart = now;
				fpsFrames = 0;
			}
		}
		fpsLast = now;
	}

	// Debug: frames per second, the player's map position and facing, top right (cvar surv_showpos).
	void DrawPosition()
	{
		if (SurvBuild.IsStandalone()) return;	// dev readout: never in the package
		let cv = CVar.GetCVar("surv_showpos", CPlayer);
		if (!cv || !cv.GetBool() || !CPlayer.mo) return;
		let mo = CPlayer.mo;
		int flags = DI_SCREEN_RIGHT_TOP | DI_TEXT_ALIGN_RIGHT;
		CountFrame();
		DrawString(mSmall, String.Format("FPS %d  %.1f MS", int(round(fps)), fps > 0 ? 1000 / fps : 0.), (-6, 4), flags,
			fps >= 60 ? Font.CR_GREEN : fps >= 30 ? Font.CR_YELLOW : Font.CR_RED);
		DrawString(mSmall, String.Format("X %d  Y %d  Z %d", int(mo.pos.x), int(mo.pos.y), int(mo.pos.z)),
			(-6, 13), flags, Font.CR_WHITE);
		let data = SurvData.Get();
		String skillName = StringTable.Localize(G_SkillName()).MakeUpper();
		if (data && data.HasDifficultyOverride()) skillName = String.Format("SKILL %d*", data.DifficultyIndex() + 1);
		DrawString(mSmall, String.Format("ANGLE %d  %s  %s", (int(mo.angle) % 360 + 360) % 360, level.MapName,
			skillName),
			(-6, 22), flags, Font.CR_GRAY);

		// this map's waves (waves.txt, with the skill bonus)
		if (!data) return;
		String m = level.MapName;
		if (data.WavesOff(m))
		{
			DrawString(mSmall, "WAVES OFF", (-6, 31), flags, Font.CR_DARKGRAY);
			return;
		}
		double typeMult = data.EnemyTypeMult(m);
		int maxTier;
		double higher = data.HigherTierChance(typeMult, maxTier);
		DrawString(mSmall, String.Format("PER WAVE %d  TYPE MULT %.2f  EVERY %d S", data.EnemiesPerWave(m), typeMult,
			data.WaveInterval(m)), (-6, 31), flags, Font.CR_ORANGE);
		DrawString(mSmall, String.Format("TIER 2+ %.1f%%  MAX TIER %d", higher * 100, maxTier),
			(-6, 40), flags, Font.CR_ORANGE);
	}

	// The watch, right of the health number under the food and water bars: the day, the time
	// (12 hours), AM / PM, the section of the day (MORNING / DAY / DUSK / NIGHT, SurvClock.Period)
	// with a sun (morning, day) or a moon (dusk, night). Always on. Its images and fonts are
	// made by tools/make/make_watch.py at WATCH_RES texels per HUD unit.
	const WATCH_D = 33;
	const WATCH_X = 88.;		// its centre
	const WATCH_Y = -17.5;
	const WATCH_RES = 6.;

	void DrawWatch()
	{
		let dn = SurvDayNight.Get();
		if (!dn || !dn.clock) return;
		let clock = dn.clock;
		int period = clock.Period();
		bool moon = period == SurvClock.PERIOD_NIGHT || period == SurvClock.PERIOD_DUSK;
		static const int PERIOD_COLOR[] = { Font.CR_LIGHTBLUE, Font.CR_YELLOW, Font.CR_GOLD, Font.CR_ORANGE };
		int minutes = clock.MinuteOfDay();
		int hour = minutes / 60 % 12;
		if (hour == 0) hour = 12;

		int flags = DI_SCREEN_LEFT_BOTTOM;
		int mid = flags | DI_TEXT_ALIGN_CENTER;
		Vector2 sc = (1 / WATCH_RES, 1 / WATCH_RES);
		DrawImage("SVWFACE", (WATCH_X, WATCH_Y), flags | DI_ITEM_CENTER, 1., (-1, -1), sc);
		DrawImage(moon ? "SVWMOON" : "SVWSUN", (WATCH_X, WATCH_Y - 13.2), flags | DI_ITEM_CENTER, 1., (-1, -1), sc * 0.9);
		DrawString(mWatchSmall, String.Format("DAY %d", clock.Day()), (WATCH_X, WATCH_Y - 10.6), mid, scale: sc);
		DrawString(mWatch, String.Format("%02d", hour), (WATCH_X - 0.9, WATCH_Y - 4.6), flags | DI_TEXT_ALIGN_RIGHT, scale: sc);
		DrawString(mWatch, String.Format("%02d", minutes % 60), (WATCH_X + 0.3, WATCH_Y - 4.6), flags, scale: sc);
		DrawString(mWatchSmall, minutes < 12 * 60 ? "AM" : "PM", (WATCH_X, WATCH_Y + 5.4), mid, scale: sc * 0.85);
		DrawString(mWatchSmall, SurvClock.PeriodName(period), (WATCH_X, WATCH_Y + 10.3), mid, PERIOD_COLOR[period], scale: sc * 0.68);
	}

	void DrawSurvivalBars(SurvivorPlayer p)
	{
		DrawStatBar("FOOD", p.hunger, (6, -72), Color(255, 200, 140, 40), SurvivorPlayer.WEAK_LEVEL);
		DrawStatBar("WATER", p.thirst, (6, -62), Color(255, 60, 140, 230), SurvivorPlayer.WEAK_LEVEL);
		DrawStatBar("STAMINA", p.runStamina, (6, -52), Color(255, 100, 210, 90), SurvivorPlayer.STAMINA_RECOVERY);
	}

	void DrawStatBar(String label, double value, Vector2 pos, Color barColor, double criticalLevel)
	{
		int BAR_W = 70;
		int BAR_H = 6;
		double frac = clamp(value / SurvivorPlayer.STAT_MAX, 0., 1.);
		bool critical = value <= criticalLevel;
		bool flashOff = critical && (gametic / 8) % 2 == 0;

		DrawString(mSmall, label, pos, DI_SCREEN_LEFT_BOTTOM, critical ? Font.CR_RED : Font.CR_GRAY);
		double bx = pos.x + 50;
		Fill(Color(160, 0, 0, 0), bx - 1, pos.y - 1, BAR_W + 2, BAR_H + 2, DI_SCREEN_LEFT_BOTTOM);
		if (!flashOff)
		{
			Color c = critical ? Color(255, 220, 40, 40) : barColor;
			Fill(c, bx, pos.y, BAR_W * frac, BAR_H, DI_SCREEN_LEFT_BOTTOM);
		}
	}

	void DrawAmmo()
	{
		Inventory ammo1, ammo2;
		[ammo1, ammo2] = GetCurrentAmmo();
		if (!ammo1) return;
		int flags = DI_SCREEN_RIGHT_BOTTOM | DI_TEXT_ALIGN_RIGHT;
		if (!ammo2 || ammo2 == ammo1)
		{
			DrawString(mSmall, ammo1.GetTag(), (-6, -30), flags, Font.CR_GRAY);
			DrawString(mNumFont, FormatNumber(ammo1.Amount, 3), (-6, -20), flags);
			return;
		}
		// A gun with a magazine (the pistol's cylinder): loaded "/ max" big, the reserve
		// (ammo 2) above it, and a reload hint when it's empty but there are rounds left.
		String cap = "/" .. ammo1.MaxAmount;
		DrawString(mSmall, cap, (-6, -12), flags, Font.CR_GRAY);
		int capW = mSmall.mFont.StringWidth(cap);
		DrawString(mNumFont, FormatNumber(ammo1.Amount, 1), (-8 - capW, -20), flags,
			ammo1.Amount > 0 ? Font.CR_UNTRANSLATED : Font.CR_RED);
		DrawString(mSmall, ammo2.GetTag() .. " " .. ammo2.Amount, (-6, -30), flags, Font.CR_GRAY);
		if (ammo1.Amount == 0 && ammo2.Amount > 0)
		{
			int k1, k2;
			[k1, k2] = Bindings.GetKeysForCommand("+reload");
			String key = k1 ? KeyBindings.NameKeys(k1, 0, false) : "R";
			DrawString(mSmall, key.MakeUpper() .. ": RELOAD", (-6, -40), flags, Font.CR_RED);
		}
	}

	// Nine slots along the bottom, numbered like the keys. The equipped weapon's
	// slot is framed in gold; items you've run out of are faded.
	const HB_SLOT = 18;
	const HB_PITCH = 20;
	const ATTACH_GAP = 2;	// extra space between the water box and the attachment box

	void DrawHotbar(SurvivorPlayer p)
	{
		int flags = DI_SCREEN_CENTER_BOTTOM;
		int n = SurvivorPlayer.HOTBAR_SLOTS;
		double x0 = -(n * HB_PITCH - (HB_PITCH - HB_SLOT)) / 2.;
		double y = -2 - HB_SLOT;
		for (int i = 0; i < n; i++)
		{
			double x = x0 + i * HB_PITCH;
			let cls = p.HotbarClass(i);
			let item = cls ? p.FindInventory(cls) : null;
			bool equipped = item && CPlayer.ReadyWeapon == item;
			let tool = SurvWeapon(item);
			if (equipped && tool) equipped = p.SlotUnit(i) == tool.activeUnit;	// the one in hand, of several
			Fill(Color(170, 20, 18, 14), x, y, HB_SLOT, HB_SLOT, flags);
			bool highlighted = equipped || p.hotbarSelection == i;
			Color edge = highlighted ? Color(255, 255, 200, 60) : Color(200, 90, 84, 70);
			Fill(edge, x, y, HB_SLOT, 1, flags);
			Fill(edge, x, y + HB_SLOT - 1, HB_SLOT, 1, flags);
			Fill(edge, x, y, 1, HB_SLOT, flags);
			Fill(edge, x + HB_SLOT - 1, y, 1, HB_SLOT, flags);
			if (cls)
			{
				DrawTexture(SurvInvUtil.IconFor(cls), (x + HB_SLOT / 2., y + HB_SLOT / 2.), flags | DI_ITEM_CENTER,
					item ? 1.0 : 0.3, (HB_SLOT - 4, HB_SLOT - 4));
				double w = SurvWear.UnitFraction(item, p.SlotUnit(i));	// a breakable tool's durability
				if (w >= 0)
				{
					Fill(Color(255, 10, 9, 8), x + 2, y + HB_SLOT - 4, HB_SLOT - 4, 2, flags);
					Fill(SurvWear.BarColor(w), x + 2, y + HB_SLOT - 4, (HB_SLOT - 4) * w, 2, flags);
				}
				if (item && !(item is "Weapon"))
					DrawString(mSmall, FormatNumber(SurvInvUtil.HotbarAmount(p, i)), (x + HB_SLOT - 1, y + HB_SLOT - 5), flags | DI_TEXT_ALIGN_RIGHT,
						Font.CR_WHITE, scale: (0.5, 0.5));
			}
			DrawString(mSmall, String.Format("%d", i + 1), (x + 1.5, y + 1), flags, highlighted ? Font.CR_GOLD : Font.CR_GRAY,
				scale: (0.5, 0.5));
		}
	}

	// Water: a permanent box right of the hotbar, labelled with the drink key and
	// how many you carry. Faded when you have none. (Food goes on the hotbar.)
	void DrawSupplies(SurvivorPlayer p)
	{
		int n = SurvivorPlayer.HOTBAR_SLOTS;
		double x = (n * HB_PITCH - (HB_PITCH - HB_SLOT)) / 2. + 8;
		DrawSupplyBox(p, "SurvCleanWater", "surv_drinkkey", "h", x);
		DrawAttachmentBox(p, x + HB_PITCH + ATTACH_GAP);
	}

	// The attachment slot (attachments.zs): right of the water, the equipped attachment's icon;
	// empty, a faint outline of a plug-in module.
	void DrawAttachmentBox(SurvivorPlayer p, double x)
	{
		int flags = DI_SCREEN_CENTER_BOTTOM;
		double y = -2 - HB_SLOT;
		let cls = p.AttachedClass();
		Fill(Color(170, 20, 18, 14), x, y, HB_SLOT, HB_SLOT, flags);
		Color edge = cls ? Color(220, 170, 120, 220) : Color(200, 80, 70, 96);
		Fill(edge, x, y, HB_SLOT, 1, flags);
		Fill(edge, x, y + HB_SLOT - 1, HB_SLOT, 1, flags);
		Fill(edge, x, y, 1, HB_SLOT, flags);
		Fill(edge, x + HB_SLOT - 1, y, 1, HB_SLOT, flags);
		if (cls)
		{
			DrawTexture(SurvInvUtil.IconFor(cls), (x + HB_SLOT / 2., y + HB_SLOT / 2.), flags | DI_ITEM_CENTER, 1.0, (HB_SLOT - 4, HB_SLOT - 4));
			return;
		}
		// empty: a small square socket in the middle
		Color socket = Color(140, 80, 70, 96);
		double s = HB_SLOT / 3.;
		double sx = x + (HB_SLOT - s) / 2.;
		double sy = y + (HB_SLOT - s) / 2.;
		Fill(socket, sx, sy, s, 1, flags);
		Fill(socket, sx, sy + s - 1, s, 1, flags);
		Fill(socket, sx, sy, 1, s, flags);
		Fill(socket, sx + s - 1, sy, 1, s, flags);
	}

	void DrawSupplyBox(SurvivorPlayer p, class<Inventory> cls, String command, String fallbackKey, double x)
	{
		int flags = DI_SCREEN_CENTER_BOTTOM;
		double y = -2 - HB_SLOT;
		int have = p.CountInv(cls);
		Fill(Color(170, 20, 18, 14), x, y, HB_SLOT, HB_SLOT, flags);
		Color edge = Color(200, 70, 96, 70);
		Fill(edge, x, y, HB_SLOT, 1, flags);
		Fill(edge, x, y + HB_SLOT - 1, HB_SLOT, 1, flags);
		Fill(edge, x, y, 1, HB_SLOT, flags);
		Fill(edge, x + HB_SLOT - 1, y, 1, HB_SLOT, flags);
		DrawTexture(SurvInvUtil.IconFor(cls), (x + HB_SLOT / 2., y + HB_SLOT / 2.), flags | DI_ITEM_CENTER,
			have > 0 ? 1.0 : 0.3, (HB_SLOT - 4, HB_SLOT - 4));
		String key = SurvInvUtil.KeyFor(command);
		if (key.Length() == 0) key = fallbackKey;
		DrawString(mSmall, key.MakeLower(), (x + 1.5, y + 1), flags, Font.CR_GREEN, scale: (0.5, 0.5));
		DrawString(mSmall, String.Format("%d", have), (x + HB_SLOT - 1, y + HB_SLOT - 5), flags | DI_TEXT_ALIGN_RIGHT,
			have > 0 ? Font.CR_WHITE : Font.CR_RED, scale: (0.5, 0.5));
	}

	// Placement mode: what the buttons do, and whether the spot is free.
	void DrawPlacingHint(SurvivorPlayer p)
	{
		String place = SurvInvUtil.KeyFor("+attack");
		String cancel = SurvInvUtil.KeyFor("+altattack");
		if (place.Length() == 0) place = "Attack";
		if (cancel.Length() == 0) cancel = "Alt attack";
		String s = String.Format("[%s] Place    [Wheel] Rotate    [%s] Cancel", place, cancel);
		DrawString(mSmall, s, (0, 16), DI_SCREEN_CENTER | DI_TEXT_ALIGN_CENTER, Font.CR_GOLD);
		if (!p.placeOk)
			DrawString(mSmall, "No room there", (0, 26), DI_SCREEN_CENTER | DI_TEXT_ALIGN_CENTER, Font.CR_RED);
	}

	void DrawPrompt(String what)
	{
		int k1, k2;
		[k1, k2] = Bindings.GetKeysForCommand("+use");
		String key = k1 ? KeyBindings.NameKeys(k1, 0, false) : "Use";
		DrawString(mSmall, String.Format("[%s] %s", key, what), (0, 16), DI_SCREEN_CENTER | DI_TEXT_ALIGN_CENTER, Font.CR_GOLD);
	}
}
