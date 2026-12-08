# Doom Survival Mod — Project Context

## The game
A survival/crafting total conversion for the Doom engine. The player is a survivor
in a military base **after the events of Doom have concluded**. Gameplay is about
surviving through crafting, scavenging and other means, with combat against the
leftover demons.

The Doom guy has already torn through these levels: things are broken, walls are
shot up, and dead demons and marines lie everywhere. The player has to scavenge,
repair a way out (the exit switch) and escape before being overwhelmed by the
demons that teleport in each night. Levels should show that aftermath.

## Engine and target
- Engine: **UZDoom** (the community fork/successor of GZDoom, GPLv3). Use ZScript.
- Game data: requires the player's own **doom2.wad** for now (Doom II monsters,
  sprites, sounds are reused). A standalone version (Freedoom or original assets)
  may come later, so keep new content in our own namespaced files and avoid
  hard-depending on Doom II assets where it's cheap to do so.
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
- **Day/night + threat cycles**: light level changes, stronger demon waves at night.
- **HUD**: custom BaseStatusBar subclass showing stats, quick slots, crafting prompt.

## First milestone (vertical slice) — built, now being playtested
One map, hunger + thirst, ~5 resources, ~6 recipes, searchable containers, a few
enemies, basic HUD. Get this fun before expanding.

