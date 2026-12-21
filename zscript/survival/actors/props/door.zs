// A blast door drawn as a 3D model. Using it slides it up out of the way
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
		Radius 64;		// the model sits at the front edge of this box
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

// A steel door at the back of a shallow recess that leads to another map: using it loads that map (the hub keeps both).
// OFFICE's stairwell and ATRIUM's west wall have one each, leading to each other. Drawn by the steel swing-door leaf
// (SurvSwingDoorLeaf SVSD B), shut; its position is the middle of the door, flush with the wall, facing out.
// arg1 = the map's LevelNum (MAPINFO), arg2 = its player start (arg0 of a player start there).
class SurvTravelDoor : SurvDeadFixture
{
	Default
	{
		Tag "Door";
		Radius 32;
		Height 94;
		-SOLID			// the wall behind it blocks
		SurvDeadFixture.Prompt "Open Door";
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
		let leaf = Spawn("SurvSwingDoorLeaf", (pos.xy + SurvSwingDoor.HALF_W * (cos(angle - 90), sin(angle - 90)), pos.z), ALLOW_REPLACE);
		if (leaf)
		{
			leaf.angle = angle;
			leaf.SetStateLabel("Steel");
		}
	}

	override bool Used(Actor user)
	{
		if (!SurvivorPlayer(user)) return false;
		let info = LevelInfo.FindLevelByNum(args[1]);
		if (!info)
		{
			Console.Printf("SurvTravelDoor: no map with LevelNum %d", args[1]);
			return false;
		}
		A_StartSound("surv/creak", CHAN_BODY, volume: 0.6, pitch: 0.88);
		level.ChangeLevel(info.MapName, args[2], CHANGELEVEL_NOINTERMISSION);
		return true;
	}
}
