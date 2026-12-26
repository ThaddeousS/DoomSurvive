// The rift: the alternate facility behind ATRIUM's big portal, abandoned for years and always at midnight.
// Its maps (the pool a run is picked from: LevelNum POOL_FIRST..) are pieced together from room templates by
// tools/build/build_rift.py (tools/build/rift_rooms.txt). Every map has one theme, in its name: RIFT + the theme + a digit
// (RIFTLAB1: the laboratories, RIFTBAS1: the basement garage, RIFTOFF1: the offices, RIFTSEC1: the security offices); a run picks a theme at random, then one of its maps. Monsters are placed in them like an ordinary level's
// (no waves: waves.txt no_waves).
//
// A run: the gate picks a map (SurvRiftState.PickMap, runs + 1). On its load the director (SurvRiftDirector) sees a new run
// and fills the map afresh from its blueprint (SurvRiftMap: everything the map placed, recorded on its first load): monsters
// (some left out, each re-picked from waves.txt by its tier), floor pickups (re-rolled from loot.txt rift_floor) and props
// (whole again, containers unsearched). Then the run's objective: SPECIMENS = collect `need` specimens (SurvSpecimen, put on
// that many of the map's SPECIMEN spots), and the way out is a home gate at the EXIT spot.
// Willard's run (WantsSpecimen: he has asked for one, the objective 'willard_specimen', and nobody carries any): one specimen,
// and the gate opens only once it is found. Other runs still have it open from the start (StartObjective).
//
// The clock: while a rift map is loaded, SurvClock.TotalSeconds() reads midnight (FrozenSeconds) and SurvDayNight
// doesn't advance it, so no time passes outside meanwhile: back in the facility it goes on from where it was.
// Hunger, thirst and stamina run as anywhere (they don't follow the clock).

class SurvRift
{
	const POOL_FIRST = 110;		// MAPINFO LevelNum of the first rift map; the pool is every map from here up to POOL_MAX
	const POOL_MAX = 30;
	const HOME_LEVELNUM = 104;	// ATRIUM, where the gate is
	const HOME_START = 2;		// its player start in front of the gate
	const RIFT_START = 1;		// a rift map's player start in its arrival room (0 is the same spot, for +map)

	static clearscope bool IsRiftMap(String map) { return map.Left(4) ~== "RIFT"; }
	static clearscope bool InRift() { return IsRiftMap(level.MapName); }
	// A rift map's theme: its name between RIFT and the last character (RIFTLAB1 -> LAB).
	static clearscope String ThemeOf(String map) { return map.Mid(4, max(map.Length() - 5, 0)).MakeUpper(); }

	// Midnight, for a clock that really reads `real` seconds: the coming one from noon on, the one just gone before.
	static clearscope double FrozenSeconds(double real)
	{
		double day = SurvClock.SECONDS_PER_DAY;
		double midnight = floor(real / day) * day;
		return real - midnight >= day / 2 ? midnight + day : midnight;
	}

	// The rift maps MAPINFO has (LevelNum POOL_FIRST ..).
	static void Pool(out Array<String> maps)
	{
		maps.Clear();
		for (int n = POOL_FIRST; n < POOL_FIRST + POOL_MAX; n++)
		{
			let info = LevelInfo.FindLevelByNum(n);
			if (info) maps.Push(info.MapName);
		}
	}
}

// What the rift remembers across maps (STAT_STATIC: saved, kept through the hub): the last map a run went to, so the
// next one is another, and the run under way.
class SurvRiftState : Thinker
{
	enum EObjective { OBJ_SPECIMENS }

	String lastMap;
	int runs;				// runs started; a map filled for an older run is filled again
	bool active;			// a run under way (until the players are back out)
	int objective;			// OBJ_*
	int need;				// SPECIMENS: how many
	int baseline;			// specimens the players carried as the run began (from earlier runs)
	int got;				// collected this run
	bool exitOpen;

	static clearscope SurvRiftState Find()
	{
		let it = ThinkerIterator.Create("SurvRiftState", STAT_STATIC);
		return SurvRiftState(it.Next());
	}

	static SurvRiftState Get()
	{
		let it = ThinkerIterator.Create("SurvRiftState", STAT_STATIC);
		let s = SurvRiftState(it.Next());
		if (!s)
		{
			s = new("SurvRiftState");
			s.ChangeStatNum(STAT_STATIC);
		}
		return s;
	}

