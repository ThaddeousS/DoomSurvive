# Doom Survival Mod — Project Context

## The game
A survival/crafting total conversion for the Doom engine. The story is its own, not
Doom's: the player wakes as a marine with no memory, in the aftermath of a large
battle at a classified facility. Gameplay is about surviving through crafting,
scavenging and other means, with combat against the monsters.

The player's unit assaulted the facility; why, the player doesn't remember. The
battle is over: things are broken, walls are shot up, and dead marines lie everywhere
(no monster bodies: monsters, alive or dead, vanish at dawn) (levels should show that aftermath). Something went wrong inside,
and it is causing monsters to spawn every night. The goal is to push deeper, to the
centre of the facility, and find out what happened there and why the marines were
sent in, surviving the nightly waves along the way.

The Freedoom (Doom II-compatible) monsters / sprites are stand-ins (see below), so code and data still say
"demon" for a monster in places; player-facing text should say "monsters" / "creatures"
and never refer to Doom, Hell or the Doom guy.

## Engine and target
- Engine: **UZDoom** (the community fork/successor of GZDoom, GPLv3). Use ZScript.
- Game data: **Freedoom** (freedoom2.wad, BSD-licensed, Doom II-compatible) replaces doom2.wad
  for now. Its monsters, sprites, sounds, textures and music are the stand-ins. Dev runs use
  `-iwad freedoom2.wad`; the standalone package embeds it (see "Standalone build"). The goal is a
  **standalone, sellable game**: our own IWAD (ipk3 with IWADINFO), only original or freely
  licensed assets. Nothing may need doom2.wad (only names Freedoom also has). Prefer our own
  SV*/Surv* assets for new content, so Freedoom can be replaced later.
- Dev workflow: the mod lives as a **plain folder** (not a zipped PK3) and is loaded
  with `-file <folder>`. Zip into a .pk3 only for releases.

## Tools
- VS Code (with a ZScript syntax extension and the Claude Code extension)
- SLADE 3 — resource editing, packing PK3s
- Ultimate Doom Builder — maps (UDMF format)

## Planned systems
- **Survival stats**: hunger, thirst, fatigue (maybe infection/radiation). Custom
  PlayerPawn subclass that drains stats over time and applies effects at low values.
- **Resources/items**: Inventory subclasses with stack limits (scrap metal, cloth,
  chemicals, rations, batteries, etc.).
- **Crafting**: custom menu; recipes defined in a data-driven text lump
  (`recipes.txt`) parsed at startup so recipes can be added without code changes.
- **Scavenging**: usable containers (lockers, crates, corpses, supply drops) with
  randomized loot tables; stay empty once searched.
- **The base**: hub of connected maps (barracks, armory, medbay, motor pool, the
  breach zone) using MAPINFO hub clusters so state persists between maps.
- **Fortifying**: placeable actors (barricades, turrets, campfires, traps). Not true
  geometry building.
- **Day/night + threat cycles**: light level changes, stronger monster waves at night.
- **HUD**: custom BaseStatusBar subclass showing stats, quick slots, crafting prompt.

## First milestone (vertical slice) — built, now being playtested
One map, hunger + thirst, ~5 resources, ~6 recipes, searchable containers, a few
enemies, basic HUD. Get this fun before expanding.

