using System.Collections.Generic;
using System.IO;
using System.Linq;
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

            MobileSheet();
        }

        /// <summary>The figure's own mobile sheet and the outfit's three pictures in one, for Android and iOS.</summary>
        public const string MobileSheetPath = Folder + "/cass-fancy-mobile.png";

        private const int MobileSize = 4096;

        // Where each picture is on it. The figure's is the sheet every mobile build draws it from, whole.
        private static readonly Rect Figure = new Rect(0f, 0.5f, 1f, 0.5f);
        private static readonly Dictionary<string, Rect> Places = new Dictionary<string, Rect>
        {
            { Prefix + "shirt", new Rect(0f, 0f, 0.5f, 0.5f) },
            { Prefix + "bottom", new Rect(0.5f, 0f, 0.25f, 0.5f) },
            { Prefix + "jacket", new Rect(0.75f, 0f, 0.25f, 0.5f) },
        };

        private static void MobileSheet()
        {
            var materials = Looks.Select(look => AssetDatabase.LoadAssetAtPath<Material>(PathFor(look.Name))).ToList();
            if (materials.Any(material => material == null || material.mainTexture == null)) return;
            var figure = AssetDatabase.LoadAssetAtPath<Texture2D>(CassMaterials.MobileSheetPath(CassMaterials.HairPrefix + "bunny"));
            var sheet = new Texture2D(MobileSize, MobileSize, TextureFormat.RGB24, false);
            void Draw(Texture picture, Rect place)
            {
                int wide = Mathf.RoundToInt(place.width * MobileSize), high = Mathf.RoundToInt(place.height * MobileSize);
                var target = RenderTexture.GetTemporary(wide, high, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
                var before = RenderTexture.active;
                Graphics.Blit(picture, target);
                RenderTexture.active = target;
                sheet.ReadPixels(new Rect(0, 0, wide, high), Mathf.RoundToInt(place.x * MobileSize), Mathf.RoundToInt(place.y * MobileSize));
                RenderTexture.active = before;
                RenderTexture.ReleaseTemporary(target);
            }

            Draw(figure, Figure);
            foreach (var material in materials) Draw(material.mainTexture, Places[material.name]);
            var bytes = sheet.EncodeToPNG();
            Object.DestroyImmediate(sheet);
            if (File.Exists(MobileSheetPath) && File.ReadAllBytes(MobileSheetPath).SequenceEqual(bytes)) return;
            File.WriteAllBytes(MobileSheetPath, bytes);
            AssetDatabase.ImportAsset(MobileSheetPath);
            var importer = (TextureImporter)AssetImporter.GetAtPath(MobileSheetPath);
            importer.streamingMipmaps = true;
            importer.maxTextureSize = MobileSize;
            foreach (var platform in new[] { "Android", "iPhone" })
            {
                var settings = importer.GetPlatformTextureSettings(platform);
                settings.overridden = true;
                settings.maxTextureSize = MobileSize;
                settings.format = TextureImporterFormat.ASTC_6x6;
                importer.SetPlatformTextureSettings(settings);
            }

            importer.SaveAndReimport();
        }

        /// <summary>
        /// Draws the whole figure in this outfit with one material in a
        /// mobile build, as <see cref="CassBuildPlugin.ShareOneSheet"/> does
        /// every other: after that has put the figure on its own sheet, this
        /// puts that sheet and the outfit's pictures on one, and moves each
        /// mesh's coordinates to its place there. Without it the outfit's
        /// three materials make five slots, past anything but Very Poor.
        /// </summary>
        public static void ShareOneSheet(GameObject avatar)
        {
            var renderers = avatar.GetComponentsInChildren<Renderer>(true)
                .Where(renderer => renderer.sharedMaterials.Any(material => material != null && (Owns(material.name) || material.name == CassMaterials.Body.name))).ToList();
            if (!renderers.SelectMany(renderer => renderer.sharedMaterials).Any(material => material != null && Owns(material.name))) return;
            var picture = AssetDatabase.LoadAssetAtPath<Texture2D>(MobileSheetPath);
            if (picture == null) throw new FileNotFoundException("The outfit's mobile sheet is missing; rebuild (scripts/cass.sh rebuild).", MobileSheetPath);
            // The build's own copy of the body's material, which says which tiles this build does without.
            var body = renderers.SelectMany(renderer => renderer.sharedMaterials).First(material => material != null && material.name == CassMaterials.Body.name);
            var shared = new Material(body) { name = body.name, mainTexture = picture };

            foreach (var renderer in renderers)
            {
                var names = renderer.sharedMaterials.Select(material => material != null ? material.name : "").Distinct().ToList();
                if (names.Count != 1) throw new System.InvalidOperationException("\"" + renderer.name + "\" is drawn with more than one material (" + string.Join(", ", names) + "); it cannot be moved to one place on the mobile sheet.");
                var place = Owns(names[0]) ? Places[names[0]] : Figure;
                var skinned = renderer as SkinnedMeshRenderer;
                var filter = renderer.GetComponent<MeshFilter>();
                var mesh = skinned != null ? skinned.sharedMesh : filter != null ? filter.sharedMesh : null;
                if (mesh == null) continue;
                var copy = Object.Instantiate(mesh);
                copy.name = mesh.name;
                var uvs = new List<Vector2>();
                copy.GetUVs(0, uvs);
                for (var i = 0; i < uvs.Count; i++) uvs[i] = new Vector2(place.x + uvs[i].x * place.width, place.y + uvs[i].y * place.height);
                copy.SetUVs(0, uvs);
                if (skinned != null) skinned.sharedMesh = copy;
                else filter.sharedMesh = copy;
                renderer.sharedMaterials = renderer.sharedMaterials.Select(_ => shared).ToArray();
            }
        }
    }
}
