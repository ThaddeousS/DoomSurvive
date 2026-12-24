// Day/night cycle. One game day = SurvClock.DayLengthTics() of real time (World Settings "Day
// length", 10 minutes by default), in four sections (SurvClock.Period(), shown on the HUD
// watch): NIGHT 7 PM - 2 AM, MORNING 2 AM - noon, DAY noon - 5 PM, DUSK 5 PM - 7 PM.
// Only the NIGHT section is night for the game (IsNight: the waves, monsters).
//
// SurvClock holds the time. It is a STAT_STATIC thinker, so it survives map
// changes (the hub) and is saved with the game. Static thinkers don't tick by
// themselves; SurvDayNight advances it every tic and sets the light:
//   outdoor (sky-ceiling) sectors follow the sun: a tint (white by day, orange at
//   dawn / dusk, blue at night) times a brightness that rises through the morning,
//   peaks in the middle of the day (2:30 PM), fades through dusk and is darkest
//   at night (SunLight); indoor sectors go over to dim red
//   emergency lighting through dusk and back through the morning
//   (their own colours are kept in SurvLightBase), and so do the ceiling fixtures'
//   dynamic lights (SurvCeilingLight, IndoorNight).

class SurvClock : Thinker
{
	// real time for one 24h game day: this game's World Settings (SurvWorldConfig)
	static clearscope int DayLengthTics() { return SurvWorldConfig.DayLengthTics(); }
	const SECONDS_PER_DAY = 86400;
	// the four sections of a day, by the hour each begins: NIGHT 19-2, MORNING 2-12, DAY 12-17, DUSK 17-19
	const NIGHT_HOUR = 19;		// the night begins
	const MORNING_HOUR = 2;		// the night ends
	const DAY_HOUR = 12;
	const DUSK_HOUR = 17;
	const SUN_PEAK = 14.5;		// the sun's highest: the middle of the day section
	const START_HOUR = NIGHT_HOUR;	// a new game starts as night 1 begins, 7 PM on day 1 (game hours,
					// so whatever the day length)
	enum EPeriod { PERIOD_NIGHT, PERIOD_MORNING, PERIOD_DAY, PERIOD_DUSK }

	int elapsedTics;

	static SurvClock GetOrCreate()
	{
		let it = ThinkerIterator.Create("SurvClock", STAT_STATIC);
		let c = SurvClock(it.Next());
		if (!c)
		{
			c = new("SurvClock");
			c.ChangeStatNum(STAT_STATIC);
		}
		return c;
	}

	// Game seconds since midnight of day 1.
	// In the rift (rift.zs) always midnight.
	clearscope double TotalSeconds() const
	{
		double real = START_HOUR * 3600. + elapsedTics * (double(SECONDS_PER_DAY) / DayLengthTics());
		return SurvRift.InRift() ? SurvRift.FrozenSeconds(real) : real;
	}

	clearscope int Day() const
	{
		return int(TotalSeconds() / SECONDS_PER_DAY) + 1;
	}

	// Hours since midnight, 0.0 - 23.999
	clearscope double HourOfDay() const
	{
		double t = TotalSeconds();
		return (t - floor(t / SECONDS_PER_DAY) * SECONDS_PER_DAY) / 3600.;
	}

	// Hours since the night began (0 at 7 PM .. 24).
	clearscope double SinceNight() const
	{
		double h = HourOfDay() - NIGHT_HOUR;
		return h < 0 ? h + 24 : h;
	}

	// When each section begins, in hours since the night began (PERIOD_* order), and 24.
	static clearscope double PeriodStart(int period)
	{
		static const double STARTS[] = { NIGHT_HOUR, MORNING_HOUR, DAY_HOUR, DUSK_HOUR };
		if (period >= 4) return 24;
		double h = STARTS[period] - NIGHT_HOUR;
		return h < 0 ? h + 24 : h;
	}

	// Which section of the day it is (PERIOD_*, in the order they come from 7 PM).
	clearscope int Period() const
	{
		double h = SinceNight();
		for (int p = PERIOD_DUSK; p > PERIOD_NIGHT; p--) if (h >= PeriodStart(p)) return p;
		return PERIOD_NIGHT;
	}

	// How far into its section the time is, 0..1.
	clearscope double PeriodProgress() const
	{
		int p = Period();
		double a = PeriodStart(p);
		return clamp((SinceNight() - a) / (PeriodStart(p + 1) - a), 0., 1.);
	}