## Folder layout
```
zscript.zs              entry point, #includes zscript/survival/*
zscript/survival/       our ZScript. Keep it in this subfolder: a file at a path the
                        engine also uses (e.g. zscript/events.zs) is a fatal "overriding
                        core lump" error. Sorted into world/ (non-interactive map decoration:
                        lights, plants, effects, wrecks, aftermath), hud/ (HUD, inventory menus
                        and inventory management), weapons/ and actors/ (enemies/ for monsters
                        and their portals, props/ for world props and devices, npc/ for people to talk to,
                        one file per NPC; items and utility actors stay directly in actors/); the core systems (data, player,
                        events, daynight, waves) stay at the top. zscript.zs #includes each file
                        by its path: a new file needs a line there.
  data.zs               SurvData (StaticEventHandler): parses recipes.txt + loot.txt + waves.txt, RollLoot(),
                        EnemiesPerWave / EnemyTypeMult / WaveInterval(map) (per-map waves.txt values, raised by MAPINFO skill or the current map's dev override), PickWaveMonster(typeMult).
                        SurvWorldConfig: the World / Player Settings a game started with (dayMinutes, hungerMinutes,
                        thirstMinutes, stackSize; healthAtStart, blockCount, waterAtStart, foodAtStart), a STAT_STATIC
                        thinker (saved, kept through the hub) made from the surv_world_* / surv_player_* CVars
                        by the first map load that finds none (SurvData.WorldLoaded -> GetOrCreate; SurvData.config).
                        Read anywhere (clearscope) through SurvWorldConfig.DayLengthTics / HungerSeconds / ThirstSeconds /
                        ItemsPerBlock / InvBlocks / StartHealth / StartWater / StartFood, which fall back to its defaults
                        (consts) before the first load
  player.zs             SurvivorPlayer: hunger/thirst drain, starvation damage, slow when weak, and stamina:
                        running drains 20 points/s (field runStamina: PlayerPawn's own `stamina`
                        is the engine's max-health upgrade, GetMaxHealth adds it, so never reuse that name), walking restores 2.5/s, standing 10/s, sitting 15/s;
                        at zero, running is capped at walking speed and movement is 70% until stamina reaches 25.
                        Starts with no weapon (the wrench lies on the ground by CANYON's start), 2 canned
                        food, 2 clean water (StartItem), then on its first tic ApplyStart (once per game: startApplied,
                        saved, travels through the hub) sets the Player Settings health, canned food and clean water
  actors/attachments.zs SurvAttachment (: Inventory): permanent boosts for the attachment slot (see "Attachment slot").
                        SurvBackpack 20124 (SVBX, make_props.py backpack): +4 inventory blocks (InvBlockBonus); recipe 3 Cloth +
                        2 Wiring, `table`
  actors/items.zs       SurvResource (materials) and SurvConsumable (food/water/heal) classes; SurvRawMeat
                        (20096, edible, from breaking corpses). Scrap kinds: Metal Scrap (SurvScrapMetal 20010,
                        found and from breaking props) and, from breaking props, SurvWoodScrap 20119 (crate, desk, supply box, kitchen
                        counter / table, reception counter / drawers, coffee table; also crate / desk / trash can loot; 2 make a Wood Plank; model by
                        make_models.py wood_scrap), SurvElectronicScrap
                        20098 (computer, desk monitor, fridge, microwave; also most loot tables and floor pickups in the maps; with Plastic Scrap it makes Wiring), SurvFiberScrap 20099 (potted plants, office / lobby chairs, janitor cart; also most loot tables; 2 make a Cloth; model by make_models.py fiber_scrap), SurvPlasticScrap
                        20100 (computer, monitor, fridge, microwave, kitchen counter / table, chairs, janitor cart, toilet,
                        rain tank), SurvBrokenGlass 20101
                        (computer, monitor, fridge, microwave; also used in craftable-prop recipes). SurvMetalCogs 20102 (machine part: repairs the elevator brake unit,
                        SurvResource.Desc = its inventory text), SurvCookedMeat 20103 (+50 food, from the microwave).
                        Food heals too (HealAmount): canned food +35 food / +10 health, raw meat +25 / +5, cooked meat +50 / +15.
                        SurvProteinBar 20125 (SVPN): +25 food / +15 health; recipe 3 Fiber Scrap
                        by hand;
                        SurvCookedProteinBar (SVCP) is made by cooking it in a microwave
                        Found snacks (only loot.txt; the bigger, the more: food / health): SurvApple 20234 (SVEA) 10 / 3, SurvBanana 20235
                        (SVEN) 13 / 4, and three made-up brands of chips: SurvChipsSmall 20236 (SVEH, "Poff Cheese Puffs") 16 / 5,
                        SurvChipsMedium 20237 (SVEI, "Krax Chili Tortillas") 22 / 7, SurvChipsLarge 20238 (SVEJ, "Old Mesa Ridged
                        Chips") 30 / 9, and of candy bars: SurvCandySmall 20239 (SVEO, "Nubbi Coconut Bar") 6 / 1, SurvCandyMedium 20240
                        (SVNA, "Torvo Caramel Bar") 9 / 2, SurvCandyLarge 20241 (SVNC, "Big Dune Peanut Bar") 12 / 3
                        (gen_props.py apple / banana / chips_* / candy_*; props_scans chips() / candy() letter the wrappers). Protein bars are
                        in most of the same tables too
                        SurvConsumable.CooksInto (raw meat -> cooked meat, protein bar -> cooked protein bar);
                        +SURVCONSUMABLE.METAL (canned food: no microwave). Their pickups
                        (and the barricade / crafting table kits) are 3D models; their sprite images are front views
                        rendered from the meshes (make_models.py ensure_sprites); Inventory.Icon = graphics/icons/<SPR>ICON
  hud/inventory.zs      SurvInvUtil: which items show in grids, stack sizes, block counting, room checks
  actors/props/breakable.zs mixin SurvBreakable, used by SurvContainer, SurvProp and SurvCraftingTable: Health, `Drops` ("Class
                        [n | min-max], ..."; virtual BreakDrops() for variants), +SURVCONTAINER/SURVPROP.BREAKABLE,
                        DebrisColor, BreakSound. Breakable ones are shootable, but only a player's melee hit (or a bloater's acid, SurvAcidSpit, or a charger while IsCharging())
                        (ReadyWeapon.bMeleeWeapon) damages them; at 0 health the class's Die calls BreakApart: drops
                        scatter like a player's drop (SpawnDrop: one-item pickups, at most SurvivorPlayer.MAX_DROP_PILES
                        per item, thrown at 2-6 speed in a direction it has room in: TossSpot puts each at the first spot clear of
                        walls going out from the middle, never past the nearest wall that way; a pickup's radius is 20, so one
                        spawned at a prop against a wall overlapped it and couldn't move), splinters, dust, sound, then the "Broken" state (TNT1 = gone). The wrench
                        plays surv/knock on a container. Damage shows: cracked model copies at health <= 75 / 50 / 25 %
                        (meshes/<object>/ frames after the intact ones: the intact geometry with cracks drawn into
                        its skin, progressive: each stage keeps the last one's cracks, grows them and adds more.
                        make_models.py progressive_cracks, tuned by its CRACK_* constants; Mesh.save(cracks="cde") for a new model, `make_models.py
                        cracks` rebuilds the older props' copies from LEGACY_CRACKS); CrackFrames ("AB": frames with copies) / CrackStart ("C"; empty = none) pick them
                        each tic (UpdateCracks keeps whatever frame the state / variant shows as the intact one).
                        Breakable: crafting table (drops its kit, whole), mop bucket, wet floor sign,
                        crate, locker, desk, computer, trash can, military supply box, janitor cart,
                        janitor shelf, fridge, toilet, corpse, rain tank (no cracks on the sprite ones), and the
                        LOBBY lobby furniture: reception counter segments + drawers, desk monitors, office / lobby
                        chairs, coffee table, potted plant; LOBBY kitchen counter segments, cupboards, microwave, table and chairs; the restroom
                        sinks (SurvSink: scrap metal, broken glass, plastic); BASEMENT01's pay stations (spill their contents).
  actors/props/containers.zs SurvContainer + crate/locker/desk/computer/trash can/corpse/water tank (refills).
                        SurvCrate 20001 is searchable and craftable with SurvCrateKit 20157; player-placed crates
                        start empty and return their kit when broken.
                        SurvTrashCan (ednum 20022): swing-top bin, its Searched state animates the flap
                        opening (SVTC B-E) and rests open (F).
                        Containers hold their own contents (rolled from loot.txt on first search)
                        and can be used as storage. Containers placed by the player start empty rather than rolling loot.
                        `ExtraLoot` = a second table also rolled (guarantees).
                        Breakable (props/breakable.zs): breaking also spills the contents (rolled first if never searched).
                        Corpse (SurvCorpse): SurvDeadMarine's images, arg0 = its variant (Tick shows it, with its scale);
                        breaks into raw meat + its loot, leaves a pile of organs and blood (SVDG A-C, frame = arg0 % GIBS,
                        GIB_SCALE 0.38), misc/gibbed. SurvScientistCorpse 20146 (a SurvCorpse, "Dead Scientist", loot "scientist":
                        chemicals, scrap, glass, a bottle, a bandage): the scientists' images SVDS / pile SVDJ (Tick handles both sprite pairs).
                        SurvFemaleScientistCorpse 20148 (a SurvScientistCorpse): the woman's SVDF A-F (6 variants), the same pile and loot.
  actors/props/fortify.zs SurvBarricadeKit (inventory item) -> SurvBarricade actor, breakable back into its kit
  actors/props/placement.zs Shared placement mode (SurvPlaceableItem, SurvPlaceGhost), crafting behavior
                        (SurvCraftingTableBase) and the player's non-breakable hand crafting (SurvHandCraft)
  actors/props/craftable_props.zs placeable prop kits, ghosts and actors: SurvCraftingTableKit (ednum 20026) ->
                        SurvCraftingTable (ednum 20025), SurvCookingTableKit (ednum 20128) ->
                        SurvCookingTable (ednum 20129), SurvOfficeChairKit (ednum 20126; recipe 2 Metal Tubing +
                        2 Cloth, `table`) -> SurvOfficeChair (ednum 20062 / 20127; all versions drop Cloth, Plastic Scrap and Scrap Metal;
                        only player-placed chairs also return their kit, cracks B-D),
                        and SurvLobbyChairKit (ednum 20151; recipe 3 Metal Tubing + 2 Cloth, `table`) ->
                        SurvLobbyChair (ednum 20063; uses the lobby-chair model, icon and placement ghost).
                        SurvLockerKit (ednum 20152; recipe 2 Metal Scrap + 1 Metal Tubing + 1 Metal Cogs,
                        `table`) places the searchable SurvLocker using the locker model, icon and placement ghost.
                        SurvJanitorCartKit (ednum 20153; recipe 2 Metal Tubing + 2 Plastic Scrap, `table`) places
                        the searchable, breakable SurvJanitorCart using its model, icon and placement ghost.
                        SurvJanitorShelfKit (ednum 20154; recipe 4 Metal Tubing + 2 Fiber Scrap + 2 Metal Scrap,
                        `table`) places the searchable SurvJanitorShelf using its model, icon and placement ghost.
                        SurvFridgeKit (ednum 20155; recipe 4 Metal Scrap + 3 Metal Tubing + 4 Plastic Scrap +
                        1 Electronic Scrap, `table`) places an empty, searchable SurvFridge; breaking the
                        player-placed fridge returns its kit.
                        SurvKitchenChairKit (ednum 20156; recipe 2 Plastic Scrap + 2 Metal Tubing, `table`;
                        item tag "Plastic Chair", so give_item uses plastic_chair) places SurvKitchenChair.
                        SurvCrateKit (ednum 20157; recipe 4 Wood Scrap + 2 Wood Plank, `table`; item tag
                        "Storage Crate", so give_item uses storage_crate) places an empty SurvCrate; breaking a
                        player-placed one returns its kit.
                        SurvBreakTableKit (ednum 20158; recipe 2 Plastic Scrap + 2 Metal Tubing, `table`;
                        item tag "Break Room Table", so give_item uses break_room_table) places SurvBreakTable;
                        breaking a player-placed table returns its kit.
                        Upright office, lobby and plastic kitchen chairs can be sat on (SurvivorPlayer.SitOn);
                        tipped office and kitchen chairs cannot. This file also has kits and ghosts
                        for the trash can, toilet, sink, reception desk, potted plant, microwave, security desk
                        and parking kiosk. Craftable prop actors are breakable; the table actors use SurvBreakable
                        through SurvCraftingTableBase
  actors/props/lobby.zs LOBBY furniture, all 3D models (SurvProp base: solid, arg0 -> variant state):
                        SurvReceptionCounter 20060 (32-unit desk segment: 0 mid, 1 left end, 2 right end; a melee
                        hit goes to a monitor standing on it first), SurvDeskMonitor 20097 (monitor + keyboard +
                        mouse, its own breakable prop: not solid, NOGRAVITY, placed 8.5 behind its segment's centre
                        at UDMF height 31; GLDEFS screen glow), SurvReceptionDrawers 20061 (searchable, loot "reception"),
                        SurvOfficeChair 20062 (1 tipped), SurvLobbyChair 20063 (24 wide, rows join up;
                        1 = row end with both armrests; torn cushion picked from position), SurvCoffeeTable
                        20064, SurvPottedPlant 20065 (1 wilted, 2 knocked over / not solid),
                        SurvSign 20066 (flat plate, back at its position: 0 RECEPTION, 1 ELEVATORS, 2 RESTROOMS,
                        3 MEN, 4 WOMEN, 5 EMPLOYEES ONLY, 6 MECHANICAL). Out-of-service elevators: SurvElevatorDoor 20067 (at the back of an alcove;
                        0 shut, 1 notice taped on, 2 pried apart; arg1 = the working one: id of the line to its car,
                        blocking while shut. The player opens it by using it ("Open Elevator"): its doors slide apart
                        (Opening SVEL D-H, Open I: leaves gone, floor display lit), surv/elevding + surv/elevslide, the
                        line is cleared, the car sector's light set to CAR_LIGHT, its SurvCeilingLight switched on
                        (SwitchOnIn) and the door leaves the blockmap; stays open. A player standing in the shut car (just
                        arrived by elevator: the car is a player start) gets them opened after ARRIVAL_OPEN tics (Tick,
                        PlayerInCar). The other doors only give a message. arg0 3 = one leaf off its track, 4 = buckled and burnt (SVEL J / K; with 2, ATRIUM's upper storeys:
                        "Call Elevator (Broken)", a message)), SurvElevatorPanel
                        20068 (call buttons: every one in a map opens its working door, as using that door
                        does; already open = only a chime and a message; arg0 1 = smashed, SVEP B: does nothing), SurvElevatorButtons 20106 (floor buttons in the car, SVEB; use =
                        SurvElevatorMenu: B1, B2 (LEVEL_B2 100: always red and dead, brake or not), 1-10 in two columns, its own floor lit amber (CurrentFloor(): LOBBY 1, BASEMENT01 B1, OFFICE 2, ATRIUM 3); `braked` (= the emergency
                        brake is on: BrakeEngaged() = the map has a SurvGenerator and !SurvGenerator.BrakeReleased(), checked every
                        BRAKE_CHECK tics; a map without a brake unit is never braked): every button red, the current floor's too, and
                        refused ("EMERGENCY BRAKE ENGAGED"). The model on the wall shows the same (ShowLit: SVEB A all red, B / C / D / E released on floor 1 / B1 / 2 / 3, F / G / H on 1 / B1 / 2 with 3 working; props_exact.elevator_buttons). Released: B1, 1 and 2 Works() (white; `Answers`, not the current floor), and 3 once ShaftClear():
                        ATRIUM's arrival cutscene has played (SurvNPCMemo 'jane' .moved); 4-10 always dead (red);
                        one click presses: netevent surv_elevator (arg floor, 0 = B1) -> Press (a button that doesn't answer: no HUD message, only the screen's text under the buttons says why),
                        B1 = level.ChangeLevel BASEMENT01 (start 0, its car), 1 = LOBBY start LOBBY_CAR_START 2 (its car),
                        2 = OFFICE (start 0, its car), 3 = ATRIUM (start 0, its car). No elevator floor ends the game any more.
                        The doors' display shows the map's floor: 1 (SVEL D-I), 3 (SVEL L-Q), 2 (SVEF A-F), B1 (SVEF G-L; props_exact elevator_door, elevator_door_floors).
                        Restrooms: SurvToiletStall 20069 (64x64, drawing only; 0 shut, 1 open, 2 door torn off),
                        SurvToilet 20070 (searchable tank, loot "toilet"), SurvSink 20071 (1 cracked; breakable, cracks C-E / F-H),
                        SurvMirror 20072 (0 dusty, 1 cracked, 2 shattered). SurvDeadFixture = a prop whose use
                        only prints a message (elevator doors / buttons, dry sinks); its prompt shows on look.
                        SurvSwingDoor 20073 (restroom push door: thing mid-doorway, angle = push side, arg0 =
                        id of the doorway's blocking line, cleared while open; spawns SurvSwingDoorLeaf, model
                        SVSD pivoted on the hinge, and turns it +-90 away from whoever opens it: use, a player
                        walking into it, or a monster bumping it; swings shut after CLOSE_DELAY with nobody
                        within NEAR). Sounds (tools/generate/gen_sfx.py, references/sfx/): surv/creak (svcreak: latch, hinge squeak) as it opens,
                        surv/doorsqueak (svdrsqk) as it starts swinging back, surv/doorshut (svdrshut: soft thud + latch) the tic it
                        meets the frame (cutting the squeak); the steel door pitched lower (HingePitch). arg1 flags: 1 LOCKED (use says "Locked.", nobody can push it open),
                        2 STEEL (steel service-door leaf, SVSD B), 4 FENCE (a chain-link gate leaf, SVSD C, props_exact.gate_leaf:
                        "Open Gate"), 8 GLASS (a white framed glass leaf, SVSD D, props_exact.glass_leaf, plus a `pane` actor, SurvGlassPane,
                        turned with it; sounds surv/glassdoor / surv/glassdoorshut instead of the squeaks),
                        16 BLOCKED (never opens: "Open Door (Blocked)", use says it's boarded up from the other side).
                        32 POSTS (no blocking line, which would block at every height: a row of invisible SurvTruckBlockers holds the doorway on its
                        own storey; arg2-4 = the locked room behind it: depth, extent to its angle - 90 side and to the other: LockedIn, no wave
                        creature comes in there while it is locked, SurvWaves.TrySpot). Wall-mounted props (signs, buttons, mirrors) are NOGRAVITY and get their height from
                        the map thing's UDMF `height`.
  actors/props/kitchen.zs LOBBY staff break room, all 3D models: SurvBreakTable 20074 (48x48; craftable with
                        SurvBreakTableKit 20158, recipe 2 Plastic Scrap + 2 Metal Tubing, `table`; player-placed
                        tables return their kit when broken), SurvKitchenChair 20075
                        (plastic on steel; craftable with SurvKitchenChairKit 20156, recipe 2 Plastic Scrap + 2 Metal Tubing,
                        `table`; a player-placed chair returns its kit; arg0 1 = knocked over; collision = full 32 height),
                        SurvKitchenCounter 20076 (32-unit segment, back to the wall; 1 = sink, which drops extra scrap; a melee
                        hit goes to the microwave standing on it first), SurvKitchenCabinet
                        20077 (searchable segment, loot "kitchen", searched = drawer out), SurvMicrowave 20078
                        (machines.zs; sits on the counter via UDMF height 36), SurvFridge 20079
                        (searchable, loot "fridge", searched = door swung open; also craftable as SurvFridgeKit
                        20155, which places it empty)
  actors/props/utility.zs LOBBY mechanical / janitor room, all 3D models: SurvGenerator 20090 (props/machines.zs), SurvJanitorCart 20091 and
                        SurvJanitorShelf 20092 (searchable, loot "janitor"; shelf's back at its position),
                        SurvMopBucket 20093, SurvWetFloorSign 20094 (not solid), SurvVentCover 20104 (LOBBY duct
                        cover: breakable steel grille, 60 health, scrap 1-2; not solid: the opening's line (arg0 = its id,
                        build_lobby VENT_IDS) blocks until Die clears ML_BLOCKING. Its box is only the melee target: 24
                        inside the duct facing out, the model (meshes/vent_cover, pivot at its back) draws the
                        grille flush with the wall), SurvFallenVentCover 20105 (a pried-off cover lying on the floor,
                        SVVC E; drawing only)
  actors/props/machines.zs SurvMachine (SurvProp): use = SurvMachineMenu (its Slots on top, the player's grid below; one
                        item per slot, dragged in / out). Refuses(cls) says what it won't take (those blocks are red);
                        RequiredItems "Class, Class" = only those parts, one per slot (RequiredFor(slot)), in any order, each drawn ghosted in its own empty slot: pointing at a ghost (mouse or
                        keyboard) shows it and its recipe (such a machine's screen opens with its first slot selected, so it shows at once; others open on the player's grid); using the machine (or pointing at the ghost, netevent
                        surv_machine_learn) teaches all its parts' recipes (LearnRequired), announced when its screen closes (SurvMachineMenu.OnDestroy ->
                        netevent surv_machine_closed: "Learned recipe: X" as a pickup message, Inventory.PrintPickupMessage;
                        SurvivorPlayer.LearnAtScreen / learnedPending hold them meanwhile, AnnounceLearned prints them).
                        +SURVMACHINE.LOCKSIN = what goes in can't come out. OnInserted / OnRemoved hooks; breakable ones
                        spill their contents. SurvGenerator 20090 = the elevators' EMERGENCY BRAKE unit (story: the
                        facility's power is on; the generator model is reused, Tag "Elevator Emergency Brake"; LOBBY
                        mechanical room, 48x96, not solid, not breakable; two SurvTruckBlockers along its length proxy
                        use / prompt to it; ReachRadius = half its length): brake engaged, sparks + surv/hum until Metal
                        Cogs and Metal Tubing are both fitted (2 slots, RequiredItems, LOCKSIN), then runs (surv/genstart, surv/genrun loop) and the brake
                        is released: SurvGenerator.BrakeReleased() = any brake unit in the map running (the elevator's
                        floor buttons wait for it). SurvMicrowave 20078 (breakable): takes one food that isn't +METAL and cooks CooksInto
                        in COOK_TICS (Cooking state SVMW B: lit window + display, GLDEFS light, surv/mwhum; then
                        surv/mwding). Models: SVMW A off / B running, cracked C-E / F-H
  actors/props/garage.zs BASEMENT01's parking garage, models by make_props.py:
                        SurvParkedCar 20131 (SVCV, a SurvContainer, loot "car": arg0 the body, 0 two door coupe / 1 compact saloon /
                        2 long saloon; arg1 the paint, 0 white / 1 blue / 2 red / 3 gray / 4 black: frame A + arg0 * 5 + arg1, 15 frames
                        (props_scans car_frames: every body is modelled white (gen_props: the saloons, first drawn grey / black as
                        car_sport_ref / car_luxury_ref, drawn again in white over those pictures' outlines, option "edges"), scanned
                        once, and every paint, white too, is repaint(): paint_mask finds the white paint by colour (holes closed in the
                        atlas, the wheels found from where they touch the ground left out), the colour goes on with only a little even
                        shading (even_light), and the paint gets a flat normal map and one gloss, so the generated mesh's noise
                        shows neither as blotches nor glints; build_basement01 picks each car's paint at random); clean, made-up designs, no badges; not solid: three SurvTruckBlockers along its LENGTHS (160 / 168 / 176) proxy use / prompt to it;
                        gen_props car_coupe / _sport / _luxury: the image model draws real cars from words alone, so each follows a body
                        shape of our own (gen_props CAR_SHAPES, option "shape": a depth guide) and is asked for a made-up car; seeds
                        picked for no emblem; props_scans scan(clean=True): debadge wipes the nose's and tail's centre line (badges, plates,
                        lettering TRELLIS invents on the unseen rear) from beside it, smooth_paint evens the paint; build_basement01 puts
                        each nose CAR_*_NOSE in its bay),
                        SurvPayStation 20132 (SVPY, searchable, loot "pay_station"; breakable, cracks B-D), SurvHangingSign 20133 (SVHS, hangs itself MODEL_H under
                        the ceiling; arg0 0 ELEVATORS ^, 1 < PARKING, 2 PARKING >, 3 EXIT ^, 4 OFFICE, 5 LEVEL B1, 6 STAIRS v (a down arrow: props_draw LETTERS "v"), 7 STAIRS ^, 8 POWER, 9 LABS ^, 10 LEVEL 3; lettering on both faces,
                        the back's arrows swapped so they point the same way in the world; props_exact.hanging_sign), SurvRailing 20134 (SVRL,
                        64 units of yellow pipe railing, drawing only: the map's blocking line is the collision), SurvBollard 20135 (SVBL),
                        SurvTubeLight 20136 (SVTL, a SurvCeilingLight: fluorescent batten, A lit / B off / C, D shot up, like SurvLobbyLight),
                        SurvAmbience 20137 (looping sound where it stands: arg0 0 surv/garagehum, 1 surv/atriumair, 2 surv/labhum), SurvJammedShutter 20138 (invisible
                        SurvDeadFixture in front of the exit ramp's roller shutter wall: "won't budge"), SurvStairRail 20139 (SVHR, a steel
                        handrail along a stair wall for one flight (props_exact.stair_rail: 128 along, 96 down, its middle 36 over the steps'
                        nosing line at its position, back on the wall); arg0 0 = high end on its right seen from the front, 1 mirrored; 2 / 3 the same as a
                        free-standing railing with posts for a flight's open side, 4 a level 64 of it for a landing (props_exact stair_balustrade,
                        SVHR C-E; OFFICE's stairwell); drawing only; RenderRadius 96, or it vanishes
                        when its middle is out of view), SurvPowerGenerator 20140 (the brake unit's model SVGN, a SurvMachine, solid
                        through two SurvTruckBlockers that proxy use / prompt to it; not a SurvGenerator, which would engage the elevator
                        brake in its map; arg0 (its `mode`) 0 stopped, 1 running (surv/genrun loop, a small green panel light; use: "running"),
                        2 smoking (fullbright dim-grey SVSMA0 particles from its top: lit by a dark room they'd be black; wrecked: use only
                        says it can't be repaired), 3 sparking (SurvGenerator's sparks). Stopped and sparking ones are repaired like the brake
                        unit: the machine screen, two part slots, LOCKSIN (REPAIR_STOPPED Metal Cogs + Metal Tubing, REPAIR_SPARKING Wiring +
                        Metal Cogs, set from the mode in PostBeginPlay); both fitted = surv/genstart, then it runs (IsRunning)), SurvElectricalBox 20141
                        (SVEQ, props_exact.electrical_box: a clean grey switchgear cabinet (surfaces cabinet_grey / sign_yellow, no rust or grime), back 8 behind it, a
                        framed yellow plate in big black DANGER / HIGH / VOLTAGE (PLATE_X / _Y, on the left door), six pilot lamp bezels
                        on the right door (LAMPS = LAMP_X / _Y) with a SurvBoxLamp lens in each (SVEK, props_exact.box_lamp, its own actor: frame
                        A red / B green, glowing), one per SurvPowerGenerator within GEN_RANGE: top row the generators on its left seen
                        from the front, bottom row those on its right, each left to right; green while that one runs (checked every
                        LAMP_CHECK tics). Three conduits up the wall to ELECTRICAL_BOX_TOP 224: the power
                        room's height; solid; arg0 1 = frame B, also a galvanised conduit along the floor from each of the power room's six
                        generators into its sides: props_exact power_feeds, FEED_* = BASEMENT01's layout seen from the box (model +x = its
                        right seen from the front: west for this north-facing box); RenderRadius 288)
  actors/props/office.zs OFFICE's furniture and windows, models by make_props.py, all
                        breakable, all craftable: the kit is the prop's ednum + 1 (kits + ghosts in craftable_props.zs; recipes: see Placing
                        props). SurvOfficeDesk 20160 (SVWK, a 64x32 bench desk, arg0 1 = papers left on it; a SurvDeskMonitor stands on it at
                        UDMF height 26 and takes the hit first), SurvFilingCabinet 20162 (SVFI, searchable, loot "filing"), SurvTaskChair 20164
                        (SVTA, Tag "Desk Chair"), SurvCubiclePanel 20166 (SVCU, Tag "Cubicle Wall", 64 long; arg0 0 tall, 1 low, 2 knocked flat),
                        SurvPhotocopier 20168 (SVCZ, searchable, loot "photocopier"), SurvWaterCooler 20170 (SVWC, loot "water_cooler",
                        surv/cooler), SurvWhiteboard 20172 (SVWB), SurvBookshelf 20174 (SVBS, searchable, loot "bookshelf").
                        Long props: mixin SurvWideBody (SurvWideProp, SurvBookshelf): the prop's own box is as wide as it is deep (Radius), and
                        SurvPropBlockers (a SurvTruckBlocker that also passes damage on) fill HalfWidth either side; they are spawned in
                        PostBeginPlay. SurvivorPlayer.UpdatePlacement also tests a wide prop's two ends (SurvWideProp.HalfWidthOf).
                        SurvDoorPlanks 20179 (SVYP, drawing only): the planks boarding up the hall's blocked double doors, see OFFICE.
                        SurvOfficeWindow 20176: one bay of the slanted window wall (SVOW frame + SurvGlassPane SVOX glass; arg0 0 plain, 1 blind
                        down, 2 shot out); a building fitting, not craftable
  actors/props/lab.zs   ATRIUM's laboratories, 3D models (make_props.py), breakable, some searchable, all breakable ones craftable (kits below): SurvLabBench 20182 (SVAL, top at 34; what
                        stands on it is hit first and falls when it breaks), SurvMicroscope 20183 (SVAM), SurvCentrifuge 20184 (SVAF), SurvServerRack 20185
                        (SVAR, loot server_rack), SurvLabConsole 20186 (SVAC), SurvFumeHood 20187 (SVAH, loot fume_hood), SurvGasCylinders 20188 (SVAG),
                        SurvAnalyzer 20189 (SVAZ, loot analyzer), SurvChemCabinet 20190 (SVAB, loot chem_cabinet), SurvExamTable 20191 (SVAX), SurvRobotArm 20192
                        (SVAO), SurvScanner 20193 (SVAQ), SurvSpecimenTank 20194 (SVAJ, empty: no specimen in it any more, + glass SurvTankGlass SVAU; arg0 1 = burst; smashing it:
                        surv/tankburst, fluid, the drained base stays), SurvAtriumGlazing 20195 (SVGZ frames + SurvGlazePane SVGX; arg0 0 glass, 1 shot out, 2 beam,
                        3 top band, 4 / 5 rib right / left; sizes GLAZE_* in props_exact.py = build_atrium's RUN / RISE / BANDS). Frame H = the look without
                        power (mixin SurvPoweredLook). SurvWideContainer = a searchable prop longer than it is deep
  actors/props/sunlamp.zs SurvSunLamp 20219 (SVSU A on / B off, a SurvDeadFixture, never damaged: not shootable, INVULNERABLE, NODAMAGE, no BREAKABLE flag; make_props.py sun_lamp: gen_props
                        sun_lamp drawn from its prompt alone (the existing mesh came from an outline guide that's gone: a new concept won't match it), one flat smooth silver metal (SUN_SILVER, flat normal map, low roughness), only the light ring round the hood's rim and the base's eight round windows glow orange (placed by position: SUN_RING, SUN_WINDOWS; the scan lost their colour), its power cable into a floor socket part of the same model:
                        props_scans SUN_CABLE / SUN_PLUG): use switches it on / off (surv/sunlampswitch, hum surv/sunlamphum), arg0 1 =
                        starts off, arg1 = its reach (0 = DEFAULT_REACH 1200). Shining (on and SurvFacilityPower.MapPowered()): a warm
                        dynamic light, and its room = the sectors reached from its own through two-sided lines that don't block, only
                        lines within its reach (MarkRoom; SurvDayNight.sunRooms, remade on SunChanged): those keep their day colour at any
                        hour (ApplyLight: indoor = their own colour, sky sectors white; SurvCeilingLights there use IndoorNightAt = 0),
                        and no wave creature comes through a portal there (SurvSunLamp.Shields in SurvWaves.TrySpot / WallPortal: a
                        spot in its room, within its reach, within STOREY_UP 128 of its floor); every CLEAR_CHECK tics each living night creature
                        (SurvNightSpawn) there (Covers) is taken away through a portal as at dawn (SurvWaves.LeaveByPortal, tag removed):
                        one walking in, or all of them when it is switched on. ATRIUM has one on, behind Willard
  actors/props/security.zs Doors held by a key reader. SurvKeyReader 20177 (SVKR A no power / B red / C green, a SurvDeadFixture on the
                        wall; arg0 = the id of its SurvSwingDoor, which has arg1 LOCKED,
                        arg1 = which card, CardFor): use scans. No power = dead, no / wrong card = refused (surv/carddeny), the right card =
                        LOCKED comes off the door for good (surv/cardok), the card is kept. door.reader (SurvSwingDoor) gives the locked
                        door its message. Power: SurvFacilityPower (STAT_STATIC, kept through the hub): MapPowered(), see Day/night cycle; DoorsPowered() once the player has
                        repaired NEEDED (4: all that can be) of BASEMENT01's generators (SurvPowerGenerator.OnInserted -> GeneratorRepaired; the one that
                        runs from the start doesn't count). SurvKeyCard (abstract, a SurvResource) -> SurvSecurityCard 20178 (SVKU,
                        "Security Key Card"). Another card: a subclass + an entry in CardFor's CARDS.
                        ATRIUM's security floor (its storey 2, floor 5): SurvMonitorWall 20230 (SVQW, props_exact.py monitor_wall: six CCTV
                        screens on a rail, A on / B no power (mixin SurvPoweredLook), a wall fitting: not solid, not breakable, not craftable,
                        hung at its UDMF height, GLDEFS SURV_CCTV_WALL) and SurvSecurityConsole 20231 (SVQK, props_exact.py security_console:
                        an operators' desk, three feed screens on a riser, keyboards, a camera joystick, a phone; a SurvWideProp, HalfWidth
                        32, breakable, A on / H off, cracks B-D / E-G; kit SurvSecurityConsoleKit 20232, SVQI / ghost SVQH, recipe 3 Electronic
                        Scrap + 2 Plastic Scrap + 2 Metal Tubing + 1 Broken Glass `table`). The feeds are gen_textures SURFACES cctv_hall /
                        _corridor / _garage / _stairs / _lobby / _lab (option "scene": a view of a place, not a flat sheet)
  actors/props/salvage.zs SurvWallPipe (ednum 20023): 64-unit pipe segment model along a wall (Radius 31,
                        not solid). Use = break it down for 2-3 scrap metal (refused if no room);
                        brackets and stubs stay (SVPP C). Valve vs plain variant picked from position.
  weapons/              one file per weapon class, each deriving from a shared base (new weapon: a class from
                        SurvWeapon or SurvMeleeWeapon in weapons/<name>.zs + an #include in zscript.zs after base / melee;
                        MAPINFO ednum to place it, recipes.txt line to craft it; the how-to is at the top of base.zs):
                        base.zs = SurvWeapon (: Weapon) + SurvWear + mixin SurvWearStore; melee.zs = SurvMeleeWeapon (:
                        SurvWeapon: melee flags, swing keys, hit, Damage / Reach); wrench.zs, nailboard.zs (:
                        SurvMeleeWeapon); pistol.zs = SurvPistol (: SurvWeapon, was DoomWeapon) + SurvPistolChamber; shotgun.zs = SurvShotgun (20197, slot 3: an old side-by-side
                        double barrel (look: references/shotgun.jpg, a reference only), held in two floating hands (the left closed round the fore-end: palm behind the gun, fingertips in front) in black fingerless gloves, one barrel
                        a shot (10 pellets), two shots loaded (ammo 1 SurvShotgunChamber, MaxAmount 2, no
                        icon, like the pistol's; ammo 2 Shell, the reserve; HUD "n /2"); after the second shot (or R with a barrel spent) the reload,
                        loading what the Shells carried allow (A_ShellsIn); empty with no Shells = a dry click; the reload: the barrels snapped
                        down (SVOB A-D; no left hand on the gun in A-J, back at K), the spent shells fly out (overlays SHELL_LAYER, as many as were fired, moved in DoEffect), the gun tipped up
                        (E-G), the left hand (HAND_LAYER, SVOG A-C: shells at the chambers, half in, empty) puts two in (H) and snaps the barrels
                        up (I-L); timed to Jane's reload sound surv/janereload (from B: shells in at ~+14 tics, shut at +27), shot surv/janeshot.
                        Sprites SVOA A-B, SVOB A-L, SVOE A-D, SVOG A-C, SVOI (pickup) by tools/make/make_shotgun.py: the gun is a shape built
                        there (gun(): tubes), painted once by ComfyUI over its own depth map and projected back onto it, so every frame shows the same
                        gun; the hands are ComfyUI pictures (`--draw [gun side hold shells grip]` draws them again; a new hand take needs its
                        points and outlines read off again; the painted gun belongs to the pose PAINT); poses in READY / KICK / RELOAD; it prints MOUTH_* / LOWER_*; recipe 2 Metal Tubing + 1 Wood Plank + 2 Metal
                        Scrap + 1 Wiring `table`, taught by Jane).
                        SurvWeapon (every weapon's base; wear: +SURVWEAPON.BREAKABLE,
                        SurvWeapon.Durability (starts at its default, 100) and .WearAmount: every hit that lands
                        takes WearAmount off (Wear()): anything the swing damages (creatures, breakable props and
                        containers) and any container, breakable or not. SurvMeleeWeapon.A_ChopHit does A_CustomPunch's
                        work by hand to know: AimLineAttack, LineAttack (its victim out-param; LAF_ISMELEEATTACK)
                        and a LineTrace with TRF_ALLACTORS from the attack's height (height / 2 + AttackZOffset) for
                        containers that aren't shootable (they knock, surv/knock, like the breakable ones). At 0 it
                        breaks: surv/toolbreak, "Your X broke!", the weapon layer goes to its empty Broken state and
                        DoEffect removes it and PickNewWeapon brings up the next. SurvWear.Fraction / FractionOf /
                        BarColor: durability as 0..1 for the bars the grids (SurvGrid.wear, SurvGridMenu.WearBar), the
                        inventory's hotbar row and the HUD hotbar draw under a breakable tool's icon. Dropping keeps
                        it (same actor); mixin SurvWearStore (SurvContainer) keeps each stored
                        tool's durability (KeepWear before it goes in, GiveWear after it comes out, StoredWear for the
                        grid, PopWear when a broken container spills it; the newest of a class comes out first;
                        rolled loot is new). The wrench isn't breakable; the nail board is, WearAmount 5 = 20 hits.
                        Several of one weapon: SurvWeapon and SurvPistol have MaxAmount 999, StackSize 1 for every weapon
                        (one block each); another one picked up / crafted / taken adds to Amount (HandlePickup).
                        SurvWeapon.units = each one's durability, laid out like the blocks: the hotbar slots holding it
                        in slot order (SurvivorPlayer.SlotUnit), then the grid's (SurvGrid.ToolUnit); activeUnit = the
                        one in hand (ChooseToolFromSlot from UseHotbar / PickWeapon; surv_use arg). Hotbar changes keep
                        each with its block (ReorderToolUnits: HotbarSet's gridUnit = which grid block moved,
                        HotbarSwap). The drag netevents name the block's unit (surv_drop / surv_store
                        arg 2, surv_hotbar_set arg 2 = grid block) and it goes (MoveUnitToEnd: drops,
                        stores and TakeInventory take the last unit; CreateTossable hands it to the pickup). One
                        wearing out with more left (ToolUnitGone): on a slot, the grid's first takes its place, else
                        the slot empties and the weapon stays up; the HUD frames only the active one's slot gold),
                        SurvMeleeWeapon (the
                        chop swing below, shared; properties SurvMeleeWeapon.Damage (fixed damage per hit, no random
                        roll) and .Reach (map units), defaults = the wrench's 12 / 80; virtual
                        HitSound / WallSound; virtual SwingKeys / SwingKey / SwingSoundTic / HitTic = the swing's key
                        table, default the wrench's CHOP_* keys; a subclass gives
                        its sprite's Ready / Fire / Chop / ChopEnd states, frames A ready / B mid / C strike) and
                        SurvWrench (ednum 20021, slot 1): the starting weapon, held like the pistol (same gloved hand,
                        WeaponScale 0.8 / 0.96). A floating glove (forearm cut square
                        ARM_LEN past the cuff, like the pistol's reload hand) grips low on the handle. Three poses,
                        SVWN A ready / B mid-chop / C strike (160x224 canvases), cut by tools/import/import_wrench.py from
                        PixelLab art in references/wrench/ (git-ignored), and SVWP (pickup). Held in a black leather glove: tools/redraw/redraw_weapons.py
                        (ComfyUI image-to-image over the old frames, kept in references/sprites/weapons/plan/, with the glove made black first;
                        each sprite keeps its plan's outline, canvas and offsets, so PIVOT_* and the key tables fit; the nail board's SVNB A-C the same; the glove = glove_region: the olive pixels closed up and filled, not the forearm or the red handle, its colour the
                        picture's brightness tinted black, black_glove). The axe-style chop is
                        A_ChopTick: a key table (CHOP_TIC / _FRAME / _X / _Y / _ROT / _SCALE) moves, turns and scales
                        the weapon psprite about its glove (PIVOT_X / _Y): up and back out of view over the top,
                        back over big and close, down to the crosshair (hit at HIT_TIC), drop away, ready rises.
                        SurvNailBoard (ednum 20115, slot 1, a SurvMeleeWeapon): a plank with rusty nails through its
                        end, the same hand and holding pose as the wrench but its own swing: a side swipe right to
                        left (SWIPE_* keys: drawn back to the right, A turned -70, sweeps through B to C at the
                        crosshair, the hit at SWIPE_HIT_TIC, leans left at most +45 so the cut forearm never points
                        up, off the left edge, ready rises), Damage 24 / Reach 160 (double the wrench's), breakable (WearAmount 5), wooden sounds
                        surv/nailboardhit / surv/nailboardwall. Crafted: recipe 1 Metal Scrap + 1 Wood Plank (not `table`: made anywhere from C). Sprites
                        SVNB A-C / SVNP (pickup + icon), cut by tools/import/import_nailboard.py from PixelLab edit_image
                        redraws of the wrench's own sources (references/nailboard/ ready / down / strike / pickup,
                        git-ignored): same glove, pose and canvas, so the pivots (PIVOT_X / _Y) fit unchanged
                        SurvPistol (ednum 20095, slot 2; its own weapon, not a replacement of the engine's Pistol; found loaded): the seated marine's
                        semi-automatic, which he gives the player (more can be crafted), held at 80% (Weapon.WeaponScaleX/Y 0.8 / 0.96; the engine scales toward the screen bottom).
                        Look: references/pistol/new_pistol.jpg (a reference only): dark steel seen from right behind, bright hammer, green night sights, in two
                        floating hands in the shotgun's black fingerless gloves (forearms cut off at the cuff).
                        Fires from a MAG_SIZE 15-round magazine, ammo 1 = SurvPistolChamber (Ammo, no icon: never in the grids, takes no block). Reload
                        (+reload, R; A_WeaponReady(WRF_ALLOWRELOAD)): the left hand lets go and the right turns the pistol on its side (SVPR B-E, F), raised LIFT,
                        the magazine drops out of the grip (A_DropMag: overlay MAG_LAYER SVPM A, tumbling B, moved in DoEffect), the left hand (overlay HAND_LAYER 2,
                        in front of the pistol: SVPH A; its magazine SVPH C on HELD_LAYER -2, behind the pistol, moved with it) pushes a full one up the grip's axis
                        (SVPR G empty -> F, refilled from ammo 2 = Clip (Bullets)), then (SVPH B) pulls the slide back from above (SVPR H), lets it snap forward and
                        drops away, and the pistol turns back up (SVPR E-B); A_ReloadTick's timeline (DROP_WAIT, HAND_IN, PUSH, SETTLE, TO_SLIDE, PULL, HOLD_BACK,
                        RELEASE, HAND_OUT); sounds surv/magout, surv/magin, surv/rack. SVPH A / C and SVPM A are drawn at the magazine's seat, SVPH B on the slide:
                        overlay offset 0 = there. Every held sprite is on the shotgun's 352x240 canvas with its offsets; SEAT_*, UP_*, RACK_*, PULL_* are canvas
                        pixels, printed by tools/make/make_pistol.py.
                        AMMO_OPTIONAL: empty it stays in hand and the trigger dry-clicks (DryFire). The HUD shows
                        loaded "/15", the Bullets above it and "R: RELOAD" when empty with bullets left.
                        R during the shot's kick or the dry click cuts it short and reloads (A_CheckReload every tic; pressed before
                        the shot is off, it waits for it). The Flash layer only lights the room: A_MuzzleLight, a short dynamic light, not A_Light1.
                        Sprites (SVPS A ready / B firing, SVPR, SVPH, SVPM; SVPG pickup + icon) by tools/make/make_pistol.py (numpy + scipy, ~25 s; `--sheet
                        FILE`; `--draw [hands rear cup turn side mag rack pickup]` draws its ComfyUI pictures again, references/sprites/pistol/, git-ignored): it imports
                        make_shotgun.py for the canvas, placing, finishing (small) and glove wording, so both weapons' hands are the same. The
                        aimed pistol is layers (aimed()): "rear" (slide and hammer), the grip and right hand of "hands" (both painted over a rough shape built
                        there, pistol() + grips(): depth map + shaded render; the rest of "hands" isn't used) and "cup", the left hand palm up
                        under the grip's end (CUP_AT), drawn behind it all: the right hand hides its fingers. The right palm and thumb are moved PALM_IN
                        left on the gun, so the frame is flush with the hand; the reload's frames are pictures of the right hand with the pistol,
                        placed and turned; H's slide is cut loose (SLIDE) over a drawn barrel. All outlines and points in it are read off those pictures: a new take
                        needs them read off again.
  actors/enemies/zombies.zs Our zombies in place of ZombieMan, melee only (no Missile state), no drops: SurvZombie (abstract; Health 20, GibHealth 10,
                        Scale 0.38; Claw(low, high) = the hit, Lunge(speed)) and its three versions, one man in different rags, each with its
                        own gait, idle and attack: SurvZombieShambler (torn undershirt, slow lurch, one-arm overhand claw 6-12;
                        `replaces ZombieMan`), SurvZombieLimper (half a jacket, drags a stiff leg, two-arm lunge 5-11), SurvZombieStalker
                        (bare chest, low and quick, springs 4-8). waves.txt: tier 1, weight 20 each. Walking: A_Chase every 2-3 tics with a small Speed
                        matched to the step length. Out of a floor portal they climb (Rise state: ClimbStart, ClimbExposed = can be hit from here on,
                        ClimbUp, ClimbEnd; killed before ClimbUp they crumple: LowDeath). Sprites: see "Zombie sprites". Sounds are still Freedoom's grunt/* and imp/melee
  actors/enemies/climber.zs SurvClimber (: Actor, abstract): what our own monsters share: climbing out of a floor portal (Rise / LowDeath states:
                        ClimbStart, ClimbExposed, ClimbUp, ClimbEnd), Claw(low, high), Lunge(speed), the navmesh chase (mixin SurvPathChaser: PathChase,
                        see Pathfinding; SurvHound and SurvVulture have it too). SurvZombie and SurvSpider derive from it
  actors/enemies/spider.zs SurvSpider "Mutant Spider" (`replaces DoomImp`; waves.txt tier 1, weight 40): eight legs, a face of teeth; the imp's
                        strength (Health 60, bite 3-24, GibHealth 10), Radius 24, Speed 5 every 2 tics = its steps. Melee only (no Missile
                        state: it runs up and bites, like the zombies); the spit it had is gone (its sprites stay, unused). Sprites: see "Spider sprites". Sounds are still Freedoom's imp/*
  actors/enemies/vulture.zs SurvVulture "Vulture" (`replaces ChaingunGuy`; waves.txt tier 3, weight 20; ednum 20159;
                        `spawn_enemy vulture`; Health 110, GibHealth 25, Radius 22, Height 56, Speed 9): a gaunt crimson bird creature with
                        blue-violet wings and a gnarled staff. Flies: +FLOAT +NOGRAVITY, FloatSpeed 0
                        (the engine's float does nothing), Steer() every tic out of a dive holds it HOVER 56 over its target's feet (over the floor
                        with none) within the room, at most CLIMB a tic; DRAG damps its sideways speed (floaters get no air friction). bFloat:
                        waves bring it out of a ceiling portal in low rooms. FlyChase picks its own attacks (A_Chase(null, null): no engine melee
                        or missile): the dive, at a target in sight DIVE_MIN..DIVE_RANGE (48-288) after DIVE_COOLDOWN 105: wings up (M,
                        surv/vulturedive), the stoop (Stoop N, DiveTick every tic: DIVE_SPEED 15 at the target's head, turning at most DIVE_TURN
                        6 a tic), within DIVE_REACH the strike (Strike O: talons DIVE_LOW-HIGH 10-22, surv/vulturehit), flare and climb (PullUp
                        P); a stoop blocked (moved < DIVE_BLOCKED), on the floor or past DIVE_TICS pulls up. The cast, every CAST_COOLDOWN +
                        up to CAST_JITTER tics at a target in sight past CAST_MIN (I-L: staff raised, sparks Gather at its head, the thrust
                        Cast: a SurvVultureOrb from CAST_Z / CAST_SIDE, its tracer the target). Right over its target with no dive cooling
                        down: a swipe (Melee). While a dive cools down it backs off to RETREAT 224 (RETREAT_SPEED), where it casts. Dies:
                        falls (Falling / XDeath wait for the floor). SurvVultureOrb: Speed 5, homes (A_SeekerMissile every 2 tics, TURN 5,
                        SMF_PRECISE), DAMAGE 12 on what it hits; shootable (-NOBLOCKMAP +SHOOTABLE, Health 1): a bullet or a swing pops it
                        harmlessly (Die -> Pop); after LIFE 280 tics (8 s) it bursts by itself (TimeUp: A_Explode SPLASH 10 within
                        SPLASH_RADIUS 56); orbs pass through each other (CanCollideWith). Sprite SVVO (RenderStyle Add, +BRIGHT, Scale 0.5),
                        a purple attached light, spark particles, surv/vultureorb loop, surv/vultureorbpop. Sprites: see "Vulture sprites"
  actors/enemies/hound.zs SurvHound "Hound" (`replaces LostSoul`; waves.txt tier 2, weight 10; ednum 20149): a gaunt black beast, cracked skin
                        glowing like embers (Health 80, GibHealth 15, Radius 20, Height 40, Speed 8 every 2 tics). Three attacks: Melee = the
                        bite (BITE_LOW-HIGH 4-14); Missile at a target LEAP_MIN..LEAP_MAX (128-384) away, one time in LEAP_CHANCE 3 (WantsLeap,
                        from the floor only), the leap: crouch (U), Launch (V: up LEAP_UP, forward LeapSpeed = the distance over its time in
                        the air, at most LEAP_FAST), Flying (W, LeapTick every tic: bites once (LEAP_LOW-HIGH) whatever it reaches within
                        LEAP_REACH, lands once on the floor after LEAP_AIR_MIN tics, gives up after LEAP_AIR_MAX), Land (X); otherwise the
                        spit (Q-T): a SurvHoundFireball from its mouth (SPIT_Z): an invisible missile (Speed 15, DAMAGE 9, DamageType Fire)
                        drawn by additive fullbright flame particles and some smoke (static Flame()), an orange attached light, a burst
                        where it hits, an orange tint on a player hit. Sounds surv/hound* (gen_sfx.py). Sprites: see "Hound sprites".
                        Drafted by the local code model (localcode.py), fixed by hand
  actors/enemies/bear.zs SurvBear "Mutant Bear" (`replaces Spectre`; waves.txt tier 4, weight 15; ednum 20242; `spawn_enemy bear`;
                        Health 240, GibHealth 50, Radius 28, Height 60, Speed 10 every 2 tics): a huge dead bear, mostly bald, its head a bare
                        skull. Not hunting it ambles about (IdleStep / StrollStep: A_Look, A_Wander at WALK_SPEED); it runs at a player it
                        sees. HuntStep picks the slam and the lash, PathChase only the Melee state: the bite (BITE_*) or two claw swipes
                        (CLAW_* each). Slam (a target within SLAM_FROM 60 of touching, every SLAM_COOLDOWN 210 tics, headroom UPRIGHT):
                        rears up for ~20 tics, lunges and comes down (SlamDown): everybody in front within SLAM_REACH takes SLAM_DAMAGE 30
                        and is thrown back (SLAM_SHOVE, SLAM_LIFT), quake, dust. Lash (LASH_MIN..LASH_MAX 90-250 away in sight, every
                        LASH_COOLDOWN 175): jaws wide, TENTACLES 5 shoot out, swing across and back (LashTick every tic, LASH_* timeline),
                        each swing hits its target once (LASH_LOW-HIGH) and knocks it sideways; stepping back or behind something dodges it.
                        SurvBearTentacle = one length of a tentacle, drawing only: a 3D model (SVBI A length / B tip, props_exact.py
                        bear_tentacle, surface tentacle_flesh) put end to end along the curve by TentacleAt; its MODELDEF has USEACTORPITCH
                        (make_models.py ACTOR_PITCH: the classes that get it). Sounds surv/bear*. Sprites: see "Bear sprites"
  actors/enemies/bloater.zs SurvZombieBloater "Bloater" (a SurvZombie, `replaces ShotgunGuy`; waves.txt tier 2, weight 30): a huge fat zombie
                        (Health 60, GibHealth 20, Radius 24, Mass 400, Speed 2.2 every 3 tics: a waddle). No claw: Melee and Missile
                        both spew (MaxTargetRange 480): rears back (SVZD O, P, surv/vomit), then Spew() every 2 tics over Q, R: SPEW_PER_TIC
                        SurvAcidSpit gobs (SPREAD, LOB) all one way: AimSpew (at the retch, frame P) faces the target once and fixes spewAngle /
                        spewPitch (mouth to the target's middle); the spew doesn't follow, so stepping aside dodges it; a gush of drops at the mouth (SPEW_Z). SurvAcidSpit: an invisible
                        missile (RenderStyle None, Gravity 0.2: arcs) drawn only by particles (static Drop(): green, some fullbright,
                        falling and fading; DROPS a tic behind it, a splash where it lands, sometimes surv/acidsplat). A hit does
                        DAMAGE 2 (DamageType Acid): a player also gets SurvAcidBurn (an unseen Inventory: BURN_DAMAGE 1 every
                        BURN_EVERY 15 tics for BURN_TICS 105 after the last hit, surv/acidburn, green A_SetBlend, smoke wisps; credits the
                        bloater); a breakable prop / container takes it too (SurvBreakable.DamageMobj accepts a SurvAcidSpit inflictor).
                        One full spew is ~25 health on a player standing in it. A gob that hits no actor or wall and lands on a floor
                        (not a liquid one) leaves a SurvAcidPuddle there (Splash -> SurvAcidPuddle.Land): a flat glossy green model (SVAP A-D,
                        random frame and angle; props_exact.py acid_puddle: surface acid_green,
                        gen_textures SURFACES option "vivid", smoothed by props3d Build.CALM (blur, contrast)), spreading out from small; a gob
                        landing on one or within JOIN of its edge grows it instead (Scale.x only, to MAX_SCALE) and restarts its LASTS 20 s, the
                        last FADE tics fading. A player on the floor inside it takes HURT_DAMAGE 2 every HURT_EVERY 18 tics (SurvAcidStep: an
                        unseen cooldown item, so overlapping puddles don't add up), hiss and green tint; it credits the bloater.
                        Collecting: NOBLOCKMAP, so neither the look trace nor the engine's use finds it; SurvivorPlayer.UpdateLookPrompt
                        checks where the view meets the floor (SurvAcidPuddle.At) and sets lookPuddle + "Collect Acid" (no bottle:
                        "... (needs an empty bottle)"); a use press (Tick, BT_USE edge, not seated / placing) calls Collect: one empty
                        bottle (plastic first, then glass: BottleOf) becomes one Chemicals, the puddle shrinks by FILL 0.7, gone under MIN_LEFT. Sprites: see "Zombie sprites" (D)
  actors/enemies/charger.zs SurvZombieCharger "Charging Zombie" (a SurvZombie, `replaces Demon`; waves.txt tier 3, weight 25;
                        `spawn_enemy charger`; Health 110, GibHealth 24, Radius 29, Height 72, Mass 420, Speed 4 every 2 tics,
                        Scale 0.48): a muscular zombie. A target player in sight CHARGE_MIN..CHARGE_MAX (112-576) away, on the
                        floor, cooldown over (WantsCharge): wind-up, lowering its shoulder (SVZE O-Q, surv/chargerwindup), then
                        the charge (ChargeRun R-Y, ChargeStep every tic: CHARGE_SPEED 16 straight along chargeAngle for at most
                        CHARGE_TICS 40, looping surv/chargercharge on CHAN_7): SmashBreakables does BREAK_DAMAGE 55 to breakable
                        props / containers / tables / barricades in its path (SurvBreakable accepts it while IsCharging()); the
                        player hit takes IMPACT_DAMAGE 24 and is thrown back (PLAYER_SHOVE, PLAYER_LIFT). It ends on the hit, out
                        of time, off the floor or blocked by a wall (moved < BLOCKED_MOVE in a tic): StopCharge -> Recover; pain
                        and death end it too (CancelCharge, no state change), each starting CHARGE_COOLDOWN 140. Close up, not
                        charging: BodySlam (half damage, a smaller shove). Climbs out of floor portals (SVIE A-J). Sprites: see
                        "Zombie sprites" (E), rendered by tools/make/make_zombies.py from the mesh tools/make/make_charger.py makes
                        (`--concept`, ComfyUI's Python: comfy + PIL; from its prompt and the pose map, no picture as a source); sounds surv/charger* (gen_sfx.py seeds 5301-5307)
  actors/enemies/monsters.zs No source drops ammo of any kind: no loot table gives it and no monster drops it (nor weapons); it is only
                        crafted (recipes.txt Clip / Shell). SurvWolfensteinSS replaces
                        the engine's just to empty the drop list (ChaingunGuy is replaced by SurvVulture) (DropItem "None"). Reaches map things and
                        waves (ALLOW_REPLACE); SurvDead* bodies spawn the originals (NO_REPLACE) and never die
  actors/npc/npc.zs     People to talk to: SurvNPC (: Actor; solid, but players and NPCs pass through each other (CanCollideWith); not shootable, so nothing hurts or targets it; never hurts a player: SurvArmedNPC.Shoot's shots pass through players, SurvivorPlayer.DamageMobj refuses damage whose source / inflictor is a SurvNPC, a drum it blew up included; not searchable or
                        breakable). Use ("Talk to <Tag>") opens SurvTalkMenu (menus.zs; player.openNPC / ReachableNPC) with the
                        conversation named by SurvNPC.Dialogue from dialogue.txt (SurvData.dialogues: SurvDialogue /
                        SurvDialogueNode, checked at startup). Opens on node "start", from the second time (timesTalked,
                        saved) on "again" if it has one; with the power on (SurvFacilityPower.DoorsPowered) on "power" if it has one, then "power_again";
                        a node marked `when item <class>` (from the second conversation on, while the player carries one) or `when done <objective>` (always; only its own replies) goes first
                        (both lines = both needed); a node's `gives <objective>`, `takes <class>` (one handed over) and `completes <objective>` happen in NodeShown (HandOver)
                        (SurvNPC.ChooseFirstNode, picked in Used: openNode). A node's `item <class> [n]` lines are given the first time it is shown (once:
                        `reached`, saved; no room = given next time) and its `teaches <class>` recipes learned (netevent surv_npc_node:<node> -> NodeShown;
                        announced when the screen closes, AnnounceLearned). A reply picked is never offered again (by its words, any node, any later
                        conversation: SurvTalkMenu.askedNow while the screen is up, the game being paused, then SurvNPC.askedReplies, saved, via netevent
                        surv_npc_asked); replies that close the talk ('end', "End", or into a `dies` node) always stay. The node a later conversation opens
                        on also offers the unasked replies of every node shown before (SurvNPC.seenNodes, netevent surv_npc_seen), so once all are asked
                        the NPC only repeats that node's line ("again" / "power_again") with the way out (BuildReplies). Replies only move between nodes; a node marked `dies` is the NPC's last words: no replies,
                        the screen closes by itself (LAST_WORDS 4 s, or Enter / click) and it dies once the game goes on (netevent surv_npc_dies ->
                        dying -> dead, virtual Perish()): no prompt, no talk, no hint any more. Leaving earlier (Escape, walking off:
                        SurvTalkMenu.OnDestroy on any node but the `dies` one -> netevent surv_npc_left -> player.openNPC.LeftEarly) doesn't
                        save it: an NPC whose dialogue has a `dies` node (SurvDialogue.LastWords) says that node's text over its head (Say)
                        and dies SAY_TICS later (lastWordsLeft; no prompt or talk meanwhile).
                        Short lines without a conversation: Say("...") = yellow text in the world over its head (SAY_LIFT above its Height), SAY_TICS
                        then fading over SAY_FADE: one SurvSpeechGlyph actor per letter, all at the same point, each shifted sideways with
                        SpriteOffset (so it always faces the camera) and drawing picnum = graphics/npctext/<hex>.png. Real sprites: monsters,
                        props and walls in front hide it. Used clears it at once (the talk screen pauses the game).
                        SurvNPC.Hint = a line it says by itself when a player comes within .HintRange (320, distance only), again HINT_DELAY
                        (175 tics = 5 s) after each time it has faded while they stay there, until first talked to
                        Shared up the tree: SurvNPC has NearestPlayer / SeesPlayer / PlayerNear and TurnTo; SurvWalkingNPC (: SurvNPC,
                        npc.zs) = one that walks about: Walks() true, home / homeAngle (where the map put it), its SurvNavPath (path,
                        made on its first tic) and StepHome(speed, turn) (back along the mesh, the last bit straight); SurvNPCFlash
                        (npc.zs) = the additive muzzle flash base (SurvMarineFlash, SurvJaneFlash, SurvPistolFlash).
                        SurvArmedNPC (: SurvWalkingNPC, npc.zs) = one that poses at its home by day and fights at night (SurvJane,
                        SurvMarine): all the behaviour described under jane.zs, tuned by properties (WalkSpeed, RunSpeed, ShootRange,
                        Magazine, ShotTics, ReloadTics, Pellets, Spread, Muzzle, ShotSound, Flash; PoseAlone = drops the pose to face a
                        player; NearbyOnly = leaves creatures alone that it neither sees nor can walk to, SurvNavPath.Reaches), with the
                        states Spawn, Walk, Run, Pose, PoseDown, Aim, Fire, Reload. SeesFoe: not through a shut solid door
                        (SurvSwingDoor.ShutBetween: the engine's sight and shots ignore our doors).
  actors/npc/seated_marine.zs SurvSeatedMarine, SurvMarineFlash:
                        SurvSeatedMarine (20118, hint "Hey, over here", dialogue "marine"): the survivor against LOBBY's front desk. Until first talked to he
                        raises his pistol (SVMY A-D, Raise / Lower) at a player within RAISE_RANGE in sight; fires only in the cutscene (marinescene.zs),
                        then lowers it (LowerGun). When his conversation closes, however it ended (SurvNPC.TalkOver, virtual, netevent surv_npc_talked), he
                        gives the player his loaded SurvPistol and SPARE_ROUNDS 15 Clip (GiveGun: two clips, 30 rounds in all at any skill; no room = on the floor by his hand); from then on
                        gunGiven (saved): no pistol, no raising (HandOver SVMY I, J, then Bare K).
                        Once both his questions are asked: he's done for, take his pistol (node farewell), find his squadmates, try the elevators (elevators),
                        and he dies explaining that the monsters only come at night (dying; Dying / DyingBare: SVMY L, surv/marinedeath); his body
                        stays, solid, not searchable.
  actors/npc/jane.zs    SurvJane (a SurvArmedNPC) and SurvJaneFlash:
                        SurvJane (20180, "Jane", dialogue "jane", no hint): a scientist still alive (no power yet: asks who you are, wants to go upstairs, has the
                        stairwell's key card; "Where did you get the weapon?" teaches the SurvShotgun recipe; power on: node "power" gives the
                        SurvSecurityCard), a sawed-off
                        double barrel in her left hand. OFFICE places her at (0, 639) looking at the whiteboard at (0, 560): home = where the map
                        put her and her angle. Modes (mode): MODE_HOME = right hand on her hip (SVJN O-P up, Q-T held) facing homeAngle, or a
                        player in sight within NEAR 176 (until NEAR_LOSE 240). MODE_FIGHT: at night (SurvClock.IsNight) with a creature about
                        (FindFoe every FOE_CHECK tics: Fightable = a living, shootable, non-dormant monster, so not one still in its portal; the
                        nearest in sight, else the nearest): in sight within SHOOT_RANGE 448 she aims (U, turning AIM_TURN) and, facing it within
                        AIM_SLOP, fires (Fire: V the shot, W, U; Shoot() = PELLETS 10 LineAttacks of 5-10 spread SPREAD / SPREAD_UP from the muzzle,
                        SurvArmedNPC.Muzzle = make_jane.py's print, a SurvJaneFlash there, surv/janeshot), BARREL_GAP between the barrels, after both
                        (or with the creature out of sight) Reload (X, Y, X; surv/janereload); a player in her line of fire (ClearShot) = she
                        sidesteps instead. Further or out of sight: she runs to it along the navmesh (SurvNavPath, Run = her own run cycle SVJR at 3 tics,
                        RUN_SPEED). busy = a shot / reload playing out. +NEVERTARGET: hits don't turn creatures on her (she isn't shootable
                        anyway, as an NPC). MODE_RETURN: the night over (dawn takes them) or every creature dead: reloads if a barrel is spent,
                        walks home along the navmesh (WALK_SPEED, Walk G-N), the last bit straight (the mesh stops her radius short of things),
                        then MODE_HOME. SurvJaneFlash: SVJF A-B (additive, bright) with a bright orange attached light for 4 tics.
  actors/npc/marine.zs  SurvMarine (20181, a SurvArmedNPC, "Steve", dialogue "power_marine": the running generators power only the garage and lobby, the shafts are blocked from floor 3 up and he could clear them once the generators run (nothing does that yet); no hint, gives nothing) and
                        SurvPistolFlash (SVJF, smaller): a marine still alive in BASEMENT01's power room, at (1040, -1672) looking at the
                        electrical cabinet's red lamps, rubbing his chin with his left hand (SVNM O-P up, Q-T rubbing), the pistol in his
                        right; PoseAlone, NearbyOnly. At night: single shots (10 rounds, 10-16 each, SHOOT 640, surv/pistol), reload
                        surv/magout, magin, rack. The room's shut doors keep him in.
  actors/npc/willard.zs SurvWillard (20218, a SurvWalkingNPC, "Willard", dialogue "willard": gives the objective
                        `vault_doors`; node have_card while the player carries Jane's card, node opened (the portal, being prepared, the specimens he needs) once the doors are open, when he also stands in front
                        of the middle one: vaultscene.zs; no hint): a senior
                        scientist still alive in ATRIUM, unarmed and unhurt, in a clean white lab coat, on the floor in front of the specimen
                        tanks on the hall's dais (build_atrium_things ground(): DAIS's north edge + 42, facing them). Idle SVWI A-F, now and
                        then (WAIT_MIN..WAIT_MAX tics) he paces PACE (72) to one side along the tanks and back on the navmesh (walk G-N,
                        WALK_SPEED); a player within NEAR in sight has his attention (stops, faces them until NEAR_LOSE). Doesn't fight.
                        Sprites: tools/make/make_willard.py (as make_marine.py: `--concept SEED`, `--mesh`, `--sheet DIR`; its Unarmed figure
                        has no gun; recolour cleans the coat's grime specks; POINTS twice the others', or the coat's dark inner wall showed
                        through), references/npc/willard/ (git-ignored, concept seed 1)
  actors/props/vault.zs SurvVaultDoor (20220, a SurvDeadFixture, "Vault Door"): ATRIUM's round steel vault doors on the ground floor's three
                        east rooms (a flat panel display in its middle).
                        The thing stands on the front wall's hall face in the middle of the map's square opening (build_atrium VAULT_W 96 x
                        VAULT_H 108: a person's door), facing the hall; its model SVVF is the frame (props_exact.py vault_frame: a plate with a round hole
                        either side of the wall, a bolted collar, clamps, the hinge's mounts and pin; drawn at a design size, then shrunk across by VAULT_K 0.58 round VAULT_MID 60 over the floor,
                        depths kept: vault_sized), the leaf a SurvVaultLeaf (SVVD, origin
                        = the hinge pin VAULT_HINGE behind the wall; A shut, display SEALED, blue lamps / B no power, dark / C open, OPEN in
                        green / D locked, ACCESS DENIED, red). They start locked (`unlocked` false): with the power on D, "Vault Door (Locked)", use = "Access
                        denied", and no creature comes out in the rooms behind (LockedIn: the thing's args 1-3 = the room's depth and extent either way,
                        SurvWaves). The objective `vault_doors` done unlocks them all (Unlock: each opens by itself; also polled, so complete_objective does it).
                        From then on: use: the bolts go back (UNLOCK_TICS, surv/vaultopen), it swings 90 into the room (SWING_SPEED) and stays
                        open; use again closes it (surv/vaultshut as it meets the frame) unless someone stands in its way (InTheWay). No power
                        (MapPowered): it stays as it is. Collision: SurvTruckBlockers (radius 12, proxy = the door, so use and prompt work on
                        them) across the opening and the collar while shut, along the open leaf while open. build_atrium_things vaults() /
                        unswept(): nothing stands where the leaf swings (VAULT_SWEEP from the pin)
                        SurvVaultTerminal (20233, "Security Terminal", SVVT, props_exact.py vault_terminal: A red LOCKED / B no power / C green OPEN, GLDEFS
                        lights): in the middle of ATRIUM's control room (storey 2, floor 5). Use with the power on = green (`granted`) and SurvVaultScene.
  actors/props/exit.zs  SurvExitSwitch: starts broken, repaired with a crafted SurvSwitchPart, then exits the level
  actors/props/door.zs  SurvBlastDoor (ednum 20009, model SVDO): an actor door that slides up when used.
                        SurvTravelDoor (ednum 20196, a SurvDeadFixture): a shut steel door at the back of a recess (drawn by a
                        SurvSwingDoorLeaf, SVSD B); "Open Door" loads another map: arg1 its LevelNum, arg2 the player start there
                        (level.ChangeLevel, the hub keeps both). OFFICE's stairwell <-> ATRIUM's west wall.
                        Skips Super.Tick (physics would clamp it under a 3D-floor roof).
  world/aftermath.zs    SurvAftermath (procedural wall decals on map entry) + SurvDead* frozen demon corpses
                        (unused: no map places them, see Aftermath);
                        SurvDeadMarine (20109): Doom-corpse style, one image always facing the camera (SVDM A-I, frame 0), in the seated marine's look.
                        arg0 = variant 0-8 = position * 3 + skin tone (positions head toward the camera / feet toward it /
                        side; tones fair / olive / dark). Show(actor, v) sets the frame and its own scale (ScaleOf: SCALES,
                        printed by import_dead_marine.py, so every body is the same size in the world). Drawing only.
                        SurvGibbedMarine (20110): a marine hacked apart, the organ pile a broken corpse leaves
                        (SVDG A-C, arg0 % SurvCorpse.GIBS, GIB_SCALE); replaces Freedoom's gibbed marines (10 / 12).
                        SurvBloodFlesh (20111, a SurvGibbedMarine): scraps of meat and gut in blood (SVBF A-C);
                        replaces Freedoom's pool of blood and flesh (24). SurvBloodPool (20112, SVBP A-C) replaces
                        the pools of blood (79 / 80), SurvBrains (20113, SVBN A-B, arg0 % 2) the pool of brains (81).
                        SurvDeadScientist (20144, a SurvDeadMarine: SVDS A-I, the same nine variants = position * 3 + tone) and
                        SurvGibbedScientist (20145, a SurvGibbedMarine: SVDJ A-C): the facility's dead staff, see Aftermath.
                        SurvDeadFemaleScientist (20147: SVDF A-F, FEMALE_VARIANTS 6 = position (head first / side) * 3 + tone;
                        SurvDeadMarine.Show(a, v, count) takes the variant count)
  world/lights.zs       SurvCeilingLight (ednum 20107): invisible, hangs under the ceiling (DROP 6, at most MAX_HANG 120
                        above the floor) with one dynamic point light (radius from its height, max 255). arg0 kind 0
                        fluorescent / 1 red emergency / 2 elevator car; arg1 mode 0 steady / 1 flickering (shot up) /
                        2 off until switched on; arg3 = strength in percent (0 = 100; given: also fades out FAR_START..FAR_END from the player;
                        negative = no light, only the lit fixture model) (SwitchOn(); static SwitchOnIn(sector): the elevator car's lamp when
                        its doors open). Point lights shine through walls
                        (onto floors and walls facing them): keep lamps a radius clear of rooms they mustn't light.
                        Hooks for visible fixtures: Place() (where it hangs), LightDrop() (light below the actor),
                        LightChanged(on), virtual LightColor(). SurvLobbyLight (ednum 20108, a SurvCeilingLight):
                        the LOBBY lobby fixture, a square LED flush mount (two nested glowing acrylic rings, 56 units)
                        hung MODEL_H under the ceiling, warm light where a
                        SurvCeilingLight would hang. Mesh SVLL (make_models.py lobby_light, the first model built
                        directly as OBJ geometry; colours sampled from PixelLab renders in references/lobby_light/pixellab/): A lit,
                        B off, C / D shot up (arg1 MODE_FLICKER: bullet holes, dead LEDs on one side, inner ring askew off two rods) lit / off;
                        the flicker swaps the frames. Not breakable
  world/facility.zs     SurvFacility (20116): CANYON's facility, one huge model in five parts, two with night copies (see Maps);
                        SurvSkyRoof (20117): its sloped part alone, scaled way up in CANYON's 3D skybox room, carrying the
                        sky portal (see Maps, Sky portal). Parts swap to night copies through mixin SurvLitPart
  world/skyportal.zs    SurvSkyPortal (spawned by SurvSkyRoof): the swirling red sky portal and the storm's lightning.
                        SurvSkyPortalLayer (turning flat sprites), SurvLightningBolt, SurvLightningGlow
  world/effects.zs      SurvSmokeEmitter (ednum 20050): textured particle smoke (sprite SVSMA0), no map places one now.
                        SurvFire (20051, arg0 size 0-2): additive flame particles (SVFLA0), embers, dark smoke,
                        a flickering light (LF_DONTLIGHTACTORS: a model takes the light as a whole, so a fire on a truck
                        would light the entire truck), crackling loop, no roar (surv/fire = svfire, 11 s: gen_sfx.py take references/sfx/fire_3, --loop 1.5 --highpass 400 --squash 9; volume 1.0) unless `quiet`
  world/vehicles.zs     SurvMilitaryTruck (20080): 224-long cargo truck model (SVTK; arg0 0 burnt, 1 canvas
                        burnt away, 2 on its side; arg1 1 = not burning). Not solid: spawns 3 SurvTruckBlockers
                        (solid, shootable, invulnerable, invisible) along its length, and its own SurvFires
                        at model-space points (ModelPoint). Upright trucks: tailgate down, rear canvas rolled
                        up, a SurvMilitarySupplyBox (20081, model SVMB, loot military_water + ExtraLoot
                        military_rations = always water and food) on the bed; the rear blocker's `proxy`
                        forwards use and the look prompt to it. SurvTunnelHeadwall (20082, model SVTH): the
                        concrete face over CANYON's road tunnel mouth (not solid, NOGRAVITY, UDMF height).
                        SurvFence (20083, model SVFN; arg0 = frame: per length in FENCE_LENGTHS 64/60/63
                        intact / damaged / RESTRICTED sign, 9 = end post; post on the actor, fence runs to
                        its right seen from the front) and SurvFenceGate (20084, SVFG: the rammed road gate).
                        Drawing only (NOBLOCKMAP); the map lines under them block
  world/nature.zs       CANYON canyon-floor scatter, 3D models, arg0 = model (frame), angle varies it:
                        SurvBoulder 20085 (SVBO, 6 variants, solid; radius/height per variant in RADII/HEIGHTS;
                        4 / 5 = tall outcrop / slab, too tall to jump onto: barriers),
                        SurvRocks 20086 (SVRK stone patches), SurvScrubGrass 20087 (SVGR), SurvBush 20088
                        (SVBU; 2 = dead). Ground cover is drawing only (NOBLOCKMAP)
  rift.zs               The rift (see "The rift"): SurvRift (static: InRift() = the map's name starts RIFT, FrozenSeconds, Pool() =
                        the maps with LevelNum POOL_FIRST 110..), SurvRiftState (STAT_STATIC: lastMap, runs; PickMap = any of the
                        pool but the last), SurvRiftGate (20228, a SurvDeadFixture drawing a SurvPortal standing at SCALE 0.55, open
                        for good: walk into it (ENTER_RADIUS) or use it: players held, orange blend, ENTER_TICS, then the map changes;
                        arg0 0 into a rift map's start RIFT_START 1, arg0 HOME 1 back to ATRIUM's start HOME_START 2),
                        SurvRiftSpot (20227, invisible marker, arg0 SPECIMEN 0 / EXIT 1), SurvSpecimen (20229, a SurvResource, SVSJ:
                        make_props.py specimen_jar, gen_props concept; GLDEFS SURV_SPECIMEN glow), SurvRiftMap (plain thinker, saved
                        with the map: the blueprint + what the last run spawned), SurvRiftDirector (event handler, see "The rift")
  objectives.zs         SurvObjectives (STAT_STATIC thinker: given / done, saved, kept through the hub) and SurvObjective (an
                        objectives.txt entry, SurvData.objectives): see "Objectives"
  events.zs             SurvEvents: netevents (drink/craft/use/take/takeall/store, machine put/take/learn, table craft, split/merge, drop, elevator, attach / detach)
  daynight.zs           SurvClock (game time, SunLight) + SurvDayNight handler (advances clock, outdoor sun light, lightning `flash`,
                        indoor night emergency red, SeamGlow: the near-black sector glows shaders/surv/surface.fp needs)
                        + SurvLightBase (indoor sectors' own colours)
  waves.zs              SurvWaves: night demon waves (come through portals at random spots, leave through them at dawn)
  nav.zs                Navigation meshes, see "Pathfinding": SurvNav (event handler: a map with models/nav/<MAP>.json gets the
                        library's ZNavThinker on load; Mesh()), SurvNavPath (an actor's route along it, shared by NPCs and
                        monsters: Create(mo), Step(mo, goal, speed, turn[, walkTurn]) once a step -> STEP_MOVING / _ARRIVED /
                        _BLOCKED), mixin SurvPathChaser (our monsters' PathChase in place of A_Chase)
  lib/znav/, lib/zjson/ zdoom-pathfinding (disasteroftheuniverse, MIT: lib/znav/LICENSE.txt) and the ZJSON it reads its meshes with,
                        vendored from github.com/disasteroftheuniverse/zdoom-pathfinding (commit 951884b), minus its example
                        (DOOMNAV.zs, which replaced ZombieMan). Changed only where marked "DoomSurvive": ZNavMath's two-value returns
                        (UZDoom 4.14 refuses one), ZNavMesh.FindPath's start / end polygons (the ones holding the points). Its
                        ZNavHandler isn't registered (SurvNav makes the thinker), its debug drawing (ZNavDebug) is unused (sprites/znav/)
  intro.zs              SurvIntro (event handler): the opening cutscene on a fresh standalone game (SurvEvents.WorldLoaded:
                        CANYON's first load, not a save / hub return; dev runs with +surv_forceintro 1). Black (HOLD_BLACK),
                        fades in (FADE_TICS, RenderOverlay Screen.Dim) with the view lying sideways on the ground at the
                        start (LYING_EYE, roll 90), then gets up to the standing eye height, turns all the way round to the
                        burning truck behind the start, a little up at it (TruckTurn: the nearest SurvMilitaryTruck within
                        TRUCK_RANGE; none or one ahead = 180), turns back, looks up and back ahead (KEY_TIC / _EYE / _ROLL /
                        _TURN (0 start angle .. 1 facing the truck) / _PITCH, smoothstep key to key; the pawn's angle / pitch /
                        roll with SPF_INTERPOLATE, the eye height through SurvivorPlayer.introCam / introEye, which its
                        CalcHeight override applies). Meanwhile players are CF_TOTALLYFROZEN, InputProcess eats every key
                        but Escape / menu, console, pause and screenshot, SurvStatusBar.Draw draws nothing (no HUD, no
                        crosshair) and ProcessNotify holds the messages (introHeld), shown once it ends. Finish()
                        restores the view and only then spawns the first-steps hint (ShowHint). SurvIntro.Playing()
                        (clearscope) = it is running
  marinescene.zs        SurvMarineScene (event handler): the seated marine's cutscene. The first load of LOBBY, coming from CANYON
                        (SurvivorPlayer.cameFrom, set in PreTravelled) at night. It starts as the level loads: players are held (`holding`: CF_TOTALLYFROZEN, bNoDamage, no HUD or keys, their own view) while the world runs and the first wave comes (no wave within HOLD_MAX = let go, no scene); at least WAVE_DELAY tics after that wave (SpawnWave -> WaveCame), once every portal has closed (PortalsOpen: zombies climb out slowly), the
                        world freezes (level.setFrozen), a SurvSceneCamera flies from each player's eyes to him (MoveCameras; rises ARC halfway),
                        he raises the gun and fires SHOTS (5) times (SurvSeatedMarine.RaiseGun / Shoot: surv/pistol + SurvMarineFlash, sprite
                        SVMQ, with a yellow light), each shot kills one creature of the wave, the last the rest (off camera; bNoTimeFreeze so they
                        fall while frozen), at LOWER_AT he lowers the gun (LowerGun), the camera flies back, the screen fades to black and Morning() runs: the clock skips to MORNING_HOUR
                        (8 AM), the night's creatures / bodies and missiles are removed, the player is put STAND_DIST in front of the marine facing
                        him, the world unfreezes (lamps change to day); it fades in and the conversation with him opens (marine.Used). ~10 s (the tic consts).
                        Meanwhile SurvIntro.Playing() is true too (no HUD, keys eaten, messages held), grid screens close, hunger / thirst stand still, and from
                        the scene proper on (SurvMarineScene.Stopped(), not while holding) the clock and the waves too (the skipped night costs none). Never by day or on a later visit. Started on LOBBY directly (dev): only
                        with +surv_forcemarine 1
  atriumscene.zs        SurvAtriumScene (event handler): ATRIUM's arrival cutscene, the first load of ATRIUM coming from OFFICE (cameFrom; dev:
                        +surv_forceatrium 1, which also turns the power on). Players held (frozen, bNoDamage, bInvisible: the camera would be inside their own
                        body) PLAYER_AT in front of the SurvTravelDoor on the south side of the hallway it opens on (y 128-240, the west rooms' fronts
                        north of it), the view a SurvSceneCamera at their eyes: Jane is spawned behind them (creak), walks down the hallway's north
                        side (not solid meanwhile) and looks about; fade; she stands
                        BESIDE Willard (cut, a shot from SHOT_DIR); the camera pans to the working SurvElevatorDoor, it opens (SlideOpen) on
                        the marine (spawned in the car), who steps out; fade; the three in a circle (CIRCLE_R west of Willard) turn to whoever
                        speaks (Talk); fade, control back. NPCs it moves have SurvNPC.scripted (their own Tick waits). After it Jane and the
                        marine live in ATRIUM (home = the circle) and those in OFFICE / BASEMENT01 are removed on load: SurvNPCMemo (STAT_STATIC,
                        per dialogue id: conversation state saved on WorldUnloaded, restored on the spawned ones; Jane's `moved` = played).
                        SurvMarineScene.Playing() / Stopped() include it (HUD, keys, clock, waves, hunger stand still)
                        Pausing rule, every cutscene and talk: SurvMarineScene.Stopped() = waves stop (the marine scene proper, the ATRIUM
                        scene, the vault scene, a group talk); TimeStopped() = the clock (daynight.zs) and hunger / thirst (SurvivorPlayer.Tick) stop (Stopped,
                        the marine scene's hold, the opening cutscene: SurvIntro.IntroPlaying); monsters / portals / missiles: level.setFrozen
                        (the marine scene proper; the ATRIUM scene and group talk: Freeze, bNoTimeFreeze on the people and the
                        elevator door it moves). A plain conversation (SurvTalkMenu) pauses the game. Only exception: the marine scene's hold
                        lets its first wave come and climb out (what the scene is about); CANYON's opening has no monsters or waves
                        Once it is over (Finish; an older save: on load) Jane and Steve (the marine, SurvMarine) get ATRIUM conversations of their own: TalkAnew() switches their
                        dialogue to `jane_atrium` / `marine_atrium` (as never talked to; the replies already asked stay asked)
  grouptalk.zs          SurvGroupTalk (event handler): a conversation several NPCs have with the player. No map uses it now; kept for later ones.
                        SurvGroupTalk.Start(id, npc, p) with a dialogue.txt entry of its own (a commented example is at its top): finds the NPCs its
                        `by <Tag>` lines name (one missing = false, nothing happens), holds the player, flies the camera out to frame them all, opens
                        SurvTalkMenu on it (SurvivorPlayer.openDialogue; the NPCs' own talk state is left alone). `by` = the speaker's name on the
                        panel, `next <node>` = "Continue" (never remembered as asked). The screen doesn't pause: the speaker turns to the one it answers, the
                        others to it (surv_npc_seen -> NodeShown); Holds() (not Playing(), which closes grid screens) keeps the clock, waves, hunger
                        and the weapon still. Closed (surv_group_closed) the camera flies back; heard to its last node (no `next`) it is done for good
                        (Heard(id): SurvNPCMemo's .moved), left early it can be started again
  vaultscene.zs         SurvVaultScene (event handler): the vault doors open, started by SurvVaultTerminal. The camera (SurvSceneCamera) leaves the player's
                        eyes LEAVE_AT tics after the screen turned green and flies along PATH (fixed points for ATRIUM: over the hall, round the column in
                        front of the door) to DOOR_CAM in front of the middle vault door: ACCESS DENIED (surv/carddeny), then OpenAll (surv/cardok; completes
                        `vault_doors`, every door opens). The camera stays there: once it is open Willard walks in from the side (WALK_SIDE, put there
                        out of view), stops in front of the door (STAND_SIDE / STAND_AHEAD) and looks in at the rift; that is his home from then on
                        (SurvWillard.MoveHome). Fade, back to the player. Move the doors, columns or stairs: check PATH in the game.
  actors/enemies/portal.zs SurvPortal (ednum 20114): the rift creatures come through (replaced TeleportFog), a turning red swirl like CANYON's sky portal.
                        arg0 surface: 0 standing (upright billboard, SVPV), 1 wall (SVPV as a wall sprite, faces its
                        angle), 2 floor / 3 ceiling (SVPF, a round disc lying flat there: bFlatSprite, FLAT_WIDTH 72 across, FLAT_LIFT off it, so
                        its perspective is the view's own).
                        Always drawn behind the creatures at it (SortBehind, every tic): the engine draws see-through sprites by their
                        origins' distance, so SVPF's origin lies FLAT_ORIGIN 256 px beside the disc's middle and of the three turns that look
                        the same (the swirl repeats every 120 degrees) the one with it furthest from the viewer is taken, WorldOffset putting
                        the picture back (SpriteOffset does nothing on flat sprites); an upright one is drawn STAND_BACK behind. Frames A-H open from a point, I-X one loop of the open swirl turning (I follows X). Tick plays
                        opening (OPEN_TICS), turning (IDLE_TICS a frame), closing (I -> A, started only at I, so it doesn't jump), then
                        it's gone. RenderStyle Translucent (a soft rim).
                        Dark red A_AttachLight growing with it. Sounds surv/portalopen (svptlop: flame whoosh swelling,
                        rising drone, a burst as it opens) / surv/portalclose (svptlcl: sucked back in, implosion pop). Map-placed: opens and stays open. Bring(mo, surf, pos) holds
                        a creature (dormant, invisible, unshootable) and lets it out awake once open; Take(mo, ...)
                        freezes it and removes it (ClearCounters) once open. Both close at once after (idleLeft 0:
                        no idling, the opening backwards) and the portal destroys itself.
                        A creature with a Rise state (any class can have one) climbs out of a floor portal instead of appearing: PH_RISING
                        keeps the portal open under it, until it leaves that state (then
                        Awaken) or dies; taken at dawn meanwhile, it sinks back (its Rise frames backwards). Wall portals: no climb. ScaleFor sizes
                        it to the creature (BASE_SCALE 0.27 = a 73-unit, human-sized upright rift)
  actors/hint.zs        First-steps hint: a fresh standalone game (SurvEvents.WorldLoaded: CANYON's first load, not a save /
                        hub return) spawns SurvSearchHint once the opening cutscene (intro.zs) ends (dev runs: after the
                        cutscene with +surv_forceintro 1, at once with +surv_forcehint 1): a yellow glowing 3D arrow
                        (SVHA, make_models.py search_hint, all lit) turning (SPIN) and bouncing (abs-sine, BOUNCE), tip ABOVE
                        its target, with SurvSearchHintLabel above it (sprites built from fonts/bigfont glyphs, recoloured
                        yellow; Bright, billboard). Stages: over the nearest wrench lying on the ground, "PICK UP" (SVHT B);
                        once it's picked up (owner set), over the unsearched SurvMilitarySupplyBox nearest the player's start,
                        "SEARCH" (SVHT A; tip at least BOX_CLEAR 128 over the floor: the boxes sit under truck canvas). No
                        wrench at the start: straight to the box. Once the box is searched (rolled) or broken, over the
                        SurvTrashCan on the left of the SurvBlastDoor as seen walking up to it (within DOOR_REACH 256),
                        "BREAK" (SVHT C). Arrow and label go once that can is broken. The three targets are picked
                        once (FIND_TICS after spawn); a stage whose target is already done (wrench taken, box searched or
                        broken, can broken) is skipped (Advance), never swapped for another box / can; nothing left = no arrow.
                        SurvHintArrow = the shared arrow + label (TipZ, Size, ShowLabel, Animate). SurvTableHint (one too): from the first
                        use of LOBBY's emergency brake (SurvGenerator.Used, tableHinted, saved) over the nearest crafting table, "CRAFT"
                        (SVHT D) until a player uses it (SurvCraftingTableBase.timesUsed); once the brake is repaired "BREAK" over the same table until it's broken; shrinks to
                        fit under the ceiling. Not only in standalone games
  hud/worldsettings.zs  New Game's "World Settings" screen (MENUDEF OptionMenu "WorldSettings", Class
                        SurvWorldSettingsMenu: the engine's option menu laid out below the title art's subtitle, ArtY(TOP),
                        on a dark panel sized to its widest line). One Slider per setting, each on a CVar; room for more
                        above Start Game (OptionMenuItemSurvStartGame, MENUDEF keyword SurvStartGame: Menu.SetMenu
                        ('StartGame', skill), the engine's own new-game start, so no skill menu). Skill 1-5
                        (surv_world_skill) = MAPINFO skill index + 1 (SurvWorldSettings.SkillIndex): the game's real
                        skill, saved with it. Skills: 1 AmmoFactor 2 / DamageFactor 0.5 (old Recruit; DefaultSkill,
                        slider default 1), 2 (old Marine), 3 DamageFactor 1.5 (old Veteran), 4 1.75, 5 2; SkillFactor
                        index / 4 = 0 .. 1. The other sliders: Day length 5-60 minutes (default 10), Food lasts 3-30
                        minutes (12), Water lasts 3-30 minutes (8), Stack size
                        5-50 (15). All server CVars (CVARINFO surv_world_*), copied into the game when it starts:
                        SurvWorldConfig (data.zs). Above Start Game, "Player Settings" (OptionMenuItemSurvMenuLink,
                        MENUDEF SurvMenuLink "label", "Menu": a centred link) opens OptionMenu "PlayerSettings" (same
                        class and look, its own Start Game; Escape goes back): Starting health 25-200 step 5 (100),
                        Inventory size 4-25 blocks (24), Starting water 0-12 (2), Starting food 0-12 canned food (2),
                        CVars surv_player_health / _invsize / _water / _food. Starting health is the max health
                        too (SurvivorPlayer.GetMaxHealth: food and medkits heal up to it; the HUD number turns red
                        at a quarter of it). The panel
                        is at least PANEL_W 520 clean px, so the slider rows fit. A new setting: CVar, Slider line,
                        a SurvWorldConfig field filled in GetOrCreate (field names must not match a getter's:
                        identifiers ignore case) and a clearscope getter, and the code using it
  hud/menus.zs          SurvGrid + SurvGridMenu base (multi-grid, keyboard, click, drag and drop),
                        SurvInventoryMenu (I, with the hotbar row), SurvCraftMenu (C: crafting by hand, the same screen), SurvLootMenu (opens on searching a container: container grid +
                        player grid, drag between them, Take All button / R), SurvMachineMenu (machines.zs), SurvTableMenu (crafting table; scrollable 6x5 recipe grid, one click crafts), SurvElevatorMenu (floor buttons), SurvTalkMenu (NPC conversation, panel at the top; pauses the game; the weapon is out of view meanwhile: SurvivorPlayer.HideWeapon, back on the first tic after it). All the others are non-pausing. Every one closes back to
                        the game on Esc, Tab / the inventory key or E / Use (SurvGridMenu.ClosesScreen). No key-help text on any of them (no hint line, no "Enter / drag" lines in the item details).
                        Long text wraps at DETAIL_W (320 virtual px, SurvGridMenu.TextWrapped / DetailLines): item details,
                        ghost recipes, the crafting screen's lines, a machine's Status() under its slots (two lines fit
                        above the inventory grid)
  hud/hud.zs            SurvStatusBar: food, water and stamina bars at the lower left. No message goes to the
                        top-left notify lines (only chat): ProcessNotify keeps them all (pickups, SurvivorPlayer.Notify,
                        any Console.Printf, the engine's own) and DrawPickups shows
                        them (BigFont x PICKUP_SCALE 0.64, gold unless the text has its own \c colour) at the top
                        centre (PICKUP_Y), wrapped at PICKUP_W of the screen's width, newest on top. On a grid screen
                        SurvGridMenu.DrawNotices shows them in place of the title. Log-only: Console.PrintfEx(PRINT_HIGH | PRINT_NONOTIFY),
                        sliding down in (PICKUP_SLIDE) and pushing the older down, up to PICKUP_MAX messages, each
                        PICKUP_TICS (longer past PICKUP_READ letters) then fading; the same message again within that time counts up on its line ("x3")
MAPINFO.txt             GameInfo (player class, status bar, handlers, title page SVTITLE, border), skills
                        "Skill 1" .. "Skill 5" (see World Settings below), DoomEdNums 20001+, episode (starts CANYON),
                        CANYON -> LOBBY (its Next = EndTitle is unused now); by elevator BASEMENT01 (B1) and OFFICE (2); ATRIUM by OFFICE's stairwell door; TEST_BED (only started directly), all in
                        hub cluster 1 (map state persists going back and forth)
KEYCONF.txt             keys: Tab inventory (replaces the automap key), C crafting, Q objectives, H drink (no eat or heal key: food and medical items are used from the hotbar or inventory), R reload (+reload), = night / - day (test), ] / [ time +1 / -1 hour (test; they replaced the engine's invnext / invprev,
                        unused: nothing is on the engine inventory bar, no INVBAR items, so Enter does nothing)
CVARINFO.txt            surv_world_skill / _daymin / _hunger / _thirst / _stack and surv_player_health / _invsize /
                        _water / _food (server, archived: the World / Player Settings sliders; a value saved in the ini outlives a changed default), surv_forcehint (debug: the first-search hint in dev runs), surv_forceintro (debug: the opening cutscene,
                        then the hint, in dev runs), surv_forcemarine (debug: the marine cutscene when starting on LOBBY), surv_forceatrium (debug: ATRIUM's arrival cutscene when starting there), surv_showpos (debug, console `dev_hud 1` / `dev_hud 0`, a KEYCONF alias in DEV_COMMANDS: HUD top right shows the
                        frames per second (green from 60, yellow from 30, red below) and the time per frame, then the
                        player's X / Y / Z, facing angle, map name and skill, then the map's waves: per wave, type mult, seconds between waves
                        (with the skill bonus), the chance of a tier 2+ monster and the highest tier that can come
                        (SurvData.HigherTierChance), or WAVES OFF; on by default; never drawn in the standalone package)
MENUDEF.txt             main menu (SVLOGO, SVSELECT, BigFont text items; no Doom menu graphics) and OptionMenu
                        "WorldSettings" (New Game goes there; there is no skill menu any more) with its "PlayerSettings"
                        screen; all DontDim, so the
                        title art shows undimmed behind them
fonts/                  our folder fonts (tools/make/make_fonts.py): smallfont, bigfont (replace the IWAD's),
                        survhudnum (HUD numbers); survwatch / survwatchsm (the HUD watch, tools/make/make_watch.py)
graphics/npctext/       the big font's letters in yellow, for NPC lines in the world (tools/make/make_fonts.py)
graphics/               title screen SVTITLE, menu logo SVLOGO, selector SVSELECT, view border BRDR_*
                        (tools/make/make_standalone.py). SVTITLE (640x400, the title page and the menus' background) =
                        TITLE_ART, a PixelLab drawing of CANYON's facility and sky portal
                        (references/title/pixellab/facility_portal.png, create_image_pro 632x395 from an in-game
                        screenshot, references/title/ingame.png; git-ignored: without it the script leaves SVTITLE
                        as it is), portal upper right, with the title lettering drawn exactly as SVLOGO at
                        (LOGO_X, LOGO_Y) = MENUDEF's StaticPatch position and doubled, so the menu logo covers it
                        texel for texel; icons/<SPR>ICON: item inventory icons rendered from the
                        pickup models (make_models.py Mesh.save(icon=True))
standalone/             only in the standalone IWAD (never loaded with -file): iwadinfo.txt, surviwad.txt
                        marker, defbinds.txt default keys (tools/make/make_standalone.py)
dist/                   built packages and the release folder / zip (git-ignored)
TEXTURES.txt            generated by tools/generate/gen_textures.py: the scale of our textures and of the ammo / pickup / blood sprites
recipes.txt  loot.txt  waves.txt  dialogue.txt  objectives.txt   data-driven content (format documented at the top of each)
sprites/<object>/       sprites (SV**** names), one folder per object (pistol/, crate/, fence/...). The engine
                        finds them by file name in any subfolder. tools/sprite_dirs.py maps each 4-letter prefix
                        to its folder; make_sprites / make_models / import_pistol write through sprite_path(), which
                        refuses a prefix not in its DIRS: add new prefixes there (grep it first: one already
                        in DIRS wins silently and the new model overwrites the old one's files)
music/                  our music (tools/generate/gen_music.py + finish_music.py), lump = file name: svmus01.flac = SVMUS01 (CANYON, LOBBY)
sounds/                 sound effects (tools/generate/gen_sfx.py from Stable Audio 3 takes, 22050 Hz 16-bit mono .wav, SV* lump
                        names <= 8 chars, fixed seed per name; --list shows them)
SNDINFO.txt             logical names surv/* -> those lumps; code plays the logical names. Pistol shot
                        (A_FireSurvPistol: A_FirePistol with our sound), wrench swing / creature hit / wall clang
                        (LineTrace before A_CustomPunch), pickups, item use (eat / drink), container search, crafting,
                        pistol reload (surv/magout, surv/magin, surv/rack), swing door squeak open / squeak + thud shut / locked rattle, glass door open / shut (surv/glassdoor, surv/glassdoorshut), key reader (surv/cardok, surv/carddeny), the water cooler's glug (surv/cooler), a tool breaking (surv/toolbreak), generator sparks + looping hum, wall-pipe salvage, portal open / close, thunder (surv/thunder: $random of svthndr1 near / svthndr2 far), fire crackle (surv/fire), the bloater's spew / acid splat / acid burning (surv/vomit, surv/acidsplat, surv/acidburn), Jane's shotgun and its reload (surv/janeshot, surv/janereload), the sun lamp's switch and hum (surv/sunlampswitch, surv/sunlamphum), ATRIUM's vault doors (surv/vaultopen, surv/vaultshut). Every engine menu sound (menu/cursor, change, choose, activate, backup, clear,
                        prompt, dismiss, invalid, quit1 / 2) is ours: soft electronic svm* clicks and blips (gen_sfx.py, takes in references/sfx/ui/; cursor / buzz cut with --length),
                        kept quiet with SNDINFO $volume lines; our grid screens use the same names.
                        New sound: gen_sfx.py takes, --finish the best into sounds/, add a line here (references/sfx/all/PICKS.txt:
                        the take, prompt and seed of each sound regenerated in one batch)
textures/<object>/      wall / flat textures, in folders named after what they are for (sprite_dirs.TEXTURE_DIRS:
                        facility_wall, road, parking_lot, walkway, desert_floor, lobby_floor, smoke_stack, vent_duct, elevator_car, lobby_wall,
                        restroom_tiles, garage, office, atrium, rift, sky, facility_sky, skybox), lower-case file names (textures/lobby_wall/svlobby.png). The engine
                        finds them by file name anywhere under textures/. Generators write through
                        sprite_dirs.texture_path(), which refuses a prefix not in TEXTURE_DIRS: add new ones there
                        (texture_files() lists them). Generated wall textures by tools/make/make_textures.py: SVCONP1-3 plain facility
                        concrete (SVCONP1: CANYON's facade wall, recess, tunnel), SVCONC1-3 the same with windows and
                        SVSTACK / SVSOOT (the old tiered facility's walls and stacks; unused now); SVTILEW / SVTILEF restroom wall
                        tiles (blue band at waist height on 128-high walls) and floor tiles; SVROAD asphalt
                        road (144 wide = one tile: dashed yellow centre line on x = 0, white edge lines),
                        SVASPH plain asphalt, SVPARK parking stalls (96x384 tile, symmetric),
                        SVPAVE concrete paving slabs, SVDUCT / SVDUCTF ventilation duct sheet steel,
                        SVELCAR / SVELFLR / SVELCEI elevator car wall (64x112: one tile floor to ceiling, handrail),
                        rubber floor, light-panel ceiling
                        SVDESERT (CANYON canyon floor, build_canyon SAND): 1024x1024 cracked desert earth, not from
                        make_textures: tools/import/import_desert_floor.py composes it from four PixelLab tiles
                        (references/desert/pixellab/floor_*.png, git-ignored;
                        SOURCES picks the four that match): edge outlines stripped, cracks softened, colours matched,
                        each made seamless, then an 8x8 board of 128 cells (random variant, random mirroring) with
                        noise-warped borders, so the floor repeats only every 1024 units and shows no grid
                        SVCARPET (LOBBY lobby floor: regions L / P / F, the side hallways Y / J, elevator hall E + alcoves A, restroom hall R; restrooms and break room keep SVTILEF): 512x512 grey loop-pile carpet planks, not from
                        make_textures: tools/import/import_lobby_floor.py builds it from four PixelLab carpet tiles
                        (references/lobby_floor/pixellab/carpet_0..3.png, git-ignored): outlines stripped, speckle calmed (CONTRAST, blur along the
                        stripes), each design its own grey (TONES), laid as staggered 128x32 planks with dark joints
                        SVLOBBY (LOBBY walls: lobby, staff platform, elevator and restroom halls, break room; the restrooms keep SVTILEW): cast concrete, 2x2 formwork panels of 64 with
                        form-tie holes, not from make_textures: tools/import/import_lobby_wall.py builds it from PixelLab art
                        (references/walls/pixellab/concrete_lobby_0.png, git-ignored), fixing the edge seam, warming the colour and deepening the
                        seams between the panels (SEAM_PROFILE: dark 2-texel groove, shadowed lip, lit edge)
materials/<object>/     material maps for every textures/ texture except the skies (skybox faces SVKD / SVKN / SVYD / SVYN, plain SVSKYP*), by tools/make/make_materials.py,
                        in the same folder names as textures/<object>/ (materials/lobby_wall/svlobby_n.png; the texture
                        itself stays in textures/, where the engine finds wall textures; maps no texture writes any more
                        are deleted on each run): <name>_n (normal), _s (specular), _m (metallic),
                        _r (roughness), _ao (ambient occlusion), derived
                        from the texture (height = brightness, wrapping: they tile; PROFILES per texture prefix: metal,
                        roughness, bump / AO strength; glass, grout and rust texels detected). materials/gldefs.txt (GLDEFS
                        #includes it) names one workflow's maps: the engine uses specular OR metallic/roughness/ao, not
                        both. Default --workflow specular (its blocks also name shaders/surv/surface.fp, which builds on the
                        specular model); --workflow pbr names the PBR maps and no shader (darker: PBR conserves energy).
                        Rerun it after changing or adding a texture (~2 s; new prefix -> add a PROFILES entry). Concrete
                        profiles (SVCONC / SVCONP / SVPAVE / SVSTACK) are rough with strong normals and AO; SVLOBBY (the lobby's clean
                        cast concrete) is smooth: roughness 0.55 (under the shader's SURV_ROUGH_FROM) and PROFILES' 7th value `smooth` 0.85
                        takes the fine grain and pitting out of its normals / AO, keeping the panel seams and tie holes
shaders/surv/surface.fp the surface shader on every material make_models.py (meshes/gldefs.txt, SHADER) and make_materials.py
                        (materials/gldefs.txt) write: on the engine's specular light model, a small parallax offset
                        (height = texel brightness; SURV_DEPTH_WALL / _MODEL texels), cavity darkening (darker than the
                        blurred texture around = a groove), the material's roughness and AO maps (GLDEFS `texture roughmap`
                        / `texture aomap`: every material using the shader must name both, the samplers come from those
                        lines): AO darkens seams, grooves and panel gaps (SURV_AO_POW), glossiness follows roughness, and
                        the roughest faces (concrete, stone: roughness > SURV_ROUGH_FROM) get their normal relief
                        exaggerated (SURV_ROUGH_RELIEF); the specular map's strength and a Fresnel boost at grazing angles
                        (props catch each dynamic light unevenly); and a contact shadow on walls toward
                        the floor (SURV_SEAM_FLOOR) and ceiling (SURV_SEAM_CEIL) they meet. That needs the engine's
                        distance to both planes, which it only computes in sectors whose plane glows, so
                        SurvDayNight.SeamGlow gives every non-sky plane without a glow a near-black one (1/255, 1 unit);
                        it is also how the shader tells map surfaces (glow set) from models (never); a sector with UDMF user_noseam gets no floor glow (stairs). Only our textures
                        have materials: Freedoom's walls get none of it. Keep our shaders in shaders/surv/ (shaders/glsl/
                        and shaders/pp/ are the engine's). Every dynamic light attenuates (GLDEFS `attenuate 1`,
                        A_AttachLight LF_ATTENUATE): without it the engine ignores normal maps for diffuse light
meshes/<object>/        every 3D model, one folder per object like sprites/: <spr><frame>.obj (e.g. locker/svlka.obj =
                        sprite SVLK frame A) + <name>.png (texture atlas, the skin) + _n (normal) / _s (specular) / _b
                        (brightmap) / _r (roughness) / _ao maps. meshes/gldefs.txt = their materials (GLDEFS includes it:
                        shader, normal, specular, roughmap, aomap[, brightmap]). _r / _ao by tools/make/make_mesh_maps.py (numpy,
                        derived from the skin and its specular map, next to the normal map: one pair per normal map, so the
                        facility's per-facing skins share svfc_<mat>_r / _ao; CONCRETE paths (facility concrete, tunnel
                        headwall, boulders, rocks) rough with stronger AO), which make_models.py runs after writing
                        gldefs.txt (only maps missing or older than their skin; --force all). tools/make/make_models.py
                        writes them through sprite_dirs.mesh_path() (DIRS, plus ITEM_DIRS for the item pickups)
                        Exception: meshes/facility/ (tools/make/make_facility.py): tiling textures, several per mesh, listed in
                        <name>.skins (see Maps, CANYON facility)
MODELDEF.txt            generated by make_models.py from the meshes on disk: every <spr><frame>.obj for every class
                        whose states use that sprite. Don't edit by hand
GLDEFS.txt              dynamic lights: screens, microwave, exit switch lamp, elevator display / buttons, and the
                        Freedoom stand-ins (TechLamp, Column, shotgun / chaingun guys' gunfire, fireballs, lost soul, teleport fog,
                        barrel blast: the game lights them itself, no engine add-on package needed; every light
                        `attenuate 1`, so normal maps shade it);
                        skyboxes SVSKYF / SVSKYFN (CANYON: the giant facility roof) and SVSKYD / SVSKYN (unused)
maps/CANYON.wad          the canyon outside the facility (start of the game), generated by tools/build/build_canyon.py
maps/LOBBY.wad          the reception / lobby inside the entrance, generated by tools/build/build_lobby.py
maps/BASEMENT01.wad     level B1: elevator hall, garage office, the parking garage's entrance and decks, by tools/build/build_basement01.py
maps/OFFICE.wad         floor 2: the open plan office under the facility's slanted windows, by tools/build/build_office.py
maps/ATRIUM.wad         floor 3: the great hall behind the glazed slope, laboratories, by tools/build/build_atrium.py + build_atrium_things.py
maps/RIFTLAB1-4.wad, RIFTBAS1-4.wad, RIFTOFF1-4.wad, RIFTSEC1-4.wad  the rift's pool of maps (lab / basement / office / security theme), pieced together from tools/build/rift_rooms.txt by tools/build/build_rift.py
maps/TEST_BED.wad       test-bed map (UDMF), generated by tools/build/build_map.py; file name = map name
models/nav/<MAP>.json   navigation meshes (zdoom-pathfinding's format), by tools/navmesh/build_navmesh.js: LOBBY, BASEMENT01, OFFICE, ATRIUM, RIFTLAB1-4, RIFTBAS1-4, RIFTOFF1-4, RIFTSEC1-4
tools/                  The tool scripts, one folder per kind (by file name prefix, toolpaths.FOLDERS): tools/make/ every
                        make_*.py, tools/build/ every build_*.py (the maps, the package, the release), tools/import/ every
                        import_*.py, tools/generate/ every gen_*.py (the ComfyUI pictures, models, sounds, music), tools/redraw/
                        every redraw_*.py, tools/props/ every props_*.py (props_draw / _exact / _scans), tools/clean/ every
                        clean_*.py (clean_common + the deleters, clean_references); tools/ itself only the shared modules with no
                        prefix (pngio, sprite_dirs, comfy, props3d, toolpaths, check_assets, finish_music, localcode, scrapify;
                        launcher.cs). Run them by path (python tools/make/make_models.py, python tools/clean/clean_meshes.py).
                        They import each other by plain name across the folders: a script in a subfolder first puts tools/ on
                        sys.path and imports tools/toolpaths.py, which adds every folder and gives ROOT (the repository), TOOLS,
                        MAKE / BUILD / IMPORT / GENERATE / REDRAW / PROPS / CLEAN and script(name) (a tool script's path from its
                        file name).
                        **Keep this layout for every new Python script**: name it with its kind's prefix and put it in that
                        folder (a map builder = tools/build/build_<map>.py, a new generator = tools/generate/gen_<what>.py, ...),
                        starting with the two lines of toolpaths.py's docstring and taking ROOT from toolpaths, never from its own
                        __file__. A kind with no folder yet: a new prefix, a FOLDERS entry in toolpaths.py, its folder, a line
                        here and in .vscode/settings.json's python.analysis.extraPaths (Pylance can't follow toolpaths' sys.path
                        changes: without the folder there, imports across folders show as unresolved). Only a shared module with no prefix stays in tools/ itself. Another script is named by
                        toolpaths.script(name), not a hand-built path (a subprocess, a runpy). localcode.py's FACTS tell the
                        local model the same.
                        make_sprites.py, make_textures.py, make_models.py, make_facility.py, make_facility_sky.py, make_sky_portal.py, make_portal.py, make_plain_sky.py, make_skybox.py, build_map.py, build_canyon.py,
                        build_lobby.py, build_basement01.py, build_office.py, build_rift.py (+ rift_rooms.txt, its room templates), make_fonts.py, make_watch.py, make_quest_icon.py, make_standalone.py, build_ipk3.py, build_release.py + launcher.cs (the release, see Standalone build), check_assets.py,
                        make_pistol.py (the pistol's sprites), make_shotgun.py (the shotgun's), import_pistol.py (old revolver, don't run), import_wrench.py, import_nailboard.py, redraw_weapons.py (the wrench's and nail board's black-gloved frames), import_lobby_wall.py, import_desert_floor.py, import_lobby_floor.py, import_dead_marine.py, import_portal.py, import_gibbed_marine.py, import_seated_marine.py, gen_scientists.py, make_zombies.py, make_charger.py (the charger's concept + mesh), make_spider.py, make_hound.py, make_vulture.py, make_bear.py, make_jane.py, make_marine.py, make_willard.py, scrapify.py (painted the pistol's scrap details, one-off),
                        navmesh/build_navmesh.js (Node.js: the navigation meshes, see Pathfinding),
                        clean_references.py (deletes references/ images no tool uses or names, moves .py files there to
                        tools/; dry run unless --apply), clean_meshes.py (deletes meshes/ images / meshes the game doesn't
                        use; dry run unless --apply; build_ipk3.py runs it, see Standalone build), clean_textures.py / clean_sounds.py /
                        clean_sprites.py (the same for textures/, sounds/, sprites/; shared code in clean_common.py), make_materials.py, make_mesh_maps.py, gen_sfx.py / gen_music.py / finish_music.py (ComfyUI's .venv Python), localcode.py (text to code with a local model, see Local code model), sprite_dirs.py (sprite / mesh folder map),
                        pngio.py (PNG read / write shared by the tools)
                        (pure-stdlib Python, except make_zombies.py, make_spider.py, make_hound.py, make_vulture.py, import_seated_marine.py, import_dead_marine.py, import_gibbed_marine.py, make_sky_portal.py and the tools importing it (make_facility_sky.py,
                        build_canyon.py): numpy + scipy; make_mesh_maps.py (and so make_models.py's last step): numpy;
                        build_ipk3.py leaves them out)
```

