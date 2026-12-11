using System.Globalization;
using System.IO;
using System.Linq;
using nadena.dev.ndmf;
using UnityEngine;
using Wirenook.Assets.Editor;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Renders a built variant in every look a spectre has (the wearer's own
    /// view of themself while nobody else is shown them, and what the people
    /// backstage see of a tragedian): the hologram, the utilitarian one and
    /// the mist (<see cref="SpectralLook"/>), side by side, from the room and from the wearer's own eyes,
    /// against a mid, a dark and a bright room. The properties are set by
    /// hand on every renderer, as the invisible switch's layer would set
    /// them, so a look can be judged before any variant names it.
    ///
    /// The looks move with the clock (bands climb, mist drifts, motes
    /// twinkle), so no two runs give the same picture.
    ///
    /// Made for the platform builds are pretending to be: on Android and iOS
    /// no shader has the properties and every look is the swapped material
    /// (<see cref="PresencePreview"/> shows that one).
    /// </summary>
    public static class SpectrePreview
    {
        private const int Width = 720;
        private const int Height = 960;

        private static readonly (string name, Color colour)[] Rooms =
        {
            ("mid", new Color(0.3f, 0.3f, 0.34f)),
            ("dark", new Color(0.02f, 0.02f, 0.03f)),
            ("bright", new Color(0.82f, 0.84f, 0.86f)),
        };

        /// <param name="tag">A folder name for this run, so that pictures from before a change are kept beside those after it.</param>
        /// <param name="hues">Signature colours to draw each look in, as shares of a turn separated by commas; "0" when left empty.</param>
        /// <returns>The folder the pictures were written to: dist/validation/spectre/&lt;slug&gt;/&lt;tag&gt;.</returns>
        public static string Looks(string slug, string tag, string hues)
        {
            var platform = WirenookPlatform.Current;
            var folder = Path.Combine(ContactSheets.OutputFolder, "spectre",
                platform == Platform.Pc ? slug : slug + "-" + WirenookPlatform.Name(platform), tag);
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
            Directory.CreateDirectory(folder);
            var turns = string.IsNullOrWhiteSpace(hues)
                ? new[] { 0f }
                : hues.Split(',').Select(hue => float.Parse(hue.Trim(), CultureInfo.InvariantCulture)).ToArray();

            var scene = ValidationScene.Open(out _);
            CassBuild.Measure(slug, out var built);
            var eyes = new GameObject("Spectre Preview Eyes") { hideFlags = HideFlags.HideAndDontSave };
            try
            {
                UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(built, scene);
                CassPreview.SkinEveryRender(built);
                CassPreview.StandAtRest(built);
                var renderers = built.GetComponentsInChildren<Renderer>(true);
                var block = new MaterialPropertyBlock();
                var cameras = ValidationScene.Cameras(scene).ToDictionary(camera => camera.name);

                // The wearer's own eyes: from the head, looking down their front at their hands.
                var animator = built.GetComponent<Animator>();
                var head = animator != null && animator.isHuman ? animator.GetBoneTransform(HumanBodyBones.Head) : null;
                var own = eyes.AddComponent<Camera>();
                own.CopyFrom(cameras["Three-Quarter"]);
                own.fieldOfView = 70f;
                own.nearClipPlane = 0.03f;
                if (head != null)
                {
                    own.transform.position = head.position + built.transform.forward * 0.1f + Vector3.up * 0.06f;
                    own.transform.rotation = Quaternion.LookRotation(
                        (built.transform.forward * 0.45f + Vector3.down).normalized, built.transform.forward);
                }

                var index = 0;
                void Shoot(string label, float spectral, float look, float hue)
                {
                    block.Clear();
                    block.SetFloat(Hologram.Spectral, spectral);
                    block.SetFloat(SpectralLook.Property, look);
                    block.SetFloat(WirenookSignature.Property, hue);
                    foreach (var renderer in renderers) renderer.SetPropertyBlock(block);
                    foreach (var (room, colour) in Rooms)
                    {
                        foreach (var camera in new[] { cameras["Three-Quarter"], cameras["Upper Body"], own })
                        {
                            var flags = camera.clearFlags;
                            var background = camera.backgroundColor;
                            camera.clearFlags = CameraClearFlags.SolidColor;
                            camera.backgroundColor = colour;
                            var view = camera == own ? "own eyes" : camera.name;
                            Capture(camera, Path.Combine(folder, index++.ToString("000") + " " + label + ", " + view + ", " + room + ".png"));
                            camera.clearFlags = flags;
                            camera.backgroundColor = background;
                        }
                    }
                }

                Shoot("as it is", 0f, 0f, 0f);
                for (var look = 0; look < SpectralLook.Names.Length; look++)
                foreach (var hue in turns)
                    Shoot(SpectralLook.Names[look] + " " + hue.ToString("0.00", CultureInfo.InvariantCulture), 1f, look, hue);
                // Half way: what the people backstage see of someone shown to a chosen few.
                for (var look = 0; look < SpectralLook.Names.Length; look++)
                    Shoot(SpectralLook.Names[look] + " apparition", 0.42f, look, turns[0]);
                foreach (var renderer in renderers) renderer.SetPropertyBlock(null);
                return Path.GetFullPath(folder);
            }
            finally
            {
                Object.DestroyImmediate(eyes);
                Object.DestroyImmediate(built);
                AvatarProcessor.CleanTemporaryAssets();
            }
        }

        private static void Capture(Camera camera, string path)
        {
            var target = RenderTexture.GetTemporary(Width, Height, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            var previous = RenderTexture.active;
            var aspect = camera.aspect;
            try
            {
                camera.targetTexture = target;
                camera.aspect = Width / (float)Height;
                camera.Render();
                RenderTexture.active = target;
                var image = new Texture2D(Width, Height, TextureFormat.RGB24, false);
                image.ReadPixels(new Rect(0, 0, Width, Height), 0, 0);
                image.Apply();
                File.WriteAllBytes(path, image.EncodeToPNG());
                Object.DestroyImmediate(image);
            }
            finally
            {
                camera.targetTexture = null;
                camera.aspect = aspect;
                camera.ResetAspect();
                RenderTexture.active = previous;
                RenderTexture.ReleaseTemporary(target);
            }
        }
    }
}
