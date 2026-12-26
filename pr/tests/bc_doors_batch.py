"""The game test of Beyond Chaos's shuffled entrances (`strangejourney`): a batch for the kit's runner that takes a sample
of every kind of door the seed has, in each story that sends it elsewhere.

  pr/.venv/Scripts/python tests/bc_doors_batch.py SEED OUT.json [BC_OUTPUT]     (in pr/; about a minute, 15 s with BC's
                                                                                output of an earlier run)

The batch makes the same seed in the game. For a door it sets the story flags the door asks for, starts in its room
(`warp`), puts the party on the cell before the door (`fieldcell`), takes the one step onto it, and must stand where
BC's table says, with the flags BC sets there. The doors, the cells and the answers come from the kit's door_check on
the seed's own files, so make the batch again when the doors change.
"""
import collections
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "tools")]
import kitpath  # noqa: E402,F401
import bc_entrances as B  # noqa: E402
import door_check  # noqa: E402
import moved_doors  # noqa: E402
import room_doors as D  # noqa: E402
from bc_tower_batch import FAIL, STEP, Walk, there  # noqa: E402
from prkit import room_walk as W  # noqa: E402

NAME = "bc-doors"
EACH, STORIES = 2, 3                    # doors of a kind, stories of a door
OPENED = 363, (10, 13)                  # the Fanatics' Tower's hidden door
WORLD_MAP, CAFE, FATHERS_HOUSE = "Map_10010", "Map_20071_4", "Map_20090"
KINDS = [("plain", "one answer"), ("worlds", "the room of the world one is in"), ("versions", "the version of the place one "
         "is in"), ("events", "the event on the door's tile"), ("scene", "a story scene waits where one lands"),
         ("enters", "a flag BC sets as one comes in"), ("into", "a place with several versions"),
         ("passed", "through a room the game hasn't got"),
         ("opened", "the Fanatics' Tower's hidden door")]


