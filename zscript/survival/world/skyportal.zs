// MAP01's sky portal: a swirling red rift in the black storm clouds above the facility's
// giant sloped roof, with lightning striking out of it onto the roof now and then.
//
// It lives in MAP01's 3D skybox room (build_map01.py sky_room(): a SkyViewpoint far outside the
// map; every sky surface shows the view from it, and the room's own sky still shows the cube skybox
// SVSKYF / SVSKYFN, storm clouds baked in), so it is drawn over the sky at any distance and can
// move. SurvSkyRoof (facility.zs: the facility's sloped part alone, scaled way up) spawns it
// above itself and hands it its scale: every size here is in the roof's model units, times that.
// tools/make_sky_portal.py draws the images and holds the room's numbers.
//
// SurvSkyPortal spawns the layers: flat sprites lying in its plane, each turning at its own speed
// (SurvSkyPortalLayer: SVVX A main swirl, B fine filaments, C core glow, all additive; D the dark
// cloud ring around it, a little below so it covers the swirl's edge). It also times the lightning:
// every STRIKE_MIN..STRIKE_MAX tics a bolt (SurvLightningBolt, SVLZ A-D) flickers from the portal's
// plane straight down onto the roof (anywhere over BOLT_HW x BOLT_D of it; the roof hides the bolt
// below where it hits), with a glow at its top (SVLZ E); the canyon's outdoor light flashes
// (SurvDayNight.flash) and thunder follows after a delay (surv/thunder).
class SurvSkyPortal : Actor
{
	const STRIKE_FIRST = 4 * TICRATE;
	const STRIKE_MIN = 3 * TICRATE;
	const STRIKE_MAX = 10 * TICRATE;
	const BOLT_HW = 1100;		// where bolts strike (roof model units): x within +-BOLT_HW ...
	const BOLT_D0 = 300;		// ... D (north of the facade) BOLT_D0..BOLT_D1
	const BOLT_D1 = 2200;
	const GLOW_SCALE = 4.5;		// a bolt's glow, times the roof's scale
	const BOLT_THIN = 0.35;		// bolt width / length against the image (it is drawn far longer than it was)
	const THUNDER_MIN = 12;		// tics from the flash to the thunder
	const THUNDER_MAX = 70;

	Actor roof;
	int nextStrike;
	int thunderIn;
	double thunderVol;

	Default
	{
		+NOGRAVITY
		+NOBLOCKMAP
		+NOINTERACTION
		+NOTONAUTOMAP
		Radius 8;
		Height 16;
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
		// sizes in roof model units (x scale)
		//        frame  radius  turn (deg / tic)  z     alpha
		AddLayer(0,      1300,   0.2,              0,    1.0);
		AddLayer(1,      1180,   0.45,             1,    0.85);
		AddLayer(2,      390,    -0.12,            2,    0.75);
		AddLayer(3,      1750,   0.07,             -20,  1.0);
		nextStrike = STRIKE_FIRST + random[sky](0, 4 * TICRATE);
		thunderIn = -1;
	}

	void AddLayer(int frame, double radius, double turn, double dz, double alpha)
	{
		let l = SurvSkyPortalLayer(Spawn("SurvSkyPortalLayer", pos + (0, 0, dz * scale.y), NO_REPLACE));
		if (!l) return;
		l.frame = frame;
		l.turn = turn;
		l.angle = random[sky](0, 359);
		double s = radius * scale.x / 256.;	// the images are 512 across
		l.scale = (s, s);
		l.alpha = alpha;
		l.baseAlpha = alpha;
		if (frame == 3) l.A_SetRenderStyle(alpha, STYLE_Translucent);
	}

	override void Tick()
	{
		Super.Tick();
		if (thunderIn >= 0 && thunderIn-- == 0)
			S_StartSound("surv/thunder", CHAN_AUTO, CHANF_DEFAULT, thunderVol, ATTN_NONE);
		if (--nextStrike > 0) return;
		nextStrike = random[sky](STRIKE_MIN, STRIKE_MAX);
		Strike();
		if (random[sky](0, 2) == 0) Strike(random[sky](6, 14));	// sometimes a second one right after
	}

