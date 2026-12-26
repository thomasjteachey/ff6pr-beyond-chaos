"""Offline tests for a seed's colors, dance scenes, flashes and scrolling (tools/bc_looks.py).

  pr/.venv/Scripts/python -m unittest discover -s pr/tests -p "test_bc_looks.py" -v

  * the rule read out of each of BC's palette transformers gives BC's own colors: every color by brightness and for all
    alike, and by hue every color of the palette it was made from
  * what's written for a seed: rooms, battle backgrounds, the World of Ruin, the esper world, attacks and weapons; a
    palette BC colors twice; one another patch changes afterwards; the dances' scenes; the two comfort options
"""
import json
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PR = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PR, "tools"))
import kitpath  # noqa: E402,F401
import bc_looks as L  # noqa: E402
import palette_swap  # noqa: E402

BC_FILES = os.path.join(PR, "plugin", "BcPlugin", "BcLooks.cs")


def parts(color):
    return color & 31, color >> 5 & 31, color >> 10 & 31


def word(rgb):
    return rgb[0] | rgb[1] << 5 | rgb[2] << 10


def bc_utils():
    """BC's own utils module (its tables come from its folder)."""
    import bc_run
    src, cwd = os.path.abspath(bc_run.SRC), os.getcwd()
    if not os.path.exists(os.path.join(src, "utils.py")):
        raise unittest.SkipTest("no Beyond Chaos source")
    if src not in sys.path:
        sys.path.append(src)
    os.chdir(os.path.abspath(bc_run.HOME) if os.path.isdir(bc_run.HOME) else src)
    try:
        import utils
    finally:
        os.chdir(cwd)
    return utils


class Rules(unittest.TestCase):
    """A Swap is BC's transformer."""

    def setUp(self):
        self.utils = bc_utils()
        self.random = random.Random(5)

    def palette(self, n):
        return [self.random.randrange(0x8000) for _ in range(n)]

    def same(self, transformer, swap, colors):
        got = [word(swap.map5(*parts(c))) for c in colors]
        self.assertEqual(got, list(transformer(colors)))
        self.assertEqual(self.read(swap.text(), colors), got, "the text says the same")

    @staticmethod
    def read(text, colors):
        """The text's colors, worked out from the text alone (PrKit/PaletteSwap.cs reads the same one)."""
        _, places, rules = text.split(":")
        swap = palette_swap.Swap([int(p) for p in places], [(int(r[0]), int(r[1:])) for r in rules.split(",")])
        return [word(swap.map5(*parts(c))) for c in colors]

    def test_one_rule_for_all(self):
        for always in (True, None):
            for _ in range(20):
                t = self.utils.get_palette_transformer(always=always)
                self.same(t, L.swap_of(t, False), self.palette(200))

    def test_by_brightness(self):
        for _ in range(20):
            t = self.utils.get_palette_transformer(basepalette=self.palette(0x30), use_luma=True)
            self.same(t, L.swap_of(t, False), self.palette(200))

    def test_by_hue(self):
        for _ in range(60):
            raw = self.palette(8)
            t = self.utils.get_palette_transformer(basepalette=raw)
            self.same(t, L.swap_of(t, True), raw)

    def test_several_palettes_as_one(self):
        """An effect of two animations: the first palette's colors keep its rules, the second's take their own where
        the first has none."""
        red, blue = palette_swap.Swap.by_hue({7: (2, 0)}), palette_swap.Swap.by_hue({7: (1, 0), 3: (4, 10)})
        both = palette_swap.merged([red, blue])
        self.assertEqual(both.rules[both.places[7]], (2, 0))
        self.assertEqual(both.rules[both.places[3]], (4, 10))
        self.assertIs(palette_swap.merged([red]), red)


class Capture(unittest.TestCase):
    """prepare(): what BC's functions leave in capture["colors"]."""

    def test_places(self):
        import io
        import types
        utils = bc_utils()
        rom = io.BytesIO(bytes(random.Random(1).randrange(256) for _ in range(0x130000)))

        def animations():
            raw = []
            for i in range(3):
                rom.seek(L.ANIMATIONS + 16 * i)
                raw.append([int.from_bytes(rom.read(2), "little") & 0x7FFF for _ in range(8)])
            for p in raw:
                fake.get_palette_transformer(basepalette=p)(p)
        fake = types.SimpleNamespace(get_palette_transformer=utils.get_palette_transformer, outfile_rom_buffer=rom,
                                     manage_colorize_animations=animations)
        was = sys.modules.get("randomizer")
        sys.modules["randomizer"] = fake
        try:
            capture = {}
            L.prepare(capture)
            fake.manage_colorize_animations()
            rom.seek(L.RUIN)
            raw = [int.from_bytes(rom.read(2), "little") & 0x7FFF for _ in range(4)]
            fake.get_palette_transformer(always=True)(raw)
        finally:
            if was is None:
                del sys.modules["randomizer"]
            else:
                sys.modules["randomizer"] = was
        self.assertEqual([at for at, _, _ in capture["colors"]], [L.ANIMATIONS, L.ANIMATIONS + 16, L.ANIMATIONS + 32, L.RUIN])


