// OFFICE's furniture and fittings (after references/office.webp: its look only). 3D models in meshes/
// (tools/make/make_props.py). Every piece of furniture can be crafted: the kits are in craftable_props.zs.

// One box of a long prop's collision: passes use, the look prompt and damage on to the prop.
class SurvPropBlocker : SurvTruckBlocker
{
	override int DamageMobj(Actor inflictor, Actor source, int damage, Name mod, int flags, double angle)
	{
		return proxy ? proxy.DamageMobj(inflictor, source, damage, mod, flags, angle) : 0;
	}
}

// A prop longer than it is deep. An actor's collision is a square box, so the prop itself is as wide as it is deep
// (Radius) and blockers of that size fill up its length (HalfWidth either side). Square boxes fit best at right angles.
mixin class SurvWideBody
{
	double halfWidth;
	property HalfWidth: halfWidth;
	Array<Actor> blockers;

	void SpawnBlockers()
	{
		int n = int(ceil(halfWidth / radius));
		Vector2 side = (cos(angle - 90), sin(angle - 90));
		for (int i = 0; i < n; i++)
		{
			double at = n > 1 ? -halfWidth + radius + i * (2 * (halfWidth - radius)) / (n - 1) : 0;
			let b = SurvPropBlocker(Spawn("SurvPropBlocker", (pos.xy + side * at, pos.z)));
			if (!b) continue;
			b.A_SetSize(radius, height);
			b.proxy = self;
			blockers.Push(b);
		}
	}

	void RemoveBlockers()
	{
		for (int i = 0; i < blockers.Size(); i++)
			if (blockers[i]) blockers[i].Destroy();
		blockers.Clear();
	}

	override void OnDestroy()
	{
		RemoveBlockers();
		Super.OnDestroy();
	}
}

class SurvWideProp : SurvProp abstract
{
	mixin SurvWideBody;

	// How far a prop reaches either side of its middle, for placing it (0: no further than its Radius).
	static double HalfWidthOf(readonly<Actor> def)
	{
		let prop = SurvWideProp(def);
		if (prop) return prop.halfWidth;
		let shelf = SurvBookshelf(def);
		if (shelf) return shelf.halfWidth;
		let box = SurvWideContainer(def);
		return box ? box.halfWidth : 0;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		if (bSolid) SpawnBlockers();
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		RemoveBlockers();
		Super.Die(source, inflictor, dmgflags, MeansOfDeath);
	}
}

// Bench desk, 64 wide, 32 deep: side by side they make a row. Its front is the side it's used from.
// arg0: 1 = papers, a folder and a mug left on it. A SurvDeskMonitor stands on it at UDMF height 26
// (its screen faces away from its angle): a swing hits the monitor first, and it drops when the desk breaks.
class SurvOfficeDesk : SurvWideProp
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 80;
		SurvProp.Drops "SurvWoodScrap 2-3, SurvScrapMetal 1-2";
		SurvProp.DebrisColor "70 70 74";
		SurvProp.CrackFrames "AB";
		SurvProp.CrackStart "C";
		SurvWideProp.HalfWidth 32;
		Tag "Office Desk";
		Radius 16;
		Height 26;
		RenderRadius 40;
	}
	States
	{
	Spawn:
		SVWK A -1;
		Stop;
	Used:
		SVWK B -1;
		Stop;
	}

	override State VariantState(int v) { return v == 1 ? ResolveState("Used") : null; }

	override String BreakDrops()
	{
		return placedByPlayer ? drops .. ", SurvOfficeDeskKit 1" : drops;
	}

	SurvDeskMonitor MonitorOn()
	{
		let it = BlockThingsIterator.Create(self, halfWidth);
		while (it.Next())
		{
			let mon = SurvDeskMonitor(it.thing);
			if (mon && mon.health > 0 && mon.bShootable && mon.bNoGravity && Distance2D(mon) < halfWidth && abs(mon.pos.z - pos.z) < 64) return mon;
		}
		return null;
	}

	override int DamageMobj(Actor inflictor, Actor source, int damage, Name mod, int flags, double angle)
	{
		let mon = IsMeleeHit(source) ? MonitorOn() : null;
		if (mon) return mon.DamageMobj(inflictor, source, damage, mod, flags, angle);
		return Super.DamageMobj(inflictor, source, damage, mod, flags, angle);
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		let mon = MonitorOn();
		if (mon) mon.bNoGravity = false;
		Super.Die(source, inflictor, dmgflags, MeansOfDeath);
	}
}

