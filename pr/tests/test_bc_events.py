"""Beyond Chaos's light events (tools/bc_events.py): each flag's PR scripts, map files, lines and tables from BC's own
output, checked offline (the scripts run in the kit's tools/script_machine.py).

  .venv/Scripts/python -m unittest tests.test_bc_events -v

BC's output for each flag set is made once (tools/bc_run.py in its own process, ~10 s; needs the vanilla ROM) and kept
in build/bc-events-test (zlib'd as bc_run writes it: never an .sfc). Seed 9859608359, flags "o w t m" (the requirements
of rushforpower / mimetime / lessfanatical) plus the flag under test; BC reseeds per stage, so "base" is the same game
without it.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PR = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PR, "tools"))
sys.path.insert(0, HERE)
import kitpath  # noqa: E402,F401  (the modding kit's tools, when it's this repository's kit/ submodule)
import prdata as P  # noqa: E402
import pr_script as S  # noqa: E402
import bc_events as B  # noqa: E402
B.SPEAKERS_LIVE = True     # the name boxes' file (tools/bc_events.py: written once PrKit's LiveData routes it)

SEED, BASE = "9859608359", "o w t m"
CACHE = os.path.join(PR, "build", "bc-events-test")
HAVE_ROM = os.path.exists(P.VANILLA_ROM)


RUN = """
import json, sys
sys.path.insert(0, "tools")
import kitpath
import ff6snes as F, prdata as P, bc_run, bc_events
capture = {}
data, _ = bc_run.run(F.rom_bytes(P.VANILLA_ROM), sys.argv[1], sys.argv[4] if len(sys.argv) > 4 else "normal", sys.argv[2],
                     say=lambda _: None, capture=capture,
                     prepare=lambda: bc_events.prepare(capture))
bc_run.write_output(sys.argv[3], data)
with open(sys.argv[3] + ".capture.json", "w") as f:
    json.dump({k: v for k, v in capture.items() if k in ("clock", "wor_recruits", "wor_free", "opera", "texts")}, f)
"""


def bc_output(name, flags, mode="normal"):
    """BC's output ROM bytes for BASE + flags in `mode` (made once, cached, with bc_events.prepare's capture beside it)."""
    import ff6snes as F
    path = os.path.join(CACHE, f"{name}.bin")
    if not os.path.exists(path + ".capture.json"):
        os.makedirs(CACHE, exist_ok=True)
        # made under a name of this process's own, then moved in (the capture last: it marks the pair done), so a
        # second session running these tests at the same time never reads a half-written ROM
        tmp = f"{path}.{os.getpid()}.tmp"
        subprocess.run([sys.executable, "-c", RUN, SEED, f"{BASE} {flags}".strip(), tmp, mode], check=True,
                       capture_output=True, cwd=PR)
        os.replace(tmp, path)
        os.replace(tmp + ".capture.json", path + ".capture.json")
    return F.rom_bytes(path)


def capture_of(name):
    with open(os.path.join(CACHE, f"{name}.bin.capture.json"), encoding="utf-8") as f:
        return json.load(f)


class Seed:
    """A scratch seed folder with the vanilla tables/messages bc_events edits, and apply()'s result."""

    def __init__(self, flags, rom, tables=(), capture=None):
        import seed_live as L
        self.out = tempfile.mkdtemp(prefix="bc_events_")
        for t in tables:
            dest = os.path.join(self.out, *L.MASTER_PATH.split("/"), t + ".csv")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copyfile(os.path.join(P.MASTER, t + ".csv"), dest)
        msg = os.path.join(self.out, *L.MESSAGE_PATH.split("/"), "system_en.txt")
        os.makedirs(os.path.dirname(msg), exist_ok=True)
        open(msg, "w").close()
        self.log = []
        self.files, self.data = B.apply(self.out, flags, rom=rom, capture=capture, log=self.log.append)

    def part(self, flag):
        """bc_events.json's part for `flag`; when its handler failed (apply leaves the flag out and logs why),
        an AssertionError with that log instead of a bare KeyError."""
        if flag not in self.data:
            why = [m for m in self.log if m.startswith(f"{flag}: failed") or m.startswith("Traceback") or "Error" in m]
            raise AssertionError(f"bc_events.apply left out {flag!r} (failed: {self.data.get('failed')}):\n"
                                 + "\n".join(why or self.log[-20:]))
        return self.data[flag]

    def script(self, name):
        """The script as the seed has it: its own file, or the game's where the seed has none (finish() writes no equal ones)."""
        own = os.path.join(self.out, "files", *B.script_rel(name).split("/"))
        with open(own if os.path.exists(own) else os.path.join(P.VANILLA, *B.script_rel(name).split("/")), encoding="utf-8") as f:
            return json.load(f)

    def file(self, rel):
        return json.load(open(os.path.join(self.out, "files", *rel.split("/")), encoding="utf-8"))

    def messages(self, name):
        import seed_live as L
        out = {}
        path = os.path.join(self.out, *L.MESSAGE_PATH.split("/"), name + ".txt")
        with open(path, encoding="utf-8") as f:
            for line in f.read().splitlines():
                if "	" in line:
                    k, v = line.split("	", 1)
                    out[k] = v
        return out

    def lines(self):
        import seed_live as L
        out = {}
        for line in open(os.path.join(self.out, *L.MESSAGE_PATH.split("/"), "system_en.txt"), encoding="utf-8"):
            if "\t" in line:
                k, v = line.rstrip("\r\n").split("\t", 1)
                out[k] = v
        return out

    def close(self):
        shutil.rmtree(self.out, ignore_errors=True)


EFF_RUN = r"""
import json, sys
sys.path.insert(0, "tools")
import kitpath
import bc_run, ff6snes as F, prdata as P
capture = {}
bc_run.run(F.rom_bytes(P.VANILLA_ROM), sys.argv[1], sys.argv[2], sys.argv[3], say=lambda l: None, capture=capture)
json.dump(capture["flags"], open(sys.argv[4], "w"))
"""


def effective(name, mode, flags):
    """BC's effective flags (bc_run.effective_flags via capture["flags"]) for SEED in `mode` with `flags`: cached."""
    path = os.path.join(CACHE, f"eff_{name}.json")
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True)
        subprocess.run([sys.executable, "-c", EFF_RUN, SEED, mode, flags, path], check=True, capture_output=True, cwd=PR)
    with open(path, encoding="utf-8") as f:
        return f.read().strip('"').split()


class EffectiveFlags(unittest.TestCase):
    """bc_seed hands its steps BC's own effective flags (bc_run.effective_flags), not the typed string: the mode's
    forced flags and those BC turns on itself are on, in BC's short codes."""

    def test_dragon_hunt_forces_worringtriad(self):
        self.assertIn("worringtriad", effective("dragonhunt", "dragonhunt", "o w t m"))

    def test_strangejourney_turns_notawaiter_on(self):
        eff = effective("strangejourney", "normal", "o w t m strangejourney")
        self.assertIn("notawaiter", eff)
        self.assertTrue({"o", "w", "t", "m", "strangejourney"} <= set(eff))

    def test_new_player_keeps_the_short_codes(self):
        import bc_seed
        eff = effective("newplayer", "normal", bc_seed.PRESETS["New Player"])
        self.assertTrue({"t", "y", "o", "w"} <= set(eff), eff)                     # bc_data / bc_gifts test these
        self.assertTrue(any(f.startswith("expboost:") for f in eff), eff)          # name:value flags keep their value


