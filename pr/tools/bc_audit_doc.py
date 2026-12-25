"""The figures of docs/bc-audit.md (sections 2 and 5) and of docs/bc.md's Status table, counted from the audit's rows.

  python -B tools/bc_audit_doc.py            # print them
  python -B tools/bc_audit_doc.py --write    # and write them between the document's markers

A status changes by editing its row in section 1; tests/test_bc.py fails when the figures weren't written again.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(os.path.dirname(HERE), "docs", "bc-audit.md")
STATUS = os.path.join(os.path.dirname(HERE), "docs", "bc.md")
POINTS = {"tested": 1.0, "ported": 0.8, "partial": 0.4, "missing": 0.0, "left out": 0.0}
STATUSES = ["tested", "ported", "partial", "missing", "left out", "n/a"]
GROUPS = {"a": "(a) flags", "b": "(b) codes (excluding the caves)", "c": "(c) modes", "e": "(e) always-on steps"}
CAVES = {"ancientcave", "speedcave", "racecave"}      # their flags are the same work as the modes: counted there

# area -> (its weight in the dashboard's total, its rows: a flag or code by name, a mode as mode:NAME, a step by its title)
AREAS = [
    ("bc-01 Seeds in game", 15, "mode:normal bingoboingo", ["Opening cinematic", "ROM bookkeeping"]),
    ("bc-02 Randomized data", 25,
     "b e f g i m o q t y alphalores cursepower dancingmaduin easymodo madworld randombosses bsiab cursedencounters "
     "fightclub nomiabs randomboost canttouchthis naturalmagic penultima",
     ["Natural magic engine", "Other Myself086 patches", "Ending timing fix", "Auction house", "Stacking immunities fix",
      "Banon's Life 3", "Colosseum rewards shown", "Sketch fix"]),
    ("bc-03 Custom commands", 12, "w allcombos desperation endless9 metronome nocombos replaceeverything suplexwrecks", []),
    ("bc-04 Item specials", 6,
     "questionablecontent collateraldamage darkworld electricboogaloo masseffect nobreaks unbreakable", []),
    ("bc-05 Names and explanations", 4, "capslockoff",
     ["Esper menu always open", "Item descriptions", "Original names in menus", "Rage descriptions", "Dance descriptions",
      "Rages sorted alphabetically", '"save_check"', "Party gear screen", "Mastered espers", "Y equips relics", "Coral renamed"]),
    ("bc-06 Small codes", 8,
     "l u z informativemiss magicnumbers mpparty nicerpoison relicmyhat removeflashing slowerbg tastetherainbow dancelessons "
     "expboost gpboost mpboost norng playsitself swdtechspeed dearestmolulu levelcap cap_type cap_min cap_max mementomori "
     "naturalstats supernatural equipanything sketch", []),
    ("bc-07 Light events", 8,
     "h j k r regionofdoom alasdraco notawaiter lessfanatical rushforpower mimetime worringtriad shadowstays airship christmas "
     "halloween", ["Save tutorial", "Poem", "Passwords", "Namingway"]),
    ("bc-08 Sprites", 10,
     "c n p s makeover partyparty bravenudeworld kupokupo novanilla frenchvanilla cloneparty quikdraw animals anime boys generic "
     "girls kids object remonsterate", ["Title screen"]),
    ("bc-09 Music", 10, "johnnydmad johnnyachaotic", []),
    ("bc-11 Junction effects", 8, "espercutegf espffect effectmas effectory effectster treaffect jejentojori", []),
    ("bc-12 Cave modes, random final dungeon, entrances", 12,
     "d morefanatical strangejourney mode:katn mode:dragonhunt mode:ancientcave mode:speedcave mode:racecave", []),
    ("bc-13 Divergent paths", 8, "thescenarionottaken", []),
]
RELEASE = ("bc-10 Testing and release", 4)            # no rows: its share is written in the document (section 5)


def rows(text):
    """[(group letter, row name, status)] of section 1's counted rows; a row naming several codes counts for each."""
    out, group = [], None
    for line in text.splitlines():
        m = re.match(r"### \((\w+)\)", line)
        if m:
            group = m.group(1)
        elif line.startswith("## "):
            group = None
        if group not in GROUPS or not line.startswith("| ") or line.startswith("| Feature"):
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        status = "left out" if cells[2].startswith("left out") else cells[2].split(" ")[0]
        assert status in STATUSES, f"{cells[0]}: status {cells[2]!r}"
        if group == "e":
            names = [re.sub(r" \(Myself086\)$", "", cells[0])]
        elif "," in cells[0].split("(")[0]:
            names = [n.strip() for n in cells[0].split("(")[0].split(",")]
        else:
            names = [cells[0].split()[0]]
        out += [(group, ("mode:" if group == "c" else "") + n, status) for n in names if not (group == "b" and n in CAVES)]
    return out


