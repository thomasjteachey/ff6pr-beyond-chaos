"""The opening's random colours (Beyond Chaos's manage_opening), as data for the plugin.

BC draws three colour changes for the opening in every seed: one for the clouds, the lightning and the fire of the
title, one for the end of the world, one for the Magitek armor on the march. The Pixel Remaster's opening has its own
pictures, so the plugin (BcPlugin/OpeningColors.cs) applies the same change to those, colour by colour. Which change
BC drew is read from its own functions here (bc_looks.swap_of), so nothing is drawn or worked out again.

  watch(randomizer)     around BC's run: the changes its manage_opening makes, in its order
  describe(change)      one of them as the kit's palette_swap.Swap. The Magitek's goes by brightness, the others are one
                        rule for every colour
  colors(changes)       the seed's {"title", "ruins", "magitek"} for bc_seed.json's "opening_colors": the kit's ColorGrade texts
"""
import contextlib

import bc_looks

SCENES = ("title", "ruins", "magitek")      # manage_opening's order


@contextlib.contextmanager
def watch(randomizer):
    # BC's own function, not the one bc_looks puts in its place: that one notes where in the ROM a palette stands, and the
    # opening's are packed
    from utils import get_palette_transformer as own
    changes = []
    opening, get = randomizer.manage_opening, randomizer.get_palette_transformer

    def keep(*args, **kwargs):
        changes.append(own(*args, **kwargs))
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
    return bc_looks.swap_of(change, by_hue=False)


def colors(changes):
    return {scene: describe(c).text() for scene, c in zip(SCENES, changes)}
