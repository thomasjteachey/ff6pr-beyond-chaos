"""Beyond Chaos's Kefka's Tower (`d`) and Fanatics' Tower (`morefanatical`) in the Pixel Remaster's rooms
(tools/bc_tower.py on the kit's room_clones): the layout is walked, offline, on the game's own collision.

  pr/.venv/Scripts/python -m unittest tests.test_bc_tower -v      (in pr/; needs the ROM, BC's source and the game's
                                                                  extract; ~1 minute, a child process per seed)

BC's own tables are the oracle: the doors its run joined (recorded as it joined them) and the tables of its output.
"""
import collections
import functools
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
PR = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(PR, "tools"), HERE]
import kitpath  # noqa: E402,F401
import bc_run  # noqa: E402
import prdata as P  # noqa: E402

SEEDS = [("11", "b c d m q t"), ("12", "b c d m q t morefanatical"), ("2026", "d t morefanatical"),
         ("4242424242", "b c d e f g i m n o p q r s t w y z morefanatical")]
BOTH = ("13", "d strangejourney")
STARTS = [(542, 1, 14, 17), (542, 1, 41, 18), (542, 1, 56, 22)]     # where the airship sets the three parties down
SWITCHES = {(109, 40), (103, 43), (115, 42)}                       # the last room's three, on PR map 570
LAST_ROOM, FIRST_ROOM = 570, 542
NPCS, NARSHE = 0x41A10, 20        # the SNES table of people; the map
HIDDEN_SONG = 21              # BC's song for its hidden treasure room
READY = os.path.exists(P.VANILLA_ROM) and os.path.isfile(os.path.join(bc_run.SRC, "randomizer.py")) and \
    os.path.isdir(os.path.join(P.VANILLA, "map_30871"))


def bc_tower_of(seed):
    """(what the tower step recorded, BC's output) of a seed; BC keeps its tower between runs, so a process each."""
    import ff6snes as S
    import bc_tower
    capture = {}
    data, _ = bc_run.run(S.rom_bytes(P.VANILLA_ROM), seed[0], "normal", seed[1], capture=capture, say=lambda line: None,
                         prepare=lambda: bc_tower.prepare(capture))
    return capture, data


def on_each(test):
    """A test of one seed's tower, on every seed's."""
    @functools.wraps(test)
    def run(self):
        for name, tower in self.towers.items():
            with self.subTest(name):
                test(self, tower)
    return run


def is_tower(name):
    return name.startswith(("Map_30870", "Map_30871"))


class Tower:
    """One seed's tower: BC's recording, its rooms made in a folder, the world to walk. A cave (test_bc_caves) is one too."""

    RECORDED, PLANNER = "tower", "bc_tower"          # what bc_run's capture calls it, the tool that plans its rooms

    def __init__(self, flags, capture, data):
        import importlib

        import ff6snes as S
        import room_clones as RC
        self.flags, self.capture, self.data = set(flags.split()), capture[self.RECORDED], data
        self.tmp, self.read = tempfile.TemporaryDirectory(), set()
        vanilla, base = S.rom_bytes(P.VANILLA_ROM), os.path.normcase(os.path.abspath(P.VANILLA)) + os.sep

        def opened(path, *a, _open=open, **kw):
            name = os.path.normcase(os.path.abspath(path)) if isinstance(path, str) else ""
            if name.startswith(base):
                self.read.add(name[len(base):].replace(os.sep, "/"))
            return _open(path, *a, **kw)
        # the porter's match of the two games' chests: every seed's, from tables of its own in the player's bundle
        import types
        import port_chests as C
        C.match_flags(C.snes_chests(types.SimpleNamespace(data=vanilla)))
        with mock.patch("builtins.open", opened):
            self.cloner = importlib.import_module(self.PLANNER).plan(capture, data, vanilla, log=lambda m: None)
            self.planned()
            self.files = self.cloner.write(self.tmp.name, {})
        self.world = RC.world(self.tmp.name, self.cloner.report()["rooms"], within=is_tower)
        self.reached, self.broken = [], []
        for start in STARTS:
            reached, broken = self.world.explore([start])
            self.reached.append(reached)
            self.broken += broken

    def planned(self):
        """What else the rooms need before they are written."""

    def places(self, at):
        """[(PR map id, the cells one stands on to be at it, its door objects)] of BC's entrance `at` (map, x, y)."""
        import room_doors as D
        from prkit import room_walk as W
        c, (m, x, y) = self.cloner, at
        if m in c.copies:
            rooms = [(r.map_id, r.entry) for r in c.of[m]]
        else:
            rooms = [(c.ids[r["pr"]], r) for r in D.index()[m] if r["agree"] or r in D.own_rooms(m)]
        source, out = c.copies.get(m, m), []
        for map_id, entry in rooms:
            room = self.world.room(map_id)
            cell = (x + entry["dx"], y + entry["dy"])
            # the door the index has for it (the PR moved a few further than NEAR), else one that was added at the spot
            its = {o for i, d in entry["doors"].items() if c._at(source, int(i)) == (x, y) for o in d.get("at", ())}
            near = [(n, o) for n, o, p in room.of_type(W.GOTO_MAP)
                    if o["id"] in its or not its and min(D._far(cell, k) for k in W.cells(o)) <= D.NEAR]
            if near:
                out.append((map_id, near))
        return out

    def leads(self, a, b):
        """Whether BC's entrance `a` leads to where `b` is: one of its PR doors, to an arrival from which one walks to
        one of b's."""
        from prkit import room_walk as W
        there = collections.defaultdict(list)
        for map_id, doors in self.places(b):
            there[map_id] += doors
        for map_id, doors in self.places(a):
            for _, o in doors:
                p = W.props(o)
                at = self.world.point(p["map_id"], p["point_id"])
                area = at and p["map_id"] in there and self.world.room(p["map_id"]).reach([at])
                if area and any(W.touches(area, n, door) for n, door in there[p["map_id"]]):
                    return True
        return False

    def whole_routes(self):
        """For each of BC's routes, the parties that reach every door it joins."""
        from prkit import room_walk as W
        out = []
        for route in self.capture["routes"]:
            doors = {d for pair in route["links"] + route["oneways"] for d in pair}
            out.append({k for k, reached in enumerate(self.reached)
                        if all(any(W.touches(reached.get(m, ()), n, o) for m, objs in self.places(d) for n, o in objs)
                               for d in doors)})
        return out

    def at_the_end(self):
        """For each party, whether it reaches the last room's switches."""
        return [SWITCHES <= {c[1:] for c in reached.get(LAST_ROOM, ())} for reached in self.reached]


