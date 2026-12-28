using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Last.Battle;
using Last.Data;
using HarmonyLib;
using Last.Data.User;
using PrKit;
using PrKit.Ff6;

namespace BeyondChaos.PR
{
    // Beyond Chaos's small codes that are plugin code (the data ones are tools/bc_codes.py's), reading the
    // seed's bc_battle.json "codes" (BcBattleData). PORTING.md "Beyond Chaos port" lists which code is where.
    static class BcCodes
    {
        // a code's part in bc_battle.json "codes" (default: off)
        internal static JsonElement Code(string name)
        {
            var c = BcBattleData.Section("codes");
            return c.ValueKind == JsonValueKind.Object && c.TryGetProperty(name, out var v) ? v : default;
        }

        internal static bool On(string name) => Code(name).ValueKind != JsonValueKind.Undefined;

        // the seed's SwdTech gauge (bc_battle.json data.swdtechspeed.speed: bc_codes.rom_data read it back from C1/7D84,
        // BC's Random already rolled)
        internal static PrKit.Ff6.SnesSwdTechRules.Gauge SwdTechGauge()
        {
            var d = BcBattleData.Section("data");
            var c = d.ValueKind == JsonValueKind.Object && d.TryGetProperty("swdtechspeed", out var s) ? s : default;
            string speed = c.Str("speed", null);
            switch (speed)
            {
                case "fast": return PrKit.Ff6.SnesSwdTechRules.Gauge.EveryFrame;
                case "faster": return PrKit.Ff6.SnesSwdTechRules.Gauge.TwoEveryFrame;
                case "fastest": return PrKit.Ff6.SnesSwdTechRules.Gauge.FourEveryFrame;
                default: return PrKit.Ff6.SnesSwdTechRules.Gauge.Vanilla;
            }
        }

        internal static bool UmaroEquipmentUnlocked => Plugin.BcMode && (HasFlag("u") || HasFlag("q"));
        internal static bool InformTest;     // self-test: informative misses on whatever the seed says
        internal static bool MagicTest;      // self-test: the MP number tint outside a BC game

        // a flag or code in the active seed's flag string (BC's own words: "suplexwrecks", "b", "cap_type:chaos")
        internal static bool HasFlag(string name)
        {
            var f = BcSeeds.Active?.Flags;
            if (string.IsNullOrEmpty(f)) return false;
            foreach (var w in f.Split(' ')) if (w == name || w.StartsWith(name + ":")) return true;
            return false;
        }

        public static void Patch(Harmony h)
        {
            // `u` and `q`: Umaro wears weapons and armor, and the airship takes them off him too (the kit's UmaroEquipment)
            UmaroEquipment.Apply(h, () => UmaroEquipmentUnlocked);
            Kit.Info($"[bc] Umaro's equipment: {UmaroEquipment.State}");
            BcEncounters.Patch(h);
            // `l`: BC's Blitz inputs (C4/7A40, read at seed time) asked for and shown by the PR's Blitz
            SnesBlitzInputs.Tag = "[bc]";
            SnesBlitzInputs.Seed = BlitzInputs;
            SnesBlitzInputs.Patch(h);
            BcLevelCap.Patch(h);
            BcCursePower.Patch(h);
            BcNoRng.Patch(h);
            BcMpParty.Patch(h);
            BcPlaysItself.Patch(h);
            BcMementoMori.Patch(h);
            BcEquipAnything.Patch(h);
            // MP damage violet, MP healing light blue in every BC game (the kit's SnesMpNumbers; was the `magicnumbers`
            // code's, SilentEnigma's C2/63A8; on for all mods since 2026-11-28)
            SnesMpNumbers.Apply(h, new SnesMpNumbersMod { Name = "Beyond Chaos", Enabled = () => MagicTest || Plugin.BcMode });
            // `informativemiss`: Null / Fail in place of Miss (the kit's copy of Bropedio's patch, as BNW's)
            SnesInformativeMiss.Apply(h, new SnesInformativeMissMod
            {
                Name = "Beyond Chaos", Tag = "[bc]",
                Enabled = () => Plugin.BcMode && BcSeeds.Active != null && (InformTest || On("informativemiss")),
            });
            // Suplex misses the monsters the SNES won't let it hit (monster byte $13 bit 2; BC never changes that bit,
            // so vanilla's list is the seed's) and nobody else; with suplexwrecks, which clears it on every monster, nobody
            SnesSuplex.Apply(h, new SnesSuplexMod
            {
                Name = "Beyond Chaos",
                Enabled = () => Plugin.BcMode && BcSeeds.Active != null,
                Copies = id => BcCommands.CopyOf(id) == SnesSuplexRules.SuplexAbility,
                Everyone = () => HasFlag("suplexwrecks"),
            });
        }

        static int blitzStamp = -1;
        static System.Collections.Generic.Dictionary<int, int[]> blitz;

        static System.Collections.Generic.IReadOnlyDictionary<int, int[]> BlitzInputs()
        {
            if (!Plugin.BcMode || BcSeeds.Active == null) return null;
            BcBattleData.Refresh();
            if (blitzStamp != BcBattleData.Stamp)
            {
                blitzStamp = BcBattleData.Stamp;
                blitz = null;
                var l = Code("l");
                if (l.ValueKind == JsonValueKind.Object)
                {
                    blitz = new System.Collections.Generic.Dictionary<int, int[]>();
                    foreach (var p in l.EnumerateObject())
                        if (int.TryParse(p.Name, out int ab)) blitz[ab] = System.Linq.Enumerable.ToArray(System.Linq.Enumerable.Select(p.Value.EnumerateArray(), x => x.GetInt32()));
                }
            }
            return blitz;
        }
    }

    // BC's random battles as its ROM counts them on the SNES: the kit's SnesEncounters (the SNES's danger
    // counter on the PR's steps, as Worlds Collide and Brave New World) with the rules tools/bc_battle.py read
    // from BC's output ROM (tools/port_encounter_rates.py: rate tables C0/C29F and C0/C2BF, zone and map codes,
    // the battle roll, the party odds). `dearestmolulu` is those tables (BC: no battles without an encounter
    // relic; the relics' rows raise them, the Moogle Charm's to a battle on every step). Which relics halve or stop
    // battles is the seed's (`i` moves the effects), worn by anyone in the party or innate: BcItemEffects.
    static class BcEncounters
    {
        static int stamp = -1;
        static SnesEncounterRules rules;

