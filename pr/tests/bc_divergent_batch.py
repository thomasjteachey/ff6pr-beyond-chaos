"""The game test of Divergent Paths: a batch for the kit's runner that plays the three ways to Narshe, scene by scene.

  pr/.venv/Scripts/python tests/bc_divergent_batch.py OUT.json      (needs the vanilla ROM and pr/vanilla; half a minute)

The ways are the ones tests/test_bc_divergent.py finds on the seed's files. Each scene of theirs that the scenario tells
another way, or that somebody joins or leaves in, is one request: the story's flags as they are there, the party on the
cell where the scene starts, the scene itself with its fights and answers; then the party must stand in the room and on the
cell where the walk says, with the people it says. A way is a run of its own, since its party can only come from its own
scenes (Banon). The last run is Sabin's way again with the shortened scenes (notawaiter). Make the batch again when a
scene changes.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "tools")]
import test_bc_divergent as T  # noqa: E402
import bc_divergent_story as V  # noqa: E402
import story_walk as SW  # noqa: E402
from bc_tower_batch import FAIL, there  # noqa: E402

NAME, SEED = "bc-divergent", 4242424242
W = SW.W
WON = " every 0.8 repeat press action"              # `there` after a fight: through the victory screen
FALL = ["until scene battle 240", "until battle phase Play 60", "endfight", "sleep 8", "endfight"]
KEYS = ("up", "right", "down", "left")
UP = 0
BEFORE = ((0, 1), (-1, 0), (0, -1), (1, 0))       # the cell a party facing so comes from
RAFT, HUB, CAFE, OFFER, VELDT = "Map_30390", "Map_40012", "Map_20071_4", "Map_20071_14", "sc_e_0239"
GAU, DRIED_MEAT = 12, 24      # his status id; the meat's content id
WILD_GAU = 549                # the monster he is after a fight on the Veldt, until he joins
ITEM = 3                                            # the battle command
PLAYABLE = range(1, 15)                             # who `story join` can bring in
RAFT_SEEN = 102                                     # ScenarioFlag1: Ultros has been met on the river
# the new coast, where the ways' three sides of the world meet: (what, a cell of the World of Balance)
COAST = [("doma", (170, 79)), ("nikeah", (165, 50)), ("falls", (186, 75)), ("narshe", (84, 36))]


class Player(SW.StoryWalk):
    """A walk that also counts the fights of a scene."""
    fights = 0

    def _run(self, at, script, answers):
        r = super()._run(at, script, answers)
        self.fights += sum(t[1] in ("Encount", "EncountBoss") for t in r.trace)
        return r


class Way:
    def __init__(self, flags):
        w = T.Scenario.walk(flags)
        w.__class__ = Player
        self.w, self.flags, self.map_id = w, flags, {name: m for m, name in w.maps.items()}

    def ids(self, party):
        return "".join(rf"(?=[^;]*\b{c}:Lv)" for c in party)

    def cell(self, at):
        return self.w.room(at.room, at.layers, at.people).in_game(*at.cell[1:])

    def stands(self, at):
        """What `bcev` says of where the party is: a cell of the room as it shows (Room.in_game) or of its whole map."""
        if at.room in self.w.world:
            return rf"map {self.map_id[at.room]} cell [^;]*"
        spots = "|".join(sorted({f"{x},{y}" for x, y in (self.cell(at), at.cell[1:])}))
        return rf"map {self.map_id[at.room]} cell \(?({spots})\)?"

    def point(self, at):
        """The PointIn to come in by: on the party's layer, the nearest one."""
        room = self.w.room(at.room, at.layers, at.people)
        spots = [(n != at.cell[0], abs(x - at.cell[1]) + abs(y - at.cell[2]), p["object_id"])
                 for n, o, p in room.of_type(W.POINT_IN) for x, y in [W.cells(o)[0]]]
        return min(spots)[2]

    def told(self, before, at):
        """The flags that the story has set or cleared since `before`, as `story flags` takes them."""
        return " ".join(f"ScenarioFlag{i // 256 + 1}:{i % 256}={b}"
                        for i, (a, b) in enumerate(zip(before.scenario, at.state.scenario)) if a != b)

    def scene(self, at, name, answers=()):
        """The scene, and what it takes: (where it ends, its scripts, its fights)."""
        self.w.fights = 0
        end, _, played = self.w.scene(at, name, answers=answers)
        return end, [s for _, s in played], self.w.fights

    def steps(self, who, at):
        """[(At, facing, script, answers, end, fights, whether Gau is named)]: the way's scenes worth a look; and the At it ends on."""
        first, goals, _, closed = T.WAYS[who]
        self.w.closed = set(closed)
        told = set(V.scripts()) | set(V.OWN_IDS)
        took = [(at, None, first, (), self.scene(at, first)[0])]
        at = took[0][-1]
        for goal in goals:
            _, at = self.w.play(at, goal, limit=900)
            took += self.w.took
        out, seen = [], set()
        for spot, facing, script, answers, end in took:
            if script is None or (spot.room, script, end.room, end.cell) in seen:
                continue
            spot.state.facing = facing
            _, played, fights = self.scene(spot, script, answers)
            if told & set(played) or end.state.party != spot.state.party:
                seen.add((spot.room, script, end.room, end.cell))
                out.append((spot, facing, script, answers, end, fights))
        return out, at


