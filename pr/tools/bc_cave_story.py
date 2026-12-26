"""How a cave game of Beyond Chaos (bc_caves.py) starts and ends: read from BC's output, told in the Pixel Remaster's
scripts.

BC (ancient.manage_ancient) starts a new game on the Falcon's deck with 4 to 12 of the 14 characters, three espers and
nothing else; the wheel asks for three parties and lands them in Kefka's Tower. Past the last room the lineup for Kefka
follows, in racecave three battles by parties of BC's choice first.
"""
import kitpath  # noqa: F401

MODES = ("ancientcave", "speedcave", "racecave")
START, PILOT = 0xADD1E, 0xC2110                    # the start of the game; who stands on the deck
LEADERS, FINALE = 0xB4E35, 0xA057D                 # racecave: the three who lead; what follows the last room
LEAVING = 0x24861                                  # the battle's end: does someone run away
CLASSES, RECORD, LEVELS = 0x2D7CA0, 22, (0, 2, 5, -3)          # the characters' table; bits 2-3 of its byte 15: the
CLASS_LEVEL = 0x15                                             # level one starts at, above the party's average
FORMATION_RULES = 0x0F5900                         # four bytes a formation; the last one's bits 4-7 its song
OPS = {0x7F: 3, 0x37: 3, 0x43: 3, 0x40: 3, 0x3F: 3, 0xB2: 4}                                        # bytes an op takes, else 2


def ops(data, at, end, limit=400):
    """The event's instructions from `at` on, up to the byte `end`."""
    stop = at + limit
    while data[at] != end and at < stop:
        n = OPS.get(data[at], 2)
        yield bytes(data[at:at + n])
        at += n


def cast(data):
    """{n: the character (SNES id) BC gives name and place n of a cave game}: 14 of its own and two guests (7F n who)."""
    return {o[1]: o[2] for o in ops(data, START, 0xFE) if o[0] == 0x7F}


def start(data):
    """Who and what a cave game starts with: starters (places in the cast, in order), pilot, espers, runaway (who may leave
    after a battle), odds (of 256, of his leaving), levels {place: the level he starts at}."""
    script, who = list(ops(data, START, 0xFE)), cast(data)
    starters = sorted({o[1] & 15 for o in script if o[0] == 0xD4 and o[1] >= 0xF0})
    # everyone is made in the order of the places, at the average level of the party so far made (0 before the last of
    # the starters is, 1 after) and what his record adds to it
    levels = {n: max(1, (n > starters[-1]) + LEVELS[data[CLASSES + RECORD * c + CLASS_LEVEL] >> 2 & 3]) for n, c in who.items()}
    return {"starters": starters, "pilot": data[PILOT + 4], "espers": [o[1] - 0x36 for o in script if o[0] == 0x86],
            "runaway": data[LEAVING + 1], "odds": data[LEAVING + 9], "levels": levels}


def leaders(data):
    """racecave: the character who leads each of the three parties, always."""
    return [o[1] for o in list(ops(data, LEADERS, 0x47))[:3]]


def finale(data):
    """racecave: {"parties": {1-3: who fights in it, in order}, "locked": who can't be moved, "fights": [(event battle
    pack, background)], one for each party}, before Kefka."""
    script = list(ops(data, FINALE + 6, 0x99))
    parties = {k: [o[1] for o in script if o[0] == 0x3F and o[2] == k] for k in (1, 2, 3)}
    at = FINALE + 6 + sum(map(len, script))
    locked = int.from_bytes(data[at + 2:at + 4], "little")
    fights = []
    for k in range(3):
        b = data[at + 4 + 9 * k:][:9]
        assert (b[0], b[1], b[2], b[5]) == (0x46, k + 1, 0x4D, 0xB2), "BC's last fights changed"
        fights.append((b[3], b[4] & 0x3F))
    return {"parties": parties, "locked": [c for c in range(16) if locked >> c & 1], "fights": fights}


