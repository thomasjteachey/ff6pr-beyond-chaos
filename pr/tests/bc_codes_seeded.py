"""The second half of the codes' game test: what only a made seed tells (its new commands, whose chest is a box, its shops).

  pr/.venv/Scripts/python tests/bc_codes_seeded.py SEEDS OUT.json [NAME=LANE-FOLDER ...]     (in pr/)

SEEDS holds the seed folders of tests/bc_codes_batch.py by name (chaos nine combos) and seed 31's (boogaloo: BOOGALOO
below), as tools/bc_seed.py makes them from the same seed and flags. With NAME=LANE-FOLDER the case applies the seed the first batch left in the lane instead of
making it again.
"""
import csv
import json
import os
import re
import sys

sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"), os.path.dirname(os.path.abspath(__file__))]
import kitpath  # noqa: E402,F401
import prdata as P  # noqa: E402
import port_chests as PC  # noqa: E402
from bc_codes_batch import CALM, CLOSE, FIELD, FIGHT, LOCKE, MENU, OPENING, case, chaos, combos, make, nine  # noqa: E402

MASTER = "master/Assets/GameAssets/Serial/Data/Master"
SOFT = r"Exception|\[Error"
BOOGALOO = 31, ("b i m q t electricboogaloo collateraldamage masseffect dearestmolulu fightclub mementomori:6 darkworld "
                "equipanything")
SEEDS = {"chaos": chaos, "nine": nine, "combos": combos, "boogaloo": lambda: [make("boogaloo", *BOOGALOO)]}


def rows(folder, table):
    path = os.path.join(folder, MASTER, table + ".csv")
    with open(path if os.path.exists(path) else os.path.join(str(P.MASTER), table + ".csv"), encoding="utf-8-sig") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def start(name, lane):
    if name in lane:
        return case(f"{name}-apply", "the seed the first batch made", ["totitle", f"bcapply {lane[name]}", "boot", "sleep 3", "freefield", "bccheck",
                                                                       "bccommands", "encounters cancel on"], [r"check: (\d+)/\1 rows"])
    c = dict(SEEDS[name]()[0])
    return dict(c, id=c["id"] + "-again")


def commands(name, folder, only=None, why="each new command, used once"):
    """Uses the seed's commands one after the other in one fight; the first queued acts and the hits are in the ledger."""
    info = json.load(open(os.path.join(folder, "bc_seed.json"), encoding="utf-8"))
    steps, wants = ["bckeep on manual", f"battle {CALM} normal", *FIGHT, "ledger clear"], []
    for n, c in sorted(info["commands"].items(), key=lambda kv: int(kv[0])):
        if only and int(n) not in only:
            continue
        count = c.get("count", 1)
        for _ in range(3 if c["bc_name"] == "R-Chaos" else 1):
            steps += ["enemyhp 30000", f"bcuse 0 {n}", f"sleep {4 + 2 * count}"]
        extra = count - 1 if c["kind"] == "multiple" else 1 if c["kind"] == "combo" else 0
        wants.append(rf"uses {re.escape(c['name'])} \(command {n}, [^;]*; {extra} extra acts queued")
    return case(f"{name}-commands", why, steps + ["ledger 200", "units", "endfight", "bckeep off", FIELD], wants)


# the Phantom Train's compartment: one step in from the door (23,12), left to the wall, two steps up onto the pick-up at (20,9)
RACK = ("press up 4", "wait 30", "press left 90", "wait 20", "press up 4", "wait 30", "press up 4", "wait 30")


