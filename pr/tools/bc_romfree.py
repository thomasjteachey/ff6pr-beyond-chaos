"""Beyond Chaos without the SNES ROM's content: stand-ins for what BC only copies or rewrites.

The ROM-free generator (PORTING.md "Beyond Chaos port", "ROM-free"). BC reads its input ROM for two kinds of
things (tools/bc_trace.py records each read with the BC function that made it, and each random draw):
  - data it randomizes with its draws: characters, commands, spells, items, espers, monsters and their AI,
    formations, packs, zones, chests, shops, the Colosseum, dances, map properties ... shipped as
    data/bc_base.bin (tools/bc_basedata.py)
  - content it only copies or rewrites: sprites and portraits (makeover), dialogue, the opening and the
    ending, the sound program (johnnydmad), game code it patches
These patches stand in for the second kind where BC would stop on zeros or would draw differently, keeping
every draw of every stage (BC reseeds before each one) and every table the porter reads: a seed made
ROM-free is BC's exe's seed (tools/bc_parity.py checks it on the ROM). What BC writes over the content is
SNES content the port never reads.

Each stand-in names what it replaces and why it keeps the draws. Used by tools/bc_run.py (romfree=True)
once BC's modules are loaded.
"""
import contextlib

# The opening's Magitek palette (in the opening's compressed graphics, which aren't shipped) decides how
# many draws BC's luma recolouring makes, and which colours change together. BC hands it the palette's 32 bytes,
# each taken as a colour: only their brightnesses (r+g+b) and their order when sorted count. These bytes have the
# same brightnesses and sort the same (our bytes, not the palette), so BC draws the same and makes the same change
# as it does on the ROM (test_bc BcOpeningColors).
MAGITEK_BYTES = [0, 0, 239, 96, 202, 80, 71, 76, 7, 68, 231, 28, 229, 24, 201, 96, 198, 88, 6, 76, 228, 67, 200, 92,
                 69, 80, 8, 32, 8, 32, 8, 32]


def patch_validation():
    """BC's assembly patches (randomtools write_patch) check the game code they replace (their VALIDATION
    blocks) and stop if it isn't the ROM's; the code isn't shipped. A failed check only prints (as BC's own
    noverify patches do): the patch is written the same, nothing drawn."""
    from randomtools import tablereader
    d = list(tablereader.write_patch.__defaults__)
    # (parameters, mapping, noverify, validate, force)
    d[3] = False
    tablereader.write_patch.__defaults__ = tuple(d)


def patch_opening():
    """The opening (manage_opening: its compressed graphics, palettes and credits, rewritten and
    recompressed): the same palette transformers, so the same draws; nothing written. The port takes the
    colour changes themselves (tools/bc_opening.py)."""
    import randomizer

    def manage_opening():
        get = randomizer.get_palette_transformer
        get(always=True)                     # clouds, lightning, fire
        get(always=True)                     # the end of the world
        get(use_luma=True, basepalette=bytes(MAGITEK_BYTES))     # Magitek

    randomizer.manage_opening = manage_opening


def patch_music():
    """johnnydmad's insertmfvi looks for FF6's sound program before it replaces it (16 bytes of it, which
    BC's own source carries as the check's constant): the constant goes in BC's working copy, so the check
    passes; the program isn't needed otherwise (BC's songs and samples replace the game's)."""
    from music.mfvitools import insertmfvi as M
    sig = next(c for c in M.insertmfvi.__code__.co_consts if isinstance(c, bytes) and len(c) == 16)
    original = M.insertmfvi

    def insertmfvi(inrom, *a, **kw):
        at = 0x50710
        if inrom[at:at + 16] != sig:
            inrom = inrom[:at] + sig + inrom[at + 16:]
        return original(inrom, *a, **kw)

    M.insertmfvi = insertmfvi
    import music.musicrandomizer as R
    if getattr(R, "insertmfvi", None) is original:
        R.insertmfvi = insertmfvi


def patch_junction():
    """BC's junction codes (espffect, effectmas ...) read the item and esper descriptions, the menu code that finds
    them first (and stop if it isn't there), to put the effects' names in and write the whole list again: text, nothing
    drawn from it. Empty ones here; the port writes the Pixel Remaster's descriptions from the effects themselves."""
    from bcg_junction import JunctionManager
    JunctionManager.read_descriptions = lambda self, address, num_messages: [""] * num_messages


def patch_remonsterate():
    """remonsterate's own patch (its monster_expansion_patch) checks the ROM's header and code it replaces:
    not enforced either (in its child process: tools/bc_remon.py child)."""
    from remonsterate.tools import tablereader as T
    T.write_patch.__defaults__ = (True, False)      # (noverify, force)


def patch_santa():
    """Christmas (manage_santa): BC writes Santa over Kefka in the long battle texts, at the addresses the ROM's pointer
    table gives. Table and texts aren't shipped, so all of them landed on each other and BC's own check stopped every
    Christmas seed (a number that is 24 or 25 December as a Unix time). Those writes are left out (the port words the PR's own lines, tools/bc_events.py); nothing drawn."""
    import randomizer
    nowhere = -0x10000
    original = randomizer.manage_santa

    class Substitution(randomizer.Substitution):
        def write(self, *a, **kw):
            if self.location >= 0:
                super().write(*a, **kw)

    def manage_santa():
        with replaced(randomizer, Substitution=Substitution, get_long_battle_text_pointer=lambda rom, index: nowhere):
            original()

    randomizer.manage_santa = manage_santa


@contextlib.contextmanager
def replaced(module, **values):
    """These names of a module are `values` within it."""
    before = {k: getattr(module, k) for k in values}
    try:
        for k, v in values.items():
            setattr(module, k, v)
        yield
    finally:
        for k, v in before.items():
            setattr(module, k, v)


def patch():
    patch_validation()
    patch_opening()
    patch_music()
    patch_junction()
    patch_santa()
    # remonsterate runs in a child process (tools/bc_remon.py child, which bc_run always uses): it applies
    # patch_remonsterate there when this is set (a child inherits the environment)
    import os
    os.environ["FF6_BC_ROMFREE_CHILD"] = "1"
