"""Beyond Chaos's entrance shuffle (`strangejourney`: tools/bc_entrances.py on the kit's moved doors), offline.

  pr/.venv/Scripts/python -m unittest tests.test_bc_entrances -v      (in pr/; needs the ROM, BC's source and the game's
                                                                      extract; ~2 minutes, two seeds at a time)

For several of BC's own seeds, from the files a seed gets: every door leads where BC's table says, in both worlds, every
version of a room and every outcome of an event on the door's tile (the kit's door_check); no door leads nowhere; and one
gets to the same places as in BC, from the same towns. Which doors one can walk between comes from BC's own table
(tables/reachability.txt). BC doesn't check that a shuffled seed can be won; the port gives the same world, not a better
one.
"""
import collections
import functools
import json
import os
import sys
import tempfile
import unittest
from concurrent import futures
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
PR = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PR, "tools"))
import kitpath  # noqa: E402,F401
import bc_entrances as B  # noqa: E402
import bc_run  # noqa: E402
import prdata as P  # noqa: E402

SEEDS = ["1234567890", "12", "51", "77001"]
HAVE_ROM = bool(P.VANILLA_ROM) and os.path.exists(P.VANILLA_ROM)
READY = HAVE_ROM and os.path.isfile(os.path.join(bc_run.SRC, "randomizer.py")) and \
    os.path.isdir(os.path.join(P.VANILLA, "map_20010"))
ENTRANCES, POOL = 1123, 1015             # short entrances BC reads, and those it may move

# the moved entrances that have no door of their own, and why
NO_DOOR = {
    "the PR has no such room": {(2, (167, 18)), (314, (73, 59)), (316, (73, 59))},       # a way into 314 or 316 goes on
    "a wall on the SNES": {(38, (49, 21)), (50, (49, 21)), (207, (76, 50))},             # through their one door
    "no such place in the PR's rooms": {(315, (13, 6)), (315, (47, 8)), (329, (112, 6))},     # unreachable on the SNES too
}
PASSED = {314, 315, 316}                 # 315: at the two doors above
# doors BC's table joins to the spot one lands on that one doesn't get to from there, in either game
NOT_FROM_THERE = {
    143: "the ghost train's platforms: gaps between the cars on the SNES too, the table counts the way through the train",
    209: "the World of Balance has a wall there (event tiles open it in the World of Ruin)",
    207: "a passage inside the room BC left alone, which the PR has as a scene",
    299: "a scene takes the party on where one lands",
    338: "a scene takes the party on where one lands",
    351: "(5, 39) is the second half of a wide door", 377: "(5, 18) too", 385: "(1, 1) too",
    410: "two halls of Kefka's Tower, joined through its other rooms",
}


def groups():
    """{(SNES map, entrance): the entrances one can walk to from it} as BC has it."""
    out = {}
    with open(os.path.join(bc_run.SRC, "tables", "reachability.txt"), encoding="utf-8") as f:
        for line in f:
            m, es = line.strip().split(":")
            es = {int(e) for e in es.split(",")}
            out.update({(int(m), e): es for e in es})
    return out


def bc_walk(check, seed_rom, landings, story):
    """BC's world from some landings: {(map, spot, in ruin): the doors that led to where it is, None: a start}. Between
    doors by BC's table; through rows and columns of tiles, and where its table has nothing, as the PR's rooms are."""
    import room_doors as D
    together, areas, found, out = groups(), {}, {}, collections.defaultdict(set)
    bits = check.moved.bits
    todo = [(at, tuple(sorted(story.items())), None) for at in landings]
    while todo:
        at, now, by = todo.pop()
        if (at, now) not in found:
            (m, *spot), there = at, dict(now)
            place = check.land(at, there)
            if place and place not in areas:
                areas[place] = check.world.room(place[0]).reach([place[1]])
            here = check.at(place[0], areas[place], there | {b: int(k == m) for k, b in bits.items()}) if place else []
            near = [e for e in D.shorts(seed_rom, m) if D.apart(e["tiles"][0], spot) <= D.LANDING]
            spot = min(near, key=lambda e: D.apart(e["tiles"][0], spot))["tiles"][0] if near else None
            table = together.get((m, next((s.index for s in check.moved._by_map()[m] if s.spot == spot), None)))
            found[at, now] = doors = {}
            for s in [s for s in here if s.map == m] + list(check.moved._by_map()[m]):
                long = s.old and s.old["kind"] == "long"
                if (s.index in table if table and not long else s in here):
                    doors[m, s.spot, there[RUIN]] = to = check.sent(s, there)
                    if to and 2 < to[0] < D.MAPS:
                        todo.append((to, tuple(sorted(check.after(m, (), to, there).items())), (m, s.spot, there[RUIN])))
        for key in found[at, now]:
            out[key].add(by)
    return out


