using System.Linq;
using System.Text;
using nadena.dev.ndmf;
using UnityEditor;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Reads back what a build left in an avatar's FX controller: its layers,
    /// and what the clips whose names match a fragment animate. For checking
    /// that a feature's animation arrived, and arrived pointing at objects
    /// that exist, without a picture.
    /// </summary>
    public static class FxProbe
    {
        /// <returns>The built variant's FX layers, in order, with their states.</returns>
        public static string Layers(string slug)
        {
            return Probe(slug, (built, fx, text) =>
            {
                for (var i = 0; i < fx.layers.Length; i++)
                {
                    var layer = fx.layers[i];
                    text.AppendLine(i + " " + layer.name + ": " +
                                    string.Join(", ", layer.stateMachine.states.Select(state => state.state.name)));
                }
            });
        }

        /// <returns>
        /// Every curve of every clip whose name contains <paramref name="fragment"/>:
        /// its path, property, first value, and whether the path leads to an
        /// object in the built avatar.
        /// </returns>
        public static string Clips(string slug, string fragment)
        {
            return Probe(slug, (built, fx, text) =>
            {
                foreach (var clip in fx.animationClips.Where(clip => clip != null && clip.name.Contains(fragment)).Distinct())
                {
                    text.AppendLine(clip.name + " (" + clip.length.ToString("0.###") + " s)");
                    foreach (var binding in AnimationUtility.GetCurveBindings(clip))
                    {
                        var found = binding.type == typeof(Animator) || built.transform.Find(binding.path) != null;
                        text.AppendLine("  " + (found ? "" : "MISSING ") + binding.path + " : " + binding.type.Name + "." +
                                        binding.propertyName + " = " +
                                        AnimationUtility.GetEditorCurve(clip, binding).Evaluate(0f).ToString("0.####"));
                    }
                }
            });
        }

        /// <returns>
        /// Every renderer in the built variant: its materials, root bone and
        /// bounds, and how many of its bones have a path containing
        /// <paramref name="fragment"/>. For seeing what a build merged.
        /// </returns>
        public static string Renderers(string slug, string fragment)
        {
            return Probe(slug, (built, fx, text) =>
            {
                foreach (var renderer in built.GetComponentsInChildren<Renderer>(true))
                {
                    text.Append(AnimationUtility.CalculateTransformPath(renderer.transform, built.transform) + " [" + renderer.GetType().Name + "] " +
                                string.Join(", ", renderer.sharedMaterials.Select(material => material == null ? "null" : material.name)));
                    if (renderer is SkinnedMeshRenderer skin)
                    {
                        var matching = skin.bones.Where(bone => bone != null)
                            .Select(bone => AnimationUtility.CalculateTransformPath(bone, built.transform))
                            .Where(path => path.Contains(fragment)).ToList();
                        text.Append("  root " + (skin.rootBone == null ? "none" : skin.rootBone.name) + "  bounds " + skin.localBounds.size +
                                    "  bones " + skin.bones.Length + ", " + matching.Count + " matching" +
                                    (matching.Count > 0 ? " (" + string.Join("; ", matching.Take(4)) + ")" : ""));
                    }

                    text.AppendLine();
                }
            });
        }

        /// <returns>Every object in the built variant whose name contains <paramref name="fragment"/>, with its scale and components.</returns>
        public static string Objects(string slug, string fragment)
        {
            return Probe(slug, (built, fx, text) =>
            {
                foreach (var found in built.GetComponentsInChildren<Transform>(true).Where(candidate => candidate.name.Contains(fragment)))
                {
                    text.AppendLine(AnimationUtility.CalculateTransformPath(found, built.transform) + "  scale " + found.localScale +
                                    (found.gameObject.activeSelf ? "" : "  (inactive)") + "  [" +
                                    string.Join(", ", found.GetComponents<Component>().Select(component => component.GetType().Name)) + "]");
                }
            });
        }

        /// <returns>
        /// Every VRChat constraint in the built variant on an object whose
        /// path contains <paramref name="fragment"/>: its kind, settings and
        /// sources, each source by path. For checking what a build left an
        /// object following once it has moved and merged the hierarchy.
        /// </returns>
        public static string Constraints(string slug, string fragment)
        {
            return Probe(slug, (built, fx, text) =>
            {
                string PathOf(Transform transform) => transform == null ? "(none)"
                    : transform == built.transform ? "(avatar root)"
                    : transform.IsChildOf(built.transform) ? AnimationUtility.CalculateTransformPath(transform, built.transform)
                    : "(outside) " + transform.name;

                foreach (var constraint in built.GetComponentsInChildren<VRC.Dynamics.VRCConstraintBase>(true))
                {
                    var path = PathOf(constraint.transform);
                    if (!path.Contains(fragment)) continue;
                    var local = constraint.transform;
                    text.AppendLine(path + "  [" + constraint.GetType().Name + "] local " + local.localPosition.ToString("0.###") + " " +
                                    local.localEulerAngles.ToString("0.#") + " active " + constraint.IsActive + " locked " + constraint.Locked +
                                    " frozen " + constraint.FreezeToWorld + " solveInLocal " + constraint.SolveInLocalSpace +
                                    " target " + PathOf(constraint.TargetTransform));
                    foreach (var source in constraint.Sources)
                    {
                        text.AppendLine("    " + PathOf(source.SourceTransform) + " weight " + source.Weight +
                                        " parentPos " + source.ParentPositionOffset.ToString("0.###") + " parentRot " +
                                        source.ParentRotationOffset.ToString("0.#"));
                    }
                }
            });
        }

        /// <returns>
        /// Every contact in the built variant whose path contains
        /// <paramref name="fragment"/>: its tags, radius, scale and facing,
        /// and for a receiver the parameters it writes and whether the FX
        /// controller has them. Pairs a receiver with the senders that share
        /// a tag.
        /// </returns>
        public static string Contacts(string slug, string fragment)
        {
            return Probe(slug, (built, fx, text) =>
            {
                var names = fx.parameters.ToDictionary(parameter => parameter.name, parameter => parameter.type);
                foreach (var contact in built.GetComponentsInChildren<VRC.Dynamics.ContactBase>(true))
                {
                    var path = AnimationUtility.CalculateTransformPath(contact.transform, built.transform);
                    if (!path.Contains(fragment)) continue;
                    var root = contact.rootTransform != null ? contact.rootTransform : contact.transform;
                    text.AppendLine(path + "  [" + contact.GetType().Name + "] tags " + string.Join(",", contact.collisionTags) +
                                    " radius " + contact.radius + " offset " + contact.position.ToString("0.###") +
                                    " root " + (root == contact.transform ? "(self)" : root.name) +
                                    " lossyScale " + root.lossyScale.ToString("0.###") + " rot " + root.rotation.eulerAngles.ToString("0.#") +
                                    " active " + contact.gameObject.activeInHierarchy + " enabled " + contact.enabled +
                                    " localOnly " + contact.localOnly);
                    if (contact is VRC.Dynamics.ContactReceiver receiver)
                    {
                        text.AppendLine("    parameter '" + receiver.parameter + "' type " + receiver.receiverType +
                                        " advanced " + receiver.advancedParameters + " self " + receiver.allowSelf + " others " + receiver.allowOthers);
                        foreach (var suffix in new[] { "", "_SenderLocalPositionX", "_SenderLocalPositionY", "_SenderLocalPositionZ" })
                        {
                            var name = receiver.parameter + suffix;
                            text.AppendLine("      " + name + ": " + (names.TryGetValue(name, out var type) ? type.ToString() : "NOT IN FX"));
                        }
                    }
                }
            });
        }

        /// <summary>
        /// Builds a variant with one more feature prefab placed on it, for
        /// trying a feature before any variant carries it.
        /// </summary>
        /// <returns>The build's rank and counts, and the FX layers and clip curves whose names contain <paramref name="fragment"/>.</returns>
        public static string Try(string slug, string featurePrefabPath, string fragment)
        {
            var built = Object.Instantiate(CassBuild.LoadVariant(slug));
            built.name = slug;
            try
            {
                var feature = AssetDatabase.LoadAssetAtPath<GameObject>(featurePrefabPath);
                if (feature == null) throw new System.IO.FileNotFoundException("No such prefab.", featurePrefabPath);
                // A plain copy: the build does not take prefab instances.
                Object.Instantiate(feature, built.transform).name = feature.name;
                AvatarProcessor.ProcessAvatar(built);

                var stats = new VRC.SDKBase.Validation.Performance.Stats.AvatarPerformanceStats(false);
                VRC.SDKBase.Validation.Performance.AvatarPerformance.CalculatePerformanceStats(slug, built, stats,
                    Wirenook.Assets.Editor.WirenookPlatform.IsMobile);
                var text = new StringBuilder();
                text.AppendLine(stats.GetPerformanceRatingForCategory(VRC.SDKBase.Validation.Performance.AvatarPerformanceCategory.Overall) +
                                ", " + stats.polyCount + " triangles, " + stats.skinnedMeshCount + " skinned + " + stats.meshCount +
                                " static meshes, " + stats.materialCount + " material slots, " + stats.boneCount + " bones, " +
                                stats.constraintsCount + " constraints, " + stats.contactCount + " contacts, " +
                                built.GetComponent<VRCAvatarDescriptor>().expressionParameters.CalcTotalCost() + " synced bits");

                var fx = built.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers
                    .First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX)
                    .animatorController as UnityEditor.Animations.AnimatorController;
                foreach (var layer in fx.layers.Where(layer => layer.name.Contains(fragment)))
                    text.AppendLine("layer " + layer.name + ": " + string.Join(", ", layer.stateMachine.states.Select(state => state.state.name)));
                foreach (var clip in fx.animationClips.Where(clip => clip != null && clip.name.Contains(fragment)).Distinct())
                {
                    var bindings = AnimationUtility.GetCurveBindings(clip);
                    var missing = bindings.Count(binding => binding.type != typeof(Animator) && built.transform.Find(binding.path) == null);
                    text.AppendLine("clip " + clip.name + ": " + bindings.Length + " curves, " + missing + " to missing objects");
                }

                return text.ToString();
            }
            finally
            {
                Object.DestroyImmediate(built);
                AvatarProcessor.CleanTemporaryAssets();
            }
        }

        /// <returns>
        /// The built variant's expression parameters and its menu, folder by
        /// folder, each control with the parameter and value it sets; then
        /// the parameters one of its playable layers ("Base", "FX", ...)
        /// declares. For checking that a menu choice reaches the animator
        /// under the same name.
        /// </returns>
        public static string Menu(string slug, string playable)
        {
            return Probe(slug, (built, fx, text) =>
            {
                var descriptor = built.GetComponent<VRCAvatarDescriptor>();
                text.AppendLine("expression parameters:");
                foreach (var parameter in descriptor.expressionParameters.parameters.Where(parameter => !string.IsNullOrEmpty(parameter.name)))
                {
                    text.AppendLine("  " + parameter.name + " (" + parameter.valueType + (parameter.networkSynced ? ", synced" : ", local") +
                                    (parameter.saved ? ", saved" : "") + ") default " + parameter.defaultValue);
                }

                void List(VRC.SDK3.Avatars.ScriptableObjects.VRCExpressionsMenu menu, string indent)
                {
                    foreach (var control in menu.controls)
                    {
                        text.AppendLine(indent + control.name + " [" + control.type + "]" +
                                        (string.IsNullOrEmpty(control.parameter?.name) ? "" : " " + control.parameter.name + " = " + control.value));
                        if (control.subMenu != null) List(control.subMenu, indent + "  ");
                    }
                }

                text.AppendLine("menu:");
                List(descriptor.expressionsMenu, "  ");

                var type = (VRCAvatarDescriptor.AnimLayerType)System.Enum.Parse(typeof(VRCAvatarDescriptor.AnimLayerType), playable);
                var controller = descriptor.baseAnimationLayers.First(layer => layer.type == type).animatorController
                    as UnityEditor.Animations.AnimatorController;
                text.AppendLine(playable + " parameters: " + (controller == null
                    ? "(no controller)"
                    : string.Join(", ", controller.parameters.Select(parameter => parameter.name + " (" + parameter.type + ")"))));
            });
        }

        /// <summary>
        /// Builds a variant with one more feature prefab on it and lists one
        /// of its playable layers ("Action", "FX", ...): each animator layer
        /// with its weight and states, and where each layer-weight control in
        /// it points after the build has renumbered the layers.
        /// </summary>
        public static string TryPlayable(string slug, string featurePrefabPath, string playable)
        {
            var built = Object.Instantiate(CassBuild.LoadVariant(slug));
            built.name = slug;
            try
            {
                if (!string.IsNullOrEmpty(featurePrefabPath))
                {
                    var feature = AssetDatabase.LoadAssetAtPath<GameObject>(featurePrefabPath);
                    if (feature == null) throw new System.IO.FileNotFoundException("No such prefab.", featurePrefabPath);
                    Object.Instantiate(feature, built.transform).name = feature.name;
                }

                AvatarProcessor.ProcessAvatar(built);
                var type = (VRCAvatarDescriptor.AnimLayerType)System.Enum.Parse(typeof(VRCAvatarDescriptor.AnimLayerType), playable);
                var slot = built.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers.First(layer => layer.type == type);
                var controller = slot.animatorController as UnityEditor.Animations.AnimatorController;
                var text = new StringBuilder();
                text.AppendLine(playable + ": " + (slot.isDefault ? "VRChat's default" : controller != null ? controller.name : "none"));
                if (controller == null) return text.ToString();
                for (var i = 0; i < controller.layers.Length; i++)
                {
                    var layer = controller.layers[i];
                    text.AppendLine(i + " " + layer.name + " (weight " + layer.defaultWeight + "): " +
                                    string.Join(", ", layer.stateMachine.states.Select(state => state.state.name)));
                    foreach (var state in layer.stateMachine.states)
                    {
                        foreach (var fade in state.state.behaviours.OfType<VRCAnimatorLayerControl>())
                        {
                            var target = fade.layer >= 0 && fade.layer < controller.layers.Length ? controller.layers[fade.layer].name : "NOTHING";
                            text.AppendLine("    " + state.state.name + " sets " + fade.playable + " layer " + fade.layer + " (" + target +
                                            ") to " + fade.goalWeight + " over " + fade.blendDuration + " s");
                        }
                    }
                }

                return text.ToString();
            }
            finally
            {
                Object.DestroyImmediate(built);
                AvatarProcessor.CleanTemporaryAssets();
            }
        }

        private static string Probe(string slug, System.Action<GameObject, UnityEditor.Animations.AnimatorController, StringBuilder> read)
        {
            CassBuild.Measure(slug, out var built);
            try
            {
                var fx = built.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers
                    .First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX)
                    .animatorController as UnityEditor.Animations.AnimatorController;
                var text = new StringBuilder();
                read(built, fx, text);
                return text.ToString();
            }
            finally
            {
                Object.DestroyImmediate(built);
                AvatarProcessor.CleanTemporaryAssets();
            }
        }
    }
}
