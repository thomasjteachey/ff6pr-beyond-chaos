using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using Last.Battle;
using Last.Data.Master;
using Last.Defaine;
using Last.Systems;
using PrKit;
using static BeyondChaos.PR.BcJunctionTests;
using Calc = BeyondChaos.PR.BcJunctionDamage.Calc;

namespace BeyondChaos.PR
{
    // The junction effects' checks, second wave: each gives effects, queues acts through the same queue the
    // effects use (free casts: MP topped up) and checks the damage hook's record of what fired, and the outcome.
    static class BcJunctionTests2
    {
        const int Fire = 40, Cure = 32, AttackCmd = 1, MagicCmd = 7;

        static List<Calc> Calcs(float since) => BcJunctionDamage.Recent.Where(c => c.Time >= since).ToList();
        internal static bool Fired(Calc c, string key) => c.Fired.Any(f => f.StartsWith(key));
        internal static string Tags(Calc c) => string.Join(" ", c.Fired);

        // the same fighter (the game hands out a new wrapper per lookup: compare the native objects)
        internal static bool Same(BattleUnitData a, BattleUnitData b) => a != null && b != null && a.Pointer == b.Pointer;

        // the check's own spell (BcJunctionActs.QueueTest, as Act): its caster's MP topped up first (a monster's too)
        internal static void Cast(BattleUnitData who, BattleUnitData at, int ability, int cmd = MagicCmd)
        {
            if (who == null || at == null) return;
            if (Mp(who) < 999) SetMp(who, 999);
            BcJunctionActs.QueueTest(who, new[] { at }, ability, cmd);
        }

        // The check's own strike or spell at `at` can miss (bc-17 on 0.1.0: auto_down's killing attack twice,
        // auto_potion and return_magic once): true when the last of its `tries` test acts on `at` is a recorded miss,
        // so the check acts again (Immortal's rule: only after a miss, never extra acts queued blind).
        internal static bool MissedLast(float since, BattleUnitData at, int tries)
        {
            var on = Since(since).Where(l => l.Act.Test).Select(l => On(l, at)).Where(x => x != null && x.Targeted).ToList();
            return on.Count >= tries && on.Count > 0 && on.Last().Missed;
        }

        static int steals, stealRounds;
        static BattleUnitData robbed;

        internal static void Ready()
        {
            BcSelfTests.Sturdy();
            foreach (var p in BcJunction.Party()) { SetHp(p, 9999); SetMp(p, 999); }
        }

        // a test with acts queued at its start and a check once `n` of the logged calcs (by `who` at `at`) are in
        internal static void Calcs(string name, int n, Action<float> start, Func<List<Calc>, float, string> check,
                          Func<Calc, bool> which = null)
        {
            Add(name, began => { Ready(); start(began); }, began =>
            {
                var cs = Calcs(began).Where(which ?? (_ => true)).ToList();
                return cs.Count < n ? null : check(cs, began);
            });
        }

