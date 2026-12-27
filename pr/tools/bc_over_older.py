"""A player zip unpacked over older ones: does its generator start, and does it make the same seed as a clean install?

Players unpack a new zip over the old one, which leaves the files the old one had and the new one dropped (0.1.18 over
0.1.17 made no seed, 2026-12-27). Run it for a release, with the zips players have:

    python tools/bc_over_older.py NEW.zip --over 0.1.17.zip --over 0.1.15.zip --over 0.1.17.zip,0.1.18.zip
                                  [--game DIR] [--work DIR] [--seed N] [--preset P] [--start-only]

Every --over also gets LEFT_BY_OLDER and a made-up script beside the generator's own. What the folder holds after
"old, then new" is the new zip's files plus those only the old ones have, so the new zip is unpacked once and each case
adds its leftovers to it; two cases with the same leftovers are one. --game: the game's folder, only read (its data is
made in the work folder, as on a player's machine). Exit 1: a case doesn't start, or makes another seed.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = "BepInEx/BeyondChaos/"
GEN = ROOT + "generator/"
# scripts of versions before 0.1.15, which no zip at hand may have; found on a player's machine beside 0.1.18
LEFT_BY_OLDER = {GEN + "tools/snes_descriptions.py": b"raise SystemExit('a script of an older version ran')\n",
                 GEN + "tools/zz_made_up.py": b"raise SystemExit('a script no version has ran')\n"}
TIMES = ("bc_seed.json", "generate.log")   # these say when and where the seed was made


def files(z):
    return {i.filename: i for i in z.infolist() if not i.is_dir() and i.filename.startswith(ROOT)}


def leftovers(new, olds):
    """{path: bytes} the older zips (in the order they were unpacked) leave beside the new one's files."""
    keep, out = set(files(new)), {}
    for z in olds:
        for name, info in files(z).items():
            if name not in keep:
                out[name] = z.read(info)
    return out


def tree(folder):
    out = {}
    for r, _, names in os.walk(folder):
        for n in names:
            p = os.path.join(r, n)
            with open(p, "rb") as f:
                out[os.path.relpath(p, folder).replace(os.sep, "/")] = hashlib.sha1(f.read()).hexdigest()
    return out


def differences(a, b):
    """The files two seeds differ in (tree()), but for those that say when they were made."""
    return sorted(n for n in set(a) | set(b) if a.get(n) != b.get(n) and os.path.basename(n) not in TIMES)


def run(work, script, *args):
    gen = os.path.join(work, *GEN.strip("/").split("/"))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "VIRTUAL_ENV", "FF6_"))}
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([os.path.join(gen, "python", "python.exe"), "-B", os.path.join(gen, "tools", script), *args],
                       cwd=os.path.join(gen, "tools"), env=env, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    last = (p.stdout + p.stderr).strip().splitlines()
    return p.returncode, last[-1][:300] if last else ""


def put(work, left):
    for name, data in left.items():
        p = os.path.join(work, *name.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)


def take(work, left):
    for name in left:
        os.remove(os.path.join(work, *name.split("/")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("new")
    ap.add_argument("--over", action="append", default=[], help="older zips in the order they were unpacked: A.zip,B.zip")
    ap.add_argument("--game", default=r"D:\SteamLibrary\steamapps\common\FINAL FANTASY VI PR")
    ap.add_argument("--work", help="an empty folder to use and keep (default: a temporary one)")
    ap.add_argument("--seed", default="1234567890")
    ap.add_argument("--preset", default="Chaotic Player")
    ap.add_argument("--start-only", action="store_true", help="only start the generator: no seed, no game needed")
    a = ap.parse_args()
    work = a.work or tempfile.mkdtemp(prefix="bc_over_")
    if a.work and os.path.isdir(work) and os.listdir(work):
        raise SystemExit(f"{work} isn't empty")
    bad, seeds = [], {}

    def seed(name):
        out = os.path.join(work, "seed")
        shutil.rmtree(out, ignore_errors=True)
        rc, last = run(work, "bc_seed.py", "--seed", a.seed, "--preset", a.preset, "--out", out)
        got = tree(out)
        if rc or not got:
            bad.append(name)
            print(f"  FAIL {name}: no seed (exit {rc}): {last}", flush=True)
        return got

    try:
        with zipfile.ZipFile(a.new) as z:
            names = list(files(z)) if not a.start_only else [
                n for n in files(z) if n[len(GEN):].split("/")[0] in ("python", "tools", "bc", "data", "bundle.json")]
            z.extractall(work, names)
        print(f"{os.path.basename(a.new)}: {len(names)} files")
        rc, last = run(work, "bc_seed.py", "--help")
        if rc:
            raise SystemExit(f"FAIL: a clean install's generator doesn't start: {last}")
        clean = None
        if not a.start_only:
            rc, last = run(work, "bc_gamedata.py", "setup", "--game", a.game, "--magicite", os.path.join(work, "Magicite"))
            if rc:
                raise SystemExit(f"FAIL: the game's data: {last}")
            clean = seed("a clean install")
            if bad:
                raise SystemExit(1)
            print(f"  clean install: seed {a.seed} ({a.preset}), {len(clean)} files", flush=True)
        for case in a.over:
            olds = [zipfile.ZipFile(p) for p in case.split(",")]
            with zipfile.ZipFile(a.new) as z:
                left = {**leftovers(z, olds), **LEFT_BY_OLDER}
            name = "over " + " + ".join(os.path.basename(p) for p in case.split(","))
            key = hashlib.sha1(json.dumps(sorted((n, hashlib.sha1(d).hexdigest()) for n, d in left.items())).encode()).hexdigest()
            if key in seeds:
                print(f"  {seeds[key][1]} {name}: the same {len(left)} leftovers as {seeds[key][0]}")
                bad += [name] if seeds[key][1] == "FAIL" else []
                continue
            put(work, left)
            rc, last = run(work, "bc_seed.py", "--help")
            if rc:
                bad.append(name)
                print(f"  FAIL {name}: {len(left)} leftovers, the generator doesn't start: {last}")
            elif clean is None:
                print(f"  ok {name}: {len(left)} leftovers, the generator starts")
            else:
                got = seed(name)
                diff = differences(clean, got) if got else []
                if diff:
                    bad.append(name)
                    print(f"  FAIL {name}: {len(diff)} files of the seed differ: {', '.join(diff[:8])}")
                elif got:
                    print(f"  ok {name}: {len(left)} leftovers, the same seed ({len(got)} files)", flush=True)
            seeds[key] = name, "FAIL" if name in bad else "ok"
            take(work, left)
    finally:
        if not a.work:
            shutil.rmtree(work, ignore_errors=True)
    print("FAIL" if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
