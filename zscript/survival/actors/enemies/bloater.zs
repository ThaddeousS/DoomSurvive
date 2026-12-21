// The bloater (SurvZombieBloater, waves.txt tier 2, in place of the stand-in ShotgunGuy): a huge, bloated zombie that
// waddles up and spews a stream of green acid at you. Slow, tough, no melee of its own: close up it spews too.
//
// The spew (Missile): it rears back (SVZD O, P; the retch, surv/vomit), lurches forward and spews (Q, R) for
// SPEW_TICS: SPEW_PER_TIC gobs of SurvAcidSpit each tic with a little spread, all the way he faced as the retch began (AimSpew:
// the direction and pitch are fixed then and don't follow the target), then straightens (S).
// SurvAcidSpit: a small invisible missile drawn only by its particles (green drops streaming out behind it and
// falling), arcing a little (gravity), bursting into a splash where it lands. A gob that hits:
//   a player: DAMAGE, and the acid keeps burning (SurvAcidBurn: BURN_DAMAGE every BURN_EVERY tics for BURN_TICS,
//     each new hit starts it over, a hiss, a green tint, a little smoke);
//   a breakable prop or container (SurvBreakable): DAMAGE to it, like a melee hit; enough of them break it;
//   nothing, landing on the floor: a puddle of acid (SurvAcidPuddle) there, or the one already there grows.
//
// Sprites (tools/make/make_zombies.py d): SVZD (A-F idle, G-N walk, O-S spew, T pain; 8 rotations), SVXD (A-G death: topples
// over backward, H-O torn apart), SVID (A-N climbing out of the floor). Sounds: surv/vomit, surv/acidsplat, surv/acidburn
// (tools/generate/gen_sfx.py); his voice is still Freedoom's grunt/*.

class SurvZombieBloater : SurvZombie replaces ShotgunGuy
{
	const SPEW_Z = 48;		// where the gobs leave his mouth, over his feet (he leans forward)
	const SPEW_PER_TIC = 2;
	const SPREAD = 4.0;		// degrees either side
	const LOB = 3.0;		// degrees up at most, over the straight line to the target (the gobs drop)

	Default
	{
		Health 60;
		GibHealth 20;
		Radius 24;
		Height 56;
		Mass 400;
		Speed 2.2;
		PainChance 110;
		MaxTargetRange 480;		// it only spews at what is this close
		MinMissileChance 120;		// and then fairly often
		Tag "Bloater";
		Obituary "%o was dissolved by a bloater's acid.";
		HitObituary "%o was dissolved by a bloater's acid.";
	}

	double spewAngle, spewPitch;	// where the spew goes: fixed when it starts (AimSpew), so it doesn't follow the target

	// The retch before the spew: faces the target one last time and fixes the direction (and the pitch, from his
	// mouth to the target's middle) the whole spew goes in; stepping aside meanwhile gets out of it.
	void AimSpew()
	{
		A_FaceTarget();
		spewAngle = angle;
		spewPitch = 0;
		if (target)
		{
			double dz = target.pos.z + target.height * 0.5 - (pos.z + SPEW_Z);
			spewPitch = -atan2(dz, max(1, Distance2D(target)));
		}
	}

	// One tic of the spew: a few gobs the way AimSpew fixed, a gush of drops out of his mouth.
	void Spew()
	{
		angle = spewAngle;
		for (int i = 0; i < SPEW_PER_TIC; i++)
		{
			let gob = A_SpawnProjectile("SurvAcidSpit", SPEW_Z, 0, frandom[bloat](-SPREAD, SPREAD), CMF_AIMDIRECTION | CMF_ABSOLUTEPITCH,
				spewPitch - frandom[bloat](0, LOB));
			if (gob) gob.Vel *= frandom[bloat](0.85, 1.1);
		}
		Vector2 fwd = AngleToVector(angle, 10);
		for (int i = 0; i < 4; i++)
			SurvAcidSpit.Drop((pos.xy + fwd, pos.z + SPEW_Z), (fwd * 0.3 + (frandom[bloat](-1, 1), frandom[bloat](-1, 1)), frandom[bloat](-1, 1.5)));
	}

