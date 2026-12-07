using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using Wirenook.Assets.Editor;
using Wirenook.Locomotion.Editor;

namespace Wirenook.Bot.Editor
{
    /// <summary>
    /// The rocket motors on the robot's ankles. The model has a flame on a
    /// bone of its own under each shin (blender/bot, <c>boosters</c> in
    /// Spec/face.json): the bone at no size and the flame is gone into the
    /// nozzle, its Y longer and the flame is longer. This is the layer
    /// that sizes them, so that what holds the robot off the ground can be
    /// seen to: out while it stands or steps, lit while it slides (its
    /// "hover": sideways and at speed, <see cref="BotLocomotion"/>), lit
    /// going up in a jump, and lit for as long as flight is on.
    ///
    /// It reads what VRChat gives every animator, on every client
    /// (velocity, Upright, Grounded, Seated, AFK), and the flight switch,
    /// which is synced. So it costs no synced bits, and it is told when
    /// the body slides by the same numbers the body is.
    ///
    /// Over the ground the flame is short, because the ground is near: at
    /// the model's length it would go 4 cm into the floor under a robot
    /// hovering at the height it slides at. Flying it is the model's
    /// length hanging in place and longer the faster, up to nearly twice
    /// that: with nothing under it there is room, and at the model's length
    /// it was hard to see from across a room.
    /// </summary>
    public static class BotBoosters
    {
        public static readonly string[] Bones = { "Booster.L", "Booster.R" };

        /// <summary>Seconds one round of the flicker lasts; every clip is this long, so that blending between them does not stretch any.</summary>
        private const float Round = 0.4f;

        /// <summary>The flame's length, as a share of the model's: over the ground, flying in place, flying at a run, and flying faster.</summary>
        public const float OverGround = 0.6f, Hanging = 1f, Flying = 1.4f, Racing = 1.8f;

        /// <summary>The flame's length while it sinks with flight on: throttled back, not out.</summary>
        public const float Throttled = 0.5f;

        /// <summary>Sideways, the speed up to which it steps and its flames are out; they are full at <see cref="BotFrame.SlideSpeed"/>.</summary>
        private const float StepsAcross = 0.6f;

        // What VRChat gives every animator, and the flight switch.
        private const string VelocityX = "VelocityX", VelocityY = "VelocityY", VelocityZ = "VelocityZ", Upright = "Upright",
            Grounded = "Grounded", Seated = "Seated", Afk = WirenookSignals.Afk, Flight = FlightBuild.Enabled;

        /// <summary>Flying, how fast it is sinking where the flames are at their least, and where they are as for level flight: as the body's own tree has it.</summary>
        private const float Sinking = 2.5f, Level = 0.4f;

        /// <summary>Seconds a flame takes to light or go out when the state changes.</summary>
        private const float Fade = 0.15f;

        /// <summary>The flames' bones, by their paths from the model's root.</summary>
        public static string[] Paths()
        {
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(BotBuild.ModelPath);
            return Bones.Select(name =>
            {
                var bone = model.GetComponentsInChildren<Transform>(true).FirstOrDefault(transform => transform.name == name)
                           ?? throw new InvalidOperationException("The model has no bone named \"" + name + "\"; build it from blender/bot again.");
                return AnimationUtility.CalculateTransformPath(bone, model.transform);
            }).ToArray();
        }

        /// <summary>Puts the flames out on a copy of the model: it rests with them lit.</summary>
        public static void Rest(GameObject model)
        {
            foreach (var name in Bones)
            {
                // By the end of the name: a guest's bones are renamed when they are merged onto another skeleton.
                var bone = model.GetComponentsInChildren<Transform>(true).FirstOrDefault(transform => transform.name == name)
                           ?? throw new InvalidOperationException("The model has no bone named \"" + name + "\"; build it from blender/bot again.");
                bone.localScale = Vector3.zero;
            }
        }

