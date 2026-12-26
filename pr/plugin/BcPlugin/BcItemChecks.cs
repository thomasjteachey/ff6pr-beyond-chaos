using System;
using System.Collections.Generic;
using System.Linq;
using Last.Battle;
using Last.Data.Master;
using Last.Data.User;
using Last.Defaine;
using Last.Management;
using PrKit;
using PrKit.Ff6;

namespace BeyondChaos.PR
{
    // In-game checks of the item workstream (selftest bc.items.*: the field ones; bcselftest effects: the battle ones),
    // each on test data of its own where a seed can't be counted on to have the item.
    static class BcItemChecks
    {
        const int InterceptorId = 52, FloatId = 17, ArmorContents = 196;

        static OwnedCharacterData Leader => UserDataManager.Instance()?.GetPartyMemberData() is { Count: > 0 } party ? party[0] : null;

        [SelfTest("bc.items.tables", Needs = "seed", Doc = "every one of the game's id lists the seed changes holds the seed's items (kit ItemTables)")]
        static IEnumerable<TestStep> Tables(TestContext t)
        {
            yield return t.Until(() => BcItemEffects.Claimed.Count == 0 || BcItemEffects.Claimed.All(x => ItemTables.State("BC", x) != ItemTableState.Pending), 30, "the claims settled");
            var bad = BcItemEffects.Claimed.Where(x => ItemTables.State("BC", x) is not (ItemTableState.Remapped or ItemTableState.Unchanged or ItemTableState.Reader)).ToList();
            foreach (var line in ItemTables.Report()) t.Note(line);
            t.Check(bad.Count == 0, bad.Count == 0 ? $"{BcItemEffects.Claimed.Count} lists hold the seed's items"
                : "not the seed's: " + string.Join(", ", bad.Select(x => $"{x.Name} {ItemTableState.Name(ItemTables.State("BC", x))}")));
        }

        static List<int> Conditions(OwnedCharacterData c)
        {
            var ids = new List<int>();
            var list = c?.Parameter?.CurrentConditionList;
            if (list != null) foreach (var x in list) if (x != null) ids.Add(x.Id);
            return ids;
        }

        static OwnedItemData Give(int content)
        {
            var users = UserDataManager.Instance();
            if (users.SearchOwnedItem(content) == null) new OwnedItemClient().AddOwnedItem(content, 1);
            return users.SearchOwnedItem(content);
        }

        static void Wear(OwnedCharacterData c, EquipSlotType slot, OwnedItemData item)
        {
            new OwnedCharacterClient().SetEquip(c.Id, slot, item, false, false);
            c.UpdateEquipParameter();
        }

        // `b`'s Allergic Dog: on the SNES gear that floats its wearer overwrites the status byte Interceptor is in
        // (C3/91C4). The remaster keeps each status as a row of a list, and worn ones in a list of their own.
        [SelfTest("bc.items.dog", Needs = "field", Doc = "a relic that floats its wearer leaves Interceptor's status alone")]
        static IEnumerable<TestStep> Dog(TestContext t)
        {
            var who = Leader;
            var groups = new HashSet<int>();
            foreach (var g in MasterManager.Instance.GetList<ConditionGroup>().Values) if (g?.ConditionId == FloatId) groups.Add(g.GroupId);
            Armor relic = null;
            foreach (var a in MasterManager.Instance.GetList<Armor>().Values) if (a != null && groups.Contains(a.WearConditionGroupId)) { relic = a; break; }
            var dog = MasterManager.Instance.GetData<Condition>(InterceptorId);
            t.Check(who != null && relic != null && dog != null, $"someone, a relic that floats ({relic?.Id}) and the status");
            if (who == null || relic == null || dog == null) yield break;
            bool had = Conditions(who).Contains(InterceptorId);
            if (!had) who.Parameter.CurrentConditionList.Add(dog);
            var slot = EquipSlotType.Slot5;
            var was = who.EquipmentData.ContainsKey(slot) ? who.EquipmentData[slot] : null;
            Wear(who, slot, Give(relic.Id + ArmorContents));
            yield return t.Wait(0.5);
            var worn = Conditions(who);
            var gear = who.Parameter.GetEquipmentConfirmedConditionList();
            bool floats = false;
            if (gear != null) foreach (var x in gear) if (x?.Id == FloatId) floats = true;
            t.Check(floats, $"{who.Name} floats with armor {relic.Id}");
            t.Check(worn.Contains(InterceptorId), "Interceptor stays while it is worn: " + string.Join(",", worn));
            if (was != null)     // an empty slot has the game's "nothing" item
            {
                Wear(who, slot, was);
                yield return t.Wait(0.5);
                t.Check(Conditions(who).Contains(InterceptorId), "and after it is taken off");
            }
            if (!had) who.Parameter.CurrentConditionList.Remove(dog);
        }

