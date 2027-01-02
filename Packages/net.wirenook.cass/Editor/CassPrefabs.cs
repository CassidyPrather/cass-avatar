using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using VRC.Core;
using VRC.Dynamics;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;
using VRC.SDK3.Dynamics.Constraint.Components;
using VRC.SDK3.Dynamics.PhysBone.Components;
using VRC.SDKBase;
using nadena.dev.modular_avatar.core;
using Wirenook.Assets;
using Wirenook.Assets.Editor;
using Wirenook.Cass.Core;

namespace Wirenook.Cass.Editor
{
    /// <summary>
    /// Builds the prefab chain: the Blender export, the one root avatar prefab
    /// that is a variant of it, and the upload variants layered on top.
    ///
    /// Prefabs are edited in place, never recreated: a variant stores its
    /// overrides against the ids inside its parent, and recreating the parent
    /// would orphan every one of them along with any hand edits.
    /// </summary>
    public static class CassPrefabs
    {
        public const string RootPath = CassSpec.PrefabFolder + "/cass-root.prefab";

        /// <summary>How far the eye bones turn at the edges of the gaze, in degrees.</summary>
        private const float EyeUp = 8f, EyeDown = 10f, EyeSide = 10f;

        /// <summary>
        /// How thick the skirt's chains are, in metres, and how far a bone of one may turn on its
        /// hinge, in degrees. blender/scripts/preview.py lays the skirt over posed legs with the same two.
        /// </summary>
        private const float SkirtRadius = 0.03f, SkirtLimit = 80f;

        /// <summary>A blendshape that moves the irises and nothing else, used to find where the eyes are.</summary>
        private const string IrisShape = "瞳小";

        public static string VariantPath(string slug) => CassSpec.PrefabFolder + "/Variants/" + slug + ".prefab";

        public static void Rebuild()
        {
            EnsureVariantOf(CassSpec.ModelPath, RootPath);
            Edit(RootPath, ConfigureRoot);

            var spec = CassSpec.Variants();
            foreach (var variant in spec.Variants)
            {
                // A variant that carries something kept out of the repository can only
                // be made where that thing is. Elsewhere its prefab is left exactly as
                // it was committed; touching it would drop the reference.
                var absent = variant.Absent();
                if (absent.Count > 0)
                {
                    Debug.Log("[cass] Variant " + variant.Slug + " is left as it is: " + Unavailable(variant, absent));
                    continue;
                }

                var parent = variant.Extends != null ? VariantPath(variant.Extends) : variant.Root ?? RootPath;
                EnsureVariantOf(parent, VariantPath(variant.Slug));
                Edit(VariantPath(variant.Slug), root => ConfigureVariant(root, variant, spec));
            }

            SeparateBlueprints();
        }

        /// <summary>
        /// Gives every variant its own avatar id. A variant that extends
        /// another inherits its parent's blueprint id like any other
        /// property, and uploading it would then replace the parent's avatar
        /// on VRChat. Wherever a variant holds the same id as the one it
        /// extends, the id is cleared, so its first upload reserves a new one.
        /// </summary>
        public static void SeparateBlueprints()
        {
            // The spec lists a variant after the one it extends, so a cleared
            // id is what the next level down is compared against.
            foreach (var variant in CassSpec.Variants().Variants.Where(variant => variant.Extends != null))
            {
                var inherited = BlueprintOf(variant.Extends);
                if (string.IsNullOrEmpty(inherited) || BlueprintOf(variant.Slug) != inherited) continue;
                Edit(VariantPath(variant.Slug), root => root.GetComponent<PipelineManager>().blueprintId = "");
            }
        }

        /// <summary>The avatar id a variant uploads to; empty until its first upload.</summary>
        public static string BlueprintOf(string slug)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(VariantPath(slug));
            var pipeline = prefab != null ? prefab.GetComponent<PipelineManager>() : null;
            return pipeline != null ? pipeline.blueprintId ?? "" : "";
        }

        /// <summary>Another variant holding the same avatar id as this one, or null.</summary>
        public static string SharesBlueprintWith(string slug)
        {
            var blueprint = BlueprintOf(slug);
            if (string.IsNullOrEmpty(blueprint)) return null;
            return CassSpec.Variants().Variants
                .Select(variant => variant.Slug)
                .FirstOrDefault(other => other != slug && BlueprintOf(other) == blueprint);
        }

        private static void EnsureVariantOf(string parentPath, string path)
        {
            var parent = AssetDatabase.LoadAssetAtPath<GameObject>(parentPath);
            if (parent == null) throw new FileNotFoundException("Cannot create " + path + ": its parent prefab is missing.", parentPath);

            var keptBlueprint = "";
            if (File.Exists(path))
            {
                var existing = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (existing == null || PrefabUtility.GetCorrespondingObjectFromSource(existing) == parent) return;

                // The spec has moved this variant onto another parent. A prefab
                // cannot change what it is a variant of, so it is made again;
                // which is only safe for one nothing else is built on, and has
                // to keep the avatar id it uploads to.
                var slug = Path.GetFileNameWithoutExtension(path);
                var dependant = CassSpec.Variants().Variants.FirstOrDefault(variant => variant.Extends == slug);
                if (dependant != null)
                    throw new InvalidOperationException(slug + " cannot be moved onto " + parentPath + ": " + dependant.Slug +
                                                        " is built on it, and would lose everything it overrides.");
                var pipeline = existing.GetComponent<PipelineManager>();
                keptBlueprint = pipeline != null ? pipeline.blueprintId ?? "" : "";
                Debug.Log("[cass] " + slug + " is made again as a variant of " + parentPath + ", keeping its avatar id " + keptBlueprint + ".");
                AssetDatabase.DeleteAsset(path);
            }

            AssetFolders.Ensure(Path.GetDirectoryName(path));
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(parent);
            try
            {
                // Saving an unmodified prefab instance as a new asset makes a variant of it.
                PrefabUtility.SaveAsPrefabAsset(instance, path);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(instance);
            }

            if (keptBlueprint.Length > 0) Edit(path, root => Ensure<PipelineManager>(root).blueprintId = keptBlueprint);
        }

        private static void Edit(string path, Action<GameObject> configure)
        {
            var root = PrefabUtility.LoadPrefabContents(path);
            try
            {
                configure(root);
                PrefabUtility.SaveAsPrefabAsset(root, path);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(root);
            }
        }

