using System;
using System.Linq;
using System.Text.Json;
using HarmonyLib;
using Last.Battle;
using Last.Defaine;
using Last.Interpreter;
using Last.Management;
using PrKit;
using PrKit.Ff6;

namespace BeyondChaos.PR
{
    // The cave modes (ancientcave, speedcave, racecave): what their events (tools/bc_cave_story.py, bc_cave_people.py) ask of
    // the plugin. The seed says who and at what level (bc_events.json "mode:<mode>"): characters come at BC's levels,
    // never at the game's own average, and one of them may run away after a battle, as Shadow does in the game.
    //   BC:come S L          S joins at level L, healed (the reserve if the party is full)
    //   BC:gone S            S leaves with his equipment, as if he had never been here
    //   BC:ally S L A        S joins if there is room, at L or with A = 1 at the average if that is higher; map-local 0 = 1 if he's in
    //   BC:teams A|B|C       three parties of these characters (S:L, commas between them) and nobody else; map-local 1 = the party
    //                        (1-3) that walks about, before and after
    //   BC:guests S S        the guests leave if they are here
    //   BC:pilot S           party 1 is S alone, or whoever is here first if he ran away
    //   BC:runs S            S leaves in the middle of a battle (sc_b_0239, 2006, 2008) and can be found again
    static class BcCaves
    {
        static readonly string[] Modes = { "ancientcave", "speedcave", "racecave" };
        const int Friends = 96;                      // ScenarioFlag3 96 + n: the one of place n is no longer to be found (bc_cave_people.FRIENDS)
        const string AfterLeaving = "sc_secede_shadow";     // the game's own, after a battle someone left in
        static (int Status, int Level) coming;

        internal static JsonElement? Data => Modes.Select(m => BcEvents.Part(m, "mode:" + m)).FirstOrDefault(d => d != null);
        internal static bool On => Data != null;

        internal static void Patch(Harmony h)
        {
            FieldShops.Enable(h, () => On);
            FieldSaves.Enable(h, () => On);
            FieldParty.EnableMenu(h, () => On);
            PrKit.Ff6.FieldTimers.KeepOnLoss(h, () => On);        // the soldiers' fights: lost, the game goes on
            RowMenu.Enable(h, () => Data?.TryGetProperty("leaders", out _) == true);     // racecave (BC: C3/2473, C3/24B7)
            // who comes by a call of ours comes at our level; whoever comes otherwise keeps his
            SnesRecruitLevels.Apply(h, join => !On ? null : join.CharacterId == coming.Status ? coming.Level : 0);
        }

        // a script's "BC:<name> <args>"; false: not one of these
        internal static bool Call(string[] parts, MainCore mc)
        {
            Action<int[]> run = parts[0] switch
            {
                "come" => a => Come(a[0], a[1]),
                "gone" => a => global::Last.Interpreter.Instructions.SystemCall.Current.SecedeCharacter(a[0], true),
                "ally" => a => Ally(a[0], a[1], a[2] != 0),
                "guests" => a => { foreach (int who in a) if (Here(who)) Leave(who); },
                "pilot" => a => Pilot(a[0]),
                "runs" => a => RunsAway(a[0]),
                "teams" => _ => Teams(parts[1]),
                _ => null,
            };
            if (run == null) return false;
            if (mc.IsFirstClock()) run(parts[0] == "teams" ? null : parts.Skip(1).Select(int.Parse).ToArray());
            return true;
        }

        static bool Here(int status) => SnesRecruitLevels.Find(status, false) != null;

        static void Leave(int status) => global::Last.Interpreter.Instructions.SystemCall.Current.SecedeCharacter(status, false);

        static void Come(int status, int level)
        {
            coming = (status, level);
            try
            {
                global::Last.Interpreter.Instructions.SystemCall.Current.JoinCharacter(
                    status, -1, (global::Last.Defaine.User.CorpsId)1, true, true, false);
            }
            finally { coming = default; }
            Note($"{status} comes at level {SnesRecruitLevels.Find(status)?.Parameter?.ConfirmedLevel()} (BC: {level})");
        }

        static void Ally(int status, int level, bool average)
        {
            var parties = FieldParty.Parties();
            bool there = parties.Any(p => p.Contains(status));
            if (!there && parties[FieldParty.Active()].Length < 4)
            {
                Come(status, average ? Math.Max(level, SnesRecruitLevels.Average(status)) : level);
                there = true;
            }
            Set(DataStorage.Category.kMapLocalVariable, 0, there ? 1 : 0);
        }

        static void Teams(string spec)
        {
            int active = FieldParty.Active();
            var teams = spec.Split('|').Select(team => team.Split(',', StringSplitOptions.RemoveEmptyEntries)
                .Select(who => who.Split(':').Select(int.Parse).ToArray()).ToArray()).ToArray();
            foreach (var who in teams.SelectMany(t => t))
                if (!Here(who[0])) Come(who[0], who[1]);
            FieldParty.SetParties(teams.Select(t => t.Select(who => who[0]).ToArray()).ToArray(), active);
            Set(DataStorage.Category.kMapLocalVariable, 1, active + 1);
        }

