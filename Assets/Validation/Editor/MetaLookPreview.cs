using System.Collections.Generic;
using System.IO;
using System.Linq;
using nadena.dev.ndmf;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using VRC.SDK3.Avatars.Components;
using VRC.SDKBase.Validation.Performance;
using VRC.SDKBase.Validation.Performance.Stats;
using Wirenook.Assets.Editor;
using Wirenook.Cass;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Builds a variant wearing a look it does not name itself (a wardrobe:
    /// for the meta figure, a theatre mask in the hood) and takes pictures
    /// of its head from where people stand: in front, to the side, from
    /// below, from above, and from far enough off that only the large
    /// shapes are left. For looking at a look before any variant in
    /// Spec/variants.json wears it, and for telling two looks apart.
    /// </summary>
    public static class MetaLookPreview
    {
        // (name, degrees round from the front, degrees up, metres away, field of view)
        private static readonly (string Name, float Turn, float Rise, float Away, float View)[] Shots =
        {
            ("front", 0f, 0f, 1.6f, 20f),
            ("three-quarter", 40f, 5f, 1.6f, 20f),
            ("side", 80f, 0f, 1.6f, 20f),
            ("from below", 20f, -45f, 1.6f, 20f),
            ("from under the chin", 0f, -70f, 1.4f, 20f),
            ("from above", -25f, 35f, 1.6f, 20f),
            ("whole, in front", 0f, 3f, 5.6f, 22f),
            ("whole, three-quarter", 35f, 6f, 5.6f, 22f),
            ("at ten metres", 15f, 3f, 10f, 60f),
        };

        /// <param name="slug">The variant to build.</param>
        /// <param name="look">The look to give it, or "plain" for the one it has.</param>
        /// <returns>The folder the pictures were written to, and what the build ranks.</returns>
        public static string Render(string slug, string look)
        {
            var platform = WirenookPlatform.Current;
            var folder = Path.Combine(ContactSheets.OutputFolder, "looks",
                slug + "-" + look + (platform == Platform.Pc ? "" : "-" + WirenookPlatform.Name(platform)));
            if (Directory.Exists(folder)) Directory.Delete(folder, true);

            var previous = SceneManager.GetActiveScene();
            var scene = ValidationScene.Open(out var added);
            SceneManager.SetActiveScene(scene);
            var copy = Object.Instantiate(CassBuild.LoadVariant(slug));
            copy.name = slug + "-" + look;
            GameObject eye = null;
            try
            {
                if (look != "plain")
                {
                    var worn = copy.GetComponent<CassWardrobe>();
                    if (worn == null) worn = copy.AddComponent<CassWardrobe>();
                    worn.wardrobe = look;
                }

                var head = copy.GetComponent<VRCAvatarDescriptor>().ViewPosition;
                AvatarProcessor.ProcessAvatar(copy);
                WirenookRenderers.DrawAtRest(copy);
                copy.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);

                var stats = new AvatarPerformanceStats(false);
                AvatarPerformance.CalculatePerformanceStats(copy.name, copy, stats, WirenookPlatform.IsMobile);
                var worse = new List<string>();
                foreach (AvatarPerformanceCategory category in System.Enum.GetValues(typeof(AvatarPerformanceCategory)))
                {
                    if (category == AvatarPerformanceCategory.None || category == AvatarPerformanceCategory.Overall ||
                        category == AvatarPerformanceCategory.AvatarPerformanceCategoryCount) continue;
                    var rating = stats.GetPerformanceRatingForCategory(category);
                    if (rating > PerformanceRating.Excellent) worse.Add(category + " " + rating);
                }

                CassPreview.SkinEveryRender(copy);
                CassPreview.Sample(copy, CassPreview.StandClip, 0f, CassPreview.AllOff(CassPreview.Toggles(copy)));
                CassPreview.FollowTurns(copy);

                var like = ValidationScene.Cameras(scene).First();
                eye = new GameObject("Look Preview Camera");
                SceneManager.MoveGameObjectToScene(eye, scene);
                var camera = eye.AddComponent<Camera>();
                camera.CopyFrom(like);
                camera.nearClipPlane = 0.05f;
                camera.farClipPlane = 60f;
                // The middle of the hood's opening, a little under where eyes would be.
                var face = new Vector3(0f, head.y - 0.02f, 0f);
                var middle = new Vector3(0f, head.y * 0.52f, 0f);
                var index = 0;
                foreach (var shot in Shots)
                {
                    var whole = shot.Name.StartsWith("whole") || shot.Name.StartsWith("at ");
                    var target = whole ? middle : face;
                    var from = Quaternion.Euler(-shot.Rise, 180f + shot.Turn, 0f) * Vector3.forward;
                    camera.fieldOfView = shot.View;
                    camera.transform.position = target - from * shot.Away;
                    camera.transform.rotation = Quaternion.LookRotation(from, Vector3.up);
                    ContactSheets.Capture(camera, Path.Combine(folder, "look", index++.ToString("000") + " " + shot.Name + ".png"));
                }

                ContactSheets.Compose(folder);
                return Path.GetFullPath(folder) + "\n" + copy.name + " (" + WirenookPlatform.Name(platform) + "): " +
                       stats.GetPerformanceRatingForCategory(AvatarPerformanceCategory.Overall) + ", " + (stats.polyCount ?? 0) + " triangles, " +
                       (stats.skinnedMeshCount ?? 0) + " skinned + " + (stats.meshCount ?? 0) + " static meshes, " + (stats.materialCount ?? 0) +
                       " material slots, " + (stats.boneCount ?? 0) + " bones" +
                       (worse.Count > 0 ? "\nworse than Excellent: " + string.Join(", ", worse) : "");
            }
            finally
            {
                if (eye != null) Object.DestroyImmediate(eye);
                Object.DestroyImmediate(copy);
                AvatarProcessor.CleanTemporaryAssets();
                if (added)
                {
                    if (previous.IsValid()) SceneManager.SetActiveScene(previous);
                    EditorSceneManager.CloseScene(scene, true);
                }
            }
        }
    }
}