        internal static SnesEncounterRules Rules
        {
            get
            {
                BcBattleData.Refresh();
                if (stamp != BcBattleData.Stamp)
                {
                    stamp = BcBattleData.Stamp;
                    rules = null;
                    var e = BcBattleData.Section("encounters");
                    if (e.ValueKind == JsonValueKind.Object)
                    {
                        try { rules = SnesEncounterRules.Parse(e); }
                        catch (Exception ex) { Kit.Warn($"[bc] encounters: the seed's rules don't read: {ex.Message} (the game's own step counter)"); }
                    }
                    Kit.Info($"[bc] encounters: {(rules != null ? "BC's SNES rules (" + rules.Name + ")" : "the game's own step counter (no rules in the seed)")}");
                }
                return rules;
            }
        }

        sealed class Bc : SnesEncounterMod
        {
            public override SnesEncounterRules Rules => BcEncounters.Rules ?? SnesEncounterRules.Vanilla;
            public override bool Active => Plugin.BcMode && BcSeeds.Active != null && BcEncounters.Rules != null;
            public override string Tag => "bc";
            public override bool? HalfRate() => BcItemEffects.PartyHas(BcItemEffects.HalfEncounters);
            public override bool NoEncounters() => BcItemEffects.PartyHas(BcItemEffects.NoEncounters);
        }

        internal static void Patch(Harmony h)
        {
            SnesEncounters.Patch(h, new Bc());
            SnesEncounters.PatchEventGroups(h);   // `cursedencounters` marks groups that scenes fight too
        }
    }

    // `levelcap` (+ cap_type, cap_min, cap_max; BC's caps read back from F0/3173): a character stops levelling at
    // his cap (SNES C2/6070 -> F0/30A3 in battle, the join levelling and the raise-to-average events) and keeps
    // gaining EXP. The PR levels a character in StatusUpProvider.Execution (battles; Current.CorrectLevel sets
    // the EXP of a join's level and calls it too), reading the level from ExpUtility.GetExpLevel: while it runs
    // for a capped character the level answers no higher than the cap. The EXP split (C2/5DEA -> F0/30E2):
    // the battle's EXP is divided by the living members under their cap (at least 1), capped ones still paid
    // that share; the PR's BattleResultProvider.Genelate divides expValue by its targets, so expValue becomes
    // (total / uncapped) x targets (BcBattleRules.SplitExpValue). The Status screen (C3/60A3's CMP #99 -> the
    // cap): a capped character shows no next level, as at 99 (OwnedCharacterData.GetNextExp answers 0; the
    // status details and the battle result read it).
    static class BcLevelCap
    {
        static int stamp = -1, capNow;
        static readonly Dictionary<int, int> caps = new Dictionary<int, int>();
        internal static int Capped;
        internal static readonly Dictionary<int, int> TestCaps = new Dictionary<int, int>();

        internal static int CapOf(int characterStatusId)
        {
            if (TestCaps.TryGetValue(characterStatusId, out var t)) return t;
            if (!Plugin.BcMode || BcSeeds.Active == null) return 0;
            BcBattleData.Refresh();
            if (stamp != BcBattleData.Stamp)
            {
                stamp = BcBattleData.Stamp;
                caps.Clear();
                var lc = BcCodes.Code("levelcap");
                if (lc.ValueKind == JsonValueKind.Object && lc.TryGetProperty("caps", out var c) && c.ValueKind == JsonValueKind.Object)
                    foreach (var p in c.EnumerateObject())
                        if (int.TryParse(p.Name, out int id)) caps[id] = p.Value.GetInt32();
                if (caps.Count > 0) Kit.Info($"[bc] levelcap: {string.Join(", ", caps.Select(kv => $"{kv.Key}:{kv.Value}"))}");
            }
            return caps.TryGetValue(characterStatusId, out var cap) ? cap : 0;
        }

        internal static void Patch(Harmony h)
        {
            int n = 0;
            if (Hooks.Patch(h, typeof(Last.Systems.StatusUpProvider), "Execution", typeof(BcLevelCap), prefix: nameof(Execution_Prefix), postfix: nameof(Execution_Postfix))) n++;
            if (Hooks.Patch(h, typeof(Last.Systems.ExpUtility), "GetExpLevel", typeof(BcLevelCap), postfix: nameof(GetExpLevel_Postfix))) n++;
            if (SnesBattleRewards.Apply(h, new BattleRewardMod { Prepare = SplitExp })) n++;
            if (Hooks.Patch(h, typeof(Last.Data.User.OwnedCharacterData), "GetNextExp", typeof(BcLevelCap), postfix: nameof(GetNextExp_Postfix))) n++;
            Kit.Info($"[bc] levelcap: {n} of 4 hooks");
        }

        internal static bool AtCap(Last.Data.User.OwnedCharacterData c)
        {
            if (c?.Parameter == null) return false;
            return BcBattleRules.AtCap(c.Parameter.BaseLevel, CapOf(c.characterStatusId));
        }

        internal static string LastSplit = "";

        // the battle's EXP divided between the uncapped sharers only (the kit's SnesBattleRewards runs it before the game
        // shares the total out)
        static Action<Last.Data.BattleResultData> SplitExp(BattleRewardContext reward)
        {
            if (!Plugin.BcMode || BcSeeds.Active == null || reward.Experience <= 0) return null;
            var sharers = reward.Targets?.TryCast<Il2CppSystem.Collections.Generic.List<Last.Data.User.OwnedCharacterData>>();
            if (sharers == null) return null;
            int uncapped = 0;
            foreach (var c in sharers) if (c != null && !AtCap(c)) uncapped++;
            if (uncapped >= sharers.Count) return null;
            int was = reward.Experience;
            reward.Experience = BcBattleRules.SplitExpValue(was, sharers.Count, uncapped);
            LastSplit = $"EXP {was} between {uncapped} of {sharers.Count} (the others at their cap): {reward.Experience} to the game's split";
            Kit.Info($"[bc] levelcap: {LastSplit}");
            return null;
        }

        // a capped character's next level: none, as at 99
        public static void GetNextExp_Postfix(Last.Data.User.OwnedCharacterData __instance, ref int __result)
        {
            if (__result <= 0 || !Plugin.BcMode || BcSeeds.Active == null) return;
            try { if (AtCap(__instance)) __result = 0; }
            catch (Exception e) { Hooks.WarnOnce("bc-levelcap-next", e); }
        }

        public static void Execution_Prefix(Last.Data.User.OwnedCharacterData target)
        {
            try { capNow = target == null ? 0 : CapOf(target.characterStatusId); }
            catch (Exception e) { capNow = 0; Hooks.WarnOnce("bc-levelcap", e); }
        }

