"""Beyond Chaos's Divergent Paths (`thescenarionottaken`) as a seed's scenes: the handler of tools/bc_events.py.

The scenario tells the game's own scenes with other people, so the remaster's scripts are recast in place (the kit's
scene_recast.py) and keep their staging: Edgar has Shadow's part beside Sabin, Terra and Banon have Sabin's and Cyan's
beside Gau, Celes and Locke come to Narshe's gate for Terra, Edgar and Banon. What the game has no scene for (Shadow's
offer in the passage, the fall from the raft, the merchant, the meeting at Arvis's) is staged here.

BC's words are read from its output when a seed is made (bc_divergent.turns); this file holds none but the few lines BC
borrows from elsewhere in the SNES game, which are said in our own words (OWN).

Three ways lead to Narshe, in any order; each ends with one flag, and the last of them meets the others:
  Terra and Banon   69   raft, Baren Falls, the Veldt (Gau), Crescent Mountain, the Serpent Trench, Nikeah
  Sabin and Edgar   135  the Imperial camp, Doma (Cyan), the Phantom Forest and Train, Nikeah, the ferry
  Locke             64   South Figaro (Celes; Shadow if they like), the cave, Narshe's gate, Arvis's house
"""
import os
import re

import bc_divergent as D
import bc_divergent_world as WM
import bc_events as E
import event_bindings as EB
import pr_script as S
import room_people as RP
import scene_recast as R
import snes_event_common as SE
from pr_script import label, op

TERRA, LOCKE, CYAN, SHADOW, EDGAR, SABIN, CELES, GAU, BANON = 1, 2, 3, 4, 5, 6, 7, 12, 15
LEADER, SECOND = -1001, -1002
EQ, F1, OWN_FLAGS = "＝", "ScenarioFlag1", "ScenarioFlag4"
TERRA_IN, LOCKE_IN, SABIN_IN = 69, 64, 135          # ScenarioFlag1: this way has reached Narshe
LOCKE_ON, CELES_FREE = 51, 62                         # his way has begun; she has got out of the cellar with him
TUNNEL_ARMOR, SHADOW_ASKED = 20, 21                 # ours: the cave's guard is beaten; Shadow has made his offer
UP, RIGHT, DOWN, LEFT = range(4)
BLACK = [0, 0, 0, 255]
_REL = "{0}/Assets/GameAssets/Serial/Res/Map/{1}/{2}/{3}"

# our own scripts (their rows in the game's script table) and the layers of people of our own, by room
CAFE, PASSAGE = (("map_20071", "Map_20071", "Map_20071_" + n) for n in ("4", "14"))
FALLS_ROOM, SHORE_ROOM = (("map_30" + n, "Map_30" + n, "Map_30" + n) for n in ("470", "460"))
OWN_ROOMS = {"sc_bc_dv_falls": FALLS_ROOM, "sc_bc_dv_cafe": CAFE, "sc_bc_dv_shadow": PASSAGE, "sc_bc_dv_merchant": SHORE_ROOM}
OWN_IDS = {"sc_bc_dv_cafe": 9230, "sc_bc_dv_shadow": 9231, "sc_bc_dv_merchant": 9232}
OWN_LAYERS = {"ev_bc_dv_cafe": CAFE, "ev_bc_dv_passage": PASSAGE, "ev_bc_dv_merchant": SHORE_ROOM}
FLOOR = {CAFE: "GroundObject", PASSAGE: "UpperObject", SHORE_ROOM: "UpperObject"}     # where one walks in that room

# --- who plays whom -----------------------------------------------------------------------------------------------------
# Sabin's way: Edgar is with him from the raft on, in the part Shadow may have in the game
SABINS_WAY = ("sc_e_0110_1", "sc_e_0120", "sc_e_0122", "sc_e_0123", "sc_e_0125_1", "sc_e_0127_1", "sc_e_0128_1",
              "sc_e_0133", "sc_e_0150", "sc_e_0160", "sc_e_0161", "sc_e_0161_1", "sc_e_0163", "sc_e_0185_2", "sc_e_0188",
              "sc_e_0197", "sc_e_0206", "sc_e_0214_3", "sc_e_0214_4", "sc_e_0215")
# Terra's way: Banon speaks and acts for Sabin, Terra for Cyan
TERRAS_WAY = ("sc_e_0242", "sc_e_0243", "sc_e_0244", "sc_e_0245", "sc_e_0246", "sc_e_0246_1")
BANON_POSES = {"RideL": "WalkL", "RideR": "WalkR", "DyingR": "Dying", "Float": "Fall"}      # what his sprite lacks

