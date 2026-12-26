using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using Last.Battle;
using Last.Defaine;
using PrKit;

namespace BeyondChaos.PR
{
    // Junction effects on the status ticks (BC's patch_junction_leech, mp_regen, miasma; spec_B.json):
    //   MP Regen     a holder's Regen restores MP (and Sap drains MP) instead of HP: here the tick's HP change
    //                undone and the same share of max MP given or taken
    //   Leech        a fighter's damage tick (Poison, Sap) heals every living holder on the other side by as much
    //                and a fighter without Regen loses HP as from Sap while a foe has Leech (BcJunctionClock calls
    //                Leech on the clock's Regen/Sap steps)
    //   Heal Boost, Heal Font / Sink, Double Time   a Regen tick's amount as any other healing's;
    //   Double Time, Brace                          a Poison or Sap tick's as any other damage's
    // Time Font/Sink, Miasma, Regenerator's ticks and Juggernaut/Burst's drift: BcJunctionClock (the kit's clock hooks).
    static class BcJunctionTicks
    {
        internal static int Leeched, MpTicks;

        internal static void Register(Harmony h)
        {
            Hooks.Patch(h, typeof(RegenerationConditionFunction), "Update", typeof(BcJunctionTicks), prefix: nameof(Tick_Prefix), postfix: nameof(Regen_Postfix));
            Hooks.Patch(h, typeof(SlipConditionFunction), "Update", typeof(BcJunctionTicks), prefix: nameof(Tick_Prefix), postfix: nameof(Sap_Postfix));
            Hooks.Patch(h, typeof(PoisonConditionFunction), "UpdateSub", typeof(BcJunctionTicks), prefix: nameof(Tick_Prefix), postfix: nameof(Poison_Postfix));
            PrKit.Ff6.StatusTickHooks.RegisterRegen(h, Healing);
            PrKit.Ff6.StatusTickHooks.RegisterDamage(h, Damage);
        }

        static bool Has(BattleUnitData u, string key) => BcJunction.Used(key) && BcJunction.Has(u, key);

        static int? Healing(BattleUnitData u, int amount)
        {
            if (!BcJunction.On || u == null || amount <= 0) return null;
            double f = (Has(u, "heal_boost") ? 1.5 : 1) * (Has(u, "double_time") ? 0.5 : 1);
            if (BcJunction.Used("heal_font")) f *= Math.Pow(1.25, BcJunction.CountLiving("heal_font"));
            if (BcJunction.Used("heal_sink")) f *= Math.Pow(0.75, BcJunction.CountLiving("heal_sink"));
            return f == 1 ? null : Math.Max(1, (int)(amount * f));
        }

        static int? Damage((BattleConditionFunction Condition, bool Poison) tick, int amount)
        {
            var u = tick.Condition?.BattleUnitData;
            if (!BcJunction.On || u == null || amount <= 0) return null;
            double f = (Has(u, "double_time") ? 0.5 : 1) * (BcJunction.HasStatus(u, ConditionType.Defend) && Has(u, "brace") ? 0.5 : 1);
            return f == 1 ? null : Math.Max(1, (int)(amount * f));
        }

        // a Regen/Sap step of a fighter that has neither, with a living Leech holder on the other side
        internal static void Leech(BattleUnitData u)
        {
            var p = u?.BattleUnitDataInfo?.Parameter;
            var holders = LeechHolders(u);
            if (p == null || holders.Count == 0 || !BcJunction.Alive(u)) return;
            int body = BcJunction.IsPlayer(u) ? p.ConfirmedVitality() : BcJunctionStats.Level(u);
            int lost = Math.Min(p.CurrentHP, BcJunctionMath.SapTick(p.ConfirmedMaxHp(), body, BcJunction.Rng.Next));
            BcJunctionActs.ChangeHp(u, -lost);
            if (p.CurrentHP <= 0) Down(u, p);
            Leeched++;
            foreach (var h in holders) BcJunctionActs.ChangeHp(h, lost);
        }

        internal static List<BattleUnitData> LeechHolders(BattleUnitData u) =>
            (BcJunction.IsPlayer(u) ? BcJunction.Enemies() : BcJunction.Party()).Where(h => BcJunction.Alive(h) && BcJunction.HasRaw(h, "leech")).ToList();

