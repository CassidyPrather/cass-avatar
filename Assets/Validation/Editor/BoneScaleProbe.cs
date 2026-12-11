using System.Globalization;
using System.Linq;
using System.Text;
using nadena.dev.ndmf;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Says whether an animator will scale a bone of a built variant: it
    /// plays one clip that scales the bone to nothing, first on the avatar
    /// as it is and then with its humanoid description taken away, and
    /// reads the bone's scale back each time.
    ///
    /// It is here because of the vanishing act, which hid its wearer by
    /// such a clip on the hips and for months hid nobody: an animator with
    /// a humanoid avatar moves the humanoid's bones from the muscles and
    /// the root alone, and a curve on the scale of one of them is not
    /// applied, in the editor or in VRChat. The same clip on a bone that
    /// is not the humanoid's (or on any bone, once the animator is generic)
    /// is. Never hide anything by the scale of a humanoid bone.
    /// </summary>
    public static class BoneScaleProbe
    {
        /// <param name="bones">Names of bones to try, separated by commas: "Hips,Armature".</param>
        public static string Run(string slug, string bones)
        {
            var report = new StringBuilder();
            CassBuild.Measure(slug, out var built);
            var controller = new AnimatorController { hideFlags = HideFlags.HideAndDontSave };
            try
            {
                var animator = built.GetComponent<Animator>();
                var human = animator.avatar;
                foreach (var name in bones.Split(',').Select(part => part.Trim()).Where(part => part.Length > 0))
                {
                    var bone = built.GetComponentsInChildren<Transform>(true).FirstOrDefault(transform => transform.name == name);
                    if (bone == null)
                    {
                        report.AppendLine(name + ": the built avatar has no such object");
                        continue;
                    }

                    var path = AnimationUtility.CalculateTransformPath(bone, built.transform);
                    var clip = new AnimationClip { hideFlags = HideFlags.HideAndDontSave };
                    foreach (var axis in new[] { "x", "y", "z" })
                        clip.SetCurve(path, typeof(Transform), "m_LocalScale." + axis, AnimationCurve.Constant(0f, 1f / 60f, 0f));
                    while (controller.layers.Length > 0) controller.RemoveLayer(0);
                    controller.AddLayer("Scale");
                    var state = controller.layers[0].stateMachine.AddState("Nothing");
                    state.motion = clip;
                    state.writeDefaultValues = true;

                    string Played(Avatar avatar)
                    {
                        bone.localScale = Vector3.one;
                        animator.avatar = avatar;
                        animator.runtimeAnimatorController = controller;
                        animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                        animator.Rebind();
                        for (var frame = 0; frame < 6; frame++) animator.Update(1f / 60f);
                        return bone.localScale.x.ToString("0.00", CultureInfo.InvariantCulture);
                    }

                    var humanBone = human != null && human.isHuman && System.Enum.GetValues(typeof(HumanBodyBones)).Cast<HumanBodyBones>()
                        .Where(candidate => candidate != HumanBodyBones.LastBone)
                        .Any(candidate => { animator.avatar = human; return animator.GetBoneTransform(candidate) == bone; });
                    report.AppendLine(path + (humanBone ? " (a bone of the humanoid)" : " (not a bone of the humanoid)") +
                                      ": a clip that scales it to 0 leaves it at " + Played(human) +
                                      " under the humanoid animator, and at " + Played(null) + " once the animator is generic");
                    Object.DestroyImmediate(clip);
                }

                return report.ToString().TrimEnd();
            }
            finally
            {
                Object.DestroyImmediate(controller);
                Object.DestroyImmediate(built);
                AvatarProcessor.CleanTemporaryAssets();
            }
        }
    }
}
