# Beyond Chaos port: feature audit against BC CE 6.1.3

Audited 2026-11-21, measured again 2026-12-24 and, the caves, 2026-12-26 (repo branch `base`, on release 0.1.17): every partial, missing and
left-out row against the code, and the in-game logs since 2026-11-24 for the ported ones. The total is
**89.3% by feature and 85.5% by area** (the dashboard's weights; sections 2 and 5: `python -B tools/bc_audit_doc.py --write`
counts them from the rows). This file is the mod's own list of what is done: change a status by editing its row, with its
evidence, then run that tool and `tools/bc_flags_export.py` (the seed screen, the guide and the release notes read the
flags' statuses from here).

- **What BC does**: Beyond Chaos CE at commit 27de07a (= BeyondChaos.exe 6.1.3), `mods/beyond-chaos/src`: `options.py`
  (every flag, mode, conflict and requirement), `randomizer.py` `randomize()` (every step, the unconditional ones
  included), `patches.py`, `myselfpatches.py`, `config.py` (presets), `README.md`, the GUI, the changelog, `tables/`.
- **What the port has**: `tools/bc_*.py`, the kit's porter (`kit/pr/tools`), `plugin/BcPlugin/*.cs`, the kit's plugin code
  (`kit/pr/plugin/PrKit`), the offline tests, and the in-game results in the workshop's `pr/build/test_logs`.
- **Path shorthand**: `BC:` = `mods/beyond-chaos/src/BeyondChaos/`; other paths are relative to `pr/`; `logs/` = the
  workshop's `pr/build/test_logs/`; `notes/` = the first BC sessions' notes (not in git). Line numbers are the first
  audit's: search for the name.

## Status rules

| Status | Meaning |
|---|---|
| `tested` | Ported, and an in-game PASS line exercised the feature's own effect (the Note says which part when only part was). A line in a failed run counts only if the line itself shows the effect. A regex hit on a `STEP FAILED` line does not count. |
| `ported` | Code exists (offline tests at most, or the in-game check failed or never ran). |
| `partial` | Part of it is ported; the Note says which part is missing. |
| `missing` | No port code. Work deferred to "later" counts as missing too. |
| `left out` | Deliberately not ported. The Note gives the reason, says where it was decided, and says whether the reason holds. |
| `n/a` | Has no meaning on the Pixel Remaster (PR); the Note gives the reason. |

Evidence I did **not** count as `tested`:
- bc-5's `bc-battle-commands-2` pass. QA voided it (the battle had no battle script).
- `STEP FAILED` lines that matched a pass regex: bc-ev-A `map 1 cell`, bc-ev-D `ScenarioFlag4 2 = 1` and
  `ScenarioFlag3 4 = 1`.
- bc-ev-A's `battle players ... 6[` line. It was meant for `rushforpower` but came from the `h` final-battle step.
- `owned [...12]` in bc-ev-D, which was the previous run's state.

Lines from bc-5's self-test and music runs, which QA flagged, **are** counted where the line names an effect that
was observed: `informativemiss`, `norng`, `johnnydmad`, and also `levelcap`, `mementomori` and `equipanything`,
though those three are `partial` anyway. The weighted figure below is also given without these lines.

## 1. Checklist

### (a) Flags (the 23 letter flags, BC's "core" section)

| Feature | What BC does | Status | Evidence | Note |
|---|---|---|---|---|
| b fix_exploits | Bug and exploit fixes: shuffles the random table, Setzer's slots (with w), Vanish/Doom, Evade/MBlock, X-Zone, Imp Skimp, Allergic Dog, Flyaway, death abuse, Gogo's portrait, item-return buffer; with f it also changes the encounter rates | ported | BC:randomizer.py:2173-2189, :5606-5607, :5957-5961; slots and encounter rates through the porter and `BcCodes.cs:93-127`; item 19 checked in the remaster's code, `bc.items.dog` | Vanish/Doom and Evade are n/a because the PR already fixes them (docs/engine.md:28, :51). Not the PR's bugs either, each read in its code (rows of (e2)): X-Zone, Imp Skimp, Flyaway, death abuse, Gogo's portrait, the item-return buffer, stacking immunities, Allergic Dog. |
| c random_palettes_and_names | New character palettes, monster palettes and shapes (with m), new names, dungeon/town and world-map palettes | partial | `bc_sprites.py`, `bc_monsters.py:252-262`, porter `character_names`/`monster_names` (bc_seed.py:137-138); the map palettes: `bc_looks.py` over the kit's `ff6_palettes.py`, `RoomColors.cs`, `BackdropLooks.cs`; `test_bc_looks.py` | Rooms, battle backgrounds, the World of Ruin and the esper world take BC's palettes: the seed holds color rules (about 40 KB), the plugin repaints the game's own tile sheets (2026-12-24, offline). Missing: the people of the towns. On the SNES they share the characters' palettes, so BC's new ones color them too; here only the 22 character slots change (gap 40). |
| d random_final_dungeon | Kefka's Tower rebuilt from shuffled rooms (`towerrandomizer`), plus the secret dirk item | tested | tools/bc_tower.py, the kit's room_clones.py; tests/test_bc_tower.py (five seeds: every door BC joined leads there and none leads nowhere, each party reaches the last room and its switches); batch bc-tower | In 6 of the 7 presets. The rooms are copies of the player's own (map ids 644 on) with BC's doors, battles, chests, boxes, song and Warp rule; Narshe's school guard is the healer. In game, seed 12: parties 2 and 3 door by door to the last room, a battle and a monster box in copied rooms, the hidden room's chest, the healer, (logs/20261226-002913_bc-tower2@laptop+bc.harness.txt, logs/20261226-055341_bc-tower3@laptop+bc.harness.txt, logs/20261226-072833_bc-tower4@laptop+bc.harness.txt), and the game's own tower back without a seed (logs/20261225-234014_bc-tower@laptop+bc.harness.txt `bc-tower-undo`). PR maps 549 and 570 have battles because BC gives them some (SNES 337 and 411). With strangejourney BC's own door shuffle undoes the tower, here too. Not carried over: the fog and cave-water layers BC draws over some copies, a dog no one can reach, and Narshe's school still opening on a dead end in the World of Ruin. |
| e random_espers | Esper spells and level-up bonuses; a new "LV + 50%" bonus; the Ragnarok event | tested | porter (esper learning rows), `seed_info.py` and the kit's `Ff6/SnesEsperBonus.cs`, `bc_gifts.py`; logs/20261202-195243_bc-shared-hooks.harness.txt "ok: code 7, level 3 -> 2 (wanted 2)", "ok: code 8, level 3 -> 4 (wanted 4), EXP 305" | Exercised: BC's two new level-up bonuses (code 7 is LV -1, code 8 is LV +50%). A seed's own spell lists and the Ragnarok event ran offline only. |
| f random_formations | Formations, formation sets, hidden formations, dragons; encounter rates (with b) | ported | porter, `bc_battle.py:27-30` (encounter rules), `BcCodes.cs:93-127` | No in-game line exercised a seed's formations. The harness forced battles by id. |
| g random_dances | Dance steps, dance names, dance backgrounds | tested | port_dances (steps), `bc_data.py` `dance_names` (names), `bc_data.py` `dance_backgrounds` (BC's background-to-dance table, 2026-11-24), `bc_codes.py:21`; the scene a dance puts in place: `bc_looks.py` over the kit's `EffectBackdrops.cs`; `test_bc_looks.py` | The backgrounds BC gives another dance (Colosseum and Thamasa) reach the PR's learning rows (offline test), and each dance shows the terrain BC drew for it. A terrain the PR has no picture for leaves the dance its own (generate.log says so). In game: "effect backdrops: 5 scenes changed", and the pictures show other places behind the same dances (logs/20261225-234014_bc-visuals-after@laptop+bc.harness.txt `bc-visuals-after-dances`). |
| h random_final_party | The final battle's three parties at random | tested | `plugin/BcPlugin/BcEvents.cs:183-221` | bc-ev-A's "final parties: 3 9 2 1 \| 4 5 7 6 \| 10" came from the harness's `bcfinalparty`, which calls RandomFinalParty() directly. The game's own hook (OrganizeLastBattleParty) wasn't exercised, and `battle 436` crashed in EncountBoss. Tested through the game's own menu: logs/20261121-055912_bc-ev-save-2.harness.txt (bc-9b) bc-ev-hmenu, sc_e_1003_3's パーティ編成：ラストバトル then "final battle's parties at random (h): 6 2 12 9 | 1 5 7 3 |" (2026-11-21). |
| i random_items | New item stats, elements, spells cast and taught, breaks and procs, specials; throwable weapons; Tintinabar unhardcoded; extended breaks; auto-equip | tested | `bc_items.py:336-422`, `BcItems.cs`; in game: logs/20261121-010252_bc-data "[bc] Runic/Bushido weapons: runic: 51 -> 90; bushido: 28 -> 90"; build/test_logs/20261121-053947_bc-data-2@laptop.log:176-177 "PASS bc.data.weapons: runic: the seed's 90 weapons" (bc-data-2, laptop: the Runic/Bushido weapon lists tested); relic effects: `bc_items.py id_effects`, `BcItemEffects.cs`, the kit's `Ff6/ItemTables.cs`, `Ff6/SnesItemEffects.cs`, `tools/item_tables.py`; test_bc_battle.ItemEffects | Every relic effect follows the item BC gave it to: the 27 the PR keys on an item's id (step healing, dash, encounters, x2 EXP and gil, steal, the Gauntlet, MP criticals, ...) through the kit's item tables, and the three the PR has nowhere (evade at random, Reflect at Near Fatal, the dearer MP critical). Gear BC made teach spells teaches them. The Tools and scrolls that cast do it from the battle Item list. Worn Stop, Sleep and Near Fatal are given once at battle start, as on the SNES. BC's "Fragile wpn" is an MP critical and never breaks: the SNES breaks Ogre Nix only (C2/3F0E compares the item with $17), and BC leaves that code alone (test_a_fragile_weapon_never_breaks). In game (2026-12-26, logs/20261226-002913_bc-items-battle2@laptop+bc.harness.txt `bc-items-effects`): "evade at random: ok: ??????'s Evade 5 -> 67", "MP criticals: ok: weapon 95: 33 MP of 200 True, 32 MP of 20 False", "Reflect at Near Fatal: ok"; the step healing on BC's item (logs/20261225-234014_bc-items-field@laptop+bc.harness.txt `bc-items-step-heal`: Flame Shield worn, HP 1 rises as the party walks). Two small differences: gear with the Merit Award's effect opens the PR's own list of heavy gear; and when a fragile weapon's roll comes up, the SNES gives that hand no Battle Power for its further strikes of the same turn (Master's Scroll), the PR doesn't. |
| j randomize_forest | The Phantom Forest's exits shuffled; the forced trip to the healing spring removed | tested | `bc_events.py:364`; logs/20261121-025657_bc-ev-A: "bcev: ... map 353 cell 17,11" after `warp 351 2; press up` | |
| k random_clock | Zozo's clock answer and the townsfolk's hints | tested | `bc_events.py:632`; bc-ev-A: "[bc] events: call BC:log zozo clock solved" | |
| l random_blitz | New Blitz inputs | tested | `bc_codes.py:101`, `PrKit/Ff6/SnesBlitzInputs.cs` | No preset has `l`: until 2026-12-24 a player's generator lacked the table its lengths come from and drew shorter inputs than BC's (tools/bc_basedata.py `EXTRA`; now equal, `bc_parity.py --codes`). In game with seed 101: the game asked for the seed's five lists, and all 8 of its own lists are mapped (logs/20261227-045041_bc-codes-1b@laptop+bc.harness.txt `bc-codes-blitz-inputs`). |
| m random_enemy_stats | Monster stats, skills, AI (the final boss and the tutorial bosses too), names | ported | porter with `prof.snes_ai` (bc_seed.py:135), `monster_names` | No in-game check of BC's monster AI or stats. |
| n random_window | Window colours | tested | `bc_palettes.py`, `ArtSwap.cs`; `bc-mvp-window` (2026-11-24): the live menu changed from blue to seed-green, and `bcapply none` restored blue | The UI prefab kept the old Sprite reference even when ResourceManager held the seed's sprite; ArtSwap now preloads UI sprites and refreshes active/newly enabled window images. |
| o shuffle_commands | Commands shuffled between characters, guests included; natural magic; Gau auto-recruited; Rages auto-learned; SwdTech names; Flash/Bio Blaster fix; Sabin hint | tested | porter (`guest_commands`, natural learners), `bc_commands.py`, `BcSkills.cs`; logs/20261124-191431_bc-skills.harness.txt "sets [12: shared yes (4); 15: shared yes (4); 22: shared yes (1); 23: shared yes (31)]", "start lores 2; natural magic changed for [1,7,10,11]", then "wins 1" | Exercised: Bushido, Blitz, Dance and Rage shared by whoever holds the command, starting Lores, natural magic. Not run in game: Gau's auto-recruit (`bc_events.py` `gau`, offline test), a Rage learned from a win. |
| p random_animation_palettes | Spell and weapon animation palettes | tested | `bc_looks.py` over the kit's `EffectLooks.cs`, `WeaponLooks.cs`, `data/ff6_palette_use.json`; `test_bc_looks.py`; the kit's `test_ff6_palettes.py` | The effects' textures and particle colors, and the weapons' pictures, change by the rule BC's palette for that attack changed by (290 effects, 90 weapons). An effect the SNES draws in several palettes follows the first one's rule for each hue. In game: "effect looks: 9 built", and Blizzaga's burst is orange (logs/20261226-002913_bc-visuals2-after@laptop+bc.harness.txt `bc-visuals-after-battle`, picture). |
| q random_character_stats | Character stats (CharacterStats), who can equip what, command-changer relics, the Cursed Shield, guests' equipment | tested | porter (`guest_gear`: the Ghosts' and Moogles' too, since workstream `items`); `bc_items.py:401-418` (changers) | In game: a guest in BC's gear fights with it (logs/20261226-002913_bc-items-field2@laptop+bc.harness.txt `bc-items-guest-gear`: "15 Banon ... equip [114,201,261,282,290]"). One pick isn't worn: a weapon BC puts in a guest's head slot (it gives no Defense on the SNES either, C2/1033). |
| r shuffle_wor | The World of Ruin recruits recast | ported | `bc_events.py:1121`, test_bc_events `test_r_recasts_the_recruit_sites` | logs/20261121-025657_bc-ev-D failed: "script sc_e_0790 didn't start". In game: the recast name box passed (logs/20261121-055912_bc-ev-save-2.harness.txt (bc-9b) bc-ev-text "cha E0790_02_496_a_01 = Gau"); the Sasquatch scene didn't run (the party was full, so Mog couldn't join). |
| s swap_sprites | Character sprites swapped | tested | logs/20261121-010252_bc-art "bc_ff6_p001/Idle_00 ... (the seed's)" | The seed's bc_seed.json "sprites" has Terra = Relm. |
| t random_treasure | Chests, shops, the Colosseum, drops, steals, metamorphs, event gifts, starting gil, the auction's items, monster boxes, the Striker | tested | logs/20261121-033448_bc-player-2.log:178-187 "[selftest] PASS bc.data.auction: 4 sales changed", "...a fine Black Belt!", "PASS bc.data.coliseum: 255 wagers answered from the seed", :193 "gift lines naming BC's item: 11 of 11"; build/test_logs/20261121-053947_bc-data-2@laptop.log:158-178 bc-data-2 on the laptop (Chaotic 3141592653 made in 154.3 s, "coliseum ok (253 wagers)"; selftest bc.data.* 4 passed) | Exercised: the Colosseum, the auction's sales and lines, the gift lines. No auction sale or gift happened in game, and chests and shops weren't exercised. Monster boxes: a box never fights a story battle party (seed_info.BOX_SCRIPTS), and a formation the PR has no party for gets one made. **A monster in the box of an event gift** (the Sealed Gate's four, Owzer's paintings' four: BC's event command 6F), since 2026-12-24: the script says "Monster-in-a-box!", gives nothing, marks the box opened and starts the battle the kit's box resolver picks (`bc_gifts.py` `monster_boxes`; tests `BcGifts`). In game: the Sealed Gate gift's box says its line and three monsters attack (logs/20261226-002913_bc-events-ui-field@laptop+bc.harness.txt `bc-events-ui-gift-box`). A chest's box: it started no battle until 2026-12-26 (the kit hooked a method nothing calls), and fought on its party's background instead of the room's; now (logs/20261226-085518_bc-tower6@laptop+bc.harness.txt `bc-tower-box-line`). |
| u random_zerker | A random character is the berserker; the orbs go to them; Umaro's equip lock | tested | `bc_codes.py` `umaro_risk`, `blizzard_orb`; `BcCodes.cs`, `BcEvents.cs`, `PrKit/Ff6/UmaroEquipment.cs` | Umaro's equip menu passed 4/4 and the airship's unequip all four cases on 2026-12-02 (`bc-umaro-equip`, `bc-umaro-airship`), and again on the kit's code (2026-12-25, logs/20261225-220832_bc-base-field@laptop+bc.harness.txt: "relics only: Umaro True" without `u`, "Umaro False" with `u` or `q`; the airship's unequip both ways). The Blizzard Orb's spell hit all four monsters (logs/20261225-220832_bc-base-battle@laptop+bc.harness.txt, `bc-base-blizzard-orb`). |
| w replace_commands | New commands (random, chain, combo, N-times, skills) replace old ones | tested | logs/20261120-150601_bc-battle: "slot 0 uses Random Ice (command 29, ability 7732) on monster 26" | Later self-tests ran the rest (logs/20261202-203657_bc-junction.harness.txt): "combo in battle: ok: Arise + Cyclonic: 35 then 315", "chain in battle: ok", "three rounds of a combo: ok". An N-times command: "skipped (no multiple command in this seed)". |
| y randomize_magicite | Espers shuffled between locations, the lines that name them, the Phoenix Cave, the Ragnarok sword, the esper bosses' looks | tested | `bc_gifts.py:214-330`; logs/20261121-033448_bc-player-2.log:191-192 "PASS bc.data.text: the Ragnarok sword is <IC_SRD>Raiden", "Ifrit's gift line: <CT>Obtained Carbuncle magicite!"; build/test_logs/20261121-053947_bc-data-2@laptop.log:171-172 (bc-data-2, laptop: Raiden, Carbuncle magicite) | Only the text was exercised; no esper was received in game. The esper bosses' looks are left out, decided by the lead on 11-21 (notes/bc-sprites.md:17): there's no PR art. The reason holds. |
| z sprint | Always dash | n/a | docs/progress-2026-11.md:121 (the PR's own dash / Auto-Dash) | The PR has dash built in. BC's `sprint_shoes_hint` that comes with it is in (e2). |

### (b) Codes (BC's multi-letter options, by its sections)

**Sprites**

| Feature | What BC does | Status | Evidence | Note |
|---|---|---|---|---|
| makeover | Characters' sprites replaced from BC's sprite pack | tested | bc-art: "fa_ff6_p002/Default_00 ... (the seed's)" | Locke = Nakoruru (custom sheet) in that seed. |
| partyparty | Guests (Kefka, Leo, Banon...) join the sprite pool | ported | `bc_sprites.py:1-21` (BC's choice captured) | The Merchant slot has no PR group (notes/bc-sprites.md:91). |
| bravenudeworld | Everyone looks like Esper Terra | ported | `bc_sprites.py` themed modes; notes/bc-sprites.md:10-12 | Offline only. |
| kupokupo | Moogle party | tested | same | Offline only. In game logs/20261227-034236_bc-codes-1 (`bc-codes-chaos-people`): eleven moogles with moogle names (Morson, Kumama, Molulu, Moghan ...) in the menu; Mog is a person, as the code draws him one. |
| novanilla | Makeover never uses vanilla sprites | ported | BC's choice captured (`bc_sprites.prepare`) | |
| frenchvanilla | Vanilla and new sprites equally likely | ported | same | |
| cloneparty | Makeover prefers versions of the same character | ported | same | |
| quikdraw | Everyone looks like an imperial soldier; no Rage | ported | same; Rage removed by BC's command maker (BC:randomizer.py:5589-5590) | |

**Sprite categories** (made from BC's custom/spritereplacements.txt groups)

| Feature | What BC does | Status | Evidence | Note |
|---|---|---|---|---|
| animals, anime, boys, generic, girls, kids, object (7 rows, one each) | How often each category is picked (Normal / No / Hate / Like / Only) | ported (each) | BC weighs its own pick; `bc_sprites.prepare` records the result | bc_flags.json says "no" for all seven. |

**Quality of life**

| Feature | What BC does | Status | Evidence | Note |
|---|---|---|---|---|
| alphalores | Lores in alphabetical order | ported | `bc_codes.py:47` | Not seen in game. |
| informativemiss | Null or Fail instead of Miss | tested | logs/20261121-010252_bc-selftest-2: "codes: informativemiss: ok: a FAIL popup drawn in place of Miss (1)" | From QA-flagged bc-5. |
| magicnumbers | MP damage and healing in their own colours | tested | the kit's `Ff6/SnesMpNumbers.cs`, on in every seed; `BcCodes.cs` | Passed 13 self-tests on the mod's own code (logs/20261202-203657_bc-junction.harness.txt "magicnumbers: ok: the MP damage popup taken"). The kit's hook that replaced it on 2026-12-24 passed too (logs/20261225-220832_bc-base-battle@laptop+bc.harness.txt: "mpnumbers: made (damage True, healing True); [mp numbers] Beyond Chaos: on, 3 popups tinted"). |
| mpparty | Forming a party refills MP | ported | `BcCodes.cs:569-605`, `bc_codes.py:180` | Not seen in game. |
| nicerpoison | Less poison pixelation | n/a | bc_flags_export.py:129 | Plausible: the PR draws Poison its own way. A one-minute look in game would confirm it. |
| questionablecontent | "?" on changed items | tested | `bc_items.py` (the "Changed:" descriptions) | The "Changed:" descriptions, on every changed item. In game logs/20261227-034236_bc-codes-1 (`bc-codes-marks`): `Leather Cap?` in the item list, and `Changed: Attack 24 (was 26); Evasion -10.` in a description. |
| regionofdoom | The Falcon's wheel can find Doom Gaze | tested | `bc_events.py:698`; logs/20261121-042253_bc-ev-save.harness.txt 04:41:28-30: sc_e_FAoutboard -> sc_e_FAoutboard_1 -> the sky fight's script sc_b_2023, "map 2 cell 22,93 ... monsters [" | The request was later given up (the next warp), after its pass line. |
| relicmyhat | Equipment and relic menus combined | n/a | bc_flags_export.py:133 | Holds: the PR's equip screen already has all six slots. |
| removeflashing | Removes white flashes (All or Bum Rush) | tested | `BcLooks.cs` over the kit's `FlashLimiter.cs`, `EventFlashes.cs` (All) and `ActFlashes.cs` (Bum Rush); `test_bc_looks.py` | An accessibility option. The PR's flashes are its own, so All means all of them, in battles and scenes, not only the ones BC edits out of the SNES's scripts. In game: "flashes: Most, 2 of 2 removed" during a spell, and no dark flash in its picture (logs/20261226-002913_bc-visuals2-after@laptop+bc.harness.txt `bc-visuals-after-battle`). |
| slowerbg | Slower vertical background scrolling | tested | `bc_looks.py` over the kit's `BackdropScroll.cs`; `test_bc_looks.py` | BC slows two backgrounds; the PR scrolls the same two pictures (bg_ff6_08, bg_ff6_32), and they slow by BC's factors. In game: logs/20261225-234014_bc-visuals-after@laptop+bc.harness.txt `bc-visuals-after-waterfall` "backdrop scroll: 2 pictures at another speed; last BG_FF6_32: -0.9 -> -0.3", in Rizopas's battle. |
| tastetherainbow | Cycles status auras | n/a | bc_flags_export.py:134 | Plausible (the PR has its own status display); not checked in game. |

**Aesthetic**

| Feature | What BC does | Status | Evidence | Note |
|---|---|---|---|---|
| alasdraco | A random opera: cast, words, singers' sprites, songs | tested | text `bc_events.py:1405` (in game: logs/20261121-033438_bc-ev-E@deck PASS "msg E0315_02_114_a_01 = The war between Palamecia and the Wild Rose", "cha E0315_00_112_a_01 = Gau"); singers `bc_sprites.py:92`; songs `bc_music.py:366` | The words passed on the Deck. Rafters prop: BC's object in the weight's place (`bc_events.py` `opera_rafters`: Map_20161_5's three event layers), test `test_alasdraco_rafters_prop`, not run in game. BC's NPC shuffle: n/a (it frees SNES NPC sprite slots; the PR has none to free). The aria, the balcony and the dance are scenes with sheets of their own: BC's cast (Ralse too, whose map object is n048_c03) is drawn over them, and BC's thing over the bouquet, in Celes's hands, in the air and on its two buttons, in the palette BC gave it (`bc_sprites.opera`, the kit's `ff6_opera_art.py`, `SheetArt.cs`, `Ff6/OperaArt.cs`; `test_bc_sprites.py` `Opera`; 2026-12-24; in game: logs/20261225-234014_bc-visuals-after@laptop+bc.harness.txt `bc-visuals-after-opera` "sheets: 9 of the mod's, 5 drawn", and the pictures show BC's singers on the stage, on the balcony and in the dance). The rafters' thing keeps the PR's colors. |
| bingoboingo | Bingo cards made alongside the seed | tested | `bc_run.py` BINGO (the exe's defaults: aims, 5x5, Normal, 1 card) passed to randomize(); cards taken from BC's run (capture["bingo"]) into the seed folder as bingo_<n>.txt (bc_seed.py) and shown by the guide (`bc_guide.bingo_pages`); tests/test_bc.py BcBingo (2026-11-21: a New Player + bingoboingo seed makes its card) | Fixed 2026-11-21 (bc-seeds): was the seed failing on `size ** 2` with None. In game: the seed's contents hold "Bingo card 5" (logs/20261226-002913_bc-events-ui-field@laptop+bc.harness.txt `bc-events-ui-contents`). |
| capslockoff | Mixed-case names | ported | `bc_data.py:66`, porter names | The port title-cases capitals anyway, so this code makes little difference. |
| johnnyachaotic | Music shuffled with no regard for place | tested | `bc_music.py:337` (same path as johnnydmad) | Not run in game. In game logs/20261227-034236_bc-codes-1: the seed's songs in Narshe's mines, two towns, a dungeon and a battle (`sounds: bgm 21 / 69 / 3 / 43, battle 6`), each the seed's own pick. |
| johnnydmad | New music | tested | logs/20261121-010252_bc-music: "[bc music] 98 songs (82 BC's) ...", "ch1 PR 25 (track) -> slot 14 boss "Breath of Fire II - Dying Corpse""; bc-music-2 "level peak 7983" | QA-flagged run. The per-formation battle-song check failed (`ch1 PR \d+ (battle)` = 0). |
| notawaiter | Cutscenes skipped up to Kefka at Narshe | tested | `bc_events.py:1502` (157 scenes condensed) | In game it failed: logs/20261121-033438_bc-ev-C@deck timed out after 600 s of pressing through (last state "ScenarioFlag1 11 = 0"), and bc-events-all's check also got 0. The check was wrong (SF1 11 isn't set by the opening; the cut opening reached sc_e_0001_5): bc-9's ev-naw runs two cut scenes (sc_e_0117_1, sc_e_0059) for their flags instead. Tested: logs/20261121-055912_bc-ev-save-2.harness.txt (bc-9b) bc-ev-naw, the cut scenes sc_e_0117_1 and sc_e_0059 set "ScenarioFlag1 87 = 1" / "44 = 1"; bc-ev-letters "pay 2500: paid", "ScenarioFlag3 4 = 1" (2026-11-21). |
| remonsterate | Monster pictures from other games | tested | logs/20261121-025657_bc-art-2b.harness.txt:140 "mn_ff6_001/MN_FF6_001_B000 ... (the seed's)" | Intermediate preset, seed 1234567890. |

**Battle**

| Feature | What BC does | Status | Evidence | Note |
|---|---|---|---|---|
| collateraldamage | Every item breaks; Fight and Item only; enemies use items | tested | bc_items.py `equipment` (twins), `BcItemEffects.cs`, the kit's `Ff6/BattleItemCasts.cs`; test_bc_battle `test_a_tool_and_a_scroll_that_cast` | Tools and scrolls too: used from the Item list they cast BC's spell (a hidden armor row carries it; one is used up when BC says so), and Edgar's Tools command still uses them as Tools. In game: the Air Anchor from the Item list casts its spell and is used up (logs/20261226-084311_bc-items-battle5@laptop+bc.harness.txt `bc-items-tool-that-casts`). |
| cursepower | Battles needed to uncurse the Cursed Shield | ported | `bc_codes.py:138`, `BcCodes.cs:184-227` | |
| dancelessons | Dances never stumble | ported | `bc_codes.py:21` | |
| dancingmaduin | Each esper can only be equipped by certain characters | tested | `bc_data.py` (`esper_equip` from BC's 27 allocation masks), `BcEspers.cs` (SetMagicStone guard; the Magicite list greys the others out); logs/20261124-225917_bc-esper-bonuses-and-restrictions.log "ok: 1 denied esper 62" | The Paladin Shield's spell and the equip masks are carried. The greyed list was captured (build/shots/bc/magicite_3.png, bc-magicite-shot, 2026-11-25); the party screen's esper slot uses the same guard. In the Advanced and Chaotic presets. (Updated 2026-11-26.) |
| darkworld | Hard mode (with m) | tested | bc_items.py `rerise_monsters`, BcItems.cs; the kit's `port_specials.py` (`rom_battle_bits`: `specials`); test_porter_items.SpecialBytes | Every special attack BC can roll is built from its byte: also for the 31 monsters the PR gives no special of their own (they fell back to Fight), and Image, Frozen and Life 3, which came out as another status or not at all. Without their status, but with the hit: Dance and Rage (one monster or so in a darkworld seed) and Morph, which the PR reads from the target's own command or gauge; Near Fatal (it follows HP) and Chanting (a pose) do nothing on the SNES either; Magitek, Hidden and Interceptor come up once in a thousand rolls. In game: logs/20261225-234014_bc-items-battle@laptop+bc.harness.txt `bc-items-special-image-life3` (a monster's Image leaves Blink, its Life 3 Reraise) and logs/20261225-223902_bc-items-battle@laptop+bc.harness.txt `bc-items-special-frozen` (Freeze). |
| easymodo | Monsters have 1 HP | tested | BC writes the monster data (randomizer.py:6199-6210); porter | In game logs/20261227-034236_bc-codes-1: `monster 36 HP 1/1` (1399 in the game). |
| electricboogaloo | Items can break for almost any skill | ported | bc_items.py `break_copy`; test_bc_battle `test_a_spell_that_is_no_magic` | A Bushido technique, a Lore or an enemy's own skill as an item's spell: a copy of the skill's row that costs nothing and can't be reflected, as with magic. |
| expboost | EXP multiplier | tested | BC writes the monsters' EXP; porter (bc.md:331-332) | In game logs/20261227-034236_bc-codes-1, x5: a Fossil Dragon gave 1900 EXP (380 in the game), 950 to each of two. |
| gpboost | Gil multiplier | tested | same | In game logs/20261227-034236_bc-codes-1, x5: 3000 -> 12350 gil for a Fossil Dragon (9350; 1870 in the game). |
| lessfanatical | No forced Magic command in Fanatics' Tower | tested | bc-ev-A "battle 172 ... tower status on 0 of 3 players" | |
| madworld | Tierless: monsters and shops anywhere | ported | BC's own draws; porter | |
| masseffect | More rogue effects on equipment | tested | as `i`; the kit's `tools/item_tables.py EFFECTS` and `UNCODED` | Every relic bit and worn status BC can set is carried: in the two seeds measured (Chaotic, Race Insane) none the port lists is left without its effect. In game as `i`: the same lists, on a seed with this code (logs/20261226-002913_bc-items-battle2@laptop+bc.harness.txt). |
| mpboost | AP (magic points) multiplier | ported | the formations' AP; porter | |
| nobreaks | No item breaks | ported | `bc_items.py` destroy_rate | |
| norng | Battle random rolls removed | tested | selftest-2: "codes: norng: ok: GetRand(100) 0, ..." (`BcCodes.cs:229`) | QA-flagged run. BC's `fix_norng_npcs` (randomizer.py:4380) is n/a: BcNoRng only affects battles, so field NPCs still wander. |
| playsitself | Autobattle | ported | `bc_codes.py:160`, `BcCodes.cs:472-568` | Not seen in game. |
| randombosses | Boss skills randomized | ported | data/AI through the porter | |
| rushforpower | Old Vargas fight | ported | Vargas' AI/HP as data (snes_ai) | The in-game regex hit an unrelated line (see the rules above). In game: logs/20261121-055912_bc-ev-save-2.harness.txt (bc-9b) bc-ev-vargas ran the game's own fight (sc_e_0055 -> sc_b_0055: "バトル参戦：マッシュ", Sabin among the battle players) on the seed's data; Vargas' HP and phase change weren't measured, so it stays ported. |
| swdtechspeed | Bushido gauge speed | tested | `bc_codes.py`, `BcCodes.cs` SwdTechGauge, the kit's `Ff6/SnesSwdTech.cs`; logs/20261203-035050_bc-swdtech.harness.txt "technique 1 charged 1.29 s ... technique 8 charged 3.14 s" | |
| unbreakable | Items never break | tested | `bc_items.py` | In game logs/20261227-034236_bc-codes-1: a Flame Rod used in battle (hit for 812) and still 3 of 3 afterwards. |

**Field**

| Feature | What BC does | Status | Evidence | Note |
|---|---|---|---|---|
| bsiab | Unbalanced monster boxes | ported | porter chests, `seed_info.monster_chests` (bc_seed.py:419), PrKit ChestBattles | Boxes start their battle in game (logs/20261226-072833_bc-tower4@laptop+bc.harness.txt `bc-tower-box`: chest 257 of a copied room, party 367); this code's own effect, which monsters they hold, not yet seen |
| cursedencounters | 16 encounters per zone | ported | BC's formation sets (randomizer.py:6134-6135); porter | |
| dearestmolulu | No random encounters | tested | `BcCodes.cs` (`BcEncounters`), `BcItemEffects.cs`; test_bc_battle `test_moved_relic_effects` | The Moogle Charm's row of BC's rate table (a battle every step) is used for whoever wears an item with that effect; the game's own test, which would stop every battle, is quiet. In game: "no encounters [321 ...] True", "battle after 1 legs", and that battle, which starts with Stop on, is won (logs/20261226-043026_bc-items-field3@laptop+bc.harness.txt `bc-items-moogle-charm`). |
| fightclub | Colosseum rewards hidden; you can run | tested | bc_seed.py, BcData.cs (`CanRun`), the kit's `Ff6/SnesColiseum.cs` | The PR lets the party run from any match and keeps the wager. That is now this code's alone: without it a BC seed's matches can't be run from, as on the SNES (C2/5BEF). In game: "arena True, can run True" (logs/20261226-043026_bc-items-field3@laptop+bc.harness.txt `bc-items-fightclub`). |
| mimetime | Gogo hides in the World of Ruin, disguised | tested | `bc_events.py:1229` | In game (bc-ev-D): "sc_bc_gogo_4e didn't start". Tested: logs/20261121-055912_bc-ev-save-2.harness.txt (bc-9b) bc-ev-gogo, sc_bc_gogo_4e in South Figaro's back room (map 224): "ScenarioFlag4 2 = 1", Gogo (13) in the party (2026-11-21). |
| morefanatical | A harder Fanatics' Tower (inside `d`) | tested | tools/bc_tower.py; tests/test_bc_tower.py (3 of its seeds) | The three extra floors and their treasure rooms, their doors, Warp in the rooms. With `d`, as BC has it. In game: the climb from the first floor to the top over the three added floors, an added treasure room's chest and its door to another floor (logs/20261226-072833_bc-tower4@laptop+bc.harness.txt `bc-tower-fanatics`, `-fanatics-room`). In the Advanced preset. |
| nomiabs | No monster boxes | ported | porter | |
| randomboost | Stronger randomization | ported | it only changes BC's draws | |
| thescenarionottaken | Divergent paths | missing | bc.md:26 (0%) | In the Chaotic preset. BC still applies `diverge()` (549 writes), and what the porter carries of it is unchecked. |
| worringtriad | Start in the World of Ruin | tested | logs/20261121-025657_bc-ev-B PASS: "party 7:Lv24 12:Lv26 ... gil 51854 ... lores 9" | |

**Characters**

| Feature | What BC does | Status | Evidence | Note |
|---|---|---|---|---|
| allcombos | Replaced skills are all combos | ported | BC's command maker captured (bc_run.py:115-135), `bc_commands.py:250-280` | |
| canttouchthis | Party Defense and Magic Defense 255, high evasion | ported | character data; porter | |
| desperation | R-Limit guaranteed; more desperation commands | tested | `BcCommands.cs`; logs/20261202-203657_bc-junction.harness.txt "desperation attacks from any character: ok: all 12 ran (228 ... 239)" | |
| endless9 | R- becomes 9x, W- becomes 8x | ported | `bc_commands.py:256` | |
| levelcap | Level caps | tested | `BcCodes.cs` BcLevelCap; selftest-2 "levelcap: ok: ... capped at 3" | In: the cap itself (self-test), the EXP split (living members under their cap share it, BC's C2/5DEA -> F0/30E2: `BcBattleRules.SplitExpValue`, unit tests), and no next level at the cap (C3/60A3). In game: capped members leave the split (logs/20261225-220832_bc-base-battle@laptop+bc.harness.txt `bc-base-levelcap-split`), and the Status screen of a member at the cap shows 0 to the next level (logs/20261226-002913_bc-items-field2@laptop+bc.harness.txt `bc-items-levelcap-status`, picture). With `cap_type:chaos` three people raised to level 99 stopped at 50, 34 and 52, the seed's caps for them (logs/20261227-045041_bc-codes-1b@laptop+bc.harness.txt `bc-codes-levelcap`). |
| cap_type | Random or Chaos caps | tested | BC rolls them; `bc_codes.py:126` reads back the caps | bc_flags.json says "no". In game: see levelcap; with `cap_min:5 cap_max:60` each character had a cap of his own (logs/20261227-045041_bc-codes-1b@laptop+bc.harness.txt). |
| cap_min | Lowest cap | tested | same | A seed with cap_min:1 cap_max:2 caps the party there (logs/20261226-002913_bc-items-field2@laptop+bc.harness.txt `bc-items-levelcap-status`). |
| cap_max | Highest cap | tested | same | As `cap_min`. |
| mementomori | Innate relics | tested | `BcCodes.cs` (`BcMementoMori`), `BcItemEffects.cs`, `BcMementoLine.cs`; selftest-2 "mementomori: ok" (stats and statuses) | The innate relic's stats, statuses, elements, item-id effects and the spells it teaches, and its name on the Status screen above the class. In game: "Locke's innate relic 277", "Status line 'Peace Ring'" (logs/20261226-002913_bc-items-field2@laptop+bc.harness.txt `bc-items-innate-relic`), and Terra learns Teleport from an innate Moogle Charm, 10% a win (logs/20261225-234014_bc-items-battle@laptop+bc.harness.txt `bc-items-innate-teaches`). |
| metronome | Everyone has R-Chaos | ported | `bc_commands.py:256`, `BcCommands.cs:42` | |
| naturalmagic | Espers and equipment teach no spells | ported | BC data (randomizer.py:6212-6225); porter | bc_flags.json says "partly" without naming a gap. |
| naturalstats | No esper stat bonuses | ported | SnesEsperBonus (Plugin.cs:103-106) | |
| nocombos | No combo skills | ported | BC's command maker | |
| penultima | Ultima can't be learned | ported | data | |
| replaceeverything | Every replaceable skill replaced | ported | BC's command maker | |
| shadowstays | Shadow never leaves | tested | bc-ev-A "shadow kept 1" after `battle 1` | |
| supernatural | Every Magic user gets natural magic | tested | natural learners (porter), `bc_data.py` (`start_lores`, `natural_moved`), `BcSkills.cs` (teaches them on joins and in the field) | The starting Lores and the changed natural-magic lists share their path with `o`, which passed in game (bc-15's bc-skills, 2026-11-24: "start lores 2", "natural magic changed for [1,7,10,11]"); no in-game run with `supernatural` itself. (Updated 2026-11-26.) In game logs/20261227-034236_bc-codes-1: all twelve learned the seed's own list as they joined (`2 at 5 learned [34]`, `6 at 6 learned [43 71]` ...: the seed's learning table). |
| suplexwrecks | Everyone is Sabin, with Suplex | ported | `bc_commands.py`, BcCodes.cs:57-61 (SnesSuplex), themed sprites | |

**Gamebreaking**

| Feature | What BC does | Status | Evidence | Note |
|---|---|---|---|---|
| airship | Airship after Narshe and from chocobo stables | tested | `bc_events.py:934`; logs/20261121-042253_bc-ev-save.harness.txt 04:40:05-09: "menu answered 0 (script sc_chocobo_20071_1)", then "map 1 cell 84,34" (the stable's call lands the airship on the world map) | The stable path is tested; the Narshe/collapse placements aren't run. BC's forced Locke/Celes menus aren't carried (notes/bc-events.md:13). |
| equipanything | Anything can be equipped in a hand | partial | `BcCodes.cs` (`BcEquipAnything`); selftest-2 "a helmet fits a hand"; `bc.items.hands` | In: any weapon, armor or relic in a hand, for anyone. Left, for good: consumables. A PR equip slot holds a weapon or an armor row, and an `item` row has none of their columns (power, evasion, wear groups), so a Potion in a hand would have nothing to give. |
| sketch | Keeps the Sketch glitch | n/a | bc_flags_export.py:132 | Holds: the PR has no Sketch memory bug. |

**Experimental**

| Feature | What BC does | Status | Evidence | Note |
|---|---|---|---|---|
| strangejourney | Entrance shuffle | tested | `bc_entrances.py` (BC's tables and the flags its maps set), `bc_rooms.py`, the kit's `moved_doors.py`, `room_clones.py`, `door_check.py`, `room_walk.py`; the scenes: `bc_events.strangejourney`; `test_bc_entrances.py` (four seeds: every entrance BC moved has its door or a reason, every door leads where BC sends it in both worlds and every version of a place, none leads nowhere, the same places can be reached as in BC's tables), the kit's `test_moved_doors.py`; batch `bc-doors` (not run yet) | Seed 1234567890: 942 of the 951 entrances BC moves (2026-12-24; 666 before); 939 of 946, 928 of 937 and 935 of 944 on three others. The other nine: three lead out of rooms the remaster doesn't have (2 at 167,18; 314 and 316 at 73,59), three stand in a wall on the SNES (38 and 50 at 49,21; 207 at 76,50), three where the remaster has no such place and nobody gets to on the SNES (315 at 13,6 and 47,8; 329 at 112,6). A door with more than one answer (both worlds, Narshe's versions, an event on its tile) runs a script of the seed's; nothing of it is plugin code. BC doesn't check that a shuffled seed can be won; neither does this. Different on purpose: an exit to the world map comes out at the room's own place there, not at BC's fixed spot. In game: all 24 cases of batch `bc-doors`, seed 77001 (plain doors, both worlds, a place's versions, doors with events, the hidden door 477 -> 542, a Warp out, the cafe, Shadow with a party of four; logs/20261226-032243_bc-doors3@laptop+bc.harness.txt, logs/20261226-044639_bc-doors4@laptop+bc.harness.txt, logs/20261226-054637_bc-doors5@laptop+bc.harness.txt) |
| espercutegf | Summoner mode: esper traits; switch esper mid-battle | tested | `bc_junction.py:15`, `BcJunctionControl.cs` NextEsper, the kit's `Ff6/BattleEsperLine.cs`; test_caller_order | Left/Right on the esper's line of the battle Magic menu goes through BC's order, past espers not owned, not the character's or worn by another, then none; it stays on after the battle and its effects count at once. The same esper can be summoned again (in game: "caller: ok"). In game: the line changes in the Magic menu (three pictures) and "Esper Counter 1" fires (logs/20261226-031259_bc-junctions-seed2@laptop+bc.harness.txt `bc-junctions-caller`). |
| espffect | Junction effects on espers | tested | `bc_junction.py`, BcJunction*.cs, `data/bc_junction_status.json`, test_bc_junction, BcJunction.Tests | Counted again 2026-12-24, one status per effect in `bc_junction_status.json` with its test or evidence: 159 of 173 behave as BC's, 12 with a stated limit, 2 (Luck Font, Luck Sink) do nothing in BC either. The limits: Artist's License (a physical sketch's Vigor), Death's Door (a Condemned countdown's Doom), Dog (shown as a miss), Highwind (no staying in the air), Instant Run and SOS Teleport / Escape (the party leaves together), Overheal (a status tick ends it), Plague (the remaster's countdown), Repel Nuke (BC's register slip not copied), Sneeze Guard (a whole guarded side), Vampire (no number shown). In game: all 60 battle self-tests (logs/20261226-052224_bc-junctions-selftests3@laptop+bc.harness.txt, logs/20261226-063446_bc-junctions-selftests4@laptop+bc.harness.txt, logs/20261226-080350_bc-junctions-selftests5@laptop+bc.harness.txt), and a seed's own effects fire: Celes with Alexander has SOS Vanish and Null Freeze (logs/20261226-031259_bc-junctions-seed2@laptop+bc.harness.txt `bc-junctions-caller`). |
| effectmas | Junction effects on equipment | tested | same; `describe()`, `junction_text` | Item and esper descriptions name their effects, with a line on what one does; a list too long ends in "…", as BC's does. BC's `description_disruption` is n/a: it only redraws the SNES menu's description window after two lines (patch_description_disruption.txt), which the remaster draws itself. In game, from worn gear: "SOS haste 1, SOS fenrir 1" (logs/20261226-031259_bc-junctions-seed2@laptop+bc.harness.txt `bc-junctions-near-fatal`). |
| effectory | Junction effects on relics | tested | same | In game: Phys Sink and Atma Force from Edgar's relics, "SOS vanish 1, SOS regen 1" at Near Fatal (logs/20261226-031259_bc-junctions-seed2@laptop+bc.harness.txt `bc-junctions-gear`, `-near-fatal`). |
| effectster | Junction effects on monsters and statuses | tested | same | In game: monster 101 has Counter All ("Counter All 1"), monster 76 Plague (logs/20261226-031259_bc-junctions-seed2@laptop+bc.harness.txt `bc-junctions-monsters`). |
| treaffect | Monsters get their items' junction effects | tested | same | In game, seed 71: monster 79 has the Phys Sink it holds, and a strike at it does 3/4 (logs/20261226-071448_bc-junctions-held3@laptop+bc.harness.txt `bc-junctions-held`) |
| jejentojori | Innate relics keep their junction effects | tested | same | In game: Locke has his innate relic's effects unworn (logs/20261226-071448_bc-junctions-held3@laptop+bc.harness.txt `bc-junctions-innate`) |

**Cave** (set by the cave modes; excluded from the weighting so the work isn't counted twice)

| Feature | What BC does | Status | Evidence | Note |
|---|---|---|---|---|
| ancientcave | Ancient Cave (BC:ancient.py) | tested | the mode of the same name, (c) | Same work as the modes, which force these flags. |
| speedcave | Speed Cave | tested | same | |
| racecave | Race Cave | tested | same | |

**Holiday** (BC turns these on itself when the seed number, read as a Unix time, falls on Dec 24-25 or Oct 31: BC:randomizer.py:5530-5536. An empty seed is the current time, so players will hit them.)

| Feature | What BC does | Status | Evidence | Note |
|---|---|---|---|---|
| christmas | Kefka becomes Santa in dialogue and battle text; Christmas sprites, windows and music | ported | BC's sprite, palette and music choices are captured (bc_sprites, bc_music); `bc_events.py` `christmas`: Santa in BC's 71 story lines, 86 name boxes and Kefka's monster name (data/bc_events_holiday.json), test `test_christmas_santa` | Santa in the story and battle lines, his name boxes, palette and song: all with offline tests. Not run in game. |
| halloween | Ghosts, a demon chocobo, "no escape" texts, music | tested | `bc_sprites.py:71`; `bc_palettes.py` `wallpaper`; `bc_events.py` `halloween`: manage_spookiness's 13 boxes say the Phantom Train's ghost lines (5 skipped with notawaiter, as BC), tests `test_halloween_ghost_lines`, `test_bc_looks.py` `Wallpaper` | The demon chocobo is the SNES's eighth window, wallpapered with a chocobo's face, which BC copies over the other seven in its halloween colors: here a face of our own drawing repeats on the PR's windows. BC goes by the seed's date. In game (2026-12-25, `bc-visuals-after`): the party walks and fights as ghosts, with a ghost's portrait, and the menus wear the face; it was drawn darker after that look, since the text got lost in it. (2026-12-24) |

### (c) Modes

| Feature | What BC does (forced / prohibited) | Status | Evidence | Note |
|---|---|---|---|---|
| normal | The story as usual | tested | every bcgen line, e.g. bc-data "bcgen 3141592653 normal Chaotic Player: ... check: 164/164 rows as the seed's" | |
| katn | Up to Kefka at Narshe: random starting espers, fixed Lete River encounters, no Charm drops, the game ends at the fight. Prohibits d k r airship alasdraco worringtriad mimetime morefanatical lessfanatical regionofdoom fightclub | tested | `bc_events.py` `katn` (BC's espers from its code at 0x305000 as GetItem in the opening; the raft's rolls always fight; sc_e_0259_1's win -> THE END, `race_end`), `BcEvents.cs` BC:raceover; tests `test_katn_espers_and_lete_river`, `test_race_modes_end_on_the_end`, `test_the_end_is_the_games_own_screen`; no Charm drops ride on BC's own drop data | The race ends as BC's does: BC stops the music and runs event command BB (E5/F400), THE END on black, which never lets go: no staff roll and no save (measured 2026-12-24 by running BC's own bytes at the start of the ROM's opening). Here: the PR's own THE END letters (Map_40012, `ev_e_1032`) after the race's time, seed and flags, then the title. Tested in game before that change: the starting espers (logs/20261121-053907_bc-race.harness.txt 05:44:17 "magicite [62 63 65 67 72 77]" right after New Game: BC's six, as PR content ids); 2026-11-26 bc-race-3 (logs/20261126-005045_bc-race-3.harness.txt): New Game with the espers, then the real fight (sc_e_0259's EncountBoss, killed), its after-battle script -> "race over (katn): 0:00:44", the end screen's text, "race over: at the title". Selectable on the seed screen since (bc_flags_export.py PORTED_MODES). The new end in game on 2026-12-26 (logs/20261226-002913_bc-events-ui-races@laptop+bc.harness.txt `bc-events-ui-katn`): "race over (katn): 0:00:41", "Kefka has fallen at Narshe", THE END on black (picture), then the title. The Lete River's forced fights: not run in game. |
| ancientcave | Long cave (forces ancientcave) | tested | `tools/bc_caves.py`, `bc_cave_people.py`, `bc_cave_story.py`, `BcCaves.cs`; `tests/test_bc_caves.py`; in game: logs/20261226-194553_bc-caves-ancientcave-stops@laptop+bc.log, logs/20261227-013122_bc-caves-ancientcave-start@laptop+bc.log, logs/20261227-021627_bc-caves-ancientcave-route@laptop+bc.log, logs/20261227-024918_bc-caves-ancientcave-fights@laptop+bc.log, logs/20261227-050925_bc-caves-ancientcave-end@laptop+bc.log | The two below with a longer cave: 273 rooms in seed 77001, map numbers up to 922. Played like the other two, its 47 doors from the first room to the last included; Kefka's fights to the start of the ending. |
| speedcave | Medium cave (forces speedcave, ancientcave) | tested | the same; in game: logs/20261226-175046_bc-caves-speedcave-start@laptop+bc.log, logs/20261226-181656_bc-caves-speedcave-route@laptop+bc.log, logs/20261226-191740_bc-caves-speedcave-stops@laptop+bc.log, logs/20261226-215907_bc-caves-speedcave-end@laptop+bc.log, logs/20261227-004859_bc-caves-speedcave-fights@laptop+bc.log | One dungeon from the Falcon's deck to Kefka: BC's rooms and doors as copies of the game's rooms, rest stops with BC's people and prices, three parties, the friend who may run away, BC's faster experience. |
| racecave | Short cave (forces racecave, speedcave, ancientcave) | tested | the same; in game: logs/20261226-152435_bc-caves-racecave-route@laptop+bc.log, logs/20261226-162541_bc-caves-racecave-stops@laptop+bc.log, logs/20261226-172120_bc-caves-racecave-end@laptop+bc.log, logs/20261226-173148_bc-caves-racecave-start@laptop+bc.log, logs/20261227-011413_bc-caves-racecave-fights@laptop+bc.log | Its leaders stay in their parties, Formation changes rows only, three last fights by parties of BC's choice, then the ending. Not carried over: the byte at 0xA0F6F (a background in the game's own Kefka call, which every cave's end jumps past) and $3EBD, a battle switch nothing in the remaster reads. |
| dragonhunt | World of Ruin with the airship; the game ends at the 8th dragon. Forces worringtriad; prohibits j alasdraco thescenarionottaken rushforpower shadowstays strangejourney airship | tested | `bc_events.py` `dragonhunt` (each dragon's win checks all 8 flags -> THE END, as katn); worringtriad via BC's effective flags (`bc_run.effective_flags`); tests `test_race_modes_end_on_the_end`, `test_dragonhunt_starts_on_the_falcon`, `test_dragonhunt_puts_two_tower_dragons_in_reach` | Since 2026-12-24 manage_wor_skip's `dragon=` extras: the start on the Falcon with its story behind it, "But first we need to kill the dragons!", and the two tower dragons BC moves out (the Gold Dragon to the Zone Eater, the Skull Dragon to Owzer's house). Tested in game before that, 2026-11-26 (bc-race-3): New Game starts in the World of Ruin (map 2, events [worringtriad]); with 7 dragons' flags set, the Ice Dragon's real fight (sc_e_0779, killed) set flag 138 and ended the race ("race over (dragonhunt): 0:00:31", "All eight dragons have fallen.", back at the title). Selectable on the seed screen since. On 2026-12-26 the whole of it: the start on the Falcon and "race over (dragonhunt): 0:02:59", "All eight dragons have fallen." (logs/20261226-002913_bc-events-ui-races@laptop+bc.harness.txt `bc-events-ui-dragonhunt`). |

The forced and prohibited lists in bc_flags.json match BC's options.py, BC's own bug included: a missing comma
makes `'regionofdoom' 'morefanatical'` one string, so BC never actually prohibits those two in the cave modes. The
seed screen applies them to every mode.

### (d) Presets

All seven strings equal BC's `config.SUPPORTED_PRESETS` (checked with a script; test_bc `test_presets_are_bcs`).
The Note column counts the preset's flags that aren't fully carried.

| Feature | Maps to BC's flags | Status | Evidence | Note (flags not fully carried) |
|---|---|---|---|---|
| New Player | yes | tested | bc-art "bcgen 9859608359 normal New Player: ... made in 74.5 s" | Partial: c, t. |
| Intermediate Player | yes | tested | bc-art-2b "bcgen 1234567890 normal Intermediate Player" | Partial: c, t. |
| Advanced Player | yes | ported | bc_flags.json presets | Partial: c, t. |
| Chaotic Player | yes | tested | bc-data "bcgen 3141592653 normal Chaotic Player" | Missing: thescenarionottaken. Partial: c, t. |
| Race Easy | yes | ported | | Partial: c, t. |
| Race Medium | yes | ported | | Partial: c, t. |
| Race Insane | yes | ported | | Partial: c, t. |

### (e) Steps BC runs on every seed (counted)

| Feature | What BC does | Status | Evidence | Note |
|---|---|---|---|---|
| ROM bookkeeping | `expand_rom`, `relocate_ending_cinematic_data`, `validate_rom_expansion`, the SNES header title, the checksum, patch verification | n/a | BC:randomizer.py:5548, :5562, :6396-6400 | SNES ROM layout only. |
| Esper menu always open | `can_always_access_esper_menu` | tested | the kit's `Ff6/EsperAccess.cs` (Plugin.cs installs it): Gogo's skill list gets the Espers line once an esper is owned, and Umaro leaves the main menu's Magic lock; harness `esperaccess` | BC's C3/4D6F and F0/3181 open the Espers line for everyone, whatever their commands. The PR opens it for everyone but these two as soon as one esper is owned (`CreateCommandList`'s IsGogo test, `GetDisplayRestrictionCharaIdList`), so worringtriad's starting espers were never affected; `dancingmaduin` allots espers to both. Neither learns a spell, as in BC (the PR's `StatusUpProvider` already skips them). In game: Gogo and Umaro open the Espers page, and an esper another wears is grey (logs/20261226-083326_bc-events-ui-namer3@laptop+bc.harness.txt `bc-events-ui-esper-menu`, `-esper-grey`, pictures). (2026-12-24, events-ui) |
| Item descriptions (Myself086) | PATCH_ITEM_DESC: descriptions show an item's features | ported | `bc_items.py` `apply`: "Changed: ..." with the numbers and effects BC moved (194 items in a `g e i` seed) | In BC's place, not its layout: BC's patch lists an item's features on its own screen. Not looked at in game beyond the window capture. |
| Original names in menus (Myself086) | PATCH_ORIGINAL_NAME: menus show each character's original name | tested | BC:myselfpatches.py:21-44 (C3/3311, 335D, 33A9, 33F5: the main menu's four; C3/7973: the lineup screen); `bc_guide.py` `original_names`, test `BcOriginalNames` | A renamed character's class line ("Magitek Elite", which the PR writes over the name on every menu that shows a character) is their usual name. Mog keeps "Moogle", since the ten moogles of Narshe share that line. In game: "Terra" above "??????" and "Soldier" lines in the main menu and on the status screen (logs/20261226-043716_bc-events-ui-field2@laptop+bc.harness.txt `bc-events-ui-names`, pictures). |
| Rage descriptions (Myself086) | PATCH_RAGE_DESC: the Rage menu shows each rage's attacks | ported | bc_seed.py profile `rage_descriptions = lambda: {}` -> port_dances.describe_rages (each Rage's two attacks: "1/2: Attack; 1/2: Numbclaw") | Fixed 2026-11-21 (bc-seeds; gap #10). ROM-free parity the same. Not seen in game. |
| Dance descriptions (Myself086) | PATCH_DANCE_DESC: the Dance menu shows each dance's steps | ported | bc_seed.py profile `dance_descriptions = True` -> port_dances.describe_steps ("Arctic Hare / Saintly Beam / Tapir / Healing Force") | Fixed 2026-11-21 (bc-seeds; gap #10). Not seen in game. |
| Natural magic engine (Myself086) | PATCH_NATURAL_MAGIC: any character can have a natural magic list | ported | port_spells natural_learners (bc_codes.py:281-286) | |
| Other Myself086 patches | PATCH_BLACKBELT, FIX_QUASAR, ITEM_LOCK, SKILL_ACCESS, NPC_RNG, STATUS, SRAM, OPTIMIZE, NEWCODE, INSPECT_TOOLS, STATUS_MENU | n/a | BC:myselfpatches.py:126-296, each read as 65816 code | None changes what a seed holds. BLACKBELT makes the counter chance a stat formula but ships it as multiplier 0, adder $C0: vanilla's 75%, and BC never sets it. NPC_RNG gives NPC steps a random table of their own (F0/22DC). SRAM_* and NEWCODE are the save layout and the code bank. OPTIMIZE and FIX_QUASAR speed up and mend SNES battle drawing. SKILL_ACCESS opens a skill list for commands a relic gives; the PR builds that window from the current commands. STATUS cycles status marks in the battle window; the PR draws its own icons. INSPECT_TOOLS keeps A3-A9 in the Tools list; the PR lists tools by ability. STATUS_MENU scrolls Gogo's command choice; the PR's list scrolls. ITEM_LOCK (Y pins an item's bag slot against Arrange) is an unlisted SNES convenience and stays out. (2026-12-24, events-ui) |
| Rages sorted alphabetically | `manage_reorder_rages` | ported | `bc_codes.rage_order` (every seed, as alphalores: the Rages' sort_ids in the seed's name order; 252 Rages "Acrophies, Actinian, Adamankary ...") | Fixed 2026-11-21 (bc-seeds; gap #10). Not seen in game. |
| Title screen | `title_gfx` plus the A5E8E edit | tested | BC:patch_title.py:4, randomizer.py:5784-5787, :6260; `TitlePicture`, `Ff6.TitleDemoLogo` (kit), `tools/bc_title_art.py` | BC's logo is 208x64 in two colours, in the SNES title's own tiles. The user asked for one here (2026-12-26): drawn anew as curves in BC's shapes (the small capitals, the hanging B and C, the moogle) over an emblem of the port's own, on the title screen and in its demo, where the flames burn through the letters. In game: logs/20261226-141722_bc-title-logo@laptop+bc.log without a seed, 20261226-143447 with a seed's colours. The A5E8E edit (a NOP over the start-up event's call to CC/985B) has no place in the PR. |
| Opening cinematic | `manage_opening`: credits read "Beyond Chaos CE", the flags, the seed as a code, the version; the opening's colours randomized | tested | `bc_events.py` `seedinfo` (a message in the opening's credits flight sc_e_0001_4, not in the title demo) + `BcEvents.cs` SeedInfoText (BC's credit lines, one-letter flags, the seed code, ver. V, set live from the active seed); test `test_seed_display_in_the_opening` | The colours: `bc_opening.py` keeps the colour changes BC draws, and `OpeningColors.cs` (on the kit's `SceneColors.cs`, `Ff6/TitleDemoColors.cs`) puts them on the title demo's clouds, lightning and cliffs, on the ruins scene (sc_e_0001) and on the Magitek flight (sc_e_0001_4), and takes them off after; test `BcOpeningColors`, and the kit's `ColorChecks` for the colour rules; harness `bcopening`. The flames in the title's letters keep their red: the PR draws them as particles, whose colour the game's managed code cannot reach. The flags shown are BC's active ones. In game: the title demo's clouds and lightning (logs/20261226-100131_bc-events-ui-title3@laptop+bc.harness.txt `bc-events-ui-title-colors`), the ruins' and the flight's colours, and the seed's lines in the credits (logs/20261226-100929_bc-events-ui-credits@laptop+bc.harness.txt `bc-events-ui-opening-colors`, pictures). BC's README:120 gives this as one of three places to find the seed. Removing the logo screens is n/a. (2026-11-21, bc-events; colours 2026-12-24, events-ui) |
| Ending timing fix | `manage_ending` | n/a | BC:randomizer.py:4156-4160 | SNES timing. |
| Auction house | `manage_auction_house`: the sale sequence rewired on every seed; the four items with t | tested | BC:randomizer.py:4163-4246; `bc_data.py:29-31`, BcData.cs:12-13; the sequence: `bc_events.py` `auction` (BC's chain in sc_e_0422's dispatcher, the espers first, each node's 50% kept), test `test_auction_in_bcs_order`; build/test_logs/20261121-053947_bc-data-2@laptop.log:158-162 "PASS bc.data.auction: 4 sales changed", "E0424_00_111_a_01: ...a fine Black Belt!" (bc-data-2, the laptop's player bundle; a Chaotic seed 3141592653 there: "auction 4 sales") | Exercised: the four sales' items and the auctioneer's lines naming them (2026-11-21, bc-seeds). Not exercised: the rewired sequence (2026-11-21, bc-events) and an actual sale. |
| Save tutorial | CC/9AF1 marks the save-point tutorial done | n/a | BC:randomizer.py:5795-5798 | Plausible: the PR's tutorials are its own help pop-ups. Not verified. |
| "save_check" | C3/19F2 NOP | n/a | BC:randomizer.py:5800-5803 | It drops the SNES's save checksum compare (`CMP $1FFE; BNE` to "no save"), which BC needs because its patches change the save layout. The PR has its own save files. (2026-12-24, events-ui) |
| Poem | `randomize_poem`: a random poem (dialogue 0x9FC) | ported | `bc_events.py` `always_texts` (BC's pick recorded in `prepare`; the PR's E0735_00_475_a_01, its own page code), test_bc_events `test_always_on_texts_in_the_prs_lines` | Not run in game. (2026-11-21, bc-events) |
| Passwords | `randomize_passwords`: the Returner passwords line (0xE0) | ported | `bc_events.py` `always_texts` (the three choices E0075_00_060_c_01..03), same test | Not run in game. (2026-11-21, bc-events) |
| Namingway | A renaming NPC on both airships | tested | `bc_events.py` `namingway` (an NPC in Map_20171_1 and Map_20391_1's entity_default, script table rows 9212-9213, "Rename lead character?" -> the leader's own naming call), test `test_namingway_on_both_airships` | In game: he stands on the Blackjack, asks in the game's own Yes / No menu, No gives the field back, and Yes opens the leader's naming screen, whose name the leader then has (logs/20261226-083326_bc-events-ui-namer3@laptop+bc.harness.txt `bc-events-ui-namingway`, pictures; on the Blackjack nobody could talk to him before 2026-12-26: he stood a level below the party). The PR has no other way to rename a character. (2026-11-21, bc-events) |
| Stacking immunities fix | Assassin's fix | n/a | BC:patches.py:2328, randomizer.py:6261; the PR's `PlayerCharacterParameter.ConfirmedResistanceCondtionList` | Not the PR's bug: on the SNES a second item with the same immunity takes it away again (C2/2918); the PR adds up the lists of everything worn. |
| Banon's Life 3 | `banon_life3` | n/a | BC:patches.py:40; the PR's `ConditionUtility.IsGameOverByUnit`, `BattleController.IsWaitReraise` | Not the PR's bug: Banon's rule asks IsGameOverByUnit, which answers no while the unit holds Reraise (condition type 602), and the battle waits for it to act. |
| Party gear screen | `improved_party_gear`: original slot name and equipped esper | tested | BC:patches.py:1028, randomizer.py:6263 (C3/8F04, the SNES's party gear screen); the field menu's Beyond Chaos entry (`BcScreen.ShowSeed`), the kit's `Seeds/PartyGearPage.cs` and `Seeds/FieldMenuEntry.cs` | The PR has no such screen, so it is a page of ours: each member's name with the usual one beside it, the esper, the six slots. In game: "Beyond Chaos opened: Party gear: ?????? (Terra) / Mythril Knife: Buckler / ..." (logs/20261226-002913_bc-events-ui-field@laptop+bc.harness.txt `bc-events-ui-gear`, picture). |
| Mastered espers | `mastered_espers`: a star on fully learned espers (with dancingmaduin, who may equip) | n/a | BC:patches.py:264, randomizer.py:6264 | The PR does this itself: its Magicite list draws its own gold star after an esper whose spells the character has all learned (seen 2026-11-26, build/shots/bc/mastered_star.png from bc-race-3's bc-mastered-star: Ramuh and Kirin starred right after their spells were taught). A star of ours (tried that night) only doubled it and was taken out. dancingmaduin's "who may equip" is the greyed list (`BcEspers.cs`). |
| Y equips relics | `y_equip_relics` when relicmyhat is off | n/a | BC:randomizer.py:6291-6294 | The PR's equip screen already covers relics. |
| Colosseum rewards shown | `show_coliseum_rewards` unless fightclub | tested | bc_seed.py:416-418 (hidden only with fightclub); bc-data "coliseum ok (253 wagers)"; build/test_logs/20261121-053947_bc-data-2@laptop.log:166 "PASS bc.data.coliseum: 255 wagers answered from the seed" (bc-data-2, laptop) | |
| Coral renamed | `manage_coral` | tested | `bc_data.py:62-101`; logs/20261121-033448_bc-player-2.log:190 "PASS bc.data.text: the Coral is Crystal: <IC_IOBJ>Crystal"; build/test_logs/20261121-053947_bc-data-2@laptop.log:170 (bc-data-2, laptop) | bc-data-1 (bc-5) had failed this check. |
| Sketch fix | Assassin's Sketch fix unless `sketch` | n/a | BC:randomizer.py:6073-6127 | The PR has no Sketch bug. |

### (e2) Steps inside flags (not counted; they set the parent flag's status above)

| Step | Flag | Status | Evidence / Note |
|---|---|---|---|
| manage_rng (random table shuffle) | b | n/a | The PR's RNG isn't a table. |
| randomize_slots | b with w | ported | porter (bc.md:15 "Slots") |
| vanish_doom, evade_mblock | b | n/a | docs/engine.md:51, :28 (the PR fixed both) |
| fix_xzone, imp_skimp, fix_flyaway, death_abuse, fix_gogo_portrait, item_return_buffer_fix | b | n/a | Read in the PR's code. X-Zone: `DejongConditionFunction` hides its target when the status lands, so a Runic catch or a miss never hides anyone. Death abuse: a lost battle fades to the title or the load screen, and nothing of it is kept. Flyaway: BC takes one command out of a shared event subroutine (CA/CBAD, 3A: the party may walk while the event still runs); a PR script holds the controls until it ends, and has no such command. Imp Skimp (C1/2F7F), Gogo's portrait (C3/5F51) and the item-return buffer (C1/12D5): the SNES's battle graphics, menu and RAM code, which the PR doesn't run. |
| allergic_dog | b | n/a | BC:patches.py:13. On the SNES gear that floats its wearer rewrites the status byte Interceptor shares (C3/91C4). In the PR Interceptor is a status of its own (condition 52) that only KO and Petrify suspend, and worn statuses are kept in a list apart. Probe `bc.items.dog`. |
| manage_encounter_rate (Moogle Charm nerf, high-rate dungeons) | b with f, or dearestmolulu | tested | `bc_battle.py:27`, BcEncounters In game: in a room with a high rate the Moogle Charm no longer stops the battles (logs/20261226-105933_bc-items-field@laptop+bc.harness.txt `bc-items-moogle-charm`: +FFFF -> FF00, a battle after one leg). |
| Veldt formations (BC's formations and sets, which Gau's Leap and the Veldt draw from) | f, m | partial | port_veldt (kit; fixed 2026-11-21: test_porter_items.VeldtFlags). The PR holds 400 Veldt entries (BeastFieldEncount.TableElementMaxSize): vanilla's first, then BC's by ID; BC's beyond that are dropped. New Player 9859608359: 400 kept, 108 dropped (0x190 up), max flag_index 399. On the SNES BC also leaves the "not on the Veldt" bit clear for Vargas's formation (BC's own data, so the port is faithful to carry it); Vargas's party 436 was among the dropped here, so its EncountBoss no longer overruns the save's Veldt flags (the in-game crash bc-events found). |
| unhardcode_tintinabar | i | tested | BC:itemrandomizer.py:1319; bc_items.py `STEP_HEAL` (byte 12 bit 7), the kit's ItemTables (both places the PR heals per step); test_bc_battle `test_moved_relic_effects` In game: logs/20261225-234014_bc-items-field@laptop+bc.harness.txt `bc-items-step-heal`, the Flame Shield (207) heals each step. |
| extend_item_breaks (including the Life break fix) | i | ported | bc_items.py (extend_item_breaks referenced) |
| sprint_shoes_break | i | ported | BC:patches.py:463 (C2/273D: slots 230 and 231 cast their spell in battle like the gear before them); bc_items.py `equipment` does that for every slot; test_bc_battle `test_sprint_shoes_that_break` |
| modify_auto_equip (Selective Reequip) | i | ported | BC:randomizer.py:2480-2524; the PR re-equips when the old or new relic is in its own list (Gauntlet, Genji Glove, Merit Award): the kit's ItemTables (`optimize`) puts BC's items there. The PR also does it when both have the effect, where BC doesn't. |
| buy_owned_breakable_tools | i | n/a | BC:shoprandomizer.py:179. The PR has no "one of each Tool" rule to lift: `ShopUtility.CanBuy` only compares the owned count with 99, and every product row's purchase_limit is 0. |
| Secret item: the Rename Card becomes equipment | m + t + q | tested | BC:randomizer.py:5643-5677; the kit's `item_identity` "changed": slot 231 gets a weapon or armor row of its own (stats, name, battle pictures of the item BC copied), and whatever in the seed has that slot gives the row. BC keeps the item out of chests, shops, drops and the Colosseum (`ban`); only a guest's starting gear can be it, one random pick in a hundred; test_bc_battle `test_the_rename_card_as_a_weapon` In game: "wears content 1885", which BC made a sword with Reflect at Near Fatal (logs/20261225-234014_bc-items-field@laptop+bc.harness.txt `bc-items-rename-card`). |
| Secret item: the dirk | d (or the caves) with m + t + q | tested | tools/bc_tower.py; test_bc_tower `secret` | In the hidden room's chest, behind the door BC adds, and nowhere else. In game: the chest gives item 1885 (logs/20261226-055341_bc-tower3@laptop+bc.harness.txt `bc-tower-secret`). Without `d`: with the caves. |
| screw_tutorial_bosses (Vargas, TunnelArmr, Ultros) | m / o / w | ported | data and AI (snes_ai) |
| house_hint | m or f | ported | `bc_events.py` `always_texts` (N002_C00_201_04_01; BC's skill in the PR's name) |
| sabin_hint | o or w | ported | `bc_events.py` `always_texts` (N005_C02_063_01_01; the seed's command name) |
| sprint_shoes_hint (also removes the relic tutorial's fade) | z | partial | `bc_events.py` `always_texts` (E0135_00_040_a_01: the spell in the PR's name); the tutorial's fade isn't removed |
| auto_recruit_gau, auto_learn_rage | o / w / t | ported | `bc_events.py` `gau`, `BcSkills.cs` (Rages on wins); neither seen in game |
| Techniques follow the command (party-wide SwdTech/Blitz/Lore/Dance/Rage) | o / w (BC README:122-136) | tested | `BcSkills.cs`; see `o`. |
| manage_tempchar_commands (guests' commands) | o | ported | `prof.guest_commands` (bc_seed.py:139) |
| name_swd_techs, fix_flash_and_bioblaster | o | n/a | The PR's own names; these are SNES animation pointers. |
| manage_magitek | o / w / m | ported | `seed_info.magitek` (bc_seed.py:413) |
| manage_equip_umaro (unequipper) | u or q | tested | BC's routines at CC/3510: the kit's `Ff6/UmaroEquipment.cs` before the airship's two unequip services. The first version passed on 2026-12-02 (`bc-umaro-airship`); the kit's on 2026-12-25 (logs/20261225-220832_bc-base-field@laptop+bc.harness.txt, `bc-base-umaro-airship-on` and `-off`). |
| manage_colorize_dungeons / wor / esper world | c | tested | See `c`. In game: the airship, two caves, a dungeon, a town, the esper world, a tower and both worlds, before and after (logs/20261226-045517_bc-visuals4-after@laptop+bc.harness.txt `bc-visuals-after-rooms`: 145 tile sheets). |
| Dance backgrounds | g | tested | See `g`. |
| BC's new esper bonuses "LV -1" and "LV + 50%" | e | tested | See `e`. |
| Esper bosses' looks | y | left out (sound) | notes/bc-sprites.md:17 |
| fix_norng_npcs | norng | n/a | BcNoRng only affects battles. |
| nerf_paladin_shield | dancingmaduin | ported | bc_flags_export.py:109 |
| start_with_random_espers, set_lete_river_encounters, the_end_comes_beyond_katn | katn | ported | See (c). |
| the_end_comes_beyond_crusader, manage_wor_skip(dragon=True) | dragonhunt | tested | THE END, and the `dragon=` extras; see (c). In game: the eighth dragon's win ends the game with the time, seed and flags (logs/20261226-093816_bc-events-ui-races@laptop+bc.harness.txt `bc-events-ui-dragonhunt`), and a new game starts in the World of Ruin (`-dragonhunt-start`). |
| no_kutan_skip, chocobo_merchant, diverge | thescenarionottaken | missing | |

### (f) Cosmetics (a view across the flags above; not counted)

| Feature | Status | Evidence / Note |
|---|---|---|
| Character field and battle sprites (s, the makeover family, themed modes) | tested | bc-art "bc_ff6_p001/Idle_00 ... (the seed's)", atlas "MO_FF6_P001 ... (the seed's)" |
| Character portraits | tested | bc-art "fa_ff6_p002/Default_00 ... (the seed's)" |
| Guest and NPC slots (Soldier, Imp, Leo, Banon, Esper Terra, Ghost, Kefka) | partial | The Merchant slot has no PR group (notes/bc-sprites.md:91). |
| Character palettes (c) | ported | bc_sprites |
| Monster pictures (remonsterate) | tested | bc-art-2b:140 |
| Monster palettes and shapes (c with m) | ported | bc_monsters.py:252- |
| Window colours (n) | tested | See `n`. |
| Spell and weapon animation palettes (p) | ported | See `p`. |
| Dungeon and town palettes (c) | tested | See `c`. In game: logs/20261225-234014_bc-visuals-after@laptop+bc.harness.txt `bc-visuals-after-rooms`, "145 tile sheets in the mod's colors", next to the game's own in `bc-visuals-before`. |
| Townspeople's palettes (c) | missing | See `c` and gap 40. |
| World map palettes (c) | tested | The World of Ruin, as BC. In game: logs/20261225-234014_bc-visuals-after@laptop+bc.harness.txt, "wmap_chip_001: 3 textures in c14". |
| Opening cinematic palettes | tested | always-on, see (e) |
| Title screen graphics | tested | always-on, see (e) |
| Character names (c, makeover, kupokupo, suplexwrecks) | ported | porter character_names; the guide's Who's who page |
| Monster names (Markov) | ported | porter monster_names |
| Item, skill and command names in the PR's words | ported | pr_names, bc_commands; selftest "commands: rows: ok: 8 rows as the seed's" (QA-flagged) |
| Dance names | ported | bc_data.py:46 |
| Coral name | tested | bc-player-2 "the Coral is Crystal" |
| Area and field music (johnnydmad) | tested | bc-music |
| Battle and boss songs per formation | ported | The boss track was replaced in game, but the "(battle) -> slot" check failed. |
| johnnyachaotic | ported | |
| Opera words | tested | bc-ev-E@deck PASS |
| Opera singers' sprites | tested | Ralse, the cast and the thrown thing in the opera's own scenes too: see alasdraco. |
| Opera songs | ported | bc_music.py:366 (with johnnydmad) |
| Holiday looks | tested | See halloween (in game) and christmas (offline). |

### (g) What BC shows the player (not counted)

| Feature | Status | Evidence / Note |
|---|---|---|
| The seed string `version\|mode\|flags\|seed` | ported | bc_run.py:50, bc_seed.json `seed_string` |
| A seed gives the same game as BC's exe | ported | test_bc `test_source_makes_the_exes_rom`, `test_new_player_seed_is_the_same`; bc_parity.py ROM-free. Offline only; run again on branch `base` 2026-12-24 (6 MB equal byte for byte). |
| Seeds made in game, applied live, saves keep their seed | tested | bcgen lines "check: 164/164 rows as the seed's, 555/555 files in place". Until 2026-12-24 a game started with a seed already chosen had its tables but not its pictures and songs, and a battle with a redrawn monster never began (the kit's SeedLibrary; batch `bc-base-recovered`, case `bc-base-art-after-restart`). |
| Sharing: seed number, flag string copy and paste | ported | PrKit/Seeds/SeedScreen.cs:368-381; bc.md:170 reports the screen's in-game self-test, but there's no log for it in build/test_logs |
| BC's spoiler log ("game guide": chests, Colosseum, shops, monsters, rages...) | tested | Written to the seed folder as bc_log.txt (bc_seed.py:281-282), and since 2026-12-24 readable in game: "Everything in this seed (spoilers)" on the guide page, from the title screen or the field menu (`tools/bc_contents.py` sorts it into contents.json; the kit's `Seeds/SeedContents.cs`); in game: "12 sections: Characters 14, Stats 14, Looks and opera 23, ... Bingo card 5" (logs/20261226-002913_bc-events-ui-field@laptop+bc.harness.txt `bc-events-ui-contents`). Since 2026-11-26 also as bc_log_pr.txt in the PR's names (`tools/bc_spoiler.py`: every SNES item, spell/skill and esper name matched by id to the seed's PR name; monster names kept; tests `BcSpoiler`). |
| The port's own newcomer guide | tested | bc-ev-B "bcguide: guide Idle: shown (17 messages)" (the World of Ruin start path). The opening path failed in game twice (bc-guide-1, bc-guide-2). From 2026-12-24 to 26 it never showed in the World of Ruin (it waited for the party to leave the world map); it shows there again once on foot (logs/20261226-093816_bc-events-ui-races@laptop+bc.harness.txt `bc-events-ui-dragonhunt-ground`). |
| The seed in the opening credits (and the SNES header) | ported | The first field message shows it (bc_events.py `seedinfo`); see the opening's row in (e). The header is n/a. |
| Bingo cards | ported | Saved beside the seed and shown by the guide (see bingoboingo). |
| Player bundle, ROM-free on the player's machine | tested | logs/20261121-033448_bc-player-2.log: the bundle's own generator (`BepInEx\BeyondChaos\generator\python`) made seed 9859608359 in game, "check: 164/164 rows as the seed's", data self-tests 4 passed. test_runs.md records the run as FAIL (a step timeout after the self-tests had passed); bc.md "10:45" counts it as a pass. |

### (h) README and GUI items not covered above (not counted)

| Feature | Status | Evidence / Note |
|---|---|---|
| Techniques learned for the party: Blitz at anyone's level, Lore and Dance whoever is in the party, Rages from any battle (README:122-136) | tested | See `o`. |
| Vargas, TunnelArmr and Ultros beatable without Blitz, Runic or Sketch (README:138-148) | ported | data and AI |
| Moogle Charm nerf and high-encounter dungeons (README:154-160) | ported | BcEncounters |
| The Striker always obtainable through the Colosseum (README:174-176, 222-224) | ported | data; Colosseum lookups tested |
| Secret item(s) (README:182-184) | tested | The Rename Card and the dirk: see (e2). |
| `improvedpartygear` in README's "typical flags" (README:89) | n/a | Not an option in 6.1.3: BC ignores the token, and the patch is always on. |
| GUI: paste a flag string | ported | SeedScreen.cs:368 |
| GUI: conflict, requirement and mode messages | ported | PrKit Seeds Flags.cs; BcScreen.cs:113-116 |
| GUI: several seeds at once (seed count) | missing | BC beyondchaos.py:574 |
| GUI: save your own flag sets | tested | "Save these flags as a set" on the options screen; the set is one more step of the Preset row, and a row under it deletes it (kit `Seeds/SavedFlagSets.cs`, `flagsets.json` beside the seeds). It keeps the flags, the mode and the bingo answers, as BC's does. Test: Bc.Tests `FlagSets` (names, a file that can't be read is left alone). In game: kept, loaded and deleted (logs/20261226-002913_bc-events-ui-field@laptop+bc.harness.txt `bc-events-ui-flag-sets`, "saved: Events test"). |
| GUI: bingo questions (types, size, difficulty, cards) | tested | Rows under `bingoboingo` while it is on (BcPlugin/Bingo.cs), sent to the generator (`bc_seed.py --bingo`), kept with the seed; a seed with several cards shows each in its contents. Tests: Bc.Tests `BingoAnswers`, test_bc `BcBingoAnswers`, `BcBingo` (two 3x3 cards). In game: "bingo=aims,5,n,1" on the seed screen, kept with a saved flag set (logs/20261226-002913_bc-events-ui-field@laptop+bc.harness.txt `bc-events-ui-flag-sets`). |
| Updater (sprite and monster packs) | ported | bc_assets.py (pinned packs) |
| Player-editable custom/ lists (names, sprites, songs, poems, passwords) | ported | The bundle ships bc_home/custom. |
| Sketch glitch patched by default | n/a | |

## 2. Counts and weighted figure

- Each flag, code, mode and always-on step is worth 1 point: tested 1, ported 0.8, partial 0.4, missing 0.
- `left out` counts as missing unless the reason holds.
- `n/a` is left out of the denominator.
- Not counted: the 3 cave flags (the same work as the cave modes), (d) presets, (e2) sub-steps, and (f), (g), (h),
  which overlap the rows above.

<!-- figures:features -->
| Group | Rows | tested | ported | partial | missing | left out | n/a | Weighted |
|---|---|---|---|---|---|---|---|---|
| (a) flags | 23 | 16 | 5 | 1 | 0 | 0 | 1 | 20.4/22 = 92.7% |
| (b) codes (excluding the caves) | 94 | 39 | 49 | 1 | 1 | 0 | 4 | 78.6/90 = 87.3% |
| (c) modes | 6 | 6 | 0 | 0 | 0 | 0 | 0 | 6.0/6 = 100.0% |
| (e) always-on steps | 26 | 9 | 7 | 0 | 0 | 0 | 10 | 14.6/16 = 91.3% |
| **Total** | **149** | 70 | 61 | 2 | 1 | 0 | 15 | **119.6/134 = 89.3%** |
<!-- /figures:features -->

`tested` means one in-game line showed the feature's own effect, often a self-test, not that a player has used it. No
seed has been played through.

## 3. Gaps (what is left, as work items)

Size: S under half a day, M a day or two, L longer. The id is the workstream of the finishing plan (2026-12-24). The
numbers are the first audit's; one that is gone is done.

| # | Id | Left to do (rows) | Where | Size |
|---|---|---|---|---|
| 13 | divergent | `thescenarionottaken`. A Chaotic seed carries only what the porter picks up by the way (names, chests, monsters); its forest is turned around in BC's data, and `j` now reads that | new bc_divergent | L |
| 36 | ingame | Ported with no in-game pass: f, l, m, q, r, christmas, halloween's lines, the poem, passwords, hints, Gau's auto-recruit, an auction sale, an N-times command, the sprite codes, katn's Lete River fights, `y`'s Phoenix Cave; a story-path run of a seed | batches | M |
| 40 | visuals | `c`: the townspeople in BC's new character palettes (the SNES draws them in the same ones). Each PR picture set needs its SNES palette's number: matching people by their spot gives 79 of about 170 sets, 16 of those with more than one answer | the kit's `event_translate.sprite_assets`, `PaintedTextures.cs` | M |

Done since the first audit: 1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 14, 15, 16, 18, 19, 20, 21, 22, 23, 24, 27, 31, 38 (techniques that follow the command, bingoboingo, the
exported statuses, dancingmaduin, katn and dragonhunt, window colours, Dance and Rage descriptions, the esper bonuses,
supernatural, the always-on texts, the auction, Gau's auto-recruit; workstream `items`, 2026-12-24: the Rename Card, item-id
effects, the engine bug probes, mementomori, the small item codes; workstream `tower`, the same day: `d`, `morefanatical`
and the dirk; workstream `events-ui`, the same day: 12, 28, 29, 30, 33, 34, 37, 39, the race endings, monsters in event gifts,
the seed's contents in game, original names, the party gear page, saved flag sets, the opening's colours, the esper menu;
workstream `visuals`, the same day: 9, 17, 25, 26, 32, how a seed looks; workstream `junctions`, the same day: 15;
workstream `caves`, 2026-12-26: 35, the three cave modes).

The first audit's section 4 (disagreements between it, bc_flags.json and bc.md) is settled: both now take their statuses
and figures from here.

## 5. Dashboard areas

Every counted row belongs to one of the dashboard's 13 areas (`tools/bc_audit_doc.py` `AREAS` lists them), weighted by
the effort each area takes.

<!-- figures:areas -->
| Area | Weight | Rows | tested | ported | partial | missing | left out | n/a | Score | Points |
|---|---|---|---|---|---|---|---|---|---|---|
| bc-01 Seeds in game | 15 | 4 | 3 | 0 | 0 | 0 | 0 | 1 | 3.0/3 = 100.0% | 15.00 |
| bc-02 Randomized data | 25 | 32 | 12 | 15 | 0 | 0 | 0 | 5 | 24.0/27 = 88.9% | 22.22 |
| bc-03 Custom commands | 12 | 8 | 2 | 6 | 0 | 0 | 0 | 0 | 6.8/8 = 85.0% | 10.20 |
| bc-04 Item specials | 6 | 7 | 5 | 2 | 0 | 0 | 0 | 0 | 6.6/7 = 94.3% | 5.66 |
| bc-05 Names and explanations | 4 | 12 | 4 | 5 | 0 | 0 | 0 | 3 | 8.0/9 = 88.9% | 3.56 |
| bc-06 Small codes | 8 | 28 | 15 | 7 | 1 | 0 | 0 | 5 | 21.0/23 = 91.3% | 7.30 |
| bc-07 Light events | 8 | 19 | 13 | 5 | 0 | 0 | 0 | 1 | 17.0/18 = 94.4% | 7.56 |
| bc-08 Sprites | 10 | 21 | 7 | 13 | 1 | 0 | 0 | 0 | 17.8/21 = 84.8% | 8.48 |
| bc-09 Music | 10 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 2.0/2 = 100.0% | 10.00 |
| bc-11 Junction effects | 8 | 7 | 7 | 0 | 0 | 0 | 0 | 0 | 7.0/7 = 100.0% | 8.00 |
| bc-12 Cave modes, random final dungeon, entrances | 12 | 8 | 8 | 0 | 0 | 0 | 0 | 0 | 8.0/8 = 100.0% | 12.00 |
| bc-13 Divergent paths | 8 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0.0/1 = 0.0% | 0.00 |
| bc-10 Testing and release | 4 | - | - | - | - | - | - | - | 75% (release gate, below) | 3.00 |
| **Total** | **130** | **149** | | | | | | | | **111.1/130 = 85.5%** |
<!-- /figures:areas -->

Release gate: 75% of bc-10. Its four items: the player bundle's own generator made a seed in game (done), the plugin boots
on the Deck (done), releases published (done, 0.1.17 on GitHub), a playthrough of a seed (missing).