        public static void Execution_Postfix() => capNow = 0;

        public static void GetExpLevel_Postfix(ref int __result)
        {
            int was = __result;
            __result = BcBattleRules.CappedLevel(__result, capNow);
            if (__result != was) Capped++;
        }
    }

    // `cursepower` (N read back from BC's C2/6001 patch): the Cursed Shield uncurses after its N-th battle
    // (vanilla 256). The PR counts in a script variable (kScenarioVariable 9) in Current.CursedShield, run
    // after each battle: +1 when a party member wears it (content 213), uncursed at 256. Before that call, a
    // count that this battle takes to N goes to 255, so the game's own check uncurses it.
    static class BcCursePower
    {
        const int ShieldContent = 213, Counter = 9;

        internal static int Goal()
        {
            var c = BcCodes.Code("cursepower");
            return c.ValueKind == JsonValueKind.Object ? c.Int("battles", 0) : 0;
        }

        internal static void Patch(Harmony h)
        {
            if (Hooks.Patch(h, typeof(Last.Interpreter.Instructions.SystemCall.Current), "CursedShield", typeof(BcCursePower), prefix: nameof(CursedShield_Prefix)))
                Kit.Info("[bc] cursepower: hooked");
        }

        public static void CursedShield_Prefix()
        {
            try
            {
                if (!Plugin.BcMode || BcSeeds.Active == null) return;
                int goal = Goal();
                if (goal <= 0 || goal >= 256) return;
                var ds = Last.Interpreter.DataStorage.Instance;
                var bm = BattlePlugManager.Instance();
                if (ds == null || bm == null) return;
                bool worn = false;
                foreach (var p in bm.GetPlayerUnits() ?? new BattlePlayerData[0])
                    if (BcItems.Worn(p?.ownedCharacterData).Contains(ShieldContent)) worn = true;
                if (!worn) return;
                int n = ds.Get(Last.Interpreter.DataStorage.Category.kScenarioVariable, Counter);
                if (BcBattleRules.CurseCounter(n, goal) != n)
                {
                    ds.Set(Last.Interpreter.DataStorage.Category.kScenarioVariable, Counter, 255);
                    Kit.Info($"[bc] cursepower: battle {n + 1} of {goal} with the Cursed Shield: it uncurses now");
                }
            }
            catch (Exception e) { Hooks.WarnOnce("bc-cursepower", e); }
        }
    }

    // `norng` (BC zeroed the SNES's random table C0/FD00): every battle roll is 0. In a battle the PR's own
    // rolls (CommonUtility.GetRand / GetRandPlus / GetRandWeight / GetBoolRand) answer their lowest value, and
    // the kit's SNES AI interpreter (BC's monster scripts) draws 0. As on the SNES: the minimum damage
    // variance, a critical whenever one can happen, the rare steal and drop, the AI's first choice.
    static class BcNoRng
    {
        static bool on;
        static int stamp = -1;
        internal static bool TestOn;
        internal static int Forced;

        internal static bool On
        {
            get
            {
                if (TestOn) return true;
                if (!Plugin.BcMode || BcSeeds.Active == null) return false;
                BcBattleData.Refresh();
                if (stamp != BcBattleData.Stamp) { stamp = BcBattleData.Stamp; on = BcCodes.On("norng"); }
                return on;
            }
        }

        static bool Now => On && (BattlePlugManager.Instance()?.IsBattle() ?? false);

        sealed class Zero : System.Random
        {
            public override int Next() => 0;
            public override int Next(int max) => 0;
            public override int Next(int min, int max) => min;
            public override double NextDouble() => 0;
        }

        internal static void Patch(Harmony h)
        {
            var t = typeof(global::CommonUtility);
            int n = 0;
            foreach (var m in t.GetMethods(System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Static))
            {
                string post = m.Name switch
                {
                    "GetRand" or "GetRandPlus" => m.ReturnType == typeof(float) ? nameof(Float_Postfix) : nameof(Int_Postfix),
                    "GetRandWeight" => nameof(Weight_Postfix),
                    "GetBoolRand" => nameof(Bool_Postfix),
                    _ => null,
                };
                if (post == null) continue;
                try { h.Patch(m, postfix: new HarmonyMethod(typeof(BcNoRng), post)); n++; }
                catch (Exception e) { Kit.Warn($"[bc] norng: {m.Name}: {e.Message}"); }
            }
            Kit.Info($"[bc] norng: {n} random functions hooked");
        }

        // the kit's AI interpreter: its fight's generator draws 0 (BcBattle.Update, each frame in a battle)
        internal static void Update()
        {
            if (!Now) return;
            var f = PrKit.Ff6.SnesAiHost.Current;
            if (f != null && !(f.Rng is Zero)) f.Rng = new Zero();
        }

        public static void Int_Postfix(object[] __args, ref int __result)
        {
            if (!Now) return;
            __result = __args.Length >= 2 ? (int)__args[0] : 0;
            Forced++;
        }

        public static void Float_Postfix(object[] __args, ref float __result)
        {
            if (!Now) return;
            __result = __args.Length >= 2 ? (float)__args[0] : 0f;
            Forced++;
        }

        public static void Weight_Postfix(object[] __args, ref int __result)
        {
            if (!Now) return;
            try
            {
                if (__args[0] is Il2CppInterop.Runtime.InteropTypes.Arrays.Il2CppStructArray<int> w)
                {
                    for (int i = 0; i < w.Length; i++) if (w[i] > 0) { __result = i; Forced++; return; }
                }
                else if (__args[0] is Il2CppInterop.Runtime.InteropTypes.Arrays.Il2CppStructArray<float> f)
                {
                    for (int i = 0; i < f.Length; i++) if (f[i] > 0) { __result = i; Forced++; return; }
                }
            }
            catch (Exception e) { Hooks.WarnOnce("bc-norng-weight", e); }
        }

        public static void Bool_Postfix(int weight, ref bool __result)
        {
            if (!Now) return;
            __result = weight > 0;
            Forced++;
        }
    }