	// A rift map for the next run: a theme at random (each as likely, however many maps it has), then one of its maps,
	// not the last one if the theme has another.
	String PickMap()
	{
		Array<String> pool, themes, maps;
		SurvRift.Pool(pool);
		if (!pool.Size()) return "";
		for (int i = 0; i < pool.Size(); i++)
		{
			String th = SurvRift.ThemeOf(pool[i]);
			if (themes.Find(th) == themes.Size()) themes.Push(th);
		}
		String theme = themes[Random[SurvRift](0, themes.Size() - 1)];
		for (int i = 0; i < pool.Size(); i++) if (SurvRift.ThemeOf(pool[i]) == theme) maps.Push(pool[i]);
		if (maps.Size() > 1)
		{
			for (int i = 0; i < maps.Size(); i++) if (maps[i] ~== lastMap) { maps.Delete(i); break; }
		}
		lastMap = maps[Random[SurvRift](0, maps.Size() - 1)];
		runs++;
		return lastMap;
	}
}

// SurvRiftGate (ednum 20228): the big standing rift a player steps through, the monsters' portal (SurvPortal, standing,
// SCALE: about 1.8 times a creature's) kept open for good. arg0 0 = into the rift (ATRIUM's vault room): a run in one of
// the pool's maps (SurvRiftState.PickMap) at its arrival; arg0 HOME = back to ATRIUM's player start HOME_START (a rift
// map's EXIT spot gets one: SurvRiftSpot). Walking into it (within ENTER_RADIUS of its middle) or using it: the player
// is held, the screen goes red (ENTER_TICS) and the map changes.
class SurvRiftGate : SurvDeadFixture
{
	const HOME = 1;
	const SCALE = 0.55;		// SurvPortal upright: 225 px x 0.55 x 1.2 = 148 units high, 88 wide
	const ENTER_RADIUS = 30;
	const ENTER_TICS = 24;

	SurvPortal look;
	int entering;			// tics left of someone going through; 0 = nobody

	Default
	{
		Tag "Rift";
		Radius 32;
		Height 140;
		-SOLID
		SurvDeadFixture.Prompt "Enter the Rift";
	}
	States
	{
	Spawn:
		TNT1 A -1;
		Stop;
	}

	bool GoesHome() const { return args[0] == HOME; }

	override String GetPrompt() const { return args[0] == HOME ? "Return to the Facility" : "Enter the Rift"; }

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		SetZ(floorz);
		look = SurvPortal.Make(SurvPortal.SURF_STAND, pos, angle, SCALE);
		if (look) look.idleLeft = -1;		// open for good
	}

	// Its portal goes with it: a new run's Clear() takes the last run's home gate away, and the portal left standing
	// at the exit spot looked like a way out that did nothing.
	override void OnDestroy()
	{
		if (look) look.Destroy();
		Super.OnDestroy();
	}

	override void Tick()
	{
		Super.Tick();
		if (bDestroyed) return;
		if (entering > 0)
		{
			if (--entering == 0) Travel();
			return;
		}
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i] || !players[i].mo || players[i].health <= 0) continue;
			let mo = players[i].mo;
			if (Distance2D(mo) < ENTER_RADIUS + mo.radius && abs(mo.pos.z - pos.z) < 24)
			{
				Enter(mo);
				return;
			}
		}
	}

	override bool Used(Actor user)
	{
		if (!SurvivorPlayer(user) || entering > 0) return false;
		Enter(user);
		return true;
	}

	// Someone goes through: everyone is held, a red flash, then the map changes (it takes every player along).
	void Enter(Actor who)
	{
		entering = ENTER_TICS;
		A_StartSound("surv/portalclose", CHAN_VOICE, CHANF_OVERLAP);
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i] || !players[i].mo) continue;
			players[i].cheats |= CF_TOTALLYFROZEN;
			players[i].mo.A_SetBlend("d8180c", 0.9, ENTER_TICS + 10);
		}
	}

	void Travel()
	{
		for (int i = 0; i < MAXPLAYERS; i++) if (playeringame[i]) players[i].cheats &= ~CF_TOTALLYFROZEN;
		if (GoesHome())
		{
			let info = LevelInfo.FindLevelByNum(SurvRift.HOME_LEVELNUM);
			if (info) level.ChangeLevel(info.MapName, SurvRift.HOME_START, CHANGELEVEL_NOINTERMISSION);
			return;
		}
		String map = SurvRiftState.Get().PickMap();
		if (map == "")
		{
			Console.Printf("SurvRiftGate: no rift maps (MAPINFO LevelNum %d+)", SurvRift.POOL_FIRST);
			return;
		}
		level.ChangeLevel(map, SurvRift.RIFT_START, CHANGELEVEL_NOINTERMISSION);
	}
}

