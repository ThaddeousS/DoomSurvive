// Night demon waves. Demons only come at night (SurvClock.IsNight: 7 PM - 2 AM): waves come through
// portals (SurvPortal, portal.zs) at random valid spots away from the players. At dawn
// portals open under every wave demon and take it away again, and the bodies of those killed in the night go with them.
// How many come, how often and how big they are are the map's own waves.txt settings
// (enemies_per_wave, enemy_wave_inter, enemy_type_mult), raised by the skill; the numbers
// and the demon pool are in waves.txt (parsed by SurvData).

// Marks a demon that came with a night wave, so dawn knows what to send away.
class SurvNightSpawn : Inventory
{
	Default
	{
		Inventory.MaxAmount 1;
		+INVENTORY.UNDROPPABLE
		+INVENTORY.UNTOSSABLE
	}
}

// Runs each map's night schedule, brings monsters through portals near players,
// and sends every wave-spawned monster (including its corpse) away at dawn.
class SurvWaves : EventHandler
{
	const SPOT_TRIES = 64;		// random points tried per demon, per search phase
	const VIEW_CONE = 50;		// degrees either side of where the player looks (first tries)
	const PICKED_SLACK = 48;	// a spot at the picked distance may be this much further out

	double pickedDistance;		// this wave's next monster comes in about this far out (SpawnWave)
	const WALL_CHANCE = 0.35;	// share of arrivals that try a wall portal
	const WALL_REACH = 160;		// how far from the spot a wall may be
	const CEILING_PORTAL_MAX = 320;	// floaters come out of ceilings no higher than this

	SurvClock clock;
	bool wasNight;
	int nextWave;			// level.time of the next wave while it's night
	int announcedNight;		// last night whose first wave was announced
	double minX, minY, maxX, maxY;	// map bounds, for picking random points
	bool off;			// waves.txt no_waves: this map never gets demons

	// Load the map's wave setting and bounds; preserve scheduled state from saves,
	// otherwise start immediately if this map is entered during the night.
	override void WorldLoaded(WorldEvent e)
	{
		clock = SurvClock.GetOrCreate();
		let data = SurvData.Get();
		off = data && data.WavesOff(level.MapName);
		FindBounds();
		if (e.IsSaveGame) return;	// fields come from the save

		// New map, or back to a hub map: start fresh for the current time of day.
		// Walking in at night, the first wave comes at once (on the first tick, once the
		// player is in place); night falling inside a map gives first_wave seconds' grace.
		wasNight = clock.IsNight();
		if (wasNight) nextWave = level.time;
		else SendHome();
	}

	// Track night transitions, schedule waves, and dispatch each wave when due.
	override void WorldTick()
	{
		if (!clock || off || SurvMarineScene.Stopped()) return;
		bool night = clock.IsNight();
		if (night != wasNight)
		{
			wasNight = night;
			if (night) ScheduleFirstWave();
			else SendHome();
		}
		if (!night || level.time < nextWave) return;

		let data = SurvData.Get();
		if (!data) return;
		nextWave = level.time + data.WaveInterval(level.MapName) * TICRATE;
		SpawnWave(data);
	}

	// Dev console command "spawn_enemy <name> [amount]" (KEYCONF alias -> netevent surv_spawn_enemy:<name> <amount>):
	// brings that many in at once, by day too, the way a wave does (TeleportIn: through portals, around the player, in
	// view first). They carry SurvNightSpawn, so the next dawn takes them like any wave's. Off in the package (dev only).
	// name: a short name (ENEMY_NAMES: shambler, limper, stalker, zombie = one of the three at random, bloater, charger,
	// hound, spider, vulture, bear) or any monster class name (Cacodemon, SurvZombieBloater, ...); none or unknown: lists the names.
	static const String ENEMY_NAMES[] = {
		"shambler", "SurvZombieShambler", "limper", "SurvZombieLimper", "stalker", "SurvZombieStalker",
		"bloater", "SurvZombieBloater", "charger", "SurvZombieCharger", "spider", "SurvSpider", "hound", "SurvHound",
		"vulture", "SurvVulture", "bear", "SurvBear" };
	const SPAWN_MAX = 50;
	const SPAWN_STEP = 48;		// each next one this much further out, like a wave's

