using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using Last.Battle;
using Last.Battle.Function;
using Last.Data;
using Last.Data.Master;
using Last.Defaine;
using Last.Systems;
using PrKit;
using Calc = BeyondChaos.PR.BcJunctionDamage.Calc;

namespace BeyondChaos.PR
{
    // More junction effects, each on its own PR hook (specs pr/build/bc_junction/spec_A/B/C.json):
    //   Repel <element> (target)   a spell of that element bounces off the holder as off Reflect (no Reflect
    //                              needed; not physical attacks): TargetFunction.CheckAndOverrideToReflectAct,
    //                              which has CheckToReflectAct inlined (bc-selftest-4: a hook on that alone never
    //                              ran, the holder took a monster's Fire, 0 repels; tools/decomp/battle)
    //   Repel Nuke (target)        the same for non-elemental spells with power (BC tests the caster when the
    //                              spell doesn't ignore defense: a register mix-up; here the target, as meant)
    //   Prism Wall (either)        a non-elemental spell that ignores defense rolls a random element for the
    //                              target's Repel checks (BC: only Repel uses it)
    //   Null Reflect (attacker)    its acts never bounce (Reflect, Repel)
    //   Reflect Boost              a bounced spell does half; all of it with a holder among caster + reflectors,
    //                              x1.25 for each one past the first
    //   Faith (either)             any spell between holders is sure to hit (immunities still hold)
    //   Barehanded (character)     both hands empty: each hand's attack = 5 x level + its own, at most 255
    //   Nihopalaoa (attacker)      its items hurt instead of healing, give the statuses they cure and fell instead of
    //                              reviving (a death-protected target stands)
    //   Esper Defense (character)  immune to its esper's element and, for a foe-aimed (or lifting) summon, to the
    //                              statuses it sets; starts with the statuses its esper's ally-aimed summon sets
    //   Blood Mage / Gold Mage     MP is HP / 8 (gil / 32, at most 999); a spell's MP comes out of HP x8 (gil x32)
    //   Double Time                after its turn the gauge restarts half full (and its numbers are halved:
    //                              BcJunctionFormulas)
    //   Instant Act                no wait between choosing a command and acting (the PR's chant time 0)
    //   Potent Venom (attacker)    an act that inflicts Poison on a target immune to it poisons it anyway half the time
    //   Maintenance (either)       a monster can't steal the party's gil from the holder (the gil comes back), and the
    //                              holder's Ogre Nix never breaks
    //   Sneeze Guard (target)      a removing attack (Sneeze, Baba Breath: the SNES's spells setting Hide) from the
    //                              other side skips the holder; aimed at the holder alone, it takes another unguarded
    //                              fighter of that side (BC drops the holder before it picks a target)
    //   Innate Runic               always in Runic's stance (the PR's MagicSealSword condition: given at the start,
    //                              put back after each act), so it soaks up spells as Runic does
    static class BcJunctionMore
    {
        internal static int Repelled, NullReflected, Faiths, HalfGauges, Waits;

