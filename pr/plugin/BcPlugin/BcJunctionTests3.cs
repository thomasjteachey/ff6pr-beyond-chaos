using System;
using System.Collections.Generic;
using System.Linq;
using Last.Battle;
using Last.Data.Master;
using Last.Defaine;
using Last.Systems;
using Action = System.Action;
using PrKit;
using static BeyondChaos.PR.BcJunctionTests;
using static BeyondChaos.PR.BcJunctionTests2;

namespace BeyondChaos.PR
{
    // The junction effects' checks, third wave (2026-12-24): the effects no earlier check gave anyone. One check
    // covers a family when one rule does: all eight elements' Boost, Font, Sink, Pierce and Repel; the heal, Nuke and
    // physical trios; the item effects; the fallen's casts; Caller's esper order.
    static class BcJunctionTests3
    {
        const int Cure = 32, AttackCmd = 1, FirstSpell = 32, LastSpell = 520;
        const double Trio = 1.5 * 1.25 * 0.75;      // a Boost, one Font holder, one Sink holder

        static bool Near(double a, double b) => Math.Abs(a - b) < 0.01;

        // a damaging magic ability of exactly this element (0: none), for casts at a target the check names
        static Ability Element(int attr)
        {
            for (int id = FirstSpell; id <= LastSpell; id++)
            {
                var a = Master.Get<Ability>(id);
                if (a == null || a.TypeId == 4 || a.TypeId == 15 || a.TypeId == 16 || a.StandardValue <= 0) continue;
                var fx = PrKit.Ff6.BattleFunctions.Of(a);
                if (!fx.OnlyHitsAndStatuses || fx.RestoresHp || fx.RestoresMp || fx.DrainsHp || fx.DrainsMp || fx.Inflicts.Count > 0) continue;
                var el = BcJunctionMore.Elements(a);
                if (attr == 0 ? el.Length == 0 : el.Length == 1 && el[0] == attr) return a;
            }
            return null;
        }

        // a spell that gives exactly this status
        static Ability Giving(ConditionType c)
        {
            for (int id = FirstSpell; id <= LastSpell; id++)
                if (Master.Get<Ability>(id) is { } a && PrKit.Ff6.BattleFunctions.Of(a) is { OnlyHitsAndStatuses: true, Inflicts.Count: 1 } fx && fx.Inflicts.Contains(c)) return a;
            return null;
        }

        static void Give(BattleUnitData u, ConditionType c) => BattlePlugManager.Instance()?.BattleConditionController?.InterruptAddCondition(u, c);

        // Boost x Font x Sink on one act: the three keys of a family
        static void Trios(string name, string boost, string font, string sink, Action act, Func<BcJunctionDamage.Calc, bool> which) =>
            Calcs(name, 1, b =>
            {
                BcJunction.Grant(P(0), boost);
                BcJunction.Grant(P(1), font);
                BcJunction.Grant(LivingEnemy(), sink);
                act();
            }, (cs, b) =>
            {
                var c = cs[0];
                bool ok = Fired(c, boost) && Fired(c, font) && Fired(c, sink) && Near(c.Factor, Trio);
                return $"{(ok ? "ok" : "FAILED")}: {Tags(c)}; {c.Value} -> {c.ValueAfter}";
            }, c => Same(c.Attacker, P(0)) && which(c));

