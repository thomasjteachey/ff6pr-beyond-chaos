"""Beyond Chaos's `strangejourney` (the entrance shuffle) on the Pixel Remaster.

  python tools/bc_entrances.py show [--seed 1234567890] [--flags "..."] [--romfree]
                                          (a seed through BC: what its doors become, and the ones left out)
  python tools/bc_entrances.py tables OUT.json [--romfree]   (BC's short entrances and changes, as JSON)

BC (randomizer.create_dimensional_vortex) reads every map's short entrances (6 bytes at DF/BB00 + the
map's 2-byte offset: x, y, dest word (map in bits 0-8, flags above), dest x, dest y; maps 0-414, as
its locationrandomizer.EntranceSet), drops duplicates (Location.uniqify_entrances), leaves a fixed list
vanilla (`bc_kept`: the world maps both ways, the Esper world, the collapsing house, the opening's
mines...), permutes (dest, dest x, dest y) between the rest (a destination is dealt only when its map
has an entrance within 3 tiles of the landing spot, never back into the door's own map), keeps twin
doors (adjacent, same destination) together, and clears the dest word's flag bits off the world maps.
Long entrances (7-byte rows/columns at ED/F480) are untouched. It starts from the game's own tables, so the
rooms `d` makes and joins are undone (bc_tower.plan).

It also gives 45 maps an entry event that sets or clears the World of Ruin's flag, or another one, so that a door
into the other world's town leaves the game in that world (tables/skipevents.txt, "Strange"); `enters` reads those
from BC's output. The other scenes it changes for a party that comes too early or too late are bc_events'.

What a PR door does then is the kit's work (room_clones.Cloner, moved_doors.py): plan() gives it BC's tables and
flags before the port, apply() writes the doors after every other step that changes map files. Nothing here runs in
the game: a door that needs more than one arrival point (both worlds' version of a house, Narshe before and after the
world's ruin, an event on the door's tile) is an event object with a script of the seed's own.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import kitpath  # noqa: E402,F401
import prdata as P  # noqa: E402

SHORT = 0x1FBB00          # DF/BB00: 2-byte offsets per map from the table's own start, 6-byte records
LOCATIONS = 415           # BC's locations (0-414): offsets 0-415
PARENT = 0x1FF            # dest map 0x1FF: back to the parent (world) map where the party entered
WORLD_MAPS = (0, 1)       # BC keeps the world maps' entrances (and every entrance into them) vanilla
ENTRY, EVENTS = 0x11FA00, 0x0A0000     # the maps' entry events: 3 bytes each, an offset from the event code
ADDED = range(0xC00B6, 0xC0400)        # where BC puts the entry events it adds
PATCHED = {240: 0xC72C6, 272: 0xC801F}           # and the two of the game's it changes: Vector after the factory, the
                                                 # factory's dock (whether the mine cart was ridden)

SEED = "1234567890"
NEW_PLAYER = "New Player"
FLAG = "strangejourney"
CAVE_MODES = ("ancientcave", "speedcave", "racecave")   # strangejourney is prohibited there (no vortex)
DOORS = "bc_doors"                 # the report in the seed folder

VERSIONS = ("ScenarioFlag4", 64)   # the party's version of a place that is one room here (Narshe): free in the game and
                                   # in this mod (bc_events uses 0-31)
REVEALED = (0xC5173, bytes((0x45, 0x45)), (363, (10, 13)))   # BC's patch of the Fanatics' Tower's door, and the door


# --- SNES side ------------------------------------------------------------------------------------
def short_entrances(rom, maps=LOCATIONS):
    """Every map's short entrances as BC reads them (EntranceSet.read_data): {map: [entrance]} with
    the raw table index (BC's entid), x, y, the dest word, its map (bits 0-8), flags (word >> 9), dest
    x and y. A duplicate (same spot and destination as an earlier one: Location.uniqify_entrances) is
    marked `dup` (BC drops it from its output)."""
    ptr = [rom[SHORT + 2 * i] | rom[SHORT + 2 * i + 1] << 8 for i in range(maps + 1)]
    out = {}
    for m in range(maps):
        a, b = ptr[m], ptr[m + 1]
        ents, seen = [], set()
        for i, o in enumerate(range(a, b - 5, 6)):
            r = rom[SHORT + o:SHORT + o + 6]
            word = r[2] | r[3] << 8
            e = {"map": m, "index": i, "x": r[0], "y": r[1], "dest_word": word, "dest": word & PARENT,
                 "flags": word >> 9, "dest_x": r[4], "dest_y": r[5]}
            key = (e["x"], e["y"], e["dest"], e["dest_x"], e["dest_y"])
            if key in seen:
                e["dup"] = True
            seen.add(key)
            ents.append(e)
        out[m] = ents
    return out


def bc_kept(e):
    """Whether BC's create_dimensional_vortex leaves the entrance vanilla (its should_be_vanilla)."""
    loc, i, dest = e["map"], e["index"], e["dest"]
    return bool(
        (loc == 0x1E and i == 1)                       # leave Arvis's house
        or (loc == 0x14 and i in (10, 14))             # Arvis's house / the mines from Narshe
        or (loc == 0x32 and i == 3)                    # back out of the mines
        or loc == 0x2A                                 # the room with Terrato (Vicks and Wedge)
        or 0xD7 < loc < 0xDC                           # the Esper world
        or loc == 0x137 or dest == 0x137               # the collapsing house
        or (loc == 0x180 and i == 0)                   # the Sealed Gate cave's out-of-bounds entrance
        or (loc == 0x3B and dest == 0x3A) or (loc == 0x19A and dest == 0x19A)   # Figaro's throne room
        or loc in WORLD_MAPS or dest in WORLD_MAPS)    # the world maps (towns) both ways


def dest_key(m, x, y):
    return f"{m}:{x}:{y}"


# --- a seed -------------------------------------------------------------------------------------------
def changes(vanilla, seed_rom):
    """The short entrances BC's output moved: [(vanilla entrance, seed entrance or None, kind)], kind
    "dest" (a new map/x/y), "flags" (only the dest word's flag bits), "removed" (not in the output),
    "added" (only in the output). Entrances are keyed by (map, x, y): BC keeps each map's order but
    drops duplicates."""
    v, s = short_entrances(vanilla), short_entrances(seed_rom)
    out = []
    for m in range(LOCATIONS):
        sv = {(e["x"], e["y"]): e for e in v[m] if not e.get("dup")}
        ss = {(e["x"], e["y"]): e for e in s[m]}
        for xy, e in sv.items():
            f = ss.get(xy)
            if f is None:
                out.append((e, None, "removed"))
            elif (f["dest"], f["dest_x"], f["dest_y"]) != (e["dest"], e["dest_x"], e["dest_y"]):
                out.append((e, f, "dest"))
            elif f["dest_word"] != e["dest_word"]:
                out.append((e, f, "flags"))
        for xy, f in ss.items():
            if xy not in sv:
                out.append((None, f, "added"))
    return out


def pool(vanilla):
    """The SNES maps with an entrance BC may send elsewhere."""
    return sorted(m for m, es in short_entrances(vanilla).items() if any(not e.get("dup") and not bc_kept(e) for e in es))


def enters(seed_rom):
    """{SNES map: ((category, index, value), ...)}: the flags BC's entry events set first. An event bit is D0-DD bit:
    even sets, odd clears, two opcodes for each 256 bits."""
    import room_doors
    flags, out = room_doors.story_rules()[1], {}
    for m in range(LOCATIONS):
        at = PATCHED.get(m) or EVENTS + int.from_bytes(seed_rom[ENTRY + 3 * m:ENTRY + 3 * m + 3], "little")
        sets = []
        while (at in ADDED or m in PATCHED) and 0xD0 <= seed_rom[at] <= 0xDD:
            sets.append((*flags[(seed_rom[at] - 0xD0 >> 1) << 8 | seed_rom[at + 1]], int(not seed_rom[at] & 1)))
            at += 2
        if sets:
            out[m] = tuple(sets)
    return out


# --- the seed's doors ---------------------------------------------------------------------------------
def plan(flags, data, vanilla, mode="normal", log=print):
    """The seed's doors and the rooms they need (room_clones.Cloner), or None when the seed has no vortex: before the
    port, which gives a room its battles (ff6snes.extend). data: BC's output; vanilla: the image BC had."""
    if FLAG not in flags.split() or mode in CAVE_MODES:
        return None
    import ff6snes as S
    import bc_rooms
    import room_clones as RC
    at, patch, door = REVEALED
    rules = bc_rooms.rules(enters=enters(data), versions=VERSIONS, opened=[door] if data[at:at + len(patch)] == patch else [])
    cloner = RC.Cloner(vanilla, data, {}, rewired={m: None for m in pool(vanilla)}, rules=rules, log=log,
                       map_row=lambda c: RC.settings(vanilla, data, c.snes))
    S.extend(data, own_rooms=cloner.own_rooms())
    return cloner


def game_files(vanilla):
    """The game's files a shuffle may read (bc_bundle: the player's generator takes them from the player's game)."""
    import room_clones as RC
    return RC.game_files(rewired=set(pool(vanilla)))


def apply(cloner, out, rom, log=print):
    """The doors into the seed folder (bc_rooms.apply), after the other steps. -> (its files, the rooms made and their
    monster boxes, what bc_seed.json says)."""
    if cloner is None:
        return [], {}, {}
    import bc_rooms
    written, rooms, rows = bc_rooms.apply(cloner, out, rom, DOORS, log)
    summary = count(cloner)
    log(f"strangejourney: {summary['placed']} of {summary['moved']} moved entrances have their door "
        f"({summary['scripts']} scripts, {len(cloner.rooms)} rooms made); left: {summary['left']}")
    return written, rooms, dict(summary, rows=rows, problems=list(cloner.problems))


def count(cloner):
    """What became of the entrances BC moved: {"moved", "placed", "left": {reason: [[map, x, y], ...]}, "scripts"}. The
    second half of a wide door counts as placed: the door beside it is changed for both."""
    moved = {(e["map"], (e["x"], e["y"])) for e, _, kind in changes(cloner.vanilla, cloner.mod) if kind == "dest"}
    left = {}
    for m, xy, why in cloner.doors.left:
        if (m, xy) in moved:
            left.setdefault(why, []).append([m, *xy])
    return {"moved": len(moved), "placed": len(moved) - sum(map(len, left.values())), "left": left,
            "scripts": len(cloner.doors.scripts)}


def make_seed(seed=SEED, flags=None, rom=None, romfree=False):
    """(vanilla bytes, BC's output bytes, flags) for a strangejourney seed (tools/bc_run.py in this
    process; BC keeps state in its modules: one seed per process). romfree: BC's input is the
    generator's data/bc_base.bin (tools/bc_basedata.py), as a player's machine runs it."""
    import ff6snes as S
    import bc_run
    sys.dont_write_bytecode = True      # BC's source folder stays as it is
    if flags is None:
        import bc_seed
        flags = bc_seed.PRESETS[NEW_PLAYER] + " strangejourney"
    flags = " ".join(f for f in flags.split() if f not in ("j", "thescenarionottaken"))
    if romfree:
        import bc_basedata
        rom = bc_basedata.load()
    rom = rom if rom is not None else S.rom_bytes(P.VANILLA_ROM)
    if "randomizer" in sys.modules:
        # BC ran in this process already (a test suite: test_bc's parity check); its modules keep state, and a
        # second run fails inside BC (screw_tutorial_bosses: "is not in list"), so this one runs in a child process
        return rom, _seed_in_child(seed, flags, rom, romfree), flags
    data, _ = bc_run.run(rom, seed, "normal", flags, say=lambda line: None, romfree=romfree)
    return rom, data, flags


def _seed_in_child(seed, flags, rom, romfree):
    """BC's output bytes for (seed, flags) on `rom`, made by make_seed in a fresh Python process."""
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory(prefix="bc_entrances_") as d:
        rin, rout = os.path.join(d, "in.bin"), os.path.join(d, "out.bin")
        with open(rin, "wb") as f:
            f.write(bytes(rom))
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import bc_entrances as B\n"
                "rom = open(sys.argv[2], 'rb').read()\n"
                "_, data, _ = B.make_seed(sys.argv[3], sys.argv[4], rom, sys.argv[5] == '1')\n"
                "open(sys.argv[6], 'wb').write(bytes(data))\n")
        subprocess.run([sys.executable, "-c", code, HERE, rin, seed, flags, "1" if romfree else "0", rout],
                       check=True, capture_output=True, cwd=ROOT)
        with open(rout, "rb") as f:
            return f.read()


# --- CLI ----------------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("show", "tables"))
    ap.add_argument("out", nargs="?", help="tables: a JSON file")
    ap.add_argument("--seed", default=SEED)
    ap.add_argument("--flags", default=None, help="BC flags (default: the New Player preset + strangejourney)")
    ap.add_argument("--romfree", action="store_true", help="BC on data/bc_base.bin, as the player's generator runs it")
    a = ap.parse_args()
    vanilla, seed_rom, flags = make_seed(a.seed, a.flags, romfree=a.romfree)
    if a.cmd == "tables":           # BC's short entrances and what it changed (tests: ROM against ROM-free)
        if not a.out:
            raise SystemExit("tables: OUT needed")
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump({"short": {str(m): es for m, es in short_entrances(seed_rom).items()},
                       "changes": [[e, s, k] for e, s, k in changes(vanilla, seed_rom)]}, f)
        return
    import tempfile
    cloner = plan(flags, bytearray(seed_rom), vanilla)
    with tempfile.TemporaryDirectory() as tmp:
        cloner.write(tmp, {})
    for k, v in count(cloner).items():
        print(f"{k}: {v}")
    for p in cloner.problems:
        print("problem:", p)


if __name__ == "__main__":
    main()
