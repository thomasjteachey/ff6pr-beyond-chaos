"""What a Beyond Chaos seed holds, to read in the game: contents.json, from BC's game guide in the PR's names
(bc_log_pr.txt, tools/bc_spoiler.py). The kit's seed screen shows it (PrKit/Seeds/SeedContents.cs has the format):
a page a section (Characters, Espers, Monsters, Shops, Treasure Chests...), a row an entry, and what BC wrote of an entry
under it. Nothing is left out but BC's rulings and pictures' folders; a line too long for the screen goes on in the next.

  python tools/bc_contents.py SEED_DIR        (bc_seed.py runs it on every seed)
"""
import glob
import json
import os
import re
import sys
import textwrap

NAME = "contents.json"
WIDTH = 84                                    # characters a row of the screen holds
SECTION = re.compile(r"^={20,}\n-\d+- (.+)\n-{20,}\n", re.M)
RULING = re.compile(r"^(?:[-~=]{3,}|/-+\\|\\-+/)$")
TITLES = {"REMONSTERATE": "Monster pictures", "AESTHETICS": "Looks and opera", "MAGITEK": "MagiTek"}
LISTS = {"AESTHETICS", "SLOTS", "COLOSSEUM", "REMONSTERATE", "ZOZO CLOCK", "SECRET ITEMS"}   # a line an entry
GROUPS = {"ITEM MAGIC", "ITEM EFFECTS"}       # a heading in capitals, then its lines (blank lines and all)

WAGER = re.compile(r"^(.+?)\s*->\s*(.+?)\s*:\s*LV\s*(\d+)\s+(.+)$")
PICTURE = re.compile(r"^(.{10}) \(\s*(.+?)\s*\) -> (.+?)(?:\.\w+)?\.?$")
SONG = re.compile(r"^(?:\d+\. )?(\S+)\s+-> (.+)$")
LEVEL = re.compile(r"^(.+) \((Level \d+)\)$")
CHEST = re.compile(r"^([*?]*)((?:Treasure|Enemy|Empty)[^:]*): (.+)$")
PAIR = re.compile(r"^(\S.*?):?\s{2,}(\S.*)$")            # "Firaga  x1", "HP:      33": two columns

STAT = re.compile(r"^([^:]+):\s+(.+)$")


def _nice(title):
    return TITLES.get(title, title.title().replace("'S", "'s"))


def _line(s, section=""):
    """One line of BC's -> the screen's rows: "label<TAB>value" for BC's two columns, its boxes and tables undone."""
    if s.startswith("|"):
        cells = [re.sub(r"\s*:\s*", " ", c.strip()) for c in s.strip("|").split("|")]
        return ["     ".join(cells)]
    m = CHEST.match(s)
    if m:      # "*": the game keeps one chest for this area and another; "?": BC isn't sure of the count
        return [f"{m[2]}{' (shared with another area)' if '*' in m[1] else ''}\t{m[3]}"]
    if re.match(r"^\s+\d+/16 .+\d+/16 ", s):             # a dance's four steps on one line
        return [x.strip() for x in re.split(r"\s{2,}", s.strip())]
    m = STAT.match(s) if section == "STATS" else PAIR.match(s)
    if m and len(m[1]) <= 44 and len(m[2]) <= 48:
        return [f"{m[1]}\t{m[2]}"]
    pad = "  " if s[:1].isspace() and section != "MUSIC" else ""
    return textwrap.wrap(s.strip(), WIDTH, initial_indent=pad, subsequent_indent=pad + "  ",
                         break_on_hyphens=False) or [""]


def _entry(title, lines=(), value="", section=""):
    out = {"title": title.strip()}
    if value:
        out["value"] = value
    rows = [r for s in lines for r in _line(s, section)]
    if rows:
        out["lines"] = rows
    return out


