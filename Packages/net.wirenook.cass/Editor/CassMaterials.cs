using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Wirenook.Assets.Editor;
using Wirenook.Cass.Core;

namespace Wirenook.Cass.Editor
{
    /// <summary>Generates the avatar's materials from its texture atlas and the tile layout.</summary>
    public static class CassMaterials
    {
        public const string Folder = CassSpec.Package + "/Materials";
        /// <summary>
        /// The one texture the model wears: the painted face and the flat
        /// swatches of the palette, baked together by blender/scripts/build_cass.py.
        /// </summary>
        public const string AtlasPath = CassSpec.Package + "/Textures/cass-atlas.png";

        /// <summary>
        /// The normal map with the same layout: the body base's own and the
        /// relief of the patches of cloth, flat elsewhere, the face
        /// included (Akane has no normal map for its face, and the face
        /// takes no shade: see <see cref="ShadePath"/>).
        /// </summary>
        public const string NormalPath = CassSpec.Package + "/Textures/cass-atlas-normal.png";

        /// <summary>White where the atlas glows: the palette's glowing swatches, which only some wardrobes wear.</summary>
        public const string EmissionPath = CassSpec.Package + "/Textures/cass-atlas-emission.png";

        /// <summary>
        /// White where the atlas is polished metal: the palette's swatches
        /// listed as metal (the badge, the buckle, the button).
        /// </summary>
        public const string MetalPath = CassSpec.Package + "/Textures/cass-atlas-metal.png";

        /// <summary>
        /// The unevenness of cloth: a cloudy grey picture, a half for no
        /// change, that does not repeat. The patches of cloth in the atlas
        /// repeat every few centimetres, so they hold only the weave; this
        /// is everything larger. Each panel of a garment is laid on it
        /// whole, through the fraction of the tile coordinates
        /// (blender/scripts/kitbash/cloth.py).
        /// </summary>
        public const string WearPath = CassSpec.Package + "/Textures/cass-cloth-wear.png";

        /// <summary>How much of the wear each place in the atlas takes: its kind of cloth's share on a patch of cloth, nothing elsewhere.</summary>
        public const string WearMaskPath = CassSpec.Package + "/Textures/cass-atlas-wear.png";

        /// <summary>
        /// Black where the atlas is the face (its painted islands, and the
        /// swatches only the face wears), white everywhere else. The face
        /// is Akane's, and its author draws it with no shadow and no rim
        /// light: its shading is painted, and its mesh is not modelled to
        /// be lit. Shaded like the clothes, its cheeks and the corners of
        /// its mouth blotch and a light from the side cuts it in half. So
        /// this is the mask of the shadow, of the rim light and of the rim
        /// shade. The shadow's mask is read as lilToon's "flat" kind: where
        /// it is black the surface is shaded as one flat plane facing the
        /// way the avatar does, so the whole face is lit from any light in
        /// front of it and goes into shade all at once, with the neck and
        /// the hair, only when the light is well behind. Written by the
        /// model build (kitbash/atlas.py).
        /// </summary>
        public const string ShadePath = CassSpec.Package + "/Textures/cass-atlas-shade.png";

        /// <summary>
        /// How wide the outline is: the same mask, except that on the
        /// painted face it is the author's own outline mask, white round the
        /// head (the jaw keeps its line) and black on the eyes, the nose
        /// and the mouth.
        /// </summary>
        public const string OutlinePath = CassSpec.Package + "/Textures/cass-atlas-outline.png";

        /// <summary>lilToon's own picture of polished metal, which the metal parts are shown through.</summary>
        public const string MatCapPath = "Packages/jp.lilxyzw.liltoon/Texture/matcap_metal_realistic.png";

        /// <summary>The toon shader with an outline pass.</summary>
        private const string OutlineShader = ToonMaterial.OutlineShaderName;

        /// <summary>In this package's Shaders folder: the shared toon shader's transparent passes with its outline.</summary>
        private const string TransparentOutlineShader = "Hidden/Wirenook/lilToonTransparentOutline";