        private static void ConfigureRoot(GameObject root)
        {
            var shapes = CassSpec.Blendshapes();
            var skeleton = CassSpec.Skeleton();

            // MMD worlds animate "Body" as a path from the avatar root, so the
            // mesh has to be a direct child with exactly that name.
            var bodyTransform = root.transform.Find(shapes.Mesh);
            var body = bodyTransform != null ? bodyTransform.GetComponent<SkinnedMeshRenderer>() : null;
            if (body == null)
                throw new InvalidOperationException("The model needs a skinned mesh named \"" + shapes.Mesh + "\" directly under its root.");
            RequireShapes(body, shapes);

            var descriptor = Ensure<VRCAvatarDescriptor>(root);
            Ensure<PipelineManager>(root);

            var leftEye = Bone(root, skeleton, HumanBodyBones.LeftEye);
            var rightEye = Bone(root, skeleton, HumanBodyBones.RightEye);
            descriptor.ViewPosition = ViewPoint(root, body);

            ConfigureLayers(descriptor);
            ConfigureEyes(descriptor, leftEye, rightEye);
            ConfigureFace(descriptor, body, shapes);

            // Keep the walk cycle while moving in full-body tracking; trackers
            // alone leave the legs sliding stiffly between steps.
            descriptor.autoLocomotion = true;
            descriptor.autoFootsteps = true;

            var tiles = CassSpec.Tiles();
            foreach (var chain in skeleton.ChainRoots())
            {
                var colliders = skeleton.CollidersFor(chain.Physics).Select(collider =>
                {
                    var built = ConfigureCollider(root, collider);
                    // One that stands for a garment rests as the garment does (CassFx.OutfitLayers switches it).
                    built.enabled = collider.Tile == null || tiles.Get(collider.Tile).Shown;
                    return (spec: collider, built);
                }).ToList();
                var chainRoot = Find(root, chain.Name);
                // Chains under one root that different capsules push (`chains`), or whose last bones
                // swing and do not (physics.json, `tip`), take a component for each kind: every bone a
                // capsule can push is a check that counts against the rank, so none is spent on a
                // capsule a chain cannot reach.
                CassSpec.Physics().TryGetValue(chain.Physics, out var numbers);
                var parts = chainRoot.Cast<Transform>().GroupBy(child =>
                        string.Join(",", colliders.Select(collider => collider.spec.Pushes(child.name) ? "1" : "0")) +
                        (numbers != null && numbers.TipSwings(child.name) ? " tip" : ""))
                    .Select(group => group.ToList()).ToList();
                // A chain of one bone has nothing under its root, which is then the chain.
                if (parts.Count == 0) parts.Add(new List<Transform>());
                var components = chainRoot.GetComponents<VRCPhysBone>().ToList();
                while (components.Count < parts.Count) components.Add(chainRoot.gameObject.AddComponent<VRCPhysBone>());
                foreach (var surplus in components.Skip(parts.Count)) UnityEngine.Object.DestroyImmediate(surplus, true);
                for (var part = 0; part < parts.Count; part++)
                {
                    var mine = parts[part];
                    var pushing = colliders.Where(collider => mine.Count == 0 || collider.spec.Pushes(mine[0].name)).Select(collider => collider.built).ToList();
                    var bone = ConfigurePhysBone(chainRoot, chain.Physics, pushing, components[part]);
                    if (mine.Count > 0 && numbers != null && numbers.TipSwings(mine[0].name)) bone.endpointPosition = new Vector3(0f, numbers.TipLength, 0f);
                    bone.ignoreTransforms = chainRoot.Cast<Transform>().Except(mine).ToList();
                    // A chain that carries one garment rests as that garment does, and the
                    // FX layer that shows the garment switches it on (CassFx.OutfitLayers).
                    // Nobody pays for the physics of cloth they cannot see.
                    bone.enabled = chain.Tile == null || tiles.Get(chain.Tile).Shown;
                    bone.resetWhenDisabled = chain.Tile != null;
                }
            }

            foreach (var twist in skeleton.TwistBones())
                ConfigureTwist(Find(root, twist.Name), Find(root, twist.TwistSource), twist.TwistWeight);
            foreach (var follow in skeleton.FollowBones())
                ConfigureFollow(Find(root, follow.Name), Find(root, follow.FollowSource), follow.FollowWeight);
            foreach (var tilt in skeleton.TiltBones())
                ConfigureTilt(root, Find(root, tilt.Name), Find(root, tilt.TiltSource), tilt.TiltWeight);
            UnifyRenderers(root, skeleton);
            ConfigureOptimizer(root);

            // First among the children, so "Outfit" comes before whatever
            // the variants' features add to the menu.
            var outfit = FeaturePrefab.Child(root, "Outfit Menu");
            outfit.transform.SetSiblingIndex(0);
            Ensure<ModularAvatarMenuInstaller>(outfit).menuToAppend =
                AssetDatabase.LoadAssetAtPath<VRCExpressionsMenu>(CassMenus.OutfitEntryPath);
            Ensure<WirenookPcOnly>(outfit);
        }

        /// <summary>
        /// Gives every mesh the same root bone, bounds and light-probe anchor.
        /// Unity picks these per mesh on import (a hat hangs off the head, boots
        /// off the hips), and renderers that disagree on them cannot be merged
        /// into one at build time. Sharing an anchor also stops the parts of
        /// the avatar from being lit by different probes in the same world.
        /// </summary>
        public static void UnifyRenderers(GameObject root, SkeletonSpec skeleton)
        {
            var renderers = root.GetComponentsInChildren<SkinnedMeshRenderer>(true);
            var hips = Bone(root, skeleton, HumanBodyBones.Hips);
            var chest = Bone(root, skeleton, HumanBodyBones.Chest);

            // The model is in its rest pose here, so the meshes' own bounds
            // describe the whole avatar; a margin covers what posing adds.
            var all = new Bounds(hips.position, Vector3.zero);
            foreach (var renderer in renderers)
            {
                var mesh = renderer.sharedMesh.bounds;
                all.Encapsulate(renderer.transform.TransformPoint(mesh.min));
                all.Encapsulate(renderer.transform.TransformPoint(mesh.max));
            }

            var local = new Bounds(hips.InverseTransformPoint(all.center), all.size * 1.1f);
            foreach (var renderer in renderers)
            {
                renderer.rootBone = hips;
                renderer.localBounds = local;
                renderer.probeAnchor = chest;
                renderer.updateWhenOffscreen = false;
            }
        }

