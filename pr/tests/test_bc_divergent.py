"""Divergent Paths (tools/bc_divergent*.py): the scenario told in the remaster's own scenes, played offline.

  .venv/Scripts/python -m unittest tests.test_bc_divergent -v      (about a minute and a half; needs the vanilla ROM and pr/vanilla)
  BC_ALL_ORDERS=1 ...                                              every order of the three ways, instead of two
"""
import copy
import itertools
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PR = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PR, "tools"))
import kitpath  # noqa: E402,F401
import prdata as P  # noqa: E402
import bc_basedata  # noqa: E402
import bc_divergent as D  # noqa: E402
import bc_events as E  # noqa: E402
import bc_divergent_story as V  # noqa: E402
import pr_script as S  # noqa: E402
import scene_recast as R  # noqa: E402
import script_machine as M  # noqa: E402
import story_walk as SW  # noqa: E402

FLAG = "thescenarionottaken"
F1 = "ScenarioFlag1"
TERRA, LOCKE, CYAN, SHADOW, EDGAR, SABIN, CELES, GAU, BANON = 1, 2, 3, 4, 5, 6, 7, 12, 15
# the story's flags after the raft, as the walk from the New Game leaves them
SO_FAR = [*range(1, 25), 26, 27, 28, *range(33, 41), *range(42, 49), 50, 79, 98, 99, 101, 102, 547]
CELLAR, CAVE = "Map_20071_12", "Map_30031_1"


def flag(n, value=1):
    return lambda at: at.state.get(F1, n) == value


def levers(at):
    return [at.state.get(F1, n) for n in (120, 121, 122)] == [1, 0, 1]


# a way: (its first scene, the goals on it, the scenes it must go through, rooms with no part in it)
WAYS = {
    "Terra": ("sc_e_0087", [flag(V.TERRA_IN)], ("sc_e_0223", "sc_e_0239_b", "sc_e_0246", "sc_e_1502_3"), ()),
    "Sabin": ("sc_e_0094", [levers, flag(V.SABIN_IN)],
              ("sc_e_0099", "sc_e_0110", "sc_e_0125", "sc_e_0161", "sc_e_0202", "sc_e_0214", "sc_e_0247", "sc_e_0248"), ()),
    "Locke": ("sc_e_0066", [flag(61), flag(V.LOCKE_IN)],
              ("sc_bc_dv_cafe", "sc_e_0078", "sc_e_0083", "sc_bc_dv_shadow", "sc_e_0086", "sc_e_0088", "sc_e_0089", "sc_e_0093"),
              ("Map_30040", "Map_30041_1")),           # (as a soldier he could go for a stroll over Mt. Kolts)
}


def gau(at):
    """Gau comes in a fight on the Veldt, when Banon and Terra are there."""
    return [("a fight on the Veldt", "sc_e_0239")] if (at.room == "Map_10010" and BANON in at.state.party
                                                        and not at.state.get(F1, 126)) else []


