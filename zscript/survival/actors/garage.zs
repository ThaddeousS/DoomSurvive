// BASEMENT01's parking garage (after references/garage/entrance.jpg: its look only): parked cars,
// the pay station, hanging direction signs, railings, bollards, fluorescent tube fixtures, the
// ventilation hum and the jammed exit shutter. 3D models in meshes/ (tools/make_props.py).

// A car left in a parking bay. arg0 the body: 0 two door coupe, 1 compact saloon, 2 long saloon (made-up
// designs, no badges); arg1 its paint: 0 white, 1 blue, 2 red, 3 gray, 4 black. Searchable (loot "car"): glovebox, boot, seats. Not solid
// itself: a square box can't cover a long car at an angle, so it spawns three SurvTruckBlockers along
// its length that pass use and the look prompt on to it.
class SurvParkedCar : SurvContainer
{
	static const int LENGTHS[] = { 160, 168, 176 };	// per arg0 (props_scans CAR_BODIES)
	const COLOURS = 5;								// per arg1 (props_scans CAR_COLOURS)
	const HALF_W = 33;
	const CAR_H = 52;

	Default
	{
		Tag "Car";
		Radius 33;
		Height 52;
		-SOLID
		+NOBLOCKMAP
		SurvContainer.LootTable "car";
	}
	States
	{
	Spawn:
	Searched:
		SVCV A -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		double length = LENGTHS[clamp(args[0], 0, 2)];
		for (int i = -1; i <= 1; i++)		// both ends and the middle: no gap a player fits through
		{
			Vector2 at = pos.xy + (cos(angle), sin(angle)) * (i * (length / 2 - HALF_W));
			let b = SurvTruckBlocker(Spawn("SurvTruckBlocker", (at, pos.z)));
			if (!b) continue;
			b.A_SetSize(HALF_W, CAR_H);
			b.proxy = self;
		}
	}

	override void Tick()
	{
		Super.Tick();
		frame = clamp(args[0], 0, 2) * COLOURS + clamp(args[1], 0, COLOURS - 1);	// body and paint, in whatever state
	}
}

// A parking pay machine (searchable, loot "pay_station": coins are no use, its parts are).
class SurvPayStation : SurvContainer
{
	Default
	{
		Tag "Pay Station";
		Radius 12;
		Height 60;
		SurvContainer.LootTable "pay_station";
	}
	States
	{
	Spawn:
	Searched:
		SVPY A -1;
		Stop;
	}
}

// A direction sign on two rods from the ceiling (lettering on both faces; the back has its
// arrows swapped, so they point the same way in the world). arg0: 0 ELEVATORS ^, 1 < PARKING,
// 2 PARKING >, 3 EXIT ^, 4 OFFICE, 5 LEVEL B1. Hangs itself under the ceiling.
class SurvHangingSign : SurvProp
{
	const MODEL_H = 43.2;		// 36 units of model, drawn 1.2 times as tall

	Default
	{
		Tag "Sign";
		Radius 16;
		Height 43;
		-SOLID
		+NOGRAVITY
		+NOBLOCKMAP
	}
	States
	{
	Spawn:
		SVHS A -1;
		Stop;
	Parking1:
		SVHS B -1;
		Stop;
	Parking2:
		SVHS C -1;
		Stop;
	Exit:
		SVHS D -1;
		Stop;
	Office:
		SVHS E -1;
		Stop;
	Level:
		SVHS F -1;
		Stop;
	Stairs:
		SVHS G -1;
		Stop;
	StairsUp:
		SVHS H -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Parking1");
		if (v == 2) return ResolveState("Parking2");
		if (v == 3) return ResolveState("Exit");
		if (v == 4) return ResolveState("Office");
		if (v == 5) return ResolveState("Level");
		if (v == 6) return ResolveState("Stairs");
		if (v == 7) return ResolveState("StairsUp");
		return null;
	}
	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		SetOrigin((pos.xy, ceilingz - MODEL_H), false);
	}
}

// 64 units of yellow pipe railing (the elevator landing's edge). Drawing only: the map's
// blocking line under it is the collision.
class SurvRailing : SurvProp
{
	Default
	{
		Tag "Railing";
		Radius 16;
		Height 36;
		-SOLID
		+NOBLOCKMAP
	}
	States
	{
	Spawn:
		SVRL A -1;
		Stop;
	}
}

// A steel handrail along a stair wall, one flight long (BASEMENT01's stairwell). Its back at its position, the
// middle on the steps' nosing line; arg0 0 = the high end on its right seen from the front, 1 = on its left.
// Drawing only.
class SurvStairRail : SurvProp
{
	Default
	{
		Tag "Handrail";
		Radius 2;
		Height 40;
		RenderRadius 96;	// the model reaches 74 either way: drawn when any of that is seen, not only its middle
		-SOLID
		+NOGRAVITY
		+NOBLOCKMAP
	}
	States
	{
	Spawn:
		SVHR A -1;
		Stop;
	Mirrored:
		SVHR B -1;
		Stop;
	}
	override State VariantState(int v)
	{
		return v == 1 ? ResolveState("Mirrored") : null;
	}
}

// A yellow steel bollard.
class SurvBollard : SurvProp
{
	Default
	{
		Tag "Bollard";
		Radius 5;
		Height 36;
	}
	States
	{
	Spawn:
		SVBL A -1;
		Stop;
	}
}

// A fluorescent batten fixture under the ceiling with its light (a SurvCeilingLight: arg1
// mode; flickering ones are shot up: one tube gone, the housing bent).
class SurvTubeLight : SurvCeilingLight
{
	const MODEL_H = 4.8;		// 4 units of model, drawn 1.2 times as tall

	Default
	{
		Radius 26;
		Height 5;
		RenderStyle "Normal";
	}
	States
	{
	Spawn:
		SVTL A -1;
		Stop;
	Off:
		SVTL B -1;
		Stop;
	ShotLit:
		SVTL C -1;
		Stop;
	ShotOff:
		SVTL D -1;
		Stop;
	}

	override Color LightColor() const { return Color(226, 238, 255); }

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

// A looping background sound where it stands (arg0: 0 the garage's ventilation hum).
class SurvAmbience : Actor
{
	static const Sound SOUNDS[] = { "surv/garagehum" };

	Default
	{
		+NOINTERACTION
		+NOBLOCKMAP
		+NOGRAVITY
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
		A_StartSound(SOUNDS[clamp(args[0], 0, SOUNDS.Size() - 1)], CHAN_BODY, CHANF_LOOPING, 0.7, 1.4);
	}
}

// The garage's vehicle exit, a steel roller shutter (the wall texture), jammed: using it only
// tells so. An invisible box in front of it.
class SurvJammedShutter : SurvDeadFixture
{
	Default
	{
		Tag "Roller Shutter";
		Radius 48;
		Height 96;
		-SOLID
		+NOGRAVITY
		RenderStyle "None";
		SurvDeadFixture.Prompt "Open Shutter";
		SurvDeadFixture.UseMessage "The shutter won't budge. Something heavy has buckled it from the outside.";
	}
	States
	{
	Spawn:
		TNT1 A -1;
		Stop;
	}
	override bool Used(Actor user)
	{
		A_StartSound("surv/locked", CHAN_AUTO);
		return Super.Used(user);
	}
}