        private static void RequireShapes(SkinnedMeshRenderer body, BlendshapeSpec shapes)
        {
            var mesh = body.sharedMesh;
            var required = shapes.Visemes
                .Concat(shapes.Tracking.Where(key => key.Core).Select(key => key.Key))
                .Concat(shapes.Mmd.Keys);
            var missing = required.Where(name => mesh.GetBlendShapeIndex(name) < 0).ToList();
            if (missing.Count > 0)
            {
                throw new InvalidOperationException(
                    shapes.Mesh + " is missing " + missing.Count + " required blendshape(s): " + string.Join(", ", missing));
            }
        }

        private static void ConfigureLayers(VRCAvatarDescriptor descriptor)
        {
            var fx = AssetDatabase.LoadAssetAtPath<RuntimeAnimatorController>(CassFx.ControllerPath);
            descriptor.customizeAnimationLayers = true;
            descriptor.baseAnimationLayers = new[]
            {
                Layer(VRCAvatarDescriptor.AnimLayerType.Base, null),
                Layer(VRCAvatarDescriptor.AnimLayerType.Additive, null),
                Layer(VRCAvatarDescriptor.AnimLayerType.Gesture, null),
                Layer(VRCAvatarDescriptor.AnimLayerType.Action, null),
                Layer(VRCAvatarDescriptor.AnimLayerType.FX, fx),
            };
            descriptor.specialAnimationLayers = new[]
            {
                Layer(VRCAvatarDescriptor.AnimLayerType.Sitting, null),
                Layer(VRCAvatarDescriptor.AnimLayerType.TPose, null),
                Layer(VRCAvatarDescriptor.AnimLayerType.IKPose, null),
            };

            descriptor.customExpressions = true;
            descriptor.expressionsMenu = AssetDatabase.LoadAssetAtPath<VRCExpressionsMenu>(CassMenus.MenuPath);
            descriptor.expressionParameters = AssetDatabase.LoadAssetAtPath<VRCExpressionParameters>(CassMenus.ParametersPath);
        }

        private static VRCAvatarDescriptor.CustomAnimLayer Layer(VRCAvatarDescriptor.AnimLayerType type,
            RuntimeAnimatorController controller)
        {
            return new VRCAvatarDescriptor.CustomAnimLayer
            {
                type = type,
                animatorController = controller,
                isDefault = controller == null,
            };
        }

        private static void ConfigureEyes(VRCAvatarDescriptor descriptor, Transform leftEye, Transform rightEye)
        {
            descriptor.enableEyeLook = true;
            var eyes = descriptor.customEyeLookSettings;
            eyes.eyeMovement = new VRCAvatarDescriptor.CustomEyeLookSettings.EyeMovements { confidence = 0.5f, excitement = 0.5f };
            eyes.leftEye = leftEye;
            eyes.rightEye = rightEye;
            // The gaze turns the eye bones. The irises are shells over the
            // face that slide across the eye whites, pivoting on bones deep
            // inside the head, so a few degrees carries them a long way; the
            // limits were measured on the model (blender/README.md).
            eyes.eyeGazeMode = VRCAvatarDescriptor.CustomEyeLookSettings.EyeGazeMode.BoneRotation;
            eyes.eyesLookingStraight = Rotations(Quaternion.identity);
            eyes.eyesLookingUp = Rotations(Quaternion.Euler(-EyeUp, 0f, 0f));
            eyes.eyesLookingDown = Rotations(Quaternion.Euler(EyeDown, 0f, 0f));
            eyes.eyesLookingLeft = Rotations(Quaternion.Euler(0f, -EyeSide, 0f));
            eyes.eyesLookingRight = Rotations(Quaternion.Euler(0f, EyeSide, 0f));
            // Eyelids come from the tracker when one is live and from the FX
            // blink layer otherwise; see CassFx.
            eyes.eyelidType = VRCAvatarDescriptor.EyelidType.FaceTracking;
            descriptor.customEyeLookSettings = eyes;
        }

        private static VRCAvatarDescriptor.CustomEyeLookSettings.EyeRotations Rotations(Quaternion rotation)
        {
            return new VRCAvatarDescriptor.CustomEyeLookSettings.EyeRotations { linked = true, left = rotation, right = rotation };
        }

        /// <summary>
        /// Native face tracking. The tracking keys are split into one
        /// blendshape set per face region so the FX controller can hand a
        /// single region to a gesture and leave the tracker the rest. Those
        /// sets start at weight 0 and are raised only while a tracker is live.
        /// Speech visemes get a set of their own that is always on.
        /// </summary>
        private static void ConfigureFace(VRCAvatarDescriptor descriptor, SkinnedMeshRenderer body, BlendshapeSpec shapes)
        {
            descriptor.lipSync = VRC_AvatarDescriptor.LipSyncStyle.VisemeBlendShapeFaceTracking;
            descriptor.VisemeSkinnedMesh = body;
            descriptor.VisemeBlendShapes = shapes.Visemes.ToArray();

            descriptor.enableFaceTracking = true;
            descriptor.useAllTrackingKeys = true;
            descriptor.faceTrackingMeshes = new List<SkinnedMeshRenderer> { body };

            var keyCount = (int)VRCAvatarDescriptor.FaceTrackingKey.Max;
            var sets = new List<VRCAvatarDescriptor.FaceTrackingBlendshapesSet>();
            foreach (var region in GestureLayout.TrackedRegions)
            {
                var set = EmptySet(region, 0f, keyCount, shapes.Visemes.Count);
                foreach (var key in shapes.Tracking.Where(key => key.Region == region))
                {
                    if (body.sharedMesh.GetBlendShapeIndex(key.Key) < 0) continue;
                    if (!Enum.TryParse<VRCAvatarDescriptor.FaceTrackingKey>(key.Key, out var index))
                        throw new InvalidDataException("blendshapes.json: \"" + key.Key + "\" is not a tracking key in this SDK.");
                    set.faceTrackingBlendshapeNames[(int)index] = key.Key;
                }

                sets.Add(set);
            }

            var visemes = EmptySet(CassFx.VisemeSet, 1f, keyCount, shapes.Visemes.Count);
            for (var i = 0; i < shapes.Visemes.Count; i++) visemes.visemeBlendshapeNames[i] = shapes.Visemes[i];
            sets.Add(visemes);

            descriptor.faceTrackingBlendshapesSetList = sets;
            // While a tracker is moving the mouth, let it; speech visemes on
            // top of a tracked mouth double every syllable.
            descriptor.visemeDampenMode = VRCAvatarDescriptor.VisemeDampenMode.DampenVisemes;
            descriptor.visemeDampenAmount = 0.8f;
        }

