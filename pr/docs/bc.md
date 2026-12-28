# Beyond Chaos on the Pixel Remaster

Owner: BC lead. Moved verbatim from `pr/PORTING.md` on 2026-11-20 (roadmap item 5); `git log --follow` / the split commit trace any paragraph. Status rows stay in `pr/PORTING.md`.

## Status

What is done, feature by feature with its evidence, is in [bc-audit.md](bc-audit.md) (section 1), and what is left is its
section 3. The figures below are counted from it (`python -B tools/bc_audit_doc.py --write`): tested in game 1, ported
0.8, partial 0.4, missing 0.

| Area | Weight | Done | Points | Left |
|---|---|---|---|---|
| bc-01 Seeds in game: the options screen, the generator (BC's own code, ROM-free; a seed is the exe's), live apply, saves keep their seed | 15 | 100% | 15.00 | in-game checks |
| bc-02 Randomized data: characters, commands, espers, items, shops, chests, monsters, formations, encounters, Colosseum, Slots, dances, MagiTek | 25 | 96% | 24.07 | in-game checks |
| bc-03 Custom commands (`w` and its codes) | 12 | 100% | 12.00 | in-game checks |
| bc-04 Item specials: procs, breaks, relic bits | 6 | 97% | 5.83 | in-game checks |
| bc-05 Names and explanations in the PR's own words | 4 | 98% | 3.91 | in-game checks |
| bc-06 Small codes that are plugin code | 8 | 96% | 7.72 | in-game checks |
| bc-11 Junction effects | 8 | 100% | 8.00 | in game: batch `bc-junctions`; 12 effects keep a stated limit (`data/bc_junction_status.json`) |
| bc-07 Light events | 8 | 100% | 8.00 | in-game checks |
| bc-08 Sprites and palettes | 10 | 90% | 8.95 | the townspeople in BC's palettes |
| bc-09 Music | 10 | 100% | 10.00 | johnnyachaotic in game |
| bc-10 Testing and release | 4 | 75% | 3.00 | a playthrough of a seed |
| bc-12 Cave modes, random final dungeon, entrances | 12 | 100% | 12.00 | nothing |
| bc-13 Divergent paths (thescenarionottaken: 549 writes, 144 dialogue lines, NPC and event tables, repacked maps) | 8 | 100% | 8.00 | nothing |
| **Total** (weighted: points / 130 weights) | **130** | | **126.5 = 97.3%** (2026-12-28, measured from the audit's rows) | |

## Live progress (newest first)

- 2026-12-27: **Divergent Paths** (`thescenarionottaken`, in the Chaotic preset; workstream `divergent`). After the raft
  Sabin and Edgar go to the Imperial camp, Doma and the Phantom Train; Terra and Banon go over the falls to the Veldt, find
  Gau and take the Serpent Trench; Locke leaves South Figaro with Celes, and with Shadow if they like.
  - `tools/bc_divergent.py` reads what BC's 549 writes change (`sort`) and BC's words from its output;
    `bc_divergent_story.py` gives the game's own scenes BC's people, and stages the few it has none for;
    `bc_divergent_world.py` redraws the world map's coast (`data/bc_divergent_world.json`: numbers of the remaster's tiles).
  - The kit's part: `scene_recast.py` (a scene with other people), `story_walk.py` (a stretch of story played offline on the
    seed's files), `battle_text.py`, `snes_world.py`.
  - `tests/test_bc_divergent.py` walks all three ways from the raft to the meeting in Narshe, with every other story flag on
    and off. `tests/bc_divergent_batch.py OUT.json` writes the game batch from the same walk; all
    three ways passed in the game on 12-27 and 12-28 (their logs: the row of `thescenarionottaken` in [bc-audit.md](bc-audit.md)).
  - Found on the way and fixed: `notawaiter`'s cut scenes left everybody where the scene began, and 14 of them left the
    party's leader a black shadow (`pr_scene_cut`). With
    `remonsterate` the porter measured the new pictures where BC's image doesn't have them, and in the fights BC makes about
    60 monsters stood wrong, some by more than 50 pixels (`bc_seed` gives it the boxes). The player's generator lacked three
    of the 616 doors by which a room keeps its area's song (`bc_music.DOORS_FILE`).
- 2026-12-26: **the cave modes** `ancientcave`, `speedcave` and `racecave` (workstream `caves`), chosen on the seed screen.
  - One dungeon from the Falcon's deck to Kefka, as BC builds it: `tools/bc_caves.py` copies the game's rooms and joins them
    by BC's doors, `bc_cave_people.py` makes the rest stops (inn, save, shops, arena, espers, friends, the fight against the
    clock, new names, everyone's gear into the bag, racecave's change of parties), `bc_cave_story.py` the start, the wheel and
    the end, `BcCaves.cs` the plugin's part (who starts, comes, runs away).
  - racecave: the leaders stay in their parties, Formation only changes rows (`RowMenu`, kit), three last fights.
  - Tests: `tests/test_bc_caves.py`; in game `tests/bc_caves_batch.py OUT.json SEED_DIR...` makes the batch from seeds.
  - Two faults of every World of Ruin start (`worringtriad`, Dragon Hunt too), found here: the main menu never opened, and
    every battle ran the first Magitek fight's script, so nobody left or joined after one. `bc_events.WOR_MOMENTARY`.
  - A seed taken in without a restart kept the game's old experience curve and element and status groups (kit, `LiveData`).
  - Not carried over: BC's byte at 0xA0F6F, which every cave's end jumps past, and $3EBD, which nothing here reads.
- 2026-12-26: **Beyond Chaos's own logo**, on the title screen and in the title's demo (the user: "Make a logo"). BC's logo
  is 208x64 in two colours, made of the SNES title's tiles, so this one is drawn new, in the style of the remaster's.
  - `tools/bc_title_art.py` draws it from its own letter shapes and writes `plugin/BcPlugin/art/title_logo.png` (the title
    screen), `title_letters.png` and `title_emblem.png` (the demo). They are built into the plugin.
  - The kit shows them: `TitlePicture` (any title of the series) and `Ff6.TitleDemoLogo`. In the demo the letters rise and
    burn, and the emblem flashes in behind them, at the game's own times.
  - It is there with and without a seed. A seed's random opening colours change the clouds and hills, not the logo.
  - Tool needs Pillow, numpy and scipy; the build doesn't run it. Batch `bc-title-logo`.