	States
	{
	Spawn:
		SVZD ABCDEF 10 A_Look;
		Loop;
	See:
		SVZD GGHHIIJJKKLLMMNN 3 PathChase;
		Loop;
	Melee:
	Missile:
		SVZD O 8 A_FaceTarget;
		SVZD P 9 { AimSpew(); A_StartSound("surv/vomit", CHAN_WEAPON); }
		SVZD QQQQQQ 2 Spew;
		SVZD RRRRRRRR 2 Spew;
		SVZD S 10;
		Goto See;
	Pain:
		SVZD T 3;
		SVZD T 5 A_Pain;
		Goto See;
	Death:
		SVXD A 5;
		SVXD B 5 A_Scream;
		SVXD C 5 A_NoBlocking;
		SVXD DEF 5;
		SVXD G -1;
		Stop;
	XDeath:
		SVXD H 3;
		SVXD I 4 A_XScream;
		SVXD J 4 A_NoBlocking;
		SVXD KLMN 4;
		SVXD O -1;
		Stop;
	Rise:
		SVID A 8 ClimbStart();
		SVID B 9;
		SVID C 7;
		SVID D 8 A_StartSound("grunt/active", CHAN_VOICE);
		SVID E 8;
		SVID F 7 ClimbExposed();
		SVID GH 8 A_FaceTarget;
		SVID I 7;
		SVID J 8 A_FaceTarget;
		SVID K 7;
		SVID L 7 ClimbUp();
		SVID M 7 A_FaceTarget;
		SVID N 6 ClimbEnd();
		Goto See;
	LowDeath:
		SVXD C 5 A_Scream;
		SVXD D 5 A_NoBlocking;
		SVXD EF 5;
		SVXD G -1;
		Stop;
	Raise:
		SVXD GFEDCBA 5;
		Goto See;
	}
}

// One gob of acid: an invisible missile drawn by the drops it streams.
class SurvAcidSpit : Actor
{
	const DAMAGE = 2;		// to a player (then the burn) or to a breakable prop
	const DROPS = 5;		// trail drops per tic

	static color AcidColour(int k)
	{
		switch (k)
		{
		case 0: return Color(50, 150, 20);
		case 1: return Color(90, 200, 30);
		case 2: return Color(140, 230, 50);
		}
		return Color(40, 110, 15);
	}

	Default
	{
		Radius 3;
		Height 4;
		Speed 17;
		Projectile;
		-NOGRAVITY
		Gravity 0.2;
		DamageFunction (DAMAGE);
		DamageType "Acid";
		+FORCEXYBILLBOARD
		+BLOODLESSIMPACT
		RenderStyle "None";
	}

	// A drop of acid: a green particle, thrown with vel, that falls and fades.
	static void Drop(Vector3 where, Vector3 vel, double size = 0)
	{
		FSpawnParticleParams p;
		p.color1 = AcidColour(random[acid](0, 3));
		p.style = STYLE_Translucent;
		p.flags = random[acid](0, 2) == 0 ? SPF_FULLBRIGHT : 0;
		p.lifetime = random[acid](14, 26);
		p.size = size > 0 ? size : frandom[acid](2, 4.5);
		p.sizestep = -0.08;
		p.pos = where;
		p.vel = vel;
		p.accel = (0, 0, -0.45);
		p.startalpha = frandom[acid](0.75, 1);
		p.fadestep = -1;
		Level.SpawnParticle(p);
	}

	override void Tick()
	{
		Super.Tick();
		if (bDestroyed || !bMissile) return;
		for (int i = 0; i < DROPS; i++)
		{
			double t = frandom[acid](0, 1);
			Drop(pos - vel * t, vel * frandom[acid](0.3, 0.7) + (frandom[acid](-0.6, 0.6), frandom[acid](-0.6, 0.6), frandom[acid](-0.4, 0.8)));
		}
	}

