using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using PrKit.Seeds;

// Beyond Chaos's flags on the kit's flag model: presets round-trip, every row the screen offers steps and
// toggles into a flag string BC's parser accepts (tests/test_bc.py reads the cases this writes).
static class Program
{
    static int failures;

    static void Check(bool ok, string what)
    {
        if (ok) return;
        failures++;
        Console.WriteLine("FAIL " + what);
    }

    // a seed's contents as the seed screen lists them (the kit's SeedContents; the file is tools/bc_contents.py's)
    static void Contents()
    {
        var c = SeedContents.Parse("[{\"title\":\"Shops\",\"entries\":[{\"title\":\"Vector weapons\",\"value\":\"3 items\"," +
                                   "\"lines\":[\"Kotetsu\\t2800\",\"Half price for Edgar.\"]},{\"title\":\"Jidoor\"}]}]");
        string Shown() => string.Join("; ", SeedContents.List(c.Sections[0]).Select(r => $"{(r.Entry == null ? "  " : "")}{r.Label}={r.Value}"));
        Check(c.Sections.Count == 1 && c.Sections[0].Title == "Shops", "contents: one section");
        Check(Shown() == "Vector weapons=3 items; Jidoor=", $"contents: closed entries only: {Shown()}");
        c.Sections[0].Entries[0].Open = true;
        Check(Shown() == "Vector weapons=3 items;   Kotetsu=2800;   Half price for Edgar.=; Jidoor=", $"contents: an open entry's lines under it: {Shown()}");
        Check(SeedContents.Load(System.IO.Path.GetTempPath()) == null, "contents: none in a seed made before them");
    }

    // the player's own flag sets (the kit's SavedFlagSets): kept over a restart, replaced by name, never written over a
    // file that can't be read
    static void FlagSets()
    {
        var file = System.IO.Path.Combine(System.IO.Path.GetTempPath(), $"bc-flagsets-{System.Guid.NewGuid():N}", "flagsets.json");
        try
        {
            var sets = new SavedFlagSets(file);
            Check(sets.Save("  Mine ", "b c", new[] { ("mode", "normal") }) == null && sets.Save("Race", "b", null) == null, "flag sets: saved");
            Check(sets.Save("MINE", "b c d", new[] { ("mode", "katn") }) == null, "flag sets: saved over");
            Check(sets.Save("  ", "b", null) != null, "flag sets: a name is needed");
            var again = new SavedFlagSets(file);
            Check(string.Join("; ", again.Items.Select(x => $"{x.Name}={x.Flags} {string.Join(",", x.Extra.Select(e => e.Key + ":" + e.Value))}")) ==
                  "MINE=b c d mode:katn; Race=b ", "flag sets: read back");
            Check(again.Delete("mine") == null && again.Delete("mine") != null && new SavedFlagSets(file).Items.Count == 1, "flag sets: deleted");
            System.IO.File.WriteAllText(file, "[{\"name\": \"Half");
            var broken = new SavedFlagSets(file);
            Check(broken.Error != null && broken.Save("New", "b", null) != null && System.IO.File.ReadAllText(file).EndsWith("Half"), "flag sets: a broken file is left alone");
        }
        finally { if (System.IO.Directory.Exists(System.IO.Path.GetDirectoryName(file))) System.IO.Directory.Delete(System.IO.Path.GetDirectoryName(file), true); }
    }

    static void BingoAnswers()
    {
        var b = new BeyondChaos.PR.Bingo();
        Check(b.ToString() == "aims,5,n,1", "bingo: BC's defaults");
        foreach (var kind in "aims") b.Toggle(kind);
        Check(b.ToString() == "s,5,n,1", "bingo: the last kind stays");
        b.Toggle('a'); b.StepDifficulty(1); b.Size = 7; b.Cards = 12;
        Check(b.ToString() == "as,7,h,12" && BeyondChaos.PR.Bingo.Parse(b.ToString()).ToString() == "as,7,h,12", "bingo: there and back");
        Check(BeyondChaos.PR.Bingo.Parse("z,40,q,0").ToString() == "aims,7,n,1" && BeyondChaos.PR.Bingo.Parse(null).ToString() == "aims,5,n,1", "bingo: nonsense");
    }

    // the opening's colour changes (tools/bc_opening.py keeps them, test_bc BcOpeningColors holds them to BC's own)
    static void OpeningColorChanges()
    {
        BeyondChaos.PR.ColorChange Of(string json) => BeyondChaos.PR.ColorChange.Parse(System.Text.Json.JsonDocument.Parse(json).RootElement);
        Check(Of("{\"swap\": \"201\", \"middle\": 0}").Of(80, 160, 240) == (240, 80, 160), "opening: each channel from the one named");
        Check(Of("{\"swap\": \"201\", \"middle\": -45}").Of(80, 160, 240) == (240, 80, 120), "opening: the middle halfway to the lowest");
        Check(Of("{\"swap\": \"012\", \"middle\": 45}").Of(80, 160, 240) == (80, 200, 240), "opening: the middle halfway to the highest");
        Check(Of("{\"swap\": \"210\", \"middle\": 75}").Of(255, 255, 255) == (255, 255, 255) && Of("{\"swap\": \"210\", \"middle\": -75}").Of(0, 0, 0) == (0, 0, 0), "opening: white and black stay");
        var byLight = Of("{\"swap\": [" + string.Join(",", Enumerable.Range(0, 94).Select(i => i < 40 ? "\"210\"" : "\"012\"")) + "], \"middle\": 0}");
        Check(byLight.Of(80, 16, 0) == (0, 16, 80) && byLight.Of(248, 160, 0) == (248, 160, 0), "opening: dark and light colours apart");
        try { Of("{\"swap\": \"013\", \"middle\": 0}"); Check(false, "opening: a channel there isn't"); } catch (FormatException) { }
    }