        private static VRCAvatarDescriptor.FaceTrackingBlendshapesSet EmptySet(string name, float weight, int keys, int visemes)
        {
            return new VRCAvatarDescriptor.FaceTrackingBlendshapesSet
            {
                setName = name,
                setWeight = weight,
                faceTrackingBlendshapeNames = Enumerable.Repeat("", keys).ToArray(),
                faceTrackingBlendshapeMultipliers = Enumerable.Repeat(1f, keys).ToArray(),
                visemeBlendshapeNames = Enumerable.Repeat("", visemes).ToArray(),
                visemeBlendshapeMultipliers = Enumerable.Repeat(1f, visemes).ToArray(),
            };
        }

        /// <summary>
        /// Where the wearer looks out from: between the irises, on the
        /// surface of the eyes. The eye bones cannot say, since they pivot
        /// from inside the head, so the irises are found by the vertices
        /// that the small-pupil blendshape moves.
        /// </summary>
        private static Vector3 ViewPoint(GameObject root, SkinnedMeshRenderer body)
        {
            var mesh = body.sharedMesh;
            var index = mesh.GetBlendShapeIndex(IrisShape);
            if (index < 0) throw new InvalidOperationException(mesh.name + " has no \"" + IrisShape + "\" blendshape to find the irises by.");
            var deltas = new Vector3[mesh.vertexCount];
            mesh.GetBlendShapeFrameVertices(index, 0, deltas, null, null);
            var vertices = mesh.vertices;
            var found = false;
            var bounds = new Bounds();
            for (var i = 0; i < vertices.Length; i++)
            {
                if (deltas[i].sqrMagnitude < 1e-10f) continue;
                var point = root.transform.InverseTransformPoint(body.transform.TransformPoint(vertices[i]));
                if (found) bounds.Encapsulate(point);
                else bounds = new Bounds(point, Vector3.zero);
                found = true;
            }

            if (!found) throw new InvalidOperationException("\"" + IrisShape + "\" moves no vertex of " + mesh.name + ".");
            return new Vector3(0f, bounds.center.y, bounds.max.z);
        }

        /// <summary>
        /// PhysBone settings by the name a chain root carries in skeleton.json:
        /// one component per ear, one for the tail, one for all of the hair
        /// and one for the skirt.
        ///
        /// Integration is Simplified throughout, which reads pull and spring.
        /// Stiffness only acts under Advanced integration; it is set so that
        /// a chain switched over starts from a sensible value.
        /// </summary>
        private static VRCPhysBone ConfigurePhysBone(Transform chainRoot, string physics, List<VRCPhysBoneColliderBase> colliders, VRCPhysBone bone)
        {
            bone.rootTransform = chainRoot;
            bone.integrationType = VRCPhysBoneBase.IntegrationType.Simplified;
            bone.limitType = VRCPhysBoneBase.LimitType.Angle;
            bone.limitRotation = Vector3.zero;
            bone.allowCollision = VRCPhysBoneBase.AdvancedBool.True;
            bone.colliders = colliders;
            bone.multiChildType = VRCPhysBoneBase.MultiChildType.Ignore;
            bone.endpointPosition = Vector3.zero;
            bone.gravityFalloff = 0f;
            bone.isAnimated = false;

            switch (physics)
            {
                case "ears":
                    // Stiff: they stand up, give a little when the head moves and come
                    // straight back, without the wobble a soft ear has. Still grabbable,
                    // posable and stretchy; these are for friends to play with. The
                    // narrow limit also keeps them off the brim of the hat.
                    // An ear turns where it meets the head and stays nearly
                    // straight above that: the tip may swing a third as far
                    // as the base (physics.json).
                    bone.stiffness = 0.75f;
                    Touchable(bone, true);
                    bone.grabMovement = 0.6f;
                    bone.maxStretch = 0.5f;
                    bone.maxSquish = 0.3f;
                    bone.stretchMotion = 0.4f;
                    // The gesture poses turn these bones (CassFx.PoseLayer);
                    // physics has to swing around the pose, not the rest.
                    bone.isAnimated = true;
                    break;
                case "tail":
                    // Short and springy; it should flick, not dangle.
                    bone.stiffness = 0.35f;
                    Touchable(bone, true);
                    bone.grabMovement = 0.5f;
                    bone.maxStretch = 0.2f;
                    bone.maxSquish = 0.2f;
                    bone.stretchMotion = 0.2f;
                    bone.isAnimated = true;
                    break;
                case "hair":
                    // The root does not move; each chain under it swings on its own.
                    // It follows the head, with enough lag to read as hair. Each
                    // bone may turn only a little from the one above it, and
                    // further out from the head than in towards it, so the locks
                    // bend along their length and stay off the face and the
                    // neck; the wearer's travel is mostly left out, so a run
                    // does not hold them against that limit (physics.json).
                    bone.stiffness = 0.15f;
                    Touchable(bone, false);
                    bone.maxStretch = 0f;
                    bone.maxSquish = 0f;
                    bone.stretchMotion = 0f;
                    break;
                case "skirt":
                    // Cloth on ten chains of three bones, hung from three roots: one that
                    // stays with the hips, and a lift for each leg that a constraint turns
                    // part of the way with the thigh (ConfigureFollow). Physics moves no
                    // root; each chain swings on a hinge, straight out from the body or
                    // back in, so a leg that lifts a chain cannot shed it to one side. Low pull and
                    // some spring let the hem trail and settle; gravity is felt only away
                    // from rest, so the skirt keeps its flare standing and drapes when
                    // it is lifted or the hips tilt. Part of the wearer's own travel is
                    // left out, or a run would press the whole front against the legs.
                    bone.pull = 0.2f;
                    bone.spring = 0.35f;
                    bone.stiffness = 0.2f;
                    bone.gravity = 0.25f;
                    bone.gravityFalloff = 1f;
                    bone.immobile = 0.35f;
                    bone.radius = SkirtRadius;
                    bone.limitType = VRCPhysBoneBase.LimitType.Hinge;
                    bone.maxAngleX = SkirtLimit;
                    // The chains have no leaf bones, so the last bone of each gets its length from here.
                    bone.endpointPosition = SkirtEndpoint(chainRoot);
                    Touchable(bone, false);
                    bone.maxStretch = 0f;
                    bone.maxSquish = 0f;
                    bone.stretchMotion = 0f;
                    break;
                case "hem":
                    // The lowest part of the tiered skirt, one bone to each leg in front and one behind,
                    // under bones that go with the legs by constraints (carried.py). Everything that has to
                    // be right is done by those; this lets the hem trail and settle (physics.json).
                    bone.stiffness = 0.2f;
                    bone.gravityFalloff = 1f;
                    bone.limitType = VRCPhysBoneBase.LimitType.Hinge;
                    var length = CassSpec.Skeleton().Extra.First(extra => extra.Name == chainRoot.name).Length;
                    if (length <= 0f) throw new InvalidDataException("skeleton.json: " + chainRoot.name + " is a chain of one bone and needs a `length`.");
                    bone.endpointPosition = new Vector3(0f, length, 0f);
                    Touchable(bone, false);
                    bone.maxStretch = 0f;
                    bone.maxSquish = 0f;
                    bone.stretchMotion = 0f;
                    break;
                default:
                    throw new InvalidDataException("skeleton.json: \"" + physics + "\" (on " + chainRoot.name + ") is not a known set of physics settings.");
            }

            // The numbers that Blender poses the chains by as well (blender/scripts/sway.py).
            bone.immobileType = VRCPhysBoneBase.ImmobileType.AllMotion;
            if (CassSpec.Physics().TryGetValue(physics, out var numbers))
            {
                bone.pull = numbers.Pull;
                bone.spring = numbers.Spring;
                bone.gravity = numbers.Gravity;
                bone.immobile = numbers.Immobile;
                bone.immobileType = numbers.World ? VRCPhysBoneBase.ImmobileType.World : VRCPhysBoneBase.ImmobileType.AllMotion;
                bone.radius = numbers.Radius;
                bone.maxAngleX = numbers.MaxAngle;
                bone.maxAngleXCurve = Mathf.Approximately(numbers.TipAngle, 1f) ? null : AnimationCurve.Linear(0f, 1f, 1f, numbers.TipAngle);
                // Bones are exported with Y along their length and, for these chains, Z pointing out
                // from the head or the body: a turn about X leans the limit outward.
                bone.limitRotation = new Vector3(numbers.Lean * Outward(chainRoot, numbers.Lean), 0f, 0f);
            }

            return bone;
        }

