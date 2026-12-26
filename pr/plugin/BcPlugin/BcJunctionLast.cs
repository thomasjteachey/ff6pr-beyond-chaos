using System;
using System.Collections.Generic;
using System.Linq;
using Last.Battle;
using Last.Defaine;
using PrKit;

namespace BeyondChaos.PR
{
    // The junction casts a fighter makes as it falls (BC's patch_junction_death_trigger, C2/4606; spec_B.json):
    //   Final Spiral   Spiraler on its side
    //   Final Summon   its esper's summon, free (a monster: any esper's, once a battle)
    //   Final Ripple   Rippler at whoever felled it: the two trade statuses, so its fall goes to the killer (unless
    //                  the killer is death-protected) and the holder stands again (a monster: once a battle)
    //   Final Fenix    its Reraise raises it, and then Phoenix its side
    // The SNES runs a fallen fighter's queued casts; the PR drops them. So the holder makes a last stand: it is kept
    // at 1 HP, without Wound, only until its casts have landed, and then it falls (BcJunctionTriggers calls Begin when
    // the act that felled it lands). Nothing can fell it earlier, and it can't be brought back by what it casts on
    // others.
    static class BcJunctionLast
    {
        internal const float LongestWait = 30f;      // seconds: a cast the game never ran doesn't keep the holder up

        sealed class Stand
        {
            public BattleUnitData Unit, Killer;
            public readonly List<(IntPtr Act, int Ability, bool Ripple)> Casts = new List<(IntPtr, int, bool)>();
            public float Until;
            public bool Rises;
        }

        static readonly Dictionary<IntPtr, Stand> stands = new Dictionary<IntPtr, Stand>();
        static readonly HashSet<IntPtr> spent = new HashSet<IntPtr>();      // monsters: Summon and Ripple once a battle
        internal static int Stands, Ripples;

        internal static void Register()
        {
            BcJunctionActs.Settle.Add(("last-stand", Landed));
        }

        internal static void BattleStart()
        {
            stands.Clear();
            spent.Clear();
            rising.Clear();
        }

        static bool Has(BattleUnitData u, string key) => BcJunction.Used(key) && BcJunction.Has(u, key);

        // The game raises a fighter with Reraise after the act that felled it, between acts, so this is watched per frame.
        static readonly List<(BattleUnitData Unit, float Until)> rising = new List<(BattleUnitData, float)>();

        internal static void WillRise(BattleUnitData u)
        {
            if (!rising.Any(r => r.Unit.Pointer == u.Pointer)) rising.Add((u, UnityEngine.Time.realtimeSinceStartup + LongestWait));
        }

        static void Risen()
        {
            foreach (var r in rising.ToList())
            {
                bool up = BcJunction.Alive(r.Unit) && !BcJunction.HasStatus(r.Unit, ConditionType.Reraise);
                if (!up && UnityEngine.Time.realtimeSinceStartup < r.Until) continue;
                rising.Remove(r);
                if (up && BcJunctionTriggers.CastWide(r.Unit, BcJunctionTriggers.Spell("phoenix"), true, "Final Fenix") != null) BcJunctionTriggers.DeathCasts++;
            }
        }

        internal static bool Standing(BattleUnitData u) => u != null && stands.ContainsKey(u.Pointer);