	// A double strike now (the opening cutscene, as the camera looks up at the sky).
	static void StrikeNow()
	{
		let it = ThinkerIterator.Create("SurvSkyPortal");
		SurvSkyPortal p;
		while ((p = SurvSkyPortal(it.Next())) != null)
		{
			p.nextStrike = random[sky](STRIKE_MIN, STRIKE_MAX);
			p.Strike();
			p.Strike(random[sky](12, 16));
		}
	}

	void Strike(int delay = 0)
	{
		if (!roof) return;
		// down to the eave's height: the roof surface hides the rest (roof faces south: D = north)
		Vector2 off = (frandom[sky](-BOLT_HW, BOLT_HW), frandom[sky](BOLT_D0, BOLT_D1)) * roof.scale.x;
		Vector3 at = (roof.pos.xy + off, roof.pos.z);
		let b = SurvLightningBolt(Spawn("SurvLightningBolt", at, NO_REPLACE));
		if (!b) return;
		b.frame = random[sky](0, 3);
		// the bolt reaches from the portal's plane down to the eave (sprites draw 1.2x tall)
		double s = (pos.z - at.z) / (768 * 1.2);
		b.scale = (s * BOLT_THIN * (random[sky](0, 1) ? 1 : -1), s);
		b.delay = delay;
		let g = Spawn("SurvLightningGlow", (at.xy, pos.z), NO_REPLACE);
		if (g)
		{
			g.scale = (GLOW_SCALE, GLOW_SCALE * 0.8) * scale.x;
			b.glow = g;
		}
		if (delay == 0)
		{
			thunderIn = random[sky](THUNDER_MIN, THUNDER_MAX);
			thunderVol = frandom[sky](0.55, 1.0);
		}
	}
}

// One turning layer of the portal: a flat sprite in the cloud deck, fullbright.
class SurvSkyPortalLayer : Actor
{
	double turn, baseAlpha;

	Default
	{
		+NOGRAVITY
		+NOBLOCKMAP
		+NOINTERACTION
		+NOTONAUTOMAP
		+FLATSPRITE
		+BRIGHT
		RenderStyle "Add";
	}
	States
	{
	Spawn:
		SVVX A -1;
		Stop;
	}

	override void Tick()
	{
		Super.Tick();
		angle += turn;
		if (frame == 2) alpha = baseAlpha * (0.85 + 0.15 * sin(level.maptime * 3.1));	// the core throbs
	}
}

// A lightning bolt: flickers through FLICKER (alpha per tic), lighting its glow and the canyon.
class SurvLightningBolt : Actor
{
	static const double FLICKER[] = { 1, 1, 0.9, 0.15, 0, 0.8, 1, 0.6, 0.1, 0.5, 0.35, 0.2, 0.1, 0.05 };
	const FLASH = 0.55;			// SurvDayNight.flash at full brightness

	int delay, t;
	Actor glow;

	Default
	{
		+NOGRAVITY
		+NOBLOCKMAP
		+NOINTERACTION
		+NOTONAUTOMAP
		+BRIGHT
		RenderStyle "Add";
	}
	States
	{
	Spawn:
		SVLZ A -1;
		Stop;
	}

	override void Tick()
	{
		Super.Tick();
		if (delay > 0)
		{
			delay--;
			alpha = 0;
			if (glow) glow.alpha = 0;
			return;
		}
		if (t >= FLICKER.Size())
		{
			if (glow) glow.Destroy();
			Destroy();
			return;
		}
		if (t == 0)			// the strike itself, faint: far off in the storm (thunder follows: SurvSkyPortal)
			S_StartSound("surv/lightning", CHAN_AUTO, CHANF_DEFAULT, frandom[sky](0.25, 0.4), ATTN_NONE);
		double a = FLICKER[t++];
		alpha = a;
		if (glow) glow.alpha = a * 0.5;
		let dn = SurvDayNight.Get();
		if (dn) dn.flash = max(dn.flash, a * FLASH);
	}
}

class SurvLightningGlow : Actor
{
	Default
	{
		+NOGRAVITY
		+NOBLOCKMAP
		+NOINTERACTION
		+NOTONAUTOMAP
		+BRIGHT
		RenderStyle "Add";
		Alpha 0;
	}
	States
	{
	Spawn:
		SVLZ E -1;
		Stop;
	}
}
