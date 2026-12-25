class SurvCraftedPropKit : SurvPlaceableItem
{
	Default
	{
		Inventory.PickupSound "surv/pickup";
	}
}

class SurvCrateKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Storage Crate";
		Inventory.Icon "SVXQICON";
		Inventory.PickupMessage "Picked up a storage crate kit.";
		SurvPlaceableItem.PlaceClass "SurvCrate";
		SurvPlaceableItem.GhostClass "SurvCrateGhost";
		SurvPlaceableItem.Description "A searchable storage crate.";
	}
	States
	{
	Spawn:
		SVXQ A -1;
		Stop;
	}
}

class SurvCrateGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVXH A -1;
		Stop;
	}
}

class SurvLockerKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Storage Locker";
		Inventory.Icon "SVKQICON";
		Inventory.PickupMessage "Picked up a storage locker kit.";
		SurvPlaceableItem.PlaceClass "SurvLocker";
		SurvPlaceableItem.GhostClass "SurvLockerGhost";
		SurvPlaceableItem.Description "A searchable storage locker.";
	}
	States
	{
	Spawn:
		SVKQ A -1;
		Stop;
	}
}

class SurvLockerGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVKH A -1;
		Stop;
	}
}

class SurvJanitorCartKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Janitor's Cart";
		Inventory.Icon "SVJQICON";
		Inventory.PickupMessage "Picked up a janitor's cart kit.";
		SurvPlaceableItem.PlaceClass "SurvJanitorCart";
		SurvPlaceableItem.GhostClass "SurvJanitorCartGhost";
		SurvPlaceableItem.Description "A searchable janitor's cart.";
	}
	States
	{
	Spawn:
		SVJQ A -1;
		Stop;
	}
}

class SurvJanitorCartGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVJH A -1;
		Stop;
	}
}

class SurvJanitorShelfKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Supply Shelf";
		Inventory.Icon "SVSHICON";
		Inventory.PickupMessage "Picked up a supply shelf kit.";
		SurvPlaceableItem.PlaceClass "SurvJanitorShelf";
		SurvPlaceableItem.GhostClass "SurvJanitorShelfGhost";
		SurvPlaceableItem.Description "A searchable supply shelf.";
	}
	States
	{
	Spawn:
		SVSH A -1;
		Stop;
	}
}

class SurvJanitorShelfGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVSY A -1;
		Stop;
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

class SurvFridgeKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Fridge";
		Inventory.Icon "SVFQICON";
		Inventory.PickupMessage "Picked up a fridge kit.";
		SurvPlaceableItem.PlaceClass "SurvFridge";
		SurvPlaceableItem.GhostClass "SurvFridgeGhost";
		SurvPlaceableItem.Description "A searchable refrigerator.";
	}
	States
	{
	Spawn:
		SVFQ A -1;
		Stop;
	}
}

class SurvFridgeGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVFH A -1;
		Stop;
	}
}

class SurvKitchenChairKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Plastic Chair";
		Inventory.Icon "SVKXICON";
		Inventory.PickupMessage "Picked up a plastic chair kit.";
		SurvPlaceableItem.PlaceClass "SurvKitchenChair";
		SurvPlaceableItem.GhostClass "SurvKitchenChairGhost";
		SurvPlaceableItem.Description "A plastic chair on a steel frame.";
	}
	States
	{
	Spawn:
		SVKX A -1;
		Stop;
	}
}

class SurvKitchenChairGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVKY A -1;
		Stop;
	}
}

class SurvBreakTableKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Break Room Table";
		Inventory.Icon "SVBQICON";
		Inventory.PickupMessage "Picked up a break room table kit.";
		SurvPlaceableItem.PlaceClass "SurvBreakTable";
		SurvPlaceableItem.GhostClass "SurvBreakTableGhost";
		SurvPlaceableItem.Description "A table for a break room.";
	}
	States
	{
	Spawn:
		SVBQ A -1;
		Stop;
	}
}

class SurvBreakTableGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVBG A -1;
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

class SurvOfficeChairKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Office Chair";
		Inventory.Icon "SVOQICON";
		Inventory.PickupMessage "Picked up an office chair kit.";
		SurvPlaceableItem.PlaceClass "SurvOfficeChair";
		SurvPlaceableItem.GhostClass "SurvOfficeChairGhost";
		SurvPlaceableItem.Description "An office chair that can be sat on.";
	}
	States
	{
	Spawn:
		SVOQ A -1;
		Stop;
	}
}

class SurvOfficeChairGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVOH A -1;
		Stop;
	}
}

// arg0: 0 upright, 1 tipped over on its back. The lobby's office chair can also
// be crafted, placed and sat on; only a player-placed chair returns its kit when broken.
class SurvOfficeChair : SurvSeat
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 50;
		SurvProp.Drops "SurvCloth 1, SurvPlasticScrap 1, SurvScrapMetal 1";
		SurvProp.DebrisColor "40 40 44";
		SurvProp.CrackFrames "AB";
		SurvProp.CrackStart "C";
		Tag "Office Chair";
		Radius 10;
		Height 36;
	}

	override String BreakDrops()
	{
		return placedByPlayer ? drops .. ", SurvOfficeChairKit 1" : drops;
	}

	States
	{
	Spawn:
		SVOC A -1;
		Stop;
	Tipped:
		SVOC B -1;
		Stop;
	}

	override State VariantState(int v)
	{
		if (v != 1) return null;
		A_SetSize(-1, 20);
		return ResolveState("Tipped");
	}

	override bool CanSit() const { return args[0] != 1; }
}

class SurvLobbyChairKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Lobby Chair";
		Inventory.Icon "SVLQICON";
		Inventory.PickupMessage "Picked up a lobby chair kit.";
		SurvPlaceableItem.PlaceClass "SurvLobbyChair";
		SurvPlaceableItem.GhostClass "SurvLobbyChairGhost";
		SurvPlaceableItem.Description "A waiting-room chair from the lobby.";
	}
	States
	{
	Spawn:
		SVLQ A -1;
		Stop;
	}
}

class SurvLobbyChairGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVLG A -1;
		Stop;
	}
}

// Waiting-room seat, 24 wide: a row of them joins up into a bench.
// arg0: 0 seat with one armrest (its left), 1 end seat (both armrests).
// One in four seats (picked from the position) has a torn, stained cushion.
class SurvLobbyChair : SurvSeat
{
	Default
	{
		+SURVPROP.BREAKABLE
		Health 60;
		SurvProp.Drops "SurvFiberScrap 2-4, SurvScrapMetal 1, SurvPlasticScrap 1";
		SurvProp.DebrisColor "70 80 110";
		SurvProp.CrackFrames "ABCD";
		SurvProp.CrackStart "E";
		Tag "Lobby Chair";
		Radius 11;
		Height 32;
	}
	States
	{
	Spawn:
		SVLC A -1;
		Stop;
	End:
		SVLC B -1;
		Stop;
	Torn:
		SVLC C -1;
		Stop;
	TornEnd:
		SVLC D -1;
		Stop;
	}
	override State VariantState(int v)
	{
		bool torn = (int(floor(pos.x / 24)) * 7 + int(floor(pos.y / 24)) * 3) % 4 == 0;
		if (v == 1)
		{
			if (torn) return ResolveState("TornEnd");
			return ResolveState("End");
		}
		if (torn) return ResolveState("Torn");
		return null;
	}
}

class SurvCraftingTableKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Crafting Table";
		Inventory.Icon "SVCIICON";
		Inventory.PickupMessage "Picked up a crafting table (flat-packed).";
		SurvPlaceableItem.PlaceClass "SurvCraftingTable";
		SurvPlaceableItem.GhostClass "SurvCraftingTableGhost";
	}
	States
	{
	Spawn:
		SVCI A -1;
		Stop;
	}
}

class SurvCraftingTableGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVCG A -1;
		Stop;
	}
}

class SurvCraftingTable : SurvCraftingTableBase
{
	Default
	{
		Tag "Crafting Table";
		+SURVCRAFTINGTABLEBASE.BREAKABLE
		+SHOOTABLE
		+NOICEDEATH
		Health 100;
		PainChance 0;
		SurvCraftingTableBase.Drops "SurvCraftingTableKit 1";
		SurvCraftingTableBase.DebrisColor "130 92 54";
		SurvCraftingTableBase.BreakSound "surv/break";
		SurvCraftingTableBase.CrackFrames "A";
		SurvCraftingTableBase.CrackStart "B";
		Radius 22;
		Height 34;
		Mass 100000;
		+SOLID
		+DONTTHRUST
		+NOBLOOD
		+NOTAUTOAIMED
	}
	States
	{
	Spawn:
		SVCT A -1;
		Stop;
	Broken:
		TNT1 A 1;
		Stop;
	}
}

class SurvCookingTableKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Cooking Table";
		Inventory.Icon "SVKIICON";
		Inventory.PickupMessage "Picked up a cooking table (flat-packed).";
		SurvPlaceableItem.PlaceClass "SurvCookingTable";
		SurvPlaceableItem.GhostClass "SurvCookingTableGhost";
		SurvPlaceableItem.Description "A cooking table for preparing food and complex dishes.";
	}
	States
	{
	Spawn:
		SVKI A -1;
		Stop;
	}
}

class SurvCookingTableGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVKG A -1;
		Stop;
	}
}

class SurvCookingTable : SurvCraftingTable
{
	Default
	{
		Tag "Cooking Table";
		SurvCraftingTableBase.Drops "SurvCookingTableKit 1";
		SurvCraftingTableBase.DebrisColor "120 100 80";
	}
	States
	{
	Spawn:
		SVKT A -1;
		Stop;
	}

	override bool CanMake(SurvRecipe r) const { return r.needsCook; }
	override Name ScreenMenu() const { return 'SurvCookingMenu'; }
	override String CraftSound() const { return "surv/cook"; }
}

// --- OFFICE's furniture (the props are in office.zs) ---

class SurvOfficeDeskKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Office Desk";
		Inventory.Icon "SVWQICON";
		Inventory.PickupMessage "Picked up an office desk kit.";
		SurvPlaceableItem.PlaceClass "SurvOfficeDesk";
		SurvPlaceableItem.GhostClass "SurvOfficeDeskGhost";
		SurvPlaceableItem.Description "A long desk: room for a monitor and a chair behind it.";
	}
	States
	{
	Spawn:
		SVWQ A -1;
		Stop;
	}
}

class SurvOfficeDeskGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVWH A -1;
		Stop;
	}
}

class SurvFilingCabinetKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Filing Cabinet";
		Inventory.Icon "SVFXICON";
		Inventory.PickupMessage "Picked up a filing cabinet kit.";
		SurvPlaceableItem.PlaceClass "SurvFilingCabinet";
		SurvPlaceableItem.GhostClass "SurvFilingCabinetGhost";
		SurvPlaceableItem.Description "A low drawer cabinet to keep things in.";
	}
	States
	{
	Spawn:
		SVFX A -1;
		Stop;
	}
}

class SurvFilingCabinetGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVFY A -1;
		Stop;
	}
}

class SurvTaskChairKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Desk Chair";
		Inventory.Icon "SVTXICON";
		Inventory.PickupMessage "Picked up a desk chair kit.";
		SurvPlaceableItem.PlaceClass "SurvTaskChair";
		SurvPlaceableItem.GhostClass "SurvTaskChairGhost";
		SurvPlaceableItem.Description "A mesh swivel chair that can be sat on.";
	}
	States
	{
	Spawn:
		SVTX A -1;
		Stop;
	}
}

class SurvTaskChairGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVTZ A -1;
		Stop;
	}
}

class SurvCubiclePanelKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Cubicle Wall";
		Inventory.Icon "SVCQICON";
		Inventory.PickupMessage "Picked up a cubicle wall kit.";
		SurvPlaceableItem.PlaceClass "SurvCubiclePanel";
		SurvPlaceableItem.GhostClass "SurvCubiclePanelGhost";
		SurvPlaceableItem.Description "A partition panel, 64 wide: cover to hide behind.";
	}
	States
	{
	Spawn:
		SVCQ A -1;
		Stop;
	}
}

class SurvCubiclePanelGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVCY A -1;
		Stop;
	}
}

class SurvPhotocopierKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Photocopier";
		Inventory.Icon "SVCXICON";
		Inventory.PickupMessage "Picked up a photocopier kit.";
		SurvPlaceableItem.PlaceClass "SurvPhotocopier";
		SurvPlaceableItem.GhostClass "SurvPhotocopierGhost";
		SurvPlaceableItem.Description "A big copier. Things can be kept in its trays.";
	}
	States
	{
	Spawn:
		SVCX A -1;
		Stop;
	}
}

class SurvPhotocopierGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVCJ A -1;
		Stop;
	}
}

class SurvWaterCoolerKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Water Cooler";
		Inventory.Icon "SVWXICON";
		Inventory.PickupMessage "Picked up a water cooler kit.";
		SurvPlaceableItem.PlaceClass "SurvWaterCooler";
		SurvPlaceableItem.GhostClass "SurvWaterCoolerGhost";
		SurvPlaceableItem.Description "A water cooler: keeps bottles.";
	}
	States
	{
	Spawn:
		SVWX A -1;
		Stop;
	}
}

class SurvWaterCoolerGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVWG A -1;
		Stop;
	}
}

class SurvWhiteboardKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Whiteboard";
		Inventory.Icon "SVWZICON";
		Inventory.PickupMessage "Picked up a whiteboard kit.";
		SurvPlaceableItem.PlaceClass "SurvWhiteboard";
		SurvPlaceableItem.GhostClass "SurvWhiteboardGhost";
		SurvPlaceableItem.Description "A whiteboard on wheels.";
	}
	States
	{
	Spawn:
		SVWZ A -1;
		Stop;
	}
}

class SurvWhiteboardGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVWY A -1;
		Stop;
	}
}

class SurvBookshelfKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Bookshelf";
		Inventory.Icon "SVBWICON";
		Inventory.PickupMessage "Picked up a bookshelf kit.";
		SurvPlaceableItem.PlaceClass "SurvBookshelf";
		SurvPlaceableItem.GhostClass "SurvBookshelfGhost";
		SurvPlaceableItem.Description "A tall bookshelf to keep things on.";
	}
	States
	{
	Spawn:
		SVBW A -1;
		Stop;
	}
}

class SurvBookshelfGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVBY A -1;
		Stop;
	}
}

// --- ATRIUM's laboratory and the other breakable props it uses (lab.zs, lobby.zs, vehicles.zs) ---

class SurvCoffeeTableKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Coffee Table";
		Inventory.Icon "SVYAICON";
		Inventory.PickupMessage "Picked up a coffee table kit.";
		SurvPlaceableItem.PlaceClass "SurvCoffeeTable";
		SurvPlaceableItem.GhostClass "SurvCoffeeTableGhost";
		SurvPlaceableItem.Description "A low wooden table for a seating group.";
	}
	States
	{
	Spawn:
		SVYA A -1;
		Stop;
	}
}

class SurvCoffeeTableGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVYB A -1;
		Stop;
	}
}

class SurvDeskMonitorKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Computer Monitor";
		Inventory.Icon "SVYCICON";
		Inventory.PickupMessage "Picked up a computer monitor kit.";
		SurvPlaceableItem.PlaceClass "SurvDeskMonitor";
		SurvPlaceableItem.GhostClass "SurvDeskMonitorGhost";
		SurvPlaceableItem.Description "A monitor, keyboard and mouse to stand on a desk.";
	}
	States
	{
	Spawn:
		SVYC A -1;
		Stop;
	}
}

class SurvDeskMonitorGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVYD A -1;
		Stop;
	}
}

class SurvMilitarySupplyBoxKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Military Supply Box";
		Inventory.Icon "SVYEICON";
		Inventory.PickupMessage "Picked up a military supply box kit.";
		SurvPlaceableItem.PlaceClass "SurvMilitarySupplyBox";
		SurvPlaceableItem.GhostClass "SurvMilitarySupplyBoxGhost";
		SurvPlaceableItem.Description "A wooden supply box to keep things in.";
	}
	States
	{
	Spawn:
		SVYE A -1;
		Stop;
	}
}

class SurvMilitarySupplyBoxGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVYF A -1;
		Stop;
	}
}

class SurvLabBenchKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Lab Bench";
		Inventory.Icon "SVYHICON";
		Inventory.PickupMessage "Picked up a lab bench kit.";
		SurvPlaceableItem.PlaceClass "SurvLabBench";
		SurvPlaceableItem.GhostClass "SurvLabBenchGhost";
		SurvPlaceableItem.Description "A long laboratory bench with a reagent shelf.";
	}
	States
	{
	Spawn:
		SVYH A -1;
		Stop;
	}
}

class SurvLabBenchGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVYI A -1;
		Stop;
	}
}

class SurvMicroscopeKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Microscope";
		Inventory.Icon "SVYJICON";
		Inventory.PickupMessage "Picked up a microscope kit.";
		SurvPlaceableItem.PlaceClass "SurvMicroscope";
		SurvPlaceableItem.GhostClass "SurvMicroscopeGhost";
		SurvPlaceableItem.Description "A laboratory microscope.";
	}
	States
	{
	Spawn:
		SVYJ A -1;
		Stop;
	}
}

class SurvMicroscopeGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVYK A -1;
		Stop;
	}
}

class SurvCentrifugeKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Centrifuge";
		Inventory.Icon "SVYLICON";
		Inventory.PickupMessage "Picked up a centrifuge kit.";
		SurvPlaceableItem.PlaceClass "SurvCentrifuge";
		SurvPlaceableItem.GhostClass "SurvCentrifugeGhost";
		SurvPlaceableItem.Description "A benchtop centrifuge.";
	}
	States
	{
	Spawn:
		SVYL A -1;
		Stop;
	}
}

class SurvCentrifugeGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVYM A -1;
		Stop;
	}
}

class SurvServerRackKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Server Rack";
		Inventory.Icon "SVYNICON";
		Inventory.PickupMessage "Picked up a server rack kit.";
		SurvPlaceableItem.PlaceClass "SurvServerRack";
		SurvPlaceableItem.GhostClass "SurvServerRackGhost";
		SurvPlaceableItem.Description "A server cabinet to keep parts in.";
	}
	States
	{
	Spawn:
		SVYN A -1;
		Stop;
	}
}

class SurvServerRackGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVYO A -1;
		Stop;
	}
}

class SurvLabConsoleKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Control Console";
		Inventory.Icon "SVYRICON";
		Inventory.PickupMessage "Picked up a control console kit.";
		SurvPlaceableItem.PlaceClass "SurvLabConsole";
		SurvPlaceableItem.GhostClass "SurvLabConsoleGhost";
		SurvPlaceableItem.Description "Two screens over a sloping control panel.";
	}
	States
	{
	Spawn:
		SVYR A -1;
		Stop;
	}
}

class SurvLabConsoleGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVYS A -1;
		Stop;
	}
}

class SurvFumeHoodKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Fume Hood";
		Inventory.Icon "SVYTICON";
		Inventory.PickupMessage "Picked up a fume hood kit.";
		SurvPlaceableItem.PlaceClass "SurvFumeHood";
		SurvPlaceableItem.GhostClass "SurvFumeHoodGhost";
		SurvPlaceableItem.Description "A ventilated laboratory hood with a cupboard under it.";
	}
	States
	{
	Spawn:
		SVYT A -1;
		Stop;
	}
}

class SurvFumeHoodGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVUF A -1;
		Stop;
	}
}

class SurvGasCylindersKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Gas Cylinders";
		Inventory.Icon "SVYVICON";
		Inventory.PickupMessage "Picked up gas cylinders kit.";
		SurvPlaceableItem.PlaceClass "SurvGasCylinders";
		SurvPlaceableItem.GhostClass "SurvGasCylindersGhost";
		SurvPlaceableItem.Description "Steel gas cylinders chained in a rack.";
	}
	States
	{
	Spawn:
		SVYV A -1;
		Stop;
	}
}

class SurvGasCylindersGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVYW A -1;
		Stop;
	}
}

class SurvAnalyzerKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Analyzer";
		Inventory.Icon "SVYXICON";
		Inventory.PickupMessage "Picked up an analyzer kit.";
		SurvPlaceableItem.PlaceClass "SurvAnalyzer";
		SurvPlaceableItem.GhostClass "SurvAnalyzerGhost";
		SurvPlaceableItem.Description "A laboratory analyzer to keep parts in.";
	}
	States
	{
	Spawn:
		SVYX A -1;
		Stop;
	}
}

class SurvAnalyzerGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVYY A -1;
		Stop;
	}
}

class SurvChemCabinetKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Chemical Cabinet";
		Inventory.Icon "SVYZICON";
		Inventory.PickupMessage "Picked up a chemical cabinet kit.";
		SurvPlaceableItem.PlaceClass "SurvChemCabinet";
		SurvPlaceableItem.GhostClass "SurvChemCabinetGhost";
		SurvPlaceableItem.Description "A glass-fronted cabinet for chemicals.";
	}
	States
	{
	Spawn:
		SVYZ A -1;
		Stop;
	}
}

class SurvChemCabinetGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVUA A -1;
		Stop;
	}
}

class SurvExamTableKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Examination Table";
		Inventory.Icon "SVUBICON";
		Inventory.PickupMessage "Picked up an examination table kit.";
		SurvPlaceableItem.PlaceClass "SurvExamTable";
		SurvPlaceableItem.GhostClass "SurvExamTableGhost";
		SurvPlaceableItem.Description "A padded examination table.";
	}
	States
	{
	Spawn:
		SVUB A -1;
		Stop;
	}
}

class SurvExamTableGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVUC A -1;
		Stop;
	}
}

class SurvSpecimenTankKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Specimen Tank";
		Inventory.Icon "SVUDICON";
		Inventory.PickupMessage "Picked up a specimen tank kit.";
		SurvPlaceableItem.PlaceClass "SurvSpecimenTank";
		SurvPlaceableItem.GhostClass "SurvSpecimenTankGhost";
		SurvPlaceableItem.Description "A tall glass tank on a steel base.";
	}
	States
	{
	Spawn:
		SVUD A -1;
		Stop;
	}
}

class SurvSpecimenTankGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVUE A -1;
		Stop;
	}
}

// --- LOBBY's breakable props that had no kit (lobby.zs, kitchen.zs, utility.zs) ---

class SurvReceptionDrawersKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Reception Drawers";
		Inventory.Icon "SVUHICON";
		Inventory.PickupMessage "Picked up a set of reception drawers kit.";
		SurvPlaceableItem.PlaceClass "SurvReceptionDrawers";
		SurvPlaceableItem.GhostClass "SurvReceptionDrawersGhost";
		SurvPlaceableItem.Description "A desk segment with drawers to keep things in.";
	}
	States
	{
	Spawn:
		SVUH A -1;
		Stop;
	}
}

class SurvReceptionDrawersGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVUI A -1;
		Stop;
	}
}

class SurvKitchenCounterKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Kitchen Counter";
		Inventory.Icon "SVUJICON";
		Inventory.PickupMessage "Picked up a kitchen counter kit.";
		SurvPlaceableItem.PlaceClass "SurvKitchenCounter";
		SurvPlaceableItem.GhostClass "SurvKitchenCounterGhost";
		SurvPlaceableItem.Description "A counter segment, room for a microwave on top.";
	}
	States
	{
	Spawn:
		SVUJ A -1;
		Stop;
	}
}

class SurvKitchenCounterGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVUK A -1;
		Stop;
	}
}

class SurvKitchenCabinetKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Kitchen Cupboard";
		Inventory.Icon "SVULICON";
		Inventory.PickupMessage "Picked up a kitchen cupboard kit.";
		SurvPlaceableItem.PlaceClass "SurvKitchenCabinet";
		SurvPlaceableItem.GhostClass "SurvKitchenCabinetGhost";
		SurvPlaceableItem.Description "A counter segment with a cupboard to keep things in.";
	}
	States
	{
	Spawn:
		SVUL A -1;
		Stop;
	}
}

class SurvKitchenCabinetGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVUM A -1;
		Stop;
	}
}

class SurvMopBucketKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Mop Bucket";
		Inventory.Icon "SVUNICON";
		Inventory.PickupMessage "Picked up a mop bucket kit.";
		SurvPlaceableItem.PlaceClass "SurvMopBucket";
		SurvPlaceableItem.GhostClass "SurvMopBucketGhost";
		SurvPlaceableItem.Description "A janitor's bucket with its mop.";
	}
	States
	{
	Spawn:
		SVUN A -1;
		Stop;
	}
}

class SurvMopBucketGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVUO A -1;
		Stop;
	}
}

class SurvWetFloorSignKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Wet Floor Sign";
		Inventory.Icon "SVUPICON";
		Inventory.PickupMessage "Picked up a wet floor sign kit.";
		SurvPlaceableItem.PlaceClass "SurvWetFloorSign";
		SurvPlaceableItem.GhostClass "SurvWetFloorSignGhost";
		SurvPlaceableItem.Description "A yellow warning sign.";
	}
	States
	{
	Spawn:
		SVUP A -1;
		Stop;
	}
}

class SurvWetFloorSignGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVUR A -1;
		Stop;
	}
}

// --- BASEMENT01's computer (containers.zs) ---

class SurvComputerKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Computer";
		Inventory.Icon "SVUSICON";
		Inventory.PickupMessage "Picked up a computer kit.";
		SurvPlaceableItem.PlaceClass "SurvComputer";
		SurvPlaceableItem.GhostClass "SurvComputerGhost";
		SurvPlaceableItem.Description "An office computer to keep parts in.";
	}
	States
	{
	Spawn:
		SVUS A -1;
		Stop;
	}
}

class SurvComputerGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVUT A -1;
		Stop;
	}
}

class SurvSecurityConsoleKit : SurvCraftedPropKit
{
	Default
	{
		Tag "Security Console";
		Inventory.Icon "SVQIICON";
		Inventory.PickupMessage "Picked up a security console kit.";
		SurvPlaceableItem.PlaceClass "SurvSecurityConsole";
		SurvPlaceableItem.GhostClass "SurvSecurityConsoleGhost";
		SurvPlaceableItem.Description "A guard's desk with three camera screens, keyboards and a joystick.";
	}
	States
	{
	Spawn:
		SVQI A -1;
		Stop;
	}
}

class SurvSecurityConsoleGhost : SurvPlaceGhost
{
	States
	{
	Spawn:
		SVQH A -1;
		Stop;
	}
}

