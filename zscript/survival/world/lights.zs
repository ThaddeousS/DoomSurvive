// Ceiling light fixtures as dynamic lights (hardware renderer, lights on).
//
// SurvCeilingLight (ednum 20107): an invisible thing under a light fixture. It hangs
// DROP below its sector's ceiling, at most MAX_HANG above the floor (the map thing needs
// no height), and carries one point light (radius at most 255: the engine's limit). Map args:
//   arg0 kind:  0 fluorescent panel (cool white), 1 emergency lamp (red), 2 elevator car
//               (warm white)
//   arg1 mode:  0 steady, 1 flickering (shot up), 2 off until something switches it on
//               (SwitchOn / SwitchOnIn: the elevator car's lamp when its doors open)
//   arg2 size:  light radius; 0 = the kind's default, from the room's height
//   arg3 power: the light's strength in percent; 0 = 100, negative = no light at all, only the fixture's lit model (a hall
//               full of lamps, ATRIUM: every dynamic light costs frame time). One with a power given fades its
//               light out FAR_START..FAR_END away from the player, for the same reason
// The rooms keep a dim sector light as their base; the fixtures make the light pools.
// Point lights shine through walls onto floors and onto walls facing them (without
// shadowmaps), so keep fixtures a radius away from rooms they mustn't light.
// At night the facility is on emergency lighting: every fixture's light blends to a dim
// red (EMERGENCY_COLOR at EMERGENCY_DIM) as SurvDayNight.IndoorNight() goes 0 -> 1 over
// dusk, and back at dawn; visible fixtures show their unlit model past halfway.
// In a map without power (SurvFacilityPower.MapPowered) every lamp is off but an elevator car's.

class SurvCeilingLight : Actor
{
	const DROP = 6;			// below the ceiling
	const MAX_HANG = 120;	// ... but no higher than this above the floor (tall rooms)
	const MAX_SIZE = 255;	// the engine's largest light radius
	const NIGHT_CHECK = 8;	// tics between day / night checks
	const EMERGENCY_DIM = 0.5;
	const FAR_START = 900.0;	// see arg3
	const FAR_END = 1250.0;
	static const int EMERGENCY_COLOR[] = { 255, 36, 26 };

	enum EKind { KIND_PANEL, KIND_EMERGENCY, KIND_CAR }
	enum EMode { MODE_STEADY, MODE_FLICKER, MODE_OFF }

	bool lit;			// the light is showing now
	bool switchedOn;	// MODE_OFF: switched on since
	int nextFlick;		// maptime of the next flicker change
	double night;		// the emergency blend the light shows (SurvDayNight.IndoorNight)
	double strength;	// the light's last strength (flicker)
	bool powered;
	double near;		// 1, or less the further off the player is (arg3)

	Default
	{
		Radius 4;
		Height 4;
		+NOINTERACTION
		+NOBLOCKMAP
		+NOGRAVITY
		+DONTSPLASH
		+NOTONAUTOMAP
		RenderStyle "None";
	}
	States
	{
	Spawn:
		TNT1 A -1;
		Stop;
	}

	virtual Color LightColor() const
	{
		switch (args[0])
		{
		case KIND_EMERGENCY:	return Color(255, 48, 32);
		case KIND_CAR:			return Color(255, 236, 200);
		}
		return Color(214, 228, 255);
	}

	// Reaches the floor from where it hangs.
	int LightSize() const
	{
		if (args[2] > 0) return min(args[2], MAX_SIZE);
		double h = pos.z - LightDrop() - floorz;
		switch (args[0])
		{
		case KIND_EMERGENCY:	return int(min(h + 24, MAX_SIZE));
		case KIND_CAR:			return int(min(h + 24, MAX_SIZE));
		}
		return int(min(h * 1.5 + 16, MAX_SIZE));
	}

	bool Flickers() const
	{
		return args[1] == MODE_FLICKER;
	}

	bool Shows() const
	{
		return powered && (args[1] != MODE_OFF || switchedOn);
	}

	// A MODE_OFF light comes on (and stays on).
	void SwitchOn()
	{
		if (switchedOn) return;
		switchedOn = true;
		SetLit(Shows());
	}

	// Switches on every light hanging in sector sec.
	static void SwitchOnIn(Sector sec)
	{
		let it = ThinkerIterator.Create("SurvCeilingLight");
		SurvCeilingLight l;
		while (l = SurvCeilingLight(it.Next()))
		{
			if (l.CurSector == sec) l.SwitchOn();
		}
	}

	bool HasPower() const
	{
		return args[0] == KIND_CAR || SurvFacilityPower.MapPowered();
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		Place();
		powered = HasPower();
		night = SurvDayNight.IndoorNightAt(CurSector);
		near = Nearness();
		SetLit(Shows());
		nextFlick = level.maptime + Random[SurvLight](0, 35);
	}

