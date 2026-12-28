"""Who and what waits in the rest stops of Beyond Chaos's cave modes, read from BC's output and told as scripts of the
Pixel Remaster (bc_caves.py; the kit's room_people puts them into the copied rooms).

BC (ancient.manage_ancient) fills twelve copies of the Coliseum's hall (SNES map 413), four for each of the three parties:
an inn, someone who takes equipment off, a place to save for a fee, a shop or once the Coliseum itself, a friend or two to
take along, one to three espers, soldiers to fight against the clock, someone who renames the leader and, in racecave,
someone who lets the parties change members. The last tower room gets a paid save point too. Each is a record of the
SNES's table of people whose event says all there is to know: BC writes them from templates, and `read` takes them apart.

Different on purpose from BC's words (it reuses lines of the auction house for the prices): each says what it costs and
does, an esper is announced as the game announces its own, and a friend who finds four in the party says so.
"""
import collections

import kitpath  # noqa: F401
import snes_maps as SM
from pr_script import label, op

CODE = 0xC00000                                    # event address -> place in the ROM
EQ, NE = "＝", "≠"
SAVE_SPRITE, NOTHING = 0x6F, 0xCA5EB3              # a save point; the event that does nothing
GONE = "ScenarioFlag3"                             # story flags no script of the game uses:
FRIENDS, ESPERS = 96, 112                          # 96 + n: friend n joined (or never was here); 112 + n: esper n taken
UNEQUIP, COLISEUM, RENAME = 0xCC3510, 0xCB78CB, 0xCC09AB
FIXED = {UNEQUIP: "unequip", COLISEUM: "coliseum", RENAME: "rename"}
PAID = {0x8111: "inn", 0x8524: "save", 0x8386: "parties"}          # the second question of BC's paid services
FRIEND_BYTES = bytes((0xB2, 0xC1, 0xC5, 0x00, 0xC0, 0xA3, 0x81))
FIGHT_BYTES = bytes((0x4B, 0x0B, 0x07, 0xB6))
FRAMES = 60                                        # the SNES's timers count frames
SECOND = 4                                         # the SNES fights an event battle's second formation 1 time in 4

# the PR's pictures. People: the one the game shows where the SNES shows that sprite (event_translate.sprite_assets on
# vanilla; tests/test_bc_caves.py compares them). BC draws an innkeeper and a shopkeeper from sprites 14-62, some of
# which nobody wears in the game's rooms: those are a townsman here.
LOOKS = {14: 141, 16: 140, 17: 136, 19: 211, 20: 139, 21: 138, 22: 32, 23: 10, 24: 2, 25: 57, 26: 47, 27: 56, 29: 43, 30: 36,
         33: 27, 36: 12, 37: 4, 38: 16, 39: 19, 40: 70, 42: 38, 43: 45, 44: 69, 46: 40, 47: 42, 49: 23, 51: 41, 52: 51,
         53: 201, 54: 29, 55: 60, 56: 62, 57: 63, 59: 1, 62: 34, 0x5B: 96, SAVE_SPRITE: 256}
LOOKS.update({c: 120 + c for c in range(14)})
TOWNSMAN = 2
THINGS = (0x5B, SAVE_SPRITE)                       # magicite and the save point's light are things, not people
SOUND_ESPER, SOUND_JOIN, SOUND_GEAR = 105, 140, 904          # what the game plays with its own magicite, joins, gear
SLEEP_SONG = 74
BLACK = [0, 0, 0, 255]
STRENGTH, WELL_FOUGHT = "E0505_00_177_a_01", "E0505_00_177_a_02"       # the Imperial soldiers' own lines
GEAR = ("E0345_00_120_a_01", "E0345_00_120_c_01", "E0345_00_120_c_02", "E0345_00_120_c_03")
ARENA = ("E0607_00_297_a_01", "E0607_00_297_c_01", "E0607_00_297_c_02", "E0607_00_297_c_03", "E0607_00_297_a_02")
ARENA_ROOM, ARENA_AFTER = "Map_20421_1", ("sc_e_0676_1", "sc_e_0750")  # the game goes on with these by name after a match
CHANGE_PARTY, NO_MONEY = "E0262_00_017_a_02", "S9999_999_a_12"


def _le(b):
    return int.from_bytes(b, "little")


