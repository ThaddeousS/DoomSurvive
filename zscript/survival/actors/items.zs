// Resources (crafting materials) and consumables.

// ---------------------------------------------------------------------------
// Raw resources: stackable, not usable directly.
// ---------------------------------------------------------------------------

class SurvResource : Inventory
{
	int stackSize;	// items per inventory block
	String desc;	// inventory description (default "Crafting material.")
	property StackSize: stackSize;
	property Desc: desc;

	Default
	{
		Inventory.Amount 1;
		Inventory.MaxAmount 999;	// the real limit is inventory blocks
		Inventory.InterHubAmount 999;
		SurvResource.StackSize 10;
		Inventory.PickupSound "surv/pickup";
	}
}

class SurvScrapMetal : SurvResource
{
	Default
	{
		Tag "Metal Scrap";
		Inventory.Icon "SVSCICON";
		Inventory.PickupMessage "Picked up metal scrap.";
	}
	States
	{
	Spawn:
		SVSC A -1;
		Stop;
	}
}

// Cloth: crafted from Fiber Scrap; no prop or container gives it.
class SurvCloth : SurvResource
{
	Default
	{
		Tag "Cloth";
		Inventory.Icon "SVCLICON";
		Inventory.PickupMessage "Picked up some cloth.";
	}
	States
	{
	Spawn:
		SVCL A -1;
		Stop;
	}
}

class SurvChemicals : SurvResource
{
	Default
	{
		Tag "Chemicals";
		SurvResource.StackSize 5;
		Inventory.Icon "SVCHICON";
		Inventory.PickupMessage "Picked up a jug of chemicals.";
	}
	States
	{
	Spawn:
		SVCH A -1;
		Stop;
	}
}

// Wood Planks: crafted from Wood Scrap; no prop or container gives them.
class SurvWoodPlank : SurvResource
{
	Default
	{
		Tag "Wood Planks";
		Inventory.Icon "SVWDICON";
		Inventory.PickupMessage "Picked up some wood planks.";
	}
	States
	{
	Spawn:
		SVWD A -1;
		Stop;
	}
}

// Wiring: crafted from Plastic Scrap and Electronic Scrap; no prop, container or map gives it.
class SurvWiring : SurvResource
{
	Default
	{
		Tag "Wiring";
		SurvResource.StackSize 10;
		Inventory.Icon "SVWRICON";
		Inventory.PickupMessage "Picked up some wiring.";
	}
	States
	{
	Spawn:
		SVWR A -1;
		Stop;
	}
}

// Crafted part that repairs a broken SurvExitSwitch.
class SurvSwitchPart : SurvResource
{
	Default
	{
		Tag "Switch Assembly";
		SurvResource.StackSize 1;
		Inventory.Icon "SVSPICON";
		Inventory.PickupMessage "Picked up a switch assembly.";
	}
	States
	{
	Spawn:
		SVSP A -1;
		Stop;
	}
}

// Metal Tubing: crafted from Metal Scrap; no prop or container gives it. Also one of the parts
// the elevator brake unit needs (SurvGenerator, machines.zs).
class SurvMetalTubing : SurvResource
{
	Default
	{
		Tag "Metal Tubing";
		Inventory.Icon "SVMTICON";
		Inventory.PickupMessage "Picked up some metal tubing.";
	}
	States
	{
	Spawn:
		SVMT A -1;
		Stop;
	}
}

// Wood Scrap: splintered bits of board (searching and breaking wooden furniture and crates gives
// it). Two make a SurvWoodPlank (recipes.txt).
class SurvWoodScrap : SurvResource
{
	Default
	{
		Tag "Wood Scrap";
		Inventory.Icon "SVWSICON";
		Inventory.PickupMessage "Picked up wood scrap.";
	}
	States
	{
	Spawn:
		SVWS A -1;
		Stop;
	}
}

// Electronic Scrap: circuit boards and components (broken electronics drop them, containers
// hold them). With Plastic Scrap it makes SurvWiring (recipes.txt).
class SurvElectronicScrap : SurvResource
{
	Default
	{
		Tag "Electronic Scrap";
		Inventory.Icon "SVECICON";
		Inventory.PickupMessage "Picked up electronic scrap.";
	}
	States
	{
	Spawn:
		SVEC A -1;
		Stop;
	}
}

// Fiber Scrap: a hank of rough brown fibres (broken plants and upholstery drop it, containers hold
// it). Two make a SurvCloth (recipes.txt).
class SurvFiberScrap : SurvResource
{
	Default
	{
		Tag "Fiber Scrap";
		Inventory.Icon "SVFBICON";
		Inventory.PickupMessage "Picked up fiber scrap.";
	}
	States
	{
	Spawn:
		SVFB A -1;
		Stop;
	}
}