def tally(found):
    n = {s: sum(1 for r in found if r[2] == s) for s in STATUSES}
    points, of = sum(POINTS.get(s, 0) * k for s, k in n.items()), len(found) - n["n/a"]
    return n, points, of


def cells(n):
    return " | ".join(str(n[s]) for s in STATUSES)


def figures(text):
    """(section 2's table, section 5's table, the feature-weighted share, the area-weighted share)."""
    found = rows(text)
    head = "| " + " | ".join(STATUSES) + " |"
    two = ["| Group | Rows " + head + " Weighted |", "|" + "---|" * 9]
    for g, title in GROUPS.items():
        part = [r for r in found if r[0] == g]
        n, p, of = tally(part)
        two.append(f"| {title} | {len(part)} | {cells(n)} | {p:.1f}/{of} = {p / of:.1%} |")
    n, p, of = tally(found)
    two.append(f"| **Total** | **{len(found)}** | {cells(n)} | **{p:.1f}/{of} = {p / of:.1%}** |")
    share = p / of
    by = {r[1]: r for r in found}
    assert len(by) == len(found), "two rows of one name"
    five = ["| Area | Weight | Rows " + head + " Score | Points |", "|" + "---|" * 11]
    total, weights, placed = 0.0, 0, set()
    for title, weight, names, steps in AREAS:
        names = names.split() + steps
        assert not placed & set(names), placed & set(names)
        placed |= set(names)
        n, p, of = tally([by[x] for x in names])
        total, weights = total + weight * p / of, weights + weight
        five.append(f"| {title} | {weight} | {len(names)} | {cells(n)} | {p:.1f}/{of} = {p / of:.1%} | {weight * p / of:.2f} |")
    assert placed == set(by), set(by) ^ placed
    release = float(re.search(r"^Release gate: (\d+)%", text, re.M).group(1)) / 100
    title, weight = RELEASE
    total, weights = total + weight * release, weights + weight
    five.append(f"| {title} | {weight} | - |" + " - |" * 6 + f" {release:.0%} (release gate, below) | {weight * release:.2f} |")
    five.append(f"| **Total** | **{weights}** | **{len(found)}** |" + " |" * 6 + f" | **{total:.1f}/{weights} = {total / weights:.1%}** |")
    return "\n".join(two), "\n".join(five), share, total / weights


def written(text):
    """The document with its figures counted again."""
    two, five, share, area = figures(text)
    for name, table in (("features", two), ("areas", five)):
        text, k = re.subn(rf"(<!-- figures:{name} -->\n).*?(\n<!-- /figures:{name} -->)", lambda m: m.group(1) + table + m.group(2),
                          text, flags=re.S)
        assert k == 1, f"no {name} markers"
    text, k = re.subn(r"\*\*[\d.]+% by feature and [\d.]+% by area\*\*",
                      f"**{share:.1%} by feature and {area:.1%} by area**", text)
    assert k == 1, "no total in the first lines"
    return text


def status(text, audit):
    """docs/bc.md with its Status table's Done and Points cells as the audit's areas are."""
    five = figures(audit)[1]
    for line in five.splitlines()[2:]:
        area = [c.strip() for c in line.strip().strip("|").split("|")]
        if not area[0].startswith("bc-"):
            continue
        done = re.search(r"([\d.]+)%", area[9]).group(1)
        text, k = re.subn(rf"^(\| {area[0].split()[0]} [^|]*\| {area[1]} \|)[^|]*\|[^|]*\|",
                          lambda m: f"{m.group(1)} {float(done):.0f}% | {area[10]} |", text, flags=re.M)
        assert k == 1, f"docs/bc.md has no Status row for {area[0]}"
    points, share = re.search(r"\*\*([\d.]+)/\d+ = ([\d.]+)%\*\*", five.splitlines()[-1]).groups()
    text, k = re.subn(r"^(\| \*\*Total\*\* \(weighted.*?\*\*)[\d.]+ = [\d.]+%", rf"\g<1>{points} = {share}%", text, flags=re.M)
    assert k == 1, "docs/bc.md has no Total row"
    return text


def rewrite(path, change):
    with open(path, encoding="utf-8", newline="") as f:
        raw = f.read()
    out = change(raw.replace("\r\n", "\n"))
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(out.replace("\n", "\r\n") if "\r\n" in raw else out)
    return out


def main():
    with open(DOC, encoding="utf-8") as f:
        text = f.read()
    two, five, share, area = figures(text)
    print(two, five, f"by feature {share:.1%}, by area {area:.1%}", sep="\n\n")
    if "--write" in sys.argv:
        audit = rewrite(DOC, written)
        rewrite(STATUS, lambda text: status(text, audit))


if __name__ == "__main__":
    main()
