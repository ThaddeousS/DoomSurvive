class SurvCraftedPropKit : SurvPlaceableItem
{
	Default
	{
		Inventory.PickupSound "surv/pickup";
	}
}

class SurvTrashCanKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Trash Can";
		Inventory.Icon "SVTQICON";
		Inventory.PickupMessage "Picked up a trash can kit.";
		SurvPlaceableItem.PlaceClass "SurvTrashCan";
		SurvPlaceableItem.GhostClass "SurvTrashCanGhost";
		SurvPlaceableItem.Description "A trash can.";
	}
	States
	{
	Spawn:
		SVTQ A -1;
		Stop;
	}
}

class SurvTrashCanGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVTG A -1;
		Stop;
	}
}

class SurvToiletKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Toilet";
		Inventory.Icon "SVUQICON";
		Inventory.PickupMessage "Picked up a toilet kit.";
		SurvPlaceableItem.PlaceClass "SurvToilet";
		SurvPlaceableItem.GhostClass "SurvToiletGhost";
		SurvPlaceableItem.Description "A toilet.";
	}
	States
	{
	Spawn:
		SVUQ A -1;
		Stop;
	}
}

class SurvToiletGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVUG A -1;
		Stop;
	}
}

class SurvSinkKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Sink";
		Inventory.Icon "SVSQICON";
		Inventory.PickupMessage "Picked up a sink kit.";
		SurvPlaceableItem.PlaceClass "SurvSink";
		SurvPlaceableItem.GhostClass "SurvSinkGhost";
		SurvPlaceableItem.Description "A sink.";
	}
	States
	{
	Spawn:
		SVSQ A -1;
		Stop;
	}
}

class SurvSinkGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVSG A -1;
		Stop;
	}
}

class SurvReceptionDeskKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Reception Desk";
		Inventory.Icon "SVRQICON";
		Inventory.PickupMessage "Picked up a reception desk kit.";
		SurvPlaceableItem.PlaceClass "SurvReceptionCounter";
		SurvPlaceableItem.GhostClass "SurvReceptionDeskGhost";
		SurvPlaceableItem.Description "A section of the reception desk in the lobby.";
	}
	States
	{
	Spawn:
		SVRQ A -1;
		Stop;
	}
}

class SurvReceptionDeskGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVRG A -1;
		Stop;
	}
}

class SurvPottedPlantKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Potted Plant";
		Inventory.Icon "SVPQICON";
		Inventory.PickupMessage "Picked up a potted plant kit.";
		SurvPlaceableItem.PlaceClass "SurvPottedPlant";
		SurvPlaceableItem.GhostClass "SurvPottedPlantGhost";
		SurvPlaceableItem.Description "A potted plant.";
	}
	States
	{
	Spawn:
		SVPQ A -1;
		Stop;
	}
}

class SurvPottedPlantGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVPZ A -1;
		Stop;
	}
}

class SurvMicrowaveKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Microwave";
		Inventory.Icon "SVMXICON";
		Inventory.PickupMessage "Picked up a microwave kit.";
		SurvPlaceableItem.PlaceClass "SurvMicrowave";
		SurvPlaceableItem.GhostClass "SurvMicrowaveGhost";
		SurvPlaceableItem.Description "A microwave for cooking food.";
	}
	States
	{
	Spawn:
		SVMX A -1;
		Stop;
	}
}

class SurvMicrowaveGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVMG A -1;
		Stop;
	}
}

class SurvSecurityDeskKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Security Desk";
		Inventory.Icon "SVDXICON";
		Inventory.PickupMessage "Picked up a security desk kit.";
		SurvPlaceableItem.PlaceClass "SurvDesk";
		SurvPlaceableItem.GhostClass "SurvSecurityDeskGhost";
		SurvPlaceableItem.Description "A desk from the security office.";
	}
	States
	{
	Spawn:
		SVDX A -1;
		Stop;
	}
}

class SurvSecurityDeskGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVDQ A -1;
		Stop;
	}
}

class SurvParkingKioskKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Parking Kiosk";
		Inventory.Icon "SVYQICON";
		Inventory.PickupMessage "Picked up a parking kiosk kit.";
		SurvPlaceableItem.PlaceClass "SurvPayStation";
		SurvPlaceableItem.GhostClass "SurvParkingKioskGhost";
		SurvPlaceableItem.Description "A payment kiosk from the parking basement.";
	}
	States
	{
	Spawn:
		SVYQ A -1;
		Stop;
	}
}

class SurvParkingKioskGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVYG A -1;
		Stop;
	}
}
