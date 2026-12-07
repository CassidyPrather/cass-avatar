using System.Linq;
using System.Text;
using nadena.dev.ndmf;
using UnityEngine;
using VRC.SDK3.Dynamics.Constraint.Components;
using VRC.SDK3.Dynamics.Contact.Components;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Where the stepladder's measuring points have landed on a built
    /// variant: each relative to the bone it rides, in the avatar's own
    /// axes. The thigh arms should be down and forward of their joints by
    /// the same amount, and the seat straight below the hips.
    /// </summary>
    public static class LadderProbe
    {
        public static string Run(string slug)
        {
            CassBuild.Measure(slug, out var built);
            try
            {
                var text = new StringBuilder();
                var root = built.transform;
                var animator = built.GetComponent<Animator>();
                foreach (var name in new[] { "Left Thigh", "Right Thigh", "Hips", "Left Foot", "Right Foot" })
                {
                    var point = root.GetComponentsInChildren<Transform>(true).FirstOrDefault(transform => transform.name == name && transform.GetComponent<VRCContactSender>() != null)
                                ?? root.GetComponentsInChildren<Transform>(true).FirstOrDefault(transform => transform.name == name && transform.childCount > 0 && transform.GetChild(0).name == "Seat");
                    if (point == null)
                    {
                        text.AppendLine(name + ": not found");
                        continue;
                    }

                    text.AppendLine(name + ": under " + point.parent.name + ", " + root.InverseTransformVector(point.position - point.parent.position).ToString("0.000") +
                                    " from it, turned " + (Quaternion.Inverse(root.rotation) * point.rotation).eulerAngles.ToString("0.#") + " from the avatar");
                    foreach (Transform child in point)
                        text.AppendLine("  " + child.name + ": " + root.InverseTransformVector(child.position - point.position).ToString("0.000") + " from it in the avatar's axes");
                }

                var hips = animator.GetBoneTransform(HumanBodyBones.Hips);
                foreach (var sole in root.GetComponentsInChildren<VRCPositionConstraint>(true).Where(constraint => constraint.name.Contains("Sole") || constraint.name == "Low"))
                {
                    text.AppendLine(sole.name + ": " + sole.Sources.Count + " sources, axes " + sole.AffectsPositionX + sole.AffectsPositionY + sole.AffectsPositionZ);
                    for (var index = 0; index < sole.Sources.Count; index++)
                    {
                        var source = sole.Sources[index].SourceTransform;
                        text.AppendLine("  " + sole.Sources[index].Weight + " x " + (source == null ? "nothing" : source.name + " under " + source.parent.name + ", " +
                            root.InverseTransformVector(source.position - hips.position).ToString("0.000") + " from the hip bone, " +
                            root.InverseTransformPoint(source.position).ToString("0.000") + " in the avatar"));
                    }
                }

                text.AppendLine("upper leg to knee, left: " + root.InverseTransformVector(
                    animator.GetBoneTransform(HumanBodyBones.LeftLowerLeg).position - animator.GetBoneTransform(HumanBodyBones.LeftUpperLeg).position).ToString("0.000"));
                text.AppendLine("hips at " + root.InverseTransformPoint(animator.GetBoneTransform(HumanBodyBones.Hips).position).ToString("0.000") +
                                ", ankle at " + root.InverseTransformPoint(animator.GetBoneTransform(HumanBodyBones.LeftFoot).position).ToString("0.000"));
                text.AppendLine("contacts on the ladder's points: " + root.GetComponentsInChildren<VRCContactReceiver>(true).Count(receiver => receiver.parameter.StartsWith("WN/Ladder")) +
                                " receivers; position constraints on the avatar: " + root.GetComponentsInChildren<VRCPositionConstraint>(true).Length);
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
