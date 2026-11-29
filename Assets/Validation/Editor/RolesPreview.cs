using System.Collections.Generic;
using System.IO;
using System.Linq;
using nadena.dev.ndmf;
using UnityEditor;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using Wirenook.Assets.Editor;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Renders a built variant with presence (net.wirenook.adventure-tools)
    /// as each side sees it: as it is; a spectre, hidden from every player;
    /// an apparition, shown to some; and with the eye and the ear over its
    /// head in each of their three answers. The pictures go through the
    /// clips the build left in the FX controller, as <see cref="PresencePreview"/>
    /// does. Into dist/validation/roles/&lt;slug&gt;.
    /// </summary>
    public static class RolesPreview
    {
        /// <returns>The folder the pictures were written to.</returns>
        public static string Render(string slug)
        {
            var platform = WirenookPlatform.Current;
            var folder = Path.Combine(ContactSheets.OutputFolder, "roles",
                platform == Platform.Pc ? slug : slug + "-" + WirenookPlatform.Name(platform));
            if (Directory.Exists(folder)) Directory.Delete(folder, true);

            var scene = ValidationScene.Open(out _);
            CassBuild.Measure(slug, out var built);
            try
            {
                UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(built, scene);
                var controller = (UnityEditor.Animations.AnimatorController)built.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers
                    .First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController;
                AnimationClip Of(string layer, string state) => controller.layers
                    .Where(candidate => candidate.name == layer)
                    .SelectMany(candidate => candidate.stateMachine.states)
                    .Where(candidate => candidate.state.name == state)
                    .Select(candidate => candidate.state.motion as AnimationClip)
                    .FirstOrDefault();

                var drawn = Of("Unseen", "Drawn");
                var spectre = Of("Presence Spectral", "Spectre");
                var asSpectre = Of("Unseen", "Drawn as a spectre");
                var asApparition = Of("Unseen", "Drawn as an apparition");
                var turn = Of("Signature", "Hue");
                if (drawn == null || spectre == null) return slug + " does not carry presence and the invisible switch.";

                var resting = built.GetComponentsInChildren<Renderer>(true).ToDictionary(renderer => renderer, renderer => renderer.sharedMaterials);
                CassPreview.SkinEveryRender(built);
                var cameras = ValidationScene.Cameras(scene).ToDictionary(camera => camera.name);
                var index = 0;

                // The clips, each read where it settles: a pop's scale at its end, a hue at the colour asked for.
                void Picture(string label, float hue, params AnimationClip[] clips)
                {
                    foreach (var pair in resting)
                    {
                        pair.Key.sharedMaterials = pair.Value;
                        pair.Key.SetPropertyBlock(null);
                    }

                    var held = CassPreview.AllOff(CassPreview.Toggles(built));
                    foreach (var clip in new[] { turn }.Concat(clips).Where(clip => clip != null))
                    {
                        var settled = clip == turn || clip == spectre ? hue * clip.length : clip.length;
                        foreach (var binding in AnimationUtility.GetCurveBindings(clip))
                        {
                            if (binding.type == typeof(Animator)) continue;
                            held[binding] = AnimationUtility.GetEditorCurve(clip, binding).Evaluate(settled);
                        }

                        foreach (var binding in AnimationUtility.GetObjectReferenceCurveBindings(clip))
                        {
                            var target = built.transform.Find(binding.path);
                            var renderer = target != null ? target.GetComponent<Renderer>() : null;
                            var keys = AnimationUtility.GetObjectReferenceCurve(clip, binding);
                            var start = binding.propertyName.IndexOf('[');
                            if (renderer == null || keys.Length == 0 || start < 0) continue;
                            var slot = int.Parse(binding.propertyName.Substring(start + 1).TrimEnd(']'));
                            var materials = renderer.sharedMaterials;
                            if (slot < materials.Length) materials[slot] = keys[0].value as Material;
                            renderer.sharedMaterials = materials;
                        }
                    }

                    CassPreview.Sample(built, CassPreview.StandClip, 0f, held);
                    foreach (var camera in new[] { "Three-Quarter", "Upper Body" })
                        ContactSheets.Capture(cameras[camera], Path.Combine(folder, "roles", index++.ToString("000") + " " + camera + ", " + label + ".png"));
                    // Over the head: the face's camera, raised and drawn back so the eye and the ear are in frame.
                    var face = cameras["Face"];
                    var place = face.transform.position;
                    var facing = face.transform.rotation;
                    face.transform.position = place + Vector3.up * 0.26f - face.transform.forward * 0.9f;
                    ContactSheets.Capture(face, Path.Combine(folder, "roles", index++.ToString("000") + " Head, " + label + ".png"));
                    face.transform.SetPositionAndRotation(place, facing);
                }

                Picture("as it is, shown to you", 0f, drawn);
                Picture("a spectre, hidden from every player", 0.6f, asSpectre, spectre);
                if (asApparition != null && Of("Presence Spectral", "Apparition") != null) Picture("an apparition, shown to some players", 0f, asApparition);
                foreach (var (eye, ear, says) in new[]
                         {
                             ("Yes", "Yes", "sees and hears you"),
                             ("IfChosen", "IfChosen", "sees and hears you if you chose them"),
                             ("No", "No", "neither sees nor hears you"),
                             ("Yes", "No", "sees you and does not hear you"),
                         })
                {
                    var eyeClip = Of("Presence Sees You", eye);
                    var earClip = Of("Presence Hears You", ear);
                    if (eyeClip == null || earClip == null) continue;
                    Picture("over the head, " + says, 0f, drawn, eyeClip, earClip);
                }

                ContactSheets.Compose(folder);
                return Path.GetFullPath(folder);
            }
            finally
            {
                Object.DestroyImmediate(built);
                AvatarProcessor.CleanTemporaryAssets();
            }
        }
    }
}
