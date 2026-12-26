"""The game test of Beyond Chaos's tower: a batch for the kit's runner that walks one seed's shuffled Kefka's Tower.

  pr/.venv/Scripts/python tests/bc_tower_batch.py SEED_DIR OUT.json      SEED_DIR: a seed tools/bc_seed.py made with d

The batch makes the same seed in the game, starts inside the tower (`warp`), and goes door by door along the shortest
way of each party that has one: the party is put on the cell before a door (`fieldcell`), takes the one step onto it,
and must stand in the room that BC's layout says. The next door starts with a `warp` to the same entrance, so a door
that fails doesn't take the ones after it along. Then the Fanatics' Tower from its first floor to the top, a treasure
room of a floor BC adds, a battle in a copied room, the hidden room's chest, a monster box, Narshe's guard, and the
game's own tower back without a seed. The cells come from the seed's files, so make the
batch again when a layout changes.
"""
import collections
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import kitpath  # noqa: E402,F401
import room_clones as RC  # noqa: E402
from prkit import room_walk as W  # noqa: E402

MASTER = "master/Assets/GameAssets/Serial/Data/Master"
TOWER = ("Map_30870", "Map_30871")
FANATICS = ("Map_3072", "Map_3073", "Map_3074")     # the Fanatics' Tower's floors and their treasure rooms
FLOOR, TOP = 480, 486                               # its first floor and the room on top
STARTS = [(542, 1, 14, 17), (542, 1, 41, 18), (542, 1, 56, 22)]     # where the airship sets the three parties down
LAST_ROOM, FIRST_ROOM = 570, 542
PUZZLES = {549: "ScenarioFlag2:227=1"}      # a room of the game's whose door opens when its own puzzle is solved: solved
STEP = {(0, 1): "up", (0, -1): "down", (1, 0): "left", (-1, 0): "right"}   # from a cell beside: the key towards it
FAIL = "Exception|\\[Error|error:"
HURT, WELL = "HP (\\d+)/(?!\\1 )", "fixture: party (?!.*HP (\\d+)/(?!\\1 ))"      # `fixture`: someone short of full HP, nobody