## Folder layout
```
zscript.zs              entry point, #includes zscript/survival/*
zscript/survival/       our ZScript. Keep it in this subfolder: a file at a path the
                        engine also uses (e.g. zscript/events.zs) is a fatal "overriding
                        core lump" error.
  data.zs               SurvData (StaticEventHandler): parses recipes.txt + loot.txt, Craft(), RollLoot()
  player.zs             SurvivorPlayer: hunger/thirst drain, starvation damage, slow when weak, look prompt.
                        Starts with only the wrench, 2 canned food, 2 clean water (no guns/ammo)
  items.zs              SurvResource (materials) and SurvConsumable (food/water/heal) classes
  inventory.zs          SurvInvUtil: which items show in grids, stack sizes, block counting, room checks
  containers.zs         SurvContainer + crate/locker/desk/computer/trash can/corpse/water tank (refills).
                        SurvTrashCan (ednum 20022): swing-top bin, its Searched state animates the flap
                        opening (SVTC B-E) and rests open (F).
                        Containers hold their own contents (rolled from loot.txt on first search)
                        and can be used as storage.
  fortify.zs            SurvBarricadeKit (inventory item) -> SurvBarricade actor
  placement.zs          SurvPlaceableItem (PlaceClass / GhostClass) -> placement mode on the player;
                        SurvCraftingTableKit (crafted, ednum 20026) -> SurvCraftingTable (ednum 20025,
                        voxel workbench; use = crafting screen); SurvPlaceGhost
  lobby.zs              MAP02 furniture, all voxel (SurvProp base: solid, arg0 -> variant state):
                        SurvReceptionCounter 20060 (32-unit desk segment: 0 mid, 1 left end, 2 right end,
                        3 monitor + GLDEFS glow), SurvReceptionDrawers 20061 (searchable, loot "reception"),
                        SurvOfficeChair 20062 (1 tipped), SurvLobbyChair 20063 (24 wide, rows join up;
                        1 = row end with both armrests; torn cushion picked from position), SurvCoffeeTable
                        20064, SurvPottedPlant 20065 (1 wilted, 2 knocked over / not solid),
                        SurvSign 20066 (flat plate, back at its position: 0 RECEPTION, 1 ELEVATORS, 2 RESTROOMS,
                        3 MEN, 4 WOMEN). Powered-down elevators: SurvElevatorDoor 20067 (at the back of an alcove;
                        0 shut, 1 notice taped on, 2 pried apart), SurvElevatorPanel 20068 (call buttons).
                        Restrooms: SurvToiletStall 20069 (64x64, drawing only; 0 shut, 1 open, 2 door torn off),
                        SurvToilet 20070 (searchable tank, loot "toilet"), SurvSink 20071 (1 cracked),
                        SurvMirror 20072 (0 dusty, 1 cracked, 2 shattered). SurvDeadFixture = a prop whose use
                        only prints a message (elevator doors / buttons, dry sinks); its prompt shows on look.
                        SurvSwingDoor 20073 (restroom push door: thing mid-doorway, angle = push side, arg0 =
                        id of the doorway's blocking line, cleared while open; spawns SurvSwingDoorLeaf, voxel
                        SVSD pivoted on the hinge, and turns it +-90 away from whoever opens it: use, a player
                        walking into it, or a monster bumping it; swings shut after CLOSE_DELAY with nobody
                        within NEAR). Wall-mounted props (signs, buttons, mirrors) are NOGRAVITY and get their height from
                        the map thing's UDMF `height`.
  salvage.zs            SurvWallPipe (ednum 20023): 64-unit voxel pipe segment along a wall (Radius 31,
                        not solid). Use = break it down for 2-3 scrap metal (refused if no room);
                        brackets and stubs stay (SVPP C). Valve vs plain variant picked from position.
  weapons.zs            SurvTool (melee weapon base for tools that get more uses later) and
                        SurvWrench (ednum 20021, slot 1): the starting weapon. Sprites SVWN A-D
                        (first person, made by make_sprites.py) and SVWP (pickup)
  exit.zs               SurvExitSwitch: starts broken, repaired with a crafted SurvSwitchPart, then exits the level
  door.zs               SurvBlastDoor (ednum 20009, voxel SVDO): an actor door that slides up when used.
                        Skips Super.Tick (physics would clamp it under a 3D-floor roof).
  aftermath.zs          SurvAftermath (procedural wall decals on map entry) + SurvDead* frozen demon corpses
  effects.zs            SurvSmokeEmitter (ednum 20050): textured particle smoke (sprite SVSMA0), MAP01 stacks
  events.zs             SurvEvents: netevents (eat/drink/heal/craft/use/take/takeall/store)
  daynight.zs           SurvClock (game time) + SurvDayNight handler (advances clock, tints outdoor light)
  waves.zs              SurvWaves: night demon waves (teleport in at random spots, leave at dawn)
  menus.zs              SurvGrid + SurvGridMenu base (multi-grid, keyboard, click, drag and drop),
                        SurvInventoryMenu (I, with the hotbar row), SurvCraftMenu (C: learned recipes, red = missing
                        materials), SurvLootMenu (opens on searching a container: container grid +
                        player grid, drag between them, Take All button / R). All non-pausing.
  hud.zs                SurvStatusBar
MAPINFO.txt             GameInfo (player class, status bar, handlers), DoomEdNums 20001+, episode (starts MAP01),
                        MAP01 -> MAP02 -> TEST_BED, all in hub cluster 1 (map state persists going back and forth)
KEYCONF.txt             keys: Tab inventory (replaces the automap key), C crafting, H drink, F heal (no eat key: food goes on the hotbar), T clock, = night / - day (test). Nothing is on the engine inventory bar (no INVBAR items), so [ ] / Enter do nothing
CVARINFO.txt            surv_showclock (user cvar toggled by T)
recipes.txt  loot.txt  waves.txt   data-driven content (format documented at the top of each)
sprites/                generated placeholder art (SV**** names)
textures/               generated wall textures by tools/make_textures.py: SVCONP1-3 plain facility
                        concrete, SVCONC1-3 the same with windows (MAP01: FRONT_WINDOW_TIERS / SIDE_WINDOW_TIERS in build_map01.py,
                        front all the way across, side walls all the way up); SVTILEW / SVTILEF restroom wall
                        tiles (blue band at waist height on 128-high walls) and floor tiles
voxels/  VOXELDEF.txt   voxel models (KVX) drawn in place of sprite frames (locker, crate, desk, computer, trash can, wall pipes,
                        crafting table + its green/red placement ghosts)
GLDEFS.txt              dynamic lights (computer screen glow), MAP01 skyboxes SVSKYD / SVSKYN
maps/MAP01.wad          the canyon outside the facility (start of the game), generated by tools/build_map01.py
maps/MAP02.wad          the reception / lobby inside the entrance, generated by tools/build_map02.py
maps/TEST_BED.wad       test-bed map (UDMF), generated by tools/build_map.py; file name = map name
tools/                  make_sprites.py, make_textures.py, make_voxels.py, make_skybox.py, build_map.py, build_map01.py,
                        build_map02.py (pure-stdlib Python; exclude from release pk3)
```

## Inventory blocks
- Player has `SurvivorPlayer.INV_BLOCKS` (24) blocks, containers `SurvContainer.BLOCKS` (16).
- Each item type fills blocks of `StackSize` (property on SurvResource / SurvConsumable /
  SurvBarricadeKit); each ammo type always takes one block. Item MaxAmount is 999, so blocks
  are the real limit.
- `SurvivorPlayer.CanReceive` refuses any item that doesn't fit (floor pickups, drops,
  transfers, GiveInventory), with a throttled "No room" message.
