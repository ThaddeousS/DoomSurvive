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

	// Stored items (a container's or the table's): AddStacks, plus each breakable tool's
	// durability. The store is a SurvWearStore (SurvContainer or SurvCraftingTable).
	void AddStoredStacks(Actor store, class<Inventory> cls, int amount, int r)
	{
		int first = Size();
		AddStacks(cls, amount, r);
		let c = SurvContainer(store);
		let t = SurvCraftingTable(store);
		for (int i = first; i < Size(); i++)
			wear[i] = c ? c.StoredWear(cls, i - first) : t ? t.StoredWear(cls, i - first) : -1.;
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
	virtual void Dropped(int fromGrid, int index, int toGrid, int toIndex) {}	// toIndex: slot under the mouse or -1
	virtual void DroppedOutside(int fromGrid, int index) {}
	virtual void DrawDetails(int g, int index, double y) {}
	virtual void DrawExtras() {}
	virtual bool ClickExtras(double x, double y) { return false; }
	virtual bool OnKey(int ch) { return false; }
	virtual String Title() { return ""; }
	virtual String EmptyText(int g) { return ""; }
	virtual String ToggleCommand() { return ""; }	// key that closes this screen
	virtual String OtherCommand() { return ""; }	// key that switches to OtherMenu
	virtual Name OtherMenu() { return 'None'; }
	virtual bool StillValid() { return true; }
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
			if (g.Size() > 0) Activate(focus, g.sel);
			return true;
		default:
			return Super.MenuEvent(mkey, fromcontroller);
		}
		grids[focus].ClampSelection();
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
			pressWasSelected = (g == focus && idx == grids[g].sel);
			if (!pressWasSelected) MenuSound("menu/cursor");
			focus = g;
			grids[g].sel = idx;
			pressed = true;
			dragging = false;
			dragGrid = g;
			dragIndex = idx;
			pressX = mouseX;
			pressY = mouseY;
		}
		else if (type == MOUSE_Move)
		{
			if (pressed && !dragging && grids[dragGrid].Filled(dragIndex)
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
		y = TextWrapped(SmallFont, Font.CR_GOLD, detailX, y, head, 1, detailW);
		if (desc.Length()) y = TextWrapped(SmallFont, Font.CR_WHITE, detailX, y, desc, 1, detailW);
		if (extra.Length()) TextWrapped(SmallFont, Font.CR_GREEN, detailX, y, extra, 1, detailW);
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
				bool filled = g.Filled(idx);
				Rect(x, y, SLOT, SLOT, filled ? Color(78, 72, 62) : Color(30, 28, 24));
				Frame(x, y, SLOT, SLOT, Color(14, 12, 10));
				if (g.numbered) Text(SmallFont, Font.CR_DARKGRAY, x + 2, y + 1, String.Format("%d", c + 1));
				if (!filled)
				{
					// a machine's ghosted part: the icon of what goes here, faint
					if (g.fixedSlots && idx < g.Size() && g.icon[idx].IsValid()) Icon(g.icon[idx], x + 4, y + 4, SLOT - 8, 0.3);
					if (g.fixedSlots && gi == focus && idx == g.sel) Frame(x - 2, y - 2, SLOT + 4, SLOT + 4, Color(255, 200, 60), 2);
					continue;
				}
				bool beingDragged = dragging && gi == dragGrid && idx == dragIndex;
				Icon(g.icon[idx], x + 4, y + 4, SLOT - 8, (beingDragged || g.dimmed[idx]) ? 0.3 : 1.0);
				if (g.count[idx] > 1) Text(SmallFont, Font.CR_WHITE, x + SLOT - 2, y + SLOT - 9, String.Format("%d", g.count[idx]), 2);
				if (g.wear[idx] >= 0) WearBar(x + 3, y + SLOT - 5, SLOT - 6, g.wear[idx]);
				if (g.disabled[idx]) Rect(x, y, SLOT, SLOT, Color(220, 20, 20), 0.45);
				if (gi == focus && idx == g.sel) Frame(x - 2, y - 2, SLOT + 4, SLOT + 4, Color(255, 200, 60), 2);
			}
		}
		if (g.topRow > 0) Text(SmallFont, Font.CR_GRAY, g.x + gw + 10, g.y, "^");
		if ((g.topRow + g.rows) * g.cols < g.Size()) Text(SmallFont, Font.CR_GRAY, g.x + gw + 10, g.y + gh - 8, "v");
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
		let def = GetDefaultByType(cls);
		// a weapon is one per block: no count (several of a kind are blocks of their own)
		String head = (def is "Weapon" || def is "SurvAttachment") ? def.GetTag() : String.Format("%s  x%d", def.GetTag(), amount);
		DetailLines(y, head, SurvInvUtil.Describe(def), actionText);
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
// Crafting table screen (placement.zs SurvCraftingTable): the table's blocks and its
// result slot on the left, your inventory on the right. Drag a block across to move
// all of it, Enter / click twice to move one item. When the items on the table make
// something, it shows in the result slot: Enter / click it twice / drag it to your
// inventory to make it.
// ---------------------------------------------------------------------------