// Partition panel, 64 wide: cubicle walls. arg0: 0 tall (just over eye height), 1 low (a screen between desks),
// 2 knocked flat on the floor (not solid).
class SurvCubiclePanel : SurvWideProp
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 50;
		SurvProp.Drops "SurvFiberScrap 2-3, SurvScrapMetal 1";
		SurvProp.DebrisColor "128 142 150";
		SurvProp.CrackFrames "AB";
		SurvProp.CrackStart "D";
		SurvWideProp.HalfWidth 32;
		Tag "Cubicle Wall";
		Radius 8;
		Height 48;
		RenderRadius 40;
	}
	States
	{
	Spawn:
		SVCU A -1;
		Stop;
	Low:
		SVCU B -1;
		Stop;
	Fallen:
		SVCU C -1;
		Stop;
	}

	override State VariantState(int v)
	{
		if (v == 1)
		{
			A_SetSize(-1, 40);
			return ResolveState("Low");
		}
		if (v == 2)
		{
			bSolid = false;
			A_SetSize(20, 6);
			return ResolveState("Fallen");
		}
		return null;
	}

	override String BreakDrops()
	{
		return placedByPlayer ? drops .. ", SurvCubiclePanelKit 1" : drops;
	}
}

// Whiteboard on wheels: somebody's plan sketched on the front.
class SurvWhiteboard : SurvWideProp
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 50;
		SurvProp.Drops "SurvPlasticScrap 1-2, SurvScrapMetal 1-2";
		SurvProp.DebrisColor "214 216 218";
		SurvProp.CrackFrames "A";
		SurvProp.CrackStart "B";
		SurvWideProp.HalfWidth 31;
		Tag "Whiteboard";
		Radius 10;
		Height 72;
		RenderRadius 40;
	}
	States
	{
	Spawn:
		SVWB A -1;
		Stop;
	}

	override String BreakDrops()
	{
		return placedByPlayer ? drops .. ", SurvWhiteboardKit 1" : drops;
	}
}

// Black mesh swivel chair. arg0: 1 = tipped over.
class SurvTaskChair : SurvSeat
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 45;
		SurvProp.Drops "SurvPlasticScrap 1-2, SurvFiberScrap 1, SurvScrapMetal 1";
		SurvProp.DebrisColor "36 36 40";
		SurvProp.CrackFrames "AB";
		SurvProp.CrackStart "C";
		Tag "Desk Chair";
		Radius 10;
		Height 36;
	}
	States
	{
	Spawn:
		SVTA A -1;
		Stop;
	Tipped:
		SVTA B -1;
		Stop;
	}

	override State VariantState(int v)
	{
		if (v != 1) return null;
		A_SetSize(-1, 20);
		return ResolveState("Tipped");
	}

	override bool CanSit() const { return args[0] != 1; }

	override String BreakDrops()
	{
		return placedByPlayer ? drops .. ", SurvTaskChairKit 1" : drops;
	}
}

// Low drawer cabinet (searchable; searched = its top drawer out).
class SurvFilingCabinet : SurvContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 90;
		SurvContainer.Drops "SurvScrapMetal 2-3";
		SurvContainer.DebrisColor "196 198 200";
		SurvContainer.CrackFrames "AB";
		SurvContainer.CrackStart "C";
		Tag "Filing Cabinet";
		Radius 10;
		Height 29;
		SurvContainer.LootTable "filing";
	}
	States
	{
	Spawn:
		SVFI A -1;
		Stop;
	Searched:
		SVFI B -1;
		Stop;
	}

	override String BreakDrops()
	{
		return placedByPlayer ? drops .. ", SurvFilingCabinetKit 1" : drops;
	}
}

// Floor standing copier: searchable for its parts.
class SurvPhotocopier : SurvContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 110;
		SurvContainer.Drops "SurvPlasticScrap 2-3, SurvElectronicScrap 1-2, SurvScrapMetal 1-2, SurvBrokenGlass 1";
		SurvContainer.DebrisColor "196 198 200";
		SurvContainer.CrackFrames "A";
		SurvContainer.CrackStart "B";
		Tag "Photocopier";
		Radius 15;
		Height 50;
		SurvContainer.LootTable "photocopier";
	}
	States
	{
	Spawn:
	Searched:
		SVCZ A -1;
		Stop;
	}

	override String BreakDrops()
	{
		return placedByPlayer ? drops .. ", SurvPhotocopierKit 1" : drops;
	}
}