	bool hitSomething;	// it hit an actor (DoSpecialDamage): no puddle

	override int DoSpecialDamage(Actor victim, int damage, Name damagetype)
	{
		hitSomething = true;
		if (victim && victim.player) SurvAcidBurn.Burn(victim, target);
		return damage;
	}

	// Where it lands: a splash, now and then the splat; on the floor, a puddle.
	void Splash()
	{
		for (int i = 0; i < 9; i++)
			Drop(pos + (0, 0, 2), (frandom[acid](-2, 2), frandom[acid](-2, 2), frandom[acid](0.5, 3)), frandom[acid](2, 4));
		if (random[acid](0, 3) == 0) A_StartSound("surv/acidsplat", CHAN_AUTO, 0, 0.6);
		if (!hitSomething && !BlockingMobj && !BlockingLine && pos.z <= floorz + 1 && !(GetFloorTerrain().IsLiquid))
			SurvAcidPuddle.Land((pos.xy, floorz), target);
	}

	States
	{
	Spawn:
		TNT1 A -1;
		Stop;
	Death:
		TNT1 A 1 Splash;
		Stop;
	}
}

// The acid burning on a player who was hit: BURN_DAMAGE every BURN_EVERY tics for BURN_TICS after the last hit.
// Never shown in the inventory (no icon, no sprite).
class SurvAcidBurn : Inventory
{
	const BURN_TICS = 105;		// 3 s
	const BURN_EVERY = 15;
	const BURN_DAMAGE = 1;

	int left;
	Actor burner;			// who spat it (the obituary)

	Default
	{
		Inventory.MaxAmount 1;
		+INVENTORY.UNDROPPABLE
		+INVENTORY.UNTOSSABLE
		+INVENTORY.UNCLEARABLE
	}

	static void Burn(Actor victim, Actor source)
	{
		let b = SurvAcidBurn(victim.FindInventory("SurvAcidBurn"));
		if (!b)
		{
			victim.GiveInventory("SurvAcidBurn", 1);
			b = SurvAcidBurn(victim.FindInventory("SurvAcidBurn"));
			if (!b) return;
		}
		b.left = BURN_TICS;
		b.burner = source;
		victim.A_SetBlend("60 200 30", 0.22, 12);
	}

	override void DoEffect()
	{
		Super.DoEffect();
		if (!owner || owner.health <= 0 || left <= 0)
		{
			Destroy();
			return;
		}
		left--;
		if (left % BURN_EVERY == 0)
		{
			owner.A_StartSound("surv/acidburn", CHAN_AUTO, 0, 0.7);
			owner.A_SetBlend("60 200 30", 0.12, 8);
			owner.DamageMobj(self, burner, BURN_DAMAGE, 'Acid', DMG_NO_ARMOR | DMG_THRUSTLESS);
		}
		if (owner && left % 3 == 0)		// a wisp of green smoke off the body, below the eyes
		{
			FSpawnParticleParams p;
			p.color1 = "90 140 60";
			p.style = STYLE_Translucent;
			p.lifetime = 30;
			p.size = frandom[acid](4, 8);
			p.sizestep = 0.25;
			p.pos = owner.pos + (frandom[acid](-owner.radius, owner.radius), frandom[acid](-owner.radius, owner.radius), frandom[acid](4, owner.height * 0.5));
			p.vel = (0, 0, frandom[acid](0.4, 0.9));
			p.startalpha = 0.35;
			p.fadestep = -1;
			Level.SpawnParticle(p);
		}
	}
}

