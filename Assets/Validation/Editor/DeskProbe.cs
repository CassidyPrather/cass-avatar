using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using nadena.dev.ndmf;
using UnityEditor;
using UnityEngine;
using VRC.Dynamics;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Dynamics.Constraint.Components;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// A built variant that carries the game master's kit
    /// (net.wirenook.adventure-tools), played as its wearer and as someone
    /// watching, in VR and at a desk: the four clients that VRChat's VRMode
    /// and IsLocal tell apart. The kit serves a headset and a desk with one
    /// prefab, so this says what the build (Modular Avatar, Avatar
    /// Optimizer) left of that on the avatar itself:
    ///
    ///   where the pointer's ray is held, hand or eyes, on each client,
    ///   by the weights the FX controller gives its two constraints
    ///
    ///   that the eyes it goes to at a desk are not under the humanoid
    ///   head bone on a rig whose head is moved away to silence its wearer
    ///
    ///   for the wearer aiming a thing: whether the button is out, and
    ///   which way the thing faces with the wrist turned and the dial a
    ///   quarter round
    ///
    /// VRChat's constraints do not solve here, so the ray is put where its
    /// weights say, by hand, before each picture. In the pictures the kit's
    /// own beam is drawn where the client draws it, and an orange bar is
    /// laid along the first two metres of the ray on every client, since a
    /// viewer the wearer is hidden from is not shown the beam.
    /// </summary>
    public static class DeskProbe
    {
        private const string Finger = "GM/Finger";
        private const string Stage = "GM/Stage";

        /// <returns>What each client holds, and the folder the pictures are in: dist/validation/desk/&lt;slug&gt;.</returns>
        public static string Run(string slug)
        {
            var folder = Path.GetFullPath(Path.Combine("dist/validation/desk", slug));
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
            Directory.CreateDirectory(folder);

            const int layer = 31;
            var report = new StringBuilder();
            CassBuild.Measure(slug, out var built);
            var cameraObject = new GameObject("Desk Probe Camera") { hideFlags = HideFlags.HideAndDontSave };
            var lightObject = new GameObject("Desk Probe Light") { hideFlags = HideFlags.HideAndDontSave };
            var bar = GameObject.CreatePrimitive(PrimitiveType.Cube);
            bar.name = "Desk Probe Ray";
            bar.hideFlags = HideFlags.HideAndDontSave;
            bar.layer = layer;
            var paint = new Material(Shader.Find("Unlit/Color")) { color = new Color(1f, 0.45f, 0f), hideFlags = HideFlags.HideAndDontSave };
            bar.GetComponent<Renderer>().sharedMaterial = paint;
            var target = RenderTexture.GetTemporary(768, 768, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            var previous = RenderTexture.active;
            try
            {
                foreach (var transform in built.GetComponentsInChildren<Transform>(true)) transform.gameObject.layer = layer;
                foreach (var skin in built.GetComponentsInChildren<SkinnedMeshRenderer>(true)) skin.forceMatrixRecalculationPerRender = true;
                var descriptor = built.GetComponent<VRCAvatarDescriptor>();
                var animator = built.GetComponent<Animator>();
                var head = animator.GetBoneTransform(HumanBodyBones.Head);
                animator.runtimeAnimatorController = descriptor.baseAnimationLayers
                    .First(playable => playable.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController;
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                animator.Rebind();
                animator.Update(0f);
                var parameters = animator.parameters.ToDictionary(parameter => parameter.name);

                string PathOf(Transform transform) => transform == null ? "(none)" : AnimationUtility.CalculateTransformPath(transform, built.transform);
                // The optimiser folds a chain of objects into one and joins their names with dollar signs.
                Transform Named(string name, string under = null) => built.GetComponentsInChildren<Transform>(true)
                    .FirstOrDefault(transform => (transform.name == name || transform.name.Split('$').Contains(name)) &&
                                                 (under == null || PathOf(transform).Contains(under)));

                var ray = built.GetComponentsInChildren<VRCRaycast>(true)
                    .FirstOrDefault(cast => new SerializedObject(cast).FindProperty("parameter").stringValue == Finger + "/Ray")?.transform;
                if (ray == null) return slug + " has no game master's pointer: no raycast writes " + Finger + "/Ray.";
                var place = ray.GetComponent<VRCPositionConstraint>();
                var turned = ray.GetComponent<VRCRotationConstraint>();
                if (place == null || turned == null || place.Sources.Count != 2 || turned.Sources.Count != 2)
                    return slug + ": the build did not leave the ray its two constraints of two sources each (" + PathOf(ray) + ").";
                var eyes = place.Sources[1].SourceTransform;
                report.AppendLine("The ray is " + PathOf(ray));
                report.AppendLine("  its place: " + PathOf(place.Sources[0].SourceTransform) + " or " + PathOf(eyes));
                report.AppendLine("  its turn:  " + PathOf(turned.Sources[0].SourceTransform) + " or " + PathOf(turned.Sources[1].SourceTransform));
                report.AppendLine("  the eyes are " + (head != null && eyes != null && eyes.IsChildOf(head) ? "UNDER" : "not under") + " the humanoid head bone (" + PathOf(head) + ")");

                void Set(string name, float value)
                {
                    if (!parameters.TryGetValue(name, out var parameter)) throw new System.InvalidOperationException("The FX controller has no parameter named " + name);
                    switch (parameter.type)
                    {
                        case AnimatorControllerParameterType.Bool: animator.SetBool(name, value != 0f); break;
                        case AnimatorControllerParameterType.Int: animator.SetInteger(name, Mathf.RoundToInt(value)); break;
                        default: animator.SetFloat(name, value); break;
                    }
                }

                void Play(float seconds)
                {
                    for (var time = 0f; time < seconds; time += 1f / 60f) animator.Update(1f / 60f);
                }

                var restPosition = ray.localPosition;
                var restRotation = ray.localRotation;
                var shown = animator.GetLayerIndex("Presence Shown");
                void Begin(bool local, int vrMode)
                {
                    ray.localPosition = restPosition;
                    ray.localRotation = restRotation;
                    animator.Rebind();
                    animator.Update(0f);
                    Set("IsLocal", local ? 1f : 0f);
                    Set("VRMode", vrMode);
                    // A viewer the wearer is shown to: a tragedian loads hidden from strangers, and nothing of theirs is drawn for those.
                    if (shown >= 0) animator.SetLayerWeight(shown, local ? 1f : 0f);
                }

                // Where the two constraints would hold the ray, by the weights the animator has given them.
                float Solve()
                {
                    CassPreview.FollowTurns(built);
                    float Share(VRCConstraintBase constraint) =>
                        constraint.Sources[0].Weight / Mathf.Max(constraint.Sources[0].Weight + constraint.Sources[1].Weight, 1e-6f);
                    var onHand = Share(place);
                    ray.position = Vector3.Lerp(place.Sources[1].SourceTransform.position, place.Sources[0].SourceTransform.position, onHand);
                    ray.rotation = Quaternion.Slerp(turned.Sources[1].SourceTransform.rotation, turned.Sources[0].SourceTransform.rotation, Share(turned));
                    return Mathf.Approximately(onHand, Share(turned)) ? onHand : -1f;
                }

                var light = lightObject.AddComponent<Light>();
                light.type = LightType.Directional;
                light.transform.rotation = Quaternion.Euler(40f, 150f, 0f);
                var camera = cameraObject.AddComponent<Camera>();
                camera.clearFlags = CameraClearFlags.SolidColor;
                camera.backgroundColor = new Color(0.3f, 0.3f, 0.34f);
                camera.fieldOfView = 50f;
                camera.nearClipPlane = 0.02f;
                camera.farClipPlane = 60f;
                camera.targetTexture = target;
                camera.cullingMask = 1 << layer;
                var shots = 0;
                void Shot(string label)
                {
                    // The bar: beside the ray's first two metres, a little under it, so the kit's own beam shows over it.
                    bar.transform.SetPositionAndRotation(ray.position + ray.forward * 1f - ray.up * 0.03f, ray.rotation);
                    bar.transform.localScale = new Vector3(0.012f, 0.012f, 2f);
                    var middle = head != null ? head.position : built.transform.position + Vector3.up * 1.5f;
                    camera.transform.position = middle + new Vector3(2.6f, 1.1f, 3.4f);
                    camera.transform.LookAt(middle + new Vector3(0.7f, -0.35f, 0.7f));
                    camera.Render();
                    RenderTexture.active = target;
                    var image = new Texture2D(768, 768, TextureFormat.RGB24, false);
                    image.ReadPixels(new Rect(0, 0, 768, 768), 0, 0);
                    image.Apply();
                    File.WriteAllBytes(Path.Combine(folder, shots++.ToString("00") + " " + label + ".png"), image.EncodeToPNG());
                    Object.DestroyImmediate(image);
                }

                string Number(float value) => value.ToString("0.##", CultureInfo.InvariantCulture);

                report.AppendLine("The laser, on each client:");
                foreach (var (local, vrMode) in new[] { (true, 1), (false, 1), (true, 0), (false, 0) })
                {
                    Begin(local, vrMode);
                    Set(Finger + "/Laser", 1f);
                    Set(Finger + "/Ray_Hit", 1f);
                    Set(Finger + "/Ray_Ratio", 2f / 30f);
                    Play(0.8f);
                    var onHand = Solve();
                    var beam = Named("Beam", "Ray");
                    var who = (local ? "the wearer" : "a viewer") + ", " + (vrMode == 1 ? "in VR" : "at a desk");
                    report.AppendLine("  " + who + ": the ray is " + (Mathf.Approximately(onHand, 1f) ? "on the hand" : Mathf.Approximately(onHand, 0f) ? "on the eyes" : "NEITHER (" + Number(onHand) + ")") +
                                      ", " + Number((ray.position - eyes.position).magnitude) + " m from the eyes, pointing " + ray.forward.ToString("0.00") +
                                      (beam != null ? "; its beam is " + Number(beam.lossyScale.z) + " m long" : ""));
                    Shot("laser, " + who);
                }

                report.AppendLine("The wearer aiming the first thing, the wrist turned 70 degrees and the dial a quarter round:");
                var button = Named("Button", "Stage");
                var twist = Named("Twist");
                var turn = twist != null ? twist.Cast<Transform>().FirstOrDefault(child => child.name == "Turn" || child.name.Split('$').Contains("Turn")) : null;
                foreach (var vrMode in new[] { 1, 0 })
                {
                    Begin(true, vrMode);
                    Set(Stage + "/Roll_SenderLocalPositionX", Mathf.Sin(70f * Mathf.Deg2Rad) * 0.45f);
                    Set(Stage + "/Roll_SenderLocalPositionY", Mathf.Cos(70f * Mathf.Deg2Rad) * 0.45f);
                    Set(Stage + "/Dial", 0.25f);
                    Set(Finger + "/Ray_Hit", 1f);
                    Set(Finger + "/Ray_Ratio", 2f / 30f);
                    Set(Stage + "/Aim", 1f);
                    Play(0.8f);
                    var onHand = Solve();
                    var facing = twist != null && turn != null ? Number((twist.localRotation * turn.localRotation).eulerAngles.y) : "?";
                    report.AppendLine("  " + (vrMode == 1 ? "in VR" : "at a desk") + ": the ray is " + (Mathf.Approximately(onHand, 1f) ? "on the hand" : Mathf.Approximately(onHand, 0f) ? "on the eyes" : "NEITHER") +
                                      ", the button is " + (button == null ? "missing" : button.lossyScale.x > 0.5f ? "out" : "not out") +
                                      ", the thing is turned " + facing + " degrees (the wrist alone gives " +
                                      Number(Mathf.Repeat(Wirenook.WorldSync.Editor.Placer.TurnFor(Mathf.Sin(70f * Mathf.Deg2Rad), Mathf.Cos(70f * Mathf.Deg2Rad)), 360f)) +
                                      ", facing the wearer is 180)");
                    Shot("aiming, the wearer " + (vrMode == 1 ? "in VR" : "at a desk"));
                }

                report.Append(folder);
                return report.ToString();
            }
            finally
            {
                RenderTexture.active = previous;
                RenderTexture.ReleaseTemporary(target);
                Object.DestroyImmediate(cameraObject);
                Object.DestroyImmediate(lightObject);
                Object.DestroyImmediate(bar);
                Object.DestroyImmediate(paint);
                Object.DestroyImmediate(built);
                AvatarProcessor.CleanTemporaryAssets();
            }
        }
    }
}