# --- what is said -------------------------------------------------------------------------------------------------------
# {scripts: [(BC's line, the game's lines it stands for)]}; more turns than that: lines of our own after the last one
LINES = {
    ("sc_e_0057",): [(280, ["E0057_00_071_a_09"]), (285, ["E0057_00_071_a_14"])],
    ("sc_e_0062_1", "sc_e_0062_2"): [(331, ["E0062_01_067_a_41", "E0062_01_067_a_42", "E0062_01_067_a_43"]),
                                     (332, ["E0062_01_067_a_44"]), (333, ["E0062_01_067_a_45"])],
    ("sc_e_0062_2",): [(337, ["E0062_01_067_a_03"]), (351, ["E0062_01_067_a_25", "E0062_01_067_a_26"])],
    ("sc_e_0063",): [(358, ["E0063_00_345_a_01"]), (361, ["E0063_00_345_a_03"])],
    ("sc_e_0065_1",): [(369, ["E0065_02_347_a_01"])],
    ("sc_e_0086_1",): [(405, ["E0085_02_329_a_01"])],
    ("sc_e_0088",): [(416, ["E0088_00_003_a_01"]), (417, ["E0088_00_003_a_02"]),
                     (419, ["E0088_00_003_a_04", "E0088_00_003_a_05"]),
                     (420, ["E0088_00_003_a_06", "E0088_00_003_a_07", "E0088_00_003_a_08"])],
    ("sc_e_0089",): [(426, ["E0089_00_003_a_01"]), (427, ["E0089_00_003_a_02"])],
    ("sc_e_0090",): [(428, ["E0090_00_320_a_01", "E0090_00_320_a_02", "E0090_00_320_a_03"])],
    ("sc_e_0093",): [(421, ["E0093_00_017_a_01"]), (422, ["E0093_00_017_a_02", "E0093_00_017_a_03"]),
                     (423, ["E0093_00_017_a_05", "E0093_00_017_a_04"]),
                     (424, ["E0093_00_017_a_06", "E0093_00_017_a_07", "E0093_00_017_a_08"])],
    ("sc_e_0099",): [(486, ["E0099_00_350_a_19"]), (482, ["E0099_00_350_a_01"])],
    ("sc_e_0114",): [(508, ["E0114_00_350_a_20"])],
    ("sc_e_0115",): [(520, ["E0115_00_350_a_12"])],
    ("sc_e_0128_1",): [(577, ["E0128_01_350_a_01"]), (581, ["E0128_01_350_a_02"]),
                       (594, ["E0128_01_350_a_06", "E0128_01_350_a_07"]), (595, ["E0128_01_350_a_08"]),
                       (596, ["E0128_01_350_a_09"]), (597, ["E0128_01_350_a_10"]),
                       (598, ["E0128_01_350_a_11", "E0128_01_350_a_12"]), (583, ["E0128_01_350_a_13"]),
                       (584, ["E0128_01_350_a_14"])],
    ("sc_e_0133",): [(590, ["E0132_00_350_a_02", "E0132_00_350_a_03"]), (591, ["E0132_00_350_a_04"])],
    ("sc_e_0160",): [(676, ["E0160_00_355_a_01", "E0160_00_355_a_02"])],
    ("sc_e_0161_1",): [(679, ["E0161_01_357_a_01"]), (680, ["E0161_01_357_a_02"])],
    ("sc_e_0163",): [(713, ["E0163_00_357_a_05", "E0163_00_357_a_06"]), (714, ["E0163_00_357_a_07"])],
    ("sc_e_0165", "sc_e_0170", "sc_e_0175", "sc_e_0178", "sc_e_0192", "sc_e_0200"): [
        (716, ["E0165_00_358_a_01", "E0165_00_358_a_02"]), (717, ["E0165_00_358_a_03"])],
    ("sc_e_0172",): [(667, ["E0172_00_359_a_01"]), (668, ["E0172_00_359_a_02"]), (670, ["E0172_00_359_a_03"]),
                     (673, ["E0172_00_359_a_07"]), (674, ["E0172_00_359_a_08"]), (675, ["E0172_00_359_a_09"])],
    ("sc_e_0173",): [(665, ["E0173_00_359_a_01", "E0173_00_359_a_02"])],
    ("sc_e_0187",): [(694, ["E0187_00_356_a_02", "E0187_00_356_a_03"]), (695, ["E0187_00_356_a_04"])],
    ("sc_e_0196",): [(654, ["E0196_00_363_a_03"]), (655, ["E0196_00_363_a_04"]), (660, ["E0196_00_363_a_05"])],
    ("sc_e_0197",): [(650, ["E0197_00_363_a_04"]), (660, ["E0197_00_363_a_07"])],
    ("sc_e_0202",): [(699, ["E0202_00_365_a_02"])],
    ("sc_e_0207_1",): [(705, ["E0207_00_371_a_01"])],
    ("sc_e_0214_4",): [(730, ["E0214_03_372_a_02"]), (726, ["E0214_03_372_a_05"])],
    ("sc_e_0218_2",): [(743, ["E0218_02_376_a_02"])],
    ("sc_e_0242",): [(786, ["E0242_00_378_a_01"]), (787, ["E0242_00_378_a_02"]),
                     (789, ["E0242_00_378_a_04", "E0242_00_378_a_05"])],
    ("sc_e_0243",): [(790, ["E0243_00_378_a_01"])],
    ("sc_e_0244",): [(792, ["E0244_00_378_a_02"])],
    ("sc_e_0245",): [(793, ["E0245_00_378_a_01"]), (795, ["E0245_00_378_a_03"]), (797, ["E0245_00_378_a_04"]),
                     (798, ["E0245_00_378_a_05"]), (800, ["E0245_00_378_a_07"])],
    ("sc_e_0246",): [(801, ["E0246_00_378_a_01"]),
                     (783, ["E0246_00_378_a_02", "E0246_00_378_a_03", "E0246_00_378_a_04"]), (784, ["E0246_00_378_a_05"]),
                     (785, ["E0246_00_378_a_06"]), (802, ["E0246_01_377_a_04"])],
    ("sc_e_0246_1",): [(796, ["E0246_01_377_a_01", "E0246_01_377_a_02", "E0246_01_377_a_03"]),
                       (802, ["E0246_01_377_a_04"])],
    ("sc_e_0248", "sc_e_0271", "sc_e_0663"): [(810, ["E0248_00_095_a_01"])],
    ("sc_e_0248_2",): [(827, ["E0248_01_586_a_01"]), (829, ["E0248_01_586_a_03"]), (830, ["E0248_01_586_a_04"])],
    ("sc_e_0664",): [(812, ["E0664_00_065_a_01"])],
}
# what stands in a corner of its own: the words of people one meets, a sign (said whole, whoever speaks)
WORDS = {750: "N003_C00_084_03_01", 757: "N007_C00_084_09_01", 805: "N003_C00_092_04_01", 808: "N005_C02_092_01_01",
         809: "N005_C02_092_01_02", 706: "N999_C12_371_01_01", 734: "N000_C04_372_01_01"}
TOLD = {360: "E0087_00_999_a_01", 367: "E0065_02_999_a_01", 433: "E0094_00_999_a_01"}     # white on black: a way begins
# our own words for the lines BC takes from elsewhere in the SNES game
OWN = {"BC_DV_OWN_00": ("(SHADOW)", "I've stayed long enough. We part here."), "BC_DV_OWN_01": ("(SHADOW)", "..."),
       "BC_DV_OWN_02": ("(ROCK)", "Not yet. There's more to find out\\nback in South Figaro.")}


# the fights' own scenes: the end of the raft's, Gau's first meeting (it has a line of its own for each of BC's, but the
# first one of its two after the race), and what he can do. {line of BC's battle events: the game's}
FIGHT_LINES = {54: "E0065_01_347_b_32", 55: "E0065_01_347_b_33", 56: "E0065_01_347_b_34",
               **{n: f"E0239_00_001_b_{k:02d}" for k, n in enumerate(
                   (58, 76, 59, 60, 61, 62, 63, 248, 64, 65, 66, 77, None, 67, 68, 69, 70, 71, 72, 73, 74, None, 158, 159, 160,
                    None, 162, 163, 164, 78, None, 166, 167, 168, 169, None, 171, 172, None, 174, 175, 176, 177), 4) if n},
               **{n: f"E0239_01_999_a_{k:02d}" for k, n in enumerate((183, 178, 179, 180, None, 182, 157), 1) if n}}


def told(ctx, n):
    """BC's line n: [(who, what)], one for each time somebody speaks; and its options."""
    said, options = D.turns(E.bc_dialogue(ctx.rom, n))
    out = []
    for who, what in said:
        out.append((who or (out[-1][0] if out else ""), what))
    return out, options


def say(ctx, n, keys, names=()):
    """BC's line n in place of the lines `keys`: their words and name boxes; what is over becomes lines of our own behind
    them in the scripts `names`. -> the keys it takes."""
    said, _ = told(ctx, n)
    k = 0
    while len(said) > len(keys) and k + 1 < len(said):          # one who goes on speaking does it in the same line
        if said[k][0] == said[k + 1][0]:
            said[k:k + 2] = [(said[k][0], said[k][1] + "<P>\\n" + said[k + 1][1])]
        else:
            k += 1
    new = keys[:len(said)] + [D.KEY.format(n, k) for k in range(len(keys), len(said))]
    for key, (who, what) in zip(new, said):
        ctx.story[key] = what
        if who or key.startswith("BC_"):
            ctx.speakers[key] = who
    for name in names if new != keys else ():                   # (the same keys: the scene stays as it is, and unopened)
        R.lines(ctx.script(name), keys, new)
    return new