@unittest.skipUnless(READY, "needs the vanilla ROM, Beyond Chaos's source and the game's extract")
class TowerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runs = bc_run.each_alone(bc_tower_of, SEEDS + [BOTH])
        cls.both = runs.pop()
        cls.towers = {f"seed {s} ({f})": Tower(f, *r) for (s, f), r in zip(SEEDS, runs)}

    @classmethod
    def tearDownClass(cls):
        for t in cls.towers.values():
            t.tmp.cleanup()

    @on_each
    def test_every_room_and_door_of_bcs_is_made(self, t):
        self.assertEqual(t.cloner.problems, [])
        self.assertEqual(set(t.cloner.of), {m for m in t.cloner.copies})
        self.assertGreaterEqual(len(t.capture["copies"]), 20)

    @on_each
    def test_the_joined_doors_are_bcs(self, t):
        """Every pair of doors BC joined leads each way; its one-way ones lead the one way."""
        for n, route in enumerate(t.capture["routes"]):
            for a, b in route["links"]:
                self.assertTrue(t.leads(a, b), f"route {n}: {a} -> {b}")
                self.assertTrue(t.leads(b, a), f"route {n}: {b} -> {a}")
            for a, b in route["oneways"]:
                self.assertTrue(t.leads(a, b), f"route {n}: {a} -> {b} (one way)")

    @on_each
    def test_no_door_leads_nowhere(self, t):
        self.assertEqual(t.broken, [])

    @on_each
    def test_each_party_walks_a_whole_route_to_kefka(self, t):
        """A party for each of BC's routes: it reaches every door the route joins (so every checkpoint of BC's), and
        all three reach the last room's switches."""
        whole = t.whole_routes()
        self.assertEqual(len(set().union(*whole)), 3, whole)
        self.assertTrue(all(whole), whole)
        self.assertEqual(t.at_the_end(), [True] * 3)

    def test_everything_that_happens_in_the_tower_still_can(self):
        """The switches, bosses and scenes a party can walk to in the game's own tower, some party still can."""
        import room_clones as RC
        import room_doors as D
        from prkit import room_walk as W
        ids = {r["map_name"]: int(r["id"]) for r in P.Table("map")}
        # a door with a scene of where it leads to: the scene goes to the doors that lead there now
        doors = {(ids[r["pr"]], x[1]) for rs in D.index().values() for r in rs for d in r["doors"].values()
                 if d.get("scene") == "arrival" for x in d["script"]}

        def scripts(world, walks):
            return {(m, o["id"]) for reached in walks for m, area in reached.items() if FIRST_ROOM <= m < 572
                    for n, o, p in world.room(m).objects if p.get("script_id") and W.touches(area, n, o)} - doors
        game = RC.world(within=is_tower)
        before = scripts(game, [game.explore([s])[0] for s in STARTS])
        self.assertGreater(len(before), 40)
        for name, t in self.towers.items():
            with self.subTest(name):
                self.assertEqual(before - scripts(t.world, t.reached), set())

    @on_each
    def test_the_secret_treasure(self, t):
        """The hidden room's one chest holds what BC put in it (with m, t and q the secret item, item 0), and a party
        can walk to it."""
        import idmap as M
        import room_clones as RC
        import snes_maps as SM
        from prkit import room_walk as W
        c, = [c for c in t.cloner.rooms if RC.map_props(t.data, c.snes)[RC.SONG] == HIDDEN_SONG]
        chest, = SM.chests(t.data, c.snes)
        if {"m", "t", "q"} <= t.flags:
            self.assertEqual(chest["contents"], 0)
        (n, o, p), = t.world.room(c.map_id).of_type(RC.CHEST)
        self.assertEqual((p["content_id"], p["content_num"]), (M.item_content(chest["contents"]), 1))
        self.assertTrue(any(W.touches(r.get(c.map_id, ()), n, o) for r in t.reached))

    @on_each
    def test_reads_only_the_game_files_a_players_generator_has(self, tower):
        import bc_bundle
        rooms = {f for f in tower.read if "/res/map/" in f}
        self.assertTrue(rooms)
        self.assertEqual(set(), rooms - {f.lower() for f in bc_bundle.vanilla_files()})

    def test_narshes_people_stand_where_bc_put_them(self):
        """BC's output: the school's guard has the airship healer's event, the treasure house's man took the place of
        the elder's, he took another's. The PR's: the healer's script and picture, the same places."""
        import bc_events as B
        import ff6snes as S
        import seed_live as L
        flag, data = SEEDS[0][1], next(iter(self.towers.values())).data
        start = NPCS + int.from_bytes(data[NPCS + 2 * NARSHE:][:2], "little")
        end = NPCS + int.from_bytes(data[NPCS + 2 * NARSHE + 2:][:2], "little")
        event = {(data[o + 4] & 0x7F, data[o + 5] & 0x3F): int.from_bytes(data[o:o + 3], "little") & 0x3FFFF
                 for o in range(start, end, 9)}
        self.assertEqual([event.get(at) for at in ((33, 56), (37, 37), (42, 25), (46, 36))], [0x12240, 0x2D223, 0x2D1FB, None])
        with tempfile.TemporaryDirectory() as out:
            log = []
            words = os.path.join(out, *L.MESSAGE_PATH.split("/"), "system_en.txt")
            os.makedirs(os.path.dirname(words))
            open(words, "w").close()
            files, done = B.apply(out, flag, rom=data, vanilla_rom=S.rom_bytes(P.VANILLA_ROM), capture={}, log=log.append)
            self.assertTrue(done.get("d"), log)

            def read(rel):
                with open(os.path.join(out, "files", *rel.split("/")), encoding="utf-8") as f:
                    return json.load(f)
            people = {(int(o["x"]) // 16, int(o["y"]) // 16 - 1): p for _, o, p in B._objects(read(B.NARSHE_PEOPLE))}
            self.assertEqual([people.get(at, {}).get("message_key") for at in ((37, 37), (42, 25), (46, 36))],
                             ["N004_C00_003_04_01", "N004_C00_003_02_01", None])
            guard = [p for _, _, p in B._objects(read(B.NARSHE_GUARD)) if p.get("object_type") == 6]
            self.assertEqual([p["asset_id"] for p in guard], [216])
            script = read(B.script_rel(B.SCHOOL_GUARD))
            self.assertIn("RecoveryHP", {m["mnemonic"] for m in script["Mnemonics"]})
            self.assertEqual(script["Name"], "sc_e_0019")

    def test_the_door_shuffle_undoes_the_tower_as_bcs_does(self):
        """With strangejourney BC reads the game's own doors again: its copied rooms have none, and none is made."""
        import ff6snes as S
        import bc_tower
        capture, data = self.both
        self.assertGreaterEqual(len(capture["tower"]["copies"]), 20)
        self.assertIsNone(bc_tower.plan(capture, data, S.rom_bytes(P.VANILLA_ROM), log=lambda m: None))


class GameTestSteps(unittest.TestCase):
    """tests/bc_tower_batch.py's cells, on a small made-up room: needs no game files."""

    def test_a_door_is_stepped_on_from_its_arrival_point_in_the_games_own_cells(self):
        import bc_tower_batch as T
        from prkit import room_walk as W

        def thing(i, kind, x, y, w=1, h=1, **p):
            return {"id": i, "x": 16 * x, "y": 16 * (y + h), "width": 16 * w, "height": 16 * h, "gid": 1,
                    "properties": [{"name": k, "value": v} for k, v in dict(p, object_type=kind).items()]}
        rows = [[1, 1, 1, 1, 1, 1], [1, 1, 0, 0, 0, 1], [1, 1, 1, 0, 0, 1], [1, 1, 1, 1, 1, 1]]
        ground = {"type": "tilelayer", "name": "GroundCollision", "width": 6, "height": 4, "data": sum(rows, [])}
        objects = [thing(1, W.GOTO_MAP, 2, 2, map_id=9, point_id=1), thing(2, W.POINT_IN, 3, 2, object_id=1),
                   thing(3, W.MAP_RANGE, 2, 1, 3, 2)]
        room = W.Room({"layers": [ground]}, {"layers": [{"type": "objectgroup", "name": "GroundObject", "objects": objects}]})
        walk = T.Walk.__new__(T.Walk)
        walk.world = mock.Mock(room=lambda m: room)
        (steps, _, _), = walk.ways(1, (1, 3, 2)).values()
        self.assertEqual([(1, 1, "left")], steps)       # not from (2,1) above it; (3,2) is (1,1) in the part shown


if __name__ == "__main__":
    unittest.main()