class SurvTableMenu : SurvGridMenu
{
	const TABLE_X = 30;
	const TOP_Y = 48;
	const TEXT_W = 190;			// the item details, under the result slot
	const RESULT_GAP = 26;		// from the blocks down to the result slot
	const PLAYER_COLS = 6;

	Array<class<Inventory> > playerClass;

	// Closed (any way): recipes worked out here are announced now, like a pickup.
	override void OnDestroy()
	{
		EventHandler.SendNetworkEvent("surv_table_closed");
		Super.OnDestroy();
	}

	// Browsing: while the result slot is empty (nothing on the table, or no known recipe),
	// the arrows beside the slot (or Left / Right with the slot selected) cycle through a
	// "?" blank (browse 0, the default: no recipe, just experiment) and ghosts of the known
	// recipes' items that this screen lists (Browses: here the table-only ones, "table" in
	// recipes.txt; by hand all of them); browse k = browseList[k - 1].
	// Pointing at a ghost shows its recipe, like a machine's ghosted part.
	Array<int> browseList;		// recipe indices
	int browse;			// 0 = "?", else 1 + position in browseList (from browseRecipe, each Rebuild)
	int browseRecipe;		// the recipe browsed to or picked (index; -1 = "?"). When the items make it,
					// it's the result, even if they'd make something bigger
	int picked;			// picked on the Known Recipes screen: in browseList whatever it is (-1 = none)
	int ghostRecipe;		// the recipe whose ghost is in the empty result slot (-1 = "?")
	String pickedWith;		// the items here when it was picked: its ghost stays in place of what
	bool pinned;			// they'd make, until they change
	const ARROW_GAP = 18;		// arrow centre distance from the slot's side

	// Several known recipes the items here make (e.g. 3 Fiber Scrap: Protein Bar or Cloth): the result slot shows
	// the one using the most items (TotalInput) and the arrows / wheel / Left / Right step down to the cheaper ones.
	Array<int> matchList;		// recipe indices, most items per craft first
	int matchSel;			// the one shown; back to 0 whenever the items change
	String matchKey;		// ItemsKey() matchSel belongs to
	int pickWant;			// picked on the Known Recipes screen: shown if the items make it (-1 = none)
	// The result slot: labelled "Recipes" while it shows a ghost (a recipe the items make, craftRecipe, made
	// craftTimes times by a click; or the browser's), "Result" while it holds what was crafted (holdsResult:
	// SurvCraftingTable.resultClass / resultAmount), until a click or drag takes it into the inventory.
	bool holdsResult;
	int craftRecipe;
	int craftTimes;

	virtual bool Browses(SurvRecipe r) { return r.needsTable; }
	virtual int Blocks() { return SurvCraftingTable.BLOCKS; }
	virtual String BlocksLabel() { return "On the table"; }

	virtual bool Makes(SurvRecipe r)	// can it be made here?
	{
		let t = Table();
		return t ? t.CanMake(r) : !r.needsCook;
	}

	// Right-click on the result slot: the Known Recipes screen, over this one.
	override void RightClicked(int gi, int index)
	{
		if (gi != 1) { Super.RightClicked(gi, index); return; }
		pressed = dragging = false;
		MenuSound("menu/choose");
		Menu.SetMenu('SurvRecipeMenu');
	}

	// The mouse wheel over the result slot (its arrows and the lines under it too) cycles
	// through the recipes like the arrows.
	override bool OnUIEvent(UIEvent ev)
	{
		if (ev.Type == UIEvent.Type_WheelUp || ev.Type == UIEvent.Type_WheelDown)
		{
			let rg = grids[1];
			// (a wheel event brings no position: the last one the mouse was at)
			if (abs(mouseX - (rg.x + SLOT / 2.)) <= TEXT_W / 2 && mouseY >= rg.y - 17 && mouseY <= rg.y + SLOT + 36)
			{
				if (Browsing()) CycleBrowse(ev.Type == UIEvent.Type_WheelUp ? -1 : 1);
				else if (!holdsResult) CycleMatch(ev.Type == UIEvent.Type_WheelUp ? -1 : 1);
				return true;
			}
		}
		return Super.OnUIEvent(ev);
	}

