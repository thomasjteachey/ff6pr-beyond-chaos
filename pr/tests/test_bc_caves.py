"""Beyond Chaos's cave modes (ancientcave, speedcave, racecave) in the Pixel Remaster (tools/bc_caves.py), offline.

  pr/.venv/Scripts/python -m unittest tests.test_bc_caves -v      (in pr/; needs the ROM, BC's source and the game's
                                                                  extract; a few minutes, a child process per seed)

The oracle is BC's own run: the doors it joined, its places and the tables of its output.
"""
import functools
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PR = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(PR, "tools"), HERE]
import kitpath  # noqa: E402,F401
import bc_run  # noqa: E402
import prdata as P  # noqa: E402
import test_bc_tower as T  # noqa: E402

FLAGS = "b c d e f g i m n o p q r s t w y z"
SEEDS = [("racecave", "77001", FLAGS), ("speedcave", "12", FLAGS), ("racecave", "2026", "b m q t"),
         ("ancientcave", "77001", FLAGS)]


class Cave(T.Tower):
    RECORDED, PLANNER = "cave", "bc_caves"

    def planned(self):
        """What the port of the seed knows of the people in the rest stops, the fights' parties made up."""
        import bc_cave_people as CP
        import bc_cave_story as CS
        import bc_caves
        import event_translate
        import idmap as M
        import pr_script as PS
        self.fights = {f: (1000 + 2 * i, 1001 + 2 * i) for i, f in enumerate(self.cloner.stops.fights())}
        self.cloner.stops.know = CP.Know(
            cast={n: CP.pr_status(who) for n, who in CS.cast(self.data).items()}, levels=CS.start(self.data)["levels"],
            shops=event_translate.vanilla_shop_groups(),
            parties=self.fights, espers={e: (M.esper_content(e), f"esper {e}") for e in range(27)},
            arena={name: PS.load(name) for name in CP.ARENA_AFTER}, change_parties=CS.change_parties(self.data))


def bc_cave_of(job):
    """(what the cave step recorded, BC's output) of a seed."""
    import bc_caves
    import ff6snes as S
    mode, seed, flags = job
    capture = {}
    data, _ = bc_run.run(S.rom_bytes(P.VANILLA_ROM), seed, mode, flags, capture=capture, say=lambda line: None,
                         prepare=lambda: bc_caves.prepare(capture))
    return capture, data


def look(job):
    """What became of a cave, as plain data; a process each: BC keeps its state in its modules."""
    import door_check
    capture, data = bc_cave_of(job)
    cave = Cave(job[2], capture, data)
    try:
        out = {"mode": job[0], "places": cave.capture["places"], "problems": cave.cloner.problems, "left": cave.cloner.doors.left,
               "copies": set(cave.cloner.copies), "made": set(cave.cloner.of), "read": cave.read,
               "broken": cave.broken, "whole": cave.whole_routes(), "end": cave.at_the_end(), "apart": []}
        for n, route in enumerate(cave.capture["routes"]):
            for a, b in route["links"] + [(b, a) for a, b in route["links"]] + route["oneways"]:
                if not cave.leads(a, b):
                    out["apart"].append((n, a, b))
        out["wrong"] = door_check.DoorCheck(cave.cloner, cave.tmp.name).wrong
        out["links"] = sum(len(r["links"]) for r in cave.capture["routes"])
        out["people"] = people_of(cave)
        out["story"] = story_of(job[0], job[2], data)
        return out
    finally:
        cave.tmp.cleanup()


