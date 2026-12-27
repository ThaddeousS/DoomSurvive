// Grid screens: inventory (Tab), crafting (C) and the loot screen that opens
// when a container is searched (drag items between container and player).
// All are non-pausing menus: the game keeps running while they're open.
// Anything that changes game state is sent to SurvEvents as a network event.

// One grid of item blocks on a screen.
class SurvGrid ui
{
	String label;
	double x;
	double y;
	int cols;
	int rows;
	int sel;
	int topRow;
	bool hasSelection;
	bool fixedSlots;		// every cell is a slot (ref < 0 = empty); used by the hotbar
	bool numbered;			// small 1..n labels in the corners
	bool internalDrop;		// blocks can be dragged within this grid (rearranging)
	int capacity;			// cells drawn (0 = every cell): the player's inventory size (AddPlayerGrid)
	double fullX;			// the player's grid: where a full-width one stands, its width and height (FitPlayerGrid)
	int fullCols;
	int maxRows;

	Array<TextureID> icon;
	Array<int> count;
	Array<bool> disabled;	// drawn with a red overlay
	Array<bool> dimmed;		// drawn faded (hotbar item you don't have any more)
	Array<int> ref;			// what the block stands for; meaning set by the menu
	Array<double> wear;		// a breakable tool's durability (0..1) as a bar; -1 = none

	void Clear()
	{
		wear.Clear();
		icon.Clear();
		count.Clear();
		disabled.Clear();
		dimmed.Clear();
		ref.Clear();
	}

	void Add(TextureID ic, int n, int r, bool dis = false, bool dim = false)
	{
		icon.Push(ic);
		count.Push(n);
		ref.Push(r);
		disabled.Push(dis);
		dimmed.Push(dim);
		wear.Push(-1);
	}

	// The block just added shows this durability (SurvWear fraction; -1 = no bar).
	void SetLastWear(double w) { if (wear.Size()) wear[wear.Size() - 1] = w; }

	// A container's items: AddStacks, plus each breakable tool's durability.
	void AddStoredStacks(SurvContainer store, class<Inventory> cls, int amount, int r)
	{
		int first = Size();
		AddStacks(cls, amount, r);
		for (int i = first; i < Size(); i++) wear[i] = store.StoredWear(cls, i - first);
	}

	bool Filled(int idx) { return idx >= 0 && idx < Size() && (!fixedSlots || ref[idx] >= 0); }

	// Adds an item amount split into blocks of its stack size.
	void AddStacks(class<Inventory> cls, int amount, int r)
	{
		int stack = SurvInvUtil.StackSize(cls);
		TextureID ic = SurvInvUtil.IconFor(cls);
		while (amount > 0)
		{
			int n = min(stack, amount);
			Add(ic, n, r);
			amount -= n;
		}
	}

	// A player's grid items: the stacks, then the singles split off them.
	void AddPlayerStacks(Actor owner, class<Inventory> cls, int amount, int r)
	{
		int loose = SurvInvUtil.LooseIn(owner, cls, amount);
		int first = Size();
		AddStacks(cls, amount - loose, r);
		TextureID ic = SurvInvUtil.IconFor(cls);
		for (int i = 0; i < loose; i++) Add(ic, 1, r);
		// a tool's grid blocks are its units after the ones on the hotbar (SurvWeapon.units)
		let item = owner.FindInventory(cls);
		int unit0 = SurvInvUtil.HotbarSlotsFor(owner, cls);
		for (int i = first; i < Size(); i++) wear[i] = SurvWear.UnitFraction(item, unit0 + i - first);
	}

	// Which of its kind block idx is, if it's a tool (its index in SurvWeapon.units); -1 else.
	// The grid's tool blocks come after the hotbar slots holding it, in order.
	int ToolUnit(Actor owner, class<Inventory> cls, int idx)
	{
		if (!(cls is "SurvWeapon") || idx < 0 || idx >= Size()) return -1;
		int k = 0;
		for (int i = 0; i < idx; i++) if (ref[i] == ref[idx]) k++;
		return SurvInvUtil.HotbarSlotsFor(owner, cls) + k;
	}

	int Size() { return icon.Size(); }
	double Width() { return cols * SurvGridMenu.PITCH - SurvGridMenu.GAP; }
	double Height() { return rows * SurvGridMenu.PITCH - SurvGridMenu.GAP; }

	void ClampSelection()
	{
		sel = clamp(sel, 0, max(0, Size() - 1));
		int row = sel / cols;
		if (row < topRow) topRow = row;
		if (row >= topRow + rows) topRow = row - rows + 1;
	}
}

// ---------------------------------------------------------------------------
// Base screen: one or more grids, keyboard + mouse, drag and drop
// ---------------------------------------------------------------------------

class SurvGridMenu : GenericMenu
{
	// Layout in a 480x300 virtual screen, scaled uniformly and centered.
	const VW = 480;
	const VH = 300;
	const DETAIL_W = 320;		// item details / hints wrap past this width (virtual pixels)
	const DETAIL_LINE = 11;		// their line height
	const SLOT = 32;
	const GAP = 4;
	const PITCH = 36;		// SLOT + GAP
	const GRID_X = 98;		// centers an 8-column grid

	Array<SurvGrid> grids;
	SurvGrid playerGrid;		// the player's inventory grid (AddPlayerGrid)
	int focus;
	double detailX;			// the item details' middle and width (Setup may move them)
	double detailW;

	// mouse / drag state (virtual coordinates)
	bool pressed;
	bool dragging;
	bool pressWasSelected;
	int dragGrid;
	int dragIndex;
	double pressX;
	double pressY;
	double mouseX;
	double mouseY;

	double scale;
	double virtW;
	double virtH;
	double offX;
	double offY;

	// --- for subclasses ------------------------------------------------------
	virtual void Setup() {}							// create grids
	virtual void Rebuild() {}						// refill grids from game state (every tic)
	virtual void Activate(int g, int index) {}		// Enter / click a selected block again
	virtual bool OneClick(int g) { return false; }	// a click activates at once, selected or not
	virtual bool CanDrag() { return true; }			// can blocks be dragged on this screen?
	virtual void Dropped(int fromGrid, int index, int toGrid, int toIndex) {}	// toIndex: slot under the mouse or -1
	virtual void DroppedOutside(int fromGrid, int index) {}
	virtual void DrawDetails(int g, int index, double y) {}
	virtual void DrawExtras() {}
	virtual bool ClickExtras(double x, double y) { return false; }
	virtual bool YellowScrollArrows(int gi) { return false; }
	virtual bool OnKey(int ch) { return false; }
	virtual String Title() { return ""; }
	virtual String EmptyText(int g) { return ""; }
	virtual String ToggleCommand() { return ""; }	// key that closes this screen
	virtual String OtherCommand() { return ""; }	// key that switches to OtherMenu
	virtual Name OtherMenu() { return 'None'; }
	virtual bool StillValid() { return true; }
	virtual bool IndependentSelection() { return false; }
	virtual class<Inventory> PlayerBlockClass(int g, int index) { return null; }	// item of a player-grid block

	// Right-click on a player's block: a stack gives up one item into a block of its
	// own; a single block goes back onto its stack.
	virtual void RightClicked(int gi, int index)
	{
		if (gi < 0 || index < 0 || !grids[gi].Filled(index)) return;
		let cls = PlayerBlockClass(gi, index);
		let sp = SurvivorPlayer(players[consoleplayer].mo);
		if (!cls || !sp || !SurvivorPlayer.CanSplit(cls))
		{
			MenuSound("menu/invalid");
			return;
		}
		focus = gi;
		grids[gi].sel = index;
		grids[gi].hasSelection = true;
		if (grids[gi].count[index] > 1) EventHandler.SendNetworkEvent("surv_split:" .. cls.GetClassName());
		else if (sp.LooseCount(cls) > 0) EventHandler.SendNetworkEvent("surv_merge:" .. cls.GetClassName());
		else
		{
			MenuSound("menu/invalid");
			return;
		}
		MenuSound("menu/cursor");
	}

	// The player's inventory grid: as many cells as the Player Settings inventory size
	// (SurvInvUtil.Capacity), at most `cols` wide (centred where a full-width grid would
	// stand) and maxRows tall: more than fits scrolls, like any grid.
	SurvGrid AddPlayerGrid(double x, double y, int cols, int maxRows)
	{
		let g = AddGrid(x, y, cols, 1);
		g.fullX = x;
		g.fullCols = cols;
		g.maxRows = maxRows;
		playerGrid = g;
		FitPlayerGrid(players[consoleplayer].mo);
		return g;
	}

	// Sizes the player's grid to their inventory (SurvInvUtil.Capacity: a backpack put on or
	// taken off changes it while the screen is open); returns the block count.
	int FitPlayerGrid(Actor pmo)
	{
		int n = SurvInvUtil.Capacity(pmo);
		let g = playerGrid;
		if (!g) return n;
		int c = min(g.fullCols, n);
		g.x = g.fullX + (g.fullCols - c) * PITCH / 2.;
		g.cols = c;
		g.rows = clamp((n + c - 1) / c, 1, g.maxRows);
		g.capacity = n;
		g.topRow = clamp(g.topRow, 0, max(0, (n + c - 1) / c - g.rows));
		return n;
	}

	SurvGrid AddGrid(double x, double y, int cols, int rows)
	{
		let g = new("SurvGrid");
		g.x = x;
		g.y = y;
		g.cols = cols;
		g.rows = rows;
		grids.Push(g);
		return g;
	}

	override void Init(Menu parent)
	{
		Super.Init(parent);
		menuactive = Menu.OnNoPause;
		DontDim = true;
		UpdateTransform();
		detailX = VW / 2;
		detailW = DETAIL_W;
		Setup();
		Rebuild();
	}

	override void Ticker()
	{
		Super.Ticker();
		let pmo = players[consoleplayer].mo;
		if (!pmo || pmo.health <= 0 || !StillValid() || SurvIntro.Playing())
		{
			Close();
			return;
		}
		Rebuild();
		for (int i = 0; i < grids.Size(); i++) grids[i].ClampSelection();
		// Keyboard focus skips empty grids.
		if (grids.Size() && grids[focus].Size() == 0)
		{
			for (int i = 0; i < grids.Size(); i++)
			{
				if (grids[i].Size() > 0) { focus = i; break; }
			}
		}
	}

