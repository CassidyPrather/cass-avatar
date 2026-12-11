using System.Linq;
using System.Text;
using System.Threading.Tasks;
using Newtonsoft.Json.Linq;
using UnityEngine;
using VRC.Core;
using VRC.Dynamics;
using VRC.SDK3.Dynamics.Constraint.Components;
using VRC.SDKBase.Editor.Api;
using VRC.SDKBase.Validation.Performance;
using VRC.SDKBase.Validation.Performance.Stats;
using Wirenook.Assets.Editor;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// What ranks a variant, looked at more closely than a build report
    /// does: its bounds renderer by renderer, as the build leaves them and
    /// as they are once VRChat's constraints have run (which they do not in
    /// the editor, so <see cref="CassBuild.Settle"/> stands in for them);
    /// and the rank VRChat itself holds for an upload.
    /// </summary>
    public static class RankProbe
    {
        /// <summary>
        /// What the counts of a built variant are made of: each renderer
        /// with its materials and triangles, and each PhysBone component
        /// with the transforms it moves, its colliders and the collision
        /// checks VRChat counts for it. For finding which mesh brought a
        /// material slot or which chain a check.
        /// </summary>
        public static string Parts(string slug)
        {
            var text = new StringBuilder();
            CassBuild.Measure(slug, out var built);
            try
            {
                var stats = new AvatarPerformanceStats(false);
                AvatarPerformance.CalculatePerformanceStats(slug, built, stats, WirenookPlatform.IsMobile);
                text.AppendLine(slug + ": " + stats.materialCount + " material slots, " + stats.skinnedMeshCount + " skinned meshes; PhysBones: " +
                                stats.physBone?.componentCount + " components, " + stats.physBone?.transformCount + " transforms, " +
                                stats.physBone?.colliderCount + " colliders, " + stats.physBone?.collisionCheckCount + " collision checks");
                foreach (var renderer in built.GetComponentsInChildren<Renderer>(true))
                {
                    var mesh = renderer is SkinnedMeshRenderer skin ? skin.sharedMesh
                        : renderer.GetComponent<MeshFilter>() != null ? renderer.GetComponent<MeshFilter>().sharedMesh : null;
                    text.AppendLine("  " + renderer.GetType().Name + " " + renderer.name + ": " +
                                    string.Join(", ", renderer.sharedMaterials.Select(material => material == null ? "(none)" : material.name + " [" + material.shader.name + "]")) +
                                    (mesh != null ? "; " + mesh.triangles.Length / 3 + " triangles, " + mesh.blendShapeCount + " shapes" : ""));
                }

                foreach (var bone in built.GetComponentsInChildren<VRCPhysBoneBase>(true))
                {
                    var root = bone.rootTransform != null ? bone.rootTransform : bone.transform;
                    var ignored = bone.ignoreTransforms.Where(transform => transform != null).ToList();
                    var moved = root.GetComponentsInChildren<Transform>(true)
                        .Count(transform => !ignored.Any(skip => transform == skip || transform.IsChildOf(skip)));
                    text.AppendLine("  PhysBone on " + bone.name + (bone.enabled ? "" : " (off)") + ": " + moved + " transforms, " +
                                    bone.colliders.Count(collider => collider != null) + " colliders (" +
                                    string.Join(", ", bone.colliders.Where(collider => collider != null).Select(collider => collider.name)) + ")");
                }
            }
            finally
            {
                Object.DestroyImmediate(built);
                nadena.dev.ndmf.AvatarProcessor.CleanTemporaryAssets();
            }

            return text.ToString().TrimEnd();
        }

        /// <summary>
        /// The built variant's bounds and rank twice over: at rest, and
        /// settled. With <paramref name="away"/>, the avatar stands that far
        /// from the world's origin on x and z first, which is where anything
        /// held to the world shows.
        /// </summary>
        public static string Bounds(string slug, string away = "0")
        {
            var text = new StringBuilder();
            CassBuild.Measure(slug, out var built);
            try
            {
                var metres = float.Parse(away, System.Globalization.CultureInfo.InvariantCulture);
                built.transform.position = new Vector3(metres, 0f, metres);
                text.AppendLine(Line(slug, built, "at rest"));
                var moved = CassBuild.Settle(built);
                text.AppendLine(Line(slug, built, "settled (" + moved + " constraints)"));
                foreach (var renderer in built.GetComponentsInChildren<Renderer>(true)
                             .OrderByDescending(renderer => renderer.bounds.size.magnitude).Take(6))
                    text.AppendLine("  " + renderer.name + (renderer.enabled && renderer.gameObject.activeInHierarchy ? "" : " (off)") +
                                    ": " + renderer.bounds.size.ToString("0.###") + " about " +
                                    (renderer.bounds.center - built.transform.position).ToString("0.###") +
                                    (renderer is SkinnedMeshRenderer skin && skin.rootBone != null
                                        ? " root " + skin.rootBone.name + " x" + skin.rootBone.lossyScale.x.ToString("0.####")
                                        : ""));
            }
            finally
            {
                Object.DestroyImmediate(built);
                nadena.dev.ndmf.AvatarProcessor.CleanTemporaryAssets();
            }

            return text.ToString().TrimEnd();
        }

        private static string Line(string slug, GameObject built, string label)
        {
            var stats = new AvatarPerformanceStats(false);
            AvatarPerformance.CalculatePerformanceStats(slug, built, stats, WirenookPlatform.IsMobile);
            var box = stats.aabb ?? new Bounds();
            return label + ": " + stats.GetPerformanceRatingForCategory(AvatarPerformanceCategory.Overall) + ", bounds " +
                   box.size.ToString("0.###") + " about " + box.center.ToString("0.###") + " (" +
                   stats.GetPerformanceRatingForCategory(AvatarPerformanceCategory.AABB) + ")";
        }

        /// <summary>The builds VRChat holds for an uploaded variant, and the rank it gave each. Reads only.</summary>
        public static async Task<string> Live(string slug)
        {
            var pipeline = CassBuild.LoadVariant(slug).GetComponent<PipelineManager>();
            var blueprint = pipeline != null ? pipeline.blueprintId : "";
            if (string.IsNullOrEmpty(blueprint)) return slug + " has not been uploaded.";
            if (!APIUser.IsLoggedIn) return "Not signed in to VRChat in the SDK control panel.";

            var record = await VRCApi.Get<JObject>("avatars/" + blueprint, forceRefresh: true);
            // VRChat ranks each platform's build itself once it has it, and that is what its menus show.
            var ranks = record["performance"] as JObject;
            return slug + " (sent " + ((System.DateTime)record["updated_at"]).ToLocalTime().ToString("yyyy-MM-dd HH:mm") + "): " +
                   (ranks == null
                       ? "VRChat gives no rank"
                       : string.Join(", ", ranks.Properties().Where(rank => !rank.Name.EndsWith("-sort"))
                           .Select(rank => rank.Name + " " + rank.Value)));
        }

        /// <summary>
        /// Whether a camera counts a renderer as seen when it has nothing to
        /// draw, and how many material slots VRChat counts for it: renderers
        /// far from the scene, with a material, without one, and with a mesh
        /// that has bounds and no submesh at all, before and behind a camera
        /// that is rendered once. The outfit shuffle's watcher is culled by
        /// such a renderer (CassShuffle.Watch). VRChat counts a slot for
        /// each submesh whether it has a material or not.
        /// </summary>
        public static string Seen()
        {
            var mesh = new Mesh { vertices = new[] { Vector3.zero, Vector3.zero, Vector3.zero }, triangles = new[] { 0, 1, 2 } };
            mesh.bounds = new Bounds(Vector3.zero, Vector3.one);
            var bare = new Mesh { vertices = new[] { Vector3.zero, Vector3.zero, Vector3.zero } };
            bare.subMeshCount = 0;
            bare.bounds = new Bounds(Vector3.zero, Vector3.one);
            var material = new Material(Shader.Find("Unlit/Color"));
            var origin = new Vector3(9000f, 9000f, 9000f);
            var made = new System.Collections.Generic.List<GameObject>();
            MeshRenderer Make(string name, Vector3 at, bool drawn, Mesh shape = null)
            {
                var holder = new GameObject(name) { hideFlags = HideFlags.HideAndDontSave };
                holder.transform.position = origin + at;
                holder.AddComponent<MeshFilter>().sharedMesh = shape ?? mesh;
                var renderer = holder.AddComponent<MeshRenderer>();
                renderer.sharedMaterials = drawn ? new[] { material } : new Material[0];
                made.Add(holder);
                return renderer;
            }

            var cases = new[]
            {
                Make("no material, before the camera", new Vector3(0f, 0f, 5f), false),
                Make("a material, before the camera", new Vector3(1f, 0f, 5f), true),
                Make("no material, behind the camera", new Vector3(0f, 0f, -5f), false),
                Make("a material, behind the camera", new Vector3(1f, 0f, -5f), true),
                Make("no submesh, before the camera", new Vector3(-1f, 0f, 5f), false, bare),
                Make("no submesh, behind the camera", new Vector3(-1f, 0f, -5f), false, bare),
            };
            var holderOfCamera = new GameObject("probe camera") { hideFlags = HideFlags.HideAndDontSave };
            made.Add(holderOfCamera);
            holderOfCamera.transform.position = origin;
            var camera = holderOfCamera.AddComponent<Camera>();
            camera.enabled = false;
            var target = new RenderTexture(64, 64, 16);
            camera.targetTexture = target;
            camera.Render();
            int Slots(MeshRenderer renderer)
            {
                var stats = new AvatarPerformanceStats(false);
                AvatarPerformance.CalculatePerformanceStats(renderer.name, renderer.gameObject, stats, false);
                return stats.materialCount ?? -1;
            }

            var text = string.Join("; ", cases.Select(renderer => renderer.name + ": " + (renderer.isVisible ? "seen" : "not seen") + ", " + Slots(renderer) + " slot(s)"));
            camera.targetTexture = null;
            foreach (var holder in made) UnityEngine.Object.DestroyImmediate(holder);
            UnityEngine.Object.DestroyImmediate(target);
            UnityEngine.Object.DestroyImmediate(material);
            UnityEngine.Object.DestroyImmediate(mesh);
            UnityEngine.Object.DestroyImmediate(bare);
            return text;
        }
    }
}
