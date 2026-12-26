"""The game test of how a Beyond Chaos seed looks: a batch for the kit's runner that takes the same pictures twice, first
of the game as it is, then of one seed (`c g p n slowerbg removeflashing alasdraco`, a seed number of 31 October: BC's
halloween goes by the date).

  python pr/tests/bc_visuals_batch.py OUT.json

Every step starts where the thing shows: rooms by `warp`, battles by their party, spells and dances by `act`, the opera
by its own scene script. The waterfall's battle comes last: it is Rizopas's own and ends by its script alone. The
pictures are named bc-visuals-<before|after>-<what>.png, for a look side by side; the
kit's counters (`bclooks`, `bcopera`) say whether a feature drew at all.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bc_tower_batch import there  # noqa: E402

SEED, FLAGS = 1761926400, "c g m p s n alasdraco slowerbg removeflashing:all"
FAIL = "Exception|\\[Error|error:"
# PR map -> what it is: caves, a town, a castle, the esper world, Kefka's Tower, the World of Ruin
ROOMS = {578: "airship", 219: "figaro-cave", 352: "cave", 383: "dungeon", 178: "town", 155: "esper-world", 543: "tower",
         455: "ruin-dungeon", 2: "world-of-ruin"}
SPELLS = {40: "fire", 50: "blizzaga", 51: "thundaga", 54: "holy", 60: "ultima"}
DANCES = {164: "wind", 165: "forest", 166: "desert", 167: "love", 170: "twilight"}
# map 576's scripts and the answers their menus want: Celes's stage from her second line on ("I'm the darkness", "Must my"),
# which goes on into the dance with Ralse; the duel's
OPERA = {"sc_e_0318_1": ("aria", "1 0", 12), "sc_e_0330_1": ("dance", "", 8)}
BATTLE = ["until scene battle 40", "until battle phase Play 60", "sleep 1"]


def halves(tag):
    """The requests of one half: tag "before" or "after"."""
    after = tag == "after"
    look = ["bclooks"] if after else []

    def shot(what):
        return f"shot bc-visuals-{tag}-{what}.png 960"

    def request(what, why, steps, wants=()):
        return {"id": f"bc-visuals-{tag}-{what}", "from": why, "keep_going": True, "steps": steps,
                "pass": list(wants) if after else [], "fail": FAIL}

    rooms = []
    for m, name in ROOMS.items():
        rooms += [f"warp {m} 1", there(m, 30), "sleep 2", shot("room-" + name)]
    town = ["warp 5 1", there(5, 40), "freefield"]
    fight = [*town, "bckeep on manual", "battle 46 normal", *BATTLE, "enemyhp 30000"]       # nobody falls, nobody acts for us
    waterfall = [*town, "battle 80", *BATTLE, shot("scroll-1"), "sleep 0.5", shot("scroll-2")]
    spells, dances = [], []
    for a, name in SPELLS.items():
        spells += ["unithp p0 900 900", f"act p0 7 {a} e0 turn", "sleep 1.2"]              # Terra's own MP pays for one spell
        for n in range(1, 10):          # over the whole act: a slow picture or a late turn moves the spell along
            spells += [shot(f"spell-{name}-{n}"), "sleep 0.4"]
        spells += ["sleep 3"]
    for a, name in DANCES.items():      # a dancer keeps to the first dance, so each has a battle of its own
        dances += ["battle 46 normal", *BATTLE, "enemyhp 30000", f"act p0 22 {a} p0 turn", "sleep 3", shot("dance-" + name),
                   "endfight", "until scene field; map 5;(?!.*(title window|; script )) 90 every 0.8 repeat press action"]
    opera = []
    for script, (name, answers, pictures) in OPERA.items():
        opera += ["warp 576 1", there(576, 40), *([f"answer {answers}"] if answers else []), f"script {script}"]
        for n in range(1, pictures + 1):
            opera += ["sleep 6", shot(f"opera-{name}-{n}"), "press action"]
        opera += (["bcopera"] if after else []) + ["totitle", "tofield"]
    return [
        request("rooms", "c: the rooms' colors, the esper world's and the World of Ruin's", rooms + look,
                ["; [1-9]\\d* textures repainted"]),
        request("battle", "p and removeflashing: spells", fight + spells + look + [
            "bckeep off", "endfight", "until scene field; map 5;(?!.*(title window|; script )) 90 every 0.8 repeat press action"],
                ["[1-9]\\d* of [1-9]\\d* removed"]),
        request("dances", "g: the scene each dance puts in place",
                [*town, "bckeep on manual"] + dances + look + ["bckeep off"],
                ["effect backdrops: 5 scenes changed; last (?!none)"]),
        request("menu", "n, halloween: the windows", [*town, "press menu", "sleep 2", shot("menu"), "press cancel", "sleep 1"]),
        request("opera", "alasdraco: the cast and the thing thrown, in the opera's own scenes", opera,
                ["sheets: [1-9]\\d* of the mod's, [1-9]\\d* drawn"]),
        request("waterfall", "slowerbg and c: a battle on a picture that scrolls up", waterfall + look,
                ["backdrop scroll: 2 pictures at another speed; last (?!none)"]),
    ]


def batch():
    make = {"id": "bc-visuals-make", "from": "the seed is made and put in", "keep_going": True,
            "steps": ["boot", f"until seed {SEED} made in 300 check bcevgen {SEED} {FLAGS}", "bccheck", "encounters cancel on",
                      "bclooks"], "pass": [f"seed {SEED} made in"], "fail": FAIL}
    start = {"id": "bc-visuals-start", "from": "the game as it is", "keep_going": True,
             "steps": ["boot", "encounters cancel on"], "pass": [], "fail": FAIL}
    run = {"kind": "kit", "game": "ff6", "fresh": True, "graphics": True, "minutes": 40}
    return {"name": "bc-visuals", "mod": "bc", "about": "how a seed looks, before and after (pr/tests/bc_visuals_batch.py)",
            "runs": [dict(run, name="bc-visuals-before", requests=[start] + halves("before")),
                     dict(run, name="bc-visuals-after", requests=[make] + halves("after"))]}


if __name__ == "__main__":
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
        json.dump(batch(), f, indent=1)
        f.write("\n")
