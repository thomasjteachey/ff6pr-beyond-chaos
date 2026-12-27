"""Divergent Paths' world map (`thescenarionottaken`): BC's scenario redraws the coast and the river country in the east of
the World of Balance, opens the road by Nikeah and moves the places its three ways start at and go through.

  .venv/Scripts/python tools/bc_divergent_world.py build       # (dev, with the ROM) data/bc_divergent_world.json

A seed is made without the ROM, so the 1126 changed cells are in the data file, as the remaster's own numbers: which of its
tiles stands there, its terrain, who may enter it, which fights it has. They come from the scenario's own writes; there is
no picture in it. The rooms behind the doors stay as the remaster has them.
"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kitpath  # noqa: E402,F401
import scene_recast as R  # noqa: E402
from pr_script import op  # noqa: E402

DATA = os.path.join(os.path.dirname(HERE), "data", "bc_divergent_world.json")
WORLD = ("map_10010", "Map_10010", "Map_10010")
FIGHTS = "encount_grid"
MAPS = ("tilemap", "attribute", "transportation", FIGHTS)
CAMP_LAYER = "ev_e_0133"                     # the Imperial camp's own layer: gone once the camp is
DOWN, RIGHT, UP = 4, 2, 1                    # which way one looks on arrival, as the world's objects have it
# {entity on the world map: (its cell, which way one looks there)}; BC's own places
PLACES = {40: ((99, 48), None), 41: ((99, 49), DOWN),                      # the Returners' hideout, in and out
          43: ((186, 75), DOWN),                                          # where the river leaves Sabin and Edgar
          44: ((192, 106), None), 45: ((192, 107), DOWN),                  # the house of Gau's father
          59: ((174, 52), None), 60: ((174, 53), DOWN), 252: ((175, 53), None),       # the Phantom Forest, from the north
          63: ((165, 49), None), 64: ((165, 50), DOWN), 268: ((164, 50), None),       # ... and its other end
          50: ((174, 79), RIGHT),                                         # out of the camp again
          67: ((193, 111), UP)}                                           # where one gets to land below Baren Falls
SECOND_DOOR = (63, 919, (166, 49))           # that end of the forest is two cells wide
CAMP = (212, (173, 79))
PAST_CAMP = (170, 79)                        # ... and where the stolen armor leaves it behind
# the names on the world map: {gps_point: the cell of its place} (the hideout and the river behind it, the house, the camp,
# the forest and the train in it, their other end, the shore below the falls)
NAMED = {13: (99, 48), 35: (99, 48), 14: (192, 106), 36: (173, 79), 37: (174, 52), 38: (174, 52), 39: (174, 52),
         1: (165, 49), 40: (165, 49), 43: (193, 111)}
GPS_SCALE = 3.125                            # its picture has 800 dots for the map's 256 cells


def files():
    return [(*WORLD, f + ".json") for f in (*MAPS, "entity_default", CAMP_LAYER)]


def _layers(doc):
    """Every list of the map's 65536 values in a file of it."""
    if "cells" in doc:
        return [doc["cells"]]
    import snes_world as W
    return [layer["data"] for layer in W.layers(doc)]


def build(log=print):
    import bc_basedata as B
    import bc_divergent as D
    import bc_events as E
    import collections
    import prdata as P
    import snes_world as W
    van = B.vanilla_rom()
    mod = D.scenario(van)
    (vt, vl), (mt, ml) = W.tiles(van, 0), W.tiles(mod, 0)
    docs = {}
    for name in MAPS:
        with open(os.path.join(P.VANILLA, *E.MAP_REL.format(group=WORLD[0], folder=WORLD[1], sub=WORLD[2],
                                                            file=name + ".json").split("/")), encoding="utf-8") as f:
            docs[name] = json.load(f)
    areas = docs[FIGHTS]["cells"]
    for i, area in W.fights(vt, vl, mt, ml, areas).items():
        areas[i] = area
    changed, unknown = W.redraw([docs[n] for n in MAPS if n != FIGHTS], vt, mt, W.twins(mt, vl, ml, collections.Counter(vt)))
    kinds, cells = [], []
    for i in changed:
        kind = [data[i] for name in MAPS for data in _layers(docs[name])]
        if kind not in kinds:
            kinds.append(kind)
        cells.append([i, kinds.index(kind)])
    with open(DATA, "w", encoding="utf-8", newline="\n") as f:
        f.write('{"about": "Divergent Paths\' world map: the cells its scenario changes, [cell, kind]; a kind is the remaster\'s '
                'own numbers (tile, terrain, ways of travel, fights): tools/bc_divergent_world.py build",\n"kinds": [\n'
                + ",\n".join(json.dumps(k) for k in kinds) + '],\n"cells": '
                + json.dumps(cells, separators=(",", ":")) + "}\n")
    log(f"{len(cells)} cells of {len(kinds)} kinds; no tile of the remaster's for {[(i % 256, i // 256) for i in unknown]}")


def apply(ctx):
    """The terrain, the doors, the names on the map, and the road by Nikeah."""
    import bc_events as E

    def doc(name):
        return ctx.map_file(E.MAP_REL.format(group=WORLD[0], folder=WORLD[1], sub=WORLD[2], file=name + ".json"))
    with open(DATA, encoding="utf-8") as f:
        new = json.load(f)
    values = [data for name in MAPS for data in _layers(doc(name))]
    for i, kind in new["cells"]:
        for data, value in zip(values, new["kinds"][kind], strict=True):
            data[i] = value
    left = dict(PLACES)
    objects = E._objects(doc("entity_default"))
    for layer, o, pr in objects:
        entity = pr.get("entity_id")
        if entity not in left:
            continue
        cell, facing = left.pop(entity)
        _put(o, cell)
        if facing is not None:
            E._set_prop(o, "direction", facing)
        if entity == SECOND_DOOR[0]:
            other = copy.deepcopy(o)
            other["id"] = max(x["id"] for _, x, _ in objects) + 1
            E._set_prop(other, "entity_id", SECOND_DOOR[1])
            layer["objects"].append(_put(other, SECOND_DOOR[2]))
    camp = [o for _, o, pr in E._objects(doc(CAMP_LAYER)) if pr.get("entity_id") == CAMP[0]]
    if left or len(camp) != 1:
        raise ValueError(f"the world map has no {sorted(left)}, {len(camp)} camps")
    _put(camp[0], CAMP[1])

    sc = ctx.script("sc_e_0133_1")
    for m in sc["Mnemonics"]:
        if m["mnemonic"] == "SetPos":
            m["operands"]["iValues"][:2] = PAST_CAMP
    sc = ctx.script("sc_map_10010")                 # the mountain on Nikeah's road isn't there in this story
    m = sc["Mnemonics"][47]
    if m["mnemonic"] != "Branch" or m["operands"]["iValues"][:3] != [135, 1, 50]:
        raise ValueError("the world map's script has changed")
    sc["Mnemonics"][47] = op("Jump", i=[50], label=m.get("label", ""))
    rows = ctx.table("gps_point").rows
    for point, (x, y) in NAMED.items():
        rows[point].update(pos_x=str(round((x + 0.5) * GPS_SCALE)), pos_y=str(round((y + 0.5) * GPS_SCALE)))
    return len(new["cells"])


def _put(o, cell):
    """A tile object stands with its lower edge on the cell's."""
    o["x"], o["y"] = cell[0] * 16, (cell[1] + 1) * 16
    return o


if __name__ == "__main__":
    if sys.argv[1:] != ["build"]:
        sys.exit(__doc__)
    build()
