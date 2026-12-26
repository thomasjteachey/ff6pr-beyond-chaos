using System;
using System.Text.RegularExpressions;
using HarmonyLib;
using Last.Data.User;
using PrKit;
using UnityEngine;
using UnityEngine.UI;
using HeaderView = Serial.FF6.UI.KeyInput.AbilityCharaStatusView;
using Status = Serial.FF6.UI.KeyInput.StatusDetailsController;

namespace BeyondChaos.PR
{
    // `mementomori`: the Status screen names the character's innate relic a line above the class name (BC: C3/5FC2 ->
    // C3/FFA5, "one row higher than statuses/class name"), nothing for a character without one. The line is a copy of
    // the class name's own text, kept as its child, so nothing else on the screen moves.
    static class BcMementoLine
    {
        const string LineName = "BcInnateRelic";
        internal static string Shown = "";      // tests: the last line drawn

        internal static void Patch(Harmony h)
        {
            // not UpdateView: it's tiny, and its machine code is shared with other methods
            Hooks.Patch(h, typeof(Status), "SetParameter", typeof(BcMementoLine), postfix: nameof(Status_Postfix));
            Hooks.Patch(h, typeof(Status), "InitDisplay", typeof(BcMementoLine), postfix: nameof(Status_Postfix));
        }

        public static void Status_Postfix(Status __instance)
        {
            try
            {
                if (!Hooks.IsA<Status>(__instance)) return;
                var header = __instance.statusController;
                Show(header?.view, header?.targetData);
            }
            catch (Exception e) { Hooks.WarnOnce("bc-mementomori-line", e); }
        }

        static void Show(HeaderView view, OwnedCharacterData who)
        {
            var job = view?.JobNameText;
            if (job == null) return;
            var ids = BcMementoMori.ContentsOf(who);
            var line = job.transform.Find(LineName)?.GetComponent<Text>();
            Shown = ids.Length == 0 ? "" : Regex.Replace(GameText.Get(Master.Get<Last.Data.Master.Content>(ids[0])?.MesIdName) ?? "", "<[^>]*>", "");
            if (Shown == "")
            {
                if (line != null) line.gameObject.SetActive(false);
                return;
            }
            line ??= Build(job);
            line.text = Shown;
            line.gameObject.SetActive(true);
        }

        static Text Build(Text job)
        {
            var go = UnityEngine.Object.Instantiate(job.gameObject);
            go.name = LineName;
            go.transform.SetParent(job.transform, false);
            var line = go.GetComponent<Text>();
            line.horizontalOverflow = HorizontalWrapMode.Overflow;
            line.raycastTarget = false;
            var at = go.GetComponent<RectTransform>();
            at.anchorMin = at.anchorMax = at.pivot = new Vector2(0, 0.5f);
            at.sizeDelta = job.rectTransform.rect.size;
            at.localScale = Vector3.one;
            at.anchoredPosition = new Vector2(0, job.fontSize * 1.2f);
            return line;
        }
    }
}