RUIN = ("ScenarioFlag2", 41)


def look(seed):
    """What became of a seed's doors, as plain data; a process each: BC keeps its state in its modules."""
    import door_check
    import ff6snes as S
    import room_doors as D
    import snes_maps as SM
    vanilla, data, flags = B.make_seed(seed)
    read, base = set(), os.path.normcase(os.path.abspath(P.VANILLA)) + os.sep

    def opened(path, *a, _open=open, **kw):
        name = os.path.normcase(os.path.abspath(path)) if isinstance(path, str) else ""
        if name.startswith(base):
            read.add(name[len(base):].replace(os.sep, "/"))
        return _open(path, *a, **kw)
    out = {"flags": flags}
    with tempfile.TemporaryDirectory() as folder:
        data = bytearray(data)
        with mock.patch("builtins.open", opened):
            cloner = B.plan(flags, data, vanilla, log=lambda m: None)
            cloner.write(folder, {})
        check = door_check.DoorCheck(cloner, folder)
        moved = {(e["map"], (e["x"], e["y"])) for e, _, kind in B.changes(vanilla, data) if kind == "dest"}
        out |= {"read": read, "summary": B.count(cloner), "problems": cloner.problems, "wrong": check.wrong, "moved": moved,
                "checked": check.checked, "halves": check.halves, "passed": check.passed,
                "scenes": {k[:2] for k in check.scenes},
                "left": {why: {(m, xy) for m, xy, w in cloner.doors.left if w == why} for _, _, why in cloner.doors.left},
                "scripts": [r["script_name"] for r in cloner.door_rows], "enters": len(cloner.doors.rules.enters), "walks": []}
        for ruin in (0, 1):
            story = check.story(ruin, later=bool(ruin))
            towns = sorted({D.leads(e) for e in SM.exits(vanilla, ruin) if 2 < e["dest"] < D.MAPS and D.index().get(e["dest"])
                            and check.version(e["dest"], story) == e["dest"]})
            here, broken = check.walk(towns, story)
            bcs = bc_walk(check, data, towns, story)
            out["walks"].append({"towns": len(towns), "here": here, "broken": broken, "bc": dict(bcs)})
    return out


def on_each(test):
    """A test of one seed, on every seed."""
    @functools.wraps(test)
    def run(self):
        for seed, got in self.seeds.items():
            with self.subTest(seed=seed):
                test(self, got)
    return run