	// --- keyboard ----------------------------------------------------------------

	override bool MenuEvent(int mkey, bool fromcontroller)
	{
		if (grids.Size() == 0) return Super.MenuEvent(mkey, fromcontroller);
		let g = grids[focus];
		int oldSel = g.sel;
		int oldFocus = focus;
		switch (mkey)
		{
		case MKEY_Left:
			if (g.sel > 0) g.sel--;
			break;
		case MKEY_Right:
			if (g.sel + 1 < g.Size()) g.sel++;
			break;
		case MKEY_Up:
			if (g.sel >= g.cols) g.sel -= g.cols;
			else MoveFocus(-1, g.sel % g.cols);
			break;
		case MKEY_Down:
			if (g.sel + g.cols < g.Size()) g.sel += g.cols;
			else MoveFocus(1, g.sel % g.cols);
			break;
		case MKEY_Enter:
			if (g.Size() > 0)
			{
				if (IndependentSelection() && !g.hasSelection) MenuSound("menu/cursor");
				else Activate(focus, g.sel);
				g.hasSelection = true;
			}
			return true;
		default:
			return Super.MenuEvent(mkey, fromcontroller);
		}
		grids[focus].ClampSelection();
		if (grids[focus].Size() > 0) grids[focus].hasSelection = true;
		if (focus != oldFocus || grids[focus].sel != oldSel) MenuSound("menu/cursor");
		return true;
	}

	// Moves keyboard focus to the next/previous non-empty grid, keeping the column.
	void MoveFocus(int dir, int col)
	{
		for (int i = focus + dir; i >= 0 && i < grids.Size(); i += dir)
		{
			let g = grids[i];
			if (g.Size() == 0) continue;
			focus = i;
			if (dir > 0) g.sel = min(col, g.Size() - 1);
			else g.sel = min(((g.Size() - 1) / g.cols) * g.cols + col, g.Size() - 1);
			return;
		}
	}

	override bool OnUIEvent(UIEvent ev)
	{
		if (ev.Type == UIEvent.Type_KeyDown)
		{
			if (ClosesScreen(ev.KeyChar))
			{
				Close();
				MenuSound("menu/clear");
				return true;
			}
			if (KeyMatches(OtherCommand(), ev.KeyChar))
			{
				Close();
				Menu.SetMenu(OtherMenu());
				return true;
			}
			if (OnKey(String.CharLower(ev.KeyChar))) return true;
		}
		else if (ev.Type == UIEvent.Type_RButtonDown)
		{
			double x = ev.MouseX / scale - offX;
			double y = ev.MouseY / scale - offY;
			int g = GridAt(x, y);
			RightClicked(g, g >= 0 ? SlotAt(g, x, y) : -1);
			return true;
		}
		return Super.OnUIEvent(ev);
	}

	// Back to the game: this screen's own key, the inventory key (Tab) or Use (E), whatever
	// they're bound to, and Tab / E themselves. Esc closes through the menu system.
	bool ClosesScreen(int ch)
	{
		if (ch == 9 || String.CharLower(ch) == 0x65) return true;		// Tab, e
		return KeyMatches(ToggleCommand(), ch) || KeyMatches("surv_inventory", ch) || KeyMatches("+use", ch);
	}

	static bool KeyMatches(String command, int ch)
	{
		if (command.Length() == 0 || ch <= 0) return false;
		int k1, k2;
		[k1, k2] = Bindings.GetKeysForCommand(command);
		for (int i = 0; i < 2; i++)
		{
			int k = i == 0 ? k1 : k2;
			if (!k) continue;
			String keyName = KeyBindings.NameKeys(k, 0, false);
			keyName = keyName.Filter();
			if (keyName.Length() == 1 && String.CharLower(keyName.ByteAt(0)) == String.CharLower(ch)) return true;
			if (keyName ~== "Tab" && ch == 9) return true;	// UI key code for Tab
		}
		return false;
	}

	// --- mouse: click to select, click again to activate, drag between grids ------

	override bool MouseEvent(int type, int mx, int my)
	{
		mouseX = mx / scale - offX;
		mouseY = my / scale - offY;

		if (type == MOUSE_Click)
		{
			pressed = false;
			if (ClickExtras(mouseX, mouseY)) return true;
			int g = GridAt(mouseX, mouseY);
			int idx = g >= 0 ? SlotAt(g, mouseX, mouseY) : -1;
			if (idx < 0) return true;
			pressWasSelected = IndependentSelection()
				? (g == focus && grids[g].hasSelection && idx == grids[g].sel)
				: (g == focus && idx == grids[g].sel);
			if (!pressWasSelected) MenuSound("menu/cursor");
			focus = g;
			grids[g].sel = idx;
			grids[g].hasSelection = true;
			pressed = true;
			dragging = false;
			dragGrid = g;
			dragIndex = idx;
			pressX = mouseX;
			pressY = mouseY;
		}
		else if (type == MOUSE_Move)
		{
			if (pressed && !dragging && CanDrag() && grids[dragGrid].Filled(dragIndex)
				&& (grids.Size() > 1 || grids[dragGrid].internalDrop)
				&& (abs(mouseX - pressX) > 4 || abs(mouseY - pressY) > 4)) dragging = true;
		}
		else if (type == MOUSE_Release)
		{
			if (dragging)
			{
				int g = GridAt(mouseX, mouseY);
				if (!grids[dragGrid].Filled(dragIndex)) {}
				else if (g < 0) DroppedOutside(dragGrid, dragIndex);
				else if (g != dragGrid || grids[g].internalDrop)
				{
					int to = SlotAt(g, mouseX, mouseY);
					if (g != dragGrid || (to >= 0 && to != dragIndex)) Dropped(dragGrid, dragIndex, g, to);
				}
			}
			else if (pressed && (pressWasSelected || OneClick(dragGrid))) Activate(dragGrid, dragIndex);
			pressed = false;
			dragging = false;
		}
		return true;
	}

	// Grid whose panel contains the point, or -1.
	int GridAt(double x, double y)
	{
		for (int i = 0; i < grids.Size(); i++)
		{
			let g = grids[i];
			if (x >= g.x - 6 && x <= g.x + g.Width() + 6 && y >= g.y - 6 && y <= g.y + g.Height() + 6) return i;
		}
		return -1;
	}

	// Filled block under the point, or -1.
	int SlotAt(int gi, double x, double y)
	{
		let g = grids[gi];
		double cx = x - g.x;
		double cy = y - g.y;
		if (cx < 0 || cy < 0) return -1;
		int c = int(cx / PITCH);
		int r = int(cy / PITCH);
		if (c >= g.cols || r >= g.rows) return -1;
		if (cx - c * PITCH > SLOT || cy - r * PITCH > SLOT) return -1;	// in a gap
		int idx = (g.topRow + r) * g.cols + c;
		return idx < g.Size() ? idx : -1;
	}

	// --- drawing helpers (coordinates in the 480x300 layout) -----------------------

	void UpdateTransform()
	{
		double sw = screen.GetWidth();
		double sh = screen.GetHeight();
		scale = min(sw / VW, sh / VH);
		virtW = sw / scale;
		virtH = sh / scale;
		offX = (virtW - VW) / 2;
		offY = (virtH - VH) / 2;
	}

	void Rect(double x, double y, double w, double h, Color c, double alpha = 1.0)
	{
		screen.Dim(c, alpha, int((offX + x) * scale), int((offY + y) * scale), int(ceil(w * scale)), int(ceil(h * scale)));
	}

	void Frame(double x, double y, double w, double h, Color c, double t = 1)
	{
		Rect(x, y, w, t, c);
		Rect(x, y + h - t, w, t, c);
		Rect(x, y, t, h, c);
		Rect(x + w - t, y, t, h, c);
	}

	// align: 0 = left, 1 = center, 2 = right
	void Text(Font f, int color, double x, double y, String s, int align = 0)
	{
		if (align == 1) x -= f.StringWidth(s) / 2.;
		else if (align == 2) x -= f.StringWidth(s);
		screen.DrawText(f, color, offX + x, offY + y, s, DTA_VirtualWidthF, virtW, DTA_VirtualHeightF, virtH, DTA_KeepRatio, true);
	}

	// Text wrapped to lines no wider than maxW (DETAIL_W: the item details under the
	// grids); returns the y under the last line.
	double TextWrapped(Font f, int color, double x, double y, String s, int align = 1, double maxW = DETAIL_W)
	{
		let lines = f.BreakLines(s, int(maxW));
		int n = lines.Count();
		for (int i = 0; i < n; i++) Text(f, color, x, y + i * DETAIL_LINE, lines.StringAt(i), align);
		return y + max(n, 1) * DETAIL_LINE;
	}

	// The details under the grids: name (gold), description (white) and an extra line
	// (green: an action, a recipe), the last two wrapped at detailW.
	void DetailLines(double y, String head, String desc, String extra = "")
	{
		DetailLinesAt(detailX, detailW, y, head, desc, extra);
	}

	void DetailLinesAt(double x, double width, double y, String head, String desc, String extra = "")
	{
		y = TextWrapped(SmallFont, Font.CR_GOLD, x, y, head, 1, width);
		if (desc.Length()) y = TextWrapped(SmallFont, Font.CR_WHITE, x, y, desc, 1, width);
		if (extra.Length()) TextWrapped(SmallFont, Font.CR_GREEN, x, y, extra, 1, width);
	}

	// A breakable tool's durability: a thin bar, green -> yellow -> red as it wears.
	void WearBar(double x, double y, double w, double frac)
	{
		Rect(x, y, w, 3, Color(10, 9, 8));
		Rect(x + 0.5, y + 0.5, (w - 1) * frac, 2, SurvWear.BarColor(frac));
	}

	void Icon(TextureID tex, double x, double y, double box, double alpha = 1.0)
	{
		if (!tex.IsValid()) return;
		Vector2 size = TexMan.GetScaledSize(tex);
		if (size.x <= 0 || size.y <= 0) return;
		double s = min(min(box / size.x, box / size.y), 3.0);
		double w = size.x * s;
		double h = size.y * s;
		screen.DrawTexture(tex, false, offX + x + (box - w) / 2, offY + y + (box - h) / 2,
			DTA_VirtualWidthF, virtW, DTA_VirtualHeightF, virtH, DTA_KeepRatio, true,
			DTA_DestWidthF, w, DTA_DestHeightF, h, DTA_LeftOffsetF, 0., DTA_TopOffsetF, 0., DTA_Alpha, alpha);
	}

