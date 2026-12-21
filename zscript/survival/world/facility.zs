// CANYON's facility: one huge 3D model (SVFC, tools/make/make_facility.py) standing on the flat
// site behind the canyon's north edge, its origin at the facade's centre (the entrance),
// facing south. Drawing only: the map's facade wall and the site sector block.
// The model comes in five parts, one per material (A concrete, B windows, C metal, D vents,
// E glazing: the engine takes at most 32 surfaces per model). The map thing shows part A and
// spawns a SurvFacilityPart for each of the others, on the same spot. The window and glazing
// parts have night copies (F, G: the same geometry, some panes lit dim red, brightmapped);
// those parts swap to them while the night sky is up (SurvDayNight.NightSkyNow) and back.
// RenderRadius: an actor is drawn only when a sector it is linked into is seen, and this
// one is thousands of units across, so it is linked into every sector its model covers.

// One part of a model in parts, maybe with a night copy it swaps to (checked every
// LIGHT_CHECK_TICS; the part class calls UpdateLights from its Tick).
mixin class SurvLitPart
{
	StateLabel dayState, nightState;	// nightState null: the same by night
	bool lit;

	void SetPart(StateLabel day, StateLabel night)
	{
		dayState = day;
		nightState = night;
		SetStateLabel(day);
		UpdateLights(true);
	}

	void UpdateLights(bool force = false)
	{
		if (nightState == null) return;
		bool want = SurvDayNight.NightSkyNow();
		if (want == lit && !force) return;
		lit = want;
		SetStateLabel(lit ? nightState : dayState);
	}
}

class SurvFacility : Actor
{
	const LIGHT_CHECK_TICS = 35;

	Default
	{
		+NOGRAVITY
		+NOBLOCKMAP
		+NOINTERACTION
		+NOTONAUTOMAP
		Radius 8;
		Height 16;
		RenderRadius 5200;
	}
	States
	{
	Spawn:
		SVFC A -1;
		Stop;
	PartB:
		SVFC B -1;
		Stop;
	PartC:
		SVFC C -1;
		Stop;
	PartD:
		SVFC D -1;
		Stop;
	PartE:
		SVFC E -1;
		Stop;
	PartBNight:
		SVFC F -1;
		Stop;
	PartENight:
		SVFC G -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		if (self is "SurvFacilityPart") return;
		static const StateLabel PARTS[] = { "PartB", "PartC", "PartD", "PartE" };
		static const StateLabel NIGHT[] = { "PartBNight", null, null, "PartENight" };
		for (int i = 0; i < PARTS.Size(); i++)
		{
			let p = SurvFacilityPart(Spawn("SurvFacilityPart", pos, NO_REPLACE));
			if (!p) continue;
			p.angle = angle;
			p.scale = scale;
			p.SetPart(PARTS[i], NIGHT[i]);
		}
	}
}

class SurvFacilityPart : SurvFacility
{
	mixin SurvLitPart;

	override void Tick()
	{
		Super.Tick();
		if (level.maptime % LIGHT_CHECK_TICS == 0) UpdateLights();
	}
}

// CANYON's sky roof (20117): the facility's sloped part alone (SVSR, make_facility.py sky_roof(): the
// in-game hip roof's geometry and scale, hazier textures, origin at the eave), standing in the 3D
// skybox room (build_canyon.py sky_room()) with the eave on the horizon, scaled way up by the map
// thing's UDMF scalex / scaley (make_sky_portal.py ROOF_SCALE, twice that up: ROOF_STRETCH). Parts: A concrete (this actor), C metal,
// D vents, E glazing (night copy G: panes lit dim red); the roof has no window grid (B / F).
// It carries the sky portal: a SurvSkyPortal spawned above it at model-space (0, arg0, arg1)
// (depth north of the facade, height over the eave), scaled with it.
class SurvSkyRoof : Actor
{
	Default
	{
		+NOGRAVITY
		+NOBLOCKMAP
		+NOINTERACTION
		+NOTONAUTOMAP
		Radius 8;
		Height 16;
		RenderRadius 16000;
	}
	States
	{
	Spawn:
		SVSR A -1;
		Stop;
	PartC:
		SVSR C -1;
		Stop;
	PartD:
		SVSR D -1;
		Stop;
	PartE:
		SVSR E -1;
		Stop;
	PartENight:
		SVSR G -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		if (self is "SurvSkyRoofPart") return;
		static const StateLabel PARTS[] = { "PartC", "PartD", "PartE" };
		static const StateLabel NIGHT[] = { null, null, "PartENight" };
		for (int i = 0; i < PARTS.Size(); i++)
		{
			let p = SurvSkyRoofPart(Spawn("SurvSkyRoofPart", pos, NO_REPLACE));
			if (!p) continue;
			p.angle = angle;
			p.scale = scale;
			p.SetPart(PARTS[i], NIGHT[i]);
		}
		// model space: x east, D north (the roof faces south, angle 270), z up
		let sp = SurvSkyPortal(Spawn("SurvSkyPortal", pos + (0, args[0] * scale.x, args[1] * scale.y), NO_REPLACE));
		if (sp)
		{
			sp.scale = scale;
			sp.roof = self;
		}
	}
}

class SurvSkyRoofPart : SurvSkyRoof
{
	mixin SurvLitPart;

	override void Tick()
	{
		Super.Tick();
		if (level.maptime % SurvFacility.LIGHT_CHECK_TICS == 0) UpdateLights();
	}
}