        internal static void Register(Harmony h)
        {
            Hooks.Patch(h, typeof(TargetFunction), "CheckAndOverrideToReflectAct", typeof(BcJunctionMore),
                prefix: nameof(ReflectPass_Prefix), postfix: nameof(ReflectPass_Postfix));
            Hooks.Patch(h, typeof(TargetFunction), "CheckToReflectAct", typeof(BcJunctionMore), postfix: nameof(Reflect_Postfix));   // any caller that doesn't inline it
            Hooks.Patch(h, typeof(PlayerCharacterParameter), "ConfirmedAbilityEvasionRate", typeof(BcJunctionMore), postfix: nameof(MBlock_Postfix));
            Hooks.Patch(h, typeof(EnemyCharacterParameter), "ConfirmedAbilityEvasionRate", typeof(BcJunctionMore), postfix: nameof(MBlock_Postfix));
            Hooks.Patch(h, typeof(PlayerCharacterParameter), "GetArmConfirmedAttack", typeof(BcJunctionMore), postfix: nameof(Arm_Postfix));
            Hooks.Patch(h, typeof(BattleProgressATBFF6), "GetChantingTime", typeof(BcJunctionMore), postfix: nameof(Chant_Postfix));
            Hooks.Patch(h, typeof(PlayerCharacterParameter), "ConfirmedResistanceCondtionList", typeof(BcJunctionMore), postfix: nameof(Protect_Postfix));
            BcJunctionDamage.Rules.Add(("more", OnHit));
            BcJunctionDamage.ResponseRules.Add(("esper_defense", EsperDefense));
            BcJunctionActs.Before.Add(("mp-mages", MagesBefore));
            BcJunctionActs.After.Add(("mp-mages", MagesAfter));
            BcJunctionActs.After.Add(("double-time", (act, units) =>
            {
                if (act.Attacker != null && !act.Counter && !act.Ours && Has(act.Attacker, "double_time")) halfGauge.Add(act.Attacker.Pointer);
            }));
            BcJunctionStats.MaxMp = MaxMp;
            BcJunctionActs.Before.Add(("maintenance", act => { gilBefore = Gil(); venomImmune.Clear(); sketchImmune.Clear(); }));
            PrKit.Ff6.StatusChanges.ObserveAttempts(h, OnStatusAttempt);
            PrKit.Ff6.StatusChanges.RegisterForcedMiss(h, "bc_untouchable", check =>
                BcJunctionActs.Current is { } act && Untouchable(UnitOf(act, check.Target)) ? true : null);
            PrKit.Ff6.Counters.RegisterEligibility(h, "bc_decisive", check => Has(check.Act?.AttackUnitData, "decisive") ? false : null);
            PrKit.Ff6.BlackBeltCounters.RegisterChance(h, "bc_decisive", check => Has(check.Attacker, "decisive") ? false : null);
            BcJunctionActs.Settle.Add(("nihopalaoa", Nihopalaoa));
            BcJunctionActs.Before.Add(("maintenance-weapon", act => SpareWeapon(act.Attacker != null && BcJunction.IsPlayer(act.Attacker) && Has(act.Attacker, "maintenance"))));
            BattleLifecycle.Exited += _ => { RestoreMages(); SpareWeapon(false); };
            BcJunctionActs.Settle.Add(("venom-maintenance", VenomAndMaintenance));
            BcJunctionActs.Settle.Add(("art_license", SketchStatuses));
            PrKit.Ff6.SketchDamageInputs.ApplyHigher(h, target =>
                BcJunctionActs.Current is { } act && Licensed(act) && act.Targets.Any(t => t?.BattleUnitDataInfo?.Parameter?.Pointer == target.Pointer));
            BcJunctionActs.Before.Add(("sneeze_guard", SneezeGuard));
            BcJunctionActs.Settle.Add(("esper_attack_rider", EsperRider));
            BcJunctionActs.After.Add(("innate_runic", (act, units) => { foreach (var u in BcJunction.Party().Concat(BcJunction.Enemies()).ToList()) InnateRunic(u); }));
        }

        static bool Has(BattleUnitData u, string key) => BcJunction.Used(key) && BcJunction.Has(u, key);

        // --- an ability's elements (attribute id, else its attribute group) -------------------------------------

        static readonly Dictionary<int, int[]> groups = new Dictionary<int, int[]>();

        internal static int[] Elements(Ability a)
        {
            if (a == null) return Array.Empty<int>();
            if (a.AttributeId > 0) return new[] { a.AttributeId };
            if (a.AttributeGroupId <= 0) return Array.Empty<int>();
            lock (groups)
            {
                if (groups.TryGetValue(a.AttributeGroupId, out var g)) return g;
                var list = new List<int>();
                var all = Master.All<AttributeGroup>();
                if (all != null)
                    foreach (var kv in all)
                        if (kv.Value != null && kv.Value.GroupId == a.AttributeGroupId && kv.Value.AttributeId > 0) list.Add(kv.Value.AttributeId);
                return groups[a.AttributeGroupId] = list.ToArray();
            }
        }

        static bool PhysicalAbility(Ability a) => a != null && (a.TypeId == 4 || a.TypeId == 15 || a.TypeId == 16);

        // --- Reflect: Null Reflect, Repel, Prism Wall ---------------------------------------------------------

        // The game's reflect pass over an act's targets (TargetFunction.CheckAndOverrideToReflectAct: the targets kept
        // as BeforeTargetUnitDatas, then each target with Reflect swapped for a unit of the caster's side by
        // OverrideToReflectAct, the reflectors kept as ReflectUnitDatas). Null Reflect skips it (it only bounces);
        // Repel and Prism Wall bounce more targets after it, the game's own way.
        public static bool ReflectPass_Prefix(BattleActData battleActData)
        {
            if (!BcJunction.On || battleActData == null) return true;
            try
            {
                var a = battleActData.AttackUnitData;
                if (a == null || !Has(a, "null_reflect")) return true;
                var targets = battleActData.TargetUnitDatas;
                battleActData.SetBeforeTargetUnitDatas(targets);
                if (targets != null && targets.Any(t => t != null && BcJunction.HasStatus(t, ConditionType.Reflex))) NullReflected++;
                return false;
            }
            catch (Exception e) { Hooks.WarnOnce("bc-junction-reflect-null", e); return true; }
        }