def boss_box(folder, flag, chest_map, name="chaos-box", walk=()):
    """A monster box of the seed: stand below the chest, open it, see who is in it. (Chest 267 is a pick-up in the PR, 203 one of the
    SNES's empty chests: both a script's, port_chests.box_in_script.) walk: the way there from the map's first door, where
    `fieldcell` won't do (it moves the picture only). A pick-up answers underfoot (accept_action_direction 0): end on its cell."""
    info = json.load(open(os.path.join(folder, "bc_seed.json"), encoding="utf-8"))
    party = rows(folder, "monster_party")[str(info["monster_chests"][str(flag)])]
    chest = next(c for c in PC.pr_chests() if c.get("flag") == flag)
    x, y = chest["x"] // 16, chest["y"] // 16
    who = [party[f"monster{i}"] for i in range(1, 10) if party.get(f"monster{i}", "0") != "0"]
    here = rf"until scene field; map {chest_map};(?!.*; script ).*field state Player"
    return case(name, f"bsiab: chest {flag} holds party {party['id']}, whatever its place is worth",
                [f"warp {chest_map} 1", f"{here} 30", *(walk or (f"fieldcell {x} {y + 1}", "press up 4", "wait 20")), f"shot bc-codes-{name}-at.png 960",
                 "press action", "wait 60", "state", "until scene battle 30 every 1 repeat press action",
                 r"until enemies \[monster 60", "until battle phase Play 60", "units", f"shot bc-codes-{name}.png 960", "endfight",
                 f"{here} 90 every 0.8 repeat press action"], [rf"enemies \[monster {who[0]} "])


def shops(name, folder, groups):
    """The seed's shops as the game sells them."""
    products, out = rows(folder, "product"), []
    for g in groups:
        ware = next(r for r in sorted(products.values(), key=lambda r: int(r["id"])) if r["group_id"] == str(g))
        out.append(case(f"{name}-shop-{g}", f"shop {g} sells the seed's wares (the first: content {ware['content_id']})",
                        [f"shopopen {g}", rf"until shoplist: \d+ wares: (.*; )?{ware['content_id']}\b 20 check shoplist", "wait 40", f"shot bc-codes-{name}-shop-{g}.png 960", *CLOSE],
                        [rf"shoplist: \d+ wares: (.*; )?{ware['content_id']} "]))
    return out


def sales(name, folder):
    """Two rounds at the auction house (one per visit), every bid raised: the seed's items are in the bag, as announced."""
    with open(os.path.join(folder, "bc_seed.json"), encoding="utf-8") as f:
        items = json.load(f).get("auction_items", {})
    first, second = (items.get(str(c), c) for c in (287, 288))
    steps = ["fixture gil 900000", f"fixture items {first} {second}"]
    for script in ("sc_e_0424", "sc_e_1054"):
        steps += ["bcflag ScenarioFlag1 203 1", "warp 5 1", r"until scene field; map 5;(?!.*; script ).*field state Player 40", "warp 111 1",
                  r"until scene field; map 111;(?!.*; script ).*field state Player 40", "freefield", "bcanswer" + " 0" * 12, f"script {script}", "sleep 2",
                  r"until scene field; map [1-9]\d*;(?!.*(title window|; script )).*field state Player 150 every 0.8 repeat press action",
                  f"fixture items {first} {second}"]
    return case(f"{name}-auction", f"the auction's contents {first} and {second} are in the bag after the sales", steps,
                [rf"fixture items: gil 890000 {first}x[1-9]", rf"fixture items: gil 870000 {first}x[1-9]\d* {second}x[1-9]"], fail=SOFT)


def breaks(folder, *contents):
    """Weapons and shields used from the Item list: each casts the skill the seed gave it, and is used up or not."""
    content, steps, wants = rows(folder, "content"), ["turbo off", *LOCKE, "bckeep on manual"], []
    tables = {"2": rows(folder, "weapon"), "3": rows(folder, "armor")}
    for c in contents:
        gear = tables[content[str(c)]["type_id"]][content[str(c)]["type_value"]]
        steps += [f"fixture give {c} 2", f"fixture items {c}", f"battle {CALM} normal", *FIGHT, "enemyhp 30000",
                  r"until battle focus: (\?\?|(?!none|\?)\w) 30 check battlefocus", "battleitem open 3", "wait 20", f"battleitem pick {c}", "wait 20",
                  "ledger clear", "battleitem target e0", "sleep 7", f"shot bc-codes-break-{c}.png 960", "units", "ledger 60", "endfight", FIELD,
                  f"fixture items {c}"]
        wants += [rf",act,,P,\d+,[^\n]*?,3,{gear['trigger_ability_id']},", rf"fixture items: gil \d+ {c}x{'[14]' if gear['destroy_rate'] == '100' else '[25]'}\b"]   # (a new game's bag holds three of some)
    return case("boogaloo-breaks", "electricboogaloo: a knife casts an enemy's skill, a shield an esper, a sword a Bushido technique; "
                "i: a relic and the Sprint Shoes theirs",
                [*steps, "bckeep off", "turbo on", *OPENING], wants)


