"""The opening's random colours (Beyond Chaos's manage_opening), as data for the plugin.

BC draws three colour changes for the opening in every seed: one for the clouds, the lightning and the fire of the
title, one for the end of the world, one for the Magitek armor on the march. The Pixel Remaster's opening has its own
pictures, so the plugin (BcPlugin/OpeningColors.cs) applies the same change to those, colour by colour. Which change
BC drew is read from its own functions here (get_palette_transformer), so nothing is drawn or worked out again.

  watch(randomizer)     around BC's run: the changes its manage_opening makes, in its order
  describe(change)      one of them: {"swap": "201", "middle": -12}
                          swap     which of the colour's (red, green, blue) each new (red, green, blue) is. For the
                                   Magitek a list of 94: one for each brightness (red + green + blue, 0..31 each)
                          middle   the middle one of the three then moves towards the lowest (below 0) or the highest
                                   by this many 90ths of the way (BC's shift_middle)
  colors(changes)       the seed's {"title", "ruins", "magitek"} for bc_seed.json's "opening_colors"
  apply(described, rgb) the change on a colour (0..31 each): what the plugin does, for the tests
"""
import contextlib

SCENES = ("title", "ruins", "magitek")      # manage_opening's order


@contextlib.contextmanager
def watch(randomizer):
    changes = []
    opening, get = randomizer.manage_opening, randomizer.get_palette_transformer

    def keep(*args, **kwargs):
        changes.append(get(*args, **kwargs))
        return changes[-1]

    def manage_opening():
        randomizer.get_palette_transformer = keep
        try:
            opening()
        finally:
            randomizer.get_palette_transformer = get

    randomizer.manage_opening = manage_opening
    try:
        yield changes
    finally:
        randomizer.manage_opening = opening


def describe(change):
    held = dict(zip(change.__code__.co_freevars, (c.cell_contents for c in change.__closure__)))
    swaps = {k: "".join(str(i) for i in f((0, 1, 2))) for k, f in held["swapmap"].items()}
    return {"swap": swaps[0] if len(swaps) == 1 else [swaps[i] for i in range(94)],
            "middle": held["degree"] if held["middle"] else 0}


def colors(changes):
    return {scene: describe(c) for scene, c in zip(SCENES, changes)}


def apply(described, rgb):
    swap, degree = described["swap"], described["middle"]
    if isinstance(swap, list):
        swap = swap[sum(rgb)]
    rgb = [rgb[int(i)] for i in swap]
    low, middle, high = sorted(rgb)
    part = abs(degree) / 90.0
    rgb[rgb.index(middle)] = int(round((1 - part) * middle + part * (low if degree < 0 else high)))
    return tuple(rgb)
