"""The game test of the codes no other batch plays: many codes in few seeds, each one shown by what it does.

  pr/.venv/Scripts/python tests/bc_codes_batch.py OUT.json [SEED-NAME ...]     (in pr/; the seeds: suplex chaos nine
                                                                                combos christmas scenes gifts)

Codes that exclude each other are in different seeds, and a code that would hide another one's effect
is kept away from it (`suplexwrecks` and `easymodo` from the shuffled commands, `alphalores` from `o`, which gives
Strago's command away). What only the seed knows (which command became what, whose chest holds a box) is read from the
seed's own folder afterwards, so the patterns here ask for what holds whatever the seed drew.
"""
import json
import re
import sys

FAIL = r"Exception|\[Error|error:|did NOT get|FAILED"
FIELD = r"until scene field; map [1-9]\d*;(?!.*(title window|; script )) 90 every 0.8 repeat press action"
FIGHT = ["until scene battle 60", "until battle phase Play 60"]
MENU = ["until field state Menu 30 every 2 repeat press menu", "wait 60"]
CLOSE = ["press cancel", "wait 12"] * 5 + ["freefield"]
WON = ["until end judgment Win 120 every 2 repeat enemyhp 1", FIELD]
DRAGON = 94           # party 94: one Fossil Dragon, which the game's Suplex misses; it makes zombies of the party: last in its seed
HEAVY = 14            # party 14: two monsters 47, which the game's Suplex misses
CALM = 46             # party 46: monsters that do little
# acts by a character (command, ability): Cure, Haste, Healing Force, Runic, Pray; Fight, Fire
AIDS, BLOWS = [(7, 31), (7, 71), (26, 222)], [(7, 40)]      # (the opening's three sit in armor: no Fight)
ACT = r"act,,P,\d+,\d*,[^,]*,%s,(?:[^,]*,){6}%s,"       # a ledger row: command and ability, the target's side
FIRE_ROD = 147        # content ids
XMAS, HALLOWEEN = 1009281600, 1004529600      # BC turns the holidays on by the seed's date (its number as a Unix time)
CURSED, PALADIN = 213, 214
LOCKE = ["fixture join 2", "fixture leave 1 31 32"]      # Locke alone: the opening's three sit in Magitek armor (no Items)
OPENING = ["fixture join 1", "fixture leave 2", "fixture join 31 32"]


def case(what, why, steps, wants=(), fail=FAIL):
    return {"id": f"bc-codes-{what}", "from": why, "keep_going": True, "steps": steps, "pass": list(wants), "fail": fail}


def make(run, seed, flags):
    return case(f"{run}-make", flags, ["totitle", "boot", "sleep 3", "freefield",
                                       f"until seed {seed} made in 600 check bcevgen {seed} {flags}", "bccheck", "bc",
                                       # (the people of a new game are the seed's; those who stood there before aren't)
                                       "totitle", "boot", "sleep 3", "freefield", "bccommands", "encounters cancel on"],
                [f"seed {seed} made in"])


def looks(run, *parties):
    """Four people at a time: their field looks, and the menu with names and faces."""
    steps, there = ["warp 5 1", r"until scene field; map 5;(?!.*; script ).*field state Player 40", "freefield"], [1, 31, 32]
    for n, party in enumerate((*parties, (1, 2)), 1):
        # (never five at once: whoever joins a full party has no place in it and stands in no battle)
        stays, new = there[0], [c for c in party if c != there[0]]
        steps += ["fixture leave " + " ".join(str(c) for c in there[1:]), f"fixture join {new[0]}"]
        steps += [f"fixture leave {stays}"] * (stays not in party) + ["fixture join " + " ".join(map(str, new[1:]))] * (len(new) > 1) + ["fixture"]
        if n <= len(parties):
            steps += MENU + [f"shot bc-codes-{run}-people-{n}.png 1280"] + CLOSE
        there = list(party)
    return case(f"{run}-people", "who looks like whom, and the names", steps, [r"fixture: party "])


def alone(who, *others):
    return [f"fixture join {who}", "fixture leave " + " ".join(str(c) for c in others)]


