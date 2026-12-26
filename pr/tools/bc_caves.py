"""Beyond Chaos's cave modes (ancientcave, speedcave, racecave) in the Pixel Remaster: one long dungeon of the game's
rooms instead of the story, three parties, rest stops on the way and Kefka at the end, as BC builds them (its
ancient.manage_ancient, on the same towerrandomizer `d` uses).

  python tools/bc_caves.py show [--mode speedcave] [--seed N] [--flags "..."]     what BC made of a seed, as text
"""
import argparse
import collections
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kitpath  # noqa: E402,F401
import prdata as P  # noqa: E402
from bc_cave_story import MODES  # noqa: E402

CHEST_FLAGS = (300, 811)       # treasure flags for the chests BC gave a new event bit: a long cave has over a hundred of
                               # them, and the SNES 512 bits in all; the PR's 1024 are free from 273 on
ROOM_KEY = "BC_CAVE_ROOM_{}"    # what a room is called ("Room 12"), the seed's message
EVENT_PACKS, FORMATION_RULES = 0x0F5000, 0x0F5900      # the event battles' two formations; four bytes a formation
TIMED_PARTY = 158              # the banquet's soldiers: a battle that ends when the field's timer runs out
TIMED_RULES = ("battle_background_asset_id", "battle_bgm_asset_id", "script_name", "battle_flag_group_id")
_CAPTURE = {}


def prepare(capture):
    """Before BC runs (bc_run.run's prepare): record the rooms and doors of its cave, its draws unchanged."""
    import ancient
    import bc_tower
    import locationrandomizer as LR
    import randomizer
    import towerrandomizer as TR
    global _CAPTURE
    _CAPTURE = capture
    if getattr(ancient.randomize_tower, "_bc_caves", False):
        return                     # wrapped by an earlier run in this process: they write to _CAPTURE
    ancient.randomize_tower = bc_tower.recorded(TR.randomize_tower, lambda: _CAPTURE, "cave")
    ancient.randomize_tower._bc_caves = True
    build = randomizer.manage_ancient

    def manage_ancient(*args, **kw):
        done = build(*args, **kw)
        places = {}
        for loc in LR.get_locations():
            if hasattr(loc, "ancient_rank"):
                places[loc.locid] = {"rank": loc.ancient_rank, "rest": getattr(loc, "restrank", None),
                                     "party": getattr(loc, "party_id", None), "level": getattr(loc, "routerank", None),
                                     "hidden": bool(getattr(loc, "secret_treasure", False))}
        _CAPTURE["cave"]["places"] = places
        return done
    randomizer.manage_ancient = manage_ancient


def rooms(cave):
    """{map number: the game's map whose room it is}: every room of a cave but Kefka's Tower's own."""
    return {**cave["copies"], **{m: m for m in cave["own"]}}


def plan(capture, data, vanilla, log=print):
    """The cave's rooms (room_clones.Cloner), handed to the porter with the image it ports (ff6snes.extend); None for any
    other seed. data: BC's output. The cloner's `stops` are the people of its rest stops (bc_cave_people.Stops)."""
    cave = capture.get("cave")
    if not cave:
        return None
    import bc_cave_people
    import bc_rooms
    import bc_tower
    import ff6snes as S
    import room_clones as RC
    made = rooms(cave)
    # in Kefka's Tower's own rooms, which keep their people and events, only the doors change
    tower = {m: None for m in cave["places"] if m not in made}
    stops = bc_cave_people.Stops(data, cave["places"], log)
    kefka = next(r for r in P.Table("map") if r["map_name"] == bc_tower.TOWER_ROOM)
    named = {k: kefka[k] for k in bc_tower.OF_THE_DUNGEON}

    def row(c):
        return dict(RC.settings(vanilla, data, c.snes), sleeping_availability="0", save_availability="0",
                    **dict(named, map_title=title(cave, c.snes)))
    cloner = RC.Cloner(vanilla, data, made, rewired=tower, groups=cave["groups"], rules=bc_rooms.rules(), log=log,
                       map_row=row, chest_flags=CHEST_FLAGS, people=stops.people(), no_saves=stops.no_saves)
    cloner.stops, cloner.cave, cloner.tower = stops, cave, sorted(tower)
    S.extend(data, own_rooms=cloner.own_rooms())
    return cloner


def game_files():
    """The game's files a cave may read (bc_bundle: the player's generator takes them from the player's game): any room
    of the game may be in one, a rest stop or with other doors, and the scripts its start, stops and end begin from."""
    import bc_cave_people as CP
    import bc_cave_story as CS
    import bc_events as B
    import room_clones as RC
    import room_doors as D
    told = {n for mode in MODES for n in B.SCRIPTS[f"mode:{mode}"]} | {CS.CHANGE_PARTY, *CP.ARENA_AFTER}
    return RC.game_files(rewired=D.index()) + sorted(map(B.script_rel, told))


def title(cave, m):
    """The message key of what a room says when one enters it: its place on the way, as BC names it. The first rooms and
    the rest stops, none's place, say nothing."""
    rank = cave["places"][m]["rank"]
    return ROOM_KEY.format(rank) if rank else "None"


