using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Wirenook.DevTools
{
    /// <summary>
    /// Pictures of a prefab with animator clips sampled on it, for looking at
    /// an animation without play mode:
    ///
    ///     scripts/unity-bridge.py invoke Wirenook.DevTools.ClipFrames.Render \
    ///         "Packages/x/Prefabs/Thing.prefab" "Packages/x/Generated/fx.controller|clip a|clip b" \
    ///         "Path/To/Focus" "dist/out.png" "0,0.1,0.2" "0.4"
    ///
    /// Each time in the list is one frame, side by side in one picture. The
    /// clips are sampled one after another at that time, as layers would be.
    /// Material curves are sampled too (through animation mode), but a
    /// shader that moves by its own clock is drawn at the editor's time: call
    /// it again a moment later for another frame of that.
    /// </summary>
    public static class ClipFrames
    {
        private const int Layer = 31;
        private const int Size = 384;

        public static string Render(string prefabPath, string clips, string focusPath, string outPath, string times, string distance)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath) ?? throw new FileNotFoundException(prefabPath);
            var parts = clips.Split('|');
            var assets = string.IsNullOrEmpty(parts[0]) ? Array.Empty<UnityEngine.Object>() : AssetDatabase.LoadAllAssetsAtPath(parts[0]);
            // "name@seconds" holds a clip at one time whatever the frame.
            var chosen = parts.Skip(1).Select(spec =>
            {
                var at = spec.LastIndexOf('@');
                var name = at < 0 ? spec : spec.Substring(0, at);
                var clip = assets.OfType<AnimationClip>().FirstOrDefault(c => c.name == name)
                    ?? throw new ArgumentException("No clip '" + name + "' in " + parts[0] + ". It has: "
                        + string.Join(", ", assets.OfType<AnimationClip>().Select(c => c.name)));
                return (clip, held: at < 0 ? (float?)null : float.Parse(spec.Substring(at + 1)));
            }).ToList();
            var moments = times.Split(',').Select(float.Parse).ToList();
            var reach = float.Parse(distance);
            var direction = Quaternion.Euler(12f, 200f, 0f) * Vector3.back;
            // The focus is a flame's foot; look a little above it.
            var lift = reach * 0.25f;
            var report = outPath;

            var instance = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            instance.transform.position = new Vector3(0f, -400f, 0f);
            foreach (var t in instance.GetComponentsInChildren<Transform>(true)) t.gameObject.layer = Layer;
            // Skin again for every picture, not once a frame of the editor.
            foreach (var skin in instance.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                skin.forceMatrixRecalculationPerRender = true;
                skin.updateWhenOffscreen = true;
            }
            var cameraObject = new GameObject("Clip Frames Camera") { hideFlags = HideFlags.HideAndDontSave };
            var lightObject = new GameObject("Clip Frames Light") { hideFlags = HideFlags.HideAndDontSave };
            var target = RenderTexture.GetTemporary(Size, Size, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            var sheet = new Texture2D(Size * moments.Count, Size, TextureFormat.RGBA32, false);
            var previous = RenderTexture.active;
            try
            {
                var light = lightObject.AddComponent<Light>();
                light.type = LightType.Directional;
                light.cullingMask = 1 << Layer;
                light.transform.rotation = Quaternion.Euler(35f, 150f, 0f);
                var camera = cameraObject.AddComponent<Camera>();
                camera.clearFlags = CameraClearFlags.SolidColor;
                camera.backgroundColor = new Color(0.16f, 0.17f, 0.22f, 1f);
                camera.fieldOfView = 30f;
                camera.nearClipPlane = 0.01f;
                camera.farClipPlane = 50f;
                camera.cullingMask = 1 << Layer;
                camera.targetTexture = target;

                AnimationMode.StartAnimationMode();
                for (var frame = 0; frame < moments.Count; frame++)
                {
                    AnimationMode.BeginSampling();
                    foreach (var (clip, held) in chosen) AnimationMode.SampleAnimationClip(instance, clip, held ?? moments[frame]);
                    AnimationMode.EndSampling();

                    // A path, or the name of anything under the prefab.
                    var focus = string.IsNullOrEmpty(focusPath) ? instance.transform : instance.transform.Find(focusPath)
                        ?? instance.GetComponentsInChildren<Transform>(true).FirstOrDefault(t => t.name == focusPath)
                        ?? throw new ArgumentException("No " + focusPath + " under " + prefab.name);
                    var centre = focus.position + Vector3.up * lift;
                    report += " " + moments[frame] + ":" + focus.localScale.ToString("F2");
                    camera.transform.position = centre + direction * reach;
                    camera.transform.LookAt(centre);
                    camera.Render();
                    RenderTexture.active = target;
                    sheet.ReadPixels(new Rect(0, 0, Size, Size), Size * frame, 0);
                }

                sheet.Apply();
                Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outPath)));
                File.WriteAllBytes(outPath, sheet.EncodeToPNG());
            }
            finally
            {
                if (AnimationMode.InAnimationMode()) AnimationMode.StopAnimationMode();
                RenderTexture.active = previous;
                RenderTexture.ReleaseTemporary(target);
                UnityEngine.Object.DestroyImmediate(sheet);
                UnityEngine.Object.DestroyImmediate(cameraObject);
                UnityEngine.Object.DestroyImmediate(lightObject);
                UnityEngine.Object.DestroyImmediate(instance);
            }

            return report;
        }
    }
}