def guests(name, folder, ids=(15, 16, 17)):
    """Three guests join: the first one's commands in a battle are the seed's (the picture; bcskills lists the fourteen only)."""
    commands = json.load(open(os.path.join(folder, "bc_seed.json"), encoding="utf-8"))["commands"]
    status = rows(folder, "character_status")
    has = [commands[c]["name"] for c in (status[str(ids[0])][f"command_id{k}"] for k in range(1, 7)) if c in commands]
    party = " ".join(map(str, ids))
    return case(f"{name}-guests", f"o: the guests' own commands ({', '.join(has)})", ["tofield", f"fixture join {party}", "fixture leave 1 31 32",
                "turbo off", f"battle {CALM} normal", *FIGHT, r"until battle focus: (\?\?|(?!none|\?)\w) 30 check battlefocus", "wait 60",
                f"shot bc-codes-{name}-guests.png 960", "endfight", "turbo on", FIELD, "fixture join 1", f"fixture leave {party}"],
                [rf"fixture: party [^\n]*{ids[0]} "])


def batch(seeds, lane):
    at = {n: os.path.join(seeds, n) for n in SEEDS}
    q = [start("chaos", lane),
         commands("chaos", at["chaos"], why="metronome's R-Chaos three times; w and o: a random act, a skill, two at once"),
         case("chaos-natural", "supernatural and naturalmagic: everyone learns by level", ["bcskills", "bcjoin 2", "bcjoin 6", "fixture level party 30",
              "sleep 2", "bcskills", *MENU, "press down", "wait 10", "press action", "wait 30", "press action", "wait 30", "press action", "wait 50",
              "shot bc-codes-chaos-magic.png 1280", *CLOSE], fail=SOFT),
         case("chaos-changed", "questionablecontent: a changed item says so", ["fixture items 17", *MENU, "press action", "wait 60",
              "shot bc-codes-chaos-items.png 1280", *CLOSE], fail=SOFT),
         boss_box(at["chaos"], 267, 366, walk=RACK), boss_box(at["chaos"], 203, 498, "chaos-box-empty"),
         start("nine", lane),
         commands("nine", at["nine"], (10, 13, 16, 18, 19, 24, 27, 29), "endless9, replaceeverything, nocombos: every command nine times over"),
         guests("nine", at["nine"]),
         start("combos", lane),
         commands("combos", at["combos"], why="allcombos: two skills in every one"),
         *shops("combos", at["combos"], (19, 20, 25, 28)), sales("combos", at["combos"]),
         start("boogaloo", lane),
         breaks(at["boogaloo"], 95, 201, 108, 300, 329)]
    return {"name": "bc-codes-seeded", "mod": "bc", "about": "what a made seed tells (pr/tests/bc_codes_seeded.py)",
            "runs": [{"name": "bc-codes-seeded", "kind": "kit", "game": "ff6", "fresh": True, "graphics": True, "minutes": 60, "requests": q}]}


if __name__ == "__main__":
    b = batch(sys.argv[1], dict(a.split("=", 1) for a in sys.argv[3:]))
    with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
        json.dump(b, f, ensure_ascii=False, indent=1)
    print(len(b["runs"][0]["requests"]), "cases")
