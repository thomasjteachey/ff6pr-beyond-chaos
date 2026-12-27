using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using HarmonyLib;
using Last.Data.User;
using PrKit;
using PrKit.Ff6;

namespace BeyondChaos.PR
{
    // The item effects the game decides by an item's id, on the items BC gave them to (bc_battle.json "items",
    // tools/bc_items.py; all of it the kit's code, this is the seed's data):
    //   tables      ItemTables: Sprint Shoes, Tintinabar, Relic Ring, Economizer, Genji Glove, MP criticals ...
    //   effects     SnesItemEffects: "Random evade", "Low HP Reflect" and "Uses more MP", which the game has nowhere
    //   twins       BattleItemCasts: the Tools and scrolls that also cast a spell from the Item list
    //   encounters  the relics that halve or stop random battles, for BcEncounters' counter: with BC's encounter rules
    //               the game's own two tests must stay quiet (`dearestmolulu` makes the Moogle Charm's row a battle a
    //               step, and the game's test would stop it)
    // and the gear that teaches spells: EquipmentSpellLearning reads the seed's learning rows (the game asks its own
    // list of items). A character's innate relic (`mementomori`) counts everywhere, worn or not.
    static class BcItemEffects
    {
        const float RetrySeconds = 3;
        static readonly string[] EncounterEffects = { "half_encounters", "no_encounters" };
        static Harmony harmony;
        static int stamp = -1;
        static float next;
        static Dictionary<int, int> twins = new Dictionary<int, int>();
        internal static int[] HalfEncounters = Array.Empty<int>(), NoEncounters = Array.Empty<int>();
        internal static IReadOnlyDictionary<int, int> Twins => twins;
        internal static List<ItemTable> Claimed { get; private set; } = new List<ItemTable>();

        static bool Playing => Plugin.BcMode && BcSeeds.Active != null;

        internal static void Patch(Harmony h)
        {
            harmony = h;
            BattleItemCasts.Apply(h, () => Playing ? twins : null);
            EquipmentSpellLearning.Apply(h, () => Playing, BcMementoMori.ContentsOf);
            SnesItemEffects.Apply(h);
            SnesItemEffects.Innate = BcMementoMori.ContentsOf;
        }

        static int[] Ids(JsonElement e, string key) =>
            e.ValueKind == JsonValueKind.Object && e.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.Array
                ? v.EnumerateArray().Select(x => x.GetInt32()).ToArray() : Array.Empty<int>();

        // each frame: the claims follow the active seed (none without one: the game's own items)
        internal static void Update()
        {
            try
            {
                BcBattleData.Refresh();
                if (stamp != BcBattleData.Stamp)
                {
                    stamp = BcBattleData.Stamp;
                    Load(BcBattleData.Section("items"));
                }
                SnesItemEffects.Update();
                if (UnityEngine.Time.realtimeSinceStartup < next) return;
                next = UnityEngine.Time.realtimeSinceStartup + RetrySeconds;
                ItemTables.Update();
            }
            catch (Exception e) { Hooks.WarnOnce("bc-item-effects", e); }
        }

        static void Load(JsonElement items)
        {
            JsonElement Part(string key) => items.ValueKind == JsonValueKind.Object && items.TryGetProperty(key, out var v) ? v : default;
            twins = Part("twins").ValueKind == JsonValueKind.Object
                ? Part("twins").EnumerateObject().ToDictionary(p => int.Parse(p.Name), p => p.Value.GetInt32()) : new Dictionary<int, int>();
            SnesItemEffects.RandomEvade = Ids(Part("effects"), "random_evade");
            SnesItemEffects.LowHpReflect = Ids(Part("effects"), "low_hp_reflect");
            SnesItemEffects.DearCriticals = Ids(Part("effects"), "dear_criticals");
            HalfEncounters = Ids(Part("encounters"), "half_encounters");
            NoEncounters = Ids(Part("encounters"), "no_encounters");
            var tables = Part("tables").ValueKind == JsonValueKind.Undefined ? new List<ItemTable>() : ItemTables.Read(Part("tables"));
            if (BcEncounters.Rules != null) tables = Quiet(tables);
            Claimed = tables;
            ItemTables.SetInnate(harmony, BcMementoMori.Any ? BcMementoMori.ContentsOf : null);
            ItemTables.Claim(harmony, "BC", tables);
            if (stamp > 0 || tables.Count > 0)
                Kit.Info($"[bc] item effects: {tables.Count} of the game's id lists ({string.Join(", ", tables.Select(t => t.Effect).Distinct())}); "
                    + $"{twins.Count} Tools and scrolls that cast; random evade on {SnesItemEffects.RandomEvade.Length}, low HP Reflect on {SnesItemEffects.LowHpReflect.Length}, dearer MP criticals on {SnesItemEffects.DearCriticals.Length}");
        }

        // BcEncounters answers for the encounter relics: no item keeps the game's own tests of them
        static List<ItemTable> Quiet(List<ItemTable> tables)
        {
            var all = tables.Where(t => !EncounterEffects.Contains(t.Effect)).ToList();
            foreach (var (effect, member, item) in new[] { ("half_encounters", "EncountDownItemId", new ItemRef(126, 322, "Charm Bangle")),
                                                           ("no_encounters", "NonEncountItemId", new ItemRef(125, 321, "Moogle Charm")) })
                all.Add(new ItemTable("Serial.FF6.Management.SpcialFlagData", member, ItemTableKind.Id, null, new[] { item }, Array.Empty<ItemRef>()) { Effect = effect });
            return all;
        }

        // whether anyone in the party has one of these items, worn or innate
        internal static bool PartyHas(int[] items)
        {
            if (items.Length == 0) return false;
            var party = Last.Management.UserDataManager.Instance()?.GetPartyMemberData();
            if (party == null) return false;
            foreach (var c in party)
                if (c != null && BcItems.Worn(c).Any(items.Contains)) return true;
            return false;
        }
    }
}
