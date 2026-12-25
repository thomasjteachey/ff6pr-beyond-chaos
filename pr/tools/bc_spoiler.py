"""Beyond Chaos's spoiler log in the Pixel Remaster's names: bc_log_pr.txt beside BC's bc_log.txt (audit item 33).

BC writes its game guide (bc_log.txt: characters, espers, item magic, monsters, treasure) with the SNES's names
("ValiantKnife", "Bolt 2", "ALEXANDR"), which the Pixel Remaster doesn't use. This copy names the same things as the
player's game does: each SNES item, spell/skill and esper name in the seed's ROM, matched by its id (idmap) to the
seed folder's own name for it (the porter's, BC's renamed items included), commands by BC's code names, and the words
of elements and statuses the PR has others for. BC's own file stays as BC wrote it (test_bc's parity check reads it).
tools/bc_contents.py then sorts this copy for the seed screen.

  python tools/bc_spoiler.py SEED_DIR ROM     (bc_seed.py runs it on every seed)
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kitpath  # noqa: E402,F401

OUT_NAME = "bc_log_pr.txt"
HEADER = ("Beyond Chaos's game guide for this seed, in the names the Pixel Remaster uses (BC's own, with the SNES's "
          "names: bc_log.txt).\n")
MIN_LEN = 3          # shorter SNES names ("Imp" is 3) are too easily part of other words to replace safely


def _rom(data):
    """ff6snes's Rom over bytes already read (bc_seed keeps the seed's ROM in memory only)."""
    import ff6snes as S
    r = S.Rom.__new__(S.Rom)
    r.data = bytes(data)
    r.spell_name_tables = S.SPELL_NAMES
    r.esper_name_table = S.ESPER_NAMES
    return r


def _plain(text):
    return re.sub(r"<[^>]+>", "", text or "").strip()


def name_pairs(out, rom):
    """{SNES name as BC's log writes it: the seed's PR name} for items, spells/skills and espers (an esper's name
    also in capitals, as the log's esper headings are). A name the PR keeps maps to itself, and so does a SNES name
    two things share with different PR names (the item Remedy and the spell Remedy, the PR's Esuna): kept whole, they
    keep a shorter name inside them from being renamed ("Crystal Helm" isn't "Crystal" the sword + " Helm")."""
    import ff6snes as S
    import idmap as M
    import prdata as P
    import bc_commands
    r = rom if hasattr(rom, "table") else _rom(S.rom_bytes(rom) if isinstance(rom, str) else rom)
    content = bc_commands._tables(out, ["content"])["content"]
    _, msg = bc_commands._messages(out)
    vmsg = P.messages("system", "en")

    def pr_name(cid):
        row = content.rows.get(cid) if cid else None
        if not row:
            return ""
        key = row["mes_id_name"]
        return _plain(msg.get(key) if key in msg else vmsg.get(key, ""))

    ability_content = {int(x["type_value"]): int(x["id"]) for x in content.rows.values() if x["type_id"] == "4"}
    claims = {}

    def add(snes, pr):
        snes, pr = (snes or "").strip(), (pr or "").strip()
        if len(snes) >= MIN_LEN and pr:
            claims.setdefault(snes, set()).add(pr)

    for it in S.items(r)[:256]:
        add(it.name, pr_name(M.item_content(it.id)))
    for i, name in enumerate(S.spell_names(r)[:256]):
        ab = M.spell(i)
        add(name, pr_name(ability_content.get(ab)) if ab else "")
        if name.startswith("L? "):                 # BC's log writes the Lore "L? Pearl" as "L.? Pearl"
            add("L.? " + name[3:], pr_name(ability_content.get(ab)) if ab else "")
    for e in S.espers(r):
        name = pr_name(M.esper_content(e.id))
        add(e.name, name)
        add(e.name.upper(), name.upper())
    return {k: next(iter(v)) if len(v) == 1 else k for k, v in claims.items()}


MONSTER_HEADER = re.compile(r"^(.+?) \(Level \d+\)\r?$", re.M)   # the log's monster entries: "Doom Drgn (Level 54)"
MONSTER_LINE = re.compile(r"^(?:.+? \(Level \d+\)|\*?Enemy \d+: .*)\r?$")   # ... and a chest's monsters


# BC's words for elements and statuses where the PR has others (a monster's lines in capitals, but not the name BC gives
# its special in quotes); an item's elements are capitalized in BC's log, and "Ice" there isn't the spell
WORDS = {"bolt": "lightning", "bio": "poison", "pearl": "holy", "mute": "silence", "condemned": "doom", "seizure": "sap",
         "morph": "trance"}
WORDS_LINE = re.compile(r"^(?:NULLIFY|ABSORB|WEAK|IMMUNE|VULNERABLE|AUTO|SPECIAL)\b")
ELEMENT_LINE = re.compile(r"^\s+(?:Gained|Lost) Elemental ")
PICTURE_LINE = re.compile(r"^.{10} \(.{10}\) -> ")          # remonsterate: monsters' names and picture files
CHANGER_LINE = re.compile(r"^(.+?: +)(\S+)( +-> )(\S+)\r?$")   # a command changer: "Soul of Thamasa:  magic  -> runic"


def _words(line):
    parts = re.split(r'("[^"]*")', line)
    return "".join(p if p.startswith('"') else re.sub(r"[a-z]+", lambda m: WORDS.get(m[0], m[0]), p) for p in parts)


def command_pairs(out, commands):
    """{command as BC's log writes it, in small letters: the seed's PR name}; commands: bc_seed.json's."""
    import bc_commands
    import bc_run
    import port
    import prdata as P
    try:
        table = bc_commands._tables(out, ["command"])["command"]
    except FileNotFoundError:            # a seed that changes no command
        table = P.Table("command")
    _, msg = bc_commands._messages(out)
    vmsg = P.messages("system", "en")
    pairs = {}
    with open(os.path.join(bc_run.SRC, "tables", "commandcodes.txt"), encoding="utf-8") as f:
        for snes, line in enumerate(x for x in f.read().splitlines() if x.strip()):
            row = table.rows.get(8 if snes == 3 else port.SNES_CMD.get(snes))   # (the porter gives Morph Revert's row)
            name = _plain(msg.get(row["mes_id_name"]) or vmsg.get(row["mes_id_name"], "")) if row else ""
            if name:
                pairs[line.split(",")[5].lower()] = name
    for c in (commands or {}).values():
        if c.get("bc_name") and c.get("name"):
            pairs[c["bc_name"].lower()] = pairs[c["bc_name"].lower()[:7]] = c["name"]    # (BC's log cuts it to 7)
    return pairs


def rename_commands(text, pairs):
    """The commands of a character's line, a command changer's, and BC's new commands' own headings."""
    lines = text.split("\n")
    for i, s in enumerate(lines):
        if s.startswith("Commands: "):
            lines[i] = "Commands: " + ", ".join(pairs.get(c, c) for c in s[10:].rstrip("\r").split(", "))
        elif CHANGER_LINE.match(s):
            m = CHANGER_LINE.match(s)
            lines[i] = m[1] + pairs.get(m[2], m[2]) + m[3] + pairs.get(m[4], m[4])
        elif s.lower() in pairs and i + 1 < len(lines) and re.match(r"^-{7}\r?$", lines[i + 1]):
            lines[i] = pairs[s.lower()]
    return "\n".join(lines)


def _subber(pairs):
    names = sorted(pairs, key=len, reverse=True)
    rx = re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(n) for n in names) + r")(?![\w-])")
    return lambda s: rx.sub(lambda m: pairs[m.group(0)], s)


def rename(text, pairs, keep=()):
    """Every whole-word SNES name in text -> its PR name, in one pass (the longest name first, so "Bolt 2" isn't
    read as "Bolt"; a replacement is never renamed again). keep: names a line naming monsters (a monster's entry,
    a chest's "Enemy" line) leaves as they are: the PR shows BC's monster names, and the boss Doom isn't the spell
    Doom (the PR's Death) that a SKILLS line means."""
    if not any(k != v for k, v in pairs.items()):
        return text
    plain = _subber(pairs)
    monsters = _subber({**pairs, **{k: k for k in keep if k}}) if keep else plain

    def one(line):
        if PICTURE_LINE.match(line):
            return line
        if ELEMENT_LINE.match(line):
            return line.replace("Pearl", "Holy")
        if WORDS_LINE.match(line):
            line = _words(line)
        return monsters(line) if MONSTER_LINE.match(line) else plain(line)
    return "\n".join(one(line) for line in text.split("\n"))


def write(out, rom, spoiler=None, log=print, commands=None):
    """bc_log_pr.txt in the seed folder `out` from BC's log (spoiler, or out/bc_log.txt); returns how many names
    it changed. commands: bc_seed.json's (BC's new commands)."""
    if spoiler is None:
        with open(os.path.join(out, "bc_log.txt"), encoding="utf-8") as f:
            spoiler = f.read()
    pairs = name_pairs(out, rom)
    text = rename(rename_commands(spoiler, command_pairs(out, commands)), pairs, keep=set(MONSTER_HEADER.findall(spoiler)))
    lines = sum(1 for a, b in zip(spoiler.splitlines(), text.splitlines()) if a != b)
    with open(os.path.join(out, OUT_NAME), "w", encoding="utf-8") as f:
        f.write(HEADER + "\n" + text)
    renamed = sum(1 for k, v in pairs.items() if k != v)
    log(f"bc spoiler: {OUT_NAME}: {renamed} SNES names in the PR's, {lines} lines changed")
    return renamed


if __name__ == "__main__":
    import json
    with open(os.path.join(sys.argv[1], "bc_seed.json"), encoding="utf-8") as _f:
        write(sys.argv[1], sys.argv[2], commands=json.load(_f).get("commands"))