- Weapon pickups add ammo without going through CanReceive, so ammo can overflow the limit.
- Supplies (`SurvInvUtil.IsSupply`: only Clean Water) are not in the inventory grids and
  take no blocks and have no carry limit (MaxAmount 999999). Dirty
  Water is still a normal inventory item (crafting material).

## Hotbar (keys 1-9)
- `SurvivorPlayer.hotbar`: 9 class names ('None' = empty), on the pawn so it persists. Starts with
  the wrench in slot 1; newly received weapons go to the first free slot.
- Keys 1-9 keep the engine's `slot N` binding: the engine asks `SurvivorPlayer.PickWeapon(slot)`,
  which returns the slot's weapon (engine selects it) or sends `surv_slot N` to use the item.
  No keybinding / ini changes needed.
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

## Placing props (placement.zs)
- A `SurvPlaceableItem` (usable, StackSize 1, goes on the hotbar) starts placement mode when used:
  `SurvivorPlayer.StartPlacing` spawns its ghost (tinted voxel model with a floor arrow showing
  the front). `UpdatePlacement` (every tic) puts it where the crosshair meets the floor (in
  front of walls, within PLACE_RANGE 128), facing the player + `placeYaw`, and tests the spot
  (floor step <= 24, headroom, no wall in between, `TestMobjLocation` with the ghost briefly
  solid): ghost frame A green = fits, B red = blocked.
- Input: `SurvEvents.InputProcess` eats the mouse wheel (`surv_place_rotate` +-15 degrees),
  attack (`surv_place_confirm`) and alt attack (`surv_place_cancel`) while placing. Using the same
  hotbar slot again, another slot, dying or changing maps cancels. Placing uses up one item.
- New placeable: an item class with PlaceClass/GhostClass, the prop actor, a ghost class whose
  Spawn state is the ghost frames, and models (see `crafting_tables()` in make_voxels.py).
- Wood Planks (`SurvWoodPlank`, ednum 20024): crates, desks, trash cans, a few TEST_BED floor pickups.
  Crafting Table recipe (known): 4 Scrap Metal + 2 Wood Planks.

## Recipe learning
- Players start knowing only recipes marked `known` in recipes.txt (Clean Water, Bullets).
- `SurvivorPlayer.knownRecipes` holds learned recipe keys (= output class name, so two recipes
  with the same output share known state). It lives on the pawn, so it persists through hubs/saves.
- `SurvivorPlayer.HasReceived` fires for every item received (floor pickups, container loot,
  monster drops). Each unknown recipe that makes or uses that item is a candidate; with
  `unlock_chance` % (recipes.txt, default 25) one is learned. Starting items don't roll.
- Debug: console `netevent surv_learnall` teaches every recipe.

## Day/night cycle
- One game day = 20 real minutes (`SurvClock.DAY_LENGTH_TICS`): day 6 AM–6 PM, night 6 PM–6 AM,
  10 real minutes each. A new game starts at 8:00 AM on day 1.
- `SurvClock` is a STAT_STATIC thinker (persists across hub maps and saves). Static thinkers
  don't tick, so `SurvDayNight.WorldTick` advances it.
- Lighting: only sectors with a sky ceiling ("outdoor") get their light color lerped
  day → dusk → night, with a 1-hour twilight ramp. Indoor sectors are untouched.
- Demons only exist at night. Maps place no monsters; `SurvWaves` teleports waves in at random
  points (inside the map, room for the monster, no damage floor, >= min_distance from players)
  and tags them with `SurvNightSpawn`. They arrive awake (`SurvWaves.Awaken`: target = closest
  player, jump to See state); `LastHeard` alone doesn't wake normal monsters. At dawn (and on entering a hub map by day) tagged
  demons teleport out. Wave size, interval, alive cap and the demon pool scale per night
  (`SurvClock.NightNumber()`, 1 = first night) and are tuned in waves.txt.
- `no_waves <map> ...` in waves.txt turns waves off for those maps (MAP01: the canyon is safe).
- HUD clock: T toggles `surv_showclock`; the HUD draws a 12-hour LCD clock + "DAY n DAY/NIGHT".
- Debug: console `netevent surv_settime <hour>` (e.g. 17.5) skips forward to that hour.
  Test keys: `+`/`=` or keypad + skips to 9 PM (`netevent surv_night`), `-` or keypad - to 8 AM
  (`netevent surv_day`). They replaced the screen-size keys in the user ini.