        // one act by party member 0 and the factor its effect gives
        static void Factor(string name, string key, Action start, double want, Func<BcJunctionDamage.Calc, bool> which) =>
            Calcs(name, 1, b => { BcJunction.Grant(P(0), key); start(); }, (cs, b) =>
            {
                var c = cs[0];
                bool ok = Fired(c, key) && (double.IsNaN(want) || Near(c.Factor, want));
                return $"{(ok ? "ok" : "FAILED")}: {Tags(c)}, factor {c.Factor:0.###}{(double.IsNaN(want) ? "" : $" (want {want:0.###})")}; {c.Value} -> {c.ValueAfter}";
            }, c => Same(c.Attacker, P(0)) && which(c));

        internal static void Register()
        {
            Elements();
            Numbers();
            Items();
            Statuses();
            Fallen();
            Espers();
        }

        static void Elements()
        {
            var cast = new List<(int Bit, int Ability)>();
            void Pick()
            {
                cast.Clear();
                for (int bit = 0; bit < 8; bit++)
                    if (Element(BcJunctionDamage.ElementAttr[bit]) is { } a) cast.Add((bit, a.Id));
            }
            string Without() => cast.Count == 8 ? "" : $"; no plain attack of {string.Join(", ", Enumerable.Range(0, 8).Where(b => cast.All(c => c.Bit != b)).Select(b => BcJunctionDamage.ElementKey[b]))}";

            Add("element_boost", b =>
            {
                Ready(); Pick();
                foreach (var key in BcJunctionDamage.ElementKey)
                {
                    BcJunction.Grant(P(0), "boost_" + key);
                    BcJunction.Grant(P(1), key + "_font");
                    BcJunction.Grant(LivingEnemy(), key + "_sink");
                }
                foreach (var (_, id) in cast) Cast(P(0), LivingEnemy(), id);
            }, b =>
            {
                var cs = BcJunctionDamage.Recent.Where(c => c.Time >= b && Same(c.Attacker, P(0)) && cast.Any(x => x.Ability == c.Ability?.Id)).ToList();
                var seen = cs.Select(c => c.Ability.Id).Distinct().ToList();
                if (seen.Count < cast.Count) return null;
                var bad = cast.Where(x => !cs.Any(c => c.Ability.Id == x.Ability && Fired(c, "boost_" + BcJunctionDamage.ElementKey[x.Bit]) &&
                    Fired(c, BcJunctionDamage.ElementKey[x.Bit] + "_font") && Fired(c, BcJunctionDamage.ElementKey[x.Bit] + "_sink") && Near(c.Factor, Trio))).ToList();
                return (bad.Count == 0 ? $"ok: {cast.Count} elements x{Trio}" : $"FAILED: {string.Join(", ", bad.Select(x => $"{BcJunctionDamage.ElementKey[x.Bit]} (ability {x.Ability})"))}") + Without();
            }, 90);

            Add("element_pierce", b =>
            {
                Ready(); Pick();
                var e = LivingEnemy();
                foreach (var (bit, id) in cast)
                {
                    e.BattleUnitDataInfo?.BattleTempParameter?.SetTempAttribute(BcJunctionDamage.ElementAttr[bit], BcJunctionDamage.Absorb);
                    BcJunction.Grant(P(0), "pierce_" + BcJunctionDamage.ElementKey[bit]);
                }
                foreach (var (_, id) in cast) Cast(P(0), e, id);
            }, b =>
            {
                var cs = BcJunctionDamage.Recent.Where(c => c.Time >= b && Same(c.Attacker, P(0)) && cast.Any(x => x.Ability == c.Ability?.Id)).ToList();
                if (cs.Select(c => c.Ability.Id).Distinct().Count() < cast.Count) return null;
                foreach (int attr in BcJunctionDamage.ElementAttr) LivingEnemy()?.BattleUnitDataInfo?.BattleTempParameter?.RemoveTempAttribute(attr);
                var bad = cast.Where(x => !cs.Any(c => c.Ability.Id == x.Ability && c.Damaging)).ToList();
                return (bad.Count == 0 ? $"ok: {cast.Count} elements hurt an absorber" : $"FAILED: {string.Join(", ", bad.Select(x => BcJunctionDamage.ElementKey[x.Bit]))}") + Without();
            }, 90);

            int before = 0;
            Add("element_repel", b =>
            {
                Ready(); Pick();
                before = BcJunctionMore.Repelled;
                BcJunction.Grant(P(1), BcJunctionDamage.ElementKey.Select(k => "repel_" + k).ToArray());
                foreach (var (_, id) in cast) Cast(LivingEnemy(), P(1), id);
            }, b =>
            {
                var acts = Mine(b, null).Where(l => cast.Any(x => x.Ability == l.Act.Ability?.Id)).ToList();
                if (acts.Select(l => l.Act.Ability.Id).Distinct().Count() < cast.Count) return null;
                var hurt = acts.Where(l => On(l, P(1)) is { Targeted: true, Damage: > 0 }).Select(l => l.Act.Ability.Id).ToList();
                int n = BcJunctionMore.Repelled - before;
                return (hurt.Count == 0 && n >= cast.Count ? $"ok: {n} bounced" : $"FAILED: {n} bounced, hurt by {string.Join(", ", hurt)}") + Without();
            }, 90);
        }

        static void Numbers()
        {
            Trios("heal_trio", "heal_boost", "heal_font", "heal_sink", () => { SetHp(P(1), 100); Cast(P(0), P(1), Cure); }, c => c.Ability?.Id == Cure);
            int nuke = 0;
            Trios("nuke_trio", "boost_nuke", "nuke_font", "nuke_sink", () => { nuke = Element(0)?.Id ?? 0; Cast(P(0), LivingEnemy(), nuke); }, c => c.Ability?.Id == nuke);
            Trios("physical_trio", "boost_phys", "phys_font", "phys_sink", () => Act(P(0), LivingEnemy(), AttackAbility(), AttackCmd), c => c.Command == AttackCmd && c.Damaging);
            // the last digit of the HP over 4: 8 is x2
            Factor("crisis_arm", "crisis_arm", () => { SetHp(P(0), 9998); Act(P(0), LivingEnemy(), AttackAbility(), AttackCmd); }, 2, c => c.Command == AttackCmd && c.Damaging);
            Factor("double_time", "double_time", () => Act(P(0), LivingEnemy(), AttackAbility(), AttackCmd), 0.5, c => c.Command == AttackCmd && c.Damaging);
            Factor("boost_esper", "boost_esper", () => Cast(P(0), LivingEnemy(), BcJunctionFormulas.SummonOf[1]), 1.5, c => c.Ability?.Id == BcJunctionFormulas.SummonOf[1]);
            Factor("atma_force", "atma_force", () => Act(P(0), LivingEnemy(), AttackAbility(), AttackCmd), double.NaN, c => c.Command == AttackCmd && c.Damaging);
            int gaia = 0;
            Factor("gaia_boost", "gaia_boost", () =>
            {
                gaia = Element(BcJunctionDamage.ElementAttr[Math.Max(0, BcJunctionField.GaiaElementBit())])?.Id ?? 0;
                Cast(P(0), LivingEnemy(), gaia);
            }, 1.5, c => c.Ability?.Id == gaia);
            // Brace: a defending holder takes half
            Calcs("brace", 1, b => { Give(P(1), ConditionType.Defend); BcJunction.Grant(P(1), "brace"); Act(LivingEnemy(), P(1), AttackAbility(), AttackCmd); },
                (cs, b) => $"{(Fired(cs[0], "brace") && Near(cs[0].Factor, 0.5) ? "ok" : "FAILED")}: {Tags(cs[0])}; {cs[0].Value} -> {cs[0].ValueAfter}",
                c => Same(c.Target, P(1)) && c.Damaging);
            // Gunblade: a strike with a Super Ball in the bag uses it up, is a sure critical, and Hyperdrive follows
            const int Balls = 2;
            Add("gunblade", b => { Ready(); Stock("superball", Balls); BcJunction.Grant(P(0), "gunblade", "boost_crit"); for (int i = 0; i < Balls; i++) Act(P(0), LivingEnemy(), AttackAbility(), AttackCmd); }, b =>
            {
                int drives = Since(b, P(0)).Count(l => l.Act.Ability?.Id == BcJunctionTriggers.Spell("hyperdrive"));
                if (drives < Balls && Now - b < 30) return null;
                var cs = BcJunctionDamage.Recent.Where(c => c.Time >= b && Same(c.Attacker, P(0)) && c.Command == AttackCmd && c.Critical).ToList();
                return drives == Balls && cs.Count == Balls && cs.All(c => Fired(c, "boost_crit")) ? $"ok: {cs.Count} of {Balls} strikes critical, each with Crit Boost and a Hyperdrive after it: {Tags(cs[0])}"
                    : $"FAILED: {cs.Count} criticals of {Balls}, {drives} Hyperdrives; {string.Join("; ", cs.Select(Tags))}";
            });
        }

        static BattleActData Use(string item, BattleUnitData at, string why)
        {
            Stock(item);
            var act = BcJunctionItems.UseItem(P(0), new[] { at }, BcJunctionTriggers.Item(item), why);
            BcJunctionActs.ExpectTest(act);
            return act;
        }

        static void Items()
        {
            Factor("chemist", "chemist", () => { SetHp(P(1), 100); Use("potion", P(1), "chemist test"); }, 2, c => c.Command == BcJunctionFormulas.ItemsCommand);
            Add("nihopalaoa", b => { Ready(); SetHp(P(1), 5000); BcJunction.Grant(P(0), "nihopalaoa"); Use("potion", P(1), "nihopalaoa test"); }, b =>
            {
                var l = Since(b, P(0)).FirstOrDefault(x => x.Act.Command?.Id == BcJunctionFormulas.ItemsCommand);
                if (l == null) return null;
                var t = On(l, P(1));
                return t != null && t.HpAfter < t.HpBefore ? $"ok: a Potion hurt: HP {t.HpBefore} -> {t.HpAfter}" : $"FAILED: HP {t?.HpBefore} -> {t?.HpAfter}";
            });
            // Auto-Remedy: an ailment an act gives the holder (the first of these its gear lets through), and the item for it
            var ailment = ConditionType.Poison;
            int casts = 0;
            void Ail()
            {
                var p = P(1).BattleUnitDataInfo.Parameter;
                foreach (var c in new[] { ConditionType.Poison, ConditionType.Blind, ConditionType.Silence })
                {
                    if (PrKit.Ff6.StatusChanges.Immune(p, c) || Giving(c) is not { } a) continue;
                    ailment = c;
                    casts++;
                    Cast(LivingEnemy(), P(1), a.Id);
                    return;
                }
                throw new InvalidOperationException("no ailment party member 1 can catch");
            }
            Add("auto_remedy", b => { Ready(); Stock("remedy"); BcJunction.Grant(P(1), "auto_remedy"); casts = 0; Ail(); }, b =>
            {
                var l = Since(b, P(1)).FirstOrDefault(x => x.Act.Command?.Id == BcJunctionFormulas.ItemsCommand);
                if (l == null && casts < 5 && Mine(b, LivingEnemy()).Count >= casts && !BcJunction.HasStatus(P(1), ailment)) Ail();     // it missed
                if (l == null) return Now - b < 30 ? null : $"FAILED: no item used ({casts} casts; {Seen(b, P(1))})";
                return !BcJunction.HasStatus(P(1), ailment) ? $"ok: {ailment} cured with an item" : $"FAILED: still has {ailment}";
            });
            // Maintenance: Ogre Nix's break chances are off for the holder's strike and back for the next act
            bool during = false;
            Add("maintenance", b => { Ready(); during = false; BcJunction.Grant(P(0), "maintenance"); Act(P(0), LivingEnemy(), AttackAbility(), AttackCmd); }, b =>
            {
                during |= BcJunctionMore.WeaponSpared;
                if (Mine(b, P(0), AttackAbility()).Count == 0) return null;
                BcJunction.Granted.Clear();
                BcJunction.Invalidate();
                if (Mine(b, LivingEnemy(), AttackAbility()).Count == 0)
                {
                    if (!sent) { sent = true; Act(LivingEnemy(), P(1), AttackAbility(), AttackCmd); }
                    return null;
                }
                sent = false;
                return during && !BcJunctionMore.WeaponSpared ? "ok: spared for the holder's act only" : $"FAILED: during {during}, after {BcJunctionMore.WeaponSpared}";
            });
        }
        static bool sent;

        static void Statuses()
        {
            // the SOS spells that show as a status or as HP, all at once. The Curaga by the most HP seen: Shell from the
            // fighter's own gear halves it, and a Sap goes on taking
            int least = 0, most = 0;
            Add("sos_spells", b =>
            {
                Ready();
                BcJunction.Grant(P(1), "critical_float", "critical_vanish", "critical_life3", "critical_cure3");
                SetHp(P(1), Math.Max(1, MaxHp(P(1)) / 10));
                least = most = Hp(P(1));
                Give(P(1), ConditionType.Dying);
                BcJunctionTriggers.CheckSos();
            }, b =>
            {
                var u = P(1);
                most = Math.Max(most, Hp(u));
                bool done = BcJunction.HasStatus(u, ConditionType.Leviteto) && BcJunction.HasStatus(u, ConditionType.Reraise) &&
                            (BcJunction.HasStatus(u, ConditionType.Vanish) || BcJunction.HasStatus(u, ConditionType.Transparent)) && most > least + 100;
                if (!done && Now - b < 30) return null;
                var seen = string.Join(" ", BcJunctionActs.Conditions(u));
                if (BcJunction.HasStatus(u, ConditionType.Leviteto)) BattlePlugManager.Instance()?.BattleConditionController?.InterruptRemoveCondition(u, ConditionType.Leviteto);
                return done ? $"ok: Float, Vanish, Reraise and a Curaga (HP {least} -> {most})" : $"FAILED: [{seen}] HP {least} -> {most}";
            });
            // Null Freeze takes the status from a status-only spell as Null Sleep does; Leech: a foe's tick feeds the holder
            int leeched = 0;
            Add("leech", b => { Ready(); leeched = BcJunctionTicks.Leeched; BcJunction.Grant(P(0), "leech"); SetHp(P(0), 4000); }, b =>
            {
                int n = BcJunctionTicks.Leeched - leeched;
                if (n == 0 && Now - b < 30) return null;
                return n > 0 && Hp(P(0)) > 4000 ? $"ok: {n} ticks, the holder at {Hp(P(0))} HP" : $"FAILED: {n} ticks, HP {Hp(P(0))}";
            });
            // MP Regen: the holder's Regen ticks give MP
            int gained = 0;
            Add("mp_regen", b => { Ready(); gained = BcJunctionTicks.MpTicks; SetHp(P(0), 4000); SetMp(P(0), 100); BcJunction.Grant(P(0), "mp_regen"); Give(P(0), ConditionType.Regeneration); }, b =>
            {
                int n = BcJunctionTicks.MpTicks - gained;
                if (n == 0 && Now - b < 30) return null;
                return n > 0 && Mp(P(0)) > 100 && Hp(P(0)) == 4000 ? $"ok: {n} ticks, MP {Mp(P(0))}, HP kept" : $"FAILED: {n} ticks, MP {Mp(P(0))}, HP {Hp(P(0))}";
            });
        }

        static void Fallen()
        {
            // Final Ripple: the holder is felled, rises, and its killer falls (a death-proof killer stands)
            int ripples = 0, strikes = 0;
            void Fell() { strikes++; SetHp(P(1), 1); Act(LivingEnemy(), P(1), AttackAbility(), AttackCmd); }
            // the strike missed, or never ran: one queued while the Phoenix of the test before still plays is lost (2026-12-26)
            bool Again(float b) => strikes < 4 && (MissedLast(b, P(1), strikes) ||
                (Now - b > 10 * strikes && !Since(b).Any(l => l.Act.Test && On(l, P(1))?.Targeted == true)));
            // an act of the game's still plays. These checks end only after it: a check that ended (its statuses taken off, the
            // next one's put on) in the middle of the Phoenix left the battle's clock standing for 45 s (2026-12-26). In a
            // real fight the next turn comes 3 s after it (batch bc-junctions-fenixclock)
            bool Playing() => BattlePlugManager.Instance()?.BattleActExection?.GetStatingAct() ?? false;
            Add("final_ripple", b => { Ready(); ripples = BcJunctionLast.Ripples; strikes = 0; BcJunction.Grant(P(1), "final_ripple"); Fell(); }, b =>
            {
                int n = BcJunctionLast.Ripples - ripples;
                if (n == 0 && !BcJunctionLast.Standing(P(1)) && Again(b)) Fell();
                if ((n == 0 || Playing()) && Now - b < 60) return null;
                return n > 0 && BcJunction.Alive(P(1)) ? $"ok: {BcJunction.Who(P(1))} got up at {Hp(P(1))} HP" : $"FAILED: {n} ripples, HP {Hp(P(1))}; {Seen(b, P(1))}";
            }, 90);
            // Final Fenix: the holder's Reraise (it starts the battle with it) brings it back, and its Phoenix raises the side
            // (no Resonate of the seed's own: it hands the Reraise to whoever strikes the holder, as in BC)
            Add("final_fenix", b => { Ready(); strikes = 0; BcJunction.Grant(P(1), "final_fenix", "-resonate"); Give(P(1), ConditionType.Reraise); Fell(); }, b =>
            {
                bool cast = Since(b).Any(l => l.Act.Ability?.Id == BcJunctionTriggers.Spell("phoenix"));
                if (!cast && BcJunction.HasStatus(P(1), ConditionType.Reraise) && Again(b)) Fell();
                if ((!cast || Playing()) && Now - b < 60) return null;
                return cast && Playing() ? "FAILED: the Phoenix never ended" : cast ? $"ok: Phoenix cast, the holder at {Hp(P(1))} HP ({strikes} strikes)" : $"FAILED: no Phoenix; {strikes} strikes, {Seen(b, P(1))}";
            }, 90);
            // ... and so does a fall to a Sap tick, between acts (2026-12-26: it set nothing off)
            int falls = 0, again = 0;
            string first = "";
            void OnSap()
            {
                Ready();
                BcJunction.Grant(P(1), "final_fenix", "-resonate");
                Give(P(1), ConditionType.Reraise);
                Give(P(1), ConditionType.Slip);
                SetHp(P(1), 1);
            }
            Add("fall_to_sap", b => { falls = BcJunctionTicks.Falls; again = 0; first = ""; OnSap(); }, b =>
            {
                int n = BcJunctionTicks.Falls - falls;
                bool cast = Since(b).Any(l => l.Act.Ability?.Id == BcJunctionTriggers.Spell("phoenix"));
                // no tick yet: once more, and say how it stood
                if (n == 0 && again < 3 && Now - b > 8 * (again + 1))
                {
                    string stood = $"HP {Hp(P(1))}{(BcJunction.HasStatus(P(1), ConditionType.Slip) ? ", Sap" : ", no Sap")}" +
                                   $"{(BcJunction.HasStatus(P(1), ConditionType.Regeneration) ? ", Regen" : "")}{(BcJunction.HasStatus(P(1), ConditionType.Reraise) ? ", Reraise" : ", no Reraise")}";
                    first += $"; try {++again}: {stood}";
                    OnSap();
                }
                if (!(cast && n > 0 && !Playing()) && Now - b < 60) return null;
                if (cast && Playing()) return "FAILED: the Phoenix never ended";
                return (cast && n > 0 ? $"ok: fell to a tick; Phoenix cast, the holder at {Hp(P(1))} HP" : $"FAILED: {n} falls, Phoenix {cast}; {Seen(b, P(1))}") + first;
            }, 90);
        }

        static void Espers()
        {
            // Caller's switch, without the menu: the order's next esper, worn by the owned character, and its effects
            Tests.Add(new T
            {
                Name = "caller_switch", Timeout = 5,
                Check = () =>
                {
                    Begin();
                    BcJunction.Grant(P(0), "caller");
                    var who = P(0)?.GetOwnedCharacterData();
                    int was = PrKit.Ff6.BattleEsperLine.Worn(who), next = BcJunctionControl.NextEsper(who, 1) ?? was;
                    bool wore = next != was && PrKit.Ff6.BattleEsperLine.Wear(who, next);
                    int now = PrKit.Ff6.BattleEsperLine.Worn(who), back = BcJunctionControl.NextEsper(who, -1) ?? now;
                    PrKit.Ff6.BattleEsperLine.Wear(who, was);
                    End();
                    return wore && now == next && back == was ? $"ok: esper {was} -> {next} -> {back}"
                        : $"FAILED: {was} -> {next} (worn {now}), back {back}; {BcJunctionData.CallerOrder.Length} in the order";
                },
            });
            // Esper Attack: the strike takes the worn esper's elements
            int worn = 0;
            Calcs("esper_attack", 1, b =>
            {
                var who = P(0).GetOwnedCharacterData();
                worn = PrKit.Ff6.BattleEsperLine.Worn(who);
                int fire = BcJunctionData.CallerOrder.FirstOrDefault(e => PrKit.Ff6.BattleEsperLine.Owned(e) && (BcJunctionField.EsperInfo(e)?.Elements?.Length ?? 0) > 0 &&
                    BcEspers.CanEquip(who.characterStatusId, e) && !PrKit.Ff6.BattleEsperLine.WornByOther(who, e));
                if (fire <= 0) throw new InvalidOperationException("no esper with an element for party member 0");
                PrKit.Ff6.BattleEsperLine.Wear(who, fire);
                BcJunction.Grant(P(0), "esper_attack");
                Act(P(0), LivingEnemy(), AttackAbility(), AttackCmd);
            }, (cs, b) =>
            {
                PrKit.Ff6.BattleEsperLine.Wear(P(0).GetOwnedCharacterData(), worn);
                return cs[0].EsperElements is { Length: > 0 } e ? $"ok: elements {string.Join(", ", e)} on a strike" : "FAILED: no esper element";
            }, c => Same(c.Attacker, P(0)) && c.Command == AttackCmd && c.Damaging);
        }
    }
}
