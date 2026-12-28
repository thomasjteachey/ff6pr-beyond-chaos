"""Beyond Chaos's Divergent Paths (`thescenarionottaken`, PowerPanda's scenario) on the Pixel Remaster.

  .venv/Scripts/python tools/bc_divergent.py sort               # what BC's 549 writes change, sorted

After the raft and Ultros the party splits up in another way than in the game: Sabin goes on to Doma with Edgar, Terra and
Banon go over the falls to the Veldt (Gau, the Serpent Trench, Nikeah), and Locke leaves South Figaro with Celes, and with
Shadow if they like, for Narshe's back door. BC writes the scenario's bytes over the ROM before anything else
(randomizer.diverge, its tables/divergentedits.txt), and randomizes the result.

Most of the 504 KB is tables put back whole after one entry grew (every line of dialogue, every tilemap); `changes` reads
both ROMs with the porter's readers, so only what differs for the player is left.
"""
import collections
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kitpath  # noqa: E402,F401
import battle_text as BT  # noqa: E402
import snes_maps as SM  # noqa: E402

FLAG = "thescenarionottaken"
TABLE = "divergentedits.txt"
REGIONS = [   # (start, end, what BC's writes there are)
    (0x040000, 0x041A10, "event tiles"), (0x041A10, 0x046AC0, "people"), (0x046AC0, 0x048000, "shops"),
    (0x0A0000, 0x0CE600, "event code"), (0x0CE600, 0x0EF100, "dialogue"), (0x100000, 0x10D000, "battle scenes"),
    (0x10D000, 0x11F000, "battle scenes' lines"), (0x11F000, 0x120000, "events on entering a map"),
    (0x120000, 0x150000, "world map palette"), (0x186E00, 0x19A800, "a tilemap of the world's sights"),
    (0x19A800, 0x1E0000, "room tilemaps"), (0x1E0000, 0x1FBB00, "room tilesets"), (0x1FBB00, 0x1FDA00, "doors"),
    (0x2D8F00, 0x2DC480, "map properties"), (0x2DF480, 0x2DFE00, "doors"), (0x2E0000, 0x2ED434, "world map code"),
    (0x2ED434, 0x300000, "world map")]


KEY, CHOICE = "BC_DV_{:04d}_{:02d}", "BC_DV_{:04d}_c{:02d}"      # the scenario's own lines and options: its line, the turn
NAMES = {"<TERRA>": "(TINA)", "<LOCKE>": "(ROCK)", "<CYAN>": "(KAIEN)", "<SHADOW>": "(SHADOW)", "<EDGAR>": "(EDGAR)",
         "<SABIN>": "(MASH)", "<CELES>": "(CELES)", "<STRAGO>": "(STRAGUS)", "<RELM>": "(RELM)", "<SETZER>": "(SETZER)",
         "<MOG>": "(MOG)", "<GAU>": "(GAU)", "<GOGO>": "(GOGO)", "<UMARO>": "(UMARO)"}
# the SNES's words for what the remaster calls otherwise
GLOSSARY = {"BANON": "Banon", "KAPPA": "Kappa", "Lete River": "Lethe River", "Barren Falls": "Baren Falls",
            "Sigfried": "Siegfried", " GP": " gil", "oprhan": "orphan"}
SPEAKER = re.compile(r"^\s*((?:<[A-Z]+>|[A-Z][A-Za-z'. ]{1,16})(?:, (?:<[A-Z]+>|[A-Z][A-Za-z'. ]{1,16}))*):\s*")


def _plain(text):
    """BC's text without the SNES's breaks and waits, with the remaster's names."""
    for a, b in [*NAMES.items(), *GLOSSARY.items()]:
        text = text.replace(a, b)
    text = re.sub(r"<wait [^>]*>|<[^>]*>|\$[0-9A-F]{2}", " ", text)
    text = text.replace("’", "'").replace("“", '"').replace("”", '"').replace("…", "...")
    return re.sub(r"  +", " ", text).strip()


def turns(text):
    """A line of BC's (bc_events.bc_dialogue) as the remaster shows it: ([(who speaks or "", what)], [option]). A new page
    is a new turn; so is a line that names who speaks."""
    text, _, rest = text.partition("<choice>")
    options = []
    if rest:                                   # the options stand after the question, each behind the mark
        options = [_plain(o) for o in rest.replace("<page>", "<line>").split("<choice>")]
    out = []
    for page in re.split(r"<page>|<line>(?=\s*(?:<[A-Z]+>|[A-Z][A-Za-z'. ]{1,16}):)", text):
        m = SPEAKER.match(page)
        said = _plain(page[m.end():] if m else page)
        if said:
            who = _plain(m.group(1)) if m else ""
            out.append((who if who.startswith("(") else who.capitalize(), said))
        elif m:
            raise ValueError(f"nobody says anything: {page}")
    return out, options


