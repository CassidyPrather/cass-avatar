using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Wirenook.Assets.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Pictures of the Calabi–Yau surfaces kept in net.wirenook.assets
    /// (<see cref="CalabiYau"/>): the three mesh assets side by side in the
    /// shared material, from the validation scene's cameras.
    /// </summary>
    public static class ManifoldPreview
    {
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
