using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Close pictures of a built variant's clothes under the validation
    /// scene's light, standing at rest with chosen FX clips held: what the
    /// cloth's patches and their normal map look like through the avatar's
    /// own shader, which no picture from Blender shows.
    /// </summary>
    public static class ClothPreview
    {
        /// <returns>The names of the clips in the variant's FX controller, one to a line.</returns>
        public static string Clips(string slug)
        {
            CassBuild.Measure(slug, out var built);
            try
            {
                var fx = built.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers
                    .First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController;
                return string.Join("\n", fx.animationClips.Where(clip => clip != null).Select(clip => clip.name).Distinct().OrderBy(name => name));
            }
            finally
            {
                Object.DestroyImmediate(built);
                nadena.dev.ndmf.AvatarProcessor.CleanTemporaryAssets();
            }
        }

        /// <param name="name">The folder the pictures go in, under the contact sheets' "cloth".</param>
        /// <param name="clips">FX clips held, by name, separated by semicolons: what is worn.</param>
        /// <param name="shots">"label:x,y,z:yaw,pitch:distance" separated by "|": what the camera looks at (metres, in the avatar's space), from where (yaw 0 is from in front) and from how far.</param>
        /// <returns>The pictures' paths, one to a line.</returns>
        public static string Render(string slug, string name, string clips, string shots)
        {
            var folder = Path.Combine(ContactSheets.OutputFolder, "cloth", slug + " " + name);
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
            var scene = ValidationScene.Open(out _);
            CassBuild.Measure(slug, out var built);
            var rig = new GameObject("Cloth Preview Camera");
            var text = new StringBuilder();
            try
            {
                UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(built, scene);
                CassPreview.SkinEveryRender(built);
                var held = CassPreview.AllOff(CassPreview.Toggles(built));
                var fx = built.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers
                    .First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController;
                foreach (var wanted in clips.Split(';').Select(part => part.Trim()).Where(part => part.Length > 0))
                {
                    var clip = fx.animationClips.FirstOrDefault(candidate => candidate != null && candidate.name == wanted)
                               ?? throw new FileNotFoundException("The FX controller has no clip of that name.", wanted);
                    CassPreview.Hold(held, clip);
                }
                CassPreview.Sample(built, CassPreview.StandClip, 0f, held);

                var camera = rig.AddComponent<Camera>();
                camera.CopyFrom(ValidationScene.Cameras(scene).First(candidate => candidate.name == "Front"));
                float Number(string part) => float.Parse(part.Trim(), CultureInfo.InvariantCulture);
                foreach (var shot in shots.Split('|').Where(part => part.Trim().Length > 0))
                {
                    var fields = shot.Split(':');
                    var at = fields[1].Split(',').Select(Number).ToArray();
                    var turn = fields[2].Split(',').Select(Number).ToArray();
                    // The avatar faces +Z here, so a camera in front of it looks back along Z.
                    var rotation = built.transform.rotation * Quaternion.Euler(turn[1], 180f + turn[0], 0f);
                    var centre = built.transform.TransformPoint(new Vector3(at[0], at[1], at[2]));
                    camera.transform.SetPositionAndRotation(centre - rotation * Vector3.forward * Number(fields[3]), rotation);
                    camera.nearClipPlane = 0.02f;
                    var path = Path.Combine(folder, fields[0].Trim() + ".png");
                    ContactSheets.Capture(camera, path);
                    text.AppendLine(Path.GetFullPath(path));
                }
            }
            finally
            {
                Object.DestroyImmediate(rig);
                Object.DestroyImmediate(built);
                nadena.dev.ndmf.AvatarProcessor.CleanTemporaryAssets();
            }

            return text.ToString();
        }
    }
}
