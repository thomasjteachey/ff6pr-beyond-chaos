"""The game test of Beyond Chaos's cave modes: a batch for the kit's runner that plays the start, a way through, the rest
stops and the end of a racecave and a speedcave seed.

  pr/.venv/Scripts/python tests/bc_caves_batch.py OUT.json SEED_DIR...      SEED_DIR: seeds tools/bc_seed.py made with
                                                                            --mode racecave, speedcave or ancientcave
Each seed is five short runs, so the machine's other lanes get their turns: the start (New Game, the wheel, a Warp out), a
party's way door by door from the first room to the last, a rest stop with each kind of person in it, the fights (against
the clock, in a copied room with the one who may run away after it, a chest), and the end. Each run makes the seed first.
Cells, scripts and characters come from the seed's files, so make the batch again when a cave changes.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "tools")]
import kitpath  # noqa: E402,F401
import room_clones as RC  # noqa: E402
from bc_tower_batch import FAIL, FIRST_ROOM, LAST_ROOM, PUZZLES, STARTS, STEP, Walk, onto, there  # noqa: E402
from prkit import room_walk as W  # noqa: E402

NAME = "bc-caves"
DECK, SUMMIT = 268, 571
RICH = 300000
WON = " every 0.8 repeat press action"      # `there` after a fight: through the victory screen
# every enemy falls, and once more: Beyond Chaos gives Life 3 to any monster, and one it raised would fight on
FALL = ["endfight", "sleep 8", "endfight"]
# what a person's script does, by a word only it has; the first that fits
KINDS = [("save", "KIT:save_here"), ("shop", "KIT:shop"), ("friend", "BC:ally"), ("inn", "RecoveryHP"), ("parties", "KIT:party_menu"),
         ("coliseum", "コロシアム開始"), ("unequip", "全員の装備を外す"), ("rename", "名前入力"), ("fight", "SetTimer"), ("esper", "GetItem")]


class Cave(Walk):
    def __init__(self, seed_dir):
        super().__init__(seed_dir, "bc_caves.json")
        self.seed, self.events = (self.load(f"{n}.json") for n in ("bc_seed", "bc_events"))
        self.mode = self.seed["mode"]
        self.part = self.events["mode:" + self.mode]
        self.people = {}                                       # {kind: [(map, script, its instructions, record)]}
        for p in self.report["people"]:
            rel = self.report["scripts"].get(str(p["script"]))
            if rel:
                ops = [(o["mnemonic"], o["operands"]) for o in self.load(f"files/{rel}")["Mnemonics"]]
                words = " ".join(m for m, _ in ops) + " " + " ".join(s for _, o in ops for s in o["sValues"] if s)
                kind = next(k for k, word in KINDS if word in words)
                self.people.setdefault(kind, []).append((p["map"], os.path.basename(rel)[:-5], ops, p))

    def load(self, rel):
        with open(os.path.join(self.seed_dir, *rel.split("/")), encoding="utf-8") as f:
            return json.load(f)

    def price(self, ops):
        return next((int(s.split()[1]) for _, o in ops for s in o["sValues"] if s and s.startswith("BC:pay ")), 0)

    def up_to(self, m, at):
        """(PointIn id, (x, y, key)): where to start in a room, stand and look to face the one at a cell."""
        room = self.world.room(m)
        for n, o, p in room.of_type(W.POINT_IN):
            area = self.on_foot(room, (n, *W.cells(o)[0]))
            for (a, b), key in STEP.items():
                if (n, at[0] + a, at[1] + b) in area:
                    return p["object_id"], (*room.in_game(at[0] + a, at[1] + b), key)
        raise ValueError(f"nobody can walk up to {at} in room {m}")

    def step_away(self, m, point):
        """The keys of a step from a PointIn's cell to a free one beside it, and back."""
        room = self.world.room(m)
        n, x, y = next((n, *W.cells(o)[0]) for n, o, p in room.of_type(W.POINT_IN) if p["object_id"] == point)
        doors = {(a, *cell) for a, o, _ in room.of_type(W.GOTO_MAP) for cell in W.cells(o)}
        area = self.on_foot(room, (n, x, y)) - doors
        return next((STEP[-a, -b], back) for (a, b), back in STEP.items() if (n, x + a, y + b) in area)

    def boss_foes(self, script):
        """The monsters of the fight a script starts."""
        folder = next(d for d, _, files in os.walk(os.path.join(self.seed_dir, "files")) if script + ".json" in files)
        ops = self.load(os.path.relpath(folder, self.seed_dir).replace(os.sep, "/") + f"/{script}.json")["Mnemonics"]
        party = next(o["operands"]["iValues"][0] for o in ops if o["mnemonic"] == "EncountBoss")
        return "|".join(map(str, self.monsters([party])))