        public static void ReflectPass_Postfix(BattleActData battleActData)
        {
            if (!BcJunction.On || battleActData == null) return;
            try
            {
                var a = battleActData.AttackUnitData;
                if (a == null || Has(a, "null_reflect")) return;
                var before = (battleActData.BeforeTargetUnitDatas ?? battleActData.TargetUnitDatas)?.ToArray();
                if (before == null || before.Length == 0) return;
                var reflectors = new List<BattleUnitData>();
                var had = battleActData.ReflectUnitDatas;
                if (had != null) foreach (var r in had) if (r != null) reflectors.Add(r);
                int n0 = reflectors.Count;
                foreach (var t in before)
                {
                    if (t == null || reflectors.Any(r => r.Pointer == t.Pointer)) continue;
                    var now = battleActData.TargetUnitDatas;
                    if (now == null || !now.Any(x => x != null && x.Pointer == t.Pointer)) continue;   // the game already moved it
                    if (!EffectBounces(battleActData, t)) continue;
                    TargetFunction.OverrideToReflectAct(battleActData, t);
                    reflectors.Add(t);
                }
                if (reflectors.Count == n0) return;
                var arr = new Il2CppInterop.Runtime.InteropTypes.Arrays.Il2CppReferenceArray<BattleUnitData>(reflectors.Count);
                for (int i = 0; i < reflectors.Count; i++) arr[i] = reflectors[i];
                battleActData.SetReflectUnitDatas(arr);
            }
            catch (Exception e) { Hooks.WarnOnce("bc-junction-reflect-pass", e); }
        }

        // a caller of CheckToReflectAct that the game didn't inline: the same answer
        public static void Reflect_Postfix(BattleActData battleActData, BattleUnitData target, ref bool __result)
        {
            if (!BcJunction.On || battleActData == null || target == null) return;
            try
            {
                var a = battleActData.AttackUnitData;
                if (a != null && __result && Has(a, "null_reflect")) { __result = false; NullReflected++; return; }
                if (!__result && EffectBounces(battleActData, target)) __result = true;
            }
            catch (Exception e) { Hooks.WarnOnce("bc-junction-reflect", e); }
        }

        // Repel <element>, Repel Nuke, Prism Wall: the act's spell bounces off `target` (which has no Reflect of its own)
        static bool EffectBounces(BattleActData act, BattleUnitData target)
        {
            var a = act.AttackUnitData;
            if (a == null || target == null || Has(a, "null_reflect")) return false;
            var ab = act.abilityList != null && act.abilityList.Count > 0 ? act.abilityList[0] : null;
            if (ab == null) return false;
            var el = Elements(ab);
            // Esper Attack's elements are on the attack before the reflect test (C2/336F, then C2/220D)
            if (Has(a, "esper_attack") && BcJunctionFormulas.EsperElements(a) is { Length: > 0 } added) el = el.Union(added).ToArray();
            if (el.Length == 0 && TestIgnoresDefense(ab) && (Has(a, "prism_wall") || Has(target, "prism_wall")))
                el = new[] { BcJunctionDamage.ElementAttr[BcJunction.Rng.Next(8)] };
            int bit = BcJunctionMath.RepelBit(el, BcJunctionDamage.ElementAttr, b => Has(target, "repel_" + BcJunctionDamage.ElementKey[b]),
                                              Has(target, "repel_nuke"), ab.StandardValue, PhysicalAbility(ab), a.Pointer == target.Pointer);
            if (bit < 0) return false;
            Repelled++;
            Hooks.NoteOnce("bc-junction-repel", () => $"{BcJunction.Tag} first Repel: {BcJunction.Who(target)} bounces ability {ab.Id}");
            return true;
        }

        static bool TestIgnoresDefense(Ability a)
        {
            try { return TEditionLike.IgnoresDefense(a); }
            catch { return false; }
        }

        // --- the hit: Reflect Boost, Nihopalaoa ---------------------------------------------------------------

