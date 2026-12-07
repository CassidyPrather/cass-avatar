using System.IO;
using System.Linq;
using System.Text;
using UnityEngine;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// The cut-out a thumbnail would carry, for each of several looks from
    /// Spec/thumbnails.json on one build of a variant, so looks can be tried
    /// side by side without composing or sending anything.
    /// </summary>
    public static class LookPreview
    {
        public const string Folder = "dist/thumbnail/looks";

        /// <returns>The props a look can take out on this variant, and the FX layers it can ask a state of.</returns>
        public static string Offers(string slug)
        {
            CassBuild.Measure(slug, out var built);
            try
            {
                return string.Join(", ", CassPreview.Toggles(built).Select(toggle => toggle.Name));
            }
            finally
            {
                Object.DestroyImmediate(built);
                nadena.dev.ndmf.AvatarProcessor.CleanTemporaryAssets();
            }
        }

        /// <param name="slug">The variant to build.</param>
        /// <param name="looks">Look names separated by commas; empty is every look in the spec.</param>
        /// <returns>The pictures' paths, one to a line.</returns>
        public static string Render(string slug, string looks)
        {
            var names = string.IsNullOrWhiteSpace(looks) ? CassLook.Names() : looks.Split(',').Select(name => name.Trim()).ToList();
            CassBuild.Measure(slug, out var built);
            var text = new StringBuilder();
            try
            {
                foreach (var name in names)
                {
                    // Each look on a copy of its own: a pose leaves behind whatever the next one does not mention.
                    var copy = Object.Instantiate(built);
                    copy.hideFlags = HideFlags.HideAndDontSave;
                    try
                    {
                        text.AppendLine(Path.GetFullPath(CassThumbnail.RenderCutout(copy, Path.Combine(Folder, slug, name + ".png"), CassLook.Named(name))));
                    }
                    finally
                    {
                        Object.DestroyImmediate(copy);
                    }
                }
            }
            finally
            {
                Object.DestroyImmediate(built);
                nadena.dev.ndmf.AvatarProcessor.CleanTemporaryAssets();
            }

            return text.ToString();
        }
    }
}
