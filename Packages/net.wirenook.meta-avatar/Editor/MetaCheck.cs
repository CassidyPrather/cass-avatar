using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Wirenook.Assets.Editor;
using Wirenook.Cass.Core;
using Wirenook.Cass.Editor;

namespace Wirenook.Meta.Editor
{
    /// <summary>
    /// Plays a look's FX controller on a copy of the figure dressed in that
    /// look, as a build dresses it, through every gesture of either hand and
    /// both together, and reads which mask is showing: the one Spec/masks.json
    /// names, the right hand winning, and the look's own with no gesture.
    /// Then the switch: off puts them all away, on brings them back. In the
    /// editor, with the animator stepped by hand; not in a client.
    /// </summary>
    public static class MetaCheck
    {
        private const float Step = 1f / 60f;

        [MenuItem("Tools/Wirenook/Meta/Verify Masks")]
        public static string Masks()
        {
            var text = new StringBuilder();
            var problems = new List<string>();
            var map = ((JObject)JObject.Parse(File.ReadAllText(MetaBuild.Package + "/Spec/masks.json"))["expressions"]).Properties()
                .ToDictionary(pair => pair.Name, pair => (string)pair.Value);
            var gestures = CassSpec.Gestures();
            var (holderName, bones) = MetaBuild.Masks();

            foreach (var look in MetaBuild.LooksWithMasks())
            {
                var figure = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(MetaBuild.RootPath));
                try
                {
                    PrefabUtility.UnpackPrefabInstance(figure, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
                    MetaBuild.UseLook(figure, look.Key);
                    MetaBuild.WearMasks(figure, look.Key);
                    var animator = figure.GetComponent<Animator>() ?? figure.AddComponent<Animator>();
                    animator.runtimeAnimatorController = AssetDatabase.LoadAssetAtPath<RuntimeAnimatorController>(MetaBuild.LookFxPath(look.Key));
                    // The figure's own animator culls what is not on a camera, and nothing is in the editor.
                    animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                    animator.Rebind();

                    var holder = FeaturePrefab.Find(figure, holderName);
                    var masks = bones.ToDictionary(pair => pair.Key, pair => FeaturePrefab.Find(figure, pair.Value));
                    float Scale(Transform bone, string axis) =>
                        axis.EndsWith("x") ? bone.localScale.x : axis.EndsWith("y") ? bone.localScale.y : bone.localScale.z;

                    // How much of a mask is there: the lesser of its width and its depth.
                    // Put away, both are nothing, and it is a line no side draws.
                    float Width(Transform bone) => MetaBuild.Folded(bone, figure.transform).Min(axis => Scale(bone, axis));

                    string Showing()
                    {
                        var shown = masks.Where(pair => Width(pair.Value) > 0.99f).Select(pair => pair.Key).ToList();
                        var stray = masks.Where(pair => MetaBuild.Folded(pair.Value, figure.transform).Max(axis => Scale(pair.Value, axis)) > 0.01f &&
                                                        Width(pair.Value) <= 0.99f).Select(pair => pair.Key).ToList();
                        return shown.Count == 1 && stray.Count == 0 ? shown[0] : "[" + string.Join(", ", shown.Concat(stray)) + "]";
                    }

                    void Run(float seconds)
                    {
                        for (var elapsed = 0f; elapsed < seconds; elapsed += Step) animator.Update(Step);
                    }

                    void Hands(int left, int right)
                    {
                        animator.SetInteger("GestureLeft", left);
                        animator.SetInteger("GestureRight", right);
                    }

                    var cases = 0;
                    var swapped = false;
                    animator.SetBool(MetaBuild.MaskParameter, true);
                    Run(0.5f);
                    if (Showing() != look.Value) problems.Add(look.Key + ": with no gesture it shows " + Showing() + ", not " + look.Value + ".");

                    foreach (var left in Enumerable.Range(0, 8))
                    foreach (var right in Enumerable.Range(0, 8))
                    {
                        Hands(left, right);
                        Run(0.5f);
                        cases++;
                        var expected = gestures.Right.TryGetValue(right, out var byRight) ? map[byRight]
                            : gestures.Left.TryGetValue(left, out var byLeft) ? map[byLeft] : look.Value;
                        if (Showing() != expected)
                            problems.Add(look.Key + ": left " + left + ", right " + right + " shows " + Showing() + ", not " + expected + ".");
                        if (expected != look.Value) swapped = true;
                    }

                    // Half way through a swap, the one going is gone and the one coming has not come.
                    Hands(0, 0);
                    Run(0.5f);
                    var away = gestures.Right.First(pair => map[pair.Value] != look.Value);
                    Hands(0, away.Key);
                    Run(0.15f);
                    var midway = masks.Values.Max(Width);
                    if (midway > 0.35f) problems.Add(look.Key + ": half way through a swap a mask is still " + midway.ToString("0.00") + " of its width.");

                    animator.SetBool(MetaBuild.MaskParameter, false);
                    Run(0.6f);
                    if (holder.localScale.x > 0.01f) problems.Add(look.Key + ": with the mask switched off the masks are not put away.");
                    animator.SetBool(MetaBuild.MaskParameter, true);
                    Run(0.6f);
                    if (holder.localScale.x < 0.99f) problems.Add(look.Key + ": switched back on, the masks do not come back.");

                    var menu = figure.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == MetaBuild.MaskMenuName);
                    if (menu == null) problems.Add(look.Key + ": the build adds no Mask entry to the menu.");
                    text.AppendLine(look.Key + ": rests in " + look.Value + "; " + cases + " pairs of gestures each show the mask they should" +
                                    (swapped ? "" : " (none of them swaps?)") + "; a swap is " + midway.ToString("0.00") + " wide half way; the switch puts them away and back");
                }
                finally
                {
                    Object.DestroyImmediate(figure);
                }
            }

            var report = text + (problems.Count == 0 ? "ok" : "FAILED\n  " + string.Join("\n  ", problems.Distinct().Take(40)));
            Debug.Log("[meta] " + report);
            return report;
        }
    }
}