# --- the Pixel Remaster's side ------------------------------------------------------------------------------------------
# Handlers of tools/bc_events.py (its Ctx: one seed's scripts, map files, tables and lines). New Game goes from the
# opening's first script straight to the Falcon's deck (map 268: SNES map 11). There: no way below, a save point and a man
# who changes the party, as BC puts them, and the wheel, which goes to the game's own menu for three parties, their jump and
# landing in Kefka's Tower. Leaving the tower, or a Warp out of it, leads back to the deck with the pilot, as in BC.
BLACK = [0, 0, 0, 255]
EQ = "＝"
OPENING = "sc_e_0001"
DECK, DECK_AT = ("map_20390", "Map_20390", "Map_20390"), (268, 2)       # its point 2 is BC's own place on it, (16, 8)
SAVE_AT, MATE_AT, MATE_LOOK = (20, 8), (16, 6), 23                      # BC's save point and party changer (SNES sprite)
WHEEL, MENU, LANDING, LEFT = "sc_e_FAoutboard", "sc_e_0966_3_1", "sc_e_0966_4", "sc_reset_rubble_tower"
MENU_AT = (584, 1)
MATE, MATE_ID = "sc_bc_cave_party", 9218
GUIDE = "sc_bc_guide_deck"             # the seed's guide, shown on the deck (bc_guide.GUIDE_COPIES writes it, BcGuide.cs)
CHANGE_PARTY = "sc_e_0262"             # one of the game's own: "Change party members?", its menu, and onto the map again
SUMMIT, LINEUP, ENDING = "sc_e_1002_1", "sc_e_1002_5", "sc_e_1006"
SUMMIT_AT = (571, 1)
LAST = "sc_bc_cave_last_{}"            # racecave: after its first, second and third last fight
LAST_ROOM = ("map_30871", "Map_30871", "Map_30871_29")
THREE_PARTIES = "パーティ編成：３パーティ"
RUNS = ("sc_b_0239", "sc_b_2006", "sc_b_2008")                          # the battles after which Shadow may leave
RACE_BOSSES = {0xC18A4: ("sc_e_0972", 485), 0xC184B: ("sc_e_0992", 447), 0xC16DD: ("sc_e_0996", 469),
               0xC171D: ("sc_e_0997", 470), 0xC1756: ("sc_e_0994", 471)}       # the PR's script and party of each
_REL = "{0}/Assets/GameAssets/Serial/Res/Map/{1}/{2}/{3}"


def register(scripts, map_files, new_scripts, handlers):
    """This module's part of bc_events' lists: the files a cave seed changes and what makes them."""
    for mode in MODES:
        scripts[f"mode:{mode}"] = [OPENING, WHEEL, MENU, LANDING, LEFT, SUMMIT, LINEUP, *RUNS,
                                   *(n for n, _ in RACE_BOSSES.values())]
        handlers[f"mode:{mode}"] = story
    map_files["caves"] = [(*DECK, "entity_default.json")]
    new_scripts[MATE] = new_scripts[GUIDE] = DECK
    new_scripts.update({LAST.format(k): LAST_ROOM for k in (1, 2, 3)})


def story(ctx):
    race = ctx.mode == "racecave"
    s, who = start(ctx.rom), _statuses(ctx.rom)
    begin(ctx, s, who)
    deck(ctx)
    take_off(ctx, s, who, [who[n] for n in leaders(ctx.rom)] if race else None)
    runs_away(ctx, who[s["runaway"]])
    end = finale(ctx.rom) if race else None
    ends(ctx, s, who, end)
    out = {"cast": {str(n): w for n, w in who.items()}, "levels": {str(who[n]): lv for n, lv in s["levels"].items()},
           "starters": [who[n] for n in s["starters"]], "pilot": who[s["pilot"]], "espers": s["espers"],
           "runaway": who[s["runaway"]], "odds": s["odds"]}
    if race:
        out["leaders"] = [who[n] for n in leaders(ctx.rom)]
        out["last"] = {str(k): [who[n] for n in v] for k, v in end["parties"].items()}
    ctx.log(f"{ctx.mode}: {len(s['starters'])} start, {who[s['pilot']]} at the wheel, espers {s['espers']}, "
            f"{out['runaway']} may run away ({s['odds']} in 256)")
    return out


