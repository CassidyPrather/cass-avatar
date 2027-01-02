using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using nadena.dev.ndmf;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using VRC.SDKBase;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Plays a built variant's FX controller through a script, in the
    /// editor and without play mode, and takes pictures along the way. It
    /// is for features that are a course of events (a fire that catches, a
    /// marshmallow that toasts), where a picture of one clip says little.
    ///
    /// The script is steps separated by semicolons:
    ///
    ///     Name=1          set an animator parameter
    ///     wait 1.5        let that many seconds pass
    ///     shot lit>Campfire:1.6
    ///                     a picture called "lit" of the object named
    ///                     Campfire, from 1.6 m (1.2 m when left out)
    ///     read Name       put the parameter's value in the report
    ///     read @Object    put that object's scale, and whether it is on, in the report
    ///     read #Object    put what that object's renderer is drawn with in the report:
    ///                     its materials, and what the animator has set of the
    ///                     properties a spectre, a tint and a one-piece prop go by
    ///                     (#* for every renderer of the avatar)
    ///     state Layer     put the name of the state that layer is in in the report
    ///     drivers         from here on, do what the parameter drivers of each state that is
    ///                     entered say (set, add and copy), as the wearer's client would
    ///     layer Name=1    give a layer of the controller that weight, as a
    ///                     layer-control behaviour would in VRChat
    ///     pose Assets/x.controller#clip@0.5
    ///                     stand the body in a humanoid clip of that asset,
    ///                     that far through it, for every picture after
    ///
    /// Unity's own animator does the work, so layers, blend trees and
    /// animated parameters behave as they will in VRChat. VRChat's own
    /// parts do not run: contacts, constraints, sound, and parameter drivers
    /// unless the script asks for them.
    /// The script stands in for contacts by setting what a receiver would.
    /// The body is left in the humanoid's own rest pose, sunk through the
    /// floor, since nothing here animates it; pictures go by where the
    /// named object is.
    /// </summary>
    public static class FeaturePlay
    {
        /// <returns>What was read, and the folder the pictures are in: dist/validation/play/&lt;slug&gt;.</returns>
        public static string Run(string slug, string script)
        {
            var folder = Path.GetFullPath(Path.Combine("dist/validation/play", slug));
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
            Directory.CreateDirectory(folder);

            const int layer = 31;
            var report = new StringBuilder();
            CassBuild.Measure(slug, out var built);
            var cameraObject = new GameObject("Feature Play Camera") { hideFlags = HideFlags.HideAndDontSave };
            var lightObject = new GameObject("Feature Play Light") { hideFlags = HideFlags.HideAndDontSave };
            var target = RenderTexture.GetTemporary(512, 512, 24, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            var previous = RenderTexture.active;
            try
            {
                foreach (var transform in built.GetComponentsInChildren<Transform>(true)) transform.gameObject.layer = layer;
                // Unity skins a mesh once a frame, and every picture here is taken within one.
                foreach (var skin in built.GetComponentsInChildren<SkinnedMeshRenderer>(true)) skin.forceMatrixRecalculationPerRender = true;
                var descriptor = built.GetComponent<VRCAvatarDescriptor>();
                var animator = built.GetComponent<Animator>();
                animator.runtimeAnimatorController = descriptor.baseAnimationLayers
                    .First(playable => playable.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController;
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                animator.Rebind();
                animator.Update(0f);
                var parameters = animator.parameters.ToDictionary(parameter => parameter.name);

                var light = lightObject.AddComponent<Light>();
                light.type = LightType.Directional;
                light.transform.rotation = Quaternion.Euler(40f, 150f, 0f);
                var camera = cameraObject.AddComponent<Camera>();
                camera.clearFlags = CameraClearFlags.SolidColor;
                camera.backgroundColor = new Color(0.3f, 0.3f, 0.34f);
                camera.fieldOfView = 24f;
                camera.nearClipPlane = 0.02f;
                camera.farClipPlane = 30f;
                camera.targetTexture = target;
                camera.cullingMask = 1 << layer;

                var shots = 0;
                var states = States(animator.runtimeAnimatorController);
                var entered = new int[animator.layerCount];
                var drives = false;
                AnimationClip pose = null;
                var poseAt = 0f;
                foreach (var step in script.Split(';').Select(part => part.Trim()).Where(part => part.Length > 0))
                {
                    if (step.StartsWith("wait "))
                    {
                        var seconds = float.Parse(step.Substring(5), CultureInfo.InvariantCulture);
                        for (var time = 0f; time < seconds; time += 1f / 60f)
                        {
                            animator.Update(1f / 60f);
                            if (drives) Drive(animator, states, entered);
                        }
                    }
                    else if (step.StartsWith("read "))
                    {
                        var name = step.Substring(5).Trim();
                        // An object's own scale and whether it is switched on, for what a picture cannot tell apart.
                        if (name.StartsWith("@"))
                        {
                            var found = built.GetComponentsInChildren<Transform>(true)
                                .FirstOrDefault(transform => transform.name == name.Substring(1) || transform.name.Split('$').Contains(name.Substring(1)));
                            if (found == null) return "The built avatar has nothing named " + name.Substring(1);
                            report.AppendLine(name + " scale " + found.localScale.ToString("0.00") + (found.gameObject.activeInHierarchy ? ", on" : ", off"));
                            continue;
                        }

                        // What a renderer is drawn with, for a figure that is hidden by its materials and never switched off.
                        if (name.StartsWith("#"))
                        {
                            var wanted = name.Substring(1);
                            var renderers = built.GetComponentsInChildren<Renderer>(true)
                                .Where(renderer => wanted == "*" || renderer.name == wanted || renderer.name.Split('$').Contains(wanted)).ToList();
                            if (renderers.Count == 0) return "The built avatar has no renderer named " + wanted;
                            var block = new MaterialPropertyBlock();
                            foreach (var renderer in renderers)
                            {
                                renderer.GetPropertyBlock(block);
                                var set = new[] { "_WirenookSpectral", "_WirenookSpectralLook" }
                                    .Where(property => block.HasFloat(property))
                                    .Select(property => property + " " + block.GetFloat(property).ToString("0.##", CultureInfo.InvariantCulture)).ToList();
                                if (block.HasColor("_Color")) set.Add("_Color " + block.GetColor("_Color").ToString("0.00"));
                                if (block.HasVector("_WirenookParts")) set.Add("_WirenookParts " + block.GetVector("_WirenookParts").ToString("0.00"));
                                report.AppendLine("#" + renderer.name + ": " +
                                                  string.Join(", ", renderer.sharedMaterials.Select(material => material == null ? "none" : material.name)) +
                                                  (set.Count > 0 ? "; " + string.Join(", ", set) : "") +
                                                  "; scale " + renderer.transform.lossyScale.x.ToString("0.00", CultureInfo.InvariantCulture) +
                                                  (renderer.enabled && renderer.gameObject.activeInHierarchy ? "" : "; SWITCHED OFF"));
                            }

                            continue;
                        }

                        if (!parameters.TryGetValue(name, out var parameter)) return "The FX controller has no parameter named " + name;
                        report.AppendLine(name + " = " + (parameter.type == AnimatorControllerParameterType.Bool
                            ? animator.GetBool(name).ToString()
                            : parameter.type == AnimatorControllerParameterType.Int
                                ? animator.GetInteger(name).ToString()
                                : animator.GetFloat(name).ToString("0.000", CultureInfo.InvariantCulture)));
                    }
                    else if (step == "drivers")
                    {
                        drives = true;
                        // What is being stood in already has had its say.
                        for (var index = 0; index < entered.Length; index++) entered[index] = animator.GetCurrentAnimatorStateInfo(index).fullPathHash;
                    }
                    else if (step.StartsWith("state "))
                    {
                        var index = animator.GetLayerIndex(step.Substring(6).Trim());
                        if (index < 0) return "The FX controller has no layer named " + step.Substring(6);
                        report.AppendLine(step.Substring(6).Trim() + " is in " +
                                          (states.TryGetValue(animator.GetCurrentAnimatorStateInfo(index).fullPathHash, out var now) ? now.name : "an unknown state"));
                    }
                    else if (step.StartsWith("layer "))
                    {
                        var name = step.Substring(6).Split('=')[0].Trim();
                        var index = animator.GetLayerIndex(name);
                        if (index < 0) return "The FX controller has no layer named " + name;
                        animator.SetLayerWeight(index, float.Parse(step.Split('=')[1], CultureInfo.InvariantCulture));
                    }
                    else if (step.StartsWith("pose "))
                    {
                        var where = step.Substring(5).Trim();
                        var asset = where.Split('#')[0];
                        var clipName = where.Split('#')[1].Split('@')[0];
                        pose = AssetDatabase.LoadAllAssetsAtPath(asset).OfType<AnimationClip>().FirstOrDefault(clip => clip.name == clipName);
                        if (pose == null) return asset + " has no clip named " + clipName;
                        poseAt = where.Contains("@") ? float.Parse(where.Split('@')[1], CultureInfo.InvariantCulture) : 0f;
                    }
                    else if (step.StartsWith("shot "))
                    {
                        // After the animator, which leaves the body where a controller with no pose puts it.
                        if (pose != null) pose.SampleAnimation(built, poseAt * pose.length);
                        var parts = step.Substring(5).Split('>');
                        var aim = parts[1].Split(':');
                        var distance = aim.Length > 1 ? float.Parse(aim[1], CultureInfo.InvariantCulture) : 1.2f;
                        // The optimiser folds a chain of objects into one and joins their names with dollar signs.
                        var subject = built.GetComponentsInChildren<Transform>(true)
                            .FirstOrDefault(transform => transform.name == aim[0] || transform.name.Split('$').Contains(aim[0]));
                        if (subject == null) return "The built avatar has nothing named " + aim[0];
                        camera.transform.position = subject.position + Quaternion.Euler(22f, 205f, 0f) * Vector3.back * distance;
                        camera.transform.LookAt(subject.position);
                        camera.Render();
                        RenderTexture.active = target;
                        var image = new Texture2D(512, 512, TextureFormat.RGB24, false);
                        image.ReadPixels(new Rect(0, 0, 512, 512), 0, 0);
                        image.Apply();
                        File.WriteAllBytes(Path.Combine(folder, shots++.ToString("00") + " " + parts[0].Trim() + ".png"), image.EncodeToPNG());
                        Object.DestroyImmediate(image);
                    }
                    else if (step.Contains("="))
                    {
                        var name = step.Split('=')[0].Trim();
                        var value = float.Parse(step.Split('=')[1], CultureInfo.InvariantCulture);
                        if (!parameters.TryGetValue(name, out var parameter)) return "The FX controller has no parameter named " + name;
                        switch (parameter.type)
                        {
                            case AnimatorControllerParameterType.Bool: animator.SetBool(name, value != 0f); break;
                            case AnimatorControllerParameterType.Int: animator.SetInteger(name, Mathf.RoundToInt(value)); break;
                            default: animator.SetFloat(name, value); break;
                        }
                    }
                    else
                    {
                        return "Not a step: " + step;
                    }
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
                Object.DestroyImmediate(built);
                AvatarProcessor.CleanTemporaryAssets();
            }
        }

        /// <summary>Every state of a controller, by the hash the animator gives of where it is.</summary>
        private static Dictionary<int, AnimatorState> States(RuntimeAnimatorController controller)
        {
            var states = new Dictionary<int, AnimatorState>();
            void Walk(AnimatorStateMachine machine, string path)
            {
                foreach (var child in machine.states) states[Animator.StringToHash(path + "." + child.state.name)] = child.state;
                foreach (var child in machine.stateMachines) Walk(child.stateMachine, path + "." + child.stateMachine.name);
            }

            foreach (var layer in ((AnimatorController)controller).layers) Walk(layer.stateMachine, layer.name);
            return states;
        }

        /// <summary>Applies the parameter drivers of every state entered since the last time.</summary>
        private static void Drive(Animator animator, Dictionary<int, AnimatorState> states, int[] entered)
        {
            for (var index = 0; index < entered.Length; index++)
            {
                var hash = animator.GetCurrentAnimatorStateInfo(index).fullPathHash;
                if (hash == entered[index]) continue;
                entered[index] = hash;
                if (!states.TryGetValue(hash, out var state)) continue;
                foreach (var change in state.behaviours.OfType<VRCAvatarParameterDriver>().SelectMany(driver => driver.parameters))
                {
                    float Read(string name) => animator.parameters.First(parameter => parameter.name == name).type switch
                    {
                        AnimatorControllerParameterType.Bool => animator.GetBool(name) ? 1f : 0f,
                        AnimatorControllerParameterType.Int => animator.GetInteger(name),
                        _ => animator.GetFloat(name),
                    };
                    // A driver may name a parameter that this controller does without.
                    var target = animator.parameters.FirstOrDefault(parameter => parameter.name == change.name);
                    if (target == null) continue;
                    float value;
                    switch (change.type)
                    {
                        case VRC_AvatarParameterDriver.ChangeType.Set: value = change.value; break;
                        case VRC_AvatarParameterDriver.ChangeType.Add: value = Read(change.name) + change.value; break;
                        case VRC_AvatarParameterDriver.ChangeType.Copy when !change.convertRange: value = Read(change.source); break;
                        default: continue;
                    }

                    switch (target.type)
                    {
                        case AnimatorControllerParameterType.Bool: animator.SetBool(change.name, value != 0f); break;
                        case AnimatorControllerParameterType.Int: animator.SetInteger(change.name, Mathf.RoundToInt(value)); break;
                        default: animator.SetFloat(change.name, value); break;
                    }
                }
            }
        }
    }
}