	// Where the item details go: under the result slot and its count / NEW RECIPE /
	// "needs a Crafting Table" lines.
	double DetailY()
	{
		let rg = grids[1];
		let data = SurvData.Get();
		bool needsTable = data && Browsing() && ghostRecipe >= 0 && !Makes(data.recipes[ghostRecipe]);
		return rg.y + SLOT + 8 + DETAIL_LINE * (needsTable ? 2 : 1) + 1;
	}

	// A recipe picked there: show it in the result slot.
	void Pick(int recipe)
	{
		browseRecipe = picked = pickWant = recipe;
		pinned = true;
		pickedWith = ItemsKey();
		focus = 1;
		grids[1].sel = 0;
		Rebuild();
	}

	String ItemsKey()
	{
		let t = Table();
		String s;
		for (int i = 0; t && i < t.contentClass.Size(); i++) s.AppendFormat("%s %d,", t.contentClass[i].GetClassName(), t.contentAmount[i]);
		return s;
	}

	bool Browsing() { return !holdsResult && craftRecipe < 0; }
	int BrowseCount() { return browseList.Size() + 1; }

	// New recipes the player has scrolled off with the arrows: no NEW RECIPE on them any more.
	Array<class<Inventory> > newSeen;

	// NEW RECIPE under the result: learned on this table just now, not scrolled off yet.
	bool ShowsNew(class<Inventory> output)
	{
		let pmo = SurvivorPlayer(players[consoleplayer].mo);
		return pmo && pmo.LearnedJustNow(output) && newSeen.Find(output) == newSeen.Size();
	}

	void CycleBrowse(int dir)
	{
		if (BrowseCount() < 2) return;
		let data = SurvData.Get();
		if (ghostRecipe >= 0 && data)	// leaving a recipe: its NEW RECIPE goes
		{
			let leaving = data.recipes[ghostRecipe].output;
			if (newSeen.Find(leaving) == newSeen.Size()) newSeen.Push(leaving);
		}
		browse = (browse + dir + BrowseCount()) % BrowseCount();
		browseRecipe = browse > 0 ? browseList[browse - 1] : -1;
		pinned = false;
		MenuSound("menu/cursor");
		Rebuild();
	}

	void CycleMatch(int dir)
	{
		int n = matchList.Size();
		if (n < 2) return;
		let data = SurvData.Get();
		if (data)	// leaving a recipe: its NEW RECIPE goes
		{
			let leaving = data.recipes[matchList[matchSel]].output;
			if (newSeen.Find(leaving) == newSeen.Size()) newSeen.Push(leaving);
		}
		matchSel = (matchSel + dir + n) % n;
		MenuSound("menu/cursor");
		Rebuild();
	}

	// The ghost is pointed at: the mouse over the result slot or its arrows, or the
	// keyboard selection on it.
	bool GhostPointed()
	{
		if (holdsResult || ghostRecipe < 0) return false;
		let rg = grids[1];
		if (mouseX >= rg.x - ARROW_GAP - 6 && mouseX <= rg.x + SLOT + ARROW_GAP + 6 && mouseY >= rg.y && mouseY <= rg.y + SLOT) return true;
		return focus == 1;
	}

	virtual SurvCraftingTable Table()
	{
		let p = SurvivorPlayer(players[consoleplayer].mo);
		return p ? p.ReachableTable() : null;
	}

	override bool StillValid() { return Table() != null; }
	override class<Inventory> PlayerBlockClass(int gi, int index) { return gi == 2 ? playerClass[grids[2].ref[index]] : null; }
	override String ToggleCommand() { return "+use"; }
	override String Title() { return "CRAFTING TABLE"; }
	override String EmptyText(int g) { return g == 2 ? "Your inventory is empty." : ""; }


	override void Setup()
	{
		browseRecipe = picked = ghostRecipe = pickWant = craftRecipe = -1;
		let tg = AddGrid(TABLE_X, TOP_Y, 4, Blocks() / 4);
		tg.fixedSlots = true;
		let rg = AddGrid(TABLE_X + (4 * PITCH - GAP) / 2. - SLOT / 2., tg.y + tg.Height() + RESULT_GAP, 1, 1);
		rg.fixedSlots = true;
		rg.label = "Recipes";
		detailX = rg.x + SLOT / 2.;
		detailW = TEXT_W;
		AddPlayerGrid(VW - TABLE_X - (PLAYER_COLS * PITCH - GAP), TOP_Y, PLAYER_COLS, 4);
		focus = 2;
	}

