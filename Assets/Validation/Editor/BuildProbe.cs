using System.Threading.Tasks;
using UnityEditor;
using UnityEngine;
using VRC.SDK3A.Editor;
using VRC.SDKBase.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Builds a variant's bundle the way an upload does (the SDK's own
    /// build, with every build-time step such as lilToon's shader
    /// optimisation), and uploads nothing. For finding out what a build
    /// reports without sending anything to VRChat. Needs the SDK's control
    /// panel open; returns the bundle's path.
    /// </summary>
    public static class BuildProbe
    {
        public static async Task<string> Build(string slug)
        {
            if (!VRCSdkControlPanel.TryGetBuilder<IVRCSdkAvatarBuilderApi>(out var api))
                return "the VRChat SDK's control panel is not open";
            var was = nadena.dev.ndmf.ui.ErrorReportWindow.DISABLE_WINDOW;
            nadena.dev.ndmf.ui.ErrorReportWindow.DISABLE_WINDOW = true;
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(Wirenook.Cass.Editor.CassBuild.LoadVariant(slug));
            try
            {
                return await api.Build(instance);
            }
            finally
            {
                Object.DestroyImmediate(instance);
                nadena.dev.ndmf.ui.ErrorReportWindow.DISABLE_WINDOW = was;
            }
        }
    }
}
