using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using Last.Battle;
using Last.Data.Master;
using Last.Data.User;
using Last.Defaine;
using Last.Management;
using PrKit;

namespace BeyondChaos.PR
{
    // Junction effects that use items by themselves (BC's damage_trigger Auto-Potion and status_trigger
    // Auto-Down / Auto-Revivify / Auto-Remedy; spec_A/B.json). The act is the PR's own item act (BattleActData
    // with the Items command and the item), queued as an interrupt; a party member's uses one from the
    // inventory (exactly one: if the game takes one too, it's given back), a monster's costs nothing.
    //   Auto-Potion   the holder, hurt (not fatally, not by a status tick, not by its own reaction), drinks a
    //                 Potion (the SNES's; a monster: half the time); with Salve, on all its allies
    //   Auto-Down     an ally falls (HP to 0 in an act: Landed.Died): each holder that can act uses a Phoenix Down on it
    //   Auto-Revivify an ally turns Zombie: Holy Water
    //   Auto-Remedy   an ally takes Blind, Poison, Imp, Petrify, Silence or Sap: an item for it
    //   (a monster's ally: half the time). The item is the party's own best for the statuses just taken: one that
    //   cures exactly those, else the one that cures most (BcJunctionMath.BestCure); a monster picks from the
    //   party's bag too, without using it up. Nothing in the bag for it: nothing happens
    static class BcJunctionItems
    {
        internal static int Used;
        static readonly Dictionary<IntPtr, (int Content, int Before)> pending = new Dictionary<IntPtr, (int, int)>();

        internal static void Register(Harmony h)
        {
            BcJunctionActs.After.Add(("items", After));
            BcJunctionActs.After.Add(("items-count", Count));
        }

        static bool Has(BattleUnitData u, string key) => BcJunction.Used(key) && BcJunction.Has(u, key);

        static int Owned(int content)
        {
            try
            {
                var list = UserDataManager.Instance()?.normalOwnedItems;
                if (list == null) return 0;
                foreach (var kv in list) if (kv.Value != null && kv.Value.ContentId == content) return kv.Value.Count;
            }
            catch { }
            return 0;
        }

        // the item act (the self-tests call it)
        internal static BattleActData UseItem(BattleUnitData who, IList<BattleUnitData> targets, int content, string why)
        {
            if (who == null || targets == null || targets.Count == 0 || content <= 0) return null;
            bool party = BcJunction.IsPlayer(who);
            int before = Owned(content);
            if (party && before <= 0) return null;
            var bm = BattlePlugManager.Instance();
            var mm = MasterManager.Instance;
            var c = mm.GetData<Content>(content);
            var cmd = mm.GetData<Command>(BcJunctionFormulas.ItemsCommand);
            if (bm == null || c == null || cmd == null) return null;
            var item = new OwnedItemClient().CreateOwnedItem(c, 1);
            var items = new Il2CppSystem.Collections.Generic.List<OwnedItemData>();
            items.Add(item);
            var arr = new Il2CppInterop.Runtime.InteropTypes.Arrays.Il2CppReferenceArray<BattleUnitData>(targets.Count);
            for (int i = 0; i < targets.Count; i++) arr[i] = targets[i];
            var tt = targets.Count > 1 ? BattleActData.TargetType.AllMember : BattleActData.TargetType.SingleMember;
            var act = new BattleActData(who, arr, cmd, items, BattleActData.ActType.Interrupt, tt, BattleActData.ArmType.Right, false);
            act.isCounter = true;
            BcJunction.Fired(why);
            if (party)
            {
                new OwnedItemClient().RemoveOwnedItem(content, 1);
                pending[act.Pointer] = (content, before);
            }
            bm.BattleActExection.SetBattleActData(act);
            Used++;
            Kit.Info($"{BcJunction.Tag} {why}: {BcJunction.Who(who)} uses item {content} on {string.Join(", ", targets.Select(BcJunction.Who))}");
            return act;
        }

