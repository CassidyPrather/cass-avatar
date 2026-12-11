using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using nadena.dev.ndmf;
using Newtonsoft.Json;
using UnityEditor;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using VRC.SDKBase.Validation.Performance;
using VRC.SDKBase.Validation.Performance.Stats;
using Wirenook.Assets;
using Wirenook.Assets.Core;
using Wirenook.Assets.Editor;
using Wirenook.Cass.Core;

namespace Wirenook.Cass.Editor
{
    /// <summary>
    /// Entry points for regenerating the avatar's assets and for building a
    /// variant the way an upload would, without uploading it.
    /// </summary>
    /// <summary>
    /// Marks a static method with no parameters that generates another
    /// avatar's root prefab (its own materials, animator and descriptor).
    /// A rebuild calls every such method before it lays the variants of
    /// Spec/variants.json over their roots, so a variant can name that
    /// prefab as its `root`.
    /// </summary>
    [AttributeUsage(AttributeTargets.Method)]
    public sealed class AvatarRootBuilderAttribute : Attribute
    {
    }

    public static class CassBuild
    {
        public const string ReportFolder = "dist/build-report";

        /// <summary>The avatar's name; variants are this, or this plus a slug.</summary>
        public const string AvatarName = "cass";

        /// <summary>
        /// Regenerates everything derived from the specs and the Blender
        /// export: materials, FX controller, menus and the prefab chain. Safe
        /// to run at any time; it rewrites generated assets in place.
        /// </summary>
        [MenuItem("Tools/Wirenook/Cass/Rebuild Generated Assets")]
        public static void Rebuild()
        {
            ToonMaterial.EnableClippingCanceller();
            CassMaterials.Rebuild();
            CassFancy.Rebuild();
            // Each model picks up the generated material by name on import,
            // and its humanoid description is saved with it (see CassModelImporter.Describe).
            foreach (var path in AssetDatabase.FindAssets("t:Model", new[] { CassSpec.ExportFolder }).Select(AssetDatabase.GUIDToAssetPath).OrderBy(path => path))
            {
                if (!(AssetImporter.GetAtPath(path) is ModelImporter importer)) continue;
                CassModelImporter.Describe(importer, AssetDatabase.LoadAssetAtPath<GameObject>(path));
                EditorUtility.SetDirty(importer);
                AssetDatabase.WriteImportSettingsIfDirty(path);
                AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceUpdate);
            }
            CassFx.Rebuild();
            CassMenus.Rebuild();
            CassShuffle.Rebuild();
            // Other avatars built by this pipeline make their own root prefabs
            // before the variants are laid over them.
            foreach (var builder in TypeCache.GetMethodsWithAttribute<AvatarRootBuilderAttribute>().OrderBy(method => method.DeclaringType.FullName))
                builder.Invoke(null, null);
            CassPrefabs.Rebuild();
            AssetDatabase.SaveAssets();
            Debug.Log("[cass] Rebuilt generated assets.");
        }

        public static GameObject LoadVariant(string slug)
        {
            var variant = CassSpec.Variants().Variants.FirstOrDefault(candidate => candidate.Slug == slug);
            var absent = variant?.Absent() ?? new List<LocalAsset>();
            if (absent.Count > 0) throw new InvalidOperationException(CassPrefabs.Unavailable(variant, absent));

            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(CassPrefabs.VariantPath(slug));
            if (prefab == null)
                throw new FileNotFoundException("No variant \"" + slug + "\"; variants are listed in Spec/variants.json.", CassPrefabs.VariantPath(slug));
            return prefab;
        }

        /// <summary>The tags a variant uploads with: the required ones, then its features' by priority.</summary>
        public static List<string> ComposeTags(GameObject avatar, out List<string> dropped)
        {
            var profile = avatar.GetComponent<AvatarUploadProfile>();
            var policy = profile != null ? profile.Policy() : new UploadPolicy();
            var candidates = avatar.GetComponentsInChildren<WirenookFeature>(true)
                .Where(feature => !string.IsNullOrWhiteSpace(feature.tag))
                .Select(feature => new FeatureTags.Candidate(feature.tag, feature.tagPriority))
                // Hand-picked tags outrank anything a feature contributes.
                .Concat((profile != null ? profile.extraTags : new List<string>())
                    .Select(tag => new FeatureTags.Candidate(tag, int.MaxValue)));
            return FeatureTags.Compose(policy.RequiredTags, candidates, out dropped);
        }