def fighters(run):
    """Four of them in a battle, the first one's commands, and the leader on the field."""
    return case(f"{run}-fighters", "who looks like whom in a battle and on the field, and a command window",
                [*LOCKE, "fixture join 5 6 7", "bckeep on manual", f"battle {CALM} normal", *FIGHT, "enemyhp 30000",
                 r"until battle focus: (\?\?|(?!none|\?)\w) 30 check battlefocus", "wait 20", f"shot bc-codes-{run}-fighters.png 1280", "units",
                 "endfight", "bckeep off", FIELD, "warp 5 1", r"until scene field; map 5;(?!.*; script ).*field state Player 40", "wait 30",
                 f"shot bc-codes-{run}-field.png 960", "fixture leave 5 6 7", *OPENING], fail=r"Exception|\[Error")


EVERYONE = (1, 2, 5, 6), (7, 8, 9, 10), (3, 4, 11, 12)


def suplex():
    flags = ("b c e i l s t suplexwrecks makeover nobreaks nomiabs easymodo expboost:5 gpboost:5 mpboost:5 johnnyachaotic "
             "naturalstats")
    return [
        make("suplex", 101, flags), looks("suplex", *EVERYONE), fighters("suplex"),
        case("blitz-inputs", "l: the seed's inputs, in the menu and asked for by the game",
             ["bckeep on manual", f"battle {CALM} normal", *FIGHT, "enemyhp 30000", "bcselftest start Blitz",
              "until bcselftest done 60 check bcselftest", "endfight", "bckeep off", FIELD, *MENU, "press down", "wait 10", "press action",
              "wait 30", "press action", "wait 60", "shot bc-codes-suplex-skills-1.png 1280", "press down", "wait 10", "press action", "wait 40",
              "shot bc-codes-suplex-skills-2.png 1280", *CLOSE], [r"bcselftest done: \d+ passed, 0 failed"]),
        case("nobreaks", "nobreaks: a rod can't be used in a battle",
             [*LOCKE, f"fixture give {FIRE_ROD} 3", f"fixture items {FIRE_ROD}", "bckeep on manual", f"battle {CALM} normal", *FIGHT, "enemyhp 30000",
              r"until battle focus: (\?\?|(?!none|\?)\w) 30 check battlefocus", "battleitem open 3", "wait 20",
              f"battleitem pick {FIRE_ROD}", "wait 20", "shot bc-codes-nobreaks.png 960", "endfight", "bckeep off", FIELD,
              f"fixture items {FIRE_ROD}", *OPENING], fail=r"Exception|\[Error"),
        case("naturalstats", "naturalstats: a level with an esper worn adds nothing of the esper's",
             ["giveespers all", *MENU, "press down", "wait 10", "press action", "wait 30", "press action", "wait 60", "press action", "wait 40",
              "press action", "wait 40", "shot bc-codes-naturalstats-esper.png 1280", *CLOSE, "esperlevels", "esperlevels game"],
             [r"esperlevels: 0 of \d+ espers"], fail=r"Exception|\[Error"),
        case("music", "johnnyachaotic: what plays where",
             ["sounds", "warp 5 1", r"until scene field; map 5;(?!.*; script ).*field state Player 40", "sleep 2", "sounds", "warp 19 1",
              r"until scene field; map 19;(?!.*; script ).*field state Player 40", "sleep 2", "sounds", "warp 279 1",
              r"until scene field; map 279;(?!.*; script ).*field state Player 40", "sleep 2", "sounds", "tofield", f"battle {CALM} normal",
              *FIGHT, "sleep 2", "sounds", "endfight", FIELD], [r"sounds: "]),
        case("suplex-hits", "suplexwrecks: Suplex takes a monster it can't take in the game (its flag is cleared on every one)",
             ["bckeep on manual", f"battle {HEAVY} normal", *FIGHT, "enemyhp 30000", "ledger clear",
              *["act p0 15 134 e0 turn", "sleep 5"] * 6, "ledger 60", "units", "endfight", FIELD,
              f"battle {DRAGON} normal", *FIGHT, "enemyhp 30000", "ledger clear", "act p0 15 134 e0 turn", "sleep 6",
              "ledger 30", "units", "endfight", "bckeep off", FIELD], [r"E,47,\d+,[^,]*,hit,"]),
        case("easymodo", "easymodo: a monster has 1 HP; the three multipliers: EXP, gil and magic points of a won battle",
             ["fixture items 17", "fixture", "bckeep on", f"battle {DRAGON} normal", *FIGHT, "units", *WON, "fixture", "fixture items 17",
              "bckeep off"], [r"e0 [^|]*HP 1/1\b"]),
    ]