def _flag(on, cat, i):
    from pr_script import op
    return op("SetFlag" if on else "ResetFlag", i=[i], s=[cat])


def begin(ctx, s, who):
    """New Game: the opening's party out, the world after its end, BC's starters and espers, and onto the deck."""
    import bc_cave_people as CP
    import bc_events as E
    import idmap
    import pr_script as PS
    from pr_script import op
    E.names_known(ctx)
    sc = ctx.script(OPENING)
    ms = sc["Mnemonics"]
    assert ms[1]["mnemonic"] == "SysCall" and ms[2]["mnemonic"] == "Branch" and ms[2]["operands"]["iValues"][:2] == [7, 1], \
        "the opening changed"
    ops = [op("Branch", i=[7, 1, "@vanilla"], s=["MapLocalVariable", EQ, "imm"])]      # the title's demo
    ops += [op("SysCall", s=["BC:gone 1"])] + [op("SysCall", s=[E.LEAVE + n]) for n in E.OPENING_PARTY[1:]]     # no gear stays
    ops += [_flag(True, *f) for f in E.wor_flags() + E.FALCON_STORY] + [_flag(False, *f) for f in E.FALCON_STORY_OFF]
    for n in s["starters"]:                # one by one to the reserve, so that there is always room; the pilot stays
        if n != s["pilot"]:
            ops += [op("SysCall", s=[f"BC:come {who[n]} {s['levels'][n]}"]), op("SysCall", s=[f"BC:reserve {who[n]}"])]
        if n != s["runaway"]:
            ops.append(_flag(True, CP.GONE, CP.FRIENDS + n))              # nobody waits for himself in a rest stop
    ops.append(op("SysCall", s=[f"BC:come {who[s['pilot']]} {s['levels'][s['pilot']]}"]))
    for e in s["espers"]:
        ops += [op("GetItem", i=[idmap.esper_content(e), 1]), _flag(True, CP.GONE, CP.ESPERS + e)]
    ops += [op("ChangeGpsData", i=[2]), op("ChangeMap", i=[*DECK_AT, 0, 0, 1, 0]), op("Exit")]
    PS.hook(sc, 2, "bc_cave", ops)


def deck(ctx):
    """The Falcon's deck as BC leaves it: no doors, a save point, someone to change the party with."""
    import copy

    import bc_cave_people as CP
    import pr_script as PS
    import snes_event_common as SE
    from prkit import room_walk as W
    doc = ctx.map_file(_REL.format(*DECK, "entity_default.json"))
    layers = W.object_layers(doc)
    for lay in layers:                     # the ladder below and its sign on the small map
        lay["objects"] = [o for o in lay["objects"] if W.props(o).get("object_type") not in (3, 18)]
    ground = next(lay for lay in layers if any(W.props(o).get("object_type") == 0 for o in lay["objects"]))
    free = max(o["id"] for lay in layers for o in lay["objects"]) + 1
    ground["objects"] += [*save_point(SAVE_AT, free, free + 60),
                          SE.npc_object(*MATE_AT, free + 62, CP.LOOKS[MATE_LOOK], 4, MATE_ID, "person")]
    talk = copy.deepcopy(PS.load(CHANGE_PARTY))
    ms = talk["Mnemonics"]
    assert ms[1]["mnemonic"] == "Msg" and ms[4]["operands"]["iValues"][:3] == [0, 1, 14] and \
        ms[13]["mnemonic"] == "ChangeMap" and ms[13]["operands"]["iValues"][:2] == [17, 3], "the game's party changer changed"
    ms[1] = PS.op("Nop")                   # "I told Terra I'd keep her safe..."
    ms[13]["operands"]["iValues"][:2] = DECK_AT
    talk["Name"], talk["Title"] = MATE, {"main": "Beyond Chaos: who walks the Falcon's deck", "sub": ""}
    ctx.set_script(MATE, talk)
    ctx.script(GUIDE)
    ctx.table("script").rows[MATE_ID] = {"id": str(MATE_ID), "script_name": MATE}