	// Handle the dev-only spawn_enemy command, validating its name and amount
	// before spawning monsters through the same portal path as regular waves.
	override void NetworkProcess(ConsoleEvent e)
	{
		String key = "surv_spawn_enemy:";
		if (e.Name.Left(key.Length()) != key) return;
		if (SurvBuild.IsStandalone()) return;		// dev only: not in the package
		String what = e.Name.Mid(key.Length());
		int amount = clamp(e.Args[0] > 0 ? e.Args[0] : 1, 1, SPAWN_MAX);
		let data = SurvData.Get();
		if (!data) return;
		class<Actor> cls = EnemyClass(what);
		if (!cls && !(what ~== "zombie"))
		{
			String names = "";
			for (int i = 0; i < ENEMY_NAMES.Size(); i += 2) names = names .. ENEMY_NAMES[i] .. ", ";
			for (int i = 0; i < data.waveMonsters.Size(); i++)
			{
				let c = data.waveMonsters[i].cls;
				if (!c) continue;
				String cn = c.GetClassName();
				bool aliased = false;
				for (int k = 1; k < ENEMY_NAMES.Size(); k += 2) if (cn ~== ENEMY_NAMES[k]) aliased = true;
				if (!aliased) names = names .. cn .. ", ";
			}
			Console.Printf("Usage: spawn_enemy <name> [amount 1-%d]. %s%s", SPAWN_MAX,
				what.Length() ? String.Format("No enemy called '%s'. ", what) : "", "Names: " .. names .. "zombie (any of the three), or any monster class.");
			return;
		}
		int spawned = 0;
		for (int i = 0; i < amount; i++)
		{
			class<Actor> c = cls;
			if (!c) c = ENEMY_NAMES[random[SurvWave](0, 2) * 2 + 1];
			let mo = TeleportIn(c, data.minDistance, data.maxDistance, data.minDistance + i * SPAWN_STEP);
			if (mo) spawned++;
		}
		Console.Printf("Spawned %d of %d %s%s.", spawned, amount, what, spawned < amount ? " (no room for the rest)" : "");
	}

	// A short name (ENEMY_NAMES) or a monster class name; null if neither.
	class<Actor> EnemyClass(String what)
	{
		for (int i = 0; i < ENEMY_NAMES.Size(); i += 2)
			if (what ~== ENEMY_NAMES[i]) return ENEMY_NAMES[i + 1];
		class<Actor> c = what;
		if (c && GetDefaultByType(c).bIsMonster) return c;
		return null;
	}

	// Test keys (SurvDayNight's surv_night / surv_day): act at once instead of
	// waiting for the first wave, and report what happened.
	void ForceNight()
	{
		wasNight = true;
		if (off) { Console.Printf("Test: no demon waves on this map (waves.txt no_waves)."); return; }
		let data = SurvData.Get();
		if (!data) return;
		String m = level.MapName;
		nextWave = level.time + data.WaveInterval(m) * TICRATE;
		int came = SpawnWave(data);
		Console.Printf("Test: skill +%d%% (type mult +%.2f): %d per wave, type mult %.2f, every %d s; %d demon%s came.",
			int(data.SkillFactor() * 100), data.skillTypeStep * data.DifficultyIndex(), data.EnemiesPerWave(m), data.EnemyTypeMult(m), data.WaveInterval(m),
			came, came == 1 ? "" : "s");
	}

	// Re-schedule the next wave when set_difficulty changes live wave scaling at night.
	void DifficultyChanged()
	{
		if (!clock || !clock.IsNight() || off) return;
		let data = SurvData.Get();
		if (data) nextWave = level.time + data.WaveInterval(level.MapName) * TICRATE;
	}

	// Test helper for ending the night immediately and sending its wave monsters home.
	void ForceDay()
	{
		wasNight = false;
		int left = SendHome();
		Console.Printf("Test: %d demon%s teleported out.", left, left == 1 ? "" : "s");
	}

	// Give the configured grace period before the first wave when night begins in-map.
	void ScheduleFirstWave()
	{
		let data = SurvData.Get();
		int secs = data ? data.firstWave : 20;
		nextWave = level.time + max(secs, 1) * TICRATE;
	}

	// Cache the map's vertex bounds for TeleportIn's final, map-wide spot search.
	void FindBounds()
	{
		minX = minY = double.max;
		maxX = maxY = -double.max;
		for (int i = 0; i < level.Vertexes.Size(); i++)
		{
			let p = level.Vertexes[i].p;
			minX = min(minX, p.x);
			minY = min(minY, p.y);
			maxX = max(maxX, p.x);
			maxY = max(maxY, p.y);
		}
	}