	void DrawGrid(int gi)
	{
		let g = grids[gi];
		double gw = g.Width();
		double gh = g.Height();
		if (g.label.Length()) Text(SmallFont, Font.CR_GRAY, g.x - 4, g.y - 17, g.label);
		Rect(g.x - 6, g.y - 6, gw + 12, gh + 12, Color(46, 42, 36), 0.9);
		Frame(g.x - 6, g.y - 6, gw + 12, gh + 12, Color(90, 84, 70));

		for (int r = 0; r < g.rows; r++)
		{
			for (int c = 0; c < g.cols; c++)
			{
				int idx = (g.topRow + r) * g.cols + c;
				if (g.capacity > 0 && idx >= g.capacity && idx >= g.Size()) continue;	// past the inventory's size
				double x = g.x + c * PITCH;
				double y = g.y + r * PITCH;
				bool selected = IndependentSelection()
					? g.hasSelection && idx == g.sel
					: gi == focus && idx == g.sel;
				bool filled = g.Filled(idx);
				Rect(x, y, SLOT, SLOT, filled ? Color(78, 72, 62) : Color(30, 28, 24));
				Frame(x, y, SLOT, SLOT, Color(14, 12, 10));
				if (g.numbered) Text(SmallFont, Font.CR_DARKGRAY, x + 2, y + 1, String.Format("%d", c + 1));
				if (!filled)
				{
					// a machine's ghosted part: the icon of what goes here, faint
					if (g.fixedSlots && idx < g.Size() && g.icon[idx].IsValid()) Icon(g.icon[idx], x + 4, y + 4, SLOT - 8, 0.3);
					if (g.fixedSlots && selected) Frame(x - 2, y - 2, SLOT + 4, SLOT + 4, Color(255, 200, 60), 2);
					continue;
				}
				bool beingDragged = dragging && gi == dragGrid && idx == dragIndex;
				Icon(g.icon[idx], x + 4, y + 4, SLOT - 8, (beingDragged || g.dimmed[idx]) ? 0.3 : 1.0);
				if (g.count[idx] > 1) Text(SmallFont, Font.CR_WHITE, x + SLOT - 2, y + SLOT - 9, String.Format("%d", g.count[idx]), 2);
				if (g.wear[idx] >= 0) WearBar(x + 3, y + SLOT - 5, SLOT - 6, g.wear[idx]);
				if (g.disabled[idx]) Rect(x, y, SLOT, SLOT, Color(220, 20, 20), 0.45);
				if (selected) Frame(x - 2, y - 2, SLOT + 4, SLOT + 4, Color(255, 200, 60), 2);
			}
		}
		int arrowColor = YellowScrollArrows(gi) ? Font.CR_YELLOW : Font.CR_GRAY;
		if (g.topRow > 0) Text(SmallFont, arrowColor, g.x + gw + 10, g.y, "^");
		if ((g.topRow + g.rows) * g.cols < g.Size()) Text(SmallFont, arrowColor, g.x + gw + 10, g.y + gh - 8, "v");
		if (g.Size() == 0) Text(SmallFont, Font.CR_DARKGRAY, g.x + gw / 2, g.y + gh / 2 - 4, EmptyText(gi), 1);
	}

	override void Drawer()
	{
		UpdateTransform();
		screen.Dim(0, 0.7, 0, 0, screen.GetWidth(), screen.GetHeight());
		if (!DrawNotices()) Text(BigFont, Font.CR_GOLD, VW / 2, 6, Title(), 1);

		for (int i = 0; i < grids.Size(); i++) DrawGrid(i);
		DrawExtras();

		if (grids.Size())
		{
			let last = grids[grids.Size() - 1];
			let g = grids[focus];
			if (g.Filled(g.sel)) DrawDetails(focus, g.sel, last.y + last.Height() + 12);
		}

		// The block being dragged follows the mouse.
		if (dragging && dragIndex < grids[dragGrid].Size())
		{
			let g = grids[dragGrid];
			Rect(mouseX - SLOT / 2, mouseY - SLOT / 2, SLOT, SLOT, Color(78, 72, 62), 0.8);
			Icon(g.icon[dragIndex], mouseX - SLOT / 2 + 4, mouseY - SLOT / 2 + 4, SLOT - 8);
			if (g.count[dragIndex] > 1) Text(SmallFont, Font.CR_WHITE, mouseX + SLOT / 2 - 2, mouseY + SLOT / 2 - 9, String.Format("%d", g.count[dragIndex]), 2);
		}
	}

	// The game's messages (SurvStatusBar) in place of the screen's title while any is showing:
	// the HUD's own are covered by this screen. False = none now.
	const NOTICE_SCALE = 0.6;		// of the big font
	const NOTICE_LINES = 2;			// as many as fit above the grids
	bool DrawNotices()
	{
		let sb = SurvStatusBar(StatusBar);
		if (!sb) return false;
		Array<String> lines;
		Array<double> alphas;
		int first = sb.NoticeLines(int((VW - 20) / NOTICE_SCALE), lines, alphas);
		int show = lines.Size() <= NOTICE_LINES ? lines.Size() : first;	// no room for all: the newest message only
		double lineH = BigFont.GetHeight() * NOTICE_SCALE + 1;
		for (int i = 0; i < show; i++)
		{
			double w = BigFont.StringWidth(lines[i]) * NOTICE_SCALE;
			screen.DrawText(BigFont, Font.CR_GOLD, (offX + VW / 2 - w / 2) / NOTICE_SCALE, (offY + 4 + i * lineH) / NOTICE_SCALE, lines[i],
				DTA_VirtualWidthF, virtW / NOTICE_SCALE, DTA_VirtualHeightF, virtH / NOTICE_SCALE, DTA_KeepRatio, true, DTA_Alpha, alphas[i]);
		}
		return lines.Size() > 0;
	}

	// Name, amount and description of an item block.
	void DrawItemDetails(class<Inventory> cls, int amount, double y, String actionText)
	{
		DrawItemDetailsAt(detailX, detailW, y, cls, amount, actionText);
	}

	void DrawItemDetailsAt(double x, double width, double y, class<Inventory> cls, int amount, String actionText)
	{
		let def = GetDefaultByType(cls);
		// a weapon is one per block: no count (several of a kind are blocks of their own)
		String head = (def is "Weapon" || def is "SurvAttachment") ? def.GetTag() : String.Format("%s  x%d", def.GetTag(), amount);
		DetailLinesAt(x, width, y, head, SurvInvUtil.Describe(def), actionText);
	}
}

// ---------------------------------------------------------------------------
// Inventory (Tab): everything you carry, in SurvInvUtil.Capacity() blocks.
// ---------------------------------------------------------------------------

class SurvInventoryMenu : SurvGridMenu
{
	Array<class<Inventory> > itemClass;

	override String Title() { return "INVENTORY"; }
	override String EmptyText(int g) { return "Empty. Search lockers and crates."; }
	override String ToggleCommand() { return "surv_inventory"; }
	override String OtherCommand() { return "surv_crafting"; }
	override Name OtherMenu() { return 'SurvCraftMenu'; }
	override class<Inventory> PlayerBlockClass(int gi, int index) { return gi == 0 ? itemClass[grids[0].ref[index]] : null; }

	const HOTBAR_X = 80;		// centers the 9 hotbar slots
	const HOTBAR_Y = 176;
	const ATTACH_X = 418;		// the attachment slot, right of the hotbar (grid 2)


	override void Setup()
	{
		AddPlayerGrid(GRID_X, 48, 8, 3);
		let hb = AddGrid(HOTBAR_X, HOTBAR_Y, SurvivorPlayer.HOTBAR_SLOTS, 1);
		hb.fixedSlots = true;
		hb.numbered = true;
		hb.internalDrop = true;
		hb.label = "Hotbar  (keys 1-9)";
		let ag = AddGrid(ATTACH_X, HOTBAR_Y, 1, 1);
		ag.fixedSlots = true;
		ag.label = "Attachment";
	}

	// --- attachment slot (attachments.zs) -----------------------------------------

	class<SurvAttachment> AttachmentAt(int invIndex)
	{
		let g = grids[0];
		if (!g.Filled(invIndex)) return null;
		return (class<SurvAttachment>)(itemClass[g.ref[invIndex]]);
	}

	void Attach(int invIndex)
	{
		let cls = AttachmentAt(invIndex);
		if (!cls)
		{
			MenuSound("menu/invalid");
			return;
		}
		EventHandler.SendNetworkEvent("surv_attach:" .. cls.GetClassName());
		MenuSound("menu/choose");
	}

	void Detach()
	{
		if (!grids[2].Filled(0)) return;
		EventHandler.SendNetworkEvent("surv_detach");
		MenuSound("menu/clear");
	}

	// --- hotbar -----------------------------------------------------------------

	void HotbarAssign(int slot, int invIndex)
	{
		let g = grids[0];
		if (!g.Filled(invIndex)) return;
		let cls = itemClass[g.ref[invIndex]];
		if (!SurvInvUtil.CanHotbar(GetDefaultByType(cls)))
		{
			MenuSound("menu/invalid");
			return;
		}
		int unit = g.ToolUnit(players[consoleplayer].mo, cls, invIndex);
		EventHandler.SendNetworkEvent("surv_hotbar_set:" .. cls.GetClassName(), slot, unit < 0 ? -1 : unit - SurvInvUtil.HotbarSlotsFor(players[consoleplayer].mo, cls));
		MenuSound("menu/choose");
	}

	// inventory -> hotbar slot: move a block there; hotbar -> hotbar: swap;
	// hotbar -> inventory (or anywhere else): move it back into the inventory
	override void Dropped(int fromGrid, int index, int toGrid, int toIndex)
	{
		if (toGrid == 2 && fromGrid == 0) Attach(index);
		else if (toGrid == 2 && fromGrid != 2) MenuSound("menu/invalid");
		else if (fromGrid == 2 && toGrid != 2) Detach();
		else if (fromGrid == 0 && toGrid == 1 && toIndex >= 0) HotbarAssign(toIndex, index);
		else if (fromGrid == 1 && toGrid == 1 && toIndex >= 0)
		{
			EventHandler.SendNetworkEvent("surv_hotbar_swap", index, toIndex);
			MenuSound("menu/choose");
		}
		else if (fromGrid == 1) DroppedOutside(fromGrid, index);
	}