	static clearscope String PeriodName(int period)
	{
		static const String NAMES[] = { "NIGHT", "MORNING", "DAY", "DUSK" };
		return NAMES[clamp(period, 0, 3)];
	}

	// Night for the game (monster waves): the NIGHT section only, 7 PM to 2 AM.
	clearscope bool IsNight() const
	{
		return Period() == PERIOD_NIGHT;
	}

	// 1 = full day, 0 = full night: 0 through the night, rising smoothly through the whole
	// morning, 1 through the day, falling smoothly through dusk.
	clearscope double Daylight() const
	{
		int p = Period();
		if (p == PERIOD_NIGHT) return 0;
		if (p == PERIOD_DAY) return 1;
		double t = PeriodProgress();
		double sm = t * t * (3 - 2 * t);
		return p == PERIOD_MORNING ? sm : 1 - sm;
	}

	// The sun's height: 1 at SUN_PEAK (2:30 PM), 0 six hours either side, -1 twelve hours off.
	clearscope double SunHeight() const
	{
		return cos((HourOfDay() - SUN_PEAK) * 15);
	}

	// Outdoor brightness, 0..1: NIGHT_DARK in the middle of the night, DAY_LOW .. 1 by day
	// with the sun's height; Daylight blends between night and day over the morning / dusk.
	const NIGHT_DARK = 0.34;
	const NIGHT_LIGHT = 0.45;
	const DAY_LOW = 0.72;
	clearscope double SunLight() const
	{
		double sh = SunHeight();
		double day = DAY_LOW + (1 - DAY_LOW) * max(sh, 0);
		double night = NIGHT_LIGHT - (NIGHT_LIGHT - NIGHT_DARK) * max(-sh, 0);
		return night + (day - night) * Daylight();
	}

	// Which night it is (1 = the game's first, 7 PM day 1 - 2 AM day 2), or 0 outside the night.
	clearscope int NightNumber() const
	{
		if (!IsNight()) return 0;
		return int(floor((TotalSeconds() - NIGHT_HOUR * 3600.) / SECONDS_PER_DAY)) + 1;
	}

	// Whole minutes since midnight. The epsilon: 7:59.9999 shows as 8:00.
	clearscope int MinuteOfDay() const { return int(HourOfDay() * 60 + 0.001) % (24 * 60); }

	// "8:05 PM"
	clearscope String Format12h() const
	{
		int minutes = MinuteOfDay();
		int hour = minutes / 60;
		int minute = minutes % 60;
		String ampm = hour < 12 ? "AM" : "PM";
		int h12 = hour % 12;
		if (h12 == 0) h12 = 12;
		return String.Format("%d:%02d %s", h12, minute, ampm);
	}

	// Moves the clock by this many hours, either way (testing), never back before the
	// start of the game. The waves and lights follow on their next tick (dusk / dawn
	// crossed both ways).
	void ShiftHours(double hours)
	{
		elapsedTics = max(0, elapsedTics + int(round(hours * 3600 * DayLengthTics() / SECONDS_PER_DAY)));
	}

	// Jumps forward to the next time the clock shows this hour (for testing).
	void SkipToHour(double hour)
	{
		double now = HourOfDay();
		double ahead = hour - now;
		if (ahead <= 0) ahead += 24;
		elapsedTics += int(ceil(ahead * 3600 * DayLengthTics() / SECONDS_PER_DAY));
	}
}

// The indoor (non-sky) sectors' own light colours, recorded the first time a map is
// entered, before the night's red is blended in. A plain thinker, so it is saved with
// the map and the hub keeps it: on coming back the sectors' current colour may be the
// night's, not their own.
class SurvLightBase : Thinker
{
	Array<int> sectors;
	Array<int> colors;

	static SurvLightBase Get()
	{
		let it = ThinkerIterator.Create("SurvLightBase");
		let b = SurvLightBase(it.Next());
		if (b) return b;
		b = new("SurvLightBase");
		for (int i = 0; i < level.Sectors.Size(); i++)
		{
			let sec = level.Sectors[i];
			if (sec.GetTexture(Sector.ceiling) == skyflatnum) continue;
			b.sectors.Push(i);
			b.colors.Push(int(sec.ColorMap.LightColor));
		}
		return b;
	}
}

class SurvDayNight : EventHandler
{
	const UPDATE_TICS = 4;

