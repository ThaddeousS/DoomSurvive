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