	// an inventory block dragged off both grids is dropped on the ground (the whole
	// block); a hotbar slot dragged off goes back into the inventory
	override void DroppedOutside(int fromGrid, int index)
	{
		if (fromGrid == 0)
		{
			let g = grids[0];
			if (!g.Filled(index)) return;
			let dcls = itemClass[g.ref[index]];
			EventHandler.SendNetworkEvent("surv_drop:" .. dcls.GetClassName(), max(1, g.count[index]), g.ToolUnit(players[consoleplayer].mo, dcls, index));
			MenuSound("menu/choose");
			return;
		}
		if (fromGrid == 2) Detach();
		if (fromGrid != 1) return;
		EventHandler.SendNetworkEvent("surv_hotbar_clear", index);
		MenuSound("menu/clear");
	}

	// 1-9 with an inventory block selected puts it on that hotbar slot.
	override bool OnKey(int ch)
	{
		if (ch < 0x31 || ch > 0x39) return false;
		if (focus == 0) HotbarAssign(ch - 0x31, grids[0].sel);
		return true;
	}

	override void Rebuild()
	{
		let g = grids[0];
		g.Clear();
		itemClass.Clear();
		let pmo = players[consoleplayer].mo;
		Array<Inventory> items;
		SurvInvUtil.Collect(pmo, items);
		for (int i = 0; i < items.Size(); i++)
		{
			itemClass.Push((class<Inventory>)(items[i].GetClass()));
			g.AddPlayerStacks(pmo, itemClass[i], SurvInvUtil.GridAmount(pmo, items[i]), i);
		}
		g.label = String.Format("Carrying: %d / %d blocks", SurvInvUtil.BlocksUsed(pmo), FitPlayerGrid(pmo));

		let hb = grids[1];
		hb.Clear();
		let sp = SurvivorPlayer(pmo);
		for (int i = 0; i < SurvivorPlayer.HOTBAR_SLOTS; i++)
		{
			let cls = sp ? sp.HotbarClass(i) : null;
			TextureID none;
			if (!cls) { hb.Add(none, 0, -1); continue; }
			int n = SurvInvUtil.HotbarAmount(pmo, i);
			hb.Add(SurvInvUtil.IconFor(cls), GetDefaultByType(cls) is "Weapon" ? 0 : n, i, false, n == 0);
			hb.SetLastWear(SurvWear.UnitFraction(pmo.FindInventory(cls), sp.SlotUnit(i)));
		}

		let ag = grids[2];
		ag.Clear();
		let acls = sp ? sp.AttachedClass() : null;
		TextureID noIcon;
		if (acls && sp.Attachment()) ag.Add(SurvInvUtil.IconFor(acls), 0, 0);
		else ag.Add(noIcon, 0, -1);
	}

	override void Activate(int gi, int index)
	{
		let g = grids[gi];
		if (!g.Filled(index)) return;
		if (gi == 1)
		{
			EventHandler.SendNetworkEvent("surv_slot", index + 1);
			MenuSound("menu/choose");
			return;
		}
		if (gi == 2)
		{
			Detach();
			return;
		}
		if (AttachmentAt(index))
		{
			Attach(index);
			return;
		}
		let def = GetDefaultByType(itemClass[g.ref[index]]);
		if (!SurvInvUtil.IsUsable(def) && !(def is "Weapon"))
		{
			MenuSound("menu/invalid");
			return;
		}
		EventHandler.SendNetworkEvent("surv_use:" .. def.GetClassName(), g.ToolUnit(players[consoleplayer].mo, itemClass[g.ref[index]], index));
		MenuSound("menu/choose");
	}

	override void DrawDetails(int gi, int index, double y)
	{
		let g = grids[gi];
		if (gi == 1)
		{
			let sp = SurvivorPlayer(players[consoleplayer].mo);
			let cls = sp ? sp.HotbarClass(index) : null;
			if (cls) DrawItemDetails(cls, SurvInvUtil.HotbarAmount(sp, index), y, "");
			return;
		}
		if (gi == 2)
		{
			let sp = SurvivorPlayer(players[consoleplayer].mo);
			let acls = sp ? sp.AttachedClass() : null;
			if (acls) DrawItemDetails(acls, 1, y, "");
			return;
		}
		let cls = itemClass[g.ref[index]];
		DrawItemDetails(cls, players[consoleplayer].mo.CountInv(cls), y, "");
	}
}

// ---------------------------------------------------------------------------
// Loot screen: opens when you search a container. Top grid = container,
// bottom grid = your inventory. Drag blocks between them, Enter / click twice
// moves a block, "Take all" (or R) takes everything that fits.
// ---------------------------------------------------------------------------

class SurvLootMenu : SurvGridMenu
{
	const CONTAINER_Y = 40;
	const PLAYER_Y = 134;
	const BTN_W = 96;
	const BTN_H = 13;

	Array<class<Inventory> > playerClass;

	SurvContainer Container()
	{
		let p = SurvivorPlayer(players[consoleplayer].mo);
		return p ? p.ReachableContainer() : null;
	}

	override bool StillValid() { return Container() != null; }
	override class<Inventory> PlayerBlockClass(int gi, int index) { return gi == 1 ? playerClass[grids[1].ref[index]] : null; }
	override String ToggleCommand() { return "+use"; }	// pressing Use again closes it
	override String Title() { return "SEARCH"; }

	override String EmptyText(int g)
	{
		return g == 0 ? "Nothing left. You can store items here." : "Your inventory is empty.";
	}


	override void Setup()
	{
		AddGrid(GRID_X, CONTAINER_Y, 8, SurvContainer.BLOCKS / 8);
		AddPlayerGrid(GRID_X, PLAYER_Y, 8, 3);
	}

	override void Rebuild()
	{
		let c = Container();
		let pmo = players[consoleplayer].mo;
		let cg = grids[0];
		let pg = grids[1];
		cg.Clear();
		pg.Clear();
		playerClass.Clear();
		if (c)
		{
			for (int i = 0; i < c.contentClass.Size(); i++) cg.AddStoredStacks(c, c.contentClass[i], c.contentAmount[i], i);
			cg.label = String.Format("%s  (%d / %d)", c.GetTag(), c.BlocksUsed(), SurvContainer.BLOCKS);
		}
		Array<Inventory> items;
		SurvInvUtil.Collect(pmo, items);
		for (int i = 0; i < items.Size(); i++)
		{
			playerClass.Push((class<Inventory>)(items[i].GetClass()));
			pg.AddPlayerStacks(pmo, playerClass[i], SurvInvUtil.GridAmount(pmo, items[i]), i);
		}
		pg.label = String.Format("Your inventory  (%d / %d)", SurvInvUtil.BlocksUsed(pmo), FitPlayerGrid(pmo));
	}

	// Container block -> player, player block -> container. Moves the block's amount.
	void MoveBlock(int gi, int index)
	{
		let g = grids[gi];
		if (index < 0 || index >= g.Size()) return;
		if (gi == 0) EventHandler.SendNetworkEvent("surv_take", g.ref[index], g.count[index]);
		else EventHandler.SendNetworkEvent("surv_store:" .. GetDefaultByType(playerClass[g.ref[index]]).GetClassName(), g.count[index],
			g.ToolUnit(players[consoleplayer].mo, playerClass[g.ref[index]], index));
		MenuSound("menu/choose");
	}

	override void Activate(int gi, int index) { MoveBlock(gi, index); }
	override void Dropped(int fromGrid, int index, int toGrid, int toIndex) { MoveBlock(fromGrid, index); }

	void TakeAll()
	{
		if (grids[0].Size() == 0)
		{
			MenuSound("menu/invalid");
			return;
		}
		EventHandler.SendNetworkEvent("surv_takeall");
		MenuSound("menu/choose");
	}

	override bool OnKey(int ch)
	{
		if (ch == 0x72)	// 'r'
		{
			TakeAll();
			return true;
		}
		return false;
	}

	// "Take all" button, top right of the container grid.
	double BtnX() { return grids[0].x + grids[0].Width() + 6 - BTN_W; }
	double BtnY() { return grids[0].y - 6 - BTN_H - 2; }

	override bool ClickExtras(double x, double y)
	{
		if (x >= BtnX() && x <= BtnX() + BTN_W && y >= BtnY() && y <= BtnY() + BTN_H)
		{
			TakeAll();
			return true;
		}
		return false;
	}

	override void DrawExtras()
	{
		bool active = grids[0].Size() > 0;
		double bx = BtnX();
		double by = BtnY();
		Rect(bx, by, BTN_W, BTN_H, active ? Color(60, 110, 50) : Color(50, 50, 50), 0.95);
		Frame(bx, by, BTN_W, BTN_H, active ? Color(140, 200, 110) : Color(90, 90, 90));
		Text(SmallFont, active ? Font.CR_WHITE : Font.CR_DARKGRAY, bx + BTN_W / 2, by + 3, "TAKE ALL", 1);
	}

	override void DrawDetails(int gi, int index, double y)
	{
		let g = grids[gi];
		if (gi == 0)
		{
			let c = Container();
			if (!c || g.ref[index] >= c.contentClass.Size()) return;
			let cls = c.contentClass[g.ref[index]];
			int room = SurvInvUtil.PlayerRoomFor(players[consoleplayer].mo, cls);
			DrawItemDetails(cls, c.contentAmount[g.ref[index]], y,
				room > 0 ? "" : "\cgNo room in your inventory");
		}
		else
		{
			let cls = playerClass[g.ref[index]];
			DrawItemDetails(cls, players[consoleplayer].mo.CountInv(cls), y, "");
		}
	}
}

// ---------------------------------------------------------------------------
// Machine screen (machines.zs): the machine's slots on top, your inventory below.
// Drag (or Enter / click twice) a block to put one item in or take it out. Items
// the machine refuses are red. A machine that needs one specific part shows it
// ghosted in the empty slot; pointing at it (mouse or keyboard) names it and
// teaches its recipe.
// ---------------------------------------------------------------------------