def read(data, npc):
    """What BC's event of a person does: {"kind": ..., ...}; None for one that isn't of BC's cave."""
    if npc["event"] in FIXED:
        return {"kind": FIXED[npc["event"]]}
    at = npc["event"] - CODE
    b = bytes(data[at:at + 32])
    if b[0] == 0x9B:                                                # 9B shop
        return {"kind": "shop", "shop": b[1]}
    if b[0] == 0xF4 and b[2] == 0x86:                               # F4 sound 86 esper D7 bit
        return {"kind": "esper", "esper": b[3] - 0x36}
    if b.startswith(FRIEND_BYTES):                                  # ... D4 F0|n D4 E0|n D7 bit [77 n ...]
        return {"kind": "friend", "slot": b[11] & 15, "average": b[16] == 0x77}
    if b.startswith(FIGHT_BYTES):                                   # ... A0 frames event 4D pack background
        return {"kind": "fight", "pack": b[17], "background": b[18] & 0x3F, "seconds": _le(b[11:13]) // FRAMES}
    if b[0] == 0x4B and b[3] == 0x4B and b[6] == 0xB6 and b[14] == 0x85 and _le(b[4:6]) in PAID:
        return {"kind": PAID[_le(b[4:6])], "price": _le(b[15:17])}
    return None


def pr_status(who):
    """The PR's character for a SNES one (character_status ids)."""
    return {32: 31, 33: 32, 41: 33, 42: 33, 43: 33}.get(who, who + 1)


def stops(data, places):
    """{map number: [(the SNES's record, what it does)]}: everyone BC put into its rest stops and at the last room's door."""
    out = {}
    for m in sorted(places):
        here = [(n, read(data, n)) for n in SM.npcs(data, m)]
        here = [(n, what) for n, what in here if what]
        if here:
            out[m] = here
    return out


def closed_saves(data, places):
    """The maps whose own save point BC took away: it is still in the table, but nothing happens there."""
    return {m for m in places if any(n["sprite"] == SAVE_SPRITE and n["event"] == NOTHING for n in SM.npcs(data, m))}


class Lines:
    """The lines our scripts say that the game has not: message key -> text (system_en)."""

    def __init__(self, prefix="BC_CAVE"):
        self.prefix, self.keys = prefix, {}

    def __call__(self, text):
        return self.keys.setdefault(text, f"{self.prefix}_{len(self.keys):02d}")

    def rows(self):
        return [(key, text) for text, key in self.keys.items()]


Know = collections.namedtuple("Know", "cast levels shops parties espers arena change_parties")
Know.__doc__ = """What only the port of the seed knows, asked when the scripts are written: cast {n: PR character}, levels
{n: the level he starts at}, shops {SNES shop: PR product group}, parties {(pack, background): (PR monster party, the second formation's)}, espers {SNES esper: (PR
content id, its name)}, arena {script name: document}, change_parties: the instructions that let one change the parties."""


class Stops:
    """The rest stops' people as room_people.Person, their scripts written from `know` when the rooms are."""

    def __init__(self, data, places, log=print):
        self.data, self.places, self.log = data, places, log
        self.here, self.no_saves = stops(data, places), closed_saves(data, places)
        self.line, self.know = Lines(), None

    def fights(self):
        """{(event battle pack, SNES background)} the soldiers offer."""
        return sorted({(what["pack"], what["background"]) for who in self.here.values() for _, what in who if what["kind"] == "fight"})

    def people(self):
        import room_people as RP
        out = {}
        for m, who in self.here.items():
            out[m] = [RP.Person((n["x"], n["y"]), self.look(n), getattr(self, what["kind"])(what), n["direction"],
                                n["sprite"] in THINGS, self.gone(what)) for n, what in who]
        return out

    def look(self, n):
        if n["sprite"] not in LOOKS:
            self.log(f"caves: sprite {n['sprite']} has no picture in the game's rooms: a townsman")
        return LOOKS.get(n["sprite"], TOWNSMAN)

    @staticmethod
    def gone(what):
        if what["kind"] == "friend":
            return GONE, FRIENDS + what["slot"]
        return (GONE, ESPERS + what["esper"]) if what["kind"] == "esper" else None

    # --- the pieces -------------------------------------------------------------------------------------------------
    @staticmethod
    def ask(*messages):
        """Say these and go on at a yes (the game's own Yes and No); a no ends the talk."""
        return [op("Msg", s=[m]) for m in messages] + [op("Select", i=[0, 0, 1]),
                                                      op("Branch", i=[0, 0, "@end"], s=["MessageSelection", NE, "imm"])]

    def pay(self, price):
        return [op("SysCall", s=[f"BC:pay {price}"]), op("Branch", i=[0, 1, "@paid"], s=["MapLocalVariable", EQ, "imm"]),
                op("Msg", s=[NO_MONEY]), op("Exit"), label("paid")]

    END = [label("end"), op("Exit")]

    def service(self, question, what, ops):
        """Something one pays for."""
        return lambda s: self.ask(self.line(f"{question} That'll be {what['price']:,} gil.")) + self.pay(what["price"]) + ops() + self.END

    # --- each of them -------------------------------------------------------------------------------------------------
    def inn(self, what):
        return self.service("Need a rest?", what, lambda: [
            op("PauseBGM", i=[0, 1]), op("Wait", r=[0.35]), op("PlayBGM", i=[SLEEP_SONG, 1, 1], r=[0.01]),
            op("FadeOut", i=BLACK, r=[1.4]), op("RecoveryHP", i=[0, 1, 1]), op("RecoveryMP", i=[0, 1, 1, 1]), op("RemoveCondition"),
            op("SyncBGM", i=[1]), op("Wait", r=[0.2]), op("ReplayBgm"), op("FadeIn", i=BLACK, r=[1.4])])

    def save(self, what):
        return self.service("Save your progress here?", what, lambda: [
            op("SysCall", s=["KIT:save_here"]), op("Msg", s=[self.line("You can save until you walk away from here.")])])

    def parties(self, what):
        def talk(s):
            return self.ask(CHANGE_PARTY, self.line(f"That'll be {what['price']:,} gil.")) + self.pay(what["price"]) + \
                self.know.change_parties(s) + self.END
        return talk

    def unequip(self, what):
        def off(name, call):
            return [label(name)] + [op("PlaySE", i=[SOUND_GEAR])] * 3 + [op("SysCall", s=[call]), op("Exit")]
        return lambda s: [op("Msg", s=[GEAR[0]]), op("Select", s=list(GEAR[1:])),
                          op("Branch", i=[0, 0, "@others"], s=["MessageSelection", EQ, "imm"]),
                          op("Branch", i=[0, 1, "@all"], s=["MessageSelection", EQ, "imm"]), op("Exit"),
                          *off("others", "控えメンバーの装備を外す"), *off("all", "全員の装備を外す")]

    def coliseum(self, what):
        def talk(s):
            for name, sc in self.know.arena.items():
                s.named(name, sc)
            return [op("Msg", s=[ARENA[0]]), op("Select", s=list(ARENA[1:4])),
                    op("Branch", i=[0, 0, "@enter"], s=["MessageSelection", EQ, "imm"]),
                    op("Branch", i=[0, 2, "@explain"], s=["MessageSelection", EQ, "imm"]), op("Exit"),
                    label("enter"), op("SysCall", s=["コロシアム開始"]), op("Exit"),
                    label("explain"), op("Msg", s=[ARENA[4]]), op("Exit")]
        return talk

    def shop(self, what):
        def talk(s):
            group = self.know.shops.get(what["shop"])
            if group is None:
                raise ValueError(f"BC's shop {what['shop']} has no product group")
            return [op("SysCall", s=[f"KIT:shop {group}"]), op("Exit")]
        return talk

    def rename(self, what):
        from bc_events import PR_NAMES
        def talk(s):  # noqa: E306
            out = self.ask(self.line("Rename lead character?")) + [op("BranchByLeader", i=[c, f"@name_{c}"]) for c in range(1, 15)]
            out.append(op("Exit"))
            for c in range(1, 15):
                out += [label(f"name_{c}"), op("SysCall", s=["名前入力：" + PR_NAMES[c - 1]]), op("Exit")]
            return out + self.END
        return talk

    def friend(self, what):
        def talk(s):
            who = self.know.cast[what["slot"]]
            return [op("SysCall", s=[f"BC:ally {who} {self.know.levels[what['slot']]} {int(what['average'])}"]),
                    op("Branch", i=[0, 1, "@joined"], s=["MapLocalVariable", EQ, "imm"]),
                    op("Msg", s=[self.line("I'd come along, but there are already four of you.")]), op("Exit"),
                    label("joined"), op("SetFlag", i=[FRIENDS + what["slot"]], s=[GONE]), *s.leave(),
                    op("PlaySE", i=[SOUND_JOIN, 1]), op("Exit")]
        return talk

    def esper(self, what):
        def talk(s):
            content, name = self.know.espers[what["esper"]]
            return [op("PlaySE", i=[SOUND_ESPER, 1]), op("SetFlag", i=[ESPERS + what["esper"]], s=[GONE]), *s.leave(),
                    op("GetItem", i=[content, 1]), op("Msg", s=[self.line(f"<CT>Obtained {name} magicite!")]), op("Exit")]
        return talk

    def fight(self, what):
        """As the Imperial soldiers' at the banquet (sc_e_0505): a field timer that goes on in the battle and ends it."""
        def talk(s):
            first, second = self.know.parties[what["pack"], what["background"]]
            after = s.more([op("FinishTimer"), op("FadeIn", i=BLACK, r=[0.7]), op("SysCall", s=["戦闘結果取得"]),
                            op("Branch", i=[0, 2, "@lost"], s=["ScriptLocalVariable", EQ, "imm"]), op("Exit"),
                            label("lost"), op("RemoveCondition", i=[5]), op("Exit")])
            out = s.more([op("FinishTimer"), op("FadeIn", i=BLACK, r=[0.7]), op("Msg", s=[WELL_FOUGHT]), op("Exit")])
            return self.ask(STRENGTH) + [
                op("SetTimer", s=[out], r=[what["seconds"]]), op("SetRandomValue", i=[0, SECOND], s=["MapLocalVariable"]),
                op("Branch", i=[0, SECOND, "@second"], s=["MapLocalVariable", EQ, "imm"]),
                op("Encount", i=[first], s=[after]), op("Exit"),
                label("second"), op("Encount", i=[second], s=[after]), op("Exit")] + self.END
        return talk