        static void Pilot(int status)
        {
            if (!Here(status))
                status = Enumerable.Range(1, 14).First(Here);
            FieldParty.SetParties(new[] { new[] { status } }, 0);
        }

        // S is in the battle going on
        internal static bool Fights(int status) =>
            BattlePlugManager.Instance()?.GetPlayerUnits()?.Any(u => u?.ownedCharacterData?.characterStatusId == status) ?? false;

        // --- the one who may run away: BC's odds after a won battle that began face to face, while he stands and another does
        static bool Has(BattlePlayerData unit, ConditionType type) =>
            unit.BattleUnitDataInfo?.Parameter?.CurrentConditionList is { } list && list.ToArray().Any(c => c != null && c.ConditionType == (int)type);

        static bool Stands(BattlePlayerData unit) => unit.BattleUnitDataInfo?.Parameter?.CurrentHP > 0 &&
            !Has(unit, ConditionType.UnableFight) && !Has(unit, ConditionType.Mineralization) && !Has(unit, ConditionType.Zombie);

        internal static int Draws, TestDraw = -1;            // harness bccave draw N: the next draws give N

        // the game's draw for Shadow (Current.LotSecedeShadow) in a cave; false: no cave
        internal static bool Draw()
        {
            if (Data is not { } cave) return false;
            Set(DataStorage.Category.kScriptLocalVariable, 3, 0);
            int who = cave.GetProperty("runaway").GetInt32(), odds = cave.GetProperty("odds").GetInt32();
            var units = BattlePlugManager.Instance().GetPlayerUnits().Where(u => u != null).ToArray();
            if (!units.Any(u => u.ownedCharacterData?.characterStatusId == who)) return true;
            if (!units.Any(u => u.ownedCharacterData?.characterStatusId == who && Stands(u)) || units.Count(Stands) < 2)
            {
                Note($"{who} stays: he or everyone else is down");
                return true;
            }
            var began = BattlePlugManager.Instance().BattlePopPlug.GetResult();
            if (began is BattlePopPlug.PreeMptiveState.BackAttack or BattlePopPlug.PreeMptiveState.EnemySideAttack or
                BattlePopPlug.PreeMptiveState.SideAttack)
            {
                Note($"{who} stays: the battle began with {began}");
                return true;
            }
            int roll = TestDraw >= 0 ? TestDraw : UnityEngine.Random.Range(0, 256);
            Draws++;
            if (roll < odds) Set(DataStorage.Category.kScriptLocalVariable, 3, 1);
            Note($"does {who} run away: {roll} of 256, below {odds} he does");
            return true;
        }

        // as the game's own for Shadow (Current.RemoveShadowInBattle)
        static void RunsAway(int status)
        {
            foreach (var unit in BattlePlugManager.Instance().GetPlayerUnits())
            {
                if (unit?.ownedCharacterData?.characterStatusId != status) continue;
                Leave(status);
                unit.ownedCharacterData.IsEnableCorps = false;
            }
            foreach (var place in Data.Value.GetProperty("cast").EnumerateObject())
                if (place.Value.GetInt32() == status) Set(DataStorage.Category.kScenarioFlag3, Friends + int.Parse(place.Name), 0);
            Integrator.Instance.ReserveScript(AfterLeaving);
            Note($"{status} ran away");
        }

        static void Set(DataStorage.Category category, int index, int value) => DataStorage.Instance?.Set(category, index, value);

        static void Note(string what) => Plugin.L.LogInfo("[bc] cave: " + what);

        // --- harness
        internal static void Register() => Harness.Register("bccave", a =>
        {
            if (a.Length == 2 && a[0] == "draw") TestDraw = int.Parse(a[1]);
            return State();
        }, "bccave [draw N]: a cave game's parties, characters (level, HP) and runaway; draw N: his next draws give N (0 = he goes, -1 = by chance)");

        internal static string State()
        {
            if (Data is not { } cave) return "cave: none";
            var here = UserDataManager.Instance().OwnedCharacterList.ToArray().Where(c => c?.Parameter != null).OrderBy(c => c.characterStatusId);
            return $"cave: parties {string.Join(" | ", FieldParty.Parties().Select(p => string.Join(",", p)))}, party {FieldParty.Active() + 1} walks; here [" +
                   string.Join(" ", here.Select(c => $"{c.characterStatusId}:Lv{c.Parameter.ConfirmedLevel()}:HP{c.Parameter.CurrentHP}/{c.Parameter.ConfirmedMaxHp()}")) + "]; " +
                   $"runaway {cave.GetProperty("runaway")} at {cave.GetProperty("odds")} of 256 ({Draws} draws)";
        }
    }
}