	override void Rebuild()
	{
		let t = Table();
		let pmo = SurvivorPlayer(players[consoleplayer].mo);
		let tg = grids[0];
		let rg = grids[1];
		let pg = grids[2];
		tg.Clear();
		rg.Clear();
		pg.Clear();
		playerClass.Clear();
		TextureID none;
		if (t)
		{
			for (int i = 0; i < t.contentClass.Size(); i++) tg.AddStoredStacks(t, t.contentClass[i], t.contentAmount[i], i);
			while (tg.Size() < t.BlockCount()) tg.Add(none, 0, -1);
			tg.label = String.Format("%s  (%d / %d)", BlocksLabel(), t.BlocksUsed(), t.BlockCount());
			let data = SurvData.Get();
			browseList.Clear();
			for (int i = 0; data && pmo && i < data.recipes.Size(); i++)
			{
				if ((Browses(data.recipes[i]) || i == picked) && pmo.KnowsRecipe(data.recipes[i])) browseList.Push(i);
			}
			browse = browseList.Find(browseRecipe) + 1;
			if (browse >= BrowseCount()) { browse = 0; browseRecipe = -1; }

			// the result: of the known recipes the items make, the one using the most items,
			// or a cheaper one the arrows stepped to (matchSel) or picked on Known Recipes
			int r = -1, times = 0;
			String key = ItemsKey();
			if (pinned && pickedWith != key) pinned = false;
			if (key != matchKey) { matchKey = key; matchSel = 0; }
			matchList.Clear();
			for (int i = 0; data && pmo && i < data.recipes.Size(); i++)
			{
				let rec = data.recipes[i];
				if (!Makes(rec) || !pmo.KnowsRecipe(rec) || rec.MatchTimes(t.contentClass, t.contentAmount) <= 0) continue;
				int pos = matchList.Size();
				while (pos > 0 && data.recipes[matchList[pos - 1]].TotalInput() < rec.TotalInput()) pos--;
				matchList.Insert(pos, i);
			}
			if (pickWant >= 0)
			{
				int at = matchList.Find(pickWant);
				if (at < matchList.Size()) matchSel = at;
				pickWant = -1;
			}
			if (matchList.Size())
			{
				matchSel = clamp(matchSel, 0, matchList.Size() - 1);
				r = matchList[matchSel];
				times = data.recipes[r].MatchTimes(t.contentClass, t.contentAmount);
			}
			ghostRecipe = craftRecipe = -1;
			craftTimes = 0;
			holdsResult = t.resultAmount > 0 && t.resultClass;
			rg.label = holdsResult ? "Result" : "Recipes";
			if (holdsResult) rg.Add(SurvInvUtil.IconFor(t.resultClass), t.resultAmount, 0);
			else if (r >= 0)
			{
				// the ghost of what the items make: a click crafts it into the slot
				craftRecipe = ghostRecipe = r;
				craftTimes = times;
				rg.Add(SurvInvUtil.IconFor(data.recipes[r].output), 0, -1);
			}
			else if (data && pmo)
			{
				// a ghost (not filled: ref -1): the recipe browsed to, or what these items
				// would make if this were the place for it (a table recipe, by hand)
				ghostRecipe = browseRecipe;
				if (ghostRecipe < 0) [ghostRecipe, times] = data.MatchRecipe(t.contentClass, t.contentAmount);
				if (ghostRecipe >= 0 && !pmo.KnowsRecipe(data.recipes[ghostRecipe])) ghostRecipe = -1;
				TextureID ic;
				if (ghostRecipe >= 0) ic = SurvInvUtil.IconFor(data.recipes[ghostRecipe].output);
				rg.Add(ic, 0, -1);
			}
		}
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

	// all = the whole block, else one item
	void MoveBlock(int gi, int index, bool all)
	{
		let g = grids[gi];
		if (!g.Filled(index)) return;
		if (gi == 1)	// the crafted result into the inventory
		{
			EventHandler.SendNetworkEvent("surv_table_result");
			MenuSound("menu/choose");
			return;
		}
		int n = all ? g.count[index] : 1;
		if (gi == 0) EventHandler.SendNetworkEvent("surv_table_take", g.ref[index], n);
		else EventHandler.SendNetworkEvent("surv_table_put:" .. playerClass[g.ref[index]].GetClassName(), n,
			g.ToolUnit(players[consoleplayer].mo, playerClass[g.ref[index]], index));
		MenuSound("menu/choose");
	}

	override void Activate(int gi, int index)
	{
		if (gi == 1 && !holdsResult)	// the ghost of a recipe the items make: craft it into the slot
		{
			if (craftRecipe < 0) return;
			EventHandler.SendNetworkEvent("surv_table_craft", craftRecipe + 1);
			MenuSound("menu/choose");
			return;
		}
		MoveBlock(gi, index, false);
	}

	override bool OneClick(int g) { return g == 1; }

	override bool MenuEvent(int mkey, bool fromcontroller)
	{
		if (focus == 1 && (mkey == MKEY_Left || mkey == MKEY_Right))
		{
			if (Browsing()) CycleBrowse(mkey == MKEY_Left ? -1 : 1);
			else if (!holdsResult && matchList.Size() > 1) CycleMatch(mkey == MKEY_Left ? -1 : 1);
			else return Super.MenuEvent(mkey, fromcontroller);
			return true;
		}
		return Super.MenuEvent(mkey, fromcontroller);
	}

	override bool ClickExtras(double x, double y)
	{
		bool matches = !holdsResult && craftRecipe >= 0 && matchList.Size() > 1;
		if (!matches && (!Browsing() || BrowseCount() < 2)) return false;
		let rg = grids[1];
		if (y < rg.y || y > rg.y + SLOT) return false;
		int dir = 0;
		if (abs(x - (rg.x - ARROW_GAP)) <= 7) dir = -1;
		else if (abs(x - (rg.x + SLOT + ARROW_GAP)) <= 7) dir = 1;
		if (dir == 0) return false;
		focus = 1;
		grids[1].sel = 0;
		if (matches) CycleMatch(dir);
		else CycleBrowse(dir);
		return true;
	}

	override void Dropped(int fromGrid, int index, int toGrid, int toIndex)
	{
		if (fromGrid == 1 && toGrid != 2) return;			// the result only goes to your inventory
		if (fromGrid != 1 && (toGrid == 1 || toGrid == fromGrid)) return;
		MoveBlock(fromGrid, index, true);
	}

	override void DrawExtras()
	{
		let rg = grids[1];
		if (holdsResult)	// crafted, waiting to be taken
		{
			Frame(rg.x - 3, rg.y - 3, SLOT + 6, SLOT + 6, Color(110, 200, 90), 1);
			return;
		}
		let data = SurvData.Get();
		double my = rg.y + SLOT / 2. - 4;
		bool matching = craftRecipe >= 0;
		// arrows: through the recipes these items make (cheaper ones), or the browser's
		int n = matching ? matchList.Size() : BrowseCount();
		if (!matching || n > 1)
		{
			int arrowCol = n > 1 ? Font.CR_GOLD : Font.CR_DARKGRAY;	// nothing to cycle to
			Text(BigFont, arrowCol, rg.x - ARROW_GAP, my - 3, "<", 1);
			Text(BigFont, arrowCol, rg.x + SLOT + ARROW_GAP, my - 3, ">", 1);
		}
		if (ghostRecipe < 0 || !data)
		{
			Text(BigFont, Font.CR_DARKGRAY, rg.x + SLOT / 2., my - 3, "?", 1);
			return;
		}
		let rec = data.recipes[ghostRecipe];
		int makes = rec.outCount * max(1, craftTimes);
		if (matching)
		{
			Frame(rg.x - 3, rg.y - 3, SLOT + 6, SLOT + 6, Color(70, 120, 60), 1);
			if (makes > 1) Text(SmallFont, Font.CR_DARKGRAY, rg.x + SLOT - 3, rg.y + SLOT - 11, String.Format("%d", makes), 2);
		}
		double ly = rg.y + SLOT + 8;
		String line = "";
		if (matching) { if (n > 1) line = String.Format("%d / %d", matchSel + 1, n); }
		else if (browse > 0) line = String.Format("%d / %d", browse, browseList.Size());
		if (ShowsNew(rec.output)) line = line .. (line.Length() ? "   " : "") .. "\cfNEW RECIPE";
		Text(SmallFont, Font.CR_DARKGRAY, rg.x + SLOT / 2., ly, line, 1);
		if (!matching && !Makes(rec)) Text(SmallFont, Font.CR_RED, rg.x + SLOT / 2., ly + DETAIL_LINE, "needs a " .. rec.Station(), 1);
		if (!GhostPointed()) return;
		let def = GetDefaultByType(rec.output);
		String name = makes > 1 ? String.Format("%s  x%d", def.GetTag(), makes) : def.GetTag();
		if (!matching)
		{
			DetailLines(DetailY(), name, SurvInvUtil.Describe(def), "Recipe: " .. rec.Describe(false));
			return;
		}
		String uses;
		for (int i = 0; i < rec.inItems.Size(); i++)
			uses = uses .. (i > 0 ? ", " : "") .. rec.inCounts[i] * craftTimes .. " " .. GetDefaultByType(rec.inItems[i]).GetTag();
		DetailLines(DetailY(), name, SurvInvUtil.Describe(def), "Uses: " .. uses);
	}

	override void DrawDetails(int gi, int index, double y)
	{
		let g = grids[gi];
		let t = Table();
		if (!t || GhostPointed()) return;		// the ghost's recipe is showing there
		y = DetailY();
		if (gi == 1)
		{
			if (holdsResult) DrawItemDetails(t.resultClass, t.resultAmount, y, "");
		}
		else if (gi == 0)
		{
			if (g.ref[index] >= t.contentClass.Size()) return;
			let cls = t.contentClass[g.ref[index]];
			DrawItemDetails(cls, t.contentAmount[g.ref[index]], y, "");
		}
		else
		{
			let cls = playerClass[g.ref[index]];
			DrawItemDetails(cls, players[consoleplayer].mo.CountInv(cls), y, "");
		}
	}
}

// ---------------------------------------------------------------------------
// Crafting by hand (C): the crafting table's screen with half its blocks, anywhere. It works
// the same (the right items teach a recipe), but can't make or teach the table-only ones; its arrows
// go through every known recipe. What's left on it goes back to the inventory on closing.
// ---------------------------------------------------------------------------

class SurvCraftMenu : SurvTableMenu
{
	override void Init(Menu parent)
	{
		EventHandler.SendNetworkEvent("surv_hands_open");	// its blocks are there a tic later
		Super.Init(parent);
	}

