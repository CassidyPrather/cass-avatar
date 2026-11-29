using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using nadena.dev.ndmf;
using Newtonsoft.Json;
using UnityEditor;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;
using Wirenook.Assets;
using Wirenook.Assets.Editor;
using Debug = UnityEngine.Debug;
using Object = UnityEngine.Object;

namespace Wirenook.Cass.Editor
{
    /// <summary>
    /// What every public variant has and how its menu is laid out, for whoever shows the avatars
    /// side by side (the wirenook.net world's feature table and tutorial boards). For each public
    /// variant it builds the PC avatar the way an upload would, reads the features it carries
    /// (and which of them its Android and iOS builds leave out) and walks its expressions menu,
    /// saving every menu icon as a picture. tools/thumbnail/features.py then turns the features
    /// into docs/features.json, with the thumbnails' rules for which icons are worth showing.
    ///
    ///     python scripts/unity-bridge.py invoke Wirenook.Cass.Editor.CassFeatures.Write
    /// </summary>
    public static class CassFeatures
    {
        public const string RawFile = "dist/features/raw.json";
        public const string MenusFile = "docs/menus.json";
        public const string IconFolder = "dist/features/icons";

        [Serializable]
        private sealed class Raw
        {
            public string slug;
            public List<string> platforms = new List<string>();
            public List<RawFeature> features = new List<RawFeature>();
        }

        [Serializable]
        private sealed class RawFeature
        {
            public string id;
            public string label;
            public string icon;
            public string summaryIcon;

            /// <summary>Left out of the variant's Android and iOS builds (or the variant is built for PC alone).</summary>
            public bool pcOnly;
        }

        [Serializable]
        private sealed class MenuEntry
        {
            public string name;
            public string type;
            public string icon;
            public List<MenuEntry> entries;
        }

        [Serializable]
        private sealed class MenuDump
        {
            public string slug;
            public List<MenuEntry> menu = new List<MenuEntry>();
        }

        public static string Write()
        {
            if (WirenookPlatform.IsMobile)
                throw new InvalidOperationException("the features are read from the PC build; switch the editor to PC first");

            var raws = new List<Raw>();
            var menus = new List<MenuDump>();
            var icons = new Dictionary<string, Texture2D>();
            foreach (Variant variant in CassSpec.Variants().Variants)
            {
                // Public ones only: a base never goes up, an unreleased one is private, and so is one
                // carrying bought assets.
                if (variant.Base || variant.Unreleased || variant.Local.Count > 0) continue;

                GameObject copy = Object.Instantiate(CassBuild.LoadVariant(variant.Slug));
                copy.name = variant.Slug;
                try
                {
                    bool pcAlone = variant.Platforms.All(platform => platform == Platform.Pc);
                    var raw = new Raw { slug = variant.Slug, platforms = variant.Platforms.Select(WirenookPlatform.Name).ToList() };
                    foreach (WirenookFeature feature in copy.GetComponentsInChildren<WirenookFeature>(true))
                    {
                        if (raw.features.Any(known => known.id == feature.id)) continue;
                        raw.features.Add(new RawFeature
                        {
                            id = feature.id,
                            label = feature.label,
                            icon = feature.icon != null ? feature.icon.name : "",
                            summaryIcon = feature.summaryIcon != null ? feature.summaryIcon.name : feature.icon != null ? feature.icon.name : "",
                            pcOnly = pcAlone || feature.GetComponentInParent<WirenookPcOnly>(true) != null,
                        });
                    }
                    raws.Add(raw);

                    AvatarProcessor.ProcessAvatar(copy);
                    var descriptor = copy.GetComponent<VRCAvatarDescriptor>();
                    var dump = new MenuDump { slug = variant.Slug };
                    if (descriptor != null && descriptor.expressionsMenu != null)
                        dump.menu = Walk(descriptor.expressionsMenu, icons, new HashSet<VRCExpressionsMenu>());
                    menus.Add(dump);
                }
                finally
                {
                    Object.DestroyImmediate(copy);
                    AvatarProcessor.CleanTemporaryAssets();
                }
            }

            Directory.CreateDirectory(Path.GetDirectoryName(RawFile));
            File.WriteAllText(RawFile, JsonConvert.SerializeObject(raws, Formatting.Indented) + "\n");
            File.WriteAllText(MenusFile, JsonConvert.SerializeObject(menus, Formatting.Indented) + "\n");
            SaveIcons(icons);

            string script = Path.GetFullPath("tools/thumbnail/features.py");
            var process = Process.Start(new ProcessStartInfo
            {
                FileName = "python",
                Arguments = "\"" + script + "\"",
                WorkingDirectory = Path.GetFullPath("."),
                UseShellExecute = false,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                CreateNoWindow = true,
            });
            string output = process.StandardOutput.ReadToEnd();
            string errors = process.StandardError.ReadToEnd();
            process.WaitForExit();
            if (process.ExitCode != 0) throw new InvalidOperationException("tools/thumbnail/features.py failed:\n" + errors);

            string said = $"features: {raws.Count} public variants, {icons.Count} menu icons; {MenusFile}; " + output.Trim();
            Debug.Log("[cass] " + said);
            return said;
        }

        private static List<MenuEntry> Walk(VRCExpressionsMenu menu, Dictionary<string, Texture2D> icons, HashSet<VRCExpressionsMenu> seen)
        {
            var entries = new List<MenuEntry>();
            if (menu == null || !seen.Add(menu)) return entries;
            foreach (VRCExpressionsMenu.Control control in menu.controls)
            {
                string icon = "";
                if (control.icon != null)
                {
                    icon = Slug(control.icon.name);
                    if (!icons.ContainsKey(icon)) icons[icon] = control.icon;
                }

                entries.Add(new MenuEntry
                {
                    name = control.name,
                    type = control.type.ToString(),
                    icon = icon,
                    entries = control.type == VRCExpressionsMenu.Control.ControlType.SubMenu ? Walk(control.subMenu, icons, seen) : null,
                });
            }

            seen.Remove(menu);
            return entries;
        }

        private static string Slug(string name)
        {
            var chars = name.ToLowerInvariant().Select(c => char.IsLetterOrDigit(c) ? c : '-').ToArray();
            return string.Join("-", new string(chars).Split(new[] { '-' }, StringSplitOptions.RemoveEmptyEntries));
        }

        /// <summary>Each icon as a PNG, read through the GPU: an imported texture need not be readable.</summary>
        private static void SaveIcons(Dictionary<string, Texture2D> icons)
        {
            Directory.CreateDirectory(IconFolder);
            foreach (KeyValuePair<string, Texture2D> icon in icons)
            {
                const int size = 128;
                RenderTexture target = RenderTexture.GetTemporary(size, size, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
                RenderTexture previous = RenderTexture.active;
                try
                {
                    Graphics.Blit(icon.Value, target);
                    RenderTexture.active = target;
                    var read = new Texture2D(size, size, TextureFormat.RGBA32, false);
                    read.ReadPixels(new Rect(0, 0, size, size), 0, 0);
                    read.Apply();
                    File.WriteAllBytes(Path.Combine(IconFolder, icon.Key + ".png"), read.EncodeToPNG());
                    Object.DestroyImmediate(read);
                }
                finally
                {
                    RenderTexture.active = previous;
                    RenderTexture.ReleaseTemporary(target);
                }
            }
        }
    }
}