	// Returns how many demons came.
	int SpawnWave(SurvData data)
	{
		int alive = 0;
		let it = ThinkerIterator.Create("Actor", Thinker.STAT_DEFAULT);
		Actor a;
		while ((a = Actor(it.Next())) != null)
		{
			if (a.bIsMonster && a.health > 0 && !a.bFriendly) alive++;
		}
		int count = min(data.EnemiesPerWave(level.MapName), data.maxAlive - alive);
		double typeMult = data.EnemyTypeMult(level.MapName);

		// the picked distance: the first comes in at min_distance, each next one a random
		// distance_step further out, up to max_distance
		pickedDistance = data.minDistance;
		int spawned = 0;
		Array<Actor> came;
		for (int i = 0; i < count; i++)
		{
			class<Actor> cls = data.PickWaveMonster(typeMult);
			let mo = cls ? TeleportIn(cls, data.minDistance, data.maxDistance, pickedDistance) : null;
			if (mo)
			{
				spawned++;
				came.Push(mo);
			}
			pickedDistance = min(data.maxDistance, pickedDistance + Random[SurvWave](data.stepMin, data.stepMax));
		}

		SurvMarineScene.WaveCame(came);		// LOBBY's first: the seated marine's cutscene

		int night = clock.NightNumber();
		if (spawned > 0 && announcedNight != night)
		{
			announcedNight = night;
			Console.Printf("\cgYou hear something teleport in...");
		}
		return spawned;
	}

	// Spawns a demon at a point that is inside the map, has room for it, isn't a damaging
	// floor, and is at least minDist from every player. So the player sees them come in,
	// spots are tried around a random player first: at about `picked` from them (the wave's
	// picked distance, between minDist and maxDist), then anywhere between minDist and
	// maxDist; each of those in front of them and in their sight, then anywhere in sight,
	// then out of sight. Only then anywhere in the map (a small room far from open floor).
	Actor TeleportIn(class<Actor> cls, double minDist, double maxDist, double picked)
	{
		Actor near = RandomPlayer();
		if (near && maxDist > minDist)
		{
			picked = clamp(picked, minDist, maxDist);
			for (int phase = 0; phase < 6; phase++)
			{
				bool atPicked = phase < 3;
				int view = phase % 3;		// 0 in front + in sight, 1 in sight, 2 anywhere
				for (int t = 0; t < SPOT_TRIES; t++)
				{
					// a random point at that distance; in front: within VIEW_CONE of where they look
					double ang = view == 0 ? near.angle + FRandom[SurvWave](-VIEW_CONE, VIEW_CONE) : FRandom[SurvWave](0, 360);
					double dist = atPicked ? FRandom[SurvWave](picked, min(maxDist, picked + PICKED_SLACK)) : FRandom[SurvWave](minDist, maxDist);
					Vector2 xy = near.pos.xy + Actor.AngleToVector(ang, dist);
					let mo = TrySpot(cls, xy, minDist, view < 2 ? near : null);
					if (mo) return mo;
				}
			}
		}
		for (int t = 0; t < SPOT_TRIES; t++)
		{
			Vector2 xy = (FRandom[SurvWave](minX, maxX), FRandom[SurvWave](minY, maxY));
			let mo = TrySpot(cls, xy, minDist, null);
			if (mo) return mo;
		}
		return null;
	}

	// The demon at xy if the spot is good (and in watcher's sight, if given), else null.
	Actor TrySpot(class<Actor> cls, Vector2 xy, double minDist, Actor watcher)
	{
		let def = GetDefaultByType(cls);
		Sector sec = level.PointInSector(xy);
		if (!sec || sec.damageamount > 0) return null;
		if (sec.GetUDMFInt("user_nospawn")) return null;	// e.g. 3D floor control sectors
		double floorZ, ceilZ;
		[floorZ, ceilZ] = StoreyAt(sec, xy, def.height);
		if (ceilZ - floorZ < def.height) return null;		// closed door, low ceiling
		Vector3 pos = (xy, floorZ);
		if (!level.IsPointInLevel(pos)) return null;		// in the void between rooms
		if (SurvSunLamp.Shields(pos)) return null;		// a sun lamp's room
		if (SurvVaultDoor.LockedIn(pos)) return null;
		if (SurvSwingDoor.LockedIn(pos)) return null;	// it couldn't get out
		if (NearPlayer(pos, minDist)) return null;

		let mo = Actor.Spawn(cls, pos, ALLOW_REPLACE);
		if (!mo) return null;
		if (!mo.TestMobjLocation() || (watcher && !watcher.CheckSight(mo, SF_IGNOREVISIBILITY)))
		{
			mo.ClearCounters();	// overlaps a wall or another actor, or out of sight
			mo.Destroy();
			return null;
		}
		mo.angle = FRandom[SurvWave](0, 360);
		if (!ArriveByPortal(mo))	// held till the portal is open, then awakened
		{
			mo.ClearCounters();	// no level floor for its portal
			mo.Destroy();
			return null;
		}
		mo.GiveInventory("SurvNightSpawn", 1);
		return mo;
	}