        /// <summary>
        /// Checks that the skirt's chains are built the way its hinge needs,
        /// and returns the offset that stands in for the leaf bone the model
        /// does not have.
        ///
        /// A hinge limit turns a bone about its own X axis. Blender rolls each
        /// skirt bone so that its Y axis runs down the cloth and its Z axis
        /// points out from the body, which puts X along the cloth and makes
        /// the hinge swing outward. A chain rolled any other way would be
        /// held flat against the leg that pushes it, so that is an error here
        /// and not something to find out in game.
        /// </summary>
        private static Vector3 SkirtEndpoint(Transform skirtRoot)
        {
            var avatar = skirtRoot.root;
            var lengths = new List<float>();
            foreach (Transform first in skirtRoot)
            {
                // Out from the middle of the body, not from the root: a lift sits at a hip joint, to one side.
                var outward = avatar.InverseTransformDirection(first.position - skirtRoot.parent.position);
                outward.y = 0f;
                var faces = avatar.InverseTransformDirection(first.forward);
                if (Vector3.Dot(faces, outward.normalized) < 0.7f)
                    throw new InvalidDataException("Skirt bone " + first.name + " does not have its Z axis pointing out from the body; its hinge would not swing outward.");

                var last = first;
                while (last.childCount > 0)
                {
                    last = last.GetChild(0);
                    if (last.localPosition.normalized.y < 0.95f)
                        throw new InvalidDataException("Skirt bone " + last.name + " is not along its parent's Y axis.");
                }

                lengths.Add(last.localPosition.magnitude);
            }

            if (lengths.Count == 0) throw new InvalidDataException(skirtRoot.name + " has no chains under it.");
            return new Vector3(0f, lengths.Average(), 0f);
        }

        /// <summary>
        /// A capsule on a bone that the chains listing it are kept outside
        /// of: along the bone from its joint to the next one, or between two
        /// points given from its joint (skeleton.json, `span`). It pushes
        /// nothing else: not the avatar's other chains, and not other
        /// people's.
        /// </summary>
        private static VRCPhysBoneColliderBase ConfigureCollider(GameObject avatar, BoneCollider spec)
        {
            var root = avatar.transform;
            var bone = Find(avatar, spec.Bone);
            Vector3 from, until;
            if (spec.Span == null)
            {
                from = Vector3.zero;
                until = bone.InverseTransformPoint(Find(avatar, spec.To).position);
            }
            else
            {
                // Unity avatars face +Z with their left at -X.
                var joint = root.InverseTransformPoint(bone.position);
                Vector3 Point(float[] p) => bone.InverseTransformPoint(root.TransformPoint(joint + new Vector3(-p[0], p[2], p[1])));
                from = Point(spec.Span[0]);
                until = Point(spec.Span[1]);
            }

            // The one an earlier rebuild made, or one the spec has no more use for, or another.
            var onBone = CassSpec.Skeleton().Colliders.Where(other => other.Bone == spec.Bone).ToList();
            var collider = SkeletonSpec.ColliderOn(bone, spec) as VRCPhysBoneCollider;
            if (collider == null)
                collider = bone.GetComponents<VRCPhysBoneCollider>().FirstOrDefault(built => onBone.All(other => SkeletonSpec.ColliderOn(bone, other) != built));
            if (collider == null) collider = bone.gameObject.AddComponent<VRCPhysBoneCollider>();
            var along = until - from;
            collider.rootTransform = bone;
            collider.shapeType = VRCPhysBoneColliderBase.ShapeType.Capsule;
            collider.insideBounds = false;
            collider.bonesAsSpheres = false;
            collider.globalCollision = VRCPhysBoneBase.AdvancedBool.False;
            collider.radius = spec.Radius;
            // The height counts the round ends, which are centred on the two ends.
            collider.height = along.magnitude + 2f * spec.Radius;
            collider.position = from + along * 0.5f;
            collider.rotation = Quaternion.FromToRotation(Vector3.up, along);
            return collider;
        }