        public static void Layer(ControllerBuilder fx, string layerName)
        {
            fx.Float(VelocityX).Float(VelocityY).Float(VelocityZ)
                .Float("VelocityMagnitude").Float(Upright, 1f).Bool(Grounded, true)
                .Bool(Seated).Bool(Flight);
            var paths = Paths();

            AnimationClip Burning(string name, float length, float width) => fx.Clip("boosters " + name, clip =>
            {
                for (var bone = 0; bone < paths.Length; bone++)
                {
                    var long_ = new AnimationCurve();
                    var wide = new AnimationCurve();
                    const int keys = 12;
                    for (var key = 0; key <= keys; key++)
                    {
                        // The same at the end as at the start, and the two flames out of step.
                        float turn = (key % keys) * 2f * Mathf.PI / keys + bone * 2.1f;
                        float flutter = 0.55f * Mathf.Sin(3f * turn) + 0.45f * Mathf.Sin(5f * turn + 1.3f);
                        long_.AddKey(key * Round / keys, length * (1f + 0.13f * flutter));
                        wide.AddKey(key * Round / keys, width * (1f - 0.06f * flutter));
                    }

                    clip.Curve(paths[bone], typeof(Transform), "m_LocalScale.x", wide)
                        .Curve(paths[bone], typeof(Transform), "m_LocalScale.y", long_)
                        .Curve(paths[bone], typeof(Transform), "m_LocalScale.z", wide);
                }

                clip.Loop();
            });

            var dark = fx.Clip("boosters out", clip =>
            {
                foreach (var path in paths)
                foreach (var axis in "xyz")
                    clip.Curve(path, typeof(Transform), "m_LocalScale." + axis, AnimationCurve.Constant(0f, Round, 0f));
                clip.Loop();
            });
            var low = Burning("over the ground", OverGround, 0.9f);
            var hanging = Burning("hanging", Hanging, 1f);
            var full = Burning("flying", Flying, 1.08f);
            var racing = Burning("racing", Racing, 1.15f);
            var idling = Burning("sinking", Throttled, 0.85f);

            // Over the ground, the grid the body's own tree is laid on: out
            // where it steps, lit from the next line out, where it slides.
            Motion Ground(string name, float walk, float skate, float slide)
            {
                var across = fx.Tree("boosters across " + name, VelocityX,
                    (-slide, low), (-StepsAcross, dark), (StepsAcross, dark), (slide, low));
                return fx.Tree("boosters along " + name, VelocityZ,
                    (-skate, low), (-walk, across), (walk, across), (skate, low));
            }

            var standing = Ground("standing", BotFrame.WalkSpeed, BotFrame.SkateSpeed, BotFrame.SlideSpeed);
            var crouching = Ground("crouching", BotFrame.CrouchWalkSpeed, BotFrame.CrouchSkateSpeed, BotFrame.CrouchSlideSpeed);
            // Lying down it crawls as VRChat has it crawl: nothing lit.
            var ground = fx.Tree("boosters on the ground", Upright,
                (0.41f, dark), (0.42f, crouching), (0.68f, crouching), (0.7f, standing));
            // A jump is a burn: lit going up, out by the top.
            var air = fx.Tree("boosters in the air", VelocityY, (0.2f, dark), (1.5f, full));
            var speeding = fx.Tree("boosters flying, by speed", "VelocityMagnitude", (0f, hanging), (4f, full), (7f, racing));
            var flying = fx.Tree("boosters flying", VelocityY, (-Sinking, idling), (-Level, speeding));

            var layer = fx.Layer(layerName);
            var onGround = layer.State("On the ground", ground);
            var inAir = layer.State("In the air", air);
            var inFlight = layer.State("Flying", flying);
            var off = layer.State("Out", dark);

            foreach (var from in new[] { onGround, inAir })
                from.To(inFlight).Fade(Fade).IfTrue(Flight).IfFalse(Seated).IfFalse(Afk);
            inFlight.To(onGround).Fade(Fade).IfFalse(Flight)
                .Or().IfTrue(Seated).Or().IfTrue(Afk);
            onGround.To(off).Fade(Fade).IfTrue(Seated).Or().IfTrue(Afk);
            off.To(onGround).Fade(Fade).IfFalse(Seated).IfFalse(Afk);
            onGround.To(inAir).Fade(Fade).IfFalse(Grounded).IfFalse(Flight)
                .IfFalse(Seated).IfFalse(Afk);
            inAir.To(onGround).Fade(Fade).IfTrue(Grounded)
                .Or().IfTrue(Seated).Or().IfTrue(Afk);
        }

