// Wrecked vehicles (CANYON's canyon). 3D models in meshes/
// (military_truck, supply_box, tunnel_headwall, fence).

// Abandoned military cargo truck, burnt out and still burning. Not solid itself: a
// square box can't cover a long truck at an angle, so it spawns SurvTruckBlockers
// along its length. It also sets its own fires (SurvFire) on the engine, cab and bed.
// arg0: 0 burnt (canvas holed), 1 canvas burnt away, 2 turned over on its side.
// arg1: 1 = not burning.
// Upright trucks have the tailgate down and a searchable SurvMilitarySupplyBox at the
// back of the bed (food and water); the rear blocker passes use on to it.
class SurvMilitaryTruck : SurvProp
{
	const LENGTH = 224;
	const BED_TOP = 34;		// cargo bed floor, above the truck's base

	Default
	{
		Tag "Military Truck";
		Radius 40;
		Height 96;
		-SOLID
		+NOBLOCKMAP
	}
	States
	{
	Spawn:
		SVTK A -1;
		Stop;
	Stripped:
		SVTK B -1;
		Stop;
	Overturned:
		SVTK C -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Stripped");
		if (v == 2) return ResolveState("Overturned");
		return null;
	}

	// World position of a point in model space (x across from the left seen from the
	// front, y from the back, z up; the model is centred on the actor).
	Vector3 ModelPoint(double mx, double my, double mz)
	{
		double w = args[0] == 2 ? 96 : 80;
		Vector2 fwd = (cos(angle), sin(angle));
		Vector2 right = (cos(angle - 90), sin(angle - 90));
		return (pos.xy + fwd * (my - LENGTH / 2) + right * (mx - w / 2), pos.z + mz);
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		bool onSide = args[0] == 2;
		double r = onSide ? 48 : 40, h = onSide ? 80 : 96;
		SurvTruckBlocker rear;
		for (int i = -1; i <= 1; i++)
		{
			Vector2 at = pos.xy + (cos(angle), sin(angle)) * (i * (LENGTH / 2 - r));
			let b = SurvTruckBlocker(Spawn("SurvTruckBlocker", (at, pos.z)));
			if (b) b.A_SetSize(r, h);
			if (i == -1) rear = b;
		}
		if (!onSide)		// supply box on the bed by the open tailgate, facing out the back
		{
			let box = Spawn("SurvMilitarySupplyBox", ModelPoint(40, 22, BED_TOP));
			if (box)
			{
				box.angle = angle + 180;
				box.bSolid = false;		// the blockers already enclose it
				box.bNoGravity = true;
				if (rear) rear.proxy = box;
			}
		}
		if (args[1] == 1) return;
		// fires: model x, y, z, size (0 small .. 2 big)
		static const double FIRE_A[] = { 40, 200, 56, 2,  40, 165, 40, 1,  26, 90, 52, 1,  54, 40, 40, 1 };
		static const double FIRE_B[] = { 40, 200, 56, 1,  36, 60, 36, 2,  48, 112, 36, 1 };
		static const double FIRE_C[] = { 40, 200, 60, 2,  40, 160, 70, 1,  44, 80, 70, 1,  80, 114, 40, 0 };
		int n = args[0] == 1 ? FIRE_B.Size() : args[0] == 2 ? FIRE_C.Size() : FIRE_A.Size();
		for (int i = 0; i < n; i += 4)
		{
			double fx, fy, fz, fs;
			if (args[0] == 1) { fx = FIRE_B[i]; fy = FIRE_B[i + 1]; fz = FIRE_B[i + 2]; fs = FIRE_B[i + 3]; }
			else if (args[0] == 2) { fx = FIRE_C[i]; fy = FIRE_C[i + 1]; fz = FIRE_C[i + 2]; fs = FIRE_C[i + 3]; }
			else { fx = FIRE_A[i]; fy = FIRE_A[i + 1]; fz = FIRE_A[i + 2]; fs = FIRE_A[i + 3]; }
			let f = SurvFire(Spawn("SurvFire", ModelPoint(fx, fy, fz)));
			if (f)
			{
				f.size = int(fs);
				f.quiet = i > 0;		// one crackling sound per truck
			}
		}
	}
}

// Invisible solid block, part of a truck's collision. Bullets hit it (puffs, no damage).
// The rear one of an upright truck forwards use to the supply box behind it.
class SurvTruckBlocker : Actor
{
	Actor proxy;

	override bool Used(Actor user)
	{
		return proxy ? proxy.Used(user) : false;
	}

	Default
	{
		Radius 40;
		Height 96;
		+SOLID
		+SHOOTABLE
		+INVULNERABLE
		+NODAMAGE
		+NOBLOOD
		+DONTTHRUST
		+NOTAUTOAIMED
		+NOTONAUTOMAP
		RenderStyle "None";
	}
	States
	{
	Spawn:
		TNT1 A -1;
		Stop;
	}
}

// Olive-drab military supply box (model SVMB; searched = lid flipped open). Found on
// the back of the convoy's trucks; always holds water and rations.
class SurvMilitarySupplyBox : SurvContainer
{
	Default
	{
		+SURVCONTAINER.BREAKABLE
		Health 60;
		SurvContainer.Drops "SurvWoodScrap 2-4, SurvScrapMetal 1";
		SurvContainer.DebrisColor "80 88 52";
		SurvContainer.CrackFrames "AB";
		SurvContainer.CrackStart "C";
		Tag "Military Supply Box";
		Radius 16;
		Height 20;
		SurvContainer.LootTable "military_water";
		SurvContainer.ExtraLoot "military_rations";
	}
	States
	{
	Spawn:
		SVMB A -1;
		Stop;
	Searched:
		SVMB B -1;
		Stop;
	}
}

// The concrete face over CANYON's blocked road tunnel (model SVTH, 148 wide, 160 high).
// Drawn geometry, not a wall: it stands in front of the mouth's 3D-floor roof, whose
// side the renderer draws unlit. Placed at the portal line, facing the canyon, with
// UDMF height = the tunnel roof.
class SurvTunnelHeadwall : Actor
{
	Default
	{
		+NOGRAVITY
		+NOBLOCKMAP
		+NOINTERACTION
		Radius 8;
		Height 160;
	}
	States
	{
	Spawn:
		SVTH A -1;
		Stop;
	}
}

// CANYON perimeter chain-link fence (model SVFN). One length per actor, its post on the
// actor's position, the fence running to its right as seen from the front. arg0 = frame:
// for each length in FENCE_LENGTHS (64, 60, 63) intact / damaged / with a
// RESTRICTED sign, then 9 = a lone end post. Drawing only: the map's lines block.
class SurvFence : Actor
{
	Default
	{
		+NOGRAVITY
		+NOBLOCKMAP
		+NOINTERACTION
		Radius 4;
		Height 75;
	}
	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		frame = clamp(args[0], 0, 9);
	}
	States
	{
	Spawn:
		SVFN A -1;
		Stop;
	}
}

// The road gate at the tunnel cutting's mouth, rammed open: posts standing, both leaves
// lying on the road (model SVFG). Drawing only.
class SurvFenceGate : Actor
{
	Default
	{
		+NOGRAVITY
		+NOBLOCKMAP
		+NOINTERACTION
		Radius 8;
		Height 82;
	}
	States
	{
	Spawn:
		SVFG A -1;
		Stop;
	}
}
