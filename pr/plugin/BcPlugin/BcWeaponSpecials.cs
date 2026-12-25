using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text.Json;
using HarmonyLib;
using Last.Battle;
using Last.Data.User;
using PrKit;

namespace BeyondChaos.PR
{
    // Weapon special actions BC gives a weapon that had none (itemrandomizer.mutate_special_action, byte 27's high
    // nibble) where the PR decides them by weapon id in code and no list says so (bc_battle.json items.special, both ids):
    //   atma         Atma Weapon's damage (CalcExecuteFF6.PhysicalExecution's isEquipmentUltimaWeapon; the PR tests
    //                its constant UltimaWeaponId 30): set for a strike with one of BC's
    //   valiant      Valiant Knife's (isValiantKnife): the same
    //   fragile      Ogre Nix's chance to break (BattleActExectionSerial.UseBrokenWeaponPercentTable, by weapon id)
    // The three lists (criticals that spend MP, hits that heal, weapons that may break) are item tables: BcItemEffects.
    static class BcWeaponSpecials
    {
        const int OgreNix = 25;
        static int stamp = -1;
        static readonly Dictionary<string, List<(int Weapon, int Content)>> special = new Dictionary<string, List<(int, int)>>();
        static readonly HashSet<int> atma = new HashSet<int>(), valiant = new HashSet<int>();   // content ids
        internal static int Strikes;

        internal static void Patch(Harmony h)
        {
            var m = AccessTools.Method(typeof(CalcExecuteFF6), "PhysicalExecution");
            if (m == null) { Kit.Warn("[bc] weapon specials: CalcExecuteFF6.PhysicalExecution not found: Atma/Valiant stay the game's"); return; }
            h.Patch(m, prefix: new HarmonyMethod(typeof(BcWeaponSpecials), nameof(Physical_Prefix)));
            Kit.Info("[bc] weapon specials: hooked");
        }

        static void Load()
        {
            BcBattleData.Refresh();
            if (stamp == BcBattleData.Stamp) return;
            stamp = BcBattleData.Stamp;
            special.Clear(); atma.Clear(); valiant.Clear();
            var it = BcBattleData.Section("items");
            if (it.ValueKind == JsonValueKind.Object && it.TryGetProperty("special", out var sp) && sp.ValueKind == JsonValueKind.Object)
                foreach (var p in sp.EnumerateObject())
                    special[p.Name] = p.Value.EnumerateArray().Select(x => (x.Int("weapon", 0), x.Int("content", 0))).ToList();
            if (special.TryGetValue("atma", out var a)) foreach (var x in a) atma.Add(x.Content);
            if (special.TryGetValue("valiant", out var v)) foreach (var x in v) valiant.Add(x.Content);
            FragileChances(Of("fragile"));
        }

        static List<(int Weapon, int Content)> Of(string kind) =>
            Plugin.BcMode && BcSeeds.Active != null && special.TryGetValue(kind, out var l) ? l : new List<(int, int)>();

        // a fragile weapon of BC's breaks as often as Ogre Nix
        static void FragileChances(List<(int Weapon, int Content)> add)
        {
            try
            {
                PrKit.Ff6.ItemTables.InitClass(typeof(Serial.FF6.Battle.BattleActExectionSerial));
                var prop = typeof(Serial.FF6.Battle.BattleActExectionSerial).GetProperty("UseBrokenWeaponPercentTable",
                    BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static);
                var table = prop?.GetValue(null) as Il2CppSystem.Collections.Generic.Dictionary<int, int>;
                if (table == null || add.Count == 0) return;
                int key = table.ContainsKey(OgreNix) ? OgreNix : -1;
                if (key < 0) { foreach (var kv in table) { key = kv.Key; break; } }
                if (key < 0 || !table.ContainsKey(key)) return;
                bool weaponIds = table.ContainsKey(OgreNix);
                foreach (var (w, c) in add)
                {
                    int id = weaponIds ? w : c;
                    if (!table.ContainsKey(id)) table[id] = table[key];
                }
            }
            catch (Exception e) { Hooks.WarnOnce("bc-weapon-specials-fragile", e); }
        }

        // each frame (BcBattle.Update): the weapons follow the active seed
        internal static void Update()
        {
            try { Load(); }
            catch (Exception e) { Hooks.WarnOnce("bc-weapon-specials", e); }
        }

        // a strike by someone with one of BC's Atma / Valiant weapons: the act's item, else the weapons equipped (the
        // PR's own flag is "is equipped with" Atma Weapon)
        public static void Physical_Prefix(OwnedCharacterData userCharacterData, OwnedItemData item, ref bool isEquipmentUltimaWeapon, ref bool isValiantKnife)
        {
            if ((atma.Count == 0 && valiant.Count == 0) || !Plugin.BcMode || BcSeeds.Active == null) return;
            try
            {
                var held = new List<int>();
                if (item != null) held.Add(item.ContentId);
                else held.AddRange(BcItems.Worn(userCharacterData));
                if (!isEquipmentUltimaWeapon && held.Any(atma.Contains)) { isEquipmentUltimaWeapon = true; Strikes++; }
                if (!isValiantKnife && held.Any(valiant.Contains)) { isValiantKnife = true; Strikes++; }
            }
            catch (Exception e) { Hooks.WarnOnce("bc-weapon-specials-strike", e); }
        }
    }
}