    // BcCodes' battle self-tests (BcSelfTests)
    [SelfTestProvider]
    static class BcCodeTests
    {
        internal static void Register()
        {
            BcSelfTests.Add("codes: levelcap", LevelCap);
            BcSelfTests.Add("codes: norng", NoRng);
            BcSelfTests.Add("codes: Blitz inputs", Blitz);
            BcSelfTests.Add("codes: mementomori", Memento);
            BcSelfTests.Add("codes: equipanything", () =>
            {
                BcEquipAnything.TestOn = true;
                BcEquipAnything.Update();
                bool head = Last.Systems.EquipUtility.IsEquipSlot(Last.Data.Master.MasterManager.Instance.GetData<Last.Data.Master.PartsGroup>(3),
                                                                  Last.Defaine.EquipSlotType.Slot1, Last.Defaine.EquipSlotType.Slot1, false);
                BcEquipAnything.TestOn = false;
                BcEquipAnything.Update();
                bool after = Last.Systems.EquipUtility.IsEquipSlot(Last.Data.Master.MasterManager.Instance.GetData<Last.Data.Master.PartsGroup>(3),
                                                                   Last.Defaine.EquipSlotType.Slot1, Last.Defaine.EquipSlotType.Slot1, false);
                return head && !after ? "ok: a helmet fits a hand with the code, not without" : $"FAILED: with the code {head}, without {after}";
            });
            {
                int shown0 = 0;
                float t0 = 0;
                BcSelfTests.Add("codes: informativemiss", () =>
                {
                    if (UnityEngine.Time.realtimeSinceStartup - t0 < 1) return null;
                    BcCodes.InformTest = false;
                    var lang = (int)(Last.Management.MessageManager.Instance?.currentLanguage ?? 0);
                    if (SnesInformativeMiss.Shown > shown0) return $"ok: a FAIL popup drawn in place of Miss ({SnesInformativeMiss.Shown - shown0})";
                    return lang != 2 ? $"ok: skipped (the game's language is {lang}, not English: Miss stays)" : "FAILED: no FAIL popup";
                }, () =>
                {
                    t0 = UnityEngine.Time.realtimeSinceStartup;
                    shown0 = SnesInformativeMiss.Shown;
                    BcCodes.InformTest = true;
                    SnesInformativeMiss.Forced = SnesInformativeMiss.Kind.Fail;
                    BattleUtility.CreateDamageView(BcSelfTests.LivingEnemies().FirstOrDefault(), 0, false, true);
                }, timeout: 10);
            }
            {
                // bc-selftest-2 and -4: "no popup made" was read a second after: by then the popup had played out and
                // Unity's == null said so (a destroyed object). Made / taken are noted when it's made; the colour is read
                // while it lives (the tint runs per frame, SnesMpNumbers.Update)
                ViewDamageEntity view = null;
                float t0 = 0;
                bool made = false;
                int tinted0 = 0, violet = -1, images = 0;
                BcSelfTests.Add("codes: magicnumbers", () =>
                {
                    if (view != null && !view.WasCollected)
                        try
                        {
                            var g = view.GetComponentsInChildren<UnityEngine.UI.Graphic>(true);
                            images = g.Length;
                            violet = Math.Max(violet, g.Count(x => x != null && Math.Abs(x.color.b - 1f) < 0.01f && Math.Abs(x.color.r - 0.78f) < 0.01f));
                        }
                        catch (Exception) { }
                    if (UnityEngine.Time.realtimeSinceStartup - t0 < 1) return null;
                    BcCodes.MagicTest = false;
                    if (!made) return "FAILED: BattleUtility.CreateDamageView made no popup";
                    int taken = SnesMpNumbers.Tinted - tinted0;
                    string colour = violet < 0 ? "its images not read (gone before the first poll)" : $"{violet} of {images} images violet";
                    return taken > 0 ? $"ok: the MP damage popup taken ({taken}); {colour}" : $"FAILED: the popup wasn't taken for tinting ({colour})";
                }, () =>
                {
                    t0 = UnityEngine.Time.realtimeSinceStartup;
                    tinted0 = SnesMpNumbers.Tinted;
                    violet = -1;
                    BcCodes.MagicTest = true;
                    var target = BcSelfTests.LivingEnemies().FirstOrDefault();
                    view = DamagePopups.MakeProbePopup(target, 123, false);   // an MP damage popup, as the game makes one
                    made = !ReferenceEquals(view, null) && view.Pointer != IntPtr.Zero;
                }, timeout: 10);
            }
        }

        // party member 0 capped at his level: the level an EXP far past it reads, then a real level-up pass
        static string LevelCap()
        {
            var who = BcSelfTests.Player(0)?.ownedCharacterData;
            var prm = who?.Parameter;
            if (prm == null) return "FAILED: no party member 0";
            int lv = prm.BaseLevel, id = who.characterStatusId, exp = who.AdditionalExp;
            BcLevelCap.TestCaps[id] = lv;
            try
            {
                BcLevelCap.Execution_Prefix(who);
                int read = Last.Systems.ExpUtility.GetExpLevel(1, 15000000);
                BcLevelCap.Execution_Postfix();
                if (read != lv) return $"FAILED: level read {read} at the cap {lv}";
                // the Status screen's next level (C3/60A3): none at the cap, as at 99
                int next = who.GetNextExp();
                if (lv < 99 && next != 0) return $"FAILED: next level {next} shown at the cap {lv}";
                string real = "not run";
                var provider = Last.Management.StatusUpProviderInstanceManager.Instance()?.GetCurrentProvider()?.TryCast<Last.Systems.StatusUpProvider>();
                if (provider != null)
                {
                    who.AdditionalExp = exp + 5000000;
                    try { provider.Execution(who, 0, null); real = $"level {prm.BaseLevel} after a level-up pass with 5,000,000 more EXP"; }
                    catch (Exception e) { real = $"the level-up pass threw {e.GetType().Name}"; }
                    finally { who.AdditionalExp = exp; }
                    if (prm.BaseLevel != lv) return $"FAILED: {who.Name} went from {lv} to {prm.BaseLevel} past the cap";
                }
                return $"ok: {who.Name} capped at {lv} (reads {read}, next level {next}; {real})";
            }
            finally { BcLevelCap.TestCaps.Remove(id); }
        }

        static string NoRng()
        {
            BcNoRng.TestOn = true;
            try
            {
                int a = global::CommonUtility.GetRand(100), b = global::CommonUtility.GetRand(5, 10);
                bool c = global::CommonUtility.GetBoolRand(1, 100);
                var w = new Il2CppInterop.Runtime.InteropTypes.Arrays.Il2CppStructArray<int>(3);
                w[0] = 0; w[1] = 3; w[2] = 5;
                int d = global::CommonUtility.GetRandWeight(w);
                bool ok = a == 0 && b == 5 && c && d == 1;
                return (ok ? "ok: " : "FAILED: ") + $"GetRand(100) {a}, GetRand(5,10) {b}, GetBoolRand(1,100) {c}, weights 0/3/5 -> {d}";
            }
            finally { BcNoRng.TestOn = false; }
        }