def save_point(at, oid, entity):
    """The two objects of a save point: the place and its light, as the game's (Map_20011_2)."""
    import copy
    import json
    import os

    import prdata as P
    from prkit import room_walk as W
    with open(os.path.join(P.VANILLA, *_REL.format("map_20011", "Map_20011", "Map_20011_2", "entity_default.json").split("/")),
              encoding="utf-8") as f:
        there = [o for lay in W.object_layers(json.load(f)) for o in lay["objects"]]
    place = next(o for o in there if W.props(o).get("object_type") == 9)
    light = next(o for o in there if o.get("name") == "savepoint" and o["x"] == place["x"])
    out = []
    for n, o in enumerate((place, light)):
        o = copy.deepcopy(o)
        o.update(id=oid + n, x=16 * at[0], y=16 * (at[1] + 1) + o["y"] - place["y"])
        for p in o["properties"]:
            if p["name"] == "entity_id" and n == 0:
                p["value"] = entity
        out.append(o)
    return out


def take_off(ctx, s, who, lead):
    """The wheel: straight to the menu for three parties (racecave: each with its leader, for good), then the game's own
    jump; the landing without the word on the Warring Triad; and back on the deck, the pilot alone."""
    import pr_script as PS
    from pr_script import op
    sc = ctx.script(WHEEL)
    ms = sc["Mnemonics"]
    assert [ms[i]["label"] for i in (4, 7, 12)] == ["通常時", "発進する", "何もしない"] and ms[5]["mnemonic"] == "Select" and \
        ms[8]["mnemonic"] == "Call", "the Falcon's wheel changed"
    turn = ms[8]["operands"]["iValues"][0]
    PS.hook(sc, 2, "bc_cave", [
        op("Select", s=ms[5]["operands"]["sValues"][:2]), op("Branch", i=[0, 1, "@stay"], s=["MessageSelection", EQ, "imm"]),
        op("Call", i=[turn]), op("FadeOut", i=BLACK, r=[0.7]), op("ChangeMap", i=[*MENU_AT, 0, 0, 1], s=[MENU]),
        PS.label("stay"), op("Exit")])
    sc = ctx.script(MENU)
    ms = sc["Mnemonics"]
    assert ms[6]["mnemonic"] == "OrganizePartySlot" and ms[7]["operands"]["sValues"][0] == THREE_PARTIES, \
        "the menu before Kefka's Tower changed"
    ms[6] = op("Nop")
    if lead:
        ms[7] = op("Nop")
    PS.hook(sc, 6, "bc_cave", guests_out(who) + (three_parties([[w] for w in lead]) if lead else []))
    sc = ctx.script(LANDING)
    ms = sc["Mnemonics"]
    assert ms[21]["operands"]["sValues"][0] == "E0966_01_542_a_01" and ms[26]["mnemonic"] == "ShowMapTitle", "the landing changed"
    ms[21], ms[26] = op("Nop"), op("Nop")                                  # BC's first rooms have no name
    sc = ctx.script(LEFT)
    ms = sc["Mnemonics"]
    assert ms[18]["mnemonic"] == "OrganizePartySlot" and ms[18]["operands"]["iValues"][:2] == [1, 10], "leaving the tower changed"
    ms[18] = op("SysCall", s=[f"BC:pilot {who[s['pilot']]}"])


def guests_out(who):
    """The two guests leave, and can be found again."""
    import bc_cave_people as CP
    from pr_script import op
    return [op("SysCall", s=[f"BC:guests {who[14]} {who[15]}"]), *(_flag(False, CP.GONE, CP.FRIENDS + n) for n in (14, 15))]


