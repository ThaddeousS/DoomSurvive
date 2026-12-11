// The "World Settings" screen (MENUDEF OptionMenu "WorldSettings"), opened by the main menu's
// New Game in place of the engine's skill list. Each setting is a slider on a CVar
// (CVARINFO surv_world_*, remembered between games); "Start Game" (MENUDEF SurvStartGame)
// starts a new game with them. A new setting: a CVar, a Slider line in MENUDEF, and whatever
// reads it when the game starts.
//   Skill 1-5 (surv_world_skill) = the MAPINFO skill index + 1 (skills "Skill 1" .. "Skill 5"),
//   so it is the game's skill: saved with the game, read by SurvData.SkillFactor (waves) and
//   the skills' own DamageFactor / AmmoFactor.
//   Day length, food / water time, stack size (surv_world_daymin / _hunger / _thirst / _stack)
//   are copied into the game when it starts: SurvWorldConfig (data.zs) holds them.
// "Player Settings" (MENUDEF SurvMenuLink) opens the second screen, OptionMenu "PlayerSettings"
// (same class, same look, its own Start Game): starting health, inventory size, starting water
// and food (surv_player_*), copied into SurvWorldConfig too; SurvivorPlayer.ApplyStart sets the
// health / food / water on the game's first tic, the inventory size is SurvWorldConfig.InvBlocks.

// A centred link to another menu (MENUDEF: SurvMenuLink "label", "MenuName").
class OptionMenuItemSurvMenuLink : OptionMenuItem
{
	OptionMenuItemSurvMenuLink Init(String label, Name target)
	{
		Super.Init(label, target, true);
		return self;
	}

	override int Draw(OptionMenuDescriptor desc, int y, int indent, bool selected)
	{
		int x = drawLabel(indent, y, selected ? OptionMenuSettings.mFontColorSelection : OptionMenuSettings.mFontColorMore);
		return x - 16 * CleanXfac_1;
	}

	override bool Selectable()
	{
		return true;
	}

	override bool Activate()
	{
		Menu.MenuSound("menu/choose");
		Menu.SetMenu(mAction);
		return true;
	}
}

class OptionMenuItemSurvStartGame : OptionMenuItem
{
	OptionMenuItemSurvStartGame Init(String label)
	{
		Super.Init(label, 'None', true);
		return self;
	}

	override int Draw(OptionMenuDescriptor desc, int y, int indent, bool selected)
	{
		int x = drawLabel(indent, y, selected ? OptionMenuSettings.mFontColorSelection : OptionMenuSettings.mFontColorMore);
		return x - 16 * CleanXfac_1;		// the cursor left of the centred label
	}

	override bool Selectable()
	{
		return true;
	}

	override bool Activate()
	{
		Menu.MenuSound("menu/choose");
		// the engine's own "start a new game" (what a skill menu item does), at the chosen skill
		Menu.SetMenu('StartGame', SurvWorldSettings.SkillIndex());
		return true;
	}
}

class SurvWorldSettings ui
{
	const SKILL_MIN = 1;
	const SKILL_MAX = 5;

	// the MAPINFO skill index for the World Settings skill
	static int SkillIndex()
	{
		let cv = CVar.FindCVar('surv_world_skill');
		return clamp(cv ? cv.GetInt() : SKILL_MIN, SKILL_MIN, SKILL_MAX) - 1;
	}
}

// The screen itself: the engine's option menu (sliders, keys, mouse), laid out under the title
// art's lettering (SVTITLE: title + subtitle down to y 55 of 200) with a dark panel behind it,
// so the art stays visible round it (MENUDEF DontDim).
class SurvWorldSettingsMenu : OptionMenu
{
	const TOP = 64;			// caption top, in the title art's 200 rows
	const PANEL_PAD = 8;	// panel margin round the caption and items, clean pixels
	const PANEL_W = 520;	// least panel width, clean pixels (covers the slider rows: label, bar, value); wider for a longer line

	int captionBottom;

	// screen y of a row of the 320x200 title art (drawn to the full screen height)
	static int ArtY(double y)
	{
		return int(y * Screen.GetHeight() / 200.0);
	}

	override int DrawCaption(String title, int y, bool drawit)
	{
		int top = ArtY(TOP);
		if (drawit)
		{
			int w = BigFont.StringWidth(title) * CleanXfac_1;
			Screen.DrawText(BigFont, Font.CR_UNTRANSLATED, (Screen.GetWidth() - w) / 2, top, title, DTA_CleanNoMove_1, true);
		}
		captionBottom = top + (BigFont.GetHeight() + 6) * CleanYfac_1;
		return captionBottom;
	}

	override void Drawer()
	{
		int top = ArtY(TOP) - PANEL_PAD * CleanYfac_1;
		int rows = 0;
		int widest = PANEL_W;
		for (int i = 0; i < mDesc.mItems.Size(); i++)
		{
			if (!mDesc.mItems[i].Visible()) continue;
			rows++;
			widest = max(widest, Menu.OptionWidth(mDesc.mItems[i].mLabel) + PANEL_PAD * 4);
		}
		int h = (BigFont.GetHeight() + 6 + PANEL_PAD * 2) * CleanYfac_1 + rows * OptionMenuSettings.mLinespacing * CleanYfac_1;
		int w = widest * CleanXfac_1;
		Screen.Dim(0, 0.72, (Screen.GetWidth() - w) / 2, top, w, h);
		Super.Drawer();
	}
}
