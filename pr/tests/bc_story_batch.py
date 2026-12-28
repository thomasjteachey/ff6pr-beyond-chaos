"""The game test of a seed's first and last hour: a new game up to the first steps in Narshe, and the last battle with the
ending behind it, back to the title.

  pr/.venv/Scripts/python tests/bc_story_batch.py OUT.json     (in pr/)

What lies between them, every fight of the story from its own scene, is the kit's
  tools/story_bosses.py bc --scenes --setup "until bc mode 240 check bc" totitle "bcgen 2002 normal Advanced Player" \\
      "until made in|bcgen: error: 600 check bc" bccheck tofield
"""
import json
import sys

from bc_codes_batch import FIGHT, case

SEED, PRESET = 2003, "Race Medium"
LAST_ROOM, LAST_FIGHT, ENDING = 571, "sc_e_1004", "sc_e_1006"
FREE = r"(?!.*(title window|; script ))"
NEW = ["until bc mode 240 check bc", "totitle", f"bcgen {SEED} normal {PRESET}", "until made in|bcgen: error: 600 check bc", "bccheck"]


def start():
    return [
        case("story-start", "a new game with a seed: the opening, the seed's guide, the first steps",
             [*NEW, "newgamego", "skipmsg on", "until script sc_e_0001_5 300", "until field help open 120 every 0.5 repeat press action",
              "bcanswer 1", "press start", "until guide .*shown 30 check bcguide",
              rf"until scene field; map [1-9]\d*;{FREE}.*field state Player 120 every 1 repeat press action", "bcselects", "state", "fixture",
              "bccommands", "shot bc-story-start.png 1280"],
             [f"seed {SEED} made in", "guide .*shown", "field state Player"]),
        case("story-magitek", "the first battle in Magitek armor: the beams the seed gave it",
             ["battle 1 normal", *FIGHT, "units", "autobattle off", "enemyhp 30000", "cond e0 +Stop", "sleep 6", "battlefocus",
              "shot bc-story-magitek-1.png 1280", "press action", "sleep 1.5", "shot bc-story-magitek-2.png 1280", "press action", "sleep 1.5",
              "shot bc-story-magitek-3.png 1280", "endfight",
              rf"until scene field; map [1-9]\d*;{FREE} 90 every 0.8 repeat press action"], fail=r"Exception|\[Error"),
    ]


def end():
    return [
        case("story-end-make", "the same seed, on the last floor", [*NEW, "tofield"], [f"seed {SEED} made in"]),
        case("story-end", "the last battle, all its levels, and the ending, back to the title",
             ["storyparties 1 1,2,5,6 7,8,9,10 3,4,11,12", f"warp {LAST_ROOM}", rf"until scene field; map {LAST_ROOM};{FREE}.*field state Player 40",
              "skipmsg on", "bckeep on", f"script {LAST_FIGHT}", *FIGHT, "units", "shot bc-story-last-1.png 1280",
              # (a first form ended in the fight's first moments makes the game's own script throw once: bc_caves_batch's too)
              "sleep 10", f"until script {ENDING} 400 every 10 repeat endfight", "bckeep off", "shot bc-story-ending-0.png 960",
              *[s for n in range(1, 13) for s in ("sleep 10", "press action", "press action", "state", f"shot bc-story-ending-{n}.png 640")],
              "until title window 1800 every 1 repeat press action", "state", "shot bc-story-title.png 960"],
             [f"script {ENDING}", "title window"], fail=r"Exception|\[Error"),
    ]


def batch():
    return {"name": "bc-story-ends", "mod": "bc", "about": "a seed's start and end (pr/tests/bc_story_batch.py)",
            "runs": [{"name": n, "kind": "kit", "game": "ff6", "fresh": True, "graphics": True, "minutes": (30 if n == "bc-story-start" else 45), "requests": f()}
                     for n, f in (("bc-story-start", start), ("bc-story-end", end))]}


if __name__ == "__main__":
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
        json.dump(batch(), f, ensure_ascii=False, indent=1)
    print(sum(len(r["requests"]) for r in batch()["runs"]), "cases")
