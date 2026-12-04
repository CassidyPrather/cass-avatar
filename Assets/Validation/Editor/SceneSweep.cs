using System.Linq;
using System.Text;
using UnityEditor.SceneManagement;
using UnityEngine.SceneManagement;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// For an open scene that a probe has left something in: lists its root
    /// objects, and takes out those with a given name and saves it. The
    /// scene file cannot be put back from git while the editor has it open
    /// (Unity stops and asks about it), so this is how it is put right.
    /// </summary>
    public static class SceneSweep
    {
        /// <returns>The active scene's root objects, one to a line, with their hide flags.</returns>
        public static string List()
        {
            var scene = SceneManager.GetActiveScene();
            var text = new StringBuilder(scene.path + "\n");
            foreach (var root in scene.GetRootGameObjects()) text.AppendLine(root.name + "  " + root.hideFlags);
            return text.ToString();
        }

        /// <returns>How many root objects named <paramref name="name"/> were taken out before the scene was saved.</returns>
        public static string Remove(string name)
        {
            var scene = SceneManager.GetActiveScene();
            var found = scene.GetRootGameObjects().Where(root => root.name == name).ToList();
            foreach (var root in found) UnityEngine.Object.DestroyImmediate(root);
            if (found.Count > 0)
            {
                EditorSceneManager.MarkSceneDirty(scene);
                EditorSceneManager.SaveScene(scene);
            }

            return found.Count + " removed from " + scene.path;
        }
    }
}