        /// <summary>
        /// Which way round a turn about a chain bone's X axis leans it out
        /// from what the chain hangs from: 1 or -1. Blender points the Z
        /// axis of these bones outward, and which hand the export leaves
        /// that on is found here and not assumed. Every bone of the chain
        /// has to agree, or one number could not lean them all outward.
        /// </summary>
        internal static float Outward(Transform chainRoot, float lean)
        {
            if (Mathf.Approximately(lean, 0f)) return 1f;
            var up = chainRoot.root.up;
            var centre = chainRoot.parent.position;
            int outward = 0, inward = 0;
            foreach (var bone in chainRoot.GetComponentsInChildren<Transform>(true))
            {
                if (bone == chainRoot || bone.childCount == 0) continue;
                var away = Vector3.ProjectOnPlane(bone.position - centre, up);
                if (away.magnitude < 0.01f) continue;
                var leant = bone.rotation * Quaternion.Euler(Mathf.Abs(lean), 0f, 0f) * Vector3.up - bone.rotation * Vector3.up;
                if (Vector3.Dot(leant, away.normalized) > 0f) outward++;
                else inward++;
            }

            if (outward > 0 && inward > 0)
                throw new InvalidDataException("The bones under " + chainRoot.name + " are not all rolled the same way out: " + outward +
                                               " lean out with a turn about X and " + inward + " lean in. Their roll is set in Blender (kitbash/bunny.py).");
            return inward > 0 ? -1f : 1f;
        }

        private static void Touchable(VRCPhysBone bone, bool touchable)
        {
            var allow = touchable ? VRCPhysBoneBase.AdvancedBool.True : VRCPhysBoneBase.AdvancedBool.False;
            bone.allowGrabbing = allow;
            bone.allowPosing = allow;
        }

        /// <summary>
        /// The body base's arm twist helpers. Each sits on its parent and
        /// carries the skin around the middle of the limb; it follows part
        /// of how far the next joint has turned about the bone's length, so
        /// a turned wrist winds the forearm gradually instead of pinching it
        /// at the joint. The sources and weights are the base's own.
        /// </summary>
        private static void ConfigureTwist(Transform helper, Transform source, float weight)
        {
            var constraint = Ensure<VRCRotationConstraint>(helper.gameObject);
            constraint.ClearSources();
            constraint.AddSource(new VRCConstraintSource { SourceTransform = source, Weight = 1f });
            constraint.GlobalWeight = weight;
            constraint.SolveInLocalSpace = true;
            // Bones are exported with Y along their length.
            constraint.AffectsRotationX = false;
            constraint.AffectsRotationY = true;
            constraint.AffectsRotationZ = false;
            constraint.FreezeToWorld = false;
            constraint.RebakeOffsetsWhenUnfrozen = false;
            // Measures the rest offset between the two bones, then locks and switches on.
            constraint.ActivateConstraint();
        }

        /// <summary>
        /// A bone that is carried part of the way with a limb: the skirt's
        /// lifts, which the chains in front of each thigh hang from, and
        /// what the tiered skirt hangs on (blender/scripts/kitbash/carried.py).
        /// The constraint works on both rotations against their parents, so
        /// the helper takes the given share of however far the limb has
        /// turned from rest, on every axis. The cloth is then where the leg
        /// is going before any physics has run.
        /// </summary>
        public static void ConfigureFollow(Transform helper, Transform source, float weight)
        {
            // The constraint gives the helper the source's turn against its parent as a turn against its own. That is
            // the same turn where the parent is the same, or where the two rest alike on two parents.
            if (helper.parent != source.parent && Quaternion.Angle(RestRotation(helper), RestRotation(source)) > 0.5f)
                throw new InvalidDataException(helper.name + " follows " + source.name + " but neither shares its parent nor rests on its own as " + source.name + " does; the constraint would turn it some other way.");
            var constraint = Ensure<VRCRotationConstraint>(helper.gameObject);
            // Measured from rest: a helper left turned by an earlier weight would bake that turn in.
            constraint.IsActive = false;
            helper.localRotation = RestRotation(helper);
            constraint.ClearSources();
            constraint.AddSource(new VRCConstraintSource { SourceTransform = source, Weight = 1f });
            constraint.GlobalWeight = weight;
            constraint.SolveInLocalSpace = true;
            constraint.AffectsRotationX = true;
            constraint.AffectsRotationY = true;
            constraint.AffectsRotationZ = true;
            constraint.FreezeToWorld = false;
            constraint.RebakeOffsetsWhenUnfrozen = false;
            constraint.ActivateConstraint();
        }

        /// <summary>
        /// A bone that leans the way a limb is bent and does not turn when
        /// the limb turns about its length: the cuff of a loose sleeve. It is
        /// aimed, and an aim has no twist in it. What it is aimed at lies
        /// between the source and a mark on the bone's parent where the
        /// source rests, which is what makes it a share of the bend; it also
        /// keeps the aim far from the axis that says which way up the bone
        /// is, where an aim constraint spins.
        /// </summary>
        private static void ConfigureTilt(GameObject root, Transform helper, Transform source, float weight)
        {
            helper.localRotation = RestRotation(helper);
            var mark = FeaturePrefab.Child(helper.parent.gameObject, helper.name + " Ahead").transform;
            mark.SetPositionAndRotation(source.position, helper.parent.rotation);
            var ahead = (source.position - helper.position).normalized;
            // The avatar's forward: across the forearm, and the line the wrist bends furthest about.
            var up = Vector3.ProjectOnPlane(root.transform.forward, ahead).normalized;

            var constraint = Ensure<VRCAimConstraint>(helper.gameObject);
            constraint.IsActive = false;
            constraint.ClearSources();
            constraint.AddSource(new VRCConstraintSource { SourceTransform = source, Weight = weight });
            constraint.AddSource(new VRCConstraintSource { SourceTransform = mark, Weight = 1f - weight });
            constraint.GlobalWeight = 1f;
            constraint.AimAxis = helper.InverseTransformDirection(ahead);
            constraint.UpAxis = helper.InverseTransformDirection(up);
            constraint.WorldUp = VRCConstraintBase.WorldUpType.ObjectRotationUp;
            constraint.WorldUpTransform = helper.parent;
            constraint.WorldUpVector = helper.parent.InverseTransformDirection(up);
            constraint.RotationAtRest = helper.localEulerAngles;
            constraint.RotationOffset = Vector3.zero;
            constraint.AffectsRotationX = true;
            constraint.AffectsRotationY = true;
            constraint.AffectsRotationZ = true;
            constraint.FreezeToWorld = false;
            constraint.RebakeOffsetsWhenUnfrozen = false;
            // The axes are worked out above, so nothing is left to be measured.
            constraint.Locked = true;
            constraint.IsActive = true;
        }

        /// <summary>A bone's rotation in the model as imported.</summary>
        private static Quaternion RestRotation(Transform bone)
        {
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(CassSpec.ModelPath);
            var resting = model.GetComponentsInChildren<Transform>(true).FirstOrDefault(candidate => candidate.name == bone.name);
            return resting != null ? resting.localRotation : bone.localRotation;
        }

