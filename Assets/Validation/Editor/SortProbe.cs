using System.Linq;
using System.Text;
using UnityEngine;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// What decides which of two see-through things is drawn last in the
    /// built-in pipeline: the material's render queue, or the renderer's
    /// sorting order. Two quads over each other, neither writing depth;
    /// the colour left in the middle of the picture is the one drawn last.
    /// The effect blocker's cover has to be drawn after everything, and
    /// this is what says how it can be.
    /// </summary>
    public static class SortProbe
    {
        public static string Run()
        {
            var text = new StringBuilder();
            foreach (var (label, firstQueue, firstOrder, secondQueue, secondOrder) in new[]
                     {
                         ("red at queue 5000, green at 4000", 5000, 0, 4000, 0),
                         ("red at queue 5000, green at 4000 with sorting order 100", 5000, 0, 4000, 100),
                         ("red at queue 5000, green at 5000 with sorting order 100", 5000, 0, 5000, 100),
                         ("red at queue 5000, green at 5000 further away", 5000, 0, 5000, 0),
                         ("red at queue 3000 with sorting order -100, green at 2600", 3000, -100, 2600, 0),
                     })
            {
                text.AppendLine(label + ": " + Last(firstQueue, firstOrder, secondQueue, secondOrder) + " is drawn last");
            }

            return text.ToString();
        }

        /// <summary>
        /// Every renderer of a built variant that is drawn out of the usual
        /// order, with its materials' queues: what the build's optimiser
        /// left of the sorting orders the kit gives its cover and its cards.
        /// </summary>
        public static string Built(string slug)
        {
            CassBuild.Measure(slug, out var built);
            try
            {
                var text = new StringBuilder();
                foreach (var renderer in built.GetComponentsInChildren<Renderer>(true))
                {
                    var queues = renderer.sharedMaterials.Where(material => material != null).Select(material => material.name + " " + material.renderQueue);
                    if (renderer.sortingOrder != 0 || renderer.sharedMaterials.Any(material => material != null && material.shader.name.Contains("Effect Blocker")))
                        text.AppendLine(renderer.name + " (" + renderer.GetType().Name + "): sorting order " + renderer.sortingOrder + "; " + string.Join(", ", queues));
                }

                text.AppendLine(built.GetComponentsInChildren<Renderer>(true).Length + " renderers in all");
                return text.ToString();
            }
            finally
            {
                Object.DestroyImmediate(built);
            }
        }

        /// <summary>Every renderer a built variant has: its kind, its triangles and its materials.</summary>
        public static string Renderers(string slug)
        {
            CassBuild.Measure(slug, out var built);
            try
            {
                var text = new StringBuilder();
                foreach (var renderer in built.GetComponentsInChildren<Renderer>(true))
                {
                    var mesh = renderer is SkinnedMeshRenderer skin ? skin.sharedMesh : renderer.GetComponent<MeshFilter>()?.sharedMesh;
                    text.AppendLine(renderer.name + " (" + renderer.GetType().Name + "): " + (mesh == null ? 0 : mesh.triangles.Length / 3) + " triangles; " +
                                    string.Join(", ", renderer.sharedMaterials.Select(material => material == null ? "none" : material.name)));
                }

                return text.ToString();
            }
            finally
            {
                Object.DestroyImmediate(built);
            }
        }

        private static string Last(int redQueue, int redOrder, int greenQueue, int greenOrder)
        {
            const int layer = 31;
            var cameraObject = new GameObject("Sort Probe Camera") { hideFlags = HideFlags.HideAndDontSave };
            var red = Quad(Color.red, redQueue, redOrder, 2f, layer);
            // Further away: by distance alone it would be drawn first.
            var green = Quad(Color.green, greenQueue, greenOrder, 3f, layer);
            var target = RenderTexture.GetTemporary(16, 16, 24);
            var previous = RenderTexture.active;
            try
            {
                var camera = cameraObject.AddComponent<Camera>();
                camera.enabled = false;
                camera.cullingMask = 1 << layer;
                camera.clearFlags = CameraClearFlags.SolidColor;
                camera.backgroundColor = Color.black;
                camera.targetTexture = target;
                camera.transform.position = Vector3.zero;
                camera.Render();
                RenderTexture.active = target;
                var picture = new Texture2D(16, 16, TextureFormat.RGBA32, false);
                picture.ReadPixels(new Rect(0, 0, 16, 16), 0, 0);
                var middle = picture.GetPixel(8, 8);
                Object.DestroyImmediate(picture);
                return middle.r > middle.g ? "red" : middle.g > middle.r ? "green" : "neither";
            }
            finally
            {
                RenderTexture.active = previous;
                RenderTexture.ReleaseTemporary(target);
                foreach (var made in new[] { cameraObject, red, green })
                {
                    var renderer = made.GetComponent<Renderer>();
                    if (renderer != null) Object.DestroyImmediate(renderer.sharedMaterial);
                    Object.DestroyImmediate(made);
                }
            }
        }

        private static GameObject Quad(Color colour, int queue, int order, float distance, int layer)
        {
            var quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            quad.hideFlags = HideFlags.HideAndDontSave;
            quad.layer = layer;
            quad.transform.position = new Vector3(0f, 0f, distance);
            quad.transform.localScale = Vector3.one * 10f;
            var material = new Material(Shader.Find("Sprites/Default")) { hideFlags = HideFlags.HideAndDontSave, color = colour, renderQueue = queue };
            var renderer = quad.GetComponent<MeshRenderer>();
            renderer.sharedMaterial = material;
            renderer.sortingOrder = order;
            return quad;
        }
    }
}