	const SAME_STOREY = 0.75;		// share of tries on the storey a player is on, where a map has several

	// The floor and ceiling of a storey at xy: the sector's own, or where 3D floors stack storeys over it (ATRIUM's
	// galleries) mostly the one a player is on, otherwise any.
	static double, double StoreyAt(Sector sec, Vector2 xy, double tall)
	{
		double lo = sec.floorplane.ZatPoint(xy);
		double hi = sec.ceilingplane.ZatPoint(xy);
		if (!sec.Get3DFloorCount()) return lo, hi;
		double probe = FRandom[SurvWave](lo, hi);
		let near = RandomPlayer();
		if (near && FRandom[SurvWave](0, 1) < SAME_STOREY) probe = clamp(near.floorz + 24, lo, hi);
		double fl = sec.NextLowestFloorAt(xy.x, xy.y, probe);
		double ce = sec.NextHighestCeilingAt(xy.x, xy.y, fl, fl + tall);
		return fl, ce;
	}

	// Return a random living player pawn, or null if no living player is present.
	static Actor RandomPlayer()
	{
		Array<Actor> list;
		for (int i = 0; i < MAXPLAYERS; i++)
			if (playeringame[i] && players[i].mo && players[i].mo.health > 0) list.Push(players[i].mo);
		return list.Size() ? list[Random[SurvWave](0, list.Size() - 1)] : null;
	}

	// Wave demons arrive hunting: target the closest player and start chasing
	// right away, instead of idling until they see or hear someone.
	static void Awaken(Actor mo)
	{
		let prey = ClosestPlayer(mo);
		if (!prey) return;
		mo.target = prey;
		mo.LastHeard = prey;
		mo.bAmbush = false;
		mo.bInChase = false;
		if (mo.SeeState) mo.SetState(mo.SeeState);
	}

	// Dawn: every wave demon leaves through a portal, living or dead (a killed one keeps its
	// SurvNightSpawn tag, so its body goes too: no monster corpses by day).
	// Returns how many living ones left.
	int SendHome()
	{
		Array<Actor> leaving;
		let it = ThinkerIterator.Create("Actor", Thinker.STAT_DEFAULT);
		Actor a;
		while ((a = Actor(it.Next())) != null)
		{
			if (a.FindInventory("SurvNightSpawn")) leaving.Push(a);
		}
		int alive = 0;
		for (int i = 0; i < leaving.Size(); i++)
		{
			a = leaving[i];
			if (a.health > 0) alive++;
			a.TakeInventory("SurvNightSpawn", 1);	// the portal has it now: not sent twice
			LeaveByPortal(a);
		}
		return alive;
	}

	// A wave creature comes through a portal (SurvPortal.Bring): floaters out of a
	// low enough ceiling, some out of a wall close by, the rest out of the floor. False: the floor
	// there isn't level (steps, a ledge, a ramp), so no portal opens.
	static bool ArriveByPortal(Actor mo)
	{
		if (mo.bFloat && mo.ceilingz - mo.floorz <= CEILING_PORTAL_MAX)
		{
			mo.SetZ(mo.ceilingz - mo.height - 2);
			SurvPortal.Bring(mo, SurvPortal.SURF_CEILING, (mo.pos.xy, mo.ceilingz));
			return true;
		}
		if (FRandom[SurvWave](0, 1) < WALL_CHANCE && WallPortal(mo)) return true;
		if (!FloorPortalFits(mo)) return false;
		SurvPortal.Bring(mo, SurvPortal.SURF_FLOOR, (mo.pos.xy, mo.floorz));
		return true;
	}

	const LEVEL_POINTS = 24;	// directions the floor round a portal is checked in
	const STEP_OVER = 26;		// a wall lower than this is a step, not the end of the floor

	static bool FloorPortalFits(Actor mo)
	{
		return LevelAround(mo, SurvPortal.ScaleFor(SurvPortal.SURF_FLOOR, mo) * SurvPortal.FLAT_W * 0.5);
	}

	// Whether the floor round mo is level out to radius, or to the walls nearer than that: no step, ledge or ramp.
	static bool LevelAround(Actor mo, double radius)
	{
		for (int i = 0; i < LEVEL_POINTS; i++)
		{
			double ang = i * 360.0 / LEVEL_POINTS;
			FLineTraceData tr;
			double reach = radius;
			if (mo.LineTrace(ang, radius, 0, TRF_THRUACTORS, mo.floorz - mo.pos.z + STEP_OVER, 0, 0, tr)) reach = max(tr.Distance - 1, 0);
			for (int k = 1; k <= 3; k++)
			{
				Vector2 xy = mo.pos.xy + Actor.AngleToVector(ang, reach * k / 3);
				double z = level.PointInSector(xy).NextLowestFloorAt(xy.x, xy.y, mo.floorz + STEP_OVER);
				if (abs(z - mo.floorz) > 1) return false;
			}
		}
		return true;
	}