// A puddle of acid where a gob landed on the floor (SurvAcidSpit.Splash): a flat glossy green model (SVAP A-D,
// tools/make/make_props.py acid_puddle: RADIUS units across at Scale 1), picked at random and turned any way. More gobs
// landing on it (within its radius + JOIN) make it spread (GROW, up to MAX_SCALE; Scale.x only, it never gets thicker) and
// start its time again; it lasts LASTS tics,
// the last FADE of them fading out. A player standing in it (on the floor, within its radius) takes HURT_DAMAGE every
// HURT_EVERY tics (SurvAcidStep: once per that time however many puddles overlap), with a hiss and a green tint.
// Looking down at one (SurvivorPlayer.UpdateLookPrompt: the view ends on the floor inside it, At()) and pressing use
// with an empty bottle (Collect) fills it: the bottle becomes one Chemicals and the puddle shrinks by FILL (gone once
// smaller than MIN_LEFT), so a big puddle fills a few.
class SurvAcidPuddle : Actor
{
	const FILL = 0.7;		// scale one bottle takes
	const MIN_LEFT = 0.6;
	const RADIUS = 12.0;		// the model's mean radius at Scale 1 (props_exact PUDDLE_R)
	const START_MIN = 0.75;		// a new puddle's size
	const START_MAX = 1.05;
	const GROW = 0.14;		// each gob landing on it
	const MAX_SCALE = 2.4;
	const SPREAD_RATE = 0.08;	// scale per tic it spreads toward its size
	const JOIN = 10.0;		// a gob landing this far past a puddle's edge still joins it (no puddles piling up)
	const DEPTH = 1.0;		// Scale.y: it grows across, never thicker
	const LASTS = 700;		// 20 s
	const FADE = 105;
	const CHECK = 3;		// tics between looks for players in it
	const HURT_EVERY = 18;
	const HURT_DAMAGE = 2;

	double want;			// the scale it spreads to
	int life;

	Default
	{
		Radius 12;
		Height 2;
		+NOBLOCKMAP
		+NOGRAVITY
		+DONTSPLASH
		+NOTONAUTOMAP
		+SYNCHRONIZED
		RenderStyle "Translucent";
		Alpha 1;
		Tag "Acid";
		Obituary "%o was dissolved by a bloater's acid.";
	}

	// A gob landed at spot (source = the bloater): grow the puddle already there, or start a new one.
	static void Land(Vector3 spot, Actor source)
	{
		let it = ThinkerIterator.Create("SurvAcidPuddle");
		SurvAcidPuddle p;
		while (p = SurvAcidPuddle(it.Next()))
		{
			if (abs(p.pos.z - spot.z) > 8) continue;
			if ((p.pos.xy - spot.xy).Length() > RADIUS * p.want + JOIN) continue;
			p.want = min(MAX_SCALE, p.want + GROW);
			p.life = LASTS;
			if (source) p.target = source;
			return;
		}
		p = SurvAcidPuddle(Spawn("SurvAcidPuddle", spot, ALLOW_REPLACE));
		if (!p) return;
		p.target = source;
		p.angle = frandom[acid](0, 360);
		p.frame = random[acid](0, 3);
		p.want = frandom[acid](START_MIN, START_MAX);
		p.scale = (p.want * 0.35, DEPTH);
		p.SetZ(p.pos.z + frandom[acid](0, 0.2));	// two touching puddles don't flicker where they overlap
	}

	override void PostBeginPlay()
	{
		Super.PostBeginPlay();
		life = LASTS;
		if (want <= 0) { want = 1; scale = (1, DEPTH); }	// placed in a map, not landed
	}

	override void Tick()
	{
		if (IsFrozen()) return;
		if (scale.x < want) scale.x = min(want, scale.x + SPREAD_RATE);
		if (--life <= 0)
		{
			Destroy();
			return;
		}
		alpha = life < FADE ? double(life) / FADE : 1.0;
		if (life % CHECK == 0) HurtPlayers();
	}