def ours(ctx, n):
    """BC's line n as lines of our own: the instructions that say it."""
    said, _ = told(ctx, n)
    out = []
    for k, (who, what) in enumerate(said):
        key = D.KEY.format(n, k)
        ctx.story[key], ctx.speakers[key] = what, who
        out.append(op("Msg", i=[0, 2], s=[key]))
    return out


def wrapped(text, width=40):
    """White on black: each row of the text is centred by itself."""
    rows, row = [], ""
    for word in text.split():
        if row and len(row) + 1 + len(word) > width:
            rows.append(row)
            row = word
        else:
            row = f"{row} {word}".strip()
    return "\\n".join("<CT>" + r for r in [*rows, row])


def words(ctx):
    """Everything that is said, but for the scenes that are staged here."""
    for names, lines in LINES.items():
        for n, keys in lines:
            say(ctx, n, keys, names)
    for n, key in WORDS.items():
        said, _ = told(ctx, n)
        many = len({who for who, _ in said}) > 1
        ctx.story[key] = "<P>\\n".join((f"{who}: " if many and who else "") + what for who, what in said)
        if said[0][0]:
            ctx.speakers[key] = "" if many else said[0][0]
    for n, key in TOLD.items():
        ctx.story[key] = "<P>\\n".join(wrapped(what) for _, what in told(ctx, n)[0])
    for key, (who, what) in OWN.items():
        ctx.story[key], ctx.speakers[key] = what, who
    # the first thing in the pots is the remaster's "A potion...", which a gift's new name goes into (bc_gifts)
    ctx.speakers["E0244_00_378_a_01"] = "Banon"


# --- small steps --------------------------------------------------------------------------------------------------------
def _flag(i, cat=F1, on=True):
    return op("SetFlag" if on else "ResetFlag", i=[i], s=[cat])


def _if(i, value, to, cat=F1):
    return op("Branch", i=[i, value, to], s=[cat, EQ, "imm"])


def _hook(script, place, scene, back="@vanilla"):
    """A piece of a scene of our own before the instruction at `place` (which `back` runs, or another place to go on at)."""
    return S.hook(script, place, scene.name, scene.ops(op("Jump", i=[back])))


def _there(status, to):
    """On to `to` when he isn't in the party."""
    return op("BranchByCharacter", i=[status, 1, 0, to])


HEALED = [op("RecoveryHP", i=[9999, 1, 1]), op("RecoveryMP", i=[9999, 1, 1, 1]), op("RemoveCondition")]


def _arrived(flag, others):
    """A way has reached Narshe: the next one, or the meeting when the `others` have."""
    return [_flag(flag), *(_if(f, 0, "@choose") for f in others), op("ChangeMap", i=[584, 1], s=["sc_e_0249"]), op("Exit"),
            label("choose"), op("SysCall", s=["メンバー加入：モグ（ナルシェSIM）"]),
            op("RecoveryHP", i=[0, 1, 1, 0, 29]), op("RecoveryMP", i=[0, 1, 1, 1, 29]),
            op("OrganizePartySlot", i=[1, 29, -2, -2, -2]), op("ChangePartySlot", i=[1, 1]),
            op("ChangeMap", i=[584, 1], s=["sc_e_1053"]), op("Exit")]


def _is(script, place, mnemonic, *values):
    """The scenes are known by their places: an update of the game that moves something stops the flag here."""
    m = script["Mnemonics"][place]
    if m["mnemonic"] != mnemonic or any(v not in m["operands"]["iValues"] and v not in m["operands"]["sValues"] for v in values):
        raise ValueError(f"{script['Name']}[{place}] isn't {mnemonic} {values} any more")
    return m


# --- the raft, and the room of the three ways ---------------------------------------------------------------------------
def raft(ctx):
    """Ultros throws Sabin and Edgar into the river; Terra and Banon are carried on, and over the falls."""
    sc = ctx.script("sc_e_0065_1")
    ms = sc["Mnemonics"]
    _is(sc, 4, "BranchByLeader", 6)
    R.drop(sc, 4)                                   # whoever leads: Terra is left on the raft
    fall = [R.slide(120, 28, 0.6, "Fall"), R.slide(123, 23, 1, "Fall"), R.slide(123, 16, 1.4, "Fall"), R.hide()]
    in_water, on_raft, falls, floats, camera, wood = (ms[k]["operands"]["iValues"][2] for k in (40, 41, 51, 52, 53, 54))
    R.act(sc, 5, {LEADER: [R.hide()], -SABIN: in_water, -EDGAR: [R.at(120, 30, "Fall")], -TERRA: on_raft}, "bc_dv_water")
    R.act(sc, 8, {-SABIN: falls, -EDGAR: fall, -TERRA: floats, 0: camera, 4: wood}, "bc_dv_apart")

    sc = ctx.script("sc_e_0087")                    # Terra's way begins: she and Banon
    ms = sc["Mnemonics"]
    _is(sc, 3, "HideMob", 59, 58, 60)["operands"]["iValues"][:3] = [59, 58, 0]
    R.without(sc, 60)
    _is(sc, 8, "OrganizePartySlot", 5, 15)["operands"]["iValues"][:5] = [1, TERRA, BANON, -2, -2]

    sc = ctx.script("sc_e_0094")                    # Sabin's: he and Edgar
    ms = sc["Mnemonics"]
    _is(sc, 3, "HideMob", 61)["operands"]["iValues"][:2] = [61, 60]
    walks, camera, block, gone = (ms[k]["operands"]["iValues"][2] for k in (25, 23, 24, 40))
    R.act(sc, 2, {0: camera, 230: block, 61: walks, 60: [R.wait(0.7), op("SetPos", i=[0, 0, 3, 1, 60], s=["Default"], kind=2)]},
          "bc_dv_two", wait=False)
    _is(sc, 8, "OrganizePartySlot", 6)["operands"]["iValues"][:5] = [1, SABIN, EDGAR, -2, -2]
    ms[9:12] = HEALED
    R.act(sc, 15, {61: gone, 60: gone}, "bc_dv_gone")

    sc = ctx.script("sc_e_0087_1")                  # no fights on this arm of the river: it is a talk, and a waterfall
    for place, n, on in ((9, 452, 10), (14, 453, 15), (19, 455, 20)):
        _is(sc, place, "Encount")
        S.hook(sc, place, f"bc_dv_river_{n}", [*ours(ctx, n), op("FadeOut", i=BLACK, r=[0.35]), op("Jump", i=[on])])
    m = _is(sc, 24, "ChangeMap", 1, 34)
    m["operands"]["iValues"][:2], m["operands"]["sValues"][0] = FALLS_AT, FALLS