- 2026-12-24 (workstream `doors`): **`strangejourney`: every shuffled door by the kit's moved doors**, offline; the game run is
  batch `bc-doors`. Seed 1234567890: 942 of the 951 entrances BC moves (666 before, and the 55 two worlds share by plugin code).
  - The door index names the remaster's door object of each SNES entrance. `bc_entrances.plan` hands BC's own tables to the
    kit before the port; `room_clones.Cloner` with `moved_doors.py` writes the doors after every other step that changes maps.
    A door with one answer is a changed door. One with several (World of Balance and World of Ruin, Narshe before, during and after,
    an event on its tile, a flag BC sets as one enters) becomes an event object with a script made for the seed (`sc_bc_door*`,
    script.csv 12000 on). One room is made: SNES 267, which the remaster shares with another.
  - Gone: `BcEntrances.cs`, `BcDoorRules.cs`, the mod's own entrance index and the harness command `bcdoors`.
  - Two versions of a place in one remaster room: which one the party went into is ScenarioFlag4 64 on, cleared on the
    world maps, so a Warp out doesn't leave the party in the old one.
  - BC's other changes for a party that comes out of turn are `bc_events.strangejourney`: the cafe in South Figaro, Shadow at
    Gau's father's house, the Fanatics' Tower's hidden door and its Magic-only rule (CC/5173), the shaking in Tzen and the factory.
  - `tests/test_bc_entrances.py` walks four seeds (the kit's `door_check.py`), against BC's `reachability.txt`. A player's
    generator without the ROM makes the same doors.
  - BC doesn't look whether a shuffled seed can be won; the port gives the same world.
- 2026-12-24 (workstream `events-ui`): **the events and screens left over**, all checked offline only (the laptop was off;
  the in-game batch is `bc-events-ui.json`). Races end as BC's do (katn at Kefka in Narshe, dragonhunt at the eighth dragon:
  the music stops and THE END comes up, no staff roll; here a key goes on to the title), with dragonhunt's start and its
  dragons. With `t`, the eight event
  gifts can hold a monster. In the game: what a seed holds (`SeedContents`, from BC's spoiler), who a renamed character is,
  a page with the whole party's gear, saved flag sets, and bingo's questions. The opening takes BC's random colours
  (`bc_opening.py`, `OpeningColors.cs`), and its credits show BC's active flags. Gogo and Umaro can hold espers. BC's
  `save_check` and the other Myself086 patches are n/a, each with its reason in the audit.
- 2026-12-24 (workstream `visuals`): **How a seed looks** (`c`'s maps, `p`, `g`'s scenes, `slowerbg`, `removeflashing`,
  `alasdraco`'s scenes, halloween's windows), offline; the game's pictures before and after are batch `bc-visuals`.
  - `tools/bc_looks.py` writes `<seed>/bc_looks.json` (about 40 KB): color rules for the game's own tile sheets, battle
    backgrounds, effects and weapons, never pictures. BC changes a palette by a rule (which of red, green and blue trade
    places, and how far the middle one moves: by brightness, by hue, or one for all); `prepare` reads it off as BC makes
    it, without a draw of ours, so every shade of the remaster's follows it and not only the SNES's sixteen.
  - The kit does the work, each part usable by any mod: `RoomColors`, `BackdropLooks`, `EffectLooks`, `WeaponLooks`,
    `EffectBackdrops`, `BackdropScroll`, `FlashLimiter`/`EventFlashes`/`ActFlashes`, over `PaintedTextures` (a texture's
    pixels overwritten where they are, the game's kept). `BcLooks.cs` hands them the seed's file; harness `bclooks`.
  - The World of Ruin and the esper world change only with `p`, `s` or `partyparty` beside `c`, as BC. The esper world
    takes one of seven other rooms' palettes: the ways to them are `data/bc_esper_world.json`.
  - The opera's scenes: `bc_sprites.opera`, the kit's `ff6_opera_art.py` and `SheetArt`; harness `bcopera`.
  - Limits: rooms 120, 210, 285, 398 and 400 keep the game's colors in their animated tiles (the SNES loads those from
    the ROM); the airship's and the world map's own sprites keep theirs; an effect that mixes several palettes follows
    the first one's rule; the final battle's pits have no SNES picture to match. Extra Options' SNES Tiles would draw the rooms from
    its own sheets, in the game's colors.
- 2026-12-24 (workstream `tower`): **Kefka's Tower and the Fanatics' Tower as BC builds them** (`d`, `morefanatical`, the
  dirk). `tools/bc_tower.py` records which room BC copies onto which unused map number and which doors it joins; the
  kit's `room_clones.py` makes the rooms from the player's own files on map ids 644 on, and points the towers' doors at
  them. Each room has BC's battles, chests, monster boxes, song and Warp rule. `tests/test_bc_tower.py` walks five seeds
  on the game's collision against BC's own table of joined doors.
  - The two tower rooms that had "leaked" battles (PR maps 549 and 570) are right to have them: BC gives random battles
    to SNES maps 337 and 411 with `d`. What was wrong: battles of a map number BC reused went to the room that had it.
  - Narshe with `d`: the school's guard is the airship's healer, as BC takes the school's rooms.
  - `d` with `strangejourney`: BC's door shuffle starts from the game's own doors and undoes the tower. Here too.
  - A seed can bring files the baseline doesn't have; the plugin deletes them when the seed goes.
  - In game: batch `bc-tower` (made by `tests/bc_tower_batch.py`), waiting for the laptop.
- 2026-12-24 (workstream `base` of the finishing plan): **the fixes that never left the workshop are in, and the audit
  lives here.** From the workshop's 2026-11-28 to 12-03 work: `levelcap`'s EXP split and next level, Umaro's menu and
  airship unequip, the Blizzard Orb's Storm swap, the Bushido gauge's speed, equip abilities past the first slot, the
  field tiles' switch, Steal shared by the junction effects and the command. What another mod could use went to the kit
  first (kit PR of the same name): Umaro's equipment on the shared equipment policy, `StealRecord`, MP colours
  (`SnesMpNumbers`), the seed fixes below. Found and fixed on the way:
  - `j` in a Divergent Paths seed (the Chaotic preset) failed with "no PR door": Divergent Paths turns the forest around
    before BC shuffles it. The links now go on the remaster's own doors (`bc_events.forest_unturned`). An event step that
    fails is now a warning on the seed screen, like the other steps'.
  - A scripted chest's gil gift showed `PRKIT_GIL_GIFT`: a seed kept only the port's system text. It keeps the lines the
    port adds too.
  - A seed left out the battle scripts the porter had cleaned of vanilla AI, so the game's copy (Nelapa's Condemned) ran
    on top of BC's AI. Seeds carry the battle scripts now (Worlds Collide had the same gap).
  - The next seed didn't undo rooms this one had given random battles (the `map` table).
  - Found: BC may put a monster in eight event gifts (audit gap 39; done the same day by workstream `events-ui`).