// Plastic Scrap: broken plastic (anything with plastic parts drops it).
class SurvPlasticScrap : SurvResource
{
	Default
	{
		Tag "Plastic Scrap";
		Inventory.Icon "SVPTICON";
		Inventory.PickupMessage "Picked up plastic scrap.";
	}
	States
	{
	Spawn:
		SVPT A -1;
		Stop;
	}
}

// Broken Glass: glass shards (anything with glass in it drops them).
class SurvBrokenGlass : SurvResource
{
	Default
	{
		Tag "Broken Glass";
		Inventory.Icon "SVGLICON";
		Inventory.PickupMessage "Picked up broken glass.";
	}
	States
	{
	Spawn:
		SVGL A -1;
		Stop;
	}
}

// Empty bottles (recipes.txt, crafting table: 3 Broken Glass / 3 Plastic Scrap). Filled at a bloater's acid puddle
// (SurvAcidPuddle.Collect): one bottle -> one Chemicals.
class SurvGlassBottle : SurvResource
{
	Default
	{
		Tag "Glass Bottle";
		Inventory.Icon "SVGBICON";
		Inventory.PickupMessage "Picked up an empty glass bottle.";
		SurvResource.StackSize 5;
		SurvResource.Desc "An empty glass bottle. Fill it at a puddle of acid for Chemicals.";
	}
	States
	{
	Spawn:
		SVGB A -1;
		Stop;
	}
}

class SurvPlasticBottle : SurvResource
{
	Default
	{
		Tag "Plastic Bottle";
		Inventory.Icon "SVPOICON";
		Inventory.PickupMessage "Picked up an empty plastic bottle.";
		SurvResource.StackSize 5;
		SurvResource.Desc "An empty plastic bottle. Fill it at a puddle of acid for Chemicals.";
	}
	States
	{
	Spawn:
		SVPO A -1;
		Stop;
	}
}

// Metal Cogs: cut from scrap at a crafting table. A machine part: the elevator brake unit needs
// them and Metal Tubing to run (SurvGenerator, machines.zs).
class SurvMetalCogs : SurvResource
{
	Default
	{
		Tag "Metal Cogs";
		Inventory.Icon "SVCOICON";
		Inventory.PickupMessage "Picked up metal cogs.";
		SurvResource.StackSize 5;
		SurvResource.Desc "Machine part. Drive gears for machinery.";
	}
	States
	{
	Spawn:
		SVCO A -1;
		Stop;
	}
}

// ---------------------------------------------------------------------------
// Consumables: used from the inventory screen and the hotbar (water also
// with the drink key, H).
// ---------------------------------------------------------------------------

class SurvConsumable : Inventory
{
	int hungerGain;
	int thirstGain;
	int healAmount;
	int sickChance;		// percent chance to take SICK_DAMAGE
	String useMessage;
	int stackSize;		// items per inventory block
	class<Inventory> cooksInto;	// what a powered microwave turns it into (machines.zs)
	int consumableFlags;
	flagdef Metal: consumableFlags, 0;	// in a can / tin: never goes in a microwave

	property HungerGain: hungerGain;
	property ThirstGain: thirstGain;
	property HealAmount: healAmount;
	property SickChance: sickChance;
	property UseMessage: useMessage;
	property StackSize: stackSize;
	property CooksInto: cooksInto;

	const SICK_DAMAGE = 6;

	Default
	{
		Inventory.Amount 1;
		Inventory.MaxAmount 999;	// the real limit is inventory blocks
		Inventory.InterHubAmount 999;
		Inventory.PickupSound "surv/pickup";
		Inventory.UseSound "surv/pickup";
		SurvConsumable.StackSize 5;
	}

	override bool Use(bool pickup)
	{
		let p = SurvivorPlayer(Owner);
		if (!p) return false;

		bool useful = (hungerGain > 0 && p.hunger < SurvivorPlayer.STAT_MAX - 1)
			|| (thirstGain > 0 && p.thirst < SurvivorPlayer.STAT_MAX - 1)
			|| (healAmount > 0 && p.health < p.GetMaxHealth(true));
		if (!useful)
		{
			p.Notify("You don't need " .. GetTag() .. " right now.");
			return false;
		}

		p.hunger = min(p.hunger + hungerGain, SurvivorPlayer.STAT_MAX);
		p.thirst = min(p.thirst + thirstGain, SurvivorPlayer.STAT_MAX);
		if (healAmount > 0) p.GiveBody(healAmount);
		if (useMessage.Length()) p.Notify(useMessage);

		if (sickChance > 0 && Random[SurvSick](1, 100) <= sickChance)
		{
			p.Notify("\cgYour stomach turns. That water was bad.");
			p.DamageMobj(null, null, SICK_DAMAGE, 'Poison', DMG_NO_ARMOR);
		}
		return true;
	}
}

