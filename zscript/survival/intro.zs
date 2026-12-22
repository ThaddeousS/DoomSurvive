// The opening cutscene: a fresh standalone game (SurvEvents.WorldLoaded: CANYON's first load, not a
// save or a hub return; dev runs only with +surv_forceintro 1). The marine comes to: the view lies
// sideways on the ground at the player start, black, and fades in (HOLD_BLACK, then FADE_TICS).
// Then the camera gets up to the standing eye height, turns all the way round to the burning truck
// behind the start (the nearest SurvMilitaryTruck within TRUCK_RANGE, looking a little up at it;
// none, or one ahead: straight back), turns back, looks up and back ahead (KEY_* tables, eased
// between keys), and the game starts. Meanwhile the players are totally
// frozen, keys do nothing (InputProcess; Escape / the menu, console, pause and screenshot still
// work), the HUD and crosshair are hidden (SurvStatusBar.Draw) and console messages wait
// (SurvStatusBar.ProcessNotify keeps them and prints them when it ends). The first-steps hint
// (hint.zs) is spawned when it ends, never before.
// Camera: SurvivorPlayer.introCam / introEye (CalcHeight puts the eye introEye above the feet), the pawn's
// angle / pitch / roll (interpolated, so it moves smoothly between tics).

class SurvIntro : EventHandler
{
	const HOLD_BLACK = 35;			// fully black first
	const FADE_TICS = 175;			// then fades in, 5 s
	const LYING_EYE = 5.0;			// eye height lying on the ground
	// camera keys after the fade: tic (from the fade's end), eye (0 lying .. 1 standing), roll,
	// turn (0 = the start angle, 1 = facing the truck), pitch (- = up). Eased (smoothstep) key to key.
	static const int KEY_TIC[] =		{ 0,  30, 100, 170, 190, 300, 365, 465, 510, 540, 585 };
	static const double KEY_EYE[] =		{ 0,  0,  0.35, 1,   1,   1,   1,   1,   1,   1,   1 };
	static const double KEY_ROLL[] =	{ 90, 90, 35,  0,   0,   0,   0,   0,   0,   0,   0 };
	static const double KEY_TURN[] =	{ 0,  0,  0,   0,   0,   1,   1,   0,   0,   0,   0 };
	static const double KEY_PITCH[] =	{ 0,  0,  18,  0,   0,  -9,  -9,   0,  -35, -35,  0 };
	const TRUCK_RANGE = 1024.0;
	const LIGHTNING_TIC = 508;		// lightning strikes as the camera gets to the sky (KEY_PITCH -35)

	int tic;				// tics since the start; -1 = not playing
	bool hintAfter;			// spawn the first-steps hint when it ends
	double baseAngle[MAXPLAYERS];
	double truckYaw[MAXPLAYERS];		// the turn to face the truck (+ = to the left)

	static clearscope SurvIntro Get()
	{
		return SurvIntro(EventHandler.Find("SurvIntro"));
	}

	// Is a cutscene playing, this one or the seated marine's (marinescene.zs)? (HUD, input, notify)
	static clearscope bool Playing()
	{
		let h = Get();
		return (h && h.tic >= 0) || SurvMarineScene.Playing();
	}

	// This cutscene alone (not the seated marine's).
	static clearscope bool IntroPlaying()
	{
		let h = Get();
		return h && h.tic >= 0;
	}