- 2026-12-24 (workstream `items`): **every item effect Beyond Chaos moves goes with its item**, and audit gaps 6, 16, 19,
  21 and 24 are closed.
  - The remaster decides 27 relic effects by the item's id. The kit's `Ff6/ItemTables.cs` now takes a list a tool writes
    (`tools/item_tables.py`: which SNES item bit each of the game's lists stands for) and answers with the seed's items,
    also where the id is a number inside the game's code. BNW and Worlds Collide keep their own lists on the same class.
  - Three effects the game has nowhere are the kit's `Ff6/SnesItemEffects.cs`: evade at random, Reflect at Near Fatal, a
    critical hit for 28-35 MP.
  - The Rename Card (m + t + q) gets an equipment row of its own (`item_identity="changed"`), so the porters change every
    chest, shop, drop and gift that has it. Tools and scrolls that cast a spell get a hidden row to cast it from.
  - Gear that teaches spells taught nothing in a seed: the kit's `EquipmentSpellLearning` was never switched on.
  - `mementomori`: elements were claimed but never hooked; item effects, spells taught and the Status line are new.
  - Monsters' special attacks: the 31 monsters the remaster gives none of their own, and Image, Frozen and Life 3
    (`port_specials`).
  - The engine bugs `b` fixes were each read in the remaster's code: it has none of them.
- 2026-12-11 to 12-24: releases **0.1.11** (a boss's hand-off to the monsters it brings in keeps the battle going),
  **0.1.12** (worn Regen heals), **0.1.13** and **0.1.14** (kit main; monster spells bounce off Reflect), **0.1.15**
  (desperation conditions), **0.1.16** and **0.1.17** (kit main 38ce2dc, then 8382213), and the offline audit
  (`tools/bc_audit.py`, 2026-12-23).
- 2026-12-10: **BC 0.1.10 (GitHub pre-release): no unit of an earlier battle in a new battle's act.** Kit SnesAiHost: enemy AI targets (SnesAiTargets) were kept in maps keyed by act and unit addresses and cleared only when a later enemy act was made, so a new battle's party act at a reused address could get an earlier battle's party member back (12-10 BNW Deck freeze: a second strike hit the old unit and its throw waited on a missing sprite). Now `planned` and the kept maps clear in Create_Postfix, a kept entry applies only to the attacker it was made for, and a restored unit must be in this battle; a dropped entry logs `<who>'s act is at an old enemy act's address`. Harness `aikept stash p<N>` / `aikept plant [nocheck]`. Kit pin bc-0.1.10-ai-kept 2bbef7b = 0.1.9's bc-0.1.9-stale-side 765e1ea + the BNW 0.26.91 change (bnw-0.26.91-ai-kept a30a552). Gate: ff6-mod pr/build/batches/bc-0.1.10-gate.json on the laptop with the exact zip (pr/build/ai-kept/make_gates.py; formation 37 twice, only party member 0 acting in the second): reuse-nocheck reproduces (`Mog -> a monster` after the planted entry) and reuse-check drops the entry (`Celes's act is at an old enemy act's address`), back on the field; both PASS (report 20261210-135928). Zip = 0.1.9's + DLL 660c4ea2 (reports 0.1.10), SHA-256 c49bcc1f...c6c000.
- 2026-12-10: **BC 0.1.9 (GitHub pre-release): a second strike never hits an ally you didn't aim at.** Kit
  AutoTargets.RepairStale (BNW 0.26.80's guard, here since 0.1.5) swapped any party member from an earlier battle for
  the same character in this battle; on 12-10 a BNW Deck run showed a two-strike Fight aimed at a monster handing its
  second strike an earlier battle's Mog, which the guard kept on Mog. Now Remember (CreateActFunction prefix) records
  each party act's side when its action is made (monsters / party / both); an old party member in an act made aimed
  only at monsters (attacker not confused) goes to one of this fight's monsters, while a Fight aimed at an ally, a
  confused attacker and a monster's act keep the same character. Log adds `(made aimed at <side>, target type N)`. Kit
  pin bc-0.1.9-stale-side 765e1ea = 0.1.8's bc-0.1.8-abilitysort 1d51531 + the BNW 0.26.89 change
  (bnw-0.26.89-stale-side 646475d). Gate: ff6-mod pr/build/batches/bc-0.1.9-gate.json on the laptop with the exact zip
  (pr/build/stale-side/make_gates.py; formation 37, only party member 0 acting in the second battle):
  aimed-at-monsters `Mog -> a monster (made aimed at monsters)` and aimed-at-ally `Mog -> Mog (made aimed at party)`
  both PASS. Zip = 0.1.8's + DLL ad39348e (reports 0.1.9), SHA-256 2e452f1f...d2a3da.
- 2026-12-10: **BC 0.1.8 (GitHub pre-release): Sort and rearrange Lores, Dances and Rages.** The kit's AbilitySort
  (PrKit/Ff6/AbilitySort.cs, from BNW 0.26.85/0.26.87) gives the Abilities menu's Lore, Dance and Rage lists the Sort window
  Magic has: ID, Alphabetical (the shown names), Learned, Custom, and for Lore MP up/down; battle lists read the same stored
  order. Plugin.cs AbilitySorting(), deferred like the other kit features and only in BcMode. Kit pin bc-0.1.8-abilitysort
  1d51531 = bc-0.1.7-feet 0572b6f + MenuKeys (the pin lacked it) + AbilitySort + its choices. Gate: ff6-mod
  pr/build/batches/bc-ability-sort.json on the laptop with the exact zip, the Deck's BNW saves copied under BC's names
  (build/save_sandbox/absort_{leap,thamasa}_BeyondChaos): Gau's Rages Alphabetical then Custom swap, Mog's Dances Custom swap,
  Strago's Lores MP-descending then Custom swap, Magic keeps the game's own choices; all PASS (shots
  build/shots/ability_sort_mods/bc_*). Zip = 0.1.7's + DLL 34e19aff (reports 0.1.8), SHA-256 ad67154b...c4d5e188.

- 2026-12-10: **0.1.7** (GitHub pre-release, BC main ac0c26d; kit bc-0.1.7-feet 0572b6f = 0.1.6's pin 66f0dd4 + the
  porter's grid feet with vanilla boxes for the ROM-free generator; zip = 0.1.6's + generator tools/port_encounters.py +
  data/snes_monster_boxes.json + bundle.json's tools stamp, SHA-256 1fec2636...33e5, download verified): a seed's grid
  parties stand each monster's feet where the SNES draws them (from BNW 0.26.83, docs/bnw.md 2026-12-10). Gate
  build/release-bc-0.1.7/laptop_gate2.py (seed 9859608359 / New Player made in game, its two most-moved grid parties
  2174 + 2461 fought after bcapply) PASS on the laptop; shots build/shots/bc_feet. Deck generator = 0.1.7 (.pre017.bak);
  the PC's BC is an older dev install (65 tools differ from 0.1.6): not touched. Not yet: snes_party_feet.json for
  seeds (Extra Options' SNES backgrounds), which needs the seed apply to carry the file.
- 2026-12-09: **0.1.6** (GitHub pre-release, BC repo 73a7ebb on branch release-0.1.6, merged into main 8661e2d; kit
  bc-0.1.6-slots d102c86 = 0.1.5's pin a156a3c + SnesRages.PartyMonsters; main's kit bc-main-slots = 977e1d7 + the
  same; zip = 0.1.5's + DLL md5 f8850322, SHA-256 aa091217...37533): rages on win (`o`, `w`) read all nine monster
  slots of the won party (they read 1-6; 669 of a seed's 1480 parties use slots 7-9, vanilla's party 4 has monster
  99 only in slot 8). Gate build/batches/bc-rages-slots.json (party 4 -> rages 899,898) PASS on the exact zip on the
  laptop. PC + Deck mod-shelf DLLs = 0.1.6 (.pre016.bak). From BNW's 0.26.79 Leap fix (docs/bnw.md 2026-12-09).
- 2026-12-02: The Equip menu lets Umaro change weapons and armor for seeds with `u` or `q`. The hook reads the
  active seed whenever the game asks which slots can change. BC and Brave New World share the hook in
  `PrKit/Ff6/UmaroEquipment.cs`. The four `bc-umaro-equip` cases passed in a PC test copy with saves unchanged.
  Both Release builds and the BC offline suite passed.
- 2026-12-02: The airship's bulk unequip services now include Umaro for `u` or `q`. All four cases in
  `bc-umaro-airship` passed on the Blackjack. The all option removed his weapon under `q`, and the reserve
  option under `u` removed it only when he was outside the active party. The unseeded control kept it equipped.
  Saves were unchanged. A fresh `4242 u` seed put Flare into the Blizzard Orb's ability row. Its battle cast
  still needs an in-game check.
- 2026-11-28 (night, BC worker forked from the "what's left" session; offline only, nothing deployed): **audit gaps
  #2, #10, #20 closed, #23 half.** #20 levelcap: BC's EXP split (C2/5DEA -> F0/30E2, read against the vanilla ROM:
  the divisor is the living members under their cap, at least 1) as a Genelate prefix (`BcBattleRules.SplitExpValue`)
  and the Status screen's next level (C3/60A3: none at the cap) as a GetNextExp postfix, in the levelcap self-test
  too. #23 `u`: the Blizzard Orb's Storm becomes BC's pick (C2/1710 -> ability 199, `bc_codes.blizzard_orb`); BC's
  lifted Equip menu lock left (BNW's vtable unlock in BnwPlugin to move into the kit first). #2 bingoboingo and #10
  (descriptions, Rage order) were already in code since 2026-11-21: marked Done, a Rage-order test added.
  bc_flags.json re-exported (levelcap yes). Tests: test_bc 43 OK (4 skipped), BcBattle.Tests 70/70, BcPlugin Debug
  builds. In game still: a capped seed's battle split and Status screen, a `u` seed's Blizzard Orb cast.
- 2026-11-26 (BC session from coordinator local_e699d13a; the user: "Yes, both"): **BC 0.1.1 released as a GitHub
  pre-release** ("Beyond Chaos 0.1.1 (preview)": the race modes Kefka @ Narshe and Dragon Hunt, Santa's battle speech,
  bc_log_pr.txt, port marks from the audit). Zip `build/dist/BeyondChaos-PR-0.1.1.zip` 44,323,613 bytes, SHA-256
  38eeb056...320619f9, DLL 90866480 (0.1.1), kit c52bd89 (no kit change: the local kit = the
  published one). No Nexus (drafts only; no browser). Gate `build/batches/bc-0.1.1-gate.json` on the exact zip (PC,
  saves unchanged): the player zip as a player installs it (startup 0 failed, "Loading [Beyond Chaos (Pixel Remaster)
  0.1.1]", New Player seed in 26.5 s, 164/164 rows, 564/564 files, 4/4 data checks) and both race modes end to end
  (katn 0:00:43, dragonhunt 0:00:29); `bc_bundle.py --check` (the bundled Python's seed = the project's) ok. Pitfall:
  `kit.py package bc` zips what's built: run `tools/bc_bundle.py` and rebuild the plugin after a version bump first
  (the first 0.1.1 zip still had 0.1.0's generator, then 0.1.0's DLL version).

- 2026-11-26 night (BC session from coordinator local_e699d13a; follow-up items, docs/bc-followup-2026-11-24.md's last
  section): **katn and dragonhunt are selectable** on the seed screen (`bc_flags_export.py` PORTED_MODES, BcScreen's mode
  text no longer says "only Normal"): `bc-race-3` passed in game (PC, saves unchanged): katn's New Game has BC's six
  espers, Kefka at Narshe's real fight (sc_e_0259, killed) ends the race on our end screen and goes to the title;
  dragonhunt starts in the World of Ruin, and with 7 dragons' flags set the Ice Dragon's real fight ends it. Their
  ending was still our screen (audit gap 37; since 2026-12-24 it is THE END, as BC's). **Port statuses**: the exporter's hard-coded override is
  gone; the audit's rows were fixed (dancingmaduin tested, supernatural ported, g partial with the dance associations
  in) and `test_flag_ports_match_audit` keeps bc_flags.json equal to the audit. **Santa's battle speech** (christmas):
  BC's 41 battle-event boxes matched by wording to the PR's battle-scene lines (`santa_battle` in
  data/bc_events_holiday.json: 10 lines, 31 name boxes, 7 continuation boxes; 0x58 has no PR line); BC's list is the
  D0/D000 battle-event table, not the F3 monster messages `battle_text.PR_KEYS` maps. **Spoiler log in the PR's
  names**: `tools/bc_spoiler.py` writes bc_log_pr.txt beside BC's bc_log.txt on every seed (326 names on seed
  1234567890). **Mastered espers**: the PR already draws its own gold star (build/shots/bc/mastered_star.png): audit n/a.
  Tests: test_bc + test_bc_events 73 (4 skipped), BC plugin Release build. Area figures: ~60% (78.38/130).

- 2026-11-25 evening (coordinator local_78fe7a05): **bc-17 54/54** (PC, saves unchanged): auto_down and auto_potion retry their attack after a recorded miss, return_magic recasts after a miss or 12 s with nothing back (BcJunctionTests2.MissedLast, Immortal's rule); test-only change, no release.

- 2026-11-25 (coordinator local_0061ea23): **BC 0.1.0 released as a GitHub pre-release** ("Beyond Chaos 0.1.0 (preview)",
  repo 5976c45, kit 1802aaf; zip `build/dist/BeyondChaos-PR-0.1.0.zip` 44,315,979 bytes, SHA-256 2ab05414...f4b51c2, checked by
  downloading it). No Nexus page: the user wants BC on Nexus as an unpublished draft only (2026-11-25). The gate:
  - Story path: `tools/story_bosses.py` (kit, new) fights the 48 story fights the game's event scripts start (EncountBoss) on
    seed 9859608359 with BC's monsters and AI: 48 started, 0 exceptions, 45 ended by the test (bckeep, killall, a second
    endfight for reinforcements); 421 (a NoDamage boss), 453 (both enemies down, the battle kept waiting after "won battle")
    and 472 (tiers back at full HP) are multi-phase scripted fights the test kill can't end, not checked further. Batches
    bc-story-bosses*.json on the PC and the laptop. The kit's HarnessBattle now has `endfight` (SnesAiHost.KillAllForTest)
    and `giveespers`; BcHarness registers it.
  - Magicite list: `bc-magicite-shot.json` (graphics): seed 1234567890 `e dancingmaduin:1`, 27 espers given, Abilities >
    Espers for Terra: the 21 on the first page grey (build/shots/bc/magicite_3.png); the seed's masks allow Terra only
    content 85 and 87, both on the second page (switchright left the list; not captured white).
  - HP/MP conversion: `bc-mvp-multihit` 4/4 (reverse_multi, reverse_full, reverse, astral) on the released build.
  - `bc-7` player-zip smoke on the exact zip: startup 0 failed, seed in 29.9 s, 164 rows / 564 files / 4 data checks.
  - `bc-17` on the released build: 51/54 then 53/54. auto_down failed both times because the test's own setup attack
    missed (the holder never fell), auto_potion and return_magic once each: the setups need retries like Immortal's.

- 2026-11-24 (BC MVP): the full `bc-17` in-game battle gate passed 52/52 on a junction seed with 114 active
  effects. Immortal, Reverse, Astral, MP Switch, Counter All and Return Magic now pass in the full sequence.
  `bc-15` then verified a new Rage after a win: the holder's learned count rose 31 -> 32 and the log recorded
  `rages 899,898 (1 taught)`. The ROM-free 0.1.0 player zip was rebuilt locally; `bc-7` passed its in-game
  player zip smoke test (setup 0 failed, New Player seed, 164/164 rows, 564/564 files, four data checks).
  The natural opening and guide passed on 2026-11-24; a story-path seed playthrough remains before release. Evidence, effort and limitations:
  `docs/bc-mvp-2026-11-24.md`.
- 2026-11-21 16:20 (BC lead): bc-8 (a real battle now) 30/22; its triage found three player bugs, fixed and landed:
  combo commands cast only their last skill every round (the act copies shared the player's ability list); the
  Repel-type junctions (and Repel Nuke, Prism Wall, Null Reflect) never fired (the game inlines CheckToReflectAct);
  falls were seen only after the damage step (Auto-Down, Immortal, death casts, Poach, VIP). The rest were the
  checks' own (acts now go as counters; own acts matched by fighter+ability+command). BcBattle.Tests 64/64,
  BcJunction.Tests 65/65. Rerun bc-selftest-5 gates 0.1.0. Also: the Veldt crash (kit port_veldt now caps at the
  PR's 400), story battles out of monster chests (kit seed_info, boss mechanics kept), techniques following
  shuffled commands (BcSkills), bingoboingo, the flag statuses from the audit, Dance/Rage menus; the bc-9
  ErrorFactorBase was the test's bare Vargas start, not BC.
- 2026-11-21 11:45 (BC lead): source audit (pr/docs/bc-audit.md: 149 BC features vs BC CE 6.1.3; 17 tested in game,
  63 ported, 32 partial, 24 missing, 3 left out, 10 n/a): 57.7% by feature, ~56% by area (table above, dashboard
  rows set from it; was a ~77% estimate). 0.1.0 held for: techniques following shuffled commands (subagent),
  bingoboingo crashing generation, stale bc_flags statuses, Dance/Rage menu text (bc-seeds); plus bc-8, guide-2b,
  bc-9. The audit's section 3 is the work list.
- 2026-11-21 10:45 (BC lead): bc-7 (the 0.1.0 gate: the player bundle's own generator, startup 0 failed, 164/164
  rows, 555/555 files, data self-tests 4/0) passed; zip being rebuilt from main. bc-art-2b PASS: sprites done
  (100%; bc-sprites' section moved in below). bc-guide-2 failed on the harness (bcgen 2 s before startup was done):
  rerun bc-guide-2b. The kit's next map table (staged2: 19 lookalikes now door pairs) changes no area song and no
  entrance's first choice: OK'd. ~77%.
- 2026-11-21 10:05 (BC lead): strangejourney's per-world doors in the plugin (BcEntrances.cs, BcDoorRules.cs): a
  prefix on EventProcedure.EventGotoMap points a shared door's map change at the World of Balance or World of Ruin
  target from bc_doors.json (kScenarioFlag2 bit 41), only on the door's own map, for its vanilla target, with the
  party within a tile of it; `bcdoors` for tests. Seed 1234567890: all 55 per-world doors resolve. BcBattle.Tests
  60/60. In-game check bc-doors sent to QA (Narshe door #51 both ways). Story-version splits (~119) stay as the
  seed files set them (index pairing work).
- 2026-11-21 09:50 (BC lead): the kit's table marks lookalikes (another place's room by tiles alone, 537 of 1338
  rows); bc_music and bc_entrances skip them. The SNES song 0 rooms (keep what plays: Mobliz's houses keep BC's
  town song) now inherit their area's song through the PR door graph (inherit_kept: a room that names its track
  again, its real SNES pairs all keeping the song), which the lookalikes had covered by accident. Seed 1234567890: 87
  PR maps with BC area songs, each from a real pair or inherited. Entrance index: same coverage, 22 rooms more by
  doors. make_seed runs BC in a child process when BC already ran in the process (BC keeps module state; the
  parity test ran first). BC Python tests 128 OK (parity forced). bc-5's commands pass voided by QA (no-script
  battle, harness fixed by the kit lead): rerun bc-10.
- 2026-11-21 09:25 (BC lead): bc-5's in-game self-tests (junction 8/24, battle 12/8) traced to the checks themselves:
  junction `start` left Plague's Doom on every monster (the battle was won mid-run; 21 checks ran on the victory
  screen, IsBattle() stays true there), bckeep's HP 9999 top-up undid the heal/fall checks, and the battle run's
  fight was won 2 s in (no battle script running: the game's end judgment). Checks now clean up, drive and read
  only their own acts, see a finished battle; bcselftest holds the end judgment while it runs (test-only). Landed
  (wt/bc-selftest3); BcBattle.Tests 30/30, BcJunction.Tests 51/51. Rerun bc-8 on the PC after bc-7 (the 0.1.0
  gate). bc_live's baseline carries strangejourney's 334 files (bc-seeds; bundle ROM-free seed 40 s). Next: the
  plugin's world-door redirect (55 doors).
- 2026-11-21 09:00 (BC lead): on the kit's new map table (world/cross per pair, 1338 pairs): area songs rank a
  shared PR map's pairs by how they were found (manual, chests/exits, doors, tiles, layout), then coverage; a
  cross-world pair drops only when a same-world pair found structurally is as sure. Seed 1234567890: 96 maps; World
  of Ruin Mobliz (and its interiors) and Kohlingen no longer take the World of Balance town's BC song (BC changed
  only those), Figaro Castle's World of Balance basement keeps BC's basement song (its SNES rooms read as World of
  Ruin only by the cave). bc_entrances now uses the kit's door tools (snes_maps.PrDoors, grow_doors, world_labels:
  its own pass, lifted into the kit); the rebuilt index is identical. BC Python tests 119 OK.
- 2026-11-21 08:35 (BC lead): strangejourney's seed step landed (tools/bc_entrances.py apply, in bc_seed.py after
  bc_events): BC's shuffled short entrances on the PR's doors. Seed 1234567890: 666 of 951 new destinations rewired
  through 804 door objects (0 set two ways), 5 new arrival points, ~386 map files; out/bc_doors.json lists the 285
  not rewired (with reasons) and 174 doors several versions share (55 by world: the plugin redirects them by the
  World of Ruin flag, next; ~119 by story version: mostly an index pairing problem, Doma vs Cyan's Dream, the tower,
  South Figaro Cave, to fix on the kit's new world tags). Index rebuilt on main's snes_maps; test_bc_entrances 19/19.
  Pending: bc_live's baseline (bc-seeds), the plugin redirect, an in-game run. Cave modes, `d`, divergent: not started.
- 2026-11-21 08:10 (BC lead): area songs (tools/bc_music.py): a PR map two SNES maps share plays the surer pair's
  song (hand-confirmed, then coverage), not whichever SNES map comes first; a pair across worlds (snes_maps' new
  `cross` tag) counts only when the PR map has no pair of its own world; the pairs now come from snes_maps.table(),
  so the hand-confirmed overrides give 6 more PR maps BC's songs (seed 1234567890: 81 maps, was 75; no song
  changed on the 75). The bundle's compact copy carries cross/manual/coverage. tests/test_bc_music.py (8).
  bc-sprites archived (done; bc-art-2b in bc-6 decides bc-08).
- 2026-11-21 (BC lead): public repo github.com/thomasjteachey/ff6pr-beyond-chaos created and first pushed (tools/bc_publish.py:
  BC's plugin and test projects, tools/bc_*.py, data/bc_*.json, tests, this doc; the kit and Beyond Chaos at 27de07a as
  submodules; no ROM, bc_base.bin or release assets). bc-junction's clock hooks landed on the kit's new timing core
  (Time Font/Sink, Miasma, Regenerator, Juggernaut/Burst; BcJunction.Tests 51/51): all 173 junction effects are in.
  WcTest turn_cycle counts turns from the first gauge filled while recording. ~71%.

## Beyond Chaos port (2026-11-20; the user: "i don't want to skip the sprites and music")

Beyond Chaos (CE 6.1.3, MIT, github.com/FF6BeyondChaos/BeyondChaosRandomizer) as a mod of its own,
played like WC: seeds and flags chosen in the game, made in seconds, applied without a restart.
Normal mode first; ancientcave / speedcave / racecave since 2026-12-26.
Separate from WC and BNW (own plugin `plugin/BcPlugin`, own Magicite folder `BeyondChaos`, own data
folder `BepInEx/BeyondChaos`, own saves `ModSaves "BeyondChaos"`, own repo pinned to the kit).

- **Source** (2026-11-20): `mods/beyond-chaos/src` = BC's git at commit 27de07a (main, "Update
  version to 6.1.3"; the tag CE-6.1.3 is on an earlier commit that lacks four of the release's
  fixes; the exe in `mods/beyond-chaos/CE-6.1.3` ships no Python). Run as the exe runs it
  (`sys._MEIPASS` = the source, the working folder holding `custom/` and `remonsterate/` from the
  release; `tools/bc_run.py`, BC's web mode on buffers): the New Player seed 9859608359 = the exe's
  ROM byte for byte, 14-16 s on the PC with the ROM. **A seed number gives BC's exe's game**: BC
  reseeds (`seed + counter`) before each stage, so a ROM-free stand-in only has to keep its own
  stage's draws.
- **The exe's own seed** (what `test_bc.BcParity` and 15 of `test_bc_battle`'s tests compare with; without it they skip):
  `build/beyond-chaos/Beyond Chaos CE 6.1.3 (New Player) 9859608359.sfc` and its `.txt`, beside `pr/`, never in git. To
  make it: a folder with a copy of the release's `custom/`, and in it
  `beyondchaos_console.exe "source=<vanilla .sfc>" "destination=<folder>" "seed=CE-6.1.3|normal|<New Player's flags, as in
  BC's config.py>|9859608359"` with a few line ends on its input (35 s); rename what it writes. Remade 2026-12-24: equal
  byte for byte.
- **Generator** (`tools/bc_run.py`, `bc_seed.py`): BC's `randomize()` in process on buffers, then
  the shared porter, into a seed folder of full tables + text + changed files (as `wc_seed.py`,
  `wc_live.py`). ROM-free next (as WC: `bc_basedata.py` traces what BC reads, ships the ROM's
  data tables only; graphics/text/maps/code BC only rewrites get stand-ins).
- **Kit first**: the seed system (flag model, options screen, generator runner, seed library
  with live apply and save hooks, data folder, title-menu entry, pad input) and the SNES-parity
  battle code BC needs as-is (ATB, status ticks/clock, autobattle, encounters, the Veldt) move
  from `plugin/WcPlugin` into `plugin/PrKit`, opt-in per plugin, WC switched over and kept green.
  Shared features (natural magic, skills following commands, esper bonuses, Colosseum, rages,
  steal, exp/gp/mp boosts) after.
- **New**: custom commands (`w`; BC writes them in assembly, here plugin code); item specials;
  ~30 codes (nicerpoison doesn't apply); light events (worringtriad, r, notawaiter,
  lessfanatical, regionofdoom, mimetime, thescenarionottaken, j, k).
- **Names**: no SNES abbreviations ("R-Ice", "CleanSw", "BehemothSui?"): BC's naming code is
  patched at seed time to give full names in the PR's words (its spell, item, esper and monster
  names; "Random Ice", "Clean Sweep"), limited by each window's pixel width (proportional font;
  the PR's own translations fit 11-13 characters in the battle command window), not a count.
- **Sprites** (`makeover`: ~670 SNES 4bpp sheets + 40x40 portraits + palettes -> the PR's 32x32
  field/battle frames and 40x40 portraits at seed time; also gives WC custom sprites),
  **monsters** (`remonsterate`: 13,418 PNGs swapped in through a plugin hook), **palettes** (`c`,
  `p`, `n`: recolouring the PR's RGBA art, built in the kit for BNW's ~220 recolours too).
  BC's battle frames and monster images use one texture per sprite, matching the PR battle
  renderer's full-texture UVs; field frames remain in atlases. A packed battle sheet made both
  party and replacement monster sprites look scattered; two in-game captures verified the fix.
- **Music** (`johnnydmad`: ~380 MML songs, ~500 BRR samples): FF6's SNES sound driver can't ship,
  so the plugin emulates the SNES sound chip and re-implements the driver from the community
  disassembly, streaming songs in place of the game's track (fades, battle music, resuming
  after a fight, the volume setting). FF6's own songs in BC's shuffle use the PR's `.mab` files.
  Checked against `tools/snes_harness.py` on the same seed. Opera (`alasdraco`) later.
