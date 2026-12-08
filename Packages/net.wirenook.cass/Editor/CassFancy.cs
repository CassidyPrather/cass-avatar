using UnityEditor;
using UnityEngine;
using Wirenook.Assets.Editor;

namespace Wirenook.Cass.Editor
{
    /// <summary>
    /// The materials of the fancy wardrobe (`cass-fancy`), a bought outfit
    /// refitted to this figure in Blender (blender/scripts/kitbash/fancy.py).
    /// The outfit is not in the repository and neither is anything made of
    /// it, so these are made on the machine of whoever holds a licence, out
    /// of the outfit's own materials, and kept in a folder git ignores
    /// (<see cref="Folder"/>). The outfit's materials are known by the GUIDs
    /// its author shipped them with, never by path.
    /// </summary>
    public static class CassFancy
    {
        /// <summary>How the names of the wardrobe's materials begin, in Blender and here.</summary>
        public const string Prefix = "cass-fancy-";

        /// <summary>Where they are kept. Never committed.</summary>
        public const string Folder = "Assets/Local/cass-fancy";

        // Each of the wardrobe's materials, and the outfit's own (the black set) that it is made from.
        private static readonly (string Name, string Guid)[] Looks =
        {
            (Prefix + "jacket", "5d54e9e4967828143ad04216b08c6942"),
            (Prefix + "shirt", "6fd41d7475ec41940a56d97de2683141"),
            (Prefix + "bottom", "9418639fa3a560a44b793e338d7b5e6b"),
        };

        /// <summary>Whether a material of that name is one of this wardrobe's.</summary>
        public static bool Owns(string materialName) => materialName.StartsWith(Prefix, System.StringComparison.Ordinal);

        /// <summary>Where the material of that name is kept.</summary>
        public static string PathFor(string materialName) => Folder + "/" + materialName + ".mat";

        /// <summary>
        /// Makes the wardrobe's materials where the outfit is, and does
        /// nothing where it is not. Each is the outfit's own material, with
        /// its pictures, its relief and its metal, moved to this
        /// repository's shader and given what every surface of the avatar
        /// has: tiles that can be hidden, the stencil mark, the shared
        /// shading and an outline.
        /// </summary>
        public static void Rebuild()
        {
            var layout = CassSpec.Tiles();
            var shown = layout.Resolve();
            foreach (var look in Looks)
            {
                var theirs = AssetDatabase.LoadAssetAtPath<Material>(AssetDatabase.GUIDToAssetPath(look.Guid));
                if (theirs == null) continue;

                // VRChat refuses an avatar whose pictures cannot be streamed, and the outfit's are not
                // set to be. The setting is in their import settings, which are as local as they are.
                foreach (var property in theirs.GetTexturePropertyNameIDs())
                {
                    var path = AssetDatabase.GetAssetPath(theirs.GetTexture(property));
                    if (string.IsNullOrEmpty(path) || !path.StartsWith("Assets/", System.StringComparison.Ordinal)) continue;
                    if (!(AssetImporter.GetAtPath(path) is TextureImporter importer) || importer.streamingMipmaps || !importer.mipmapEnabled) continue;
                    importer.streamingMipmaps = true;
                    importer.SaveAndReimport();
                }

                var material = AssetFolders.LoadOrCreate(PathFor(look.Name), () => new Material(theirs));
                material.shader = theirs.shader;
                material.CopyPropertiesFromMaterial(theirs);
                var picture = theirs.mainTexture as Texture2D;
                ToonMaterial.Configure(material, picture, null, doubleSided: true);
                CassMaterials.Outline(material, picture);
                // The outfit's own rim light is a hard white one, made for the normals its author
                // gave it; on the creases of the refitted mesh it shows as white slivers.
                CassMaterials.RimLight(material);
                // The shared shadow is tinted for skin and bright cloth; on this white and black
                // the outfit's own, which is greyer, is kept.
                material.SetColor("_ShadowColor", theirs.GetColor("_ShadowColor"));
                material.SetFloat("_ShadowBorder", theirs.GetFloat("_ShadowBorder"));
                material.SetFloat("_ShadowBlur", theirs.GetFloat("_ShadowBlur"));
                foreach (var tile in layout.Tiles)
                    ToonMaterial.SetTileShown(material, tile.Column, tile.Row, shown[tile.Id]);
                material.SetFloat(ToonMaterial.Screen, 0f);
                material.SetFloat(ToonMaterial.Glitch, 0f);
                EditorUtility.SetDirty(material);
                AssetDatabase.SaveAssetIfDirty(material);
            }
        }
    }
}