def people_of(cave):
    """The people of a cave's rooms: BC's table against the PR's objects and their scripts."""
    import collections
    import json

    import bc_cave_people as CP
    import bc_cave_story as CS
    import prkit.room_walk as W
    import room_doors as D
    import snes_maps as SM
    c, stops = cave.cloner, cave.cloner.stops
    rest = {m for m, p in cave.capture["places"].items() if p["rest"]}
    kinds = {m: collections.Counter(what["kind"] for _, what in who) for m, who in stops.here.items()}
    out = {"rest": {m: (cave.capture["places"][m], dict(kinds.get(m, {}))) for m in rest},
           "elsewhere": {m: dict(k) for m, k in kinds.items() if m not in rest},
           "unread": [(m, n) for m in rest for n in SM.npcs(cave.data, m) if CP.read(cave.data, n) is None],
           "placed": len(c.people.placed), "bc's": sum(len(who) for who in stops.here.values()),
           "espers": collections.Counter(w["esper"] for who in stops.here.values() for _, w in who if w["kind"] == "esper"),
           "friends": collections.Counter(w["slot"] for who in stops.here.values() for _, w in who if w["kind"] == "friend"),
           "cast": CS.cast(cave.data), "start": CS.start(cave.data), "bad": []}
    names = {int(r["id"]): r["script_name"] for r in c.door_rows}
    where = {name: rel for name, rel in ((os.path.basename(f)[:-5], f) for f in cave.files) if name.startswith("sc_")}
    said = {key for key, _ in stops.line.rows()} | set(P.messages("system", "en")) | set(P.messages("story_mes", "en"))
    for p in c.people.placed:
        if not p["script"]:
            continue
        name = names.get(p["script"])
        todo, done = [name], set()
        while todo:
            name = todo.pop()
            if name in done or name not in where:
                if name not in done:
                    out["bad"].append((p["snes"], p["snes_at"], "no script", name))
                continue
            done.add(name)
            with open(os.path.join(cave.tmp.name, *where[name].split("/")), encoding="utf-8") as f:
                ops = json.load(f)["Mnemonics"]
            for o in ops:
                v, s = o["operands"]["iValues"], o["operands"]["sValues"]
                if o["mnemonic"] == "Msg" and s[0] not in said:
                    out["bad"].append((p["snes"], p["snes_at"], "no line", s[0]))
                if any(isinstance(x, str) for x in v) or any(str(x).startswith("@") for x in s):
                    out["bad"].append((p["snes"], p["snes_at"], "label", o["mnemonic"]))
                if o["mnemonic"] in ("Encount", "SetTimer"):
                    todo += [x for x in s if x]
    # the save points BC took away: none of the kind left in those rooms of the game's
    for m in stops.no_saves:
        for r in D.own_rooms(m):
            doc = c.doc(r["pr"], out=cave.tmp.name)
            if any(W.props(o).get("object_type") == 9 for lay in W.object_layers(doc) for o in lay.get("objects") or []):
                out["bad"].append((m, r["pr"], "a save point"))
    return out


class Plugin:
    """What the plugin does at the scripts' calls (BcPlugin/BcCaves.cs, the kit's FieldParty), on the script machine's state."""

    def get(self, call, default=None):
        name, *args = call.split(" ")
        return lambda st: getattr(self, name.split(":")[-1].replace("リーダー", ""), self.other)(st, call, *args)

    def other(self, st, call, *args):
        if call.startswith(("BC:", "KIT:")):
            raise AssertionError(f"{call}: no such call")
        if call.startswith("メンバー離脱："):
            who = {"ティナ": 1, "ビックス": 32, "ウェッジ": 34}[call.split("：")[1]]
            self.gone(st, call, who)
        st.said.append(call)

    @staticmethod
    def leave(st, who):
        st.here.pop(who, None)
        for p in st.parties:
            if who in p:
                p.remove(who)

    def gone(self, st, call, who):
        self.leave(st, int(who))

    def come(self, st, call, who, level):
        who = int(who)
        st.here[who] = int(level)
        if len(st.parties[st.active]) < 4:
            st.parties[st.active].append(who)

    def reserve(self, st, call, who):
        for p in st.parties:
            if int(who) in p:
                p.remove(int(who))

    def guests(self, st, call, *who):
        for w in who:
            self.leave(st, int(w))

    def pilot(self, st, call, who):
        st.parties = [[int(who) if int(who) in st.here else min(st.here)], [], []]
        st.active = 0

    def teams(self, st, call, spec):
        teams = [[tuple(map(int, w.split(":"))) for w in t.split(",") if w] for t in spec.split("|")]
        for w, level in sum(teams, []):
            st.here.setdefault(w, level)
        st.parties = [[w for w, _ in t] for t in teams]
        st.set("MapLocalVariable", 1, st.active + 1)

    def party_menu(self, st, call, spec, absent=""):
        lock = [[int(w) for w in t.split(",") if w] for t in spec.split("|")]
        assert all(w in p for t, p in zip(lock, st.parties) for w in t), f"{call}: they stand elsewhere, {st.parties}"
        st.menus.append((lock, [int(w) for w in absent.split(",") if w]))

    def runs(self, st, call, who):
        self.leave(st, int(who))