// Bottled water cooler: what's left in it is clean. One a player makes starts empty: a place to keep bottles.
class SurvWaterCooler : SurvContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 60;
		SurvContainer.Drops "SurvPlasticScrap 2-3, SurvScrapMetal 1";
		SurvContainer.DebrisColor "150 180 205";
		SurvContainer.CrackFrames "A";
		SurvContainer.CrackStart "B";
		Tag "Water Cooler";
		Radius 9;
		Height 64;
		SurvContainer.LootTable "water_cooler";
	}
	States
	{
	Spawn:
	Searched:
		SVWC A -1;
		Stop;
	}

	override bool Used(Actor user)
	{
		bool first = !rolled;
		bool used = Super.Used(user);
		if (first && rolled) A_StartSound("surv/cooler", CHAN_BODY);
		return used;
	}

	override String BreakDrops()
	{
		return placedByPlayer ? drops .. ", SurvWaterCoolerKit 1" : drops;
	}
}

// Tall bookshelf, 40 wide, its back to the wall: binders, books, archive boxes to search.
class SurvBookshelf : SurvContainer
{
	mixin SurvWideBody;

	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 90;
		SurvContainer.Drops "SurvWoodScrap 3-5, SurvFiberScrap 1-2";
		SurvContainer.DebrisColor "190 176 150";
		SurvContainer.CrackFrames "A";
		SurvContainer.CrackStart "B";
		SurvBookshelf.HalfWidth 20;
		Tag "Bookshelf";
		Radius 10;
		Height 78;
		RenderRadius 32;
		SurvContainer.LootTable "bookshelf";
	}
	States
	{
	Spawn:
	Searched:
		SVBS A -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		SpawnBlockers();
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		RemoveBlockers();
		Super.Die(source, inflictor, dmgflags, MeansOfDeath);
	}

	override String BreakDrops()
	{
		return placedByPlayer ? drops .. ", SurvBookshelfKit 1" : drops;
	}
}

// --- fittings (part of the building, not craftable) ------------------------------------------

// See-through glass in a frame of its own model (office_glass: A a window bay's panes, B a shot-out one's shards, C the
// glass door's).
class SurvGlassPane : Actor
{
	Default
	{
		RenderStyle "Translucent";
		Alpha 0.2;
		Radius 8;
		Height 8;
		RenderRadius 160;
		+NOINTERACTION
		+NOGRAVITY
		+NOBLOCKMAP
		+NOTONAUTOMAP
	}
	States
	{
	Spawn:
		SVOX A -1;
		Stop;
	Broken:
		SVOX B -1;
		Stop;
	Door:
		SVOX C -1;
		Stop;
	}
}

// One bay, 128 wide, of OFFICE's slanted window wall: from the sill (its position, facing the room) it leans in over the
// room up to the ceiling, 112 in and 136 up (props_exact WINDOW_RUN / _RISE; the map's sloped sky ceiling lies just
// behind it). Drawing only: that ceiling is the collision. arg0: 0 plain, 1 its roller blind half down, 2 shot out.
class SurvOfficeWindow : Actor
{
	Default
	{
		Radius 8;
		Height 8;
		RenderRadius 160;
		+NOINTERACTION
		+NOGRAVITY
		+NOBLOCKMAP
		+NOTONAUTOMAP
	}
	States
	{
	Spawn:
		SVOW A -1;
		Stop;
	Blind:
		SVOW B -1;
		Stop;
	Broken:
		SVOW C -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		if (args[0] == 1) SetStateLabel("Blind");
		if (args[0] == 2) SetStateLabel("Broken");
		let glass = Spawn("SurvGlassPane", pos);
		if (!glass) return;
		glass.angle = angle;
		if (args[0] == 2) glass.SetStateLabel("Broken");
	}
}

// The planks boarding up OFFICE's blocked double doors from their other side (props_exact.py door_planks): across the whole
// doorway, floor to ceiling. Drawing only: the doors never open. It stands at the middle of the doors' line, facing out
// through them; the planks lie behind it.
class SurvDoorPlanks : Actor
{
	Default
	{
		Radius 8;
		Height 8;
		RenderRadius 160;
		+NOINTERACTION
		+NOGRAVITY
		+NOBLOCKMAP
		+NOTONAUTOMAP
	}
	States
	{
	Spawn:
		SVYP A -1;
		Stop;
	}
}