	// Looks for a solid wall within WALL_REACH in a random direction with room in front
	// of it for mo and a portal its size. Moves mo there (facing out) and opens the
	// portal flat on the wall. False (mo where it was) if there's none.
	static bool WallPortal(Actor mo)
	{
		FLineTraceData tr;
		double ang = FRandom[SurvWave](0, 360);
		if (!mo.LineTrace(ang, WALL_REACH, 0, TRF_THRUACTORS | TRF_BLOCKSELF, mo.height * 0.5, 0, 0, tr)) return false;
		if (tr.HitType != TRACE_HitWall || !tr.HitLine || (tr.HitLine.flags & Line.ML_TWOSIDED)) return false;

		Vector2 d = tr.HitLine.delta;
		Vector2 n = (d.y, -d.x).Unit();		// toward the line's front
		if (tr.LineSide == Line.back) n = -n;
		Vector2 spot = tr.HitLocation.xy + n * (mo.radius + 2);
		Sector sec = level.PointInSector(spot);
		if (!sec || sec.GetUDMFInt("user_nospawn")) return false;
		if (SurvSunLamp.Shields((spot, mo.pos.z))) return false;	// a sun lamp's room
		double floorZ = sec.floorplane.ZatPoint(spot);
		double ceilZ = sec.ceilingplane.ZatPoint(spot);
		if (sec.Get3DFloorCount())
		{
			floorZ = sec.NextLowestFloorAt(spot.x, spot.y, mo.pos.z + 8);
			ceilZ = sec.NextHighestCeilingAt(spot.x, spot.y, floorZ, floorZ + mo.height);
		}
		double s = SurvPortal.ScaleFor(SurvPortal.SURF_WALL, mo);
		if (ceilZ - floorZ < SurvPortal.UprightHeight(s) + 2) return false;	// rift taller than the room
		if (abs(floorZ - mo.floorz) > 2) return false;

		Vector3 old = mo.pos;
		mo.SetOrigin((spot, floorZ), false);
		if (!level.IsPointInLevel(mo.pos) || !mo.TestMobjLocation() || !LevelAround(mo, SurvPortal.UPRIGHT_W * s * 0.5))
		{
			mo.SetOrigin(old, false);
			return false;
		}
		mo.angle = VectorAngle(n.x, n.y);
		SurvPortal.Bring(mo, SurvPortal.SURF_WALL, (tr.HitLocation.xy + n * 1.5, floorZ), mo.angle);
		return true;
	}

	// Dawn: a portal opens where the creature is now (under it, or above a floater) and
	// takes it, living or dead. One still inside its arrival portal (dawn came while it
	// was opening) never comes out: that portal takes it back instead. On steps or a ledge, where a
	// portal can't lie flat, an upright one opens behind it.
	static void LeaveByPortal(Actor a)
	{
		let it = ThinkerIterator.Create("SurvPortal");
		SurvPortal p;
		while ((p = SurvPortal(it.Next())) != null)
		{
			if (p.cargo == a && !p.taking)
			{
				p.taking = true;
				return;
			}
		}
		if (a.health > 0 && a.bFloat && a.pos.z - a.floorz > 24 && a.ceilingz - a.floorz <= CEILING_PORTAL_MAX)
		{
			SurvPortal.Take(a, SurvPortal.SURF_CEILING, (a.pos.xy, a.ceilingz));
			return;
		}
		SurvPortal.Take(a, FloorPortalFits(a) ? SurvPortal.SURF_FLOOR : SurvPortal.SURF_STAND, (a.pos.xy, a.floorz));
	}

	// Whether any in-game player pawn is within dist of a candidate spawn point.
	static bool NearPlayer(Vector3 pos, double dist)
	{
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (playeringame[i] && players[i].mo && (players[i].mo.pos - pos).Length() < dist) return true;
		}
		return false;
	}

	// Find the player pawn nearest to from, or null if there are no player pawns.
	static Actor ClosestPlayer(Actor from)
	{
		Actor best = null;
		double bestDist = 0;
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i] || !players[i].mo) continue;
			double d = from.Distance3D(players[i].mo);
			if (!best || d < bestDist) { best = players[i].mo; bestDist = d; }
		}
		return best;
	}
}
