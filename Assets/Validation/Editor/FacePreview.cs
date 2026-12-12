using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;
using VRC.SDK3.Avatars.Components;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Large pictures of a built variant's face, from in front and from
    /// three-quarters, under chosen lighting conditions of the validation
    /// scene and with chosen expressions held: how the face is shaded, which
    /// the contact sheets' tiles are too small to judge. Material properties
    /// can be overridden for the pictures alone, to try a look before the
    /// generator is changed.
    /// </summary>
    public static class FacePreview
    {
        private const int Size = 900;

        /// <param name="name">The folder the pictures go in, under the contact sheets' "face".</param>
        /// <param name="faces">
        /// Faces separated by "|"; each is a label, a colon, and what is held,
        /// separated by semicolons: an FX clip by name, or "Shape=weight" for
        /// a blendshape of the mesh named Body. "rest:" is the face at rest.
        /// </param>
        /// <param name="conditions">Lighting conditions by name, separated by commas; empty for Neutral, Harsh Side and Backlit.</param>
        /// <param name="overrides">"_Property=number" separated by semicolons, set on every material of the build for these pictures only.</param>
        /// <returns>The pictures' paths, one to a line.</returns>
        public static string Render(string slug, string name, string faces, string conditions, string overrides)
        {
            return Render(slug, name, faces, conditions, overrides, "");
        }

        /// <param name="shots">
        /// Empty for the face from in front, three-quarters and the side; or
        /// what to look at instead, as ClothPreview has it:
        /// "label:x,y,z:yaw,pitch:distance" separated by "|".
        /// </param>
        public static string Render(string slug, string name, string faces, string conditions, string overrides, string shots)
        {
            var folder = Path.Combine(ContactSheets.OutputFolder, "face", slug + " " + name);
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
            var previous = SceneManager.GetActiveScene();
            var scene = ValidationScene.Open(out var added);
            GameObject built = null;
            GameObject posed = null;
            var rig = new GameObject("Face Preview Camera");
            var copies = new List<Material>();
            var text = new StringBuilder();
            try
            {
                SceneManager.SetActiveScene(scene);
                CassBuild.Measure(slug, out built);
                SceneManager.MoveGameObjectToScene(built, scene);
                built.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
                CassPreview.SkinEveryRender(built);
                Override(built, overrides, copies);

                var fx = built.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers
                    .First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController;

                var camera = rig.AddComponent<Camera>();
                camera.CopyFrom(ValidationScene.Cameras(scene).First(candidate => candidate.name == "Front"));
                camera.fieldOfView = 20f;
                camera.nearClipPlane = 0.02f;

                var all = ValidationScene.Conditions(scene).ToList();
                var wanted = string.IsNullOrWhiteSpace(conditions)
                    ? new List<string> { "Neutral", "Harsh Side", "Backlit" }
                    : conditions.Split(',').Select(part => part.Trim()).ToList();
                foreach (var face in faces.Split('|').Where(part => part.Contains(':')))
                {
                    var label = face.Substring(0, face.IndexOf(':')).Trim();
                    var held = CassPreview.AllOff(CassPreview.Toggles(built));
                    var shapes = new Dictionary<string, float>();
                    foreach (var item in face.Substring(face.IndexOf(':') + 1).Split(';').Select(part => part.Trim()).Where(part => part.Length > 0))
                    {
                        if (item.Contains('='))
                        {
                            shapes[item.Substring(0, item.IndexOf('='))] = float.Parse(item.Substring(item.IndexOf('=') + 1), CultureInfo.InvariantCulture);
                            continue;
                        }

                        var clip = fx.animationClips.FirstOrDefault(candidate => candidate != null && candidate.name == item)
                                   ?? throw new FileNotFoundException("The FX controller has no clip of that name.", item);
                        CassPreview.Hold(held, clip);
                    }

                    // Each face on a copy of its own: a sampled clip leaves behind whatever the next one
                    // does not mention (the scribbled eyes of one expression, on every face after it).
                    if (posed != null) Object.DestroyImmediate(posed);
                    built.SetActive(true);
                    posed = Object.Instantiate(built);
                    posed.hideFlags = HideFlags.HideAndDontSave;
                    built.SetActive(false);
                    var body = posed.GetComponentsInChildren<SkinnedMeshRenderer>(true).First(renderer => renderer.name == "Body");
                    var head = posed.GetComponent<Animator>().GetBoneTransform(HumanBodyBones.Head);
                    CassPreview.Sample(posed, CassPreview.StandClip, 0f, held);
                    foreach (var shape in shapes)
                    {
                        var index = body.sharedMesh.GetBlendShapeIndex(shape.Key);
                        if (index < 0) throw new KeyNotFoundException("Body has no blendshape named " + shape.Key);
                        body.SetBlendShapeWeight(index, shape.Value);
                    }

                    // The face is a little under the middle of the head bone's length.
                    var centre = head.position + Vector3.up * 0.045f;
                    foreach (var condition in wanted)
                    {
                        all.First(candidate => candidate.name == condition).Activate();
                        var views = new List<(string, Vector3, float, float, float)>();
                        float Number(string part) => float.Parse(part.Trim(), CultureInfo.InvariantCulture);
                        foreach (var shot in (shots ?? "").Split('|').Where(part => part.Trim().Length > 0))
                        {
                            var fields = shot.Split(':');
                            var at = fields[1].Split(',').Select(Number).ToArray();
                            var turn = fields[2].Split(',').Select(Number).ToArray();
                            views.Add((fields[0].Trim(), posed.transform.TransformPoint(new Vector3(at[0], at[1], at[2])), turn[0], turn[1], Number(fields[3])));
                        }

                        if (views.Count == 0)
                        {
                            views.Add(("front", centre, 0f, 4f, 0.95f));
                            views.Add(("three-quarter", centre, 35f, 4f, 0.95f));
                            views.Add(("side", centre, 80f, 4f, 0.95f));
                        }

                        foreach (var view in views)
                        {
                            var rotation = posed.transform.rotation * Quaternion.Euler(view.Item4, 180f + view.Item3, 0f);
                            camera.transform.SetPositionAndRotation(view.Item2 - rotation * Vector3.forward * view.Item5, rotation);
                            var path = Path.Combine(folder, label + " - " + condition + " - " + view.Item1 + ".png");
                            Capture(camera, path);
                            text.AppendLine(Path.GetFullPath(path));
                        }
                    }
                }
            }
            finally
            {
                Object.DestroyImmediate(rig);
                if (posed != null) Object.DestroyImmediate(posed);
                if (built != null) Object.DestroyImmediate(built);
                foreach (var copy in copies) Object.DestroyImmediate(copy);
                nadena.dev.ndmf.AvatarProcessor.CleanTemporaryAssets();
                ValidationScene.Conditions(scene).First(condition => condition.name == "Neutral").Activate();
                if (added)
                {
                    if (previous.IsValid()) SceneManager.SetActiveScene(previous);
                    UnityEditor.SceneManagement.EditorSceneManager.CloseScene(scene, true);
                }
            }

            return text.ToString();
        }

        private static void Override(GameObject built, string overrides, List<Material> copies)
        {
            var values = (overrides ?? "").Split(';').Where(part => part.Contains('='))
                .ToDictionary(part => part.Substring(0, part.IndexOf('=')).Trim(),
                    part => float.Parse(part.Substring(part.IndexOf('=') + 1), CultureInfo.InvariantCulture));
            if (values.Count == 0) return;
            var made = new Dictionary<Material, Material>();
            foreach (var renderer in built.GetComponentsInChildren<Renderer>(true))
            {
                var materials = renderer.sharedMaterials;
                for (var slot = 0; slot < materials.Length; slot++)
                {
                    if (materials[slot] == null) continue;
                    if (!made.TryGetValue(materials[slot], out var copy))
                    {
                        copy = new Material(materials[slot]) { hideFlags = HideFlags.HideAndDontSave };
                        foreach (var value in values.Where(value => copy.HasProperty(value.Key))) copy.SetFloat(value.Key, value.Value);
                        made[materials[slot]] = copy;
                        copies.Add(copy);
                    }

                    materials[slot] = copy;
                }

                renderer.sharedMaterials = materials;
            }
        }

        private static void Capture(Camera camera, string path)
        {
            var target = RenderTexture.GetTemporary(Size, Size, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            target.antiAliasing = 4;
            var previous = RenderTexture.active;
            try
            {
                camera.targetTexture = target;
                camera.Render();
                RenderTexture.active = target;
                var image = new Texture2D(Size, Size, TextureFormat.RGB24, false);
                image.ReadPixels(new Rect(0, 0, Size, Size), 0, 0);
                image.Apply();
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                File.WriteAllBytes(path, image.EncodeToPNG());
                Object.DestroyImmediate(image);
            }
            finally
            {
                camera.targetTexture = null;
                RenderTexture.active = previous;
                RenderTexture.ReleaseTemporary(target);
            }
        }
    }
}