## Maps
- MAP01 "The Canyon" (cluster 1, hub): circular desert canyon with terraced cliffs; the facility's
  stepped tiers rise to the north and run off behind the cliffs. The entrance is a recess in the
  first tier holding a `SurvBlastDoor` (opens onto a dark hall whose walk-over line, Exit_Normal,
  loads Next = MAP02). Player start 1 (arg0 1, just outside the door, facing out) is where
  MAP02's front door brings you back. Things take an optional 5th value = arg0. Built from sector polygons; all outdoor sectors share one sky ceiling
  (SKY_H) so tiers and cliffs are raised floors under the sky.
- A real (non-sky) ceiling next to the outdoors grows walls up to the sky. So enclosed spaces
  open to the outside (the entrance recess + hall) keep a sky ceiling and get their roof from a
  solid 3D floor (`Sector_Set3DFloor`, special 160): the control sector's floor/ceiling = slab
  bottom/top, its line's middle texture = slab side, its light = light under the slab. The
  tagged sector's own light shows on the slab top. Control sectors sit outside the playable
  area. Sectors with UDMF `user_nospawn = 1` are skipped by night waves (control sectors, halls,
  side blocks, stacks).
- Each tier has a solid side block left and right (WING_W wide, roof WING_RISE above the tier):
  its inner face is the tier's side texture, outer walls canyon rock. Only the top tier's blocks
  (STACK_TIERS) carry smoke stacks, two each = 4 (round sectors: rim + sooty flue, SVSTACK /
  SVSOOT) with a SurvSmokeEmitter in each flue.
  SKY_H is 6144 so the smoke has room to rise.
- Open edges: one-sided walls in sky sectors rise to the sky (a box). The outermost cliff ring and
  thin LIP sectors along the facility's back and outer sides have a sky ceiling SKY_EDGE above
  their floor, so no wall is drawn above them and the skybox shows. A low sky hides everything
  behind it, so only use it on outer edges.
- Skybox (tools/make_skybox.py, ~1 min): ray-cast cube faces SVKD* (day) / SVKN* (night)
  continuing the facility (more tiers rising north, blocks sprawling east/west; side-block stacks
  every STACK_EVERY (6) tiers counting the real ones, the first painted tier with windows and the
  topmost, at the real STACK_X spots),
  rendered from the canyon centre with the real tiers/side blocks left out. SurvDayNight swaps
  SVSKYD -> SVSKYN when daylight < 0.35 (any map whose Sky1 is SVSKYD). Rerun it after changing
  the facility constants in build_map01.py.
- MAP02 "Reception" (cluster 1): built on a 16-unit cell grid (CELL) of region letters (build_map02.py:
  `region_at`, `REGIONS`, `build_things`); boundaries become merged lines split at T-junctions.
  Vestibule (player start) whose south wall holds the facility's front door: the same
  `SurvBlastDoor` as MAP01 (128x128, facing in, slab flush with the wall); behind it a short hall
  ("H") ends in a walk-over Teleport_NewMap (special 74, MAP01 = LevelNum 1, start 1) line into
  "O". Teleport_NewMap only fires when crossed from the line's front side, so the generator
  makes H the front.
- Map-change lines in hub maps must be `repeatspecial`: a walk-over line clears its special after
  firing once, and the hub keeps that, so going back the way you came would do nothing. Vestibule -> 1280x896 lobby (pillars, recessed
  TLITE6_1 light panels, two shot-up / flickering) with seating groups, coffee tables, plants ->
  14-segment front desk on an 8-unit staff platform -> back corridor whose walk-over Exit_Normal
  line loads Next (TEST_BED). Things are (x, y, angle, type, arg0[, height]); `chair_row` gives the
  seat at the row's right end (seen from the front) arg0 1.
  Off the lobby's north wall, either side of the desk (signs above): left hallway -> elevator hall
  ("E", red emergency light via SECTOR_EXTRA lightcolor) with six elevators in 64x32 alcoves ("A"),
  right hallway -> restroom hall ("R") -> men's ("M") and women's ("N", flickers) rooms through
  96-high doorways split in half ("D" hall side, "G" room side); the D/G line is the swing door's
  blocking line (UDMF `id` from DOOR_IDS). Both side hallways are 80 wide (ELEV_HALL_X / REST_HALL_X). Each restroom: three stalls on the north wall (`stalls()`; toilets only in
  the ones that can be entered), sinks + mirrors on a side wall. Stall collision = STALL_LINES:
  blocking two-sided lines with the room's sector on both sides, no textures, ending 1 unit short
  of the walls (no T-junctions).
