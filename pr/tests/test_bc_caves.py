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
            arena={name: PS.load(name) for name in CP.ARENA_AFTER}, change_parties=bc_caves.change_parties)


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
