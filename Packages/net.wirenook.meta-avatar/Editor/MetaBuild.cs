using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using VRC.Core;
using VRC.Dynamics;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;
using VRC.SDK3.Dynamics.Constraint.Components;
using VRC.SDK3.Dynamics.PhysBone.Components;
using VRC.SDKBase;
using Wirenook.Assets;
using Wirenook.Assets.Editor;
using Wirenook.Cass.Core;
using Wirenook.Cass.Editor;

namespace Wirenook.Meta.Editor
{
    /// <summary>
    /// Generates the meta figure, a game master in a hooded robe: its
    /// material, its FX controller and its root avatar prefab, from the
    /// model Blender exports (blender/meta/) and the two files its
    /// generator writes beside it (Spec/skeleton.json, Spec/model.json).
    ///
    /// It is a third avatar on the cass pipeline, as the robot is the
    /// second: its variants are listed in net.wirenook.cass's
    /// Spec/variants.json with `root` naming this package's root prefab,
    /// and are given their features, built, checked and uploaded by the
    /// same commands. It is the base of the avatars that run a game and
    /// watch one, so it is kept as light as an avatar gets: one mesh, one
    /// material, no face.
    ///
    /// Two things about it are unusual.
    ///
    /// The humanoid head bone, <c>Head</c>, carries nothing. A player's
    /// voice and nameplate follow that bone, and avatars built on this one
    /// move it away on purpose, for some viewers, to go unheard by them. So
    /// the hood is on <c>HeadVisual</c>, a bone beside it under the neck,
    /// which is made to turn as <c>Head</c> turns and is hidden from its
    /// own wearer the way VRChat hides a head.
    ///
    /// It comes in looks: the same figure with a theatre mask in its hood,
    /// each a model of its own beside the plain one
    /// (<see cref="LookPath"/>). A variant names one as its `wardrobe` in
    /// Spec/variants.json and is built wearing it (MetaBuildPlugin).
    ///
    /// Its trim is painted in the signature colour
    /// (<see cref="WirenookSignature"/>): the wearer turns a dial and the
    /// trim, and whatever the avatar carries that follows the same
    /// convention, takes the colour they chose.
    /// </summary>
    public static class MetaBuild
    {
        public const string Package = "Packages/net.wirenook.meta-avatar";
        public const string ModelPath = Package + "/BlenderExports/meta.fbx";
        public const string RootPath = Package + "/Prefabs/meta-root.prefab";
        private const string Generated = Package + "/Generated";
        private const string FxPath = Generated + "/meta-fx.controller";
        private const string MenuPath = Generated + "/meta-menu.asset";
        private const string ParametersPath = Generated + "/meta-parameters.asset";

        /// <summary>The one mesh. The pipeline looks for a mesh of this name directly under the avatar root.</summary>
        private const string Mesh = "Body";

        /// <summary>The object that holds the physics of the hood's point and the cuffs; left out of mobile builds.</summary>
        public const string SwayHolder = "Sway";

        public static string MaterialPath(string blenderMaterialName) => Package + "/Materials/" + blenderMaterialName + ".mat";

        /// <summary>
        /// The model of a look: the same figure dressed otherwise (a theatre
        /// mask in the hood), on the same skeleton, with the same mesh name
        /// and atlas. Spec/model.json lists them under `looks`.
        /// </summary>
        public static string LookPath(string look) => Package + "/BlenderExports/meta-" + look + ".fbx";

        /// <summary>Whether a path is one of the figure's exports: the plain one or a look.</summary>
        public static bool IsModel(string path)
        {
            return path == ModelPath ||
                   path.StartsWith(Package + "/BlenderExports/meta-", StringComparison.Ordinal) && path.EndsWith(".fbx", StringComparison.OrdinalIgnoreCase);
        }

        /// <summary>Whether an avatar wears this package's model.</summary>
        public static bool IsMeta(GameObject avatar)
        {
            return avatar.GetComponentsInChildren<SkinnedMeshRenderer>(true).Any(renderer =>
                renderer.sharedMesh != null && AssetDatabase.GetAssetPath(renderer.sharedMesh) == ModelPath);
        }