        // `equipanything`: a hand's list with a helmet nobody but its own wearers may wear, for the leader
        [SelfTest("bc.items.hands", Needs = "field", Doc = "with equipanything a hand's list offers armor and other people's gear")]
        static IEnumerable<TestStep> Hands(TestContext t)
        {
            var who = Leader;
            foreach (var a in MasterManager.Instance.GetList<Armor>().Values)
                if (a != null && a.Id is > 1 and < 90) { Give(a.Id + ArmorContents); if (a.Id > 60) break; }
            int Listed()
            {
                var all = UserDataManager.Instance().GetOwnedItemsClone();
                var list = ItemFilters.GetEquipItems(all.Cast<Il2CppSystem.Collections.Generic.IEnumerable<OwnedItemData>>(), EquipSlotType.Slot2, who);
                return list == null ? 0 : new Il2CppSystem.Collections.Generic.List<OwnedItemData>(list).Count;
            }
            bool on = BcCodes.On("equipanything");
            int before = Listed();
            BcEquipAnything.TestOn = true;
            BcEquipAnything.Update();
            int with = Listed();
            BcEquipAnything.TestOn = false;
            BcEquipAnything.Update();
            t.Check(on ? with == before : with > before, $"{who.Name}'s second hand: {before} items, {with} with the code{(on ? " (the seed has it)" : "")}");
            yield break;
        }
    }

    [SelfTestProvider]
    static class BcItemEffectTests
    {
        const int ReflectId = 24;
        static float began;
        static int[] evade, reflect, dear;

        static void Save() { evade = SnesItemEffects.RandomEvade; reflect = SnesItemEffects.LowHpReflect; dear = SnesItemEffects.DearCriticals; }

        static void Restore() { SnesItemEffects.RandomEvade = evade; SnesItemEffects.LowHpReflect = reflect; SnesItemEffects.DearCriticals = dear; }

        static bool Has(BattleUnitData unit, int condition)
        {
            var list = unit?.BattleUnitDataInfo?.Parameter?.CurrentConditionList;
            if (list != null) foreach (var c in list) if (c?.Id == condition) return true;
            return false;
        }

        static int Weapon(OwnedCharacterData c, EquipSlotType slot) =>
            c?.EquipmentData != null && c.EquipmentData.ContainsKey(slot) && c.EquipmentData[slot]?.Weapon != null ? c.EquipmentData[slot].ContentId : 0;

        static string Names(IEnumerable<int> contents) =>
            string.Join(", ", contents.Select(c => $"{c} {GameText.Get(Master.Get<Content>(c)?.MesIdName) ?? "?"}"));

