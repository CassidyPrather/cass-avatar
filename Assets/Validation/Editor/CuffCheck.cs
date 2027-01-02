using System;
using System.Linq;
using System.Reflection;
using System.Text;
using Unity.Jobs;
using UnityEngine;
using VRC.Dynamics;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Bends and turns the left hand of a built variant and lets VRChat's own
    /// constraint solver lean its cuff, in the editor and without play mode.
    /// blender/scripts/cuffs.py judges what the lean does to the sleeve, but
    /// works the lean out for itself; this says whether the constraint gives
    /// the same one (CassPrefabs.ConfigureTilt).
    /// </summary>
    public static class CuffCheck
    {
        /// <returns>For each pose, how far the cuff leans, how far it turns about its length and how far that is from what was meant.</returns>
        public static string Run(string slug)
        {
            CassBuild.Measure(slug, out var built);
            // Not public, and there is no other way to run constraints without play mode.
            const BindingFlags any = BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic;
            var manager = typeof(VRCConstraintBase).Assembly.GetType("VRC.Dynamics.VRCConstraintManager", true);
            void Call(string name, params object[] arguments) => manager.GetMethod(name, any).Invoke(null, arguments);
            var allowed = manager.GetField("_canExecuteConstraintJobsInEditMode", any);
            var before = allowed.GetValue(null);
            var report = new StringBuilder();
            try
            {
                allowed.SetValue(null, true);
                var tilt = CassSpec.Skeleton().TiltBones().First();
                Transform Bone(string name) => built.GetComponentsInChildren<Transform>(true).First(bone => bone.name == name);
                var cuff = Bone(tilt.Name);
                var source = Bone(tilt.TiltSource);
                var hand = Bone("Hand.L");
                var arm = cuff.parent;
                var constraint = cuff.GetComponent<VRCConstraintBase>();
                var constraints = built.GetComponentsInChildren<VRCConstraintBase>(true);
                Call("Initialize");
                foreach (var each in constraints)
                {
                    each.ActivateConstraint();
                    Call("RegisterConstraint", each);
                }

                Call("Sdk_ManuallyRefreshGroups", new object[] { constraints });
                // The player loop runs them in three stages, which there is none to do here.
                var stages = Enum.GetValues(manager.Assembly.GetType("VRC.Dynamics.VRCConstraintPlayerLoopStage", true)).Cast<object>().Where(stage => Convert.ToInt32(stage) != 0).ToList();

                var handRest = hand.localRotation;
                var cuffRest = Quaternion.Inverse(arm.rotation) * cuff.rotation;
                var mark = arm.InverseTransformPoint(source.position);
                var at = arm.InverseTransformPoint(cuff.position);
                var ahead = (mark - at).normalized;
                var forward = arm.InverseTransformDirection(built.transform.forward);
                var along = hand.parent.InverseTransformDirection(source.position - hand.position).normalized;
                var side = hand.parent.InverseTransformDirection(built.transform.forward);
                var worst = 0f;
                foreach (var (bend, aside, turn) in new[] { (0f, 0f, 0f), (45f, 0f, 0f), (80f, 0f, 0f), (-80f, 0f, 0f), (0f, 35f, 0f), (0f, 0f, 170f), (80f, 0f, 75f), (-80f, 0f, -75f) })
                {
                    var delta = Quaternion.AngleAxis(aside, Vector3.Cross(along, side)) * Quaternion.AngleAxis(bend, side) * Quaternion.AngleAxis(turn, along);
                    hand.localRotation = delta * handRest;
                    // Twice, since a solver that works from the last frame would need to settle.
                    for (var pass = 0; pass < 2; pass++)
                    {
                        Call("UpdateConstraints");
                        foreach (var stage in stages)
                            ((JobHandle)manager.GetMethod("ScheduleExecutionJobs", any).Invoke(null, new object[] { stage, true, default(JobHandle) })).Complete();
                        Call("PostUpdateConstraints");
                    }

                    var aimed = (Vector3.Lerp(mark, arm.InverseTransformPoint(source.position), tilt.TiltWeight) - at).normalized;
                    var meant = Quaternion.LookRotation(aimed, forward) * Quaternion.Inverse(Quaternion.LookRotation(ahead, forward)) * cuffRest;
                    var has = Quaternion.Inverse(arm.rotation) * cuff.rotation;
                    var off = Quaternion.Angle(meant, has);
                    worst = Mathf.Max(worst, off);
                    report.AppendLine($"bent {bend}, aside {aside}, turned {turn}: leans {Vector3.Angle(ahead, has * Quaternion.Inverse(cuffRest) * ahead):0.0} degrees, {off:0.00} from what was meant");
                }

                hand.localRotation = handRest;
                report.Insert(0, $"{constraint.GetType().Name} on {cuff.name}, at most {worst:0.00} degrees off\n");
                // Two degrees of it are roll: the constraint keeps its up square to the forearm, and the sum above does not.
                if (worst > 3f) throw new InvalidOperationException("[cuffs] The constraint does not lean the cuff as Blender does.\n" + report);
                return report.ToString();
            }
            finally
            {
                allowed.SetValue(null, before);
                foreach (var each in built.GetComponentsInChildren<VRCConstraintBase>(true)) Call("UnregisterConstraint", each);
                UnityEngine.Object.DestroyImmediate(built);
            }
        }
    }
}