class SurvCannedFood : SurvConsumable
{
	Default
	{
		Tag "Canned Food";
		+SURVCONSUMABLE.METAL
		Inventory.Icon "SVFDICON";
		Inventory.PickupMessage "Picked up a can of food.";
		SurvConsumable.HungerGain 35;
		SurvConsumable.HealAmount 10;
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "You eat the cold beans. Better than nothing.";
	}
	States
	{
	Spawn:
		SVFD A -1;
		Stop;
	}
}

// A protein bar pressed from fibre scrap (recipes.txt, by hand).
class SurvProteinBar : SurvConsumable
{
	Default
	{
		Tag "Protein Bar";
		Inventory.Icon "SVPNICON";
		Inventory.PickupMessage "Picked up a protein bar.";
		SurvConsumable.HungerGain 25;
		SurvConsumable.HealAmount 15;
		SurvConsumable.CooksInto "SurvCookedProteinBar";
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "You chew the dry, dense bar. It keeps you going.";
	}
	States
	{
	Spawn:
		SVPN A -1;
		Stop;
	}
}

class SurvCookedProteinBar : SurvConsumable
{
	Default
	{
		Tag "Cooked Protein Bar";
		Inventory.Icon "SVCPICON";
		Inventory.PickupMessage "Picked up a cooked protein bar.";
		SurvConsumable.HungerGain 25;
		SurvConsumable.HealAmount 15;
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "The warm bar is easier to chew.";
	}
	States
	{
	Spawn:
		SVCP A -1;
		Stop;
	}
}

// Snacks the staff left behind, only found (loot.txt). The bigger the item, the more food and health.
class SurvApple : SurvConsumable
{
	Default
	{
		Tag "Apple";
		Inventory.Icon "SVEAICON";
		Inventory.PickupMessage "Picked up an apple.";
		SurvConsumable.HungerGain 10;
		SurvConsumable.HealAmount 3;
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "Bruised, but still crisp.";
	}
	States
	{
	Spawn:
		SVEA A -1;
		Stop;
	}
}

class SurvBanana : SurvConsumable
{
	Default
	{
		Tag "Banana";
		Inventory.Icon "SVENICON";
		Inventory.PickupMessage "Picked up a banana.";
		SurvConsumable.HungerGain 13;
		SurvConsumable.HealAmount 4;
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "Soft and sweet, brown spots and all.";
	}
	States
	{
	Spawn:
		SVEN A -1;
		Stop;
	}
}

// Three made-up brands of chips: a small, a medium and a large bag.
class SurvChipsSmall : SurvConsumable
{
	Default
	{
		Tag "Poff Cheese Puffs";
		Inventory.Icon "SVEHICON";
		Inventory.PickupMessage "Picked up a small bag of Poff cheese puffs.";
		SurvConsumable.HungerGain 16;
		SurvConsumable.HealAmount 5;
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "The puffs are stale. You lick the orange dust off your fingers.";
	}
	States
	{
	Spawn:
		SVEH A -1;
		Stop;
	}
}

class SurvChipsMedium : SurvConsumable
{
	Default
	{
		Tag "Krax Chili Tortillas";
		Inventory.Icon "SVEIICON";
		Inventory.PickupMessage "Picked up a bag of Krax chili tortillas.";
		SurvConsumable.HungerGain 22;
		SurvConsumable.HealAmount 7;
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "Sharp corners and a slow burn. Not bad at all.";
	}
	States
	{
	Spawn:
		SVEI A -1;
		Stop;
	}
}

class SurvChipsLarge : SurvConsumable
{
	Default
	{
		Tag "Old Mesa Ridged Chips";
		Inventory.Icon "SVEJICON";
		Inventory.PickupMessage "Picked up a big bag of Old Mesa ridged chips.";
		SurvConsumable.HungerGain 30;
		SurvConsumable.HealAmount 9;
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "A whole family bag, and no family to share it with.";
	}
	States
	{
	Spawn:
		SVEJ A -1;
		Stop;
	}
}

// Three made-up brands of candy bars: a small, a medium and a large one. Mostly sugar.
class SurvCandySmall : SurvConsumable
{
	Default
	{
		Tag "Nubbi Coconut Bar";
		Inventory.Icon "SVEOICON";
		Inventory.PickupMessage "Picked up a small Nubbi coconut bar.";
		SurvConsumable.HungerGain 6;
		SurvConsumable.HealAmount 1;
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "Two bites of coconut and it's gone.";
	}
	States
	{
	Spawn:
		SVEO A -1;
		Stop;
	}
}