FALLS, FALLS_AT = "sc_bc_dv_falls", [375, 1]
SLIP = "レイヤースクロール：バレンの滝"           # the game's own SysCalls: its layers rush by


def falls(ctx):
    """Over the falls (the game's own jump without the question), the fight in the water, and Gau, with Terra and Banon."""
    was = ctx.script("sc_e_0218")
    ms = was["Mnemonics"]
    _is(was, 9, "Call", 58), _is(was, 17, "Call", 71), _is(was, 26, "Encount", 80)

    def does(at):
        """What the game's jump has the puppet at SetPuppet `at` do."""
        out, k = [], ms[at]["operands"]["iValues"][2] + 1
        while ms[k]["mnemonic"] != "Exit":
            out.append(dict(ms[k], operands={n: list(v) for n, v in ms[k]["operands"].items()}))
            k += 1
        return out
    s = R.Scene("bc_dv_over")
    s.do(op("PlayEnvSe", i=[944, 1]), op("SysCall", s=["UI非表示"]))
    s.act({LEADER: [R.at(13, 13, "WalkB")], 0: [op("SetPos", i=[13, 13], kind=2)]})
    s.do(op("FadeIn", i=BLACK, r=[0.7]), op("Wait", r=[0.35]))
    s.act({LEADER: does(59), 0: does(60)}, wait=False)
    s.do(op("SysCall", s=[SLIP + "１"]), op("Wait", r=[0.96]), op("SysCall", s=[SLIP + "２"]), op("Wait", r=[1.12]),
         op("SysCall", s=[SLIP + "停止"]), op("FinishPuppet"), op("Wait", r=[0.7]))
    s.act({LEADER: does(72), 0: does(73)}, wait=False)
    s.do(op("SysCall", s=[SLIP + "２"]), op("Wait", r=[1.05]), op("FadeOut", i=BLACK, r=[0.7]), op("FinishPuppet"),
         op("SysCall", s=["全レイヤーのスクロールリセット"]), op("Wait", r=[0.7]), op("ColorFade", i=BLACK), *HEALED,
         op("Encount", i=[80], s=["sc_e_0218_1"]))
    sc = ctx.script(FALLS)
    S.hook(sc, 1, "bc_dv_falls", s.ops())
    R.own_poses(sc, was)
    # the others can stand there too, but the way down is Terra's: Gau's scene is hers
    S.hook(was, 2 + 1, "bc_dv_not_yet", [op("Exit")])

    sc = ctx.script("sc_map_30470")                 # nor does Shadow part from anybody there
    m = _is(sc, 8, "Branch", 124)
    sc["Mnemonics"][8] = op("Jump", i=[m["operands"]["iValues"][2]], label=m.get("label", ""))

    sc = ctx.script("sc_e_0218_2")
    _is(sc, 39, "SysCall", "メンバー離脱：ガウ")
    R.after(sc, 39, [op("Wait", r=[0.35]), *ours(ctx, 799)], "bc_dv_veldt")


# --- Terra's way ends at Nikeah's shore ---------------------------------------------------------------------------------
def shore(ctx):
    sc = ctx.script("sc_e_1502_3")
    _is(sc, 7, "ShowMapTitle")
    S.hook(sc, 7, "bc_dv_shore", [_there(BANON, "@vanilla"), op("Wait", r=[1.4]), op("StopBGM", r=[1.4]),
                                  op("FadeOut", i=BLACK, r=[1.4]), op("Wait", r=[0.7]), op("SysCall", s=["メンバー離脱：バナン"]),
                                  *_arrived(TERRA_IN, (LOCKE_IN, SABIN_IN))])


# --- Sabin's way --------------------------------------------------------------------------------------------------------
def sabins_way(ctx):
    for name in SABINS_WAY:
        R.people(ctx.script(name), {SHADOW: EDGAR})
    sc = ctx.script("sc_e_0197")                    # Interceptor eats elsewhere
    _is(sc, 19, "BranchByLeader", EDGAR, 33)["operands"]["iValues"][1] = 22
    sc = ctx.script("sc_e_0172")                    # it is Edgar who pulls the lever
    R.people(sc, {SABIN: EDGAR})
    R.puppet(sc, -1003, -SABIN)
    for name in ("sc_e_0202", "sc_e_0214_3"):
        R.puppet(ctx.script(name), -1003, -EDGAR)
    R.people(ctx.script("sc_e_0248_2"), {CYAN: EDGAR, GAU: CYAN})
    R.poses(ctx.script("sc_e_0214_4"), -EDGAR, {"Damade_R": "Damage"})         # (the game's own spelling)

    sc = ctx.script("sc_e_0099")                    # the camp: both of them hide and listen
    _is(sc, 2, "Call", 51), _is(sc, 3, "Branch", 28), _is(sc, 5, "Jump", 8), _is(sc, 53, "SetPuppet", 0, 61)
    R.drop(sc, 3, 5)
    crawl = [op("MoveTo", i=[1, 0, 2], s=["WalkB"], kind=2), op("MoveTo", i=[0, 0, 39, 0, 2], s=["WalkR"], kind=2)]
    R.act(sc, 2, {LEADER: 56, 0: 61, SECOND: [R.beside(LEADER, "WalkB"), *crawl, op("CueAnim", s=["Dying"], kind=2)]}, "bc_dv_hide")

    sc = ctx.script("sc_e_0128_1")                  # whose way was it?
    _is(sc, 41, "Msg")
    S.hook(sc, 41, "bc_dv_our_way", ours(ctx, 480))

    sc = ctx.script("sc_e_0196")                    # the dining car: he sits at Sabin's other side
    _is(sc, 10, "Call", 92), _is(sc, 37, "Call", 208)
    ms = sc["Mnemonics"]
    R.act(sc, 10, {-CYAN: ms[93]["operands"]["iValues"][2],
                   -EDGAR: [R.at(19, 9), R.go(LEFT, 1, pose="WalkR"), R.look(DOWN)]}, "bc_dv_table")
    R.act(sc, 37, {-SABIN: ms[209]["operands"]["iValues"][2], LEADER: ms[210]["operands"]["iValues"][2],
                   -EDGAR: [R.hide()]}, "bc_dv_rise")

    sc = ctx.script("sc_e_0247")                    # Nikeah's dancer: only Cyan minds her; Edgar has a word with her too
    S.hook(sc, 1, "bc_dv_cyan", [_there(CYAN, 41)])
    _is(sc, 25, "Call", 234)
    R.after(sc, 25, [*ours(ctx, 659), *ours(ctx, 736)], "bc_dv_baby")
    ctx.speakers[D.KEY.format(736, 0)] = "Dancer"

    sc = ctx.script("sc_map_20121_4")               # the ferry man waits for the trench's divers, who are Terra's here;
    _is(sc, 1, "Branch", 133)                       # on the SNES he is always there
    R.drop(sc, 1, 3)