        // a party member's reaction uses exactly one: if the game took one more, it goes back
        static void Count(BcJunctionActs.Act act, List<BcJunctionActs.Landed> units)
        {
            if (!pending.TryGetValue(act.Data.Pointer, out var p)) return;
            pending.Remove(act.Data.Pointer);
            int now = Owned(p.Content);
            if (now < p.Before - 1) new OwnedItemClient().AddOwnedItem(p.Content, p.Before - 1 - now);
        }

        static bool CanAct(BattleUnitData u) =>
            BcJunction.Alive(u) && !new[] { ConditionType.Zombie, ConditionType.Bersak, ConditionType.Confusion, ConditionType.Sleep,
                ConditionType.Stop, ConditionType.Freeze, ConditionType.Mineralization }.Any(c => BcJunction.HasStatus(u, c));

        // the bag's items that touch a status, in its order, with the statuses each touches (the seed's cure_items)
        static IEnumerable<KeyValuePair<int, int>> BagCures()
        {
            var bag = UserDataManager.Instance()?.normalOwnedItems;
            if (bag == null) yield break;
            foreach (var kv in bag)
                if (kv.Value != null && kv.Value.Count > 0 && BcJunctionData.CureItems.TryGetValue(kv.Value.ContentId, out int mask))
                    yield return new KeyValuePair<int, int>(kv.Value.ContentId, mask);
        }

        static readonly ConditionType[] Ailments =
            { ConditionType.Blind, ConditionType.Poison, ConditionType.Kappa, ConditionType.Mineralization, ConditionType.Silence, ConditionType.Mute, ConditionType.Slip };

        static void After(BcJunctionActs.Act act, List<BcJunctionActs.Landed> units)
        {
            bool reaction = act.Command?.Id == BcJunctionFormulas.ItemsCommand && act.Counter;
            foreach (var l in units)
            {
                var t = l.Unit;
                // Auto-Potion
                if (!reaction && l.Damage > 0 && !l.Died && Has(t, "auto_potion") && (BcJunction.IsPlayer(t) || BcJunction.Rng.Next(2) == 0))
                {
                    var on = Has(t, "salve") ? (BcJunction.IsPlayer(t) ? BcJunction.Party() : BcJunction.Enemies()).Where(BcJunction.Alive).ToList()
                                             : new List<BattleUnitData> { t };
                    UseItem(t, on, BcJunctionTriggers.Item("potion"), "Auto-Potion");
                }
                // Auto-Down / Auto-Revivify / Auto-Remedy: one category a change (Wound first). A fall is HP to 0 here:
                // the PR gives Wound after the act (bc-selftest-4: no Phoenix Down for a fallen ally); not with Reraise on
                string key = null;
                var got = new List<ConditionType>();
                if (l.Died && !l.After.Contains(ConditionType.Reraise) && !BcJunctionLast.Standing(t)) { key = "auto_down"; got.Add(ConditionType.UnableFight); }
                else if (l.Gained(ConditionType.Zombie)) { key = "auto_revivify"; got.Add(ConditionType.Zombie); }
                else
                {
                    got = Ailments.Where(l.Gained).ToList();
                    if (got.Count > 0) key = "auto_remedy";
                }
                if (key != null) Cure(t, key, got);
            }
        }

        // a fall outside any act (BcJunctionTicks)
        internal static void Fell(BattleUnitData u, bool reraise)
        {
            if (!reraise && !BcJunctionLast.Standing(u)) Cure(u, "auto_down", new List<ConditionType> { ConditionType.UnableFight });
        }

        // each holder on its side that can act uses the bag's best item for what `t` got
        static void Cure(BattleUnitData t, string key, List<ConditionType> got)
        {
            if (!BcJunction.Used(key)) return;
            int gained = got.Select(BcJunction.StatusIndex).Where(s => s >= 0 && s < 16).Aggregate(0, (mask, s) => mask | 1 << s);
            if (!BcJunction.IsPlayer(t) && BcJunction.Rng.Next(2) != 0) return;
            foreach (var x in (BcJunction.IsPlayer(t) ? BcJunction.Party() : BcJunction.Enemies()).ToList())
            {
                if ((x.Pointer != t.Pointer && !CanAct(x)) || !BcJunction.Has(x, key)) continue;
                UseItem(x, new[] { t }, BcJunctionMath.BestCure(gained, BagCures()), key);
            }
        }
    }
}