def chaos():
    flags = ("b e f i o q s t w kupokupo metronome supernatural naturalmagic unbreakable canttouchthis bsiab cursedencounters "
             "randomboost:3 questionablecontent capslockoff")
    zone = []
    for n in range(8):
        zone += ["encounters cancel off next on", "pace up down 24 30", r"until scene battle 40", "until battle phase Play 60", "units",
                 "encounters cancel on next off", "endfight", FIELD]
    return [
        make("chaos", 102, flags), looks("chaos", *EVERYONE), fighters("chaos"),
        case("unbreakable", "unbreakable: a rod used up in a battle is still there",
             [*LOCKE, f"fixture give {FIRE_ROD} 3", f"fixture items {FIRE_ROD}", "bckeep on manual", f"battle {CALM} normal", *FIGHT, "enemyhp 30000",
              r"until battle focus: (\?\?|(?!none|\?)\w) 30 check battlefocus", "battleitem open 3", "wait 20",
              f"battleitem pick {FIRE_ROD}", "wait 20", "ledger clear", "battleitem target e0", "sleep 8", "ledger 30", "units", "endfight",
              "bckeep off", FIELD, f"fixture items {FIRE_ROD}", *OPENING]),
        case("canttouchthis", "canttouchthis: what a hard monster's blows do; Defense and Magic Defense on the status page",
             [*LOCKE, "bckeep off", "partyheal", f"battle {DRAGON} normal", *FIGHT, "enemyhp 30000", "ledger clear",
              "aicast 1 p0", "sleep 12", "ledger 60", "units", "aicast off", "endfight", FIELD, *MENU, "press down", "press down", "press down",
              "wait 10", "press action", "wait 20", "press action", "wait 60", "shot bc-codes-canttouchthis.png 1280", *CLOSE,
              *OPENING], [r"E,36,.*,(miss|hit,Hit,[01],hp),"], fail=r"Exception|\[Error"),
        case("cursedencounters", "f and cursedencounters: eight random battles of one place, of the 16 the seed gives it",
             ["warp 542 17", r"until scene field; map 542;(?!.*; script ).*field state Player 40", "freefield", *zone, "encounters"], [r"enemies \[monster "], fail=r"Exception|\[Error"),
        case("cursedencounters-scenes", "cursedencounters: the balloons of the burning house, a scene's battle, are one of eight too",
             ["warp 413 1", r"until scene field; map 413;(?!.*; script ).*field state Player 40", "freefield",
              # (the scene's follow-up script starts a moment after the battle: a fight begun before it is over stands still for minutes)
              *["script sc_e_0525", "until scene battle 40", "until battle phase Play 60", "units", "endfight", FIELD, "wait 120", FIELD] * 6],
             [r"a scene's battle, parties 159 160 0 0 -> "], fail=r"Exception|\[Error"),
        case("supernatural", "supernatural and naturalmagic: who knows which spells without an esper",
             ["fixture level party 40", "bcjoin 2", "bcjoin 5", "bcjoin 6", "bcjoin 7", "bcjoin 8", "bcjoin 9", "sleep 3", "bcskills",
              *[f"fixture abilities {c}" for c in (1, 2, 5, 6)], "giveespers all", *MENU, "press down", "wait 10", "press action", "wait 30", "press action", "wait 60",
              "shot bc-codes-chaos-skills.png 1280", "press action", "wait 40", "shot bc-codes-naturalmagic-espers.png 1280", "press action",
              "wait 40", "shot bc-codes-naturalmagic-esper.png 1280", *CLOSE],
             [r"fixture abilities: 2 \["], fail=r"Exception|\[Error"),
        case("marks", "questionablecontent: a changed item has a ? after its name, and its description says what changed",
             ["fixture give 94 1", "fixture give 95 1", "fixture give 96 1", "fixture give 97 1", "fixture give 98 1", "fixture give 99 1",
              "fixture give 201 1", "fixture give 202 1", "fixture give 300 1", "fixture give 301 1", *MENU, "press action", "wait 60",
              "shot bc-codes-marks-1.png 1280", "press action", "wait 30", *["press down", "wait 6"] * 3, "shot bc-codes-marks-2.png 1280", *CLOSE],
             fail=r"Exception|\[Error"),
    ]