        static void OnHit(Calc c)
        {
            var a = c.Attacker;
            if (a == null) return;
            var act = BcJunctionActs.Current?.Data;
            var reflectors = act?.ReflectUnitDatas;
            // a target the spell wasn't first aimed at took the bounce
            var aimed = act?.BeforeTargetUnitDatas;
            bool bounced = reflectors != null && reflectors.Length > 0 && !c.Physical &&
                           (aimed == null || !aimed.Any(t => t != null && t.Pointer == c.Target?.Pointer));
            if (bounced && BcJunction.Used("reflect_boost"))
            {
                var set = new HashSet<IntPtr> { a.Pointer };
                foreach (var r in reflectors) if (r != null) set.Add(r.Pointer);
                int n = BcJunction.Party().Concat(BcJunction.Enemies()).Count(u => set.Contains(u.Pointer) && BcJunction.Has(u, "reflect_boost"));
                if (n != 1) c.Scale("reflect_boost", BcJunctionMath.ReflectBoost(n));
            }
            if (c.Command == BcJunctionFormulas.ItemsCommand && c.Hit is HitType.Recovery or HitType.MPRecovery && Has(a, "nihopalaoa"))
            {
                c.HitAfter = c.Hit == HitType.Recovery ? HitType.Hit : HitType.MPHit;
                c.Fired.Add("nihopalaoa");
            }
            // Esper Attack: a healing esper's holder heals what it hits
            if (c.Damaging && BcJunction.IsPlayer(a) && Has(a, "esper_attack") && EquippedEsper(a)?.Heals == true)
            {
                c.HitAfter = HitType.Recovery;
                c.Fired.Add("esper_attack heals");
            }
        }

        static BcJunctionField.Esper EquippedEsper(BattleUnitData u)
        {
            int stone = u?.GetOwnedCharacterData()?.MagicStoneId ?? 0;
            return stone > 0 ? BcJunctionField.EsperInfo(stone) : null;
        }

        // the target of `act` whose parameters these are
        static BattleUnitData UnitOf(BcJunctionActs.Act act, CharacterParameterBase p) =>
            p == null ? null : act.Targets.FirstOrDefault(t => t?.BattleUnitDataInfo?.Parameter?.Pointer == p.Pointer);

        // Null Freeze / Null Sleep: a Frozen or sleeping holder can't be hit by anything, good or bad
        internal static bool Untouchable(BattleUnitData t) => t != null &&
            (BcJunction.HasStatus(t, ConditionType.Freeze) && Has(t, "null_freeze") ||
             BcJunction.HasStatus(t, ConditionType.Sleep) && Has(t, "null_sleep"));

        // Nihopalaoa's other half: what the item cures, it gives; what it revives, it fells
        static void Nihopalaoa(BcJunctionActs.Act act, List<BcJunctionActs.Landed> units)
        {
            if (act.Command?.Id != BcJunctionFormulas.ItemsCommand || !Has(act.Attacker, "nihopalaoa")) return;
            var items = act.Data.itemList;
            int content = items != null && items.Count > 0 ? items[0]?.ContentId ?? 0 : 0;
            if (!BcJunctionData.CureItems.TryGetValue(content, out int touches)) return;
            var cc = BattlePlugManager.Instance()?.BattleConditionController;
            foreach (var l in units.Where(l => l.Targeted))
            {
                var p = l.Unit.BattleUnitDataInfo?.Parameter;
                if (p == null) continue;
                for (int s = 0; s < 16; s++)
                {
                    if ((touches & 1 << s) == 0) continue;
                    var type = BcJunction.ConditionOf(s);
                    if (type == ConditionType.Non) continue;
                    if (type == ConditionType.UnableFight)
                    {
                        if (l.Before.Contains(type) || !PrKit.Ff6.StatusChanges.Immune(p, type)) BcJunctionActs.ChangeHp(l.Unit, -p.CurrentHP);
                    }
                    else if (BcJunction.Alive(l.Unit) && !BcJunction.HasStatus(l.Unit, type) &&
                             (l.Before.Contains(type) || !PrKit.Ff6.StatusChanges.Immune(p, type)))
                        cc?.InterruptAddCondition(l.Unit, type);
                }
            }
        }

        // --- Faith: a spell between holders is sure to hit -----------------------------------------------------

        // The game hits with a spell or a status when rand(0-99) < (128 - magic evasion) x 2 x accuracy / 256
        // (CalcExecuteFF6.MagicExecution, AddConditionExection), so an evasion far below 0 always hits.
        internal const int NeverEvades = -100000;

        public static void MBlock_Postfix(CharacterParameterBase __instance, ref int __result)
        {
            var act = BcJunctionActs.Current;
            if (act != null && BcJunction.Used("art_license") && Licensed(act)) { __result = NeverEvades; return; }
            if (!BcJunction.Used("faith") || BcJunctionDamage.Current?.Physical == true) return;
            if (act?.Ability == null || PhysicalAbility(act.Ability)) return;
            var target = UnitOf(act, __instance);
            if (target != null && (BcJunction.Has(act.Attacker, "faith") || BcJunction.Has(target, "faith"))) { __result = NeverEvades; Faiths++; }
        }

        // --- Barehanded ---------------------------------------------------------------------------------------