        internal static void Register()
        {
            Register3();
            Register4();
            Register5();
            BcJunctionTests3.Register();
            // element Boost, Font and Sink on one Fire: x1.5 x1.25 x0.75
            Calcs("elements", 1, b =>
            {
                BcJunction.Grant(P(0), "boost_fire");
                BcJunction.Grant(P(1), "fire_font");
                BcJunction.Grant(LivingEnemy(), "fire_sink");
                Cast(P(0), LivingEnemy(), Fire);
            }, (cs, b) =>
            {
                var c = cs[0];
                bool ok = Fired(c, "boost_fire") && Fired(c, "fire_font") && Fired(c, "fire_sink") && Math.Abs(c.Factor - 1.40625) < 0.01;
                return (ok ? "ok: " : "FAILED: ") + $"{Tags(c)}; factor {c.Factor:0.###}; {c.Value} -> {c.ValueAfter}";
            }, c => Same(c.Attacker, P(0)) && c.Ability?.Id == Fire);   // not party member 0's auto-battle MagiTek
            // Physical Boost and Loner (x1/2 per missing ally below 5)
            Calcs("physical", 1, b =>
            {
                BcJunction.Grant(P(0), "boost_phys", "loner");
                Act(P(0), LivingEnemy(), AttackAbility(), AttackCmd);
            }, (cs, b) =>
            {
                var c = cs[0];
                int side = BcJunction.Party().Count(BcJunction.Alive);
                double want = 1.5 * 0.5 * Math.Max(0, 5 - side);
                bool ok = Fired(c, "boost_phys") && Fired(c, "loner") && Math.Abs(c.Factor - want) < 0.01;
                return (ok ? "ok: " : "FAILED: ") + $"{Tags(c)}; factor {c.Factor:0.###} (want {want}, {side} standing); {c.Value} -> {c.ValueAfter}";
            }, c => Same(c.Attacker, P(0)) && c.Command == AttackCmd);
            // Fire Pierce against a monster made to absorb Fire for the test: a hit, not a heal
            Calcs("pierce", 1, b =>
            {
                var e = LivingEnemy();
                e.BattleUnitDataInfo?.BattleTempParameter?.SetTempAttribute(1, BcJunctionDamage.Absorb);
                BcJunction.Grant(P(0), "pierce_fire");
                Cast(P(0), e, Fire);
            }, (cs, b) =>
            {
                var c = cs[0];
                LivingEnemy()?.BattleUnitDataInfo?.BattleTempParameter?.RemoveTempAttribute(1);
                bool ok = c.Hit == HitType.Hit || c.Hit == HitType.Critical;
                return (ok ? "ok: " : "FAILED: ") + $"Fire on an absorber with Fire Pierce: {c.Hit} {c.Value} ({Tags(c)})";
            }, c => Same(c.Attacker, P(0)) && c.Ability?.Id == Fire);
            // Reverse: a Cure from the holder hurts
            Add("reverse", b => { Ready(); BcJunction.Grant(P(0), "reverse"); SetHp(P(1), 5000); Cast(P(0), P(1), Cure); }, b =>
            {
                var l = Mine(b, P(0), Cure).FirstOrDefault();
                if (l == null) return null;
                var t = On(l, P(1));
                return t != null && t.HpAfter < t.HpBefore ? $"ok: Cure hurt: HP {t.HpBefore} -> {t.HpAfter}" : $"FAILED: HP {t?.HpBefore} -> {t?.HpAfter}";
            });
            // Ability 765 has separate HP and MP recovery functions. For this test,
            // use the formula path (as Cure does) instead of its full-restore path,
            // so both calculated results exercise the multi-function router.
            FunctionGroup dual = null;
            int firstMode = 0, secondMode = 0;
            void Mode(string property, int value) => (AccessTools.PropertySetter(typeof(FunctionGroup), property) ??
                throw new InvalidOperationException(property + " setter missing")).Invoke(dual, new object[] { value });
            Add("reverse_multi", b =>
            {
                Ready();
                SetHp(P(1), 5000);
                SetMp(P(1), 500);
                dual = MasterManager.Instance.GetData<FunctionGroup>(4);
                if (dual == null) throw new InvalidOperationException("dual recovery function group missing");
                firstMode = dual.Function1Value1;
                secondMode = dual.Function2Value1;
                Mode("Function1Value1", 2);
                Mode("Function2Value1", 2);
                BcJunction.Grant(P(0), "reverse");
                Cast(P(0), P(1), 765);
            }, b =>
            {
                var l = Mine(b, P(0), 765).FirstOrDefault();
                if (l == null) return null;
                Mode("Function1Value1", firstMode);
                Mode("Function2Value1", secondMode);
                var t = On(l, P(1));
                int converted = l.Act.Calcs.Count(c => c.Target?.Pointer == P(1)?.Pointer && c.HitAfter.HasValue && c.HitAfter != c.Hit);
                string hits = string.Join(",", l.Act.Calcs.Select(c => $"{c.Kind}:{c.Hit}->{c.HitAfter}"));
                return t != null && converted >= 2 && t.HpAfter < t.HpBefore
                    ? $"ok: {converted} recovery results hurt: HP {t.HpBefore} -> {t.HpAfter}, MP {t.MpBefore} -> {t.MpAfter} ({hits})"
                    : $"FAILED: {converted} results, HP {t?.HpBefore} -> {t?.HpAfter}, MP {t?.MpBefore} -> {t?.MpAfter} ({hits})";
            });
            // The same ability as the game has it: a full restore, by the fixed amount's own calculation.
            Add("reverse_full", b =>
            {
                Ready();
                SetHp(P(1), 5000);
                SetMp(P(1), 500);
                BcJunction.Grant(P(0), "reverse");
                Cast(P(0), P(1), 765);
            }, b =>
            {
                var l = Mine(b, P(0), 765).FirstOrDefault();
                if (l == null) return null;
                var t = On(l, P(1));
                return t != null && t.HpAfter < t.HpBefore && t.MpAfter < t.MpBefore
                    ? $"ok: full recovery hurt: HP {t.HpBefore} -> {t.HpAfter}, MP {t.MpBefore} -> {t.MpAfter} ({l.Act.Calcs.Count} calcs)"
                    : $"FAILED: full recovery ({l.Act.Calcs.Count} calcs), HP {t?.HpBefore} -> {t?.HpAfter}, MP {t?.MpBefore} -> {t?.MpAfter}";
            });
            // Astral: a strike hits MP, not HP
            Add("astral", b => { Ready(); var e = LivingEnemy(); SetMp(e, 500); BcJunction.Grant(P(0), "astral"); Act(P(0), e, AttackAbility(), AttackCmd); }, b =>
            {
                var l = Mine(b, P(0), AttackAbility()).FirstOrDefault();
                if (l == null) return null;
                var t = l.Units.FirstOrDefault(x => x.Targeted);
                return t != null && t.HpAfter == t.HpBefore && t.MpAfter < t.MpBefore
                    ? $"ok: MP {t.MpBefore} -> {t.MpAfter}, HP kept" : $"FAILED: HP {t?.HpBefore} -> {t?.HpAfter}, MP {t?.MpBefore} -> {t?.MpAfter}";
            });
            // MP Switch: of 8 monster strikes at the holder, some hit MP instead (50%)
            Add("mp_switch", b => { Ready(); BcJunction.Grant(P(1), "mp_switch"); for (int i = 0; i < 8; i++) Act(LivingEnemy(), P(1), AttackAbility(), AttackCmd); }, b =>
            {
                var ls = Mine(b, LivingEnemy(), AttackAbility());
                if (ls.Count < 8) return null;
                var on = ls.Select(l => On(l, P(1))).Where(x => x != null && x.Targeted).ToList();
                int mp = on.Count(x => x.MpAfter < x.MpBefore && x.HpAfter == x.HpBefore);
                return mp >= 1 && mp < on.Count ? $"ok: {mp} of {on.Count} strikes hit MP"
                    : $"FAILED: {mp} of {on.Count} hit MP (holder MP {Mp(P(1))}; {Seen(b, P(1))})";
            });
            // Null Sleep: a sleeping holder can't be hit
            Add("null_sleep", b =>
            {
                Ready();
                BattlePlugManager.Instance()?.BattleConditionController?.InterruptAddCondition(P(2), ConditionType.Sleep);
                BcJunction.Grant(P(2), "null_sleep");
                for (int i = 0; i < 3; i++) Act(LivingEnemy(), P(2), AttackAbility(), AttackCmd);
            }, b =>
            {
                var ls = Mine(b, LivingEnemy(), AttackAbility());
                if (ls.Count < 3) return null;
                var on = ls.Select(l => On(l, P(2))).Where(x => x != null && x.Targeted).ToList();
                BattlePlugManager.Instance()?.BattleConditionController?.InterruptRemoveCondition(P(2), ConditionType.Sleep);
                return on.All(x => x.Damage == 0) ? $"ok: {on.Count} strikes at the sleeper did nothing" : $"FAILED: damage {string.Join(",", on.Select(x => x.Damage))}";
            });
            // SOS: Near Fatal fires each SOS effect once (here Haste and Regen, free self-casts)
            Add("sos", b =>
            {
                Ready();
                var u = P(3) ?? P(0);
                BcJunction.Grant(u, "critical_haste", "critical_regen");
                SetHp(u, Math.Max(1, MaxHp(u) / 10));
                BattlePlugManager.Instance()?.BattleConditionController?.InterruptAddCondition(u, ConditionType.Dying);
                BcJunctionTriggers.CheckSos();
            }, b =>
            {
                var u = P(3) ?? P(0);
                bool haste = BcJunction.HasStatus(u, ConditionType.Heist), regen = BcJunction.HasStatus(u, ConditionType.Regeneration);
                if (!(haste && regen) && Now - b < 20) return null;
                return haste && regen ? $"ok: Near Fatal: Haste and Regen on {BcJunction.Who(u)} ({BcJunctionTriggers.Sos} SOS so far)" : $"FAILED: Haste {haste}, Regen {regen}";
            });
            // Counter All: of 16 monster strikes, some answered with an Attack (25%).
            // At 8 strikes, an otherwise correct run has a 10% chance of zero counters.
            Add("counter_all", b =>
            {
                Ready();
                count0 = BcJunctionTriggers.Counters;
                counter0 = (BcJunctionTriggers.CounterOffers, BcJunctionTriggers.CounterRolls,
                    BcJunctionTriggers.CounterReady, BcJunctionTriggers.CounterEffect);
                BcJunction.Grant(P(0), "counter_all");
                for (int i = 0; i < 16; i++) Act(LivingEnemy(), P(0), AttackAbility(), AttackCmd);
            }, b =>
            {
                var ls = Mine(b, LivingEnemy(), AttackAbility());
                if (ls.Count < 16 || Now - b < 12) return null;
                int counters = Since(b, P(0)).Count(l => l.Act.Counter);   // not its auto-battle acts
                return counters >= 1 ? $"ok: {counters} counterattacks to 16 strikes (25% expected)"
                    : $"FAILED: no counterattack to 16 strikes ({BcJunctionTriggers.Counters - count0} queued; " +
                      $"offers {BcJunctionTriggers.CounterOffers - counter0.Offers}, rolls {BcJunctionTriggers.CounterRolls - counter0.Rolls}, " +
                      $"ready {BcJunctionTriggers.CounterReady - counter0.Ready}, effect {BcJunctionTriggers.CounterEffect - counter0.Effect}; " +
                      $"holder alive {BcJunction.Alive(P(0))}, has raw {BcJunction.HasRaw(P(0), "counter_all")})";
            }, 75);
            // Hamedo: half the strikes miss and are answered
            Add("hamedo", b => { Ready(); BcJunction.Grant(P(1), "hamedo"); for (int i = 0; i < 8; i++) Act(LivingEnemy(), P(1), AttackAbility(), AttackCmd); }, b =>
            {
                var ls = Mine(b, LivingEnemy(), AttackAbility());
                if (ls.Count < 8 || Now - b < 12) return null;
                var on = ls.Select(l => On(l, P(1))).Where(x => x != null && x.Targeted).ToList();
                int missed = on.Count(x => x.Damage == 0), counters = Since(b, P(1)).Count(l => l.Act.Counter);
                return missed >= 1 && counters >= 1 ? $"ok: {missed} of {on.Count} missed, {counters} counters" : $"FAILED: {missed} missed, {counters} counters";
            });
            // Return Magic: a monster's Fire at the holder comes back
            int returnTries = 0;
            Add("return_magic", b => { Ready(); BcJunction.Grant(P(2), "return_magic"); returnTries = 1; Cast(LivingEnemy(), P(2), Fire); }, b =>
            {
                var back = Since(b, P(2)).FirstOrDefault(l => l.Act.Ability?.Id == Fire);
                if (back == null)
                {
                    // a miss, or a Fire that landed with nothing back (bc-17 2026-11-25: landed, no return; it passed
                    // 54/54 the day before): cast again, up to 3 times
                    if (returnTries < 3 && (MissedLast(b, P(2), returnTries) || Now - b > 12 * returnTries))
                    { returnTries++; Cast(LivingEnemy(), P(2), Fire); }
                    return Now - b < 15 * returnTries ? null : $"FAILED: no Fire back ({returnTries} casts; holder MP {Mp(P(2))}, alive {BcJunction.Alive(P(2))}; {Seen(b, P(2))})";
                }
                return $"ok: {BcJunction.Who(P(2))} cast Fire back at {BcJunction.Who(back.Act.Targets.FirstOrDefault())}";
            }, 70);
            // Vampire: the attacker gets back what it dealt
            Add("vampire", b => { Ready(); BcJunction.Grant(P(0), "vampire"); SetHp(P(0), 1000); Act(P(0), LivingEnemy(), AttackAbility(), AttackCmd); }, b =>
            {
                var l = Mine(b, P(0), AttackAbility()).FirstOrDefault();
                if (l == null) return null;
                int dealt = l.Units.Where(x => x.Targeted).Sum(x => x.Damage);
                return Hp(P(0)) > 1000 ? $"ok: dealt {dealt}, HP 1000 -> {Hp(P(0))}" : $"FAILED: dealt {dealt}, HP {Hp(P(0))}";
            });
            // Add Steal: one item from a monster, then no more, and the game's own Steal finds it taken too
            Add("add_steal", b =>
            {
                Ready();
                BcJunction.Grant(P(0), "add_steal");
                steals = BcJunctionProcs.Steals;
                robbed = LivingEnemy();
                stealRounds = 1;
                for (int i = 0; i < 12; i++) Act(P(0), robbed, AttackAbility(), AttackCmd);
            }, b =>
            {
                var e = robbed.TryCast<BattleEnemyData>();
                var m = e?.MonsterMaster;
                if (m == null) return "FAILED: no monster data";
                if (m.StealContentId1 <= 0 && m.StealContentId2 <= 0) return $"ok: skipped (monster {m.Id} has nothing to steal)";
                int strikes = Mine(b, P(0), AttackAbility()).Count, got = BcJunctionProcs.Steals - steals;
                if (got > 1) return $"FAILED: {got} items from one monster";
                if (strikes < 12 * stealRounds) return null;
                if (got == 1) return StealRecord.Taken(e, m) ? $"ok: one item in {strikes} strikes, the game's record says taken" : "FAILED: the game's record says not taken";
                if (stealRounds == 3) return $"FAILED: nothing stolen in {strikes} strikes";
                stealRounds++;
                for (int i = 0; i < 12; i++) Act(P(0), robbed, AttackAbility(), AttackCmd);
                return null;
            }, 150);
            // Gilgam Heart: gil for the HP lost
            Add("gilgam_heart", b => { Ready(); BcJunction.Grant(P(0), "gilgam_heart"); Act(LivingEnemy(), P(0), AttackAbility(), AttackCmd); gil = Gil(); }, b =>
            {
                var l = Mine(b, LivingEnemy(), AttackAbility()).FirstOrDefault();
                if (l == null) return null;
                var t = On(l, P(0));
                int got = Gil() - gil;
                // bc-selftest-4: "lost 8, +25 gil": the monsters' own strikes at the holder were paid too (as BC pays)
                var hurt = Since(b).Select(x => On(x, P(0))).Where(x => x != null && x.Damage > 0 && x.HpAfter > 0).ToList();
                int lost = hurt.Sum(x => x.Damage);
                return t != null && t.Damage > 0 && got == lost ? $"ok: lost {lost} HP in {hurt.Count} hits (the check's {t.Damage}), +{got} gil"
                                                                 : $"FAILED: lost {lost} HP in {hurt.Count} hits (the check's {t?.Damage}), +{got} gil";
            });
            // Corrosive: the target's max HP drops by a quarter of the damage; Juggler: a physical hit makes Def >= MDef
            Add("corrosive_juggler", b =>
            {
                Ready();
                var e = LivingEnemy();
                maxWas = MaxHp(e);
                BcJunction.Grant(P(0), "corrosive");
                BcJunction.Grant(e, "juggler");
                Act(P(0), e, AttackAbility(), AttackCmd);
            }, b =>
            {
                var l = Mine(b, P(0), AttackAbility()).FirstOrDefault();
                if (l == null) return null;
                var t = l.Units.FirstOrDefault(x => x.Targeted);
                var p = t?.Unit.BattleUnitDataInfo?.Parameter;
                if (t == null || p == null) return "FAILED: no target";
                int want = (Math.Min(t.Damage, t.HpBefore) + 2) >> 2;
                bool corr = MaxHp(t.Unit) == Math.Max(1, maxWas - want);
                bool jug = p.ConfirmedDefense() >= p.ConfirmedAbilityDefense();
                return corr && jug ? $"ok: max HP {maxWas} -> {MaxHp(t.Unit)} after {t.Damage}; Def {p.ConfirmedDefense()} >= MDef {p.ConfirmedAbilityDefense()}"
                                   : $"FAILED: max HP {maxWas} -> {MaxHp(t.Unit)} (want -{want}), Def {p.ConfirmedDefense()} MDef {p.ConfirmedAbilityDefense()}";
            });
        }

