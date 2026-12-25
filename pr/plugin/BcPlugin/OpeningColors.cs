using System;
using PrKit;
using PrKit.Ff6;
using PrKit.Seeds;
using UnityEngine;
using Object = UnityEngine.Object;

namespace BeyondChaos.PR
{
    // The opening's random colours (Beyond Chaos's manage_opening, in every seed): the title's clouds and lightning, the
    // end of the world and the Magitek armor on the march, each with the change BC drew for it. The remaster has the
    // same three scenes in pictures of its own: the title's demo, the first scene of the new game and the flight to
    // Narshe. Only the scene on screen changes; the maps and the armor have their own colours again after it.
    // The flames in the title's letters keep theirs (PrKit/Ff6/TitleDemoColors.cs says why).
    static class OpeningColors
    {
        const string RuinsScript = "sc_e_0001", MarchScript = "sc_e_0001_4";
        const string Magitek = "MO_FF6_N076";       // the atlas of the armor seen from behind
        const float Step = 0.1f;                    // the scenes fade in over 1.4 and 3.5 seconds
        const int Looks = 30;

        static readonly SceneColors colors = new SceneColors("[bc opening]");
        static string scene;
        static int looks;
        static float next;

        internal static string Status => $"title {TitleDemoColors.Status}; scene {scene ?? "none"}: {colors.Textures} pictures";

        internal static void Init()
        {
            var prev = BcSeeds.Lib.AfterApply;
            BcSeeds.Lib.AfterApply = s =>
            {
                prev?.Invoke(s);
                Apply(s as BcSeeds.Seed);
            };
        }

        static void Apply(BcSeeds.Seed s)
        {
            try
            {
                colors.Restore();
                scene = null;
                TitleDemoColors.Use(Change(s, "title"));
            }
            catch (Exception e) { Hooks.WarnOnce("bc-opening", e); }
        }

        static Func<Color32, Color32> Change(BcSeeds.Seed s, string of)
        {
            if (s == null || !s.OpeningColors.TryGetValue(of, out var c)) return null;
            return p => { var (r, g, b) = c.Of(p.r, p.g, p.b); return new Color32(r, g, b, p.a); };
        }

        internal static void Update()
        {
            if (Time.unscaledTime < next) return;
            next = Time.unscaledTime + Step;
            var seed = BcSeeds.Active;
            var now = seed == null || seed.OpeningColors.Count == 0 ? null : MapScripts.Current;
            if (now != RuinsScript && now != MarchScript) now = null;
            if (now != scene)
            {
                colors.Prune();
                colors.Restore();
                scene = now;
                looks = 0;
            }
            if (scene == null || looks >= Looks || Object.FindObjectOfType<FieldMap>()?.fieldController == null) return;
            looks++;
            var change = Change(seed, scene == RuinsScript ? "ruins" : "magitek");
            if (change == null) return;
            foreach (var r in Object.FindObjectsOfType<Renderer>())
                if (scene == RuinsScript || Armor(r)) colors.Pictures(r, change);
        }

        static bool Armor(Renderer r) =>
            r.TryCast<SpriteRenderer>()?.sprite?.texture?.name?.IndexOf(Magitek, StringComparison.OrdinalIgnoreCase) >= 0;
    }
}
