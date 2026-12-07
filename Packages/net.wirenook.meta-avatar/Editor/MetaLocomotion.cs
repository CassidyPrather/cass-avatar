using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using UnityEditor;
using UnityEngine;
using Wirenook.Locomotion.Editor;

namespace Wirenook.Meta.Editor
{
    /// <summary>
    /// How the figure moves: as VRChat moves any avatar, and, with flight
    /// switched on, flying. The Base controller is VRChat's default one
    /// with a state for flying added and its shapes baked on this
    /// skeleton (net.wirenook.locomotion's FlightLocomotion). The robe has
    /// no legs in it and follows the leg bones, so a flier's trailing legs
    /// are the robe streaming behind it.
    /// </summary>
    public static class MetaLocomotion
    {
        public const string Folder = MetaBuild.Package + "/Generated/Locomotion";
        public const string PrefabPath = MetaBuild.Package + "/Prefabs/Meta Locomotion.prefab";

        /// <summary>What the controller was last baked from; see <see cref="RebuildIfStale"/>.</summary>
        private const string StampPath = Folder + "/baked-from.txt";

        [MenuItem("Tools/Wirenook/Meta/Rebuild Locomotion")]
        private static void RebuildMenu() => Debug.Log(Rebuild());

        /// <summary>
        /// Bakes only when something the bake is made from has changed:
        /// the model, this file, or the package that bakes. A bake that
        /// changes nothing would still write every key out under new ids.
        /// </summary>
        public static string RebuildIfStale()
        {
            string stamp = Stamp();
            bool current = File.Exists(StampPath) && File.ReadAllText(StampPath).Trim() == stamp &&
                           File.Exists(Folder + "/" + FlightLocomotion.BaseFile) && File.Exists(PrefabPath);
            if (current) return "The figure's locomotion is up to date.";
            string report = Rebuild();
            File.WriteAllText(StampPath, stamp + "\n");
            AssetDatabase.ImportAsset(StampPath);
            return report;
        }

        public static string Rebuild()
        {
            return FlightLocomotion.Build(new FlightLocomotionOptions
            {
                RigPath = MetaBuild.ModelPath,
                Folder = Folder,
                PrefabPath = PrefabPath,
                Id = "meta-locomotion",
                Label = "Flying",
            });
        }

        private static string Stamp()
        {
            string locomotion = UnityEditor.PackageManager.PackageInfo.FindForAssetPath("Packages/net.wirenook.locomotion").resolvedPath;
            var sources = new[] { MetaBuild.Package + "/Editor/MetaLocomotion.cs", MetaBuild.ModelPath + ".meta" }
                .Concat(Directory.GetFiles(locomotion, "*.cs", SearchOption.AllDirectories).OrderBy(path => path, System.StringComparer.Ordinal));
            using var hash = SHA1.Create();
            using var all = new MemoryStream();
            foreach (string source in sources)
            {
                // Without carriage returns, so that a checkout's line endings do not make it stale.
                var text = Encoding.UTF8.GetBytes(File.ReadAllText(source).Replace("\r", ""));
                all.Write(text, 0, text.Length);
            }

            var model = File.ReadAllBytes(MetaBuild.ModelPath);
            all.Write(model, 0, model.Length);
            return string.Concat(hash.ComputeHash(all.ToArray()).Select(part => part.ToString("x2")));
        }
    }
}