        static int gil, maxWas, kept, count0;
        static (int Offers, int Rolls, int Ready, int Effect) counter0;

        internal static void Stock(string item, int n = 2)
        {
            int c = BcJunctionTriggers.Item(item);
            if (c > 0) new Last.Management.OwnedItemClient().AddOwnedItem(c, n);
        }

        internal static void Register4()
        {
            // Repel Fire: a monster's Fire at the holder bounces (it isn't hit)
            Add("repel", b => { Ready(); BcJunction.Grant(P(1), "repel_fire"); Cast(LivingEnemy(), P(1), Fire); }, b =>
            {
                var l = Since(b, LivingEnemy()).FirstOrDefault(x => x.Act.Ability?.Id == Fire);
                if (l == null) return Now - b < 15 ? null : $"FAILED: no Fire landed ({BcJunctionMore.Repelled} repels)";
                var me = On(l, P(1));
                bool hit = me != null && me.Targeted && me.Damage > 0;
                return !hit && BcJunctionMore.Repelled > 0 ? $"ok: Fire bounced off {BcJunction.Who(P(1))} ({BcJunctionMore.Repelled} repels)"
                                                           : $"FAILED: holder hit {me?.Damage} ({BcJunctionMore.Repelled} repels; {Seen(b, P(1))})";
            });
            // Flinch: the attacker's strikes cut a monster's gauge to a quarter (50% each).
            // Six rolls can all miss the proc (1/64); sixteen make that unlikely.
            // Their gauges are held at half: an empty one has nothing to cut.
            Add("flinch", b => { Ready(); BcSelfTests.FoesHeldAt = 50f; count0 = BcJunctionTriggers.Flinches; BcJunction.Grant(P(0), "flinch"); for (int i = 0; i < 16; i++) Act(P(0), LivingEnemy(), AttackAbility(), AttackCmd); }, b =>
            {
                if (Mine(b, P(0), AttackAbility()).Count < 16) return null;
                int n = BcJunctionTriggers.Flinches - count0;
                return n > 0 ? $"ok: {n} flinches in 16 strikes" : "FAILED: no flinch in 16 strikes";
            }, 75);
            // Discordant: the target's level ends in the attacker's HP's last digit
            Add("discordant", b => { Ready(); SetHp(P(0), 4567); BcJunction.Grant(P(0), "discordant"); Act(P(0), LivingEnemy(), AttackAbility(), AttackCmd); }, b =>
            {
                var l = Mine(b, P(0), AttackAbility()).FirstOrDefault();
                if (l == null) return null;
                var t = l.Act.Targets.FirstOrDefault();
                int lv = BcJunctionStats.Level(t), raw = BcJunctionStats.RawLevel(t), hpDigit = (l.Units.FirstOrDefault(x => x.Unit.Pointer == P(0).Pointer)?.HpBefore ?? 4567) % 10;
                return lv == BcJunctionMath.Discordant(raw, hpDigit) ? $"ok: level {raw} -> {lv}" : $"FAILED: level {raw} -> {lv} (HP digit {hpDigit})";
            });
            // Sunken State: a physical hit makes the holder cast Vanish on itself
            Add("sunken_state", b => { Ready(); BcJunction.Grant(P(1), "sunken_state"); Act(LivingEnemy(), P(1), AttackAbility(), AttackCmd); }, b =>
            {
                bool vanish = BcJunction.HasStatus(P(1), ConditionType.Vanish) || BcJunction.HasStatus(P(1), ConditionType.Transparent);
                if (!vanish && Now - b < 15) return null;
                BattlePlugManager.Instance()?.BattleConditionController?.InterruptRemoveCondition(P(1), ConditionType.Vanish);
                return vanish ? "ok: the hit made it vanish" : $"FAILED: no Vanish (holder MP {Mp(P(1))}; {Seen(b, P(1))})";
            });
            // Resonate: an attack trades the statuses the two don't share (here the holder's Haste goes to the target)
            Add("resonate", b =>
            {
                Ready();
                BattlePlugManager.Instance()?.BattleConditionController?.InterruptAddCondition(P(0), ConditionType.Heist);
                count0 = BcJunctionTriggers.Swaps;
                BcJunction.Grant(P(0), "resonate");
                Act(P(0), LivingEnemy(), AttackAbility(), AttackCmd);
            }, b =>
            {
                // the trade happens on any act between the holder and a foe, the check's strike or a monster's at it
                // (bc-selftest-4: a monster's strike took the Haste first, and the check looked at its own target)
                int swaps = BcJunctionTriggers.Swaps - count0;
                if (swaps == 0) return Now - b < 20 ? null : $"FAILED: no swap ({Seen(b, P(0))})";
                var got = BcJunction.Enemies().FirstOrDefault(e => BcJunction.HasStatus(e, ConditionType.Heist));
                bool moved = got != null && !BcJunction.HasStatus(P(0), ConditionType.Heist);
                return moved ? $"ok: Haste moved to {BcJunction.Who(got)} ({swaps} swaps)" : $"FAILED: {swaps} swaps, Haste kept {BcJunction.HasStatus(P(0), ConditionType.Heist)}";
            });
            // Freebie: of 12 Potions used, some aren't used up (25%)
            Add("freebie", b =>
            {
                Ready(); Stock("potion", Freebies);
                count0 = BcJunctionRewards.Freebies;
                BcJunction.Grant(P(0), "freebie");
                for (int i = 0; i < Freebies; i++)
                    BcJunctionActs.ExpectTest(BcJunctionItems.UseItem(P(0), new[] { P(1) }, BcJunctionTriggers.Item("potion"), "test"));
            }, b =>
            {
                // ~2 s an item act: all of them, then the answer (25% each: none kept in 16 is 1%)
                int landed = Mine(b, P(0)).Count(l => l.Act.Command?.Id == BcJunctionFormulas.ItemsCommand);
                if (landed < Freebies && Now - b < 55) return null;
                int kept = BcJunctionRewards.Freebies - count0;
                return kept > 0 ? $"ok: {kept} Potions kept of {landed}" : $"FAILED: no Potion kept in {landed} (of {Freebies} queued)";
            }, timeout: 60);
        }