        /// <summary>
        /// Runs the non-destructive build (Modular Avatar, Avatar Optimizer and
        /// friends) on a throwaway copy of a variant, measures the result the
        /// way VRChat ranks it, and writes dist/build-report/&lt;slug&gt;.json.
        /// </summary>
        /// <returns>The report as JSON.</returns>
        public static string TestBuild(string slug)
        {
            var report = Measure(slug, out var built);
            UnityEngine.Object.DestroyImmediate(built);
            AvatarProcessor.CleanTemporaryAssets();
            return WriteReport(report);
        }

        /// <summary>
        /// Builds a variant and leaves the processed copy in the scene, for
        /// inspection. A build that fails leaves nothing: the half-built copy
        /// would otherwise stand in the scene, and in every picture taken of
        /// it afterwards.
        /// </summary>
        public static BuildReport Measure(string slug, out GameObject built)
        {
            var prefab = LoadVariant(slug);
            var copy = UnityEngine.Object.Instantiate(prefab);
            copy.name = slug;
            try
            {
                var report = Measure(slug, copy);
                built = copy;
                return report;
            }
            catch
            {
                UnityEngine.Object.DestroyImmediate(copy);
                AvatarProcessor.CleanTemporaryAssets();
                throw;
            }
        }

        private static BuildReport Measure(string slug, GameObject built)
        {
            var features = built.GetComponentsInChildren<WirenookFeature>(true)
                .Select(feature => new BuildReport.Feature
                {
                    id = feature.id,
                    label = feature.label,
                    icon = feature.icon != null ? feature.icon.name : "",
                    summaryIcon = feature.summaryIcon != null ? feature.summaryIcon.name
                        : feature.icon != null ? feature.icon.name : "",
                })
                .ToList();
            var tags = ComposeTags(built, out var dropped);

            AvatarProcessor.ProcessAvatar(built);
            // An avatar that is hidden from most people uploads with its
            // renderers disabled as it rests. This copy is for measuring and
            // for pictures, and a picture of nothing is no use.
            WirenookRenderers.DrawAtRest(built);

            var stats = new AvatarPerformanceStats(false);
            // VRChat ranks Android and iOS avatars on a stricter scale.
            AvatarPerformance.CalculatePerformanceStats(slug, built, stats, WirenookPlatform.IsMobile);

            var renderers = built.GetComponentsInChildren<Renderer>(true);
            var report = new BuildReport
            {
                name = AvatarName,
                variant = slug,
                platform = WirenookPlatform.Name(WirenookPlatform.Current),
                version = PackageVersion(),
                performanceRank = stats.GetPerformanceRatingForCategory(AvatarPerformanceCategory.Overall).ToString(),
                features = features,
                icons = features.Select(feature => feature.summaryIcon).Where(icon => icon.Length > 0).Distinct().ToList(),
                tags = tags.Select(FeatureTags.Normalize).ToList(),
                apiTags = tags,
                droppedTags = dropped,
                triangles = stats.polyCount ?? 0,
                skinnedMeshes = stats.skinnedMeshCount ?? 0,
                meshes = stats.meshCount ?? 0,
                materialSlots = stats.materialCount ?? 0,
                bones = stats.boneCount ?? 0,
                contacts = stats.contactCount ?? 0,
                audioSources = stats.audioSourceCount ?? 0,
                constraints = stats.constraintsCount ?? 0,
                raycasts = stats.raycastCount ?? 0,
                textureMegabytes = stats.textureMegabytes ?? 0f,
                faceTrackingOperations = stats.faceTrackingOperations ?? 0,
                syncedParameterBits = SyncedBits(built),
                renderers = renderers.Select(renderer => renderer.name).ToList(),
            };

            // VRChat ranks an upload with its constraints at work, and the
            // editor's are not: a renderer whose root a constraint moves or
            // sizes is measured there by its bounds as they rest and by
            // VRChat as the constraint leaves them. (The placer's bounds were
            // a speck here and the whole world there, and six variants that
            // verified Medium or Poor were Very Poor on VRChat.) So the build is
            // measured a second time on a copy with its constraints settled,
            // and each category counts as the worse of the two.
            var settled = UnityEngine.Object.Instantiate(built);
            var after = new AvatarPerformanceStats(false);
            try
            {
                Settle(settled);
                AvatarPerformance.CalculatePerformanceStats(slug, settled, after, WirenookPlatform.IsMobile);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(settled);
            }

            report.bounds = Metres(stats.aabb);
            report.boundsSettled = Metres(after.aabb);
            var overall = (PerformanceRating)Math.Max(
                (int)stats.GetPerformanceRatingForCategory(AvatarPerformanceCategory.Overall),
                (int)after.GetPerformanceRatingForCategory(AvatarPerformanceCategory.Overall));
            report.performanceRank = overall.ToString();

            foreach (AvatarPerformanceCategory category in Enum.GetValues(typeof(AvatarPerformanceCategory)))
            {
                if (category == AvatarPerformanceCategory.None || category == AvatarPerformanceCategory.Overall ||
                    category == AvatarPerformanceCategory.AvatarPerformanceCategoryCount) continue;
                var rating = (PerformanceRating)Math.Max(
                    (int)stats.GetPerformanceRatingForCategory(category), (int)after.GetPerformanceRatingForCategory(category));
                // Only what costs rank is worth reading; everything else is Excellent.
                if (rating > PerformanceRating.Excellent) report.belowExcellent[category.ToString()] = rating.ToString();
            }

            return report;
        }