        public static void Arm_Postfix(PlayerCharacterParameter __instance, ref int __result)
        {
            if (!BcJunction.Used("barehanded") || __instance == null) return;
            try
            {
                var bm = BattlePlugManager.Instance();
                if (bm == null || !bm.IsBattle()) return;
                foreach (var u in BcJunction.Party())
                {
                    var oc = u.GetOwnedCharacterData();
                    var p = u.BattleUnitDataInfo?.Parameter;
                    if (oc == null || (p?.Pointer != __instance.Pointer && oc.Parameter?.Pointer != __instance.Pointer)) continue;
                    if (!EmptyHands(oc) || !BcJunction.Has(u, "barehanded")) return;
                    int lv = BcJunctionStats.Level(u);
                    __result = Math.Min(255, 5 * lv + __result);
                    return;
                }
            }
            catch (Exception e) { Hooks.WarnOnce("bc-junction-barehanded", e); }
        }

        static bool EmptyHands(Last.Data.User.OwnedCharacterData oc)
        {
            var eq = oc.EquipmentData;
            if (eq == null) return true;
            foreach (var kv in eq)
                if ((kv.Key == EquipSlotType.Slot1 || kv.Key == EquipSlotType.Slot2) && kv.Value != null && kv.Value.ContentId > 0 && !IsEmptySlotItem(kv.Value.ContentId))
                    return false;
            return true;
        }

        // the PR's "nothing equipped" rows (tools/port.py PR_EMPTY_SLOT: 93 for the hands)
        static bool IsEmptySlotItem(int contentId) => contentId == EmptyHandContent;
        internal static int EmptyHandContent = 93;

        // --- Esper Defense ------------------------------------------------------------------------------------

        static void EsperDefense(Calc c, Dictionary<int, int> responses)
        {
            var t = c.Target;
            if (t == null || c.Heal || !BcJunction.IsPlayer(t) || !Has(t, "esper_defense")) return;
            var oc = t.GetOwnedCharacterData();
            var e = oc != null && oc.MagicStoneId > 0 ? BcJunctionField.EsperInfo(oc.MagicStoneId) : null;
            if (e == null) return;
            foreach (int attr in e.Elements)
                if (c.Elements.Contains(attr)) { responses[attr] = BcJunctionDamage.Null; c.Fired.Add($"esper_defense {attr}"); }
        }

        // Esper Defense: a foe-aimed (or status-lifting) summon's statuses can't touch the holder (BC clears them from
        // its vulnerability masks): those conditions read as resisted (1) while in battle
        internal static int Protections;

        public static void Protect_Postfix(PlayerCharacterParameter __instance, ref Il2CppSystem.Collections.Generic.Dictionary<int, int> __result)
        {
            if (__instance == null || !BcJunction.Used("esper_defense") || !BcJunction.On) return;
            try
            {
                var bm = BattlePlugManager.Instance();
                if (bm == null || !bm.IsBattle()) return;
                foreach (var u in BcJunction.Party())
                {
                    var oc = u.GetOwnedCharacterData();
                    if (oc == null || (u.BattleUnitDataInfo?.Parameter?.Pointer != __instance.Pointer && oc.Parameter?.Pointer != __instance.Pointer)) continue;
                    if (oc.MagicStoneId <= 0 || !BcJunction.HasRaw(u, "esper_defense")) return;
                    var e = BcJunctionField.EsperInfo(oc.MagicStoneId);
                    if (e == null || !(e.Foe || e.Lift) || e.Protect.Length == 0) return;
                    var m = new Il2CppSystem.Collections.Generic.Dictionary<int, int>();
                    if (__result != null) foreach (var kv in __result) m[kv.Key] = kv.Value;
                    foreach (int c in e.Protect) if (!m.ContainsKey(c)) m[c] = 1;
                    __result = m;
                    Protections++;
                    return;
                }
            }
            catch (Exception ex) { Hooks.WarnOnce("bc-junction-esper-protect", ex); }
        }

        // the start statuses (BcJunctionStart calls it for each party member)
        internal static void EsperDefenseStart(BattleUnitData u)
        {
            if (!BcJunction.IsPlayer(u) || !Has(u, "esper_defense")) return;
            var oc = u.GetOwnedCharacterData();
            var e = oc != null && oc.MagicStoneId > 0 ? BcJunctionField.EsperInfo(oc.MagicStoneId) : null;
            if (e == null || e.Foe || e.Lift) return;
            var cc = BattlePlugManager.Instance()?.BattleConditionController;
            foreach (int s in e.Statuses)
            {
                if (s == 29) continue;                      // never Hide (BC forces it off)
                var t = BcJunction.ConditionOf(s);
                if (t != ConditionType.Non && !BcJunction.HasStatus(u, t)) cc?.InterruptAddCondition(u, t);
            }
        }

        // --- Blood Mage / Gold Mage ---------------------------------------------------------------------------