	override SurvCraftingTable Table() { return SurvHandCraft(Super.Table()); }
	override bool StillValid() { return true; }
	override String ToggleCommand() { return "surv_crafting"; }
	override String Title() { return "CRAFTING"; }
	override bool Browses(SurvRecipe r) { return true; }
	override int Blocks() { return SurvCraftingTable.BLOCKS / 2; }
	override String BlocksLabel() { return "Crafting"; }

	override void DrawExtras()
	{
		Super.DrawExtras();
		let data = SurvData.Get();
		let pmo = SurvivorPlayer(players[consoleplayer].mo);
		if (!data || !pmo) return;
		int unknown = 0;
		for (int i = 0; i < data.recipes.Size(); i++) if (!pmo.KnowsRecipe(data.recipes[i])) unknown++;
		if (unknown > 0) Text(SmallFont, Font.CR_DARKGRAY, VW / 2, VH - 24,
			String.Format("%d recipe%s still to discover", unknown, unknown == 1 ? "" : "s"), 1);
	}
}

// ---------------------------------------------------------------------------
// Cooking table (SurvCookingTable): the crafting table's screen for the "cook" recipes.
// ---------------------------------------------------------------------------

class SurvCookingMenu : SurvTableMenu
{
	override SurvCraftingTable Table() { return SurvCookingTable(Super.Table()); }
	override String Title() { return "COOKING TABLE"; }
	override bool Browses(SurvRecipe r) { return r.needsCook; }
	override String BlocksLabel() { return "On the stove"; }
}

// ---------------------------------------------------------------------------
// Known Recipes: right-click on the result slot of the crafting table's or the C screen.
// Every learned recipe's item, PAGE to a page; arrows at the sides (or Left / Right past the
// edge) turn the pages when there are more. By hand the table-only ones are red and can't be
// picked. One click (or Enter) picks one: back to the
// screen it came from, with it in the result slot. Esc, Tab or E: back without picking.
// ---------------------------------------------------------------------------

class SurvRecipeMenu : SurvGridMenu
{
	const COLS = 5;
	const PAGE = 20;
	const TOP_Y = 48;
	const ARROW_GAP = 24;		// arrow centre distance from the grid's side