class Walk:
    def __init__(self, seed_dir, report="bc_tower.json"):
        with open(os.path.join(seed_dir, report), encoding="utf-8") as f:
            self.report = json.load(f)
        self.world = RC.world(os.path.join(seed_dir, "files"), self.report["rooms"], within=lambda n: n.startswith(TOWER + FANATICS))
        self.made = {r["map_id"]: r for r in self.report["rooms"]}
        self.seed_dir = seed_dir

    def rows(self, table):
        with open(os.path.join(self.seed_dir, *MASTER.split("/"), table + ".csv"), encoding="utf-8", newline="") as f:
            return {int(r["id"]): r for r in csv.DictReader(f)}

    @staticmethod
    def on_foot(room, cell):
        """The cells one walks to from `cell` without a change of layer (`fieldcell` keeps the party's layer)."""
        steps, room.steps = room.steps, collections.defaultdict(set)
        try:
            return room.reach([cell]) | {cell}
        finally:
            room.steps = steps

    @staticmethod
    def beside(room, area, layer, obj):
        """(x, y, key): where to stand, and the key that steps onto an object. The best cell is the one a party arrives
        on, since a door may take a step from one side only; then one with the object beyond it, then one with no wall in it.
        Nobody stands on a cell that is half wall, the edge of slanted stairs: a step towards it goes along the stairs,
        a cell across and a cell up or down."""
        arrivals = {(n, *W.cells(o)[0]) for n, o, _ in room.of_type(W.POINT_IN)}

        def slanted(x, y):
            return 0 < len(room.free(layer, x, y)) < 4

        spots = [((layer, x + a, y + b) not in arrivals, slanted(x + a, y + b), (layer, x, y) in area,
                  -len(room.free(layer, x + a, y + b)), (x + a, y + b, key))
                 for x, y in W.cells(obj) for (a, b), key in STEP.items() if (layer, x + a, y + b) in area]
        spots += [((layer, x + a, y + b) not in arrivals, False, True, 0, (x + a, y + b, STEP[a, 0]))
                  for x, y in W.cells(obj) for a in (1, -1) for b in (1, -1)
                  if (layer, x + a, y + b) in area and not slanted(x + a, y + b) and slanted(x, y + b)]
        return min(spots, key=lambda s: s[:4])[4] if spots else None

    def ways(self, m, cell):
        """{object id: ([(x, y, key), ...], object, properties)}: how to touch each door and chest of a room, in the
        game's own cells (Room.in_game)."""
        room, out, seen, todo = self.world.room(m), {}, set(), [(cell, [])]
        while todo:
            at, path = todo.pop(0)
            if at in seen:
                continue
            area = self.on_foot(room, at)
            seen |= area
            for n, o, p in room.objects:
                kind = p.get("object_type")
                spot = self.beside(room, area, n, o) if kind in (W.GOTO_MAP, RC.CHEST, W.TO_LAYER) else None
                if not spot:
                    continue
                step = (*room.in_game(*spot[:2]), spot[2])
                if kind != W.TO_LAYER:
                    out.setdefault(o["id"], (path + [step], o, p))
                elif p.get("layer") not in (None, n):
                    a, b = next(d for d, key in STEP.items() if key == spot[2])
                    todo.append(((p["layer"], spot[0] - a, spot[1] - b), path + [step]))
        return out

    def route(self, start, goal):
        """The shortest way through doors: [(room, steps, next room, its PointIn)] or None."""
        todo, seen = collections.deque([(start[0], start[1:], [])]), set()
        while todo:
            m, cell, path = todo.popleft()
            if m == goal:
                return path
            if (m, cell) in seen or self.world.room(m) is None:
                continue
            seen.add((m, cell))
            for steps, _, p in self.ways(m, cell).values():
                at = self.world.point(p.get("map_id"), p.get("point_id")) if p["object_type"] == W.GOTO_MAP else None
                if at:
                    todo.append((p["map_id"], at, path + [(m, steps, p["map_id"], p["point_id"])]))
        return None

    def entry(self, m, layer=None):
        """(PointIn id, its cell) of a room, on a layer."""
        return next((p["object_id"], (n,) + W.cells(o)[0]) for n, o, p in self.world.room(m).of_type(W.POINT_IN)
                    if layer in (None, n) and self.world.room(m).free(n, *W.cells(o)[0]))

    def stroll(self, m, length=5):
        """(PointIn id, x, y, the two keys): where to start and stand for a walk back and forth that touches no door."""
        room = self.world.room(m)
        busy = {(n, *c) for n, o, p in room.objects if p.get("object_type") in (W.GOTO_MAP, W.TO_LAYER) for c in W.cells(o)}
        for n, o, p in room.of_type(W.POINT_IN):
            cell = (n, *W.cells(o)[0])
            area = self.on_foot(room, cell) - busy if room.free(*cell) else ()
            for a, b, keys in ((1, 0, "left right"), (0, 1, "up down")):
                for _, x, y in sorted(area):
                    if all((n, x + a * i, y + b * i) in area for i in range(length)):
                        return p["object_id"], *room.in_game(x + a * (length // 2), y + b * (length // 2)), keys
        raise SystemExit(f"map {m}: no {length} free cells in a row")

    def monsters(self, parties):
        rows = self.rows("monster_party")
        return sorted({int(v) for p in parties for k, v in rows[p].items()
                       if k.startswith("monster") and k[7:].isdigit() and int(v)})


def there(m, seconds=15):
    """The party stands in a room and the player has it: a room is there (FieldReady) before it takes a key."""
    return f"until scene field; map {m};(?!.*; script ).*field state Player {seconds}"


def onto(steps, last=None):
    out = []
    for i, (x, y, key) in enumerate(steps):
        out += [f"fieldcell {x} {y}", last[0].format(key) if last and i == len(steps) - 1 else f"press {key} 20"]
        out += last[1:] if last and i == len(steps) - 1 else ["wait 25"]
    return out


def batch(seed_dir):
    w = Walk(seed_dir)
    with open(os.path.join(seed_dir, "bc_seed.json"), encoding="utf-8") as f:
        seed = json.load(f)
    make = f"until seed {seed['seed']} made in 300 check bcevgen {seed['seed']} {seed['flags']}"
    out = []

    def request(rid, about, steps, passes):
        out.append({"id": f"bc-tower-{rid}", "from": about, "keep_going": True, "steps": steps, "pass": passes, "fail": FAIL})
    request("make", "the seed is made and put in, its rooms with it", ["boot", make, "bccheck", "encounters cancel on"],
            [f"seed {seed['seed']} made in", "cancel True"])
    clones, seen = set(), None
    for i, start in enumerate(STARTS, 1):
        route = w.route(start, LAST_ROOM)
        if not route:
            continue
        point, _ = w.entry(FIRST_ROOM, start[1])
        seen = seen or [f"warp {FIRST_ROOM} {point}", there(FIRST_ROOM), f"fieldcell {route[0][1][-1][0]} {route[0][1][-1][1]}", "sleep 1"]
        steps = seen + [f"shot bc-tower-{FIRST_ROOM}.png 960"] if not clones else []
        steps += [f"warp {FIRST_ROOM} {point}", there(FIRST_ROOM), "fieldcell {} {}".format(*w.world.room(FIRST_ROOM).in_game(*start[2:]))]
        for i_door, (room, hops, to, at) in enumerate(route):
            steps += [f"story flags {PUZZLES[room]}"] if room in PUZZLES else []
            if i_door:
                steps += [f"warp {route[i_door - 1][2]} {route[i_door - 1][3]}", there(route[i_door - 1][2])]
            steps += onto(hops) + [there(to), "bcev"]
            if to in w.made and to not in clones:
                clones.add(to)
                steps += ["sleep 1", f"shot bc-tower-{to}.png 960"]
        steps += ["story undo"] if any(room in PUZZLES for room, *_ in route) else []
        request(f"route-{i}", f"party {i}'s way through {len(route)} doors to the last room, copied rooms on it",
                steps, [f"scene field; map {to};" for _, _, to, _ in route])
    added = [m for m in w.made if w.made[m]["name"].startswith(FANATICS)]
    if added:
        climb = w.route((FLOOR, *w.world.point(FLOOR, 1)), TOP)
        steps = [f"warp {FLOOR} 1", there(FLOOR)]
        for i_door, (_, hops, to, at) in enumerate(climb):
            steps += onto(hops) + [there(to), "bcev"] + ([f"shot bc-tower-{to}.png 960"] if to in added else [])
            steps += [f"warp {to} {at}", there(to)] if i_door < len(climb) - 1 else []
        request("fanatics", f"the Fanatics' Tower: {len(climb)} stairs from the first floor to the top, floors BC adds on the way",
                steps, [f"scene field; map {to};" for _, _, to, _ in climb])
        # a floor BC adds -> its treasure room, the chest there, and out by the door (BC lets it lead to another floor)
        floor, hops, room, at = next((m, hops, p["map_id"], p["point_id"]) for m, _, _, _ in climb if m in added
                                     for hops, _, p in w.ways(m, w.world.point(m, 1)).values() if p.get("map_id") in added
                                     and p["map_id"] not in [c[0] for c in climb])
        inside = w.ways(room, w.world.point(room, at)).values()
        chest, prize = next((hops, p) for hops, _, p in inside if p["object_type"] == RC.CHEST)
        out_by, away = next((hops, p["map_id"]) for hops, _, p in inside if p["object_type"] == W.GOTO_MAP)
        item = f"item:{prize['content_id']}"
        request("fanatics-room", f"a treasure room on a floor BC adds: its chest, and its door to map {away}",
                [f"warp {floor} 1", there(floor)] + onto(hops) + [there(room), f"eventstate {item}"] +
                onto(chest, ["press {} 4", "press action", "sleep 2", "press action"]) +
                [there(room), "sleep 1", f"eventstate {item}", f"shot bc-tower-{room}.png 960"] + onto(out_by) + [there(away), "bcev"],
                [f"{item}\\D+[1-9]", f"scene field; map {away};"])
    party = {int(m): {int(f): p for f, p in b.items()} for m, b in w.report["parties"].items() if b}
    rows = w.rows("map")
    m = next(iter(sorted(clones)))
    sets = w.rows("monster_set")[int(rows[m]["monster_set_id"])]
    foes = "|".join(map(str, w.monsters([int(v) for k, v in sets.items() if k[-1].isdigit() and k != "id" and int(v)])))
    point, x, y, keys = w.stroll(m)
    request("battle", f"a random battle in copied room {m}: BC's formations for it",
            [f"warp {m} {point}", there(m), f"fieldcell {x} {y}", "encounters cancel off next on", f"pace {keys} 24 30",
             "until scene battle 40", "until enemies \\[monster 60", "until battle phase Play 60", "endfight", there(m, 90) + " every 0.8 repeat press action", "encounters cancel on next off"],
            [f"enemies \\[monster ({foes}) "])
    hidden = next(i for i in w.made if rows[i]["bgm_id"] == "43")
    for rid, about, room, flag in [("secret", "the hidden room's chest: the secret item", hidden, None)] + \
            [("box", "a monster box in a copied room: BC's formation", r, min(b)) for r, b in list(party.items())[:1]]:
        for point, o, _ in ((p["object_id"], o, n) for n, o, p in w.world.room(room).of_type(W.POINT_IN)):
            cell = w.world.point(room, point)
            found = [(s, p) for s, _, p in w.ways(room, cell).values()
                     if p["object_type"] == RC.CHEST and flag in (None, p["flag_id"])]
            if found:
                break
        steps, p = found[0]
        to = [f"warp {room} {point}", there(room)]
        if flag is None:
            item = f"item:{p['content_id']}"
            request(rid, about, to + [f"eventstate {item}"] + onto(steps, ["press {} 4", "press action", "sleep 2", "press action"]) +
                    [there(room), "sleep 1", f"eventstate {item}", f"shot bc-tower-{room}-chest.png 960"], [f"{item}\\D+[1-9]"])
        else:
            foes = "|".join(map(str, w.monsters([party[room][flag]])))
            request(rid, about, to + onto(steps, ["press {} 4", "press action"]) +
                    ["until scene battle 40 repeat press action", "until enemies \\[monster 60", "until battle phase Play 60", "endfight", there(room, 90) + " every 0.8 repeat press action"],
                    [f"enemies \\[monster ({foes}) "])
    # he asks first (0: yes); a few levels leave the party's HP short of its new maximum
    request("narshe", "the school's guard is the healer: the party gets its HP back",
            ["warp 3", there(3), "until busy False 60 check bcev", "fixture level party 30", f"until {HURT} 5 check fixture",
             "bcanswer 0", "script sc_e_0019", there(3, 60), "bcselects", f"until {WELL} 5 check fixture"],
            ["script sc_e_0019 started", "menus: [^;]+; left 0", WELL])
    request("undo", "no seed: the copied rooms go, the tower is the game's again",
            ["totitle", "bcapply none", "bccheck", "boot", *seen, f"shot bc-tower-{FIRST_ROOM}-undone.png 960", "bccheck"], ["scene field; map 542;"])
    name = "bc-tower"
    return {"name": name, "mod": "bc", "about": f"Beyond Chaos d and morefanatical, seed {seed['seed']} ({seed['flags']}): "
            "made by the mod's pr/tests/bc_tower_batch.py", "runs": [{"name": name, "kind": "kit", "game": "ff6", "fresh": True,
                                                                        "graphics": True, "minutes": 40, "requests": out}]}


if __name__ == "__main__":
    with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
        json.dump(batch(sys.argv[1]), f, indent=1)
        f.write("\n")