class SurvMachineMenu : SurvGridMenu
{
	const MACHINE_Y = 44;
	const PLAYER_Y = 134;

	Array<class<Inventory> > playerClass;
	bool learnSent;

	// Closed (any way): what was learned here is announced now, like a pickup.
	override void OnDestroy()
	{
		EventHandler.SendNetworkEvent("surv_machine_closed");
		Super.OnDestroy();
	}

	SurvMachine Machine()
	{
		let p = SurvivorPlayer(players[consoleplayer].mo);
		return p ? p.ReachableMachine() : null;
	}

	override bool StillValid() { return Machine() != null; }
	override class<Inventory> PlayerBlockClass(int gi, int index) { return gi == 1 ? playerClass[grids[1].ref[index]] : null; }
	override String ToggleCommand() { return "+use"; }
	override String Title()
	{
		let m = Machine();
		return m ? m.GetTag().MakeUpper() : "";
	}
	override String EmptyText(int g) { return g == 1 ? "Your inventory is empty." : ""; }


	override void Setup()
	{
		let m = Machine();
		int n = m ? m.SlotCount() : 1;
		let mg = AddGrid(VW / 2 - (n * PITCH - GAP) / 2., MACHINE_Y, n, 1);
		mg.fixedSlots = true;
		AddPlayerGrid(GRID_X, PLAYER_Y, 8, 3);
		// a machine that needs specific parts opens on its first slot (the ghost and its recipe
		// show); others on the player's inventory
		focus = m && m.NeedsParts() ? 0 : 1;
	}

	override void Rebuild()
	{
		let m = Machine();
		let pmo = players[consoleplayer].mo;
		let mg = grids[0];
		let pg = grids[1];
		mg.Clear();
		pg.Clear();
		playerClass.Clear();
		if (!m) return;
		for (int i = 0; i < m.SlotCount(); i++)
		{
			let part = m.RequiredFor(i);
			if (part)		// this slot's own part: fitted, or its ghost
			{
				int at = m.contents.Find(part);
				bool fitted = at != m.contents.Size();
				mg.Add(SurvInvUtil.IconFor(part), fitted ? 1 : 0, fitted ? at : -1);
				continue;
			}
			TextureID none;
			if (i < m.contents.Size()) mg.Add(SurvInvUtil.IconFor(m.contents[i]), 1, i);
			else mg.Add(none, 0, -1);
		}
		Array<Inventory> items;
		SurvInvUtil.Collect(pmo, items);
		for (int i = 0; i < items.Size(); i++)
		{
			let cls = (class<Inventory>)(items[i].GetClass());
			playerClass.Push(cls);
			pg.AddPlayerStacks(pmo, cls, SurvInvUtil.GridAmount(pmo, items[i]), i);
		}
		// what the machine won't take is red
		for (int i = 0; i < pg.Size(); i++) pg.disabled[i] = m.Refuses(playerClass[pg.ref[i]]).Length() > 0;
		pg.label = String.Format("Your inventory  (%d / %d)", SurvInvUtil.BlocksUsed(pmo), FitPlayerGrid(pmo));
	}

	void MoveBlock(int gi, int index)
	{
		let g = grids[gi];
		if (!g.Filled(index)) return;
		if (gi == 0) EventHandler.SendNetworkEvent("surv_machine_take", g.ref[index]);
		else
		{
			if (g.disabled[index])
			{
				MenuSound("menu/invalid");
				let m = Machine();
				if (m) Console.Printf("\cg%s", m.Refuses(playerClass[g.ref[index]]));
				return;
			}
			EventHandler.SendNetworkEvent("surv_machine_put:" .. playerClass[g.ref[index]].GetClassName());
		}
		MenuSound("menu/choose");
	}

	override void Activate(int gi, int index) { MoveBlock(gi, index); }
	override void Dropped(int fromGrid, int index, int toGrid, int toIndex) { MoveBlock(fromGrid, index); }

	// The ghosted part under the mouse or the keyboard selection, or -1.
	int GhostSlot()
	{
		let mg = grids[0];
		int idx = -1;
		if (GridAt(mouseX, mouseY) == 0) idx = SlotAt(0, mouseX, mouseY);
		if (idx < 0 && focus == 0) idx = mg.sel;
		if (idx < 0 || idx >= mg.Size() || mg.Filled(idx) || !mg.icon[idx].IsValid()) return -1;
		return idx;
	}

	override void DrawExtras()
	{
		let m = Machine();
		if (!m) return;
		let mg = grids[0];
		TextWrapped(SmallFont, Font.CR_WHITE, VW / 2, mg.y + mg.Height() + 10, m.Status());

		let part = m.RequiredFor(GhostSlot());
		if (!part) return;
		if (!learnSent)
		{
			learnSent = true;
			EventHandler.SendNetworkEvent("surv_machine_learn");
		}
		let def = GetDefaultByType(part);
		double y = grids[1].y + grids[1].Height() + 12;
		let data = SurvData.Get();
		let pmo = SurvivorPlayer(players[consoleplayer].mo);
		String how = "";
		for (int i = 0; data && i < data.recipes.Size(); i++)
		{
			if (data.recipes[i].output == part) { how = data.recipes[i].Describe(); break; }
		}
		DetailLines(y, def.GetTag() .. "  (needed here)", SurvInvUtil.Describe(def), how.Length() ? "Recipe: " .. how : "");
	}

	override void DrawDetails(int gi, int index, double y)
	{
		let m = Machine();
		let g = grids[gi];
		if (!m || GhostSlot() >= 0) return;		// the ghost's text is showing there
		if (gi == 0)
		{
			if (g.ref[index] >= m.contents.Size()) return;
			let cls = m.contents[g.ref[index]];
			DrawItemDetails(cls, 1, y, m.bLocksIn ? "Fitted in" : "");
		}
		else
		{
			let cls = playerClass[g.ref[index]];
			String why = m.Refuses(cls);
			DrawItemDetails(cls, players[consoleplayer].mo.CountInv(cls), y,
				why.Length() ? "\cg" .. why : "");
		}
	}
}

// ---------------------------------------------------------------------------
// Crafting table screen (placement.zs SurvCraftingTableBase): the scrollable grid of known
// recipes on the left, your inventory on the right. One click on a recipe (or Enter) makes it
// once: its items come straight out of the inventory and the output goes into it. Recipes you
// can't make now are red. Those you carry everything for come first, then the rest, each by name.
// ---------------------------------------------------------------------------

class SurvTableMenu : SurvGridMenu
{
	const MARGIN_X = 24;
	const TOP_Y = 48;
	const RECIPE_COLS = 6;
	const RECIPE_ROWS = 5;
	const PLAYER_COLS = 5;
	const PLAYER_ROWS = 5;
	const RECIPE_DETAIL_W = 236;
	const RECIPE_DETAIL_SCALE = 0.9;
	const RECIPE_DETAIL_LINE = 10;

	// the grids
	const RECIPES = 0;
	const PLAYER = 1;

	Array<class<Inventory> > playerClass;
	Array<int> shownNew;	// NEW recipes that have been in view (SurvData.recipes indices)
	bool holdOrder;			// just crafted with the pointer on the grid: no re-sorting until it leaves (Rebuild)

	// Closed (any way): recipes worked out here are announced now, like a pickup, and the
	// NEW ones that were in view aren't new any more.
	override void OnDestroy()
	{
		for (int i = 0; i < shownNew.Size(); i++) EventHandler.SendNetworkEvent("surv_recipe_shown", shownNew[i]);
		EventHandler.SendNetworkEvent("surv_table_closed");
		Super.OnDestroy();
	}

	virtual bool Browses(SurvRecipe r) { return Makes(r); }
	override bool IndependentSelection() { return true; }
	override bool CanDrag() { return false; }
	override bool OneClick(int g) { return g == RECIPES; }
	override bool YellowScrollArrows(int gi) { return gi == RECIPES; }

	void RecipeText(int color, double x, double y, String text)
	{
		x -= SmallFont.StringWidth(text) * RECIPE_DETAIL_SCALE / 2.;
		screen.DrawText(SmallFont, color, offX + x, offY + y,
			text, DTA_VirtualWidthF, virtW, DTA_VirtualHeightF, virtH,
			DTA_KeepRatio, true, DTA_ScaleX, RECIPE_DETAIL_SCALE, DTA_ScaleY, RECIPE_DETAIL_SCALE);
	}

	double RecipeTextWrapped(int color, double x, double y, String text)
	{
		let lines = SmallFont.BreakLines(text, int(RECIPE_DETAIL_W / RECIPE_DETAIL_SCALE));
		int n = lines.Count();
		for (int i = 0; i < n; i++)
			RecipeText(color, x, y + i * RECIPE_DETAIL_LINE, lines.StringAt(i));
		return y + max(n, 1) * RECIPE_DETAIL_LINE;
	}

	bool Makes(SurvRecipe r)	// can it be made here?
	{
		let t = Table();
		return t ? t.CanMake(r) : !r.needsCook;
	}

	override void RightClicked(int gi, int index)
	{
		if (gi == PLAYER) Super.RightClicked(gi, index);
	}

	void ScrollRecipes(int dir, int page = 1)
	{
		let g = grids[RECIPES];
		int rows = (g.Size() + g.cols - 1) / g.cols;
		int top = clamp(g.topRow + dir * page, 0, max(0, rows - g.rows));
		if (top == g.topRow) return;
		g.topRow = top;
		int first = top * g.cols;
		int end = min(g.Size(), (top + g.rows) * g.cols);
		if (g.sel < first || g.sel >= end) g.sel = first;
		focus = RECIPES;
		MenuSound("menu/cursor");
	}

	override bool OnUIEvent(UIEvent ev)
	{
		if (ev.Type == UIEvent.Type_WheelUp || ev.Type == UIEvent.Type_WheelDown)
		{
			if (GridAt(mouseX, mouseY) == RECIPES)
				ScrollRecipes(ev.Type == UIEvent.Type_WheelUp ? -1 : 1);
			return true;
		}
		return Super.OnUIEvent(ev);
	}