        /// <summary>
        /// The tile whose faces become a little error screen while the
        /// wearer is away (the shader's <see cref="ToonMaterial.Screen"/>):
        /// the eyes.
        /// </summary>
        public const string ScreenTile = "face.eyes";

        /// <summary>Where the generated material for a Blender material name lives.</summary>
        public static string PathFor(string blenderMaterialName)
        {
            return CassFancy.Owns(blenderMaterialName) ? CassFancy.PathFor(blenderMaterialName) : Folder + "/" + blenderMaterialName + ".mat";
        }

        public static Material Body => AssetDatabase.LoadAssetAtPath<Material>(PathFor("cass"));

        /// <summary>
        /// What the materials of Cor's hair, ears and tail are called: one for
        /// each sheet blender/scripts/make_hair_sheets.py lays out
        /// (Textures/cass-hair-sheets.json), each drawn from the picture of
        /// its own name. A model brings the one it is painted for with its
        /// meshes (CassBuildPlugin.UseModel).
        /// </summary>
        public const string HairPrefix = "cass-hair-";

        /// <summary>The sheet every wardrobe without a sheet of its own is painted for.</summary>
        public const string BunnyHair = "cass-hair-bunny";

        /// <summary>
        /// What the name of the hair's fringe's material adds to its
        /// sheet's: the same sheet, drawn transparent, since the fringe
        /// fades out towards its tips (blender/scripts/kitbash/bunny.py,
        /// `fringe_material`). It would be a slot more, so a PC build draws
        /// the rest of the sheet with it as well
        /// (CassBuildPlugin.DrawHairWithFringe), and an Android or iOS build
        /// draws the fringe opaque (CassBuildPlugin.ShareOneSheet).
        /// </summary>
        public const string FringeSuffix = "-fringe";

        /// <summary>The sheet a hair material is drawn from: its own name, or for the fringe's the name of the hair it belongs to.</summary>
        public static string SheetOf(string hairMaterial)
        {
            return hairMaterial.EndsWith(FringeSuffix, System.StringComparison.Ordinal)
                ? hairMaterial.Substring(0, hairMaterial.Length - FringeSuffix.Length)
                : hairMaterial;
        }

        private const string HairSheets = CassSpec.Package + "/Textures/cass-hair-sheets.json";

        /// <summary>
        /// One material for a whole hair sheet, the fringe included: the
        /// fringe's, with the hair's outline. It is transparent only where
        /// the fringe's mask is not white, writes depth, and is drawn
        /// before the sky, so all the rest of the sheet looks as it does
        /// with the opaque one. How wide the outline is goes by the red of
        /// the vertex colours: the fringe has none.
        /// </summary>
        public static Material WithFringe(Material hair, Material fringe)
        {
            var shader = Shader.Find(TransparentOutlineShader);
            if (shader == null) throw new System.InvalidOperationException("The transparent shader with an outline (" + TransparentOutlineShader + ") is missing.");
            var both = new Material(fringe) { name = hair.name };
            Outline(both, (Texture2D)hair.mainTexture);
            both.shader = shader;
            both.SetFloat("_OutlineVertexR2Width", 1f);
            both.SetFloat("_OutlineDeleteMesh", 1f);
            return both;
        }

        /// <summary>The names of the hair's materials.</summary>
        public static System.Collections.Generic.List<string> HairMaterials()
        {
            return Newtonsoft.Json.Linq.JObject.Parse(System.IO.File.ReadAllText(HairSheets)).Properties().Select(sheet => sheet.Name).ToList();
        }

        /// <summary>
        /// The picture an Android or iOS build draws the whole figure with
        /// where its hair is on the sheet a hair material is named for: the
        /// atlas in its left half and that sheet in its right
        /// (blender/scripts/make_hair_sheets.py, CassBuildPlugin.ShareOneSheet).
        /// </summary>
        public static string MobileSheetPath(string hairMaterial)
        {
            return CassSpec.Package + "/Textures/cass-mobile-" + SheetOf(hairMaterial).Substring(HairPrefix.Length) + ".png";
        }