- **Ask before releasing**: the sprites, monster images and samples are from other games (BC
  ships them openly): ship them in the zip, or fetch BC's release on the player's machine?

Done 2026-11-20 (the first stretch):
- **The kit's seed system** (`plugin/PrKit/Seeds`, opt-in `<PrKitSeeds>true</PrKitSeeds>`, namespace
  `PrKit.Seeds`): `Flags.cs` (WC's flag model, now also BC's `name:value` style, special values like
  "random", conflicts, requirements, child rows, modes), `SeedLibrary.cs` (seeds on disk, live apply with
  file swaps and cache eviction, the startup apply, the save/load hooks that keep each save's seed; a
  mod's own rules as callbacks), `SeedGenerator.cs`, `SeedScreen.cs` (the options screen; a mod
  subclasses it), `PadInput.cs`, `TitleMenuEntry.cs`, `ModDataDir.cs`, `ChestBattles.cs` (chests a seed
  made monster boxes). Python: `tools/seed_live.py` (managed tables/files, the baseline) and
  `seed_info.py` (Coliseum, esper bonuses, Runic/Bushido weapons, MagiTek, monster chests), with
  `wc_live.py` / `wc_seed.py` on them. **WC on it**: WcFlags.cs moved to the kit; WcSeeds, WcGenerator,
  WcInput, WcTitleMenu and WcDataDir are facades over the kit's classes (same names, same logs);
  WcScreen (with the Track pages) stays WC's until it moves onto SeedScreen. Checked: WC's baseline and a
  Moogle Cup seed byte-identical before/after, Wc.Tests 416 strings identical, and the BNW
  coordinator's headless WC run on the refactored plugin: 0 failures (seed made in game and applied,
  New Game checks). **The SNES battle rules too** (same day): `PrKit/Ff6/SnesAtb.cs` (ATB fill, command
  waits, Jump's air time), `SnesStatusTicks.cs` + `SnesStatusClock.cs` (Regen/Sap/Poison on the SNES's
  clock, the status timers), `SnesAutobattle.cs` (auto-battle with commands the PR knows only as an
  accessory's), moved by name from WC's WcAtb/WcStatusTicks/WcStatusClock/WcAutobattle; each has `On`,
  `Testing`, `Tag` and perf hooks a mod sets (WC: `WcParity.cs`; BC: on in a BC game with a seed).
  WC builds, Wc.Tests identical. Headless on the kit's code (PC test runner): status_ticks passes (Regen and
  Sap every 8.519 s, Poison every 17.039 s, Haste's Regen 6.39-6.92 s, Poison ticking mid-Jump, nothing
  while stopped); atb's rates all = the SNES's, its 2.5 s "real fill" read 0.84 of real time on a busy PC
  (it divided by real seconds; the gauge fills by game time: the check now uses game time, rerun pending);
  turn_cycle, status_timers, mug_auto, snes_rules queued (WcTest runs one check per launch). Left WC's: WcEncounters (WC's vanilla tables; BC will read its
  rates from its ROM as BNW does, `port_encounter_rates.py`), WcVeldt (BC's Veldt table already lists
  every copy of a formation: port_veldt), and the shared features (natural magic, esper bonuses,
  Coliseum, rages, steal, exp/gp/mp boosts): BC needs those next.