        private static string Metres(Bounds? bounds)
        {
            var size = (bounds ?? new Bounds()).size;
            return string.Format(System.Globalization.CultureInfo.InvariantCulture, "{0:0.##} x {1:0.##} x {2:0.##}", size.x, size.y, size.z);
        }

        /// <summary>
        /// Puts what VRChat's constraints hold where they would have it as
        /// the avatar rests: places, turns of a parent, and sizes. The
        /// constraints do not run in the editor, and VRChat ranks an upload
        /// with them at work, so a build is not measured as VRChat will
        /// measure it until this has been done to it. A renderer whose root
        /// a constraint moves or sizes has its bounds wherever that leaves
        /// them. It stands in for the constraints only as far as bounds go:
        /// each is taken at its resting weights, aim and look-at constraints
        /// and ones solved in local space are left alone, and a parent
        /// constraint turns its object the way its heaviest source is turned.
        /// </summary>
        /// <returns>How many constraints moved something.</returns>
        public static int Settle(GameObject avatar)
        {
            var constraints = avatar.GetComponentsInChildren<VRC.Dynamics.VRCConstraintBase>(true);
            var moved = new HashSet<VRC.Dynamics.VRCConstraintBase>();
            // A source can be held by a constraint of its own; nothing here chains deeper than this.
            for (var pass = 0; pass < 4; pass++)
            {
                foreach (var constraint in constraints)
                {
                    if (!constraint.IsActive || !constraint.enabled || constraint.GlobalWeight <= 0f || constraint.SolveInLocalSpace) continue;
                    var target = constraint.GetEffectiveTargetTransform();
                    if (target == null) continue;

                    var total = 0f;
                    var place = Vector3.zero;
                    var size = Vector3.zero;
                    Transform heaviest = null;
                    var heaviestOffset = Vector3.zero;
                    var heaviestWeight = 0f;
                    var isParent = constraint is VRC.SDK3.Dynamics.Constraint.Components.VRCParentConstraint;
                    for (var index = 0; index < constraint.Sources.Count; index++)
                    {
                        var source = constraint.Sources[index];
                        if (source.SourceTransform == null || source.Weight <= 0f) continue;
                        total += source.Weight;
                        place += source.Weight * (isParent
                            ? source.SourceTransform.TransformPoint(source.ParentPositionOffset)
                            : source.SourceTransform.position);
                        size += source.Weight * source.SourceTransform.lossyScale;
                        if (source.Weight <= heaviestWeight) continue;
                        heaviest = source.SourceTransform;
                        heaviestOffset = source.ParentRotationOffset;
                        heaviestWeight = source.Weight;
                    }

                    if (total <= 0f) continue;
                    var before = (target.position, target.lossyScale);
                    switch (constraint)
                    {
                        case VRC.SDK3.Dynamics.Constraint.Components.VRCParentConstraint _:
                            target.SetPositionAndRotation(place / total, heaviest.rotation * Quaternion.Euler(heaviestOffset));
                            break;
                        case VRC.SDK3.Dynamics.Constraint.Components.VRCPositionConstraint position:
                            target.position = place / total + position.PositionOffset;
                            break;
                        case VRC.SDK3.Dynamics.Constraint.Components.VRCScaleConstraint scale:
                            var whole = Vector3.Scale(size / total, scale.ScaleOffset);
                            var parent = target.parent != null ? target.parent.lossyScale : Vector3.one;
                            target.localScale = new Vector3(
                                parent.x != 0f ? whole.x / parent.x : 0f,
                                parent.y != 0f ? whole.y / parent.y : 0f,
                                parent.z != 0f ? whole.z / parent.z : 0f);
                            break;
                    }

                    if ((target.position - before.position).sqrMagnitude > 1e-8f ||
                        (target.lossyScale - before.lossyScale).sqrMagnitude > 1e-10f) moved.Add(constraint);
                }
            }

            // A skinned mesh keeps the bounds it last drew with until it is told its own have changed.
            foreach (var skin in avatar.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                skin.localBounds = skin.localBounds;
            return moved.Count;
        }

        private static int SyncedBits(GameObject avatar)
        {
            var descriptor = avatar.GetComponent<VRCAvatarDescriptor>();
            return descriptor != null && descriptor.expressionParameters != null
                ? descriptor.expressionParameters.CalcTotalCost()
                : 0;
        }

        public static string PackageVersion()
        {
            var manifest = File.ReadAllText(CassSpec.Package + "/package.json");
            return (string)Newtonsoft.Json.Linq.JObject.Parse(manifest)["version"];
        }

        private static string WriteReport(BuildReport report)
        {
            Directory.CreateDirectory(ReportFolder);
            var json = JsonConvert.SerializeObject(report, Formatting.Indented);
            File.WriteAllText(Path.Combine(ReportFolder, report.variant + ".json"), json + "\n");
            return json;
        }
    }