	override bool MouseEvent(int type, int mx, int my)
	{
		double x = mx / scale - offX;
		double y = my / scale - offY;
		int over = GridAt(x, y) == RECIPES ? SlotAt(RECIPES, x, y) : -1;
		// let go off the recipe that was pressed: not a click on it
		if (type == MOUSE_Release && pressed && dragGrid == RECIPES && over != dragIndex) pressed = false;
		bool handled = Super.MouseEvent(type, mx, my);
		if (type == MOUSE_Move && over >= 0)	// pointing at a recipe shows it
		{
			focus = RECIPES;
			grids[RECIPES].sel = over;
			grids[RECIPES].hasSelection = true;
		}
		return handled;
	}

	virtual SurvCraftingTableBase Table()
	{
		let p = SurvivorPlayer(players[consoleplayer].mo);
		return p ? p.ReachableTable() : null;
	}

	override bool StillValid() { return Table() != null; }
	override class<Inventory> PlayerBlockClass(int gi, int index) { return gi == PLAYER ? playerClass[grids[PLAYER].ref[index]] : null; }
	override String ToggleCommand() { return "+use"; }
	override String Title() { return "CRAFTING TABLE"; }
	override String EmptyText(int g)
	{
		return g == RECIPES ? "No known recipes." : "Your inventory is empty.";
	}

	override void Setup()
	{
		AddGrid(MARGIN_X, TOP_Y, RECIPE_COLS, RECIPE_ROWS).label = "Recipes";
		double w = PLAYER_COLS * PITCH - GAP;
		AddPlayerGrid(VW - MARGIN_X - w, TOP_Y, PLAYER_COLS, PLAYER_ROWS);
		detailX = VW - MARGIN_X - w / 2.;
		detailW = 200;
		focus = RECIPES;
	}

	override void Rebuild()
	{
		let pmo = SurvivorPlayer(players[consoleplayer].mo);
		let data = SurvData.Get();
		let rg = grids[RECIPES];
		let pg = grids[PLAYER];
		// Crafting can move recipes about; while the pointer stays on the grid they keep their places, so
		// clicking again never makes something else that slid under it.
		if (holdOrder && GridAt(mouseX, mouseY) != RECIPES) holdOrder = false;
		bool hold = holdOrder || pressed;
		int selected = rg.hasSelection && rg.Filled(rg.sel) ? rg.ref[rg.sel] : -1;
		Array<int> order;		// SurvData.recipes indices as shown
		if (hold) order.Copy(rg.ref);
		rg.Clear();
		pg.Clear();
		playerClass.Clear();
		if (!pmo || !data) return;

		Array<String> keys;		// what they are sorted by: ingredients carried or not, then the name
		for (int i = 0; i < data.recipes.Size(); i++)
		{
			let r = data.recipes[i];
			if (!Browses(r) || !pmo.KnowsRecipe(r)) continue;
			if (hold)
			{
				if (order.Find(i) == order.Size()) order.Push(i);
				continue;
			}
			String label = GetDefaultByType(r.output).GetTag();
			String key = (r.TimesFrom(pmo) > 0 ? "0" : "1") .. label.MakeLower();
			int at = keys.Size();
			while (at > 0 && key < keys[at - 1]) at--;
			keys.Insert(at, key);
			order.Insert(at, i);
		}
		for (int i = 0; i < order.Size(); i++)
		{
			let r = data.recipes[order[i]];
			rg.Add(SurvInvUtil.IconFor(r.output), r.outCount, order[i], !Makes(r) || r.TimesFrom(pmo) <= 0);
			if (order[i] == selected) rg.sel = i;	// the selection stays on its recipe
		}
		int totalRows = (rg.Size() + rg.cols - 1) / rg.cols;
		rg.topRow = clamp(rg.topRow, 0, max(0, totalRows - rg.rows));
		int visibleEnd = min(rg.Size(), (rg.topRow + rg.rows) * rg.cols);
		rg.label = rg.Size() > 0
			? String.Format("Recipes  (%d-%d / %d)", rg.topRow * rg.cols + 1, visibleEnd, rg.Size())
			: "Recipes";

		Array<Inventory> items;
		SurvInvUtil.Collect(pmo, items);
		for (int i = 0; i < items.Size(); i++)
		{
			let cls = (class<Inventory>)(items[i].GetClass());
			playerClass.Push(cls);
			pg.AddPlayerStacks(pmo, cls, SurvInvUtil.GridAmount(pmo, items[i]), i);
		}
		pg.label = String.Format("Your inventory  (%d / %d)", SurvInvUtil.BlocksUsed(pmo), FitPlayerGrid(pmo));
	}

	override void Activate(int gi, int index)
	{
		let g = grids[gi];
		if (gi != RECIPES || !g.Filled(index)) return;
		if (g.disabled[index])
		{
			MenuSound("menu/invalid");
			return;
		}
		holdOrder = true;
		EventHandler.SendNetworkEvent("surv_table_craft", g.ref[index]);
		MenuSound("menu/choose");
	}

	override bool ClickExtras(double x, double y)
	{
		let g = grids[RECIPES];
		int totalRows = (g.Size() + g.cols - 1) / g.cols;
		double arrowX = g.x + g.Width() + 10;
		if (x < arrowX - 4 || x > arrowX + 12) return false;
		double downY = g.y + g.Height() - 8;
		if (g.topRow > 0 && y >= g.y - 4 && y <= g.y + 12)
		{
			ScrollRecipes(-1, RECIPE_ROWS);
			return true;
		}
		if (g.topRow + g.rows < totalRows && y >= downY - 4 && y <= downY + 12)
		{
			ScrollRecipes(1, RECIPE_ROWS);
			return true;
		}
		return false;
	}

	// "Metal Scrap 5/2, Cloth 0/1": what you carry of what one craft needs, too little in red.
	// Lines break between ingredients, never inside one.
	String Ingredients(SurvivorPlayer p, SurvRecipe r)
	{
		String s = "";
		double lineW = 0;
		for (int i = 0; i < r.inItems.Size(); i++)
		{
			int have = p.CountInv(r.inItems[i]);
			String part = String.Format("%s %d/%d", GetDefaultByType(r.inItems[i]).GetTag(), have, r.inCounts[i]);
			double w = SmallFont.StringWidth(part .. ", ");
			if (i > 0)
			{
				bool wrap = lineW + w > RECIPE_DETAIL_W / RECIPE_DETAIL_SCALE;
				s = s .. "\c-," .. (wrap ? "\n" : " ");
				if (wrap) lineW = 0;
			}
			lineW += w;
			s = s .. (have < r.inCounts[i] ? "\cg" : "\c-") .. part;
		}
		return s;
	}

	override void DrawExtras()
	{
		let data = SurvData.Get();
		let pmo = SurvivorPlayer(players[consoleplayer].mo);
		if (!data || !pmo) return;
		let rg = grids[RECIPES];
		let pg = grids[PLAYER];
		int first = rg.topRow * rg.cols;
		int end = min(rg.Size(), first + rg.rows * rg.cols);
		for (int i = first; i < end; i++)
		{
			double x = rg.x + (i % rg.cols) * PITCH;
			double y = rg.y + (i / rg.cols - rg.topRow) * PITCH;
			if (!pmo.IsNewRecipe(data.recipes[rg.ref[i]])) continue;
			Text(SmallFont, Font.CR_GOLD, x + SLOT - 2, y + 2, "NEW", 2);
			if (shownNew.Find(rg.ref[i]) == shownNew.Size()) shownNew.Push(rg.ref[i]);
		}

		if (rg.hasSelection && rg.Filled(rg.sel))
		{
			let rec = data.recipes[rg.ref[rg.sel]];
			double x = rg.x + rg.Width() / 2.;
			double y = RecipeTextWrapped(Font.CR_GOLD, x, rg.y + rg.Height() + 10, rec.OutputName());
			String desc = SurvInvUtil.Describe(GetDefaultByType(rec.output), false);
			if (desc.Length()) y = RecipeTextWrapped(Font.CR_WHITE, x, y, desc);
			if (!Makes(rec)) y = RecipeTextWrapped(Font.CR_RED, x, y, "Needs a " .. rec.Station() .. ".");
			Array<String> lines;
			Ingredients(pmo, rec).Split(lines, "\n");	// already broken to fit
			for (int i = 0; i < lines.Size(); i++) RecipeText(Font.CR_GREEN, x, y + i * RECIPE_DETAIL_LINE, lines[i]);
		}

		if (pg.hasSelection && pg.Filled(pg.sel))
		{
			let cls = playerClass[pg.ref[pg.sel]];
			DrawItemDetails(cls, pmo.CountInv(cls), pg.y + pg.Height() + 10, "");
		}
	}
}

// ---------------------------------------------------------------------------
// Crafting by hand (C): the crafting table's screen, anywhere. It lists all known recipes,
// with table-only and cooking recipes marked unavailable.
// ---------------------------------------------------------------------------

class SurvCraftMenu : SurvTableMenu
{
	override void Init(Menu parent)
	{
		EventHandler.SendNetworkEvent("surv_hands_open");	// its store is there a tic later
		Super.Init(parent);
	}

	override SurvCraftingTableBase Table() { return SurvHandCraft(Super.Table()); }
	override bool StillValid() { return true; }
	override String ToggleCommand() { return "surv_crafting"; }
	override String Title() { return "CRAFTING"; }
	override bool Browses(SurvRecipe r) { return true; }

	override void Rebuild()
	{
		Super.Rebuild();
		let p = SurvivorPlayer(players[consoleplayer].mo);
		if (p && p.recipeNews) EventHandler.SendNetworkEvent("surv_recipes_seen");	// every known recipe is listed here
	}
}

// ---------------------------------------------------------------------------
// Objectives (Q): what the player has been told to do (objectives.zs), on two tabs: Open, and Completed, where
// an objective goes once it's done. Click a tab or press Left / Right. The mouse wheel or Up / Down scroll a list
// longer than the panel.
// ---------------------------------------------------------------------------

class SurvObjectivesMenu : SurvGridMenu
{
	const PANEL_X = 60;
	const PANEL_W = 360;
	const PANEL_Y = 56;
	const PANEL_H = 220;
	const TAB_W = 110;		// the tabs, on the panel's top edge
	const TAB_H = 17;
	const TAB_GAP = 4;
	const TAB_OPEN = 0;
	const TAB_DONE = 1;
	const TABS = 2;
	const PAD = 12;
	const BOX = 8;			// the tick box
	const INDENT = 18;		// the text's left edge from the box's