class Doors:
    def __init__(self, seed, output=None):
        import ff6snes as S
        import prdata as P
        if output:
            import bc_seed
            with open(output, "rb") as f:
                vanilla, data = S.rom_bytes(P.VANILLA_ROM), f.read()
            self.flags = " ".join(f for f in bc_seed.PRESETS[B.NEW_PLAYER].split() if f != "j") + " " + B.FLAG
        else:
            vanilla, data, self.flags = B.make_seed(seed)
        cloner = B.plan(self.flags, bytearray(data), vanilla, log=lambda m: None)
        self.folder = tempfile.TemporaryDirectory()
        cloner.write(self.folder.name, {})
        self.check, self.cloner = door_check.DoorCheck(cloner, self.folder.name), cloner
        self.bits = set(self.check.moved.bits.values())
        self.scripts = {i: sc["Mnemonics"] for by in cloner.doors.files.values() for i, sc in by.values()}
        self.sources = {(s.map, s.spot): s for s in self.check.moved.sources()}

    def kinds(self, key, cases):
        """What a door shows, from its cases."""
        s = self.sources[key]
        ways = [w for _, stop in cases for w in stop.ways]
        asks = {f[:2] for held, _ in cases for f in held}
        sets = {f[:2] for _, stop in cases for f in stop.flags}
        to = D.leads(s.new) if s.new else (None,)
        out = {"worlds": len({w.world for w in ways}) > 1, "versions": asks & self.bits, "events": asks - self.bits,
               "scene": any(w.scene for w in ways), "enters": sets - self.bits, "into": sets & self.bits,
               "passed": to[0] in self.check.passed, "opened": key == OPENED}
        return {k for k, v in out.items() if v} or {"plain"}

    def stand(self, pr, obj, layer):
        """(PointIn id, x, y, key): where to start in a room and stand (in the game's own cells) to step onto an object,
        or None."""
        room = self.check.world.room(next(i for i, name in self.check.names.items() if name == pr))
        busy = {(n, *c) for n, o, p in room.objects if o is not obj and p.get("object_type") in (W.GOTO_MAP, D.EVENT)
                for c in W.cells(o)}
        for n, o, p in room.of_type(W.POINT_IN):
            cell = (n, *W.cells(o)[0])
            area = Walk.on_foot(room, cell) - busy if n == layer and room.free(*cell) else ()
            spot = Walk.beside(room, area, layer, obj)
            if spot:
                return (p["object_id"], *room.in_game(*spot[:2]), spot[2])
        return None

    def tests(self, key, pr):
        """[(flags to set, start, where it leads: (map, cell), flags after, scene)] of a door: one for each answer."""
        c, s, out = self.check, self.sources[key], {}
        r = next(r for r in c.moved.rooms_with(s) if r["pr"] == pr)
        world = door_check.WORLDS.get(r.get("world")) if c.moved.two(s.map) else None
        for (layer_file, _), door in c.doors_of(s, r):
            there_now = not layer_file or key == OPENED         # of the story's own layers, the seed keeps this one in
            start = self.stand(pr, door[0], door[2]) if door and there_now else None
            if not start or c.scene(r, s, (layer_file, door[0]["id"])):
                continue
            ops = self.scripts.get(door[1].get("script_id"), ()) if door[1].get("object_type") == D.EVENT else ()
            reads, sets = ({(o["operands"]["sValues"][0], o["operands"]["iValues"][0]) for o in ops if o["mnemonic"] in kinds}
                           for kinds in (("Branch",), ("SetFlag", "ResetFlag")))
            reads |= {b for m in c.moved.group.get(s.map, {"maps": ()})["maps"] for b in [c.moved.bits[m]]}
            for story in c.stories([s]):
                if c.version(s.map, story) != s.map or world not in (None, story[door_check.RUIN]):
                    continue
                got = c.goes(door[1], story)
                if got and got[1] and c.names[got[0]] not in door_check.WORLD:
                    held = {f: story[f] for f in reads | sets | {door_check.RUIN} if f in story}
                    out.setdefault((got[0], got[1]), (held, start, got[:2], {f: got[2][f] for f in sorted(sets)}))
        return list(out.values())[:STORIES]

    def made(self):
        """[(room, start, where it leads)] of the doors out of the rooms the seed makes."""
        out = []
        for c in self.cloner.rooms:
            doors = [x for x in self.check.world.room(c.map_id).objects if x[2].get("object_type") in (W.GOTO_MAP, D.EVENT)]
            for e in c.exits.values():
                at = e["tiles"][0][0] + c.entry["dx"], e["tiles"][0][1] + c.entry["dy"]
                layer, o, p = min(doors, key=lambda x: min(D.apart(at, q) for q in W.cells(x[1])))
                start, got = self.stand(c.name, o, layer), self.check.goes(p, self.check.story(0))
                if start and got and got[1]:
                    out.append((c, start, got[:2]))
        return out

    def pick(self):
        """{kind: [(entrance, PR room, tests)]}: doors with the most answers first; a room once where it can be."""
        found, out, seen = collections.defaultdict(list), {}, set()
        for key, rooms in sorted(self.check.moved.done.items()):
            for pr, cases in sorted(rooms.items()):
                for kind in self.kinds(key, cases) if pr in self.cloner.ids else ():
                    found[kind].append((key, pr))
        for kind, _ in KINDS:
            some = out.setdefault(kind, [])
            for key, pr in sorted(found[kind], key=lambda x: x[1] in seen):
                tests = self.tests(key, pr) if len(some) < EACH and pr not in [q for _, q, _ in some] else []
                if kind == "events":            # told apart by the event's own flags, not by the world or the version
                    own = {f for held, *_ in tests for f in held} - {door_check.RUIN} - self.bits
                    tests = tests if len({tuple(held.get(f) for f in sorted(own)) for held, *_ in tests}) > 1 else []
                if len(tests) >= (2 if kind in ("worlds", "versions") else 1):
                    some.append((key, pr, tests))
                    seen.add(pr)
        return out

    def scenes(self, key, pr, held):
        """The scripts that begin where a door leads in a story that has a scene there, or none. The scene itself is a
        part of the door's own script."""
        stop = next(stop for asks, stop in self.check.moved.done[key][pr] if all(held.get(f[:2], 0) == f[2] for f in asks))
        played = {w.scene for w in stop.ways if w.scene and
                  door_check.WORLDS.get(w.world) in (None, held[door_check.RUIN])}
        return {o["operands"]["sValues"][0] for name in played for o in moved_doors.PS.load(name)["Mnemonics"]
                if o["mnemonic"] == "ChangeMap" and o["operands"]["sValues"][0]}


def flags(d, sign="="):
    return " ".join(f"{c}:{i}{sign}{v}" for (c, i), v in sorted(d.items()))


def near(room, m, cell):
    """The cell the party comes to, or one beside it: some arrivals take a step."""
    x, y = room.in_game(*cell[1:])
    return f"map {m} cell (" + "|".join(f"{x + a},{y + b}" for a, b in [(0, 0), *STEP]) + r")\D"


