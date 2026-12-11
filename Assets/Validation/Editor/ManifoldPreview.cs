using System.IO;
using System.Linq;
using System.Text;
using nadena.dev.ndmf;
using UnityEditor;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using Wirenook.Assets.Editor;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Pictures of the Calabi–Yau surfaces kept in net.wirenook.assets
    /// (<see cref="CalabiYau"/>): the three mesh assets side by side in the
    /// shared material, from the validation scene's cameras; and the three
    /// an avatar sets down (wirenook-manifolds), turning through the
    /// dimension their pictures leave out (<see cref="Motion"/>).
    /// </summary>
    public static class ManifoldPreview
    {
        private const string Prefab = "Packages/net.wirenook.bot/Prefabs/Wirenook Manifolds.prefab";
        private const string Fx = "Packages/net.wirenook.bot/Generated/Manifolds/manifolds-fx.controller";
        private const string Renderer = "Manifolds";
        private static readonly string[] Things = { "Cubic", "Quartic", "Quintic" };

        /// <summary>
        /// The manifolds the robot sets down, as their prefab has them, at
        /// moments of their turn: a sheet for each by itself at eight
        /// angles of its turn through the hidden dimension with the turn
        /// about the vertical held still ("hidden cubic" and so on, from
        /// the front and a little above), and a sheet of all three, one
        /// over another, as the clip that turns them has them every five
        /// seconds ("turning"), which is what someone standing by sees.
        /// Stacked so, the ring of light under each of the upper two lies
        /// inside the one below it.
        /// </summary>
        /// <returns>The folder the pictures were written to.</returns>
        public static string Motion()
        {
            var folder = Path.Combine(ContactSheets.OutputFolder, "manifolds-motion");
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(Prefab);
            var clip = AssetDatabase.LoadAllAssetsAtPath(Fx).OfType<AnimationClip>().FirstOrDefault(candidate => candidate.name == "manifolds turning");
            if (prefab == null || clip == null) return "No prefab at " + Prefab + " or no turning clip in " + Fx + "; run Tools > Wirenook > Bot > Rebuild Manifolds.";

            var scene = ValidationScene.Open(out _);
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(prefab, scene);
            var rig = new GameObject("Manifold Preview Camera") { hideFlags = HideFlags.DontSave };
            try
            {
                var skin = instance.transform.Find(Renderer).GetComponent<SkinnedMeshRenderer>();
                // Its bounds are the placer's, a speck until something is set down; and several pictures are taken in one frame.
                skin.updateWhenOffscreen = true;
                skin.forceMatrixRecalculationPerRender = true;
                var spins = Things.Select(thing => instance.GetComponentsInChildren<Transform>(true).First(bone => bone.name == thing + " Spin")).ToArray();
                var camera = rig.AddComponent<Camera>();
                camera.CopyFrom(ValidationScene.Cameras(scene).First(candidate => candidate.name == "Front"));
                var rotation = Quaternion.Euler(12f, 180f, 0f);
                void Frame(Vector3 middle, float halfWidth, float halfHeight)
                {
                    var tangent = Mathf.Tan(0.5f * camera.fieldOfView * Mathf.Deg2Rad);
                    var reach = Mathf.Max(halfHeight / tangent, halfWidth / (tangent * camera.aspect)) * 1.08f;
                    camera.transform.SetPositionAndRotation(middle - rotation * Vector3.forward * reach, rotation);
                    camera.farClipPlane = reach * 4f;
                }

                // Where each stands: its bone's parent is put on the spot, as the placer's constraint would put it.
                void Stand(int thing, Vector3 spot, bool shown)
                {
                    spins[thing].parent.SetPositionAndRotation(spot, Quaternion.identity);
                    spins[thing].localScale = shown ? Vector3.one : Vector3.zero;
                }

                camera.aspect = 420f / 560f;
                for (var thing = 0; thing < Things.Length; thing++)
                {
                    for (var other = 0; other < Things.Length; other++) Stand(other, Vector3.zero, other == thing);
                    var middle = spins[thing].position;
                    Frame(middle, 0.56f, 0.56f);
                    int ahead = skin.sharedMesh.GetBlendShapeIndex(Things[thing] + " Cos"), aside = skin.sharedMesh.GetBlendShapeIndex(Things[thing] + " Sin");
                    for (var step = 0; step < 8; step++)
                    {
                        var (weightAhead, weightAside) = CalabiYau.Weights(step * Mathf.PI / 4f);
                        spins[thing].localRotation = Quaternion.identity;
                        skin.SetBlendShapeWeight(ahead, weightAhead);
                        skin.SetBlendShapeWeight(aside, weightAside);
                        ContactSheets.Capture(camera, Path.Combine(folder, "hidden " + Things[thing].ToLowerInvariant(), step.ToString("00") + " " + (step * 45) + " degrees.png"));
                    }
                }

                // All three as the clip turns them, one over another: 1.1 m apart, the cubic on top.
                for (var thing = 0; thing < Things.Length; thing++) Stand(thing, new Vector3(0f, 1.1f * (1 - thing), 0f), true);
                Frame((spins[0].position + spins[2].position) * 0.5f, 0.56f, 1.66f);
                for (var step = 0; step <= 8; step++)
                {
                    clip.SampleAnimation(instance, step * 5f);
                    ContactSheets.Capture(camera, Path.Combine(folder, "turning", step.ToString("00") + " " + (step * 5) + " s.png"));
                }
            }
            finally
            {
                Object.DestroyImmediate(rig);
                Object.DestroyImmediate(instance);
            }

            ContactSheets.Compose(folder);
            return Path.GetFullPath(folder);
        }

        /// <summary>
        /// What a build leaves of the turn through the hidden dimension: a
        /// variant is built as an upload would build it, and the mesh that
        /// came out with the manifolds' shapes is played through the built
        /// FX controller's own turning clip, every five seconds for forty.
        /// Says which shapes the build kept and what the clip moves, and
        /// how far the surface's vertices went between one moment and the
        /// next; the pictures are sheet "built".
        /// </summary>
        public static string Built(string slug)
        {
            var folder = Path.Combine(ContactSheets.OutputFolder, "manifolds-motion-built");
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
            var scene = ValidationScene.Open(out _);
            CassBuild.Measure(slug, out var built);
            var rig = new GameObject("Manifold Preview Camera") { hideFlags = HideFlags.DontSave };
            var text = new StringBuilder();
            try
            {
                var fx = built.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers
                    .First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX)
                    .animatorController as UnityEditor.Animations.AnimatorController;
                var clip = fx.animationClips.FirstOrDefault(candidate => candidate != null && candidate.name.Contains("manifolds turning"));
                if (clip == null) return "The built FX controller has no clip called \"manifolds turning\".";
                var skin = built.GetComponentsInChildren<SkinnedMeshRenderer>(true).FirstOrDefault(candidate =>
                    candidate.sharedMesh != null && candidate.sharedMesh.GetBlendShapeIndex(Things[0] + " Cos") >= 0);
                foreach (var renderer in built.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                    text.AppendLine(AnimationUtility.CalculateTransformPath(renderer.transform, built.transform) + ": " +
                                    renderer.sharedMesh.triangles.Length / 3 + " triangles, " + renderer.sharedMesh.blendShapeCount + " blendshapes");
                if (skin == null) return text + "No built mesh has a blendshape called \"" + Things[0] + " Cos\".";
                var mesh = skin.sharedMesh;
                text.AppendLine(skin.name + "'s shapes: " + string.Join(", ", Enumerable.Range(0, mesh.blendShapeCount)
                    .Select(shape => mesh.GetBlendShapeName(shape) + " (rests at " + skin.GetBlendShapeWeight(shape).ToString("0.#") + ")")));
                text.AppendLine(clip.name + " (" + clip.length.ToString("0.###") + " s" + (clip.isLooping ? ", loops" : "") + ")");
                foreach (var binding in AnimationUtility.GetCurveBindings(clip))
                {
                    var target = built.transform.Find(binding.path);
                    var shape = binding.propertyName.StartsWith("blendShape.") ? binding.propertyName.Substring("blendShape.".Length) : null;
                    var found = target != null && (shape == null || (target.GetComponent<SkinnedMeshRenderer>() is SkinnedMeshRenderer on &&
                                                                     on.sharedMesh.GetBlendShapeIndex(shape) >= 0));
                    text.AppendLine("  " + (found ? "" : "MISSING ") + binding.path + " : " + binding.type.Name + "." + binding.propertyName + ", " +
                                    AnimationUtility.GetEditorCurve(clip, binding).length + " keys");
                }

                skin.updateWhenOffscreen = true;
                skin.forceMatrixRecalculationPerRender = true;
                var spins = Things.Select(thing => built.GetComponentsInChildren<Transform>(true).First(bone => bone.name == thing + " Spin")).ToArray();
                // Beside the robot, one over another, 1.1 m apart.
                for (var thing = 0; thing < Things.Length; thing++)
                {
                    spins[thing].parent.SetPositionAndRotation(new Vector3(3f, 1.1f * (1 - thing), 0f), Quaternion.identity);
                    spins[thing].localScale = Vector3.one;
                }

                var camera = rig.AddComponent<Camera>();
                camera.CopyFrom(ValidationScene.Cameras(scene).First(candidate => candidate.name == "Front"));
                camera.aspect = 420f / 560f;
                var rotation = Quaternion.Euler(12f, 180f, 0f);
                var reach = 1.66f / Mathf.Tan(0.5f * camera.fieldOfView * Mathf.Deg2Rad) * 1.08f;
                camera.transform.SetPositionAndRotation((spins[0].position + spins[2].position) * 0.5f - rotation * Vector3.forward * reach, rotation);
                camera.farClipPlane = reach * 4f;
                Vector3[] before = null;
                var baked = new Mesh { hideFlags = HideFlags.DontSave };
                for (var step = 0; step <= 8; step++)
                {
                    clip.SampleAnimation(built, step * 5f);
                    ContactSheets.Capture(camera, Path.Combine(folder, "built", step.ToString("00") + " " + (step * 5) + " s.png"));
                    skin.BakeMesh(baked, true);
                    var now = baked.vertices;
                    if (before != null)
                        text.AppendLine("  " + ((step - 1) * 5) + " to " + (step * 5) + " s: the vertex that went farthest went " +
                                        (Enumerable.Range(0, now.Length).Max(vertex => (now[vertex] - before[vertex]).magnitude) * 100f).ToString("0.0") + " cm");
                    before = now;
                }

                Object.DestroyImmediate(baked);
            }
            finally
            {
                Object.DestroyImmediate(rig);
                Object.DestroyImmediate(built);
                AvatarProcessor.CleanTemporaryAssets();
            }

            ContactSheets.Compose(folder);
            return text + Path.GetFullPath(folder);
        }

        /// <summary>
        /// One surface as a mesh of its own with the two blendshapes that
        /// turn it (<see cref="CalabiYau.Mesh"/>, moving), at eight angles
        /// of a turn in each plane that holds the hidden direction: towards
        /// up (the one the robot's manifolds turn in), towards the right
        /// and towards forward. For choosing a plane by eye.
        /// </summary>
        /// <param name="degree">The power: 3, 4 or 5.</param>
        /// <returns>The folder the pictures were written to.</returns>
        public static string Planes(string degree)
        {
            var power = int.Parse(degree);
            var folder = Path.Combine(ContactSheets.OutputFolder, "manifolds-planes-" + power);
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
            var scene = ValidationScene.Open(out _);
            var holder = new GameObject("Manifold Preview") { hideFlags = HideFlags.DontSave };
            var rig = new GameObject("Manifold Preview Camera") { hideFlags = HideFlags.DontSave };
            var meshes = new System.Collections.Generic.List<Mesh>();
            try
            {
                UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(holder, scene);
                holder.transform.SetPositionAndRotation(new Vector3(0f, 1.3f, 0f), Quaternion.Euler(20f, 0f, 0f));
                var skin = holder.AddComponent<SkinnedMeshRenderer>();
                skin.sharedMaterial = AssetDatabase.LoadAssetAtPath<Material>(WirenookMaterials.PathFor(WirenookMaterials.Solid));
                skin.updateWhenOffscreen = true;
                skin.forceMatrixRecalculationPerRender = true;
                var camera = rig.AddComponent<Camera>();
                camera.CopyFrom(ValidationScene.Cameras(scene).First(candidate => candidate.name == "Front"));
                camera.aspect = 420f / 560f;
                var rotation = Quaternion.Euler(12f, 180f, 0f);
                var reach = 0.56f / (Mathf.Tan(0.5f * camera.fieldOfView * Mathf.Deg2Rad) * camera.aspect) * 1.08f;
                camera.transform.SetPositionAndRotation(holder.transform.position - rotation * Vector3.forward * reach, rotation);
                foreach (var to in new[] { CalabiYauAxis.Up, CalabiYauAxis.Right, CalabiYauAxis.Forward })
                {
                    var mesh = CalabiYau.Mesh(new CalabiYauOptions { Degree = power, To = to }, moving: true);
                    mesh.hideFlags = HideFlags.DontSave;
                    meshes.Add(mesh);
                    skin.sharedMesh = mesh;
                    for (var step = 0; step < 8; step++)
                    {
                        var (ahead, aside) = CalabiYau.Weights(step * Mathf.PI / 4f);
                        skin.SetBlendShapeWeight(mesh.GetBlendShapeIndex(CalabiYau.ShapeAhead), ahead);
                        skin.SetBlendShapeWeight(mesh.GetBlendShapeIndex(CalabiYau.ShapeAside), aside);
                        ContactSheets.Capture(camera, Path.Combine(folder, "hidden towards " + to.ToString().ToLowerInvariant(), step.ToString("00") + " " + (step * 45) + " degrees.png"));
                    }
                }
            }
            finally
            {
                Object.DestroyImmediate(rig);
                Object.DestroyImmediate(holder);
                foreach (var mesh in meshes) Object.DestroyImmediate(mesh);
            }

            ContactSheets.Compose(folder);
            return Path.GetFullPath(folder);
        }

        /// <returns>The folder the pictures were written to.</returns>
        public static string Render()
        {
            var folder = Path.Combine(ContactSheets.OutputFolder, "manifolds");
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
            var scene = ValidationScene.Open(out _);
            var holder = new GameObject("Manifold Preview") { hideFlags = HideFlags.DontSave };
            try
            {
                UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(holder, scene);
                var material = AssetDatabase.LoadAssetAtPath<Material>(WirenookMaterials.PathFor(WirenookMaterials.Solid));
                for (var index = 0; index < CalabiYau.Kept.Length; index++)
                {
                    var mesh = AssetDatabase.LoadAssetAtPath<Mesh>(CalabiYau.MeshPath(CalabiYau.Kept[index]));
                    if (mesh == null) return "No mesh at " + CalabiYau.MeshPath(CalabiYau.Kept[index]) + "; run CalabiYau.Rebuild.";
                    var thing = new GameObject("Manifold " + CalabiYau.Kept[index]) { hideFlags = HideFlags.DontSave };
                    thing.transform.SetParent(holder.transform, false);
                    thing.transform.localPosition = new Vector3((index - 1) * 0.62f, 0.95f, 0f);
                    thing.transform.localScale = Vector3.one * 0.56f;
                    thing.AddComponent<MeshFilter>().sharedMesh = mesh;
                    thing.AddComponent<MeshRenderer>().sharedMaterial = material;
                }

                var cameras = ValidationScene.Cameras(scene).ToDictionary(camera => camera.name);
                var shot = 0;
                foreach (var view in new[] { "Front", "Three-Quarter", "Left", "Three-Quarter Back" })
                    ContactSheets.Capture(cameras[view], Path.Combine(folder, "manifolds", shot++.ToString("00") + " " + view + ".png"));
                // And from above, by tipping them towards the camera.
                foreach (Transform thing in holder.transform) thing.localRotation = Quaternion.Euler(-60f, 0f, 0f);
                ContactSheets.Capture(cameras["Front"], Path.Combine(folder, "manifolds", shot.ToString("00") + " Tipped.png"));
            }
            finally
            {
                Object.DestroyImmediate(holder);
            }

            ContactSheets.Compose(folder);
            return Path.GetFullPath(folder);
        }
    }
}
