using System;
using System.IO;
using HarmonyLib;
using PrKit;
using PrKit.Ff6;
using PrKit.Seeds;

namespace BeyondChaos.PR
{
    // Beyond Chaos's art per seed: the characters' sprites and portraits BC's makeover / `s` / `c` give
    // each SNES sprite slot (tools/bc_sprites.py) and remonsterate's monster images (tools/bc_monsters.py),
    // made by the generator into the seed's sprites/ folder (PNG sheets + art.json) and served by the
    // kit's ArtSwap: applied with the seed, no restart, the game's own art where a seed changes nothing.
    // Harness: bcart [load GROUP KEY | atlas GROUP ATLAS FRAME], bcopera.
    static class BcSprites
    {
        // with the seed library's apply (startup, the screen's Play, a save's own seed, none)
        internal static void Init()
        {
            ArtClaims.Own();            // an add-on's art (another look for the game's) stands aside for the seed's
            var prev = BcSeeds.Lib.AfterApply;
            BcSeeds.Lib.AfterApply = s =>
            {
                prev?.Invoke(s);
                Apply(s);
            };
        }

        internal static void Patch(Harmony h)
        {
            ArtSwap.Tag = "[bc art]";
            ArtSwap.Install(h);
            OperaArt.Install(h);                            // alasdraco's singers and prop in the opera's own scenes
            ArtHarness.Register("bcart", "the seed's");    // the seed's art (BC's sprites, portraits, monsters)
            Harness.Register("bcopera", _ => SheetArt.Describe(), "bcopera: the opera scenes' sheets the seed draws anew");
        }

        static void Apply(SeedInfo s)
        {
            try
            {
                var dir = s == null ? null : Path.Combine(s.Dir, "sprites");
                if (dir != null && !File.Exists(Path.Combine(dir, "art.json"))) dir = null;
                ArtSwap.Load(dir);
                SheetArt.Load(dir);
            }
            catch (Exception e) { Kit.Warn($"[bc art] {e.Message}"); }
        }
    }
}