        // party member 0 given a hidden relic for the test: a relic with Strength, then one with a worn status
        static string Memento()
        {
            var who = BcSelfTests.Player(0)?.ownedCharacterData;
            var p = who?.Parameter;
            if (p == null) return "FAILED: no party member 0";
            var armors = new List<Last.Data.Master.Armor>();
            foreach (var a in Last.Data.Master.MasterManager.Instance.GetList<Last.Data.Master.Armor>().Values) if (a != null) armors.Add(a);
            var strong = armors.FirstOrDefault(a => a.Strength > 0);
            var worn = armors.FirstOrDefault(a => a.WearConditionGroupId != 0 && a.Strength == 0);
            if (strong == null || worn == null) return "FAILED: no test relic in the armor table";
            int id = who.characterStatusId;
            // bc-selftest-4: "Strength 29 -> 32 with armor 5 (+1)": that seed's mementomori gave character 1 a relic of
            // its own (armor 84), counted in the 29 and replaced by the test relic; so "before" is with no relic at all
            var seeds = BcMementoMori.RelicOf(p);
            int with = p.ConfirmedPower();
            BcMementoMori.TestRelics[id] = 0;
            int before = p.ConfirmedPower();
            int n0 = p.GetEquipmentConfirmedConditionList()?.Count ?? 0;
            try
            {
                BcMementoMori.TestRelics[id] = strong.Id;
                int after = p.ConfirmedPower();
                BcMementoMori.TestRelics[id] = worn.Id;
                int n1 = p.GetEquipmentConfirmedConditionList()?.Count ?? 0;
                bool ok = after == BcBattleRules.AddStat(before, strong.Strength) && n1 > n0;
                string own = seeds == null ? "no relic from the seed" : $"the seed's relic armor {seeds.Id} ({seeds.Strength:+0;-0;0}): {with}";
                return (ok ? "ok: " : "FAILED: ") + $"Strength {before} -> {after} with armor {strong.Id} (+{strong.Strength}); worn statuses {n0} -> {n1} with armor {worn.Id}; {own}";
            }
            finally { BcMementoMori.TestRelics.Remove(id); }
        }

        // the PR's own lists for the eight Blitzes and the SNES buttons it stands for (learned once a seed has `l`)
        static string Blitz()
        {
            return $"ok: hooked; {SnesBlitzInputs.Served} lists served from the seed; mapping {(SnesBlitzInputs.Learned == "" ? "not learned yet (no seed with `l` asked)" : SnesBlitzInputs.Learned)}";
        }
    }

    // `playsitself` (BC: C2/091F's branch makes every character act as Umaro does: no command menu, a random
    // command of his own from the "usable automatically" tables C2/04D0 and C2/04D4, a random skill under a list
    // command (C2/04D8: a castable spell for Magic, a known Blitz, Lore, Dance...)): the party stays on the PR's
    // auto-battle in a BC battle with it, so no command menu opens, and each time the auto-battle builds an act
    // (ActSelectAuto.CreateActDataAuto: the replay of the remembered act, aimed by the game) that act is first
    // made a random allowed command of the character's own, with a random ability it knows and can pay for. The
    // remembered act's target type goes with it: kept, a Cure still counted as an act at one monster, and the kit's
    // guard (AutoTargets) turned it from the party onto a monster. A spell for one ally goes to a random one standing.
    static class BcPlaysItself
    {
        // in the PR's list of a character's commands, never in one of the SNES's four slots, which C2/0420 draws from
        const int Row = 5;
        static (int Command, int Ability)? forced;     // the test's own pick
        static IntPtr aimed;                           // the act just made whose ally is still to be drawn
        static int stamp = -1;
        static bool on;
        static readonly HashSet<int> allowed = new HashSet<int>();
        static readonly System.Random Rng = new System.Random();
        internal static int Frames, Picks;
        internal static string LastPick = "";

        internal static bool On
        {
            get
            {
                if (!Plugin.BcMode || BcSeeds.Active == null) return false;
                BcBattleData.Refresh();
                if (stamp != BcBattleData.Stamp)
                {
                    stamp = BcBattleData.Stamp;
                    var c = BcCodes.Code("playsitself");
                    on = c.ValueKind != JsonValueKind.Undefined;
                    allowed.Clear();
                    if (c.ValueKind == JsonValueKind.Object && c.TryGetProperty("commands", out var cmds) && cmds.ValueKind == JsonValueKind.Array)
                        foreach (var x in cmds.EnumerateArray()) allowed.Add(x.GetInt32());
                }
                return on;
            }
        }

        internal static void Patch(Harmony h)
        {
            var m = AccessTools.Method(typeof(ActSelectAuto), "CreateActDataAuto", new[] { typeof(BattleActData) });
            if (m == null) { Kit.Warn("[bc] playsitself: ActSelectAuto.CreateActDataAuto(BattleActData) not found: the auto-battle repeats acts"); return; }
            h.Patch(m, prefix: new HarmonyMethod(typeof(BcPlaysItself), nameof(CreateActDataAuto_Prefix)) { priority = Priority.First },
                postfix: new HarmonyMethod(typeof(BcPlaysItself), nameof(CreateActDataAuto_Postfix)) { priority = Priority.First });
            Harness.Register("bcauto", a =>
            {
                if (a.Length >= 1) forced = a.Length >= 2 && int.TryParse(a[0], out int c) && int.TryParse(a[1], out int ab) ? (c, ab) : null;
                return $"playsitself {(On ? "on" : "off")}, picks {Picks}, {(forced == null ? "random" : $"always {forced}")}; last {LastPick}";
            }, "bcauto [COMMAND ABILITY | off]: under playsitself, every act is that one (a test)");
            Kit.Info("[bc] playsitself: hooked");
        }

        internal static void Update()
        {
            if (!On) return;
            var bm = BattlePlugManager.Instance();
            if (bm == null || !bm.IsBattle()) return;
            try
            {
                Last.UI.BattleUIManager.Instance?.SetIsAuto(true);
                if (Frames++ == 0) Kit.Info("[bc] playsitself: the party fights on auto-battle (no command menus)");
            }
            catch (Exception e) { Hooks.WarnOnce("bc-playsitself", e); }
        }

