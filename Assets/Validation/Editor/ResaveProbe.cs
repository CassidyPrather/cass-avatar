using System.IO;
using UnityEditor;
using UnityEngine;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Has Unity save an asset again as it is, and says whether the file
    /// changed: for checking that a generated file is already in the form
    /// Unity would write it in, so that touching it in the editor leaves
    /// nothing for version control.
    /// </summary>
    public static class ResaveProbe
    {
        /// <returns>"unchanged", or how many bytes the file was and is.</returns>
        public static string Run(string path)
        {
            var before = File.ReadAllText(path);
            var asset = AssetDatabase.LoadMainAssetAtPath(path);
            if (asset == null) return "no asset at " + path;
            foreach (var part in AssetDatabase.LoadAllAssetsAtPath(path))
                if (part != null) EditorUtility.SetDirty(part);
            AssetDatabase.SaveAssets();
            var after = File.ReadAllText(path);
            return before == after ? "unchanged" : "changed: " + before.Length + " bytes, now " + after.Length;
        }
    }
}
