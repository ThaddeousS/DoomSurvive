// Ambient effects placed in maps.

// Smoke rising from a smoke stack (MAP01's facility). Place it on the floor inside
// the stack's flue; it puffs textured particles (sprite SVSMA0) that rise, drift with
// the wind, grow and fade. Particles are cheap: no actors per puff.
class SurvSmokeEmitter : Actor
{
	const PUFF_EVERY = 5;           // tics between puffs
	const PUFF_LIFE = 200;          // tics a puff lives
	const WIND_X = 1.1;             // drift, map units per tic
	const WIND_Y = 0.35;

	TextureID puff;
	int phase;

	Default
	{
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

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		puff = TexMan.CheckForTexture("SVSMA0", TexMan.Type_Any);
		phase = random[smoke](0, PUFF_EVERY - 1);     // stacks don't puff in step
	}

	// No Super.Tick(): the emitter never moves and has no animation.
	override void Tick()
	{
		if (IsFrozen() || (level.maptime + phase) % PUFF_EVERY) return;
		double gust = 0.75 + 0.5 * sin(level.maptime * 0.7 + phase * 40);
		// Fullbright (sector light would turn it black against a bright sky), so it's
		// dimmed by the time of day here instead: grey by day, dark and faint at night.
		let dn = SurvDayNight.Get();
		double day = (dn && dn.clock) ? dn.clock.Daylight() : 1.0;
		int v = int(70 + 150 * day);
		A_SpawnParticleEx(
			Color(v, v, v - 6), puff, STYLE_Translucent, SPF_ROLL | SPF_FULLBRIGHT, PUFF_LIFE,
			frandom[smoke](150, 200),                               // size
			0,
			frandom[smoke](-12, 12), frandom[smoke](-12, 12), 4,     // offset
			WIND_X * gust + frandom[smoke](-0.2, 0.2), WIND_Y * gust + frandom[smoke](-0.2, 0.2),
			frandom[smoke](2.2, 3.0),                                // velocity
			0, 0, -0.006,                                            // rising slows
			frandom[smoke](0.75, 0.9) * (0.5 + 0.5 * day), -1,                          // alpha, fade over the life
			frandom[smoke](2.0, 3.0),                                // grows
			frandom[smoke](0, 360), frandom[smoke](-1.5, 1.5));      // roll
	}
}

// A fire: additive flame tongues (sprite SVFLA0 as particle texture), embers, a
// column of dark smoke (SVSMA0), a flickering orange light and a crackle. Burning
// vehicles spawn their own; placed in a map, arg0 is the size (0 small, 1 medium,
// 2 big). Particles only, no actors per flame.
class SurvFire : Actor
{
	int size;		// 0..2
	bool quiet;		// no sound (when several fires burn together)
	TextureID flame, puff;
	double scale;

	Default
	{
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

	override void BeginPlay()
	{
		Super.BeginPlay();
		size = args[0];
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		flame = TexMan.CheckForTexture("SVFLA0", TexMan.Type_Any);
		puff = TexMan.CheckForTexture("SVSMA0", TexMan.Type_Any);
		size = clamp(size, 0, 2);
		scale = size == 0 ? 0.6 : size == 1 ? 1.0 : 1.5;
		// Lights the ground and walls around it, not actors: models take the light as a
		// whole, so a fire on a truck would light the entire truck up.
		A_AttachLight('fire', DynamicLight.RandomFlickerLight, Color(255, 128, 48),
			int(48 * scale), int(72 * scale), DynamicLight.LF_DONTLIGHTACTORS | DynamicLight.LF_ATTENUATE, (0, 0, 12 * scale), 0.1);
		if (!quiet) A_StartSound("vile/firecrkl", CHAN_BODY, CHANF_LOOPING, 0.6, ATTN_NORM);
	}

	// No Super.Tick(): the fire never moves.
	override void Tick()
	{
		if (IsFrozen()) return;
		for (int i = 0; i <= size; i++)		// flame tongues
		{
			A_SpawnParticleEx(
				Color(255, random[fire](170, 235), random[fire](110, 170)), flame, STYLE_Add,
				SPF_FULLBRIGHT | SPF_ROLL, random[fire](16, 28),
				frandom[fire](14, 22) * scale, 0,
				frandom[fire](-10, 10) * scale, frandom[fire](-10, 10) * scale, frandom[fire](0, 6),
				frandom[fire](-0.3, 0.6), frandom[fire](-0.3, 0.3), frandom[fire](1.0, 1.8) * scale,
				0, 0, 0.04,
				0.9, -1, -0.35 * scale,
				frandom[fire](-15, 15), frandom[fire](-2, 2));
		}
		if (level.maptime % 3 == 0)			// embers
		{
			A_SpawnParticle(Color(255, random[fire](120, 200), 40), SPF_FULLBRIGHT, random[fire](30, 50), 2.5,
				0, frandom[fire](-8, 8) * scale, frandom[fire](-8, 8) * scale, 8 * scale,
				frandom[fire](-0.6, 0.9), frandom[fire](-0.6, 0.6), frandom[fire](2.0, 3.5),
				0, 0, -0.03, 1.0, -1);
		}
		if (level.maptime % 4 == 0)			// smoke
		{
			A_SpawnParticleEx(
				Color(44, 42, 40), puff, STYLE_Translucent, SPF_ROLL, random[fire](100, 130),
				frandom[fire](24, 32) * scale, 0,
				frandom[fire](-6, 6), frandom[fire](-6, 6), 30 * scale,
				frandom[fire](0.4, 0.8), frandom[fire](0.0, 0.3), frandom[fire](1.4, 2.0),
				0, 0, -0.004,
				0.55, -1, 0.9 * scale,
				frandom[fire](0, 360), frandom[fire](-1, 1));
		}
	}
}