// SurvRiftSpot (ednum 20227): a spot a run fills in. arg0 = kind: SPECIMEN = where a specimen may lie ("collect
// specimens before escaping"), EXIT = where the way back out opens (the director spawns a home gate there). Invisible, touches nothing.
class SurvRiftSpot : Actor
{
	enum EKind
	{
		SPECIMEN = 0,
		EXIT = 1,
	}

	Default
	{
		+NOINTERACTION
		+NOBLOCKMAP
		+NOGRAVITY
		+DONTSPLASH
		RenderStyle "None";
	}
	States
	{
	Spawn:
		TNT1 A -1;
		Stop;
	}

	int Kind() const { return args[0]; }
}

// A specimen: what the facility was studying, sealed in a jar of preservative (make_props.py specimen_jar). The rift's
// SPECIMENS objective puts them on SPECIMEN spots; a faint green glow (GLDEFS) shows them in the dark rooms. Kept after
// the run; Willard takes the first (dialogue.txt, node specimen).
class SurvSpecimen : SurvResource
{
	Default
	{
		Tag "Specimen";
		Inventory.Icon "SVSJICON";
		Inventory.PickupMessage "Picked up a specimen.";
		SurvResource.StackSize 5;
		SurvResource.Desc "A sealed jar of preservative with a lump of tissue in it. Whatever the facility was studying, it came from here.";
	}
	States
	{
	Spawn:
		SVSJ A -1;
		Stop;
	}
}

// What a rift map placed, recorded on its first load (its things come from here on every run), and what the director
// spawned for the run it was last filled for. A plain thinker: saved with the map, kept by the hub.
class SurvRiftMap : Thinker
{
	enum EKind { K_MONSTER, K_ITEM, K_PROP }

	int filledRun;
	Array<String> cls;
	Array<int> kind;
	Array<double> x, y, z, ang;
	Array<int> arg0, arg1, arg2;
	Array<Actor> spawned;

	static SurvRiftMap Get()
	{
		let it = ThinkerIterator.Create("SurvRiftMap");
		return SurvRiftMap(it.Next());
	}

	// What a run refills (-1 = not ours to touch: players, doors, lamps, portals, spots, gates).
	static int KindOf(Actor a)
	{
		if (a.player) return -1;
		if (a.bIsMonster) return K_MONSTER;
		if (a is 'Inventory') return Inventory(a).owner ? -1 : K_ITEM;
		if ((a is 'SurvProp' && !(a is 'SurvDeadFixture')) || a is 'SurvContainer' || a is 'SurvBarrel' || a is 'SurvWallPipe')
			return K_PROP;					// barrels blow up, pipes are salvaged: back each run
		return -1;
	}

	// The first load: every thing the map placed goes into the blueprint and away (the run spawns it again).
	static SurvRiftMap Record()
	{
		let m = new("SurvRiftMap");
		Array<Actor> placed;
		let it = ThinkerIterator.Create("Actor");
		Actor a;
		while (a = Actor(it.Next()))
		{
			int k = KindOf(a);
			if (k < 0) continue;
			m.cls.Push(a.GetClassName());
			m.kind.Push(k);
			m.x.Push(a.pos.x);
			m.y.Push(a.pos.y);
			m.z.Push(a.pos.z);
			m.ang.Push(a.angle);
			m.arg0.Push(a.args[0]);
			m.arg1.Push(a.args[1]);
			m.arg2.Push(a.args[2]);
			placed.Push(a);
		}
		for (int i = 0; i < placed.Size(); i++)
		{
			placed[i].ClearCounters();
			placed[i].Destroy();
		}
		return m;
	}
}

// The run director: fills a rift map for each new run, sets the run's objective, follows it and opens the way out.
class SurvRiftDirector : EventHandler
{
	const MONSTER_KEEP = 0.8;			// a blueprint monster comes back this often (+ MONSTER_SKILL per skill step)
	const MONSTER_SKILL = 0.04;
	const CHECK_TICS = 8;				// how often the objective is looked at
	static const int NEED_WEIGHTS[] = { 30, 30, 25, 15 };	// specimens wanted: 1, 2, 3, 4 (no more than the map's spots)

