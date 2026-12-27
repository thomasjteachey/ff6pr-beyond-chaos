"""The PR rooms and doors a Beyond Chaos seed makes (the kit's room_clones.Cloner), put into the seed's folder: for `d`'s
Kefka's Tower (bc_tower.py) and for `strangejourney`'s doors (bc_entrances.py). A seed has one Cloner: BC never does both."""
import json
import os
import shutil
import tempfile

import ff6snes as S
import prdata as P

SCRIPT_IDS, SCRIPTS = 12000, "sc_bc_door"        # script.csv ids and names for the doors that need a script


def rules(**more):
    """What the kit has to know of the mod for its doors (moved_doors.Rules)."""
    import moved_doors
    return moved_doors.Rules(script_id=SCRIPT_IDS, prefix=SCRIPTS, **more)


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


def _packages(files):
    """The package.json files the baseline has with scripts of the mod's own in them, into the seed: the cloner adds its
    rooms and door scripts to those. -> the ones copied."""
    import bc_live as L
    out = set()
    with tempfile.TemporaryDirectory() as tmp:
        for rel in L.write_packages(tmp):
            dest = os.path.join(files, *rel.split("/"))
            if not os.path.exists(dest):
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copyfile(os.path.join(tmp, *rel.split("/")), dest)
                out.add(rel)
    return out


def apply(cloner, out, rom, name, log=print):
    """The rooms and doors into the seed folder, after every step that changes map files: this one changes the seed's
    copies. -> (its files, {map id: {treasure flag: the party its monster box fights}}, {table: rows set}).
    rom: BC's output, a path. name: of its report in the seed folder, <name>.json."""
    import port_encounters as E
    import seed_info
    files = os.path.join(out, "files")
    lent = _packages(files)
    written = cloner.write(files, E.ROOM_SETS)
    for rel in lent - written:
        os.remove(os.path.join(files, *rel.split("/")))
    rows = {"map": cloner.map_rows, "map_script": cloner.script_rows, "script": cloner.door_rows}
    for table, rs in rows.items():
        if rs:
            _set_rows(out, table, rs)
    rooms = {str(c.map_id): {} for c in cloner.rooms}
    if cloner.boxes:
        packs = {f"{m}:{flag}": pack for m, boxes in cloner.boxes.items() for flag, pack in boxes.items()}
        looks = {f"{c.map_id}:{flag}": c.pr for c in cloner.rooms for flag in cloner.boxes.get(c.map_id, {})}
        parties = seed_info.box_parties(S.Rom(P.VANILLA_ROM), S.Rom(rom), packs, looks, out, log, make_missing=True)
        for key, party in parties.items():
            m, flag = key.split(":")
            rooms[m][flag] = int(party)
    report = dict(cloner.report(), battles={str(k): v for k, v in E.ROOM_SETS.items()}, parties=rooms)
    with open(os.path.join(out, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1)
    for p in cloner.problems:
        log(f"{name}: {p}")
    return sorted(written), rooms, {table: len(rs) for table, rs in rows.items() if rs}