# --- Terra's way --------------------------------------------------------------------------------------------------------
def terras_way(ctx):
    for name in TERRAS_WAY:
        sc = ctx.script(name)
        R.people(sc, {SABIN: BANON, CYAN: TERRA})
        R.poses(sc, -BANON, BANON_POSES)


GAUS_ROOM, MOB_SABIN, MOB_CYAN = ("map_40002", "Map_40002", "Map_40002", "entity_default.json"), 3, 4


def gau(ctx):
    """Gau's first meeting, with Banon in Sabin's part and Terra in Cyan's; and the ends of the fights' scenes."""
    for n, key in FIGHT_LINES.items():
        who, ctx.story[key] = D.fight_line(ctx.rom, n)
        ctx.speakers[key] = who if who != "(MASH)" and (who or key.startswith("E0239_01")) else "Banon"
    sc = ctx.script("sc_e_0239_b")
    _is(sc, 94, "Call", 723), _is(sc, 101, "Msg"), _is(sc, 102, "Call", 766), _is(sc, 778, "SetPuppet")
    R.people(sc, {SABIN: BANON, CYAN: TERRA})
    # the last word is Terra's here, not Banon's: he runs ahead with Gau, she goes after them
    last = range(723, 777)
    R.people(sc, {BANON: TERRA, TERRA: BANON}, last)
    R.puppet(sc, MOB_CYAN, MOB_SABIN, last)
    m = _is(sc, 742, "SetPos", 15, 7)
    m["operands"]["iValues"][:2] = [16, 8]
    for f in next(a for a in sc["Animations"] if a["name"] == "回転")["frames"]:
        if f["sprite_name"] == "WalkR_01":          # (Terra's sprite faces right by its other side)
            f.update(sprite_name="WalkL_01", flip=True)


# --- Locke's way --------------------------------------------------------------------------------------------------------
def lockes_way(ctx):
    sc = ctx.script("sc_e_0086_1")                  # the cave's guard is beaten: on to Narshe
    _is(sc, 3, "Call", 20), _is(sc, 4, "SetFlag", LOCKE_IN)
    ms = sc["Mnemonics"]
    ms[3], ms[4] = _flag(TUNNEL_ARMOR, OWN_FLAGS), op("Exit")
    # without Celes Locke turns round here: on the SNES the cave is open, and the story breaks at its far end
    s = R.Scene("bc_dv_not_yet").do(_if(TUNNEL_ARMOR, 1, "@beaten", OWN_FLAGS), _if(CELES_FREE, 1, "@vanilla"),
                                    op("Msg", i=[0, 2], s=["BC_DV_OWN_02"]))
    _hook(ctx.script("sc_e_0086"), 1, s.act({LEADER: [R.go(UP, 1)]}).do(op("Exit"), label("beaten"), op("Exit")))
    sc = ctx.script("sc_map_30031_1")
    _is(sc, 14, "Branch", CELES_FREE, 0, 20), _is(sc, 19, "SetEntities")
    S.hook(sc, 14, "bc_dv_too_soon", [_if(CELES_FREE, 1, "@vanilla"), _if(LOCKE_ON, 0, "@vanilla"), op("Jump", i=[17])])
    m = _is(sc, 18, "Branch", LOCKE_IN, 20)
    m["operands"]["iValues"][0], m["operands"]["sValues"][0] = TUNNEL_ARMOR, OWN_FLAGS
    sc = ctx.script("sc_map_30030")                 # nobody guards the cave's other end
    m = _is(sc, 20, "Branch", 65, 25)
    sc["Mnemonics"][20] = op("Jump", i=[25], label=m.get("label", ""))
    gate(ctx)
    wall(ctx)
    light(ctx)
    arvis(ctx)


def gate(ctx):
    """Narshe's guards send Locke and Celes away; Shadow goes his own way."""
    sc = ctx.script("sc_e_0088")
    _is(sc, 5, "Call", 68), _is(sc, 26, "Call", 202)
    R.without(sc, -TERRA)
    R.people(sc, {BANON: LOCKE, EDGAR: CELES})
    s = R.Scene("bc_dv_step_in").act({LEADER: [R.hide()]})
    _hook(sc, 5, s)                                 # whoever leads them: Locke and Celes speak
    s = R.Scene("bc_dv_shadow_goes").do(_there(SHADOW, "@stay"))
    s.act({-SHADOW: [R.beside(LEADER, "Default"), R.go(DOWN, 5), R.look(DOWN)], -LOCKE: [R.wait(1.4), R.look(LEFT)],
           -CELES: [R.wait(0.7), R.look(LEFT)]})
    s.do(*ours(ctx, 738), *ours(ctx, 739)[:1])
    s.act({-SHADOW: [R.look(UP), R.wait(0.35)]})
    s.do(*ours(ctx, 739)[1:])
    s.act({-SHADOW: [R.go(DOWN, 1), R.wait(1), R.look(UP), R.wait(0.35)]})
    s.do(*ours(ctx, 740)).act({-SHADOW: [R.go(DOWN, 2), R.hide()]}).do(op("SysCall", s=["メンバー離脱：シャドウ"]))
    s.do(label("stay"), op("Wait", r=[0.35]), *ours(ctx, 737))
    _hook(sc, 26, s)


def wall(ctx):
    """Locke opens the hidden way for Celes. Shadow, if they came here without a word with the guards, stays behind."""
    sc = ctx.script("sc_e_0089")
    _is(sc, 4, "Call", 29), _is(sc, 7, "Call", 47), _is(sc, 10, "Call", 63), _is(sc, 16, "Call", 89)
    ms = sc["Mnemonics"]
    shut = ms[93]["operands"]["iValues"][2]
    R.act(sc, 4, {LEADER: [R.hide()], -CELES: [R.beside(LEADER, "WalkB"), R.go(DOWN, 1), R.look(UP)],
                  -LOCKE: [R.beside(LEADER, "WalkB")]}, "bc_dv_before_it")
    R.people(sc, {EDGAR: LOCKE})
    R.without(sc, -BANON)
    R.act(sc, 16, {-CELES: [R.go(UP, 1, 6), R.hide()], -LOCKE: [R.wait(0.35), R.hide()], 132: shut,
                   LEADER: [R.wait(0.35), R.show()]}, "bc_dv_in")
    s = R.Scene("bc_dv_shadow_stays").do(_there(SHADOW, "@vanilla"), op("Msg", i=[0, 2], s=["BC_DV_OWN_00"]))
    s.act({-SHADOW: [R.beside(LEADER, "Default"), R.go(DOWN, 4), R.hide()]}).do(op("SysCall", s=["メンバー離脱：シャドウ"]))
    _hook(sc, 3, s)