def fight_line(rom, n):
    """Line n of a fight's own scene as the remaster shows it: (who speaks or "", what)."""
    who, what = BT.scene_line(rom, n)
    return NAMES.get(f"<{who}>", _plain(who)), "<PRESS>\\n".join(map(_plain, what.split("<PRESS>\\n")))


def writes(path=None):
    """[(offset, bytes)]: BC's table, read as its diverge() does."""
    if path is None:
        import bc_run
        path = os.path.join(bc_run.SRC, "tables", TABLE)
    out = []
    with open(path) as f:
        for line in f:
            words = line.split("#")[0].split()
            if words:
                out.append((int(words[0], 16), bytes(int(b, 16) for b in words[1:])))
    return out


def scenario(vanilla):
    """The ROM with the scenario's writes and nothing else of BC's."""
    rom = bytearray(vanilla)
    for at, data in writes():
        rom[at:at + len(data)] = data
    return bytes(rom)


def _new(before, after):
    """(records only the first has, records only the second has), by what they say and not by their place in the list."""
    def bare(rows):
        return [{k: v for k, v in r.items() if k != "index"} for r in rows]
    a, b = bare(before), bare(after)
    return [r for r in a if r not in b], [r for r in b if r not in a]


def changes(vanilla, rom):
    """{SNES map: {"people" | "event tiles" | "doors": (gone, new), "cells": {layer: n}, "properties": [byte], "entry": 1}}"""
    out = collections.defaultdict(dict)
    for m in range(SM.MAPS - 2):          # (the last lists end where the next table begins)
        for what, read in (("people", SM.npcs), ("event tiles", SM.event_tiles), ("doors", SM.exits)):
            gone, new = _new(read(vanilla, m), read(rom, m))
            if gone or new:
                out[m][what] = gone, new
        at = SM.PROPS + 33 * m
        props = [i for i in range(33) if vanilla[at + i] != rom[at + i]]
        if props:
            out[m]["properties"] = props
        if vanilla[0x11FA00 + 3 * m:0x11FA03 + 3 * m] != rom[0x11FA00 + 3 * m:0x11FA03 + 3 * m]:
            out[m]["entry"] = 1
        for layer in (0, 1, 2) if m > 2 else ():
            a, b = SM.layout(vanilla, m, layer), SM.layout(rom, m, layer)
            n = sum(x != y for p, q in zip(a or (), b or ()) for x, y in zip(p, q)) if a != b else 0
            if n:
                out[m].setdefault("cells", {})[layer] = n
    return dict(out)


def world_cells(vanilla, rom, world=0):
    """[(x, y)]: the world map's cells the scenario draws otherwise."""
    import snes_world as W
    a, b = W.tiles(vanilla, world)[0], W.tiles(rom, world)[0]
    return [(i % 256, i // 256) for i in range(len(a)) if a[i] != b[i]]


def main():
    if sys.argv[1:] != ["sort"]:
        raise SystemExit(__doc__)
    import bc_basedata
    import bc_events
    vanilla = bc_basedata.vanilla_rom()
    rom = scenario(vanilla)
    found = collections.OrderedDict((w, [0, 0]) for _, _, w in REGIONS)
    for at, data in writes():
        what = next(w for s, e, w in REGIONS if s <= at < e)
        found[what][0] += 1
        found[what][1] += len(data)
    for what, (n, size) in found.items():
        print(f"{what:34s} {n:4d} writes {size:7d} bytes")
    lines = [i for i in range(3084) if bc_events.bc_dialogue(vanilla, i) != bc_events.bc_dialogue(rom, i)]
    print(f"dialogue: {len(lines)} lines read otherwise")
    print(f"World of Balance: {len(world_cells(vanilla, rom))} cells")
    for m, row in sorted(changes(vanilla, rom).items()):
        print(f"map {m}: " + "; ".join(
            f"{what} -{len(v[0])} +{len(v[1])}" if isinstance(v, tuple) else f"{what} {v}" for what, v in row.items()))


if __name__ == "__main__":
    main()