    /// <summary>
    /// What a build of one variant produced. The thumbnail generator reads
    /// <see cref="icons"/> and <see cref="cutout"/> as its manifest, so their
    /// names are part of that tool's input format.
    /// </summary>
    [Serializable]
    public sealed class BuildReport
    {
        [Serializable]
        public sealed class Feature
        {
            public string id;
            public string label;
            public string icon;
            public string summaryIcon;
        }

        public string name;
        public string variant;
        public string platform;
        public string version;
        public string performanceRank;
        public List<Feature> features = new List<Feature>();
        /// <summary>Tags as people read them, without VRChat's prefix.</summary>
        public List<string> tags = new List<string>();

        /// <summary>One icon per group of like features, for the thumbnail.</summary>
        public List<string> icons = new List<string>();
        public string cutout;

        /// <summary>Tags as VRChat stores them.</summary>
        public List<string> apiTags = new List<string>();
        public List<string> droppedTags = new List<string>();
        public int triangles;
        public int skinnedMeshes;
        public int meshes;
        public int materialSlots;
        public int bones;

        /// <summary>Contacts that count for rank: local-only ones do not.</summary>
        public int contacts;
        public int audioSources;
        public int constraints;
        public int raycasts;
        public float textureMegabytes;
        public int faceTrackingOperations;
        public int syncedParameterBits;

        /// <summary>The avatar's bounds in metres as the build rests, and once its constraints have run (<see cref="CassBuild.Settle"/>). The rank goes by the larger.</summary>
        public string bounds;
        public string boundsSettled;
        public List<string> renderers = new List<string>();

        /// <summary>Performance categories ranked worse than Excellent, with their rank.</summary>
        public Dictionary<string, string> belowExcellent = new Dictionary<string, string>();
    }
}
