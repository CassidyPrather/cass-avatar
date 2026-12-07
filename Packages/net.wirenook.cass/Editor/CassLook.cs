using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using VRC.SDK3.Avatars.Components;

namespace Wirenook.Cass.Editor
{
    /// <summary>
    /// How a variant holds itself for its picture: a body pose from the
    /// SDK's sample animations, a hand shape for each hand, and states of
    /// the avatar's own FX layers (an expression, the ears that go with it,
    /// a mask). Spec/thumbnails.json names the looks and says which variant
    /// wears which.
    ///
    /// Nothing here is drawn or animated for the picture alone: a look can
    /// only show what the built avatar can do in a client, because it is put
    /// together from the clips its own controller plays.
    /// </summary>
    public sealed class CassLook
    {
        public const string SpecPath = CassSpec.Package + "/Spec/thumbnails.json";
        private const string ProxyFolder = "Packages/com.vrchat.avatars/Samples/AV3 Demo Assets/Animation/ProxyAnim";

        public string Name;

        /// <summary>One of the SDK's proxy clips, without "proxy_": stand_still, stand_wave.</summary>
        public string Body = "stand_still";

        /// <summary>How far through that clip, from 0 to 1.</summary>
        public float At;

        /// <summary>A hand shape for "Left" and for "Right", as the SDK's proxy_hands_ clips name them: peace, open, fist.</summary>
        public Dictionary<string, string> Hands = new Dictionary<string, string>();

        /// <summary>Humanoid muscles held at a value from -1 to 1, over whatever the body clip says.</summary>
        public Dictionary<string, float> Muscles = new Dictionary<string, float>();

        /// <summary>FX layer name to the state shown in it. A layer the build does not have is passed over.</summary>
        public Dictionary<string, string> States = new Dictionary<string, string>();

        /// <summary>Props taken out, by the name of their toggle ("Lantern"). One the build does not carry is passed over.</summary>
        public List<string> Props = new List<string>();

        /// <summary>Degrees the camera stands round to the side of straight ahead, and above level.</summary>
        public float Yaw = 20f;

        public float Pitch = 4f;

        /// <summary>
        /// How much of the height from the chest to the top of the head-wear
        /// the frame takes, from the chest up. Under 1 comes in closer and
        /// cuts the tips of tall ears.
        /// </summary>
        public float Height = 1f;

        /// <summary>The frame moved sideways, as a share of its width; positive is to the picture's right.</summary>
        public float Aside;

        /// <summary>The look Spec/thumbnails.json gives a variant, or the one of the variant it extends; null when neither has one.</summary>
        public static CassLook For(string slug)
        {
            var json = JObject.Parse(File.ReadAllText(SpecPath));
            var variants = CassSpec.Variants().Variants;
            var wears = (JObject)json["variants"] ?? new JObject();
            for (var at = variants.FirstOrDefault(variant => variant.Slug == slug); at != null;
                 at = at.Extends == null ? null : variants.FirstOrDefault(variant => variant.Slug == at.Extends))
            {
                var name = (string)wears[at.Slug];
                if (name != null) return Named(name);
            }

            return null;
        }

        public static CassLook Named(string name)
        {
            var json = JObject.Parse(File.ReadAllText(SpecPath));
            return Read(json, name, 0);
        }

        public static List<string> Names()
        {
            var json = JObject.Parse(File.ReadAllText(SpecPath));
            return ((JObject)json["looks"]).Properties().Select(property => property.Name).ToList();
        }

        private static CassLook Read(JObject json, string name, int depth)
        {
            if (!(json["looks"]?[name] is JObject token))
                throw new InvalidOperationException("Spec/thumbnails.json has no look named \"" + name + "\".");
            if (depth > 8) throw new InvalidOperationException("Spec/thumbnails.json: \"" + name + "\" is like a look that is like itself.");

            // A look that is "like" another starts as that one and changes what it names.
            var like = (string)token["like"];
            var look = like != null ? Read(json, like, depth + 1) : new CassLook();
            look.Name = name;
            look.Body = (string)token["body"] ?? look.Body;
            look.At = (float?)token["at"] ?? look.At;
            look.Yaw = (float?)token["yaw"] ?? look.Yaw;
            look.Pitch = (float?)token["pitch"] ?? look.Pitch;
            look.Height = (float?)token["height"] ?? look.Height;
            look.Aside = (float?)token["aside"] ?? look.Aside;
            foreach (var hand in (JObject)token["hands"] ?? new JObject()) look.Hands[hand.Key] = (string)hand.Value;
            foreach (var muscle in (JObject)token["muscles"] ?? new JObject()) look.Muscles[muscle.Key] = (float)muscle.Value;
            foreach (var state in (JObject)token["states"] ?? new JObject()) look.States[state.Key] = (string)state.Value;
            if (token["props"] != null) look.Props = token["props"].Select(prop => (string)prop).ToList();
            return look;
        }

        private static AnimationClip Proxy(string name)
        {
            var path = ProxyFolder + "/proxy_" + name + ".anim";
            var clip = AssetDatabase.LoadAssetAtPath<AnimationClip>(path);
            if (clip == null) throw new FileNotFoundException("The look \"" + name + "\" needs a clip the VRChat SDK's samples do not have.", path);
            return clip;
        }

