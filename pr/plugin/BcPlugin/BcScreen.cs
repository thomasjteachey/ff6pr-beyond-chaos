using System.Collections.Generic;
using System.Linq;
using PrKit.Seeds;

namespace BeyondChaos.PR
{
    // The Beyond Chaos screen: the kit's options screen with BC's own rules. Seeds are numbers (BC keeps
    // the last 10 digits), a seed has a mode, and the mode decides which flags may be on (BC's
    // Mode.forced_flags / prohibited_flags). Every flag, ported or not, goes to BC's own randomizer,
    // so a seed is the one BC's exe makes from the same seed, mode and flags.
    sealed class BcScreen : SeedScreen
    {
        public BcScreen()
        {
            Name = "Beyond Chaos";
            Tag = "[bc screen]";
        }

        public override string Title => $"Beyond Chaos {Defs?.Version?.Replace("CE-", "CE ")}";
        public override string SeedHelp =>
            "The same seed, mode and flags make the same game as Beyond Chaos CE 6.1.3's own randomizer. " +
            "A: type a seed (digits). Left/right: a new random seed.";
        public override string PresetHelp => "Beyond Chaos's presets (New Player ... Race Insane) set every flag. Change any flag on the pages after this one (L/R).";
        public override string FlagsHelp => "A: edit as text (BC's own flag string: \"b c e ... expboost:2.0\"; Ctrl+V pastes).";
        public override string PortNote => "Pages marked * work partly in the Pixel Remaster port so far, dimmed ones not yet (BC's assembly, " +
                                           "events, sprites, music). Every flag still goes into BC's own seed.";
        public override string PortHelp(string port) => port switch
        {
            "no" => "Not in the Pixel Remaster port yet: Beyond Chaos still makes its seed with it, but its effect isn't in this game. ",
            "partly" => "Partly in the Pixel Remaster port (BC's data yes, its assembly / events not all yet). ",
            "na" => "No bearing on the Pixel Remaster: ",       // each such flag's help gives the reason (bc_flags_export PORT_NOTE)
            "later" => "Not in the Pixel Remaster port yet: ",
            _ => "",
        };

        // BC: int(seed) % 10**10; a random one as BC makes it when the seed is left blank (the time)
        public override string RandomSeed() => new System.Random().NextInt64(1, 10_000_000_000).ToString();
        public override bool SeedChar(char c) => char.IsDigit(c);
        public override string SeedRule => "Beyond Chaos seeds are numbers (up to 10 digits).";

        public override bool LooksLikeFlags(string text)
        {
            var v = new FlagValues(Defs);
            v.Parse(text);
            return v.Count > 0;
        }

        public override (string Name, string Value)[] ExtraArgs() =>
            new[] { ("mode", modeName) }.Concat(values != null && values.IsOn(Bingo.Flag) ? new[] { ("bingo", bingo.ToString()) } : new (string, string)[0]).ToArray();

        protected override void SetExtra(string name, string value)
        {
            if (name == "mode" && Defs.Modes.Any(m => m.Name == value && m.Ported)) modeName = value;
            else if (name == "bingo") bingo = Bingo.Parse(value);
        }

        protected override void OnActiveSeed(SeedInfo s)
        {
            if (!(s is BcSeeds.Seed b)) return;
            modeName = b.Mode;
            bingo = Bingo.Parse(b.Bingo);
        }

        // --- what BC's own window asks when a seed has bingoboingo (its BingoPrompts) ---------------------------------
        Bingo bingo = new Bingo();

        protected override IEnumerable<Row> MoreFlagRows(FlagDef d)
        {
            if (d.Flag != Bingo.Flag) yield break;
            foreach (var (letter, name) in Bingo.Kinds)
                yield return new Row
                {
                    Label = $"{name} on the cards",
                    Value = bingo.Has(letter) ? "On" : "Off",
                    Help = "What a card's squares can ask for: at least one kind stays on.",
                    Step = (_, __) => bingo.Toggle(letter),
                    Activate = () => bingo.Toggle(letter),
                };
            yield return new Row
            {
                Label = "Size", Value = $"{bingo.Size} x {bingo.Size}", Help = "Squares along a card's side: 2 to 7.",
                Step = (dir, _) => bingo.Size = System.Math.Clamp(bingo.Size + dir, 2, 7),
            };
            yield return new Row
            {
                Label = "Difficulty", Value = bingo.DifficultyName, Help = "Easy takes the squares from the easier half of the seed, Hard from the harder half.",
                Step = (dir, _) => bingo.StepDifficulty(dir), Activate = () => bingo.StepDifficulty(1),
            };
            yield return new Row
            {
                Label = "Cards", Value = bingo.Cards.ToString(), Help = "How many cards to make, one a player: 1 to 99.",
                Step = (dir, amount) => bingo.Cards = System.Math.Clamp(bingo.Cards + dir * amount, 1, 99),
            };
        }

        protected override string SeedLabel(SeedInfo s) => s.SeedText;
        protected override string SeedValue(SeedInfo s) => s is BcSeeds.Seed b ? BcSeeds.ModeLabel(b.Mode) : "";
        protected override string SeedDetails(SeedInfo s) =>
            $"Mode: {(s is BcSeeds.Seed b ? BcSeeds.ModeLabel(b.Mode) : "?")}   Flags: {s.Flags}";

        Mode CurrentMode => Defs.Modes.FirstOrDefault(m => m.Name == modeName);

