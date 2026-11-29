using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Wirenook.Assets.Editor;
using Wirenook.Cass.Core;
using Wirenook.Cass.Editor;

namespace Wirenook.Bot.Editor
{
    /// <summary>
    /// The projected ears and tail take the mood of the face: a pose, a
    /// colour and, for some moods, a glitch, from Spec/expressions.json.
    ///
    /// A layer of its own after the two that MMD worlds silence, reading
    /// both hands by the face's own rule (the right hand wins while it holds
    /// an expression). The pose is the roots of the ear and tail chains
    /// turned about the avatar's axes, as cass's ears are; their PhysBones
    /// are marked as animated, so the sway is about the pose. The colour and
    /// the glitch are the accent properties of the wirenook toon shader,
    /// which only the hologram's material takes (ToonMaterial.Accent): set
    /// on the renderer, they leave the body alone and cost no material slot.
    /// On Android and iOS the hologram is drawn with the body's material
    /// (BotBuildPlugin), so there the ears only pose.
    /// </summary>
    internal static class BotEars
    {
        /// <summary>Seconds the ears take to move from one mood to the next.</summary>
        private const float Fade = 0.2f;

        private const string HologramMaterial = "bot-holo";

        private sealed class Mood
        {
            public string Pose;
            public Color Tint = new Color(1f, 1f, 1f, 0f);
            public float Glitch;
        }

        private static Mood Read(JToken entry)
        {
            var mood = new Mood { Pose = (string)entry?["ears"] };
            if (entry?["tint"] is JArray tint)
                mood.Tint = new Color((float)tint[0], (float)tint[1], (float)tint[2], (float)tint[3]);
            mood.Glitch = (float?)entry?["glitch"] ?? 0f;
            return mood;
        }