        internal static void Register5()
        {
            // Overheal: a Cure on an ally near max raises its HP past max
            Add("overheal", b => { Ready(); BcJunction.Grant(P(0), "overheal"); SetHp(P(1), Math.Max(1, MaxHp(P(1)) - 5)); Cast(P(0), P(1), Cure); }, b =>
            {
                var l = Mine(b, P(0), Cure).FirstOrDefault();
                if (l == null) return null;
                var t = On(l, P(1));
                int hp = Hp(P(1)), max = MaxHp(P(1));
                return hp > max ? $"ok: HP {t?.HpBefore} -> {hp} (max {max})" : $"FAILED: HP {hp}, max {max} ({BcJunctionExtra.Overheals} overheals; {Seen(b, P(1))})";
            });
            // Focus: Confusion on a holder doesn't take its menu away (the PR's act-picker swap is skipped)
            Add("focus", b =>
            {
                Ready();
                kept = BcJunctionControl.Kept;
                BcJunction.Grant(P(0), "focus");
                BattlePlugManager.Instance()?.BattleConditionController?.InterruptAddCondition(P(0), ConditionType.Confusion);
            }, b =>
            {
                if (BcJunctionControl.Kept == kept && Now - b < 5) return null;
                BattlePlugManager.Instance()?.BattleConditionController?.InterruptRemoveCondition(P(0), ConditionType.Confusion);
                return BcJunctionControl.Kept > kept ? "ok: Confused, the holder kept its menu" : "FAILED: the act-picker swap wasn't seen";
            });
            // Caller: a holder that has summoned may summon again
            Tests.Add(new T
            {
                Name = "caller", Timeout = 5,
                Check = () =>
                {
                    Begin();
                    var bm = BattlePlugManager.Instance();
                    int id = P(0)?.GetOwnedCharacterData()?.characterStatusId ?? 0;
                    bm.MemorizeUsedMagicStoneAbility(id);
                    bool before = bm.IsUsedMagicStoneAbilityInBattle(id);
                    BcJunction.Grant(P(0), "caller");
                    bool after = bm.IsUsedMagicStoneAbilityInBattle(id);
                    End();
                    return before && !after ? "ok: summoned once, may summon again" : $"FAILED: used {before} -> {after}";
                },
            });
            // Gaia: the battlefield's dance (the PR's learning table by the battle's background) and its element
            Tests.Add(new T
            {
                Name = "gaia_field", Timeout = 5,
                Check = () =>
                {
                    int d = BcJunctionExtra.Dance(), bit = BcJunctionExtra.GaiaElementBit();
                    return d >= 0 ? $"ok: dance {d}, element {BcJunctionDamage.ElementKey[bit]}" : "FAILED: no dance for this battle's background";
                },
            });
        }

