"""Beyond Chaos's Kefka's Tower (`d`) and Fanatics' Tower (`morefanatical`) in the Pixel Remaster's rooms
(tools/bc_tower.py on the kit's room_clones): the layout is walked, offline, on the game's own collision.

  pr/.venv/Scripts/python -m unittest tests.test_bc_tower -v      (in pr/; needs the ROM, BC's source and the game's
                                                                  extract; ~1 minute, a child process per seed)

BC's own tables are the oracle: the doors its run joined (recorded as it joined them) and the tables of its output.
"""
import collections
import functools
import os
import sys
import tempfile
import unittest
from concurrent import futures

HERE = os.path.dirname(os.path.abspath(__file__))
PR = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PR, "tools"))
import kitpath  # noqa: E402,F401
import bc_run  # noqa: E402
import prdata as P  # noqa: E402

SEEDS = [("11", "b c d m q t"), ("12", "b c d m q t morefanatical"), ("2026", "d t morefanatical"),
         ("4242424242", "b c d e f g i m n o p q r s t w y z morefanatical")]
BOTH = ("13", "d strangejourney")
STARTS = [(542, 1, 14, 17), (542, 1, 41, 18), (542, 1, 56, 22)]     # where the airship sets the three parties down
SWITCHES = {(109, 40), (103, 43), (115, 42)}                       # the last room's three, on PR map 570
LAST_ROOM, FIRST_ROOM = 570, 542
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
    """One seed's tower: BC's recording, its rooms made in a folder, the world to walk."""

    def __init__(self, flags, capture, data):
        import ff6snes as S
        import bc_tower
        import room_clones as RC
        self.flags, self.capture, self.data = set(flags.split()), capture["tower"], data
        self.cloner = bc_tower.plan(capture, data, S.rom_bytes(P.VANILLA_ROM), log=lambda m: None)
        self.tmp = tempfile.TemporaryDirectory()
        self.files = self.cloner.write(self.tmp.name, {})
        self.world = RC.world(self.tmp.name, self.cloner.report()["rooms"], within=is_tower)
        self.reached, self.broken = [], []
        for start in STARTS:
            reached, broken = self.world.explore([start])
            self.reached.append(reached)
            self.broken += broken

    def places(self, at):
        """[(PR map id, the cells one stands on to be at it, its door objects)] of BC's entrance `at` (map, x, y)."""
        import room_doors as D
        from prkit import room_walk as W
        c, (m, x, y) = self.cloner, at
        if m in c.copies:
            rooms = [(r.map_id, r.entry) for r in c.of[m]]
        else:
            rooms = [(c.ids[r["pr"]], r) for r in D.index()[m] if r["agree"] or r in D.own_rooms(m)]
        out = []
        for map_id, entry in rooms:
            room = self.world.room(map_id)
            cell = (x + entry["dx"], y + entry["dy"])
            near = [(n, o) for n, o, p in room.of_type(W.GOTO_MAP)
                    if min(D._far(cell, k) for k in W.cells(o)) <= D.NEAR]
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


@unittest.skipUnless(READY, "needs the vanilla ROM, Beyond Chaos's source and the game's extract")
class TowerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with futures.ProcessPoolExecutor(2, max_tasks_per_child=1) as pool:     # two at a time: BC takes ~400 MB
            runs = list(pool.map(bc_tower_of, SEEDS + [BOTH]))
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
        from prkit import room_walk as W
        whole = []
        for route in t.capture["routes"]:
            doors = {d for pair in route["links"] + route["oneways"] for d in pair}
            whole.append({k for k, reached in enumerate(t.reached)
                          if all(any(W.touches(reached.get(m, ()), n, o) for m, objs in t.places(d) for n, o in objs)
                                 for d in doors)})
        self.assertEqual(len(set().union(*whole)), 3, whole)
        self.assertTrue(all(whole), whole)
        for reached in t.reached:
            cells = {c[1:] for c in reached.get(LAST_ROOM, ())}
            self.assertLessEqual(SWITCHES, cells)

    def test_everything_that_happens_in_the_tower_still_can(self):
        """The switches, bosses and scenes a party can walk to in the game's own tower, some party still can."""
        import room_clones as RC
        from prkit import room_walk as W

        def scripts(world, walks):
            return {(m, o["id"]) for reached in walks for m, area in reached.items() if FIRST_ROOM <= m < 572
                    for n, o, p in world.room(m).objects if p.get("script_id") and W.touches(area, n, o)}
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

    def test_the_door_shuffle_undoes_the_tower_as_bcs_does(self):
        """With strangejourney BC reads the game's own doors again: its copied rooms have none, and none is made."""
        import ff6snes as S
        import bc_tower
        capture, data = self.both
        self.assertGreaterEqual(len(capture["tower"]["copies"]), 20)
        self.assertIsNone(bc_tower.plan(capture, data, S.rom_bytes(P.VANILLA_ROM), log=lambda m: None))


if __name__ == "__main__":
    unittest.main()