def nine():
    flags = ("b e o w t m s makeover bravenudeworld novanilla endless9 replaceeverything nocombos penultima cursepower:3 mpparty "
             "levelcap cap_type:chaos cap_min:5 cap_max:60")
    won = [f"battle {CALM} normal", *FIGHT, "endfight", FIELD]      # (at once: the shield's own statuses lose a long one)
    return [
        make("nine", 103, flags), looks("nine", *EVERYONE), fighters("nine"),
        case("levelcap", "cap_type chaos: each character stops at a level of his own",
             ["fixture join 2 5", "fixture level party 99", "fixture", "bckeep on manual", f"battle {CALM} normal", *FIGHT, "units",
              "bcselftest start levelcap", "until bcselftest done 60 check bcselftest", "endfight", "bckeep off", FIELD, "fixture leave 2 5"],
             [r"bcselftest done: \d+ passed, 0 failed"]),
        case("cursepower", "cursepower:3: the Cursed Shield is the Paladin's Shield after its third battle",
             [f"equip 0 {CURSED} 2", "fixture", *won, "fixture", *won, "fixture", *won, "fixture"], [rf"equip \[[^\]]*\b{CURSED}\b", rf"equip \[[^\]]*\b{PALADIN}\b"]),
        case("mpparty", "mpparty: HP and MP full again once a party was formed",
             ["bcjoin 2", "bcjoin 5", "bckeep on manual", f"battle {CALM} normal", *FIGHT, "unithp p0 5 1", "endfight", "bckeep off", FIELD, "fixture",
              "warp 121 1", r"until scene field; map 121;(?!.*; script ).*field state Player 40", "bcanswer 0",      # the Blackjack's parlor
              "script sc_e_0462", "until party menu open 60 check partymenu", "sleep 2", "shot bc-codes-mpparty.png 960", "partymenu close",
              "sleep 2", "fixture", "totitle"],
             [r"MP 1/\d{2,}", r"party \d+ [^;]*HP (\d+)/\1 MP (\d{2,})/\2\b"], fail=r"Exception|\[Error"),
    ]


