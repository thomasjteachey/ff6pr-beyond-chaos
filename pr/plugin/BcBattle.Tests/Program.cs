using System;
using System.Collections.Generic;
using System.Linq;
using BeyondChaos.PR;

// Beyond Chaos's game-free rules (BcBattleRules), checked offline: dotnet run -c Debug
static class Program
{
    static int failures, checks;

    static void Check(bool ok, string what)
    {
        checks++;
        if (ok) return;
        failures++;
        Console.WriteLine("FAIL " + what);
    }

    static string S(IEnumerable<int> xs) => string.Join(" ", xs);

    static int Main()
    {
        // repeats, chains, combos (BC's MultipleSpellSub / ChainSpellSub / ComboSpellSub)
        var ab = new[] { 10, 20 };
        Check(S(BcBattleRules.ActPlan("multiple", "combo", 3, ab, () => false)) == "20 0 20 0 20", "three rounds of a combo: B, then (A, B) twice");
        int heads = 0;
        Check(S(BcBattleRules.ActPlan("chain", "combo", 1, ab, () => heads++ < 2)) == "20 0 20 0 20", "a chain of a combo, two heads");
        Check(S(BcBattleRules.ActPlan("multiple", "random", 4, new[] { 10 }, () => false)) == "0 0 0", "x4 of a random skill: three more rolls");
        Check(S(BcBattleRules.ActPlan("multiple", "skill", 2, new[] { 10 }, () => true)) == "0", "Double: one more");
        Check(S(BcBattleRules.ActPlan("combo", "combo", 1, ab, () => true)) == "20", "a combo: B after A");
        Check(BcBattleRules.ActPlan("skill", "skill", 1, new[] { 10 }, () => true).Count == 0, "one skill: nothing more");
        Check(BcBattleRules.ActPlan("chain", "skill", 1, new[] { 10 }, () => true).Count == BcBattleRules.ChainCap, "a chain stops at the cap");
        Check(BcBattleRules.ActPlan("chain", "skill", 1, new[] { 10 }, () => false).Count == 0, "a chain on tails: no more");
        Check(BcBattleRules.ActPlan("multiple", "combo", 2, new[] { 10 }, () => false).SequenceEqual(new[] { 0 }), "a combo list of one skill acts as a skill");
        // every act's own skill (bc-selftest-4: seed 9859608359's "Arise + Cyclonic", PR abilities 35 then 315, ran 315 315)
        var arise = new[] { 35, 315 };
        Check(S(BcBattleRules.ActAbilities(35, BcBattleRules.ActPlan("combo", "combo", 1, arise, () => true))) == "35 315", "a combo: Arise, then Cyclonic");
        Check(S(BcBattleRules.ActAbilities(35, BcBattleRules.ActPlan("multiple", "combo", 3, arise, () => false))) == "35 315 35 315 35 315",
              "three rounds of a combo: A B A B A B");
        Check(S(BcBattleRules.ActAbilities(10, BcBattleRules.ActPlan("multiple", "skill", 2, new[] { 10 }, () => true))) == "10 10", "Double: the skill twice");
        Check(S(BcBattleRules.ActAbilities(7, null)) == "7", "one act: the row's");

        // the self-test filter
        Check(BcBattleRules.FilterMatches("commands: rows", ""), "no filter: every test");
        Check(BcBattleRules.FilterMatches("commands: rows", "all"), "all: every test");
        Check(!BcBattleRules.FilterMatches("junction acts", "!junction"), "!junction drops a junction test");
        Check(BcBattleRules.FilterMatches("items: Vigor +50%", "!junction"), "!junction keeps the rest");
        Check(BcBattleRules.FilterMatches("codes: levelcap", "commands, codes"), "two words: either");
        Check(!BcBattleRules.FilterMatches("items: Vigor +50%", "commands,codes"), "not in the words: out");
        Check(!BcBattleRules.FilterMatches("codes: norng", "codes,!norng"), "a word and an exclusion");

        // levelcap, norng's weighted pick, Vigor +50%, mementomori's stats, cursepower's counter
        Check(BcBattleRules.CappedLevel(45, 38) == 38 && BcBattleRules.CappedLevel(30, 38) == 30 && BcBattleRules.CappedLevel(60, 0) == 60, "level caps");
        Check(BcBattleRules.AtCap(38, 38) && BcBattleRules.AtCap(40, 38) && !BcBattleRules.AtCap(37, 38) && !BcBattleRules.AtCap(99, 0), "at the cap (level >= cap)");
        Check(BcBattleRules.SplitExpValue(1000, 4, 4) == 1000, "levelcap split: nobody capped, the PR's own split");
        Check(BcBattleRules.SplitExpValue(1000, 4, 2) == 2000, "levelcap split: 2 of 4 capped, each share is total / 2 (500 x 4 sharers)");
        Check(BcBattleRules.SplitExpValue(1000, 4, 0) == 4000, "levelcap split: all capped, divided by 1 (the SNES's INX)");
        Check(BcBattleRules.SplitExpValue(1001, 3, 2) == 1500, "levelcap split: the SNES's floor (1001 / 2 = 500, x 3)");
        Check(BcBattleRules.SplitExpValue(1000, 1, 0) == 1000 && BcBattleRules.SplitExpValue(0, 4, 1) == 0, "levelcap split: one sharer / no EXP unchanged");
        Check(BcBattleRules.FirstWeighted(new float[] { 0, 3, 5 }) == 1 && BcBattleRules.FirstWeighted(new float[] { 0, 0 }) == -1, "norng picks the first entry with weight");
        Check(BcBattleRules.VigorBoost(40) == 60 && BcBattleRules.VigorBoost(41) == 61 && BcBattleRules.VigorBoost(200) == 255, "Vigor +50%, capped");
        Check(BcBattleRules.AddStat(120, 10, 128) == 128 && BcBattleRules.AddStat(5, -10) == 0 && BcBattleRules.AddStat(50, 7) == 57, "a hidden relic's stat");
        // absorb 4, no effect 3, half 2, weak 1, none 0; the game's own kinds (5, 401-403) stay
        Check(BcBattleRules.ElementAnswer(1, 4) == 4 && BcBattleRules.ElementAnswer(3, 2) == 3 && BcBattleRules.ElementAnswer(0, 1) == 1
              && BcBattleRules.ElementAnswer(401, 4) == 401 && BcBattleRules.ElementAnswer(2, 5) == 5, "a hidden relic's element beside the gear's");
        Check(BcBattleRules.CurseCounter(9, 10) == 255, "cursepower: the 10th battle (9 counted) uncurses");
        Check(BcBattleRules.CurseCounter(8, 10) == 8, "cursepower: the 9th (8 counted) doesn't");
        Check(BcBattleRules.CurseCounter(40, 0) == 40 && BcBattleRules.CurseCounter(40, 256) == 40, "cursepower off: the PR's own count");

        // the self-tests' fixture: a battle on its victory screen is over (bc-5), and bckeep leaves a check's HP alone
        Check(BcBattleRules.BattleOver(true, 0, 4, 3) == null, "a live battle runs the checks");
        Check(BcBattleRules.BattleOver(true, 1, 4, 3) != null, "won (WinResult): over, though IsBattle() is still true");
        Check(BcBattleRules.BattleOver(true, 0, 0, 3) == "no living monster", "every monster down (bc-5: Doom left by the start check): over");
        Check(BcBattleRules.BattleOver(true, 0, 2, 0) != null && BcBattleRules.BattleOver(false, 0, 2, 3) == "not in a battle", "no party / no battle: over");
        Check(BcBattleRules.KeepAliveHp(3000, false) == 9999 && BcBattleRules.KeepAliveHp(12000, false) == 12000, "bckeep tops HP up to 9999, never down");
        Check(BcBattleRules.KeepAliveHp(3000, true) == 3000 && BcBattleRules.KeepAliveHp(1, true) == 1, "a check holding HP keeps its 3000 / 1 (auto_potion, auto_down, immortal)");
        Check(BcBattleRules.KeepAliveHp(0, false) == 0, "a fallen member isn't raised by bckeep");

        Console.WriteLine($"BcBattle.Tests: {checks - failures} of {checks} passed");
        return failures == 0 ? 0 : 1;
    }
}
