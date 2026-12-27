using System;
using System.Collections.Generic;
using BeyondChaos.PR;
using M = BeyondChaos.PR.BcJunctionMath;

// Beyond Chaos's junction numbers, offline (BcJunctionMath; BC's rules: pr/data/bc_junction_spec.json).
static class Program
{
    static int failed, passed;

    static void Check(bool ok, string what)
    {
        if (ok) passed++;
        else { failed++; Console.WriteLine("FAILED: " + what); }
    }

    static void Near(double got, double want, string what) => Check(Math.Abs(got - want) < 1e-9, $"{what}: {got} (want {want})");

    // BC's clock effects on the kit's SnesStatusClock hooks, as BcJunctionClock sets them
    static void Clock()
    {
        var rng = new Random(1);
        // count steps and ticks over n visits; ticks land at once (the plugin's tick functions clear Due*)
        (int steps, int poison, int regen) Run(PrKit.Ff6.SnesStatus s, Func<int, int> add, Func<PrKit.Ff6.SnesStatusClock, char, char> kind, int visits)
        {
            var c = new PrKit.Ff6.SnesStatusClock(0) { AddFilter = add, StepKind = kind };
            int st = 0, p = 0, r = 0;
            for (int i = 0; i < visits; i++)
            {
                if (c.Visit(s, rng)) st++;
                if (c.DuePoison) { p++; c.DuePoison = false; }
                if (c.DueRegen) { r++; c.DueRegen = false; }
            }
            return (st, p, r);
        }
        var none = PrKit.Ff6.SnesStatus.None;
        var vanilla = Run(none, null, null, 1024);
        var font = Run(none, a => M.TimeAdd(a, 1), null, 1024);
        var sink = Run(none, a => M.TimeAdd(a, -1), null, 1024);
        Check(vanilla.steps == 256 && font.steps == 320 && sink.steps == 192, $"time font/sink steps {vanilla.steps}/{font.steps}/{sink.steps} (want 256/320/192)");
        // Miasma: a Poisoned fighter, a holder whose roll always hits: every step is a Poison step (vanilla 1 in 8)
        char Miasma(PrKit.Ff6.SnesStatusClock c, char k)
        {
            bool poisoned = (c.Statuses & PrKit.Ff6.SnesStatus.Poison) != 0;
            int slot = k == 'R' ? 0 : k == 'P' ? 2 : 1;
            int now = M.StepSlot(slot, poisoned, 1, false, n => 0);
            return now == slot ? k : now == 0 ? 'R' : now == 2 ? 'P' : k;
        }
        var pv = Run(PrKit.Ff6.SnesStatus.Poison, null, null, 1024);
        var pm = Run(PrKit.Ff6.SnesStatus.Poison, null, Miasma, 1024);
        Check(pv.poison == 32 && pm.poison >= 250, $"miasma: poison ticks {pv.poison} -> {pm.poison} (want 32 -> ~255)");
        // Regenerator on a fighter with Regen and Poison: every step a Regen step; the table's Poison slots are lost
        char Regen(PrKit.Ff6.SnesStatusClock c, char k)
        {
            bool regen = (c.Statuses & PrKit.Ff6.SnesStatus.Regen) != 0;
            int slot = k == 'R' ? 0 : k == 'P' ? 2 : 1;
            int now = M.StepSlot(slot, false, 0, regen, n => 0);
            return now == slot ? k : now == 0 ? 'R' : now == 2 ? 'P' : k;
        }
        var both = PrKit.Ff6.SnesStatus.Poison | PrKit.Ff6.SnesStatus.Regen;
        var rv = Run(both, null, null, 1024);
        var rr = Run(both, null, Regen, 1024);
        Check(rv.regen >= 63 && rv.regen <= 64 && rv.poison == 32 && rr.regen >= 250 && rr.poison == 0,
              $"regenerator: regen {rv.regen} -> {rr.regen}, poison {rv.poison} -> {rr.poison} (want 64 -> ~255, 32 -> 0)");
    }