class Files(unittest.TestCase):
    def test_every_file_is_a_vanilla_file(self):
        for rel in B.files():
            name = os.path.splitext(os.path.basename(rel))[0]
            if name not in B.NEW_SCRIPTS and rel not in B.NEW_LAYERS:
                self.assertTrue(os.path.exists(os.path.join(P.VANILLA, *rel.split("/"))), rel)

    def test_baseline_is_vanilla(self):
        out = tempfile.mkdtemp(prefix="bc_events_base_")
        try:
            added = []
            B.write_baseline(out, added.append)
            self.assertEqual(sorted(set(added) - {r for r in added if r.endswith("package.json")}), B.files())
            for rel in B.files():
                name = os.path.splitext(os.path.basename(rel))[0]
                with open(os.path.join(out, *rel.split("/")), "rb") as a:
                    got = a.read()
                if name in B.NEW_SCRIPTS:                       # our own scripts: Exit only
                    self.assertEqual([o["mnemonic"] for o in json.loads(got)["Mnemonics"]], ["Nop", "Exit"], rel)
                elif rel in B.NEW_LAYERS:                       # our own entity layers: no objects
                    self.assertEqual(json.loads(got)["layers"][0]["objects"], [], rel)
                else:
                    with open(os.path.join(P.VANILLA, *rel.split("/")), "rb") as b:
                        self.assertEqual(got, b.read(), rel)
            # each listed in its map
            for rel, (group, folder, sub, layer) in B.NEW_LAYERS.items():
                pkg = json.load(open(os.path.join(out, group, "Assets/GameAssets/Serial/Res/Map", folder, "package.json"),
                                     encoding="utf-8"))
                entry = next(m for m in pkg["map"] if m["name"] == sub)
                self.assertIn(f"{sub}/{layer}", [e["asset"] for e in entry["entity"]], rel)
                self.assertTrue([e for e in entry["script"] if e["name"].startswith("sc_bc_")], rel)
        finally:
            shutil.rmtree(out, ignore_errors=True)


class Notawaiter(unittest.TestCase):
    STATE = {"SetFlag", "ResetFlag", "Calc", "GetItem", "RemoveItem", "RemoveGil", "SetEntities", "Encount", "EncountBoss",
             "ChangeMap", "ChangeScript", "SetVehicle", "SysCall", "OrganizePartySlot", "ChangePartySlot", "AutoSave"}

    def test_condensed_scenes_keep_their_state(self):
        """Every condensed scene: no show left, and the same state steps as the original on the same menu answers
        (the kit's script machine; menus answered 0, as the condenser does)."""
        import copy
        import script_machine as W
        checked = 0
        for name in B.NAW_CUT:
            try:
                vanilla = S.load(name)
            except KeyError:
                continue
            cut = copy.deepcopy(vanilla)
            B.condense(cut)
            self.assertLessEqual({o["mnemonic"] for o in cut["Mnemonics"] if o["mnemonic"] in B.SHOW},
                                 {"SetPuppet", "ExecPuppet", "SetPos", "MoveTo", "Move"}, name)       # (where everybody ends up)
            self.assertEqual(len(cut["Mnemonics"]), len(vanilla["Mnemonics"]), name)
            runs = []
            for sc in (vanilla, cut):
                r = W.Run(sc, W.State(), answers=[0] * 50, max_steps=200000)
                runs.append(([(t[1], tuple(t[2][:3]), tuple(t[3][:2])) for t in r.trace if t[1] in self.STATE], r.end))
            self.assertEqual(runs[0], runs[1], name)
            checked += 1
        self.assertGreater(checked, 150)

    def test_condensed_scenes_leave_the_party_where_the_scene_does(self):
        """Every one that a room can start: a barrier sends the party back, a jump over a gap gets it across (the Phantom
        Train's roof), the scene that ends in the castle doesn't leave it at the gate. The people too."""
        import story_walk as SW
        full = SW.StoryWalk(None, world=["Map_10010", "Map_10020"])
        with tempfile.TemporaryDirectory() as out:
            os.makedirs(os.path.join(out, "scenes"))
            for name in B.NAW_CUT:
                try:
                    sc = S.load(name)
                except KeyError:
                    continue
                B.condense(sc)
                with open(os.path.join(out, "scenes", name + ".json"), "w", encoding="utf-8") as f:
                    json.dump(sc, f)
            short = SW.StoryWalk(out, world=["Map_10010", "Map_10020"])
            done = set()
            for room in sorted({r for r in full.maps.values() if r and r.lower() in full.home}):
                for layer in sorted(f[:-5] for f in os.listdir(full.home[room.lower()]) if f.startswith(("ev_e_", "entity_default."))):
                    for n, o, p in SW._Room({}, full.doc(room, layer)).objects:
                        name = full.script_of.get(p.get("script_id")) if p.get("script_id") else None
                        if name not in B.NAW_CUT or (room, name) in done:
                            continue
                        done.add((room, name))
                        at = SW.At(SW.M.State(), room, (n,) + SW.W.cells(o)[0], (layer,) if layer.startswith("ev_") else ())
                        (a, _, one), (b, _, two) = full.scene(at, name), short.scene(at, name)
                        self.assertEqual((b.room, b.cell, b.people, two), (a.room, a.cell, a.people, one), (room, name))
        self.assertGreater(len(done), 80)


class Forest(unittest.TestCase):
    """Divergent Paths turns the forest around before `j` shuffles it: the same doors in the same order, so its links go
    on the remaster's own doors (seed 4242424242, Chaotic: j used to stop at "no PR door")."""

    USUAL = {132: [((28, 7), (133, 5, 8))], 133: [((5, 14), (132, 27, 8)), ((22, 14), (134, 12, 11))],
             134: [((11, 7), ("train",)), ((12, 12), (133, 21, 13))]}

    def test_a_usual_forest_is_left_alone(self):
        self.assertIs(B.forest_unturned(self.USUAL), self.USUAL)

    def test_a_turned_forest_goes_on_the_usual_doors(self):
        turned = {132: [((6, 7), (134, 11, 8))], 133: [((5, 14), (132, 6, 8)), ((22, 14), (134, 3, 11))],
                  134: [((3, 12), ("train",)), ((11, 7), (133, 21, 13))]}
        self.assertEqual(B.forest_unturned(turned), {
            132: [((28, 7), (134, 12, 11))],
            133: [((5, 14), (132, 28, 8)), ((22, 14), (134, 11, 8))],
            134: [((11, 7), ("train",)), ((12, 12), (133, 21, 13))]})


