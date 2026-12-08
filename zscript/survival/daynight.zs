// Day/night cycle. One game day = DAY_LENGTH_TICS of real time (20 minutes):
// 6:00 AM - 6:00 PM is day (10 minutes), 6:00 PM - 6:00 AM is night (10 minutes).
//
// SurvClock holds the time. It is a STAT_STATIC thinker, so it survives map
// changes (the hub) and is saved with the game. Static thinkers don't tick by
// themselves; SurvDayNight advances it every tic and tints outdoor (sky-ceiling)
// sectors: white by day, orange at dawn/dusk, dark blue at night.

class SurvClock : Thinker
{
	const DAY_LENGTH_TICS = 20 * 60 * TICRATE;	// real time for one 24h game day
	const SECONDS_PER_DAY = 86400;
	const START_HOUR = 8;		// a new game starts at 8:00 AM, day 1
	const DAWN_HOUR = 6;
	const DUSK_HOUR = 18;
	const TWILIGHT_HOURS = 1.0;	// light fades over +/- this around dawn and dusk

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
	clearscope double TotalSeconds() const
	{
		return START_HOUR * 3600. + elapsedTics * (double(SECONDS_PER_DAY) / DAY_LENGTH_TICS);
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

	clearscope bool IsNight() const
	{
		double h = HourOfDay();
		return h < DAWN_HOUR || h >= DUSK_HOUR;
	}

	// 1 = full day, 0 = full night, in between around dawn and dusk.
	clearscope double Daylight() const
	{
		double h = HourOfDay();
		double dawn = clamp((h - (DAWN_HOUR - TWILIGHT_HOURS)) / (2 * TWILIGHT_HOURS), 0., 1.);
		double dusk = clamp(((DUSK_HOUR + TWILIGHT_HOURS) - h) / (2 * TWILIGHT_HOURS), 0., 1.);
		return min(dawn, dusk);
	}

	// Which night it is (1 = the night that starts at 6 PM on day 1), or 0 by day.
	clearscope int NightNumber() const
	{
		if (!IsNight()) return 0;
		return int(floor((TotalSeconds() - DUSK_HOUR * 3600.) / SECONDS_PER_DAY)) + 1;
	}

	// "8:05 PM"
	clearscope String Format12h() const
	{
		int minutes = int(HourOfDay() * 60 + 0.001) % (24 * 60);	// epsilon: 7:59.9999 shows as 8:00
		int hour = minutes / 60;
		int minute = minutes % 60;
		String ampm = hour < 12 ? "AM" : "PM";
		int h12 = hour % 12;
		if (h12 == 0) h12 = 12;
		return String.Format("%d:%02d %s", h12, minute, ampm);
	}

	// Jumps forward to the next time the clock shows this hour (for testing).
	void SkipToHour(double hour)
	{
		double now = HourOfDay();
		double ahead = hour - now;
		if (ahead <= 0) ahead += 24;
		elapsedTics += int(ceil(ahead * 3600 * DAY_LENGTH_TICS / SECONDS_PER_DAY));
	}
}

class SurvDayNight : EventHandler
{
	const UPDATE_TICS = 4;

	SurvClock clock;
	Array<int> outdoorSectors;
	bool wasNight;
	// Maps whose sky is the day skybox get the night one swapped in after dusk.
	TextureID daySky, nightSky;
	bool swapSky;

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
		outdoorSectors.Clear();
		for (int i = 0; i < level.Sectors.Size(); i++)
		{
			if (level.Sectors[i].GetTexture(Sector.ceiling) == skyflatnum) outdoorSectors.Push(i);
		}
		daySky = TexMan.CheckForTexture("SVSKYD", TexMan.Type_Any);
		nightSky = TexMan.CheckForTexture("SVSKYN", TexMan.Type_Any);
		swapSky = daySky.IsValid() && nightSky.IsValid() && level.skytexture1 == daySky;
		ApplyLight();
	}

	override void WorldTick()
	{
		if (!clock) return;
		clock.elapsedTics++;
		if (level.time % UPDATE_TICS == 0) ApplyLight();

		bool night = clock.IsNight();
		if (night != wasNight)
		{
			if (night) Console.Printf("\cfThe sun goes down. Night %d begins... something is coming.", clock.NightNumber());
			else Console.Printf("\cdDawn breaks. Day %d. The creatures fade away.", clock.Day());
			wasNight = night;
		}
	}

	// Outdoor light color: day white -> dusk orange -> night blue.
	void ApplyLight()
	{
		double d = clock.Daylight();
		Color dayCol = Color(255, 255, 255);
		Color duskCol = Color(235, 150, 105);
		Color nightCol = Color(55, 65, 115);
		Color c;
		if (d >= 0.5) c = Lerp(duskCol, dayCol, (d - 0.5) * 2);
		else c = Lerp(nightCol, duskCol, d * 2);
		for (int i = 0; i < outdoorSectors.Size(); i++) level.Sectors[outdoorSectors[i]].SetColor(c);

		if (swapSky)
		{
			TextureID want = d < 0.35 ? nightSky : daySky;
			if (level.skytexture1 != want) level.ChangeSky(want, want);
		}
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
	//   "netevent surv_night" (+ key) skips ahead to 9 PM, "netevent surv_day" (- key) to 8 AM,
	//   unless it is already night / day.
	override void NetworkProcess(ConsoleEvent e)
	{
		if (!clock) return;
		double hour = -1;
		if (e.Name ~== "surv_settime") hour = clamp(e.Args[0], 0, 23);
		else if (e.Name ~== "surv_night")
		{
			if (clock.IsNight()) { Console.Printf("It's already night."); return; }
			hour = 21;
		}
		else if (e.Name ~== "surv_day")
		{
			if (!clock.IsNight()) { Console.Printf("It's already day."); return; }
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
