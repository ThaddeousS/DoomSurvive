// Employee break room behind MAP02's front desk: a kitchen counter run with a sink, a
// microwave and a fridge, a table with chairs. All voxel props (models from
// tools/make_voxels.py, kitchen_props()); arg0 picks a variant (SurvProp).

// Square break-room table (48x48), a few mugs and papers left on it.
class SurvBreakTable : SurvProp
{
	Default
	{
		Tag "Table";
		Radius 24;
		Height 30;
	}
	States
	{
	Spawn:
		SVBT A -1;
		Stop;
	}
}

// Plastic stacking chair; the front faces the actor's angle. arg0: 1 = knocked over.
class SurvKitchenChair : SurvProp
{
	Default
	{
		Tag "Chair";
		Radius 8;
		Height 32;		// the whole chair: as a 18-high seat it would be a step up onto the table
	}
	States
	{
	Spawn:
		SVKC A -1;
		Stop;
	Tipped:
		SVKC B -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Tipped");
		return null;
	}
}

// One 32-unit segment of the kitchen counter (cupboard doors under a drawer row, dark
// worktop); segments side by side make the run, back against the wall. arg0: 1 = the sink.
class SurvKitchenCounter : SurvProp
{
	Default
	{
		Tag "Counter";
		Radius 15;
		Height 36;
	}
	States
	{
	Spawn:
		SVKN A -1;
		Stop;
	Sink:
		SVKN B -1;
		Stop;
	}
	override State VariantState(int v)
	{
		if (v == 1) return ResolveState("Sink");
		return null;
	}
}

// A counter segment that can be searched (looks like the others until its drawer is out).
class SurvKitchenCabinet : SurvContainer
{
	Default
	{
		Tag "Kitchen Cupboard";
		Radius 15;
		Height 36;
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "kitchen";
	}
	States
	{
	Spawn:
		SVKB A -1;
		Stop;
	Searched:		// drawer pulled out
		SVKB B -1;
		Stop;
	}
}

// Microwave on the counter (NOGRAVITY: its height comes from the map thing). No power.
class SurvMicrowave : SurvDeadFixture
{
	Default
	{
		Tag "Microwave";
		Radius 10;
		Height 12;
		-SOLID
		+NOGRAVITY
		SurvDeadFixture.Prompt "Use Microwave";
		SurvDeadFixture.UseMessage "The display stays dark. No power.";
	}
	States
	{
	Spawn:
		SVMW A -1;
		Stop;
	}
}

// Fridge, back against the wall. Searched: door swung open.
class SurvFridge : SurvContainer
{
	Default
	{
		Tag "Fridge";
		Radius 15;
		Height 72;
		SurvContainer.Verb "Search";
		SurvContainer.LootTable "fridge";
	}
	States
	{
	Spawn:
		SVFR A -1;
		Stop;
	Searched:
		SVFR B -1;
		Stop;
	}
}
