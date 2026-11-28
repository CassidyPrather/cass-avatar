using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using Wirenook.Assets.Editor;

namespace Wirenook.Cass.Editor
{
    /// <summary>
    /// Writes down what a built variant does about being drawn: its synced
    /// parameters in order, its FX layers in order, the layer of the
    /// invisible switch state by state, and every animation anywhere that
    /// switches a renderer or an object with one, or exchanges a material.
    /// For comparing two builds when hiding works on one and not the other.
    /// </summary>
    public static class PresenceDump
    {
        /// <returns>The path of the text written, under dist/presence-dump.</returns>
        public static string Write(string slug, string tag)
        {
            var report = CassBuild.Measure(slug, out var built);
            try
            {
                var text = new StringBuilder();
                var platform = WirenookPlatform.Name(WirenookPlatform.Current);
                text.AppendLine(slug + " for " + platform + ": " + report.performanceRank);

                var descriptor = built.GetComponent<VRCAvatarDescriptor>();
                text.AppendLine().AppendLine("== expression parameters");
                var index = 0;
                var bit = 0;
                foreach (var parameter in descriptor.expressionParameters.parameters)
                {
                    var bits = !parameter.networkSynced ? 0 : parameter.valueType == VRC.SDK3.Avatars.ScriptableObjects.VRCExpressionParameters.ValueType.Bool ? 1 : 8;
                    text.AppendLine(index++ + " " + parameter.name + " " + parameter.valueType + (parameter.networkSynced ? " synced at bit " + bit : " local") +
                                    " default " + parameter.defaultValue + (parameter.saved ? " saved" : ""));
                    bit += bits;
                }

                var fx = descriptor.baseAnimationLayers.First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController as AnimatorController;
                text.AppendLine().AppendLine("== animator parameters that matter");
                foreach (var parameter in fx.parameters.Where(parameter => parameter.name == "IsLocal" || parameter.name.StartsWith("WN/") || parameter.name.StartsWith("Circle/")))
                    text.AppendLine(parameter.name + " " + parameter.type + " default " + (parameter.type == AnimatorControllerParameterType.Float ? parameter.defaultFloat.ToString() :
                        parameter.type == AnimatorControllerParameterType.Int ? parameter.defaultInt.ToString() : parameter.defaultBool.ToString()));

                text.AppendLine().AppendLine("== FX layers");
                for (var i = 0; i < fx.layers.Length; i++)
                    text.AppendLine(i + " " + fx.layers[i].name + " weight " + fx.layers[i].defaultWeight + " " + fx.layers[i].blendingMode +
                                    " states " + fx.layers[i].stateMachine.states.Length);

                foreach (var layer in fx.layers.Where(layer => layer.name == "Unseen"))
                {
                    text.AppendLine().AppendLine("== the layer " + layer.name + ", default state " + layer.stateMachine.defaultState?.name);
                    foreach (var child in layer.stateMachine.states)
                    {
                        var state = child.state;
                        text.AppendLine("state " + state.name + " motion " + (state.motion != null ? state.motion.name : "none") + " wd " + state.writeDefaultValues);
                        foreach (var transition in state.transitions) text.AppendLine("  -> " + Describe(transition));
                    }

                    foreach (var transition in layer.stateMachine.anyStateTransitions) text.AppendLine("any -> " + Describe(transition));
                }

                text.AppendLine().AppendLine("== every animation that switches or re-materials something");
                for (var i = 0; i < fx.layers.Length; i++)
                {
                    foreach (var child in States(fx.layers[i].stateMachine))
                    {
                        foreach (var clip in Clips(child.motion))
                        {
                            foreach (var binding in AnimationUtility.GetCurveBindings(clip))
                            {
                                var switches = binding.propertyName == "m_Enabled" || binding.propertyName == "m_IsActive";
                                var says = binding.path == "" && binding.propertyName.StartsWith("WN/");
                                if (!switches && !says) continue;
                                var curve = AnimationUtility.GetEditorCurve(clip, binding);
                                text.AppendLine(i + " " + fx.layers[i].name + " / " + child.name + " / " + clip.name + ": " + binding.path + " " + binding.type.Name + "." +
                                                binding.propertyName + " = " + string.Join(",", curve.keys.Select(key => key.value.ToString("0.##")).Distinct()) +
                                                " for " + (curve.length > 0 ? curve[curve.length - 1].time.ToString("0.###") : "0") + " s");
                            }

                            foreach (var binding in AnimationUtility.GetObjectReferenceCurveBindings(clip))
                            {
                                var keys = AnimationUtility.GetObjectReferenceCurve(clip, binding);
                                text.AppendLine(i + " " + fx.layers[i].name + " / " + child.name + " / " + clip.name + ": " + binding.path + " " + binding.type.Name + "." +
                                                binding.propertyName + " = " + string.Join(",", keys.Select(key => key.value != null ? key.value.name : "null").Distinct()));
                            }
                        }
                    }
                }

                text.AppendLine().AppendLine("== renderers as the build rests");
                foreach (var renderer in built.GetComponentsInChildren<Renderer>(true))
                    text.AppendLine(AnimationUtility.CalculateTransformPath(renderer.transform, built.transform) + " " + renderer.GetType().Name +
                                    (renderer.enabled ? " on" : " OFF") + (renderer.gameObject.activeInHierarchy ? "" : " (object off)") +
                                    " bounds " + renderer.bounds.size.ToString("0.00") + " materials " +
                                    string.Join(",", renderer.sharedMaterials.Select(material => material != null ? material.name + "<" + material.shader.name + ">" : "null")));

                var folder = "dist/presence-dump";
                Directory.CreateDirectory(folder);
                var path = folder + "/" + slug + "-" + platform + (string.IsNullOrEmpty(tag) ? "" : "-" + tag) + ".txt";
                File.WriteAllText(path, text.ToString());
                return path;
            }
            finally
            {
                Object.DestroyImmediate(built);
                nadena.dev.ndmf.AvatarProcessor.CleanTemporaryAssets();
            }
        }