	// Where it hangs: DROP under the ceiling, at most MAX_HANG above the floor.
	virtual void Place()
	{
		SetOrigin((pos.xy, min(ceilingz - DROP, floorz + MAX_HANG)), false);
	}

	// How far below the actor the light sits (a visible fixture hangs at the ceiling).
	virtual double LightDrop() const { return 0; }

	// The light went on or off (a visible fixture shows it).
	virtual void LightChanged(bool on) {}

	// str = strength 0..1 of the full light
	void SetLit(bool on, double str = 1.0)
	{
		lit = on;
		strength = str;
		LightChanged(on && str >= 0.5 && night < 0.5);
		if (!on || args[3] < 0 || near <= 0)
		{
			A_RemoveLight('SurvLamp');
			return;
		}
		Color c = LightColor();
		double f = str * (1 - (1 - EMERGENCY_DIM) * night) * (args[3] > 0 ? args[3] * 0.01 * near : 1.0);
		double r = c.r + (EMERGENCY_COLOR[0] - c.r) * night;
		double g = c.g + (EMERGENCY_COLOR[1] - c.g) * night;
		double b = c.b + (EMERGENCY_COLOR[2] - c.b) * night;
		A_AttachLight('SurvLamp', DynamicLight.PointLight, Color(int(r * f), int(g * f), int(b * f)),
			LightSize(), 0, DynamicLight.LF_DONTLIGHTSELF | DynamicLight.LF_ATTENUATE, (0, 0, -LightDrop()));
	}

	// How much of the light to show for the nearest player's distance (only lamps with a power given, arg3), in steps.
	double Nearness() const
	{
		if (args[3] <= 0) return 1;
		double best = FAR_END;
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (playeringame[i] && players[i].mo) best = min(best, Distance3D(players[i].mo));
		}
		return clamp(ceil((FAR_END - best) / (FAR_END - FAR_START) * 16) / 16, 0, 1);
	}

	override void Tick()
	{
		Super.Tick();		// updates the attached light
		if (IsFrozen()) return;
		int t = level.maptime;
		if (t % NIGHT_CHECK == 0)
		{
			double n = SurvDayNight.IndoorNightAt(CurSector);
			if (abs(n - night) > 0.01 || (n != night && (n == 0 || n == 1)))
			{
				night = n;
				if (lit) SetLit(true, strength);
			}
			double was = near;
			near = Nearness();
			if (near != was && lit) SetLit(true, strength);
			if (HasPower() != powered)
			{
				powered = !powered;
				SetLit(Shows());
			}
		}
		if (!Flickers() || !Shows() || t < nextFlick) return;
		// a shot-up tube: mostly on, dropping out for a moment, now and then
		// a stutter of quick blinks before it catches again
		if (lit)
		{
			SetLit(Random[SurvLight](0, 3) == 0, 0.3);	// out, or a dim sputter
			lit = false;
			nextFlick = t + Random[SurvLight](2, 10);
		}
		else
		{
			SetLit(true, FRandom[SurvLight](0.75, 1.0));
			nextFlick = t + (Random[SurvLight](0, 2) ? Random[SurvLight](3, 6) : Random[SurvLight](20, 90));
		}
	}
}


// SurvLobbyLight (ednum 20108): the LOBBY lobby's ceiling lights, a visible fixture: a
// square LED flush mount (mesh SVLL, tools/make/make_models.py lobby_light: two nested rings
// of glowing acrylic, 56 units across) hanging under the ceiling, its warm light where
// SurvCeilingLight would hang it. Same args (arg0 is ignored: always this fixture);
// arg1 MODE_FLICKER = shot up (holes, dead LEDs, the inner ring askew). The model
// shows the light: lit A / C (brightmap: its glowing surfaces), off B / D.
class SurvLobbyLight : SurvCeilingLight
{
	const MODEL_H = 9.6;	// 8 units of model, drawn 1.2 times as tall

	Default
	{
		Radius 28;
		Height 10;
		RenderStyle "Normal";
	}
	States
	{
	Spawn:
		SVLL A -1;
		Stop;
	Off:
		SVLL B -1;
		Stop;
	ShotLit:
		SVLL C -1;
		Stop;
	ShotOff:
		SVLL D -1;
		Stop;
	}

	override Color LightColor() const { return Color(255, 226, 184); }

	override void Place()
	{
		SetOrigin((pos.xy, ceilingz - MODEL_H), false);
	}

	override double LightDrop() const
	{
		return pos.z - min(ceilingz - MODEL_H - 4, floorz + MAX_HANG);
	}

	override void LightChanged(bool on)
	{
		bool shot = args[1] == MODE_FLICKER;
		if (shot) SetState(on ? FindState('ShotLit') : FindState('ShotOff'));
		else SetState(on ? FindState('Spawn') : FindState('Off'));
	}
}