        /// <summary>Whether a material is one the avatar's tiles are switched on: the body's, or one of the hair's.</summary>
        public static bool HasTiles(Material material)
        {
            return material != null && (material == Body || material.name.StartsWith(HairPrefix, System.StringComparison.Ordinal));
        }

        /// <summary>
        /// What makes the avatar read as drawn rather than rendered, on top
        /// of the shared toon set-up. Each effect is kept gentle: these are
        /// the settings that turn ugly fastest when pushed.
        /// </summary>
        private static void Look(Material material, Texture2D atlas)
        {
            var normal = AssetDatabase.LoadAssetAtPath<Texture2D>(NormalPath);
            material.SetFloat("_UseBumpMap", normal != null ? 1f : 0f);
            if (normal != null)
            {
                material.SetTexture("_BumpMap", normal);
                // Each source's own strength is baked into the map (the face's is halved there).
                material.SetFloat("_BumpScale", 1f);
            }

            // Metal: a matcap, which is a picture of a lit ball looked up by which
            // way the surface faces the eye, so a flat brass colour gets a
            // highlight that moves as the wearer does. Multiplied into the
            // swatch's own colour, as lilToon's metal preset has it, and only
            // where the mask is white. Without either picture, nothing is metal.
            var metal = AssetDatabase.LoadAssetAtPath<Texture2D>(MetalPath);
            var matcap = AssetDatabase.LoadAssetAtPath<Texture2D>(MatCapPath);
            var polished = metal != null && matcap != null && material.HasProperty("_UseMatCap");
            if (material.HasProperty("_UseMatCap")) material.SetFloat("_UseMatCap", polished ? 1f : 0f);
            if (polished)
            {
                material.SetTexture("_MatCapTex", matcap);
                material.SetTexture("_MatCapBlendMask", metal);
                // The picture is dark, a tenth as bright as white on average, and is multiplied in:
                // at the preset's 1.5 brass came out olive. At this much, a surface facing the eye
                // is a little darker than its swatch and the glints are well over it.
                material.SetColor("_MatCapColor", new Color(4.5f, 4.5f, 4.5f, 1f));
                material.SetFloat("_MatCapBlend", 1f);
                material.SetFloat("_MatCapBlendMode", 3f);
                material.SetFloat("_MatCapEnableLighting", 1f);
                material.SetFloat("_MatCapMainStrength", 0f);
                material.SetFloat("_MatCapZRotCancel", 1f);
                material.SetFloat("_MatCapPerspective", 1f);
                material.SetFloat("_MatCapVRParallaxStrength", 1f);
            }

            // Cloth's wear: lilToon's second colour layer, read with the tile
            // coordinates (whose whole part is the tile and whose fraction is
            // the place on the wear), multiplied into the surface's colour as
            // far as the mask says. The picture is grey about a half, so
            // twice it is about one: as much lighter as darker.
            var wear = AssetDatabase.LoadAssetAtPath<Texture2D>(WearPath);
            var wearMask = AssetDatabase.LoadAssetAtPath<Texture2D>(WearMaskPath);
            var worn = wear != null && wearMask != null && material.HasProperty("_UseMain2ndTex");
            if (material.HasProperty("_UseMain2ndTex")) material.SetFloat("_UseMain2ndTex", worn ? 1f : 0f);
            if (worn)
            {
                material.SetTexture("_Main2ndTex", wear);
                material.SetTexture("_Main2ndBlendMask", wearMask);
                material.SetColor("_Color2nd", new Color(2f, 2f, 2f, 1f));
                material.SetFloat("_Main2ndTex_UVMode", ToonMaterial.TileUvChannel);
                material.SetFloat("_Main2ndTexBlendMode", 3f);
                material.SetFloat("_Main2ndTexAlphaMode", 0f);
                material.SetFloat("_Main2ndTexIsDecal", 0f);
                material.SetFloat("_Main2ndTexIsMSDF", 0f);
                material.SetFloat("_Main2ndEnableLighting", 1f);
            }

            // Softer and shorter shadow than the props': a face wants its
            // terminator away from the mouth and nose.
            material.SetFloat("_ShadowBorder", 0.42f);
            material.SetFloat("_ShadowBlur", 0.14f);
            material.SetFloat("_ShadowStrength", 0.85f);

            Outline(material, atlas);

            RimLight(material);

            // The face takes none of that (see ShadePath). Without the masks
            // everything is shaded alike, as before they existed.
            var shade = AssetDatabase.LoadAssetAtPath<Texture2D>(ShadePath);
            // 1 is lilToon's flat mask: black is shaded as a plane, not left unshaded.
            material.SetFloat("_ShadowMaskType", 1f);
            material.SetFloat("_ShadowFlatBorder", 1f);
            material.SetFloat("_ShadowFlatBlur", 1f);
            material.SetTexture("_ShadowStrengthMask", shade);
            material.SetTexture("_RimColorTex", shade);
            material.SetTexture("_RimShadeMask", shade);
            material.SetTexture("_OutlineWidthMask", AssetDatabase.LoadAssetAtPath<Texture2D>(OutlinePath));
            // An outline of no width is still drawn, and showed as a thin
            // line out from each corner of a frown, where the skin folds.
            // This leaves it out where the mask is black.
            material.SetFloat("_OutlineDeleteMesh", 1f);
        }