def three_parties(teams, levels=None, out=()):
    """The menu for three parties: these characters ([[status], ...]) stand in theirs for good, nobody else in any; those
    of `out` can't be chosen. With levels ({status: level}) who isn't there comes at his."""
    from pr_script import op
    lv = levels or {}
    absent = " " + ",".join(map(str, out)) if out else ""
    return [op("SysCall", s=["BC:teams " + "|".join(",".join(f"{w}:{lv.get(w, 1)}" for w in t) for t in teams)]),
            op("SysCall", s=["KIT:party_menu " + "|".join(",".join(map(str, t)) for t in teams) + absent])]


def change_parties(data):
    """Of a cave: the instructions that let one change the three parties in a rest stop (racecave: BC's leaders again, the
    guests gone), and the one who came in walks on."""
    from pr_script import label, op
    who = _statuses(data)

    def ops(s):
        out = [*guests_out(who), op("ColorFade", i=BLACK), op("HideMob"), *three_parties([[who[n]] for n in leaders(data)]),
               op("FadeOut", i=BLACK, r=[0.7]), op("RestoreMob"), op("ColorFade")]
        for k in (2, 3):
            out.append(op("Branch", i=[1, k, f"@party_{k}"], s=["MapLocalVariable", EQ, "imm"]))
        for k in (1, 2, 3):
            out += [label(f"party_{k}"), op("ChangePartySlot", i=[k, 1]), op("FadeIn", i=BLACK, r=[0.7]), op("Exit")]
        return out
    return ops


def runs_away(ctx, status):
    """After a battle: what the game's scripts do with Shadow, with him who may leave here (the draw is BcCaves.cs's)."""
    from pr_script import op
    for n in RUNS:
        ms = ctx.script(n)["Mnemonics"]
        acts = [o["operands"]["iValues"] for o in ms if o["mnemonic"] == "BattleAction" and o["operands"]["iValues"][2] in (5079, 5080, 5081)]
        gone = [k for k, o in enumerate(ms) if o["mnemonic"] == "SysCall" and o["operands"]["sValues"][0] == "バトルでシャドウ離脱"]
        assert [a[:2] + a[3:5] for a in acts] == [[1, 4, 1, 4]] * 3 and len(gone) == 1, f"{n} changed"
        for a in acts:
            a[1] = a[4] = status
        ms[gone[0]] = op("SysCall", label=ms[gone[0]].get("label", ""), s=[f"BC:runs {status}"])


def _statuses(data):
    """{place in the cast: the PR's status id}"""
    import bc_cave_people as CP
    return {n: CP.pr_status(c) for n, c in cast(data).items()}