        // what the seed's items do, for a batch to read and a person to check
        static string State()
        {
            var lines = new List<string> {
                $"items: {BcItemEffects.Claimed.Count} lists claimed",
                $"cast from the Item list [{Names(BcItemEffects.Twins.Keys)}]",
                $"evade at random [{Names(SnesItemEffects.RandomEvade ?? Array.Empty<int>())}]",
                $"Reflect at Near Fatal [{Names(SnesItemEffects.LowHpReflect ?? Array.Empty<int>())}]",
                $"28-35 MP criticals [{Names(SnesItemEffects.DearCriticals ?? Array.Empty<int>())}]",
                $"half encounters [{Names(BcItemEffects.HalfEncounters)}] {BcItemEffects.PartyHas(BcItemEffects.HalfEncounters)}",
                $"no encounters [{Names(BcItemEffects.NoEncounters)}] {BcItemEffects.PartyHas(BcItemEffects.NoEncounters)}",
            };
            var party = UserDataManager.Instance()?.GetPartyMemberData();
            if (party is { Count: > 0 } && party[0]?.Parameter is { } first) lines.Add($"HP {first.CurrentHP}/{first.ConfirmedMaxHp()}");
            if (party != null)
                foreach (var c in party)
                    if (c != null && BcMementoMori.ContentsOf(c) is { Length: > 0 } relic) lines.Add($"{c.Name}'s innate relic {Names(relic)}");
            if (party is { Count: > 0 } && party[0] != null) lines.Add($"{party[0].Name} wears [{Names(BcItems.Worn(party[0]))}]");
            lines.Add($"the game breaks weapons [{string.Join(" ", Breakable())}]");
            lines.Add($"Status line '{BcMementoLine.Shown}'");
            var battle = BattlePlugManager.Instance();
            if (battle?.IsBattle() == true) lines.Add($"arena {battle.IsColosseumBattle()}, can run {battle.IsBattleEscapable}");
            return string.Join("; ", lines);
        }

        // the game's own list, by weapon id: Ogre Nix (25) alone, as on the SNES
        static IEnumerable<int> Breakable()
        {
            var type = typeof(Serial.FF6.Battle.BattleActExectionSerial);
            ItemTables.InitClass(type);
            var ids = HarmonyLib.AccessTools.Property(type, "UseBrokenWeaponIds")?.GetValue(null) as Il2CppInterop.Runtime.InteropTypes.Arrays.Il2CppStructArray<int>;
            return ids?.ToArray() ?? Array.Empty<int>();
        }

        // the spells each member has learned a part of, from an esper or an item
        static string Learning()
        {
            var party = UserDataManager.Instance()?.GetPartyMemberData();
            var lines = new List<string>();
            if (party != null)
                foreach (var c in party)
                {
                    var part = StartSkills.Entries(c, true, false).Where(x => x.SkillLevel is > 0 and < 100).Select(x => $"ability {x.Ability.Id} {x.SkillLevel}%").ToList();
                    if (part.Count > 0) lines.Add($"{c.Name} learns {string.Join(", ", part)}");
                }
            return lines.Count == 0 ? "bcitems: nobody has learned a part of a spell" : string.Join("; ", lines);
        }