        /// <summary>
        /// Avatar Optimizer's Trace and Optimize does the lossless build-time
        /// work: merging the meshes into one, merging identical material
        /// slots, dropping unused blendshapes and bones. Its components are
        /// not public API, so it is added by name and configured as data.
        /// </summary>
        public static void ConfigureOptimizer(GameObject root)
        {
            var type = Type.GetType("Anatawa12.AvatarOptimizer.TraceAndOptimize, com.anatawa12.avatar-optimizer.runtime");
            if (type == null)
                throw new InvalidOperationException("Avatar Optimizer (com.anatawa12.avatar-optimizer) is not installed.");
            var optimizer = root.GetComponent(type) ?? root.AddComponent(type);
            var serialized = new SerializedObject(optimizer);
            // Keeps the mesh name "Body" and the MMD blendshapes through the merge.
            serialized.FindProperty("mmdWorldCompatibility").boolValue = true;
            serialized.ApplyModifiedPropertiesWithoutUndo();
        }

        /// <summary>Why a variant cannot be made, built or uploaded in this project.</summary>
        public static string Unavailable(Variant variant, List<LocalAsset> absent)
        {
            return variant.Slug + " needs " + string.Join(" and ", absent.Select(asset => asset.Credit)) +
                   ", which is not in this project. It is not part of the repository; whoever holds a licence imports it themselves.";
        }

        /// <summary>
        /// Puts a variant's local assets under its root, or under the slot an
        /// asset names (`into`), each once. They are found by GUID, never by
        /// path, and are not Wirenook features: no marker, no tag, and nothing
        /// here looks inside them, beyond handing their renderers this
        /// repository's materials where the spec names some.
        /// </summary>
        private static void PlaceLocalAssets(GameObject root, Variant variant)
        {
            foreach (var asset in variant.Local)
            {
                if (asset.Source) continue;
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(AssetDatabase.GUIDToAssetPath(asset.Guid));
                if (prefab == null) throw new InvalidDataException("The asset with GUID " + asset.Guid + " (" + asset.Name + ") is not a prefab or a model.");
                var parent = root.transform;
                if (!string.IsNullOrEmpty(asset.Into))
                {
                    var slots = root.GetComponentsInChildren<Transform>(true).Where(candidate => candidate.name == asset.Into).ToList();
                    if (slots.Count != 1)
                        throw new InvalidDataException(variant.Slug + " puts " + asset.Name + " into \"" + asset.Into + "\", and the variant has " + slots.Count +
                                                       " objects of that name; it needs exactly one (a feature listed under `features` provides it).");
                    parent = slots[0];
                }
                var placed = parent.Cast<Transform>().FirstOrDefault(child =>
                    PrefabUtility.GetCorrespondingObjectFromOriginalSource(child.gameObject) == prefab ||
                    PrefabUtility.GetCorrespondingObjectFromSource(child.gameObject) == prefab);
                if (placed == null) placed = ((GameObject)PrefabUtility.InstantiatePrefab(prefab, parent)).transform;
                var mark = placed.GetComponent<Wirenook.Assets.WirenookPcOnly>();
                if (asset.PcOnly && mark == null) placed.gameObject.AddComponent<Wirenook.Assets.WirenookPcOnly>();
                if (!asset.PcOnly && mark != null && PrefabUtility.IsAddedComponentOverride(mark)) UnityEngine.Object.DestroyImmediate(mark, true);
                if (asset.AtView)
                {
                    placed.localPosition = root.GetComponent<VRCAvatarDescriptor>().ViewPosition;
                    placed.localRotation = Quaternion.identity;
                }
                if (asset.Materials.Count > 0)
                {
                    var materials = asset.Materials.Select(path =>
                        AssetDatabase.LoadAssetAtPath<Material>(path) ?? throw new FileNotFoundException("No material at " + path + " for " + asset.Name + ".", path)).ToArray();
                    foreach (var renderer in placed.GetComponentsInChildren<Renderer>(true))
                    {
                        if (renderer.sharedMaterials.Length != materials.Length)
                            throw new InvalidDataException(asset.Name + "'s renderer " + renderer.name + " has " + renderer.sharedMaterials.Length +
                                                           " material slots and the spec names " + materials.Length + ".");
                        renderer.sharedMaterials = materials;
                    }
                }
            }
        }