def _single(section, s):
    """A section that is a plain list: a line an entry."""
    m = WAGER.match(s) if section == "COLOSSEUM" else None
    if m:
        return _entry(m[1], value=f"{m[2]}, from {m[4]} (level {int(m[3])})")
    m = PICTURE.match(s) if section == "REMONSTERATE" else None
    if m:
        return _entry(m[1], value=re.split(r"[\\/]", m[3])[-1])
    label, _, value = s.partition(": ")
    return _entry(label, value=value.strip()) if value else _entry(s)


def _blocks(lines):
    """Lines -> the runs between blank lines; a block that is only "Something:" heads the next one."""
    out, cur = [], []
    for s in list(lines) + [""]:
        if s.strip():
            cur.append(s)
        elif cur:
            if len(cur) > 1 or not cur[0].endswith(":"):
                out.append(cur)
                cur = []
    return out + ([cur] if cur else [])


def _block(section, lines):
    head, rest = lines[0].strip(), lines[1:]
    if section == "MUSIC" and SONG.match(head):
        m = SONG.match(head)
        return _entry(m[1], rest, m[2], section)
    m = LEVEL.match(head)
    if m:
        return _entry(m[1], rest, m[2])
    if section in ("CHARACTERS", "STATS"):
        head = re.sub(r"^\d+\. ", "", head)
    return _entry(head[:-1] if head.endswith(":") and rest else head, rest, section=section)


def sections(text):
    """BC's guide -> [{"title", "entries": [{"title", "value", "lines"}]}]."""
    text = text.replace("\r\n", "\n")
    parts = SECTION.split(text)[1:]
    out = []
    for name, body in zip(parts[::2], parts[1::2]):
        lines = [s.rstrip() for s in body.split("\n") if not RULING.match(s.strip())]
        if name in LISTS:
            entries = [_single(name, s.strip()) for s in lines if s.strip()]
        elif name in GROUPS:
            groups = []
            for s in lines:
                if s and s == s.upper() and not s[0].isspace() and ":" not in s and "->" not in s:
                    groups.append((s, []))
                elif s and groups:
                    groups[-1][1].append(s)
            entries = [_entry(_nice(t), ls) for t, ls in groups if ls]
        else:
            entries = [_block(name, b) for b in _blocks(lines)]
        if entries:
            out.append({"title": _nice(name), "entries": entries})
    return out


def bingo_card(text):
    """One of BC's bingo cards (three lines a row of squares: the kind, the name, the points) -> its rows as entries."""
    lines = [s.strip()[1:-1].split("|") for s in text.replace("\r\n", "\n").split("\n") if s.strip().startswith("|")]
    return [{"title": f"Row {n // 3 + 1}: " + ", ".join(x.strip() for x in lines[n + 1]),
             "lines": [f"{i}. {name.strip()}\t{kind.strip().capitalize()}, {points.strip().lower()}"
                       for i, (kind, name, points) in enumerate(zip(*lines[n:n + 3]), 1)]}
            for n in range(0, len(lines) - 2, 3)]


def write(out, log=print):
    """contents.json in the seed folder `out`; returns (sections, entries)."""
    import bc_spoiler
    with open(os.path.join(out, bc_spoiler.OUT_NAME), encoding="utf-8") as f:
        found = sections(f.read())
    cards = glob.glob(os.path.join(out, "bingo_*.txt"))
    for c in sorted(cards, key=lambda c: int(re.search(r"(\d+)\.txt$", c)[1])):
        with open(c, encoding="utf-8") as f:
            found.append({"title": "Bingo card" + (f" {re.search(r'([0-9]+)[.]txt$', c)[1]}" if len(cards) > 1 else ""),
                          "entries": bingo_card(f.read())})
    with open(os.path.join(out, NAME), "w", encoding="utf-8") as f:
        json.dump(found, f, ensure_ascii=False, separators=(",", ":"))
    n = sum(len(s["entries"]) for s in found)
    log(f"bc contents: {len(found)} sections, {n} entries")
    return len(found), n


if __name__ == "__main__":
    write(sys.argv[1])
