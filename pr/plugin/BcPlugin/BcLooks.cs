using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text.Json;
using HarmonyLib;
using PrKit;
using PrKit.Seeds;

namespace BeyondChaos.PR
{
    // How a seed looks beyond its people and monsters (tools/bc_looks.py writes <seed>/bc_looks.json): `c`'s rooms, battle
    // backgrounds, World of Ruin and esper world, `p`'s attacks and weapons, `g`'s dance scenes, `slowerbg` and
    // `removeflashing`. The kit does the work, each part from its own keys of the file; here they follow the seed: applied
    // with it, no restart, and the game's own look comes back without one. Harness: bclooks.
    static class BcLooks
    {
        static Harmony harmony;
        static SeedInfo seed;
        static bool noFlashes;                      // removeflashing:all
        static readonly HashSet<int> quiet = new HashSet<int>();     // removeflashing:bumrush: the abilities without flashes
        static string status = "no seed yet";

        internal static void Init()
        {
            var prev = BcSeeds.Lib.AfterApply;
            BcSeeds.Lib.AfterApply = s =>
            {
                prev?.Invoke(s);
                seed = s;
                if (harmony != null) Apply();
            };
        }

        internal static void Patch(Harmony h)
        {
            harmony = h;
            Apply();
            Harness.Register("bclooks", _ => string.Join("; ", status, RoomColors.Describe(), BackdropLooks.Describe(),
                BackdropScroll.Describe(), EffectBackdrops.Describe(), WeaponLooks.Describe(), $"effect looks: {EffectLooks.Built} built, last {EffectLooks.Last}",
                $"flashes: {FlashLimiter.Current()}, {FlashLimiter.Removed} of {FlashLimiter.Seen} removed"),
                "bclooks: the colors, scenes, scrolling and flashes the seed changes, and what showed them last");
        }

        static void Apply()
        {
            try
            {
                var file = seed == null ? null : Path.Combine(seed.Dir, "bc_looks.json");
                if (file != null && !File.Exists(file)) file = null;
                var scroll = new Dictionary<string, float>(StringComparer.OrdinalIgnoreCase);
                var scenes = new Dictionary<int, int>();
                noFlashes = false;
                quiet.Clear();
                if (file != null)
                {
                    using var doc = JsonDocument.Parse(File.ReadAllText(file));
                    var root = doc.RootElement;
                    if (root.TryGetProperty("scroll", out var pictures))
                        foreach (var p in pictures.EnumerateObject()) scroll[p.Name] = p.Value.GetSingle();
                    if (root.TryGetProperty("scenes", out var dances))
                        foreach (var d in dances.EnumerateObject()) scenes[int.Parse(d.Name, CultureInfo.InvariantCulture)] = d.Value.GetInt32();
                    if (root.TryGetProperty("flashes", out var flashes))
                    {
                        noFlashes = flashes.ValueKind == JsonValueKind.String;
                        if (!noFlashes) foreach (var ability in flashes.EnumerateArray()) quiet.Add(ability.GetInt32());
                    }
                }
                RoomColors.Install(harmony, file);
                BackdropLooks.Install(harmony, file);
                EffectLooks.Use(harmony, EffectLooks.Read(file), null);
                WeaponLooks.Use(harmony, file);
                BackdropScroll.Use(harmony, scroll);
                EffectBackdrops.Use(harmony, scenes);
                if (quiet.Count > 0) ActFlashes.Install(harmony, quiet.Contains);
                if (noFlashes || quiet.Count > 0)
                {
                    FlashLimiter.Current = () => noFlashes || (quiet.Count > 0 && ActFlashes.Running) ? FlashLimiter.Level.Most : FlashLimiter.Level.Off;
                    FlashLimiter.Apply(harmony, "[bc]");
                }
                status = file == null ? "the game's own look"
                    : $"{RoomColors.Status}; {BackdropLooks.Status}; {scroll.Count} backgrounds slowed; {scenes.Count} dance scenes; flashes {(noFlashes ? "off" : quiet.Count > 0 ? "off in Bum Rush" : "on")}";
                if (file != null) Kit.Info($"[bc looks] {status}");
            }
            catch (Exception e) { Kit.Warn($"[bc looks] {e.Message}"); }
        }
    }
}
