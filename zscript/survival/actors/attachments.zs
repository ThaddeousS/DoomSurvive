// Attachments: permanent boosts the survivor equips in the attachment slot (one at a time),
// the box right of the water on the HUD and right of the hotbar on the inventory screen.
// An attachment is an inventory item (one block each, like a tool) until it is equipped:
// SurvivorPlayer.attachment then names its class and one of it sits in the slot, outside the
// grid (SurvInvUtil.GridAmount leaves it out). Equip: drag it onto the slot, or select it and
// press Enter; take it off: drag the slot back into the grid (needs a free block).
//
// A new attachment: a class from SurvAttachment with an Icon (and pickup sprite / model, ednum),
// its Tag, SurvAttachment.Desc and any of the boost properties below; for anything else,
// override Attached / Detached / AttachedTick (called only while it is the equipped one).

class SurvAttachment : Inventory
{
	String desc;			// inventory text; the boosts are listed after it (Boosts())
	int maxHealthBonus;		// added to max health
	double hungerMult;		// food drains this much as fast (0.5 = lasts twice as long)
	double thirstMult;		// water drains this much as fast
	double speedMult;		// movement speed
	double damageTakenMult;	// damage taken (0.8 = 20% less)
	int invBlockBonus;		// inventory blocks added (SurvInvUtil.Capacity)

	property Desc: desc;
	property MaxHealthBonus: maxHealthBonus;
	property HungerMult: hungerMult;
	property ThirstMult: thirstMult;
	property SpeedMult: speedMult;
	property DamageTakenMult: damageTakenMult;
	property InvBlockBonus: invBlockBonus;

	Default
	{
		Inventory.MaxAmount 999;		// several of one kind may be carried; one is equipped
		Inventory.InterHubAmount 999;
		Inventory.PickupMessage "Picked up an attachment.";
		SurvAttachment.HungerMult 1.0;
		SurvAttachment.ThirstMult 1.0;
		SurvAttachment.SpeedMult 1.0;
		SurvAttachment.DamageTakenMult 1.0;
	}

	// this item is the owner's equipped attachment
	clearscope bool IsAttached() const
	{
		let sp = SurvivorPlayer(owner);
		return sp && sp.AttachedClass() == GetClass();
	}

	// hooks, called on the equipped one
	virtual void Attached(SurvivorPlayer p) {}
	virtual void Detached(SurvivorPlayer p) {}
	virtual void AttachedTick(SurvivorPlayer p) {}

	override double GetSpeedFactor()
	{
		return IsAttached() ? speedMult : 1.;
	}

	override void ModifyDamage(int damage, Name damageType, out int newdamage, bool passive, Actor inflictor, Actor source, int flags, double angle)
	{
		if (passive && damage > 0 && damageTakenMult != 1. && IsAttached())
			newdamage = max(0, int(round(newdamage * damageTakenMult)));
	}

	// "+25 max health, food lasts 2x, ..." for the item details
	clearscope String Boosts() const
	{
		Array<String> parts;
		if (invBlockBonus) parts.Push(String.Format("%+d inventory blocks", invBlockBonus));
		if (maxHealthBonus) parts.Push(String.Format("%+d max health", maxHealthBonus));
		if (hungerMult != 1. && hungerMult > 0) parts.Push(String.Format("food lasts %.2gx", 1. / hungerMult));
		if (thirstMult != 1. && thirstMult > 0) parts.Push(String.Format("water lasts %.2gx", 1. / thirstMult));
		if (speedMult != 1.) parts.Push(String.Format("%+d%% speed", int(round((speedMult - 1.) * 100))));
		if (damageTakenMult != 1.) parts.Push(String.Format("%+d%% damage taken", int(round((damageTakenMult - 1.) * 100))));
		String s = "";
		for (int i = 0; i < parts.Size(); i++) s = s .. (i ? ", " : "") .. parts[i];
		return s;
	}

	clearscope String Description() const
	{
		String b = Boosts();
		if (!desc.Length()) return b.Length() ? b : "Attachment.";
		return b.Length() ? desc .. " " .. b .. "." : desc;
	}
}

// --- the attachments --------------------------------------------------------------

// A rucksack sewn from cloth, wired into its frame: 4 more inventory blocks while worn.
// Taking it off is refused when what's carried wouldn't fit without it (SetAttachment).
class SurvBackpack : SurvAttachment
{
	Default
	{
		Tag "Backpack";
		Inventory.Icon "SVBXICON";
		Inventory.PickupMessage "Picked up a backpack.";
		SurvAttachment.Desc "A patched canvas rucksack.";
		SurvAttachment.InvBlockBonus 4;
	}
	States
	{
	Spawn:
		SVBX A -1;
		Stop;
	}
}
