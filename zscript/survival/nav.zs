// Navigation meshes: zdoom-pathfinding (zscript/survival/lib/znav + lib/zjson, MIT, by disasteroftheuniverse) reads
// models/nav/<MAP>.json, built by tools/navmesh/build_navmesh.js (only maps with one: OFFICE for now).
//
// SurvNav (MAPINFO event handler) gives a map with a mesh its ZNavThinker (the library's holder of the parsed mesh) the
// first time it loads. The thinker is saved with the map, so a save or a hub return finds it again; one only goes missing
// in a save made before the map had a mesh, and is made then. The library's own ZNavHandler isn't registered (it only
// makes one on a map's very first load) and its ZNavAgent isn't used: an actor keeps a SurvNavPath and steps along it.
class SurvNav : EventHandler
{
	override void WorldLoaded(WorldEvent e)
	{
		if (Find() || !ZNavParser.CheckForNavMesh(level.MapName)) return;
		let nt = ZNavThinker(new("ZNavThinker"));
		nt.init(level.MapName);
	}

	static ZNavThinker Find()
	{
		let it = ThinkerIterator.Create("ZNavThinker");
		return ZNavThinker(it.Next());
	}

	// This map's mesh, or null.
	static ZNavMesh Mesh()
	{
		let nt = Find();
		return nt ? nt.NavMesh : null;
	}
}

// One actor's way to a goal along the mesh. Step() moves it one tic: it finds a route (the library's A* and funnel) and
// walks it point to point with TryMove, sliding round what's in its way, and finds a new one when the goal has moved or
// it got stuck. On a map without a mesh it walks straight at the goal. The actor stays in the mesh group (connected
// area) it was in when the path was made (Init): a goal outside it is reached as near as that group goes.
class SurvNavPath play
{
	enum EStep { STEP_MOVING, STEP_ARRIVED, STEP_BLOCKED }

	const ARRIVE = 6;			// this close to a point = there
	const REPATH_MOVED = 48;	// the goal this far from where the route was made to: a new route
	const REPATH_TICS = 70;		// and at least this often anyway, while it's being followed
	const STUCK_TICS = 12;		// tics without moving before a new route ...
	const STUCK_GIVE_UP = 4;	// ... and new routes that didn't help before STEP_BLOCKED
	const WALK_TURN = 70;		// facing further than this from the way: only turn

	ZNavMesh mesh;
	int group;
	ZNavRoute route;
	int at;						// the route point it is walking to
	Vector2 routeGoal;
	bool hasRoute;
	int routeAge;
	int stuck, stuckRepaths;

	static SurvNavPath Create(Actor mo)
	{
		let p = new("SurvNavPath");
		p.Init(mo);
		return p;
	}

	void Init(Actor mo)
	{
		mesh = SurvNav.Mesh();
		route = ZNavRoute.create();
		if (mesh) group = mesh.getNearestGroupID(mo.pos, true);
		Reset();
	}

	void Reset()
	{
		hasRoute = false;
		stuck = stuckRepaths = 0;
	}

	bool MakeRoute(Actor mo, Vector3 goal)
	{
		routeGoal = goal.xy;
		routeAge = 0;
		hasRoute = true;
		at = 1;
		route.clear();
		if (!mesh) mesh = SurvNav.Mesh();
		if (!mesh || group < 0)
		{
			route.push(mo.pos);
			route.push(goal);
			return true;
		}
		let node = ZNavMesh.getClosestNodeIn(goal, mesh.groups[group].nodes, true);		// the polygon holding it, if one does
		if (node && !ZNavMesh.isVectorInNode(goal, node)) goal = node.constrainPoint(goal);	// as near as it can go
		return mesh.FindPath(group, mo.pos, goal, route) && route.size() > 1;
	}

	Vector2 Point(int i)
	{
		Vector3 p = route.get(i);
		return p.xy;
	}

	// One tic toward goal at speed, turning the actor at most turn degrees a tic to face its way.
	int Step(Actor mo, Vector3 goal, double speed, double turn)
	{
		if (!hasRoute || (goal.xy - routeGoal).Length() > REPATH_MOVED || ++routeAge > REPATH_TICS)
			MakeRoute(mo, goal);
		if (route.size() < 2) return STEP_BLOCKED;
		// past every point it's close enough to (the last one is the goal)
		while (at < route.size() && (Point(at) - mo.pos.xy).Length() <= max(ARRIVE, speed))
			at++;
		if (at >= route.size())
		{
			Reset();
			return STEP_ARRIVED;
		}
		Vector2 way = Point(at) - mo.pos.xy;
		double dir = VectorAngle(way.x, way.y);
		mo.A_SetAngle(mo.angle + clamp(Actor.deltaangle(mo.angle, dir), -turn, turn), SPF_INTERPOLATE);
		if (abs(Actor.deltaangle(mo.angle, dir)) > WALK_TURN) return STEP_MOVING;		// turning round first
		double step = min(speed, way.Length());
		static const double TRIES[] = { 0, 30, -30, 60, -60 };
		for (int i = 0; i < TRIES.Size(); i++)
		{
			if (mo.TryMove(mo.pos.xy + Actor.AngleToVector(dir + TRIES[i], step), 0))
			{
				stuck = 0;
				return STEP_MOVING;
			}
		}
		if (++stuck < STUCK_TICS) return STEP_MOVING;
		stuck = 0;
		if (++stuckRepaths > STUCK_GIVE_UP)
		{
			Reset();
			return STEP_BLOCKED;
		}
		MakeRoute(mo, goal);
		return STEP_MOVING;
	}
}