        /// <summary>
        /// Exchanges every mesh that comes from the plain export for its
        /// namesake in a look's, bones matched by name. On the copy a build
        /// works on (MetaBuildPlugin); the prefabs hold the plain figure.
        /// </summary>
        public static void UseLook(GameObject avatar, string look)
        {
            var path = LookPath(look);
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (model == null)
            {
                var known = ((JObject)Model()["looks"])?.Properties().Select(pair => pair.Name) ?? Enumerable.Empty<string>();
                throw new InvalidOperationException("The meta figure has no look \"" + look + "\" (" + path + " is missing). There are: " +
                                                    string.Join(", ", known) + ". blender/meta/export_meta.py -- --look <name> exports one.");
            }

            var plain = new HashSet<Mesh>(AssetDatabase.LoadAllAssetsAtPath(ModelPath).OfType<Mesh>());
            var sources = model.GetComponentsInChildren<SkinnedMeshRenderer>(true).ToDictionary(renderer => renderer.name);
            var bones = new Dictionary<string, Transform>();
            foreach (var transform in avatar.GetComponentsInChildren<Transform>(true))
            {
                if (!bones.ContainsKey(transform.name)) bones[transform.name] = transform;
            }

            foreach (var renderer in avatar.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (renderer.sharedMesh == null || !plain.Contains(renderer.sharedMesh)) continue;
                if (!sources.TryGetValue(renderer.name, out var source))
                    throw new InvalidOperationException(path + " has no mesh named \"" + renderer.name + "\"; every look must have the same objects.");
                var missing = source.bones.Where(bone => !bones.ContainsKey(bone.name)).Select(bone => bone.name).ToList();
                if (missing.Count > 0)
                    throw new InvalidOperationException("The avatar lacks bones that \"" + renderer.name + "\" in " + path + " is skinned to: " + string.Join(", ", missing));
                if (source.sharedMesh.subMeshCount != renderer.sharedMesh.subMeshCount)
                    throw new InvalidOperationException("\"" + renderer.name + "\" in " + path + " has " + source.sharedMesh.subMeshCount +
                                                        " material slots and the plain figure " + renderer.sharedMesh.subMeshCount + ".");

                renderer.sharedMesh = source.sharedMesh;
                renderer.bones = source.bones.Select(bone => bones[bone.name]).ToArray();
                renderer.localBounds = source.localBounds;
            }
        }

        public static JObject Skeleton() => JObject.Parse(File.ReadAllText(Package + "/Spec/skeleton.json"));

        public static JObject Model() => JObject.Parse(File.ReadAllText(Package + "/Spec/model.json"));

        [MenuItem("Tools/Wirenook/Meta/Rebuild")]
        [AvatarRootBuilder]
        public static void Rebuild()
        {
            Materials();
            // The model picks up the generated material by name on import,
            // and its humanoid description is saved with it (see MetaModelImporter.Describe).
            var importer = AssetImporter.GetAtPath(ModelPath) as ModelImporter
                           ?? throw new FileNotFoundException("Export the model from Blender first (blender/meta/export_meta.py).", ModelPath);
            MetaModelImporter.Describe(importer, AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath));
            importer.SaveAndReimport();
            Fx();
            Menus();
            Root();
            AssetDatabase.SaveAssets();
            Debug.Log("[meta] " + MetaLocomotion.RebuildIfStale());
            Debug.Log("[meta] Rebuilt generated assets.");
        }