        // `dead` has just been felled; the number of casts it gets off (0: it has none and simply falls)
        internal static int Begin(BattleUnitData dead, BattleUnitData killer, bool rises = false)
        {
            var p = dead?.BattleUnitDataInfo?.Parameter;
            if (p == null || Standing(dead)) return 0;
            bool once = BcJunction.IsPlayer(dead) || !spent.Contains(dead.Pointer);
            var stand = new Stand { Unit = dead, Killer = killer, Rises = rises };
            var allies = (BcJunction.IsPlayer(dead) ? BcJunction.Party() : BcJunction.Enemies())
                .Where(u => u.Pointer != dead.Pointer && BcJunction.Alive(u)).ToList();
            bool spiral = allies.Count > 0 && Has(dead, "final_spiral");
            int summon = once && Has(dead, "final_esper") ? BcJunctionTriggers.SummonOf(dead) : 0;
            bool ripple = once && killer != null && killer.Pointer != dead.Pointer && BcJunction.Alive(killer) && Has(dead, "final_ripple");
            if (!spiral && summon <= 0 && !ripple) return 0;
            if (!rises)
            {
                p.CurrentHP = 1;
                BattlePlugManager.Instance()?.BattleConditionController?.InterruptRemoveCondition(dead, ConditionType.UnableFight);
            }
            BcJunctionTriggers.NoSos(dead);
            if (spiral) Add(stand, BcJunctionTriggers.CastAt(dead, allies, BcJunctionTriggers.Spell("spiraler"), true, "Final Spiral"), BcJunctionTriggers.Spell("spiraler"));
            if (summon > 0) Add(stand, BcJunctionTriggers.CastWide(dead, summon, true, "Final Summon"), summon);
            if (ripple) Add(stand, BcJunctionTriggers.Cast(dead, killer, BcJunctionTriggers.Spell("rippler"), true, "Final Ripple"), BcJunctionTriggers.Spell("rippler"), true);
            if (summon > 0 || ripple) spent.Add(dead.Pointer);
            if (stand.Casts.Count == 0) { if (!rises) Fall(stand); return 0; }
            stand.Until = UnityEngine.Time.realtimeSinceStartup + LongestWait;
            stands[dead.Pointer] = stand;
            Stands++;
            return stand.Casts.Count;
        }

        static void Add(Stand stand, BattleActData act, int ability, bool ripple = false)
        {
            if (act != null) stand.Casts.Add((act.Pointer, ability, ripple));
        }

        static void Landed(BcJunctionActs.Act act, List<BcJunctionActs.Landed> units)
        {
            if (stands.Count == 0) return;
            foreach (var stand in stands.Values.ToList())
            {
                int i = act.Attacker?.Pointer == stand.Unit.Pointer
                    ? stand.Casts.FindIndex(c => c.Act == act.Data.Pointer || c.Ability == act.Ability?.Id) : -1;
                if (i >= 0)
                {
                    if (stand.Casts[i].Ripple) Ripple(stand, units);
                    stand.Casts.RemoveAt(i);
                }
                if (stand.Casts.Count == 0) End(stand);
                else if (stand.Unit.BattleUnitDataInfo?.Parameter is { CurrentHP: <= 0 } p) p.CurrentHP = 1;   // hit again meanwhile
            }
        }

        // Rippler landed: the holder's fall goes to the killer
        static void Ripple(Stand stand, List<BcJunctionActs.Landed> units)
        {
            var hit = units.FirstOrDefault(l => l.Unit.Pointer == stand.Killer?.Pointer);
            var killer = stand.Killer?.BattleUnitDataInfo?.Parameter;
            if (hit == null || !hit.Targeted || hit.Missed || killer == null) return;
            Ripples++;
            stand.Rises = true;
            if (!PrKit.Ff6.StatusChanges.Immune(killer, ConditionType.UnableFight)) BcJunctionActs.ChangeHp(stand.Killer, -killer.CurrentHP);
        }

        static void End(Stand stand)
        {
            stands.Remove(stand.Unit.Pointer);
            if (!stand.Rises) Fall(stand);
        }

        static void Fall(Stand stand)
        {
            var p = stand.Unit.BattleUnitDataInfo?.Parameter;
            if (p != null) BcJunctionActs.ChangeHp(stand.Unit, -p.CurrentHP);
        }

        // per frame: who has risen, and a stand whose casts never came ends
        internal static void Update()
        {
            if (rising.Count > 0) Risen();
            if (stands.Count == 0) return;
            float now = UnityEngine.Time.realtimeSinceStartup;
            foreach (var stand in stands.Values.Where(s => now > s.Until).ToList())
            {
                Kit.Info($"{BcJunction.Tag} {BcJunction.Who(stand.Unit)}'s last casts never ran ({string.Join(", ", stand.Casts.Select(c => c.Ability))}): it falls");
                End(stand);
            }
        }
    }
}