def batch(seed, output=None):
    d, out = Doors(seed, output), []

    def request(rid, about, steps, passes, fail=FAIL):
        out.append({"id": f"{NAME}-{rid}", "from": about, "keep_going": True, "steps": steps, "pass": passes, "fail": fail})
    request("make", "the seed is made and put in, its doors with it",
            ["boot", f"until seed {seed} made in 300 check bcevgen {seed} {d.flags}", "bccheck", "encounters cancel on", "skipmsg on"],
            [f"seed {seed} made in", "cancel True"])
    ids, version = d.cloner.ids, None
    picked = d.pick()
    for kind, about in KINDS:
        for n, (key, pr, tests) in enumerate(picked[kind], 1):
            steps, passes = ["story undo"], []
            for held, (point, x, y, step), (to, cell), after in tests:
                steps += [f"story flags {flags(held)}", f"warp {ids[pr]} {point}", there(ids[pr]), f"fieldcell {x} {y}",
                          f"press {step} 20"]
                scenes = sorted(d.scenes(key, pr, held))
                if scenes:
                    scene = f"script ({'|'.join(scenes)})\\D"
                    steps += [f"until {scene} 30", "wait 60", "endscript"]          # before a fight of the scene's begins
                    passes.append(scene)
                else:
                    steps += [there(to, 60), "bcev"]
                    passes += [f"scene field; map {to};", near(d.check.world.room(to), to, cell)]
                if after and not scenes:
                    steps.append("eventstate " + " ".join(f"{c}:{i}" for c, i in after))
                    passes += [f"{c}:{i} {v}(;|$|\\s)" for (c, i), v in after.items()]
                    version = version or next((f for f, v in after.items() if f in d.bits and v), None) and (kind, n, tests)
            steps += ["sleep 1", f"shot {NAME}-{kind}-{n}.png 960", "story undo"]
            request(f"{kind}-{n}", f"SNES map {key[0]} {key[1]}, {pr}: {about}", steps, passes)
    for n, (c, (point, x, y, step), (to, cell)) in enumerate(d.made(), 1):
        request(f"made-{n}", f"the room the seed makes for SNES map {c.snes} ({c.name}): a door out of it",
                [f"warp {c.map_id} {point}", there(c.map_id), "sleep 1", f"shot {NAME}-made-{n}.png 960", f"fieldcell {x} {y}",
                 f"press {step} 20", there(to, 60), "bcev"], [f"scene field; map {to};", near(d.check.world.room(to), to, cell)])
    if version:
        held, (point, x, y, step), (to, _), after = next(t for t in version[2] if any(f in d.bits and v for f, v in t[3].items()))
        pr = next(p for _, p, ts in picked[version[0]] if ts is version[2])
        c, i = next(f for f, v in after.items() if f in d.bits and v)
        world = ids[WORLD_MAP]
        request("leave", "a Warp out of a version of a place: the world map ends it",
                [f"story flags {flags(held)}", f"warp {ids[pr]} {point}", there(ids[pr]), f"fieldcell {x} {y}", f"press {step} 20",
                 there(to, 60), f"eventstate {c}:{i}", f"warp {world}", there(world, 60), "wait 120",
                 "bcart text sc_map_10010 in_no_version", f"eventstate {c}:{i}", "story undo"],
                [f"{c}:{i} 1(;|$|\\s)", f"{c}:{i} 0(;|$|\\s)"])
    request("cafe", "South Figaro's cafe: the scene of Shadow with whoever is there", [f"warp {ids[CAFE]}", there(ids[CAFE]),
            "script sc_e_0041", "until naming: open, ' 60 check naming", "naming Shadow", "press action", there(ids[CAFE], 90), "bcev"],
            ["script sc_e_0041 started", "naming: entered 'Shadow'"])
    request("shadow", "Shadow at Gau's father's house joins no party of four",
            ["story join 1 2 4 5", "story flags ScenarioFlag1:28=1",              # he has his name, so the scene doesn't ask for it
             f"warp {ids[FATHERS_HOUSE]}", there(ids[FATHERS_HOUSE]), "bcanswer 0",
             "until script sc_e_0097 20 every 2 repeat script sc_e_0097", there("\\d+", 90), "bcselects",
             "eventstate", "story undo"], [r"menus: [^;]*-> 0;", r"party( \d+){4};"], FAIL + r"|party( \d+){5}")
    key, pr, tests = picked["plain"][0]
    _, (point, x, y, step), (to, _), _ = tests[0]
    r = next(r for r in d.check.moved.rooms_with(d.sources[key]) if r["pr"] == pr)
    old = d.check.before(pr, d.check.doors_of(d.sources[key], r)[0][0])[0][0]
    request("undo", "no seed: the first plain door leads where the game's does again",
            ["totitle", "bcapply none", "bccheck", "boot", f"warp {ids[pr]} {point}", there(ids[pr]), f"fieldcell {x} {y}",
             f"press {step} 20", there(old)], [f"scene field; map {old};"])
    return {"name": NAME, "mod": "bc", "about": f"Beyond Chaos strangejourney, seed {seed} ({d.flags}): made by the mod's "
            "pr/tests/bc_doors_batch.py", "runs": [{"name": NAME, "kind": "kit", "game": "ff6", "fresh": True, "graphics": True,
                                                    "minutes": 45, "requests": out}]}


if __name__ == "__main__":
    made = batch(*[sys.argv[1], *sys.argv[3:4]])
    with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as out_file:
        json.dump(made, out_file, indent=1)
        out_file.write("\n")
    print(sys.argv[2], len(made["runs"][0]["requests"]), "requests")
