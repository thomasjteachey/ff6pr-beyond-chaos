"""Beyond Chaos's `d` (random_final_dungeon) and `morefanatical` in the Pixel Remaster: Kefka's Tower and the
Fanatics' Tower rebuilt from other rooms, as BC builds them.

BC (towerrandomizer.randomize_tower) copies up to 23 of the game's rooms onto map numbers the game doesn't use, joins
them and the tower's own rooms into three routes by moving their doors, and adds a hidden treasure room (the dirk's:
with m, t and q, item 0 is a secret item and its chest is the one place that has it). `morefanatical` does the same to
the Fanatics' Tower's floors. BC's choices are taken from its own run (prepare) and its output's tables; the rooms are
the kit's (room_clones.Cloner), copied from the player's game onto new map ids of the seed's own.

  prepare(capture)      before BC runs: records which map is a copy of which, and which doors the tower step moved
  plan(capture, ...)    before the port: the PR rooms the seed needs; the porter gives them BC's battles
  apply(plan, out, ...) after the other steps: the rooms' files and map rows, their monster boxes, the NPCs BC moves
"""
import collections
import os

import ff6snes as S
import prdata as P

TOWER_ROOM = "Map_30871_1"        # a room of Kefka's Tower: its place names on the menu, its step counts
OF_THE_DUNGEON = ("map_title", "area_id", "required_steps_min", "required_steps_max", "encount_effect_id")
FANATICS_SONG = 77                # the Fanatics' Tower's copies have its song, and are of its own rooms
FANATICS_MAPS = range(359, 371)   # its floors and rooms, SNES maps
_CAPTURE = {}


def prepare(capture):
    """Before BC runs (bc_run.run's prepare): record what its tower step does, its draws unchanged."""
    import randomizer
    import towerrandomizer as TR
    global _CAPTURE
    _CAPTURE = capture
    if getattr(randomizer.randomize_tower, "_bc_tower", False):
        return                     # wrapped by an earlier run in this process: they write to _CAPTURE
    randomize_tower = recorded(TR.randomize_tower, lambda: _CAPTURE, "tower",
                               lambda args, kw: not (args or kw.get("ancient")))      # a cave's: bc_caves
    randomize_tower._bc_tower = True
    randomizer.randomize_tower = randomize_tower


def recorded(build, capture, key, when=lambda args, kw: True):
    """BC's dungeon builder (towerrandomizer.randomize_tower), putting what it did into capture()[key] for the calls `when`
    is true of: {"copies": {map number: the map it is a copy of}, "own": the maps that are remade under their own number,
    "groups": {map: the doors one can walk between}, "doors": {map: the doors that lead elsewhere now}, "routes"}."""
    import locationrandomizer as LR
    import towerrandomizer as TR

    def doors():
        return {loc.locid: {(e.x, e.y): (e.dest & 0x1FF, e.destx, e.desty) for e in reversed(loc.entrances)}
                for loc in LR.get_locations()}

    def randomize_tower(*args, **kw):
        if not when(args, kw):
            return build(*args, **kw)
        copy, copies, before = LR.Location.copy, [], doors()

        def copied(self, other):
            copies.append((self, other.locid))
            return copy(self, other)
        LR.Location.copy = copied
        try:
            routes = build(*args, **kw)
        finally:
            LR.Location.copy = copy
        after, groups, at = doors(), collections.defaultdict(list), {}
        for route in routes:
            for segment in route.segments:
                for cluster in segment.consolidated_clusters:
                    of = collections.defaultdict(list)
                    for e in cluster.entrances:
                        at[id(e)] = (TR.locexchange.get((cluster.locid, cluster.clusterid), e.location.locid), e.x, e.y)
                        of[e.location.locid].append((e.x, e.y))
                    for m, spots in of.items():
                        groups[m].append(spots)
        # BC's own table of the joined doors, by route (what the tests walk): both ways, and one way
        joined = [{"links": [(at[id(a)], at[id(b)]) for s in route.segments for a, b in s.consolidated_links],
                   "oneways": [(at[id(a)], at[id(b)]) for s in route.segments for a, b in s.oneway_entrances]}
                  for route in routes]
        # one of the tower's own rooms is copied too, but BC keeps the room itself and gives it the copy's doors
        there = {loc.locid: loc for loc in LR.get_locations()}
        capture()[key] = {
            "copies": {a.locid: b for a, b in copies if a.locid != b},
            "own": sorted(a.locid for a, b in copies if a.locid == b and there.get(a.locid) is a), "groups": dict(groups),
            "doors": {m: {xy for xy in set(before.get(m, {})) | set(now) if before.get(m, {}).get(xy) != now.get(xy)}
                      for m, now in after.items()}, "routes": joined}
        return routes
    return randomize_tower


def game_files():
    """The game's files a tower may read (bc_bundle: the player's generator takes them from the player's game): any
    room of the game may be copied, and the two towers' own get other doors."""
    import bc_run
    import room_clones as RC
    with open(os.path.join(bc_run.SRC, "tables", "finaldungeonmaps.txt"), encoding="utf-8") as f:
        towers = {int(line, 16) for line in f if line.strip()}
    return RC.game_files(rewired=towers | set(FANATICS_MAPS))


def plan(capture, data, vanilla, log=print):
    """The seed's rooms (room_clones.Cloner), handed to the porter with the image it ports (ff6snes.extend), or None
    without `d`. data: BC's output."""
    tower = capture.get("tower")
    if not tower:
        return None
    import bc_rooms
    import room_clones as RC
    # strangejourney's door shuffle starts again from the game's own doors: copies BC leaves without any are no rooms
    copies = {m: source for m, source in tower["copies"].items() if RC.shorts(data, m)}
    if len(copies) < len(tower["copies"]):
        log(f"tower: {len(tower['copies']) - len(copies)} of BC's {len(tower['copies'])} copied rooms have no doors in "
            "its output (strangejourney shuffles the game's own doors): not made")
    if not copies:
        return None
    chain = dict(tower["copies"])
    rewired = {m: spots for m, spots in tower["doors"].items() if spots and m not in chain}
    kefka = next(r for r in P.Table("map") if r["map_name"] == TOWER_ROOM)

    def row(c):
        out = dict(RC.settings(vanilla, data, c.snes), sleeping_availability="0", save_availability="0")
        if RC.map_props(data, c.snes)[RC.SONG] != FANATICS_SONG:
            out.update({k: kefka[k] for k in OF_THE_DUNGEON})
        return out
    cloner = RC.Cloner(vanilla, data, {m: RC.root(chain, m) for m in copies}, rewired=rewired, groups=tower["groups"],
                       map_row=row, rules=bc_rooms.rules(), log=log)
    S.extend(data, own_rooms=cloner.own_rooms())
    return cloner


def apply(cloner, out, rom, log=print):
    """The rooms into the seed folder (bc_rooms.apply), after the other steps. -> (its files, what bc_seed.json says)."""
    if cloner is None:
        return [], {}
    import bc_rooms
    written, rooms, rows = bc_rooms.apply(cloner, out, rom, "bc_tower", log)
    log(f"tower: {len(cloner.rooms)} rooms made, doors changed in {len(cloner.changes)} of the game's")
    return written, {"rooms": rooms, "rows": rows, "problems": list(cloner.problems)}