def requests(way, who, hub, start, run):
    """One way's requests: to the moogle's choice first, the ways taken before it told by their flags and people."""
    out = []

    def request(rid, about, steps, passes):
        out.append({"id": f"{NAME}-{run}-{rid}", "from": about, "keep_going": True, "steps": steps, "pass": passes, "fail": FAIL})

    raft, table = way.map_id[RAFT], way.map_id["Map_20081_1"]
    base = " ".join(f"ScenarioFlag{n // 256 + 1}:{n % 256}={int(n != RAFT_SEEN)}" for n in T.SO_FAR)
    request("banon", "the story as far as the Returners' table: Banon comes along",
            ["boot", f"until seed {SEED} made in 400 check bcevgen {SEED} {f'{T.FLAG} {way.flags}'.strip()}", "bccheck",
             "encounters cancel on", "tofield", "skipmsg on", "bcskipnaming on", "bckeep on", f"story flags {base}", "story join 2 5 6",
             f"warp {table}", there(table, 60), "freefield", "story flags AreaLocalVariable:1=1", "script sc_e_0062_1",
             there(way.map_id["Map_20081_6"], 240), "bcev"],
            [f"seed {SEED} made in", f"party {way.ids([1, 5, 6, 15])}"])
    request("hub", "Ultros on the raft, and the moogle asks whose way comes first",
            [f"warp {raft}", there(raft, 60), "story flags MapLocalVariable:1=2", "script sc_e_0143_1", *FALL[:2], "sleep 1",
             f"shot {NAME}-{run}-raft.png 1280", *FALL[2:], there(way.map_id[HUB], 240) + WON, "sleep 1", "bcev",
             f"shot {NAME}-{run}-hub.png 1280"],
            [f"{way.stands(hub)}; party {way.ids(hub.state.party)}"])
    owned = sorted({c for c in start.state.roster if c in PLAYABLE} - {1, 2, 3, 5, 6})
    steps, end = way.steps(who, start)
    for n, (spot, facing, script, answers, then, fights) in enumerate(steps):
        there_id, here_id = way.map_id[then.room], way.map_id[spot.room]
        x, y = way.cell(spot)
        do = ["endscript"]                              # a scene that hangs fails its own case, not the ones after it
        do += [f"story join {' '.join(map(str, owned))}"] if owned and not n else []
        told = way.told(hub.state, spot)
        do += [f"story flags {told}"] if told else []
        do += [f"story join {GAU}"] if n and steps[n - 1][2] == VELDT else []      # so the later cases don't hang on that one
        if script == VELDT:                             # the wild boy shows up after a fight there, by chance, and is fed
            do += [f"warp {here_id} {way.point(spot)}", there(here_id, 60), f"fixture give {DRIED_MEAT} 9", "veldtopen", "encounters cancel off"]
            do += ["bo encountertype off"]              # an earlier test may have left every fight a side attack: he never comes after those
            # nobody may touch him before he has eaten: auto-battle hits him, and he runs. Once he has joined, the rounds left are plain fights
            for _ in range(3):
                do += ["until scene battle|field state Battle 120 every 0.4 repeat veldtwalk", "until battle phase Play 60", "bckeep on manual", "veldtgau ask",
                       "endfight", rf"until monster {WILD_GAU} [1-9]|scene field|battle phase WinResult 30 every 0.2", f"act p1 {ITEM} item:{DRIED_MEAT} e0 turn while-active",
                       "sleep 5", "state", "bckeep on", there(here_id, 240) + WON, "sleep 2", there(here_id, 240) + WON]
            do += ["encounters cancel on", "bcev", "eventstate ScenarioFlag1:126"]
            request(f"{n:02d}-gau", "fights on the Veldt until Gau comes: Banon and Terra meet him", do, [rf"party {way.ids([12])}"])
            continue
        do += [f"warp {here_id} {way.point(spot)}", there(here_id, 60), "partyheal", f"fieldcell {x} {y}"]
        ops = [m["mnemonic"] for m in way.w.script(script, spot.room)["Mnemonics"]]
        do += [f"press {KEYS[facing]} 4"] if facing is not None and "BranchByPlayerDirection" in ops else []
        do += ["bcanswer " + " ".join(map(str, answers or (0,) * 6))]
        calls = [s for m in way.w.script(script, spot.room)["Mnemonics"] for s in m["operands"]["sValues"] if s]
        if "UI非表示" in calls and then.room == spot.room and facing is not None:
            # it takes the screen, and only the step onto its trigger gives it back at the end
            do += [f"fieldcell {x + BEFORE[facing][0]} {y + BEFORE[facing][1]}", f"until script {script} 30 every 0.5 repeat press {KEYS[facing]} 8"]
            began = f"matched: script {script}"
        elif any("ショップを開く" in s for s in calls):      # a shop gives control back to a talk only: they speak to its keeper
            do += [f"press {KEYS[UP]} 4", f"until script {script} 30 every 0.5 repeat press action"]
            began = f"matched: script {script}"
        else:
            do += [f"script {script}"]
            began = f"script {script} started"
        if any("ショップを開く" in s for s in calls):
            do += ["until shoplist: [1-9] 60 check shoplist", there(there_id, 60) + " every 0.8 repeat press cancel"]
        for i in range(fights):
            do += ([r"until scene field; map \d+ 120" + WON] if i else []) + FALL
        # another scene may start a second after the first or its fight: the party stands still when it is over too
        do += [there(there_id, 150) + (WON if fights else ""), "sleep 3", there(there_id, 60), "sleep 2", there(there_id, 15)]
        do += ["bcev", f"shot {NAME}-{run}-{n:02d}.png 960"]
        request(f"{n:02d}-{re.sub('^sc_(e_|bc_dv_)?', '', script)}",
                f"{script} in {spot.room}: on to {then.room}, party {then.state.party}", do,
                [began, f"{way.stands(then)}; party {way.ids(then.state.party)}"])
    return out, end