        private static void ConfigureVariant(GameObject root, Variant variant, VariantSpec spec)
        {
            var profile = Ensure<AvatarUploadProfile>(root);
            // Before anything here is changed: it puts back whatever has been changed and not yet saved.
            ForgetOverride(root, profile, "description");
            root.name = variant.Slug;

            profile.avatarName = variant.Slug;
            profile.credits = variant.Credits.ToList();
            profile.extraTags = variant.Tags.ToList();
            profile.carries = variant.Local.Select(asset => asset.Credit).ToList();
            profile.unreleased = variant.Unreleased;

            var lite = root.GetComponent<CassLiteModel>();
            if (variant.Lite || variant.LiteParts.Count > 0) Ensure<CassLiteModel>(root).only = variant.Lite ? new string[0] : variant.LiteParts.ToArray();
            else if (lite != null) UnityEngine.Object.DestroyImmediate(lite, true);

            var wardrobe = root.GetComponent<CassWardrobe>();
            if (!string.IsNullOrEmpty(variant.Wardrobe)) Ensure<CassWardrobe>(root).wardrobe = variant.Wardrobe;
            else if (wardrobe != null) UnityEngine.Object.DestroyImmediate(wardrobe, true);

            // Which away feature a build keeps, of the ones this variant and
            // the variants it extends have placed (net.wirenook.assets
            // leaves the others out).
            var away = root.GetComponent<Wirenook.Assets.WirenookAfkChoice>();
            if (variant.Afk != null)
            {
                away = Ensure<Wirenook.Assets.WirenookAfkChoice>(root);
                away.flavour = variant.Afk;
                away.mobileFlavour = variant.AfkMobile;
            }
            else if (away != null)
            {
                UnityEngine.Object.DestroyImmediate(away, true);
            }

            // Which look a spectre of this variant is drawn in (net.wirenook.assets
            // gives it to every animation that draws one and names no look of its own).
            var look = root.GetComponent<Wirenook.Assets.WirenookSpectralLook>();
            if (variant.InvisibleLook != null)
                Ensure<Wirenook.Assets.WirenookSpectralLook>(root).look = Wirenook.Assets.Editor.SpectralLook.Named(variant.InvisibleLook);
            else if (look != null)
                UnityEngine.Object.DestroyImmediate(look, true);

            // A feature this variant used to list was placed here by an
            // earlier rebuild, and is taken out again. Only what was added
            // at this variant can be: what a parent variant placed is the
            // parent's to remove.
            foreach (var child in root.transform.Cast<Transform>().ToList())
            {
                // A feature whose prefab has since been deleted from its package.
                if (PrefabUtility.IsPrefabAssetMissing(child.gameObject) && PrefabUtility.IsOutermostPrefabInstanceRoot(child.gameObject))
                {
                    Debug.Log("[cass] Variant " + variant.Slug + " held " + child.name + ", whose prefab is gone; removed.");
                    UnityEngine.Object.DestroyImmediate(child.gameObject);
                    continue;
                }

                if (!PrefabUtility.IsAddedGameObjectOverride(child.gameObject)) continue;
                if (child.GetComponentInChildren<Wirenook.Assets.WirenookFeature>(true) == null) continue;
                var source = PrefabUtility.GetCorrespondingObjectFromSource(child.gameObject);
                var placedFrom = source != null ? AssetDatabase.GetAssetPath(source) : null;
                if (string.IsNullOrEmpty(placedFrom) || variant.Features.Contains(placedFrom)) continue;
                Debug.Log("[cass] Variant " + variant.Slug + " no longer lists " + placedFrom + "; removed.");
                UnityEngine.Object.DestroyImmediate(child.gameObject);
            }

            foreach (var path in variant.Features)
            {
                var feature = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                if (feature == null)
                {
                    Debug.LogWarning("[cass] Variant " + variant.Slug + " skips a feature that is not installed: " + path);
                    continue;
                }

                var placed = root.transform.Cast<Transform>().Select(child => child.gameObject)
                    .FirstOrDefault(child => PrefabUtility.GetCorrespondingObjectFromOriginalSource(child) == feature ||
                                             PrefabUtility.GetCorrespondingObjectFromSource(child) == feature);
                if (placed == null) placed = (GameObject)PrefabUtility.InstantiatePrefab(feature, root.transform);
                // By the name its prefab has now, which may not be the one it was placed under.
                if (placed.name != feature.name) placed.name = feature.name;

                // Left out of this variant's Android and iOS builds, where the
                // spec says so. The mark goes on the instance here, not on the
                // feature's own prefab, which other avatars may build whole;
                // and only a mark put here is ever taken off again.
                var mark = placed.GetComponent<Wirenook.Assets.WirenookPcOnly>();
                var wanted = variant.PcOnlyFeatures.Contains(path);
                if (wanted && mark == null) placed.AddComponent<Wirenook.Assets.WirenookPcOnly>();
                if (!wanted && mark != null && PrefabUtility.IsAddedComponentOverride(mark)) UnityEngine.Object.DestroyImmediate(mark, true);
            }

            // After the features: a local asset may go into a slot one of them has.
            PlaceLocalAssets(root, variant);

            QuietUnseen(root);

            // Hand-held props ship without a pose, since rigs disagree on how
            // a hand bone is oriented; fit them to this avatar's hands.
            var skeleton = CassSpec.Skeleton();
            HandGrip.FitAll(root, bone => skeleton.Humanoid.TryGetValue(bone, out var name) ? Find(root, name) : null);
        }

        /// <summary>
        /// On an avatar with presence, the invisible switch keeps its layer,
        /// which presence draws the avatar through, and loses its entry in
        /// the menu: presence is how its wearer hides there. The switch's
        /// bit is synced and never saved, so it starts off on every load and
        /// nobody can be left invisible without a way back. Presence may
        /// come from a variant this one extends, so it is looked for among
        /// what is placed, not in this variant's list. Only what was taken
        /// off here is ever put back.
        /// </summary>
        private static void QuietUnseen(GameObject root)
        {
            var unseen = PlacedFeature(root, Variant.UnseenPrefab);
            if (unseen == null) return;
            if (Variant.PresencePrefabs.Any(path => PlacedFeature(root, path) != null))
            {
                foreach (var entry in new Component[] { unseen.GetComponent<ModularAvatarMenuInstaller>(), unseen.GetComponent<ModularAvatarMenuItem>() })
                    if (entry != null) UnityEngine.Object.DestroyImmediate(entry, true);
                return;
            }

            foreach (var removed in PrefabUtility.GetRemovedComponents(unseen))
                if (removed.assetComponent is ModularAvatarMenuInstaller || removed.assetComponent is ModularAvatarMenuItem)
                    removed.Revert();
        }

        /// <summary>The instance of a feature prefab among the root's children, placed here or by a variant this one extends.</summary>
        private static GameObject PlacedFeature(GameObject root, string path)
        {
            var feature = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (feature == null) return null;
            return root.transform.Cast<Transform>().Select(child => child.gameObject)
                .FirstOrDefault(child => PrefabUtility.GetCorrespondingObjectFromOriginalSource(child) == feature ||
                                         PrefabUtility.GetCorrespondingObjectFromSource(child) == feature);
        }

        /// <summary>
        /// Takes a field a component no longer has out of what a variant
        /// overrides. Unity keeps such an override in the prefab for good,
        /// text and all: every variant that had a description of its own
        /// would go on holding it (the profile had one until 2026-12-11).
        /// Setting a prefab's overrides undoes every change to it that is
        /// not among them yet, so this comes before any other.
        /// </summary>
        private static void ForgetOverride(GameObject root, Component component, string property)
        {
            var overrides = PrefabUtility.GetPropertyModifications(root);
            if (overrides == null) return;
            var source = PrefabUtility.GetCorrespondingObjectFromSource(component);
            var kept = overrides.Where(change => !(change.propertyPath == property && change.target != null &&
                                                   (change.target == source || change.target.GetType() == component.GetType()))).ToArray();
            if (kept.Length != overrides.Length) PrefabUtility.SetPropertyModifications(root, kept);
        }

        private static T Ensure<T>(GameObject target) where T : Component
        {
            var component = target.GetComponent<T>();
            return component != null ? component : target.AddComponent<T>();
        }

        private static Transform Bone(GameObject root, SkeletonSpec skeleton, HumanBodyBones bone)
        {
            if (!skeleton.Humanoid.TryGetValue(bone, out var name))
                throw new InvalidDataException("skeleton.json does not map " + bone + ".");
            return Find(root, name);
        }

        private static Transform Find(GameObject root, string name)
        {
            var found = root.GetComponentsInChildren<Transform>(true).FirstOrDefault(transform => transform.name == name);
            if (found == null) throw new InvalidOperationException("The model has no bone named \"" + name + "\".");
            return found;
        }
    }
}