        static int MaxMp(BattleUnitData u) => Has(u, "blood_mage") || Has(u, "gold_mage") ? 999 : -1;

        static int MageMp(BattleUnitData u)
        {
            if (Has(u, "blood_mage")) return BcJunctionMath.BloodMageMp(u.BattleUnitDataInfo?.Parameter?.CurrentHP ?? 0);
            if (Has(u, "gold_mage")) return BcJunctionMath.GoldMageMp(Last.Management.UserDataManager.Instance()?.OwendGil ?? 0);
            return -1;
        }

        static readonly Dictionary<IntPtr, int> mageMp = new Dictionary<IntPtr, int>();

        internal static void SyncMages()
        {
            if (!BcJunction.Used("blood_mage") && !BcJunction.Used("gold_mage")) return;
            foreach (var u in BcJunction.Party().Concat(BcJunction.Enemies()))
            {
                int mp = MageMp(u);
                var p = u.BattleUnitDataInfo?.Parameter;
                if (mp < 0 || p == null) continue;
                var own = u.GetOwnedCharacterData();
                if (own != null && !ownMp.ContainsKey(own.characterStatusId)) ownMp[own.characterStatusId] = (own, p.CurrentMP);
                if (p.CurrentMP != mp) p.CurrentMP = mp;
            }
        }

        // the MP a mage came in with: the battle's (its HP or the party's gil) isn't its own to keep
        static readonly Dictionary<int, (Last.Data.User.OwnedCharacterData Who, int Mp)> ownMp = new Dictionary<int, (Last.Data.User.OwnedCharacterData, int)>();

        static void RestoreMages()
        {
            foreach (var (who, mp) in ownMp.Values)
                try { if (who?.Parameter != null) who.Parameter.CurrentMP = mp; }
                catch (Exception e) { Hooks.WarnOnce("bc-junction-mage-restore", e); }
            ownMp.Clear();
        }

        static void MagesBefore(BcJunctionActs.Act act)
        {
            var a = act.Attacker;
            if (a == null) return;
            SyncMages();
            var p = a.BattleUnitDataInfo?.Parameter;
            if (p != null && MageMp(a) >= 0) mageMp[a.Pointer] = p.CurrentMP;
        }

        static void MagesAfter(BcJunctionActs.Act act, List<BcJunctionActs.Landed> units)
        {
            var a = act.Attacker;
            if (a == null || !mageMp.TryGetValue(a.Pointer, out int before)) return;
            mageMp.Remove(a.Pointer);
            var p = a.BattleUnitDataInfo?.Parameter;
            if (p == null) return;
            int spent = before - p.CurrentMP;
            if (spent <= 0) return;
            if (Has(a, "blood_mage")) p.CurrentHP = Math.Max(0, p.CurrentHP - BcJunctionMath.BloodMageCost(spent));
            else if (Has(a, "gold_mage")) new Last.Management.OwnedItemClient().RemoveGil(Math.Min(BcJunctionMath.GoldMageCost(spent), Last.Management.UserDataManager.Instance()?.OwendGil ?? 0));
            SyncMages();
        }

        // --- Potent Venom, Maintenance ------------------------------------------------------------------------

        static readonly HashSet<IntPtr> venomImmune = new HashSet<IntPtr>();   // the act's targets immune to its Poison

        static void OnStatusAttempt(PrKit.Ff6.StatusAttempt attempt)
        {
            if (attempt.Outcome != PrKit.Ff6.StatusOutcome.Resisted || attempt.Condition == null || attempt.Target == null || BcJunctionActs.Current == null) return;
            if (attempt.Condition.ConditionType == (int)ConditionType.Poison) venomImmune.Add(attempt.Target.Pointer);
            if (Licensed(BcJunctionActs.Current)) sketchImmune.Add((attempt.Target.Pointer, (ConditionType)attempt.Condition.ConditionType));
        }

        // --- Art License on the monster being sketched (C2/2C22, C2/4527): its attack uses the higher level and Magic
        // of the two (the kit's SketchDamageInputs), can't be dodged, and its statuses get past immunities
        static readonly HashSet<(IntPtr, ConditionType)> sketchImmune = new HashSet<(IntPtr, ConditionType)>();
        internal static int Licenses;

        internal static bool Licensed(BcJunctionActs.Act act) => act?.Data?.UseActAbilityType == BattleActData.ActAbilityType.Sketch &&
            BcJunction.Used("art_license") && act.Targets.Any(t => t != null && !BcJunction.IsPlayer(t) && BcJunction.Has(t, "art_license"));

