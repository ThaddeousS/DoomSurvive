// Navigation meshes: zdoom-pathfinding (zscript/survival/lib/znav + lib/zjson, MIT, by disasteroftheuniverse) reads
// models/nav/<MAP>.json, built by tools/navmesh/build_navmesh.js (only maps with one: LOBBY, BASEMENT01, OFFICE, ATRIUM).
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

// One actor's way to a goal along the mesh, shared by the NPCs (SurvJane) and our monsters (SurvPathChaser). Step()
// moves it one step: it finds a route (the library's A* and funnel) and walks it point to point with TryMove, sliding
// round what's in its way, and finds a new one when the goal has moved or it got stuck. On a map without a mesh it walks
// straight at the goal. Each route is made in the mesh group (connected area) the actor is in at the time: a goal
// outside it (behind a shut door) is reached as near as that group goes, and Step says STEP_ARRIVED there.
class SurvNavPath play
{
	enum EStep { STEP_MOVING, STEP_ARRIVED, STEP_BLOCKED }

	const ARRIVE = 6;			// this close to a point = there
	const REPATH_MOVED = 48;	// the goal this far (or a quarter of the way to it, if more) from where the route was made to: a new route
	const REPATH_MIN = 10;		// but not more often than every this many tics (a crowd of monsters chasing one player)
	const REPATH_TICS = 70;		// and at least this often anyway, while it's being followed
	const STUCK_TICS = 12;		// steps without getting nearer the next point (sliding along something counts) before a new route ...
	const STUCK_GIVE_UP = 4;	// ... and new routes that didn't help before STEP_BLOCKED
	const WALK_TURN = 70;		// facing further than this from the way: only turn (Step's default)

	ZNavMesh mesh;
	int group;
	ZNavRoute route;
	int at;						// the route point it is walking to
	Vector2 routeGoal;
	bool hasRoute;
	int routeTime;				// level.maptime it was made
	int stuck, stuckRepaths;
	double nearest;				// the closest it has been to point `at`

	static SurvNavPath Create(Actor mo)
	{
		let p = new("SurvNavPath");
		p.route = ZNavRoute.create();
		p.mesh = SurvNav.Mesh();
		p.group = -1;
		p.Reset();
		return p;
	}

	void Reset()
	{
		hasRoute = false;
		stuck = stuckRepaths = 0;
	}

	bool MakeRoute(Actor mo, Vector3 goal)
	{
		routeGoal = goal.xy;
		routeTime = level.maptime;
		hasRoute = true;
		at = 1;
		nearest = double.infinity;
		route.clear();
		if (!mesh) mesh = SurvNav.Mesh();
		if (mesh) group = mesh.getNearestGroupID(mo.pos, true);
		if (!mesh || group < 0)
		{
			route.push(mo.pos);
			route.push(goal);
			return true;
		}
		return mesh.FindPath(group, OnMesh(mo.pos), OnMesh(goal), route) && route.size() > 1;
	}

	// The point itself if a polygon of the group holds it, else the nearest point on one. (The library's own clamp takes
	// the polygon whose middle is nearest, which beside a long counter can be one on its far side: a player behind LOBBY's
	// front desk was then "reached" in front of it.)
	Vector3 OnMesh(Vector3 p)
	{
		Vector3 best = p;
		double bestDist = double.infinity;
		for (int i = 0; i < mesh.groups[group].nodes.Size(); i++)
		{
			let node = mesh.groups[group].nodes[i];
			if (node.flags & (NAV_ARC | NAV_LEAP | NAV_LAND)) continue;
			if (ZNavMesh.isVectorInNode(p, node)) return p;
			Vector3 q = node.constrainPoint(p);
			double d = (q - p).Length();
			if (d < bestDist)
			{
				bestDist = d;
				Vector3 inward = node.centroid - q;		// a little inside, not on its edge
				best = inward.Length() > 1 ? q + inward.Unit() * 0.5 : q;
			}
		}
		return best;
	}

	// Can the actor walk to it: the goal is on (or beside) the mesh group the actor is in? Always true without a mesh.
	bool Reaches(Actor mo, Vector3 goal, double within = 64)
	{
		if (!mesh) mesh = SurvNav.Mesh();
		if (mesh) group = mesh.getNearestGroupID(mo.pos, true);
		return !mesh || group < 0 || (OnMesh(goal) - goal).Length() <= within;
	}

	Vector2 Point(int i)
	{
		Vector3 p = route.get(i);
		return p.xy;
	}