@unittest.skipUnless(HAVE_ROM, "needs the vanilla ROM (BC's input)")
class Flags(unittest.TestCase):
    def doors(self, rom):
        seed = Seed("j", rom)
        try:
            return {(d[0], tuple(d[1])): (d[2] if isinstance(d[2], str) else tuple(d[2])) for d in seed.part("j")["doors"]}, seed
        except Exception:
            seed.close()
            raise

    def test_forest_without_j_reads_as_the_prs_own_doors(self):
        doors, seed = self.doors(bc_output("base", ""))
        seed.close()
        self.assertEqual(doors, {("Map_30421_1", (28, 8)): (352, 1), ("Map_30421_2", (5, 15)): (351, 2),
                                 ("Map_30421_2", (22, 15)): (353, 1), ("Map_30421_3", (10, 8)): (352, 2),
                                 ("Map_30421_3", (16, 8)): "train", ("Map_30421_3", (17, 13)): (351, 2)})

    def test_forest_j_rewires_and_moves_the_train(self):
        doors, seed = self.doors(bc_output("j", "j"))
        try:
            self.assertEqual(sum(1 for v in doors.values() if v == "train"), 1)
            self.assertEqual(doors[("Map_30421_2", (22, 15))], "train")
            self.assertEqual(doors[("Map_30421_1", (28, 8))], (353, 3))          # a new arrival point BC needs
            room = seed.file(B.MAP_REL.format(group="map_30421", folder="Map_30421", sub="Map_30421_3", file="entity_default.json"))
            points = {pr["object_id"]: B._tile(o) for _, o, pr in B._objects(room) if pr.get("object_type") == 0}
            self.assertEqual(points[3], (17, 12))
            walk = seed.script(B.SPRING_WALK)
            self.assertFalse(any(m["mnemonic"] == "SetEntities" for m in walk["Mnemonics"]))
        finally:
            seed.close()

    def test_clock_answer_and_hints(self):
        self.assertEqual(B.clock_answer(bc_output("base", "")), [2, 0, 4])        # vanilla 6:10:50
        seed = Seed("k", bc_output("k", "k"), capture=capture_of("k"))
        try:
            k = seed.part("k")
            self.assertEqual(k["time"], "6:50:30")
            self.assertEqual(len(k["hints"]), 8)
            import script_machine as W
            sc = seed.script(B.CLOCK_SCRIPT)
            for answers, solved in (([2, 4, 2], True), ([2, 0, 4], False), ([2, 4, 1], False)):
                st = W.State()
                r = W.Run(sc, st, answers=answers)
                self.assertEqual(any(t[1] == "Call" and t[2][0] == 53 for t in r.trace), solved, answers)
            lines = seed.lines()
            self.assertIn("The seconds? They're a square times 10.", lines.values())
            zozo = seed.file(B._zozo_rel("Map_30511_7"))
            keys = {p["value"] for _, o, _ in B._objects(zozo) for p in o.get("properties", []) if str(p.get("value")).startswith("BC_EV_k_")}
            self.assertTrue(keys and keys <= set(lines))
        finally:
            seed.close()

    def test_lessfanatical_drops_the_towers_magic_only_script(self):
        seed = Seed("lessfanatical", bc_output("base", ""), tables=["monster_party"])
        try:
            self.assertEqual(len(seed.part("lessfanatical")["parties"]), 18)
            import seed_live as L
            with open(os.path.join(seed.out, *L.MASTER_PATH.split("/"), "monster_party.csv"), encoding="utf-8") as f:
                t = P.Table("monster_party", f.read())
            self.assertFalse([i for i, r in t.rows.items() if r["script_name"] == B.TOWER_SCRIPT])
        finally:
            seed.close()

    def test_doom_gaze_from_the_wheel(self):
        import script_machine as W
        seed = Seed("regionofdoom", bc_output("base", ""))
        try:
            wheel, arrive = seed.script("sc_e_FAoutboard"), seed.script("sc_e_FAoutboard_1")
            st = W.State()
            r = W.Run(wheel, st, answers=[1])                              # (Find Doom Gaze.)
            self.assertEqual(len(r.offered[0]), 3)
            self.assertEqual(r.end[:2], ("ChangeMap", 2))
            self.assertEqual(st.get(B.BC_FLAGS, B.DOOM_SEARCH), 1)
            # (the script machine ends at ChangeScript; the game calls sc_map_10020 there and goes on: start after it)
            a = W.Run(arrive, st, start=4)
            self.assertTrue(a.did("EncountBoss"))
            self.assertEqual(st.get(B.BC_FLAGS, B.DOOM_SEARCH), 0)
            self.assertFalse(W.Run(arrive, st, start=4).did("EncountBoss"))   # the next flight is a flight
            st2 = W.State()
            st2.set(*B.DOOM_GAZE_BEATEN, 1)
            r2 = W.Run(wheel, st2, answers=[0])
            self.assertEqual(len(r2.offered[0]), 2)                        # beaten: the PR's own two choices
        finally:
            seed.close()

    def test_r_recasts_the_recruit_sites(self):
        rom = bc_output("r", "r")
        cap = capture_of("r")
        sites = {label: int(c) for c, label in cap["wor_recruits"].items() if label in B.SITES}
        self.assertGreaterEqual(len(sites), 9)
        seed = Seed("r", rom, capture=cap)
        try:
            done = seed.part("r")["sites"]
            for site, new in sites.items():
                old = B.SITES[site][0]
                if new == old:
                    continue
                self.assertIn(site, done)
                joins = [o["operands"]["sValues"][0] for n in B.SITES[site][1] if os.path.exists(os.path.join(
                         seed.out, "files", *B.script_rel(n).split("/")))
                         for o in seed.script(n)["Mnemonics"] if o["mnemonic"] == "SysCall"]
                self.assertFalse([j for j in joins if j.endswith("：" + B.PR_NAMES[old]) and j.startswith("メンバー加入")], site)
                self.assertGreater(done[site]["sprites"] + done[site]["calls"], 0, site)
        finally:
            seed.close()

    def test_r_puppets_and_npcs_follow_the_recruit(self):
        rom = bc_output("r_mimetime_recast", "r mimetime")
        seed = Seed(f"{BASE} r mimetime", rom, capture=capture_of("r_mimetime_recast"))
        try:
            # A different script has the same name in Map_30680.
            room = "map_30690/Assets/GameAssets/Serial/Res/Map/Map_30690"
            arrival = f"{room}/Map_30690/sc_e_0735_1.json"
            self.assertIn(arrival, seed.files)
            trigger = seed.script("sc_e_0735")["Mnemonics"][2]["operands"]
            self.assertEqual((trigger["iValues"][0], trigger["sValues"][0]), (475, "sc_e_0735_1"))
            self.assertEqual(P.Table("map").rows[475]["map_name"], "Map_30690")
            package = S.load_path(os.path.join(P.VANILLA, room, "package.json"))
            self.assertIn({"name": "sc_e_0735_1", "asset": "Map_30690/sc_e_0735_1"}, package["map"][0]["script"])
            self.assertNotIn(arrival.replace("30690", "30680"), seed.files)

            sites = seed.part("r")["sites"]
            for site, recruit, scripts in (
                ("Mt. Zozo", 14, {"sc_e_0735_1": 7, "sc_e_0735_2": 14, "sc_e_0737": 3}),
                ("Fanatics' Tower", 6, {"sc_e_0776": 9}),
                ("Mobliz", 9, {"sc_e_0650_1": 2, "sc_e_0650_2": 1, "sc_e_0709_2": 3, "sc_e_0709_3": 5}),
                ("Phoenix Cave", 3, {"sc_e_0828_2": 11, "sc_e_0828_3": 5, "sc_e_0828_4": 7}),
            ):
                old, names, layers = B.SITES[site]
                self.assertEqual(sites[site]["now"], recruit)
                calls = [o["operands"]["sValues"][0] for name in names for o in seed.script(name)["Mnemonics"]
                         if o["mnemonic"] == "SysCall"]
                self.assertIn("メンバー加入：" + B.PR_NAMES[recruit - 1], calls, site)
                for name, count in scripts.items():
                    with self.subTest(site=site, script=name):
                        rel = arrival if name == "sc_e_0735_1" else S.rel(name)
                        vanilla = S.load_path(os.path.join(P.VANILLA, rel))
                        actors = [(i, o["operands"]["iValues"][1]) for i, o in enumerate(vanilla["Mnemonics"])
                                  if o["mnemonic"] == "SetPuppet"]
                        self.assertEqual(sum(entity == -(old + 1) for _, entity in actors), count)
                        self.assertEqual(
                            [(i, o["operands"]["iValues"][1]) for i, o in enumerate(seed.file(rel)["Mnemonics"])
                             if o["mnemonic"] == "SetPuppet"],
                            [(i, -recruit if entity == -(old + 1) else entity) for i, entity in actors],
                        )
                for rel in layers:
                    with self.subTest(site=site, layer=rel):
                        vanilla = S.load_path(os.path.join(P.VANILLA, rel))
                        npcs = {o["id"]: p.get("asset_id") for _, o, p in B._objects(vanilla)}
                        self.assertIn(120 + old, npcs.values())
                        self.assertEqual({o["id"]: p.get("asset_id") for _, o, p in B._objects(seed.file(rel))},
                                         {i: 119 + recruit if asset == 120 + old else asset for i, asset in npcs.items()})
        finally:
            seed.close()

    def test_r_keeps_zozo_when_cyan_is_the_reward_or_capture_is_missing(self):
        rom = bc_output("base", "")
        zozo = {B.script_rel(n) for n in B.SITES["Mt. Zozo"][1]}
        for capture in ({"wor_recruits": {"2": "Mt. Zozo"}}, {}):
            with self.subTest(capture=capture):
                seed = Seed("r", rom, capture=capture)
                try:
                    self.assertNotIn("Mt. Zozo", seed.part("r")["sites"])
                    self.assertTrue(zozo.isdisjoint(seed.files))
                finally:
                    seed.close()

    def test_r_name_boxes_follow_the_recast(self):
        """r: a recast site's lines name the newcomer (the PR's placeholder: (UMARO) -> (GAU) in the Sasquatch cave),
        the other speakers stay, and every changed key is one the baseline restores."""
        seed = Seed(f"{BASE} r mimetime notawaiter", bc_output("rmime", "r mimetime notawaiter"), capture=capture_of("rmime"))
        try:
            cha = seed.messages("story_cha_en")
            self.assertEqual(cha["E0790_02_496_a_01"], "(GAU)")
            self.assertNotIn("E0790_02_496_a_02", cha)                                 # Mog's line stays Mog's
            self.assertTrue(set(cha) <= set(B.speaker_keys()))
            self.assertGreater(seed.data["speakers"], 10)
        finally:
            seed.close()

    def test_banon_gives_bcs_two_items(self):
        """notawaiter: Banon's question gives both of BC's items (its skip's `80 item` pair, rerolled with t), not the
        PR's Gauntlet alone, on every path that gave it."""
        import idmap
        rom = bc_output("rmime", "r mimetime notawaiter")
        want = [idmap.item_content(rom[a + 1]) for a in B.BANON_ITEMS]
        seed = Seed(f"{BASE} notawaiter", rom)
        try:
            self.assertEqual(seed.part("notawaiter")["banon"], want)
            gets = [o["operands"]["iValues"][0] for o in seed.script(B.BANON)["Mnemonics"] if o["mnemonic"] == "GetItem"]
            self.assertNotIn(B.GAUNTLET, gets)
            vanilla = sum(1 for o in S.load(B.BANON)["Mnemonics"] if o["mnemonic"] == "GetItem" and
                          o["operands"]["iValues"][0] == B.GAUNTLET)
            self.assertEqual(sorted(gets), sorted(want * vanilla))
            import bc_gifts
            names = [bc_gifts.content_name(item) for item in want]
            self.assertEqual(seed.messages("story_mes_en")["E0062_00_066_a_14"],
                             f"<CT>Obtained {names[0]}!<P>\\n<CT>Obtained {names[1]}!")
        finally:
            seed.close()

    def test_always_on_texts_in_the_prs_lines(self):
        """Every seed: BC's passwords, poem and hints (Sabin's command, the collapsing house) in the PR's own lines, as
        BC made them (recorded by bc_events.prepare); the PR's pages and codes kept, the baseline restores them."""
        rom = bc_output("texts", "")
        seed = Seed(BASE, rom, capture=capture_of("texts"))
        got = capture_of("texts")["texts"]
        try:
            st = seed.messages("story_mes_en")
            self.assertEqual([st[k] for k in B.PASSWORD_KEYS], [f'"{p}"' for p in got["passwords"]])
            poem = st[B.POEM_KEY]
            self.assertTrue(poem.startswith("<CT>") and poem.endswith(B.POEM_PAGE), poem)
            self.assertEqual(poem.count(B.POEM_PAGE), got["poem"].count("<wait 390 frames>"))
            self.assertIn("He is a master of the art of ", st[B.SABIN_KEY])
            self.assertIn("Mt. Kolts", st[B.SABIN_KEY])                                 # the PR's own page stays
            if got.get("house"):
                self.assertNotIn("petrifying", st[B.HOUSE_KEY])
            self.assertTrue(set(B.TEXT_KEYS) <= set(B.story_keys()))
        finally:
            seed.close()

    def test_katn_espers_and_lete_river(self):
        """katn: BC's random starting espers (its code at 0x305000) as GetItem in the opening (not the title's demo), and
        every Lete River roll a fight; a normal seed has neither."""
        import script_machine as W
        import idmap
        rom = bc_output("katn", "", mode="katn")
        espers = B.katn_espers(rom)
        self.assertTrue(4 <= len(espers) <= 7, espers)                     # BC: 4 + 0..2 + 0..1
        out = tempfile.mkdtemp(prefix="bc_events_katn_")
        try:
            import seed_live as L
            msg = os.path.join(out, *L.MESSAGE_PATH.split("/"), "system_en.txt")
            os.makedirs(os.path.dirname(msg), exist_ok=True)
            open(msg, "w").close()
            _, data = B.apply(out, BASE, rom=rom, capture=capture_of("katn"), log=lambda m: None, mode="katn")
            self.assertEqual(data["mode:katn"]["espers"], espers)
            self.assertGreater(data["mode:katn"]["lete_river"], 5)
            opening = json.load(open(os.path.join(out, "files", *B.script_rel(B.OPENING).split("/")), encoding="utf-8"))
            r = W.Run(opening, W.State())
            got = [t[2][0] for t in r.did("GetItem")]
            self.assertEqual(got, [idmap.esper_content(e) for e in espers])
            demo = W.State()
            demo.set("MapLocalVariable", 7, 1)                              # the title's demo: nothing given
            self.assertFalse(W.Run(opening, demo).did("GetItem"))
            raft = json.load(open(os.path.join(out, "files", *B.script_rel(B.LETE_RIVER).split("/")), encoding="utf-8"))
            ms = raft["Mnemonics"]
            self.assertFalse([k for k in range(1, len(ms)) if ms[k]["mnemonic"] == "Branch" and
                              ms[k]["operands"]["sValues"][0] == "MapLocalVariable" and ms[k]["operands"]["iValues"][0] == 3
                              and ms[k - 1]["mnemonic"] == "SetRandomValue"])
        finally:
            shutil.rmtree(out, ignore_errors=True)
        self.assertEqual(B.katn_espers(bc_output("base", "")), [])

    def test_christmas_santa(self):
        """christmas (BC turns it on by date): Santa for Kefka in BC's lines, name boxes and his battle name; the rest
        of the line as the PR's; none of it on another seed."""
        seed = Seed(f"{BASE} christmas", bc_output("base", ""))
        try:
            st = seed.messages("story_mes_en")
            h = B._holiday()
            vanilla = P.messages("story_mes", "en")
            self.assertGreater(len(st), 60)
            for k, v in st.items():
                self.assertNotRegex(v, r"\bKefka\b", k)
                self.assertEqual(v, vanilla[k].replace("Kefka", "Santa"), k)
            cha = seed.messages("story_cha_en")
            self.assertEqual(set(cha.values()), {"Santa"})
            battle_text, battle_cha = B.santa_battle_keys(h)
            self.assertTrue(set(cha) <= set(h["santa_cha"]) | set(battle_cha))
            # his battle speech: every mapped line and name box says Santa (BC's battle-event boxes, by wording)
            self.assertEqual(len(battle_text), 10)
            self.assertEqual(len(battle_cha), 38)
            self.assertEqual(set(battle_text) - set(st), set(), "battle lines without Santa")
            self.assertEqual(set(battle_cha) - set(cha), set(), "battle name boxes without Santa")
            self.assertEqual(st["E0115_01_350_b_02"], vanilla["E0115_01_350_b_02"].replace("Kefka", "Santa"))
            # no battle-scene line of the PR's still names Kefka in its box
            pr_cha = P.messages("story_cha", "en")
            self.assertEqual([k for k, v in pr_cha.items() if v == "Kefka" and "_b_" in k and k not in cha], [])
            self.assertEqual(seed.lines().get("MSG_MON_NAME_275"), "Santa")
            self.assertTrue(set(st) <= set(B.story_keys()) and set(cha) <= set(B.speaker_keys()))
        finally:
            seed.close()
        seed = Seed(BASE, bc_output("base", ""))
        try:
            self.assertNotIn("christmas", seed.data)
        finally:
            seed.close()

    def test_christmas_battle_boxes_are_bcs(self):
        """santa_battle's keys are BC's own: its first battle list (Kefka in the words) and second (the KEFKA: prefix)
        in manage_santa (randomizer.py), 41 boxes; each has its PR line but 0x58 ("Earthquake......?", not in the PR)."""
        import re
        import bc_run
        path = os.path.join(os.path.abspath(bc_run.SRC), "randomizer.py")
        if not os.path.isfile(path):
            self.skipTest(f"no Beyond Chaos source at {path}")
        src = open(path, encoding="utf-8").read()
        body = src[src.index("def manage_santa"):src.index("def manage_spookiness")]
        lists = re.findall(r"for index, offset in \[(.*?)\]:", body, re.S)
        self.assertEqual(len(lists), 2)
        first, second = ({int(i, 16) for i in re.findall(r"\((0x[0-9A-Fa-f]+), *0x[0-9A-Fa-f]+\)", l)} for l in lists)
        b = B._holiday()["santa_battle"]
        self.assertEqual({int(i, 16) for i in b["text"]}, first)
        self.assertEqual({int(i, 16) for i in b["cha"]}, second)
        self.assertEqual(len(first | second), 41)
        self.assertEqual([i for d in (b["text"], b["cha"]) for i, ks in d.items() if not ks], ["0x58"])
        story, cha = P.messages("story_mes", "en"), P.messages("story_cha", "en")
        for keys in b["text"].values():
            for k in keys:
                self.assertRegex(story[k], r"\bKefka\b", k)
        for part in ("cha", "named"):
            for keys in b[part].values():
                for k in keys:
                    self.assertEqual(cha.get(k), "Kefka", k)

    def test_halloween_ghost_lines(self):
        """halloween: the boxes BC points at the Phantom Train's ghost lines say them in the PR (no name box); with
        notawaiter, the 5 boxes in its cut scenes are left (as BC skips them)."""
        h = B._holiday()
        vanilla = P.messages("story_mes", "en")
        ghosts = {vanilla[k] for k in h["spooky_text"].values()}
        counts = {}
        for flags in (f"{BASE} halloween", f"{BASE} halloween notawaiter"):
            seed = Seed(flags, bc_output("base", ""))
            try:
                st = seed.messages("story_mes_en")
                spooky = {k for b in h["spooky"] for k in b["keys"]}
                changed = {k for k in st if k in spooky}
                self.assertTrue(changed)
                self.assertTrue(all(st[k] in ghosts for k in changed))
                cha = seed.messages("story_cha_en")
                self.assertTrue(all(cha[k] == "" for k in changed if k in cha))
                counts[flags] = len(changed)
            finally:
                seed.close()
        self.assertLess(counts[f"{BASE} halloween notawaiter"], counts[f"{BASE} halloween"])

    def test_namingway_on_both_airships(self):
        """Every seed but the cave modes: the renaming NPC in both airship rooms (its script table row), asking "Rename
        lead character?" -> the leader's own naming call; No -> nothing."""
        import seed_live as L
        import script_machine as W
        seed = Seed(BASE, bc_output("base", ""))
        try:
            with open(os.path.join(seed.out, *L.MASTER_PATH.split("/"), "script.csv"), encoding="utf-8", newline="") as f:
                rows = P.Table("script", f.read()).rows
            for name, (group, folder, sub, (x, y), sid) in B.NAMERS.items():
                self.assertEqual(rows[sid]["script_name"], name)
                doc = seed.file(B.MAP_REL.format(group=group, folder=folder, sub=sub, file="entity_default.json"))
                npcs = [(lay["name"], o) for lay, o, pr in B._objects(doc) if pr.get("script_id") == sid]
                self.assertEqual(len(npcs), 1, sub)
                doors = {lay["name"] for lay, o, _ in B._objects(doc) if o["name"] == "PointIn"}
                self.assertEqual(doors, {npcs[0][0]}, "on the level the party walks on")
                ids = [o["id"] for _, o, _ in B._objects(doc)]
                self.assertEqual(len(ids), len(set(ids)), "object ids stay unique")
                sc = seed.file(B.new_rel(name))
                st = W.State()
                st.party = [7, 1]
                self.assertTrue(W.Run(sc, st, answers=[0]).did("SysCall", "名前入力：セリス"))
                self.assertFalse(W.Run(sc, W.State(), answers=[1]).did("SysCall"))
        finally:
            seed.close()
        seed = Seed(f"{BASE} ancientcave", bc_output("base", ""))
        try:
            self.assertNotIn("namingway", seed.data)
        finally:
            seed.close()

    def test_alasdraco_rafters_prop(self):
        """alasdraco: BC's object on the rafters (its opera log) replaces the 4-ton weight in the opera's three event
        layers, when the PR has an asset for it."""
        rom = bc_output("opera2", "alasdraco")
        cap = capture_of("opera2")
        item = cap["opera"].get("rafters")
        self.assertIn(item, {"letter", "book", "rat", "mini statue", "baby", "4 ton weight", "fire"})
        seed = Seed(f"{BASE} alasdraco", rom, capture=cap)
        try:
            part = seed.data["alasdraco"]["rafters"]
            asset = B.RAFTER_ASSETS.get(item)
            if asset and asset != 157:
                self.assertEqual(part["asset"], asset)
                for g, f, sub, name in B.RAFTER_LAYERS:
                    doc = seed.file(B.MAP_REL.format(group=g, folder=f, sub=sub, file=name))
                    assets = {pr.get("asset_id") for _, _, pr in B._objects(doc)}
                    self.assertIn(asset, assets)
                    self.assertNotIn(157, assets)
            else:
                self.assertIsNone(part)
        finally:
            seed.close()

    def test_gau_auto_recruit(self):
        """o/w/t (every preset): Gau stays with the party after his first scene (no run-off), the dried-meat recruit
        marked done, and he rejoins as the Falcon rises; with r the Falcon's character is r's."""
        import script_machine as W
        seed = Seed(BASE, bc_output("base", ""))
        try:
            st = W.State()
            r = W.Run(seed.script(B.GAU_FIRST), st)
            self.assertTrue(r.did("SysCall", "メンバー加入：ガウ"))
            self.assertFalse(r.did("SysCall", "メンバー離脱：ガウ"))
            self.assertEqual(st.get(*B.GAU_RECRUITED), 1)
            falcon = [o["operands"]["sValues"][0] for o in seed.script(B.FALCON_SCENE)["Mnemonics"] if o["mnemonic"] == "SysCall"]
            self.assertIn("メンバー加入：ガウ", falcon)
        finally:
            seed.close()
        seed = Seed("m", bc_output("base", ""))                             # no o/w/t: the PR's own Gau
        try:
            self.assertNotIn("gau", seed.data)
        finally:
            seed.close()

    def test_auction_in_bcs_order(self):
        """Every seed: the auction's sale follows BC's chain (the espers first): Zoneseek while unsold; with both
        espers bought, Cherub Down in the World of Balance and the Hero Ring after the collapse (the model's random
        values are 0: no 50% skip taken)."""
        import script_machine as W
        seed = Seed(BASE, bc_output("base", ""))
        try:
            sc = seed.script(B.AUCTION)

            def sale(**flags):
                st = W.State()
                st.set("ScenarioFlag1", 203, 1)                                  # the auction's open
                for (cat, i), v in flags.get("set", {}).items():
                    st.set(cat, i, v)
                r = W.Run(sc, st, answers=[1, 1, 1])
                return [t[3][0] for t in r.trace if t[1] == "ChangeScript"] or \
                    [t[3][0] for t in r.trace if t[1] == "Msg"][:2]
            self.assertEqual(sale(), ["sc_e_0423"])                                       # Zoneseek
            both = {("ScenarioFlag1", 204): 1, ("ScenarioFlag1", 205): 1}
            self.assertEqual(sale(set=both), ["sc_e_0424"])                               # Cherub Down
            self.assertEqual(sale(set={**both, ("ScenarioFlag2", 41): 1}), ["sc_e_0752"])  # the Hero Ring
            golem = sale(set={("ScenarioFlag1", 205): 1})
            self.assertEqual(golem, ["E0422_99_111_a_01"])     # Golem's own sale (in the dispatcher: no hand-off)
        finally:
            seed.close()

    def test_seed_display_in_the_opening(self):
        """Every seed: the opening's first field dialogue shows BC's seed text (set live: BC:seedinfo)."""
        import script_machine as W
        seed = Seed(BASE, bc_output("base", ""))
        try:
            key = seed.data["seedinfo"]["key"]
            sc = seed.script(B.OPENING_SEED_SCENE)
            calls = {f"BC:seedinfo {key}": lambda st: None}
            r = W.Run(sc, W.State(), syscalls=calls)
            self.assertTrue(r.did("SysCall", f"BC:seedinfo {key}") and r.did("Msg", key))
            self.assertTrue(r.did("Msg", "E0001_04_003_a_01"))
        finally:
            seed.close()

    def race_seed(self, mode, flags, rom):
        """A race's seed folder: (folder, bc_events.json); its scripts by name with race_script."""
        import seed_live as L
        out = tempfile.mkdtemp(prefix=f"bc_events_{mode}_")
        self.addCleanup(shutil.rmtree, out, ignore_errors=True)
        msg = os.path.join(out, *L.MESSAGE_PATH.split("/"), "system_en.txt")
        os.makedirs(os.path.dirname(msg), exist_ok=True)
        open(msg, "w").close()
        _, data = B.apply(out, flags, rom=rom, capture=capture_of("base"), log=lambda m: None, mode=mode)
        self.assertNotIn("failed", data)
        return out, data

    def race_script(self, out, name):
        rel = B.new_rel(name) if name in B.NEW_SCRIPTS else B.script_rel(name)
        with open(os.path.join(out, "files", *rel.split("/")), encoding="utf-8") as f:
            return json.load(f)

    def test_race_modes_end_on_the_end(self):
        """katn ends after Kefka at Narshe is won (not lost), dragonhunt once the 8th dragon falls (not before), as BC's
        do: the music stops and the game's THE END screen comes, a key, the title. No save is offered."""
        import script_machine as W
        THE_END = ("ChangeMap", B.THE_END_MAP, 1, B.THE_END)
        rom = bc_output("base", "")
        for mode in ("katn", "dragonhunt"):
            out, data = self.race_seed(mode, BASE, rom)
            key = data["race_end"][mode]
            r = W.Run(self.race_script(out, B.THE_END), W.State())
            self.assertTrue(r.did("SysCall", f"BC:raceover {key} {mode}") and r.did("Msg", key))
            self.assertEqual(r.black_lines, [])
            order = [t[1] for t in r.trace if t[1] in ("Msg", "Show", "SysCall", "GoToTitle", "OpenSaveWindow")]
            self.assertEqual(order[-2:], ["SysCall", "GoToTitle"])
            self.assertEqual([t[3][0] for t in r.did("SysCall")][-1], "キー入力待ち")
            self.assertNotIn("OpenSaveWindow", order)
            shown = [t[2][1] for t in r.did("SetPuppet")]
            self.assertEqual(shown, [B.PLAYER, B.THE_END_LETTERS, B.THE_END_LETTERS])     # both hidden, then the letters
            if mode == "katn":
                sc = self.race_script(out, B.NARSHE_WON)
                won, lost = W.State(), W.State()
                won.set("ScriptLocalVariable", 0, 1)
                lost.set("ScriptLocalVariable", 0, 2)
                r = W.Run(sc, won)
                self.assertEqual(r.end, THE_END)
                self.assertTrue(r.did("StopBGM"))
                self.assertNotEqual(W.Run(sc, lost).end, THE_END)
            else:
                for name in sorted(B.DRAGONS):
                    sc = self.race_script(out, name)
                    st = W.State()
                    for f in set(B.DRAGONS.values()) - {B.DRAGONS[name]}:      # the other seven beaten: this is the 8th
                        st.set("ScenarioFlag2", f, 1)
                    self.assertEqual(W.Run(sc, st).end, THE_END, name)
                    self.assertNotEqual(W.Run(sc, W.State()).end, THE_END, name)     # this one only: the game goes on

    def test_the_end_is_the_games_own_screen(self):
        """The room, layer, letters and key wait of our last scene are the ones of the game's (sc_e_1032_18)."""
        vanilla = S.load("sc_e_1032_18")["Mnemonics"]
        self.assertIn([B.THE_END_LAYER], [o["operands"]["sValues"][:1] for o in vanilla if o["mnemonic"] == "SetEntities"])
        self.assertIn(B.THE_END_LETTERS, [o["operands"]["iValues"][1] for o in vanilla if o["mnemonic"] == "SetPuppet"])
        self.assertIn(["キー入力待ち"], [o["operands"]["sValues"][:1] for o in vanilla if o["mnemonic"] == "SysCall"])
        row = P.Table("map").rows[B.THE_END_MAP]
        self.assertEqual((row["map_name"], S.rel("sc_e_1032_18").split("/")[-2]), ("Map_40012", "Map_40012"))

    @unittest.skipUnless(HAVE_ROM, "needs the vanilla ROM")
    def test_dragonhunt_starts_on_the_falcon(self):
        """BC's dragon hunt (wor.manage_wor_skip, dragon): Celes, Edgar and Setzer, their stories done, from the Falcon's
        rise; a plain World of Ruin start stays on the ground. The flags are the ones the PR's scenes of it leave."""
        import script_machine as W
        rom = bc_output("dragonhunt", "", mode="dragonhunt")
        out, data = self.race_seed("dragonhunt", " ".join(effective("dragonhunt", "dragonhunt", BASE)), rom)
        part = data["worringtriad"]
        self.assertEqual((sorted(part["party"]), part["falcon"]), ([5, 7, 10], True))
        st = W.State()
        r = W.Run(self.race_script(out, B.OPENING), st)
        self.assertEqual(r.end, ("ChangeMap", *B.FALCON_RISE))
        for f in B.FALCON_STORY:
            self.assertEqual(st.flag(f), 1, f)
        self.assertEqual(st.flag(("ScenarioFlag2", 97)), 0)       # the Falcon: its own scene sets that, further on
        self.assertIn(B.FALCON_LINE[0], data["story"])
        self.assertFalse(B.wor_start(bc_output("worringtriad", "worringtriad"))["falcon"])
        # the story's own scenes, played in their order, leave exactly these flags
        scenes = ["0652", "0653", "0654", "0655", "0656", "0657", "0661", "0662_2", "0665", "0666", "0667_1", "0670", "0671",
                  "0672_1", "0673_2", "0681_2", "0682", "0683", "0684", "0685", "0699_1"]
        on = {}
        for n in scenes:
            for o in S.load("sc_e_" + n)["Mnemonics"]:
                if o["mnemonic"] in ("SetFlag", "ResetFlag") and o["operands"]["sValues"][0].startswith("ScenarioFlag"):
                    on[(o["operands"]["sValues"][0], o["operands"]["iValues"][0])] = o["mnemonic"] == "SetFlag"
        on[("ScenarioFlag2", 88)] = True                          # the second room's water raised (sc_e_0688, a switch)
        self.assertEqual({f for f, v in on.items() if v}, set(B.FALCON_STORY))
        self.assertEqual({f for f, v in on.items() if not v}, set(B.FALCON_STORY_OFF))

    @unittest.skipUnless(HAVE_ROM, "needs the vanilla ROM")
    def test_dragonhunt_puts_two_tower_dragons_in_reach(self):
        """BC's gold and skull dragons stand in the Zone Eater and at Owzer's too: talked to, the tower's own fight, whose
        win counts as the tower's (gone from both places) and, as the 8th, ends the race."""
        import script_machine as W
        rom = bc_output("dragonhunt", "", mode="dragonhunt")
        out, data = self.race_seed("dragonhunt", " ".join(effective("dragonhunt", "dragonhunt", BASE)), rom)
        self.assertEqual(data["mode:dragonhunt"]["elsewhere"], sorted(B.DRAGON_SPOTS))
        for name, (win, _, room, tile, map_script, sprite, party, row) in B.DRAGON_SPOTS.items():
            beaten = ("ScenarioFlag2", B.DRAGONS[win])
            fight = [t for t in W.Run(self.race_script(out, name), W.State()).trace if t[1] == "EncountBoss"]
            self.assertEqual([(t[2][0], t[3][0]) for t in fight], [(party, name + "_1")])
            tower = [o["operands"]["iValues"][0] for o in S.load(win[:-2])["Mnemonics"] if o["mnemonic"] == "EncountBoss"]
            self.assertEqual(tower, [party])
            st = W.State()
            self.assertIn(B.DRAGON_LAYER, [t[3][0] for t in W.Run(self.race_script(out, map_script), st).did("SetEntities")])
            r = W.Run(self.race_script(out, name + "_1"), st)
            self.assertEqual(st.flag(beaten), 1)
            self.assertIn(B.DRAGON_ENTITY, [t[2][1] for t in r.did("SetPuppet")])
            self.assertNotIn(B.DRAGON_LAYER, [t[3][0] for t in W.Run(self.race_script(out, map_script), st).did("SetEntities")])
            for f in B.DRAGONS.values():
                st.set("ScenarioFlag2", f, 1)
            self.assertEqual(W.Run(self.race_script(out, name + "_1"), st).end[3], B.THE_END)
        # the step before the portrait at Owzer's starts the skull dragon's fight, then is the game's own again
        portrait = self.race_script(out, B.PORTRAIT)
        self.assertTrue(W.Run(portrait, W.State()).did("EncountBoss"))
        st = W.State()
        st.set("ScenarioFlag2", 220, 1)
        self.assertFalse(W.Run(portrait, st).did("EncountBoss"))

    def test_strangejourney_is_a_notawaiter_game(self):
        """BC turns notawaiter on with strangejourney (options.py activate_flags): a strangejourney seed's flags
        string doesn't list it, yet its scenes are cut and its Mobliz letters go at once, as in BC."""
        seed = Seed(f"{BASE} strangejourney", bc_output("base", ""))
        try:
            self.assertIn("notawaiter", seed.data["flags"])
            self.assertIn("notawaiter", seed.data)
            self.assertIn(B.script_rel(B.LETTERS), seed.files)
        finally:
            seed.close()
        seed = Seed(BASE, bc_output("base", ""))
        try:
            self.assertNotIn("notawaiter", seed.data["flags"])
        finally:
            seed.close()

    def test_strangejourneys_scenes_take_any_party(self):
        """BC's "Strange" lines (tables/skipevents.txt): the cafe with whoever is there, Shadow and a party of four, the
        Fanatics' Tower open and without its rule, nothing that shakes on behind a shuffled door."""
        import script_machine as W
        import seed_live as L
        seed = Seed(f"{BASE} strangejourney", bc_output("base", ""), tables=["monster_party"])
        try:
            self.assertEqual([], seed.data.get("failed", []))
            cafe = seed.script(B.CAFE)["Mnemonics"]
            cast = {o["operands"]["iValues"][1] for o in cafe if o["mnemonic"] == "SetPuppet"}
            self.assertFalse(cast & set(B.CAST), "one of the vanilla party is asked for by name")
            for party, joins in (([1, 2, 3], True), ([1, 2, 3, 4], False)):
                st = W.State()
                st.party = party
                r = W.Run(seed.script(B.SHADOW_JOINS), st, start=43)              # (Yes.)
                self.assertEqual(joins, bool(r.did("SysCall", "メンバー加入：シャドウ")), party)
                self.assertTrue(st.get("ScenarioFlag1", 71))
            tower = seed.script(B.HIDDEN_DOOR)["Mnemonics"]
            self.assertEqual("Jump", tower[1]["mnemonic"])
            for name, k in B.SHAKES.items():
                self.assertNotEqual("Shake", seed.script(name)["Mnemonics"][k]["mnemonic"])
            with open(os.path.join(seed.out, *L.MASTER_PATH.split("/"), "monster_party.csv"), encoding="utf-8") as f:
                rows = P.Table("monster_party", f.read()).rows
            self.assertFalse([i for i, r in rows.items() if r["script_name"] == B.TOWER_SCRIPT])
        finally:
            seed.close()

    def test_mobliz_letters_at_once(self):
        import script_machine as W
        seed = Seed("notawaiter", bc_output("base", ""))
        try:
            sc = seed.script(B.LETTERS)
            calls = {"BC:pay 2500": lambda st: st.set("MapLocalVariable", 0, 1)}
            st = W.State()
            st.set("ScenarioFlag2", 247, 1)                                  # the first letter in hand
            r = W.Run(sc, st, answers=[0], syscalls=calls)
            self.assertTrue(r.did("SysCall", "BC:pay 2500"))
            self.assertTrue(all(st.get(c, i) == 1 for c, i in B.LETTER_FLAGS))
            st2 = W.State()                                                  # no letter yet: the PR's own line
            self.assertFalse(W.Run(sc, st2, answers=[0], syscalls=calls).did("SysCall", "BC:pay 2500"))
        finally:
            seed.close()

    def test_mimetime_spot_and_recruits_captured(self):
        rom = bc_output("mimetime", "mimetime")
        self.assertEqual(B.gogo_spot(rom), {"map": 0x80, "x": 76, "y": 31, "sprite": 5, "direction": 1})   # Duncan's, as Sabin
        self.assertIsNone(B.gogo_spot(bc_output("base", "")))
        cap = capture_of("mimetime")
        self.assertTrue(cap.get("wor_recruits"))            # BC's character per recruit site (prepare)

    def test_mimetime_places_gogo_in_bcs_disguise(self):
        """BC's Gogo (Duncan's cabin, as Sabin): his NPC in the WoR room's own layer, the script table row for his talk
        script, the talk (Zone Eater's recruit with Sabin along, else the PR's brush-off), the room showing him only in
        the World of Ruin until he's found, and the Zone Eater holding Gau instead."""
        import seed_live as L
        import script_machine as W
        seed = Seed(f"{BASE} mimetime", bc_output("mimetime", "mimetime"), capture=capture_of("mimetime"))
        try:
            part = seed.part("mimetime")
            self.assertEqual((part["room"], part["tile"], part["disguise"]), ("Map_20401_1", [75, 31], 6))
            sid, name = B.GOGO_IDS[0x80], "sc_bc_gogo_80"
            layer = seed.file(B.MAP_REL.format(group="map_20401", folder="Map_20401", sub="Map_20401_1",
                                               file=B.GOGO_LAYER + ".json"))
            (npc,) = layer["layers"][0]["objects"]
            props = {p["name"]: p["value"] for p in npc["properties"]}
            self.assertEqual((props["asset_id"], props["script_id"]), (119 + 6, sid))
            with open(os.path.join(seed.out, *L.MASTER_PATH.split("/"), "script.csv"), encoding="utf-8", newline="") as f:
                self.assertEqual(P.Table("script", f.read()).rows[sid]["script_name"], name)
            talk = seed.file(B.new_rel(name))
            st = W.State()
            st.party = [6, 1]
            r = W.Run(talk, st)
            self.assertTrue(r.did("SysCall", "メンバー加入：ゴゴ"))
            self.assertEqual(st.get(B.BC_FLAGS, B.GOGO_FOUND), 1)
            self.assertTrue([t for t in r.did("SetPuppet") if t[2][1] == props["entity_id"]], "he goes once he's joined")
            st = W.State()
            st.party = [1, 2]
            r = W.Run(talk, st)
            self.assertFalse(r.did("SysCall", "メンバー加入：ゴゴ"))
            self.assertTrue(r.did("Msg", B.GOGO_WRONG))
            room = seed.script("sc_map_20401_1")
            for wor, found, shown in ((0, 0, False), (1, 0, True), (1, 1, False)):
                st = W.State()
                st.set("ScenarioFlag2", 41, wor)
                st.set(B.BC_FLAGS, B.GOGO_FOUND, found)
                self.assertEqual(bool(W.Run(room, st).did("SetEntities", B.GOGO_LAYER)), shown, (wor, found))
            joins = [o["operands"]["sValues"][0] for o in seed.script(B.GOGO_ZONE)["Mnemonics"] if o["mnemonic"] == "SysCall"]
            self.assertFalse([j for j in joins if j.endswith("ゴゴ")], joins)
            self.assertTrue([j for j in joins if j.endswith("ガウ") or j.startswith("BC:join 12")], joins)
            said = [o["operands"]["sValues"][0] for o in seed.script(B.GOGO_ZONE)["Mnemonics"] if o["mnemonic"] == "Msg"]
            self.assertEqual(said, ["E0241_00_001_b_01", "E0241_00_001_b_02", "E0241_00_001_b_03"])   # Gau's own words
        finally:
            seed.close()

    def test_alasdraco_casts_the_opera_in_the_prs_words(self):
        """alasdraco: BC's cast (captured as BC sets its dialogue variables) in the PR's own opera lines: names,
        factions, pronouns, the thrown item; every line keeps its codes (the sung lines' timing), none is left with a
        vanilla role name, and a cast name that is another role's ("Draco" as Ralse) isn't swapped twice."""
        import re
        import seed_live as L
        rom = bc_output("opera", "alasdraco")
        cap = capture_of("opera")
        v = cap["opera"]["vars"]
        seed = Seed(f"{BASE} alasdraco", rom, capture=cap)
        try:
            self.assertEqual(seed.part("alasdraco")["cast"]["Maria"], v["maria"])
            story = {}
            with open(os.path.join(seed.out, *L.MESSAGE_PATH.split("/"), "story_mes_en.txt"), encoding="utf-8") as f:
                for line in f.read().splitlines():
                    k, t = line.split("\t", 1)
                    story[k] = t
            vanilla = P.messages("story_mes", "en")
            codes = lambda t: re.findall(r"<[^>]+>|\\n|\(FULL_SPACE\)", t)   # noqa: E731
            sung = {k: t for k, t in story.items() if k in B.OPERA_LINES}      # (a seed changes other lines too: the hints)
            self.assertGreater(len(sung), 40)
            for k, t in sung.items():
                self.assertEqual(codes(t), codes(vanilla[k]), k)
            line = story["E0315_02_114_a_01"]
            for want in (v["maria"], v["draco"], v["operawest"]):
                self.assertIn(want, line)
            self.assertIn(f"of {v['dracoeir']} love", line)
            ralse = story["E0318_02_118_c_02"]
            self.assertIn(f"{v['ralsetitle']} {v['ralse']}", ralse)                     # e.g. "Sir Draco", not re-swapped
            self.assertIn(v["operaitem"], story["E0137_00_113_a_02"])
            cha = seed.messages("story_cha_en")                                         # the name boxes
            self.assertEqual(cha["E0315_00_112_a_01"], v["impresario"][0].upper() + v["impresario"][1:])
            self.assertTrue(set(cha) <= set(B.speaker_keys()))
            for k in B.OPERA_LINES:
                if k.startswith("SPEAKER_") or k not in story:
                    continue
                for role in ("Maria", "Ralse", "Impresario", "impresario"):
                    if role.lower() not in {x.lower() for x in (v["maria"], v["draco"], v["ralse"], v["impresario"])}:
                        self.assertNotRegex(story[k], rf"\b{role}\b", k)
        finally:
            seed.close()

    def test_airship_from_the_stables_and_the_wheel(self):
        import script_machine as W
        seed = Seed("airship", bc_output("base", ""))
        try:
            st = W.State()
            st.set("ScenarioFlag3", 36, 1)                                 # past the chocobo tutorial
            r = W.Run(seed.script("sc_chocobo_20071_1"), st, answers=[0])
            self.assertEqual(r.end, ("ChangeMap", 1, 1, "sc_e_BJoutboard_1"))
            self.assertEqual([t[2][:4] for t in r.did("SetVehicle")], [[B.BLACKJACK, 1, 85, 111]])
            self.assertFalse(r.did("RemoveGil"))
            r = W.Run(seed.script("sc_chocobo_20481_1"), st, answers=[0])
            self.assertEqual(r.end, ("ChangeMap", 2, 1, "sc_e_FAoutboard_1"))
            self.assertEqual(r.did("SetVehicle")[0][2][:4], [B.FALCON, 2, 62, 38])
            no = W.Run(seed.script("sc_chocobo_20071_1"), W.State(), answers=[1])
            self.assertEqual(no.end, ("Exit",))
            wheel = W.State()
            wheel.set("TreasureFlag4", 135, 1)                            # the Blackjack placed: the wheel's menu
            r = W.Run(seed.script("sc_e_BJoutboard"), wheel, answers=[1])
            self.assertEqual(len(r.offered[0]), 3)                          # the Floating Continent before it rose
            self.assertTrue(any(t[1] == "SetVehicle" and t[2][0] == B.FALCON for t in W.Run(seed.script("sc_e_0607_13"), W.State()).trace))
        finally:
            seed.close()

    def test_worringtriad_starts_in_the_world_of_ruin(self):
        import seed_live as L
        import script_machine as W
        seed = Seed("worringtriad", bc_output("worringtriad", "worringtriad"))
        try:
            part = seed.part("worringtriad")
            self.assertEqual(part["party"], [7])                       # Celes
            with open(os.path.join(seed.out, *L.MASTER_PATH.split("/"), "character_status.csv"), encoding="utf-8", newline="") as f:
                self.assertEqual(P.Table("character_status", f.read()).rows[1]["mes_id_name"], "MSG_CHAR_NAME_01")   # not "??????"
            self.assertEqual(part["levels"]["7"], 24)                  # BC's see-saw: Strago 24 / Mog 25 averaged, +0
            self.assertEqual(part["free"], 12)                         # Gau (commands randomized: BC's free character)
            self.assertEqual(part["gil"], 50000)
            self.assertEqual(part["espers"], 12)
            sc = seed.script(B.OPENING)
            demo = W.State()
            demo.set("MapLocalVariable", 7, 1)                         # the title's attract demo
            r = W.Run(sc, demo, start=2)
            self.assertFalse(r.did("SysCall", "BC:join 7 24"))
            self.assertEqual(r.end[0], "ChangeMap")
            self.assertNotEqual(r.end[1], 2)
            st = W.State()
            r = W.Run(sc, st, start=2)
            self.assertEqual(r.end[:3], ("ChangeMap", 2, 2))            # the WoR's map, Albrook's arrival
            self.assertTrue(r.did("SysCall", "BC:join 7 24"))
            self.assertTrue(r.did("SysCall", "BC:join 12 26"))
            self.assertTrue(r.did("SysCall", "BC:gil 50000"))
            self.assertEqual(st.get("ScenarioFlag2", 41), 1)           # after the collapse
            self.assertEqual(st.get("ScenarioFlag2", 97), 0)           # no Falcon yet
            self.assertEqual(st.get("ScenarioFlag3", 47), 0)           # nobody is in the light maze: the menu opens
            self.assertEqual(st.get("ScenarioFlag1", 25), 0)           # battles run their own script, not sc_b_0036's
            self.assertGreater(sum(t[2][1] for t in r.did("GetItem")), 600)
        finally:
            seed.close()


if __name__ == "__main__":
    unittest.main()