- TEST_BED "Outpost Delta" (cluster 1, hub): the vertical-slice base. Breakable wall pipe runs
  (SurvWallPipe, TEST_BED only): corridor north and south walls, storage north wall.

## Exit switch
- TEST_BED has an exit room east of the courtyard (EXITDOOR door) with a `SurvExitSwitch` (ednum 20006).
- It starts broken (sparks). Using it with a Switch Assembly (`SurvSwitchPart`, known recipe:
  3 Scrap Metal, 4 Wiring, 1 Chemicals) repairs it; using it again calls `level.ExitLevel`, which
  follows the map's `Next`. Wiring (`SurvWiring`, ednum 20019) comes from crates/lockers/corpses
  and a few floor pickups.
- TEST_BED `Next = "EndTitle"`: leaving shows cluster 1's ExitText, then the title. Point Next at
  MAP02 when there is one (the switch actor works in any map).

## Aftermath (the Doom guy's fight)
- `SurvAftermath` sprays clusters of decals (gunfire chips, blood, imp/rocket/plasma/caco scorches)
  on every solid wall when a map is first entered; density = `CLUSTERS_PER_256`. Any new map gets it.
- `SurvDead*` (ednums 20030-20040) spawn the real monster frozen on its last death/gib frame:
  no kill count, not solid or shootable, not raisable by Arch-viles (`bCorpse` cleared).
- Also used: SurvCorpse (searchable marine) and Doom gore things (10, 24, 79, 80, 81).
  Corpses/gore use Doom sprites (not voxels).
- Corridor sectors flicker (special 65 = dLight_Flicker) like shot-up lights.

## Voxel props
- **Every placeable world object gets voxel models** (one per visual state), not just a sprite.
  Pickups and HUD icons stay sprites. Keep the SV sprite as fallback and editor preview.
- VOXELDEF maps a sprite frame to a KVX model; the actor (and looting) is unchanged, only drawing.
  The mapping is by sprite name, so **every actor needs its own sprite name**: two classes sharing
  one (the bandage and blast door both used SVBD) makes the other draw as that model. The blast door is SVDO.
  tools/make_voxels.py builds them in model space x = left->right from the front, y = back->front,
  z = up; the front faces the actor's angle (map angle). One voxel = one map unit.
- The model's collision is still the actor's Radius/Height box (the open locker's door isn't solid).
- Animated props: one model per frame (the trash can flap: `trash_can(name, angle)` rotates the flap
  about its hinge). `sprite_from()` in make_voxels.py writes a front-projected fallback sprite per model.
- Don't use `Bright` on a voxel state (the whole model goes fullbright); use a GLDEFS light instead.

## Conventions
- Class prefix `Surv`, sprite prefix `SV`, editor numbers 20000+.
- Play/UI split: menus and HUD only read play data; anything that changes game state
  goes through `EventHandler.SendNetworkEvent` → `SurvEvents.NetworkProcess`.
- TEST_BED is generated. Once it's edited in Ultimate Doom Builder, stop running
  build_map.py (it overwrites the map).

## Testing notes
- Compile check without opening a game window:
  `uzdoom.exe -iwad <doom2> -file <mod> -norun -stdout` (script errors and warnings print to stdout).
- Some fatal errors (e.g. lump conflicts) only show in UZDoom's error dialog, not on stdout.
- Simulated input: SendKeys doesn't reach the game (raw input); SendInput / keybd_event with
  scan codes (KEYEVENTF_SCANCODE) and mouse_event do. A console `wait` in an +exec script runs
  out before the map loads, so it can't time key presses.
- ZScript identifiers are case-insensitive (a field `vw` clashes with a const `VW`).
- Menu drawing with DTA_VirtualWidthF needs DTA_KeepRatio, or positions stretch on widescreen.
- User config: `C:\Users\freak\OneDrive\Documents\my games\UZDoom\uzdoom.ini`. A KEYCONF
  `defaultbind` never overrides a key already saved there, so changed default keys must be
  fixed in the ini (or in Options > Customize Controls).

## Local setup
- OS: Windows 11
- UZDoom: `D:\UZDoom\uzdoom.exe`
- IWAD: `D:\Steam\steamapps\common\Ultimate Doom\base\doom2\DOOM2.WAD`
- `.vscode/tasks.json`: "Run Test Bed Level", "Run Canyon Level (MAP01)", "Run Reception Level (MAP02)"
  (build tasks: Ctrl+Shift+B lists them)