def light(ctx):
    sc = ctx.script("sc_e_0090")
    R.without(sc, -BANON)
    R.people(sc, {TERRA: CELES, EDGAR: LOCKE})


MOB_SHADOW, MOB_DOG, STEP, MOB_MERCHANT = 911, 912, 913, 914      # entity ids of our own
LOOK_TERRA, LOOK_SHADOW, LOOK_EDGAR, LOOK_BANON, LOOK_DOG, LOOK_RIDER = 120, 123, 124, 136, 57, 142      # who a figure is (the game's asset ids)
FACES_DOWN, FACES_RIGHT = 4, 2                                   # ... and faces, as a room's object has it
SAID = {"i": [0, 2]}


def _people(ctx, layer, *objects):
    """A layer of our own with these people; its room's script has to load it."""
    group, folder, room = OWN_LAYERS[layer]
    ctx.files[_REL.format(group, folder, room, layer + ".json")] = RP.layer(layer, FLOOR[OWN_LAYERS[layer]], list(objects))


def _row(ctx, name):
    ctx.table("script").rows[OWN_IDS[name]] = {"id": str(OWN_IDS[name]), "script_name": name}
    return OWN_IDS[name]


def _named(status, words):
    """The game's own introduction of somebody nobody knows yet."""
    return [_if(28, 1, "@known"), op("Wait", r=[0.35]), op("ColorFade"), op("ColorFade", i=BLACK, r=[-0.7]), op("Wait", r=[0.7]),
            op("Msg", i=[3, 2], s=[words]), op("SysCall", s=["名前入力：" + R.NAMES[status]]), _flag(28),
            op("ColorFade", r=[-0.7]), op("Wait", r=[0.7]), label("known")]


def cafe(ctx):
    """While Locke is in South Figaro, Shadow and his dog sit in the cafe. He sees through a disguise."""
    script = "sc_bc_dv_cafe"
    _people(ctx, "ev_bc_dv_cafe", SE.npc_object(13, 14, 111, LOOK_SHADOW, FACES_RIGHT, _row(ctx, script), "Shadow"),
            SE.npc_object(13, 15, 1, LOOK_DOG, FACES_RIGHT, 1189, "Interceptor"))
    said = ours(ctx, 454)
    ctx.speakers[D.KEY.format(454, 3)] = "(ROCK)"            # to himself
    quiet = op("Msg", **SAID, s=["BC_DV_OWN_01"])
    S.hook(ctx.script(script), 1, script, [
        *_named(SHADOW, "E0041_01_042_a_01"), _if(71, 1, "@quiet"), _if(52, 1, "@seen"), _if(53, 1, "@seen"),
        label("quiet"), quiet, op("Exit"), label("seen"), *said, _flag(71), op("Exit")])
    sc = ctx.script("sc_map_20071_4")               # he has a soldier's seat
    _is(sc, 5, "SetEntities", "ev_e_0065"), _is(sc, 6, "Exit")
    S.hook(sc, 6, "bc_dv_cafe", [_if(SHADOW_ASKED, 1, "@vanilla", OWN_FLAGS), op("SetEntities", s=["ev_bc_dv_cafe"]),
                                 *R.Scene("bc_dv_seat").act({20: [R.hide()]}).ops(op("Jump", i=["@vanilla"]))])


def offer(ctx):
    """On the way out of town, once the clock has opened it, Shadow offers to come along."""
    script = "sc_bc_dv_shadow"
    _people(ctx, "ev_bc_dv_passage", SE.npc_object(-1, -1, MOB_SHADOW, LOOK_SHADOW, FACES_DOWN, 0, "Shadow"),
            SE.npc_object(-1, -1, MOB_DOG, LOOK_DOG, FACES_DOWN, 0, "Interceptor"),
            EB.trigger_object(17, 15, STEP, _row(ctx, script), "Shadow's offer"))
    sc = ctx.script("sc_map_20071_14")
    _is(sc, 1, "Branch", 50)
    S.hook(sc, 1, "bc_dv_passage", [_if(71, 0, "@vanilla"), _if(SHADOW_ASKED, 1, "@vanilla", OWN_FLAGS), _if(LOCKE_IN, 1, "@vanilla"),
                                    op("SetEntities", s=["ev_bc_dv_passage"])])

    s = R.Scene(script)
    s.do(_if(61, 0, "@not_now"), _if(SHADOW_ASKED, 1, "@not_now", OWN_FLAGS), op("StopBGM", r=[0.7]), op("Wait", r=[0.7]))
    s.do(op("PlaySE", i=[102, 1]))
    s.act({-LOCKE: [R.beside(LEADER), R.look(DOWN)], -CELES: [R.beside(LEADER), R.go(LEFT, 1), R.look(DOWN)], LEADER: [R.hide()],
           MOB_SHADOW: [_puts(20, 17), R.go(LEFT, 3), R.look(UP)], MOB_DOG: [_puts(21, 17), R.go(LEFT, 3), R.look(UP)]})
    s.do(op("PlayBGM", i=[12, 1]), op("Wait", r=[0.35]), *ours(ctx, 456), op("Wait", r=[0.35]), *ours(ctx, 457))
    s.act({-CELES: [R.look(RIGHT)], -LOCKE: [R.wait(0.35), R.look(LEFT)]})
    _, options = told(ctx, 458)
    ways = [D.CHOICE.format(458, k) for k in range(2)]
    ctx.story.update(zip(ways, options))
    s.do(*ours(ctx, 458), op("Select", s=ways), _flag(SHADOW_ASKED, OWN_FLAGS), _flag(71, on=False))
    s.act({-CELES: [R.look(DOWN)], -LOCKE: [R.look(DOWN)]})
    s.do(op("Branch", i=[0, 1, "@no"], s=["MessageSelection", EQ, "imm"]), *ours(ctx, 484), op("FadeOut", i=BLACK, r=[0.7]),
         op("SysCall", s=["メンバー加入：シャドウ"]), op("RecoveryHP", i=[9999, 1, 1, 0, SHADOW]),
         op("RecoveryMP", i=[9999, 1, 1, 1, SHADOW]), op("Jump", i=["@gone"]),
         label("no"), *ours(ctx, 448), op("FadeOut", i=BLACK, r=[0.7]), label("gone"))
    s.act({MOB_SHADOW: [R.hide()], MOB_DOG: [R.hide()], -LOCKE: [R.hide()], -CELES: [R.hide()], LEADER: [R.show(), R.look(DOWN)]})
    s.do(op("PlayBGM", i=[22, 1]), op("FadeIn", i=BLACK, r=[0.7]), label("not_now"))
    S.hook(ctx.script(script), 1, script, s.ops())


def _puts(x, y):
    """Somebody of the room stands here now, as he is."""
    return op("SetPos", i=[x, y], kind=2)


