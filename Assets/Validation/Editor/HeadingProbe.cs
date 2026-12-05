using System.Linq;
using System.Text;
using nadena.dev.ndmf;
using UnityEditor.Animations;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using Wirenook.Cass.Editor;
using Wirenook.WorldSync.Core;
using Wirenook.WorldSync.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Places one slot of a stage's bus through a built variant's FX
    /// controller, as the bus's own check does through the kit's, and
    /// reports the heading it is set down with. For telling whether the
    /// build (Modular Avatar, Avatar Optimizer) has left the heading
    /// intact. Contacts and drivers are stood in for as in
    /// <see cref="AnchorBusCheck.Client"/>; constraints do not run.
    /// </summary>
    public static class HeadingProbe
    {
        /// <returns>For each heading tried: the parameters along the way and the way the slot faces after.</returns>
        public static string Run(string slug, string bus, string place, string slot)
        {
            var index = int.Parse(slot);
            CassBuild.Measure(slug, out var built);
            try
            {
                var fx = built.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers
                    .First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX)
                    .animatorController as AnimatorController;
                var types = fx.parameters.ToDictionary(parameter => parameter.name, parameter => parameter.type);
                var text = new StringBuilder();
                text.AppendLine("IsLocal is " + (types.TryGetValue("IsLocal", out var isLocal) ? isLocal.ToString() : "absent") +
                                ", " + place + " is " + (types.TryGetValue(place, out var placeType) ? placeType.ToString() : "absent"));
                var grid = new WorldGrid(512f);
                foreach (var yaw in new[] { 0f, 60f, 123f, -100f, 170f })
                {
                    using (var wearer = new AnchorBusCheck.Client(built, fx, bus, true, false))
                    {
                        wearer.Cursor = new Vector3(3.2f, 1.5f, -7.8f);
                        wearer.CursorYaw = yaw;
                        wearer.Run(0.5f, grid);
                        var x = wearer.Animator.GetFloat(bus + "/Yaw_SenderLocalPositionX");
                        var z = wearer.Animator.GetFloat(bus + "/Yaw_SenderLocalPositionZ");
                        wearer.Animator.SetInteger(place, index);
                        wearer.Run(0.2f, grid);
                        wearer.Animator.SetInteger(place, 0);
                        wearer.Run(2f * AnchorBus.SettleSeconds + 0.6f, grid);
                        text.AppendLine("yaw " + yaw + ": reading " + x.ToString("0.###") + ", " + z.ToString("0.###") +
                                        " cursor heading " + wearer.Animator.GetFloat(bus + "/CursorTurn").ToString("0.###") +
                                        " slot heading " + wearer.Animator.GetFloat(bus + "/" + index + "/Turn").ToString("0.###") +
                                        " placed " + wearer.Animator.GetBool(bus + "/" + index + "/Set") +
                                        " faces " + wearer.Pose(index).localEulerAngles.y.ToString("0.#") +
                                        " at " + wearer.Pose(index).position.ToString("0.##"));
                    }
                }

                return text.ToString();
            }
            finally
            {
                Object.DestroyImmediate(built);
                AvatarProcessor.CleanTemporaryAssets();
            }
        }
    }
}