        protected override IEnumerable<Row> MoreMainRows()
        {
            var modes = Defs.Modes;
            if (modes.Count == 0) yield break;
            var mode = CurrentMode ?? modes[0];
            // bc_flags.json's modes say which are ported (tools/bc_flags_export.py PORTED_MODES); the others show what's coming
            var portedLabels = string.Join(", ", modes.Where(m => m.Ported).Select(m => m.Label));
            var later = string.Join(", ", modes.Where(m => !m.Ported).Select(m => m.Label));
            yield return new Row
            {
                Label = "Mode",
                Value = mode.Label + (mode.Ported ? "" : "  (not yet in this port)"),
                Help = mode.Help + (mode.Ported ? "" : $"  Not yet in the Pixel Remaster port (ported: {portedLabels})."),
                Step = (d, _) =>
                {
                    // the ported modes only
                    var ported = modes.Where(m => m.Ported).ToList();
                    if (ported.Count == 0) return;
                    int i = ported.FindIndex(m => m.Name == modeName);
                    i = ((i < 0 ? 0 : i) + d + ported.Count) % ported.Count;
                    modeName = ported[i].Name;
                },
                Activate = () => Say(modes.Count(m => m.Ported) > 1
                    ? "Left/right: change the mode." + (later.Length > 0 ? $" ({later}: later in this port.)" : "")
                    : $"Only {portedLabels} is in the port so far ({later} later)."),
            };
        }

        // tests: the seed screen, its Mode row changed step by step, as Right does, until it is `want`; the cursor on it
        public string ModeTest(string want)
        {
            Show(true);
            Row Mode() => MoreMainRows().First(r => r.Label == "Mode");
            var seen = new List<string> { Mode().Value };
            for (int i = 0; i < Defs.Modes.Count && modeName != want; i++)
            {
                Mode().Step(1, 1);
                seen.Add(Mode().Value);
            }
            cursor = MainRows().FindIndex(r => r.Label == "Mode");
            return $"mode: {string.Join(" > ", seen)}; now {modeName}";
        }

        // a page after Seed: the current seed's guide (tools/bc_guide.py), one row a topic, its text below
        protected override int PageCount => base.PageCount + (ModOn() ? 1 : 0);
        protected override string PageTitle(int i) => i == 0 ? base.PageTitle(0) : i == 1 ? "Guide to this seed" : base.PageTitle(i - 1);
        protected override string PagePort(int i) => i <= 1 ? "yes" : base.PagePort(i - 1);
        protected override List<Row> PageRows(int i) => i == 0 ? base.PageRows(0) : i == 1 ? GuideRows() : base.PageRows(i - 1);
        protected override Section PageSection(int i) => i <= 1 ? null : base.PageSection(i - 1);

        // the field menu's entry: the party's gear at a glance (BC's party gear screen, with each one's usual name and
        // esper), then the same guide
        public void ShowSeed() => ShowPages(Title, new[]
        {
            PartyGearPage.Page("Party gear", who =>
                BcSeeds.Active != null && BcSeeds.Active.UsualNames.TryGetValue(who.characterStatusId, out var usual) ? usual : ""),
            new ListPage { Title = "Guide to this seed", Rows = GuideRows },
        });

        List<Row> GuideRows()
        {
            var rows = new List<Row>();
            var s = BcSeeds.Active;
            if (s == null || s.Guide.Count == 0)
            {
                rows.Add(new Row { Header = true, Label = s == null ? "No seed yet: generate one on the Seed page." : "This seed was made before guides: generate it again." });
                return rows;
            }
            bool known = s.Dir != null && System.IO.File.Exists(System.IO.Path.Combine(s.Dir, SeedContents.FileName));
            rows.Add(new Row
            {
                Label = "Everything in this seed (spoilers)",
                Disabled = !known,
                Help = known ? "Beyond Chaos's own game guide: characters, commands, espers, item magic, the Colosseum, monsters, shops, treasure chests."
                             : "This seed was made before its contents could be read here: generate it again (bc_log_pr.txt in its folder has them).",
                Activate = () => OpenEverything(s),
            });
            rows.Add(new Row { Header = true, Label = $"Seed {s.SeedText}: what's different (A or the help below explains each)" });
            foreach (var (title, lines) in s.Guide)
            {
                var text = string.Join(" ", lines);
                rows.Add(new Row { Label = title, Help = text, Indent = 1, Activate = () => Say(text, 12) });
            }
            return rows;
        }

        // BC's game guide of the seed (tools/bc_contents.py), a page a section
        void OpenEverything(BcSeeds.Seed s)
        {
            try { OpenContents($"Seed {s.SeedText}", SeedContents.Load(s.Dir)); }
            catch (System.Exception e) { PrKit.Hooks.WarnOnce("seed-contents", e); Say("The seed's contents can't be read."); }
        }

        // tests: open it as A on the row does, and what it shows
        public string ContentsTest()
        {
            var s = BcSeeds.Active;
            if (s == null) return "no seed";
            Show(true);
            OpenEverything(s);
            return Listing ? $"{listPages.Count} sections: {string.Join(", ", listPages.Select(p => $"{p.Title} {p.Rows().Count}"))}" : "nothing opened";
        }

        protected override string Blocked(FlagDef d)
        {
            var mode = CurrentMode;
            if (mode == null) return null;
            if (mode.Prohibited.Contains(d.Flag)) return $"Not with {mode.Label}";
            if (mode.Forced.Contains(d.Flag)) return $"Always on with {mode.Label}";
            return null;
        }
    }
}