	bool WantsRoute(Actor mo, Vector3 goal)
	{
		if (!hasRoute) return true;
		int age = level.maptime - routeTime;
		if (age > REPATH_TICS) return true;
		if (age < REPATH_MIN) return false;
		double far = max(REPATH_MOVED, (goal.xy - mo.pos.xy).Length() / 4);
		return (goal.xy - routeGoal).Length() > far;
	}

	// One step of speed toward goal, turning the actor at most turn degrees to face its way; facing further than walkTurn
	// from it, it only turns.
	int Step(Actor mo, Vector3 goal, double speed, double turn, double walkTurn = WALK_TURN)
	{
		if (WantsRoute(mo, goal)) MakeRoute(mo, goal);
		if (route.size() < 2) return STEP_BLOCKED;
		// past every point it's close enough to (the last one is the goal)
		while (at < route.size() && (Point(at) - mo.pos.xy).Length() <= max(ARRIVE, speed))
		{
			at++;
			nearest = double.infinity;
			stuckRepaths = 0;
		}
		if (at >= route.size())
		{
			Reset();
			return STEP_ARRIVED;
		}
		Vector2 way = Point(at) - mo.pos.xy;
		double dir = VectorAngle(way.x, way.y);
		mo.A_SetAngle(mo.angle + clamp(Actor.deltaangle(mo.angle, dir), -turn, turn), SPF_INTERPOLATE);
		if (abs(Actor.deltaangle(mo.angle, dir)) > walkTurn) return STEP_MOVING;		// turning round first
		double left = way.Length();
		if (left < nearest - 0.5)
		{
			nearest = left;
			stuck = 0;
		}
		else if (++stuck >= STUCK_TICS)
		{
			stuck = 0;
			if (++stuckRepaths > STUCK_GIVE_UP)
			{
				Reset();
				return STEP_BLOCKED;
			}
			MakeRoute(mo, goal);
			return STEP_MOVING;
		}
		double step = min(speed, left);
		static const double TRIES[] = { 0, 30, -30, 60, -60 };
		for (int i = 0; i < TRIES.Size(); i++)
		{
			// drops allowed (1): a wide body going down stairs hangs over two or three steps, which the engine takes for a ledge;
			// the mesh itself only leads over ground that can be walked
			if (mo.TryMove(mo.pos.xy + Actor.AngleToVector(dir + TRIES[i], step), 1)) break;
		}
		return STEP_MOVING;
	}
}

// Our own monsters' chase (SurvClimber: the zombies and the spider; SurvHound, SurvVulture, SurvBear): PathChase in place of
// A_Chase. The engine's A_Chase still does everything but the walking (targets, sounds, when to bite, spit or leap), with
// CHF_DONTMOVE; the step goes along the map's mesh to the target (SurvNavPath), so they go round props and walls instead
// of into them. Plain A_Chase walks: on a map without a mesh, close to a target in sight (the last bit and the attacks
// as they always were), and for a while (CHASE_DIRECT calls) when the route ends short of the target (a shut door
// between: the door opens for a monster shoving at it) or gets stuck.
mixin class SurvPathChaser
{
	const CHASE_TURN = 45;		// degrees a step, as the engine's chase turns
	const CHASE_DIRECT = 35;	// plain A_Chase calls after a route that ends short or sticks
	const CHASE_NEAR = 96;		// this much past touching, in sight: straight at it

	SurvNavPath chasePath;
	int chaseDirect;

	// The states by name, not A_Chase's own default ('_a_chase_default'): given that, the engine takes its classic chase,
	// which ignores the flags (CHF_DONTMOVE too) and walks.
	void PathChase(statelabel melee = 'Melee', statelabel missile = 'Missile', int flags = 0)
	{
		if (chaseDirect > 0) chaseDirect--;
		if (!target || chaseDirect > 0 || !SurvNav.Mesh() || ChaseNear())
		{
			A_Chase(melee, missile, flags);
			return;
		}
		State was = CurState;
		A_Chase(melee, missile, flags | CHF_DONTMOVE | CHF_NODIRECTIONTURN);
		if (bDestroyed || CurState != was || !target || target.health <= 0) return;
		// A_Chase only counts movecount down when it walks, and only looks at a missile attack at 0
		if (--movecount < 0) movecount = random(0, 15);
		if (!chasePath) chasePath = SurvNavPath.Create(self);
		if (chasePath.Step(self, target.pos, Speed, CHASE_TURN, 180) != SurvNavPath.STEP_MOVING)
			chaseDirect = CHASE_DIRECT;
	}

	// Close enough to the target, in sight, to go straight at it.
	bool ChaseNear()
	{
		return Distance2D(target) < radius + target.radius + CHASE_NEAR && CheckSight(target, SF_IGNOREVISIBILITY);
	}
}
