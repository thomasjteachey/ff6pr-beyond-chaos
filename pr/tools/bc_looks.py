"""How a Beyond Chaos seed looks beyond its people and monsters: the colors BC gives rooms, battle backgrounds, attacks and
weapons, each dance's scene, and the options for players whom flashes or motion make ill. Run by tools/bc_seed.py; read by
BcLooks.cs (<seed>/bc_looks.json, at most some 50 KB: which change each palette took, never a picture).

- `c` (manage_colorize_dungeons): some rooms' field palettes and their battle backgrounds, one change a place. With `p`,
  `s` or `partyparty` also the World of Ruin (manage_colorize_wor) and the esper world, which takes one of seven other
  rooms' palettes (manage_colorize_esper_world: bc_esper_world.json has the way from its own to each).
- `p` (manage_colorize_animations): each of the 240 palettes of attacks and weapons.
- `g` (manage_dances): the scene each dance puts in place.
- `slowerbg`: the two battle backgrounds that scroll up or down, clouds at a sixth of their speed and the waterfall at a
  third (patches.slow_background_scrolling); `removeflashing`: every flash, or Bum Rush's (patches.fewer_flashes).

BC makes a palette's change with get_palette_transformer: which part of a color trades places with which, by the color's
hue or brightness, and how far the middle one moves. prepare() reads that from each one BC makes, with no draw of ours, so
the seed stays the exe's. The kit's ff6_palettes knows what the PR draws in each palette.

  python tools/bc_looks.py esper        (dev, with the ROM and numpy) data/bc_esper_world.json
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kitpath  # noqa: E402,F401
import ff6_palettes  # noqa: E402
import palette_swap  # noqa: E402

FILE = "bc_looks.json"
ESPER = os.path.join(HERE, os.pardir, "data", "bc_esper_world.json")
FIELD, FIELD_COLORS = 0x2DC480, 0x80            # 256 bytes a palette
BACKDROP, BACKDROP_COLORS = 0x270150, 0x30
ANIMATIONS, ANIMATION_COLORS = 0x126000, 8
RUIN = 0x12ED00                                 # the World of Ruin's
MAPS, MAP_SIZE, MAP_PALETTE = 0x2D8F00, 33, 25
ESPER_WORLD = 217
ESPER_CHOICES = (1, 22, 25, 28, 34, 38, 43)
DANCES = 0x11F9AB
DANCE_SCENES = (0x00, 0x03, 0x02, 0x2B, 0x0B, 0x23, 0x0A, 0x12)     # the original game's
SLOWER = {"BG_FF6_08": 1 / 6, "BG_FF6_32": 1 / 3}                   # clouds, waterfall
BUM_RUSH = 139                                  # its PR ability


def swap_of(transformer, by_hue):
    """The rule of one of BC's palette transformers, from its closure."""
    cells = dict(zip(transformer.__code__.co_freevars, (c.cell_contents for c in transformer.__closure__)))
    trades = {}
    for code in range(8):                       # (some codes come to the same trade: the first)
        trades.setdefault(palette_swap.Swap.all(code, 0).map5(1, 2, 3), code)
    degree = cells.get("degree", 0)
    known = {place: (trades[tuple(trade((1, 2, 3)))], degree) for place, trade in cells["swapmap"].items()}
    if by_hue:
        return palette_swap.Swap.by_hue(known)
    return palette_swap.Swap.by_light(known) if len(known) > 1 else palette_swap.Swap.all(*known[0])


def prepare(capture):
    """Wraps BC's palette transformers (no draws of ours): capture["colors"] = [(ROM offset, swap, new colors)]."""
    import randomizer
    made = capture["colors"] = []
    real, animations = randomizer.get_palette_transformer, randomizer.manage_colorize_animations
    animation = [None]                          # which of the 240 comes next, while BC does them

    def get_palette_transformer(*a, **k):
        transformer = real(*a, **k)
        swap = swap_of(transformer, k.get("basepalette") is not None and not k.get("use_luma"))

        def transform(raw, *b, **kw):
            raw = list(raw)
            new = transformer(raw, *b, **kw)
            if animation[0] is not None:        # (BC has read all of them by then: its place in the ROM isn't theirs)
                at = ANIMATIONS + 2 * ANIMATION_COLORS * animation[0]
                animation[0] += 1
            else:
                at = randomizer.outfile_rom_buffer.tell() - 2 * len(raw)     # BC has just read it
            made.append((at, swap, list(new)))
            return new
        return transform

    def manage_colorize_animations(*a, **k):
        animation[0] = 0
        try:
            return animations(*a, **k)
        finally:
            animation[0] = None

    randomizer.get_palette_transformer = get_palette_transformer
    randomizer.manage_colorize_animations = manage_colorize_animations