        // the act the auto-battle is about to rebuild becomes a random allowed command (before the kit's own
        // autobattle prefix, which still rebuilds a Mug its way)
        public static void CreateActDataAuto_Prefix(BattleActData __0)
        {
            aimed = IntPtr.Zero;
            try
            {
                if (__0 == null || !On || allowed.Count == 0) return;
                var owned = __0.AttackUnitData?.TryCast<BattlePlayerData>()?.ownedCharacterData;
                if (owned?.CommandList == null) return;
                var mm = Last.Data.Master.MasterManager.Instance;
                var options = new List<(Last.Data.Master.Command Cmd, Last.Data.Master.Ability Ab)>();
                int mp = owned.Parameter?.CurrentMP ?? 0;
                foreach (var cmd in owned.CommandList)
                {
                    if (cmd == null || cmd.Id == Row || !allowed.Contains(cmd.Id)) continue;
                    if (cmd.ListType == 0 && cmd.AbilityId != 0)
                    {
                        var ab = mm.GetData<Last.Data.Master.Ability>(cmd.AbilityId);
                        if (ab != null) options.Add((cmd, ab));
                        continue;
                    }
                    var dict = owned.AbilityDictionary;
                    if (dict == null || !dict.ContainsKey(cmd)) continue;
                    var known = new List<Last.Data.Master.Ability>();
                    foreach (var oa in dict[cmd])
                        if (oa?.Ability != null && oa.Ability.UseValue <= mp) known.Add(oa.Ability);
                    if (known.Count > 0) options.Add((cmd, known[Rng.Next(known.Count)]));
                }
                if (forced is { } f && mm.GetData<Last.Data.Master.Command>(f.Command) is { } fc && mm.GetData<Last.Data.Master.Ability>(f.Ability) is { } fa)
                {
                    options.Clear();
                    options.Add((fc, fa));
                }
                if (options.Count == 0) return;
                var (c, a) = options[Rng.Next(options.Count)];
                __0.Command = c;
                __0.ChangeUseType(BattleActData.UseType.Ability);
                __0.SetTargetType(BattleActData.TargetType.Non);     // the game works it out from the ability (BattleActData.GetTargetType)
                aimed = __0.Pointer;
                if (__0.abilityList == null) __0.abilityList = new Il2CppSystem.Collections.Generic.List<Last.Data.Master.Ability>();
                __0.abilityList.Clear();
                __0.abilityList.Add(a);
                Picks++;
                LastPick = $"{owned.Name}: command {c.Id}, ability {a.Id} (of {options.Count} commands)";
                Hooks.NoteOnce("bc-playsitself-pick", () => $"[bc] playsitself: {LastPick}");
            }
            catch (Exception e) { Hooks.WarnOnce("bc-playsitself-pick", e); }
        }

        // The game aims a spell for one ally at its caster; the SNES draws one of the party that is standing (C2/587E).
        public static void CreateActDataAuto_Postfix(BattleActData __0, BattleActData __result)
        {
            try
            {
                if (__result == null || __0 == null || __0.Pointer != aimed) return;
                aimed = IntPtr.Zero;
                if (__result.CurrentTargetType != BattleActData.TargetType.SingleMember) return;
                var party = BattlePlugManager.Instance()?.GetPlayerUnits();
                if (party == null) return;
                var standing = new List<BattleUnitData>();
                foreach (var u in party)
                    if (u?.BattleUnitDataInfo?.Parameter?.CurrentHP is > 0 && !BattleUtility.IsNotTargeting(u)) standing.Add(u);
                if (standing.Count > 0) __result.ChangeTargetUnits(standing[Rng.Next(standing.Count)]);
            }
            catch (Exception e) { Hooks.WarnOnce("bc-playsitself-aim", e); }
        }
    }

    // `mpparty`: after a party select the SNES's party-rebuild subroutine (CA/CBAF) restores each character's HP
    // (event command $8B id $7F) and, with BC's code, his MP ($8C id $7F). The PR's party select
    // (Current.OrganizePartyCommon -> PartySettingClient.Open) refills neither, so when it closes every
    // character's HP and MP go to max in a BC game with the code.
    static class BcMpParty
    {
        internal static int Refilled;

        internal static void Patch(Harmony h)
        {
            if (Hooks.Patch(h, typeof(Last.Management.PartySettingClient), "Close", typeof(BcMpParty), postfix: nameof(Close_Postfix)))
                Kit.Info("[bc] mpparty: hooked");
        }

        public static void Close_Postfix()
        {
            try
            {
                if (!Plugin.BcMode || BcSeeds.Active == null || !BcCodes.On("mpparty")) return;
                var list = Last.Management.UserDataManager.Instance()?.OwnedCharacterList;
                if (list == null) return;
                int n = 0;
                foreach (var c in list)
                {
                    var p = c?.Parameter;
                    if (p == null || p.CurrentHP <= 0) continue;
                    p.CurrentHP = p.ConfirmedMaxHp();
                    p.CurrentMP = p.ConfirmedMaxMp();
                    n++;
                }
                Refilled += n;
                Kit.Info($"[bc] mpparty: {n} characters' HP and MP refilled after the party select");
            }
            catch (Exception e) { Hooks.WarnOnce("bc-mpparty", e); }
        }
    }

    // `mementomori` (BC: C2/0E9A -> C4/B8CF, the stat loader adds a 7th, invisible relic per chosen character once
    // recruited; its stats, statuses, protections and relic flags all apply): the relic of each character, read
    // back from BC's stubs (bc_battle.json codes.mementomori.relics), added through the PR's parameter getters:
    // stats (Strength, Speed, Stamina, Magic, Defense, Magic Defense, Evade, MBlock, max HP/MP), worn statuses
    // (its wear_condition group), status protections (resistance_condition), element responses
    // (resistance_attribute) and equip abilities (wear functions 62: HP/MP +%, Offering, Genji, Gauntlet...).
    // Effects the PR keys on a worn item's id (Sprint Shoes, Moogle Charm ...) and the spell it teaches count it too
    // (BcItemEffects, through ContentsOf), and the Status screen names it (BcMementoLine). Command changers are the
    // one kind that wouldn't work: BC never picks them for this.
    static class BcMementoMori
    {
        const int ArmorContents = 196;     // content.csv: an armor row's content id is its own id + 196
        static int stamp = -1;
        static readonly Dictionary<int, int> relics = new Dictionary<int, int>();     // character status id -> armor id
        static readonly Dictionary<int, int[]> contents = new Dictionary<int, int[]>();   // armor id -> { content id }
        internal static readonly Dictionary<int, int> TestRelics = new Dictionary<int, int>();
        internal static int Applied;

        // the armor id of a character's innate relic, 0 without one (a self-test's 0 too)
        static int ArmorOf(OwnedCharacterData who)
        {
            if (who == null) return 0;
            int id = who.characterStatusId;
            if (TestRelics.TryGetValue(id, out int armor)) return armor;
            return Any && relics.TryGetValue(id, out armor) ? armor : 0;
        }

