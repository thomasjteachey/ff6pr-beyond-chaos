using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Last.Data.Master;

namespace BeyondChaos.PR
{
    // The seed's numbers for the junction effects, from its cartridge (bc_battle.json "junction"; tools/bc_junction.py
    // triggers), read once a seed:
    //   death_spells  the spells that miss a death-protected target, as PR abilities (Death's Door)
    //   cure_items    {content id: the BC statuses (0-15) it touches}: Auto-Down / Auto-Revivify / Auto-Remedy
    //   hp_growth     max HP gained at each level up (Atma Force's expected HP)
    //   caller_order  the espers (content ids) in the order Caller goes through them
    static class BcJunctionData
    {
        static int stamp = -1;
        static readonly HashSet<int> deathSpells = new HashSet<int>();
        static readonly Dictionary<int, int> cures = new Dictionary<int, int>();
        static int[] growth = Array.Empty<int>(), callerOrder = Array.Empty<int>();

        static void Read()
        {
            BcBattleData.Refresh();
            if (stamp == BcBattleData.Stamp) return;
            stamp = BcBattleData.Stamp;
            deathSpells.Clear();
            cures.Clear();
            var j = BcBattleData.Section("junction");
            foreach (int id in Ints(j, "death_spells")) deathSpells.Add(id);
            growth = Ints(j, "hp_growth");
            callerOrder = Ints(j, "caller_order");
            if (j.ValueKind != JsonValueKind.Object || !j.TryGetProperty("cure_items", out var items) || items.ValueKind != JsonValueKind.Object) return;
            foreach (var p in items.EnumerateObject())
                if (int.TryParse(p.Name, out int content)) cures[content] = Ints(items, p.Name).Aggregate(0, (mask, bit) => mask | 1 << bit);
        }

        internal static int[] Ints(JsonElement e, string key) =>
            e.ValueKind == JsonValueKind.Object && e.TryGetProperty(key, out var a) && a.ValueKind == JsonValueKind.Array
                ? a.EnumerateArray().Select(x => x.GetInt32()).ToArray() : Array.Empty<int>();

        internal static bool DeathSpell(Ability a) { Read(); return a != null && deathSpells.Contains(a.Id); }
        internal static int[] HpGrowth { get { Read(); return growth; } }
        internal static int[] CallerOrder { get { Read(); return callerOrder; } }
        internal static IReadOnlyDictionary<int, int> CureItems { get { Read(); return cures; } }
    }
}