        /// <summary>
        /// An outline coloured from the surface it surrounds: its picture,
        /// darker and a little more saturated, never plain black.
        /// </summary>
        public static void Outline(Material material, Texture2D atlas)
        {
            var outline = Shader.Find(OutlineShader);
            if (outline == null) throw new System.InvalidOperationException("The outline shader (" + OutlineShader + ") is missing.");
            material.shader = outline;
            material.SetFloat("_UseOutline", 1f);
            material.SetTexture("_OutlineTex", atlas);
            material.SetColor("_OutlineColor", Color.white);
            // Hue shift, saturation, value, gamma applied to the outline texture.
            material.SetVector("_OutlineTexHSVG", new Vector4(0f, 1.25f, 0.5f, 1f));
            material.SetFloat("_OutlineWidth", 0.07f);
            // Keeps the line from swelling when seen up close.
            material.SetFloat("_OutlineFixWidth", 0.6f);
            material.SetFloat("_OutlineEnableLighting", 1f);
            material.SetFloat("_OutlineVertexR2Width", 0f);
        }

        /// <summary>
        /// A thin, soft light on edges that face away from the viewer, and
        /// a matching soft darkening just inside them.
        /// </summary>
        public static void RimLight(Material material)
        {
            material.SetFloat("_UseRim", 1f);
            material.SetColor("_RimColor", new Color(1f, 0.97f, 0.92f, 0.22f));
            material.SetFloat("_RimBorder", 0.55f);
            material.SetFloat("_RimBlur", 0.45f);
            material.SetFloat("_RimFresnelPower", 4f);
            material.SetFloat("_RimEnableLighting", 1f);
            material.SetFloat("_RimShadowMask", 0.5f);
            material.SetFloat("_RimBackfaceMask", 1f);
            material.SetFloat("_UseRimShade", 1f);
            material.SetColor("_RimShadeColor", new Color(0.72f, 0.62f, 0.72f, 0.3f));
            material.SetFloat("_RimShadeBorder", 0.5f);
            material.SetFloat("_RimShadeBlur", 0.7f);
            material.SetFloat("_RimShadeFresnelPower", 2f);
            EditorUtility.SetDirty(material);
        }