        static void SketchStatuses(BcJunctionActs.Act act, List<BcJunctionActs.Landed> units)
        {
            if (sketchImmune.Count == 0) return;
            var cc = BattlePlugManager.Instance()?.BattleConditionController;
            foreach (var l in units)
                if (l.Unit.BattleUnitDataInfo?.Parameter is { } p && BcJunction.Alive(l.Unit))
                    foreach (var (who, status) in sketchImmune)
                        if (who == p.Pointer && !BcJunction.HasStatus(l.Unit, status)) { cc?.InterruptAddCondition(l.Unit, status); Licenses++; }
        }

        // Ogre Nix breaks when a roll of 0-99 isn't above the chance for the last digit of its wielder's HP
        // (BattleActExectionSerial.UseFiexdWeapon, UseBrokenWeaponPercentTable by HP % 10): below 0 no roll breaks it
        static readonly Dictionary<int, int> breakChances = new Dictionary<int, int>();
        internal static bool WeaponSpared => breakChances.Count > 0;

        static void SpareWeapon(bool spare)
        {
            if (spare == WeaponSpared) return;
            var type = typeof(Serial.FF6.Battle.BattleActExectionSerial);
            PrKit.Ff6.ItemTables.InitClass(type);
            var table = AccessTools.Property(type, "UseBrokenWeaponPercentTable")?.GetValue(null) as Il2CppSystem.Collections.Generic.Dictionary<int, int>;
            if (table == null) return;
            if (spare)
            {
                foreach (var kv in table) breakChances[kv.Key] = kv.Value;
                foreach (int digit in breakChances.Keys) table[digit] = -1;
                return;
            }
            foreach (var (digit, chance) in breakChances) table[digit] = chance;
            breakChances.Clear();
        }

        static int gilBefore;
        static int Gil() => Last.Management.UserDataManager.Instance()?.OwendGil ?? 0;
        internal static int Venoms, GilKept;

        static void VenomAndMaintenance(BcJunctionActs.Act act, List<BcJunctionActs.Landed> units)
        {
            var a = act.Attacker;
            if (a == null) return;
            if (venomImmune.Count > 0 && Has(a, "potent_venom"))
            {
                var cc = BattlePlugManager.Instance()?.BattleConditionController;
                foreach (var l in units.Where(l => l.Unit.BattleUnitDataInfo?.Parameter is { } p && venomImmune.Contains(p.Pointer)))
                    if (BcJunction.Alive(l.Unit) && !BcJunction.HasStatus(l.Unit, ConditionType.Poison) && BcJunction.Rng.Next(2) == 0)
                    { cc?.InterruptAddCondition(l.Unit, ConditionType.Poison); Venoms++; }
            }
            int lost = gilBefore - Gil();
            if (lost > 0 && !BcJunction.IsPlayer(a) && BcJunction.Used("maintenance") &&
                units.Any(l => l.Targeted && BcJunction.IsPlayer(l.Unit) && BcJunction.Has(l.Unit, "maintenance")))
            {
                new Last.Management.OwnedItemClient().AddGil(lost);
                GilKept += lost;
                Kit.Info($"{BcJunction.Tag} Maintenance: {lost} gil a monster took came back");
            }
        }

        // --- Esper Attack's status rider (C2/0B8E): 25% a target hit by the holder gets its esper's statuses (a
        // status-lifting esper's: loses them); immunities apply (the game's own add)
        internal static int Riders;

        static void EsperRider(BcJunctionActs.Act act, List<BcJunctionActs.Landed> units)
        {
            var a = act.Attacker;
            if (a == null || !BcJunction.IsPlayer(a) || !Has(a, "esper_attack")) return;
            var oc = a.GetOwnedCharacterData();
            var e = oc != null && oc.MagicStoneId > 0 ? BcJunctionField.EsperInfo(oc.MagicStoneId) : null;
            if (e == null || act.Calcs.Count == 0) return;                      // an act without power: no rider
            if (e.Drains)
                BcJunctionActs.ChangeHp(a, units.Where(l => l.Targeted && l.Unit.Pointer != a.Pointer).Sum(l => l.Damage));
            if (e.Statuses.Length == 0) return;
            var cc = BattlePlugManager.Instance()?.BattleConditionController;
            foreach (var l in units.Where(l => l.Targeted && !l.Missed && BcJunction.Alive(l.Unit)))
            {
                if (BcJunction.Rng.Next(4) != 0) continue;
                foreach (int s in e.Statuses)
                {
                    var t = BcJunction.ConditionOf(s);
                    if (t == ConditionType.Non || t == ConditionType.Hide) continue;
                    if (e.Lift) { if (t != ConditionType.UnableFight && BcJunction.HasStatus(l.Unit, t)) cc?.InterruptRemoveCondition(l.Unit, t); continue; }
                    if (BcJunction.HasStatus(l.Unit, t) || PrKit.Ff6.StatusChanges.Immune(l.Unit.BattleUnitDataInfo?.Parameter, t)) continue;
                    if (t == ConditionType.UnableFight) BcJunctionActs.ChangeHp(l.Unit, -l.Unit.BattleUnitDataInfo.Parameter.CurrentHP);
                    else cc?.InterruptAddCondition(l.Unit, t);
                }
                Riders++;
            }
        }

