"""Beyond Chaos's offline audit: a set of seeds made once and kept, every offline check run on each, and a verdict
against the known findings (data/audit/baseline.json). No game is started.

    python -B tools/bc_audit.py run [--only NAME ...] [--audit A ...] [--all]
    python -B tools/bc_audit.py seeds | list | accept KEY "why" ...        (the kit's tools/audit/gate.py)

A seed as a player has it is three layers: the game's files, the mod's static part (bc_live.write_baseline) and the
seed's own folder (tools/bc_seed.py). The audits read them laid over each other.

  lint       the kit's: a script, room object or line a file names that nothing holds
  generator  the generator's log: a step that failed while the run still ended "done" (it ends 0 either way)
  damage     the kit's (rom-judge.md): what every attack deals in the port against what the seed's own SNES ROM makes of
             it, run from its battle code. On the seeds marked "rom", which are made from the ROM and keep the result
  parties    tools/bc_party_refs.py: a monster party the seed sends the player to that its table lacks (a battle
             the game can't build)
  gifts      tools/bc_gifts.py check (the base: once)
  tests      tests/test_bc.py (the base: once)
  events     tests/test_bc_events.py: BC's events made by the tools and run in the kit's script machine (the base: once)

Needs the Python the generator runs on (Pillow: the workshop's pr/.venv, or a Python with the requirements).
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PR = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import kitpath  # noqa: E402,F401  (the modding kit's tools, when it's this repository's kit/ submodule)
from audit import checks, ff6, gate, lint, model  # noqa: E402

# the presets of tests/test_bc.py's party sweep (the kinds of seed players make), a second New Player seed and one with
# the entrances shuffled (no preset has it)
SEEDS = [
    {"name": "new-a", "seed": "9859608359", "preset": "New Player", "flags": "", "rom": True},
    {"name": "new-b", "seed": "1001", "preset": "New Player", "flags": ""},
    {"name": "chaotic", "seed": "4242424242", "preset": "Chaotic Player", "flags": "", "rom": True},
    {"name": "race", "seed": "1357913579", "preset": "Race Insane", "flags": ""},
    {"name": "doors", "seed": "77001", "preset": "New Player", "flags": "strangejourney"},
]
STATIC = ("bc_live.py", "bc_guide.py", "bc_events.py")      # what the static part is made from
WORK = os.path.join(PR, "build", "audit")


def make(spec, dest):
    """One seed folder, as the in-game generator makes it (ROM-free when the shipped base data is there)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    put_rom = None
    if spec.get("rom"):
        env["FF6_BC_ROMFREE"], put_rom = "0", ff6.keep_rom(dest, env)
    elif os.path.exists(os.path.join(PR, "data", "bc_base.bin")):
        env["FF6_BC_ROMFREE"] = "1"
    p = subprocess.run([sys.executable, "-B", "-X", "utf8", os.path.join(HERE, "bc_seed.py"), "--seed", spec["seed"],
                        "--preset", spec["preset"], "--flags", spec["flags"], "--out", dest], cwd=PR, env=env)
    if p.returncode or not os.path.exists(os.path.join(dest, "bc_seed.json")):
        raise SystemExit(f"bc_seed.py: exit {p.returncode}, no seed folder")
    if put_rom:
        put_rom()


def static_part():
    """The mod's static part, made once per version of the tools that write it."""
    out = os.path.join(WORK, "static")
    key = gate.digest([(os.path.join(HERE, f), None) for f in STATIC])
    mark = os.path.join(out, ".key")
    if not (os.path.exists(mark) and open(mark).read().strip() == key):
        shutil.rmtree(out, ignore_errors=True)
        os.makedirs(out)
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c",
                            "import sys; sys.path.insert(0, 'tools'); import kitpath, bc_live; bc_live.write_baseline(sys.argv[1])",
                            out], cwd=PR, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode:
            raise SystemExit("bc audit: the static part failed:\n" + (p.stdout + p.stderr)[-2000:])
        with open(mark, "w") as f:
            f.write(key)
    return out


def open_port(folder):
    import prdata as P
    return model.Port(folder, P.VANILLA, under=[static_part()])


MISSING = re.compile(r"^  (\d+): (.*)$", re.M)


def parties(out, _port):
    return [model.finding("parties", "missing", f"party:{p}", "high",
                          f"monster party {p} is named ({where[:160]}) and the seed's monster_party.csv lacks it: "
                          "a battle the game can't build", party=int(p))
            for p, where in MISSING.findall(out)]


def prepare():
    """The generator's shipped base data (data/bc_base.bin, built from the ROM; not in git)."""
    if not os.path.exists(os.path.join(PR, "data", "bc_base.bin")):
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", os.path.join(HERE, "bc_basedata.py"), "build"], cwd=PR,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode:
            raise SystemExit("bc audit: tools/bc_basedata.py build failed:\n" + (p.stdout + p.stderr)[-2000:])


PY = checks.PY
PROFILE = gate.Profile(
    "beyond-chaos", __file__, PR, SEEDS, make, open_port,
    audits={
        "lint": lint.run,
        "damage": ff6.seed_damage(),
        # Beyond Chaos's own "WARNING: Patch ..." lines are its randomizer's, the same on the SNES
        "generator": checks.log_clean("generator", "generate.log",
                                      bad=(r"Traceback \(most recent call last\)", r"^\s*warning:", r"^\s*error:",
                                           r": failed\b", r"isn't ported"),
                                      allow=(r"^WARNING: Patch ",)),
        "parties": checks.command("parties", PY + ["tools/bc_party_refs.py", "{dir}"], cwd=PR, parse=parties),
        "gifts": checks.command("gifts", PY + ["tools/bc_gifts.py", "check"], cwd=PR, once=True),
        "tests": checks.unittests("tests", "tests.test_bc", cwd=PR, once=True),
        "events": checks.unittests("events", "tests.test_bc_events", cwd=PR, once=True),
    },
    depends=[(os.path.join(PR, "..", "kit", "pr", "tools"), lambda f: f.endswith(".py")),
             (os.path.join(PR, "..", "kit", "pr", "data"), lambda f: f.endswith(".json")),
             (HERE, lambda f: f.endswith((".py", ".json")) and not f.endswith("_audit.py")),
             (os.path.join(PR, "data"), lambda f: f.endswith(".json") and f != "baseline.json"),
             (os.path.join(PR, "..", "mods", "beyond-chaos", "src", "BeyondChaos"), lambda f: f.endswith(".py"))],
    jobs=2)

if __name__ == "__main__":
    prepare()
    sys.exit(gate.main(PROFILE))
