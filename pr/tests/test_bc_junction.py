"""Offline tests for Beyond Chaos's junction effects at seed time (tools/bc_junction.py; the plugin's
BcJunction*.cs reads what it writes).

  pr/.venv/Scripts/python -m unittest discover -s pr/tests -p "test_bc_junction.py" -v

- BC's own writer (bcg_junction.populate_data) fills a ROM-sized buffer; bc_junction.read must read back
  exactly what it was given, and pr_record must name the PR's rows.
- Effects: every one of the 173 has a status in data/bc_junction_status.json, and what it names (plugin file, unit
  test, battle self-test, test here) exists.
- FromThePatches: the spells, commands and the esper order our tables carry are the ones BC's patches carry.
- FromTheRom: the tables read from a cartridge (vanilla's; skipped without it) come out as PR rows.
- BC_SEED_TEST=1: a real BC run with the six junction flags (~40 s): the record equals BC's own report (its
  spoiler log's JUNCTIONS section), and the seed is still BC's (the run is bc_run's: no draws of ours).
"""
import io
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PR = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PR, "tools"))
import kitpath  # noqa: E402,F401
import bc_junction as J  # noqa: E402
import bc_run  # noqa: E402


def bc_modules():
    """BC's bcg_junction with its randomtools, as bc_run loads them (its source on the path, _MEIPASS set)."""
    src = os.path.abspath(bc_run.SRC)
    sys._MEIPASS = src
    if src not in sys.path:
        sys.path.insert(0, src)
    cwd = os.getcwd()
    try:
        os.chdir(os.path.abspath(bc_run.HOME))
        import bcg_junction
        return bcg_junction
    finally:
        os.chdir(cwd)