        // --- Sneeze Guard, Innate Runic ------------------------------------------------------------------------

        internal static int Guarded, Stances;

        static void SneezeGuard(BcJunctionActs.Act act)
        {
            var a = act.Attacker;
            if (a == null || act.Ability == null || !BcJunction.Used("sneeze_guard") || !PrKit.Ff6.BattleFunctions.Of(act.Ability).Removes) return;
            var keep = act.Targets.Where(t => BcJunction.SameSide(a, t) || !BcJunction.Has(t, "sneeze_guard")).ToList();
            if (keep.Count == act.Targets.Count) return;
            if (keep.Count == 0)
            {
                var others = (BcJunction.IsPlayer(a) ? BcJunction.Enemies() : BcJunction.Party())
                    .Where(u => BcJunction.Alive(u) && !BcJunction.Has(u, "sneeze_guard")).ToList();
                if (others.Count == 0) return;                                  // a side of guards only: the game's own
                keep.Add(others[BcJunction.Rng.Next(others.Count)]);
            }
            var arr = new Il2CppInterop.Runtime.InteropTypes.Arrays.Il2CppReferenceArray<BattleUnitData>(keep.Count);
            for (int i = 0; i < keep.Count; i++) arr[i] = keep[i];
            act.Data.TargetUnitDatas = arr;
            act.Targets.Clear();
            act.Targets.AddRange(keep);
            Guarded++;
        }

        internal static void InnateRunic(BattleUnitData u)
        {
            if (u == null || !BcJunction.Used("innate_runic") || !BcJunction.Alive(u) || BcJunction.HasStatus(u, ConditionType.MagicSealSword)) return;
            if (!BcJunction.HasRaw(u, "innate_runic")) return;
            BattlePlugManager.Instance()?.BattleConditionController?.InterruptAddCondition(u, ConditionType.MagicSealSword);
            Stances++;
        }

        // --- Double Time, Instant Act --------------------------------------------------------------------------

        static readonly HashSet<IntPtr> halfGauge = new HashSet<IntPtr>();

        // per frame: a Double Time holder's gauge, once the game empties it after its turn, restarts half full
        internal static void Update()
        {
            if (halfGauge.Count == 0) return;
            var atb = BcJunctionStart.Atb();
            if (atb == null) { halfGauge.Clear(); return; }
            foreach (var u in BcJunction.Party().Concat(BcJunction.Enemies()))
            {
                if (!halfGauge.Contains(u.Pointer)) continue;
                float g = BcJunctionStart.Gauge(u);
                if (g >= 0 && g < 50)
                {
                    atb.ChangeATBGaugeByUnitData(u, 50f);
                    halfGauge.Remove(u.Pointer);
                    HalfGauges++;
                }
            }
        }

        public static void Chant_Postfix(BattleActData battleActData, ref float __result)
        {
            if (__result <= 0 || battleActData == null || !BcJunction.On) return;
            var a = battleActData.AttackUnitData;
            if (a == null) return;
            var ab = battleActData.abilityList != null && battleActData.abilityList.Count > 0 ? battleActData.abilityList[0] : null;
            bool jump = ab != null && (ab.TypeId == 15 || ab.TypeId == 16);
            if (Has(a, "instant_act") || (jump && Has(a, "highwind")))
            {
                __result = 0f;
                Waits++;
            }
        }
    }

    // content flag 5 = ignore defense (BNW's formula probe; as T-Edition's TedDamage.IgnoresDefense)
    static class TEditionLike
    {
        static readonly Dictionary<int, bool> cache = new Dictionary<int, bool>();

        internal static bool IgnoresDefense(Ability a)
        {
            if (a == null || a.ContentFlagGroupId == 0) return false;
            lock (cache)
            {
                if (cache.TryGetValue(a.ContentFlagGroupId, out bool known)) return known;
                bool found = false;
                var list = Master.All<ContentFlagGroup>();
                if (list != null)
                    foreach (var kv in list)
                        if (kv.Value != null && kv.Value.GroupId == a.ContentFlagGroupId && kv.Value.ContentFlagId == 5) { found = true; break; }
                return cache[a.ContentFlagGroupId] = found;
            }
        }
    }
}