- **Generator**: `tools/bc_run.py` (BC on buffers, web mode with the console's two path globals set),
  `bc_seed.py` (`--seed --mode --flags --preset --out [--keep-port]`; ~20 s on the PC, 16 of them BC),
  `bc_live.py` (BC's baseline: the shared one plus the Veldt's misc asset, which BC's formations
  change), `bc_bundle.py` (Magicite folder + baseline; no player bundle yet), `bc_flags_export.py`
  (115 flags, 10 sections, 6 modes, 7 presets; labels in the PR's words, a port status per flag). The
  porter's `PR_SEED_LIVE=1` (port_chests.live_seed): a live seed adds no files, so chests a seed made
  monster boxes are left to the plugin (`seed_info.monster_chests`, 21 in the test seed).
- **Plugin** `plugin/BcPlugin` (BeyondChaos.PR 0.1.0): the title menu's "Beyond Chaos" entry, the
  options screen (Mode row, numeric seeds as BC's, mode-forbidden flags dimmed), seeds made in game and
  applied live, saves keep their seed (own save files: ModSaves "BeyondChaos"), monster-box chests,
  monsters on BC's own SNES AI (the kit's SnesAiHost), harness commands `bc`, `bcgen`, `bcapply`,
  `bccheck`, `bcscreen`. Headless run (2026-11-20, `tools/bc_testinstall.py install|restore` around it:
  deploy.sh knows no third game-data mod, so BC goes back to the shelf after a test): seed 9859608359
  made in game in 26 s and applied live (18,253 rows in 21 tables, 0 failed, 2,413 texts, 473 files;
  164/164 sampled rows and every file match), vanilla and back, the screen's self-test (11 pages, 112
  rows, 560 steps) and controller flow, no exceptions, saves blocked. Not run yet: a BC battle.
- **Names** (`tools/pr_names.py`, in the porter for items and skills): a changed SNES name that is the
  same thing's SNES name (perhaps cut short, perhaps with BC's "?") gets the PR's name: "BehemothSui?"
  -> "Behemoth Suit?", "Titanium?" -> "Saucer?", "Fire Knuckl?" -> "Burning Fist?"; BC's Bushido names in
  the skill table's spare slots are no longer taken for renames (Fang stays Fang). A name of BC's own
  (Raiden, its monster names) stays. Commands get theirs with the custom commands (BC's meaning of each
  is recorded at seed time; widths measured in game with the game's font: its font bundles are
  obfuscated with a fixed keystream, so offline metrics aren't available).
- **BC's commands** (`tools/bc_commands.py`, `plugin/BcPlugin/BcCommands.cs`): BC's command maker is
  wrapped where it names each command (`CommandBlock.newname`: no draws, the ROM stays the exe's) to
  record what each does; each becomes the PR command row of its slot (BC replaces a command for
  everyone who has it): one skill = a direct command running that ability (as Pray or Shock: no
  submenu, no MP); a random skill = a new ability on the PR's own random-ability function (46, as
  Bar-Bar-Bar) with a new random group carrying BC's odds; N times / chain / combo = the first act from
  the row, the rest queued by the plugin as copies of the player's act (`BattleActExection.
  SetBattleActData`; a combo's second act gets skill B). Names in the PR's words: the test seed's are
  Random Dance, Chain Valigarmanda, Magitek Laser + Carbuncle, Tsunami (BC's CleanSw), Arise +
  Cyclonic, Random Magic, Libra (Scan), Random Ice. Widths: harness `textwidth` measures with the
  game's own fonts, `tools/bc_names.py` compares each BC name with the widest name the game shows in
  that list in any of its Latin-script languages. Harness `bccommands`, `bckeep`, `bcuse SLOT CMD` for
  battle checks. In game (PC test runner, 2026-11-20): all 8 rows as written (`bccommands`, no mismatch);
  Random Ice used in the opening battle: its ability 7732 (function 46) rolled Absolute Zero (324), which
  then hit. Repeats and combos: rerun pending (the first battle's monsters died before them). BC's command
  targeting variants (self, random, everyone) aren't carried (the ability's own targeting is used).
  Widths: the battle command list's boxes are 256 px at size 32 with best fit (the game's menus shrink a
  longer text instead of cutting it; even its own French skill names overflow their 215 px box): every
  name of the test seed fits but Magitek Laser + Carbuncle, shown at 88% (`bc_names.py report`).
- **ROM-free** (2026-11-20, bc-seeds): a seed is made with no SNES ROM, = BeyondChaos.exe's. Tools:
  `tools/bc_trace.py` (record: every random draw, by generator and line, and every ROM byte BC reads, by
  the BC function that read it; whole-ROM copies apart; `diff` stage by stage; `port`: what our porter and
  post-steps read of both ROMs), `bc_basedata.py` (the shipped data, `data/bc_base.bin`, by category),
  `bc_romfree.py` (stand-ins), `bc_parity.py` (a seed made on the ROM and ROM-free, folders compared; `--codes SEED`:
  a handful of seeds covering every option no preset has, which the traced presets can't vouch for);
  `bc_seed.py` runs ROM-free wherever there's no ROM (FF6_BC_ROMFREE=1/0 forces it).
  - What BC reads: 330-370 KB per seed of 82,000-186,000 draws (New Player, Intermediate, Advanced,
    Chaotic presets traced; 44 reseeded stages each, plus remonsterate's own generator). The earlier
    "whole ROM" was johnnydmad's and the opera's `fout.read()`, the checksum and the bank-00 mirrors: copies.
  - Not needed for a single draw (stand-ins, all four presets, every draw equal): character sprites and
    portraits (makeover copies them), dialogue, location names, the sound program (johnnydmad checks 16
    bytes of it: BC's own constant put in place), the opening (its transformers re-run; the Magitek
    palette only through its 32 bytes' brightness classes), game code BC's patches check (validation
    not enforced, as BC's noverify patches; remonsterate's own in its child process too).
  - Needed and shipped (215.9 KB, 96.5 KB compressed): data tables 104 KB (as WC's, plus a few tables
    inside the code banks: encounter rates and roll, battle palette numbers, moulds, portrait pointers,
    battle songs); palettes 24 KB (BC's recolouring draws per colour hue/brightness class: c, p, makeover);
    map tables 37 KB (event triggers, NPCs: makeover recolours NPCs by sprite/palette number; entrances);
    event code 1 KB (bytes BC checks or walks: auction house, dragons, recruits, esper scenes); code 45
    bytes (bits BC patches, what bc_codes checks); shapes 50 KB: the monster sprites remonsterate keeps,
    reduced to "blank or one marker pixel" per 8x8 tile (its draws depend on how many different shapes
    there are, so a retry after "out of stencil slots" happens as on the ROM) — no art.
    The user's call (asked 2026-11-20 via the lead): ship palettes/maps/events/code as data, or derive.
  - Fixed on the way: `bc_run.run` returned BC's pre-remonsterate output buffer (remonsterate hands back a
    new one; the exe writes that one). BC's console exe can't make remonsterate seeds at all (its child
    re-runs the console's argument parser): remonsterate's exe parity rests on the source.
  - The porter's `port_sprites` finds a monster's sprite by its graphics pointer for BC
    (`profile.sprite_identity = "pointer"`), not by 96 bytes of its tiles (no graphics ROM-free).
  - `bc_seed.py` serializes its port step (`mods/BCSeed.lock`): several generators at once on the dev PC
    clobbered each other's mods/BCSeed.
- **Player bundle** (`tools/bc_bundle.py`, modkit.json bc: `package_leave_out`, `package_magicite: false`,
  `player_setup: bc_gamedata.py`): generator/python (CPython + Pillow), tools/ (the closure of bc_seed and
  bc_gamedata), bc/ (BC's source at 27de07a, no GUI/tests, its LICENSE), bc_home/ (custom/, remonsterate/),
  data/bc_base.bin, the recipe (tools/gamedata.py: the kit's, from WC's), bundle.json last.
  `--dev`: only the baselines and the Magicite folder. BcPlugin runs `bc_gamedata.py setup` first thing
  (PrKit/Seeds/GameData.cs). BC's art from other games: one setting (`FF6_BC_ASSETS` bundle|release;
  tools/bc_assets.py fetches the pinned packs BC's own updater installs: BeyondChaosSprites 3.8,
  BeyondChaosMonsterSprites 3.1, the release's custom/opera, music/samples at 27de07a; every file sha1-checked).

### Sprites (bc-sprites, 2026-11-20/21; tested in game: bc-art-1, bc-art-2, bc-art-2b PASS 2026-11-21)

- **Sprites** (bc-sprites, 2026-11-20): BC's makeover / `s` / `c` per SNES sprite slot, captured as BC chooses (its
  get_sprite_swaps and manage_palettes wrapped, no draws) and read from its output (palette indexes, palettes,
  portrait ids). The PR's character art is SNES-sized, so BC's 677 custom sheets go in 1:1 (kit
  tools/snes_charsprites.py: pose map of every PR frame, portraits, packing); vanilla art moved between slots is
  the PR's own, recoloured with BC's palette (Lab, per-slot shades). Served live by the kit's ArtSwap (by address,
  atlas and new keys), from the seed's sprites/ folder: no Magicite files, no restart. remonsterate: each picture
  as remonsterate converts it, on a monster image key of its own, placed where the SNES draws it, with a bestiary
  thumbnail. `c`+`m` monster palettes: the PR's images recoloured per seed. `n`: the PR's window sprites in BC's
  window colours. `p`, `c`'s maps, `g`'s scenes, `slowerbg` and `removeflashing`: `bc_looks.py`, below. Merchant's slot has no PR art. Themed modes
  (suplexwrecks, bravenudeworld, quikdraw, halloween, kupokupo) come through the same change_to. alasdraco's
  singers on the PR's opera NPCs and in the opera's own scenes, with BC's thrown thing. `y`: partly; the Shiva/Ifrit/
  Tritoch fights keep their PR look (BC draws them as the replacement esper's SNES summon graphic, which a
  ROM-free player doesn't have; the PR's summon art isn't monster-image art).

### Light events (bc-events, 2026-11-20/21)
- **How**: `tools/bc_events.py` rewrites each flag's PR scripts and map files per seed into the seed folder; the
  baseline has them as vanilla's (`bc_events.files()`, own scripts Exit-only, own entity layers empty). Its new lines go
  in as BC_EV_* keys in the seed's system_en; it rewords the PR's own lines in the seed's story_mes_en (the baseline
  restores `bc_events.story_keys()`); it edits tables (monster_party, script); and it writes `bc_events.json` for
  `plugin/BcPlugin/BcEvents.cs` (SysCalls "BC:join/pay/reserve/leave/gil/log" and hooks). BC's choices are read from
  BC's own output or captured as BC makes them (`bc_events.prepare`: the clock's shuffles, the WoR recruits, the
  opera's dialogue variables). Nothing is drawn by us, so a seed number stays the exe's game. It's ROM-free: no reads of
  the ROM's dialogue (bc-seeds' parity runs: the same seed folder with and without the ROM). Flags fail one at a
  time: a flag that throws is left as the game's own, and the rest still apply.
- **Per flag**:
  - `j`: the Phantom Forest's doors from BC's exits, the train exit moved, the forced walk to the spring cut.
  - `k`: the Zozo clock's answer from BC, and BC's 8 hints on the townsfolk's own lines.
  - `lessfanatical`: the Cultists' Tower parties lose their magic-only battle script (9024 -> 0).
  - `regionofdoom`: the Falcon's wheel offers "(Find Doom Gaze.)", which lifts off into the PR's own sky fight.
  - `shadowstays`: the PR's Shadow-leaves draw always says stay.
  - `rushforpower`: Vargas' HP and AI, as data.
  - `h`: the final battle's three parties at random, with no menu.
  - `airship`: the Blackjack waits outside Narshe after the moogles, and the Falcon is ready at the collapse. The
    Floating Continent is always on the Blackjack's wheel, and 13 chocobo stables call the airship.
  - `worringtriad`: the opening goes straight to the World of Ruin at Albrook. It uses the PR's own World of Balance
    end state (300 story flags), Celes and BC's free character at BC's levels, BC's items, espers, gil and Lores (the
    Lore holder learns them on joining).
  - `notawaiter`: 157 vanilla scenes cut to what they do (the kit's `tools/pr_scene_cut.py`). Banon gives BC's two
    items, and the Mobliz letters can all go at once for 2,500 gil.
  - `r`: the World of Ruin recruit scenes recast for BC's characters. That covers the named join/naming/reserve calls,
    character checks, NPC sprites and the name boxes, plus a naming screen for a newcomer who was never named. BC's
    Falcon character joins when the Falcon rises.
  - `mimetime`: Gogo waits in BC's World of Ruin room disguised as BC's character, in an entity layer and talk script
    of our own (script table rows 9200-9211). With that character in the party he gives the Zone Eater's own lines
    and joins. With `o`, `w` or `t` the Zone Eater holds Gau instead, speaking his own PR lines from the Veldt.
  - `alasdraco` (text): BC's cast, factions, pronouns and thrown item in 41 of the PR's own opera lines and the
    roles' name boxes. Only words change, so the sung lines keep the music's timing.
- **Not carried / later**:
  - `airship`'s party menus without the forced Locke/Celes: the PR fixes those members in game code, not data.
  - `worringtriad`: the seed guide never shows, because it waits for the opening.
  - The name boxes (story_cha_en, for `r` and `alasdraco`) wait for one kit edit: PrKit LiveData routing a seed's
    story_cha file to the speaker table (with the kit lead). Until then `bc_events.SPEAKERS_LIVE` is off.
  - `thescenarionottaken` → bc-13; `morefanatical` → bc-12 (with `d`).
- **Story flags**: ScenarioFlag4 0-31 are Beyond Chaos's own (`bc_events.BC_FLAGS`). No vanilla script touches
  ScenarioFlag4 0-131; Worlds Collide uses 0-131 only in its own games. In use: 1 = Doom Gaze search pending
  (regionofdoom), 2 = Gogo found (mimetime). Script table ids 9200-9299 are bc-events' (9200-9211: Gogo's rooms).
- **Tests**: `tests/test_bc_events.py` (17, offline, on BC's real output for seed 9859608359; ~15 s with its cache).
  In game: harness `bcev` (flags, map, party, owned, gil, Lores, battle state), `bcflag`, `bcevgen`, `bcjoin`,
  `bcanswer`, `bcgil`, `bcmsg`, `bcskipnaming`, `bcfinalparty`, `bcselects`.

## Findings for other BC sessions
- In a ROM-free seed BC's output has zeros where BC didn't write and the ROM had graphics, text, code or
  music. Read BC's choices (wrap at seed time, or its spoiler log), BC's own files, the PR's art. If a
  tool needs another small vanilla data table, add it to `EXTRA` + `RULES` in tools/bc_basedata.py (or ask
  bc-seeds), then `tools/bc_basedata.py build`; check with `tools/bc_parity.py` (a preset, and `--codes`).
- Told: bc-sprites (portraits from graphics; portrait pointers added), bc-music (song/sample tables;
  battle-song slots added), bc-events (event bytes from BC's output).
- **BC's "?" items** (the user: "what does the question mark mean though? ... BC is unparseable", then "? is
  fine if that's what it means"): `questionablecontent` marks equipment BC's item randomizer changed, and
  only BC's spoiler log says how. `tools/bc_items.py` writes it into each such item's description in the
  PR's words, from BC's log (spells cast when used / on a hit / taught, elements, special features) and the
  seed's PR tables next to the game's: "Behemoth Suit?: Changed: Casts Death when used in battle (and
  breaks); Defense 92 (was 94); Magic Defense 63 (was 73); Strength +5 (was +6)." (30 items in the test
  seed; at most ~150 characters, element changes grouped.)
- **A guide for newcomers** (the user: "if there are many signifiers like this, we need to add a tutorial at
  the beginning (right after the controls tutorial)", then "explain what Random and Chain means. basically
  explain everything a new player might not know about beyond chaos"): `tools/bc_guide.py` writes each
  seed's guide into bc_seed.json, built from its flags and data and only for what the port carries: an
  opening page, each of the seed's new commands (what it uses, a Random command's skills with their odds,
  which command it replaced), the command words (Random, Double/Triple, Chain, A + B), shuffled commands,
  characters, rerolled equipment and the "?", espers, battles, treasure and monster boxes, dances, names,
  dash, the boosts (23 pages in the test seed). On the Beyond Chaos screen now ("Guide to this seed", a
  row a topic, its text in the help box; built, not yet seen in game). In the game right after the opening
  controls tutorial, in the game's own message window: built by the old BC session before it handed over
  (2026-11-20): the opening's last scene (sc_e_0001_5, map 3) ends in ShowHelpAndExit (the controls
  tutorial); when that help closes, `BcGuide.cs` starts `sc_bc_guide` (listed in Map_20010's package.json by
  the baseline, its lines BC_GUIDE_00.. set per seed by `bc_guide.write_in_game`): a Yes/No question, then a
  "-Title-" page a topic, as the Narshe school's lessons (25 messages for seed 1234567890). Kit:
  `PrKit/MapScripts.cs` (Current, Busy, MapId, Start) and the harness's `script` on it plus `speed [x]`
  (Time.timeScale, to fast-forward long scenes in tests). Offline tests pass; in game: bc-guide-1, queued.
- **Codes that are data** (`tools/bc_codes.py`, run by bc_seed.py on the seed's full tables):
  `dancelessons` (the PR's off-terrain dance step groups 37-44 lose the stumble, ability 262 at 50; the
  steps keep their odds between them). `expboost`/`gpboost`/`mpboost` were data all along (BC writes
  the monsters' EXP and gil and the formations' AP; the porter carries them). Equipment: the porter
  carries BC's weapon effects (27 in the test seed); left for the plugin: MBlock bonuses (7 weapons),
  7 armor procs, 3 relic bits.
- **Tests**: `tests/test_bc.py` (every flag on the screen; every string the screen makes, 348 from
  `plugin/Bc.Tests`, read by BC's own parser as meant; BC's source = the exe's ROM; BC_SEED_TEST=1: a
  seed folder's shape), `PR_MOD=BCSeed tests/test_mod.py` after `bc_seed.py --keep-port` (48 run, 0
  failures).
- **Light events, how**: the kit's SNES event decoder and SNES -> PR script translator (tools/snes_events.py,
  event_translate.py, MODDING.md "SNES events -> PR scripts"; owned by the ted-events session) read BC's
  event patches as they are on its US-layout ROM, so worringtriad / notawaiter / lessfanatical etc. start
  from translated scripts, with the translator's `SysCall "SNES:..."` stubs left for the plugin.
- **Next**: the parity battle code into the kit (BC needs it as WC does), BC's custom commands (`w`)
  with full names, item specials, the small codes, ROM-free + the player's bundle (ask about shipping
  BC's sprites/images/samples first), then sprites and music.

**Workstreams** (2026-11-20, the BC lead session, started by the BNW coordinator; at most 4 BC children at
once; owners in the BC table under Status; the lead's notes, with each child's files, are `bc-lead.md` in the
shared side-session notes folder; children keep their findings in `bc-<name>.md` there and the lead merges them
here):
- **bc-seeds**: the ROM-free generator (BC's data tables only, stand-ins where BC only rewrites, a parity
  check per stage), the player setup and bundle (bundled Python, game-file copies made on the player's
  machine, `kit.py package bc`), the data flags still partly or not ported, WC's plugin features BC's data
  needs moved into the kit.
- **bc-battle**: custom commands in battle (repeats, combos, targeting, the command-maker codes), item
  specials and break codes, the small codes that are plugin code, then the junction effects; a BC self-test
  registry so one headless battle checks many.
- **bc-sprites**: makeover (BC's SNES sheets to the PR's field/battle frames and portraits, a pose map any
  FF6 mod can use), remonsterate (BC's monster images on the PR's monster image keys), palettes (`c`, `p`, `n`).
- **bc-events** (started from a card by the user, 2026-11-20, after the user lifted the child cap): BC's light events on the kit's SNES event translator.
- **bc-junction** (started the same way): BC's junction effects (6 flags, ~57 SNES patches), moved off
  bc-battle so they run in parallel.
- **bc-music**: the kit's SNES sound player (`PrKit/Snes`: an S-DSP and FF6's driver re-implemented, PCM
  streamed in place of the game's track; T-Edition's songs will use it), BC's songs per seed.
- **The lead**: the plan, this table and the progress page, integration; the guide in game after the controls
  tutorial; light events; testing and release; the cave modes, `d` and strangejourney after Normal mode.
- **The user's answers** (2026-11-20): BC's art and samples from other games (custom/ sprites, remonsterate/, music/ with
  its samples) ship in the player's zip ("i've gotten permissions from every mod owner so you can go ahead and bundle
  any art/assets/music"); the generator's data file ships the ROM's data tables plus ~62 KB of palettes, map tables and
  event bytes ("yes you can ship the 62kb"). Never shipped: the SNES ROM, any other SNES data, the PR's own files. FF6's SNES sound driver and its built-in instrument samples may ship (the user: "i have permission for the SNES sound drive and build-in instrument sounds").
- **Codes with no meaning in the PR** (2026-11-20, bc-battle's list, the lead agreed; shown as n/a with the reason on
  the BC screen): sketch (an SNES memory-corruption glitch), relicmyhat (the PR's equipment and shop screens already do
  it), tastetherainbow (SNES aura palette cycling), and `b`'s SNES-only fixes (the random-table shuffle, X-Zone/Runic hide, Imp
  skimp, Gogo portrait, item-return buffer, Flyaway, death abuse, Allergic Dog, stacking immunities, Banon's Life 3: each read
  in the PR's code 2026-12-24, the audit's (e2) rows; `b`'s data parts are carried). equipanything is "partly" (bc-battle's BcEquipAnything: in a BC game with the code any weapon, armor or relic can be
  held in a hand, by anyone; left out: consumables, since a PR equip slot holds a weapon or an armor row). Re-homed: morefanatical to the `d` row, thescenarionottaken to its own row, espercutegf to bc-junction.