class SurvCandyMedium : SurvConsumable
{
	Default
	{
		Tag "Torvo Caramel Bar";
		Inventory.Icon "SVNAICON";
		Inventory.PickupMessage "Picked up a Torvo caramel bar.";
		SurvConsumable.HungerGain 9;
		SurvConsumable.HealAmount 2;
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "The caramel has set like glue, but it's sweet.";
	}
	States
	{
	Spawn:
		SVNA A -1;
		Stop;
	}
}

class SurvCandyLarge : SurvConsumable
{
	Default
	{
		Tag "Big Dune Peanut Bar";
		Inventory.Icon "SVNCICON";
		Inventory.PickupMessage "Picked up a Big Dune peanut bar.";
		SurvConsumable.HungerGain 12;
		SurvConsumable.HealAmount 3;
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "Peanuts, chocolate, more peanuts. Your hands stop shaking.";
	}
	States
	{
	Spawn:
		SVNC A -1;
		Stop;
	}
}

// A bowl of meat stew, cooked on a cooking table (recipes.txt "cook"): food, water and health.
class SurvMeatStew : SurvConsumable
{
	Default
	{
		Tag "Meat Stew";
		Inventory.Icon "SVSWICON";
		Inventory.PickupMessage "Picked up a bowl of meat stew.";
		SurvConsumable.HungerGain 70;
		SurvConsumable.ThirstGain 20;
		SurvConsumable.HealAmount 25;
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "Hot, thick and salty. You feel human again.";
	}
	States
	{
	Spawn:
		SVSW A -1;
		Stop;
	}
}

// Raw meat, hacked from a corpse (breakable SurvCorpse drops it). Edible as it is.
class SurvRawMeat : SurvConsumable
{
	Default
	{
		Tag "Raw Meat";
		Inventory.Icon "SVRMICON";
		Inventory.PickupMessage "Picked up some raw meat.";
		SurvConsumable.HungerGain 25;
		SurvConsumable.HealAmount 5;
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "You choke down the raw meat.";
		SurvConsumable.CooksInto "SurvCookedMeat";
	}
	States
	{
	Spawn:
		SVRM A -1;
		Stop;
	}
}

// Raw meat cooked in a powered microwave (SurvMicrowave): twice the food.
class SurvCookedMeat : SurvConsumable
{
	Default
	{
		Tag "Cooked Meat";
		Inventory.Icon "SVKMICON";
		Inventory.PickupMessage "Picked up some cooked meat.";
		SurvConsumable.HungerGain 50;
		SurvConsumable.HealAmount 15;
		Inventory.UseSound "surv/eat";
		SurvConsumable.UseMessage "You eat the cooked meat. Hot, and actually good.";
	}
	States
	{
	Spawn:
		SVKM A -1;
		Stop;
	}
}

class SurvDirtyWater : SurvConsumable
{
	Default
	{
		Tag "Dirty Water";
		Inventory.Icon "SVDWICON";
		Inventory.PickupMessage "Picked up a bottle of dirty water.";
		SurvConsumable.ThirstGain 20;
		Inventory.UseSound "surv/drink";
		SurvConsumable.SickChance 35;
		SurvConsumable.UseMessage "You drink the murky water.";
	}
	States
	{
	Spawn:
		SVDW A -1;
		Stop;
	}
}

class SurvCleanWater : SurvConsumable
{
	Default
	{
		Tag "Clean Water";
		Inventory.Icon "SVCWICON";
		Inventory.MaxAmount 999999;	// no practical limit: carried outside the inventory blocks (HUD supply box)
		Inventory.InterHubAmount 999999;
		Inventory.PickupMessage "Picked up a bottle of clean water.";
		SurvConsumable.ThirstGain 40;
		Inventory.UseSound "surv/drink";
		SurvConsumable.UseMessage "You drink the clean water.";
	}
	States
	{
	Spawn:
		SVCW A -1;
		Stop;
	}
}

class SurvBandage : SurvConsumable
{
	Default
	{
		Tag "Bandage";
		Inventory.Icon "SVBDICON";
		Inventory.PickupMessage "Picked up a bandage.";
		SurvConsumable.HealAmount 15;
		SurvConsumable.UseMessage "You wrap your wounds.";
	}
	States
	{
	Spawn:
		SVBD A -1;
		Stop;
	}
}

class SurvMedkit : SurvConsumable
{
	Default
	{
		Tag "Field Medkit";
		SurvConsumable.StackSize 3;
		Inventory.Icon "SVMKICON";
		Inventory.PickupMessage "Picked up a field medkit.";
		SurvConsumable.HealAmount 50;
		SurvConsumable.UseMessage "You patch yourself up with the medkit.";
	}
	States
	{
	Spawn:
		SVMK A -1;
		Stop;
	}
}
