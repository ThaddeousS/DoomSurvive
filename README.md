# Aftermath (DoomSurvive)

A survival-and-crafting game built with ZScript for UZDoom. You wake as a marine
at a classified facility after a battle you cannot remember. Scavenge and craft
to survive the nightly monster waves, then push deeper into the facility.

The project is developed as a plain folder, not a PK3. Development runs use
Freedoom II as the Doom II-compatible base; Doom II is not required.

## Run a development build

You need UZDoom and a Freedoom II IWAD (`freedoom2.wad`). The commands below
assume the local installs are at `..\..\UZDoom` and `..\..\Freedoom`, relative
to the repository root; adjust them if your setup differs.

In VS Code, run one of these tasks from **Terminal > Run Task**:

- **Run Canyon Level** — begin the game at its intended start.
- **Run Lobby Level**, **Run Basement Level**, **Run Office Level**, or **Run Test Bed Level** —
  jump directly to a map for testing.

Or launch UZDoom from PowerShell, adjusting the paths if needed:

```powershell
& "..\..\UZDoom\uzdoom.exe" `
  -iwad "..\..\Freedoom\freedoom2.wad" `
  -file "." `
  +set gl_precache 1 -skill 1 +map CANYON
```

Start a normal game from **New Game**. Configure the skill and world settings
there; **Player Settings** controls starting health, inventory size, food, and
water. The main maps are `CANYON`, `LOBBY`, `BASEMENT01`, and `OFFICE`. `TEST_BED` is for
development and is not included in the standalone package.

### Controls

- **Tab** — inventory
- **C** — craft by hand (click a recipe to make it from what you carry)
- **Q** — objectives (what people have told you to do)
- **H** — drink clean water
- **1–9** — use a hotbar slot / select a weapon
- **Mouse wheel** — cycle through and highlight all nine hotbar slots; weapons are selected,
  blank slots holster the weapon, craftable prop kits enter placement mode, and other items are not used
- **R** — reload
- **E** — use, search, or interact

Food and medical items are used from the hotbar or inventory. World and player
settings are chosen before starting a new game.

The stamina meter sits below food and water. Running drains stamina; walking
restores it slowly, while standing still or sitting restores it faster. At zero
stamina, running is disabled and movement is slowed until stamina reaches 25%.

## Development console

The development run keeps UZDoom's console and test commands. Open the console
with the **backtick/grave** key (usually the key above Tab). These commands are
development-only and are unavailable in the standalone game:

```text
spawn_enemy <name> [amount]  Spawn enemies through portals; amount is 1–50.
give_item <name> [amount]    Give an item, subject to inventory capacity.
give_recipe <name|all>       Learn one recipe or every recipe.
set_difficulty <1-5>         Set this map's subsequent wave difficulty without reloading.
complete_objective <name>    Finish an objective and unlock what it blocks.
netevent surv_learnall       Learn every recipe.
netevent surv_settime <hour> Set the in-game time, e.g. 20 or 17.5.
```

Objective names (from `objectives.txt`): `basement_generators` (turns the power on
in `OFFICE`), `fix_elevator_break` (releases the elevator's emergency brake),
`security_office` (done by unlocking the first security office door in `ATRIUM`)
and `vault_doors` (opens `ATRIUM`'s vault doors).

`set_difficulty` changes wave scaling for subsequent waves on the current map
only. It does not change UZDoom's MAPINFO damage or ammo factors.

Enemy names include `shambler`, `limper`, `stalker`, `zombie` (random zombie
type), `bloater`, `charger`, `spider`, `hound`, and `vulture`. The spawn command also accepts
monster class names. Item names use lowercase tags with underscores or class
names; for example:

```text
give_item metal_scrap 20
give_item storage_crate
give_recipe SurvCrateKit
spawn_enemy charger 3
```

Test keys: **=** skips to 8 PM, **-** skips to 8 AM, and **]** / **[** advance
or rewind one in-game hour. `dev_hud 1` / `dev_hud 0` shows or hides the frame rate, position and wave diagnostics.
For cutscene testing, launch with `+surv_forceintro 1`, `+surv_forcehint 1`, or
`+surv_forcemarine 1` as appropriate.

## Build the standalone game

Python 3 is needed for the build scripts. From the repository root:

```powershell
python tools/make/make_standalone.py
python tools/build/build_ipk3.py
& "..\..\UZDoom\uzdoom.exe" -iwad "dist\aftermath.ipk3" +set gl_precache 1
```

The **Build + Run Standalone** VS Code task performs these steps and launches
the game. The package embeds the required Freedoom assets and license notices;
it does not need a separate IWAD. To build the Windows release folder and ZIP,
run `python tools/build/build_release.py` (the release build expects UZDoom at
`..\..\UZDoom`, relative to the repository root, or at the `UZDOOM_DIR`
environment variable).

**Note:** packaging runs the asset-cleanup scripts, which remove unused
generated meshes, textures, sounds, and sprites from the working tree. Review
and preserve any unreferenced generated assets you still need before packaging.

## Project files

- `zscript/survival/` — gameplay systems, HUD, items, props, and enemies.
- `maps/` — generated maps; `TEST_BED` is development-only.
- `recipes.txt`, `loot.txt`, `waves.txt`, `dialogue.txt` — data-driven game content.
- `tools/` — map, asset, standalone, and release build scripts.
- `CLAUDE.md` — detailed project architecture, content conventions, and workflows.
