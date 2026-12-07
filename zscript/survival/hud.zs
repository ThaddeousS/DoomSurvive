// Survival HUD: health/armor, hunger/thirst bars, ammo, selected item,
// resource counts and the "press Use" prompt for containers.

class SurvStatusBar : BaseStatusBar
{
	HUDFont mNumFont;
	HUDFont mSmall;
	HUDFont mBig;

	// Resources listed in the top-right corner.
	Array<class<Inventory> > resourceList;

	override void Init()
	{
		Super.Init();
		SetSize(0, 320, 200);
		Font fnt = "HUDFONT_DOOM";
		mNumFont = HUDFont.Create(fnt, fnt.GetCharWidth("0"), Mono_CellLeft, 1, 1);
		mSmall = HUDFont.Create(SmallFont);
		mBig = HUDFont.Create(BigFont);
		resourceList.Push("SurvScrapMetal");
		resourceList.Push("SurvCloth");
		resourceList.Push("SurvChemicals");
		resourceList.Push("SurvWiring");
		resourceList.Push("SurvDirtyWater");
	}

	override void Draw(int state, double TicFrac)
	{
		Super.Draw(state, TicFrac);
		if (state == HUD_None || state == HUD_AltHud) return;
		BeginHUD();

		let p = SurvivorPlayer(CPlayer.mo);
		bool gridOpen = Menu.GetCurrentMenu() is "SurvGridMenu";	// screens draw their own item info
		DrawVitals();
		DrawClock();
		if (p) DrawSurvivalBars(p);
		DrawAmmo();
		if (gridOpen) return;
		DrawSelectedItem();
		DrawResources();
		if (p && p.lookPrompt.Length()) DrawPrompt(p.lookPrompt);
	}

	void DrawVitals()
	{
		DrawString(mSmall, "HEALTH", (6, -30), DI_SCREEN_LEFT_BOTTOM, Font.CR_GRAY);
		int hcol = CPlayer.health <= 25 ? Font.CR_RED : Font.CR_UNTRANSLATED;
		DrawString(mNumFont, FormatNumber(CPlayer.health, 3), (6, -20), DI_SCREEN_LEFT_BOTTOM, hcol);

		let armor = CPlayer.mo.FindInventory("BasicArmor", true);
		if (armor && armor.Amount > 0)
		{
			DrawString(mSmall, "ARMOR", (66, -30), DI_SCREEN_LEFT_BOTTOM, Font.CR_GRAY);
			DrawString(mNumFont, FormatNumber(armor.Amount, 3), (66, -20), DI_SCREEN_LEFT_BOTTOM);
		}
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
		DrawString(mSmall, ammo1.GetTag(), (-6, -30), DI_SCREEN_RIGHT_BOTTOM | DI_TEXT_ALIGN_RIGHT, Font.CR_GRAY);
		DrawString(mNumFont, FormatNumber(ammo1.Amount, 3), (-6, -20), DI_SCREEN_RIGHT_BOTTOM | DI_TEXT_ALIGN_RIGHT);
	}

	void DrawSelectedItem()
	{
		let item = CPlayer.mo.InvSel;
		if (!item) return;
		DrawInventoryIcon(item, (0, -14), DI_SCREEN_CENTER_BOTTOM | DI_ITEM_CENTER_BOTTOM | DI_DIMDEPLETED, boxsize: (24, 20));
		String s = String.Format("%s x%d", item.GetTag(), item.Amount);
		DrawString(mSmall, s, (0, -11), DI_SCREEN_CENTER_BOTTOM | DI_TEXT_ALIGN_CENTER);
	}

	void DrawResources()
	{
		double y = 4;
		for (int i = 0; i < resourceList.Size(); i++)
		{
			let cls = resourceList[i];
			int n = CPlayer.mo.CountInv(cls);
			String s = String.Format("%s  %d", GetDefaultByType(cls).GetTag(), n);
			DrawString(mSmall, s, (-6, y), DI_SCREEN_RIGHT_TOP | DI_TEXT_ALIGN_RIGHT, n > 0 ? Font.CR_WHITE : Font.CR_DARKGRAY);
			y += 9;
		}
	}

	void DrawPrompt(String what)
	{
		int k1, k2;
		[k1, k2] = Bindings.GetKeysForCommand("+use");
		String key = k1 ? KeyBindings.NameKeys(k1, 0, false) : "Use";
		DrawString(mSmall, String.Format("[%s] %s", key, what), (0, 16), DI_SCREEN_CENTER | DI_TEXT_ALIGN_CENTER, Font.CR_GOLD);
	}
}