def combos():
    flags = ("b c f m n o q r s t w y z quikdraw makeover frenchvanilla allcombos playsitself rushforpower randombosses madworld")
    texts = ["E0735_00_475_a_01", "E0075_00_060_c_01", "E0075_00_060_c_02", "E0075_00_060_c_03", "N002_C00_201_04_01", "N005_C02_063_01_01",
             "E0135_00_040_a_01"]
    return [
        make("combos", 104, flags), looks("combos", *EVERYONE), fighters("combos"),
        case("texts", "always: the poem and the passwords; m, w and z: the hints in Narshe, Figaro and the relics' lesson",
             [f"bcmsg {t}" for t in texts], [rf"msg {t} = \S" for t in texts]),
        case("playsitself", "playsitself: nobody gives an order and the battle is fought",
             ["bckeep off", "partyheal", "autoaim", "battle 46 normal", *FIGHT, "ledger clear", "sleep 15", "ledger 60", "units",
              "enemyhp 1", r"until scene field; map [1-9]\d*;(?!.*(title window|; script )) 120 every 0.8 repeat press action"],
             fail=r"Exception|\[Error"),
        # (command 27 of this seed: Venomist + Tempest, and Tempest's other three slashes are acts of the game's own)
        case("combo-slashes", "allcombos: a combo with Tempest ends after its four slashes",
             ["bckeep on manual", f"battle {CALM} normal", *FIGHT, "enemyhp 30000", "ledger clear", "bcuse 0 27", "sleep 20", "ledger 80", "units",
              "endfight", "bckeep off", FIELD],
             ["1 extra acts queued", *[rf"act,[^\\]*,27,{a}," for a in (130, 1386, 1387, 1388)]],
             fail=r"Exception|\[Error|act,[^\\]*,27,1386,.*act,[^\\]*,27,1386,"),
        case("autobattle-aims", "playsitself: what heals or helps goes at the party, what hurts at the monsters; Row is never picked",
             ["fixture", "bckeep on", "partyheal", f"battle {CALM} normal", *FIGHT, "enemyhp 30000",
              *[s for c, a in AIDS + BLOWS for s in (f"bcauto {c} {a}", "sleep 8", "ledger clear", "sleep 9", "ledger 30")],
              "bcauto off", "units", "endfight", "bckeep off", FIELD],
             [ACT % (rf"{c},{a}", side) for acts, side in ((AIDS, "P"), (BLOWS, "E")) for c, a in acts],
             fail=r"Exception|\[Error|" + ACT % ("(?:" + "|".join(f"{c},{a}" for c, a in AIDS) + ")", "E") + "|" + ACT % ("5,4", ".")),
        case("rushforpower", "rushforpower: any damage starts the second half of the fight with Vargas",    # (the scene's own three)
             ["tofield", "bcjoin 1", "fixture leave 31 32", "bcjoin 2", "bcjoin 5", "fixture join 2 5", "fixture", "warp 343", "until map 343; 30", "freefield",
              # (Vargas can't be reached before his two bears are gone)
              "bcauto 1 1", "bckeep on", "script sc_e_0055", *FIGHT, "unithp e0 1", "unithp e1 1", "units", r"until calls \[[^\]]*バトル参戦：マッシュ 120 check bcev", "units",
              r"until calls \[[^\]]*バルガスで離脱 60 check bcev", "sleep 8", "units",
              r"until scene field; map [1-9]\d*;(?!.*(title window|; script )) 120 every 1 repeat enemyhp 1", "bckeep off", "bcauto off", "tofield", "bcev"],
             [r"calls \[[^\]]*バトル参戦：マッシュ", r"calls \[[^\]]*バルガスで離脱"], fail=r"Exception|\[Error"),
        case("randombosses", "randombosses: a boss's skills are the seed's",
             ["bckeep on manual", "battle 446 normal", *FIGHT, "units", "ledger clear", "sleep 25", "ledger 60", 
              "endfight", FIELD, "battle 437 normal", *FIGHT, "units", "ledger clear", "sleep 25", "ledger 60", "endfight",
              "bckeep off", FIELD], fail=r"Exception|\[Error"),
        case("recruit-gau", "r: the World of Ruin's Veldt has whoever the seed put there",
             ["tofield", "bcflag ScenarioFlag2 41 1", "bcjoin 11", "warp 496", "until map 496; 30", "freefield", "bcskipnaming on",
              "script sc_e_0790", r"until calls \[[^\]]*(メンバー加入：|BC:reserve) 30 check bcev", "bcskipnaming off", "bcev", "fixture", "tofield"],
             [r"calls \[[^\]]*(メンバー加入：|BC:reserve)"], fail=r"Exception|\[Error"),
    ]