        /// <summary>
        /// Plays the layer as VRChat would feed it and reads the flames'
        /// lengths back off the bones: out standing, stepping, sitting,
        /// away and lying down; lit sliding either way, going up in a
        /// jump, and with flight on, longer the faster.
        /// </summary>
        [MenuItem("Tools/Wirenook/Bot/Verify Boosters")]
        public static string Check()
        {
            var problems = new List<string>();
            var text = new StringBuilder();
            var root = AssetDatabase.LoadAssetAtPath<GameObject>(BotBuild.RootPath);
            var instance = UnityEngine.Object.Instantiate(root);
            instance.hideFlags = HideFlags.HideAndDontSave;
            try
            {
                var bones = Bones.Select(name => instance.GetComponentsInChildren<Transform>(true).First(transform => transform.name == name)).ToArray();
                if (bones.Any(bone => bone.localScale != Vector3.zero)) problems.Add("The robot's root rests with its flames lit.");
                var animator = instance.GetComponent<Animator>();
                animator.runtimeAnimatorController = AssetDatabase.LoadAssetAtPath<AnimatorController>(BotBuild.FxPath);
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                animator.Rebind();

                float Length((float x, float y, float z) velocity, float upright = 1f, bool grounded = true, bool seated = false, bool away = false, bool flight = false)
                {
                    animator.SetFloat(VelocityX, velocity.x);
                    animator.SetFloat(VelocityY, velocity.y);
                    animator.SetFloat(VelocityZ, velocity.z);
                    animator.SetFloat("VelocityMagnitude", new Vector3(velocity.x, velocity.y, velocity.z).magnitude);
                    animator.SetFloat(Upright, upright);
                    animator.SetBool(Grounded, grounded);
                    animator.SetBool(Seated, seated);
                    animator.SetBool(Afk, away);
                    animator.SetBool(Flight, flight);
                    // Long enough for two changes of state, then the mean over a round of the flicker.
                    for (var time = 0f; time < 1f; time += 1f / 60f) animator.Update(1f / 60f);
                    var sum = 0f;
                    var count = 0;
                    for (var time = 0f; time < Round; time += 1f / 60f, count++)
                    {
                        animator.Update(1f / 60f);
                        sum += bones.Sum(bone => bone.localScale.y) / bones.Length;
                    }

                    return sum / count;
                }

                void Expect(string what, float length, float least, float most)
                {
                    text.Append(what + " " + length.ToString("0.00") + "; ");
                    if (length < least - 0.03f || length > most + 0.03f)
                        problems.Add("The flames are " + length.ToString("0.00") + " of their length " + what + "; they should be " +
                                     (most <= 0f ? "out" : "between " + least.ToString("0.00") + " and " + most.ToString("0.00")) + ".");
                }

                Expect("standing", Length((0f, 0f, 0f)), 0f, 0f);
                Expect("walking", Length((0f, 0f, BotFrame.WalkSpeed)), 0f, 0f);
                Expect("stepping sideways", Length((StepsAcross, 0f, 0f)), 0f, 0f);
                Expect("sliding ahead", Length((0f, 0f, BotFrame.SkateSpeed)), OverGround, OverGround);
                Expect("sliding back", Length((0f, 0f, -BotFrame.SkateSpeed)), OverGround, OverGround);
                Expect("sliding sideways", Length((-BotFrame.SlideSpeed, 0f, 0f)), OverGround, OverGround);
                Expect("sprinting", Length((0f, 0f, 6f)), OverGround, OverGround);
                Expect("crouched, sliding", Length((0f, 0f, BotFrame.CrouchSkateSpeed), upright: 0.55f), OverGround, OverGround);
                Expect("crouched, walking", Length((0f, 0f, BotFrame.CrouchWalkSpeed), upright: 0.55f), 0f, 0f);
                Expect("lying down, crawling", Length((0f, 0f, 1f), upright: 0.3f), 0f, 0f);
                Expect("going up in a jump", Length((0f, 3f, 0f), grounded: false), Flying, Flying);
                Expect("coming down", Length((0f, -3f, 0f), grounded: false), 0f, 0f);
                Expect("sitting, the seat moving", Length((0f, 0f, 5f), seated: true), 0f, 0f);
                Expect("away, pushed along", Length((0f, 0f, 5f), away: true), 0f, 0f);
                Expect("flying in place", Length((0f, 0f, 0f), flight: true), Hanging, Hanging);
                Expect("flying at a run", Length((0f, 0f, 4f), flight: true), Flying, Flying);
                Expect("flying at 7 m/s", Length((0f, 0f, 7f), flight: true), Racing, Racing);
                Expect("flying, sinking", Length((0f, -3f, 0f), flight: true), Throttled, Throttled);
                Expect("flying, seated", Length((0f, 0f, 0f), seated: true, flight: true), 0f, 0f);
                Expect("standing again", Length((0f, 0f, 0f)), 0f, 0f);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(instance);
            }

            var report = "Boosters, the flames' length: " + text.ToString().TrimEnd(' ', ';') + "\n" +
                         (problems.Count == 0 ? "ok" : string.Join("\n", problems.Select(problem => "  " + problem)));
            if (problems.Count > 0) throw new InvalidOperationException(report);
            Debug.Log("[bot] " + report);
            return report;
        }
    }
}