    static int Main()
    {
        // element step: Boost x1.5, Font x1.25 each, Sink x0.75 each (BC's per-holder floors aside)
        Near(M.ElementFactor(true, 1, 1), 1.40625, "boost + font + sink");
        Near(M.ElementFactor(false, 2, 0), 1.5625, "two fonts");
        Near(M.ElementFactor(false, 0, 0), 1, "nothing");
        // Loner: characters 4 -> x0.5, alone x2; monsters 5-6 -> 0
        Near(M.Loner(4), 0.5, "loner 4"); Near(M.Loner(1), 2, "loner alone"); Near(M.Loner(6), 0, "loner 6");
        // Crisis Arm: HP mod 10 / 4
        Near(M.CrisisArm(1237), 1.75, "crisis 1237"); Near(M.CrisisArm(990), 0, "crisis 990");
        Near(M.AtmaForce(500, 1000), 0.75, "atma half");
        Near(M.Vorpal(0, false), 256.0 / 255, "vorpal def 0");
        Near(M.ReflectBoost(0), 0.5, "a bounced spell without Reflect Boost"); Near(M.ReflectBoost(1), 1, "reflect boost 1"); Near(M.ReflectBoost(3), 1.5625, "reflect boost 3");
        // levels
        Check(M.JuggernautStart(99) == 50 && M.JuggernautStart(1) == 1, "juggernaut start");
        Check(M.BurstStart(30) == 45 && M.BurstStart(85) == 127 && M.BurstStart(99) == 127, "burst start (cap 127)");
        Check(M.JuggernautStep(40, 50, n => 5) == 41, "juggernaut below base climbs");
        Check(M.JuggernautStep(52, 50, n => 1) == 52 && M.JuggernautStep(52, 50, n => 0) == 53, "juggernaut above base: 1/(over+1)");
        Check(M.BurstStep(60, 50, n => 5) == 59, "burst above base sinks");
        Check(M.BurstStep(45, 50, n => 1) == 45 && M.BurstStep(45, 50, n => 0) == 44, "burst below base: 1/(under+2)");
        Check(M.Discordant(47, 1234) == 44, "discordant 47, HP 1234");
        Check(M.Discordant(7, 1230) == 1, "discordant to 0 -> 1");
        // after a hit
        Check(M.CorrosiveLoss(100, 1000) == 25 && M.CorrosiveLoss(5000, 300) == 75, "corrosive");
        Check(M.SplitShare(401, false) == 100 && M.SplitShare(401, true) == 0, "damage split");
        Check(M.DistributeShare(1000, 800, 1000, 3) == 266, "distribute");
        Check(M.VampireHeal(500, 900, 1000, false) == 100 && M.VampireHeal(500, 900, 1000, true) == 625, "vampire");
        Check(M.MeatboneReady(125, 1000) && !M.MeatboneReady(126, 1000), "meatbone 1/8");
        Check(M.QuickeningCost(10, 10) == 15 && M.QuickeningCost(15, 10) == 23 && M.QuickeningCost(200, 10) == 255, "quickening chain");
        Check(M.DeathsDoor(1000, 400, false) == 600 && M.DeathsDoor(8000, 0, true) == 1000, "death's door");
        Check(!M.QuickeningPenalty(170) && M.QuickeningPenalty(171) && M.ThreeQuarters(99) == 75 && M.ThreeQuarters(1000) == 750, "quickening past 255");
        // Atma Force: the HP levels alone give (E6/F4A0: 11, 12, 14...)
        int[] growth = { 11, 12, 14, 17 };
        Check(M.ExpectedHp(1, growth) == 35 && M.ExpectedHp(3, growth) == 58 && M.ExpectedHp(99, growth) == 89, "expected HP by level");
        // Add Steal, a monster's
        Check(M.GilTaken(30, 5000, 0xBF) == 600 && M.GilTaken(30, 5000, 0xC0) == 0 && M.GilTaken(30, 100, 0) == 100, "a monster's Add Steal takes gil");
        // Unlimited: 1/2, else the game's 1/16; after one, 1/4
        Check(M.Desperation(false, n => 0) && M.Desperation(false, n => n == 2 ? 1 : 0) && !M.Desperation(false, n => 1), "unlimited: the first");
        Check(M.Desperation(true, n => 0) && !M.Desperation(true, n => 1), "unlimited: later ones");
        int fired = 0;
        for (int half = 0; half < 2; half++) for (int r16 = 0; r16 < 16; r16++) if (M.Desperation(false, n => n == 2 ? half : r16)) fired++;
        Check(fired == 17, $"unlimited: {fired}/32 (want 17)");
        // Auto-Down / Revivify / Remedy: the exact item, else the one that cures most, else none
        const int Blind = 1, Poison = 4, Imp = 0x20, Petrify = 0x40, Wound = 0x80, Mute = 0x800, Sap = 0x4000;
        var bag = new List<KeyValuePair<int, int>> { new(15, Blind | Poison | Imp | Petrify | Mute | Sap), new(12, Poison), new(10, Wound) };
        Check(M.BestCure(Poison, bag) == 12 && M.BestCure(Wound, bag) == 10, "auto-remedy: the exact item");
        Check(M.BestCure(Poison | Blind, bag) == 15 && M.BestCure(Imp, bag) == 15, "auto-remedy: the one that cures most");
        Check(M.BestCure(2, bag) == 0 && M.BestCure(Wound, new List<KeyValuePair<int, int>>()) == 0, "auto-remedy: nothing for it");
        // Leech's tick: 1000 HP x 40 / 1000 = 40, half, 90-110%; at least 1, at most 127
        Check(M.SapTick(1000, 40, n => 10) == 20 && M.SapTick(1000, 40, n => 0) == 18 && M.SapTick(10, 1, n => 0) == 1 && M.SapTick(60000, 99, n => 20) == 127, "leech tick");
        // MP
        Check(M.BloodMageMp(9999) == 999 && M.BloodMageMp(800) == 100, "blood mage MP");
        Check(M.GoldMageMp(3200) == 100 && M.GoldMageMp(1000000) == 999, "gold mage MP");
        Check(M.MpTick(100, 1000, 200) == 20 && M.MpTick(-3, 1000, 10) == -1, "MP regen tick");
        // rewards
        Check(M.GilgamPay(500, M.MaxGil - 10) == 10 && M.GilgamPay(500, 0) == 500, "gilgam heart cap");
        Check(M.DoubleApExtra(10) == 10 && M.DoubleApExtra(200) == 55 && M.DoubleApExtra(0) == 0, "double AP");
        Check(M.PoachItem(1, 2, 3, 4, false, 0, 31) == 1 && M.PoachItem(1, 2, 3, 4, false, 0, 32) == 2, "poach steal pair");
        Check(M.PoachItem(1, 2, 3, 4, false, 1, 200) == 4 && M.PoachItem(1, 2, 3, 4, true, 1, 200) == 3, "poach drop pair / imp harvest");
        Check(M.StealHits(30, 20, 59) && !M.StealHits(30, 20, 60), "add steal odds");
        // esper spells: slot 5 down, wanted class only, rate / 64
        var sp = new List<(int, int, bool)> { (10, 101, true), (5, 102, false), (20, 103, true) };
        Check(M.EsperSpell(sp, true, 0) == 103 && M.EsperSpell(sp, true, 19) == 103, "esper spell: last slot first");
        Check(M.EsperSpell(sp, true, 20) == 101 && M.EsperSpell(sp, true, 30) == 0, "esper spell: then the next, then none");
        Check(M.EsperSpell(sp, false, 4) == 102 && M.EsperSpell(sp, false, 5) == 0, "esper spell: ally class");
        // taunt
        Check(M.TauntPick(2, true, true, 3) == 1, "taunt: a monster's act re-picks");
        Check(M.TauntPick(2, false, true, 0) == -1 && M.TauntPick(0, true, false, 0) == -1, "taunt: kept");
        // the status clock: Time Font/Sink (spec: normal +1 -> 80, +2 -> 100, -1 -> 48, -2 -> 36; Haste +1 -> 105; cap 255)
        Check(M.TimeAdd(64, 1) == 80 && M.TimeAdd(64, 2) == 100 && M.TimeAdd(64, -1) == 48 && M.TimeAdd(64, -2) == 36, "time font/sink");
        Check(M.TimeAdd(84, 1) == 105 && M.TimeAdd(64, 0) == 64 && M.TimeAdd(200, 3) == 255, "time font haste / cap");
        // Miasma / Regenerator: the step's table slot
        Check(M.StepSlot(4, true, 2, false, n => n == 4 ? 1 : 0) == 4, "miasma misses");
        Check(M.StepSlot(4, true, 2, false, n => 0) == 2, "miasma hits");
        Check(M.StepSlot(2, false, 2, true, n => 0) == 0, "regenerator");
        Check(M.StepSlot(5, false, 3, false, n => 0) == 5, "no poison: miasma does nothing");
        // Overheal: 900/1000 healed 500 -> 1000 + (400+2)/4 = 1100; a heal that doesn't pass max is a plain heal
        Check(M.OverhealHp(900, 500, 1000) == 1100 && M.OverhealHp(500, 300, 1000) == 800, "overheal");
        Check(M.OverhealHp(1100, 3000, 1000) == 1100 + (1000 + 2) / 4, "overheal from above max: excess capped at max HP");
        // Repel (bc-selftest-4: the hook moved to the reflect pass; the rule is the same): SNES bit -> PR attribute
        int[] attr = { 1, 2, 3, 6, 8, 7, 4, 5 };
        Func<int, bool> fireOnly = b => b == 0, none = b => false;
        Check(M.RepelBit(new[] { 1 }, attr, fireOnly, false, 20, false, false) == 0, "repel fire: Fire bounces");
        Check(M.RepelBit(new[] { 2 }, attr, fireOnly, false, 20, false, false) == -1, "repel fire: Ice lands");
        Check(M.RepelBit(new[] { 2, 1 }, attr, fireOnly, false, 20, false, false) == 0, "repel fire: an ice+fire spell bounces");
        Check(M.RepelBit(new[] { 1 }, attr, fireOnly, false, 20, true, false) == -1, "repel: never a physical attack");
        Check(M.RepelBit(new[] { 1 }, attr, fireOnly, false, 20, false, true) == -1, "repel: never a self-cast");
        Check(M.RepelBit(new int[0], attr, none, true, 30, false, false) == 8, "repel nuke: a non-elemental spell with power");
        Check(M.RepelBit(new int[0], attr, none, true, 0, false, false) == -1, "repel nuke: not a spell without power");
        Check(M.RepelBit(new[] { 1 }, attr, none, true, 30, false, false) == -1, "repel nuke: not an elemental spell");
        Check(M.RepelBit(null, attr, none, false, 30, false, false) == -1, "repel: nothing to repel");
        // a fall in an act: HP to 0 counts (the PR gives Wound after the act: bc-selftest-4's Auto-Down never fired)
        Check(M.Fell(1, 0, false, false), "fell: HP 1 -> 0, Wound not given yet");
        Check(M.Fell(500, 0, false, true) && M.Fell(500, 3, false, true), "fell: Wound given (HP 0, or a Wound attack)");
        Check(!M.Fell(500, 120, false, false), "fell: hurt, standing");
        Check(!M.Fell(0, 0, true, true) && !M.Fell(9999, 0, true, true), "fell: already down (a fallen unit's HP topped up by bckeep)");
        Check(!M.Fell(0, 0, false, false), "fell: at 0 before the act");
        // Caller: Right goes on through the order, Left back, "none" after the last
        int[] order = { 30, 10, 20 };
        Check(M.NextEsper(order, 30, 1, e => true) == 10 && M.NextEsper(order, 30, -1, e => true) == 0, "caller: next and before the first");
        Check(M.NextEsper(order, 20, 1, e => true) == 0 && M.NextEsper(order, 0, 1, e => true) == 30 && M.NextEsper(order, 0, -1, e => true) == 20, "caller: none is a stop");
        Check(M.NextEsper(order, 30, 1, e => e != 10) == 20 && M.NextEsper(order, 0, 1, e => false) == 0, "caller: past the ones it can't have");
        Check(M.NextEsper(order, 30, 1, e => false) == 0 && M.NextEsper(order, 99, 1, e => true) == 30, "caller: one's own esper comes off; an unlisted one starts over");
        Clock();
        Console.WriteLine($"bc junction math: {passed} passed, {failed} failed");
        return failed == 0 ? 0 : 1;
    }
}