	int tab;
	int counts[TABS];		// objectives on each tab
	Array<Name> shown;		// this tab's, in the order given (completed: in the order done)
	int first;				// the topmost one drawn (scrolled)
	bool more;				// some didn't fit below

	override String Title() { return "OBJECTIVES"; }
	override String ToggleCommand() { return "surv_objectives"; }

	override void Rebuild()
	{
		shown.Clear();
		let o = SurvObjectives.Get();
		if (o && o.news) EventHandler.SendNetworkEvent("surv_objectives_seen");
		counts[TAB_OPEN] = counts[TAB_DONE] = 0;
		for (int i = 0; o && i < o.given.Size(); i++)
		{
			if (!SurvObjectives.IsDone(o.given[i])) List(TAB_OPEN, o.given[i]);
		}
		for (int i = 0; o && i < o.done.Size(); i++) List(TAB_DONE, o.done[i]);
		first = clamp(first, 0, max(0, shown.Size() - 1));
	}

	void List(int which, Name key)
	{
		if (!SurvObjectives.Find(key)) return;		// gone from objectives.txt since the save
		counts[which]++;
		if (which == tab) shown.Push(key);
	}

	void ShowTab(int which)
	{
		if (which < 0 || which >= TABS || which == tab) return;
		tab = which;
		first = 0;
		MenuSound("menu/cursor");
		Rebuild();
	}

	static double TabX(int which) { return PANEL_X + which * (TAB_W + TAB_GAP); }

	override bool ClickExtras(double x, double y)
	{
		if (y < PANEL_Y - TAB_H || y > PANEL_Y) return false;
		for (int i = 0; i < TABS; i++)
		{
			if (x < TabX(i) || x > TabX(i) + TAB_W) continue;
			ShowTab(i);
			return true;
		}
		return false;
	}

	void Scroll(int dir)
	{
		if (dir > 0 ? !more : first == 0) return;
		first += dir;
		MenuSound("menu/cursor");
	}

	override bool MenuEvent(int mkey, bool fromcontroller)
	{
		if (mkey == MKEY_Up || mkey == MKEY_Down)
		{
			Scroll(mkey == MKEY_Up ? -1 : 1);
			return true;
		}
		if (mkey == MKEY_Left || mkey == MKEY_Right)
		{
			ShowTab(mkey == MKEY_Left ? tab - 1 : tab + 1);
			return true;
		}
		return Super.MenuEvent(mkey, fromcontroller);
	}

	override bool OnUIEvent(UIEvent ev)
	{
		if (ev.Type == UIEvent.Type_WheelUp || ev.Type == UIEvent.Type_WheelDown)
		{
			Scroll(ev.Type == UIEvent.Type_WheelUp ? -1 : 1);
			return true;
		}
		return Super.OnUIEvent(ev);
	}

	override void DrawExtras()
	{
		Rect(PANEL_X, PANEL_Y, PANEL_W, PANEL_H, Color(46, 42, 36), 0.9);
		Frame(PANEL_X, PANEL_Y, PANEL_W, PANEL_H, Color(90, 84, 70));
		for (int i = 0; i < TABS; i++)
		{
			bool active = i == tab;
			bool hover = mouseY >= PANEL_Y - TAB_H && mouseY <= PANEL_Y && mouseX >= TabX(i) && mouseX <= TabX(i) + TAB_W;
			Rect(TabX(i), PANEL_Y - TAB_H, TAB_W, TAB_H, active ? Color(78, 72, 62) : Color(30, 28, 24), 0.9);
			Frame(TabX(i), PANEL_Y - TAB_H, TAB_W, TAB_H + 1, Color(90, 84, 70));
			if (active) Rect(TabX(i), PANEL_Y - TAB_H, TAB_W, 2, Color(255, 200, 60));
			Text(SmallFont, active ? Font.CR_GOLD : hover ? Font.CR_WHITE : Font.CR_GRAY, TabX(i) + TAB_W / 2., PANEL_Y - TAB_H + 5,
				String.Format("%s (%d)", i == TAB_OPEN ? "Open" : "Completed", counts[i]), 1);
		}
		more = false;
		if (!shown.Size())
		{
			Text(SmallFont, Font.CR_DARKGRAY, VW / 2, PANEL_Y + PANEL_H / 2 - 4, tab == TAB_DONE ? "Nothing completed yet."
				: counts[TAB_DONE] ? "Nothing left to do for now." : "Nothing yet. Find somebody who knows what happened here.", 1);
			return;
		}
		double x = PANEL_X + PAD;
		double w = PANEL_W - 2 * PAD - INDENT;
		double y = PANEL_Y + PAD;
		for (int i = first; i < shown.Size(); i++)
		{
			let def = SurvObjectives.Find(shown[i]);
			if (!def) continue;
			bool done = SurvObjectives.IsDone(shown[i]);
			String title = SurvObjectives.Filled(def.key, def.title), text = SurvObjectives.Filled(def.key, def.text);
			int lines = SmallFont.BreakLines(title, int(w)).Count();
			if (text.Length()) lines += SmallFont.BreakLines(text, int(w)).Count();
			if (i > first && y + lines * DETAIL_LINE > PANEL_Y + PANEL_H - PAD)
			{
				more = true;
				break;
			}
			Rect(x, y, BOX, BOX, Color(30, 28, 24));
			Frame(x, y, BOX, BOX, Color(140, 130, 108));
			if (done) Rect(x + 2, y + 2, BOX - 4, BOX - 4, Color(80, 200, 80));
			y = TextWrapped(SmallFont, done ? Font.CR_GREEN : Font.CR_GOLD, x + INDENT, y, title, 0, w);
			if (text.Length()) y = TextWrapped(SmallFont, done ? Font.CR_GRAY : Font.CR_WHITE, x + INDENT, y, text, 0, w);
			y += DETAIL_LINE;
		}
		if (first > 0) Text(SmallFont, Font.CR_YELLOW, PANEL_X + PANEL_W + 8, PANEL_Y, "^");
		if (more) Text(SmallFont, Font.CR_YELLOW, PANEL_X + PANEL_W + 8, PANEL_Y + PANEL_H - 8, "v");
	}
}

// ---------------------------------------------------------------------------
// Cooking table (SurvCookingTable): the crafting table's screen for the "cook" recipes.
// ---------------------------------------------------------------------------

class SurvCookingMenu : SurvTableMenu
{
	override SurvCraftingTableBase Table() { return SurvCookingTable(Super.Table()); }
	override String Title() { return "COOKING TABLE"; }
	override bool Browses(SurvRecipe r) { return r.needsCook; }
}

// ---------------------------------------------------------------------------
// Elevator floor buttons (lobby.zs SurvElevatorButtons): B1, B2 and 1-10 in two columns,
// the top floors at the top. The current floor is lit amber; floors that don't answer
// are red, and all of them (the current one too) while the emergency brake is on. One click (or Enter) presses a button.
// ---------------------------------------------------------------------------

class SurvElevatorMenu : SurvGridMenu
{
	const TOP_Y = 44;

	SurvElevatorButtons Buttons()
	{
		let p = SurvivorPlayer(players[consoleplayer].mo);
		return p ? p.ReachableButtons() : null;
	}

	override bool StillValid() { return Buttons() != null; }

	// Does this floor's button answer now (false for all while the emergency brake is on)?
	bool Works(int floor)
	{
		let b = Buttons();
		return b && b.Works(floor);
	}

	bool Braked()
	{
		let b = Buttons();
		return b && b.braked;
	}
	override String ToggleCommand() { return "+use"; }
	override String Title() { return "ELEVATOR"; }

	override void Setup()
	{
		let g = AddGrid(VW / 2 - (2 * PITCH - GAP) / 2., TOP_Y, 2, 6);
		g.fixedSlots = true;
		g.label = "Floor";
		Rebuild();
		g.sel = g.ref.Find(SurvElevatorButtons.CurrentFloor());
	}

	override void Rebuild()
	{
		let g = grids[0];
		g.Clear();
		TextureID none;
		// rows top to bottom: 9 10 / 7 8 / 5 6 / 3 4 / 1 2 / B1 B2
		for (int row = 0; row < 5; row++)
		{
			for (int c = 0; c < 2; c++)
			{
				int floor = 9 - row * 2 + c;
				g.Add(none, 0, floor, Braked() || (!Works(floor) && floor != SurvElevatorButtons.CurrentFloor()));
			}
		}
		g.Add(none, 0, 0, Braked() || (!Works(0) && SurvElevatorButtons.CurrentFloor() != 0));
		g.Add(none, 0, SurvElevatorButtons.LEVEL_B2, true);	// always red
	}

	// one click presses (no select-then-click, no dragging)
	override bool MouseEvent(int type, int mx, int my)
	{
		mouseX = mx / scale - offX;
		mouseY = my / scale - offY;
		if (type == MOUSE_Click && GridAt(mouseX, mouseY) == 0)
		{
			int idx = SlotAt(0, mouseX, mouseY);
			if (grids[0].Filled(idx))
			{
				grids[0].sel = idx;
				Activate(0, idx);
			}
		}
		return true;
	}

	override void Activate(int gi, int index)
	{
		let g = grids[gi];
		if (!g.Filled(index)) return;
		int floor = g.ref[index];
		EventHandler.SendNetworkEvent("surv_elevator", floor);
		if (floor != SurvElevatorButtons.CurrentFloor() && Works(floor))
		{
			MenuSound("menu/choose");
			Close();
		}
		else MenuSound("menu/invalid");
	}

	override void DrawExtras()
	{
		let g = grids[0];
		for (int i = 0; i < g.Size(); i++)
		{
			if (!g.Filled(i)) continue;
			int floor = g.ref[i];
			double x = g.x + (i % g.cols) * PITCH;
			double y = g.y + (i / g.cols) * PITCH;
			bool current = floor == SurvElevatorButtons.CurrentFloor() && !Braked();
			if (current) Rect(x + 2, y + 2, SLOT - 4, SLOT - 4, Color(255, 176, 40), 0.55);
			int col = current ? Font.CR_GOLD : g.disabled[i] ? Font.CR_RED : Font.CR_WHITE;
			Text(BigFont, col, x + SLOT / 2., y + SLOT / 2. - BigFont.GetHeight() / 2., SurvElevatorButtons.FloorName(floor), 1);
		}
	}

