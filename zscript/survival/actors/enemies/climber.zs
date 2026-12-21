// What our own monsters share (zombies.zs, spider.zs): climbing out of a floor portal, striking, lunging.
//
// A creature with a Rise state climbs: SurvPortal starts it and stays open until it is over. The state calls
// ClimbStart (nothing hits or stops it), ClimbExposed (from here on it can be killed on the way out), ClimbUp
// (standing) and ClimbEnd, then goes to See. Killed before ClimbUp it dies by its LowDeath state.

class SurvClimber : Actor abstract
{
	mixin SurvPathChaser;

	bool low;		// climbing out of the floor, not on its feet yet

	// Climbing out of the floor. Nothing stops or moves it meanwhile.
	void ClimbStart()
	{
		low = true;
		bShootable = false;
		bNoPain = true;
		bDontThrust = true;
		A_FaceTarget();
	}

	// Enough of it is out to be hit.
	void ClimbExposed()
	{
		bShootable = true;
	}

	void ClimbUp()
	{
		low = false;
	}

	void ClimbEnd()
	{
		bNoPain = Default.bNoPain;
		bDontThrust = Default.bDontThrust;
		A_FaceTarget();
	}

	override void Die(Actor source, Actor inflictor, int dmgflags, Name MeansOfDeath)
	{
		bool crumple = low;
		low = false;
		bDontThrust = Default.bDontThrust;
		Super.Die(source, inflictor, dmgflags, MeansOfDeath);
		if (crumple && !bDestroyed && InStateSequence(CurState, FindState("Death"))) SetState(FindState("LowDeath"));
	}

	// The claws land, if the target is still in reach.
	void Claw(int low, int high)
	{
		A_CustomMeleeAttack(random(low, high), "imp/melee", "surv/swing");
	}

	// Throws itself at its target.
	void Lunge(double speed)
	{
		A_FaceTarget();
		if (target && pos.z <= floorz) Thrust(speed, angle);
	}
}