@unittest.skipUnless(os.path.exists(P.VANILLA_ROM) and os.path.isdir(P.VANILLA), "needs the vanilla ROM and pr/vanilla")
class Scenario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = D.scenario(bc_basedata.vanilla_rom())
        cls.walks = {}

    @classmethod
    def walk(cls, flags=""):
        """The seed's files with these flags beside the scenario's, and a player in them."""
        if flags not in cls.walks:
            folder = tempfile.TemporaryDirectory()
            cls.addClassCleanup(folder.cleanup)
            os.makedirs(os.path.join(folder.name, "message", *"Assets/GameAssets/Serial/Data/Message".split("/")))
            E.apply(folder.name, f"{FLAG} {flags}".strip(), cls.rom, None, "", {}, mode="normal")
            cls.walks[flags] = SW.StoryWalk(folder.name, world=["Map_10010"], scripts={v: k for k, v in V.OWN_IDS.items()},
                                            names=R.NAMES, instead=gau, won={44: [52], 41: [53]})    # (the clothes he steals)
        return cls.walks[flags]

    @staticmethod
    def hub(w):
        st = M.State()
        st.party, st.roster = [TERRA, EDGAR, SABIN, BANON], {TERRA, LOCKE, CYAN, EDGAR, SABIN, BANON}
        for n in SO_FAR:
            st.set(F1, n, 1)
        return w.scene(st, "sc_e_0065_1", "Map_30390")[0]

    def go(self, w, at, who, without=()):
        """One way, from its first scene to its last, `without` those of its scenes that a flag drops. -> (where that leaves
        everyone, the scenes on it)"""
        first, goals, through, closed = WAYS[who]
        w.closed = set(closed)
        at, _, played = w.scene(at, first)
        scenes = [s for _, s in played]
        for goal in goals:
            way, at = w.play(at, goal, limit=900)
            scenes += [s for _, s in way]
        self.assertEqual([s for s in through if s not in scenes and s not in without], [], f"{who}'s way doesn't go through these")
        return at, scenes

    def test_every_way_leads_to_the_meeting_in_narshe(self):
        orders = [("Terra", "Sabin", "Locke"), ("Locke", "Sabin", "Terra")]
        for order in itertools.permutations(WAYS) if os.environ.get("BC_ALL_ORDERS") else orders:
            with self.subTest(order=order):
                w = self.walk()
                at = self.hub(w)
                for who in order:
                    self.assertEqual((at.room, at.state.party), ("Map_40012", [29]))        # the moogle chooses
                    at, _ = self.go(w, at, who)
                self.assertEqual(at.room, "Map_20030")                                     # the battle above Narshe
                self.assertLessEqual({TERRA, LOCKE, CYAN, EDGAR, SABIN, CELES, GAU}, at.state.roster)
                self.assertFalse({SHADOW, BANON} & at.state.roster)

    def test_every_other_story_flag_leaves_the_ways_open(self):
        """The short version (notawaiter), the shuffled forest (j) and the rest. With o, w or t Gau joins at once."""
        w = self.walk("shadowstays h d j k airship r mimetime notawaiter alasdraco christmas halloween o w t")
        at = self.hub(w)
        for who in ("Sabin", "Locke", "Terra"):
            at, _ = self.go(w, at, who, without=("sc_e_0239_b",))
        self.assertEqual(at.room, "Map_20030")

    def test_shadow_goes_with_them_as_far_as_the_guards(self):
        w = self.walk()
        w.closed = set(WAYS["Locke"][3])
        at, _, _ = w.scene(self.hub(w), "sc_e_0066")
        _, at = w.play(at, flag(61), limit=900)
        _, at = w.play(at, lambda at: SHADOW in at.state.party, limit=20)
        self.assertEqual(set(at.state.party), {LOCKE, CELES, SHADOW})
        way, at = w.play(at, lambda at: SHADOW not in at.state.party, limit=60)
        self.assertEqual((way[-1][1], set(at.state.party)), ("sc_e_0088", {LOCKE, CELES}))

    def test_locke_does_not_leave_without_celes(self):
        w = self.walk()
        at, _, _ = w.scene(self.hub(w), "sc_e_0066")
        beyond = {}
        for free in (0, 1):
            for n in (59, 60, 61, V.CELES_FREE, 63):
                at.state.set(F1, n, free)
            at.state.set(V.OWN_FLAGS, V.TUNNEL_ARMOR, free)
            here = SW.At(copy.deepcopy(at.state), CAVE, (1, 55, 32))
            here, _, _ = w.scene(here, "sc_map_" + CAVE[4:])
            beyond[free] = {p.room for p in w.around(here)[0]}
        self.assertNotIn("Map_30030", beyond[0])
        self.assertIn("Map_30030", beyond[1])

    def test_the_merchant_and_the_ferry_man_can_be_spoken_to(self):
        w = self.walk()
        at, _, _ = w.scene(self.hub(w), "sc_e_0094")
        self.assertIn("sc_bc_dv_merchant", {s for _, s, _ in w.around(at)[1]})
        at = SW.At(at.state, "Map_20121_4", (2, 17, 1))
        at, _, _ = w.scene(at, "sc_map_20121_4")
        self.assertIn("sc_e_0248", {s for _, s, _ in w.around(at)[1]})

    def test_nobody_plays_a_part_his_picture_lacks(self):
        ctx = E.Ctx(tempfile.gettempdir(), FLAG, self.rom)
        E.NEW_SCRIPTS.update(V.OWN_ROOMS)
        for piece in V.SCENES:
            piece(ctx)
        lacks = {}
        for name, (_, script) in ctx.scripts.items():
            for who in (TERRA, LOCKE, CYAN, SHADOW, EDGAR, SABIN, CELES, GAU, BANON):
                new = R.missing_poses(script, who)
                if new and new != (R.missing_poses(S.load(name), who) if name in S.index() else {}):
                    lacks[name, who] = new
        for (_, _, _, layer), faces in V.FIGURES.items():
            script = layer.replace("ev_", "sc_").replace("_1.json", "").replace(".json", "")
            for entity, look in faces.items():
                if script in ctx.scripts:
                    new = R.missing_poses(ctx.script(script), look - 119, entity=entity)
                    if new:
                        lacks[script, entity] = new
        self.assertEqual(lacks, {})

    def test_every_script_it_changes_is_listed(self):
        ctx = E.Ctx(tempfile.gettempdir(), FLAG, self.rom)
        E.NEW_SCRIPTS.update(V.OWN_ROOMS)
        for piece in V.SCENES:
            piece(ctx)
        changed = {n for n, (_, sc) in ctx.scripts.items() if n in S.index() and json.dumps(sc) != json.dumps(S.load(n))}
        self.assertEqual(changed, set(V.scripts()))


if __name__ == "__main__":
    unittest.main()