def merchant(ctx):
    """The merchant on his chocobo rides by the shore where Gau's jump ends, not by the house Sabin wakes in: nobody does."""
    script = "sc_bc_dv_merchant"
    _people(ctx, "ev_bc_dv_merchant", SE.npc_object(15, 7, MOB_MERCHANT, LOOK_RIDER, FACES_DOWN, _row(ctx, script), "Merchant"))
    wares = op("SysCall", s=["ショップを開く:一軒家_行商"])
    S.hook(ctx.script(script), 1, script, [
        _if(70, 1, "@again"), op("Msg", s=["E0095_00_073_a_01"]), *ours(ctx, 449), op("Msg", s=["E0095_00_073_a_04"]),
        op("Select", s=["E0095_00_073_c_01", "E0095_00_073_c_02"]), _flag(70), op("Jump", i=["@answer"]),
        label("again"), op("Msg", s=["E0095_02_073_a_06"]), op("Select", s=["E0095_02_073_c_01", "E0095_02_073_c_02"]),
        label("answer"), op("Branch", i=[0, 1, "@bye"], s=["MessageSelection", EQ, "imm"]), wares,
        op("Msg", s=["E0095_00_073_a_07"]), label("bye")])
    sc = ctx.script("sc_map_30460")
    _is(sc, 3, "Exit")
    S.hook(sc, 3, "bc_dv_merchant", [_if(SABIN_IN, 1, "@vanilla"), op("SetEntities", s=["ev_bc_dv_merchant"]),
                                     op("RideVehicleNPC", i=[3, MOB_MERCHANT])])
    sc = ctx.script("sc_map_20090")
    _is(sc, 3, "SetEntities", "ev_e_0095"), _is(sc, 13, "Nop")
    sc["Mnemonics"][3] = op("Jump", i=[13])


def arvis(ctx):
    """Arvis hears who Celes is, and Locke's way ends."""
    sc = ctx.script("sc_e_0093")
    R.without(sc, -EDGAR)
    R.people(sc, {BANON: LOCKE, TERRA: CELES})
    _is(sc, 26, "SetFlag", TERRA_IN)["operands"]["iValues"][0] = LOCKE_IN
    _is(sc, 29, "SysCall", "メンバー離脱：ロック")
    R.drop(sc, 29)
    _is(sc, 30, "Branch", LOCKE_IN)["operands"]["iValues"][0] = TERRA_IN
    sc = ctx.script("sc_map_20011_14")
    _is(sc, 24, "Branch", TERRA_IN)["operands"]["iValues"][0] = LOCKE_IN


def meeting(ctx):
    """The three ways meet in Narshe: Locke and Celes speak for the Returners, Edgar brings Sabin and Cyan, Terra comes last
    with Banon and Gau. The room, its people and the end (the guard runs in) are the game's own scene."""
    sc = ctx.script("sc_e_0249_1")
    _is(sc, 4, "Call", 100), _is(sc, 86, "Msg"), _is(sc, 89, "Call", 601)
    does = {k: sc["Mnemonics"][k]["operands"]["iValues"][2] for k in (116, 179, 187, 188, 602)}
    ELDER, ARVIS, BANON_THERE, GUARD, OTHER_GUARD, RUNNER = 19, 20, 14, 15, 16, 26
    key = "E0249_01_014_a_{:02d}".format

    def says(n, *keys):
        return [op("Msg", s=[k]) for k in say(ctx, n, [key(k) for k in keys])]
    s = R.Scene("bc_dv_meeting")
    s.act({-LOCKE: [R.at(10, 16, "WalkB")], -CELES: [R.at(10, 15, "WalkB")], 0: [_puts(10, 13)], BANON_THERE: [R.hide()]})
    s.do(op("FadeIn", i=BLACK, r=[0.7])).act({ELDER: does[116]}).do(*says(837, 1, 2, 3))
    s.act({-LOCKE: [R.play("LookDownB"), R.look(UP)]}).do(*says(838, 4))
    s.act({ELDER: [R.look(LEFT)]}).do(*says(839, 6)).act({-CELES: [R.go(UP, 1)], ELDER: [R.look(DOWN)]}).do(*says(840, 7))
    s.do(*says(841, 8)).act({GUARD: does[187], OTHER_GUARD: does[188]}).do(*says(842, 9, 11)).act({ELDER: does[179]})
    s.do(op("PlaySE", i=[9, 1]), op("Wait", r=[0.7]), *says(869, 12))
    s.act({-LOCKE: [R.look(RIGHT)], -CELES: [R.look(RIGHT)], ARVIS: [R.look(RIGHT)], ELDER: [R.look(RIGHT)]}).do(op("Wait", r=[0.35]))
    s.act({-EDGAR: [R.at(12, 19, "WalkB"), R.go(UP, 4), R.look(LEFT)],
           -SABIN: [R.wait(0.25), R.at(12, 19, "WalkB"), R.go(UP, 3), R.look(LEFT)],
           -CYAN: [R.wait(0.5), R.at(12, 19, "WalkB"), R.go(UP, 2), R.look(LEFT)]})
    s.do(*says(870, 13)).act({-EDGAR: [R.play("LookDownL"), R.look(LEFT)]}).do(op("Wait", r=[0.35]), *says(871, 14))
    s.act({-EDGAR: [R.go(UP, 1), R.look(DOWN)], -SABIN: [R.wait(0.35), R.go(RIGHT, 1), R.look(DOWN)],
           -CYAN: [R.wait(0.7), R.go(UP, 1), R.look(LEFT)]})
    s.do(op("Msg", s=[key(15)])).act({-EDGAR: [R.look(LEFT)]}).do(*says(845, 17))
    s.act({-SABIN: [R.look(LEFT)], -CYAN: [R.play("LookDown"), R.look(LEFT)]}).do(*says(846, 18))
    s.act({-CELES: [R.play("LookDown"), R.look(RIGHT)]}).do(*says(847, 19))
    s.act({-LOCKE: [R.look(UP)], -CELES: [R.look(UP)]}).do(*says(848, 20, 21)).act({ELDER: [R.look(DOWN)]}).do(*says(851, 24))
    # Cyan knows her: he pushes his way through to Celes, and Locke steps between them
    s.act({-CYAN: [R.play("Surprise"), R.look(UP)]}).do(*says(852, 28)).do(op("PlaySE", i=[111, 1]))
    s.act({-CYAN: [R.go(UP, 2, 2, "WalkB"), R.go(LEFT, 1, 2, "WalkL")], -EDGAR: [R.wait(0.1), R.go(UP, 1, 2, "Surprise"), R.look(DOWN)]})
    s.act({-CELES: [R.play("Surprise"), R.go(LEFT, 1), R.look(RIGHT)], -SABIN: [R.look(UP)], ARVIS: [R.look(UP)]})
    s.do(op("Msg", s=[key(29)]))
    s.act({-LOCKE: [R.go(UP, 2, 2), op("CueAnim", s=["RightAttack"], kind=2)]})
    s.do(*(op("Msg", s=[key(k)]) for k in (30, 31, 32)), op("Wait", r=[0.35]))
    s.act({-SABIN: [R.look(LEFT)]}).do(*says(855, 33)).act({-LOCKE: [R.play("LookDown"), R.look(RIGHT)]})
    s.act({-EDGAR: [R.look(LEFT)], -CYAN: [R.look(UP)]}).do(op("Msg", s=[key(36)]))
    s.do(op("PlaySE", i=[9, 1]), op("Wait", r=[0.35]), *says(856, 34))
    s.act({**{w: [R.look(DOWN)] for w in (-LOCKE, -CELES, -CYAN, -EDGAR, -SABIN, ARVIS, ELDER)},
           -TERRA: [R.at(12, 19, "WalkB"), R.go(UP, 2)],
           BANON_THERE: [R.wait(0.35), _puts(12, 19), R.show(), R.go(UP, 1), R.go(LEFT, 1), R.look(UP)]})
    s.act({-GAU: [R.at(12, 19, "WalkB"), R.go(UP, 1), R.go(RIGHT, 1), R.look(UP)]})
    s.do(*says(849, 22)).act({-GAU: [R.play("Win"), R.look(UP)]}).do(*says(844, 16)).do(*says(850, 25, 27)).do(*says(872, 37))
    S.hook(sc, 4, s.name, s.ops(op("Jump", i=[86])))
    R.act(sc, 89, {RUNNER: does[602]}, "bc_dv_guard")