def story_of(mode, flags, data):
    """A game of this cave from New Game to its last script, in the script machine, as plain data."""
    import json

    import bc_cave_story as CS
    import bc_events as E
    import bc_live as L
    import pr_script as PS
    import script_machine as M
    with tempfile.TemporaryDirectory() as out:
        master = os.path.join(out, *L.MASTER_PATH.split("/"))
        os.makedirs(master)
        os.makedirs(os.path.join(out, *L.MESSAGE_PATH.split("/")))
        game = P.Table("monster_party")
        with open(os.path.join(master, "monster_party.csv"), "w", encoding="utf-8", newline="") as f:
            f.write(game.to_csv(game.rows.keys()))
        files, events = E.apply(out, "ancientcave " + flags, rom=data, vanilla_rom=P.VANILLA_ROM, mode=mode, log=lambda s: None)
        with open(os.path.join(master, "monster_party.csv"), encoding="utf-8", newline="") as f:
            parties = P.Table("monster_party", f.read()).rows
        with open(os.path.join(master, "character_status.csv"), encoding="utf-8", newline="") as f:
            names = {i: r["mes_id_name"] for i, r in P.Table("character_status", f.read()).rows.items() if i < 15}
        where = {os.path.basename(rel)[:-5]: rel for rel in files}

        def script(name):
            if name not in where:
                return PS.load(name)
            with open(os.path.join(out, "files", *where[name].split("/")), encoding="utf-8") as f:
                return json.load(f)

        state = M.State()
        state.here, state.parties, state.active, state.menus, state.said = {1: 1, 32: 1, 34: 1}, [[1, 32, 34], [], []], 0, [], []
        plugin = Plugin()

        def play(name, stop, answers=()):
            """[(script, its end, the lines said, the parties that fought)] from `name` on, until one that is in `stop`."""
            seen = []
            while name and len(seen) < 12:
                state.party = state.parties[state.active]
                run = M.Run(script(name), state, answers, plugin)
                for t in run.did("ChangePartySlot"):
                    state.active = t[2][0] - 1
                fights = [(state.active + 1, t[2][0], t[3][0]) for t in run.did("EncountBoss")]
                seen.append((name, run.end, [t[3][0] for t in run.did("Msg")], fights))
                name, answers = fights[-1][2] if fights else {"ChangeMap": run.end[-1], "ChangeScript": run.end[-1]}.get(run.end[0]), ()
                if name in stop:
                    break
            return seen, name

        def now():
            return {"here": dict(state.here), "parties": [list(p) for p in state.parties], "active": state.active, "menus": list(state.menus),
                    "flags": {n for n in range(96, 139) if state.get("ScenarioFlag3", n)},
                    "menu": not state.get("ScenarioFlag3", 47),       # the game's main menu opens (SpcialFlagData.CanOpenFieldMenu)
                    "battles": not state.get("ScenarioFlag1", 25)}    # each battle runs its own script (sc_b_0239)

        got = {"events": events, "names": names, "begin": play("sc_e_0001", ()), "deck": now()}
        got["stay"] = play("sc_e_FAoutboard", (), [1])
        got["go"] = play("sc_e_FAoutboard", ("sc_e_0966_4",), [0])
        got["wheel"] = now()
        got["landing"] = play("sc_e_0966_4", ())
        state.here.setdefault(events["cast"]["14"] if "cast" in events else 19, 9)
        got["end"] = play("sc_e_1002_1", ("sc_e_1002_5", "sc_e_1006"))
        got["last"] = now()
        got["lineup"] = play("sc_e_1002_5", ("sc_e_1003", "sc_e_1004"))
        play("sc_reset_rubble_tower", ())
        got["back"] = now()
        got["fought"] = [[parties[str(p)] if str(p) in parties else parties[p]][0] for _, _, _, f in got["end"][0] for _, p, _ in f]
        got["bc"] = {"start": CS.start(data), "leaders": CS.leaders(data) if mode == "racecave" else None,
                     "finale": CS.finale(data) if mode == "racecave" else None}
        return got


