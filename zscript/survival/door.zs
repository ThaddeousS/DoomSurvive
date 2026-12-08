// A blast door drawn as a voxel model. Using it slides it up out of the way
// (into the roof above it) and it stays open. Used for doorways in outdoor
// facades: a sector door there would grow walls up to the sky.

class SurvBlastDoor : Actor
{
	const OPEN_HEIGHT = 120;
	const OPEN_SPEED = 3;

	bool opening;
	double closedZ;

	Default
	{
		Tag "Blast Door";
		Radius 64;		// the model sits at the front edge of this box (see make_voxels.py)
		Height 128;
		+SOLID
		+NOGRAVITY
		+DONTTHRUST
		+NOBLOOD
		+NOTAUTOAIMED
		+NOTELEPORT
	}

	States
	{
	Spawn:
		SVDO A -1;
		Stop;
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		closedZ = pos.z;
	}

	clearscope String GetPrompt() const
	{
		return opening ? "" : "Open " .. GetTag();
	}

	override bool Used(Actor user)
	{
		if (opening) return false;
		opening = true;
		A_StartSound("doors/dr1_open", CHAN_BODY);
		return true;
	}

	// No Super.Tick(): the door is static, and actor physics would clamp it under the
	// roof's 3D floor (ceilingz) instead of letting it slide up into the roof.
	override void Tick()
	{
		if (IsFrozen()) return;
		if (opening && pos.z < closedZ + OPEN_HEIGHT)
			SetZ(min(pos.z + OPEN_SPEED, closedZ + OPEN_HEIGHT));
	}
}