# --- figures of the rooms --------------------------------------------------------------------------------------------------
# (group, folder, room, layer): {entity: who stands there now}
FIGURES = {("map_30410", "Map_30410", "Map_30410", "ev_e_0128.json"): {340: LOOK_EDGAR},
           ("map_30410", "Map_30410", "Map_30410", "ev_e_0133.json"): {295: LOOK_EDGAR},
           ("map_30441", "Map_30441", "Map_30441_1", "ev_e_0161.json"): {15: LOOK_EDGAR},
           ("map_30450", "Map_30450", "Map_30450", "ev_e_0215_1.json"): {2: LOOK_EDGAR},
           ("map_20121", "Map_20121", "Map_20121_3", "ev_e_0247.json"): {9: LOOK_EDGAR},
           GAUS_ROOM: {MOB_SABIN: LOOK_BANON, MOB_CYAN: LOOK_TERRA}}
CHOICE_ROOM = ("map_40012", "Map_40012", "Map_40012")


def figures(ctx):
    for rel, who in FIGURES.items():
        found = 0
        for _, o, pr in E._objects(ctx.map_file(_REL.format(*rel))):
            if pr.get("entity_id") in who:
                E._set_prop(o, "asset_id", who[pr["entity_id"]])
                found += 1
        if found != len(who):
            raise ValueError(f"{rel}: {found} of {sorted(who)}")
    # where one chooses a way, Edgar waits with Sabin
    terras, sabins = (ctx.map_file(_REL.format(*CHOICE_ROOM, f"ev_e_{n}.json")) for n in ("0087", "0094"))
    layer, edgar, _ = next(x for x in E._objects(terras) if x[2].get("entity_id") == 60)
    to, sabin, pr = next(x for x in E._objects(sabins) if x[2].get("entity_id") == 61)
    layer["objects"].remove(edgar)
    edgar["x"], edgar["y"] = sabin["x"] + 16, sabin["y"]
    E._set_prop(edgar, "script_id", pr["script_id"])
    to["objects"].append(edgar)


# --- the flag ---------------------------------------------------------------------------------------------------------------
SCENES = (words, raft, falls, terras_way, gau, shore, sabins_way, lockes_way, cafe, offer, merchant, meeting, figures, WM.apply)
# the scripts that change without saying a line of BC's in place of their own
OTHERS = ("sc_e_0239_b", "sc_e_0086", "sc_e_0087", "sc_e_0087_1", "sc_e_0094", "sc_e_0133_1", "sc_e_0218", "sc_e_0247", "sc_e_0249_1", "sc_e_1502_3",
          "sc_map_10010", "sc_map_20011_14", "sc_map_20071_4", "sc_map_20071_14", "sc_map_20090", "sc_map_20121_4", "sc_map_30030",
          "sc_map_30031_1", "sc_map_30460", "sc_map_30470")


# scenes where the new lines fit the old ones: only the words change
WORDS_ONLY = ("sc_e_0057", "sc_e_0062_1", "sc_e_0062_2", "sc_e_0063", "sc_e_0207_1", "sc_e_0248", "sc_e_0271", "sc_e_0663", "sc_e_0664")


def scripts():
    """The game's scripts the flag changes."""
    return sorted(({n for names in LINES for n in names} | set(SABINS_WAY) | set(TERRAS_WAY) | set(OTHERS)) - set(WORDS_ONLY))


def reworded():
    """The game's own lines that say something else, or are said by somebody else, in this story: a seed without it puts
    them back (bc_gamedata)."""
    said = {k for lines in LINES.values() for _, keys in lines for k in keys}
    meeting = {f"E0249_01_014_a_{k:02d}" for k in (1, 2, 3, 4, 6, 7, 8, 9, 11, 12, 13, 14, 17, 18, 19, 20, 21, 24, 28, 33, 34, 22, 16,
                                                  25, 27, 37)}
    return sorted(said | meeting | set(WORDS.values()) | set(TOLD.values()) | set(FIGHT_LINES.values()) | {"E0244_00_378_a_01"})


# what BC's cutscene skips leave out of this story besides the usual scenes (its "Divergent" ones): the talk on the raft and
# at Narshe's gate, but for Shadow's goodbye. {script: how the lines that stay begin}
UNSAID = {"sc_e_0065_1": ("E0065_01",), "sc_e_0087_1": (), "sc_e_0088": ("BC_DV_0738", "BC_DV_0739", "BC_DV_0740")}


def unsaid(ctx):
    """With notawaiter. -> the lines cut."""
    n = 0
    for name, stay in UNSAID.items():
        sc = ctx.script(name)
        for k, m in enumerate(sc["Mnemonics"]):
            if m["mnemonic"] == "Msg" and not m["operands"]["sValues"][0].startswith(stay):
                R.drop(sc, k)
                n += 1
    return n


def register(scripts_of, map_files, new_scripts, new_layers, handlers):
    """This module's part of bc_events' lists."""
    scripts_of[D.FLAG] = scripts()
    map_files[D.FLAG] = [*FIGURES, *((*CHOICE_ROOM, f"ev_e_{n}.json") for n in ("0087", "0094")), *WM.files()]
    new_scripts.update(OWN_ROOMS)
    new_layers.update({_REL.format(*room, layer + ".json"): (*room, layer) for layer, room in OWN_LAYERS.items()})
    handlers[D.FLAG] = story


def story(ctx):
    cells = [scene(ctx) for scene in SCENES][-1]
    ctx.log(f"{D.FLAG}: {len(scripts())} scripts told the other way, {cells} cells of the world map")
    return {"scripts": len(scripts()), "cells": cells}