        /// <summary>
        /// Plays the invisible switch in the avatar the SDK built last, out
        /// of the bundle it would have sent: the bundle's own FX controller
        /// on the bundle's own objects, as a stranger's client and as the
        /// wearer's, with the switch off, on and off again. Says after each
        /// which renderers would draw.
        /// </summary>
        public static string PlayLatestBundle()
        {
            var folder = Path.Combine(Path.GetTempPath(), "VRChat");
            var latest = new DirectoryInfo(folder).GetFiles("*.vrca", SearchOption.AllDirectories)
                .OrderByDescending(file => file.LastWriteTimeUtc).FirstOrDefault();
            if (latest == null) return "no bundle under " + folder;
            var bundle = AssetBundle.LoadFromFile(latest.FullName);
            if (bundle == null) return "could not open " + latest.FullName;
            GameObject instance = null;
            try
            {
                var prefab = bundle.LoadAllAssets<GameObject>().First();
                instance = Object.Instantiate(prefab);
                instance.hideFlags = HideFlags.HideAndDontSave;
                var descriptor = instance.GetComponent<VRCAvatarDescriptor>();
                var fx = descriptor.baseAnimationLayers.First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController;
                var animator = instance.GetComponent<Animator>();
                animator.runtimeAnimatorController = fx;
                // Nothing is in view of anything here, and an animator that culls would then
                // move through its states and write none of what they animate.
                var culling = animator.cullingMode;
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                animator.Rebind();
                animator.Update(0f);

                var text = new StringBuilder();
                text.AppendLine("bundle: " + latest.FullName + " (" + latest.LastWriteTime.ToString("yyyy-MM-dd HH:mm") + "), " + prefab.name);
                text.AppendLine("its animator's own culling mode is " + culling);
                text.AppendLine("parameters: " + string.Join(", ", animator.parameters
                    .Where(parameter => parameter.name == "IsLocal" || parameter.name == "WN/Unseen" || parameter.name == "WN/Hidden" || parameter.name == "WN/Drawn")
                    .Select(parameter => parameter.name + " " + parameter.type)));

                void Step(string when)
                {
                    for (var time = 0f; time < 0.5f; time += 1f / 72f) animator.Update(1f / 72f);
                    var renderers = instance.GetComponentsInChildren<Renderer>(true);
                    var drawing = renderers.Where(renderer => renderer.enabled && renderer.gameObject.activeInHierarchy &&
                                                              renderer.sharedMaterials.Any(material => material != null && material.name != "nothing")).ToList();
                    var unseen = animator.GetLayerIndex("Unseen");
                    var info = animator.GetCurrentAnimatorStateInfo(unseen);
                    text.AppendLine("  layer " + unseen + " of " + animator.layerCount + " in " +
                                    string.Join("/", new[] { "Loading", "Not drawn", "Drawn", "Drawn as a spectre", "Drawn as an apparition" }.Where(info.IsName)) +
                                    " at " + info.normalizedTime.ToString("0.00") + ", IsLocal " + animator.GetBool("IsLocal") + ", WN/Unseen " + animator.GetBool("WN/Unseen") +
                                    ", WN/Hidden " + animator.GetFloat("WN/Hidden") + ", weight " + animator.GetLayerWeight(unseen) + ", initialised " + animator.isInitialized);
                    text.AppendLine(when + ": " + drawing.Count + " of " + renderers.Length + " renderers would draw (" +
                                    string.Join(", ", drawing.Select(renderer => renderer.name + " in " + string.Join("/", renderer.sharedMaterials
                                        .Where(material => material != null).Select(material => material.name).Distinct()) + Spectral(renderer)).Take(6)) + "); switched on: " +
                                    renderers.Count(renderer => renderer.enabled && renderer.gameObject.activeInHierarchy));
                }

                animator.SetBool("IsLocal", false);
                Step("a stranger, switch off");
                animator.SetBool("WN/Unseen", true);
                Step("a stranger, switch on");
                animator.SetBool("WN/Unseen", false);
                Step("a stranger, switch off again");
                animator.SetBool("IsLocal", true);
                animator.SetBool("WN/Unseen", true);
                Step("the wearer, switch on");
                return text.ToString();
            }
            finally
            {
                if (instance != null) Object.DestroyImmediate(instance);
                bundle.Unload(true);
            }
        }

