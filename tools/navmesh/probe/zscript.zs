version "4.14"

// Loaded only by tools/navmesh/build_navmesh.js, beside the game: once the map has run PROBE_TIC tics (props have spawned
// their blockers), prints what blocks walking that the map's one-sided walls don't show: every solid actor's box and every
// blocking two-sided line, one "NAVSOLID" / "NAVLINE" line each, then "NAVPROBE END". The tool reads them from the log.
class SurvNavProbe : EventHandler
{
	const PROBE_TIC = 10;

	// A skybox room or a strip behind windows (the tool leaves those out): under the sky and no place for monsters. ATRIUM's
	// hall is under a sky ceiling too, but people walk there.
	static bool Unwalked(Sector s) { return s.GetTexture(Sector.ceiling) == skyflatnum && s.GetUDMFInt("user_nospawn"); }

	override void WorldTick()
	{
		if (level.maptime != PROBE_TIC) return;
		let it = ThinkerIterator.Create('Actor');
		Actor a;
		while (a = Actor(it.Next()))
		{
			if (!a.bSolid || a.player || a.bIsMonster || a is 'SurvNPC' && SurvNPC(a).Walks() || a.height <= 0 || a.radius <= 0
				|| Unwalked(a.CurSector)) continue;
			Console.Printf("NAVSOLID %.1f %.1f %.1f %.1f %.1f %s", a.pos.x, a.pos.y, a.pos.z, a.radius, a.height, a.GetClassName());
		}
		for (int i = 0; i < level.lines.Size(); i++)
		{
			let l = level.lines[i];
			if (!l.backsector || !(l.flags & (Line.ML_BLOCKING | Line.ML_BLOCKEVERYTHING | Line.ML_BLOCKMONSTERS))
				|| Unwalked(l.frontsector) && Unwalked(l.backsector)) continue;
			double floor = min(l.frontsector.floorplane.ZAtPoint(l.v1.p), l.backsector.floorplane.ZAtPoint(l.v1.p));
			Console.Printf("NAVLINE %.1f %.1f %.1f %.1f %.1f", l.v1.p.x, l.v1.p.y, l.v2.p.x, l.v2.p.y, floor);
		}
		Console.Printf("NAVPROBE END");
	}
}