## Inventory blocks
- Player has `SurvInvUtil.Capacity(player)` blocks = `SurvWorldConfig.InvBlocks()` (Player Settings "Inventory size", 4-25, default
  INV_BLOCKS 24) + the equipped attachment's `InvBlockBonus` (the backpack's 4); use Capacity, never InvBlocks, for
  the player's room. The grid screens resize the player's grid to it on every rebuild (`SurvGridMenu.FitPlayerGrid`). Containers have `SurvContainer.BLOCKS` (16). The grid screens build the player's grid with
  `SurvGridMenu.AddPlayerGrid(x, y, cols, maxRows)`: that many cells (`SurvGrid.capacity`; fewer than a row =
  a narrower row, centred), at most 3 rows of 8 (the crafting screens: 5 of 5); more scrolls.
- Each item type fills blocks of `SurvInvUtil.StackSize`: every SurvResource / SurvConsumable /
  SurvBarricadeKit whose own `StackSize` property is above 1 stacks to the World Settings "Stack size"
  (`SurvWorldConfig.ItemsPerBlock`, 15 by default, 5-50); StackSize 1 items (metal cogs, placeables)
  stay one per block; each ammo type always takes one block. Item MaxAmount is 999, so blocks
  are the real limit.
- `SurvivorPlayer.CanReceive` refuses any item that doesn't fit (floor pickups, drops,
  transfers, GiveInventory), with a throttled "No room" message.