def changes(made, rom, log=print):
    """{ROM offset: [swaps, in BC's order]} of the palettes BC's output still holds as BC colored them there."""
    out, last = {}, {}
    for at, swap, new in made:
        out.setdefault(at, []).append(swap)
        last[at] = new
    for at, new in last.items():
        if [rom[at + 2 * i] | rom[at + 2 * i + 1] << 8 for i in range(len(new))] != new:
            log(f"looks: the palette at {at:06X} was changed again after BC colored it: left as the game has it")
            del out[at]
    return out


def _index(at, base, size, count):
    n, rest = divmod(at - base, size)
    return n if rest == 0 and 0 <= n < count else None


def colors(made, rom, vanilla, log=print):
    """ff6_palettes.Colors with everything the PR draws in BC's new colors."""
    to = ff6_palettes.Colors()
    field, attacks = {}, {}
    for at, swaps in changes(made, rom, log).items():
        text = ">".join(s.text() for s in swaps)
        room = _index(at, FIELD, 0x100, 48)
        backdrop = _index(at, BACKDROP, 2 * BACKDROP_COLORS, 56)
        attack = _index(at, ANIMATIONS, 2 * ANIMATION_COLORS, 240)
        if at == RUIN:
            to.world("ruin", text)
        elif attack is not None:
            attacks[attack] = swaps[-1]
        elif backdrop is not None:
            to.backdrop(backdrop, text)
        elif room is not None:
            field[room] = text
            to.field(room, text)
    at = MAPS + MAP_SIZE * ESPER_WORLD + MAP_PALETTE
    room = rom[at] & 0x3F
    if room != vanilla[at] & 0x3F:
        with open(ESPER, encoding="utf-8") as fh:
            way = json.load(fh)["palettes"].get(str(room))
        if way:
            to.sheet(f"map{ESPER_WORLD}", ">".join(filter(None, (way, field.get(room)))))
        else:
            log(f"looks: the esper world's palette {room} isn't one of BC's: the game's colors stay")
    to.attacks(attacks)
    return to


def build(out, capture, rom, vanilla, eff, log=print):
    """<out>/bc_looks.json -> what bc_seed.json says of it, None for a seed that looks as the game does."""
    import bc_codes
    flags = bc_codes.flag_values(eff)
    to = colors(capture.get("colors", []), rom, vanilla, log)
    more = {}
    if "g" in flags:
        scenes = {to.scene(old): to.scene(new) for old, new in zip(DANCE_SCENES, rom[DANCES:DANCES + 8]) if old != new}
        more["scenes"] = {str(k): v for k, v in scenes.items() if v is not None}
        if len(more["scenes"]) != len(scenes):
            log(f"looks: dance scenes {rom[DANCES:DANCES + 8].hex()}: the PR has no picture of one, it stays the dance's own")
    if "slowerbg" in flags:
        more["scroll"] = SLOWER
    flashes = str(flags.get("removeflashing") or "").lower()
    if flashes == "all":
        more["flashes"] = "all"
    elif flashes == "bumrush":
        more["flashes"] = [BUM_RUSH]
    if not to and not any(more.values()):
        return None
    to.write(os.path.join(out, FILE), **more)
    info = {"sheets": len(to.sheets), "backgrounds": len(to.backgrounds), "effects": len(to.looks), "weapons": len(to.weapons),
            "scenes": len(more.get("scenes", ())), "scroll": len(more.get("scroll", ())), "flashes": more.get("flashes")}
    log(f"looks: {info}")
    return {k: v for k, v in info.items() if v}


def esper():
    """The seven ways from the esper world's palette to the one BC may give it, from the vanilla ROM."""
    import color_grade
    import ff6snes as S
    import prdata as P
    rom = S.rom_bytes(P.VANILLA_ROM)

    def palette(n):
        words = [rom[FIELD + 0x100 * n + 2 * i] | rom[FIELD + 0x100 * n + 2 * i + 1] << 8 for i in range(FIELD_COLORS)]
        return [tuple((w >> s & 31) * 255 // 31 for s in (0, 5, 10)) for w in words]
    own = rom[MAPS + MAP_SIZE * ESPER_WORLD + MAP_PALETTE] & 0x3F
    old = palette(own)
    out = {str(n): color_grade.pack(color_grade.table([p for p in zip(old, palette(n)) if any(p[0])], 12))
           for n in ESPER_CHOICES if n != own}
    with open(ESPER, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"_doc": f"The esper world (map {ESPER_WORLD}, palette {own}) in each palette BC may give it, as a table over "
                           "the color cube (the kit's color_grade.py): tools/bc_looks.py esper", "palettes": out}, fh, indent=1)
        fh.write("\n")
    print(f"{os.path.normpath(ESPER)}: {os.path.getsize(ESPER)} bytes")


if __name__ == "__main__":
    if sys.argv[1:] != ["esper"]:
        raise SystemExit(__doc__)
    esper()
