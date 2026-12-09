// Resources (crafting materials) and consumables.

// ---------------------------------------------------------------------------
// Raw resources: stackable, not usable directly.
// ---------------------------------------------------------------------------

class SurvResource : Inventory
{
	int stackSize;	// items per inventory block
	property StackSize: stackSize;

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
		Tag "Scrap Metal";
		Inventory.Icon "SVSCICON";
		Inventory.PickupMessage "Picked up scrap metal.";
	}
	States
	{
	Spawn:
		SVSC A -1;
		Stop;
	}
}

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

// ---------------------------------------------------------------------------
// Consumables: used from the inventory screen, the hotbar and the
// quick keys (H drink / F heal).
// ---------------------------------------------------------------------------

class SurvConsumable : Inventory
{
	int hungerGain;
	int thirstGain;
	int healAmount;
	int sickChance;		// percent chance to take SICK_DAMAGE
	String useMessage;
	int stackSize;		// items per inventory block

	property HungerGain: hungerGain;
	property ThirstGain: thirstGain;
	property HealAmount: healAmount;
	property SickChance: sickChance;
	property UseMessage: useMessage;
	property StackSize: stackSize;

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
		Inventory.Icon "SVFDICON";
		Inventory.PickupMessage "Picked up a can of food.";
		SurvConsumable.HungerGain 35;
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
