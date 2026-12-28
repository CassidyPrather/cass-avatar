using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using nadena.dev.modular_avatar.core;
using nadena.dev.ndmf;
using UnityEditor.Animations;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3A.Editor;
using VRC.SDKBase.Validation.Performance;
using Wirenook.Assets.Core;
using Wirenook.Assets.Editor;

namespace Wirenook.Cass.Editor
{
    /// <summary>
    /// Checks a variant the way it would be uploaded: after the build-time
    /// tools have merged, optimised and rewritten it. Several of the avatar's
    /// promises (the MMD mesh name and layer order, the blendshapes trackers
    /// need, the performance rank) are only true or false of that result, so
    /// they cannot be checked on the prefab alone.
    /// </summary>
    public static class CassChecks
    {
        /// <summary>The most synced parameter bits VRChat accepts on an avatar.</summary>
        private const int ParameterBudget = 256;

        /// <summary>Stations VRChat keeps working on one avatar.</summary>
        private const int StationBudget = 6;

        /// <returns>A report ending in "ok" or listing every failed check.</returns>
        public static string Verify(string slug)
        {
            var problems = new List<string>();
            var notes = new List<string>();
            var platform = WirenookPlatform.Current;
            var variant = CassSpec.Variants().Variants.First(candidate => candidate.Slug == slug);
            if (!variant.Platforms.Contains(platform))
                return slug + " (" + WirenookPlatform.Name(platform) + "): not built for this platform" + System.Environment.NewLine + "ok";
            // Not a failure of this checkout: the variant is for whoever holds the asset.
            var absent = variant.Absent();
            if (absent.Count > 0)
                return slug + ": not checked. " + CassPrefabs.Unavailable(variant, absent) + System.Environment.NewLine + "ok";

            WrittenControllers(slug, problems);
            var report = CassBuild.Measure(slug, out var built);
            try
            {
                Policy(slug, report, problems, notes);
                var sharing = CassPrefabs.SharesBlueprintWith(slug);
                if (sharing != null)
                    problems.Add("It holds the same avatar id as " + sharing + ", so uploading one would replace the other. " +
                                 "Run a rebuild, which clears ids a variant inherited from the one it extends.");
                Rank(slug, report, problems);
                // An upload poses the variant for its picture before anything is sent, and a look that asks
                // for what the build cannot give would stop it there.
                var look = CassLook.For(slug);
                if (look != null) problems.AddRange(look.Problems(built));
                // What cass's own model has to keep. Another avatar's root says
                // what its model needs when it is generated.
                if (OnCass(variant))
                {
                    MmdContract(built, problems);
                    Blendshapes(built, problems);
                    problems.AddRange(CassMend.Problems(built, Fx(built)));
                }
                else if (HasFace(slug) && built.transform.Find(CassSpec.Blendshapes().Mesh)?.GetComponent<SkinnedMeshRenderer>() == null)
                {
                    problems.Add("After the build there is no skinned mesh named " + CassSpec.Blendshapes().Mesh + " directly under the avatar root.");
                }

                Away(variant, built, problems);
                Unseen(built, problems);
                Spectres(variant, built, problems);
                Presence(built, problems);
                MenuIcons(built, problems, notes);
                Budgets(built, report, problems);
                Brightness(built, problems);
                RestPose(built, problems);
                if (platform != Platform.Pc)
                {
                    MobileShaders(built, problems);
                    SameParametersAsPc(slug, built, problems);
                }

                SdkValidation(built, problems, notes);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(built);
                AvatarProcessor.CleanTemporaryAssets();
            }

            var summary = slug + " (" + report.platform + "): " + report.performanceRank + ", " + report.triangles + " triangles, " +
                          report.skinnedMeshes + " skinned + " + report.meshes + " static meshes, " +
                          report.materialSlots + " material slots, " + report.bones + " bones, " +
                          report.syncedParameterBits + " synced bits, bounds " + report.bounds + " m" +
                          (report.boundsSettled != report.bounds ? " (" + report.boundsSettled + " m with its constraints settled)" : "") + "\n";
            foreach (var note in notes) summary += "  note: " + note + "\n";
            if (problems.Count == 0) return summary + "ok";
            return summary + "FAILED\n  " + string.Join("\n  ", problems);
        }