        /// <summary>The same play, on a fresh build of a variant that has not been through the SDK's packing.</summary>
        public static string Play(string slug)
        {
            CassBuild.Measure(slug, out var built);
            try
            {
                var descriptor = built.GetComponent<VRCAvatarDescriptor>();
                var fx = descriptor.baseAnimationLayers.First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController;
                var animator = built.GetComponent<Animator>();
                animator.runtimeAnimatorController = fx;
                // Nothing is in view of anything here, and an animator that culls would then
                // move through its states and write none of what they animate.
                var culling = animator.cullingMode;
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                animator.Rebind();
                animator.Update(0f);
                var text = new StringBuilder();
                text.AppendLine(slug + ", built here; its animator's own culling mode is " + culling);
                void Step(string when)
                {
                    for (var time = 0f; time < 0.5f; time += 1f / 72f) animator.Update(1f / 72f);
                    var renderers = built.GetComponentsInChildren<Renderer>(true);
                    var drawing = renderers.Where(renderer => renderer.enabled && renderer.gameObject.activeInHierarchy &&
                                                              renderer.sharedMaterials.Any(material => material != null && material.name != "nothing")).ToList();
                    var unseen = animator.GetLayerIndex("Unseen");
                    var info = animator.GetCurrentAnimatorStateInfo(unseen);
                    text.AppendLine("  layer " + unseen + " of " + animator.layerCount + " in " +
                                    string.Join("/", new[] { "Loading", "Not drawn", "Drawn", "Drawn as a spectre", "Drawn as an apparition" }.Where(info.IsName)) +
                                    " at " + info.normalizedTime.ToString("0.00") + ", IsLocal " + animator.GetBool("IsLocal") + ", WN/Unseen " + animator.GetBool("WN/Unseen") +
                                    ", WN/Hidden " + animator.GetFloat("WN/Hidden") + ", weight " + animator.GetLayerWeight(unseen) + ", initialised " + animator.isInitialized);
                    text.AppendLine(when + ": " + drawing.Count + " of " + renderers.Length + " renderers would draw (" +
                                    string.Join(", ", drawing.Select(renderer => renderer.name + " in " + string.Join("/", renderer.sharedMaterials
                                        .Where(material => material != null).Select(material => material.name).Distinct()) + Spectral(renderer)).Take(6)) + "); switched on: " +
                                    renderers.Count(renderer => renderer.enabled && renderer.gameObject.activeInHierarchy));
                }

                animator.SetBool("IsLocal", false);
                Step("a stranger, switch off");
                animator.SetBool("WN/Unseen", true);
                Step("a stranger, switch on");
                animator.SetBool("WN/Unseen", false);
                Step("a stranger, switch off again");
                animator.SetBool("IsLocal", true);
                animator.SetBool("WN/Unseen", true);
                Step("the wearer, switch on");
                return text.ToString();
            }
            finally
            {
                Object.DestroyImmediate(built);
                nadena.dev.ndmf.AvatarProcessor.CleanTemporaryAssets();
            }
        }

        private static string Spectral(Renderer renderer)
        {
            var block = new MaterialPropertyBlock();
            renderer.GetPropertyBlock(block);
            return block.HasFloat("_WirenookSpectral") ? " spectral " + block.GetFloat("_WirenookSpectral") : "";
        }

        private static string Describe(AnimatorStateTransition transition)
        {
            return (transition.destinationState != null ? transition.destinationState.name : transition.isExit ? "exit" : "?") + " when " +
                   (transition.conditions.Length == 0 ? "always" : string.Join(" and ", transition.conditions.Select(condition =>
                       condition.parameter + " " + condition.mode + " " + condition.threshold))) +
                   (transition.hasExitTime ? " after " + transition.exitTime : "") + " over " + transition.duration + (transition.canTransitionToSelf ? " (to self)" : "");
        }

        private static IEnumerable<AnimatorState> States(AnimatorStateMachine machine)
        {
            foreach (var child in machine.states) yield return child.state;
            foreach (var sub in machine.stateMachines)
            foreach (var state in States(sub.stateMachine))
                yield return state;
        }

        private static IEnumerable<AnimationClip> Clips(Motion motion)
        {
            if (motion is AnimationClip clip) yield return clip;
            else if (motion is BlendTree tree)
                foreach (var child in tree.children)
                foreach (var inner in Clips(child.motion))
                    yield return inner;
        }
    }
}