        public static void Rebuild()
        {
            var atlas = AssetDatabase.LoadAssetAtPath<Texture2D>(AtlasPath);
            if (atlas == null)
                throw new System.IO.FileNotFoundException("Build the model first (scripts/blender-build.sh bakes the atlas): " + AtlasPath);

            var material = AssetFolders.LoadOrCreate(PathFor("cass"), () => new Material(Shader.Find(ToonMaterial.ShaderName)));
            // Double-sided: hair strands, the hat's brim and the open ends of
            // garments are single sheets that are seen from both sides.
            // Configure also makes the surface and its outline mark the
            // stencil (ToonMaterial.AvatarStencil), which is how the mosaic
            // censor knows the avatar from the room behind it.
            // The mask is optional: without it nothing glows, as before it existed.
            ToonMaterial.Configure(material, atlas, AssetDatabase.LoadAssetAtPath<Texture2D>(EmissionPath), doubleSided: true);
            Look(material, atlas);

            // Bake the resting look into the asset, so the avatar is dressed in
            // the editor and on the first frame, before any animator has run.
            var layout = CassSpec.Tiles();
            var shown = layout.Resolve();
            foreach (var tile in layout.Tiles)
                ToonMaterial.SetTileShown(material, tile.Column, tile.Row, shown[tile.Id]);

            // The eyes are the screen the away feature draws on; where on each
            // eye its picture goes is written into the model as it is imported
            // (CassModelImporter).
            var screen = layout.Get(ScreenTile);
            material.SetFloat(ToonMaterial.ScreenTile, screen.Column + ToonMaterial.TileColumns * screen.Row);
            material.SetFloat(ToonMaterial.Screen, 0f);
            material.SetFloat(ToonMaterial.Glitch, 0f);
            EditorUtility.SetDirty(material);
            AssetDatabase.SaveAssetIfDirty(material);

            foreach (var sheet in HairMaterials()) RebuildHair(sheet, layout, shown);
        }

        /// <summary>
        /// A material of Cor's hair, ears and tail: their own picture, with
        /// what every surface of the avatar has (tiles that can be hidden,
        /// the stencil mark, the shared shading and an outline), and none of
        /// the atlas's masks, which are laid out for other coordinates.
        /// Their shadow is painted into the picture.
        /// </summary>
        private static void RebuildHair(string name, Wirenook.Cass.Core.TileLayout layout, System.Collections.Generic.IReadOnlyDictionary<string, bool> shown)
        {
            var picturePath = CassSpec.Package + "/Textures/" + name + ".png";
            if (!(AssetImporter.GetAtPath(picturePath) is TextureImporter importer))
                throw new System.IO.FileNotFoundException("The hair's picture is missing; run blender/scripts/make_hair_sheets.py.", picturePath);
            // Painted at 4096 and shown at that on PC; VRChat refuses pictures that cannot be streamed.
            var changed = !importer.streamingMipmaps || importer.maxTextureSize != 4096;
            importer.streamingMipmaps = true;
            importer.maxTextureSize = 4096;
            foreach (var platform in new[] { "Android", "iPhone" })
            {
                var settings = importer.GetPlatformTextureSettings(platform);
                if (settings.overridden && settings.maxTextureSize == 2048) continue;
                settings.overridden = true;
                settings.maxTextureSize = 2048;
                importer.SetPlatformTextureSettings(settings);
                changed = true;
            }
            if (changed) importer.SaveAndReimport();
            // The mobile sheet is two 2048 pictures side by side, and is to stay that.
            if (AssetImporter.GetAtPath(MobileSheetPath(name)) is TextureImporter both)
            {
                var resized = !both.streamingMipmaps || both.maxTextureSize != 4096;
                both.streamingMipmaps = true;
                both.maxTextureSize = 4096;
                foreach (var platform in new[] { "Android", "iPhone" })
                {
                    var settings = both.GetPlatformTextureSettings(platform);
                    if (settings.overridden && settings.maxTextureSize == 4096) continue;
                    settings.overridden = true;
                    settings.maxTextureSize = 4096;
                    both.SetPlatformTextureSettings(settings);
                    resized = true;
                }
                if (resized) both.SaveAndReimport();
            }
            else
            {
                throw new System.IO.FileNotFoundException("The mobile sheet is missing; run blender/scripts/make_hair_sheets.py.", MobileSheetPath(name));
            }

            var picture = AssetDatabase.LoadAssetAtPath<Texture2D>(picturePath);
            if (picture == null) return;
            var material = AssetFolders.LoadOrCreate(PathFor(name), () => new Material(Shader.Find(ToonMaterial.ShaderName)));
            ToonMaterial.Configure(material, picture, null, doubleSided: true);
            Outline(material, picture);
            RimLight(material);
            foreach (var tile in layout.Tiles)
                ToonMaterial.SetTileShown(material, tile.Column, tile.Row, shown[tile.Id]);
            material.SetFloat(ToonMaterial.Screen, 0f);
            material.SetFloat(ToonMaterial.Glitch, 0f);
            EditorUtility.SetDirty(material);
            AssetDatabase.SaveAssetIfDirty(material);
            RebuildFringe(name, picture, layout, shown);
        }