	// Indoors at night: dim red emergency lighting (sector colour; the fixtures'
	// lights in SurvCeilingLight.EMERGENCY_*).
	const NIGHT_R = 165;
	const NIGHT_G = 34;
	const NIGHT_B = 28;

	SurvClock clock;
	Array<int> outdoorSectors;
	SurvLightBase indoor;
	Array<int> skylit;			// indoor sectors with UDMF user_skylit (their numbers in `indoor`) ...
	Array<int> skylitNow;		// ... and the colour they would have without it
	bool appliedPower;			// ... and whether the map had power then
	double appliedNight;		// the night blend last applied indoors (-1 = none yet)
	bool wasNight;
	int wasPeriod;
	// Maps whose sky is one of SKY_PAIRS' day skies get its night sky swapped in after dusk:
	// the giant-roof skybox (tools/make/make_facility_sky.py, CANYON now), the plain sky
	// (tools/make/make_plain_sky.py) and the old skybox (tools/make/make_skybox.py), both unused for now.
	static const String SKY_PAIRS[] = { "SVSKYF", "SVSKYFN", "SVSKYPD", "SVSKYPN", "SVSKYD", "SVSKYN" };
	TextureID daySky, nightSky;
	bool swapSky;
	// Lightning (SurvLightningBolt): 0..1, how far the outdoor light is pushed toward
	// FLASH_R / G / B. A bolt raises it every tic it shows; it halves each tic after.
	double flash;
	// Sun lamps (actors/props/sunlamp.zs): a flag per sector of the map, 1 = in a shining lamp's room (day light there
	// at any hour); remade when a lamp changes (sunDirty)
	Array<int> sunRooms;
	bool sunDirty;
	const FLASH_R = 230;
	const FLASH_G = 220;
	const FLASH_B = 255;

	static clearscope SurvDayNight Get()
	{
		return SurvDayNight(EventHandler.Find("SurvDayNight"));
	}

	// Convenience for other code: is it night right now?
	static clearscope bool NightNow()
	{
		let dn = Get();
		return dn && dn.clock && dn.clock.IsNight();
	}

	override void WorldLoaded(WorldEvent e)
	{
		clock = SurvClock.GetOrCreate();
		wasNight = clock.IsNight();
		wasPeriod = clock.Period();
		outdoorSectors.Clear();
		for (int i = 0; i < level.Sectors.Size(); i++)
		{
			if (level.Sectors[i].GetTexture(Sector.ceiling) == skyflatnum) outdoorSectors.Push(i);
		}
		indoor = SurvLightBase.Get();
		skylit.Clear();
		skylitNow.Clear();
		for (int i = 0; i < indoor.sectors.Size(); i++)
		{
			if (level.Sectors[indoor.sectors[i]].GetUDMFInt("user_skylit") <= 0) continue;
			skylit.Push(i);
			skylitNow.Push(indoor.colors[i]);
		}
		appliedNight = -1;
		sunDirty = true;
		swapSky = false;
		for (int i = 0; i + 1 < SKY_PAIRS.Size(); i += 2)
		{
			TextureID dsky = TexMan.CheckForTexture(SKY_PAIRS[i], TexMan.Type_Any);
			TextureID nsky = TexMan.CheckForTexture(SKY_PAIRS[i + 1], TexMan.Type_Any);
			if (!dsky.IsValid() || !nsky.IsValid()) continue;
			if (level.skytexture1 == dsky || level.skytexture1 == nsky)	// a hub return may find the night one up
			{
				daySky = dsky;
				nightSky = nsky;
				swapSky = true;
				break;
			}
		}
		ApplyLight();
		SeamGlow();
	}

	// shaders/surv/surface.fp darkens walls toward the floor and ceiling they meet, from the
	// engine's distance to both planes, which it only computes for a sector plane that glows.
	// So every plane without a glow of its own gets a near-black one (adds 1/255 light within
	// SEAM_GLOW_H units: invisible). Sky ceilings get none (no seam there). Every map load: cheap.
	// A sector with UDMF user_noseam gets none on its floor: stairs (one riser per step would show
	// each step's shadow as a sawtooth up the wall).
	const SEAM_GLOW_H = 1.0;

