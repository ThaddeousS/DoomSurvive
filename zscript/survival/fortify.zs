// Placeable fortifications.

class SurvBarricadeKit : Inventory
{
	const PLACE_DIST = 40;

	int stackSize;	// items per inventory block
	property StackSize: stackSize;

	Default
	{
		+INVENTORY.INVBAR
		Tag "Barricade Kit";
		Inventory.Amount 1;
		Inventory.MaxAmount 999;	// the real limit is inventory blocks
		Inventory.InterHubAmount 999;
		SurvBarricadeKit.StackSize 2;
		Inventory.Icon "SVBKA0";
		Inventory.PickupSound "misc/i_pkup";
		Inventory.PickupMessage "Picked up a barricade kit.";
	}

	override bool Use(bool pickup)
	{
		if (pickup || !Owner) return false;
		let p = SurvivorPlayer(Owner);
		double barRadius = GetDefaultByType("SurvBarricade").radius;
		double dist = Owner.radius + PLACE_DIST;

		// Don't build through walls.
		FLineTraceData t;
		Owner.LineTrace(Owner.angle, dist + barRadius, 0, TRF_THRUACTORS, 16, data: t);
		if (t.HitType != TRACE_HitNone)
		{
			if (p) p.Notify("Not enough room to put a barricade there.");
			return false;
		}

		let b = Actor.Spawn("SurvBarricade", Owner.Vec3Angle(dist, Owner.angle), ALLOW_REPLACE);
		if (!b) return false;
		b.angle = Owner.angle;
		b.SetZ(b.floorz);
		if (!b.TestMobjLocation() || abs(b.floorz - Owner.floorz) > 24)
		{
			b.Destroy();
			if (p) p.Notify("Not enough room to put a barricade there.");
			return false;
		}
		b.A_StartSound("misc/w_pkup", CHAN_BODY);
		if (p) p.Notify("Barricade placed.");
		return true;
	}

	States
	{
	Spawn:
		SVBK A -1;
		Stop;
	}
}

// Blocks movement and shots. Demons don't target it yet, but it stops them.
class SurvBarricade : Actor
{
	Default
	{
		Tag "Barricade";
		Health 200;
		Radius 24;
		Height 40;
		Mass 100000;
		PainChance 0;
		RenderStyle "Translucent";
		Alpha 1.0;
		+SOLID
		+SHOOTABLE
		+NOBLOOD
		+DONTTHRUST
		+NOTAUTOAIMED
		+NOICEDEATH
	}
	States
	{
	Spawn:
		SVBR A -1;
		Stop;
	Death:
		SVBR A 1
		{
			A_NoBlocking();
			A_StartSound("world/barrelx", CHAN_BODY, 0, 0.5);
		}
		SVBR A 1 A_FadeOut(0.08);
		Wait;
	}
}
