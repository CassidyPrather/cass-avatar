using System.IO;
using System.Linq;
using UnityEditor;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Things a variant carries that are not in the repository: bought
    /// assets whose terms do not allow passing them on. Spec/variants.json
    /// names each by the GUID its author shipped it with (`local`), and
    /// that is all the repository holds of it. Whoever holds a licence
    /// imports the author's package themselves; a variant that needs
    /// something absent is skipped by every command, with a note saying so.
    /// </summary>
    public static class LocalAssets
    {
        /// <summary>Which variants need local assets, and whether each asset is in this project.</summary>
        public static string List()
        {
            var lines = CassSpec.Variants().Variants.Where(variant => variant.Local.Count > 0).SelectMany(variant =>
                variant.Local.Select(asset =>
                {
                    var path = AssetDatabase.GUIDToAssetPath(asset.Guid);
                    return variant.Slug + ": " + asset.Credit + " - " + (string.IsNullOrEmpty(path) ? "ABSENT" : "present at " + path);
                })).ToList();
            return lines.Count == 0 ? "No variant needs a local asset." : string.Join("\n", lines);
        }

        /// <summary>
        /// What an asset known by GUID is made of, for fitting things to it:
        /// each object's path, its renderer's mesh, triangles per submesh and
        /// the material on each, and its bounds in the asset's own space.
        /// Says nothing that leaves this editor.
        /// </summary>
        public static string Describe(string guid)
        {
            var path = AssetDatabase.GUIDToAssetPath(guid);
            if (string.IsNullOrEmpty(path)) return "No asset with GUID " + guid + " in this project.";
            var root = AssetDatabase.LoadAssetAtPath<UnityEngine.GameObject>(path);
            if (root == null) return path + " is not a prefab or model.";
            var text = new System.Text.StringBuilder(path + "\n");
            foreach (var transform in root.GetComponentsInChildren<UnityEngine.Transform>(true))
            {
                var name = UnityEditor.AnimationUtility.CalculateTransformPath(transform, root.transform);
                text.Append("/" + name + " pos " + transform.localPosition.ToString("F3") + " rot " + transform.localEulerAngles.ToString("F1") + " scale " + transform.localScale.ToString("F3"));
                var renderer = transform.GetComponent<UnityEngine.Renderer>();
                var filter = transform.GetComponent<UnityEngine.MeshFilter>();
                var skinned = renderer as UnityEngine.SkinnedMeshRenderer;
                var mesh = filter != null ? filter.sharedMesh : skinned != null ? skinned.sharedMesh : null;
                if (renderer != null)
                {
                    var world = renderer.bounds;
                    text.Append("\n    " + renderer.GetType().Name + " bounds " + world.center.ToString("F3") + " size " + world.size.ToString("F3"));
                }
                if (mesh != null)
                {
                    text.Append("\n    mesh " + mesh.name + " verts " + mesh.vertexCount + " colors " + (mesh.colors32.Length > 0) + " uv2 " + (mesh.uv2.Length > 0));
                    for (var i = 0; i < mesh.subMeshCount; i++)
                    {
                        var sub = mesh.GetSubMesh(i);
                        var material = renderer != null && i < renderer.sharedMaterials.Length ? renderer.sharedMaterials[i] : null;
                        text.Append("\n    submesh " + i + " tris " + sub.indexCount / 3 + " bounds " + sub.bounds.center.ToString("F3") + " size " + sub.bounds.size.ToString("F3") +
                                    " material " + (material == null ? "none" : material.name + " (" + material.shader.name + ", " + AssetDatabase.GetAssetPath(material) + ")"));
                    }
                }
                foreach (var component in transform.GetComponents<UnityEngine.Component>())
                    if (!(component is UnityEngine.Transform || component is UnityEngine.Renderer || component is UnityEngine.MeshFilter))
                        text.Append("\n    " + (component == null ? "missing script" : component.GetType().Name));
                text.Append("\n");
            }
            return text.ToString();
        }

        /// <summary>
        /// Imports a .unitypackage without the import dialog. For the
        /// author's own package of a local asset; where it lands is the
        /// author's choice of path, which has to be git-ignored.
        /// </summary>
        public static string Import(string packagePath)
        {
            if (!File.Exists(packagePath)) throw new FileNotFoundException("No such package.", packagePath);
            AssetDatabase.ImportPackage(packagePath, false);
            return "Importing " + Path.GetFileName(packagePath) + "; refresh, then run LocalAssets.List.";
        }
    }
}