	override void WorldLoaded(WorldEvent e)
	{
		if (e.IsSaveGame) return;
		let rs = SurvRiftState.Get();
		if (!SurvRift.InRift())
		{
			rs.active = false;		// back out (or never in)
			return;
		}
		let m = SurvRiftMap.Get();
		if (!m) m = SurvRiftMap.Record();
		if (rs.runs == 0) rs.runs = 1;	// started on the map directly (+map RIFTLAB1): a run of its own
		if (m.filledRun == rs.runs && rs.active) return;
		m.filledRun = rs.runs;
		Clear(m);
		Fill(m);
		StartObjective(m, rs);
	}

	// The last run's things away: what it spawned, every monster and every pickup on the floor, the way out.
	void Clear(SurvRiftMap m)
	{
		for (int i = 0; i < m.spawned.Size(); i++)
		{
			if (!m.spawned[i]) continue;
			m.spawned[i].ClearCounters();
			m.spawned[i].Destroy();
		}
		m.spawned.Clear();
		Array<Actor> gone;
		let it = ThinkerIterator.Create("Actor");
		Actor a;
		while (a = Actor(it.Next()))
		{
			if (a.player) continue;
			if (a.bIsMonster || (a is 'Inventory' && !Inventory(a).owner) || a is 'SurvRiftGate' || a is 'SurvAcidPuddle') gone.Push(a);
		}
		for (int i = 0; i < gone.Size(); i++)
		{
			if (!gone[i]) continue;
			gone[i].ClearCounters();
			gone[i].Destroy();
		}
	}

	void Fill(SurvRiftMap m)
	{
		let data = SurvData.Get();
		double keep = MONSTER_KEEP + MONSTER_SKILL * G_SkillPropertyInt(SKILLP_ACSReturn);
		for (int i = 0; i < m.cls.Size(); i++)
		{
			class<Actor> cls = m.cls[i];
			if (!cls) continue;
			int amount = 1;
			if (m.kind[i] == SurvRiftMap.K_MONSTER)
			{
				if (FRandom[SurvRift](0, 1) >= keep) continue;
				int tier = TierOf(data, cls);
				if (data && tier > 0)
				{
					class<Actor> pick = data.PickWaveMonster(tier - 1);
					if (pick) cls = pick;
				}
			}
			else if (m.kind[i] == SurvRiftMap.K_ITEM)
			{
				if (!data) continue;
				Array<class<Inventory> > items;
				Array<int> amounts;
				data.RollLoot('rift_floor', items, amounts);
				if (!items.Size() || !items[0]) continue;
				cls = items[0];
				amount = amounts[0];
			}
			let a = Put(m, cls, i);
			if (a && m.kind[i] == SurvRiftMap.K_MONSTER && !a.TestMobjLocation())
			{
				m.spawned.Pop();				// a bigger one than the spot holds: the map's own instead
				a.ClearCounters();
				a.Destroy();
				a = Put(m, m.cls[i], i);
			}
			if (a && amount > 1 && a is 'Inventory') Inventory(a).Amount = amount;
		}
	}

	Actor Put(SurvRiftMap m, class<Actor> cls, int i)
	{
		let a = Actor.Spawn(cls, (m.x[i], m.y[i], m.z[i]), ALLOW_REPLACE);
		if (!a) return null;
		a.angle = m.ang[i];
		a.args[0] = m.arg0[i];
		a.args[1] = m.arg1[i];
		a.args[2] = m.arg2[i];
		m.spawned.Push(a);
		return a;
	}

	static int TierOf(SurvData data, class<Actor> cls)
	{
		if (!data) return 0;
		for (int i = 0; i < data.waveMonsters.Size(); i++) if (data.waveMonsters[i].cls == cls) return data.waveMonsters[i].tier;
		return 0;
	}

	// Willard has asked for a specimen and nobody carries one yet: this run is for it.
	static bool WantsSpecimen()
	{
		return SurvObjectives.IsGiven('willard_specimen') && !SurvObjectives.IsDone('willard_specimen') && Carried() == 0;
	}

