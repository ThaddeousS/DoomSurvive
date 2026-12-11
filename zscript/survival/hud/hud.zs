// Survival HUD: health/armor, hunger/thirst bars, ammo, the hotbar (keys 1-9),
// selected item and the "press Use" prompt for containers.

class SurvStatusBar : BaseStatusBar
{
	HUDFont mNumFont;
	HUDFont mSmall;
	HUDFont mBig;

	// Pickup messages, taken from the notify area (ProcessNotify) and drawn big at the top
	// centre of the screen instead: stored oldest first, each with its gametic and a repeat
	// count; drawn newest on top, sliding down in and pushing the older ones down.
	const PICKUP_MAX = 3;		// lines shown at once
	const PICKUP_TICS = 70;		// how long one stays (2 s)
	const PICKUP_FADE = 20;		// fading out over its last tics
	const PICKUP_Y = 8;		// top line, from the top of the screen
	const PICKUP_Y_CLOCK = 36;	// ... below the clock when it's shown
	const PICKUP_SCALE = 0.64;	// of the big font
	const PICKUP_SLIDE = 6;		// tics a new line takes to slide down into place
	Array<String> pickupText;
	Array<String> introHeld;		// console messages held back while the opening cutscene plays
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
	}

	override void Draw(int state, double TicFrac)
	{
		if (SurvIntro.Playing()) return;		// the opening cutscene: no HUD, no crosshair
		for (int i = 0; i < introHeld.Size(); i++) Console.Printf("%s", introHeld[i]);
		introHeld.Clear();
		Super.Draw(state, TicFrac);
		if (state == HUD_None || state == HUD_AltHud) return;
		BeginHUD();

		let p = SurvivorPlayer(CPlayer.mo);
		bool gridOpen = Menu.GetCurrentMenu() is "SurvGridMenu";	// screens draw their own item info
		DrawVitals();
		DrawClock();
		DrawPosition();
		if (p) DrawSurvivalBars(p);
		DrawAmmo();
		if (gridOpen) return;
		if (p) DrawHotbar(p);
		if (p) DrawSupplies(p);
		if (p && p.placingItem != 'None') DrawPlacingHint(p);
		else if (p && p.lookPrompt.Length()) DrawPrompt(p.lookPrompt);
		DrawPickups();
	}

	// "Picked up ..." messages (PRINT_LOW) skip the top-left notify lines and show in the
	// middle of the screen (DrawPickups). Everything else prints as usual.
	override bool ProcessNotify(EPrintLevel printlevel, String outline)
	{
		if (SurvIntro.Playing())		// printed once the opening cutscene ends (Draw)
		{
			String held = outline;
			held.StripRight();
			if (held.Length()) introHeld.Push(held);
			return true;
		}
		if ((printlevel & PRINT_TYPES) != PRINT_LOW) return false;
		String s = outline;
		s.StripRight();
		if (s.Length() == 0) return true;
		int last = pickupText.Size() - 1;
		if (last >= 0 && pickupText[last] == s && gametic - pickupTic[last] < PICKUP_TICS)
		{
			pickupCount[last]++;		// the same pickup again: count it on one line
			pickupTic[last] = gametic;
			return true;
		}
		pickupText.Push(s);
		pickupTic.Push(gametic);
		pickupCount.Push(1);
		pickupAdded.Push(gametic);
		while (pickupText.Size() > PICKUP_MAX)
		{
			pickupText.Delete(0);
			pickupTic.Delete(0);
			pickupCount.Delete(0);
			pickupAdded.Delete(0);
		}
		return true;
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
		while (pickupText.Size() && gametic - pickupTic[0] >= PICKUP_TICS)
		{
			pickupText.Delete(0);
			pickupTic.Delete(0);
			pickupCount.Delete(0);
			pickupAdded.Delete(0);
		}
		int n = pickupText.Size();
		if (n == 0) return;
		let cv = CVar.GetCVar("surv_showclock", CPlayer);
		double top = cv && cv.GetBool() ? PICKUP_Y_CLOCK : PICKUP_Y;
		double lineH = mBig.mFont.GetHeight() * PICKUP_SCALE + 2;
		// The newest line slides down from above; the rest ease down with it.
		double slide = clamp((gametic - pickupAdded[n - 1]) / double(PICKUP_SLIDE), 0., 1.);
		double shift = (1 - slide) * lineH;
		for (int i = n - 1; i >= 0; i--)
		{
			int row = n - 1 - i;			// 0 = newest, at the top
			int left = PICKUP_TICS - (gametic - pickupTic[i]);
			double alpha = clamp(left / double(PICKUP_FADE), 0., 1.);
			if (row == 0) alpha *= slide;		// fades in as it slides down
			String s = pickupText[i];
			if (pickupCount[i] > 1) s = String.Format("%s  x%d", s, pickupCount[i]);
			DrawString(mBig, s, (0, top + row * lineH - shift), DI_SCREEN_CENTER_TOP | DI_TEXT_ALIGN_CENTER, Font.CR_GOLD,
				alpha, scale: (PICKUP_SCALE, PICKUP_SCALE));
		}
	}

	const VITALS_SCALE = 0.7;      // health / armor numbers, relative to the HUD number font

	void DrawVitals()
	{
		DrawString(mSmall, "HEALTH", (6, -30), DI_SCREEN_LEFT_BOTTOM, Font.CR_GRAY);
		int hcol = CPlayer.health <= (CPlayer.mo ? CPlayer.mo.GetMaxHealth(true) : 100) / 4 ? Font.CR_RED : Font.CR_UNTRANSLATED;
		DrawString(mNumFont, FormatNumber(CPlayer.health, 3), (6, -20), DI_SCREEN_LEFT_BOTTOM, hcol, scale: (VITALS_SCALE, VITALS_SCALE));

		let armor = CPlayer.mo.FindInventory("BasicArmor", true);
		if (armor && armor.Amount > 0)
		{
			DrawString(mSmall, "ARMOR", (66, -30), DI_SCREEN_LEFT_BOTTOM, Font.CR_GRAY);
			DrawString(mNumFont, FormatNumber(armor.Amount, 3), (66, -20), DI_SCREEN_LEFT_BOTTOM, scale: (VITALS_SCALE, VITALS_SCALE));
		}
	}

	// Debug: the player's map position and facing, top right (cvar surv_showpos).
	void DrawPosition()
	{
		if (SurvBuild.IsStandalone()) return;	// dev readout: never in the package
		let cv = CVar.GetCVar("surv_showpos", CPlayer);
		if (!cv || !cv.GetBool() || !CPlayer.mo) return;
		let mo = CPlayer.mo;
		int flags = DI_SCREEN_RIGHT_TOP | DI_TEXT_ALIGN_RIGHT;
		DrawString(mSmall, String.Format("X %d  Y %d  Z %d", int(mo.pos.x), int(mo.pos.y), int(mo.pos.z)),
			(-6, 4), flags, Font.CR_WHITE);
		DrawString(mSmall, String.Format("ANGLE %d  %s  %s", (int(mo.angle) % 360 + 360) % 360, level.MapName,
			StringTable.Localize(G_SkillName()).MakeUpper()),
			(-6, 13), flags, Font.CR_GRAY);

		// this map's waves (waves.txt, with the skill bonus)
		let data = SurvData.Get();
		if (!data) return;
		String m = level.MapName;
		if (data.WavesOff(m))
		{
			DrawString(mSmall, "WAVES OFF", (-6, 22), flags, Font.CR_DARKGRAY);
			return;
		}
		double typeMult = data.EnemyTypeMult(m);
		int maxTier;
		double higher = data.HigherTierChance(typeMult, maxTier);
		DrawString(mSmall, String.Format("PER WAVE %d  TYPE MULT %.2f  EVERY %d S", data.EnemiesPerWave(m), typeMult,
			data.WaveInterval(m)), (-6, 22), flags, Font.CR_ORANGE);
		DrawString(mSmall, String.Format("TIER 2+ %.1f%%  MAX TIER %d", higher * 100, maxTier),
			(-6, 31), flags, Font.CR_ORANGE);
	}

	// Digital 12-hour clock, top center. Toggled with the clock key (surv_showclock).
	void DrawClock()
	{
		let cv = CVar.GetCVar("surv_showclock", CPlayer);
		if (!cv || !cv.GetBool()) return;
		let dn = SurvDayNight.Get();
		if (!dn || !dn.clock) return;
		let clock = dn.clock;
		bool night = clock.IsNight();

		int flags = DI_SCREEN_CENTER_TOP;
		Fill(Color(60, 90, 60), -47, 2, 94, 32, flags);			// bezel
		Fill(Color(255, 6, 12, 6), -46, 3, 92, 30, flags);		// LCD
		DrawString(mBig, clock.Format12h(), (0, 6), flags | DI_TEXT_ALIGN_CENTER, Font.CR_GREEN);
		DrawString(mSmall, String.Format("DAY %d  %s", clock.Day(), night ? "NIGHT" : "DAY"), (0, 23),
			flags | DI_TEXT_ALIGN_CENTER, night ? Font.CR_LIGHTBLUE : Font.CR_GOLD);
	}

	void DrawSurvivalBars(SurvivorPlayer p)
	{
		DrawStatBar("FOOD", p.hunger, (6, -52), Color(255, 200, 140, 40));
		DrawStatBar("WATER", p.thirst, (6, -42), Color(255, 60, 140, 230));
	}

	void DrawStatBar(String label, double value, Vector2 pos, Color barColor)
	{
		int BAR_W = 70;
		int BAR_H = 6;
		double frac = clamp(value / SurvivorPlayer.STAT_MAX, 0., 1.);
		bool critical = value <= SurvivorPlayer.WEAK_LEVEL;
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
			Color edge = equipped ? Color(255, 255, 200, 60) : Color(200, 90, 84, 70);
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
			DrawString(mSmall, String.Format("%d", i + 1), (x + 1.5, y + 1), flags, equipped ? Font.CR_GOLD : Font.CR_GRAY,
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