        private static Texture2D Texture(JObject model, string which)
        {
            var path = Package + "/" + (string)model["atlas"][which];
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path)
                   ?? throw new FileNotFoundException("Build the model first (blender/meta/build_meta.py writes the textures).", path);
        }

        private static void Materials()
        {
            var model = Model();
            // The shared toon set-up: no brightness floor, the stencil mark,
            // the glitch and the signs. No outline: the pixels are the drawing.
            var solid = AssetFolders.LoadOrCreate(MaterialPath((string)model["material"]), () => new Material(Shader.Find(ToonMaterial.ShaderName)));
            ToonMaterial.Configure(solid, Texture(model, "texture"), Texture(model, "emission"), doubleSided: false);
            // Runes and gems should read at full strength, in the colour they are painted.
            solid.SetColor("_EmissionColor", Color.white);
            WirenookSignature.Paint(solid, Texture(model, "tint"));
            EditorUtility.SetDirty(solid);
            AssetDatabase.SaveAssets();
        }

        /// <summary>
        /// The FX controller of the plain figure, which does nothing: it has
        /// no face to move. Layers 1 and 2 are still kept, empty, because
        /// that is where every avatar on this pipeline has its hand
        /// expressions, MMD worlds silence exactly those two, and features
        /// are merged in after them. A look's is <see cref="LookFx"/>.
        /// </summary>
        private static void Fx()
        {
            var fx = ControllerBuilder.Rebuild(FxPath);
            fx.Layer("Base").State("Idle");
            fx.Layer("Left Hand (unused)").State("Idle");
            fx.Layer("Right Hand (unused)").State("Idle");
            fx.Save();
            foreach (var look in LooksWithMasks()) LookFx(look);
        }

        /// <summary>The hands' faces on a look: which gesture shows which mask, and how long a swap takes.</summary>
        private const string MasksSpecPath = Package + "/Spec/masks.json";

        /// <summary>Synced bool, saved, on by default: whether the mask is worn at all.</summary>
        public const string MaskParameter = "Meta/Mask";

        /// <summary>The object a build adds the mask's menu entry and parameter on.</summary>
        public const string MaskMenuName = "Mask Menu";

        /// <summary>The FX controller of a look that carries masks: the plain one's, with the masks in its hand layers.</summary>
        public static string LookFxPath(string look) => Generated + "/meta-" + look + "-fx.controller";

        /// <summary>The looks of Spec/model.json that carry masks, and the mask each rests in.</summary>
        public static Dictionary<string, string> LooksWithMasks()
        {
            var looks = (JObject)Model()["looks"] ?? new JObject();
            return looks.Properties().Where(pair => pair.Value["rests"] != null).ToDictionary(pair => pair.Name, pair => (string)pair.Value["rests"]);
        }

        /// <summary>The masks a look carries, by name, with their bones; and the bone that holds them all.</summary>
        public static (string holder, Dictionary<string, string> bones) Masks()
        {
            var masks = Model()["masks"] ?? throw new InvalidDataException("Spec/model.json lists no masks; build the model (blender/meta/build_meta.py).");
            return ((string)masks["holder"], ((JObject)masks["bones"]).Properties().ToDictionary(pair => pair.Name, pair => (string)pair.Value));
        }

        /// <summary>
        /// The axis of a mask's bone that runs across the figure, from its
        /// left to its right: scaled to nothing along it, a mask is turned
        /// edge on and gone.
        /// </summary>
        public static string Across(Transform bone, Transform root) => Along(bone, root.right);

        /// <summary>
        /// The two axes a mask is put away along: across it and through it.
        /// Gathered on both, it is a line, which nothing draws from any side;
        /// gathered across alone it would be a sheet seen edge on, a sliver
        /// from anywhere but straight ahead.
        /// </summary>
        public static string[] Folded(Transform bone, Transform root) => new[] { Along(bone, root.right), Along(bone, root.forward) };

        private static string Along(Transform bone, Vector3 direction)
        {
            var axes = new[] { Vector3.right, Vector3.up, Vector3.forward };
            var best = Enumerable.Range(0, 3).OrderByDescending(axis => Mathf.Abs(Vector3.Dot(bone.rotation * axes[axis], direction))).First();
            return "m_LocalScale." + "xyz"[best];
        }

        /// <summary>
        /// A look's FX controller. Layer 1, Masks, swaps the mask in the hood
        /// as the hands' gestures say (Spec/masks.json), the right hand
        /// winning: the mask going narrows to nothing, as if turned edge on,
        /// and the one coming widens in its place. Layer 2, Mask Worn, puts
        /// them all away while the wearer has switched the mask off. Nothing
        /// else: a look has no more face than the plain figure.
        /// </summary>
        private static void LookFx(KeyValuePair<string, string> look)
        {
            var spec = JObject.Parse(File.ReadAllText(MasksSpecPath));
            var turn = (float)spec["turnSeconds"];
            var (holderName, bones) = Masks();
            var rests = look.Value;
            if (!bones.ContainsKey(rests)) throw new InvalidDataException("The look " + look.Key + " rests in the mask " + rests + ", which Spec/model.json does not list.");

            var gestures = CassSpec.Gestures();
            var map = ((JObject)spec["expressions"]).Properties().ToDictionary(pair => pair.Name, pair => (string)pair.Value);
            foreach (var hand in new[] { Hand.Left, Hand.Right })
            foreach (var expression in gestures.For(hand).Values)
            {
                if (!map.TryGetValue(expression, out var mask))
                    throw new InvalidDataException("Spec/masks.json says nothing of cass's expression \"" + expression + "\", which the " + hand + " hand makes.");
                if (!bones.ContainsKey(mask))
                    throw new InvalidDataException("Spec/masks.json shows the mask \"" + mask + "\" for " + expression + "; the masks are " + string.Join(", ", bones.Keys) + ".");
            }

            var model = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
            var holder = FeaturePrefab.Find(model, holderName);
            var holderPath = FeaturePrefab.PathTo(model, holder);
            var paths = bones.ToDictionary(pair => pair.Key, pair => FeaturePrefab.PathTo(model, FeaturePrefab.Find(model, pair.Value)));
            var folded = bones.ToDictionary(pair => pair.Key, pair => Folded(FeaturePrefab.Find(model, pair.Value), model.transform));

            var fx = ControllerBuilder.Rebuild(LookFxPath(look.Key));
            fx.Int("GestureLeft").Int("GestureRight").Bool(MaskParameter, true);
            fx.Layer("Base").State("Idle");

            // One state a mask: it widens in the second half of a turn,
            // while the transition into it narrows the one before over the first.
            AnimationClip Wearing(string worn) => fx.Clip("mask " + worn, clip =>
            {
                foreach (var mask in bones.Keys)
                {
                    var width = mask == worn
                        ? new AnimationCurve(new Keyframe(0f, 0f, 0f, 0f), new Keyframe(turn / 2f, 0f, 0f, 0f), new Keyframe(turn, 1f, 0f, 0f))
                        : AnimationCurve.Constant(0f, turn, 0f);
                    // All three, the upright one at its size: a scale is bound whole.
                    foreach (var axis in new[] { "m_LocalScale.x", "m_LocalScale.y", "m_LocalScale.z" })
                        clip.Curve(paths[mask], typeof(Transform), axis, folded[mask].Contains(axis) ? width : AnimationCurve.Constant(0f, turn, 1f));
                }
            });

            var masks = fx.Layer("Masks");
            // The layer's default: the resting mask, whole from the first
            // frame, as the build leaves the bones (WearMasks), so that
            // someone with the avatar's animations blocked sees the same.
            var rested = masks.State("Rested", fx.Clip("mask " + rests + " rested", clip =>
            {
                foreach (var mask in bones.Keys)
                foreach (var axis in new[] { "m_LocalScale.x", "m_LocalScale.y", "m_LocalScale.z" })
                    clip.Curve(paths[mask], typeof(Transform), axis, AnimationCurve.Constant(0f, 1f / 60f, !folded[mask].Contains(axis) || mask == rests ? 1f : 0f));
            }));
            var states = bones.Keys.ToDictionary(mask => mask, mask => masks.State(mask, Wearing(mask)));

            var right = gestures.For(Hand.Right);
            var left = gestures.For(Hand.Left);

            // What shows a mask: a right-hand gesture for it, or a left-hand
            // one while the right makes none; for the resting mask, also no
            // gesture that shows anything.
            void Conditions(TransitionBuilder into, string mask)
            {
                var first = true;
                void Alternative()
                {
                    if (!first) into.Or();
                    first = false;
                }

                foreach (var pair in right.Where(pair => map[pair.Value] == mask))
                {
                    Alternative();
                    into.Equal("GestureRight", pair.Key);
                }

                foreach (var pair in left.Where(pair => map[pair.Value] == mask))
                {
                    Alternative();
                    into.Equal("GestureLeft", pair.Key);
                    foreach (var other in right.Keys) into.NotEqual("GestureRight", other);
                }

                if (mask != rests) return;
                Alternative();
                foreach (var other in right.Keys) into.NotEqual("GestureRight", other);
                foreach (var other in left.Keys) into.NotEqual("GestureLeft", other);
            }

            // Any other mask, from wherever the layer is; back to the resting
            // one only from another, so that Rested never swaps it for itself.
            foreach (var mask in bones.Keys.Where(mask => mask != rests)) Conditions(masks.Any(states[mask]).Fade(turn / 2f), mask);
            foreach (var mask in bones.Keys.Where(mask => mask != rests)) Conditions(states[mask].To(states[rests]).Fade(turn / 2f), rests);

            // A mask with no gesture of its own still has its state, and an
            // Any State transition with no condition would fire on every frame.
            foreach (var mask in bones.Keys.Where(mask => mask != rests && !right.Values.Concat(left.Values).Any(expression => map[expression] == mask)))
                throw new InvalidDataException("No gesture shows the mask \"" + mask + "\" (Spec/masks.json); every mask should have one.");

            var worn = fx.Layer("Mask Worn");
            var on = worn.State("Worn", fx.Clip("masks worn", clip => PopToggle.Scale(clip, holderPath, AnimationCurve.Constant(0f, 1f / 60f, 1f))));
            var off = worn.State("Put Away", fx.Clip("masks put away", clip => PopToggle.Scale(clip, holderPath, AnimationCurve.Constant(0f, 1f / 60f, 0f))));
            on.To(off).Fade(0.25f).IfFalse(MaskParameter);
            off.To(on).Fade(0.25f).IfTrue(MaskParameter);
            fx.Save();
        }

        /// <summary>
        /// On the copy a build works on, for a variant that wears a look with
        /// masks: the look's FX controller in place of the plain one, every
        /// mask but the one it rests in turned edge on (so that a picture of
        /// the avatar, or a client that has not run its animator yet, shows
        /// one mask and not all of them), and a menu entry to put the mask
        /// away (in the Presence folder, or at the top without one), with its parameter.
        /// </summary>
        public static void WearMasks(GameObject avatar, string look)
        {
            if (!LooksWithMasks().TryGetValue(look, out var rests)) return;
            var descriptor = avatar.GetComponent<VRCAvatarDescriptor>();
            var controller = AssetDatabase.LoadAssetAtPath<RuntimeAnimatorController>(LookFxPath(look))
                             ?? throw new FileNotFoundException("Rebuild the meta figure (Tools > Wirenook > Meta > Rebuild): the look's controller is missing.", LookFxPath(look));
            var layers = descriptor.baseAnimationLayers;
            for (var index = 0; index < layers.Length; index++)
            {
                if (layers[index].type != VRCAvatarDescriptor.AnimLayerType.FX) continue;
                layers[index].animatorController = controller;
                layers[index].isDefault = false;
            }

            descriptor.baseAnimationLayers = layers;

            var (_, bones) = Masks();
            foreach (var pair in bones.Where(pair => pair.Key != rests))
            {
                var bone = FeaturePrefab.Find(avatar, pair.Value);
                var scale = bone.localScale;
                foreach (var axis in Folded(bone, avatar.transform))
                {
                    if (axis.EndsWith("x")) scale.x = 0f;
                    else if (axis.EndsWith("y")) scale.y = 0f;
                    else scale.z = 0f;
                }

                bone.localScale = scale;
            }

            // In the Presence folder, how the wearer is seen, where the avatar
            // has one: a tragedian's top menu is full, and an entry more there
            // would push the kit itself onto a second page.
            var presence = avatar.GetComponentsInChildren<nadena.dev.modular_avatar.core.ModularAvatarMenuItem>(true).FirstOrDefault(entry =>
                entry.label == "Presence" && entry.MenuSource == nadena.dev.modular_avatar.core.SubmenuSource.Children &&
                entry.Control.type == VRCExpressionsMenu.Control.ControlType.SubMenu);
            var menu = FeaturePrefab.Child(presence != null ? presence.gameObject : avatar, MaskMenuName);
            if (presence == null) FeaturePrefab.InstallMenu(menu);
            FeaturePrefab.MenuToggle(menu, "Mask", "expressions", MaskParameter);
            var item = menu.GetComponent<nadena.dev.modular_avatar.core.ModularAvatarMenuItem>();
            item.isSaved = true;
            item.isDefault = true;
            FeaturePrefab.Parameters(menu, FeaturePrefab.SyncedBool(MaskParameter, true, saved: true));
        }

        /// <summary>An empty menu and parameter list: everything in them comes from features, through Modular Avatar.</summary>
        private static void Menus()
        {
            var parameters = AssetFolders.LoadOrCreate(ParametersPath, ScriptableObject.CreateInstance<VRCExpressionParameters>);
            parameters.parameters = new VRCExpressionParameters.Parameter[0];
            EditorUtility.SetDirty(parameters);
            var menu = AssetFolders.LoadOrCreate(MenuPath, ScriptableObject.CreateInstance<VRCExpressionsMenu>);
            menu.controls = new List<VRCExpressionsMenu.Control>();
            EditorUtility.SetDirty(menu);
        }

        private static void Root()
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
            if (prefab == null) throw new FileNotFoundException("Export the model from Blender first (blender/meta/export_meta.py).", ModelPath);
            if (!File.Exists(RootPath))
            {
                AssetFolders.Ensure(Path.GetDirectoryName(RootPath));
                var instance = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
                try
                {
                    // Saving an unmodified prefab instance as a new asset makes a variant of it.
                    PrefabUtility.SaveAsPrefabAsset(instance, RootPath);
                }
                finally
                {
                    UnityEngine.Object.DestroyImmediate(instance);
                }
            }

            var model = Model();
            var skeleton = Skeleton();
            var root = PrefabUtility.LoadPrefabContents(RootPath);
            try
            {
                var bodyTransform = root.transform.Find(Mesh);
                var body = bodyTransform != null ? bodyTransform.GetComponent<SkinnedMeshRenderer>() : null;
                if (body == null) throw new InvalidOperationException("The model needs a skinned mesh named \"" + Mesh + "\" directly under its root.");

                var descriptor = FeaturePrefab.Ensure<VRCAvatarDescriptor>(root);
                FeaturePrefab.Ensure<PipelineManager>(root);

                // Inside the hood, where eyes would be.
                var view = model["viewPosition"]["unity"];
                descriptor.ViewPosition = new Vector3((float)view[0], (float)view[1], (float)view[2]);

                // No mouth to move. VRChat still writes Viseme and Voice for
                // any feature that wants to answer to the wearer's voice.
                descriptor.lipSync = VRC_AvatarDescriptor.LipSyncStyle.VisemeParameterOnly;
                descriptor.VisemeSkinnedMesh = null;
                descriptor.enableEyeLook = false;

                var controller = AssetDatabase.LoadAssetAtPath<RuntimeAnimatorController>(FxPath);
                descriptor.customizeAnimationLayers = true;
                descriptor.baseAnimationLayers = new[]
                {
                    Layer(VRCAvatarDescriptor.AnimLayerType.Base, null),
                    Layer(VRCAvatarDescriptor.AnimLayerType.Additive, null),
                    Layer(VRCAvatarDescriptor.AnimLayerType.Gesture, null),
                    Layer(VRCAvatarDescriptor.AnimLayerType.Action, null),
                    Layer(VRCAvatarDescriptor.AnimLayerType.FX, controller),
                };
                descriptor.specialAnimationLayers = new[]
                {
                    Layer(VRCAvatarDescriptor.AnimLayerType.Sitting, null),
                    Layer(VRCAvatarDescriptor.AnimLayerType.TPose, null),
                    Layer(VRCAvatarDescriptor.AnimLayerType.IKPose, null),
                };
                descriptor.customExpressions = true;
                descriptor.expressionsMenu = AssetDatabase.LoadAssetAtPath<VRCExpressionsMenu>(MenuPath);
                descriptor.expressionParameters = AssetDatabase.LoadAssetAtPath<VRCExpressionParameters>(ParametersPath);
                descriptor.autoLocomotion = true;
                descriptor.autoFootsteps = true;

                SeenHead(root, skeleton);
                Sway(root, model);

                // One mesh now, and props and signs that join it later need
                // it to be alike in what a build compares; and the optimiser
                // that does the joining.
                CassPrefabs.UnifyRenderers(root, CassSpec.Skeleton());
                CassPrefabs.ConfigureOptimizer(root);
                // There is no face for an MMD world to animate, and keeping the
                // mesh apart for one would cost the rank a second skinned mesh
                // as soon as a prop joined the avatar.
                Optimizer(root, "mmdWorldCompatibility", false);

                PrefabUtility.SaveAsPrefabAsset(root, RootPath);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(root);
            }
        }

        /// <summary>
        /// Makes each bone that Spec/skeleton.json calls the seen twin of a
        /// humanoid bone (the hood's, <c>HeadVisual</c>) turn as that bone
        /// turns, and hides it from its wearer's own view, which VRChat
        /// does by itself only for the humanoid head and what hangs off it.
        ///
        /// It copies the turn and not the place: the two rest in one place
        /// under one parent, and the place is exactly what the twin must
        /// not copy when the humanoid bone is sent away.
        /// </summary>
        private static void SeenHead(GameObject root, JObject skeleton)
        {
            var twins = skeleton["extra"].Where(bone => bone["visual"] != null).ToList();
            var chop = FeaturePrefab.Ensure<VRCHeadChop>(root);
            chop.globalScaleFactor = 1f;
            chop.targetBones = twins.Select(twin => new VRCHeadChop.HeadChopBone
            {
                transform = FeaturePrefab.Find(root, (string)twin["name"]),
                scaleFactor = 0f,
                applyCondition = VRCHeadChop.HeadChopBone.ApplyCondition.AlwaysApply,
            }).ToArray();

            foreach (var twin in twins)
            {
                var seen = FeaturePrefab.Find(root, (string)twin["name"]);
                var humanoid = FeaturePrefab.Find(root, (string)twin["visual"]);
                if (seen.parent != humanoid.parent || (seen.localPosition - humanoid.localPosition).sqrMagnitude > 1e-10f)
                    throw new InvalidOperationException(seen.name + " must rest where " + humanoid.name + " does, under the same parent.");
                if (humanoid.childCount > 0)
                    throw new InvalidOperationException(humanoid.name + " has children; everything of the head belongs under " + seen.name + ".");

                var follow = FeaturePrefab.Ensure<VRCRotationConstraint>(seen.gameObject);
                follow.ClearSources();
                follow.AddSource(new VRCConstraintSource { SourceTransform = humanoid, Weight = 1f });
                follow.RotationOffset = Vector3.zero;
                follow.RotationAtRest = seen.localEulerAngles;
                // Siblings: the one's turn under the neck is the other's.
                follow.SolveInLocalSpace = true;
                follow.IsActive = true;
                follow.Locked = true;
                follow.FreezeToWorld = false;

                // Says so to the features: what they attach to the head goes
                // to the twin, and one of them may move the humanoid bone.
                if ((string)twin["visual"] == "Head") FeaturePrefab.Ensure<WirenookFreeHead>(root).visual = seen;
            }
        }

        /// <summary>
        /// The hood's point and the lobe of each cuff hang and lag a little.
        /// The physics sits on objects of its own under one holder that
        /// mobile builds leave out, bones and all else untouched: left
        /// rigid, the figure still looks right, and without them it has no
        /// physics for VRChat to count there.
        /// </summary>
        private static void Sway(GameObject root, JObject model)
        {
            var holder = FeaturePrefab.Child(root, SwayHolder);
            FeaturePrefab.Ensure<WirenookPcOnly>(holder);
            var wanted = new HashSet<string>();
            foreach (var chain in model["sway"])
            {
                var bones = chain["bones"].Select(bone => FeaturePrefab.Find(root, (string)bone)).ToList();
                var kind = (string)chain["kind"];
                wanted.Add(bones[0].name);
                var sway = FeaturePrefab.Ensure<VRCPhysBone>(FeaturePrefab.Child(holder, bones[0].name));
                sway.rootTransform = bones[0];
                // The far end of the last bone: a chain of one bone has nothing to swing without it.
                var end = chain["endUnity"];
                var last = bones[bones.Count - 1];
                sway.endpointPosition = last.InverseTransformPoint(root.transform.TransformPoint(
                    new Vector3((float)end[0], (float)end[1], (float)end[2])));
                sway.integrationType = VRCPhysBoneBase.IntegrationType.Simplified;
                sway.multiChildType = VRCPhysBoneBase.MultiChildType.Ignore;
                sway.limitType = VRCPhysBoneBase.LimitType.Angle;
                sway.allowCollision = VRCPhysBoneBase.AdvancedBool.False;
                // Not for grabbing: whoever runs a game should not be led about by the hood.
                sway.allowGrabbing = VRCPhysBoneBase.AdvancedBool.False;
                sway.allowPosing = VRCPhysBoneBase.AdvancedBool.False;
                sway.isAnimated = false;
                sway.radius = 0.03f;
                switch (kind)
                {
                    case "hood":
                        // Cloth with some body: it trails a turn of the head and settles.
                        sway.pull = 0.35f;
                        sway.spring = 0.3f;
                        sway.stiffness = 0.2f;
                        sway.gravity = 0.15f;
                        sway.gravityFalloff = 1f;
                        sway.immobile = 0.2f;
                        sway.maxAngleX = 30f;
                        break;
                    case "sleeve":
                        // The lobe hangs: it wants to point down whichever way the arm goes.
                        sway.pull = 0.2f;
                        sway.spring = 0.35f;
                        sway.stiffness = 0f;
                        sway.gravity = 0.7f;
                        sway.gravityFalloff = 0f;
                        sway.immobile = 0f;
                        sway.maxAngleX = 75f;
                        break;
                    default:
                        throw new InvalidDataException("Spec/model.json lists a sway chain of kind \"" + kind + "\"; there are hood and sleeve.");
                }
            }

            // A chain the model no longer has.
            foreach (var stale in holder.transform.Cast<Transform>().Where(child => !wanted.Contains(child.name)).ToList())
                UnityEngine.Object.DestroyImmediate(stale.gameObject);
        }

        private static void Optimizer(GameObject root, string setting, bool value)
        {
            var type = Type.GetType("Anatawa12.AvatarOptimizer.TraceAndOptimize, com.anatawa12.avatar-optimizer.runtime");
            var serialized = new SerializedObject(root.GetComponent(type));
            serialized.FindProperty(setting).boolValue = value;
            serialized.ApplyModifiedPropertiesWithoutUndo();
        }

        private static VRCAvatarDescriptor.CustomAnimLayer Layer(VRCAvatarDescriptor.AnimLayerType type, RuntimeAnimatorController controller)
        {
            return new VRCAvatarDescriptor.CustomAnimLayer
            {
                type = type,
                animatorController = controller,
                isDefault = controller == null,
            };
        }
    }
}