def on_each(test):
    """A test of one cave, on every seed's."""
    @functools.wraps(test)
    def run(self):
        for job, cave in self.caves.items():
            with self.subTest(mode=job[0], seed=job[1]):
                test(self, cave)
    return run


@unittest.skipUnless(T.READY, "needs the vanilla ROM, Beyond Chaos's source and the game's extract")
class Rooms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.caves = dict(zip(SEEDS, bc_run.each_alone(look, SEEDS)))

    @on_each
    def test_every_room_of_bcs_is_made(self, cave):
        self.assertEqual((cave["problems"], cave["left"]), ([], []))
        self.assertEqual(cave["made"], cave["copies"])

    @on_each
    def test_every_door_leads_where_bcs_does(self, cave):
        self.assertGreater(cave["links"], 80)
        self.assertEqual((cave["wrong"], cave["broken"], cave["apart"]), ([], [], []))

    @on_each
    def test_each_party_walks_a_whole_route_to_kefka(self, cave):
        """A party for each of BC's three routes: it can walk to every door of the route, rest stops included, and to the
        last room's switches."""
        self.assertEqual(len(set().union(*cave["whole"])), 3, cave["whole"])
        self.assertTrue(all(cave["whole"]), cave["whole"])
        self.assertEqual(cave["end"], [True] * 3)

    @on_each
    def test_bcs_people_wait_in_the_rest_stops(self, cave):
        """Each of BC's records in its rest stops is read, and stands in the PR's room with its scripts."""
        got, mode = cave["people"], cave["mode"]
        self.assertEqual((got["unread"], got["bad"]), ([], []))
        self.assertEqual(got["placed"], got["bc's"])
        self.assertEqual(len(got["rest"]), 12)
        espers = {1: 3, 2: 2, 3: 2, 4: 1}
        for m, (place, kinds) in got["rest"].items():
            always = {"inn": 1, "unequip": 1, "save": 1, "fight": 1, "rename": 1, "esper": espers[place["rest"]]}
            if mode == "racecave":
                always["parties"] = 1
            self.assertEqual({k: kinds.get(k, 0) for k in always}, always, m)
            self.assertEqual(kinds.get("shop", 0) + kinds.get("coliseum", 0), 1, m)
        self.assertEqual(sum(k.get("coliseum", 0) for _, k in got["rest"].values()), 1)
        self.assertEqual(got["elsewhere"], {412: {"save": 1}})

    @on_each
    def test_every_friend_and_each_esper_once_can_be_found(self, cave):
        """Each esper is in one place. A friend may wait in several, all gone when he joins (his story flag); all who don't
        start are in one of them, and nobody else (a starter who runs away is gone for good)."""
        got = cave["people"]
        self.assertEqual(set(got["espers"].values()), {1})
        self.assertEqual(set(got["cast"]), set(range(16)))
        self.assertEqual(set(got["friends"]), set(range(16)) - set(got["start"]["starters"]))


    # --- the story: from New Game to the end, in the script machine
    @on_each
    def test_a_game_starts_as_bcs(self, cave):
        """On the Falcon's deck, with BC's starters at BC's levels, the pilot alone, three espers, and nobody of them waiting
        in a rest stop."""
        s, events = cave["story"], cave["story"]["events"]
        part, bc = events["mode:" + cave["mode"]], s["bc"]["start"]
        cast = {int(n): w for n, w in part["cast"].items()}
        scripts, _ = s["begin"]
        self.assertNotIn("failed", events)
        self.assertEqual([e for _, e, _, _ in scripts], [("ChangeMap", 268, 2, "")])
        self.assertEqual(scripts[0][2], [])
        self.assertEqual(s["deck"]["here"], {cast[n]: bc["levels"][n] for n in bc["starters"]})
        self.assertEqual(s["deck"]["parties"], [[cast[bc["pilot"]]], [], []])
        gone = {96 + n for n in bc["starters"] if n != bc["runaway"]} | {112 + e for e in bc["espers"]}
        self.assertEqual(s["deck"]["flags"], gone)
        self.assertTrue(s["deck"]["menu"] and s["deck"]["battles"])
        self.assertEqual(s["names"], {n: f"MSG_CHAR_NAME_{n:02d}" for n in range(1, 15)})      # nobody is "??????"

    @on_each
    def test_the_wheel_leads_into_the_first_rooms(self, cave):
        """Staying changes nothing; going asks for three parties (racecave: each has its leader, for good), and there's no word
        of the Triad, only of the button that changes the party."""
        s = cave["story"]
        self.assertEqual([e for _, e, _, _ in s["stay"][0]], [("Exit",)])
        self.assertEqual(s["go"][1], "sc_e_0966_4")
        self.assertEqual([said for _, _, said, _ in s["go"][0] + s["landing"][0] if said], [["E0966_01_542_a_03"]])
        if cave["mode"] == "racecave":
            cast = s["events"]["mode:racecave"]["cast"]
            lead = [[cast[str(n)]] for n in s["bc"]["leaders"]]
            self.assertEqual(s["wheel"]["menus"], [(lead, [])])
            self.assertEqual(s["wheel"]["parties"], lead)
        else:
            self.assertEqual(s["wheel"]["menus"], [])

    @on_each
    def test_the_last_room_leads_to_bcs_end(self, cave):
        """Kefka's lineup, nobody said a word before it and nobody comes from Mobliz; racecave: three fights, one a party,
        and the ending."""
        s = cave["story"]
        scripts, then = s["end"]
        self.assertEqual([said for _, _, said, _ in scripts if said], [])
        if cave["mode"] != "racecave":
            self.assertEqual((then, s["lineup"][1]), ("sc_e_1002_5", "sc_e_1004"))
            return
        self.assertEqual(then, "sc_e_1006")
        self.assertEqual([slot for _, _, _, f in scripts for slot, _, _ in f], [1, 2, 3])
        cast, bc = s["events"]["mode:racecave"]["cast"], s["bc"]["finale"]
        teams = [[cast[str(n)] for n in bc["parties"][k]] for k in (1, 2, 3)]
        out = sorted(cast[str(n)] for n in bc["locked"] if not any(n in v for v in bc["parties"].values()))
        self.assertEqual((s["last"]["menus"][-1][0], sorted(s["last"]["menus"][-1][1])), (teams, out))
        self.assertEqual(s["last"]["parties"], teams)
        self.assertEqual(len(s["fought"]), 3)

    @on_each
    def test_reads_only_the_game_files_a_players_generator_has(self, cave):
        import bc_bundle
        rooms = {f for f in cave["read"] if "/res/map/" in f}
        self.assertTrue(rooms)
        self.assertEqual(set(), rooms - {f.lower() for f in bc_bundle.vanilla_files()})

    @on_each
    def test_leaving_the_tower_leaves_the_pilot_on_the_deck(self, cave):
        s = cave["story"]
        self.assertEqual(s["back"]["parties"], [[s["events"]["mode:" + cave["mode"]]["pilot"]], [], []])


@unittest.skipUnless(T.READY, "needs the vanilla ROM")
class Looks(unittest.TestCase):
    def test_people_look_like_the_games(self):
        """The picture of each SNES sprite is one the PR shows where the SNES shows it."""
        import bc_cave_people as CP
        import event_translate
        import snes_events
        game = event_translate.sprite_assets(snes_events.load("us"))
        self.assertEqual({s: a for s, a in CP.LOOKS.items() if game.get(s) and a not in game[s]}, {})


if __name__ == "__main__":
    unittest.main()