class Files(unittest.TestCase):
    """build(): the seed's file."""

    def setUp(self):
        self.vanilla = bytearray(0x300000)
        self.vanilla[L.MAPS + L.MAP_SIZE * L.ESPER_WORLD + L.MAP_PALETTE] = 0x40 | 22
        self.rom = bytearray(self.vanilla)
        self.made, self.notes = [], []

    def color(self, at, swap, count):
        """BC colors `count` colors at `at`."""
        raw = [self.rom[at + 2 * i] | self.rom[at + 2 * i + 1] << 8 for i in range(count)]
        new = [word(swap.map5(*parts(c))) for c in raw]
        for i, c in enumerate(new):
            self.rom[at + 2 * i:at + 2 * i + 2] = c.to_bytes(2, "little")
        self.made.append((at, swap, new))

    def fill(self, at, count):
        for i in range(count):
            self.rom[at + 2 * i:at + 2 * i + 2] = ((i * 977 + 5) & 0x7FFF).to_bytes(2, "little")

    def build(self, flags):
        with tempfile.TemporaryDirectory() as out:
            info = L.build(out, {"colors": self.made}, bytes(self.rom), bytes(self.vanilla), flags, self.notes.append)
            path = os.path.join(out, L.FILE)
            if not os.path.exists(path):
                self.assertIsNone(info)
                return None
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)

    def grade(self, d, sheet):
        return d["grades"][d["sheets"][sheet]]

    def test_nothing_changed(self):
        self.assertIsNone(self.build("m s"))

    def test_rooms_and_backgrounds(self):
        one, two = palette_swap.Swap.all(3, -40), palette_swap.Swap.all(5, 12)
        room, ground = L.FIELD + 0x100 * 24, L.BACKDROP + 0x60 * 24
        for at, n in ((room, 0x80), (ground, 0x30), (L.RUIN, 0x80)):
            self.fill(at, n)
        self.color(room, one, 0x80)
        self.color(ground, one, 0x30)
        self.color(ground, two, 0x30)                    # colored twice: one after the other
        self.color(L.RUIN, two, 0x80)
        d = self.build("c")
        import ff6_palettes
        rooms = ff6_palettes.Colors().use["field"]["24"]
        self.assertTrue(rooms)
        for sheet in rooms:
            self.assertEqual(self.grade(d, sheet), "swap:0:3-40")
        self.assertEqual(self.grade(d, "wmap_chip_001"), "swap:0:5+12")
        self.assertNotIn("wmap_chip_000", d["sheets"])   # BC leaves the World of Balance alone
        self.assertEqual(d["sheets"]["map398_pal_anim"], "")
        self.assertEqual({b["grade"] for b in d["backgrounds"].values()}, {"swap:0:3-40>swap:0:5+12"})
        self.assertIn({"asset": "bg_ff6_28", "grade": "swap:0:3-40>swap:0:5+12"}, d["backgrounds"].values())

    def test_changed_again(self):
        at = L.FIELD + 0x100 * 24
        self.fill(at, 0x80)
        self.color(at, palette_swap.Swap.all(3, -40), 0x80)
        self.rom[at] ^= 1
        self.assertIsNone(self.build("c"))
        self.assertTrue(any("changed again" in n for n in self.notes))

    def test_esper_world(self):
        at = L.MAPS + L.MAP_SIZE * L.ESPER_WORLD + L.MAP_PALETTE
        self.rom[at] = 0x40 | 34
        d = self.build("c p")
        self.assertEqual([s for s in d["sheets"] if d["sheets"][s]], ["map217"])
        self.fill(L.FIELD + 0x100 * 34, 0x80)            # the palette it takes is one BC colored
        self.color(L.FIELD + 0x100 * 34, palette_swap.Swap.all(2, 0), 0x80)
        self.assertTrue(self.grade(self.build("c p"), "map217").endswith(">swap:0:2+0"))
        with open(L.ESPER, encoding="utf-8") as fh:
            self.assertEqual({int(n) for n in json.load(fh)["palettes"]}, set(L.ESPER_CHOICES) - {22})

    def test_attacks(self):
        import ff6_palettes
        use = ff6_palettes.Colors().use
        for p in range(240):
            at = L.ANIMATIONS + 16 * p
            self.fill(at, 8)
            self.color(at, palette_swap.Swap.by_hue({7: (p % 8, p % 75)}), 8)
        d = self.build("p")
        self.assertEqual(set(d["looks"]), set(use["effects"]))
        self.assertEqual(set(d["weapons"]), set(use["weapons"]))
        row, (asset, palette) = next(iter(use["weapons"].items()))
        self.assertEqual(d["weapons"][row], {"asset": asset, "grade": f"swap:0:{palette % 8}+{palette % 75}"})
        self.assertLess(len(json.dumps(d)), 150000)

    def test_dances(self):
        self.rom[L.DANCES:L.DANCES + 8] = bytes((0x05, 0x03, 0x0E, 0x37, 0x0B, 0x0D, 0x0A, 0x12))
        self.assertEqual(self.build("g")["scenes"], {"1": 6, "3": 15, "44": 51, "36": 14})
        self.assertIsNone(self.build("m"))               # without g the ROM-free output has nothing there

    def test_every_scene_bc_may_give(self):
        import ff6_palettes
        colors = ff6_palettes.Colors()
        for scene in (0x00, 0x05, 0x06, 0x36, 0x01, 0x03, 0x02, 0x0E, 0x2F, 0x04, 0x08, 0x10, 0x13, 0x14, 0x17, 0x18, 0x19, 0x1A,
                      0x1B, 0x1C, 0x1D, 0x1E, 0x20, 0x24, 0x2B, 0x2D, 0x2E, 0x37, 0x0B, 0x15, 0x16, 0x0D, 0x23, 0x09, 0x0A, 0x0C,
                      0x11, 0x22, 0x26, 0x28, 0x2A, 0x12):
            self.assertIsNotNone(colors.scene(scene), f"{scene:02X}")

    def test_comfort(self):
        d = self.build("slowerbg removeflashing:all")
        self.assertEqual(d["flashes"], "all")
        self.assertEqual(sorted(d["scroll"]), ["BG_FF6_08", "BG_FF6_32"])
        self.assertEqual(self.build("removeflashing:bumrush")["flashes"], [139])
        self.assertIsNone(self.build("removeflashing:vanilla"))

    def test_the_plugin_reads_every_part(self):
        with open(BC_FILES, encoding="utf-8") as fh:
            cs = fh.read()
        for part in ("scroll", "scenes", "flashes"):
            self.assertIn(f'"{part}"', cs)
        self.assertIn(f'"{L.FILE}"', cs)


