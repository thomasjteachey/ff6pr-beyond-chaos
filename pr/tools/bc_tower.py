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
import json
import os
import shutil
import tempfile

import ff6snes as S
import prdata as P

TOWER_JSON = "bc_tower.json"
TOWER_ROOM = "Map_30871_1"        # a room of Kefka's Tower: its place names on the menu, its step counts
OF_THE_DUNGEON = ("map_title", "area_id", "required_steps_min", "required_steps_max", "encount_effect_id")
FANATICS_SONG = 77                # the Fanatics' Tower's copies have its song, and are of its own rooms
FANATICS_MAPS = range(359, 371)   # its floors and rooms, SNES maps
_CAPTURE = {}


def prepare(capture):
    """Before BC runs (bc_run.run's prepare): record what its tower step does, its draws unchanged."""
    import locationrandomizer as LR
    import randomizer
    import towerrandomizer as TR
    global _CAPTURE
    _CAPTURE = capture
    if getattr(randomizer.randomize_tower, "_bc_tower", False):
        return                     # wrapped by an earlier run in this process: they write to _CAPTURE
    copy, build = LR.Location.copy, TR.randomize_tower

    def doors():
        return {loc.locid: {(e.x, e.y): (e.dest & 0x1FF, e.destx, e.desty) for e in reversed(loc.entrances)}
                for loc in LR.get_locations()}

    def randomize_tower(*args, **kw):
        if args or kw.get("ancient"):          # an ancient cave's own dungeon: not this flag
            return build(*args, **kw)
        copies, before = [], doors()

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
        # BC's own table of the joined doors, by route (what tests/test_bc_tower.py walks): both ways, and one way
        joined = [{"links": [(at[id(a)], at[id(b)]) for s in route.segments for a, b in s.consolidated_links],
                   "oneways": [(at[id(a)], at[id(b)]) for s in route.segments for a, b in s.oneway_entrances]}
                  for route in routes]
        _CAPTURE["tower"] = {
            "copies": {a.locid: b for a, b in copies if a.locid != b}, "groups": dict(groups),
            "doors": {m: {xy for xy in set(before.get(m, {})) | set(now) if before.get(m, {}).get(xy) != now.get(xy)}
                      for m, now in after.items()}, "routes": joined}
        return routes
    randomize_tower._bc_tower = True
    randomizer.randomize_tower = randomize_tower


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
                       map_row=row, log=log)
    S.extend(data, own_rooms=cloner.own_rooms())
    return cloner


def _set_rows(out, table, rows):
    """Rows into the seed's full table: a new id whole, one it has only where the row differs from the game's (the
    port's own changes to it stay)."""
    import bc_live as L
    path = os.path.join(out, *L.MASTER_PATH.split("/"), table + ".csv")
    game = P.Table(table)
    with open(path, encoding="utf-8", newline="") as f:
        t = P.Table(table, f.read())
    for r in rows:
        i = int(r["id"])
        old = game.rows.get(i)
        t.rows[i] = dict(r) if old is None else dict(t.rows[i], **{k: v for k, v in r.items() if v != old[k]})
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(t.to_csv(t.rows.keys()))


def _packages(cloner, files):
    """The rooms' folders whose package.json the baseline has with scripts of the mod's own in it: that copy, for the
    cloner to add its rooms to."""
    import bc_live as L
    folders = {c.name.rsplit("_", 1)[0] for c in cloner.rooms}
    with tempfile.TemporaryDirectory() as tmp:
        for rel in L.write_packages(tmp):
            dest = os.path.join(files, *rel.split("/"))
            if rel.split("/")[-2] in folders and not os.path.exists(dest):
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copyfile(os.path.join(tmp, *rel.split("/")), dest)


def apply(cloner, out, rom, log=print):
    """The rooms into the seed folder. -> (its files, what bc_seed.json says: {"rooms": {map id: {treasure flag: the
    party its monster box fights}}, "rows": {table: rows set}, "problems": [...]}). rom: BC's output, a path."""
    if cloner is None:
        return [], {}
    import port_encounters as E
    import seed_info
    files = os.path.join(out, "files")
    _packages(cloner, files)
    written = cloner.write(files, E.ROOM_SETS)
    _set_rows(out, "map", cloner.map_rows)
    _set_rows(out, "map_script", cloner.script_rows)
    packs = {f"{m}:{flag}": pack for m, boxes in cloner.boxes.items() for flag, pack in boxes.items()}
    looks = {f"{c.map_id}:{flag}": c.pr for c in cloner.rooms for flag in cloner.boxes.get(c.map_id, {})}
    parties = seed_info.box_parties(S.Rom(P.VANILLA_ROM), S.Rom(rom), packs, looks, out, log, make_missing=True)
    rooms = {str(c.map_id): {} for c in cloner.rooms}
    for key, party in parties.items():
        m, flag = key.split(":")
        rooms[m][flag] = int(party)
    report = dict(cloner.report(), battles={str(k): v for k, v in E.ROOM_SETS.items()}, parties=rooms)
    with open(os.path.join(out, TOWER_JSON), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    for p in cloner.problems:
        log(f"tower: {p}")
    log(f"tower: {len(cloner.rooms)} rooms made, doors changed in {len(cloner.changes)} of the game's")
    return sorted(written), {"rooms": rooms, "rows": {"map": len(cloner.map_rows), "map_script": len(cloner.script_rows)},
                             "problems": list(cloner.problems)}