class Read(unittest.TestCase):
    def setUp(self):
        self.man = J.manifest()
        self.cat = J.catalog(self.man)
        self.index = {k: i for i, k in self.cat.items()}

    def write(self, lists):
        """lists: {(category, color): {index: [keys]}} and "always": [keys] -> a 7 MB buffer BC's way."""
        bj = bc_modules()
        buf = io.BytesIO(bytes(0x700000))
        num = lambda k: int(self.man[k], 16)  # noqa: E731
        bj.populate_data({0: sorted(self.index[k] for k in lists.get("always", []))}, buf, num("always_whitelist_address"))
        for cat, max_index in J.CATEGORIES:
            for color in ("white", "black"):
                d = {i: [self.index[k] for k in ks] for i, ks in lists.get((cat, color), {}).items()}
                d.setdefault(max_index, [])
                bj.populate_data(d, buf, num(f"{cat}_{color}list_address"))
        return buf.getvalue()

    def test_reads_back_what_bc_wrote(self):
        lists = {
            "always": ["junction_jammer"],
            ("character", "white"): {1: ["resonate", "dog"]},
            ("esper", "white"): {0: ["boost_fire", "repel_water"], 26: ["vip"]},
            ("equip", "white"): {0x5A: ["mp_switch", "critical_golem"], 0xEE: ["salve"]},
            ("equip", "black"): {0x10: ["leech"]},
            ("status", "white"): {27: ["burst"], 5: ["imp_harvest"]},
            ("monster", "white"): {0x100: ["vampire"], J.EVERY_MONSTER: ["flinch"]},
            ("monster", "black"): {J.EVERY_MONSTER: ["reverse", "quickening"], 0x11A: ["astral"]},
        }
        rec = J.read(self.write(lists), self.man)
        self.assertIsNotNone(rec)
        self.assertEqual([self.cat[j] for j in rec["always"]], ["junction_jammer"])
        for (cat, color), d in ((k, v) for k, v in lists.items() if k != "always"):
            got = {i: sorted(self.cat[j] for j in js) for i, js in rec[cat][color].items()}
            self.assertEqual(got, {i: sorted(ks) for i, ks in d.items()}, (cat, color))
        part = J.pr_record(rec, self.man, log=lambda m: None)
        self.assertEqual(part["characters"]["2"]["has"], sorted(["resonate", "dog"], key=lambda k: self.index[k]))
        import idmap
        self.assertIn(str(idmap.esper_content(0)), part["espers"])
        self.assertIn(str(idmap.item_content(0x5A)), part["equipment"])
        self.assertEqual(part["equipment"][str(idmap.item_content(0x10))], {"not": ["leech"]})
        self.assertEqual(part["statuses"]["27"]["has"], ["burst"])
        self.assertEqual(part["monsters"][str(0x100 + 1)]["has"], ["vampire"])
        self.assertEqual(part["every_monster"], {"has": ["flinch"], "not": sorted(["reverse", "quickening"], key=lambda k: self.index[k])})
        self.assertEqual(J.used(part) >= {"junction_jammer", "vampire", "flinch", "salve"}, True)

    def test_no_tables_no_record(self):
        self.assertIsNone(J.read(bytes(0x700000), self.man))

    def test_names_are_the_prs_words(self):
        nm = J.names(self.man, {21: "Gil Toss"})
        self.assertEqual(nm["boost_bolt"], "Lightning Boost")
        self.assertEqual(nm["critical_warp"], "SOS Teleport")
        self.assertEqual(nm["critical_gprain"], "SOS Gil Toss")
        self.assertEqual(nm["esper_magic"], "Esper Magic")
        self.assertFalse(any(w in n for n in nm.values() for w in ("Bio", "Pearl", "Bolt", "Rflect", "-J")))

    def test_description_fits(self):
        nm = J.names(self.man)
        t = J.junction_text(["boost_fire", "dog", "vip"], nm, "A sword forged in flame.")
        self.assertLessEqual(len(t), J.MAX_TEXT)
        self.assertIn("Fire Boost", t)

    def test_long_lists_are_cut_at_a_name(self):
        nm = J.names(self.man)
        keys = sorted(nm)[:30]
        t = J.junction_text(keys, nm, "A sword forged in flame.")
        self.assertLessEqual(len(t), J.MAX_TEXT)
        self.assertTrue(t.endswith("…"))
        self.assertTrue(set(t[len("Junction: "):-1].split(", ")) <= {nm[k] for k in keys})

    def test_every_effects_line_fits_with_its_name(self):
        nm = J.names(self.man)
        for k, blurb in J.BLURBS.items():
            self.assertLessEqual(len(f"Junction: {nm[k]}: {blurb}."), J.MAX_TEXT, k)

    def test_spec_covers_every_junction(self):
        spec = json.load(open(os.path.join(PR, "data", "bc_junction_spec.json"), encoding="utf-8"))
        missing = set(self.man["junction_indexes"]) - set(spec["junctions"])
        self.assertEqual(missing, set())

    def test_every_junction_has_a_key(self):
        self.assertEqual(len(self.cat), len(self.man["junction_indexes"]))
        self.assertTrue(all(1 <= i <= 0xFF for i in self.cat))


TABLES = os.path.join(bc_run.SRC, "tables")


def text(*path):
    with open(os.path.join(PR, *path), encoding="utf-8") as f:
        return f.read()


class Effects(unittest.TestCase):
    """data/bc_junction_status.json against the spec, the plugin and the tests it names."""

    @classmethod
    def setUpClass(cls):
        cls.effects = json.loads(text("data", "bc_junction_status.json"))["effects"]
        cls.unit = text("plugin", "BcJunction.Tests", "Program.cs")
        cls.battle = "".join(text("plugin", "BcPlugin", f"BcJunctionTests{n}.cs") for n in ("", "2", "3"))
        cls.elements = re.findall(r'"(\w+)"', re.search(r"ElementKey = \{([^}]*)\}", text("plugin", "BcPlugin", "BcJunctionDamage.cs")).group(1))

    def test_every_effect_has_a_status(self):
        self.assertEqual(set(self.effects), set(J.manifest()["junction_indexes"]))
        self.assertEqual({e["status"] for e in self.effects.values()}, {"same", "limit", "none"})

    def test_a_test_or_the_evidence(self):
        for key, e in self.effects.items():
            with self.subTest(key):
                if e["status"] != "same" or not e.get("tests"):
                    self.assertGreater(len(e.get("note", "")), 40)
                for kind, name in (t.split(":", 1) for t in e.get("tests", [])):
                    if kind == "unit":
                        self.assertIn(f'"{name}"', self.unit)
                    elif kind == "battle":
                        self.assertRegex(self.battle, rf'(Name = |Add\(|Calcs\(|Trios\(|Factor\()"{name}"')
                    else:
                        self.assertEqual(kind, "data")
                        self.assertTrue(any(hasattr(c, name) for c in (FromThePatches, FromTheRom)), name)

    def test_the_plugin_has_it_where_it_says(self):
        for key, e in self.effects.items():
            if e["status"] == "none":
                continue
            with self.subTest(key):
                src = text("plugin", "BcPlugin", e["where"])
                word = next((w for w in self.elements if key.endswith("_" + w) or key.startswith(w + "_")), None)
                asked = [f'"{key}"'] if word is None else [f'"{key}"', f'"{key.replace(word, "")}"']
                self.assertTrue(any(a in src for a in asked), f"{key} in {e['where']}")