class Wallpaper(unittest.TestCase):
    """halloween: the demon chocobo on every window's background."""
    PALETTE = [(4, 13, 21), (4, 13, 21), (0, 0, 0), (11, 29, 21), (0, 17, 0), (30, 0, 0), (29, 28, 0), (28, 31, 27)]    # BC's

    def windows(self, flags):
        import types
        import bc_palettes as P
        vanilla, rom = bytearray(0x300000), bytearray(0x300000)
        for i, c in enumerate(self.PALETTE):
            rom[P.WINDOW + 2 * i:P.WINDOW + 2 * i + 2] = word(c).to_bytes(2, "little")
        art = types.SimpleNamespace(textures_named=lambda group, names: {
            n: (w, h, bytes((10, 20, 90, 200)) * (w * h)) for n, (w, h, _) in P.WINDOW_SPRITES.items()})
        with tempfile.TemporaryDirectory() as out:
            P.windows(out, bytes(rom), bytes(vanilla), art=art, log=lambda m: None, flags=flags)
            with open(os.path.join(out, "sprites", "art.json"), encoding="utf-8") as fh:
                return {k.rsplit("/", 1)[-1]: v for k, v in json.load(fh)["sprites"].items()}

    def test_backgrounds_repeat_it(self):
        import bc_palettes as P
        got = self.windows("halloween")
        self.assertEqual({n for n, e in got.items() if e.get("tile")}, {"UI_Common_WindowFrame02", "UI_Common_WindowFrame04"})
        self.assertEqual(got["UI_Common_WindowFrame02"]["ppu"], 25)       # 32 pixels, 128 units wide
        self.assertFalse(any(e.get("tile") for e in self.windows("n").values()))
        self.assertEqual([len(r) for r in P.FACE], [16] * 32)

    def test_its_colors(self):
        import bc_palettes as P
        colors = [tuple(v * 255 // 31 for v in c) for c in self.PALETTE]
        px = P.wallpaper(colors)
        self.assertEqual(len(px), 32 * 32 * 4)
        at = 4 * (20 * 32 + 16)                          # the beak's middle line
        self.assertEqual(tuple(px[at:at + 3]), tuple(round(v * P.FACE_LIGHT) for v in colors[6]))
        self.assertEqual(px[at - 4:at], px[at:at + 4])   # both halves alike


if __name__ == "__main__":
    unittest.main()