	static void SeamGlow()
	{
		for (int i = 0; i < level.Sectors.Size(); i++)
		{
			Sector s = level.Sectors[i];
			for (int pos = Sector.floor; pos <= Sector.ceiling; pos++)
			{
				if (s.GetTexture(pos) == skyflatnum || s.GetGlowHeight(pos) > 0) continue;
				if (pos == Sector.floor && s.GetUDMFInt("user_noseam")) continue;
				s.SetGlowColor(pos, Color(1, 1, 1));
				s.SetGlowHeight(pos, SEAM_GLOW_H);
			}
		}
	}

	override void WorldTick()
	{
		if (!clock) return;
		if (!SurvMarineScene.TimeStopped() && !SurvRift.InRift()) clock.elapsedTics++;	// the rift: frozen at midnight
		if (flash > 0 || level.time % UPDATE_TICS == 0) ApplyLight();
		flash = flash < 0.01 ? 0 : flash * 0.5;

		bool night = clock.IsNight();
		if (night != wasNight)
		{
			if (night) Console.Printf("\cgNight %d begins... something is coming.", clock.NightNumber());
			else Console.Printf("\cdThe night is over. The creatures fade away.");
			wasNight = night;
		}
		int period = clock.Period();
		if (period != wasPeriod)
		{
			if (period == SurvClock.PERIOD_DUSK) Console.Printf("\cfThe sun is going down. Night comes at 7 PM.");
			wasPeriod = period;
		}
	}

	// The night sky is up (daylight below NIGHT_SKY): CANYON's facility lights its windows then too.
	const NIGHT_SKY = 0.35;
	static clearscope bool NightSkyNow()
	{
		let dn = Get();
		return dn && dn.clock && dn.clock.Daylight() < NIGHT_SKY;
	}

	// IndoorNight for a light in sector sec: 0 in a sun lamp's room.
	static clearscope double IndoorNightAt(Sector sec)
	{
		let dn = Get();
		if (dn && sec && dn.SunLit(sec)) return 0;
		return IndoorNight();
	}

	// 0 = day, 1 = night indoors (emergency lighting), in between over the twilight. The rift, always at midnight, stops at
	// RIFT_NIGHT: red, but the rooms' own colours and their lamps' light still come through.
	const RIFT_NIGHT = 0.55;
	static clearscope double IndoorNight()
	{
		let dn = Get();
		if (!dn || !dn.clock) return 0;
		return NightFor(1 - dn.clock.Daylight());
	}
	static clearscope double NightFor(double n) { return SurvRift.InRift() ? min(n, RIFT_NIGHT) : n; }

	// A sun lamp went on or off (or its power did): the rooms are worked out again on the next ApplyLight.
	static void SunChanged()
	{
		let dn = Get();
		if (dn) dn.sunDirty = true;
	}

	clearscope bool SunLit(Sector sec) const
	{
		int i = sec.Index();
		return i < sunRooms.Size() && sunRooms[i];
	}

	void UpdateSun()
	{
		sunDirty = false;
		appliedNight = -1;		// indoors gets set again
		sunRooms.Clear();
		bool any = false;
		let it = ThinkerIterator.Create("SurvSunLamp");
		SurvSunLamp l;
		while (l = SurvSunLamp(it.Next()))
		{
			if (!l.Shines() || l.bDestroyed) continue;
			if (!any) for (int i = 0; i < level.Sectors.Size(); i++) sunRooms.Push(0);
			any = true;
			l.MarkRoom(sunRooms);
		}
	}