class FromThePatches(unittest.TestCase):
    """What BC's own patch files name, against our tables."""

    @staticmethod
    def patch(name):
        with open(os.path.join(TABLES, f"patch_junction_{name}.txt"), encoding="utf-8") as f:
            raw = f.read()
        return {m[1]: [int(x, 16) for x in m[2].split()] for m in re.finditer(r"^\.def\s+(\S+)\s+((?:[0-9a-f]{2} ?)+)$", raw, re.M)}

    def setUp(self):
        self.index = {k: i for i, k in J.catalog(J.manifest()).items()}
        self.src = text("plugin", "BcPlugin", "BcJunctionTriggers.cs")

    def test_sos_spells_are_bcs(self):
        d = self.patch("critical_trigger")
        ours = dict(re.findall(r'\("(critical_\w+)", "(\w+)"\)', self.src))
        first = self.index["critical_haste"]
        self.assertEqual({k: self.index[k] - first for k in ours}, {k: d["spell-indexes-list"].index(J.TRIGGER_SPELLS[s]) for k, s in ours.items()})
        self.assertEqual(len(ours), len(d["spell-indexes-list"]))
        self.assertEqual(J.TRIGGER_SPELLS["escape"], d["escape-spell-index"][0])

    def test_sos_commands_are_bcs(self):
        """BC's command bytes in the effects' order; $40 and $41 are its own Summon and Jump."""
        snes = {0x0B: "critical_runic", 0x18: "critical_gprain", 0x40: "critical_esper", 0x41: "critical_jump", 0x15: "critical_defend"}
        first = self.index["critical_runic"]
        for i, byte in enumerate(self.patch("critical_trigger")["command-indexes-list"]):
            self.assertEqual(self.index[snes[byte]], first + i)
            self.assertIn(f'"{snes[byte]}"', self.src)
        ours = dict(re.findall(r'\("(critical_\w+)", (\d+)\)', self.src))
        self.assertEqual(ours, {"critical_runic": "16", "critical_gprain": "21", "critical_jump": "30", "critical_defend": "2"})
        for key in ("critical_morph", "critical_dance", "critical_escape"):
            self.assertIn(f'"{key}"', self.src)

    def test_trigger_spells_are_bcs(self):
        death, hit = self.patch("death_trigger"), {}
        for f in os.listdir(TABLES):
            if f.startswith("patch_junction_"):
                hit.update(self.patch(f[len("patch_junction_"):-4]))
        t = J.TRIGGER_SPELLS
        self.assertEqual((t["chokesmoke"], t["spiraler"], t["rippler"]), tuple(death[k][0] for k in ("chokesmoke-index", "spiraler-index", "rippler-index")))
        self.assertEqual((t["phoenix"], t["revenge"], t["hyperdrive"], t["discard"], t["vanish"]),
                         tuple(hit[k][0] for k in ("phoenix-spell-index", "revenge-spell-index", "hyperdrive-index", "discard-index", "vanish-spell-index")))
        self.assertEqual((J.TRIGGER_ITEMS["superball"], J.TRIGGER_ITEMS["potion"]), (hit["super-ball-item-index"][0], hit["potion-index"][0]))

    def test_caller_order(self):
        import idmap
        order = self.patch("caller")["esper-order-list"]
        with open(os.path.join(TABLES, "patch_junction_caller.txt"), encoding="utf-8") as f:
            at = re.search(r"(?m)^\.addr\s+esper-order-address\s+([0-9a-f]+)", f.read()).group(1)
        self.assertEqual(J.CALLER_ORDER, int(at, 16))
        self.assertEqual(J.caller_order(bytes(0x300000)), [])      # a cartridge without BC's banks
        data = bytearray(0x700000)
        self.assertEqual(J.caller_order(data), [])
        data[J.CALLER_ORDER:J.CALLER_ORDER + 28] = bytes(order)
        self.assertEqual(J.caller_order(data), [idmap.esper_content(e) for e in order[:-1]])
        self.assertEqual(len(set(J.caller_order(data))), 27)