	static void Start(bool hint)
	{
		let h = Get();
		if (!h) { if (hint) ShowHint(); return; }
		h.tic = 0;
		h.hintAfter = hint;
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i] || !players[i].mo) continue;
			h.baseAngle[i] = players[i].mo.angle;
			h.truckYaw[i] = TruckTurn(players[i].mo);
			players[i].cheats |= CF_TOTALLYFROZEN;
		}
		h.Pose(0);
	}

	override void OnRegister()
	{
		tic = -1;
	}

	override void WorldTick()
	{
		if (tic < 0) return;
		tic++;
		int t = tic - HOLD_BLACK - FADE_TICS;
		if (t == LIGHTNING_TIC) SurvSkyPortal.StrikeNow();
		if (t >= KEY_TIC[KEY_TIC.Size() - 1]) Finish();
		else Pose(max(t, 0));
	}

	// the camera at tic t after the fade
	void Pose(int t)
	{
		int k = 0;
		while (k + 2 < KEY_TIC.Size() && t >= KEY_TIC[k + 1]) k++;
		double f = clamp(double(t - KEY_TIC[k]) / (KEY_TIC[k + 1] - KEY_TIC[k]), 0, 1);
		f = f * f * (3 - 2 * f);
		double eye = KEY_EYE[k] + (KEY_EYE[k + 1] - KEY_EYE[k]) * f;
		double roll = KEY_ROLL[k] + (KEY_ROLL[k + 1] - KEY_ROLL[k]) * f;
		double turn = KEY_TURN[k] + (KEY_TURN[k + 1] - KEY_TURN[k]) * f;
		double pitch = KEY_PITCH[k] + (KEY_PITCH[k + 1] - KEY_PITCH[k]) * f;
		int flags = tic <= 1 ? 0 : SPF_INTERPOLATE;
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			let p = SurvivorPlayer(playeringame[i] ? players[i].mo : null);
			if (!p) continue;
			double stand = p.ViewHeight + players[i].crouchviewdelta;
			p.introCam = true;
			p.introEye = LYING_EYE + (stand - LYING_EYE) * eye;
			p.A_SetAngle(baseAngle[i] + truckYaw[i] * turn, flags);
			p.A_SetPitch(pitch, flags);
			p.A_SetRoll(roll, flags);
		}
	}

	// how far to turn from mo's angle to face the nearest burning truck: all the way round
	// when there is none near, or it is ahead
	static double TruckTurn(Actor mo)
	{
		Actor best;
		double bestDist = TRUCK_RANGE;
		let it = ThinkerIterator.Create("SurvMilitaryTruck");
		Actor a;
		while ((a = Actor(it.Next())) != null)
		{
			double d = mo.Distance2D(a);
			if (d < bestDist) { best = a; bestDist = d; }
		}
		if (!best) return 180;
		double yaw = Actor.DeltaAngle(mo.angle, mo.AngleTo(best));
		return abs(yaw) < 90 ? 180 : yaw;
	}

	void Finish()
	{
		tic = -1;
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			let p = SurvivorPlayer(playeringame[i] ? players[i].mo : null);
			if (!p) continue;
			p.introCam = false;
			p.A_SetAngle(baseAngle[i], SPF_INTERPOLATE);
			p.A_SetPitch(0, SPF_INTERPOLATE);
			p.A_SetRoll(0, SPF_INTERPOLATE);
			players[i].cheats &= ~CF_TOTALLYFROZEN;
		}
		if (hintAfter) ShowHint();
	}

	static void ShowHint()
	{
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (playeringame[i] && players[i].mo) { SurvSearchHint.Show(players[i].mo.pos); return; }
		}
	}

	// black, fading in
	override void RenderOverlay(RenderEvent e)
	{
		if (tic < 0) return;
		double t = tic + e.FracTic - HOLD_BLACK;
		double a = t <= 0 ? 1.0 : 1.0 - t / FADE_TICS;
		if (a <= 0) return;
		a = a * a * (3 - 2 * a);		// eased: slow out of the dark, slow at the end
		Screen.Dim(0, a, 0, 0, Screen.GetWidth(), Screen.GetHeight());
	}

	// no game keys while it plays; the menu, console, pause and screenshots still work
	override bool InputProcess(InputEvent e)
	{
		return tic >= 0 && EatsKey(e);
	}

	static ui bool EatsKey(InputEvent e)
	{
		if (e.Type != InputEvent.Type_KeyDown) return false;
		if (e.KeyScan == InputEvent.Key_Escape) return false;
		String b = Bindings.GetBinding(e.KeyScan);
		if (b ~== "menu_main" || b ~== "toggleconsole" || b ~== "pause" || b ~== "screenshot") return false;
		return true;
	}
}