        internal static void Register()
        {
            Harness.Register("bcitems", a =>
            {
                // on the field, for the step healing check (GetPartyMemberData's entries are copies: the HP goes on the character itself)
                if (a.Length > 0 && a[0] == "hurt" && UserDataManager.Instance()?.GetPartyMemberData() is { Count: > 0 } party && party[0] is { } hurt)
                    foreach (var c in UserDataManager.Instance().OwnedCharacterList)
                        if (c?.Id == hurt.Id && c.Parameter != null) c.Parameter.CurrentHP = 1;
                return a.Length > 0 && a[0] == "spells" ? Learning() : State();
            }, "bcitems [hurt | spells]: the seed's item effects, innate relics and the last Status line; in a battle, whether the party can run; hurt: the leader at 1 HP first; spells: what each member has partly learned");
            BcSelfTests.Add("effects: evade at random", () =>
            {
                var who = BcSelfTests.Player(0)?.ownedCharacterData;
                var cid = BcItems.Worn(who).FirstOrDefault(c => c != 0);
                if (who == null || cid == 0) return "FAILED: party member 0 wears nothing";
                Save();
                try
                {
                    SnesItemEffects.RandomEvade = Array.Empty<int>();
                    int hits = who.Parameter.ConfirmedEvasionRate(), magic = who.Parameter.ConfirmedAbilityEvasionRate();
                    SnesItemEffects.RandomEvade = new[] { cid };
                    int hits2 = who.Parameter.ConfirmedEvasionRate(), magic2 = who.Parameter.ConfirmedAbilityEvasionRate();
                    bool ok = hits2 == RelicMath.HalvedHits(hits) && magic2 == RelicMath.HalvedHits(magic) && hits2 > hits;
                    return (ok ? "ok: " : "FAILED: ") + $"{who.Name}'s Evade {hits} -> {hits2}, MBlock {magic} -> {magic2} with item {cid}";
                }
                finally { Restore(); }
            });

            BcSelfTests.Add("effects: MP criticals", () =>
            {
                var who = BcSelfTests.Player(0)?.ownedCharacterData;
                int weapon = Weapon(who, EquipSlotType.Slot1);
                var arm = BattleActData.ArmType.Right;
                if (weapon == 0) { weapon = Weapon(who, EquipSlotType.Slot2); arm = BattleActData.ArmType.Left; }
                if (weapon == 0) return "FAILED: party member 0 has no weapon";
                Save();
                int mp = who.Parameter.CurrentMP, most = who.Parameter.BaseMaxMp;
                who.Parameter.BaseMaxMp = 999;      // more MP than a member's most isn't kept
                try
                {
                    // the hook's own part: the game says yes for 12 MP, the weapon wants 28-35
                    SnesItemEffects.DearCriticals = new[] { weapon };
                    who.Parameter.CurrentMP = 200;
                    int use = 12; bool rich = true;
                    SnesItemEffects.Critical(who, arm, ref use, ref rich);
                    who.Parameter.CurrentMP = 20;
                    int use2 = 12; bool poor = true;
                    SnesItemEffects.Critical(who, arm, ref use2, ref poor);
                    bool ok = rich && use is >= 28 and <= 35 && !poor;
                    return (ok ? "ok: " : "FAILED: ") + $"weapon {weapon}: {use} MP of 200 {rich}, {use2} MP of 20 {poor}";
                }
                finally { who.Parameter.BaseMaxMp = most; who.Parameter.CurrentMP = mp; Restore(); }
            });

            int hp = 0, seen = 0;
            BcSelfTests.Add("effects: Reflect at Near Fatal", () =>
            {
                var unit = BcSelfTests.Player(0);
                bool has = Has(unit, ReflectId);
                if (!has && UnityEngine.Time.realtimeSinceStartup - began < 8) return null;
                return has && SnesItemEffects.Reflected > seen ? $"ok: {unit.ownedCharacterData?.Name} has Reflect at {unit.BattleUnitDataInfo.Parameter.CurrentHP} HP"
                    : $"FAILED: Reflect {has}, cast {SnesItemEffects.Reflected - seen}";
            }, () =>
            {
                began = UnityEngine.Time.realtimeSinceStartup;
                Save();
                seen = SnesItemEffects.Reflected;
                var unit = BcSelfTests.Player(0);
                var cid = BcItems.Worn(unit?.ownedCharacterData).FirstOrDefault(c => c != 0);
                if (cid == 0) throw new InvalidOperationException("party member 0 wears nothing");
                hp = unit.BattleUnitDataInfo.Parameter.CurrentHP;
                SnesItemEffects.LowHpReflect = new[] { cid };
                unit.BattleUnitDataInfo.Parameter.CurrentHP = Math.Max(1, unit.BattleUnitDataInfo.Parameter.ConfirmedMaxHp() / 10);
            }, finish: () =>
            {
                Restore();
                var p = BcSelfTests.Player(0)?.BattleUnitDataInfo?.Parameter;
                if (p != null && hp > 0) p.CurrentHP = hp;
            });
        }
    }
}