        // whether the seed has innate relics
        internal static bool Any
        {
            get
            {
                if (!Plugin.BcMode || BcSeeds.Active == null) return false;
                BcBattleData.Refresh();
                if (stamp != BcBattleData.Stamp)
                {
                    stamp = BcBattleData.Stamp;
                    relics.Clear();
                    var m = BcCodes.Code("mementomori");
                    if (m.ValueKind == JsonValueKind.Object && m.TryGetProperty("relics", out var r) && r.ValueKind == JsonValueKind.Object)
                        foreach (var x in r.EnumerateObject())
                            if (int.TryParse(x.Name, out int c)) relics[c] = x.Value.Int("armor", 0);
                    if (relics.Count > 0) Kit.Info($"[bc] mementomori: {string.Join(", ", relics.Select(kv => $"{kv.Key}: armor {kv.Value}"))}");
                }
                return relics.Count > 0;
            }
        }

        internal static Last.Data.Master.Armor RelicOf(PlayerCharacterParameter p)
        {
            int armor = ArmorOf(p?.parent);
            return armor > 0 ? Last.Data.Master.MasterManager.Instance?.GetData<Last.Data.Master.Armor>(armor) : null;
        }

        // the innate relic as an item: its content id, as an array for the kit's "worn though no slot holds it"
        internal static int[] ContentsOf(OwnedCharacterData who)
        {
            int armor = ArmorOf(who);
            if (armor <= 0) return Array.Empty<int>();
            if (!contents.TryGetValue(armor, out var ids)) contents[armor] = ids = new[] { armor + ArmorContents };
            return ids;
        }

        internal static void Patch(Harmony h)
        {
            var p = typeof(PlayerCharacterParameter);
            int n = 0;
            foreach (var (getter, post) in new[]
            {
                ("ConfirmedPower", nameof(Power_Postfix)), ("ConfirmedAgility", nameof(Agility_Postfix)),
                ("ConfirmedVitality", nameof(Vitality_Postfix)), ("ConfirmedMagic", nameof(Magic_Postfix)),
                ("ConfirmedDefense", nameof(Defense_Postfix)), ("ConfirmedAbilityDefense", nameof(AbilityDefense_Postfix)),
                ("ConfirmedEvasionRate", nameof(Evasion_Postfix)), ("ConfirmedAbilityEvasionRate", nameof(AbilityEvasion_Postfix)),
                ("ConfirmedResistanceCondtionList", nameof(Protect_Postfix)), ("GetEquipmentConfirmedConditionList", nameof(Worn_Postfix)),
                ("ConfirmedResistanceAttributeList", nameof(Element_Postfix)),
            })
                if (Hooks.Patch(h, p, getter, typeof(BcMementoMori), postfix: post)) n++;
            if (Hooks.Patch(h, typeof(Last.Data.User.OwnedCharacterData), "UpdateParameter", typeof(BcMementoMori), postfix: nameof(UpdateParameter_Postfix))) n++;
            Kit.Info($"[bc] mementomori: {n} of 12 hooks");
            BcMementoLine.Patch(h);
        }

        static void Add(PlayerCharacterParameter p, ref int result, Func<Last.Data.Master.Armor, int> of, int max = 255)
        {
            try
            {
                var a = RelicOf(p);
                if (a == null) return;
                int v = of(a);
                if (v == 0) return;
                result = BcBattleRules.AddStat(result, v, max);
                Applied++;
            }
            catch (Exception e) { Hooks.WarnOnce("bc-mementomori", e); }
        }

        public static void Power_Postfix(PlayerCharacterParameter __instance, ref int __result) => Add(__instance, ref __result, a => a.Strength);
        public static void Agility_Postfix(PlayerCharacterParameter __instance, ref int __result) => Add(__instance, ref __result, a => a.Agility);
        public static void Vitality_Postfix(PlayerCharacterParameter __instance, ref int __result) => Add(__instance, ref __result, a => a.Vitality);
        public static void Magic_Postfix(PlayerCharacterParameter __instance, ref int __result) => Add(__instance, ref __result, a => a.Magic);
        public static void Defense_Postfix(PlayerCharacterParameter __instance, ref int __result) => Add(__instance, ref __result, a => a.Defense);
        public static void AbilityDefense_Postfix(PlayerCharacterParameter __instance, ref int __result) => Add(__instance, ref __result, a => a.AbilityDefense);
        public static void Evasion_Postfix(PlayerCharacterParameter __instance, ref int __result) => Add(__instance, ref __result, a => a.EvasionRate);
        public static void AbilityEvasion_Postfix(PlayerCharacterParameter __instance, ref int __result) => Add(__instance, ref __result, a => a.AbilityEvasionRate);

        // the relic's condition group members (condition ids)
        static IEnumerable<int> GroupMembers(int group)
        {
            if (group == 0) yield break;
            var list = Last.Data.Master.MasterManager.Instance?.GetList<Last.Data.Master.ConditionGroup>();
            if (list == null) yield break;
            foreach (var r in list.Values)
                if (r != null && r.GroupId == group) yield return r.ConditionId;
        }

        public static void Protect_Postfix(PlayerCharacterParameter __instance, ref Il2CppSystem.Collections.Generic.Dictionary<int, int> __result)
        {
            try
            {
                var a = RelicOf(__instance);
                if (a == null || a.ResistanceCondition == 0) return;
                var dst = new Il2CppSystem.Collections.Generic.Dictionary<int, int>();
                if (__result != null) foreach (var kv in __result) dst[kv.Key] = kv.Value;
                foreach (var c in GroupMembers(a.ResistanceCondition)) if (!dst.ContainsKey(c)) dst[c] = 1;
                __result = dst;
            }
            catch (Exception e) { Hooks.WarnOnce("bc-mementomori-protect", e); }
        }

        public static void Worn_Postfix(PlayerCharacterParameter __instance, ref Il2CppSystem.Collections.Generic.List<Last.Data.Master.Condition> __result)
        {
            try
            {
                var a = RelicOf(__instance);
                if (a == null || a.WearConditionGroupId == 0) return;
                var mm = Last.Data.Master.MasterManager.Instance;
                var have = new HashSet<int>();
                var list = new Il2CppSystem.Collections.Generic.List<Last.Data.Master.Condition>();
                if (__result != null) foreach (var c in __result) { list.Add(c); if (c != null) have.Add(c.Id); }
                foreach (var id in GroupMembers(a.WearConditionGroupId))
                {
                    if (have.Contains(id)) continue;
                    var cond = mm.GetData<Last.Data.Master.Condition>(id);
                    if (cond != null) list.Add(cond);
                }
                __result = list;
            }
            catch (Exception e) { Hooks.WarnOnce("bc-mementomori-worn", e); }
        }