        /// <summary>
        /// The fringe's material: the hair's, drawn transparent as far as a
        /// mask laid out like the sheet says (make_hair_sheets.py). The mask
        /// is a picture of its own because an alpha channel in the sheet
        /// would double what 4096 pixels square take in memory. The fringe
        /// writes depth, so the strand in front hides the one behind it and
        /// what shows through is the face. It has no outline pass (the
        /// fringe's lines are painted), which would show through it too.
        /// </summary>
        private static void RebuildFringe(string sheet, Texture2D picture, Wirenook.Cass.Core.TileLayout layout, System.Collections.Generic.IReadOnlyDictionary<string, bool> shown)
        {
            var name = sheet + FringeSuffix;
            var maskPath = CassSpec.Package + "/Textures/" + name + ".png";
            if (!(AssetImporter.GetAtPath(maskPath) is TextureImporter importer))
                throw new System.IO.FileNotFoundException("The fringe's mask is missing; run blender/scripts/make_hair_sheets.py.", maskPath);
            if (importer.sRGBTexture || !importer.streamingMipmaps || importer.maxTextureSize != 1024)
            {
                importer.sRGBTexture = false;
                importer.streamingMipmaps = true;
                importer.maxTextureSize = 1024;
                importer.SaveAndReimport();
            }

            var transparent = Shader.Find(ToonMaterial.TransparentShaderName);
            if (transparent == null) throw new System.InvalidOperationException("The transparent shader (" + ToonMaterial.TransparentShaderName + ") is missing.");
            var material = AssetFolders.LoadOrCreate(PathFor(name), () => new Material(transparent));
            ToonMaterial.Configure(material, picture, null, doubleSided: true);
            RimLight(material);
            material.shader = transparent;
            // One, not SrcAlpha: lilToon has multiplied the colour by the alpha already.
            material.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.One);
            material.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            material.SetFloat("_ZWrite", 1f);
            material.SetFloat("_Cutoff", 0.001f);
            // 1 is lilToon's "replace": the mask is the alpha.
            material.SetFloat("_AlphaMaskMode", 1f);
            material.SetFloat("_AlphaMaskScale", 1f);
            material.SetFloat("_AlphaMaskValue", 0f);
            material.SetTexture("_AlphaMask", AssetDatabase.LoadAssetAtPath<Texture2D>(maskPath));
            foreach (var tile in layout.Tiles)
                ToonMaterial.SetTileShown(material, tile.Column, tile.Row, shown[tile.Id]);
            material.SetFloat(ToonMaterial.Screen, 0f);
            material.SetFloat(ToonMaterial.Glitch, 0f);
            EditorUtility.SetDirty(material);
            AssetDatabase.SaveAssetIfDirty(material);
        }
    }
}