        private static AnimatorController FxOf(GameObject built)
        {
            return built.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers
                .FirstOrDefault(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController as AnimatorController;
        }

        /// <summary>
        /// What this look asks for that a built avatar cannot give: a state
        /// that a layer it has lacks, or a body or hand clip the SDK's
        /// samples lack. A layer or prop the build does not have at all is
        /// not a problem; the look passes it over, so that one look serves a
        /// line of variants.
        /// </summary>
        public List<string> Problems(GameObject built)
        {
            var problems = new List<string>();
            var fx = FxOf(built);
            foreach (var asked in States)
            {
                var layer = fx == null ? null : fx.layers.FirstOrDefault(candidate => candidate.name == asked.Key);
                if (layer == null || layer.stateMachine.states.Any(child => child.state.name == asked.Value)) continue;
                problems.Add("The look \"" + Name + "\" asks layer \"" + asked.Key + "\" for the state \"" + asked.Value + "\"; it has " +
                             string.Join(", ", layer.stateMachine.states.Select(child => child.state.name)) + ".");
            }

            foreach (var clip in Hands.Values.Select(shape => "hands_" + shape).Append(Body))
            {
                if (AssetDatabase.LoadAssetAtPath<AnimationClip>(ProxyFolder + "/proxy_" + clip + ".anim") == null)
                    problems.Add("The look \"" + Name + "\" asks for proxy_" + clip + ", which the VRChat SDK's samples do not have.");
            }

            return problems;
        }

        /// <summary>
        /// Puts a built avatar in this look, with every prop put away. A
        /// look with <see cref="Problems"/> stops the picture.
        /// </summary>
        public void Apply(GameObject built)
        {
            var problems = Problems(built);
            if (problems.Count > 0) throw new InvalidOperationException(string.Join(" ", problems));
            CassPreview.SkinEveryRender(built);
            var toggles = CassPreview.Toggles(built);
            var held = CassPreview.AllOff(toggles);
            foreach (var toggle in toggles.Where(toggle => Props.Contains(toggle.Name))) Settled(held, toggle.On);
            var fx = FxOf(built);
            foreach (var asked in States)
            {
                var layer = fx == null ? null : fx.layers.FirstOrDefault(candidate => candidate.name == asked.Key);
                if (layer == null) continue;
                var state = layer.stateMachine.states.Select(child => child.state).First(candidate => candidate.name == asked.Value);
                // As the state is once it has settled: a clip that brings something in (a mask widening into
                // place) starts with it still away.
                var clip = ClipOf(state.motion);
                if (clip != null) Settled(held, clip);
            }

            var body = Proxy(Body);
            var pose = UnityEngine.Object.Instantiate(body);
            pose.hideFlags = HideFlags.HideAndDontSave;
            try
            {
                // The body clip as it stands at the chosen moment, so that the muscles and hands laid over it are
                // not sampled at a moment of their own.
                var time = Mathf.Clamp01(At) * body.length;
                foreach (var binding in AnimationUtility.GetCurveBindings(body))
                {
                    var value = AnimationUtility.GetEditorCurve(body, binding).Evaluate(time);
                    AnimationUtility.SetEditorCurve(pose, binding, AnimationCurve.Constant(0f, 1f, value));
                }

                foreach (var hand in Hands)
                {
                    var shape = Proxy("hands_" + hand.Value);
                    foreach (var binding in AnimationUtility.GetCurveBindings(shape))
                    {
                        if (binding.type != typeof(Animator) || !binding.propertyName.StartsWith(hand.Key + "Hand.", StringComparison.Ordinal)) continue;
                        AnimationUtility.SetEditorCurve(pose, binding,
                            AnimationCurve.Constant(0f, 1f, AnimationUtility.GetEditorCurve(shape, binding).Evaluate(0f)));
                    }
                }

                foreach (var muscle in Muscles)
                    pose.SetCurve("", typeof(Animator), muscle.Key, AnimationCurve.Constant(0f, 1f, muscle.Value));
                CassPreview.Sample(built, pose, 0f, held);
                Carry(built);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(pose);
            }
        }

        /// <summary>
        /// Puts whatever a parent constraint gives wholly to one place (a lamp that goes with the hand until it
        /// is set down) in that place. VRChat's constraints only solve while the game runs, so in a picture taken
        /// here such a thing would lie where it was built, at the avatar's feet.
        /// </summary>
        private static void Carry(GameObject built)
        {
            foreach (var constraint in built.GetComponentsInChildren<VRC.SDK3.Dynamics.Constraint.Components.VRCParentConstraint>(true))
            {
                if (!constraint.IsActive || constraint.FreezeToWorld || constraint.GlobalWeight < 1f) continue;
                var sources = Enumerable.Range(0, constraint.Sources.Count).Select(index => constraint.Sources[index])
                    .Where(source => source.SourceTransform != null && source.Weight > 0f).ToList();
                if (sources.Count != 1 || sources[0].Weight < 1f) continue;
                var target = constraint.TargetTransform != null ? constraint.TargetTransform : constraint.transform;
                var source = sources[0];
                target.SetPositionAndRotation(
                    source.SourceTransform.TransformPoint(source.ParentPositionOffset),
                    source.SourceTransform.rotation * Quaternion.Euler(source.ParentRotationOffset));
            }
        }

        private static void Settled(Dictionary<EditorCurveBinding, float> held, AnimationClip clip)
        {
            foreach (var binding in AnimationUtility.GetCurveBindings(clip))
                held[binding] = AnimationUtility.GetEditorCurve(clip, binding).Evaluate(clip.length);
        }

        /// <summary>The clip a state plays; of a blend tree, the first clip in it.</summary>
        private static AnimationClip ClipOf(Motion motion)
        {
            if (motion is AnimationClip clip) return clip;
            if (motion is BlendTree tree)
                return tree.children.Select(child => ClipOf(child.motion)).FirstOrDefault(found => found != null);
            return null;
        }
    }
}
