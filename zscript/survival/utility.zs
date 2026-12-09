// MAP02's mechanical / janitor room (behind a locked steel swing door off the lobby):
// a wrecked backup generator that still spits sparks, lockers, janitorial gear.
// All voxel props (models from tools/make_voxels.py, utility_props()).

// Diesel backup generator on a skid, 48 wide x 96 long (front = the actor's angle), its
// control panel torn open and shorting out. Not solid itself: two SurvTruckBlockers along
// its length give it a long footprint and forward use / the look prompt to it.
class SurvGenerator : SurvDeadFixture
{
	const LENGTH = 96;
	const PANEL_Y = 76;		// model space: the open control panel (sparks come out of it)
	const PANEL_Z = 40;

	Default
	{
		Tag "Generator";
		Radius 24;
		Height 60;
		-SOLID
		SurvDeadFixture.Prompt "Use Generator";
		SurvDeadFixture.UseMessage "\cgThe generator is wrecked. Its control panel spits sparks.";
	}
	States
	{
	Spawn:
		SVGN A -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		A_StartSound("surv/hum", CHAN_7, CHANF_LOOPING, 0.35, ATTN_STATIC);
		for (int i = -1; i <= 1; i += 2)
		{
			let b = SurvTruckBlocker(Spawn("SurvTruckBlocker", (pos.xy + (cos(angle), sin(angle)) * (i * 24), pos.z)));
			if (b)
			{
				b.A_SetSize(26, 58);
				b.proxy = self;
			}
		}
	}

	override void Tick()
	{
		Super.Tick();
		if (IsFrozen()) return;
		if (Random[SurvSpark](0, 99) < 5) Sparks();
		else if (GetAge() % 4 == 0) A_RemoveLight('SurvSpark');
	}

	// World position of a model-space point (y along the length from the back, z up).
	Vector3 PanelPos()
	{
		return (pos.xy + (cos(angle), sin(angle)) * (PANEL_Y - LENGTH / 2) + (cos(angle - 90), sin(angle - 90)) * 24,
			pos.z + PANEL_Z);
	}

	void Sparks()
	{
		Vector3 at = PanelPos();
		Vector2 dir = (cos(angle - 90), sin(angle - 90));		// the panel faces the generator's right side
		for (int i = Random[SurvSpark](5, 10); i > 0; i--)
		{
			double s = FRandom[SurvSpark](1, 3);
			A_SpawnParticle(Random[SurvSpark](0, 1) ? Color(255, 210, 60) : Color(255, 255, 230),
				SPF_FULLBRIGHT, Random[SurvSpark](12, 26), 2, 0,
				at.x - pos.x, at.y - pos.y, at.z - pos.z,
				dir.x * s + FRandom[SurvSpark](-1, 1), dir.y * s + FRandom[SurvSpark](-1, 1), FRandom[SurvSpark](0.5, 2.5),
				0, 0, -0.25);
		}
		// a brief flash on the walls and floor (not on itself: a voxel is lit as a whole)
		A_AttachLight('SurvSpark', DynamicLight.PointLight, Color(255, 200, 90), Random[SurvSpark](48, 80), 0,
			DynamicLight.LF_DONTLIGHTSELF | DynamicLight.LF_DONTLIGHTACTORS, (PANEL_Y - LENGTH / 2, 0, PANEL_Z));
		if (Random[SurvSpark](0, 2) == 0) A_StartSound("surv/spark", CHAN_AUTO, volume: 0.6, attenuation: ATTN_STATIC);
	}
}

// Janitor's cart: grey plastic frame, a yellow trash bag at one end, spray bottles and
// rolls on the shelves. Searchable; searched = the bottles and rolls gone.
class SurvJanitorCart : SurvContainer
{
	Default
	{
		Tag "Janitor's Cart";
		Radius 18;
		Height 38;
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "janitor";
	}
	States
	{
	Spawn:
		SVJC A -1;
		Stop;
	Searched:
		SVJC B -1;
		Stop;
	}
}

// Wire shelving against a wall, stacked with cleaning supplies. Searchable.
class SurvJanitorShelf : SurvContainer
{
	Default
	{
		Tag "Supply Shelf";
		Radius 20;
		Height 72;
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "janitor";
	}
	States
	{
	Spawn:
		SVJS A -1;
		Stop;
	Searched:
		SVJS B -1;
		Stop;
	}
}

// Yellow mop bucket on casters, wringer, the mop standing in it.
class SurvMopBucket : SurvProp
{
	Default
	{
		Tag "Mop Bucket";
		Radius 10;
		Height 20;
	}
	States
	{
	Spawn:
		SVMP A -1;
		Stop;
	}
}

// Folding "wet floor" A-frame sign. Not solid.
class SurvWetFloorSign : SurvProp
{
	Default
	{
		Tag "Wet Floor Sign";
		Radius 6;
		Height 26;
		-SOLID
	}
	States
	{
	Spawn:
		SVWF A -1;
		Stop;
	}
}