def tower_rows(cloner):
    """The map.csv rows of Kefka's Tower's own rooms, with the name and song BC gave them."""
    import room_clones as RC
    import room_doors as D
    game = {}
    for r in P.Table("map"):
        game.setdefault(r["map_name"], []).append(r)
    out = []
    for m in cloner.tower:
        song = RC.settings(cloner.vanilla, cloner.mod, m)["bgm_id"]
        for room in D.own_rooms(m):
            out += [dict(r, map_title=title(cloner.cave, m), bgm_id=song) for r in game[room["pr"]]]
    return out


def fights(cloner, out, rom, log=print):
    """{(event battle pack, SNES background): (the PR parties of its two formations)} of the rest stops' soldiers, the
    parties put into the seed's monster_party.csv: ones that end when the time is up, on BC's background."""
    import collections as C

    import bc_live as L
    import ff6snes as S
    import port_encounters as E
    import port_monster_ext as X
    van, mod, looks = S.Rom(P.VANILLA_ROM), S.Rom(rom), X.Looks()
    path = os.path.join(out, *L.MASTER_PATH.split("/"), "monster_party.csv")
    with open(path, encoding="utf-8", newline="") as f:
        table = P.Table("monster_party", f.read())
    porter = E.EncounterPorter(van, mod, {"monster_party": table}, log)
    porter.stats = C.Counter()
    timed, done = P.Table("monster_party")[TIMED_PARTY], {}
    for pack, background in cloner.stops.fights():
        made = []
        for k in range(2):
            f = int.from_bytes(mod.data[EVENT_PACKS + 4 * pack + 2 * k:][:2], "little") & 0x7FFF
            song = mod.data[FORMATION_RULES + 4 * f + 3] >> 4
            row = dict(timed, battle_background_asset_id=looks.bg.get(background, looks.default_bg),
                       battle_bgm_asset_id=looks.music.get(song, looks.default_music))
            made.append(porter.party_for(f, row, alike=TIMED_RULES))
        done[pack, background] = tuple(made)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(table.to_csv(table.rows.keys()))
    log(f"caves: {len(done)} fights against the clock ({dict(porter.stats)})")
    return done


def know(cloner, out, rom, log=print):
    """What the rest stops' scripts need of the port (bc_cave_people.Know)."""
    import bc_cave_people as CP
    import bc_cave_story as CS
    import bc_gifts
    import idmap as M
    import port
    import pr_script as PS
    shops = {}
    for snes, group in port.port_shops.pairs:
        shops.setdefault(snes, group)
    return CP.Know(cast={n: CP.pr_status(who) for n, who in CS.cast(cloner.mod).items()}, levels=CS.start(cloner.mod)["levels"],
                   shops=shops, parties=fights(cloner, out, rom, log),
                   espers={e: (M.esper_content(e), bc_gifts.content_name(M.esper_content(e))) for e in range(27)},
                   arena={name: PS.load(name) for name in CP.ARENA_AFTER}, change_parties=CS.change_parties(cloner.mod))


def apply(cloner, out, rom, log=print):
    """The cave into the seed folder, after the other steps. -> (its files, what bc_seed.json says)."""
    if cloner is None:
        return [], {}
    import bc_live as L
    import bc_rooms
    stops = cloner.stops
    stops.know = know(cloner, out, rom, log)
    cloner.map_rows += tower_rows(cloner)
    written, made, rows = bc_rooms.apply(cloner, out, rom, "bc_caves", log)
    ranks = sorted({p["rank"] for p in cloner.cave["places"].values()} - {0})
    with open(os.path.join(out, *L.MESSAGE_PATH.split("/"), "system_en.txt"), "a", encoding="utf-8", newline="") as f:
        for key, text in [(ROOM_KEY.format(n), f"Room {n}") for n in ranks] + stops.line.rows():
            f.write(f"{key}\t{text}\r\n")
    log(f"caves: {len(cloner.rooms)} rooms made, doors changed in {len(cloner.changes)} of the game's, "
        f"{len(cloner.people.placed)} people and things in them")
    return written, {"rooms": made, "rows": rows, "problems": list(cloner.problems), "people": len(cloner.people.placed)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("show",))
    ap.add_argument("--mode", default="speedcave", choices=MODES)
    ap.add_argument("--seed", default="77001")
    ap.add_argument("--flags", default="b c d e f g i m n o p q r s t w y z")
    ap.add_argument("--save", help="a pickle of (capture, BC's output)")
    a = ap.parse_args()
    import bc_run
    import ff6snes as S
    capture = {}
    data, spoiler = bc_run.run(S.rom_bytes(P.VANILLA_ROM), a.seed, a.mode, a.flags, capture=capture, say=lambda line: None,
                               prepare=lambda: prepare(capture))
    if a.save:
        import pickle
        with open(a.save, "wb") as f:
            pickle.dump({"mode": a.mode, "flags": a.flags, "capture": capture, "data": bytes(data), "log": spoiler}, f)
    cave = capture["cave"]
    kinds = collections.Counter("rest" if p["rest"] else "hidden" if p["hidden"] else "room" for p in cave["places"].values())
    print(a.mode, a.seed, dict(kinds), "copies", len(cave["copies"]), "own", len(cave["own"]))


if __name__ == "__main__":
    main()
