"""The ROM-free Beyond Chaos generator against the real-ROM one (dev tool, needs the vanilla ROM): the same seed
made both ways must give the same seed folder (as tools/wc_parity.py does for WC).

  python tools/bc_parity.py [--keep DIR] [--draws] [--live] [--mode MODE] SEED PRESET_OR_- [FLAGS...]
  python tools/bc_parity.py [--keep DIR] --codes SEED     every option no preset has, a handful to a seed, and the holidays

PRESET is one of BC's presets ("New Player", "Intermediate Player", ...: tools/bc_trace.py preset_flags) or
- for none. Runs tools/bc_seed.py with FF6_BC_ROMFREE=0 and =1 and compares every file the plugin applies
(master tables, messages, files/), bc_seed.json (all but its timestamps) and BC's own log (bc_log.txt, the
game guide BC writes). --draws first compares BC's random draws stage by stage (tools/bc_trace.py, faster to
read when something differs). --codes: the data a player's generator has (tools/bc_basedata.py) was traced on the
presets, so an option outside them (or a holiday, which the seed's number brings) can read something it lacks. Both seeds are made from one snapshot of the tools
and pr/data (other sessions edit them all day; --live: from the tools as they are). The files of the game the ROM-free
seed opens must all be in a player's generator too (bc_bundle: VANILLA_DIRS, vanilla_files). Exit 0 when the seeds are
the same and nothing is missing.
"""
import filecmp
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent import futures

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import kitpath  # noqa: E402,F401

VOLATILE = ("created", "seconds")
MODE = "normal"
# bc_seed.py with a list of the game's files it opens: python -c WATCH LIST_FILE bc_seed.py ARGS... Not those read for
# what the bundle ships worked out (bc_bundle: port_chests.SIZES_FILE, idmap.PARTY_FILE; bc_music.DOORS_FILE), nor the
# searches for chests and for a battle in a chest's scene, which look into every map file and scene (seed_live.chest_files,
# empty_chest_files and miab_files ship those that have one; one that isn't there counts as without, as it is)
WATCH = """
import os, runpy, sys
to, script = sys.argv[1:3]
sys.argv = sys.argv[2:]
sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
import kitpath, prdata
root, seen = os.path.normcase(os.path.abspath(prdata.VANILLA)) + os.sep, set()
def shipped(frame):
    while frame:
        if (os.path.basename(frame.f_code.co_filename), frame.f_code.co_name) in {("port_chests.py", "pr_size"), ("port_chests.py", "_scan_chests_now"),
                                                                               ("port_chests.py", "empty_chests"), ("idmap.py", "_formation_parties"),
                                                                               ("snes_music.py", "door_graph"), ("port_chests.py", "miab_scripts")}:
            return True
        frame = frame.f_back
def hook(event, args):
    if event == "open" and isinstance(args[0], str):
        path = os.path.normcase(os.path.abspath(args[0]))
        if path.startswith(root) and not shipped(sys._getframe(1)):
            seen.add(path[len(root):].replace(os.sep, "/"))
sys.addaudithook(hook)
try:
    runpy.run_path(script, run_name="__main__")
finally:
    with open(to, "w", encoding="utf-8") as f:
        f.write("\\n".join(sorted(seen)))
"""


