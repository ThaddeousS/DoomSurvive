// The nail board (SurvMeleeWeapon).

// A wooden plank with rusty nails hammered through its end: crafted (1 Metal Scrap + 1
// Wood Plank, learned by putting those on a crafting table, then made anywhere). Twice
// the wrench's damage and reach, sounds of wood, and a side swipe instead of the chop.
// Sprites (tools/import_nailboard.py): SVNB A-C the poses, SVNP the pickup.
class SurvNailBoard : SurvMeleeWeapon
{
	Default
	{
		Tag "Nail Board";
		Inventory.Icon "SVNPA0";
		Weapon.SelectionOrder 3500;	// over the wrench
		Inventory.PickupMessage "You picked up a nail board.";
		Obituary "%o was torn open by %k's nail board.";
		SurvMeleeWeapon.Damage 24;		// double the wrench's
		SurvMeleeWeapon.Reach 160;		// double the wrench's
		+SURVWEAPON.BREAKABLE
		SurvWeapon.WearAmount 5;		// 20 hits
	}

	override Sound HitSound() { return "surv/nailboardhit"; }
	override Sound WallSound() { return "surv/nailboardwall"; }

	// A side swipe, right to left, with the same three poses turned about the glove:
	// the board is drawn back out to the right, its nailed end pointing right (A turned
	// -70), sweeps across through B to the strike pose at the crosshair (C: nailed end
	// toward the target, the hit), follows through leaning left (no more than +45: past
	// that the cut-off forearm would point up) and leaves the screen on the left; the
	// ready hand comes back up from below.
	static const int SWIPE_TIC[] =     {  0,   4,   9,  12,  13,  15,  17,  19,  21,   24,   26,  27, 33 };
	static const int SWIPE_FRAME[] =   {  0,   0,   0,   0,   0,   1,   2,   2,   1,    0,    0,   0,  0 };
	static const double SWIPE_X[] =    {  0,  50, 120, 130, 130,  70,   0, -20, -80, -160, -280,   0,  0 };
	static const double SWIPE_Y[] =    { 32,  15,   0,  -5,  -5, -15, -20, -20, -10,    0,   20, 130, 32 };
	static const double SWIPE_ROT[] =  {  0, -25, -60, -70, -70, -40,   0,   5,  25,   40,   45,   0,  0 };
	static const double SWIPE_SCALE[] ={  1, 1.1, 1.2, 1.2, 1.2, 1.3, 1.4, 1.4, 1.3,  1.2,  1.2,   1,  1 };
	const SWIPE_SOUND_TIC = 13;
	const SWIPE_HIT_TIC = 17;

	override int SwingKeys() { return SWIPE_TIC.Size(); }
	override void SwingKey(int k, out int tic, out int frame, out double x, out double y, out double rot, out double sc)
	{
		tic = SWIPE_TIC[k]; frame = SWIPE_FRAME[k]; x = SWIPE_X[k]; y = SWIPE_Y[k]; rot = SWIPE_ROT[k]; sc = SWIPE_SCALE[k];
	}
	override int SwingSoundTic() { return SWIPE_SOUND_TIC; }
	override int HitTic() { return SWIPE_HIT_TIC; }

	States
	{
	Ready:
		SVNB A 1 A_WeaponReady;
		Loop;
	Deselect:
		SVNB A 1 A_Lower;
		Loop;
	Select:
		SVNB A 1 A_Raise;
		Loop;
	Fire:
		SVNB A 0 A_StartChop;
	Chop:
		SVNB A 1 A_ChopTick;
		Loop;
	ChopEnd:
		SVNB A 1 A_ReFire;
		Goto Ready;
	Spawn:
		SVNP A -1;
		Stop;
	}
}