def cartridge():
    import prdata as P
    return P.VANILLA_ROM if os.path.exists(P.VANILLA_ROM) else None


@unittest.skipUnless(cartridge(), "no SNES cartridge here")
class FromTheRom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import ff6snes as S
        cls.data = S.rom_bytes(cartridge())

    def test_rom_tables(self):
        import idmap
        t = J.triggers(self.data)
        doom, xzone, fire = (idmap.spell(s) for s in (0x0D, 0x12, 0x00))
        self.assertIn(doom, t["death_spells"])
        self.assertIn(xzone, t["death_spells"])
        self.assertNotIn(fire, t["death_spells"])
        cures = {int(k): v for k, v in t["cure_items"].items()}
        item = {k: idmap.item_content(v) for k, v in J.TRIGGER_ITEMS.items()}
        self.assertEqual(cures[item["antidote"]], [2])           # Poison: status byte 1, bit 2
        self.assertEqual(cures[item["fenix"]], [7])              # Wound: status byte 1, bit 7
        self.assertGreater(len(cures[item["remedy"]]), 4)
        self.assertIn(item["potion"], t["salve_items"])
        self.assertEqual(len(t["hp_growth"]), 98)
        self.assertEqual(t["hp_growth"][0], 11)                  # level 1 to 2: 11 max HP
        self.assertEqual(len(t["spells"]), len(J.TRIGGER_SPELLS))

    def test_esper_tables(self):
        import idmap
        info = J.esper_info(self.data)
        self.assertEqual(len(info), 27)
        ifrit, shiva = (info[str(idmap.esper_content(e))] for e in (1, 2))
        self.assertEqual((ifrit["elements"], shiva["elements"]), ([1], [2]))
        self.assertTrue(ifrit["foe"])


@unittest.skipUnless(os.environ.get("BC_SEED_TEST") == "1", "BC_SEED_TEST=1 runs BC (~40 s)")
class RealSeed(unittest.TestCase):
    def test_record_is_bcs_report(self):
        import bc_seed
        import ff6snes as S
        import prdata as P
        flags = bc_seed.PRESETS["New Player"] + " espffect effectmas effectory effectster treaffect mementomori:6 jejentojori espercutegf"
        data, spoiler = bc_run.run(S.rom_bytes(P.VANILLA_ROM), "9859608359", "normal", flags, say=lambda m: None)
        rec = J.read(data)
        self.assertIsNotNone(rec)
        self.assertEqual(J.check_log(rec, spoiler), [])
        part = J.pr_record(rec, log=lambda m: None)
        self.assertGreater(len(J.used(part)), 60)
        self.assertTrue(part["monster_items"]["steal"] and part["monster_items"]["drop"])
        info = J.esper_info(data)
        self.assertEqual(len(info), 27)
        self.assertTrue(all(v["summon"] for v in info.values()))
        trig = J.triggers(data)
        self.assertEqual(trig["spells"]["haste"], 71)
        self.assertEqual(trig["spells"]["lagomorph"], 210)
        self.assertTrue(trig["items"]["superball"] > 0)
        self.assertIn("caller", part["always"])                    # espercutegf
        self.assertEqual(len(set(trig["caller_order"])), 27)


if __name__ == "__main__":
    unittest.main()
