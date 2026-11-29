using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using Wirenook.AdventureTools.Core;
using Wirenook.AdventureTools.Editor;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Pictures of the pause and of the effect blocker on a built variant
    /// (dist/validation/gmkit): the variant goes through the whole build,
    /// Modular Avatar, the optimiser and the rest, and its own FX controller
    /// is played on it, as a stranger's client would. Nothing here runs a
    /// constraint, so what the stage sets down stands at the avatar's feet.
    /// Also writes what the build made of the kit's renderers, for when
    /// something works on the bare prefab and not on an avatar.
    /// </summary>
    public static class GameMasterKitPreview
    {
        private const string Prefix = "GM";
        private const string Stage = Prefix + "/Stage";

        public static string Render(string slug)
        {
            var folder = Path.Combine(ContactSheets.OutputFolder, "gmkit");
            if (Directory.Exists(folder)) Directory.Delete(folder, true);
            Directory.CreateDirectory(folder);
            var notes = new StringBuilder();

            var scene = ValidationScene.Open(out _);
            CassBuild.Measure(slug, out var built);
            UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(built, scene);
            var rig = new GameObject("Kit Preview Camera");
            var props = new GameObject("Kit Preview Props");
            UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(rig, scene);
            UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(props, scene);
            Material flashMaterial = null, sparkMaterial = null;
            try
            {
                built.transform.SetPositionAndRotation(Vector3.zero, Quaternion.identity);
                notes.AppendLine(slug + ": what the build made of the kit's renderers");
                foreach (var renderer in built.GetComponentsInChildren<Renderer>(true))
                {
                    var skinned = renderer as SkinnedMeshRenderer;
                    notes.AppendLine("  " + AnimationUtility.CalculateTransformPath(renderer.transform, built.transform) +
                                     " (" + renderer.GetType().Name + (renderer.enabled ? "" : ", disabled") + (renderer.gameObject.activeInHierarchy ? "" : ", inactive") + ")" +
                                     " materials " + string.Join(", ", renderer.sharedMaterials.Select(material => material == null ? "none" : material.name + "@" + material.renderQueue)) +
                                     (skinned != null ? " root " + (skinned.rootBone != null ? skinned.rootBone.name : "none") + " bounds " + skinned.localBounds.size : ""));
                }

                var descriptor = built.GetComponent<VRCAvatarDescriptor>();
                var fx = descriptor.baseAnimationLayers.First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController;
                var animator = built.GetComponent<Animator>();
                animator.runtimeAnimatorController = fx;
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                animator.Rebind();
                animator.Update(0f);
                foreach (var skinned in built.GetComponentsInChildren<SkinnedMeshRenderer>(true)) skinned.forceMatrixRecalculationPerRender = true;
                notes.AppendLine("FX layers: " + string.Join(", ", Enumerable.Range(0, animator.layerCount).Select(animator.GetLayerName)
                    .Where(name => name.Contains("Pause") || name.Contains("Blocker") || name == "Unseen")));

                var camera = rig.AddComponent<Camera>();
                camera.CopyFrom(ValidationScene.Cameras(scene).First(candidate => candidate.name == "Front"));
                camera.nearClipPlane = 0.05f;
                camera.farClipPlane = 300f;
                var index = 0;

                void Play(float seconds)
                {
                    for (var time = 0f; time < seconds; time += 1f / 72f) animator.Update(1f / 72f);
                }

                void Set(string parameter, object value)
                {
                    if (animator.parameters.All(known => known.name != parameter))
                    {
                        notes.AppendLine("  (no parameter " + parameter + ")");
                        return;
                    }

                    if (value is bool flag) animator.SetBool(parameter, flag);
                    else if (value is int number) animator.SetInteger(parameter, number);
                    else animator.SetFloat(parameter, (float)value);
                }

                void Shot(string label, Vector3 from, Vector3 at, float fieldOfView = 60f)
                {
                    camera.fieldOfView = fieldOfView;
                    camera.transform.SetPositionAndRotation(from, Quaternion.LookRotation(at - from, Vector3.up));
                    ContactSheets.Capture(camera, Path.Combine(folder, "gmkit", index++.ToString("000") + " " + label + ".png"));
                    var effects = built.GetComponentsInChildren<SkinnedMeshRenderer>(true).Where(renderer =>
                        renderer.sharedMaterials.Any(material => material != null && (material.shader.name == "Wirenook/Stage Dark" || material.shader.name == "Wirenook/Effect Blocker")));
                    foreach (var renderer in effects)
                    {
                        var block = new MaterialPropertyBlock();
                        renderer.GetPropertyBlock(block);
                        notes.AppendLine("  [" + label + "] " + renderer.name + (renderer.enabled ? "" : " disabled") +
                                         " bounds " + renderer.bounds.center.ToString("0.0") + " " + renderer.bounds.size.ToString("0.0") +
                                         " materials " + string.Join("/", renderer.sharedMaterials.Select(material => material == null ? "none" : material.name)) +
                                         string.Concat(new[] { "_Dark", "_Radius", "_Show", "_Billboard", "_Fade" }
                                             .Where(block.HasFloat).Select(name => " " + name + " " + block.GetFloat(name).ToString("0.00"))));
                    }
                }

                // Blocks to look out past, and something see-through and loud: a
                // garish particle system and a screen-space shader, as another
                // avatar might bring.
                void Block(Vector3 centre, Vector3 size, Color colour)
                {
                    var block = GameObject.CreatePrimitive(PrimitiveType.Cube);
                    block.transform.SetParent(props.transform, false);
                    block.transform.position = centre;
                    block.transform.localScale = size;
                    var material = new Material(Shader.Find("Standard")) { color = colour };
                    block.GetComponent<Renderer>().sharedMaterial = material;
                }

                Block(new Vector3(3f, 0.6f, 4f), new Vector3(1.2f, 1.2f, 1.2f), new Color(0.9f, 0.3f, 0.2f));
                Block(new Vector3(-4f, 1f, 6f), new Vector3(0.6f, 2f, 3f), new Color(0.2f, 0.5f, 0.9f));
                Block(new Vector3(9f, 1.5f, 10f), new Vector3(2f, 3f, 2f), new Color(0.3f, 0.8f, 0.3f));
                Block(new Vector3(-10f, 2f, -2f), new Vector3(2f, 4f, 2f), new Color(0.9f, 0.8f, 0.2f));

                var sparks = new GameObject("Garish Particles");
                sparks.transform.SetParent(props.transform, false);
                sparks.transform.position = new Vector3(1.5f, 1.2f, 3f);
                var system = sparks.AddComponent<ParticleSystem>();
                var main = system.main;
                main.startLifetime = 2f;
                main.startSpeed = 2.5f;
                main.startSize = 0.35f;
                main.maxParticles = 400;
                main.startColor = new ParticleSystem.MinMaxGradient(new Color(1f, 0.1f, 1f), new Color(0.1f, 1f, 1f));
                var emission = system.emission;
                emission.rateOverTime = 150f;
                var shape = system.shape;
                shape.shapeType = ParticleSystemShapeType.Sphere;
                shape.radius = 0.4f;
                sparkMaterial = new Material(Shader.Find("Legacy Shaders/Particles/Additive")) { name = "Garish additive" };
                sparkMaterial.mainTexture = AssetDatabase.GetBuiltinExtraResource<Texture2D>("Default-Particle.psd");
                sparks.GetComponent<ParticleSystemRenderer>().sharedMaterial = sparkMaterial;

                // The screen-space stand-in rides the camera, so it is always in view.
                var flash = GameObject.CreatePrimitive(PrimitiveType.Quad);
                Object.DestroyImmediate(flash.GetComponent<Collider>());
                flash.name = "Screen Flash";
                flash.transform.SetParent(rig.transform, false);
                flash.transform.localPosition = new Vector3(0f, 0f, 1f);
                flashMaterial = new Material(Shader.Find("Hidden/Wirenook Validation/Screen Flash"));
                flash.GetComponent<Renderer>().sharedMaterial = flashMaterial;
                flash.SetActive(false);

                void Effects(bool on)
                {
                    flash.SetActive(on);
                    sparks.SetActive(on);
                    if (on) system.Simulate(1.5f, true, true);
                }

                Set("IsLocal", false);
                var eyes = new Vector3(0.6f, 1.6f, -1.2f);
                var outward = new Vector3(3f, 1f, 6f);

                // The pause, 8 m across, from inside and from outside, as a stranger and while the wearer is invisible.
                Effects(false);
                var amount = PauseModel.Amount(4f);
                Set(Stage + "/Pause", true);
                Set(Stage + "/Bus/1/Set", true);
                Set(Stage + "/Bus/1/Value", amount);
                Play(0.4f);
                Shot("pause, 4 m, from inside, 0.4 s in, the dark coming on", eyes, outward);
                Play(1.6f);
                Shot("pause, 4 m, from inside looking out, the card up and the world beyond dark", eyes, outward);
                Shot("pause, 4 m, from inside looking out the other way", eyes, new Vector3(-6f, 1f, -3f));
                Shot("pause, 4 m, from outside looking in, the sign over it", new Vector3(9f, 2.2f, 10f), new Vector3(0f, 2f, 0f), 50f);
                Shot("pause, 4 m, from 25 m away, the sign larger", new Vector3(17f, 3f, 18f), new Vector3(0f, 2.5f, 0f), 40f);
                Set(WirenookSignalsNames.Unseen, true);
                Play(1f);
                Shot("pause, 4 m, the wearer invisible, from inside looking out", eyes, outward);
                Set(WirenookSignalsNames.Unseen, false);
                Play(PauseModel.NoticeSeconds + PauseModel.NoticeFadeSeconds);
                Shot("pause, 4 m, from inside, the card gone, the dark staying", eyes, outward);
                Set(Stage + "/Pause", false);
                Play(1f);
                Shot("pause over, from inside", eyes, outward);

                // The effect blocker, with the garish effects up.
                Effects(true);
                var near = new Vector3(-1.5f, 1.6f, -3f);
                var look = new Vector3(1.5f, 1.2f, 3f);
                Shot("blocker off, the effects up, 3 m from the wearer", near, look);
                Set(BlockerTool.On(Prefix), true);
                Play(0.5f);
                Shot("blocker on, 0.5 s in, coming on", near, look);
                Play(1.5f);
                Shot("blocker on, 3 m from the wearer", near, look);
                Shot("blocker on, 20 m from the wearer", new Vector3(-12f, 2f, -16f), look);
                Shot("blocker on, 40 m from the wearer, outside it", new Vector3(-24f, 3f, -32f), look, 40f);
                Set(BlockerTool.On(Prefix), false);
                Play(0.75f);
                Shot("blocker off again, 0.75 s in, going off", near, look);
                Play(1.5f);
                Shot("blocker off again, done", near, look);
            }
            finally
            {
                Object.DestroyImmediate(rig);
                Object.DestroyImmediate(props);
                Object.DestroyImmediate(built);
                if (flashMaterial != null) Object.DestroyImmediate(flashMaterial);
                if (sparkMaterial != null) Object.DestroyImmediate(sparkMaterial);
                nadena.dev.ndmf.AvatarProcessor.CleanTemporaryAssets();
            }

            File.WriteAllText(Path.Combine(folder, "built.txt"), notes.ToString());
            ContactSheets.Compose(folder);
            return Path.GetFullPath(folder) + "\n" + notes;
        }

        /// <summary>What a build makes of objects whose name holds <paramref name="part"/>, and the default states' curves that reach them.</summary>
        public static string Probe(string slug, string part)
        {
            CassBuild.Measure(slug, out var built);
            try
            {
                var text = new StringBuilder();
                foreach (var transform in built.GetComponentsInChildren<Transform>(true).Where(candidate => candidate.name.Contains(part)))
                    text.AppendLine(AnimationUtility.CalculateTransformPath(transform, built.transform) + " activeSelf " + transform.gameObject.activeSelf +
                                    " scale " + transform.localScale + " components " + string.Join(", ", transform.GetComponents<Component>().Select(component => component.GetType().Name)));
                var fx = built.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers.First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController
                    as UnityEditor.Animations.AnimatorController;
                foreach (var layer in fx.layers)
                {
                    var state = layer.stateMachine.defaultState;
                    if (state == null || !(state.motion is AnimationClip clip)) continue;
                    foreach (var binding in AnimationUtility.GetCurveBindings(clip).Where(binding => binding.path.Contains(part)))
                        text.AppendLine("layer " + layer.name + " default " + state.name + " clip " + clip.name + ": " + binding.path + " " + binding.type.Name + "." + binding.propertyName +
                                        " = " + AnimationUtility.GetEditorCurve(clip, binding).Evaluate(0f));
                }

                return text.ToString();
            }
            finally
            {
                Object.DestroyImmediate(built);
                nadena.dev.ndmf.AvatarProcessor.CleanTemporaryAssets();
            }
        }

        /// <summary>The names net.wirenook.assets gives the avatar-wide signals.</summary>
        private static class WirenookSignalsNames
        {
            public const string Unseen = "WN/Unseen";
        }
    }
}