        /// <summary>
        /// Every avatar shows its wearer is away in exactly one way, the one
        /// its variant names for this platform, and has the "AFK" switch in
        /// its menu once. The flavours are told apart by a layer each is
        /// known to bring; vanishing also needs the vanishing act it works.
        /// </summary>
        private static void Away(Variant variant, GameObject built, List<string> problems)
        {
            var descriptor = built.GetComponent<VRCAvatarDescriptor>();
            List<string> Layers(VRCAvatarDescriptor.AnimLayerType type) =>
                (descriptor.baseAnimationLayers.FirstOrDefault(layer => layer.type == type).animatorController as AnimatorController)
                ?.layers.Select(layer => layer.name).ToList() ?? new List<string>();
            var fx = Layers(VRCAvatarDescriptor.AnimLayerType.FX);
            var action = Layers(VRCAvatarDescriptor.AnimLayerType.Action);

            var found = new List<string>();
            if (action.Contains("Nap")) found.Add(WirenookAway.Nap);
            if (fx.Contains("Away") && action.Contains("Away")) found.Add(WirenookAway.Crash);
            if (fx.Contains("Away Vanish")) found.Add(WirenookAway.Vanish);

            var wanted = variant.AfkFor(WirenookPlatform.Current);
            if (wanted == null)
                problems.Add("The variant does not say how it shows its wearer is away: give it, or the variant it extends, an \"afk\" in variants.json.");
            else if (found.Count != 1 || found[0] != wanted)
                problems.Add("It should show its wearer is away by the " + wanted + " and nothing else; the build has " +
                             (found.Count == 0 ? "no away feature" : string.Join(" and ", found)) + ".");
            if (wanted == WirenookAway.Vanish && !fx.Contains("Vanish Body"))
                problems.Add("It vanishes while away, which is the vanishing act of net.wirenook.party-tricks worked for it, and the build has no vanishing act.");

            var switches = 0;
            void Count(VRC.SDK3.Avatars.ScriptableObjects.VRCExpressionsMenu menu, HashSet<UnityEngine.Object> seen)
            {
                if (menu == null || !seen.Add(menu)) return;
                foreach (var control in menu.controls)
                {
                    if (control.parameter != null && control.parameter.name == WirenookSignals.Away) switches++;
                    Count(control.subMenu, seen);
                }
            }

            Count(descriptor.expressionsMenu, new HashSet<UnityEngine.Object>());
            if (switches != 1)
                problems.Add("The menu has " + switches + " switches for " + WirenookSignals.Away + "; every avatar has the one \"AFK\" switch.");
            else if (!descriptor.expressionsMenu.controls.Any(control => control.parameter != null && control.parameter.name == WirenookSignals.Away))
                problems.Add("The \"AFK\" switch is not in the top level of the menu.");
        }

        /// <summary>
        /// What the name of a layer that is there to find out what VRChat
        /// does starts with (net.wirenook.selective-animation,
        /// SelectiveAnimationBuild.ExperimentLayerPrefix).
        /// </summary>
        private const string ExperimentLayerPrefix = "Experiment: ";

        private static IEnumerable<UnityEditor.Animations.AnimatorState> States(UnityEditor.Animations.AnimatorStateMachine machine)
        {
            foreach (var child in machine.states) yield return child.state;
            foreach (var sub in machine.stateMachines)
            foreach (var state in States(sub.stateMachine))
                yield return state;
        }

        private static IEnumerable<AnimationClip> Clips(Motion motion)
        {
            if (motion is AnimationClip clip) yield return clip;
            else if (motion is UnityEditor.Animations.BlendTree tree)
                foreach (var child in tree.children)
                foreach (var inner in Clips(child.motion))
                    yield return inner;
        }

        /// <summary>The layer of the invisible switch (net.wirenook.adventure-tools, PresenceBuild.UnseenLayer).</summary>
        private const string UnseenLayer = "Unseen";

        /// <summary>A layer only an avatar with presence has (net.wirenook.adventure-tools).</summary>
        private const string PresenceLayer = "Presence Heard";

