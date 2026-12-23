using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using VRC.Dynamics;
using VRC.SDK3.Avatars.Components;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Runs a built variant's FX animator in the editor, without play mode,
    /// with the hat off and on and with the shuffle wearing it, and says
    /// where the ears' roots are each time and whether the crown's collider
    /// is on. What the ears do under the hat hangs on an animator parameter
    /// that clips animate (CassFx.Worn), which nothing else here exercises.
    /// </summary>
    public static class HatCheck
    {
        public static string Run(string slug)
        {
            CassBuild.Measure(slug, out var built);
            var text = new StringBuilder();
            try
            {
                var descriptor = built.GetComponent<VRCAvatarDescriptor>();
                var fx = descriptor.baseAnimationLayers.First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController;
                var animator = built.GetComponent<Animator>();
                animator.runtimeAnimatorController = fx;
                // Nothing is drawing it, and an animator that is not seen leaves the bones alone.
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                animator.Rebind();

                // The build may have made a switch a number (Avatar Optimizer does, to blend with it).
                void Switch(string name, bool on)
                {
                    var parameter = animator.parameters.First(candidate => candidate.name == name);
                    if (parameter.type == AnimatorControllerParameterType.Bool) animator.SetBool(name, on);
                    else if (parameter.type == AnimatorControllerParameterType.Int) animator.SetInteger(name, on ? 1 : 0);
                    else animator.SetFloat(name, on ? 1f : 0f);
                }
                var ear = built.GetComponentsInChildren<Transform>(true).First(bone => bone.name == "Ear1.L");
                var head = built.GetComponentsInChildren<Transform>(true).First(bone => bone.name == "Head");
                var collider = head.GetComponent<VRCPhysBoneColliderBase>();
                var worn = animator.parameters.Where(parameter => parameter.name.StartsWith("Worn/")).Select(parameter => parameter.name).ToList();
                var wear = Enumerable.Range(0, animator.layerCount).FirstOrDefault(index => animator.GetLayerName(index) == "Shuffle Wear");
                var poses = Enumerable.Range(0, animator.layerCount).Last(index => animator.GetLayerName(index).StartsWith("Poses"));

                // The editor's animator carries out no parameter driver; the ears read the hands through
                // parameters drivers keep (CassFx.SettleLayer), so do what VRChat would on entering a state.
                var drivers = ((UnityEditor.Animations.AnimatorController)fx).layers
                    .Select(layer => layer.stateMachine.states.ToDictionary(child => child.state.nameHash,
                        child => child.state.behaviours.OfType<VRCAvatarParameterDriver>().ToList()))
                    .ToList();
                var entered = new int[animator.layerCount];
                void Step()
                {
                    animator.Update(0.05f);
                    for (var layer = 0; layer < drivers.Count; layer++)
                    {
                        var now = animator.GetCurrentAnimatorStateInfo(layer).shortNameHash;
                        if (now == entered[layer]) continue;
                        entered[layer] = now;
                        if (!drivers[layer].TryGetValue(now, out var list)) continue;
                        foreach (var change in list.SelectMany(driver => driver.parameters))
                        {
                            if (change.type != VRC.SDKBase.VRC_AvatarParameterDriver.ChangeType.Set) continue;
                            var type = animator.parameters.First(candidate => candidate.name == change.name).type;
                            if (type == AnimatorControllerParameterType.Int) animator.SetInteger(change.name, (int)change.value);
                            else if (type == AnimatorControllerParameterType.Bool) animator.SetBool(change.name, change.value != 0f);
                            else animator.SetFloat(change.name, change.value);
                        }
                    }
                }

                void Say(string label)
                {
                    for (var i = 0; i < 40; i++) Step();
                    var at = built.transform.InverseTransformPoint(ear.position);
                    var state = animator.GetCurrentAnimatorClipInfo(poses).Select(info => info.clip.name).FirstOrDefault();
                    // The shapes the hat holds, on whichever mesh the build has left them and under whatever name:
                    // Avatar Optimizer joins shapes that only ever move together into one.
                    var shapes = built.GetComponentsInChildren<SkinnedMeshRenderer>(true)
                        .SelectMany(renderer => Enumerable.Range(0, renderer.sharedMesh == null ? 0 : renderer.sharedMesh.blendShapeCount)
                            .Where(index => renderer.sharedMesh.GetBlendShapeName(index).Contains("UnderHat"))
                            .Select(index => renderer.sharedMesh.GetBlendShapeName(index) + " " + renderer.GetBlendShapeWeight(index).ToString("0")));
                    text.AppendLine(label + ": " + string.Join(", ", worn.Select(name => name + " " + animator.GetFloat(name).ToString("0.00"))) +
                                    "; " + string.Join(", ", shapes) +
                                    "; Ear1.L at " + at.ToString("0.000") + "; pose clip " + state +
                                    "; crown collider " + (collider == null ? "absent" : collider.enabled ? "on" : "off"));
                }

                Say("at rest");
                Switch("Outfit/Hat", true);
                Say("hat on");
                animator.SetInteger("GestureRight", 1);
                Say("hat on, right fist");
                animator.SetInteger("GestureRight", 0);
                Switch("Outfit/Hat", false);
                Say("hat off again");
                if (wear > 0)
                {
                    // VRChat's layer control does not run here; give the layer its weight by hand.
                    animator.SetLayerWeight(wear, 1f);
                    animator.SetInteger("Shuffle/Pick", 1);
                    Say("shuffle wearing the hat");
                    animator.SetInteger("Shuffle/Pick", 0);
                    Say("shuffle wearing the everyday outfit");
                    Switch("Outfit/Hat", true);
                    Say("shuffle everyday over the wearer's hat");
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