def world_looks(way):
    """The world map as the scenario redraws it, and a few of its lines as the game has them."""
    m = way.map_id["Map_10010"]
    out = [{"id": f"{NAME}-world", "from": "the World of Balance's new coast and rivers", "keep_going": True,
            "steps": [s for n, (what, (x, y)) in enumerate(COAST) for s in
                      ([f"warp {m} 1", there(m, 60)] if not n else []) + [f"fieldcell {x} {y}", "sleep 2", f"shot {NAME}-world-{what}.png 1280"]],
            "pass": [f"scene field; map {m};"], "fail": FAIL}]
    keys = ["E0165_00_358_a_01", "E0165_00_358_a_02", "E0248_00_095_a_01"]
    out.append({"id": f"{NAME}-lines", "from": "lines the scenario says otherwise", "keep_going": True,
                "steps": [s for k in keys for s in (f"bcmsg {k}", f"bccha {k}")],
                "pass": ["Seems to want to come with us", r"Board the ferry\?"], "fail": FAIL})
    return out


def batch():
    T.Scenario.setUpClass()
    runs = []

    def run(name, out, minutes):
        runs.append({"name": f"{NAME}-{name}", "kind": "kit", "game": "ff6", "fresh": True, "graphics": True, "minutes": minutes, "requests": out})

    way = Way("")
    hub = at = T.Scenario.hub(way.w)
    for who in ("Terra", "Sabin", "Locke"):
        out, at = requests(way, who, hub, at, who.lower())
        run(who.lower(), out + (world_looks(way) if who == "Terra" else []), 40)
    way = Way("notawaiter")
    hub = T.Scenario.hub(way.w)
    run("short", requests(way, "Sabin", hub, hub, "short")[0], 30)
    return {"name": NAME, "mod": "bc", "about": f"Divergent Paths, seed {SEED}: made by the mod's pr/tests/bc_divergent_batch.py", "runs": runs}


if __name__ == "__main__":
    made = batch()
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
        json.dump(made, f, indent=1)
        f.write("\n")
    T.Scenario.doClassCleanups()
    for r in made["runs"]:
        print(r["name"], len(r["requests"]), "requests")