        public static void Tick_Prefix(BattleConditionFunction __instance, out (int Hp, int Mp) __state)
        {
            __state = (-1, -1);
            if (!BcJunction.On || __instance == null) return;
            var p = __instance.BattleUnitData?.BattleUnitDataInfo?.Parameter;
            if (p != null) __state = (p.CurrentHP, p.CurrentMP);
        }

        public static void Regen_Postfix(BattleConditionFunction __instance, (int Hp, int Mp) __state) => After(__instance, __state, false);
        public static void Sap_Postfix(BattleConditionFunction __instance, (int Hp, int Mp) __state) => After(__instance, __state, true);
        public static void Poison_Postfix(BattleConditionFunction __instance, (int Hp, int Mp) __state) => After(__instance, __state, true);

        static void After(BattleConditionFunction f, (int Hp, int Mp) was, bool damage)
        {
            if (was.Hp < 0) return;
            try
            {
                var u = f.BattleUnitData;
                var p = u?.BattleUnitDataInfo?.Parameter;
                if (p == null) return;
                int delta = p.CurrentHP - was.Hp;
                if (delta == 0) return;
                bool sap = f.TryCast<SlipConditionFunction>() != null, regen = f.TryCast<RegenerationConditionFunction>() != null;
                if ((regen || sap) && BcJunction.Used("mp_regen") && BcJunction.Has(u, "mp_regen"))
                {
                    int maxHp = Math.Max(1, p.ConfirmedMaxHp()), maxMp = p.ConfirmedMaxMp();
                    p.CurrentHP = was.Hp;
                    p.CurrentMP = Math.Max(0, Math.Min(maxMp, p.CurrentMP + BcJunctionMath.MpTick(delta, maxHp, maxMp)));
                    MpTicks++;
                    return;
                }
                if (damage && was.Hp > 0 && p.CurrentHP <= 0) Down(u, p);
                if (delta < 0 && damage && BcJunction.Used("leech"))
                    foreach (var h in (BcJunction.IsPlayer(u) ? BcJunction.Enemies() : BcJunction.Party()).Where(BcJunction.Alive).ToList())
                    {
                        if (!BcJunction.Has(h, "leech")) continue;
                        var hp = h.BattleUnitDataInfo.Parameter;
                        hp.CurrentHP = Math.Min(hp.ConfirmedMaxHp(), hp.CurrentHP - delta);
                        Leeched++;
                    }
            }
            catch (Exception e) { Hooks.WarnOnce("bc-junction-tick", e); }
        }

        // A fall to Poison or Sap comes between acts, where the act handlers don't look. BC's hooks sit where Wound is
        // written (C2/4585, C2/4606) and in the pass over the fallen after it (C2/06F3), so any fall sets them off.
        // Answered a frame later: the game is going through its statuses here
        static readonly List<BattleUnitData> felled = new List<BattleUnitData>();
        internal static int Falls;

        static void Down(BattleUnitData u, Last.Data.CharacterParameterBase p)
        {
            if (BcJunctionLast.Standing(u)) p.CurrentHP = 1;     // its last casts come first
            else felled.Add(u);
        }

        internal static void Update()
        {
            if (felled.Count == 0) return;
            var now = felled.ToList();
            felled.Clear();
            foreach (var u in now)
            {
                if (u.BattleUnitDataInfo?.Parameter is not { CurrentHP: <= 0 }) continue;      // raised already
                Falls++;
                Hooks.NoteOnce("bc-junction-tick-fall", () => $"{BcJunction.Tag} first fall to a status tick: {BcJunction.Who(u)}");
                bool rises = BcJunction.HasStatus(u, ConditionType.Reraise);
                BcJunctionTriggers.Fell(u, rises);
                BcJunctionItems.Fell(u, rises);
                BcJunctionProcs.GiveBack(u);
                BcJunctionRewards.Fell(u, rises);
            }
        }

        // Juggernaut / Burst's drift: on the kit's status clock (BcJunctionClock, SnesStatusClock.StepKind)
        internal static void Clear() => felled.Clear();
    }
}