- Weapons never stack: one block (or hotbar slot) each (StackSize 1; their details show no "xN"),
  several of one kind allowed (MaxAmount 999); a second
  weapon goes through CanReceive like any item (no room = not picked up, its ammo included).
- Weapon pickups add ammo without going through CanReceive, so ammo can overflow the limit.
- Dropping: on the inventory screen, a grid block dragged off both grids (not onto the hotbar panel) is
  thrown on the ground (netevent `surv_drop:<class>`, arg amount; `SurvivorPlayer.DropFromGrid` ->
  `DropInventory`, capped at the grid amount: hotbar-stored items stay). A stack scatters in a cone in
  front as separate one-item pickups (picked up one by one), at most MAX_DROP_PILES (20): past that the
  amount is shared out between 20 piles (ammo blocks). A hotbar slot dragged off still just goes back into the grid.
- Split stacks: right-clicking a player-grid block (any grid screen: `SurvGridMenu.RightClicked`, via
  `UIEvent.Type_RButtonDown` in OnUIEvent; each menu's `PlayerBlockClass` names the item) splits one item
  off into a block of its own (netevent `surv_split:<class>`, `SurvivorPlayer.SplitOne`, refused if it
  needs a block there's no room for); right-clicking a single puts it back (`surv_merge:<class>`).
  Not for ammo, weapons or stack size 1. Derived like the rest: the player keeps a count of singles per
  class (`LooseCount`; looseClass / looseNum / looseSeen), `SurvInvUtil.LooseIn` / `GridBlocksFor` count
  them in BlocksUsed, new items go onto the stacks (PlayerRoomFor), and the grids draw them after the
  stacks (`SurvGrid.AddPlayerStacks`). Whatever leaves the inventory comes off the singles first
  (`UpdateLoose`, every tic), so dragging a single away removes it.
- Supplies (`SurvInvUtil.IsSupply`: only Clean Water) are not in the inventory grids and
  take no blocks and have no carry limit (MaxAmount 999999). Dirty
  Water is still a normal inventory item (crafting material).

## Hotbar (keys 1-9)
- `SurvivorPlayer.hotbar`: 9 class names ('None' = empty), on the pawn so it persists. Starts with
  all slots empty; newly received weapons (the wrench, picked up in CANYON) go to the first free slot.
- Keys 1-9 keep the engine's `slot N` binding: the engine asks `SurvivorPlayer.PickWeapon(slot)`,
  which returns the slot's weapon (engine selects it) or sends `surv_slot N` to use the item.
  No keybinding / ini changes needed.
- The mouse wheel cycles through all nine slots, including empty ones, and highlights the selected slot.
  Weapons are equipped as they are reached; empty slots holster the weapon; craftable prop kits enter
  placement mode without being consumed; other items are only highlighted and are not consumed.
- Weapons (anything with an icon, or a pickup sprite via `SurvInvUtil.IconFor`) show in the
  inventory and take one block. `CanHotbar` = weapons + usable items.
- **Hotbar slots are storage**: a slot holding class X stores one block of X (up to StackSize; a
  weapon = 1) outside the inventory grid. Derived, not stored separately: slots fill first in
  order (`SurvInvUtil.HotbarAmount`), the rest is in the grid (`GridAmount`), and `BlocksUsed` /
  `Collect` / `PlayerRoomFor` only count the grid (plus slot room for X, and a free slot for a new
  weapon). Using / crafting / storing takes from the pooled amount, so the grid empties first.
  A slot whose item runs out clears itself (`ClearEmptyHotbarSlots`, every tic). Several slots may
  hold the same class.
- Inventory screen: drag a block onto a hotbar slot (or select it and press 1-9) to move it there
  (the slot's old item goes back to the grid); drag between slots to swap; drag a slot off the
  hotbar to move it back into the grid. Moves that would overflow the grid are refused
  (`SurvivorPlayer.HotbarSet`). Netevents `surv_hotbar_set:<class>` / `surv_hotbar_swap` /
  `surv_hotbar_clear`.
- HUD draws the 9 numbered boxes bottom center (equipped weapon framed gold, each slot's own
  count). Right of slot 9 `DrawSupplies` draws one
  permanent water box: icon (faded at 0), the bound drink key (looked up, fallback h) and the count as a plain number. Food
  types are normal inventory items (block-limited) that the player puts on the hotbar.
  Right of the water box (ATTACH_GAP further), `DrawAttachmentBox` draws the attachment slot.

## Attachment slot (actors/attachments.zs)
- One equipped `SurvAttachment` at a time: `SurvivorPlayer.attachedName` (its class, 'None' = empty; saved,
  travels with the pawn). `AttachedClass()` / `Attachment()` (the item) read it. The equipped one stays in
  the inventory but sits in the slot outside the grid: `SurvInvUtil.GridAmount` leaves it out (so blocks,
  room checks, drops and storing never touch it). Attachments are shown items, one block each (StackSize 1,
  MaxAmount 999), never on the hotbar. A slot whose item is gone clears itself (Tick).
- Inventory screen: grid 2 (`SurvInventoryMenu.ATTACH_X`, right of the hotbar, label "Attachment"). Drag an
  attachment onto it or select it and press Enter (netevent `surv_attach:<class>`); drag the slot back off it
  or Enter on it to take it off (`surv_detach`). Only SurvAttachment items go in: anything else dragged there (grid block or
  hotbar slot) is refused with the invalid sound, and the netevent ignores a class that isn't one (class<SurvAttachment> cast). `SurvivorPlayer.SetAttachment(cls / null)`: the one replaced
  goes back to the grid, refused with "No room" if it doesn't fit; health over the new max is cut down to it.
- HUD: a box right of the water: the icon, purple frame; empty = dim frame with a small square socket.
- Boosts, as properties (applied only while equipped): `SurvAttachment.InvBlockBonus` (inventory blocks, SurvInvUtil.Capacity;
  taking it off is refused when what's carried wouldn't fit without it), `.MaxHealthBonus` (GetMaxHealth),
  `.HungerMult` / `.ThirstMult` (drain rate: 0.5 = lasts twice as long), `.SpeedMult` (GetSpeedFactor,
  which the engine multiplies into movement), `.DamageTakenMult` (ModifyDamage, passive; after the skill's
  DamageFactor). `.Desc` + `Boosts()` make the item text. Anything else: override `Attached` / `Detached` /
  `AttachedTick(SurvivorPlayer)`. A new attachment: a subclass with Tag, Icon, pickup sprite / model and an
  ednum, its properties, and a way to get it (loot.txt, recipes.txt).

## Placing props (placement.zs shared behavior; craftable_props.zs prop definitions)
- A `SurvPlaceableItem` (usable, StackSize 1, goes on the hotbar) starts placement mode when used:
  `SurvivorPlayer.StartPlacing` spawns its ghost (tinted model with a floor arrow showing
  the front). `UpdatePlacement` (every tic) puts it where the crosshair meets the floor (in
  front of walls, within PLACE_RANGE 128), facing the player + `placeYaw`, and tests the spot
  (floor step <= 24, headroom, no wall in between, `TestMobjLocation` with the ghost briefly
  solid): ghost frame A green = fits, B red = blocked.
- Input: `SurvEvents.InputProcess` eats the mouse wheel (`surv_place_rotate` +-15 degrees),
  attack (`surv_place_confirm`) and alt attack (`surv_place_cancel`) while placing. Using the same
  hotbar slot again, another slot, dying or changing maps cancels. Placing uses up one item.
- New placeable: an item class with PlaceClass/GhostClass and optional Description, the prop actor, a ghost class whose
  Spawn state is the ghost frames, and models (Mesh.save(ghost=(r, g, b)) in make_models.py writes a tinted, all-lit ghost copy;
  the crafting table's are meshes/crafting_table/svcga / svcgb).
- Wood Planks (`SurvWoodPlank`, ednum 20024): crafted, 2 Wood Scrap each (`table`: only made on a crafting table); no prop or
  loot table gives them, only a few floor pickups placed in the maps do.
- Cloth (`SurvCloth`, ednum 20011): crafted, 2 Fiber Scrap each (made anywhere); no prop or loot
  table gives it, only a few floor pickups placed in the maps do.
- Metal Tubing (`SurvMetalTubing`, ednum 20120, model by make_models.py metal_tubing): crafted, 2 Metal Scrap each (`table`:
  only made on a crafting table). Used by the Crafting Table Kit and to repair the elevator brake unit. 
- Crafting Table recipe (learned by breaking the one in LOBBY's mechanical room): 2 Metal Tubing + 2 Wood Planks.
  Nail Board (weapons.zs): 1 Metal Scrap + 1 Wood Plank, made anywhere.
- Storage Crate: 4 Wood Scrap + 2 Wood Plank (`table`); Break Room Table: 2 Plastic Scrap + 2 Metal Tubing
  (`table`); Office Chair (craftable_props.zs): 2 Metal Tubing + 2 Cloth
  (`table`); Lobby Chair: 3 Metal Tubing + 2 Cloth
  (`table`); Storage Locker: 2 Metal Scrap + 1 Metal Tubing + 1 Metal Cogs (`table`); Janitor's Cart: 2 Metal Tubing +
  2 Plastic Scrap (`table`); Supply Shelf: 4 Metal Tubing + 2 Fiber Scrap + 2 Metal Scrap (`table`); Backpack
  3 Cloth + 2 Wiring
  (`table`); Protein Bar 3 Fiber
  Scrap (by hand); Glass Bottle (SurvGlassBottle 20142, SVGB) 3 Broken Glass and Plastic Bottle (SurvPlasticBottle 20143, SVPO)
  3 Plastic Scrap (both `table`; gen_props.py glass_bottle / plastic_bottle, props_scans tint), empty bottles filled at a bloater's acid puddle
  for Chemicals (bloater.zs). Protein bars can be cooked in the microwave (SurvCookedProteinBar; gen_props.py
  cooked_protein_bar). Pistol (SurvPistol) 1 Wiring + 1 Metal Scrap + 2 Wood Scrap (`table`). Trash Can (4 Metal Scrap + 1 Plastic Scrap), Toilet (4 Broken Glass + 1 Metal Tubing),
  Reception Desk (4 Wood Planks + 2 Metal Tubing), Potted Plant (3 Fiber Scrap + 1 Plastic Scrap), Microwave (2 Electronic
  Scrap + 3 Plastic Scrap + 1 Metal Tubing + 1 Broken Glass), Fridge (4 Metal Scrap + 3 Metal Tubing + 4 Plastic Scrap +
  1 Electronic Scrap), Plastic Chair (2 Plastic Scrap + 2 Metal Tubing), Security Desk (2 Metal Scrap + 1 Fiber Scrap),
  and Parking Kiosk (1 Metal Tubing + 2 Metal Scrap +
  1 Broken Glass + 1 Electronic Scrap) are `table` recipes;
  OFFICE's furniture (office.zs), all `table`: Office Desk (2 Wood Plank + 2 Metal Tubing + 1 Plastic Scrap), Filing Cabinet
  (3 Metal Scrap + 1 Metal Tubing), Desk Chair (2 Plastic Scrap + 1 Metal Tubing + 1 Cloth), Cubicle Wall (2 Cloth + 1 Metal
  Tubing), Photocopier (3 Electronic Scrap + 3 Plastic Scrap + 1 Metal Cogs + 1 Broken Glass), Water Cooler (3 Plastic Scrap +
  1 Metal Tubing + 1 Plastic Bottle), Whiteboard (2 Plastic Scrap + 1 Metal Tubing + 1 Metal Scrap), Bookshelf (4 Wood Plank +
  1 Metal Scrap);
  Sink (3 Broken Glass + 1 Metal Tubing) is by hand. They produce placeable kits in craftable_props.zs; the kits reuse
  existing prop models.
  ATRIUM's breakable props, all `table`, kits SurvXKit 20198-20211 (craftable_props.zs; make_props.py PLACEABLES, kit / ghost sprites
  SVYA-SVYZ, SVUA-SVUF): Coffee Table (3 Wood Scrap + 1 Wood Plank), Computer Monitor (2 Electronic Scrap + 1 Plastic Scrap + 1 Broken
  Glass + 1 Wiring), Military Supply Box (3 Wood Scrap + 1 Wood Plank + 1 Metal Scrap), Lab Bench (3 Metal Scrap + 2 Metal Tubing + 2
  Plastic Scrap), Microscope (2 Broken Glass + 1 Metal Scrap + 1 Electronic Scrap), Centrifuge (1 Metal Cogs + 1 Electronic Scrap + 2
  Plastic Scrap), Server Rack (4 Electronic Scrap + 3 Metal Scrap + 2 Wiring), Control Console (3 Electronic Scrap + 2 Plastic Scrap +
  1 Metal Tubing + 1 Broken Glass), Fume Hood (3 Metal Scrap + 3 Broken Glass + 1 Metal Tubing), Gas Cylinders (4 Metal Scrap + 1 Metal
  Cogs), Analyzer (3 Electronic Scrap + 3 Metal Scrap + 2 Plastic Scrap + 1 Wiring), Chemical Cabinet (3 Broken Glass + 2 Metal Scrap +
  1 Metal Tubing), Examination Table (2 Metal Tubing + 2 Metal Scrap + 2 Cloth), Specimen Tank (4 Broken Glass + 2 Metal Scrap + 1
  Chemicals + 1 Metal Tubing; a player's comes apart whole, no drained base). LOBBY's that had none, kits 20212-20216 (sprites SVUH-SVUR):
  Reception Drawers (3 Wood Scrap + 1 Wood Plank + 1 Metal Scrap), Kitchen Counter (3 Wood Scrap + 1 Wood Plank + 1 Plastic Scrap), Kitchen
  Cupboard (3 Wood Scrap + 1 Wood Plank + 1 Metal Scrap + 1 Plastic Scrap), Mop Bucket (2 Plastic Scrap + 1 Wood Scrap + 1 Fiber Scrap),
  Wet Floor Sign (2 Plastic Scrap). ATRIUM's Security Console (SurvSecurityConsoleKit 20232: 3 Electronic Scrap + 2 Plastic Scrap + 2 Metal
  Tubing + 1 Broken Glass). BASEMENT01's Computer (SurvComputerKit 20217, SVUS / SVUT: 3 Electronic Scrap + 1 Plastic Scrap + 1
  Broken Glass + 1 Wiring). Every breakable prop of every map (CANYON, LOBBY, BASEMENT01, OFFICE, ATRIUM) has a kit, except corpses and LOBBY's duct
  SurvVentCover (a fitting: it only works in its duct opening).
  From the user's list references/recipes.txt (name : recipe : type : description).

## Crafting table
- Crafting is one click on a recipe: `SurvTableMenu` (menus.zs) shows the known recipes (6x5 cells, scrolling) on the left and
  the player's grid (5 wide) on the right. Nothing is dragged and nothing is stored on a table (`CanDrag()` false).
  A click (or Enter) sends `surv_table_craft` (arg = SurvData.recipes index) -> `SurvCraftingTableBase.CraftFor`: makes the recipe
  once, taking its items out of the player's inventory (grid, split-off singles and hotbar alike) and putting the output straight into
  it. No room for the output (checked with the ingredients already gone) = nothing is used, "No room" message.
- `SurvRecipe.TimesFrom(actor)`: how many times the recipe can be made from what is carried; 0 = something is missing (the cell is red).
- Order (`SurvTableMenu.Rebuild`, every crafting screen): recipes whose ingredients are all carried first, then the rest, each by name.
  After a craft the order holds while the pointer stays on the recipe grid (`holdOrder`), so another click can't make something else.
- "NEW" marks every recipe learned in any way, makeable or not (`SurvivorPlayer.newRecipes`, saved), until a crafting screen that had
  it in view is closed (`shownNew` -> netevent `surv_recipe_shown`); one never scrolled to stays NEW.
- **Crafting by hand (C)**: `SurvCraftMenu` is the same `SurvTableMenu`, anywhere. `SurvHandCraft` (placement.zs), an unseen
  `SurvCraftingTableBase` the player owns (`SurvivorPlayer.handCraft`, gone when leaving the map), made `openTable` by netevent
  `surv_hands_open` when the screen opens, says what hands can make (`CanMake`) and crafts. Its grid lists every known recipe;
  table-only and cooking ones are red.
- **Cooking table** (craftable_props.zs `SurvCookingTable` 20129, a SurvCraftingTable; kit `SurvCookingTableKit` 20128, recipe 1 Metal
  Tubing + 1 Wood Plank + 2 Chemicals + 2 Metal Scrap `table`; model SVKT / ghost SVKG / kit SVKI, make_props.py cooking_table): the same screen
  (`SurvCookingMenu`, "COOKING TABLE", sound surv/cook = svcook, gen_sfx take references/sfx/cook_2) for the
  recipes marked `cook` (`SurvRecipe.needsCook`, `Station()`), which are made only there; it makes nothing else (`CanMake`: the
  crafting table and C refuse `cook`). Its grid lists known cooking recipes only. Cook recipes now: Cooked Meat = 1 Raw Meat, Clean
  Water = 1 Dirty Water (known: shares Clean Water's key), Meat Stew (`SurvMeatStew` 20130, SVSW: +70 food, +20 water, +25 health) =
  2 Raw Meat + 1 Canned Food + 1 Dirty Water. `ScreenMenu()` = the menu a table opens.
- recipes.txt `table` = only made on a table: by hand it can't be made (`CanMake`);
  known ones appear as disabled recipe cells marked "Needs a Crafting Table".
- The recipe grid scrolls with the mouse wheel (a row), the yellow arrows (a page) or the keyboard. Pointing at a recipe shows it under
  the grid: name, description, "Needs a <station>." if it can't be made here, and its ingredients as carried / needed
  ("Metal Scrap 5/2", what's short in red). The selected inventory item's details are under the player's grid. No key-help text.

## Recipe learning
- Players start knowing only recipes marked `known` in recipes.txt (only Clean Water).
- `SurvivorPlayer.knownRecipes` holds learned recipe keys (= output class name, so two recipes
  with the same output share known state). It lives on the pawn, so it persists through hubs/saves.
- Learning, four ways only (the user's rule, 2026-12-27; don't add others):
  - Getting an item for the first time, however it comes (floor, container, prop drop, gift, out of a machine), teaches the recipe that makes
    it (`SurvivorPlayer.AddInventory` -> LearnRecipesFor), not what the game starts with. A weapon brings its ammo's recipe too.
  - Breaking a craftable prop with a player's melee weapon teaches its kit's recipe, but only one the map placed; one a player placed gives
    its kit back instead (SurvBreakable.BreakKit, from BreakApart; the specimen tank's own Die calls it too).
  - An NPC: a dialogue node's `teaches`, or a weapon it gives (dialogue `item`, SurvSeatedMarine.GiveGun -> `SurvivorPlayer.LearnWeapon`:
    the weapon's recipe and its AmmoType1 / AmmoType2's). Learning a weapon's recipe always brings its ammo's (LearnRecipe -> LearnAmmoFor):
    the pistol Clip, the shotgun Shell.
  - An objective's device that needs a part: using it, or pointing at the ghosted part (`SurvMachine.LearnRequired`: the elevator brake
    Metal Cogs + Metal Tubing, BASEMENT01's generators also Wiring; SurvExitSwitch its Switch Assembly).
  Carrying the ingredients, opening a crafting screen, and using a crafting table teach nothing. With no
  crafting / machine screen open a recipe is announced at once (SurvivorPlayer.Tick).
  Without any source so far (no map, loot table or NPC gives one): Nail Board, Backpack, Barricade Kit, Plastic Bottle, Meat Stew and the
  Cooking Table Kit.
- Any recipe learned (SurvivorPlayer.LearnRecipe; not the `known` ones) sets SurvivorPlayer.recipeNews (saved): a yellow gear
  (graphics/quest/svgear.png, make_quest_icon.py) flashes at the HUD's top left with "[C] Recipe", under the objectives' scroll if that shows
  too, until the crafting screen (C) is open (SurvCraftMenu.Rebuild -> netevent surv_recipes_seen; a table's screen doesn't count). The
  "Learned recipe: X" messages stay.
- Debug: console `netevent surv_learnall` teaches every recipe.

## Objectives (objectives.zs, objectives.txt)
- Screen: Q (`surv_objectives`, SurvObjectivesMenu in menus.zs), two tabs, Open and Completed (click, or Left / Right): Complete() moves
  one to Completed (ticked, in the order done). It opens on Open.
- objectives.txt: `objective <name>` / `title` / `text`. The name is its key everywhere. `SurvObjectives.Give(p, 'name')` lists it, `Complete(p, 'name')` ticks it off (and lists it if nobody gave it yet), `IsDone('name')` (clearscope) is
  what anything blocked by it asks.
- No HUD message when one is given or done (only a console log line): SurvObjectives.news (saved) makes a yellow scroll flash at the
  HUD's top left with "[Q] to open" (the bound key; SurvStatusBar.DrawNews, graphics/quest/svquest.png by
  tools/make/make_quest_icon.py) until the objectives screen is opened (netevent surv_objectives_seen).
- An NPC's: `gives <name>` lines under `npc` in dialogue.txt; given when its talk screen closes, also early
  (netevent surv_npc_talked -> SurvNPC.GiveObjectives). The seated marine gives both below.
- `basement_generators`: completed by SurvFacilityPower.GeneratorRepaired once NEEDED (4, all the repairable ones) generators are repaired, "Generators repaired: n of 4" until then; DoorsPowered()
  (OFFICE's power) asks it. `fix_elevator_break` (sic): given by using any elevator
  door, call panel or floor buttons while the brake is engaged (SurvElevatorButtons.NoticeBrake), completed by repairing LOBBY's
  brake unit (SurvGenerator.OnInserted); BrakeReleased() asks it too. `security_office` (the 5th floor's, ATRIUM's storey 2): completed by the first of ATRIUM's key readers
  to unlock its door (SurvKeyReader.Used); nothing waits for it yet. `vault_doors` ("Open the vault doors"): given by
  Willard, completed by ATRIUM's security terminal (SurvVaultScene.OpenAll); the vault doors ask it. `willard_specimen` ("Enter the portal and
  retrieve a specimen for Dr. Willard"): given by his node opened, completed by bringing him one (node specimen takes it; then node
  delivered); see "The rift" for what it does to the run.
- One that comes back each time (the rift's run objective): `SurvObjectives.Reset(name)` takes it off both lists, so Give
  lists it anew. Titles / texts may hold {words}: `SetVar(name, word, value)` fills them in (`Filled`, used by the
  objectives screen and the log lines).
- Debug: console `complete_objective <name>` (KEYCONF alias -> netevent `surv_complete_objective:<name>`); none / unknown lists the names.
  Dev only (DEV_COMMANDS, SurvBuild.IsStandalone()), like give_item.

## Day/night cycle
- One game day = the World Settings "Day length" (`SurvClock.DayLengthTics()` = `SurvWorldConfig`,
  10 real minutes by default, 5-60), in four sections (`SurvClock.Period()`: PERIOD_NIGHT / _MORNING / _DAY / _DUSK,
  `PeriodName`, `PeriodStart`, `PeriodProgress`; each begins at its const NIGHT_HOUR / MORNING_HOUR / DAY_HOUR / DUSK_HOUR):
  NIGHT 7 PM–2 AM (7 h), MORNING 2 AM–noon (10 h), DAY noon–5 PM (5 h), DUSK 5–7 PM (2 h). Only the NIGHT section is night for the game (`IsNight()`: waves, monsters, the night number;
  `SurvDayNight` prints "The sun is going down" as dusk begins, "Night n begins" and "The night is over"). A new game starts
  as night 1 begins, 7 PM on day 1 (START_HOUR = NIGHT_HOUR, in game hours, so at any day length); a night lasts 7 / 24 of
  the day (just under 3 real minutes by default).
- `SurvClock` is a STAT_STATIC thinker (persists across hub maps and saves). Static thinkers
  don't tick, so `SurvDayNight.WorldTick` advances it.
- Lighting (`SurvDayNight.ApplyLight`, every 4 tics):
  - Outdoor (sky-ceiling) sectors: colour = tint (white → dusk orange → night blue, by `Daylight`: 0 through
    the night, a smooth rise over the whole morning (half at 7 AM), 1 through the day, a smooth fall over dusk (half at 6 PM); the
    night sky / lit windows at daylight < 0.35, from about 6:10 PM to 5:55 AM) × `SurvClock.SunLight()`: brightness follows the sun's height (`SunHeight`: 1 at SUN_PEAK 2:30 PM, the day's
    middle, -1 at 2:30 AM), DAY_LOW up to 1 by day, NIGHT_LIGHT down to NIGHT_DARK at night.
  - Maps on the basement's power (`SurvFacilityPower.GRID_MAPS`: OFFICE, ATRIUM) have none until NEEDED (4) of BASEMENT01's generators are
    repaired: `SurvFacilityPower.MapPowered()` (true on every other map) is what anything electrical asks. Without it every
    SurvCeilingLight but an elevator car's is off (no red emergency lighting either), desk monitors show their off model (SVMN H, cracked
    E-G), key readers are dead, microwaves don't cook, and the indoor sectors get `SurvDayNight.Unpowered`: only the daylight that
    reaches them (UDMF user_daylight 0-100, build_office DAYLIGHT), a faint blue at night. The elevator has its own supply (its car's
    sector: user_ownpower), or nobody could get back down. A new electrical prop checks MapPowered() too.
  - Indoor (non-sky) sectors: blended from their own colour to dim red emergency lighting (NIGHT_R/G/B) by
    `IndoorNight()` (= 1 - Daylight: through dusk) and back through the morning. Their own colours are recorded once per map in a
    `SurvLightBase` thinker (saved with the map, so the hub keeps them; a revisit at night must not take
    the red for the base).
  - `SurvCeilingLight` fixtures: their dynamic lights blend to EMERGENCY_COLOR at EMERGENCY_DIM the same way
    (checked every NIGHT_CHECK tics); visible fixtures (SurvLobbyLight) show their unlit model past halfway.
    Other lights (screens, microwave, sparks, fires) keep their own.
- Demons only exist at night. Maps place no monsters (except the rift's, see "The rift"); `SurvWaves` brings waves in at random
  points (inside the map, room for the monster, no damage floor, >= min_distance from players),
  near a player so they see them arrive (`TeleportIn` / `TrySpot`), around a random player: first at
  the wave's picked distance (`SurvWaves.pickedDistance`: min_distance for a wave's first monster, then
  + a random distance_step (32-96) per monster, up to max_distance where it stays; reset every wave; a
  spot may be up to PICKED_SLACK further), then anywhere in the ring min_distance..max_distance (256 /
  768); each first within VIEW_CONE (50 degrees) of where they look and in their sight (CheckSight),
  then anywhere in sight, then out of sight; only if none fits, anywhere in the map past min_distance
  and tags them with `SurvNightSpawn`. Floor and wall portals open only on level floor (`LevelAround`: no step, ledge or ramp within the
  disc, up to the nearest wall; else the spot is refused); at dawn a creature on steps gets an upright one. Each comes through a SurvPortal (`ArriveByPortal`): floaters out of
  a ceiling no higher than CEILING_PORTAL_MAX, WALL_CHANCE of the rest out of a solid wall within WALL_REACH
  (`WallPortal`: moves the monster in front of it, facing out, if it fits and the room is tall enough for
  the rift), the rest out of the floor. They come out awake once the portal is open (`SurvWaves.Awaken`:
  target = closest player, jump to See state); `LastHeard` alone doesn't wake normal monsters. When the night ends (2 AM)
  (and on entering a hub map outside the night) a portal opens under every tagged demon and takes it, and the
  bodies of those killed in the night too (`SendHome` -> `LeaveByPortal`, at its current position; one still held by its arrival portal is taken back by
  that portal instead: the tag stays on a dead monster
  until then, and is taken off so a second SendHome doesn't send it twice; returns the living count). So no map places monster corpses either.
- Waves are set per map, not per night (no night-number scaling): waves.txt `enemies_per_wave`, `enemy_type_mult`,
  `enemy_wave_inter` `<map|default> <value>` (`SurvMapSetting`: per-map base values, "default" for the rest).
  The loaded MAPINFO skill raises all three (`SurvData.SkillFactor()` = skill index / 4; World Settings
  Skill 1-5 = index 0-4, so f = 0 .. 1): `EnemiesPerWave(map)` = v + v x f (rounded, at least 1), `EnemyTypeMult(map)` = v + skill_type_step x skill index
  (a fixed amount, waves.txt `skill_type_step` 0.25: Skill 1 +0 .. Skill 5 +1, so a map at 0 gets tier 2 on Skill 5;
  a share of v would leave a 0 at 0),
  `WaveInterval(map)` = v - v x f seconds (at least MIN_INTERVAL 5). `max_alive` is one fixed cap (30).
  Dev command `set_difficulty 1-5` applies the matching skill index to subsequent waves on this map without reloading; it does not
  change UZDoom's MAPINFO `DamageFactor` / `AmmoFactor`. The override clears when entering another map.
  Monsters have a tier (1 = weakest) and weight; `SurvWaveMonster.WeightAt(typeMult)` multiplies the weight by
  tier_up per tier above the type mult and tier_down per tier below, so the chance of bigger ones grows with it;
  tiers above mult + 1 never come (0: tier 1 only; 1: 91% tier 1, 9% tier 2; 3: up to tier 4, a third tier 3+;
  6: up to tier 7, tiers 4-6 ~15% each). The night number scales nothing (only the
  "Night n begins" message and the once-a-night arrival message use it). ForceNight (= key) prints the skill
  bonus, per-wave count, type mult and interval. Now: LOBBY, BASEMENT01, OFFICE and ATRIUM 3 / 0 / 15 s, TEST_BED 3 / 1 / 27 s (CANYON has no waves).
- Entering a map at night (new or a hub return) brings its first wave at once (`WorldLoaded`: nextWave = now); night
  (7 PM) falling inside a map waits first_wave seconds (`ScheduleFirstWave`). Later waves follow wave_interval.
- `no_waves <map> ...` in waves.txt turns waves off for those maps (CANYON: the canyon is safe).
- HUD watch (`SurvStatusBar.DrawWatch`): always on, right of the health number under the food / water bars (the old T
  clock is gone, key and cvar too): a round black watch face with a sun / moon,
  DAY n, the 12-hour time, AM / PM and the section (MORNING yellow / DAY gold / DUSK orange / NIGHT light blue; a sun in
  the morning and day, a moon at dusk and night). Its face, icons (graphics/watch/) and fonts (fonts/survwatch the
  thin green digits, fonts/survwatchsm the small lettering: only the characters it needs) are drawn by
  tools/make/make_watch.py at 6 texels per HUD unit (WATCH_RES). The game has no armor: no armor items, nothing on the HUD.
- Debug: console `spawn_enemy <name> [amount]` (KEYCONF alias -> netevent `surv_spawn_enemy:<name> <amount>`,
  `SurvWaves.NetworkProcess`; amount 1-50, default 1) brings enemies in at any time of day, the way a wave does (TeleportIn:
  portals around the player, in view first; tagged, so the next dawn takes them). Names: shambler, limper, stalker, bloater,
  spider, hound, charger, vulture, bear, zombie (one of the three at random; `ENEMY_NAMES`) or any monster class (Cacodemon ...); none / unknown prints the
  list. Dev only: in DEV_COMMANDS and gated by SurvBuild.IsStandalone().
- Debug: console `give_item <name> [amount]` (KEYCONF alias -> netevent `surv_give_item:<name> <amount>`,
  `SurvEvents.GiveItemCommand`; amount 1-999 (GIVE_MAX), default 1) gives the player that item, one at a time through the
  inventory's room check (what doesn't fit isn't given: "Gave n of N ... (no room for the rest)"). Names: the item's tag lower
  case with _ for spaces (metal_scrap, glass_bottle, clean_water, trash_can, cooked_protein_bar; `ShortName`) or its class
  name (SurvScrapMetal, Clip); this includes the crafted placeable kits and cooked protein bar, since they are grid items with
  icons (`Givable`); untagged base classes are left out. None / unknown prints the list. Dev only, like spawn_enemy.
- Debug: console `give_recipe <name|all>` (KEYCONF alias -> netevent `surv_give_recipe:<name>`, `SurvEvents.GiveRecipeCommand`)
  instantly teaches a recipe. Name is the output tag in lower case with underscores (trash_can, pistol) or its output class
  name (SurvTrashCanKit, SurvPistol); `all` teaches every recipe. None / unknown prints the available recipe names.
  Already-known recipes are reported without adding duplicates. Dev only; removed from the standalone package by
  `DEV_COMMANDS` and ignored when `SurvBuild.IsStandalone()`.
- Debug: console `set_difficulty <1-5>` (KEYCONF alias -> `surv_set_difficulty`) changes wave scaling for subsequent waves on this map;
  it does not reload the map or change UZDoom's MAPINFO damage/ammo factors. The override clears on entering another map,
  and while it is active the `surv_showpos` readout marks the selected difficulty with `*`. Dev only, removed from the
  standalone package by `DEV_COMMANDS` and ignored when `SurvBuild.IsStandalone()`.
- Debug: console `netevent surv_settime <hour>` (e.g. 17.5) skips forward to that hour.
  Test keys: `+`/`=` or keypad + skips to 8 PM (`netevent surv_night`), `-` or keypad - to 8 AM
  (`netevent surv_day`; only at night). They replaced the screen-size keys in the user ini.
  `]` / `[` move the clock 1 hour forward / back (`netevent surv_hourshift <n>`, `SurvClock.ShiftHours`; never
  before the game's start). Waves and lights just follow the clock (crossing 7 PM schedules the first wave,
  crossing 2 AM sends the creatures home). They replaced invnext / invprev in the user ini.

## Maps
- CANYON "The Canyon" (cluster 1, hub): circular desert canyon with terraced cliffs; the facility rises
  to the north and runs off behind the cliffs (one 3D model, see below). The entrance is a recess in the
  facade holding a `SurvBlastDoor` (opens onto a dark hall whose walk-over line, Exit_Normal,
  loads Next = LOBBY). Player start 1 (arg0 1, just outside the door, facing out) is where
  LOBBY's front door brings you back. Things take an optional 5th value = arg0. Built from sector polygons; all outdoor sectors share one sky ceiling
  (SKY_H) so the site and cliffs are raised floors under the sky.
- A real (non-sky) ceiling next to the outdoors grows walls up to the sky. So enclosed spaces
  open to the outside (the entrance recess + hall) keep a sky ceiling and get their roof from a
  solid 3D floor (`Sector_Set3DFloor`, special 160): the control sector's floor/ceiling = slab
  bottom/top, its line's middle texture = slab side, its light = light under the slab. The
  tagged sector's own light shows on the slab top. Control sectors sit outside the playable
  area. Sectors with UDMF `user_nospawn = 1` are skipped by night waves (control sectors, halls,
  the site and its lips).
- The facility is one huge 3D model, `SurvFacility` (ednum 20116, world/facility.zs; tools/make/make_facility.py):
  an original concrete research complex. A hip-roofed main hall (x +-1300, front wall to
  EAVE 1150, ridge RIDGE_Z 2850) whose front slope is glazed in bands, two concrete buttress ribs climbing it from
  a cantilevered entrance canopy with rounded corners (z 300-360, over the door; no ground supports, the model
  isn't solid), long low wings to x +-2750 with ribbon windows, a pipe run along the facade (PIPE_Z) and setback
  plant blocks, taller outer blocks with tanks and the four smoke stacks behind the cliffs, a back block, rooftop
  plant and masts; nothing on the plinth beside the door but its steel frame. ~4.6k triangles.
  The map is flat there: one "site" sector (floor SITE_FLOOR 320 = make_facility BASE, x +-SITE_HW, y Y0..Y0 +
  SITE_D, user_nospawn) notched for the recess / hall, with LIP strips (low sky) along its sides and back. Its
  front wall (0..320 at Y0, SVCONP1) is covered by the model's plinth skin (D -4..0, a hole for the door); below
  320 nothing of the model may come into the recess / hall (make_facility check_entrance). The thing stands at
  (0, Y0 - 1) facing south, so it is in the canyon's sector (floor 0) and lit like the outdoors (day / night
  tint). RenderRadius 5200 (an actor is drawn only when a sector it's linked into is seen).
  The engine takes at most 32 surfaces (SurfaceSkin indices) per model, so it is five OBJs, one per material
  (svfca concrete, svfcb windows, svfcc metal, svfcd vents, svfce glazing): SurvFacility shows A and spawns a
  SurvFacilityPart for B-E. Each material is baked per facing (f / w / e / b / u / d: SHADE, the engine lights a
  model evenly) and per haze step (HAZE: by a face's distance from VIEW in the canyon, blended toward
  HAZE_COLOUR, light; lit panes keep half their glow): svfc_<mat>_<facing><step>.png, UVs planar in world
  units, tiling every TILE units (windows line up floor to floor; the glazed slope is mapped along the slope,
  slope_bands). The five source textures are PixelLab images (references/facility/pixellab/concrete_0 (the
  facade concrete) / metal_0 / windows_0 / vents_0 / glass_0.png, git-ignored),
  made seamless by the script. Lit panes glow only at night, a dim dark red (lit_red: LIT_RED shaded by the
  glass's own brightness, glazing panes darker toward their edges; brightmap): the window grid's lit panes are
  recoloured, and the glazing texture is GLASS_REPEAT x GLASS_REPEAT source tiles (TILE 640) with GLASS_LIT of
  its panes (GLASS_PANES) lit, so they don't repeat every tile. By day those panes are plain dark glass
  (unlit_window). The windows and glazing (NIGHT_MATS) get night copies, parts svfcf / svfcg (the same geometry,
  svfc_winn_* / svfc_glassn_* textures + brightmap): their SurvFacilityParts swap B <-> F and E <-> G every
  CHECK_TICS by SurvDayNight.NightSkyNow() (daylight < NIGHT_SKY 0.35, when the night sky goes up). A multi-texture mesh has a <name>.skins
  sidecar (surface, texture, normal, specular[, brightmap]) that make_models.py reads for SurfaceSkin lines and
  materials. Change the facility: edit make_facility.py, run it, then `make_models.py --defs-only`, then
  build_canyon.py. The same run writes the sky roof (`sky_roof()`: hip_roof alone, the in-game geometry and scale,
  origin at the eave, Z - EAVE) as svsra / svsrc / svsrd / svsre / svsrg (concrete, metal, vents, glazing + its night
  copy; no window grid) in meshes/facility/, sharing the svfc_* textures but every face on the extra haze step
  SKY_HAZE 5 (HAZE's last entry, 0.55, never picked by distance: the in-game svfc* files don't change); SVSR A-G
  sprites are empty placeholders. The stacks on the outer blocks give no smoke (no SurvSmokeEmitter is placed).
- The convoy (build_canyon.py `TRUCKS`, `convoy_things()`): four burning military trucks (one on its
  side) on the canyon floor, clear of the straight path from the start to the door, with dead marines
  (SurvDeadMarine, SurvGibbedMarine organ piles, a few searchable SurvCorpse), blood and scattered resource pickups around
  them. Keep pickups / corpses out of the trucks' blocker boxes (unreachable). The wrench (20021)
  lies where the road meets the lot (0, -1120), up the road from player start 0, under the hint arrow.
- The blocked road tunnel, straight behind player start 0 (south): `straighten()` flattens every ring
  boundary's south stretch to |x| < TUNNEL_HW so the road runs straight. Ring 1 is split by "tunnel1",
  an open-air cutting (SVROAD floor, concrete retaining walls, light TUNNEL_LIGHT[0]); ring 2 by a thin
  "portal" strip (PORTAL_D) + "tunnel2", both sky-ceilinged with 3D-floor roofs from TUNNEL_H up to the
  terrace (ctl4 / ctl6). The tunnel ends in rock at ring 3. The tunnel1 / portal line is blocking.
  GZDoom draws the portal slab's canyon-facing side unlit (black whatever the light), so a model
  SurvTunnelHeadwall stands 1 unit in front of it (inside the slab its light would be the control
  sector's, untinted at night). `tunnel_things()`: the overturned burning truck straddling the portal,
  cab toward the player (its blockers close the road), dead marines, blood, scrap.
  Model actors don't take the fires' light (LF_DONTLIGHTACTORS), so keep the cutting's sector light high.
- The road comes out of the cutting north ("road" sector) into a parking lot (LOT_X, LOT_Y): a plain
  asphalt "lane" up the middle (LANE_HW) and two "lot" sectors with SVPARK stalls. All are notched into
  the arena polygon's south side (floor 0, sky). LOT_X / LOT_Y must stay multiples of 96 / 384 so the
  painted stalls line up with the edges. Player start 0 is in the cutting just in front of the overturned truck
  blocking the tunnel (PORTAL_Y + 184), facing north up the road. No trees on
  or near the lot.
- Chain-link fence (`fence_things()`): two runs from the cutting's mouth (MOUTH_Y) up the road sides,
  along the lot's south, outer and north edges to the lane, which stays open to the walkway. Each side
  uses the FENCE_LENGTHS model that divides it evenly (meshes/fence/ has the same lengths); fronts
  face out. The lot / road / lane-south lines against "arena" are `blocking`. The gate stands at the
  mouth, both leaves knocked flat onto the road in front of the wreck.
- Canyon floor scatter (`scatter_things()`, SCATTER counts, fixed seed): boulders in the outer ring
  (fallen from the cliffs), bushes, stone patches, scrub grass (some in boulders' lee). `scatter_free`
  keeps them off the fenced lot / road, the walkway, the door approach, the wrecks (TRUCKS) and the
  cliff foot; they keep clear of every other thing. BOULDER_R must match nature.zs RADII.
- The first cliff ring (ring1, floor 48) can be jumped onto from the canyon floor. `ledge_barrier()`:
  overlapping tall outcrops (boulder variants 4 / 5) along both cutting edges, canyon edge to the next
  cliff, so nobody reaches the wreck (80 high) from the ledge. Nothing climbable may stand near them
  (from on top of a 52-high boulder a jump reaches their tops). `ledge_things()` scatters boulders,
  rocks, grass and bushes on the rest of ring1 (inside its polygons, away from its edges and from
  the cutting, LEDGE_CLEAR). A player jumps about 36 high and can then step up 24.
- A paved walkway ("path", SVPAVE, PATH_HW = the door recess's half width) runs from the front door
  straight down to the lot's lane. It cuts the canyon floor in two: "arena" is an east and a west
  polygon.
- Open edges: one-sided walls in sky sectors rise to the sky (a box). The outermost cliff ring and
  thin LIP sectors along the facility's back and outer sides have a sky ceiling SKY_EDGE above
  their floor, so no wall is drawn above them and the sky shows. A low sky hides everything
  behind it, so only use it on outer edges.
- Sky: CANYON's Sky1 is the skybox SVSKYF by day / SVSKYFN by night (GLDEFS; tools/make/make_facility_sky.py, numpy,
  ~1 min, textures/facility_sky/svyd* / svyn*, 1024 faces): the plain hazy sky (stars at night) under black storm
  clouds gathered round the portal's direction (make_sky_portal.storm_sky: spiral-twisted fbm on the sphere, full
  cover within STORM_FULL 50 degrees of PORTAL_DIR thinning out by STORM_EDGE 98, lit red from below near it
  (UNDERGLOW, GLOW_DEG), a deep red-black spot under the portal). Nothing else is painted in it: the giant roof and
  the portal are actors in the 3D skybox room (below). The plain sky SVSKYPD / SVSKYPN (tools/make/make_plain_sky.py,
  textures/sky/) is kept, unused. SurvDayNight swaps each SKY_PAIRS day sky for its night one when daylight < 0.35
  (a hub return finding the night one up counts too).
- Sky roof and portal: CANYON's **3D skybox room** (build_canyon.py `sky_room()`, numbers in make_sky_portal.py):
  a sector far south of everything (ROOM -6500..6500 x -30000..-16500, floor 0 / ceiling ROOM_H 24576, both
  F_SKY1) ringed by four strips with floor = ceiling = 0 (sky): no upper wall is drawn between sky ceilings and the
  strips' outer walls have no height, so the room shows only sky. A SkyViewpoint (9080, TID 0, angle 0) at EYE,
  height EYE_Z 512, makes every sky surface in the map show the view from there; the room's own sky shows the cube
  skybox, so the actors in the room draw over the sky at any distance (and in depth with each other). Everything in
  it must stay inside its lines (the sky drawn there hides what is past them). Room lines `dontdraw`, sectors
  user_nospawn; the room sector has a sky ceiling, so SurvDayNight tints it like the canyon (and flashes it).
  `SurvSkyRoof` (20117, facility.zs) stands ROOF_DIST 2000 north of the eye, facing it (angle 270), eave on the
  horizon, UDMF scalex ROOF_SCALE 3.2 / scaley twice that (ROOF_STRETCH 2: evenly scaled its ridge could never look
  steeper than the 51-degree slope and would hide behind the real roof, 37 degrees up from the canyon; now ~59).
  It spawns its parts (night copy for the glazing) and a `SurvSkyPortal` above itself at model-space (0, arg0
  PORTAL_D 1270, arg1 PORTAL_Z 2900 over the eave = 1200 over the ridge) times its scale (~72 degrees up from the
  eye), handing it its scale. The portal spawns
  `SurvSkyPortalLayer`s, sizes in roof model units x scale: flat sprites (+FLATSPRITE, +BRIGHT) lying in its plane,
  each turning (angle += turn per tic): SVVX A main swirl (radius 1300), B fine filaments (1180, faster), C
  throbbing core glow (additive), D the dark cloud ring (1750, translucent, a little below). Lightning: every
  STRIKE_MIN..STRIKE_MAX (3-10 s, first ~4 s in; a third of the time a second bolt right after; the opening cutscene also calls
  `SurvSkyPortal.StrikeNow` as it looks up: SurvIntro.LIGHTNING_TIC) a
  `SurvLightningBolt` (SVLZ A-D, random, mirrored, BOLT_THIN wide; additive billboard) reaches from the portal's
  plane down to the eave over a random spot of the roof (BOLT_HW x BOLT_D0..D1), so the roof hides it below where
  it hits; flickering through FLICKER, with a `SurvLightningGlow` (SVLZ E) at its top; each tic it raises
  `SurvDayNight.flash`, which pushes the outdoor sector colour toward FLASH_R / G / B (ApplyLight runs every tic
  while it lasts, halving it), and thunder (surv/thunder, ATTN_NONE, random volume) follows THUNDER_MIN..MAX tics
  later (no sound of the strike itself). Images by tools/make/make_sky_portal.py (numpy + scipy, seconds; sprites/sky_portal/, sprites/lightning/).
  Move or resize it: edit ROOF_* / PORTAL_* / ROOM there, then rerun make_facility_sky.py (the clouds follow
  PORTAL_DIR) and build_canyon.py.
- Skybox, unused for now (kept for later): tools/make/make_skybox.py (~1 min) ray-casts cube faces SVKD* (day) /
  SVKN* (night) continuing the old tiered facility (CANYON had it in map geometry before the model; its
  constants are OLD_* in make_skybox.py): more tiers rising north, blocks sprawling east/west, stacks.
  GLDEFS defines SVSKYD / SVSKYN; a map with Sky1 = "SVSKYD" gets it, with the night swap.
- LOBBY "Reception" (cluster 1; has a navmesh: rerun tools/navmesh/build_navmesh.js after build_lobby.py): built on a 16-unit cell grid (CELL) of region letters (build_lobby.py:
  `region_at`, `REGIONS`, `build_things`); boundaries become merged lines split at T-junctions.
  Vestibule (player start) whose south wall holds the facility's front door: the same
  `SurvBlastDoor` as CANYON (128x128, facing in, slab flush with the wall); behind it a short hall
  ("H") ends in a walk-over Teleport_NewMap (special 74, CANYON = LevelNum 100 (build_lobby CANYON_LEVELNUM; 1-32 belong to Doom II's MAPxx), start 1) line into
  "O". Teleport_NewMap only fires when crossed from the line's front side, so the generator
  makes H the front.
- Map-change lines in hub maps must be `repeatspecial`: a walk-over line clears its special after
  firing once, and the hub keeps that, so going back the way you came would do nothing. Vestibule -> 1280x896 lobby (pillars, flat
  CEIL3_5 ceiling with SurvLobbyLight fixtures at PANELS, two shot-up / flickering) with seating groups, coffee tables, plants ->
  14-segment front desk on an 8-unit staff platform, the seated marine NPC (SEATED_MARINE, (-112, 516)) on the floor against its front; two dead reception staff on the
  platform behind the desk (a searchable man, SurvScientistCorpse, at (-200, 724); a woman, SurvDeadFemaleScientist, at (168, 716)).
  The break room has two more: a searchable woman (SurvFemaleScientistCorpse) by the fridge and a man by the sink. Behind the desk, in the lobby's north wall, an
  EMPLOYEES ONLY swing door (KITCHEN_DOOR, the restroom door again, line id 3; its doorway is D/G too)
  opens on the staff break room ("K", KITCHEN_X / KITCHEN_S..KITCHEN_N, `kitchen_things()`): counter run
  along the north wall with a sink, two searchable cupboards and the microwave, the fridge in the
  north-east corner, a table with four chairs. LOBBY has no exit forward any more (the old back
  corridor and its Exit_Normal line are gone). West of the elevator hallway, a locked steel swing door
  (MECH_DOOR, line id 4, arg1 LOCKED | STEEL, doorway regions "W" / "Z") with a MECHANICAL sign leads to
  the mechanical / janitor room ("U", dark, shot-up flickering lights, `mech_things()`): a strip behind the lobby's north
  wall (MECH_X, MECH_S..MECH_N) plus a bigger block past the lobby's west wall (MECH_WEST; the grid's X0
  is -896 for it) holding the sparking elevator brake unit (SurvGenerator) and a ready-placed crafting table (-787, 944, back to the south wall);
  lockers, janitor shelf, cart (-704, 1156, clear of the strip) with the mop bucket beside it (-700, 1120), wet floor sign. The door is locked (MECH_DOOR_LOCKED; False opens it for testing): the way in is the ventilation duct
  (region "X", floor 16 / ceiling 48 = crouch, SVDUCT / SVDUCTF): from the lobby's west wall (x -640, y
  DUCT_LOBBY 752-800) west to the column DUCT_COL (x -960..-912), north, east through the room's west wall
  (x -880, y DUCT_MECH 992-1040). The lobby end stands open (not in VENT_IDS: not blocking) with a SurvFallenVentCover on the floor
  in front and a searchable dead marine + blood beside it (hints); the mechanical room's end has a breakable
  SurvVentCover. The opening lines are dontpegtop + dontpegbottom so the
  wall strips above / below line up with the room's wall; every two-sided line between different ceiling
  heights (doorways, hallway openings) is dontpegtop too, so the SVLOBBY panels above it continue the wall's
  (walls draw from the ceiling down; an upper texture would otherwise start at the opening's top). X0 is -976 for the duct. Things are (x, y, angle, type, arg0[, height or None[, arg1]]); `chair_row` gives the
  seat at the row's right end (seen from the front) arg0 1.
  Off the lobby's north wall, either side of the desk (signs above): left hallway ("Y") -> elevator hall
  ("E", red emergency light via SECTOR_EXTRA lightcolor) with six elevators in 64x32 alcoves ("A"); the
  north one at ELEV_CAR_X (-384) works: its alcove opens (line ELEV_CAR_ID 7) onto a 64x64 car ("C", dark
  until the doors open) with the floor buttons on its east wall,
  right hallway ("J") -> restroom hall ("R") -> men's ("M") and women's ("N", its light flickers) rooms through
  96-high doorways split in half ("D" hall side, "G" room side); the D/G line is the swing door's
  blocking line (UDMF `id` from DOOR_IDS, looked up by x). Every DOOR_IDS door needs its own
  SurvSwingDoor thing, placed once (restroom_things places only the restroom ones). Both side hallways are 80 wide (ELEV_HALL_X / REST_HALL_X), regions of their own lit like the lobby (160, no tint) so the carpet runs on without a seam. Each restroom: three stalls on the north wall (`stalls()`; toilets only in
  the ones that can be entered), sinks + mirrors on a side wall. Stall collision = STALL_LINES:
  blocking two-sided lines with the room's sector on both sides, no textures, ending 1 unit short
  of the walls (no T-junctions).
- BASEMENT01 "Parking Garage" (cluster 1, LevelNum 102; has a navmesh: rerun tools/navmesh/build_navmesh.js after build_basement01.py): level B1 under the lobby (tools/build/build_basement01.py, the lobby's
  16-unit region grid; things as there). LOBBY's elevator B1 brings the player down into the car (player start 0, ELEV_CAR_X
  -80 behind the hall's north wall; its doors open by themselves); floor 1 goes back up (LOBBY player start 2, in its car).
  The hall ("E", floor 8, SVPKORA orange walls, the plain garage concrete SVPKBASE underfoot like its alcoves and the landing, four elevators: notice / pried / shut) opens onto a raised landing ("P", 8
  high, yellow SurvRailings on its edge, blocking P/L lines; the gap LANDING_GAP leads onto the crosswalk "X"), two pay
  stations, the view south over the plaza. West of it the garage office ("O" behind a
  SurvSwingDoor, line id 1, from the aisle; back office "M"), with WINDOWS onto the garage: two in its front wall
  (onto the aisle) and one in its west wall (onto the west deck), sill 40 / head 88, each the wall's two cells as "V" (garage side) /
  "U" (office side), every line blocking; the pane is the V/U line's mid texture (SVPKGLS dusty, SVPKGLC cracked round a bullet
  hole; translucent, GLASS_ALPHA 0.55; None = shot out, broken glass on the floor). The drive aisle ("L", y 0..192, painted walkway strips "W")
  runs from x -1440 to 1440: the plaza between DECK_W / DECK_E, a parking deck either side. Stall rows ("T", SVPKSTL:
  96 x 192 tile, bay line on x = 0, world-aligned, so rows start on multiples of 192 and bays on 96) north and south of
  it, orange columns ("|" cells, SOLID texture) at the rows' front edges, parked cars (SurvParkedCar) in about half the bays (fixed
  seed). Straight south the vehicle exit: ramp "R" rising 64 (Plane_Align, special 181 on its line with "Q", both floor and
  ceiling) to "Q" and its roller shutter (SVPKSHT, SurvJammedShutter); both floors turned 90 (SECTOR_EXTRA rotationfloor) so the
  concrete's tyre marks run with the ramp. Tube lights along the aisle and rows (some
  From the aisle's east end (x 1440) a curved,
  enclosed ramp tunnel (`tunnel_sections()`) runs east TUNNEL_STRAIGHT, turns 180 degrees clockwise (centreline radius TUNNEL_R
  480 about (1568, TUNNEL_CY -384), 192 wide, TUNNEL_ARC_STEPS 36) and comes back west into the lower deck B2, LEVEL2_DROP 192
  lower: aisle "l" (LANE2, y -960..-768) and stall rows "t" (ROWS2_N / ROWS2_S) from x -1440 to 1440, columns COLUMNS2, cars,
  darker lights, the marines' last stand at its west end; no office or elevators. The tunnel is off the grid: each stretch
  is two three-sided sectors whose vertices carry UDMF zfloor / zceiling (the engine slopes a triangle through them), so it
  descends smoothly; they all have heightfloor -192 / heightceiling 128, which only anchors the wall texture (one-sided walls
  hang from it), so the panel joints run on unbroken; user_nospawn. Its dashed centre line is geometry (`tunnel_slices()`): every stretch is
  three strips (the middle one TUNNEL_LINE_HW x 2 = 4 wide), cut again at each dash's ends (about TUNNEL_DASH 96 per dash + gap,
  stretched to a whole number, a dash centred on both ends to meet the aisles' lines), the dashes' floor SVPKLIN (white paint
  all over). `join()` opens the grid's end walls onto it, cut where the strips meet them.
  flickering, some dead), dead marines, gore and pickups. Garage ceilings 128 (SVPKCEI: every ceiling of the garage, both decks, ramps, tunnel and power room); waves.txt
  BASEMENT01 3 / 0 / 15 s (as LOBBY).
  The power room (`power_region()`, `power_things()`, POWER_*): across the lower aisle from the stairs' bottom door, a third
  steel door (line id POWER_DOOR_ID 4, doorway "d3" / "g3", door line y -1136, a POWER sign in front) in a shell in the lower
  south row; a landing "p0" and 8 steps "p1".."p8" down 96 to the room "N" (POWER_ROOM x 736..1376, y -1744..-1328, floor
  -288, ceiling -64). Two chain-link cages "F" (POWER_CAGES, user_nospawn) of three SurvPowerGenerators each either side of
  the aisle the stairs come down (POWER_GEN_STATES: one running, one smoking, two sparking, two stopped; the room dark:
  light 72, its tubes small (POWER_LAMP 150, arg2: tube() takes a size too), two off and one flickering): the N/F lines block (SurvFence models on them, counter-clockwise, one RESTRICTED panel
  a cage, a SurvElectricalBox against the south wall at the aisle's end), their gates "Ng" / "F" (ids 5 / 6, POWER_GATE at the cages' north end) are SurvSwingDoors with arg1 FENCE.
  The marines' last stand is in there too (dead marines, a searchable corpse, organ piles, blood, brains in the aisle, both
  cages and the north end), kept off the generators, fences, gates, floor conduits and the foot of the stairs.
  The bays in front of its door (STAIR_CLEAR) have no cars either. Y0 is -1776 for it.
  Stairs between the decks (`stair_region()`, `stair_things()`, STAIR_*): a stairwell stands in the upper south row (walls
  STAIR_SHELL x 1008..1104, its front face y -144) with a steel SurvSwingDoor (line id STAIR_DOOR_ID 2, doorway "d" / "g", door
  line y -160, pushed from the garage) and a STAIRS sign (SurvHangingSign 6) hanging in front, bollards either side; inside
  a top landing "S0", 8 steps, a mid landing, 8 steps (12 high, 16 deep: regions "S1".."S16", risers SVSTEP, ceiling STAIR_CEIL
  over each, user_nospawn) and a bottom landing, then a second steel door (line id STAIR_BOTTOM_ID 3, doorway "g2" / "d2",
  door line y -592, pushed from the lower deck) in a shell standing in the lower north row (y -608..-576) like the top one,
  a STAIRS ^ sign (SurvHangingSign 7) in front of it. One flat ceiling per flight (STAIR_CEIL over the top landing, 96 lower from
  the mid landing on) and every stairwell wall's offsety = (STAIR_WALL_TOP - its ceiling) % 128, so SVPKWHT runs on across the
  steps; SurvStairRails down both walls of each flight (on the upper step at the flight's middle); the steps carry UDMF user_noseam, so SurvDayNight.SeamGlow gives their floors no glow (no contact shadow per step).
  The bays in front of it, above and below (STAIR_CLEAR x 976..1136), are plain concrete ("k" / "k2") and get no cars. Its
  lamps are small (STAIR_LAMP radius 112, the SurvCeilingLight arg2: things take an 8th value = arg2). BASEMENT01 places no
  SurvAmbience (the garage hum is off).
- OFFICE "Offices" (cluster 1, LevelNum 103; has a navmesh: rerun tools/navmesh/build_navmesh.js after build_office.py): floor 2 over the lobby (tools/build/build_office.py, the same region grid, in 8-unit cells; things as
  there). LOBBY's elevator floor 2 brings the player up into the car (player start 0,
  ELEV_CAR_Y 1024, line id 7); B1 and 1 go back down. The car opens onto the elevator hall ("E", four elevators in its west wall, blue SVOFBLU
  walls), whose wide opening ("B", glass either side) leads south into the open plan ("L" polished concrete, "K" carpet):
  cubicles of SurvCubiclePanels on the west side (`cubicle_things`; no column in front of their middle walkway), long bench desks on the east (`bench_things`), columns, a
  lounge by the windows. Along the north wall, either side of the hall, four rooms ("o", ROOMS: two offices, a meeting room, a corner
  office) behind glass walls: one-cell lines with SVOFGLS / SVOFGLC (cracked) / SVOFGLT (transom) as blocking mid textures, and
  glass SurvSwingDoors (ids 1-4, arg1 GLASS 8).
  The hall's north wall (y 1216) has glass double doors that never open: two SurvSwingDoors (line id BLOCKED_ID 6, GLASS | BLOCKED,
  hinged on either side: one faces 270, the other 90) in a recess "n", and behind them a shallow space "p" (160 x 16, user_nospawn)
  where wood planks board the doorway up from the other side, floor to ceiling: one model, SurvDoorPlanks (props_exact.py
  door_planks, surface plank_rough), a second row of boards behind the first covering its gaps, so nothing shows through.
  In the open plan's west wall, at the end of the cubicles' middle walkway: the security room ("s", SECURE, user_nospawn; `security_things()`),
  its doorway "d" / "g" (KEY_DOOR y 424..488, centred on the walkway's y 456, line id 5), a locked steel SurvSwingDoor and a SurvKeyReader beside it. Its card
  is Jane's: she gives it once the power is on (dialogue.txt node "power"). The room is the stairwell up to ATRIUM (ceiling STAIR_CEIL 320, SVPKWHT concrete, nothing else in it):
  16 steps of 12 x 16 (regions "S0".."S16", `stair_at`, user_noseam), flight 1 west along the north wall (from x STAIR_FOOT), the corner landing "S8",
  flight 2 south along the west wall, the top landing "S16"; their open side to the room is blocking lines with SurvStairRail railings on them (arg0 3 /
  4), handrails on the walls (arg0 1). In the top landing's south wall a 16-deep recess "e" (from STAIR_DOOR) with a SurvTravelDoor at its back: using
  it loads ATRIUM at its player start 1 (STAIR_START); OFFICE's own player start 1 is on the top landing, facing down the stairs.
  Every region edge must be a multiple of CELL 8 (region_at tests cell centres: anything else shifts the opening by half a cell).
  The whole south side is the facility's glazed roof slope as CANYON shows it: from a sill 24 high the windows lean in over the
  room up to the 160 ceiling (WINDOW_RUN 112 in, WINDOW_RISE 136 up; the same numbers in props_exact.py), where a white head beam closes them against it. The strip under them
  ("v", and the sill "w") has a sky ceiling sloped just behind the SurvOfficeWindow models by UDMF ceilingplane_a/b/c/d: give the
  plane at unit length, since the engine normalizes a, b, c but not d.
  The view: a 3D skybox (`sky_room()`, SKY_AT) rebuilt from build_canyon's own polygons (canyon floor, cliffs, parking lot, trucks),
  SkyViewpoint at the height of the facility's windows. Its own sky is SVSKYF (night swap as in CANYON). Dead staff and marines,
  gore and pickups; no creatures placed; waves 3 / 0 / 15 s. Jane (SurvJane) at the whiteboard in the middle of the open plan.
- ATRIUM "Research Atrium" (cluster 1, LevelNum 104; has a navmesh: rerun tools/navmesh/build_navmesh.js ATRIUM after building it): floor 3, the
  inside of the facility's glazed slope as CANYON shows it. tools/build/build_atrium.py = the geometry, build_atrium_things.py = everything in
  it (its check() names solids standing in walls, in the air, in each other or in a doorway: keep it silent); `--plan FILE.png` (ComfyUI's
  Python) draws the four storeys. Reached by OFFICE's stairwell: its SurvTravelDoor brings the player to player start 1, in front of the door
  back (a SurvTravelDoor in a 16-deep recess "stairdoor" in the west wall, STAIR_DOOR y 140..204). Once its arrival
  cutscene has played, the elevator comes here too: it is the same one as on B1-2, floor 3 = the ground floor, player start 0 in its car.
  The storeys above (floors 4-6) have the same alcoves (one sector each up to SHAFT_TOP, a solid block between storeys) but no car: their
  doors are all broken (build_atrium_things BROKEN_DOORS) and their call panels smashed; elevator_fronts() keeps the floor in front of
  them clear. Storey 2's rooms are all locked: each doorway (KEYDOOR_W x KEYDOOR_H, eight of them)
  has a glass SurvSwingDoor (LOCKED | GLASS | POSTS, numbers 10-17) and a SurvKeyReader on its right (arg2 = it stands that far off the
  wall, drawn back against it: the engine pushes an actor overlapping a 3D-floor wall under it) that takes Jane's SurvSecurityCard
  (build_atrium front "keydoor", reader_side; build_atrium_things key_doors()). Storey 2 (floor 5, SECURITY_LEVEL) is the security offices: every room carpeted, no lab gear; KINDS ("w"/"e"/"n", 2) =
  security_office (desk rows with monitors, a CCTV bank of SurvMonitorWalls with SurvSecurityConsoles, filing, lockers), armory (lockers,
  supply boxes), interview, records (filing cabinet rows, bookshelves, copier) and control_room (the middle north room round the elevators:
  CCTV banks and consoles either side, desks by its doors, the SurvVaultTerminal in its middle); thinned() leaves those rooms whole (security_floor). A hall 2560 wide, 1280 high: the
  whole south side is the slope (RUN / RISE, bands of glass, two ribs: SurvAtriumGlazing over a sloped sky ceiling), round it three storeys of
  galleries (LEVELS, STOREY 256, SLAB 32; EDGE = each one's curve) with white fascias and glass parapets, joined by three curved flights
  (CURVED) and a straight one (STRAIGHT) and a bridge (storey 2). Rooms
  (ROOMS: laboratories, offices) behind glass fronts on every storey, except the ground floor's three east rooms (VAULT_ROOMS): solid white
  fronts (and south end), each with a round SurvVaultDoor in the middle (a VAULT_W x VAULT_H opening; shut, they cut the rooms off the navmesh). Outside the rooms there is no furniture or equipment at all: bare()
  takes every PROPS thing out of ground() and galleries() (the hall's floor, the galleries / walkways round the stairs, the terraces), except
  the specimen dais in the middle (robot arm, tanks, Willard, the sun lamp); pickups stay. The middle east vault room holds the
  rift's gate (see "The rift") and player start 2 (the generators still roll for
  what they took out, so the rest stays the same).
  ATRIUM is the players' base hub (room to build): build_things ends with thinned(), which keeps only KEEP_SHARE 0.4 of each THINNED
  kind of furniture / equipment in the rooms (random, THIN_SEED; what stood on a removed bench / desk goes too; the dais group stays whole).
  ~880 -> 270 props: the worst top-floor view was 13.9 ms a frame, 10.8 ms at 354 props (measured 2026-12-21; each model actor costs
  its own draw, whatever its triangles).
  Outside is OFFICE's 3D skybox, seen from higher up.
  How it is made: every storey, step and parapet is a solid 3D floor (Block; one control sector per different block, east of x 2048). The plan
  is shapes painted over each other (shape / STOREYS), cut against each other (arrange) and merged by label (column_at: base + blocks).
  Sectors: user_skylit 0-100 = an indoor ceiling's sector that takes that share of the outdoor colour (daynight.zs), user_daylight as in OFFICE.
  MAPINFO `LightMode = 0`: sector light doesn't darken with distance (the far side went black). Lamps are the frame time here (74 real lights
  doubled it; ~19 ms at worst now): only one fixture a room casts light, the others have arg3 -1 (see SurvCeilingLight arg3).
  Navmesh: the generator can't see 3D floors, so the builder writes tools/navmesh/ATRIUM.boxes.json, which build_navmesh.js takes in
  place of the map's floors and walls (agent radius CURVED_RADIUS 24 there). All storeys must come out as one group (the first; the locked vault rooms and security rooms are groups of
  their own: ~1165 nodes in 14 groups).
  On SurvFacilityPower's GRID_MAPS (dark until the basement's generators run). Waves 3 / 0 / 15 s; waves.zs StoreyAt picks the player's storey
  SAME_STOREY of the time, portals and aftermath.zs decals know storeys. Willard (SurvWillard) in front of the tanks, a SurvSunLamp (on) right behind him with its cable to a floor socket: the hall
  keeps its day light at night and no creature comes out in it near the dais. No bodies or gore anywhere (build_atrium_things GORE), and no blood on its walls (SurvAftermath.NoGore: gunfire only).
- TEST_BED "Outpost Delta" (cluster 1, hub): the vertical-slice base. A wrench (SurvWrench, 20021), a nail board (SurvNailBoard, 20115), a pistol (SurvPistol, 20095) and a clip lie
  just east of the player start, for testing. Breakable wall pipe runs
  (SurvWallPipe, TEST_BED only): corridor north and south walls, storage north wall.

## The rift (the alternate facility; being built)
The design (the user's, 2026-12-23): behind one of ATRIUM's vault doors, a large standing portal (the monster portal's look,
bigger). Each time a player goes through it they come out in an alternate-reality version of the facility: a randomly
pieced-together section with a random objective, then back out. It is much grimier and dirtier than the facility, as if
abandoned for many, many years; darker overall, with the same red emergency lighting but sparser. The clock there is always
frozen at midnight; hunger, thirst and stamina work as everywhere. Monsters don't come in waves: they are placed around the map
like an ordinary FPS level's. Breakable / craftable prop rules are the same. One objective: "Collect [1 or many] specimens before
escaping". Later (2026-12-23): each run has one theme (lab or basement for now), picked at random as the player goes
through, and its map is built only from that theme's templates, textures and props; and more light everywhere. Then an office
theme, 8 room templates per theme, more varied geometry and some larger rooms; then 16 per theme, varied in size and shape.
- Themes: every map has one, in its name (RIFT + LAB / BAS / OFF / SEC + a digit; SurvRift.ThemeOf). SurvRiftState.PickMap picks a theme
  at random (each as likely), then one of its maps (not the last one). build_rift.py MAPS = name -> (seed, theme); each
  template has `theme lab|basement|office|security` (bare corridors and the arrival: all three); THEMES[theme][room type] = its textures, LAMPS[theme]
  what hangs at L (lab SurvCeilingLight, basement SurvTubeLight, office SurvLobbyLight, security SurvTubeLight). Each theme has 16 room templates + its exit
  room, two or three of them large (about 700-850 units a side, `max 1`). Lab rooms: benches (a microscope / centrifuge on some: key option
  `top`, the height TOP_AT per base prop: bench 34, desk 26; TOP_FACING = tops that face the base's way, the monitor), containment,
  server room, atrium, exam room, robotics lab, chemical store, lab wing (large, U-shaped), exit_vault (lab gear).
  Basement: parking deck, parking aisle (parked cars, ARG1 = their paint; pay stations, bollards), generator room (SurvPowerGenerators
  in a sunken bay, the electrical cabinet, wall pipes: ON_WALL puts a pipe's back on the wall), maintenance, pump room, storage,
  loading dock, underground lot (large), exit_garage (crates, barrels; SurvWorkLamps give extra light). Office: office suite (desks,
  some with a desk monitor), cubicle farm, break room, open plan (large), reception lobby (large: reception counter, lobby chairs,
  coffee tables), executive suite, conference room, records room (filing cabinets, bookshelves), exit_office.
  The second eight of each theme are there for shape and size. Lab: specimen rotunda (octagon), sample closet (tiny), observation gallery
  (long, two bays), clean cross, server loop (ring), isolation cells (a hall between eight cells), terrace lab (stepped side), lab hangar
  (large T). Basement: boiler rotunda (octagon), tool closet (tiny), pipe gallery (long), substation (Z), ring garage (large ring), locker
  hall (T), drain cross, crate maze (stepped, inner walls). Office: waiting octagon, copy nook (tiny L), portrait gallery (long, two bays),
  training room (widening fan), mail room (T), planter ring, canteen (large L), call center (H). Car, generator and electrical cabinet destroy
  their blockers / lamps with them (OnDestroy), and KindOf counts SurvBarrel and SurvWallPipe as props, so the director refills them.
  Security (RIFTSEC1-4, the guards' offices): control room, armory, holding cells, interview suite, briefing room, guard lockers, checkpoint,
  evidence store, guard post (tiny), case files, ready room (a plus), security servers (Z), patrol ring, screening hall and two large
  ones, command center (octagon round a sunken pit) and cell block; exit_security. Its CCTV walls: key thing monitor_wall (6 x 1 cells against
  a wall, give its `facing`; ON_WALL + HANGS_AT = its height), with a security_console (4 x 2) in front of them, both facing the operator.
  A new theme: its maps in MAPS + MAPINFO (RIFT<THEME><n>, LevelNum after the last), THEMES / LAMPS entries, templates with its
  `theme`, waves.txt no_waves and build_navmesh.js NAV_MAPS.
- Built: tools/build/build_rift.py builds the pool (MAPS: one fixed seed each; `--seed N` tries
  another, `--rooms N`, `--show` prints the layout), each from its theme's templates in tools/build/rift_rooms.txt (its format is at its
  top: ASCII grids of 16-unit cells, `key` lines naming THINGS, connectors = 4-cell runs of D on any outside edge; the generator turns
  and mirrors them). Rooms come in any closed shape (L, T, stepped corners, partitions and free-standing walls inside: "#"), with
  raised ("^", +16) and sunken ("_", -16) floor areas (things and spots drawn on one stand on it: floor_kind), `ceiling a|b` = one
  height picked per room; 75 templates (16 rooms + 1 exit per theme, 6 corridors and the arrival) of roughly 160-850 units a side, props sparse.
  A map holds ROOMS (8) rooms, so MAPS' seeds are picked to make a theme's four maps use all 16 templates between them, none twice in a map:
  pick new seeds after adding a template or changing one's outline. Leave 3 clear cells (48) for monsters: their navmesh closes narrower gaps a player still fits. walk_check prints a "check:" line for any
  doorway or spot a player (32 wide) can't walk to past the props: keep it silent too.
  Doorways stay clear: door_zones = each joined doorway's width + DOOR_SIDE (1) cell either side, DOOR_CLEAR (5) cells deep
  into the room (a swing door's leaf sweeps 64); a prop touching one is left out at build time, and no template draws one there
  (in any turn or mirror); walk_check starts in the doorway itself. check_doorways: no column ("o") anywhere in a
  connector's zone and no wall straight in front of it (a column there left a gap a player only just fit through, and a swing
  door's leaf swings through it). map_walk_check walks the whole built map from player start 0 (walls, columns, every prop
  box, steps up to 24, 56 of headroom) and names any doorway, specimen / exit / pickup spot it can't reach. Layout: the arrival room, rooms and corridors grown connector to connector (SPINE, CORRIDOR_AFTER_*) up to
  ROOMS rooms, the exit room off the deepest one, connectors meeting by chance joined (LOOP_CHANCE), dead-end corridors pruned;
  at least SPECIMEN_MIN specimen spots or it is made again. Rooms meet wall to wall: doorways 32 deep, 64 wide, 96 high; DOOR_CHANCE
  of them get a SurvSwingDoor (line id on the line between the rooms, STEEL_CHANCE steel). Each room is its own sectors (light DARK
  80-96, LIT_SHARE (0.85) of the rooms LIT 120-144 with their lamps lit at all their L spots (one every 8-10 cells), FLICKER (0.25)
  of those shot up; every dark room gets one flickering lamp (DARK_LAMP 1). The red tint is daynight.zs's indoor night, which in
  the rift stops at RIFT_NIGHT 0.55 (IndoorNight / NightFor: sectors and lamps), so the rooms' colours still show). Things from the grids: props by key (one per 4-connected block, in its middle, facing away from the nearest wall,
  the long side's on a corner), monsters at m spots by depth (MONSTER_CHANCE, tier 1 by the arrival .. 3 deepest; a smaller one if
  the picked one doesn't fit, else none), random pickups at i (ITEMS), SurvRiftSpots at S / X, player starts 0 and 1 at P facing
  away from R, where a SurvPortal stands open. A fit check prints "check:" lines for any prop or monster in a wall or another:
  keep it silent (draw footprints at least the prop's size: THINGS has each one's radius / half width). Then rerun
  `node tools/navmesh/build_navmesh.js RIFTLAB1 RIFTLAB2 RIFTLAB3 RIFTLAB4 RIFTBAS1 RIFTBAS2 RIFTBAS3 RIFTBAS4 RIFTOFF1 RIFTOFF2 RIFTOFF3 RIFTOFF4 RIFTSEC1 RIFTSEC2 RIFTSEC3 RIFTSEC4`.
- Our monsters got editor numbers for it: 20221 shambler, 20222 limper, 20223 stalker, 20224 bloater, 20225 charger, 20226 spider
  (the hound 20149 and vulture 20159 had theirs). waves.txt `no_waves` the sixteen rift maps. MAPINFO: LevelNum 110-125, cluster 1 (leaving
  the hub cluster would throw away its saved state), no music.
- Textures: the rift's own grimy set, gen_textures.py SVRF* (textures/rift/, GRIM prompt suffix: abandoned for decades, mould,
  water stains, peeling paint, rust; darker tones): walls SVRFWAL1 (peeling painted concrete), SVRFWAL2 (rotten office plaster),
  SVRFLAB (yellowed lab cladding), SVRFTILW (cracked washroom tiles), SVRFPLT (rusted riveted plates), SVRFCON (dark mouldy concrete);
  floors SVRFFLR (dusty concrete), SVRFCAR (rotten carpet), SVRFLAF (peeling lab vinyl), SVRFTILF (broken floor tiles), SVRFGRT (rusted
  tread plate); ceilings SVRFCEI1 (stained ceiling tiles), SVRFCEI2 (mouldy concrete); the lab's SVRFLCE (lab ceiling panels, a dead light
  panel), SVRFCLN (stained cleanroom steel with a hazard trim, hung from the floor: build_rift PAINTED); the basement's SVRFPKW
  (garage wall, faded orange lower band, PAINTED), SVRFPKC (column with hazard stripes), SVRFPKF (oil-stained garage floor), SVRFPKH
  (faded yellow hatching); the office's SVRFWPP (peeling pinstripe wallpaper), SVRFWDP (rotten wood veneer panels); the security theme's SVRFSCW (navy lower half,
  PAINTED), SVRFARM (rusty steel plates), SVRFCEL (green painted cell blocks), SVRFFOM (padded interview walls), SVRFSCF (studded rubber floor),
  SVRFSCC (perforated metal ceiling); the office's with
  SVRFWAL1 / 2, SVRFCAR, SVRFFLR, SVRFCEI1 / 2, SVRFTILW / F. THEMES (build_rift.py) gives each theme's room types their floor / second floor / ceiling / wall / column; make_materials.py PROFILES SVRF* (rough, nothing shines but the rust's metal).
- The run director (SurvRiftDirector, rift.zs): on a rift map's load (not a save) for a new run (SurvRiftMap.filledRun !=
  SurvRiftState.runs): on the map's first load SurvRiftMap.Record() takes every monster, floor pickup and prop (KindOf: SurvProp
  but not SurvDeadFixture, SurvContainer) the map placed into the blueprint and destroys them; every run then Clear()s (what
  the last run spawned, every monster, every ownerless pickup: broken props' scrap and anything dropped, acid puddles, the home
  gate) and Fill()s from the blueprint: monsters each kept MONSTER_KEEP (+ MONSTER_SKILL per skill step) and re-picked from
  waves.txt by their tier (PickWaveMonster(tier - 1); one that doesn't fit the spot: the map's own), pickups re-rolled from
  loot.txt `rift_floor` (with "none"), props as placed (whole, containers unsearched). The hub keeps the maps, so this is what
  resets them. Destroyed props must take their helper actors with them (OnDestroy: wide props' blockers, the tank's glass).
- The objective (only one so far, SurvRiftState.OBJ_SPECIMENS): `need` 1-4 (NEED_WEIGHTS, at most the map's SPECIMEN spots)
  SurvSpecimens on random SPECIMEN spots; objectives.txt `rift_specimens` (Reset and given anew each run, {specimens} / {got}
  filled in by SurvObjectives.SetVar); progress = specimens the players carry minus what they carried as the run began
  (`baseline`), checked every CHECK_TICS; all found = the objective is done (OpenExit). Willard's run (SurvRiftDirector.WantsSpecimen:
  `willard_specimen` given, not done, and no specimen carried): exactly one specimen, and the home gate only opens once it is found. Any other run, FOR TESTING, until the objectives are
  developed further: the home SurvRiftGate stands open at the EXIT spot from the run's start (SurvRiftDirector.SpawnExit, from
  StartObjective), so the map can be left at once. Back out of the rift, the run ends (`active` false). The specimens are kept; Willard takes the first, nothing uses the others yet.