	Array<int> known;		// recipe indices
	int page0;			// page shown

	SurvTableMenu Opener() { return SurvTableMenu(mParentMenu); }

	override bool StillValid() { return Opener() && Opener().StillValid(); }
	override String ToggleCommand() { return "surv_crafting"; }
	override String Title() { return "KNOWN RECIPES"; }
	override void RightClicked(int gi, int index) {}

	int Pages() { return max(1, (known.Size() + PAGE - 1) / PAGE); }

	override void Setup()
	{
		let g = AddGrid(VW / 2 - (COLS * PITCH - GAP) / 2., TOP_Y, COLS, PAGE / COLS);
		g.fixedSlots = true;
	}

	override void Rebuild()
	{
		let g = grids[0];
		g.Clear();
		known.Clear();
		let data = SurvData.Get();
		let pmo = SurvivorPlayer(players[consoleplayer].mo);
		if (!data || !pmo) return;
		for (int i = 0; i < data.recipes.Size(); i++) if (pmo.KnowsRecipe(data.recipes[i])) known.Push(i);
		page0 = clamp(page0, 0, Pages() - 1);
		TextureID none;
		for (int i = page0 * PAGE; i < (page0 + 1) * PAGE; i++)
		{
			if (i >= known.Size()) { g.Add(none, 0, -1); continue; }
			let rec = data.recipes[known[i]];
			g.Add(SurvInvUtil.IconFor(rec.output), rec.outCount, known[i], Opener() && !Opener().Makes(rec));
		}
	}