	// The puddle at a floor spot (where the player's view meets the floor), or null.
	static SurvAcidPuddle At(Vector3 spot)
	{
		let it = ThinkerIterator.Create("SurvAcidPuddle");
		SurvAcidPuddle p;
		while (p = SurvAcidPuddle(it.Next()))
			if (abs(p.pos.z - spot.z) <= 4 && (p.pos.xy - spot.xy).Length() <= RADIUS * p.scale.x) return p;
		return null;
	}

	// The empty bottle a player would fill: plastic first, then glass; null if none.
	static clearscope class<Inventory> BottleOf(Actor p)
	{
		if (p.CountInv("SurvPlasticBottle") > 0) return "SurvPlasticBottle";
		if (p.CountInv("SurvGlassBottle") > 0) return "SurvGlassBottle";
		return null;
	}

	clearscope String GetPrompt(Actor p) const
	{
		return BottleOf(p) ? "Collect Acid" : "Collect Acid (needs an empty bottle)";
	}

	// Use pressed on it: one empty bottle -> one Chemicals.
	void Collect(SurvivorPlayer p)
	{
		let bottle = BottleOf(p);
		if (!bottle)
		{
			p.Notify("\cgYou need an empty glass or plastic bottle to collect the acid.");
			return;
		}
		// the bottle's block frees up if it was the last one
		if (SurvInvUtil.PlayerRoomFor(p, "SurvChemicals") <= 0 && p.CountInv(bottle) > 1)
		{
			p.Notify("\cgNo room in your inventory for Chemicals.");
			return;
		}
		String what = GetDefaultByType(bottle).GetTag();
		p.TakeInventory(bottle, 1);
		p.GiveInventory("SurvChemicals", 1);
		p.A_StartSound("surv/acidsplat", CHAN_AUTO, 0, 0.7);
		p.Notify(String.Format("You fill the %s with acid. +1 Chemicals", what.MakeLower()));
		want -= FILL;
		if (want < MIN_LEFT)
		{
			Destroy();
			return;
		}
		scale.x = min(scale.x, want);
	}

	// Players standing in it: on the floor (not jumping over it), their middle within its radius.
	void HurtPlayers()
	{
		double reach = RADIUS * scale.x;
		for (int i = 0; i < MAXPLAYERS; i++)
		{
			if (!playeringame[i]) continue;
			let mo = players[i].mo;
			if (!mo || mo.health <= 0) continue;
			if (mo.pos.z > pos.z + 4 || mo.pos.z < pos.z - 8) continue;
			if (mo.Distance2D(self) > reach + mo.radius * 0.4) continue;
			if (!SurvAcidStep.Step(mo)) continue;
			mo.A_StartSound("surv/acidburn", CHAN_AUTO, 0, 0.6);
			mo.A_SetBlend("60 200 30", 0.14, 8);
			mo.DamageMobj(self, target, HURT_DAMAGE, 'Acid', DMG_NO_ARMOR | DMG_THRUSTLESS);
		}
	}

	States
	{
	Spawn:
		SVAP A -1;
		Stop;
	}
}

// A player who has just been hurt by a puddle: no more puddle damage until HURT_EVERY tics have passed. Unseen.
class SurvAcidStep : Inventory
{
	int wait;

	Default
	{
		Inventory.MaxAmount 1;
		+INVENTORY.UNDROPPABLE
		+INVENTORY.UNTOSSABLE
		+INVENTORY.UNCLEARABLE
	}

	// True (and the wait starts) if the puddle may hurt the victim now.
	static bool Step(Actor victim)
	{
		if (victim.FindInventory("SurvAcidStep")) return false;
		victim.GiveInventory("SurvAcidStep", 1);
		let s = SurvAcidStep(victim.FindInventory("SurvAcidStep"));
		if (s) s.wait = SurvAcidPuddle.HURT_EVERY;
		return true;
	}

	override void DoEffect()
	{
		Super.DoEffect();
		if (--wait <= 0) Destroy();
	}
}