def snapshot(tmp):
    """A frozen copy of the tools (and pr/data, the flag list) both generations run from: other sessions edit
    these files all day, and a step that changed between the two runs would show as a difference. The game's
    extract (FF6PR_ROOT), BC's source and its working folder stay the project's."""
    import bc_run
    snap = os.path.join(tmp, "snapshot")
    shutil.rmtree(snap, ignore_errors=True)
    shutil.copytree(HERE, os.path.join(snap, "tools"), ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(os.path.join(ROOT, "data"), os.path.join(snap, "data"))
    # the kit where the snapshot's kitpath looks for it, as in this repository (a bundle has its tools among ours)
    if kitpath.TOOLS:
        for folder in ("tools", "data"):
            shutil.copytree(os.path.join(os.path.dirname(kitpath.TOOLS), folder), os.path.join(tmp, "kit", "pr", folder),
                            ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
    os.makedirs(os.path.join(snap, "plugin", "BcPlugin"))
    shutil.copy2(os.path.join(ROOT, "plugin", "BcPlugin", "bc_flags.json"), os.path.join(snap, "plugin", "BcPlugin"))
    # FF6's resident waveforms as the player bundle has them (data/ff6_resident.json: bc_music.bundle_data): the
    # snapshot has no ROM beside it, so without this its ROM-free seed would lack them and differ from BC's exe's
    import bc_music
    res = bc_music.resident_source()
    if isinstance(res, dict):
        bc_music.SS.write_resident_file(res, os.path.join(snap, "data", bc_music.RESIDENT_FILE))
    env = {"FF6PR_ROOT": ROOT, "FF6_BC_SRC": os.path.abspath(bc_run.SRC), "FF6_BC_HOME": os.path.abspath(bc_run.HOME)}
    return snap, env


SNAP = None   # (folder, env) when a snapshot is in use


def make(seed, preset, flags, out, romfree):
    env = dict(os.environ, FF6_BC_ROMFREE="1" if romfree else "0", PYTHONIOENCODING="utf-8", PYTHONWARNINGS="ignore")
    tools, cwd = HERE, ROOT
    if SNAP:
        env.update(SNAP[1])
        tools, cwd = os.path.join(SNAP[0], "tools"), SNAP[0]
    cmd = [sys.executable] + (["-c", WATCH, out + ".reads"] if romfree else [])
    cmd += [os.path.join(tools, "bc_seed.py"), "--seed", seed, "--mode", MODE, "--out", out]
    if preset and preset != "-":
        cmd += ["--preset", preset]
    if flags:
        cmd += ["--flags=" + " ".join(flags)]
    p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise SystemExit(f"{'ROM-free' if romfree else 'real ROM'} generation failed: {(p.stdout + p.stderr)[-1500:]}")
    return p.stdout.strip().splitlines()[-1]


def compare(a, b):
    diffs = []
    for root, _, files in os.walk(a):
        for fn in files:
            pa = os.path.join(root, fn)
            rel = os.path.relpath(pa, a)
            pb = os.path.join(b, rel)
            if fn == "generate.log":
                continue
            if not os.path.exists(pb):
                diffs.append(f"only in the real-ROM seed: {rel}")
            elif fn == "bc_seed.json":
                ja, jb = (json.load(open(x, encoding="utf-8")) for x in (pa, pb))
                for k in sorted(set(ja) | set(jb)):
                    if k not in VOLATILE and ja.get(k) != jb.get(k):
                        diffs.append(f"bc_seed.json: {k} differs")
            elif fn.endswith(".txt") and not filecmp.cmp(pa, pb, shallow=False):
                la, lb = (open(x, encoding="utf-8", errors="replace").read().splitlines() for x in (pa, pb))
                first = next((i for i, (x, y) in enumerate(zip(la, lb)) if x != y), min(len(la), len(lb)))
                diffs.append(f"{rel} differs from line {first + 1}: {la[first:first + 1]} / {lb[first:first + 1]}")
            elif not filecmp.cmp(pa, pb, shallow=False):
                diffs.append(f"differs: {rel}")
    for root, _, files in os.walk(b):
        for fn in files:
            rel = os.path.relpath(os.path.join(root, fn), b)
            if fn != "generate.log" and not os.path.exists(os.path.join(a, rel)):
                diffs.append(f"only in the ROM-free seed: {rel}")
    return diffs


def missing(out):
    """The game's files the ROM-free seed at `out` opened that a player's generator doesn't have."""
    import bc_bundle
    with open(out + ".reads", encoding="utf-8") as f:
        read = f.read().split()
    have = {f.lower() for f in bc_bundle.vanilla_files()}
    return [f for f in read if f not in have and f.split("/")[0] not in bc_bundle.VANILLA_DIRS]


def draws(seed, preset, flags, tmp):
    """BC's draws both ways (tools/bc_trace.py record --draws-only), compared stage by stage."""
    import bc_trace
    runs = []
    for romfree in (False, True):
        d = os.path.join(tmp, "draws_romfree" if romfree else "draws_rom")
        cmd = [sys.executable, "-W", "ignore", os.path.join(HERE, "bc_trace.py"), "record", d, "--seed", seed,
               "--draws-only"] + (["--preset", preset] if preset and preset != "-" else []) + \
              (["--flags=" + " ".join(flags)] if flags else []) + (["--romfree"] if romfree else [])
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode != 0:
            raise SystemExit(f"bc_trace failed: {(p.stdout + p.stderr)[-1500:]}")
        runs.append(d)
    return bc_trace.diff(*runs)


def code_groups(doc, base="New Player", size=9):
    """Every option of bc_flags.json that no preset has, on top of `base`: [flag lists for a seed], with what they need
    and without what they rule out. An option with values gets one that isn't its default."""
    flags = {v["code"]: v for v in doc["flags"].values()}
    preset = lambda text: {t.split(":")[0]: t for t in text.split()}     # noqa: E731
    used = set().union(*(preset(t) for t in doc["presets"].values()))

    def text(code):
        f = flags[code]
        if f["type"] == "bool":
            return code
        if f["type"] == "int":
            return f"{code}:{(int(f['min']) + int(f['max'])) // 2}"
        return f"{code}:{next(c for c in f['choices'] if c != f['default'])}"

    def clash(a, b):
        return b in flags[a].get("conflicts", []) or a in flags[b].get("conflicts", [])

    def needs(code):
        return [k for r in flags[code].get("requires", []) for k in r]
    groups = []
    for code in (c for c in flags if c not in used):
        want = [code] + needs(code)
        for g in groups:
            if len(g) < size and not any(clash(a, b) for a in want for b in g if a in flags and b in flags):
                break
        else:
            groups.append(g := {})
        for c in want:
            g[c] = text(c)
    out = []
    for g in groups:
        kept = {c: t for c, t in preset(doc["presets"][base]).items() if c not in g and not any(
            clash(c, x) for x in g if c in flags and x in flags)}
        out.append((sorted(g.values()), list(kept.values()) + list(g.values())))
    return out


HOLIDAYS = {"Christmas": "1009281600", "Halloween": "1004529600"}     # no option turns them on: the seed's number is the date


def codes(seed, tmp):
    """code_groups' seeds and the two holidays' both ways: the number that failed or differ."""
    with open(os.path.join(ROOT, "plugin", "BcPlugin", "bc_flags.json"), encoding="utf-8") as f:
        doc = json.load(f)
    groups = [(new, flags, seed) for new, flags in code_groups(doc)]
    groups += [([name], doc["presets"]["New Player"].split(), day) for name, day in HOLIDAYS.items()]
    bad = 0
    for i, (new, flags, seed) in enumerate(groups):
        a, b = os.path.join(tmp, f"rom{i}"), os.path.join(tmp, f"romfree{i}")
        try:
            with futures.ThreadPoolExecutor(2) as pool:
                for done in [pool.submit(make, seed, "-", flags, a, False), pool.submit(make, seed, "-", flags, b, True)]:
                    done.result()
            diffs = compare(a, b) + [f"not in a player's generator: {f}" for f in missing(b)]
        except SystemExit as e:
            diffs = [str(e)]
        print(f"{'DIFFERS' if diffs else 'same'}: {' '.join(new)}" + "".join(f"\n    {d}" for d in diffs[:12]), flush=True)
        bad += bool(diffs)
        shutil.rmtree(a, ignore_errors=True)
        shutil.rmtree(b, ignore_errors=True)
    print(f"{len(groups) - bad} of {len(groups)} seeds the same with and without the ROM")
    return bad


def main(argv):
    global SNAP, MODE
    keep, with_draws, live, sweep = None, False, False, False
    while argv[:1] in (["--keep"], ["--draws"], ["--live"], ["--codes"], ["--mode"]):
        if argv[0] == "--keep":
            keep, argv = argv[1], argv[2:]
        elif argv[0] == "--mode":
            MODE, argv = argv[1], argv[2:]
        elif argv[0] == "--draws":
            with_draws, argv = True, argv[1:]
        elif argv[0] == "--codes":
            sweep, argv = True, argv[1:]
        else:
            live, argv = True, argv[1:]
    seed, preset, flags = argv[0], "-" if sweep else argv[1], argv[2:]
    tmp = os.path.abspath(keep) if keep else tempfile.mkdtemp(prefix="bc_parity_")
    os.makedirs(tmp, exist_ok=True)
    a, b = os.path.join(tmp, "rom"), os.path.join(tmp, "romfree")
    if not live:
        SNAP = snapshot(tmp)
    try:
        if sweep:
            return 1 if codes(seed, tmp) else 0
        if with_draws and draws(seed, preset, flags, tmp):
            print("BC's draws differ")
            return 1
        print("real ROM: ", make(seed, preset, flags, a, False))
        print("ROM-free: ", make(seed, preset, flags, b, True))
        diffs = compare(a, b)
        print("\n".join(diffs) if diffs else "the same seed folder")
        lacking = missing(b)
        print("\n".join(["not in a player's generator:"] + lacking) if lacking else
              "every file of the game it opened is in a player's generator")
        diffs += lacking
        return 1 if diffs else 0
    finally:
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