	bool TurnPage(int dir)
	{
		if (page0 + dir < 0 || page0 + dir >= Pages()) return false;
		page0 += dir;
		MenuSound("menu/cursor");
		Rebuild();
		return true;
	}

	override bool MenuEvent(int mkey, bool fromcontroller)
	{
		let g = grids[0];
		if (mkey == MKEY_PageUp || mkey == MKEY_PageDown)
		{
			TurnPage(mkey == MKEY_PageUp ? -1 : 1);
			return true;
		}
		if (mkey == MKEY_Left && g.sel % COLS == 0)
		{
			if (TurnPage(-1)) g.sel += COLS - 1;
			return true;
		}
		if (mkey == MKEY_Right && g.sel % COLS == COLS - 1)
		{
			if (TurnPage(1)) g.sel -= COLS - 1;
			return true;
		}
		return Super.MenuEvent(mkey, fromcontroller);
	}

	// Pointing at a recipe selects it (its details show), one click picks it.
	override bool MouseEvent(int type, int mx, int my)
	{
		mouseX = mx / scale - offX;
		mouseY = my / scale - offY;
		let g = grids[0];
		int idx = GridAt(mouseX, mouseY) == 0 ? SlotAt(0, mouseX, mouseY) : -1;
		if (g.Filled(idx)) g.sel = idx;
		if (type != MOUSE_Click) return true;
		if (g.Filled(idx)) Activate(0, idx);
		else if (mouseY >= g.y && mouseY <= g.y + g.Height())
		{
			if (abs(mouseX - (g.x - ARROW_GAP)) <= 10) TurnPage(-1);
			else if (abs(mouseX - (g.x + g.Width() + ARROW_GAP)) <= 10) TurnPage(1);
		}
		return true;
	}

	override void Activate(int gi, int index)
	{
		let g = grids[0];
		if (!g.Filled(index) || !Opener()) return;
		if (g.disabled[index]) { MenuSound("menu/invalid"); return; }
		MenuSound("menu/choose");
		Opener().Pick(g.ref[index]);
		Close();
	}

	override void DrawExtras()
	{
		if (Pages() < 2) return;
		let g = grids[0];
		double y = g.y + g.Height() / 2. - BigFont.GetHeight() / 2.;
		if (page0 > 0) Text(BigFont, Font.CR_GOLD, g.x - ARROW_GAP, y, "<", 1);
		if (page0 < Pages() - 1) Text(BigFont, Font.CR_GOLD, g.x + g.Width() + ARROW_GAP, y, ">", 1);
		Text(SmallFont, Font.CR_DARKGRAY, VW / 2, g.y + g.Height() + 9, String.Format("%d / %d", page0 + 1, Pages()), 1);
	}