        /// <summary>
        /// Adds the layer to <paramref name="fx"/>. <paramref name="prefix"/>
        /// is the path from where the controller's paths start to the bot's
        /// model ("" on the bot itself). The controller needs GestureLeft and
        /// GestureRight; the away signals are declared here.
        /// </summary>
        internal static void Layer(ControllerBuilder fx, string layerName, string prefix)
        {
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(BotBuild.ModelPath)
                        ?? throw new FileNotFoundException("Export the model from Blender first (blender/bot/export_bot.py).", BotBuild.ModelPath);
            var spec = JObject.Parse(File.ReadAllText(BotBuild.Package + "/Spec/expressions.json"));
            var poses = spec["poses"] as JObject ?? new JObject();
            var expressions = spec["expressions"];
            var gestures = CassSpec.Gestures();
            var transforms = model.GetComponentsInChildren<Transform>(true);

            Transform Bone(string name) => transforms.FirstOrDefault(transform => transform.name == name)
                                           ?? throw new InvalidOperationException("The model has no bone named \"" + name + "\".");
            bool Exact(string name) => transforms.Any(transform => transform.name == name);

            // "Ear" is Ear.L and Ear.R, "Ear.001" is Ear.L.001 and Ear.R.001; a name the model has is that bone alone.
            IEnumerable<string> Names(string name)
            {
                if (Exact(name)) return new[] { name };
                var dot = name.IndexOf('.');
                var head = dot < 0 ? name : name.Substring(0, dot);
                var after = dot < 0 ? "" : name.Substring(dot);
                return new[] { head + ".L" + after, head + ".R" + after };
            }

            Dictionary<Transform, Vector3> Turns(string pose)
            {
                var turns = new Dictionary<Transform, Vector3>();
                if (pose == null) return turns;
                var entry = poses[pose] as JObject ?? throw new InvalidDataException("Spec/expressions.json has no pose \"" + pose + "\".");
                // Both sides first, so that a bone named for one side has the last word.
                foreach (var property in entry.Properties().OrderBy(property => Exact(property.Name) ? 1 : 0))
                {
                    var turn = new Vector3((float)property.Value[0], (float)property.Value[1], (float)property.Value[2]);
                    foreach (var name in Names(property.Name)) turns[Bone(name)] = turn;
                }

                return turns;
            }

            var moods = new Dictionary<string, Mood>();
            foreach (var id in gestures.Expressions.Keys)
                moods[id] = Read(expressions[id] ?? throw new InvalidDataException("Spec/expressions.json has no entry for cass's expression \"" + id + "\"."));
            var away = Read(spec["away"]);

            // Every clip writes every bone any mood turns, so no mood leaves another's bones where they were.
            var bones = poses.Properties().SelectMany(pose => ((JObject)pose.Value).Properties().SelectMany(bone => Names(bone.Name))).Distinct().OrderBy(name => name).Select(Bone).ToList();
            var holograms = model.GetComponentsInChildren<SkinnedMeshRenderer>(true)
                .Where(renderer => renderer.sharedMaterials.Any(material => material != null && material.name == HologramMaterial))
                .Select(renderer => Join(prefix, AnimationUtility.CalculateTransformPath(renderer.transform, model.transform)))
                .ToList();
            if (holograms.Count == 0) throw new InvalidOperationException("The model has no renderer wearing " + HologramMaterial + ".");

            AnimationClip Clip(string name, Mood mood) => fx.Clip("ears " + name, clip =>
            {
                var turns = Turns(mood.Pose);
                foreach (var bone in bones)
                {
                    turns.TryGetValue(bone, out var turn);
                    var rotation = Turned(model.transform, bone, turn);
                    var path = Join(prefix, AnimationUtility.CalculateTransformPath(bone, model.transform));
                    clip.Constant(path, typeof(Transform), "m_LocalRotation.x", rotation.x)
                        .Constant(path, typeof(Transform), "m_LocalRotation.y", rotation.y)
                        .Constant(path, typeof(Transform), "m_LocalRotation.z", rotation.z)
                        .Constant(path, typeof(Transform), "m_LocalRotation.w", rotation.w);
                }

                foreach (var path in holograms)
                {
                    clip.Material<SkinnedMeshRenderer>(path, ToonMaterial.AccentTint + ".r", mood.Tint.r)
                        .Material<SkinnedMeshRenderer>(path, ToonMaterial.AccentTint + ".g", mood.Tint.g)
                        .Material<SkinnedMeshRenderer>(path, ToonMaterial.AccentTint + ".b", mood.Tint.b)
                        .Material<SkinnedMeshRenderer>(path, ToonMaterial.AccentTint + ".a", mood.Tint.a)
                        .Material<SkinnedMeshRenderer>(path, ToonMaterial.AccentGlitch, mood.Glitch);
                }
            });

            fx.Bool(WirenookSignals.Afk).Bool(WirenookSignals.Away);
            var layer = fx.Layer(layerName);
            var neutral = layer.State("Neutral", Clip("neutral", new Mood()));
            var right = gestures.For(Hand.Right).OrderBy(pair => pair.Key).ToList();
            var left = gestures.For(Hand.Left).OrderBy(pair => pair.Key).ToList();

            var rest = layer.Any(neutral).Fade(Fade);
            foreach (var pair in right) rest.NotEqual("GestureRight", pair.Key);
            foreach (var pair in left) rest.NotEqual("GestureLeft", pair.Key);
            foreach (var pair in right)
            {
                var state = layer.State("Right " + gestures.Expressions[pair.Value].Label, Clip(pair.Value, moods[pair.Value]));
                layer.Any(state).Fade(Fade).Equal("GestureRight", pair.Key);
            }

            foreach (var pair in left)
            {
                var state = layer.State("Left " + gestures.Expressions[pair.Value].Label, Clip(pair.Value, moods[pair.Value]));
                var when = layer.Any(state).Fade(Fade).Equal("GestureLeft", pair.Key);
                foreach (var other in right) when.NotEqual("GestureRight", other.Key);
            }

            // Away, the ears hang whatever the hands are doing.
            foreach (var transition in layer.Machine.anyStateTransitions)
            {
                transition.AddCondition(UnityEditor.Animations.AnimatorConditionMode.IfNot, 0f, WirenookSignals.Afk);
                transition.AddCondition(UnityEditor.Animations.AnimatorConditionMode.IfNot, 0f, WirenookSignals.Away);
            }

            var gone = layer.State("Away", Clip("away", away));
            layer.Any(gone).Fade(0.5f).IfTrue(WirenookSignals.Afk).Or().IfTrue(WirenookSignals.Away);
            gone.To(neutral).Fade(0.5f).IfFalse(WirenookSignals.Afk).IfFalse(WirenookSignals.Away);
        }

        private static string Join(string prefix, string path) => string.IsNullOrEmpty(prefix) ? path : prefix + "/" + path;

        /// <summary>
        /// The local rotation that turns a bone, from where it rests, about
        /// the avatar's axes: forward, out from the middle (mirrored by side)
        /// and twist (mirrored too). The same turn as cass's ear poses.
        /// </summary>
        private static Quaternion Turned(Transform root, Transform bone, Vector3 turn)
        {
            // Unity avatars face +Z with their left at -X; a bone on the centre line counts as left.
            var side = root.InverseTransformPoint(bone.position).x > 1e-4f ? -1f : 1f;
            var delta = Quaternion.AngleAxis(turn.z * side, Vector3.up) *
                        Quaternion.AngleAxis(turn.y * side, Vector3.forward) *
                        Quaternion.AngleAxis(turn.x, Vector3.right);
            var rest = Quaternion.Inverse(root.rotation) * bone.rotation;
            return bone.localRotation * (Quaternion.Inverse(rest) * delta * rest);
        }
    }
}