        private static AnimatorController Fx(GameObject built)
        {
            return built.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers
                .FirstOrDefault(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController as AnimatorController;
        }

        /// <summary>
        /// One icon, one meaning: every control of the menu has a picture,
        /// and within the menu a picture stands on one label only. "Aim" may
        /// look the same in every folder; "Aim" and "Set down" may not look
        /// alike, because the wearer picks by the picture before they read.
        ///
        /// The rule is for the icons of this family (net.wirenook.*). A
        /// folder with none of them on it or on anything inside it is a menu
        /// somebody else made (a bought asset's own), and is only noted.
        /// </summary>
        private static void MenuIcons(GameObject built, List<string> problems, List<string> notes)
        {
            var descriptor = built.GetComponent<VRC.SDK3.Avatars.Components.VRCAvatarDescriptor>();
            if (descriptor == null || descriptor.expressionsMenu == null) return;
            var bare = new List<string>();
            var foreign = new List<string>();
            var labels = new Dictionary<Texture2D, SortedSet<string>>();
            MenuIcons(descriptor.expressionsMenu, "", bare, foreign, labels, new HashSet<UnityEngine.Object>());
            if (bare.Count > 0)
                problems.Add("Menu controls without an icon: " + string.Join(", ", bare.Take(8)) + (bare.Count > 8 ? ", and " + (bare.Count - 8) + " more" : "") + ".");
            var shared = labels.Where(pair => pair.Value.Count > 1)
                .Select(pair => pair.Key.name + " (" + string.Join(", ", pair.Value) + ")").OrderBy(text => text, StringComparer.Ordinal).ToList();
            if (shared.Count > 0)
                problems.Add("Menu icons that stand for more than one thing; give each label its own (net.wirenook.assets, Icons/README.md): " +
                             string.Join("; ", shared.Take(8)) + (shared.Count > 8 ? "; and " + (shared.Count - 8) + " more" : "") + ".");
            if (foreign.Count > 0)
                notes.Add("menus with none of our icons, taken to be an asset's own: " + string.Join(", ", foreign));
        }

        private static void MenuIcons(VRC.SDK3.Avatars.ScriptableObjects.VRCExpressionsMenu menu, string path, List<string> bare, List<string> foreign,
            Dictionary<Texture2D, SortedSet<string>> labels, HashSet<UnityEngine.Object> seen)
        {
            if (menu == null || !seen.Add(menu)) return;
            foreach (var control in menu.controls)
            {
                var name = path + control.name;
                if (!Ours(control.icon) && control.subMenu != null && !AnyIcon(control.subMenu, new HashSet<UnityEngine.Object>()))
                {
                    foreign.Add(name);
                    continue;
                }

                if (control.icon == null) bare.Add(name);
                else if (Ours(control.icon))
                {
                    if (!labels.TryGetValue(control.icon, out var known)) labels[control.icon] = known = new SortedSet<string>(StringComparer.Ordinal);
                    known.Add(control.name);
                }

                MenuIcons(control.subMenu, name + " / ", bare, foreign, labels, seen);
            }

            seen.Remove(menu);
        }

        private static bool AnyIcon(VRC.SDK3.Avatars.ScriptableObjects.VRCExpressionsMenu menu, HashSet<UnityEngine.Object> seen)
        {
            if (menu == null || !seen.Add(menu)) return false;
            return menu.controls.Any(control => Ours(control.icon) || AnyIcon(control.subMenu, seen));
        }

        private static bool Ours(Texture2D icon) =>
            icon != null && UnityEditor.AssetDatabase.GetAssetPath(icon).StartsWith("Packages/net.wirenook.", StringComparison.Ordinal);

        private static int Switches(VRC.SDK3.Avatars.ScriptableObjects.VRCExpressionsMenu menu, string parameter, HashSet<UnityEngine.Object> seen)
        {
            if (menu == null || !seen.Add(menu)) return 0;
            return menu.controls.Sum(control =>
                (control.parameter != null && control.parameter.name == parameter ? 1 : 0) + Switches(control.subMenu, parameter, seen));
        }

        /// <summary>
        /// Every avatar has the invisible switch's layer, and every one
        /// without presence its menu entry, once (with presence, that is how
        /// the wearer hides). The layer
        /// reaches every renderer the build left: a renderer it missed
        /// would go on being drawn for people the wearer is hidden from.
        /// The ones a feature has said are not part of the wearer's figure
        /// (<see cref="Wirenook.Assets.WirenookApart"/>: a zone marker left
        /// standing in the world) are that feature's to show and hide.
        ///
        /// It reaches them by their materials and never by switching them
        /// off (<see cref="WirenookRenderers.StayOn"/>). VRChat stops the
        /// animator of somebody else's avatar while none of its renderers
        /// is in view, and one that is switched off never is: an animator
        /// that could switch off every renderer it has could not switch
        /// them on again.
        /// </summary>
        private static void Unseen(GameObject built, List<string> problems)
        {
            const string layerName = UnseenLayer;
            var layer = Fx(built)?.layers.FirstOrDefault(candidate => candidate.name == layerName);
            if (layer == null)
            {
                problems.Add("Every avatar carries the invisible switch (net.wirenook.adventure-tools; a rebuild places it), and the build has no \"" + layerName + "\" layer.");
                return;
            }

            bool SwitchesOff(UnityEditor.EditorCurveBinding binding) =>
                binding.propertyName == "m_Enabled" && typeof(Renderer).IsAssignableFrom(binding.type) ||
                binding.propertyName == "m_IsActive" && binding.type == typeof(GameObject);
            string PathOf(Transform transform) => UnityEditor.AnimationUtility.CalculateTransformPath(transform, built.transform);

            var nothing = WirenookRenderers.Nothing();
            var apart = WirenookRenderers.Apart(built);
            var figure = built.GetComponentsInChildren<Renderer>(true).Where(renderer => !apart.Contains(renderer)).ToList();
            foreach (var state in layer.stateMachine.states)
            {
                var name = state.state.name;
                var clip = state.state.motion as AnimationClip;
                if (clip == null)
                {
                    problems.Add("The invisible switch's \"" + name + "\" has no animation.");
                    continue;
                }

                var says = UnityEditor.AnimationUtility.GetEditorCurve(clip, UnityEditor.EditorCurveBinding.FloatCurve("", typeof(Animator), WirenookSignals.Drawn));
                if (says == null)
                {
                    problems.Add("The invisible switch's \"" + name + "\" does not say how the figure is drawn in it (" + WirenookSignals.Drawn + ").");
                    continue;
                }

                var drawn = Mathf.RoundToInt(says.Evaluate(0f)) > 0;
                var slots = UnityEditor.AnimationUtility.GetObjectReferenceCurveBindings(clip)
                    .ToDictionary(binding => (binding.path, binding.propertyName), binding => UnityEditor.AnimationUtility.GetObjectReferenceCurve(clip, binding));
                var switchedOff = UnityEditor.AnimationUtility.GetCurveBindings(clip).Where(SwitchesOff).Select(binding => binding.path).ToList();
                var missed = new List<string>();
                var wrong = new List<string>();
                foreach (var renderer in figure)
                {
                    var path = PathOf(renderer.transform);
                    for (var slot = 0; slot < renderer.sharedMaterials.Length; slot++)
                    {
                        if (renderer.sharedMaterials[slot] == null) continue;
                        if (!slots.TryGetValue((path, "m_Materials.Array.data[" + slot + "]"), out var keys) || keys.Length == 0)
                        {
                            missed.Add(path);
                            break;
                        }

                        if (keys.Any(key => key.value == nothing == drawn))
                        {
                            wrong.Add(path);
                            break;
                        }
                    }
                }

                if (missed.Count > 0)
                    problems.Add("The invisible switch's \"" + name + "\" does not reach " + missed.Count + " of " + figure.Count +
                                 " renderers: " + string.Join(", ", missed.Distinct().Take(4)) + (missed.Count > 4 ? ", ..." : ""));
                if (wrong.Count > 0)
                    problems.Add("The invisible switch's \"" + name + "\" " + (drawn ? "leaves undrawn" : "goes on drawing") + " " + wrong.Count + " of " +
                                 figure.Count + " renderers: " + string.Join(", ", wrong.Distinct().Take(4)));
                if (switchedOff.Count > 0)
                    problems.Add("The invisible switch's \"" + name + "\" switches " + switchedOff.Count + " objects or renderers off (" +
                                 string.Join(", ", switchedOff.Take(4)) + "); it has to hide by their materials (WirenookRenderers.StayOn).");
            }

            // And whatever else the animator does, one renderer of the figure's
            // size has to stay on: on as it rests, and switched off by nothing,
            // itself or by an object above it. A layer named as an experiment
            // ("Strand me" of the selective-animation probe) is there to break this on purpose.
            var switched = new HashSet<string>(Fx(built).layers
                .Where(candidate => !candidate.name.StartsWith(ExperimentLayerPrefix, System.StringComparison.Ordinal))
                .SelectMany(candidate => States(candidate.stateMachine))
                .SelectMany(state => Clips(state.motion))
                .SelectMany(clip => UnityEditor.AnimationUtility.GetCurveBindings(clip))
                .Where(SwitchesOff)
                .Select(binding => binding.path));
            bool StaysOn(Renderer renderer)
            {
                if (!renderer.enabled || !renderer.gameObject.activeInHierarchy) return false;
                for (var at = renderer.transform; at != null && at != built.transform; at = at.parent)
                    if (switched.Contains(PathOf(at))) return false;
                return renderer.bounds.size.x > 0.3f && renderer.bounds.size.y > 0.3f;
            }

            if (!figure.Any(StaysOn))
                problems.Add("No renderer of the figure stays on whatever the animator does (net.wirenook.assets, WirenookRenderers.StayOn): " +
                             "once the avatar was hidden from someone, their client would stop its animator and never show it again.");

            // With presence, that is how the wearer hides, and the switch has no entry (CassPrefabs.QuietUnseen).
            var presence = Fx(built).layers.Any(candidate => candidate.name == PresenceLayer);

            // An avatar that hides from people as it loads has to start undrawn. Any other has to
            // start drawn: one that starts hidden stays so for a viewer whose client stops its
            // animator before the next state (WirenookRenderers.StartDrawn).
            var first = layer.stateMachine.defaultState;
            var firstSays = first != null && first.motion is AnimationClip firstClip
                ? UnityEditor.AnimationUtility.GetEditorCurve(firstClip, UnityEditor.EditorCurveBinding.FloatCurve("", typeof(Animator), WirenookSignals.Drawn))
                : null;
            if (firstSays != null && Mathf.RoundToInt(firstSays.Evaluate(0f)) > 0 == presence)
                problems.Add("The invisible switch starts in \"" + first.name + "\", " + (presence
                    ? "which draws an avatar that has presence to people it may be hidden from, as it loads."
                    : "which hides the avatar as it loads; whoever's client stops its animator there never sees it."));
            var switches = Switches(built.GetComponent<VRCAvatarDescriptor>().expressionsMenu, WirenookSignals.Unseen, new HashSet<UnityEngine.Object>());
            if (switches != (presence ? 0 : 1))
                problems.Add("The menu has " + switches + " switches for " + WirenookSignals.Unseen + (presence
                    ? "; an avatar with presence hides through presence and has no \"Invisible\" switch."
                    : "; every avatar without presence has the one \"Invisible\" switch."));
        }

        /// <summary>
        /// What the invisible switch's layer draws for the few who may see
        /// the wearer while most cannot. A PC build draws a spectre in the
        /// look its variant names (the hologram when it names none), and,
        /// where the avatar has the vanishing act, has the state that hides
        /// a wearer who has vanished and draws them as mist for themself:
        /// without it the smoke comes and goes, and the wearer stands
        /// there. Android and iOS have one spectre, a material, and no looks.
        /// </summary>
        private static void Spectres(Variant variant, GameObject built, List<string> problems)
        {
            var layer = Fx(built)?.layers.FirstOrDefault(candidate => candidate.name == UnseenLayer);
            if (layer == null) return;

            int? Look(string stateName)
            {
                var clip = layer.stateMachine.states.FirstOrDefault(state => state.state.name == stateName).state?.motion as AnimationClip;
                if (clip == null) return null;
                var looks = UnityEditor.AnimationUtility.GetCurveBindings(clip)
                    .Where(binding => binding.propertyName == "material." + Wirenook.Assets.Editor.SpectralLook.Property)
                    .Select(binding => Mathf.RoundToInt(UnityEditor.AnimationUtility.GetEditorCurve(clip, binding).Evaluate(0f)))
                    .Distinct().ToList();
                // No curve at all is the material's own value, which is the hologram.
                return looks.Count == 0 ? Wirenook.Assets.Editor.SpectralLook.Hologram : looks.Count == 1 ? looks[0] : -1;
            }

            if (!WirenookPlatform.IsMobile)
            {
                var wanted = variant.InvisibleLook == null
                    ? Wirenook.Assets.Editor.SpectralLook.Default
                    : Wirenook.Assets.Editor.SpectralLook.Named(variant.InvisibleLook);
                foreach (var state in new[] { "Drawn as a spectre", "Drawn as an apparition" })
                {
                    var look = Look(state);
                    if (look != wanted)
                        problems.Add("The invisible switch's \"" + state + "\" draws the figure in " +
                                     (look == null ? "no state of that name" : look < 0 ? "several looks at once" : "look " + look) +
                                     "; the variant's is " + Wirenook.Assets.Editor.SpectralLook.Names[wanted] + " (" + wanted + ").");
                }
            }

            var vanishes = Fx(built).layers.Any(candidate => candidate.name == "Vanish Body");
            if (!vanishes) return;
            var mist = Look("Drawn as mist");
            if (mist == null)
                problems.Add("The build has the vanishing act and the invisible switch's layer has no \"Drawn as mist\" to hide its wearer by: " +
                             "the smoke would come and the wearer would stand there.");
            else if (!WirenookPlatform.IsMobile && mist != Wirenook.Assets.Editor.SpectralLook.Mist)
                problems.Add("A wearer who has vanished is drawn to themself in look " + mist + " and not as mist (" + Wirenook.Assets.Editor.SpectralLook.Mist + ").");
        }

        /// <summary>
        /// Where a variant carries presence (who sees and who hears the
        /// wearer, net.wirenook.adventure-tools): the build has pointed the
        /// mover of the head at the humanoid head bone, nothing hangs under
        /// that bone to be carried off with it, and on Android and iOS no
        /// animation swaps in a material VRChat would refuse there.
        /// </summary>
        private static void Presence(GameObject built, List<string> problems)
        {
            var fx = Fx(built);
            if (fx == null || fx.layers.All(layer => layer.name != PresenceLayer)) return;

            var animator = built.GetComponent<Animator>();
            var head = animator != null && animator.isHuman ? animator.GetBoneTransform(HumanBodyBones.Head) : null;
            var movers = built.GetComponentsInChildren<VRC.SDK3.Dynamics.Constraint.Components.VRCPositionConstraint>(true)
                .Where(constraint => head != null && constraint.TargetTransform == head)
                .ToList();
            if (movers.Count != 1)
                problems.Add("It carries presence, and " + movers.Count + " constraints move its head bone; \"heard by\" needs the one. " +
                             "(On a rig whose head bone carries the head, the build leaves the mover out.)");
            else if (movers[0].IsActive)
                problems.Add("Its head bone is moved as it rests; a client that plays no animations would not hear the wearer.");
            if (head != null && head.childCount > 0)
                problems.Add("Its head bone is moved for people who are not to hear the wearer, and " + head.childCount +
                             " objects hang under it and would go with it: " +
                             string.Join(", ", head.Cast<Transform>().Take(4).Select(child => child.name)));

            if (!WirenookPlatform.IsMobile) return;
            var foreign = fx.animationClips
                .SelectMany(clip => UnityEditor.AnimationUtility.GetObjectReferenceCurveBindings(clip)
                    .SelectMany(binding => UnityEditor.AnimationUtility.GetObjectReferenceCurve(clip, binding)))
                .Select(key => key.value as Material)
                .Where(material => material != null && !material.shader.name.StartsWith("VRChat/Mobile/", StringComparison.Ordinal))
                .Select(material => material.name + " (" + material.shader.name + ")")
                .Distinct()
                .ToList();
            if (foreign.Count > 0)
                problems.Add("Animations swap in materials with shaders mobile builds may not use: " + string.Join(", ", foreign));
        }

        /// <summary>
        /// Whether another avatar's variant has a face to keep: a mesh of
        /// the face's name directly under its root with shape keys on it,
        /// as the robot has. Visemes and MMD worlds find such a mesh by that
        /// name, so it has to come through the build under it. A mesh
        /// without shape keys (the meta figure's one mesh) answers to
        /// nothing by name, and the optimiser is free to merge it away.
        /// </summary>
        private static bool HasFace(string slug)
        {
            var face = CassBuild.LoadVariant(slug).transform.Find(CassSpec.Blendshapes().Mesh)?.GetComponent<SkinnedMeshRenderer>();
            return face != null && face.sharedMesh != null && face.sharedMesh.blendShapeCount > 0;
        }

        /// <summary>Whether a variant stands on cass's own root, directly or through the variants it extends.</summary>
        private static bool OnCass(Variant variant)
        {
            var all = CassSpec.Variants().Variants;
            while (variant.Extends != null) variant = all.First(candidate => candidate.Slug == variant.Extends);
            return variant.Root == null;
        }

        private static void Policy(string slug, BuildReport report, List<string> problems, List<string> notes)
        {
            var prefab = CassBuild.LoadVariant(slug);
            var profile = prefab.GetComponent<AvatarUploadProfile>();
            if (profile == null)
            {
                problems.Add("The variant has no Avatar Upload Profile.");
                return;
            }

            var policy = profile.Policy();
            problems.AddRange(Core.UploadGuard.Check(
                policy, profile.avatarName, profile.ComposeDescription(), report.apiTags, policy.ReleaseStatus));
            if (policy.ReleaseStatus != "public")
                notes.Add("uploads " + policy.ReleaseStatus + ": " + (profile.carries.Count > 0
                    ? "it carries " + string.Join("; ", profile.carries)
                    : "it is marked unreleased in Spec/variants.json"));
            foreach (var tag in report.droppedTags)
                notes.Add("tag " + tag + " does not fit in VRChat's " + FeatureTags.Limit + " tags and is left out");
        }

        private static void Rank(string slug, BuildReport report, List<string> problems)
        {
            var target = CassSpec.Variants().Variants.First(variant => variant.Slug == slug).WorstRankFor(WirenookPlatform.Current);
            if (!Enum.TryParse<PerformanceRating>(report.performanceRank, out var actual) ||
                !Enum.TryParse<PerformanceRating>(target, out var worst))
            {
                problems.Add("Could not read the performance rank (" + report.performanceRank + ") or the target (" + target + ").");
                return;
            }

            if (actual <= worst) return;
            problems.Add("Ranks " + actual + " on " + WirenookPlatform.Name(WirenookPlatform.Current) +
                         ", but this variant must be " + worst + " or better there. Worse than Excellent: " +
                         string.Join(", ", report.belowExcellent.Select(pair => pair.Key + " " + pair.Value)) +
                         (report.belowExcellent.ContainsKey(nameof(AvatarPerformanceCategory.AABB))
                             ? ". Its bounds are " + report.bounds + " m as it rests and " + report.boundsSettled +
                               " m once its constraints have run, which is how VRChat measures it"
                             : ""));
        }

        /// <summary>
        /// MMD worlds drive the face by animating a mesh called Body directly
        /// under the avatar root, and silence FX layers 1 and 2 while they do.
        /// </summary>
        private static void MmdContract(GameObject built, List<string> problems)
        {
            var shapes = CassSpec.Blendshapes();
            var body = built.transform.Find(shapes.Mesh);
            if (body == null || body.GetComponent<SkinnedMeshRenderer>() == null)
            {
                problems.Add("After the build there is no skinned mesh named " + shapes.Mesh + " directly under the avatar root.");
                return;
            }

            var descriptor = built.GetComponent<VRCAvatarDescriptor>();
            var fx = descriptor.baseAnimationLayers
                .FirstOrDefault(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX)
                .animatorController as AnimatorController;
            if (fx == null)
            {
                problems.Add("The built avatar has no FX controller.");
                return;
            }

            var names = fx.layers.Select(layer => layer.name).ToList();
            if (names.Count < 3 || !names[1].Contains("Left Hand") || !names[2].Contains("Right Hand"))
            {
                problems.Add("FX layers 1 and 2 must be the hand gesture layers for MMD worlds; the build produced: " +
                             string.Join(", ", names.Take(4)));
            }
        }

        /// <summary>
        /// A feature may merge a controller that is generated but not
        /// committed: the walk-style sampler's are too large to keep. Until
        /// they are written the feature merges nothing, the build succeeds
        /// without it, and nothing in the result says so. This is checked on
        /// the prefab, since the build removes the components that would tell.
        /// </summary>
        private static void WrittenControllers(string slug, List<string> problems)
        {
            foreach (var merge in CassBuild.LoadVariant(slug).GetComponentsInChildren<ModularAvatarMergeAnimator>(true))
            {
                if (merge.animator != null) continue;
                problems.Add("\"" + merge.gameObject.name + "\" merges a " + merge.layerType + " controller that does not exist, so it would " +
                             "install nothing. If it is the walk-style sampler, write its controllers with scripts/cass.sh gaits styles.");
            }
        }

        /// <summary>Optimisers drop blendshapes they believe nothing drives; these must survive.</summary>
        private static void Blendshapes(GameObject built, List<string> problems)
        {
            var shapes = CassSpec.Blendshapes();
            var body = built.transform.Find(shapes.Mesh);
            var mesh = body != null ? body.GetComponent<SkinnedMeshRenderer>()?.sharedMesh : null;
            if (mesh == null) return;

            void Require(string kind, IEnumerable<string> names)
            {
                var missing = names.Where(name => mesh.GetBlendShapeIndex(name) < 0).ToList();
                if (missing.Count > 0)
                    problems.Add(missing.Count + " " + kind + " blendshape(s) did not survive the build: " + string.Join(", ", missing.Take(8)) +
                                 (missing.Count > 8 ? ", ..." : ""));
            }

            Require("viseme", shapes.Visemes);
            Require("face-tracking", shapes.Tracking.Where(key => key.Core).Select(key => key.Key));
            Require("MMD", shapes.Mmd.Keys);
        }

        private static void Budgets(GameObject built, BuildReport report, List<string> problems)
        {
            if (report.syncedParameterBits > ParameterBudget)
                problems.Add("Uses " + report.syncedParameterBits + " synced parameter bits; VRChat allows " + ParameterBudget + ".");

            var stations = built.GetComponentsInChildren<VRCStation>(true).Length;
            if (stations > StationBudget)
                problems.Add("Has " + stations + " stations; VRChat disables all but " + StationBudget + ".");

            if (WirenookPlatform.Current == Platform.Pc) return;

            // Past any one of these, VRChat removes every component of the
            // limited kinds from a mobile avatar, whatever the viewer has
            // chosen to show. Rank is a preference; these are not.
            void Limit(string what, int count, int most)
            {
                if (count > most)
                    problems.Add("Has " + count + " " + what + "; past " + most + " VRChat strips all dynamics from a mobile avatar.");
            }

            Limit("PhysBone components", built.GetComponentsInChildren<VRC.Dynamics.VRCPhysBoneBase>(true).Length, 8);
            Limit("PhysBone colliders", built.GetComponentsInChildren<VRC.Dynamics.VRCPhysBoneColliderBase>(true).Length, 16);
            Limit("contacts", built.GetComponentsInChildren<VRC.Dynamics.ContactBase>(true).Length, 16);
            Limit("constraints", built.GetComponentsInChildren<VRC.Dynamics.VRCConstraintBase>(true).Length, 150);
        }

        /// <summary>VRChat refuses an Android or iOS avatar that uses any shader but its own mobile ones.</summary>
        private static void MobileShaders(GameObject built, List<string> problems)
        {
            var foreign = built.GetComponentsInChildren<Renderer>(true)
                .SelectMany(renderer => renderer.sharedMaterials)
                .Where(material => material != null && !material.shader.name.StartsWith("VRChat/Mobile/", StringComparison.Ordinal))
                .Select(material => material.name + " (" + material.shader.name + ")")
                .Distinct()
                .ToList();
            if (foreign.Count > 0)
                problems.Add("Materials with shaders mobile builds may not use: " + string.Join(", ", foreign));
        }

        /// <summary>
        /// VRChat syncs expression parameters by their position in the list.
        /// If the mobile build's list differs from the PC build's, people on
        /// one platform see the other's toggles land on the wrong things.
        /// </summary>
        private static void SameParametersAsPc(string slug, GameObject built, List<string> problems)
        {
            var here = WirenookPlatform.Name(WirenookPlatform.Current);
            var mobile = Parameters(built);
            List<string> pc;
            WirenookPlatform.Pretend("pc");
            try
            {
                CassBuild.Measure(slug, out var pcBuilt);
                pc = Parameters(pcBuilt);
                UnityEngine.Object.DestroyImmediate(pcBuilt);
            }
            finally
            {
                WirenookPlatform.Pretend(here);
            }

            if (pc.SequenceEqual(mobile)) return;
            var first = Enumerable.Range(0, Math.Max(pc.Count, mobile.Count))
                .First(index => index >= pc.Count || index >= mobile.Count || pc[index] != mobile[index]);
            problems.Add("The expression parameters differ from the PC build's, so they would sync wrongly across platforms. " +
                         "First difference at position " + first + ": PC has " + (first < pc.Count ? pc[first] : "nothing") +
                         ", this build has " + (first < mobile.Count ? mobile[first] : "nothing") + ".");
        }

        private static List<string> Parameters(GameObject built)
        {
            var asset = built.GetComponent<VRCAvatarDescriptor>().expressionParameters;
            return asset == null
                ? new List<string>()
                : asset.parameters.Select(parameter => parameter.name + ":" + parameter.valueType + (parameter.networkSynced ? ":synced" : "")).ToList();
        }

        /// <summary>
        /// Whatever the FX layers scale or switch must rest the way their
        /// default states hold it. A viewer whose safety settings block the
        /// avatar's animations sees it as it rests, so a prop that rests at
        /// full size and relies on the animator to hide it shows for them
        /// permanently.
        /// </summary>
        private static void RestPose(GameObject built, List<string> problems)
        {
            var fx = built.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers
                .FirstOrDefault(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX)
                .animatorController as AnimatorController;
            if (fx == null) return;

            var showing = new List<string>();
            foreach (var layer in fx.layers)
            {
                // The invisible switch starts an avatar with presence undrawn
                // for a moment, on purpose, and then draws it: one that loads
                // hidden from someone must not be shown to them on the way.
                // Unseen() above holds every other avatar to starting drawn.
                // As it rests, an avatar is drawn (or is not, where it says
                // so itself), which is the right thing for a viewer who
                // plays no animations.
                if (layer.name == UnseenLayer) continue;
                var state = layer.stateMachine != null ? layer.stateMachine.defaultState : null;
                if (state == null || !(state.motion is AnimationClip clip)) continue;

                foreach (var binding in UnityEditor.AnimationUtility.GetCurveBindings(clip))
                {
                    var target = built.transform.Find(binding.path);
                    if (target == null) continue;

                    float rest;
                    if (binding.type == typeof(GameObject) && binding.propertyName == "m_IsActive")
                        rest = target.gameObject.activeSelf ? 1f : 0f;
                    else if (binding.type == typeof(Transform) && binding.propertyName == "m_LocalScale.x")
                        rest = target.localScale.x;
                    else if (binding.type == typeof(Transform) && binding.propertyName == "m_LocalScale.y")
                        rest = target.localScale.y;
                    else if (binding.type == typeof(Transform) && binding.propertyName == "m_LocalScale.z")
                        rest = target.localScale.z;
                    else
                        continue;

                    var starts = UnityEditor.AnimationUtility.GetEditorCurve(clip, binding).Evaluate(0f);
                    if (!Mathf.Approximately(rest, starts)) showing.Add(target.name + " (layer " + layer.name + ")");
                }
            }

            if (showing.Count > 0)
                problems.Add("These rest differently from how their animator starts them, so they look wrong " +
                             "to anyone who has the avatar's animations blocked: " + string.Join(", ", showing.Distinct()));
        }

        /// <summary>
        /// Runs the checks the SDK panel runs on the built avatar before it
        /// will upload one. Anything it lists as an error stops an upload
        /// after the build, with the avatar id already reserved, so it is
        /// worth hearing about here first. The SDK offers no public way to
        /// ask, hence the reflection; if a later SDK moves these members the
        /// check reports that it was skipped instead of failing.
        /// </summary>
        private static void SdkValidation(GameObject built, List<string> problems, List<string> notes)
        {
            const string skipped = "The VRChat SDK's own upload validation was skipped: ";
            if (!VRCSdkControlPanel.TryGetBuilder<IVRCSdkAvatarBuilderApi>(out var api))
            {
                notes.Add(skipped + "its control panel is not open.");
                return;
            }

            const BindingFlags hidden = BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;
            FieldInfo panelField = null;
            MethodInfo check = null;
            for (var type = api.GetType(); type != null; type = type.BaseType)
            {
                panelField ??= type.GetField("_builder", hidden);
                check ??= type.GetMethod("OnGUIAvatarCheck", hidden);
            }

            var descriptor = built.GetComponent<VRCAvatarDescriptor>();
            if (!(panelField?.GetValue(api) is VRCSdkControlPanel panel) || check == null || descriptor == null)
            {
                notes.Add(skipped + "this SDK version keeps it somewhere this check does not know.");
                return;
            }

            panel.ResetIssues();
            try
            {
                check.Invoke(api, new object[] { descriptor });
                foreach (var issue in panel.GetGuiErrorsOrIssuesForItem(descriptor))
                    problems.Add("VRChat SDK: " + issue.issueText.Replace('\n', ' '));
            }
            finally
            {
                // The panel lists issues for whatever is selected in it; leave
                // it to collect its own again.
                panel.ResetIssues();
            }
        }

        /// <summary>No lit material may keep a brightness floor: in the dark the avatar should be dark.</summary>
        private static void Brightness(GameObject built, List<string> problems)
        {
            var floored = built.GetComponentsInChildren<Renderer>(true)
                .SelectMany(renderer => renderer.sharedMaterials)
                .Where(material => material != null && material.HasProperty("_LightMinLimit") &&
                                   material.GetFloat("_LightMinLimit") > 0f &&
                                   // Unlit materials ignore the limit; they are meant to glow.
                                   !(material.HasProperty("_AsUnlit") && material.GetFloat("_AsUnlit") >= 1f))
                .Select(material => material.name)
                .Distinct()
                .ToList();
            if (floored.Count > 0)
                problems.Add("Materials with a minimum brightness above zero: " + string.Join(", ", floored));
        }
    }
}