	override void DrawDetails(int gi, int index, double y)
	{
		let data = SurvData.Get();
		if (!data) return;
		let rec = data.recipes[grids[0].ref[index]];
		DetailLines(y + 10, rec.OutputName(), SurvInvUtil.Describe(GetDefaultByType(rec.output)),
			(grids[0].disabled[index] ? "\cg" : "") .. "Recipe: " .. rec.Describe());
	}
}

// ---------------------------------------------------------------------------
// Elevator floor buttons (lobby.zs SurvElevatorButtons): B1 and 1-10 in two columns,
// the top floors at the top. The current floor is lit amber; floors that don't answer
// are red. One click (or Enter) presses a button.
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
		// rows top to bottom: 9 10 / 7 8 / 5 6 / 3 4 / 1 2 / B1
		for (int row = 0; row < 5; row++)
		{
			for (int c = 0; c < 2; c++)
			{
				int floor = 9 - row * 2 + c;
				g.Add(none, 0, floor, !Works(floor) && floor != SurvElevatorButtons.CurrentFloor());
			}
		}
		g.Add(none, 0, 0, !Works(0));
		g.Add(none, 0, -1);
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
			bool current = floor == SurvElevatorButtons.CurrentFloor();
			if (current) Rect(x + 2, y + 2, SLOT - 4, SLOT - 4, Color(255, 176, 40), 0.55);
			int col = current ? Font.CR_GOLD : g.disabled[i] ? Font.CR_RED : Font.CR_WHITE;
			Text(BigFont, col, x + SLOT / 2., y + SLOT / 2. - BigFont.GetHeight() / 2., SurvElevatorButtons.FloorName(floor), 1);
		}
	}

	override void DrawDetails(int gi, int index, double y)
	{
		int floor = grids[gi].ref[index];
		String name = SurvElevatorButtons.FloorName(floor);
		Text(SmallFont, Font.CR_GOLD, VW / 2, y, floor == 0 ? "Basement level B1" : "Floor " .. name, 1);
		String s = floor == SurvElevatorButtons.CurrentFloor() ? "\cdYou are here."
			: Braked() ? "\cgEMERGENCY BRAKE ENGAGED. The button won't stay lit."
			: !Works(floor) ? "\cgThe button is dead."
			: "\cdPress to go there.";
		TextWrapped(SmallFont, Font.CR_WHITE, VW / 2, y + DETAIL_LINE, s);
	}
}

// ---------------------------------------------------------------------------
// Talking to an NPC (npc.zs, dialogue.txt): what it says and the player's replies, in a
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
		menuactive = Menu.On;		// pauses (the base screen's OnNoPause doesn't)
	}

	override bool StillValid() { return node != null && Speaker() != null; }

	// Closed (Escape, walking off) before the NPC's last words: it says them over its head and dies anyway.
	override void OnDestroy()
	{
		if (node && !node.dies && talk && talk.LastWords()) EventHandler.SendNetworkEvent("surv_npc_left");
		Super.OnDestroy();
	}

	override void Setup()
	{
		let npc = Speaker();
		let data = SurvData.Get();
		if (!npc || !data) return;
		talk = data.FindDialogue(npc.dialogue);
		if (talk) node = talk.Find(npc.FirstNode());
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
		if (!node || i < 0 || i >= node.targets.Size()) return;
		MenuSound("menu/choose");
		let next = talk.Find(node.targets[i]);
		if (!next)
		{
			Close();
			return;
		}
		node = next;
		sel = 0;
		nodeTics = 0;
		if (node.dies) EventHandler.SendNetworkEvent("surv_npc_dies");	// it happens once the game goes on
	}

	override bool MenuEvent(int mkey, bool fromcontroller)
	{
		int n = node ? node.replies.Size() : 0;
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
		if (i >= node.replies.Size()) return true;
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
		double h = 2 * PAD + 16 + lines * DETAIL_LINE + 8 + node.replies.Size() * REPLY_H;
		double y = PANEL_Y;
		Rect(PANEL_X, y, PANEL_W, h, Color(20, 18, 15), 0.85);
		Frame(PANEL_X, y, PANEL_W, h, Color(90, 84, 70));
		y += PAD;
		Text(SmallFont, Font.CR_GOLD, PANEL_X + PAD, y, npc.GetTag());
		y = TextWrapped(SmallFont, Font.CR_WHITE, PANEL_X + PAD, y + 16, node.text, 0, textW) + 8;
		repliesY = y;
		for (int i = 0; i < node.replies.Size(); i++)
		{
			if (i == sel) Rect(PANEL_X + 4, y - 2, PANEL_W - 8, REPLY_H, Color(78, 72, 62), 0.9);
			Text(SmallFont, i == sel ? Font.CR_GOLD : Font.CR_GRAY, PANEL_X + PAD, y, node.replies[i] == "End" ? node.replies[i] : String.Format("%d. %s", i + 1, node.replies[i]));
			y += REPLY_H;
		}
	}
}