- A gate's portal (`look`) is destroyed with it (OnDestroy): a new run's Clear() takes the last home gate away,
  and its portal had stayed standing at the exit spot, a way out that did nothing.
- The gate: ATRIUM's middle east vault room (build_atrium_things rift_gate, KINDS ("e", 0)[1]: nothing else in it) has the
  SurvRiftGate at its back and player start 2 in front of it, facing the vault door (just past the leaf's swing). The vault doors
  open only once the security terminal has unlocked them (objective `vault_doors`), so the rift is reached late. Through it: a map of the pool (never the same one twice running),
  at its arrival.
- The clock: while a rift map is loaded SurvClock.TotalSeconds() reads midnight (SurvRift.FrozenSeconds: the coming midnight
  from noon on, the one just gone before) and SurvDayNight doesn't advance elapsedTics, so no time passes outside during a run;
  back in ATRIUM it goes on from where it was. Hunger, thirst and stamina run as anywhere.
- Still to come: more objectives, a use for the other specimens. Coming back to ATRIUM at night brings
  its first wave at once, as entering any map at night does (and the clock stood still in the rift).

## Exit switch
- TEST_BED has an exit room east of the courtyard (EXITDOOR door) with a `SurvExitSwitch` (ednum 20006).
- It starts broken (sparks). Using it with a Switch Assembly (`SurvSwitchPart`, learned by using the broken switch, recipe:
  3 Metal Scrap, 4 Wiring, 1 Chemicals) repairs it; using it again calls `level.ExitLevel`, which
  follows the map's `Next`. Wiring (`SurvWiring`, ednum 20019) is only crafted: 1 Plastic Scrap + 1
  Electronic Scrap (made anywhere).
- TEST_BED `Next = "EndTitle"`: leaving shows cluster 1's ExitText, then the title. Point Next at
  the next map deeper in when there is one (the switch actor works in any map). The ExitText
  was written for LOBBY's elevator, whose floor 2 used to end the game; it now leads to OFFICE, so only this switch shows it.

## Aftermath (the battle at the facility)
- `SurvAftermath` sprays clusters of decals (gunfire chips, blood, imp/rocket/plasma/caco scorches)
  on every solid wall when a map is first entered; density = `CLUSTERS_PER_256`. Any new map gets it.
- `SurvDead*` (ednums 20030-20040) spawn the real monster frozen on its last death/gib frame:
  no kill count, not solid or shootable, not raisable by Arch-viles (`bCorpse` cleared). No map places
  them any more (monsters, dead or alive, leave at dawn, so a body lying there by day would contradict
  that); the classes and ednums stay. The aftermath is dead marines, gore and decals.
- Portal sprites (SVPV upright, SVPF the round disc for floors and ceilings, A-X each; sprites/portal/; the monsters' portals and
  the rift's gates): tools/make/make_portal.py (numpy + scipy, ~30 s; `--sheet FILE` = contact sheet only; `--pictures` draws its two sources again,
  Z-Image Turbo: references/portal/swirl/streaks.png and dust.png, git-ignored). Only the pictures' brightness is used, coloured by
  make_sky_portal's RAMP; the swirl repeats every 120 degrees (threefold), so 16 frames loop; it turns so that the arms draw inward.
  Real alpha; SVPF has no dark rim (it looked like the shadow of something floating). grAb at the bottom centre (SVPF: 256 px right of its middle, make_portal FLAT_ORIGIN = SurvPortal's: see SortBehind).
  The look follows references/portal/sky_portal.jpg (a stock picture:
  reference only, never a source). import_portal.py (the old fire and hands) is superseded: it would overwrite them.
- Dead marines: SurvDeadMarine / SurvCorpse (SVDM sprites, sprites/dead_marine/): tools/import/import_dead_marine.py (numpy + scipy)
  builds them from references/marine/corpses/photo/<position>_<tone>.png (git-ignored): nine cut-outs made with Z-Image Turbo in
  the local ComfyUI in the seated marine's uniform, bareheaded (only the seated marine wears a beret), seen from ground level.
  Each is image-to-image (denoise 0.75-0.85) over the earlier PixelLab-drawn sprite with its beret painted out, which keeps the
  nine poses; cut out with BiRefNet. Pixel size (PIXEL 0.38 map units, so every SCALES entry is 0.380), sharpening and outline are
  import_seated_marine's (paint, palette); tone() shifts cloth to navy, skin_shine() tames burnt-out skin highlights, SQUASH flattens
  the head- / feet-first bodies a little. No wounds in the pictures: the script adds claw scratches (three parallel slashes)
  and bites (two arcs of tooth punctures, bruised), a little blood running from some (no blood pools), in Freedoom's blood
  colours, at least APART pixels from each other where there is room and never on the face (HEADS). grAb y = the image's bottom
  (the body's lowest row): a sprite reaching below the floor gets lifted and floats. Map builders give each one a variant
  (CANYON marine_variants(): stepping by 4 of 9; TEST_BED corpses the same; LOBBY set by hand). Gibbed marines are
  SurvGibbedMarine (20110, the organ piles below; no map places Doom 10 / 12 any more; CANYON marine_variants() and
  TEST_BED cycle their pile 0-2); pools of blood and flesh are SurvBloodFlesh (20111, SVBF A-C, from the same
  generator), pools of blood SurvBloodPool (20112, SVBP A-C), pools of brains SurvBrains (20113, SVBN A-B). No map
  places any Freedoom gore thing (10, 12, 24, 79, 80, 81) any more; our builders cycle each one's image via arg0.
  The hacked-apart corpse (SurvCorpse's Broken state, SVDG A-C) and the other gore: tools/import/import_gibbed_marine.py (numpy + scipy)
  builds them from references/marine/gore/*.png (git-ignored), cut-outs made with Z-Image Turbo in the local ComfyUI
  (image-to-image, denoise 0.75-0.85, over the first script-drawn sprites; described as film-prop offal seen from floor level, with scraps of
  the marines' navy cloth, vest and steel plate in the piles), in the marines' pixel size (PIXEL 0.38 = SurvCorpse.GIB_SCALE), outline
  and sharpening. SPRITES gives each one's source and width in map units. It draws the blood on the floor itself (pool():
  a thin ragged sliver along the floor line, Freedoom's blood colours). grAb at the bottom. SVBF A-C = scraps of meat and gut,
  SVBN A-B = brains, SVBP A-C = the sliver alone with a wet shine.
- Dead scientists (sprites/dead_scientist/: SVDS A-I bodies, SVDJ A-C organ piles):
  a young male lab scientist in a white lab coat over a grey t-shirt, dark trousers, safety goggles. tools/generate/gen_scientists.py (ComfyUI
  Python; `[names] [--seed --denoise]`) draws each image-to-image (Z-Image Turbo, denoise 0.8) over the marines' nine photo sources
  (same poses: head / feet / side x fair / olive / dark) and the three gore piles (lab coat scraps and goggles in them), cut out with
  BiRefNet (head / feet toward the camera: prompt FLAT, the camera lying on the floor, or the model draws them from above; seeds per
  picture in SEEDS, picked from takes), into references/npc/scientist/corpses/ and gore/ (git-ignored). `import_dead_marine.py --scientist` (48 colours; skin
  SCIENTIST_SKIN: the sources are dimmer than the marines', so less saturation and more value than SKIN_SAT / SKIN_VAL) and
  `import_gibbed_marine.py --scientist` (only the piles, as SVDJ) finish them at the marines' pixel size: SCALES stay 0.380.
  The woman scientist (lab coat over a blue knee-length dress, tights,
  low heels, latex gloves, stethoscope, hair tied back): `gen_scientists.py --female` draws her over the male scientist's finished
  pictures (same poses, tones and flat camera) into references/npc/scientist_female/corpses/, head first and side only (no
  feet-first women: that view looked up the dress; SEEDS_F picked from takes); `import_dead_marine.py --female` -> SVDF A-C head
  first, D-F side (fair / olive / dark), with SHINE off (skin_shine painted flat brown patches beside her coat, gloves and tights).
  The gibbed piles are shared (SVDJ).
- Seated marine (sprites/seated_marine/SVMY A-E, flash SVMQ A-B; SurvSeatedMarine in actors/npc/seated_marine.zs, Scale 0.38, Height 36): tools/import/import_seated_marine.py
  (numpy + scipy) from references/marine/seated/ (git-ignored): floor_rest.png (the marine of seated_a.png with his legs
  repainted as seen from floor level, so seat, hands and heels are all on the ground) and arm_lift / arm_up / arm_aim.png, the earlier picture with
  only the right arm repainted (used above the belt only; floor_rest's legs, polygon LEGS, go over them), made with Z-Image Turbo + its inpainting ControlNet in the local ComfyUI.
  A at rest (pistol held on the floor), B lifted (arm_lift's forearm turned at the elbow), C coming
  up, D aimed, E dead (the head sunk and tilted). Outside the arm all frames take floor_rest.png's pixels; one canvas, one 32-colour palette, tone() shifts cloth
  to navy and the beret to rust, LEG_SQUASH flattens the legs a little. Two claw scratches and two bites (import_dead_marine's
  scratch / bite at the fixed spots WOUNDS, where neither the arm nor the head moves over them), the same in every frame. A seated figure must be drawn from floor level: the sprite stands
  on its lowest pixel and the floor hides anything under it, so one seen from above floats on its boots. If the seated scale changes, change
  SurvMarineFlash's too.
  Without his pistol (he gives it to the player: I-L; F-H, SVMZ and the broken pistol's model SVBZ are from when it burst in his hand, unused now): F / G the pistol in pieces flying off his aimed hand (arm_aim's pistol cut into PIECES,
  thrown FLY_F / FLY_G; kept apart from the speck clean-up), H aimed with an empty hand, I / J / K = C / B / A and L = E with the
  pistol taken out of each source (GUN: a polygon per source picture); SVMZ A-C the burst's sparks (burst_image, grab on the pistol).
- Jane's sprites (sprites/jane/, SVJN A-F idle, G-N walk, O-P hand to hip, Q-T held there, U aim, V the shot (kick), W recovering,
  X-Y reload; SVJR A-H run; 8 rotations; SVJF A-B her muzzle flash): tools/make/make_jane.py (numpy + scipy, under a minute; `--sheet DIR` = contact sheet only;
  `--concept SEED ...` pictures to pick from, `--mesh` the picked ones (CONCEPT_SEED, GUN_SEED) into meshes: ComfyUI's Python) from
  references/npc/jane/models/jane.glb + gun.glb (git-ignored): Z-Image Turbo drew her over the zombies' pose map and the gun over plain
  shapes (gun_plan), TRELLIS.2 made the meshes. make_zombies' thin rig; the gun is fixed to her left hand (GUN_LEN, GRIP, GUN_DOWN);
  SLASHES paints the claw cuts; HIP = where her right wrist rests (z.plant). Shooting (aim(kick), reload(t)): both hands on the gun
  in front of her chest (AIM_SPOT / AIM_POINT plant the left wrist so the barrels are level; on_gun() finds a point along the gun in
  a pose, gun_point from its rest axis; the right hand grips under it at SUPPORT), KICK lifts it for the shot; the reload lowers it
  across her waist (RELOAD_SPOT / _POINT), the right hand coming onto the breech (BREECH). A build prints MUZZLE forward / left / up
  for the shot's frame: copy them into SurvJane's Muzzle (up is already in map units: the sprite's height / 1.2). The flash: `--flash` (ComfyUI's Python) draws references/npc/jane/concept/
  flash.png (FLASH_PROMPT, FLASH_SEED 1: a round head-on burst, picked from takes); every build cuts SVJF from it (flash_frames:
  brightness = alpha, FLASH_PX wide, grab at its middle).
  Walks and runs (Jane, the marine, Willard) are make_jane.gait(), made from where the feet are, not leg angles: over a cycle
  (8 frames, the left foot coming down at p 0) the actor goes stride(speed, tics, height) = its WalkSpeed / RunSpeed x the state's
  tics x 8, so a planted foot moves back under the hips at exactly the actor's speed (no sliding); it rolls onto its toes, lifts,
  swings forward, comes down heel first; the legs are solved to reach the feet (leg(): thigh + knee, the knee bending forward only),
  a leg whose boot heel dips under the floor is lifted. The hips stay on the actor's spot (pose["place"]: such a pose isn't centred
  on its feet, which made the old walks lurch to and fro from frame to frame) and ride a smooth wave (walking: lowest just after a
  foot lands, SETTLE; running: lowest mid-stance, highest in the air). duty = the share of a cycle a foot is down (walk 0.6, run
  0.38: a flight; run frames are drawn at (k + 0.5) / 8, so one per step is in the air). Each script's WALK_SPEED / WALK_TICS /
  RUN_SPEED / RUN_TICS must match its actor's speeds and Walk / Run tics: change them together. draw(more=...) draws the run
  sprites (SVJR / SVNR) with the same palette.
- The marine's sprites (sprites/marine/, SVNM A-Y, the same frame letters as Jane's, O-T = his hand to his chin and rubbing it; SVNR A-H run):
  tools/make/make_marine.py (`--sheet DIR`, `--concept SEED ...`, `--mesh` as make_jane.py) from references/npc/marine/ (git-ignored),
  the other marines' uniform, bareheaded. It uses make_jane's Armed (a figure with a gun fixed to either hand), draw() (poses drawn by
  WORKERS processes, under a minute) and mesh(), with a broader skeleton (RIGS["marine"]). A new armed NPC: the same way.
- Zombie sprites (sprites/zombie/; <n> = A shambler / B limper / C stalker / D bloater / E charger): SVZ<n> A-F idle, G-N walk, O-S attack, T pain, 8 rotations each
  (the charger: O-Q wind-up, R-Y charge, Z pain);
  SVX<n> A-G death, H-O torn apart, one image; SVI<n> A-N (stalker, charger A-J) climbing out of the floor, one front view, only what is above the
  floor drawn (poses in rise_a / rise_b / rise_c / rise_d: climb(hips' height over the floor, ...), hands and feet planted on fixed spots by
  plant(); `--sheet DIR --rise` = only those, quickly; they take the other sprites' palette). tools/make/make_zombies.py (numpy + scipy, ~3 min per zombie; `--sheet DIR` = contact sheets only)
  renders them from references/zombie/models/zombie_<a|b|c|d>.glb (git-ignored): Z-Image Turbo pictures of one original man in an A-pose
  (references/zombie/concept/) turned into meshes by TRELLIS.2 in the local ComfyUI. The bloater (d) is another, fat man (CONCEPT_D, drawn over
  pose_fat.png, the pose map widened for his girth) with his own skeleton:
  RIGS["d"] (joints, tips, radii, the arm / body dividing line ARM_LINE, LEG_TOP, the A-pose arm angle ARM_REST), put in place by use_rig().
  The script rigs the mesh (JOINTS), poses it (classes Shambler / Limper / Stalker / Bloater: change a gait, idle or attack there), draws it from eight sides at the marines' pixel size with their outline and
  one palette per zombie; the gibs are the body's own parts flying apart (gibbed()) over the marines' organ pile.
- Vulture sprites (sprites/vulture/): SVVU A-D hover (wing beats), E-H fly (leaning forward, faster beats), I-L cast (staff gathered,
  raised high, thrust forward, lowered), M-P dive (wings up, the stoop with wings folded along its body, the strike with talons and
  claws forward, the flare), Q pain, 8 rotations; SVVY A-G death (crumples, falls, lies on its back), H-O torn apart, one image;
  SVVO A-D the orb (turning, throbbing), E-H its burst. tools/make/make_vulture.py (numpy + scipy, ~4 min; `--sheet DIR` = contact
  sheets only; `--concept` = the picture, mesh and orb picture again, ComfyUI's Python; `--orb` the orb picture alone, `--orb-frames`
  only SVVO) from references/vulture/models/vulture.glb (git-ignored): Z-Image Turbo drew references/vulture/concept/v_3.png
  (CONCEPT, seed CONCEPT_SEED 3, front view, wings spread, the staff upright in its right hand), BiRefNet cut it out, TRELLIS.2
  made the mesh (figure=True). The mesh is already in the renderer's space (x its left, y up, z forward); a skeleton with per-side
  joints (the arms differ: the right reaches forward with the staff) skins it: pelvis / chest / neck / head / tail, wing + tip
  (wings only behind WING_Z, out past the shoulders), arm / fore / hand, thigh / shin / foot; the staff (STAFF box) is rigid in the
  right hand, so the wrist (arm(hand=...)) counter-turns to keep it upright. Flying poses keep the talons LIFT over the sprite's
  bottom (= the actor's z); the dead lie on the floor (pose "floor"). BODY_H 62 map units talons to head, CANVAS 210 x 250 (the
  wings are wide). The orb: a Z-Image picture on black (ORB_SRC, ORB_PROMPT, seed ORB_SEED), turned / pulsed and burst into
  sparks by orb_frames(), its brightness the alpha.
- Hound sprites (sprites/hound/): SVHN A-D idle, E-L run, M-P bite, Q-T spit fire, U-X leap (crouch, launch, in the air, landing),
  Y pain, 8 rotations; SVHX A-G death (falls onto its side), H-O torn apart, one image. tools/make/make_hound.py (numpy + scipy, ~5 min;
  `--sheet DIR` = contact sheets only; `--concept` = the picture and mesh again, ComfyUI) from references/hell/models/hound.glb
  (git-ignored): Z-Image Turbo drew references/hell/concept/b_4.png (CONCEPT, seed 4), BiRefNet cut it out, TRELLIS.2 made the
  mesh (figure=True: a colour per vertex). The mesh stands side on (head +x, its left -z); to_render turns it into make_zombies'
  space (a mirror: the faces' winding is reversed, or the outside renders as the raw inside), a four-legged skeleton (JOINTS /
  TIPS / RADIUS in mesh space; legs: thigh / shin / hock, upper / fore / paw, per side) skins it, poses (idle, run, bite, spit,
  leap, pain, death) and make_zombies.render / finish / save / burst / heap draw it at the marines' pixel size. Shoulder SHOULDER
  34 map units.
- Bear sprites (sprites/bear/): SVBE A-D idle, E-L walk, M-T run, U pain; SVBA A-D bite, E-I claws, J-O slam (gathers, rears,
  upright, comes down, hits, gets up), P-T tentacles (head back, jaws wide, held x 2, shut), 8 rotations; SVBV A-G death (onto its
  side), H-O torn apart, one image. tools/make/make_bear.py (numpy + scipy, a few minutes, WORKERS processes; `--sheet DIR [SVBAJ ...]` =
  rough contact sheets of those frames, seconds; `--concept` = the picture and mesh again) from references/bear/models/bear.glb
  (git-ignored): built as the hound's (Z-Image picture b_11.png from its prompt alone, TRELLIS.2 at dense 1600000, or the skull loses its
  eye sockets). outside() drops the mesh's inner wall (kept in bear_outside.npy), coloured() greys the hide, pales the skull and
  smears the blood. The look follows references/bear.jpg (a reference only). Shoulder SHOULDER 68 map units as drawn.
- Spider sprites (sprites/spider/): SVQA A-F idle, G-N walk, O-S bite, T-W spit, X pain, 8 rotations; SVQX A-G death (onto its back),
  H-O torn apart; SVQR A-J climbing out of the floor; SVQS A-B spit, C-F its burst (spit frames unused). tools/make/make_spider.py (numpy + scipy, ~10 min;
  `--sheet DIR` = contact sheets only) from references/spider/models/body.glb + leg.glb (git-ignored; pictures in concept/, made into
  meshes with comfy.model(figure=True) = a colour per vertex). Body: head, jaw, abdomen; the script grows TOOTH extra teeth and the eyes
  onto the face. Legs: one leg's thigh / shin / claw as rigid pieces, eight times, posed by where each claw stands (Pose, Pose.bones).
  Drawn with make_zombies.render / finish / save / burst.
- Lighting: light fixtures are dynamic lights, not sector effects. `light_things()` (LOBBY) / the corridor
  `ceilinglight` things (TEST_BED) place SurvCeilingLights (lights.zs): every lobby fixture (SurvLobbyLight), the elevator hall's red
  emergency lamps, the car (on once its doors open), both restrooms, the mechanical room. Sectors keep a dimmer base
  light (no special 65 flicker any more); with dynamic lights off (r_dynlights 0; gl_lights is not the toggle) the
  rooms are darker but playable. A new map: put a SurvCeilingLight under each fixture.

## Pathfinding (navigation meshes)
- zdoom-pathfinding (MIT; ZScript in zscript/survival/lib/, see nav.zs above): a map's walkable floor as polygons, A* over them and a
  funnel to a smooth route. Maps with models/nav/<MAP>.json have one (LOBBY, BASEMENT01, OFFICE, ATRIUM); elsewhere everything walks as before.
- SurvNavPath (nav.zs) is the one path follower, shared: Jane (actors/npc/jane.zs, through SurvWalkingNPC) and our monsters. Create(self), then Step(mo, goal, speed, turn
  [, walkTurn]) each time it moves: routes are made in the mesh group the actor is in at the time (a door opened since counts), start
  and goal put on the mesh first (OnMesh: the nearest point on any polygon of the group; the library's own clamp took the polygon whose
  middle is nearest, which behind LOBBY's front desk was the far side of it); a new route when the goal has moved REPATH_MOVED or a
  quarter of the way, at most every REPATH_MIN tics (crowds), at least every REPATH_TICS; stuck = STUCK_TICS steps without getting
  nearer the next point (sliding along something counts as stuck), then a new route, after STUCK_GIVE_UP of them STEP_BLOCKED.
  Its steps allow drops (TryMove dropoff 1): a wide body on stairs hangs over more than 24, which the engine takes for a ledge.
  A goal outside the group (behind a shut door) is reached as near as the group goes: STEP_ARRIVED there.
- The rift maps (RIFTLAB1-4, RIFTBAS1-4, RIFTOFF1-4, RIFTSEC1-4) have meshes too (tools/build/build_rift.py's maps; rerun after rebuilding them).
- Our monsters (SurvClimber: the zombies, bloater, charger and spider; SurvHound; SurvVulture; SurvBear), not Freedoom's: mixin SurvPathChaser,
  PathChase in place of A_Chase in their walking states (the charger's ChaseStep, the vulture's FlyChase). It calls the engine's
  A_Chase with CHF_DONTMOVE | CHF_NODIRECTIONTURN, which still picks targets and decides every attack as before, then steps along
  the route to the target at the monster's Speed (CHASE_TURN 45 a step, as the engine turns), counting movecount down as A_Chase
  would (missile attacks wait for it). Plain A_Chase walks instead on a map without a mesh, within CHASE_NEAR of a target in sight
  (the last bit and the attacks unchanged), and for CHASE_DIRECT calls after a route that ends short (a shut door: they shove it open
  as before) or sticks. PathChase names the states ('Melee' / 'Missile'): A_Chase given its own default labels takes the engine's
  classic branch, which ignores the flags and walks.
- Build: `node tools/navmesh/build_navmesh.js [MAP ...]` (default NAV_MAPS: LOBBY, BASEMENT01, OFFICE, ATRIUM; Node.js, once `npm ci` in
  tools/navmesh/generator, whose node_modules/ is git-ignored), ~30 s a map. Rerun whenever a map is rebuilt or its props move.
  tools/navmesh/generator = disasteroftheuniverse's zdoom-navmesh-generator (MIT, commit c9867e8; its web app and server left out),
  Recast through recastjs. recastjs's OBJ loader deletes the buffer of the string it is given, which is then freed twice (an abort,
  depending on the heap: LOBBY hit it): the script loads recastjs from its text without that delete (patchRecast).
  The generator knows only floors (TEXTMAP) and one-sided walls, so the script first runs the map in UZDoom with tools/navmesh/probe
  loaded beside the game (scratch config, small window, no sound; read from -stdout): it prints every solid actor's box (props and
  their SurvPropBlockers, NPCs that stay put such as the seated marine; not players, monsters or NPCs that walk: SurvNPC.Walks(),
  Jane) and every blocking two-sided line (glass walls, shut doors, stall walls) PROBE_TIC tics in; those go in as WALL_H-tall boxes.
  Sectors nobody walks in are left out (user_nocast): under a sky ceiling (skybox rooms, the strip behind OFFICE's windows) or lower
  than AGENT_H (LOBBY's vent duct: the generator knows no ceilings). OPTIONS = Recast's settings in map units / 64: 8-unit cells,
  Jane's radius 16 / height 60, steps 24 (BASEMENT01's ramp, tunnel and stairs are walkable). Shut doors cut rooms off into groups of
  their own. Prop tops and the insides of boxes come out as small islands nobody reaches (harmless).

## Art workflow (textures, models, sprites) — read this before touching any art
All art except the sky, the sky portal / lightning, fonts, HUD and title comes from one workflow in the local ComfyUI
(Z-Image Turbo pictures; TRELLIS.2 for shapes), finished by our own numpy + scipy tools at the marines' pixel size
(0.38 map units per texel: 2.63 texels per unit on models, 2.5 on textures). Where older sections of this file name
another source for a texture, prop or weapon sprite (make_textures.py, PixelLab, import_pistol / import_wrench /
import_nailboard / import_portal / import_lobby_wall / import_lobby_floor / import_desert_floor, make_models.py builders,
LEGACY_CRACKS), this section wins. **Don't run those old tools: they overwrite the new art with the old.**
(make_models.py `--defs-only` is still the way to rebuild MODELDEF and the materials; import_dead_marine,
import_gibbed_marine, import_seated_marine, make_zombies and make_spider stay current.)
- `tools/comfy.py`: the ComfyUI jobs (picture, cutout, model, free). Needs ComfyUI on port 8188; don't draw pictures
  while TRELLIS runs (12 GB of video memory).
- **Textures**: `tools/generate/gen_textures.py texture|build|surface [names]`: TEXTURES (prompt, size in map units, options), drawn
  over the old texture where its layout matters, made to wrap, written to textures/ + **TEXTURES.txt** (generated: gives each
  its scale; also the SPRITES of the engine's own actors). Then `tools/make/make_materials.py`. SURFACES = flat pictures for the modular
  props; FACILITY = the five materials make_facility.py reads (references/facility/gen/). Ours in place of Freedoom's:
  SVCEILA-C, SVFLOOR1-3, SVTRIM, SVPLATE, SVSTEP, SVGRAVEL, SVROCKF / W (cliffs; build_canyon run_cliffs keeps the rock running on
  round each cliff), SVROCKW2-5 (more cliff faces: hollows, blocks, varnish streaks, ledges; option `ends` colours each like SVROCKW and
  makes it SVROCKW's rock within ROCK_END 128 units of its seam, so run_cliffs (CLIFF_WALLS) switches the face at random at a vertex
  near a seam, at most once per 1024 units, without a break), SVDOOR1 / 2, SVSLIME. No map uses a Freedoom texture any more.
- **Models**: `tools/generate/gen_props.py concept|model [names]` (PROPS: prompt + the old model's depth picture as guide) draws a prop and turns it into
  a mesh in references/props/; `tools/make/make_props.py [names] [--dry --sheet PREFIX]` builds meshes/, sprites and icons from it.
  props_scans.py (SCANNED) = generated shapes, their states (a lid, door or drawer is cut loose and turned) and cracked frames;
  props_exact.py (EXACT) = boxes / tubes covered with SURFACES for what must fit the map or its neighbour (doors, counters, stalls, signs,
  fences, pipe, lamp); every scan is simplified (props3d.simplify, quadric edge collapse after thin_out) to tri_budget of its
  size (24 triangles per unit of its biggest side, 300..1800, 3000 past 150 units; scan(most=...) overrides: plants FOLIAGE_TRIS
  2400): the skin and normal map still come from the dense scan, so only the outline is coarser. Measured in ATRIUM (2026-12-21):
  3.3M -> 1.25M triangles changed the frame time by nothing; its ~2000 props cost per actor drawn, not per triangle; props3d.py = the shared machinery, props_draw.py = lettering, holes, rust, chain link. A scan that
  faces the wrong way: give scan() its `turn`. See-through skins (fence, grass) work: alpha in the skin.
- **Sprites**: `tools/redraw/redraw_sprites.py draw|build [group or lump]`: fire, smoke (the portals: tools/make/make_portal.py; the held weapons: tools/redraw/redraw_weapons.py for the wrench and nail board, make_pistol.py for the pistol; the first two in a full black glove, the pistol and shotgun in fingerless ones;
  the shotgun: tools/make/make_shotgun.py, its own painted gun and two bare-fingered hands), drawn over the old
  sprites (references/sprites/plan/), same canvases and offsets. `build ammo`: weapon / ammo pickups (SVWP, SVNP, SVPG, CLIP, SHEL), bullet
  puff (PUFF) and blood (BLUD), whose names replace the engine's.
- New actors: SurvDeadTree 20121 (nature.zs), SurvBarrel 20122 (a drum that explodes in fire particles) and SurvWorkLamp 20123 (effects.zs),
  SurvBackpack 20124, SurvProteinBar 20125, SurvOfficeChairKit 20126, SurvOfficeChair 20127, SurvLobbyChairKit 20151,
  SurvLockerKit 20152, SurvJanitorCartKit 20153, SurvJanitorShelfKit 20154, SurvCrateKit 20157,
  SurvBreakTableKit 20158
  (gen_props.py backpack / protein_bar / office_chair / lobby_chair),
  SurvCookedProteinBar (gen_props.py cooked_protein_bar),
  SurvCookingTableKit 20128, SurvCookingTable 20129, SurvMeatStew 20130 (gen_props.py cooking_table / meat_stew),
  SurvGlassBottle 20142, SurvPlasticBottle 20143, SurvDeadScientist 20144, SurvGibbedScientist 20145, SurvScientistCorpse 20146,
  SurvDeadFemaleScientist 20147, SurvFemaleScientistCorpse 20148, SurvHound 20149 (actors/enemies/hound.zs), SurvVulture 20159 (actors/enemies/vulture.zs), SurvBear 20242 (actors/enemies/bear.zs),
  SurvJane 20180 (actors/npc/jane.zs), SurvVaultDoor 20220, SurvVaultTerminal 20233 (actors/props/vault.zs; props_exact.py vault_frame / vault_door / vault_terminal), SurvSunLamp 20219 (actors/props/sunlamp.zs; gen_props.py sun_lamp), SurvMarine 20181 (actors/npc/marine.zs), SurvKeyReader 20177, SurvSecurityCard 20178 (actors/props/security.zs; props_exact.py key_reader / key_card),
  OFFICE's furniture 20160-20176 (actors/props/office.zs; gen_props.py filing_cabinet / task_chair / photocopier / water_cooler /
  bookshelf, props_exact.py office_desk / cubicle_panel / whiteboard / office_window / office_glass / glass_leaf; textures SVOF*:
  gen_textures.py options "skirting" (a baseboard painted along the bottom) and "pane" (a white frame round see-through glass, RGBA);
  surfaces fabric_blue, laminate_charcoal, steel_white, whiteboard_face, blind_fabric),
  ATRIUM's laboratory props 20182-20195 (actors/props/lab.zs; textures SVAT*; surfaces concrete_pale, epoxy_white),
  BASEMENT01's garage: SurvParkedCar 20131 .. SurvElectricalBox 20141 (actors/props/garage.zs; gen_props.py car_* / pay_station,
  props_exact.py hanging_sign / railing / bollard / tube_light; textures SVPK*: gen_textures.py, the shutter SVPKSHT drawn
  over a plan in references/textures/plan/; the floors are one smooth, evenly sealed concrete picture, SVPKBASE (options despeck: stray marks the image model paints in
  are filled from around them; calm: flattens large-scale blotches and scales the fine grain; then every row / column mean is levelled, so no
  band repeats per tile; tone: its mean grey), and copies of it with paint on (option "over": no picture of
  their own, built by paint_over from the base's finished texture: SVPKFLR dashed centre line (gaps where the crosswalk's edges meet it), SVPKSTL bay lines, SVPKXWK
  zebra (16-wide stripes, bare concrete at its edges), SVPKWLK orange, SVPKLIN white all over for the tunnel's dashes), all 192 units square and world-aligned, so the concrete runs on across their edges; the ceiling SVPKCEI is
  smooth dark cast concrete made of six pictures (option "tiles" (3, 2) + "seeds": one picture per tile,
  references/textures/gen/svpkcei_<k>.png; gen_textures tiled(): each covers its 128-unit cell and TILE_REACH round it,
  levelled to one colour, cross-faded over "blend" units along noise-bent borders, the grain set by "contrast"; 384 x 256
  units, wraps; the other seeds drew a joint or slab edge across; make_materials SVPKCEI: smooth, soft relief); sound svgarhum: gen_sfx.py take
  references/sfx/garagehum_2, --length 10 --loop 2).
- **New assets always come from these ComfyUI workflows**: new sound effects from the sound-effects workflow (gen_sfx.py), new
  music from the music workflow (gen_music.py + finish_music.py), new pictures / textures / models / sprites from the art workflow
  above. Every sound in sounds/ comes from the sound-effects workflow now (make_sounds.py, the old procedural generator, is gone).
- **Sound effects from text**: `tools/generate/gen_sfx.py` (run with ComfyUI's .venv Python: numpy + PyAV) `"prompt" --seconds 3 --takes 4
  --out references/sfx/<name>.flac`, then `--finish <take>.flac sounds/<lump>.wav [--loop S]` (22050 Hz mono WAV:
  silence trimmed, faded or loop-crossfaded, peak 0.89) and a SNDINFO line. `comfy.sfx()` / `sfx_graph()`: Stable Audio 3 Small-SFX
  (stable_audio_3_small_sfx in models/checkpoints, distilled: 8 steps, cfg 1, lcm) + t5gemma_b_b_ul2 text encoder (CLIPLoader type
  stable_audio), from Comfy-Org/stable-audio-3. ~1-3 s a take. `--export tools/workflows/text_to_sfx_api.json` = the graph for the UI.
  **Licence: Stability AI Community License, free commercial use only under USD 1M annual revenue** (the user accepted this,
  2026-12-13; above it the game needs Stability's Enterprise licence); outputs are ours; text encoder under the Gemma Terms of Use.
  Every sound in sounds/ is from it (PICKS.txt in references/sfx/all/ and the SNDINFO comments say which take); finish options:
  --loop S, --highpass HZ, --squash DB (quiet parts up), --length S (keep the start only), --notch HZ (a narrow band out, repeatable:
  svlabhum's beep, 2046 + 4092 Hz; the finish sets the peak level, so a sound whose peaks were the beep needs a SNDINFO $volume after).
- **Local code model** (for when Claude's weekly limit or usage credits run out; nothing switches over by itself, the user
  runs it): `python tools/localcode.py "request" [-f FILE ...] [--project] [--out FILE] [--think]` asks Qwen3.5-9B (int8, Apache
  2.0; ComfyUI models/text_encoders/qwen3.5_9b_int8_convrot.safetensors from Comfy-Org/Qwen3.5) through ComfyUI's core Generate
  Text node (`comfy.text()` / `text_graph()`: CLIPLoader -> TextGenerateV2 -> PreviewAny) and prints the answer; -f adds files as
  context, --project the start of CLAUDE.md, --out writes the answer's code blocks to a file. `--export FILE` = the graph for
  ComfyUI's UI. `--edit` = it changes files: in up to --steps rounds the model asks READ <path> / SEARCH <regex> [glob] /
  LIST <folder> (the script answers; it starts with the project's text-file list, project_files(), art / map folders left
  out), then replies with search / replace blocks (FILE: path, <<<<<<< OLD / ======= / >>>>>>> NEW; empty OLD = new file).
  plan_edits checks each old text occurs exactly once (errors go back to the model, --retries times), a diff shows, and
  nothing is written until the user says y (--yes / --dry). Only text files inside the project (not .git), no deletes, no
  commands; --check runs UZDoom's -norun compile check after writing (compile_errors, UZDOOM / FREEDOOM_WAD env) and sends
  zscript errors back for one fixing round. --budget (90000 characters) caps the conversation: old READ results go first.
  --verbose prints the model's raw replies. Old texts match exactly, else line by line ignoring outer whitespace (loose_find);
  ``` fences / END OF lines the model copies from READ results are dropped (unwrap); a failed one names the first differing
  line (mismatch). Sampling as Qwen recommends (comfy.text_graph: temperature 0.7, top_p 0.8, top_k 20, presence penalty
  1.5; lower and without the penalty it loops). FACTS in the prompts: 35 tics a second, netevents, copy the project's API.
  Tested 2026-12-16: it barely knows ZScript (invents API) unless shown project code (then it compiled); one-file edits
  good (puddle LASTS 700 -> 1050), changes across files often half right: always read the diff. Chosen over Qwen2.5-Coder-14B GGUF: ComfyUI can't load GGUF or that model without a llama-cpp-python custom node
  (no prebuilt GPU build for its Python 3.14 / CUDA 13).
- **Music**: `tools/generate/gen_music.py "style words" [--seconds --bpm --key --meter --seed --takes N --lyrics FILE
  --no-lm --out references/music/<name>.flac]` -> FLAC (the engine plays FLAC / OGG). `comfy.music()` / `music_graph()`: ACE-Step 1.5
  turbo (MIT; output usable commercially), text encoders qwen_0.6b_ace15 + qwen_1.7b_ace15 (from Qwen3, Apache 2.0; the 4B LM of
  ComfyUI's own template doesn't fit beside the rest in 12 GB), ace_1.5_vae; files from Comfy-Org/ACE-Step-1.5 (Hugging Face) in
  D:/ComfyUI's models/. ~12 s for 30 s of music. `--export tools/workflows/text_to_music_api.json` writes the graph for ComfyUI's UI.
  Then `<ComfyUI .venv python> tools/finish_music.py <take>.flac music/<lump>.flac [--target dB] [--fade s]` (numpy + PyAV, so ComfyUI's
  own D:/ComfyUI/ComfyUI/.venv Python): cuts silence, levels it slowly toward --target RMS, lets the level rise at most RISE 6 dB/s (no
  sudden entries), soft-limits peaks, cross-fades the tail over the start for a seamless loop. Pick takes by measurement: few onsets,
  even level (prompts asking for no drums still get beats in most takes). In the game: music/svmus01.flac (CANYON and LOBBY, from
  references/music/map01b_1.flac: --seconds 180 --bpm 60 --key "A minor" --seed 31, prompt "slow dark ambient synthesizer music,
  long sustained warm analog synth pads, soft low drones, slowly evolving chords, gentle swells, melancholic and eerie, lonely desert at
  night, no drums, no percussion, no beat, no vocals, soft and steady volume"; finished with --target -21); TEST_BED still plays Freedoom's.
  Open question: the VAE's provenance (asked upstream whether it holds Stable Audio Open weights, unanswered): settle before shipping music.
- Still Freedoom: the monsters other than our zombies (bloater and charger included), the spider, the hound, the vulture and the bear, sounds, the music of TEST_BED. Sky images and title art are the earlier ones.
- references/props, textures, sprites and facility/gen are git-ignored sources (~1 GB), kept by clean_references.py (KEEP).

## 3D models (props and item pickups)
- **Every placeable world object and item pickup is a 3D model** (OBJ in meshes/, one per visual state),
  made by **tools/make/make_models.py**, which writes the geometry straight to OBJ: no voxels, no converter.
  For a new prop or item, generate the OBJ, its skin texture and its maps (_n normal, _s specular, _b
  brightmap) and the material (meshes/gldefs.txt) with it; MODELDEF is regenerated from the meshes on disk.
  `python tools/make/make_models.py` builds every entry in MODELS (`make_models.py lobby_light` one, `--list`,
  `--defs-only` only MODELDEF / materials / missing sprites). Pure stdlib.
- **Every mesh frame needs a sprite image too**: the engine replaces a map thing whose sprite has no frames
  with its red "!" Unknown actor ("X at (x, y) has no frames" in the log) and never looks up the model; a
  thing spawned from code isn't checked, so a code-spawned test can miss it. Each run, `ensure_sprites`
  renders a front view (1 pixel per map unit) into sprites/<object>/ for every mesh frame that has no image
  (item pickups, damaged copies, new models saved without sprite=True); these are also the editor previews.
- Writing a model: a builder function makes a `Mesh` (model space: x left -> right seen from the front,
  y back -> front, z up, map units, the actor's position at the origin, z 0 = bottom; the front faces the
  actor's angle) from `quad`, `box`, `cylinder`, `square_ring` (mitred frame, strips on its bottom),
  `move` / `rotate` (parts from an index on) and `mark` (round decals: bullet holes, scorch), each face with
  a `Surface` (colour or fn(fu, fv, p) texture function, noise, spec, glow, height). `Mesh.save(name, ...)`
  bakes each face into its own atlas patch (DENSITY texels per unit) and writes the files; options:
  `sprite=True` (front-view fallback / editor sprite in sprites/<object>/), `icon=True` (32x32 inventory icon
  graphics/icons/<SPR>ICON, from above the front-right), `cracks="cde"` (three damaged copies for
  SurvBreakable, progressive: every crack is planned once and each stage shows more of it, so cracks grow
  instead of jumping around), `ghost=(r, g, b)` (placement ghost). Register the builder in MODELS; add the sprite prefix
  to sprite_dirs.py DIRS (ITEM_DIRS for an item pickup).
- Brightmaps come from `Surface(glow=True)`, specular from `Surface.spec` (default guessed from the colour),
  normals from `Surface.height` (default the texel brightness). A _b brightmap is only written when something
  glows (`write_brightmap`; an all-black one is never loaded, the material names a brightmap only with lit texels);
  a missing one reads as black (`read_brightmap`, e.g. for `cracks`).
- **The 1.2 stretch stays**: every MODELDEF block is `Scale 1 1 1.2` (+ AngleOffset 90). Sprites draw 1.2x
  tall in the engine, OBJ models don't; the older models (first built as voxel models, then converted and
  baked into map units) were made to match their voxel / sprite look, so every model, new ones too, gets the
  same stretch, and props placed on each other at UDMF heights line up. The result is 1:1:
  the engine shrinks OBJ models by 1.2 and the Scale undoes it, so a model draws at exactly its size in map units
  (measured 2026-12-20 on OFFICE's windows). Never divide or multiply a model height by 1.2: what must meet the map is built at the
  map's own height, and a part spawned in code goes at its model height.
- Those older models (everything except meshes/lobby_light) have no builder any more: their OBJ / skin / maps
  are the source, except their damage frames, which `make_models.py cracks` rebuilds from the intact mesh
  (LEGACY_CRACKS: intact -> first cracked frame letter). Change one by rebuilding it in make_models.py (or edit the files). The crafting table kit
  (SVCI) is the placed table (svcta) at half size. Weapon pickups stay sprites.
- MODELDEF maps by sprite name, so **every actor needs its own sprite name**: two classes sharing one
  (the bandage and blast door both used SVBD) makes the other draw as that model. The blast door is SVDO.
- The model's collision is still the actor's Radius/Height box (the open locker's door isn't solid).
- Animated props: one model per frame.
- Don't use `Bright` on a model state (the whole model goes fullbright); use glow surfaces (brightmap) or a
  GLDEFS light.
- Startup is slower (283 OBJs are parsed).

## Conventions
- Class prefix `Surv`, sprite prefix `SV`, editor numbers 20000+.
- Play/UI split: menus and HUD only read play data; anything that changes game state
  goes through `EventHandler.SendNetworkEvent` → `SurvEvents.NetworkProcess`.
- TEST_BED is generated. Once it's edited in Ultimate Doom Builder, stop running
  build_map.py (it overwrites the map).

## Standalone build (no doom2.wad)
- `python tools/make/make_standalone.py` then `python tools/build/build_ipk3.py` -> `dist/aftermath.ipk3`; run with
  `uzdoom.exe -iwad dist/aftermath.ipk3` (VS Code task "Build + Run Standalone"). The package = the mod
  folder minus dev files (tools/, references/, CLAUDE.md, README.md, *.py) + standalone/ at its root
  + `freedoom-assets.wad` + `licenses/freedoom-*.txt`.
- **Release for players**: `python tools/build/build_release.py` (VS Code task "Build Release") rebuilds the package
  (`--no-package`: keeps it) and writes `dist/Aftermath/` + `dist/Aftermath-<VERSION>-win64.zip` (VERSION in the script:
  raise it per release; the names follow GAME_TITLE). The folder: `Aftermath.exe` (tools/launcher.cs, compiled with
  Windows' own .NET Framework csc.exe, so C# 5 only; icon drawn from sprites/sky_portal/SVVXA0.png), the package, the
  unmodified engine files from `UZDOOM_DIR` (default D:/UZDoom; an allowlist: no add-on pk3s, no updater), README.txt
  and licenses/ (engine: GPLv3, with the link to its source; Freedoom). The launcher runs uzdoom.exe with -iwad, and
  -config / -savedir / -shotdir in `userdata\` beside the game, or `%LOCALAPPDATA%\Aftermath` if that isn't
  writable; it passes extra arguments on (`Aftermath.exe +map LOBBY`), and stays until the game closes. A rebuild
  keeps the `userdata/` (saves) of a copy played in dist/Aftermath; it never goes in the zip. If there are saves it asks first whether to delete them
  (old saves may behave weirdly; default no, and no when run without a terminal).
- Testing fullscreen: CopyFromScreen can keep returning the UZDoom boot logo while the title is really up. Check with
  the engine's own screenshot (`+bind f8 screenshot`, press F8: lands in userdata/screenshots).
- Before packaging, build_ipk3.py runs `tools/clean/clean_meshes.py` (`clean(apply=True)`): it **deletes** from the
  working tree every image / mesh file under meshes/ (and its subfolders) the game doesn't use. Used = what
  MODELDEF.txt loads (each block's Path + Model / Skin / SurfaceSkin files), the maps meshes/gldefs.txt gives those
  skins, and any meshes/ path named in another game text file (.txt / .zs ...). Other files (tool data such as the
  facility's .skins sidecars) stay. If it deleted anything it reruns `make_models.py --defs-only` so gldefs.txt
  names no deleted file. `python tools/clean/clean_meshes.py` alone is a dry run (lists them; `--apply` deletes). Deleted
  git-tracked files come back from git; untracked ones only by rerunning their generator.
- It runs `clean_textures.py`, `clean_sounds.py` and `clean_sprites.py` the same way (dry run alone, `--apply` deletes;
  clean_common.py gathers every word of the game text files and the maps' TEXTMAP, upper-cased). A texture is used when
  its lump name is named there, not counting the generated lists TEXTURES.txt and materials/gldefs.txt; after deleting it
  drops their TEXTURES.txt blocks and reruns make_materials.py. A sound is used when SNDINFO gives it to a played
  logical name (a surv/ name named in another game file or a used $random's member; every non-surv/ name is the
  engine's, so used) or its lump is named elsewhere; the run lists SNDINFO surv/ names nothing plays. Only our SV sprites
  are checked (the others replace engine / Freedoom ones), by prefix: any frame of a prefix named in a game file (not
  MODELDEF.txt, which is generated) or of a full sprite lump named there keeps all its frames (code picks frames at
  run time). A tool that reads a texture or sprite as its starting picture (gen_textures plan) loses it with the file.
- Freedoom 0.13.0 lives in `D:\Freedoom` (freedoom2.wad, COPYING.txt, CREDITS*.txt); override with the
  FREEDOOM_WAD env var. build_ipk3.py embeds it as a PWAD minus its maps, DEHACKED, demos, ENDOOM,
  DBIGFONT, and **minus any lump name we provide ourselves**: an embedded wad mounts after the package and
  would otherwise override ours (it did with BRDR_*). Freedoom's BSD license: ship COPYING (done),
  don't use the Freedoom name to endorse or promote the game.
- The IWADINFO lump inside the package makes it an IWAD on the Doom II rules base
  (`Mapinfo = "mapinfo/doom2.txt"`: Doom DoomEdNums, sound definitions, classes; no `Game` line: the engine's
  default game type is Doom, checked in the package: gameinfo.gametype = GAME_Doom). The
  in-package IWADINFO takes only an `IWad` block (a `Names` block is a script error). If it's
  rejected, the engine silently picks another IWAD it finds: check the log for
  `adding ...aftermath.ipk3`.
- Working title "Aftermath": GAME_TITLE / IWAD_FILE in make_standalone.py (title art, logo,
  IWADINFO name, package name). The user hasn't chosen the product name yet.
- `gl_precache 1` (an engine setting, off by default): without it the engine loads every model skin and texture at the first
  look at it, and stepping out of OFFICE's elevator froze the game for 1.5 s (measured); with it they load with the level (~1.6 s
  longer loading). Neither ZScript nor a lump can set it, so whatever starts the game passes `+set gl_precache 1`: launcher.cs and
  the VS Code tasks. It is an archived setting: it stays on in the config it was started with.
- Default keys: the engine binds its own defaults first (engine/commonbinds.txt: tab togglemap, t messagemode,
  = / - view size), and a KEYCONF `defaultbind` never replaces a bound key. So make_standalone.py writes
  standalone/defbinds.txt (DEFBINDS) from KEYCONF's defaultbind lines: an IWAD's DEFBINDS does override the
  engine defaults (for a new config or "Reset to defaults"; keys already saved in the ini still win, in
  `[Aftermath.Bindings]` / `[Aftermath.DoomSurvivalKeys.Bindings]`). Change keys in KEYCONF, then rerun it.
- Engine add-on packages: the game needs none of brightmaps.pk3, game_support.pk3, game_widescreen_gfx.pk3 or
  lights.pk3 (strip them from a commercial release; the engine folder needs only uzdoom.exe, uzdoom.pk3, the
  DLLs, fm_banks/ and soundfonts/). Their content is filtered to the Doom / Freedoom / other IWADs, never ours
  (Autoname "aftermath"), and what isn't filtered (cursor, back arrow, wislash, sounds, language) uzdoom.pk3 has
  too. Checked: dist/aftermath.ipk3 runs (title, LOBBY, dynamic lights, no log errors) from an engine copy
  without them. Don't reference them, and define any light / brightmap we need in our own GLDEFS.
- Dev tools stay out of the package: make_standalone.py `DEV_COMMANDS` lists the test-key aliases (= / - night /
  day, ] / [ hour shift, `give_item`, `give_recipe`, `set_difficulty`); build_ipk3.py writes KEYCONF.txt without every line naming one (`standalone_keyconf`)
  and DEFBINDS binds none of them. In code, `SurvBuild.IsStandalone()` (data.zs: the SURVIWAD marker lump
  standalone/surviwad.txt is present) makes SurvDayNight ignore the time netevents (surv_hourshift, surv_settime,
  surv_night, surv_day) and the HUD skip the position readout. A new dev key: add its alias to DEV_COMMANDS and
  gate its netevent the same way (`netevent surv_learnall`, `spawn_enemy`, `give_item`, `give_recipe` and `set_difficulty` are gated too: every dev console command is off in the
  package; the other netevents are what the game's own keys / menus send, and check the game state).
- Test maps stay out of the package: build_ipk3.py skips every maps/ wad whose name starts with TEST (`is_test_map`,
  TEST_MAP_PREFIX: TEST_BED) and `standalone_mapinfo` drops their Map blocks (with the comment lines above them) from
  MAPINFO.txt; it asserts none is left. Name any new dev-only map TEST_... and it stays out too.
  build_ipk3.py also writes MAPINFO.txt with `DisableCheats` on every skill (`standalone_mapinfo`): god, noclip,
  give, summon and cheat codes answer "sv_cheats must be true". DEFBINDS ends with `unbind` for UNBIND_KEYS
  (the engine's ` -> toggleconsole and t -> messagemode; only an IWAD's DEFBINDS can unbind an engine default), so the package has no
  console key (a new config / "Reset to defaults"; a key saved in [Aftermath.Bindings] still wins; Options >
  Customize Controls can still bind one). Dev runs keep the console, cheats and dev commands.
- Don't set GameInfo `ForceTextInMenus`: it swaps our MainMenu for the engine's MainMenuTextOnly.
- `python tools/check_assets.py` lists every reference to an asset we don't have: map textures and
  thing types, music, sounds, sprites, fonts, MAPINFO graphics, game classes (as parents, names in
  code or data files). By default, anything Freedoom provides counts (`--base`, default the
  FREEDOOM_WAD path): what's left would need doom2.wad. It's clean now; keep it clean. `--strict`
  counts only our own assets: that's the list still to replace to drop Freedoom. Exit 1 until
  clean. It reads uzdoom.pk3 (`--engine`, default D:/UZDoom/uzdoom.pk3) to know engine content
  (and the Doom sound names / editor numbers).
  Engine shared actors that use Doom sprites (blood, puffs) aren't caught: watch for missing
  sprites in play.

## Testing notes
- Frame rate: ComfyUI keeps its models in video memory after a job (~9 GB of the 12). The game's skins then don't fit, and ATRIUM drops
  from 7-13 ms a frame to 40-66 ms a few seconds in (2026-12-24). Free it first: `curl -X POST localhost:8188/free -H "Content-Type:
  application/json" -d '{"unload_models": true, "free_memory": true}'` (ComfyUI keeps running). Measure with `+vid_activeinbackground 1`.
- Compile check without opening a game window:
  `uzdoom.exe -iwad D:\Freedoom\freedoom2.wad -file <mod> -norun -stdout` (script errors and warnings print to stdout).
- Some fatal errors (e.g. lump conflicts) only show in UZDoom's error dialog, not on stdout.
- Screenshot helper (scratchpad snaplib.ps1 `Snap`) only captures when the game window can come to
  the front (it never grabs other windows). PrintWindow returns black for the Vulkan renderer, and
  console `screenshot` queued with `wait` from +exec doesn't fire.
- Simulated input: SendKeys doesn't reach the game (raw input); SendInput / keybd_event with
  scan codes (KEYEVENTF_SCANCODE) and mouse_event do. A console `wait` in an +exec script runs
  out before the map loads, so it can't time key presses.
- ZScript identifiers are case-insensitive (a field `vw` clashes with a const `VW`; a field
  `indoorNight` with a function `IndoorNight`). That error reads "Attempt to redefine", with no
  "error" in it: grep the -norun output for "zscript/" too.
- Menu drawing with DTA_VirtualWidthF needs DTA_KeepRatio, or positions stretch on widescreen.
- User config: `C:\Users\freak\OneDrive\Documents\my games\UZDoom\uzdoom.ini`. A KEYCONF
  `defaultbind` never overrides a key already saved there, so changed default keys must be
  fixed in the ini (or in Options > Customize Controls).

## Local setup
- OS: Windows 11
- UZDoom: `D:\UZDoom\uzdoom.exe`
- IWAD: `D:\Freedoom\freedoom2.wad` (doom2.wad is no longer used)
- `.vscode/tasks.json`: "Run Test Bed Level", "Run Canyon Level", "Run Lobby Level", "Run Basement Level", "Run Office Level", "Run Atrium Level", "Run Rift Level" (RIFTLAB1)
  (build tasks: Ctrl+Shift+B lists them; all run on freedoom2.wad, on Skill 1: `-skill 1`, the command
  line counts skills from 1; without it `+map` uses the skill cvar, Skill 1 by default), "Build + Run Standalone", "Build Release",
  "Check Doom asset references", "Clean References Folder" (tools/clean/clean_references.py --apply)

## Local setup (Mac)
The project is developed on two machines. On the Mac (`darwin`) this section replaces the `D:\` paths, the user ini path and
the key names above; everything under "Local setup" stays true for the Windows machine.
- OS: macOS, Apple Silicon. Login shell: bash (macOS's 3.2)
- UZDoom 5.0.4: `/Applications/UZDoom.app` (executable `Contents/MacOS/uzdoom`; uzdoom.pk3 and the add-on packages in `Contents/Resources/`)
- IWAD: `~/Freedoom/freedoom2.wad` (Freedoom 0.13.0, with its COPYING / CREDITS)
- User config: `~/Library/Preferences/uzdoom.ini`. Our keys that clash with the engine's defaults (Tab, = / -, ] / [) are set there by
  hand, in `[Doom.DoomSurvivalKeys.Bindings]`
- The tools find the engine and IWAD through `UZDOOM` (executable), `UZDOOM_PK3` and `FREEDOOM_WAD`, exported in `~/.bash_profile`
  and `~/.zshrc` (and set in tasks.json); without them they fall back to the `D:/` defaults
- Python: `~/.local/bin/python3`, native arm64 3.13 installed with uv, with numpy + scipy. Add a package:
  `uv pip install --python ~/.local/bin/python3 --break-system-packages <name>`. No PyAV or Pillow (gen_sfx.py, finish_music.py,
  make_charger.py want ComfyUI's Python). flake8 and mypy are uv tools. Homebrew's python@3.11 is only there for awscli / pre-commit
- Compile check: `"$UZDOOM" -iwad "$FREEDOOM_WAD" -file <mod> -norun -stdout`; exit code 57 is its normal end (1337 cut to a byte)
- `.vscode/` is git-ignored, so each machine has its own tasks.json. The Mac's has the same tasks (Cmd+Shift+B) but no "Build Release"
  (build_release.py is Windows-only: csc.exe, the Windows engine files); "Build + Run Standalone" runs "Make Standalone Files" and
  "Build Package" first
- `references/` is git-ignored too and is not on the Mac: tools that read art sources from it can't rebuild their output here.
  These work without it: the map builders, make_standalone.py, build_ipk3.py, check_assets.py, make_materials.py,
  `make_models.py --defs-only`
- UZDoom 5.0.4 crashes seen here, in the engine's Mac code, not the mod: input in the first second of startup (segfault), and
  quitting with Cmd+Q / the Dock (abort): quit from the game's menu
