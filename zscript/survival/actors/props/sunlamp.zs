// The sun lamp (ednum 20219, model SVSU: make_props.py sun_lamp, after references/sun_lamp.jpg; its power cable runs into a
// floor socket, part of the same model): a man-sized machine that fills the room it stands in with simulated sunlight.
// While it is on (and the map has power, SurvFacilityPower.MapPowered):
//  - its room keeps its daytime lighting whatever the hour: SurvDayNight.ApplyLight gives the room's sectors their own
//    colour (no emergency red) and SurvCeilingLights there show their day light (SurvDayNight.IndoorNightAt);
//  - no night creature comes through a portal in it (SurvWaves.TrySpot / WallPortal ask Shields), and every living
//    night creature (SurvNightSpawn) in it is taken away by a portal as at dawn (SurvWaves.LeaveByPortal, every
//    CLEAR_CHECK tics: one walking in, or there when it is switched on).
// The room = the sectors reached from its own through two-sided lines that don't block (a shut door, a glass wall stops
// it), only lines within its reach (arg1, 0 = DEFAULT_REACH) of it; Shields also takes only spots within that reach on its
// storey (STOREY_UP over its floor). Use switches it on / off. arg0 1 = starts off. Not breakable: nothing hurts it
// (not shootable, INVULNERABLE / NODAMAGE, not a SurvBreakable prop: no BREAKABLE flag, so swings, acid and chargers
// leave it be).
class SurvSunLamp : SurvDeadFixture
{
	const DEFAULT_REACH = 640;			// how far the room may reach from the lamp
	const STOREY_UP = 128;		// spawn spots higher than this over its floor are another storey
	const LIGHT_SIZE = 420;
	const POWER_CHECK = 35;
	const CLEAR_CHECK = 10;		// tics between looks for creatures in its room

	bool on;
	bool powered;

	Default
	{
		Tag "Sun Lamp";
		Radius 20;
		Height 72;
		RenderRadius 96;
		-SHOOTABLE
		+INVULNERABLE
		+NODAMAGE
		+NOTARGET
		SurvDeadFixture.Prompt "Turn Off Sun Lamp";
	}
	States
	{
	Spawn:
		SVSU A -1;
		Stop;
	Off:
		SVSU B -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		on = args[0] != 1;
		powered = SurvFacilityPower.MapPowered();
		Show();
	}

	int Reach() const { return args[1] > 0 ? args[1] : DEFAULT_REACH; }

	// Shining: switched on, and the map has power.
	clearscope bool Shines() const { return on && powered; }

	override String GetPrompt() const
	{
		return on ? "Turn Off Sun Lamp" : "Turn On Sun Lamp";
	}

	override bool Used(Actor user)
	{
		let p = SurvivorPlayer(user);
		if (!p) return false;
		on = !on;
		A_StartSound("surv/sunlampswitch", CHAN_BODY);
		if (on && !powered) p.Notify("The sun lamp has no power.");
		Show();
		return true;
	}

	override void Tick()
	{
		Super.Tick();
		if (level.maptime % POWER_CHECK == 0 && SurvFacilityPower.MapPowered() != powered)
		{
			powered = !powered;
			Show();
		}
		if (Shines() && level.maptime % CLEAR_CHECK == 0) SendCreaturesHome();
	}

	// Every living night creature in its room leaves through a portal, as at dawn: only ones still tagged (not already
	// leaving); one still held by its arrival portal goes back through that one (LeaveByPortal).
	void SendCreaturesHome()
	{
		Array<Actor> leaving;
		let it = ThinkerIterator.Create("Actor", Thinker.STAT_DEFAULT);
		Actor a;
		while (a = Actor(it.Next()))
		{
			if (!a.bIsMonster || a.health <= 0) continue;
			if (!Covers(a.pos) || !a.FindInventory("SurvNightSpawn")) continue;
			leaving.Push(a);
		}
		for (int i = 0; i < leaving.Size(); i++)
		{
			leaving[i].TakeInventory("SurvNightSpawn", 1);	// the portal has it now: not sent twice
			SurvWaves.LeaveByPortal(leaving[i]);
		}
	}

	// Is spot in its room, within its reach, on its storey (while it shines)?
	bool Covers(Vector3 spot)
	{
		if (!Shines()) return false;
		let dn = SurvDayNight.Get();
		Sector sec = level.PointInSector(spot.xy);
		if (!dn || !sec || !dn.SunLit(sec)) return false;
		if ((spot.xy - pos.xy).Length() > Reach()) return false;
		return abs(spot.z - floorz) <= STOREY_UP;
	}

	override void OnDestroy()
	{
		SurvDayNight.SunChanged();
		Super.OnDestroy();
	}

	// The model, light and hum for its state; the room's lighting follows.
	void Show()
	{
		if (Shines()) SetStateLabel('Spawn');
		else SetStateLabel('Off');
		if (Shines())
		{
			A_AttachLight('SurvSun', DynamicLight.PointLight, Color(255, 238, 206), LIGHT_SIZE, 0,
				DynamicLight.LF_ATTENUATE | DynamicLight.LF_DONTLIGHTSELF, (0, 0, 60));
			A_StartSound("surv/sunlamphum", CHAN_7, CHANF_LOOPING, 0.45, ATTN_STATIC);
		}
		else
		{
			A_RemoveLight('SurvSun');
			A_StopSound(CHAN_7);
		}
		SurvDayNight.SunChanged();
	}

	// Marks the sectors of its room in lit (one flag per sector of the map).
	void MarkRoom(out Array<int> lit)
	{
		Array<Sector> todo;
		todo.Push(CurSector);
		lit[CurSector.Index()] = 1;
		double far = Reach();
		while (todo.Size())
		{
			Sector s = todo[todo.Size() - 1];
			todo.Pop();
			for (int i = 0; i < s.lines.Size(); i++)
			{
				Line l = s.lines[i];
				if (!(l.flags & Line.ML_TWOSIDED) || (l.flags & (Line.ML_BLOCKING | Line.ML_BLOCKEVERYTHING))) continue;
				if (LineDistance(l) > far) continue;
				Sector o = l.frontsector == s ? l.backsector : l.frontsector;
				if (!o || lit[o.Index()]) continue;
				lit[o.Index()] = 1;
				todo.Push(o);
			}
		}
	}

	// The distance from the lamp to the nearest point of line l.
	double LineDistance(Line l) const
	{
		Vector2 a = l.v1.p, d = l.delta;
		double len2 = d dot d;
		double t = len2 > 0 ? clamp(((pos.xy - a) dot d) / len2, 0, 1) : 0;
		return (pos.xy - (a + d * t)).Length();
	}

	// Is pos in the room of a shining sun lamp (no creature may come through a portal there)?
	static bool Shields(Vector3 spot)
	{
		let it = ThinkerIterator.Create("SurvSunLamp");
		SurvSunLamp l;
		while (l = SurvSunLamp(it.Next())) if (l.Covers(spot)) return true;
		return false;
	}
}