        internal static void Register3()
        {
            // Auto-Potion: hurt, the holder drinks a Potion (one from the inventory)
            int potionTries = 0;
            Add("auto_potion", b => { Ready(); Stock("potion"); BcJunction.Grant(P(1), "auto_potion"); SetHp(P(1), 3000); potionTries = 1; Act(LivingEnemy(), P(1), AttackAbility(), AttackCmd); }, b =>
            {
                var drink = Since(b, P(1)).FirstOrDefault(l => l.Act.Command?.Id == BcJunctionFormulas.ItemsCommand);
                if (drink == null)
                {
                    if (potionTries < 4 && MissedLast(b, P(1), potionTries)) { potionTries++; Act(LivingEnemy(), P(1), AttackAbility(), AttackCmd); }
                    return Now - b < 15 * potionTries ? null : $"FAILED: no Potion ({BcJunctionItems.Used} item reactions; {potionTries} attacks)";
                }
                var me = On(drink, P(1));
                return me != null && me.HpAfter > me.HpBefore ? $"ok: Potion: HP {me.HpBefore} -> {me.HpAfter}" : $"FAILED: Potion landed, HP {me?.HpBefore} -> {me?.HpAfter}";
            }, 70);
            // Auto-Down: an ally falls, the holder uses a Phoenix Down on it
            int downTries = 0;
            Add("auto_down", b =>
            {
                Ready(); Stock("fenix");
                BcJunction.Grant(P(0), "auto_down");
                SetHp(P(2) ?? P(1), 1);
                downTries = 1;
                Act(LivingEnemy(), P(2) ?? P(1), AttackAbility(), AttackCmd);
            }, b =>
            {
                var t = P(2) ?? P(1);
                var use = Since(b, P(0)).FirstOrDefault(l => l.Act.Command?.Id == BcJunctionFormulas.ItemsCommand);
                if (use == null)
                {
                    // the killing attack missed: strike again at 1 HP (bc-17 on 0.1.0 failed twice this way)
                    if (downTries < 4 && BcJunction.Alive(t) && MissedLast(b, t, downTries))
                    {
                        downTries++; SetHp(t, 1); Act(LivingEnemy(), t, AttackAbility(), AttackCmd);
                    }
                    return Now - b < 15 * downTries ? null : $"FAILED: no Phoenix Down ({downTries} attacks; fell: {Since(b).Any(l => On(l, t)?.Died == true)}; {Seen(b, t)})";
                }
                bool up = BcJunction.Alive(t);
                return up ? $"ok: {BcJunction.Who(t)} fell and was raised" : "FAILED: the Phoenix Down didn't raise";
            }, 70);
            // Immortal: the holder falls to a spell and rises as a Zombie.
            int immortalAttempts = 0;
            Add("immortal", b =>
            {
                Ready();
                count0 = BcJunctionTriggers.DeathCasts;
                var u = P(2) ?? P(1);
                BcJunction.Grant(u, "immortal");
                SetHp(u, 1);
                immortalAttempts = 1;
                Cast(LivingEnemy(), u, Fire);
            }, b =>
            {
                var u = P(2) ?? P(1);
                bool zombie = BcJunction.HasStatus(u, ConditionType.Zombie);
                // A spell can still miss. Retry only after a recorded miss, so the
                // test checks a real killing blow without queuing extra casts.
                if (!zombie && immortalAttempts < 4)
                {
                    var attacks = Since(b).Where(l => l.Act.Test)
                        .Select(l => On(l, u)).Where(x => x != null && x.Targeted).ToList();
                    if (attacks.Count >= immortalAttempts && attacks.Last().Missed)
                    {
                        immortalAttempts++;
                        Cast(LivingEnemy(), u, Fire);
                    }
                }
                if (!zombie && Now - b < 40) return null;
                var cc = BattlePlugManager.Instance()?.BattleConditionController;
                if (zombie) { cc?.InterruptRemoveCondition(u, ConditionType.Zombie); SetHp(u, 5000); }
                int casts = BcJunctionTriggers.DeathCasts - count0;
                return zombie ? $"ok: {BcJunction.Who(u)} rose as a Zombie ({casts} death casts)"
                              : $"FAILED: no Zombie ({casts} death casts; {immortalAttempts} Fire attempts; {BcJunctionTriggers.LastNote}; {Seen(b, u)})";
            }, 50);
        }
        static int Gil() => Last.Management.UserDataManager.Instance()?.OwendGil ?? 0;
        const int Freebies = 16;
    }
}