        // the relic's answers to the elements (attribute_group rows: element, ResistanceAttributeType)
        public static void Element_Postfix(PlayerCharacterParameter __instance, ref Il2CppSystem.Collections.Generic.Dictionary<int, int> __result)
        {
            try
            {
                var a = RelicOf(__instance);
                if (a == null || a.ResistanceAttribute == 0) return;
                var list = Last.Data.Master.MasterManager.Instance?.GetList<Last.Data.Master.AttributeGroup>();
                if (list == null) return;
                var dst = new Il2CppSystem.Collections.Generic.Dictionary<int, int>();
                if (__result != null) foreach (var kv in __result) dst[kv.Key] = kv.Value;
                foreach (var r in list.Values)
                    if (r != null && r.GroupId == a.ResistanceAttribute)
                        dst[r.AttributeId] = BcBattleRules.ElementAnswer(dst.TryGetValue(r.AttributeId, out int was) ? was : 0, r.TypeId);
                __result = dst;
            }
            catch (Exception e) { Hooks.WarnOnce("bc-mementomori-elements", e); }
        }

        // equip abilities (wear function 62's ability ids) join the character's list after the game rebuilds it
        public static void UpdateParameter_Postfix(Last.Data.User.OwnedCharacterData __instance)
        {
            try
            {
                var a = RelicOf(__instance?.Parameter);
                if (a == null || a.WearFunctionGroupId == 0) return;
                var fg = Last.Data.Master.MasterManager.Instance?.GetData<Last.Data.Master.FunctionGroup>(a.WearFunctionGroupId);
                var list = __instance.EquipmentAbilitys;
                if (fg == null || list == null) return;
                foreach (var (fn, v) in new[] { (fg.Function1Id, fg.Function1Value1), (fg.Function2Id, fg.Function2Value1), (fg.Function3Id, fg.Function3Value1) })
                    if (fn == 62 && v != 0 && !list.Contains(v)) list.Add(v);
            }
            catch (Exception e) { Hooks.WarnOnce("bc-mementomori-abilities", e); }
        }
    }

    // `equipanything` (BC: C3/9B8B and C3/9B99 skip the hand slots' "weapon or shield" and "can this character equip
    // it" tests). The PR decides an item's slots by its parts group (EquipUtility.IsEquipSlot / GetCanEquipSlots on
    // parts_group's equip1..6_possible) and already wears armor in a hand (shields: parts group 2, slots 1-2). In a
    // BC game with the code the head, body and relic groups (3, 4, 5) also allow slots 1-2, set on the game's live
    // PartsGroup rows (and put back otherwise), and the hand lists (ItemFilters.GetEquipItems, the Optimum's too, as
    // C3/9B59 is on the SNES) skip the equip group: anyone may hold anything.
    // Not carried: consumables, Tools and scrolls in a hand. A slot of the PR's holds a weapon or an armor row (Attack,
    // Defense, element and effects are read from one or the other), an `item` row has none of those columns, and what
    // the SNES makes of one is its record read as a weapon's (a Potion's 50 HP is 50 Attack). For the same reason armor
    // in a hand gives its defense, as a shield does, not an attack.
    static class BcEquipAnything
    {
        static readonly int[] Groups = { 3, 4, 5 };
        static bool applied;
        internal static bool TestOn;
        internal static string LastNote = "";

        static bool Wanted => TestOn || (Plugin.BcMode && BcSeeds.Active != null && BcCodes.On("equipanything"));

        internal static void Patch(Harmony h) =>
            Hooks.Patch(h, typeof(Last.Management.ItemFilters), "GetEquipItems", typeof(BcEquipAnything), postfix: nameof(Hand_Postfix));

        // a hand's list: what the bag holds a spare of and the slot takes, whoever may wear it, in the game's order
        public static void Hand_Postfix(Il2CppSystem.Collections.Generic.IEnumerable<OwnedItemData> sourceList, Last.Defaine.EquipSlotType slot,
                                        OwnedCharacterData target, ref Il2CppSystem.Collections.Generic.IEnumerable<OwnedItemData> __result)
        {
            if ((slot != Last.Defaine.EquipSlotType.Slot1 && slot != Last.Defaine.EquipSlotType.Slot2) || !applied || !Wanted) return;
            try
            {
                if (sourceList == null || target == null || __result == null) return;
                var all = new Il2CppSystem.Collections.Generic.List<OwnedItemData>(__result);
                var have = new HashSet<IntPtr>();
                foreach (var it in all) if (it != null) have.Add(it.Pointer);
                bool twoSwords = target.HasTwoSwordStyle;
                var arm = target.GetDominantArm();
                int added = 0;
                foreach (var it in new Il2CppSystem.Collections.Generic.List<OwnedItemData>(sourceList))
                {
                    if (it == null || have.Contains(it.Pointer) || it.Count <= it.EquipCount || (it.Weapon == null && it.Armor == null)) continue;
                    if (it.PartsGroup == null || !Last.Systems.EquipUtility.IsEquipSlot(it.PartsGroup, slot, arm, twoSwords)) continue;
                    all.Add(it);
                    added++;
                }
                if (added == 0) return;
                __result = all.Cast<Il2CppSystem.Collections.Generic.IEnumerable<OwnedItemData>>();
                Added = added;
            }
            catch (Exception e) { Hooks.WarnOnce("bc-equipanything-list", e); }
        }

        internal static int Added;     // tests: how many the last hand list gained

        internal static void Update()
        {
            bool want = Wanted;
            if (want == applied) return;
            try
            {
                var mm = Last.Data.Master.MasterManager.Instance;
                if (mm == null) return;
                int n = 0;
                foreach (var g in Groups)
                {
                    var row = mm.GetData<Last.Data.Master.PartsGroup>(g);
                    if (row == null) continue;
                    row.Equip1Possible = want ? 1 : 0;
                    row.Equip2Possible = want ? 1 : 0;
                    n++;
                }
                applied = want;
                LastNote = $"{n} parts groups {(want ? "allow" : "no longer allow")} the hand slots";
                Kit.Info($"[bc] equipanything: {LastNote}");
            }
            catch (Exception e) { Hooks.WarnOnce("bc-equipanything", e); }
        }
    }
}