	// SPECIMENS (the only objective so far): 1-4 specimens on random SPECIMEN spots.
	void StartObjective(SurvRiftMap m, SurvRiftState rs)
	{
		Array<Actor> spots;
		let it = ThinkerIterator.Create("SurvRiftSpot");
		SurvRiftSpot spot;
		while (spot = SurvRiftSpot(it.Next())) if (spot.Kind() == SurvRiftSpot.SPECIMEN) spots.Push(spot);
		rs.active = true;
		rs.objective = SurvRiftState.OBJ_SPECIMENS;
		rs.exitOpen = false;
		rs.got = 0;
		rs.baseline = Carried();
		int total = 0;
		for (int i = 0; i < NEED_WEIGHTS.Size(); i++) total += NEED_WEIGHTS[i];
		int r = Random[SurvRift](1, total);
		rs.need = 1;
		for (int i = 0; i < NEED_WEIGHTS.Size(); i++)
		{
			r -= NEED_WEIGHTS[i];
			if (r <= 0) { rs.need = i + 1; break; }
		}
		rs.need = clamp(rs.need, 1, max(spots.Size(), 1));
		bool shut = WantsSpecimen(), placed = false;
		if (shut) rs.need = 1;
		for (int i = 0; i < rs.need && spots.Size(); i++)
		{
			int k = Random[SurvRift](0, spots.Size() - 1);
			let jar = Actor.Spawn("SurvSpecimen", spots[k].pos, NO_REPLACE);
			if (jar)
			{
				m.spawned.Push(jar);
				placed = true;
			}
			spots.Delete(k);
		}
		SurvObjectives.Reset('rift_specimens');
		SurvObjectives.SetVar('rift_specimens', "specimens", Count(rs.need));
		SurvObjectives.SetVar('rift_specimens', "got", String.Format("%d of %d", 0, rs.need));
		SurvObjectives.Give(AnyPlayer(), 'rift_specimens');
		// FOR TESTING (until the objectives are developed further) the way out stands open from the start, so a rift map can be
		// left at once; not on Willard's run, where OpenExit opens it (without a specimen to find it would never open)
		if (!shut || !placed) SpawnExit(m);
		Tell(shut ? "Find a specimen for Dr. Willard. There is no way out until you do."
			: String.Format("Find %s somewhere in here, then get out.", Count(rs.need)));
	}

	// The home gate at the EXIT spot.
	static void SpawnExit(SurvRiftMap m)
	{
		let it = ThinkerIterator.Create("SurvRiftSpot");
		SurvRiftSpot spot;
		while (spot = SurvRiftSpot(it.Next()))
		{
			if (spot.Kind() != SurvRiftSpot.EXIT) continue;
			let gate = SurvRiftGate(Actor.Spawn("SurvRiftGate", spot.pos, NO_REPLACE));
			if (!gate) return;
			gate.angle = spot.angle;
			gate.args[0] = SurvRiftGate.HOME;
			m.spawned.Push(gate);
			return;
		}
	}

	override void WorldTick()
	{
		if (level.maptime % CHECK_TICS || !SurvRift.InRift()) return;
		let rs = SurvRiftState.Find();
		if (!rs || !rs.active || rs.exitOpen) return;
		int got = clamp(Carried() - rs.baseline, 0, rs.need);
		if (got == rs.got) return;
		rs.got = got;
		SurvObjectives.SetVar('rift_specimens', "got", String.Format("%d of %d", got, rs.need));
		if (got < rs.need) Tell(String.Format("Specimens: %d of %d.", got, rs.need));
		else OpenExit(rs);
	}

	// The objective done: the way out opens, unless it stands open already.
	void OpenExit(SurvRiftState rs)
	{
		rs.exitOpen = true;
		bool home = false;
		let it = ThinkerIterator.Create("SurvRiftGate");
		SurvRiftGate g;
		while (g = SurvRiftGate(it.Next())) if (g.GoesHome()) home = true;
		let m = SurvRiftMap.Get();
		if (!home && m) SpawnExit(m);
		SurvObjectives.Complete(AnyPlayer(), 'rift_specimens');
		if (!home) Tell("You have the specimen. The way out has opened.");
		else Tell("You have them all. Time to get out.");
	}

	static String Count(int n) { return n == 1 ? "1 specimen" : String.Format("%d specimens", n); }

	// Specimens all players carry.
	static int Carried()
	{
		int n = 0;
		for (int i = 0; i < MAXPLAYERS; i++)
			if (playeringame[i] && players[i].mo) n += players[i].mo.CountInv("SurvSpecimen");
		return n;
	}

	static SurvivorPlayer AnyPlayer()
	{
		for (int i = 0; i < MAXPLAYERS; i++) if (playeringame[i] && SurvivorPlayer(players[i].mo)) return SurvivorPlayer(players[i].mo);
		return null;
	}

	static void Tell(String msg)
	{
		for (int i = 0; i < MAXPLAYERS; i++) if (playeringame[i] && SurvivorPlayer(players[i].mo)) SurvivorPlayer(players[i].mo).Notify(msg);
	}
}