def christmas():
    flags = "c f g j s z partyparty makeover cloneparty alphalores dancelessons"
    dances = []
    for d in range(164, 172):
        dances += [f"battle {CALM} normal", *FIGHT, "enemyhp 30000", "ledger clear", f"act p0 22 {d} p0 turn", "sleep 6", "ledger 20", "endfight", FIELD]
    return [
        make("christmas", XMAS, flags), looks("christmas", *EVERYONE), fighters("christmas"),
        case("santa", "christmas: Kefka is Santa, in his battle and in the story",
             ["bcmsg MSG_MON_NAME_275", "bcmsg E0029_00_034_a_03", "bccha E0017_01_179_a_01", "bckeep on manual", "battle 506 normal", *FIGHT, "units",
              "shot bc-codes-santa.png 1280", "endfight", "bckeep off", FIELD, "sounds"],
             [r"msg MSG_MON_NAME_275 = Santa", r"msg E0029_00_034_a_03 = Santa", r"cha E0017_01_179_a_01 = Santa"], fail=r"Exception|\[Error"),
        case("dances", "dancelessons: eight dances, each in a fight of its own where most don't belong; none stumbles; their steps in the menu",
             [*alone(11, 1, 2, 31, 32), "storyteach 11 164", "storyteach 11 169", "abilitysort 11 22", *MENU, "press down", "wait 10", "press action",
              "wait 30", "press action", "wait 60", "press action", "wait 40", "shot bc-codes-dances-1.png 1280", "press right", "wait 30",
              "shot bc-codes-dances-2.png 1280", *CLOSE,
              "bckeep on manual", *dances, "bckeep off", FIELD], fail=r"Exception|\[Error"),
        case("tool-attacks", "Bio Blaster and Flash away from Edgar's tools, and Shock (bc_seed.OWN_ATTACKS): their look, their damage and status",
             ["bckeep on manual", f"battle {CALM} normal", *FIGHT, "enemyhp 30000", "units", "ledger clear"]
             + [s for a in (6125, 6126, 6130) for s in (f"act p0 7 {a} e0 turn", f"until ,act,[^\\\\]*,7,{a}, 15 check ledger 8", "sleep 0.8",
                                                 f"shot bc-codes-tool-{a}.png 1280", "sleep 0.8", f"shot bc-codes-tool-{a}-2.png 1280", f"until ,hit,[^\\\\]*,7,{a}, 15 check ledger 8", "units")]
             + ["endfight", "bckeep off", FIELD], [r",7,6125,13,6,20,[^\\]{0,80}(hit|heal),Hit,-?[1-9]\d*,hp,", r",7,6126,13,0,42,[^\\]{0,80}hit,Hit,[1-9]\d*,hp,",
                                                r",hit,[^\\]*,7,6130,[^\\]{0,80}hit,Hit,[1-9]\d*,hp,"], fail=r"Exception|\[Error"),
        case("lores", "alphalores: Strago's Lores in the order of their names",
             [*alone(8, 11), "storyteach 8 143", "storyteach 8 150", "storyteach 8 151", "storyteach 8 145", "storyteach 8 160", "storyteach 8 155",
              "abilitysort 8 17", *MENU, "press down", "wait 10", "press action", "wait 30", "press action", "wait 60", "press down", "wait 12",
              "press down", "wait 12", "press action", "wait 40", "shot bc-codes-lores.png 1280", "abilitysort", *CLOSE],
             # (1000 Needles, Aqua Breath, Force Field, Lv. 3 Confuse, Lv. 4 Flare, Revenge Blast, Stone)
             [r"character 8 command 17: dictionary \[145 143 155 151 150 147 160\]"], fail=r"Exception|\[Error"),
        case("rages", "Gau's Rages in the order of their names, each with its two attacks",
             [*alone(12, 8), "abilitysort 12 23", *MENU, "press down", "wait 10", "press action", "wait 30", "press action", "wait 60", "press down",
              "wait 12", "press down", "wait 12", "press action", "wait 40", "shot bc-codes-rages.png 1280", "abilitysort", *CLOSE],
             fail=r"Exception|\[Error"),
    ]


# what a level with each esper worn adds in the Halloween seed (its bc_log.txt), the plain stats only
BONUSES = {66: "magic +1", 67: "speed +1", 64: "stamina +1", 70: "strength +1", 69: "magic +1", 73: "strength +1", 77: "stamina +2", 84: "magic +2",
           75: "strength +2", 72: "stamina +2", 71: "magic +1", 74: "strength +2", 68: "speed +1", 78: "speed +2", 83: "speed +2"}