	void ApplyLight()
	{
		if (sunDirty) UpdateSun();
		// outdoors: the tint (day white -> dusk orange -> night blue) at the sun's brightness
		double d = clock.Daylight();
		Color dayCol = Color(255, 255, 255);
		Color duskCol = Color(255, 165, 115);
		Color nightCol = Color(122, 144, 255);
		Color c;
		if (d >= 0.5) c = Lerp(duskCol, dayCol, (d - 0.5) * 2);
		else c = Lerp(nightCol, duskCol, d * 2);
		c = Scale(c, clock.SunLight());
		if (flash > 0) c = Lerp(c, Color(FLASH_R, FLASH_G, FLASH_B), flash);
		// (a sun lamp's room under the sky, e.g. ATRIUM's hall under its glass slope: full day light)
		for (int i = 0; i < outdoorSectors.Size(); i++)
		{
			Sector sec = level.Sectors[outdoorSectors[i]];
			sec.SetColor(SunLit(sec) ? Color(255, 255, 255) : c);
		}

		// indoors: each sector's own colour -> dim red
		double n = NightFor(1 - d);
		bool power = SurvFacilityPower.MapPowered();
		if (indoor && (abs(n - appliedNight) > 0.004 || power != appliedPower))
		{
			appliedNight = n;
			appliedPower = power;
			Color red = Color(NIGHT_R, NIGHT_G, NIGHT_B);
			for (int i = 0; i < indoor.sectors.Size(); i++)
			{
				Color own = indoor.colors[i];
				Sector sec = level.Sectors[indoor.sectors[i]];
				if (SunLit(sec)) sec.SetColor(own);	// a sun lamp's room: its day light
				else if (power || sec.GetUDMFInt("user_ownpower")) sec.SetColor(Lerp(own, red, n));
				else sec.SetColor(Unpowered(own, sec.GetUDMFInt("user_daylight") / 100., d));
			}
			for (int i = 0; i < skylit.Size(); i++)
			{
				Color own = indoor.colors[skylit[i]];
				Sector sec = level.Sectors[indoor.sectors[skylit[i]]];
				skylitNow[i] = SunLit(sec) ? own : power || sec.GetUDMFInt("user_ownpower") ? Lerp(own, red, n) : Unpowered(own, sec.GetUDMFInt("user_daylight") / 100., d);
			}
		}
		// under a glass roof (UDMF user_skylit, 0-100: how much of the light is the sky's): between the two, all the time
		for (int i = 0; i < skylit.Size(); i++)
		{
			Sector sec = level.Sectors[indoor.sectors[skylit[i]]];
			sec.SetColor(Lerp(skylitNow[i], SunLit(sec) ? Color(255, 255, 255) : c, sec.GetUDMFInt("user_skylit") / 100.));
		}

		if (swapSky)
		{
			TextureID want = d < NIGHT_SKY ? nightSky : daySky;
			if (level.skytexture1 != want) level.ChangeSky(want, want);
		}
	}

	// A room without power (SurvFacilityPower.MapPowered): no lamps, no emergency lighting, only what comes in from
	// outside. reach = how much of that gets here (the sector's UDMF user_daylight, 0-100): by day a cool grey, at
	// night a faint blue, never quite black.
	static Color Unpowered(Color own, double reach, double day)
	{
		Color dark = Scale(Color(96, 112, 168), 0.5 + 0.35 * reach);
		return Lerp(dark, Scale(Lerp(own, Color(205, 220, 245), 0.6), 0.35 + 0.4 * reach), day);
	}

	static Color Scale(Color a, double f)
	{
		return Color(int(a.r * f), int(a.g * f), int(a.b * f));
	}

	static Color Lerp(Color a, Color b, double t)
	{
		return Color(
			int(a.r + (b.r - a.r) * t),
			int(a.g + (b.g - a.g) * t),
			int(a.b + (b.b - a.b) * t));
	}

	// Testing:
	//   "netevent surv_settime <hour 0-23>" skips ahead to that hour.
	//   "netevent surv_night" (+ key) skips ahead to 8 PM, "netevent surv_day" (- key) to 8 AM,
	//   unless it is already night / day.
	//   "netevent surv_hourshift <n>" (] key +1, [ key -1) moves the clock n hours.
	override void NetworkProcess(ConsoleEvent e)
	{
		if (!clock) return;
		if (SurvBuild.IsStandalone()) return;	// dev tools only: none of these are in the package
		if (e.Name ~== "surv_hourshift")
		{
			clock.ShiftHours(e.Args[0]);
			ApplyLight();
			Console.Printf("Time is now %s, day %d.", clock.Format12h(), clock.Day());
			return;
		}
		double hour = -1;
		if (e.Name ~== "surv_settime") hour = clamp(e.Args[0], 0, 23);
		else if (e.Name ~== "surv_night")
		{
			if (clock.IsNight()) { Console.Printf("It's already night."); return; }
			hour = 20;
		}
		else if (e.Name ~== "surv_day")
		{
			if (!clock.IsNight()) { Console.Printf("It isn't night."); return; }
			hour = 8;
		}
		if (hour < 0) return;
		clock.SkipToHour(hour);
		ApplyLight();
		Console.Printf("Time is now %s, day %d.", clock.Format12h(), clock.Day());

		// Test keys: spawn / send away the demons right now (see SurvWaves).
		let waves = SurvWaves(EventHandler.Find("SurvWaves"));
		if (waves && e.Name ~== "surv_night") waves.ForceNight();
		else if (waves && e.Name ~== "surv_day") waves.ForceDay();
	}
}