def strolls(c, m):
    """Whether a room has the free cells for a walk back and forth."""
    try:
        return bool(c.stroll(m))
    except SystemExit:
        return False


def runs(seed_dir):
    c = Cave(seed_dir)
    part, out, race = c.part, [], c.mode == "racecave"
    levels, starters = part["levels"], part["starters"]
    seed, flags = c.seed["seed"], c.seed["flags"]
    parts = {}

    def begin(name):
        """The requests from here on are a run of their own."""
        nonlocal out
        out = parts[name] = []
        request(f"{name}-make", "the seed is made and put in, its rooms with it",
                ["boot", f"until seed {seed} made in 400 check bcevgen {seed} mode={c.mode} {flags}", "bccheck", "encounters cancel on"],
                [f"seed {seed} made in", r"lookups: (\d+)/\1 as the tables", "cancel True"])

    def request(rid, about, steps, passes, fail=FAIL):
        out.append({"id": f"{NAME}-{c.mode}-{rid}", "from": about, "keep_going": True, "steps": steps, "pass": passes, "fail": fail})

    def here(who):
        return rf"here \[[^\]]*\b{who}:Lv{levels[str(who)]}:"

    # what a run needs of New Game: the cave's own start, up to the first moment on the deck
    fresh = ["totitle", "newgamego", "skipmsg on", there(DECK, 180), "freefield"]
    begin("start")
    owned = " ".join(map(str, sorted({1, *starters})))      # Terra, who left, keeps her record; no menu offers her (the picture)
    request("start", "New Game: the Falcon's deck, the pilot alone, BC's starters at BC's levels, three espers, nothing else",
            fresh + ["sleep 2", "bcev", "bccave", "bcskills",
             f"shot {NAME}-{c.mode}-deck.png 1280"],
            [rf"map {DECK} cell \(?\d+,\d+\)?; party {part['pilot']}:Lv{levels[str(part['pilot'])]}; owned \[{owned}\]",
             rf"cave: parties {part['pilot']} \|  \| , party 1 walks"] + [here(w) for w in starters])
    # the wheel: racecave's leaders stand in the menu for good; the others join them, as a player would put them
    rest = [w for w in starters if w not in part.get("leaders", ())]
    lead = part.get("leaders") or [rest.pop(0) for _ in range(3)]
    teams = [[w] + rest[k:9:3] for k, w in enumerate(lead)]
    spec = " ".join(",".join(map(str, t)) for t in teams)
    parties = r" \| ".join(",".join(map(str, t)) for t in teams)
    request("wheel", "the wheel: the menu for three parties (racecave: its leaders in them), then Kefka's Tower",
            ["bcanswer 0", "script sc_e_FAoutboard", "until party menu open 60 check partymenu", "sleep 2",
             f"shot {NAME}-{c.mode}-parties.png 1280", f"storyparties 1 {spec}", "partymenu close", there(FIRST_ROOM, 120), "bccave",
             f"shot {NAME}-{c.mode}-first.png 1280"],
            ["party menu open; parties " + (r" \| ".join(map(str, lead)) if race else r"\d+"), "party menu closed",
             f"scene field; map {FIRST_ROOM};", f"cave: parties {parties}, party 1 walks"])
    request("leave", "a Warp out of the tower: the deck again, the pilot at the wheel",
            ["script sc_tlp", there(DECK, 60), "bccave"],
            [f"scene field; map {DECK};", rf"cave: parties {part['pilot']} \|  \| , party 1 walks"])

    # --- a party's whole way, door by door; each door starts at its room's own entrance, so that one that fails doesn't
    # take the ones after it along
    begin("route")
    start = min((s for s in STARTS if c.route(s, LAST_ROOM)), key=lambda s: len(c.route(s, LAST_ROOM)))
    route, seen = c.route(start, LAST_ROOM), set()
    point, _ = c.entry(FIRST_ROOM, start[1])
    steps = fresh + [f"warp {FIRST_ROOM} {point}", there(FIRST_ROOM), "fieldcell {} {}".format(*c.world.room(FIRST_ROOM).in_game(*start[2:]))]
    for n, (room, hops, to, _) in enumerate(route):
        steps += [f"story flags {PUZZLES[room]}"] if room in PUZZLES else []
        steps += [f"warp {room} {route[n - 1][3]}", there(room)] if n else []
        steps += onto(hops) + [there(to), "bcev"]
        if to in c.made and to not in seen and n % 4 == 0:
            seen.add(to)
            steps += ["sleep 1", f"shot {NAME}-{c.mode}-{to}.png 960"]
    request("route", f"a party's way through {len(route)} doors to the last room", steps, [f"scene field; map {to};" for _, _, to, _ in route])

    # --- a rest stop: each of its people
    begin("stops")
    three = [f"storyparties 1 {spec}"]
    def visit(kind, about, steps, passes, pick=lambda people: people[0], more=()):
        if kind not in c.people:
            return
        m, script, ops, p = pick(c.people[kind])
        point, _ = c.entry(m)
        request(f"stop-{kind}" + "".join(more), about.format(m=m, price=f"{c.price(ops):,}"),
                [f"warp {m} {point}", there(m), "bccave"] + [s.format(m=m, script=script) for s in steps(ops, p)],
                [x.format(m=m, price=c.price(ops)) for x in passes(ops, p)])

    request("rich", "gil for the rest stops", fresh + three + [f"fixture gil {RICH}", "bcskipnaming on", "kitshops off", "bcev"], [f"gil {RICH}\\D"])
    if race:
        request("rows", "the menu's Formation: a pick changes the row at once, and nobody changes places",
                ["kitrows", "press menu", "until field state Menu 15", "sleep 1", "press down 6", "press down 6", "press down 6", "press down 6", f"shot {NAME}-{c.mode}-menu.png 1280",
                 "press action 6", "sleep 1", "press action 6", "sleep 1", "press down 6", "press action 6", "sleep 1", f"shot {NAME}-{c.mode}-rows.png 1280",
                 "press cancel 6", "sleep 1", "press cancel 6", "sleep 1", "kitrows"],
                ["rows only True; party \\[" + " ".join(f"{w}:{row}" for w, row in zip(teams[0], rows)) for rows in (["Front"] * 4, ["Back", "Back", "Front", "Front"])])
    m = c.people["inn"][0][0]
    esper = next(x for x in c.people["esper"] if x[0] == m)
    point, spot = c.up_to(m, esper[3]["at"])
    stone = next(o["iValues"][0] for k, o in esper[2] if k == "GetItem")
    flag = esper[3]["gone"][1]
    request("stop-esper", f"room {m}: walked up to and talked to, an esper comes along and is gone",
            [f"warp {m} {point}", there(m), "sleep 1", f"shot {NAME}-{c.mode}-stop.png 1280", f"fieldcell {spot[0]} {spot[1]}",
             f"press {spot[2]} 4", "press action", "sleep 2", there(m, 40), f"eventstate esper:{stone} ScenarioFlag3:{flag}",
             "sleep 1", f"shot {NAME}-{c.mode}-stop-after.png 1280"], [f"esper:{stone} 1; ScenarioFlag3:{flag} 1"])
    # (as the SNES's inns: the four who walk, not those who wait; `here` is one line for all)
    visit("inn", "room {m}: the innkeeper heals the party for {price} gil",
          lambda o, p: ["fixture hurt", "bccave", "bcanswer 0", "script {script}", "sleep 1", there("{m}", 60), "bccave", "bcev"],
          lambda o, p: [r"here \[(\d+:Lv\d+:HP1/\d+ ?)+\]", f"gil {RICH - c.price(o)}\\D"]
          + [rf"here \[[^\]]*\b{w}:Lv\d+:HP(\d+)/\1\b" for w in teams[0]])
    visit("save", "room {m}: a save point for {price} gil, until one walks away",
          lambda o, p: ["bcanswer 0", "script {script}", "sleep 1", there("{m}", 30), "kitsave",
                        *(f"press {key} 16" for key in c.step_away(p["map"], c.entry(p["map"])[0])), "wait 30", "kitsave"],
          lambda o, p: [r"kitsave: allowed at \({m}, \d+, \d+\), .*CanSave True, IsSavePoint True", "kitsave: allowed at -, .*CanSave False"])
    visit("shop", "room {m}: a shop",
          lambda o, p: ["script {script}", "sleep 1", there("{m}", 30), "log"],
          lambda o, p: [r"\[kit shop\] " + next(s.split()[1] for _, x in o for s in x["sValues"] if s and s.startswith("KIT:shop")) + " reached"])
    visit("unequip", "room {m}: everyone's equipment into the bag",
          lambda o, p: [f"kitequip {teams[0][0]}", "bcanswer 1", "script {script}", "sleep 1", there("{m}", 30), f"kitequip {teams[0][0]}"],
          lambda o, p: [r"kitequip \d+: \S+ slots (?!93 93 198 199 200 200)", r"kitequip \d+: \S+ slots 93 93 198 199 200 200"])
    visit("rename", "room {m}: the leader's name",
          lambda o, p: ["bcskipnaming off", "bcanswer 0", "script {script}", "until naming: open, ' 20 check naming", "naming Tester",
                        there("{m}", 30) + " every 1.5 repeat press action", "bcskipnaming on", f"kitequip {teams[0][0]}"],
          lambda o, p: [f"kitequip {teams[0][0]}: Tester slots"])

    def ally(o):
        return list(map(int, next(s for _, x in o for s in x["sValues"] if s and s.startswith("BC:ally")).split()[1:]))
    visit("friend", "room {m}: a friend comes along at BC's level, and is in no other rest stop",
          lambda o, p: [f"storyparties 1 {teams[0][0]},{teams[0][1]} {teams[1][0]} {teams[2][0]}", "script {script}", "sleep 1",
                        there("{m}", 40), "bccave", "eventstate ScenarioFlag3:%d" % p["gone"][1], f"shot {NAME}-{c.mode}-friend.png 1280"],
          lambda o, p: [rf"cave: parties {teams[0][0]},{teams[0][1]},{ally(o)[0]} \|", rf"here \[[^\]]*\b{ally(o)[0]}:Lv{ally(o)[1]}:",
                        f"ScenarioFlag3:{p['gone'][1]} 1"],
          pick=lambda people: next(x for x in people if ally(x[2])[0] not in starters))
    if "coliseum" in c.people:
        m, script, _, _ = c.people["coliseum"][0]
        request("stop-coliseum", f"room {m}: the arena's words, then its wagers",
                fresh + [f"warp {m} {c.entry(m)[0]}", there(m), "bcanswer 2", f"script {script}", "sleep 1",
                 there(m, 60), "bcanswer 0", f"script {script}", "sleep 4", "coliseumstate", f"shot {NAME}-{c.mode}-coliseum.png 1280"],
                [f"scene field; map {m};"])

    # --- fights
    begin("fights")
    out[0]["steps"] += fresh + three + [f"fixture gil {RICH}"]
    foes = {x[1]: "|".join(map(str, c.monsters([o["iValues"][0] for k, o in x[2] if k == "Encount"]))) for x in c.people["fight"]}

    def seconds(x):
        return next(o["rValues"][0] for k, o in x[2] if k == "SetTimer")
    first, shortest = c.people["fight"][0], min(c.people["fight"], key=seconds)
    visit("fight", "room {m}: a fight against the clock, won",
          lambda o, p: ["bcanswer 0", "script {script}", "until scene battle 60", "until enemies \\[monster 60",
                        "until battle phase Play 60", f"shot {NAME}-{c.mode}-soldiers.png 1280"] + FALL + [there("{m}", 90) + WON, "bccave"],
          lambda o, p: [f"enemies \\[monster ({foes[first[1]]}) "])
    visit("fight", f"room {{m}}: a fight against the clock, {seconds(shortest):.0f} seconds: the time runs out and the fight ends",
          lambda o, p: ["bckeep on", "bcanswer 0", "script {script}", "until scene battle 60", "until enemies \\[monster 60",
                        "enemyhp 65000", f"until {there('{m}')[6:-3]} {seconds(shortest) + 90:.0f} repeat press action", "bckeep off", "bccave"],
          lambda o, p: [f"enemies \\[monster ({foes[shortest[1]]}) ", "scene field; map {m};"],
          pick=lambda people: shortest, more="-time")
    visit("fight", "room {m}: a fight against the clock, lost: no game over, those who fell get up with 1 HP",
          lambda o, p: ["fixture hurt 2", "bcanswer 0", "script {script}", "until scene battle 60", "until enemies \\[monster 60",
                        there("{m}", 150) + WON, "sleep 2", "bccave"],
          lambda o, p: [f"enemies \\[monster ({foes[first[1]]}) "] + [rf"here \[[^\]]*\b{w}:Lv\d+:HP1/" for w in teams[0]], more="-lost")
    visit("parties", "room {m}: the three parties changed for {price} gil, the leaders where they are",
          lambda o, p: [f"storyparties 2 {spec}", "bcanswer 0", "script {script}", "until party menu open 60 check partymenu", "sleep 2",
                        f"shot {NAME}-{c.mode}-parties-stop.png 1280", "partymenu close", there("{m}", 60), "bccave"],
          lambda o, p: ["party menu open; parties " + r" \| ".join(map(str, lead)), "party 2 walks"])

    # --- a battle in a copied room, and the one who may run away after it
    who, slot = part["runaway"], next(int(n) for n, w in part["cast"].items() if w == part["runaway"])
    rows = c.rows("map")
    m, (point, x, y, keys) = next((r["map_id"], c.stroll(r["map_id"])) for r in c.report["rooms"]
                                  if rows[r["map_id"]]["monster_set_id"] not in ("", "0") and r["map_id"] in {to for _, _, to, _ in route}
                                  and strolls(c, r["map_id"]))
    sets = c.rows("monster_set")[int(rows[m]["monster_set_id"])]
    pack = "|".join(map(str, c.monsters([int(v) for k, v in sets.items() if k[-1].isdigit() and k != "id" and int(v)])))
    fight = [f"fieldcell {x} {y}", "encounters cancel off next on", f"pace {keys} 24 30", "until scene battle 40", "until enemies \\[monster 60",
             "until battle phase Play 60"] + FALL + [there(m, 90) + WON, "encounters cancel on next off", "bccave"]
    others = [w for w in starters if w != who][:3]
    front = next(int(v) for k, v in sets.items() if k[-1].isdigit() and k != "id" and int(v))
    request("runaway", f"a battle in copied room {m} with BC's formations, {who} stays; after one that begins face to face he runs away "
            "and waits in the rest stops again",
            [f"story flags ScenarioFlag3:{96 + slot}=1", f"storyparties 1 {who},{others[0]} {others[1]} {others[2]}", f"warp {m} {point}", there(m),
             "bccave draw 255"] + fight +
            ["bccave draw 0", f"battle {front} normal", "until battle phase Play 60"] + FALL + [there(m, 90) + WON, "bccave",
             "bccave draw -1", f"eventstate ScenarioFlag3:{96 + slot}", "log"],
            [f"enemies \\[monster ({pack}) ", rf"cave: parties {who},{others[0]} \|", rf"cave: {who} ran away", rf"cave: parties {others[0]} \|", rf"ScenarioFlag3:{96 + slot} 0"])

    # --- a chest of a long cave's: its flag is one the game never used
    top = set(sorted(c.report["chest_flags"].values(), reverse=True)[:12])
    for m in sorted(c.made):
        found = [(point, steps, p) for point in [q["object_id"] for _, _, q in c.world.room(m).of_type(W.POINT_IN)]
                 for steps, _, p in c.ways(m, c.world.point(m, point)).values()
                 if p["object_type"] == RC.CHEST and p["flag_id"] in top and p.get("content_id", 0) > 1 and not p.get("monster_party_id")]
        if found:
            point, steps, p = found[0]
            item = f"item:{p['content_id']}"
            request("chest", f"a chest in copied room {m}, treasure flag {p['flag_id']}: open for good",
                    [f"warp {m} {point}", there(m), f"eventstate {item}"] + onto(steps, ["press {} 4", "press action", "sleep 2", "press action"]) +
                    [there(m), f"eventstate {item}", f"warp {m} {point}", there(m), "sleep 1", f"shot {NAME}-{c.mode}-chest.png 960"],
                    [f"{item}\\D+[1-9]"])
            break

    # --- the end
    begin("end")
    out[0]["steps"] += fresh
    enter = [f"storyparties 1 {spec}", f"warp {SUMMIT}", there(SUMMIT), "bckeep on", "bcanswer 0 0 0", "script sc_e_1002_1",
             "until party menu open 90 check partymenu", "sleep 2", f"shot {NAME}-{c.mode}-last.png 1280"]
    if race:
        last = [part["last"][str(k)] for k in (1, 2, 3)]
        bosses = [c.boss_foes(n) for n in ("sc_e_1002_1", "sc_bc_cave_last_1", "sc_bc_cave_last_2")]
        steps, passes = enter + ["partymenu close"], ["party menu open; parties " + r" \| ".join(",".join(map(str, t)) for t in last)]
        for k, foe in enumerate(bosses, 1):
            steps += [f"until enemies \\[monster ({foe}) 120 repeat press action", "bcev", "sleep 2", f"shot {NAME}-{c.mode}-last-{k}.png 1280", "endfight",
                      f"until scene field; map {SUMMIT};|sc_e_1006 90 repeat press action"]      # the next fight starts from the field
            passes += [f"enemies \\[monster ({foe}) ", "battle players " + " ".join(rf"{w}\[[^\]]*\]" for w in last[k - 1])]
        request("end", "past the last room: BC's three parties, a fight for each, and the ending",
                steps + ["until script sc_e_1006 120 repeat press action", "sleep 3", f"shot {NAME}-{c.mode}-ending.png 1280", "bckeep off", "endscript"],
                passes + ["script sc_e_1006"])
    else:
        request("end", "past the last room: nobody says a word, the lineup, Kefka's four fights, and the ending",
                enter + ["partymenu close", "until scene battle 120", "until enemies \\[monster 90", "sleep 2",
                         f"shot {NAME}-{c.mode}-kefka.png 1280",
                         # one fight of the row at a time, each after a few acts: with none played yet the game's own
                         # step to the next fight throws once
                         "sleep 10", "until script sc_e_1006 300 every 10 repeat endfight",
                         "sleep 3", f"shot {NAME}-{c.mode}-ending.png 1280", "bckeep off", "endscript"],
                ["party menu open", "enemies \\[monster ", "script sc_e_1006"])
    request("undo", "no seed: the copied rooms go, New Game is the game's again",
            ["totitle", "bcapply none", "bccheck", "boot", f"warp {FIRST_ROOM}", there(FIRST_ROOM), "bccave"], ["cave: none"])
    return [{"name": f"{NAME}-{c.mode}-{n}", "kind": "kit", "game": "ff6", "fresh": True, "graphics": True, "minutes": 15, "requests": r}
            for n, r in parts.items()], f"{c.mode} {seed} ({flags})"


def batch(dirs):
    made, about = zip(*[runs(d) for d in dirs])
    return {"name": NAME, "mod": "bc", "about": f"Beyond Chaos's cave modes, seeds {'; '.join(about)}: made by the mod's pr/tests/bc_caves_batch.py",
            "runs": [r for some in made for r in some]}


if __name__ == "__main__":
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
        json.dump(batch(sys.argv[2:]), f, indent=1)
        f.write("\n")