def scenes():
    """The scenes the codes change that no other batch plays."""
    free = r"until scene field; map [1-9]\d*;(?!.*(title window|; script )).*field state Player {} every 0.8 repeat press action"
    skills = [*MENU, "press down", "wait 10", "press action", "wait 30", "press action", "wait 60", "press action", "wait 40"]
    ghosts = {"E0012_05_003_a_01": "N o", "E0016_00_003_a_01": "N o", "E0185_00_356_a_01": "N o"}     # two lines, and the train's own
    # an auction is on once ScenarioFlag1 203 is set, one per visit
    sale = ["warp 5 1", r"until scene field; map 5;(?!.*; script ).*field state Player 40", "warp 111 1",
            r"until scene field; map 111;(?!.*; script ).*field state Player 40", "freefield", "bcflag ScenarioFlag1 203 1",
            "bcanswer" + " 0" * 12, "script sc_e_0422", "sleep 2", free.format(150), "bcselects", "bcev", "fixture items 287 288"]
    return [
        make("scenes", HALLOWEEN, "e m o s t w y makeover novanilla"), looks("scenes", *EVERYONE),
        case("esper-bonuses", "e: a level with an esper worn adds what the seed says, once", ["giveespers all", "freefield", "esperlevels", "esperlevels game"],
             [rf"^esperlevels: .*[( ]{k}: {re.escape(v)}(;|\))" for k, v in BONUSES.items()]),
        case("ghosts", "halloween: lines that say the Phantom Train's", [f"bcmsg {t}" for t in ghosts], 
             [rf"msg {t} = [ .]*{w}" for t, w in ghosts.items()]),
        case("auction", "always: four rounds at the auction house, every bid raised; what was sold and paid (287 Cherub Down, 288 Cure Ring)",
             ["fixture gil 900000", *sale, *sale, *sale, *sale], [r"menus: \S", r"fixture items: "], fail=r"Exception|\[Error"),
        case("gau", "o, w and t: Gau stays after his first scene",
             ["fixture leave 31 32", "bcjoin 6", "bcjoin 3", "bcjoin 12", "fixture leave 1 12", "warp 376 1", r"until scene field; map 376;(?!.*; script ).*field state Player 40", "freefield", "bcskipnaming on",
              "script sc_e_0218_2", "until ScenarioFlag1 126 = 1 150 check bcflag ScenarioFlag1 126 every 0.8 repeat press action", free.format(120),
              "bcskipnaming off", "bcev", "fixture"], [r"ScenarioFlag1 126 = 1"], fail=r"Exception|\[Error"),
        case("phoenix-cave", "y: the cave is named after the esper that is there, and Locke's scene gives it",
             ["fixture leave 3 6 12 31 32", "bcmsg MSG_MAP_NAME_54", "bcflag ScenarioFlag2 41 1", "bcjoin 7", "bcjoin 2", "fixture leave 2", "warp 498 1",
              r"until scene field; map 498;(?!.*; script ).*field state Player 40", "shot bc-codes-phoenix-cave.png 960", *skills,
              "shot bc-codes-phoenix-espers-0.png 960", *CLOSE, "warp 499 1", r"until scene field; map 499;(?!.*; script ).*field state Player 40",
              "freefield", "script sc_e_0828", "sleep 2", free.format(400), "bcev", *skills, "shot bc-codes-phoenix-espers-1.png 960", *CLOSE],
             [r"msg MSG_MAP_NAME_54 = "], fail=r"Exception|\[Error"),
        case("lete-river", "katn: two espers from the start, and the raft fights at every turn",
             ["totitle", "until made in|error: [^t] 600 check bcevgen 9859608359 mode=katn m o t w", "until title window 240", "newgamego", "skipmsg on",
              "newfield", "warpfree", "freefield", "bcev", *skills, "shot bc-codes-katn-espers.png 960", *CLOSE, "bckeep on", "warp 345 1",
              r"until scene field; map 345;(?!.*; script ).*field state Player 40", "freefield", "ledger clear", "bcanswer" + " 0" * 12,
              "script sc_e_0063_3", "until map 346; 600 every 0.8 repeat press action", free.format(120), "bckeep off", "state", "bcev", "ledger 120"], [r"events \["], fail=r"Exception|\[Error"),
    ]