def ends(ctx, s, who, race):
    """Past the last room: BC goes straight to the lineup and Kefka; in racecave to three fights, one for each party, and
    the ending. PR: at the top of the tower who is there is noted for the last scenes, nothing said and nothing seen."""
    import pr_script as PS
    import room_people as RP
    from pr_script import op
    sc = ctx.script(SUMMIT)
    ms = sc["Mnemonics"]
    assert ms[13]["mnemonic"] == "FadeIn" and ms[84]["mnemonic"] == "ChangePartySlot" and \
        sorted(o["operands"]["iValues"][0] for o in ms[84:204] if o["mnemonic"] == "SetFlag") == list(range(48, 60)) and \
        ms[204]["mnemonic"] == "ChangePartySlot" and ms[242]["mnemonic"] == "FinishPuppet" and \
        ms[250]["operands"]["sValues"][0] == "sc_e_1002_2", "Kefka's room changed"
    for k in range(84, 204):
        if ms[k]["mnemonic"] == "Msg":
            ms[k] = op("Nop", label=ms[k].get("label", ""))
    ops = guests_out(who)
    if race:
        out = [who[n] for n in race["locked"] if not any(n in v for v in race["parties"].values())]
        ops += three_parties([[who[n] for n in race["parties"][k]] for k in (1, 2, 3)],
                             {who[n]: lv for n, lv in s["levels"].items()}, out)
    lineup = [op("ChangeMap", i=[*SUMMIT_AT, 0, 0, 1], s=[LINEUP]), op("Exit")]
    if race:
        fought = boss_parties(ctx, {k: (pack, LAST_ROOM[2], bg) for k, (pack, bg) in enumerate(race["fights"], 1)} |
                              {n: (ctx.rom[at], PS.rel(n).split("/")[-2], None) for at, (n, _) in RACE_BOSSES.items()})
        turns = [[op("ChangePartySlot", i=[k, 1]), op("EncountBoss", i=[fought[k]], s=[LAST.format(k)]), op("Exit")]
                 for k in (1, 2, 3)] + [[op("ChangePartySlot", i=[1, 1]), op("ChangeScript", s=[ENDING]), op("Exit")]]
        lineup = turns[0]
        for k in (1, 2, 3):                                                # a lost fight is the end of the game by itself
            ctx.set_script(LAST.format(k), RP.script(LAST.format(k), [PS.label("Main"), *turns[k]]))
        for n, party in RACE_BOSSES.values():
            found = [o for o in ctx.script(n)["Mnemonics"] if o["mnemonic"] == "EncountBoss" and o["operands"]["iValues"][0] == party]
            assert len(found) == 1, f"{n} changed"
            found[0]["operands"]["iValues"][0] = fought[n]
    PS.hook(sc, 250, "bc_cave_end", lineup)
    PS.hook(sc, 204, "bc_cave_here", [op("ChangePartySlot", i=[1]), op("Jump", i=[242])])            # a jump goes on after its target
    PS.hook(sc, 13, "bc_cave_cut", ops + [op("Jump", i=[83])])
    sc = ctx.script(LINEUP)
    ms = sc["Mnemonics"]
    assert ms[52]["mnemonic"] == "Msg" and ms[53]["mnemonic"] == "Branch" and ms[53]["operands"]["iValues"][:3] == [100, 1, 63] \
        and ms[62]["operands"]["sValues"][0] == "sc_e_1003", "the final lineup changed"
    ms[52], ms[53] = op("Nop"), op("Jump", i=[63])                         # nobody comes from Mobliz


def boss_parties(ctx, wanted):
    """{key: the PR party} for {key: (BC's event battle pack, the PR room it is fought in, the SNES background or None: that
    of the game's own fight there)}, put into the seed's monster_party.csv."""
    import os

    import bc_live as L
    import ff6snes as S
    import port_encounters as E
    import port_monster_ext as X
    import prdata as P
    import seed_info
    name = os.path.join(ctx.out, "bc_out.bin")                              # never a file (ff6snes.MEMORY)
    S.MEMORY[os.path.abspath(name)] = ctx.rom
    van, mod, looks = S.Rom(P.VANILLA_ROM), S.Rom(name), X.Looks()
    parties = seed_info.box_parties(van, mod, {k: w[0] for k, w in wanted.items()}, {k: w[1] for k, w in wanted.items()},
                                    ctx.out, ctx.log, make_missing=True)
    path = os.path.join(ctx.out, *L.MASTER_PATH.split("/"), "monster_party.csv")
    with open(path, encoding="utf-8", newline="") as f:
        table = P.Table("monster_party", f.read())
    game, own = P.Table("monster_party").rows, {n: p for n, p in RACE_BOSSES.values()}
    out = {}
    for key, (pack, _, background) in wanted.items():
        f = seed_info.pack_formation(mod, pack)
        look = {"battle_background_asset_id": game[own[key]]["battle_background_asset_id"] if background is None else
                looks.bg.get(background, looks.default_bg),
                "battle_bgm_asset_id": looks.music.get(mod.data[FORMATION_RULES + 4 * f + 3] >> 4, looks.default_music)}
        look = {c: str(v) for c, v in look.items()}
        row = table.rows[parties[key]]
        if any(row[c] != v for c, v in look.items()):
            new = E.next_party_id(f, table.rows, game)
            table.rows[new] = dict(row, id=str(new), **look)
            parties[key] = new
        out[key] = parties[key]
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(table.to_csv(table.rows.keys()))
    return out
