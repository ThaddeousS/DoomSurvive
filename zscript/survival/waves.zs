// Night demon waves. Demons only come at night: after dusk, waves teleport in at
// random valid spots away from the players. At dawn every wave demon teleports
// out again, and the bodies of those killed in the night go with them. Each night brings more and tougher demons; the numbers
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

class SurvWaves : EventHandler
{
	const SPOT_TRIES = 64;		// random points tried per demon before giving up

	SurvClock clock;
	bool wasNight;
	int nextWave;			// level.time of the next wave while it's night
	int announcedNight;		// last night whose first wave was announced
	double minX, minY, maxX, maxY;	// map bounds, for picking random points
	bool off;			// waves.txt no_waves: this map never gets demons

	override void WorldLoaded(WorldEvent e)
	{
		clock = SurvClock.GetOrCreate();
		let data = SurvData.Get();
		off = data && data.WavesOff(level.MapName);
		FindBounds();
		if (e.IsSaveGame) return;	// fields come from the save

		// New map, or back to a hub map: start fresh for the current time of day.
		wasNight = clock.IsNight();
		if (wasNight) ScheduleFirstWave();
		else SendHome();
	}

	override void WorldTick()
	{
		if (!clock || off) return;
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
		int n = clock.NightNumber();
		nextWave = level.time + max(data.waveInterval.OnNight(n), 1) * TICRATE;
		SpawnWave(data, n);
	}

	// Test keys (SurvDayNight's surv_night / surv_day): act at once instead of
	// waiting for the first wave, and report what happened.
	void ForceNight()
	{
		wasNight = true;
		if (off) { Console.Printf("Test: no demon waves on this map (waves.txt no_waves)."); return; }
		let data = SurvData.Get();
		if (!data) return;
		int n = clock.NightNumber();
		nextWave = level.time + max(data.waveInterval.OnNight(n), 1) * TICRATE;
		int came = SpawnWave(data, n);
		Console.Printf("Test: night %d, %d demon%s teleported in.", n, came, came == 1 ? "" : "s");
	}

	void ForceDay()
	{
		wasNight = false;
		int left = SendHome();
		Console.Printf("Test: %d demon%s teleported out.", left, left == 1 ? "" : "s");
	}

	void ScheduleFirstWave()
	{
		let data = SurvData.Get();
		int secs = data ? data.firstWave.OnNight(clock.NightNumber()) : 20;
		nextWave = level.time + max(secs, 1) * TICRATE;
	}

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
	int SpawnWave(SurvData data, int night)
	{
		int alive = 0;
		let it = ThinkerIterator.Create("Actor", Thinker.STAT_DEFAULT);
		Actor a;
		while ((a = Actor(it.Next())) != null)
		{
			if (a.bIsMonster && a.health > 0 && !a.bFriendly) alive++;
		}
		int count = min(data.waveSize.OnNight(night), data.maxAlive.OnNight(night) - alive);

		int spawned = 0;
		for (int i = 0; i < count; i++)
		{
			class<Actor> cls = data.PickWaveMonster(night);
			if (cls && TeleportIn(cls, data.minDistance)) spawned++;
		}

		if (spawned > 0 && announcedNight != night)
		{
			announcedNight = night;
			Console.Printf("\cgYou hear something teleport in...");
		}
		return spawned;
	}

	// Spawns a demon at a random point that is inside the map, has room for it,
	// isn't a damaging floor, and is at least minDist from every player.
	Actor TeleportIn(class<Actor> cls, double minDist)
	{
		let def = GetDefaultByType(cls);
		for (int t = 0; t < SPOT_TRIES; t++)
		{
			Vector2 xy = (FRandom[SurvWave](minX, maxX), FRandom[SurvWave](minY, maxY));
			Sector sec = level.PointInSector(xy);
			if (!sec || sec.damageamount > 0) continue;
			if (sec.GetUDMFInt("user_nospawn")) continue;	// e.g. 3D floor control sectors
			double floorZ = sec.floorplane.ZatPoint(xy);
			double ceilZ = sec.ceilingplane.ZatPoint(xy);
			if (ceilZ - floorZ < def.height) continue;	// closed door, low ceiling
			Vector3 pos = (xy, floorZ);
			if (!level.IsPointInLevel(pos)) continue;	// in the void between rooms
			if (NearPlayer(pos, minDist)) continue;

			let mo = Actor.Spawn(cls, pos, ALLOW_REPLACE);
			if (!mo) return null;
			if (!mo.TestMobjLocation())	// overlaps a wall or another actor
			{
				mo.ClearCounters();
				mo.Destroy();
				continue;
			}
			mo.angle = FRandom[SurvWave](0, 360);
			mo.GiveInventory("SurvNightSpawn", 1);
			Actor.Spawn("TeleportFog", mo.pos, ALLOW_REPLACE);
			Awaken(mo);
			return mo;
		}
		return null;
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

	// Dawn: every wave demon teleports out, living or dead (a killed one keeps its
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
			Actor.Spawn("TeleportFog", a.pos, ALLOW_REPLACE);
			a.ClearCounters();
			a.Destroy();
		}
		return alive;
	}

	static bool NearPlayer(Vector3 pos, double dist)
	{
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (playeringame[i] && players[i].mo && (players[i].mo.pos - pos).Length() < dist) return true;
		}
		return false;
	}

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