def gifts():
    """The Halloween seed again: what a won battle teaches, the smith's sword and MagiMaster's esper, an esper's own spells."""
    free = r"until scene field; map 10;(?!.*(title window|; script )).*field state Player 90 every 0.8 repeat press action"
    skills = [*MENU, "press down", "wait 10", "press action", "wait 30", "press action", "wait 60", "press action", "wait 40"]
    return [
        make("gifts", HALLOWEEN, "e m o s t w y makeover novanilla"),
        case("rage-won", "o and w: a won battle teaches its monsters' Rages",
             ["fixture leave 31 32", "fixture join 9", "bcskills", f"battle {CALM} normal", *FIGHT, "units", "endfight", "until end judgment Win 60", FIELD, "bcskills"],
             [r"last rages: rages [\d,]+ \([1-9]\d* taught\)"], fail=r"Exception|\[Error"),
        case("smith", "e: the smith makes the sword unasked, MagiMaster's end gives the esper",
             # (the room holds the smith and his scene once ScenarioFlag2 156 is set: the World of Ruin with Terra's party)
             ["bcflag ScenarioFlag2 41 1", "bcflag ScenarioFlag2 156 1", "warp 10 1", r"until scene field; map 10;(?!.*script ).*field state Player 40", "bcmsg E0873_00_010_a_01", "bcmsg E0402_00_403_a_05",
              "bcselects", "script sc_e_0873", "sleep 2", free, "bcselects", "fixture items 121", "bcev",
              "story join 2 5", "skipmoves all", "warp 486 1", r"until scene field; map 486;(?!.*script ).*field state Player 40", "partyheal", "bckeep on", "script sc_e_0881",      # (endfight: beaten by damage, his last act is an Ultima for 9999 on everyone)
              "until scene battle 60 every 0.8 repeat press action", "until battle phase Play 60", "units", "sleep 10", "endfight", "until end judgment Win 60",
              "until script sc_e_0881_1 60 every 0.8 repeat press action", "sleep 4", "shot bc-codes-tower-esper.png 1280",
              r"until scene field; map 486;(?!.*script ).*field state Player 60 every 0.8 repeat press action", "bcev", "bckeep off"],
             [r"fixture items: .*121x1", r"magicite \[\]", r"script sc_e_0881 started", r"magicite \[\d"], fail=r"menus: [^;]|Exception|\[Error"),
        case("esper-spells", "e: an esper teaches the spells the seed's guide lists",
             ["giveespers all", "freefield", *skills, "press shortcut", "wait 60", "shot bc-codes-esper-spells-1.png 1280", "press cancel", "wait 30",
              "press right", "wait 12", "press shortcut", "wait 60", "shot bc-codes-esper-spells-2.png 1280", "press cancel", "wait 30",
              "press down", "wait 12", "press shortcut", "wait 60", "shot bc-codes-esper-spells-3.png 1280", *CLOSE], fail=r"Exception|\[Error"),
    ]


RUNS = [("1", (suplex, chaos, nine)), ("2", (combos, christmas, scenes, gifts))]     # three seeds a launch


def batch(only=()):
    return {"name": "bc-codes", "mod": "bc", "about": "codes no other batch plays, many in a seed (pr/tests/bc_codes_batch.py)",
            "runs": [{"name": f"bc-codes-{n}", "kind": "kit", "game": "ff6", "fresh": True, "graphics": True, "minutes": 75,
                      "requests": [q for f in seeds if not only or f.__name__ in only for q in f()]} for n, seeds in RUNS]}


if __name__ == "__main__":
    b = batch(sys.argv[2:])
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
        json.dump(b, f, ensure_ascii=False, indent=1)
    print(", ".join(f"{r['name']}: {len(r['requests'])} cases" for r in b["runs"]))