    static int Main(string[] args)
    {
        var path = args.Length > 0 ? args[0] : Path.Combine("..", "BcPlugin", "bc_flags.json");
        var outPath = args.Length > 1 ? args[1] : "bc_flags_cases.tsv";
        var set = FlagSet.Load(File.ReadAllText(path));
        Check(set.Style == FlagStyle.Colon, "BC's flags use the colon style");
        Console.WriteLine($"BC {set.Version}: {set.Flags.Count} flags, {set.Sections.Count} sections, {set.Presets.Count} presets, {set.Modes.Count} modes");
        var cases = new List<(string Name, string Flags)>();

        // the kit's rage rules (BcSkills: `o`/`w` teach a won battle's rages): ability 799 + PR monster 1..255
        Contents();
        FlagSets();
        BingoAnswers();
        OpeningColorChanges();
        Check(PrKit.Ff6.SnesRagesRules.RageAbility(1) == 800 && PrKit.Ff6.SnesRagesRules.RageAbility(255) == 1054, "rage abilities 800..1054");
        Check(PrKit.Ff6.SnesRagesRules.RageAbility(0) == 0 && PrKit.Ff6.SnesRagesRules.RageAbility(256) == 0, "no rage for 0 or past 255");
        // bc-15's battle 1 (party 1: one monster 26) teaches rage 825, in range; bc-15b's battle 207 (Ahriman 252) 1051
        Check(string.Join(",", PrKit.Ff6.SnesRagesRules.Rages(new[] { 26 })) == "825" &&
              string.Join(",", PrKit.Ff6.SnesRagesRules.Rages(new[] { 252, 252, 252 })) == "1051", "bc-15's battles' rages");
        Check(string.Join(",", PrKit.Ff6.SnesRagesRules.Rages(new[] { 13, 1, 13, 0, 300, 255 })) == "812,800,1054",
              "a battle's rages: in order, once each");

        // presets: parse -> serialize keeps every flag and value, nothing unknown
        foreach (var p in set.Presets)
        {
            var v = new FlagValues(set);
            v.Parse(p.Value);
            Check(v.Unknown.Count == 0, $"preset {p.Key}: unknown tokens {string.Join(" ", v.Unknown)}");
            var again = v.Serialize();
            var want = new HashSet<string>(p.Value.Split(' ', StringSplitOptions.RemoveEmptyEntries).Select(t => t.ToLowerInvariant()));
            var have = new HashSet<string>(again.Split(' ', StringSplitOptions.RemoveEmptyEntries));
            Check(want.SetEquals(have), $"preset {p.Key}: {string.Join(" ", want.Except(have))} lost, {string.Join(" ", have.Except(want))} added");
            var v2 = new FlagValues(set);
            v2.Parse(again);
            Check(v2.Serialize() == again, $"preset {p.Key}: serialize is stable");
            cases.Add(("preset " + p.Key, again));
        }

        // every flag: on with its default, and each value it steps through (with New Player's flags around it)
        var basis = set.Presets.TryGetValue("New Player", out var np) ? np : "";
        foreach (var d in set.Flags.Values)
        {
            var v = new FlagValues(set);
            v.Parse(basis);
            v.Set(d.Flag);
            Check(v.IsOn(d.Flag), $"{d.Flag} turns on");
            cases.Add(($"{d.Flag} on", v.Serialize()));
            if (d.Nargs == 0) { v.Step(d, 0, -1); Check(!v.IsOn(d.Flag), $"{d.Flag} turns off"); continue; }
            var seen = new HashSet<string>();
            for (int i = 0; i < 300 && v.IsOn(d.Flag); i++)
            {
                var value = v.Values(d.Flag).FirstOrDefault() ?? "";
                if (!seen.Add(value)) break;
                cases.Add(($"{d.Flag}={value}", v.Serialize()));
                v.Step(d, 0, +1, d.Type == FlagType.Float ? 7 : 1);
            }
            // a long press left stops at the first value; the next press goes below it (BC's special
            // value such as "random", then off)
            v.Step(d, 0, -1, 100000);
            Check(v.IsOn(d.Flag), $"{d.Flag}: a long press left stops at the first value");
            if (d.Special != null && v.Values(d.Flag).FirstOrDefault() != d.Special)
            {
                v.Step(d, 0, -1);
                Check(v.Values(d.Flag).FirstOrDefault() == d.Special, $"{d.Flag}: below its range is {d.Special}");
            }
            v.Step(d, 0, -1);
            Check(!v.IsOn(d.Flag), $"{d.Flag}: below its first value is off");
        }

        // conflicts: turning a flag on turns its conflicts off
        foreach (var d in set.Flags.Values.Where(d => d.Conflicts.Length > 0))
            foreach (var c in d.Conflicts.Where(set.Flags.ContainsKey))
            {
                var v = new FlagValues(set);
                v.Set(c);
                v.Set(d.Flag);
                Check(!v.IsOn(c) && v.IsOn(d.Flag), $"{d.Flag} turns {c} off");
            }

        File.WriteAllLines(outPath, cases.Select(c => c.Name + "\t" + c.Flags));
        Console.WriteLine($"{cases.Count} flag strings -> {outPath}; {failures} failures");
        return failures == 0 ? 0 : 1;
    }
}