@unittest.skipUnless(READY, "needs the vanilla ROM, Beyond Chaos's source and the game's extract")
class Seeds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with futures.ProcessPoolExecutor(2, max_tasks_per_child=1) as pool:           # two at a time: BC takes ~400 MB
            cls.seeds = dict(zip(SEEDS, pool.map(look, SEEDS)))

    @on_each
    def test_every_moved_entrance_has_its_door_or_a_known_reason(self, got):
        self.assertEqual([], got["problems"])
        self.assertGreater(len(got["moved"]), 900)
        without = set().union(*got["left"].values())
        self.assertEqual(set(), got["moved"] - got["checked"] - got["halves"] - without)
        for why, found in got["left"].items():
            self.assertEqual(set(), found - NO_DOOR[why], why)
        self.assertEqual(len(got["moved"]) - len(without & got["moved"]), got["summary"]["placed"])

    @on_each
    def test_every_door_leads_where_bc_sends_it(self, got):
        self.assertEqual([], got["wrong"])
        self.assertEqual(set(), got["passed"] - PASSED)
        self.assertEqual(45, got["enters"])

    @on_each
    def test_no_door_leads_nowhere(self, got):
        for walk in got["walks"]:
            self.assertGreater(walk["towns"], 20)
            self.assertEqual([], [b for b in walk["broken"] if b[0] not in SCENE_ROOMS])

    @on_each
    def test_one_gets_to_the_same_places_as_in_bc(self, got):
        for ruin, walk in enumerate(got["walks"]):
            here, bcs = walk["here"], walk["bc"]
            self.assertGreater(len(here & set(bcs)), 900)
            open_ = {by for by in here if by[:2] not in got["scenes"]} | {None}       # a story scene plays there first
            missing = {k for k in set(bcs) - here if bcs[k] & open_}                  # and not for want of a way in
            left = {(m, xy) for spots in NO_DOOR.values() for m, xy in spots}
            self.assertEqual(set(), {k for k in missing if k[:2] not in left and k[0] not in NOT_FROM_THERE}, ruin)

    @on_each
    def test_reads_only_the_game_files_a_players_generator_has(self, got):
        import bc_bundle
        rooms = {f for f in got["read"] if "/res/map/" in f}
        self.assertTrue(rooms)
        self.assertEqual(set(), rooms - {f.lower() for f in bc_bundle.vanilla_files()})

    @on_each
    def test_the_scripts_are_the_seeds_own(self, got):
        import bc_rooms
        have = set(P.Table("script").rows)
        self.assertEqual(len(set(got["scripts"])), len(got["scripts"]))
        self.assertFalse(have & set(range(bc_rooms.SCRIPT_IDS, bc_rooms.SCRIPT_IDS + len(got["scripts"]))))


SCENE_ROOMS = {212}          # Mobliz: the game's own scene there ends beside its arrival point


@unittest.skipUnless(HAVE_ROM, "needs the vanilla ROM")
class Tables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import ff6snes as S
        cls.rom = S.rom_bytes(P.VANILLA_ROM)

    def test_the_entrances_bc_reads_and_moves(self):
        found = B.short_entrances(self.rom)
        self.assertEqual(B.LOCATIONS, len(found))
        real = [e for es in found.values() for e in es if not e.get("dup")]
        self.assertEqual(ENTRANCES, len(real))
        self.assertEqual(POOL, sum(1 for e in real if not B.bc_kept(e)))
        for m, es in found.items():                           # BC's uniqify leaves no two entrances on one tile
            spots = [(e["x"], e["y"]) for e in es if not e.get("dup")]
            self.assertEqual(len(spots), len(set(spots)), m)
        self.assertFalse({0, 1} & set(B.pool(self.rom)))      # the world maps' entrances stay
        self.assertEqual([], B.changes(self.rom, self.rom))

    def test_no_shuffle_without_the_flag_or_in_a_cave_mode(self):
        self.assertIsNone(B.plan("b c d", bytearray(self.rom), self.rom))
        self.assertIsNone(B.plan("strangejourney", bytearray(self.rom), self.rom, mode="ancientcave"))
        self.assertEqual(([], {}, {}), B.apply(None, "", ""))

    @unittest.skipUnless(READY, "needs Beyond Chaos's source")
    def test_a_player_without_a_rom_gets_the_same_doors(self):
        """BC on the generator's data/bc_base.bin deals the same entrances and entry events as on the ROM."""
        import bc_basedata
        if not os.path.exists(bc_basedata.PATH):
            self.skipTest("no data/bc_base.bin")
        with futures.ProcessPoolExecutor(2, max_tasks_per_child=1) as pool:
            a, b = pool.map(tables, (False, True))
        self.assertEqual(a["short"], b["short"])
        self.assertEqual(a["enters"], b["enters"])
        self.assertEqual(a["revealed"], b["revealed"])


def tables(romfree):
    vanilla, data, _ = B.make_seed(SEEDS[0], romfree=romfree)
    at, patch, _ = B.REVEALED
    return {"short": json.dumps(B.short_entrances(data)), "enters": B.enters(data), "revealed": data[at:at + len(patch)] == patch}


if __name__ == "__main__":
    unittest.main()