	override void DrawDetails(int gi, int index, double y)
	{
		int floor = grids[gi].ref[index];
		String name = SurvElevatorButtons.FloorName(floor);
		Text(SmallFont, Font.CR_GOLD, VW / 2, y, floor == 0 || floor == SurvElevatorButtons.LEVEL_B2 ? "Basement level " .. name : "Floor " .. name, 1);
		String s = floor == SurvElevatorButtons.CurrentFloor() ? "\cdYou are here."
			: Braked() && floor != SurvElevatorButtons.LEVEL_B2 ? "\cgEMERGENCY BRAKE ENGAGED. The button won't stay lit."
			: !Works(floor) ? "\cgThe button is dead."
			: "\cdPress to go there.";
		TextWrapped(SmallFont, Font.CR_WHITE, VW / 2, y + DETAIL_LINE, s);
	}
}

// ---------------------------------------------------------------------------
// Talking to an NPC (actors/npc/npc.zs, dialogue.txt): what it says and the player's replies, in a
// panel at the top, clear of the NPC and the HUD's bars.
// Unlike the other screens it pauses the game: nobody gets hurt, hungry or thirsty mid-conversation. Up / Down + Enter, the mouse or keys 1-9.
// ---------------------------------------------------------------------------

class SurvTalkMenu : SurvGridMenu
{
	const PANEL_X = 60;
	const PANEL_W = 360;
	const PANEL_Y = 10;
	const PAD = 10;
	const REPLY_H = 13;

	SurvDialogue talk;
	SurvDialogueNode node;
	// The replies offered on this node (BuildReplies): never one the player has picked before, in this conversation
	// (askedNow: the game is paused, so the NPC's own list only catches up once it closes) or an earlier one
	// (SurvNPC.askedReplies). Replies that close the talk ('end', "End", or leading to the last words) always stay, last.
	// The node a conversation opens on also offers the replies not yet asked of every node shown before (SurvNPC.seenNodes),
	// so a choice left behind isn't lost; once all are asked, it is only its line and the way out. (Not on a `when done` node:
	// things have moved on, and it offers only its own.)
	Array<String> replyText;
	Array<Name> replyTarget;
	Array<String> askedNow;
	int sel;
	double repliesY;			// top of the reply list, as last drawn
	int nodeTics;				// how long this node has been up
	const LAST_WORDS = 140;		// a `dies` node closes by itself after this ...
	const LAST_WORDS_MIN = 20;	// ... and on Enter or a click after this

	SurvNPC Speaker()
	{
		let p = SurvivorPlayer(players[consoleplayer].mo);
		return p ? p.ReachableNPC() : null;
	}

	override void Init(Menu parent)
	{
		Super.Init(parent);
		// pauses (the base screen's OnNoPause doesn't); a group talk doesn't, so they can turn to whoever speaks (the scene holds
		// the player, the clock and the waves meanwhile: SurvGroupTalk)
		menuactive = Group() ? Menu.OnNoPause : Menu.On;
	}

	override bool StillValid() { return node != null && Speaker() != null; }

	// A group talk (dialogue.txt `by` lines, SurvGroupTalk): the conversation isn't the NPC's own.
	Name GroupKey()
	{
		let p = SurvivorPlayer(players[consoleplayer].mo);
		return p ? p.openDialogue : 'None';
	}

	bool Group() { return GroupKey() != 'None'; }

	// Closed (Escape, walking off) before the NPC's last words: it says them over its head and dies anyway.
	// Either way the player gets the objectives it gives.
	override void OnDestroy()
	{
		if (node) EventHandler.SendNetworkEvent("surv_npc_talked");
		if (Group()) EventHandler.SendNetworkEvent("surv_group_closed");
		if (node && !node.dies && talk && talk.LastWords()) EventHandler.SendNetworkEvent("surv_npc_left");
		Super.OnDestroy();
	}

	override void Setup()
	{
		let npc = Speaker();
		let data = SurvData.Get();
		if (!npc || !data) return;
		talk = data.FindDialogue(Group() ? GroupKey() : npc.dialogue);
		if (talk) node = Group() ? talk.Find('start') : talk.Find(npc.FirstNode());
		BuildReplies(true);
		Shown();
	}

	bool Closes(String text, Name target)
	{
		if (target == 'end' || text == "End") return true;
		let next = talk ? talk.Find(target) : null;
		return next && next.dies;
	}

	bool WasAsked(String text)
	{
		text = text.MakeLower();
		if (askedNow.Find(text) < askedNow.Size()) return true;
		let npc = Speaker();
		return npc && npc.askedReplies.Find(text) < npc.askedReplies.Size();
	}

	void Offer(String text, Name target)
	{
		for (int i = 0; i < replyText.Size(); i++) if (replyText[i] ~== text) return;
		replyText.Push(text);
		replyTarget.Push(target);
	}

	void BuildReplies(bool opening)
	{
		replyText.Clear();
		replyTarget.Clear();
		if (!node || node.dies) return;
		if (node.next != 'None')			// only on to the next line
		{
			replyText.Push("Continue");
			replyTarget.Push(node.next);
			return;
		}
		for (int i = 0; i < node.replies.Size(); i++)
		{
			if (!Closes(node.replies[i], node.targets[i]) && !WasAsked(node.replies[i])) Offer(node.replies[i], node.targets[i]);
		}
		let npc = Speaker();
		for (int s = 0; opening && npc && talk && node.whenDone == 'None' && s < npc.seenNodes.Size(); s++)
		{
			let old = talk.Find(npc.seenNodes[s]);
			if (!old || old == node) continue;
			for (int i = 0; i < old.replies.Size(); i++)
			{
				if (!Closes(old.replies[i], old.targets[i]) && !WasAsked(old.replies[i])) Offer(old.replies[i], old.targets[i]);
			}
		}
		for (int i = 0; i < node.replies.Size(); i++)
		{
			if (Closes(node.replies[i], node.targets[i])) Offer(node.replies[i], node.targets[i]);
		}
		if (replyText.Size() == 0)
		{
			replyText.Push("Leave.");
			replyTarget.Push('end');
		}
	}

	// What a node gives, takes or teaches (dialogue.txt item / gives / takes / completes / teaches) happens in the game: SurvNPC.NodeShown.
	void Shown()
	{
		if (!node) return;
		EventHandler.SendNetworkEvent("surv_npc_seen:" .. node.key);
		if (node.items.Size() || node.teaches.Size() || node.gives.Size() || node.takes != 'None' || node.completes != 'None')
			EventHandler.SendNetworkEvent("surv_npc_node:" .. node.key);
	}

	override void Ticker()
	{
		Super.Ticker();
		if (!node) return;
		if (++nodeTics >= LAST_WORDS && node.dies) Close();
	}

	void Choose(int i)
	{
		if (node && node.dies)
		{
			if (nodeTics >= LAST_WORDS_MIN) Close();
			return;
		}
		if (!node || i < 0 || i >= replyTarget.Size()) return;
		MenuSound("menu/choose");
		if (!Closes(replyText[i], replyTarget[i]) && node.next == 'None')
		{
			askedNow.Push(replyText[i].MakeLower());
			EventHandler.SendNetworkEvent("surv_npc_asked:" .. replyText[i]);
		}
		let next = talk.Find(replyTarget[i]);
		if (!next)
		{
			Close();
			return;
		}
		node = next;
		sel = 0;
		nodeTics = 0;
		BuildReplies(false);
		Shown();
		if (node.dies) EventHandler.SendNetworkEvent("surv_npc_dies");	// it happens once the game goes on
	}

	override bool MenuEvent(int mkey, bool fromcontroller)
	{
		int n = node ? replyText.Size() : 0;
		if (n > 0 && (mkey == MKEY_Up || mkey == MKEY_Down))
		{
			sel = (sel + (mkey == MKEY_Up ? n - 1 : 1)) % n;
			MenuSound("menu/cursor");
			return true;
		}
		if (mkey == MKEY_Enter)
		{
			Choose(sel);
			return true;
		}
		return Super.MenuEvent(mkey, fromcontroller);
	}

	override bool OnKey(int ch)
	{
		if (ch < 49 || ch > 57) return false;		// 1-9
		Choose(ch - 49);
		return true;
	}

	override bool MouseEvent(int type, int mx, int my)
	{
		mouseX = mx / scale - offX;
		mouseY = my / scale - offY;
		if (node && node.dies)
		{
			if (type == MOUSE_Click) Choose(0);
			return true;
		}
		if (!node || mouseX < PANEL_X || mouseX > PANEL_X + PANEL_W || mouseY < repliesY) return true;
		int i = int((mouseY - repliesY) / REPLY_H);
		if (i >= replyText.Size()) return true;
		if (i != sel) MenuSound("menu/cursor");
		sel = i;
		if (type == MOUSE_Click) Choose(i);
		return true;
	}

	override void Drawer()
	{
		UpdateTransform();
		let npc = Speaker();
		if (!npc || !node) return;
		double textW = PANEL_W - 2 * PAD;
		int lines = SmallFont.BreakLines(node.text, int(textW)).Count();
		double h = 2 * PAD + 16 + lines * DETAIL_LINE + 8 + replyText.Size() * REPLY_H;
		double y = PANEL_Y;
		Rect(PANEL_X, y, PANEL_W, h, Color(20, 18, 15), 0.85);
		Frame(PANEL_X, y, PANEL_W, h, Color(90, 84, 70));
		y += PAD;
		Text(SmallFont, Font.CR_GOLD, PANEL_X + PAD, y, node.speaker.Length() ? node.speaker : npc.GetTag());
		y = TextWrapped(SmallFont, Font.CR_WHITE, PANEL_X + PAD, y + 16, node.text, 0, textW) + 8;
		repliesY = y;
		for (int i = 0; i < replyText.Size(); i++)
		{
			if (i == sel) Rect(PANEL_X + 4, y - 2, PANEL_W - 8, REPLY_H, Color(78, 72, 62), 0.9);
			Text(SmallFont, i == sel ? Font.CR_GOLD : Font.CR_GRAY, PANEL_X + PAD, y, replyText[i] == "End" || node.next != 'None' ? replyText[i] : String.Format("%d. %s", i + 1, replyText[i]));
			y += REPLY_H;
		}
	}
}
