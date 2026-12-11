using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using VRC.Dynamics;
using VRC.SDK3.Dynamics.Contact.Components;
using Wirenook.Assets;
using Wirenook.Assets.Editor;

namespace Wirenook.Bot.Editor
{
    /// <summary>
    /// The robot does not like water. While it touches anything that sends
    /// VRChat's standard "Water" contact tag (a hot spring set down in the
    /// world, someone's water gun), its screen shorts out now and then: the
    /// error screen flickers across the face for a fraction of a second, at
    /// uneven intervals. Out of the water it dries off for a few seconds,
    /// with one last flicker.
    ///
    /// Two halves. The sensor and the screen are the robot's own (bot-root,
    /// every variant of it): the error screen is a sprite of the face
    /// (<c>face.bluescreen</c>), which only the face's own layer may touch, so
    /// the flickers are states of that layer and cost nothing for rank.
    /// Sparks and smoke from the monitor, with a quiet crackle, are a
    /// feature of their own (<see cref="SparksPrefab"/>): two particle
    /// systems are two material slots, and wirenook-bot has none to spare at
    /// Good, so a variant that can afford them lists the feature. Its layer
    /// runs the same cycle as the screen's (<see cref="Cycle"/>), from the
    /// same moment, so a burst of sparks lands on a flicker.
    ///
    /// Nothing is synced. Every client feels the contact for itself and
    /// runs the cycle on its own; who sees which flicker a moment early does
    /// not matter.
    /// </summary>
    internal static class BotWater
    {
        /// <summary>On while the robot touches water: the sensor's parameter, not synced.</summary>
        public const string Wet = "WN/Bot/Wet";

        public const string SparksPrefab = BotBuild.Package + "/Prefabs/Bot Water Sparks.prefab";
        private const string Generated = BotBuild.Package + "/Generated/Water";

        private const string SensorName = "Water Sensor";
        private const string SparksName = "Water Sparks";
        private const string SmokeName = "Water Smoke";

        /// <summary>The emission rate a particle system is animated by.</summary>
        internal const string EmissionRate = "EmissionModule.rateOverTime.scalar";

        /// <summary>How hard a fault hits: the screen's flicker, and how much it sparks and smokes.</summary>
        private sealed class Fault
        {
            public string Name;

            /// <summary>Time and weight of the error screen, held until the next key.</summary>
            public (float time, float weight)[] Flicker;

            public float Seconds;
            public float Sparks;
            public float Smoke;
        }

        private static readonly Fault Blip = new Fault
        {
            Name = "blip", Seconds = 0.3f, Sparks = 30f, Smoke = 4f,
            Flicker = new[] { (0f, 100f), (0.06f, 0f), (0.13f, 55f), (0.19f, 0f) },
        };

        private static readonly Fault Stutter = new Fault
        {
            Name = "stutter", Seconds = 0.45f, Sparks = 45f, Smoke = 6f,
            Flicker = new[] { (0f, 100f), (0.08f, 0f), (0.14f, 100f), (0.26f, 30f), (0.32f, 0f) },
        };

        private static readonly Fault Crackle = new Fault
        {
            Name = "crackle", Seconds = 0.7f, Sparks = 60f, Smoke = 9f,
            Flicker = new[] { (0f, 100f), (0.1f, 0f), (0.16f, 100f), (0.34f, 60f), (0.4f, 100f), (0.55f, 0f) },
        };

        /// <summary>
        /// The wet cycle: calm for a while, then a fault, round and round.
        /// Uneven on purpose, and mostly calm: a short now and then, not a
        /// strobe.
        /// </summary>
        private static readonly (float calm, Fault fault)[] Cycle =
        {
            (0.6f, Blip), (2.6f, Stutter), (3.8f, Blip), (1.7f, Crackle), (4.4f, Blip),
        };

        /// <summary>Seconds of drying off after leaving the water, and when in it the last flicker comes.</summary>
        private const float DrySeconds = 3.5f, LastFlickerAt = 1.3f;

        /// <summary>Smoke while wet and calm, and while drying, in puffs a second.</summary>
        private const float WetSmoke = 1.2f, DryingSmoke = 0.8f;

        // ---------------------------------------------------------------
        // The robot's own half: the sensor, and the face's layer.

        /// <summary>
        /// The sensor, on the hips: a capsule from the feet to the chin that
        /// feels any Water sender, the wearer's own included (their hot
        /// spring), and everyone else's.
        /// </summary>
        public static void Sensor(GameObject root)
        {
            var animator = root.GetComponent<Animator>();
            var hips = animator != null && animator.isHuman ? animator.GetBoneTransform(HumanBodyBones.Hips) : null;
            if (hips == null)
                hips = root.GetComponentsInChildren<Transform>(true).FirstOrDefault(transform => transform.name == "Hips")
                       ?? throw new InvalidOperationException("The robot has no hips to hang its water sensor on.");
            var holder = hips.Find(SensorName)?.gameObject ?? new GameObject(SensorName);
            holder.transform.SetParent(hips, false);
            // Upright and centred at the middle of the figure while it stands at rest.
            var height = root.GetComponentsInChildren<Transform>(true).First(transform => transform.name == "Head").position.y + 0.25f;
            holder.transform.position = root.transform.position + Vector3.up * (height * 0.5f);
            holder.transform.rotation = root.transform.rotation;

            var receiver = FeaturePrefab.Ensure<VRCContactReceiver>(holder);
            receiver.shapeType = ContactBase.ShapeType.Capsule;
            receiver.radius = 0.3f;
            receiver.height = height;
            receiver.position = Vector3.zero;
            receiver.rotation = Quaternion.identity;
            receiver.collisionTags = new List<string> { "Water" };
            receiver.allowSelf = true;
            receiver.allowOthers = true;
            // Every client feels for itself; nothing is synced.
            receiver.localOnly = false;
            receiver.receiverType = ContactReceiver.ReceiverType.Constant;
            receiver.parameter = Wet;
        }

        /// <summary>
        /// The face's own layer, which holds the error screen: shown while
        /// the wearer is away, flickered by the wet cycle, and hidden
        /// otherwise. Away wins over wet.
        /// </summary>
        public static void FaceLayer(ControllerBuilder fx, string mesh)
        {
            fx.Bool(Wet);
            var layer = fx.Layer("Away Face");
            AnimationClip Screen(string name, float seconds, AnimationCurve curve) =>
                fx.Clip("face " + name, clip => clip.Blendshape(mesh, "face.bluescreen", curve).Hold(seconds));

            var here = layer.State("Here", fx.Clip("face here", clip => clip.Blendshape(mesh, "face.bluescreen", 0f)));
            var away = layer.State("Away", fx.Clip("face away", clip => clip.Blendshape(mesh, "face.bluescreen", 100f)));
            var wet = WetStates(layer, (name, seconds, fault) =>
                Screen(name, seconds, fault == null ? AnimationCurve.Constant(0f, seconds, 0f) : Stepped(fault.Flicker, seconds)));
            var drying = layer.State("Drying", Screen("drying", DrySeconds, Stepped(
                Blip.Flicker.Select(key => (key.time + LastFlickerAt, key.weight)).Prepend((0f, 0f)).ToArray(), DrySeconds)));

            void ToAway(StateBuilder from) => from.To(away).IfTrue(WirenookSignals.Afk).Or().IfTrue(WirenookSignals.Away);
            ToAway(here);
            here.To(wet[0]).IfTrue(Wet);
            foreach (var state in wet) ToAway(state);
            Chain(wet, drying);
            ToAway(drying);
            drying.To(wet[0]).IfTrue(Wet);
            drying.To(here).AfterTime(1f);
            away.To(here).IfFalse(WirenookSignals.Afk).IfFalse(WirenookSignals.Away);
        }

        // ---------------------------------------------------------------
        // The feature: sparks and smoke.

        public static void RebuildSparks()
        {
            var sparksMaterial = ParticleMaterial(Generated + "/water-sparks.mat", "VRChat/Mobile/Particles/Additive", null);
            var smokeMaterial = ParticleMaterial(Generated + "/water-smoke.mat", "VRChat/Mobile/Particles/Alpha Blended", null);
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(BotBuild.ModelPath);
            var head = model.GetComponentsInChildren<Transform>(true).First(transform => transform.name == "Head");
            var screen = BotBuild.ScreenCentre();

            FeaturePrefab.Edit(SparksPrefab, root =>
            {
                // Mounted on the head, where the monitor is, at its pose relative to the head bone at rest.
                var mount = FeaturePrefab.Child(root, "Monitor");
                FeaturePrefab.AttachToBone(mount, HumanBodyBones.Head);
                mount.transform.localPosition = head.InverseTransformPoint(screen);
                mount.transform.localRotation = Quaternion.Inverse(head.rotation);

                // Sparks spit from the rim of the screen, forwards and out, and fall.
                var sparks = Particles(FeaturePrefab.Child(mount, SparksName), sparksMaterial, 24, (main, shape) =>
                {
                    main.startLifetime = new ParticleSystem.MinMaxCurve(0.2f, 0.45f);
                    main.startSpeed = new ParticleSystem.MinMaxCurve(0.8f, 1.8f);
                    main.startSize = new ParticleSystem.MinMaxCurve(0.012f, 0.022f);
                    main.startColor = new ParticleSystem.MinMaxGradient(new Color(1f, 0.85f, 0.35f), new Color(1f, 1f, 0.9f));
                    main.gravityModifier = 1.2f;
                    main.simulationSpace = ParticleSystemSimulationSpace.World;
                    shape.shapeType = ParticleSystemShapeType.BoxEdge;
                    shape.scale = new Vector3(0.36f, 0.26f, 0.02f);
                    shape.randomDirectionAmount = 0.6f;
                });
                var fade = sparks.colorOverLifetime;
                fade.enabled = true;
                fade.color = Fading(new Color(1f, 0.6f, 0.15f), 1f);

                // Smoke rises from the top of the monitor, in grey squares that grow and thin out.
                var smokeHolder = FeaturePrefab.Child(mount, SmokeName);
                smokeHolder.transform.localPosition = new Vector3(0f, 0.15f, -0.08f);
                smokeHolder.transform.localRotation = Quaternion.Euler(-90f, 0f, 0f);
                var smoke = Particles(smokeHolder, smokeMaterial, 20, (main, shape) =>
                {
                    main.startLifetime = new ParticleSystem.MinMaxCurve(1.4f, 2.2f);
                    main.startSpeed = new ParticleSystem.MinMaxCurve(0.12f, 0.28f);
                    main.startSize = new ParticleSystem.MinMaxCurve(0.035f, 0.06f);
                    main.startColor = new ParticleSystem.MinMaxGradient(new Color(0.3f, 0.3f, 0.32f), new Color(0.55f, 0.55f, 0.58f));
                    main.gravityModifier = -0.02f;
                    main.simulationSpace = ParticleSystemSimulationSpace.World;
                    shape.shapeType = ParticleSystemShapeType.Cone;
                    shape.angle = 12f;
                    shape.radius = 0.08f;
                });
                var grow = smoke.sizeOverLifetime;
                grow.enabled = true;
                grow.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0f, 1f, 1f, 2.6f));
                var thin = smoke.colorOverLifetime;
                thin.enabled = true;
                thin.color = Fading(Color.white, 0.55f);

                WirenookSounds.Source(root);
                var sparksPath = FeaturePrefab.PathTo(root, sparks.transform);
                var smokePath = FeaturePrefab.PathTo(root, smoke.transform);
                var soundPath = FeaturePrefab.PathTo(root, root.transform.Find(WirenookSounds.SourceName));

                var fx = ControllerBuilder.Rebuild(Generated + "/water-sparks-fx.controller");
                fx.Bool(Wet);
                var layer = fx.Layer("Water Sparks");
                AnimationClip Emit(string name, float seconds, float sparkRate, float smokeRate) => fx.Clip("sparks " + name, clip => clip
                    .Curve(sparksPath, typeof(ParticleSystem), EmissionRate, sparkRate > 0f
                        ? Stepped(new[] { (0f, sparkRate), (seconds * 0.6f, 0f) }, seconds)
                        : AnimationCurve.Constant(0f, seconds, 0f))
                    .Curve(smokePath, typeof(ParticleSystem), EmissionRate, AnimationCurve.Constant(0f, seconds, smokeRate)));

                var dry = layer.State("Dry", Emit("dry", 1f / 60f, 0f, 0f));
                var wet = WetStates(layer, (name, seconds, fault) =>
                    fault == null ? Emit(name, seconds, 0f, WetSmoke) : Emit(name, seconds, fault.Sparks, fault.Smoke));
                foreach (var state in wet.Where((state, index) => index % 2 == 1))
                    WirenookSounds.PlayOnEnter(state, soundPath, "crackle", WirenookSounds.Volume * 0.35f);
                var drying = layer.State("Drying", fx.Clip("sparks drying", clip => clip
                    .Curve(sparksPath, typeof(ParticleSystem), EmissionRate,
                        Stepped(new[] { (0f, 0f), (LastFlickerAt, Blip.Sparks), (LastFlickerAt + Blip.Seconds * 0.6f, 0f) }, DrySeconds))
                    .Curve(smokePath, typeof(ParticleSystem), EmissionRate, AnimationCurve.Constant(0f, DrySeconds, DryingSmoke))));

                dry.To(wet[0]).IfTrue(Wet);
                Chain(wet, drying);
                drying.To(wet[0]).IfTrue(Wet);
                drying.To(dry).AfterTime(1f);
                fx.Save();

                FeaturePrefab.Merge(root, fx.Controller);
                // Particles are two material slots: PC only, and only where the variant has room.
                // On an avatar's picture it is shown with the hot spring, the water it comes with.
                FeaturePrefab.Describe(root, "water-sparks", "Sparks in water", "trait-water", "", summaryIcon: "hot-spring", pcOnly: true);
            });
        }

        // ---------------------------------------------------------------
        // Shared by both layers, so that they keep time with each other.

        /// <summary>
        /// The states of the wet cycle, in order: a calm then its fault, for
        /// each entry of <see cref="Cycle"/>, each running its clip once and
        /// handing on to the next; the last hands back to the first.
        /// </summary>
        private static List<StateBuilder> WetStates(LayerBuilder layer, Func<string, float, Fault, AnimationClip> clip)
        {
            var states = new List<StateBuilder>();
            for (var i = 0; i < Cycle.Length; i++)
            {
                var (calm, fault) = Cycle[i];
                states.Add(layer.State("Wet " + (i + 1), clip("wet " + (i + 1), calm, null)));
                states.Add(layer.State("Short " + (i + 1) + " (" + fault.Name + ")", clip("short " + (i + 1) + " " + fault.Name, fault.Seconds, fault)));
            }
            for (var i = 0; i < states.Count; i++) states[i].To(states[(i + 1) % states.Count]).AfterTime(1f);
            return states;
        }

        /// <summary>Out of the water, any state of the cycle goes to drying off.</summary>
        private static void Chain(List<StateBuilder> wet, StateBuilder drying)
        {
            foreach (var state in wet) state.To(drying).IfFalse(Wet);
        }

        /// <summary>A curve that holds each value until the next key, and the last until <paramref name="seconds"/>.</summary>
        internal static AnimationCurve Stepped((float time, float value)[] keys, float seconds)
        {
            var curve = new AnimationCurve(keys.Select(key => new Keyframe(key.time, key.value)).ToArray());
            curve.AddKey(new Keyframe(seconds, keys.Last().value));
            for (var i = 0; i < curve.length; i++)
            {
                AnimationUtility.SetKeyLeftTangentMode(curve, i, AnimationUtility.TangentMode.Constant);
                AnimationUtility.SetKeyRightTangentMode(curve, i, AnimationUtility.TangentMode.Constant);
            }
            return curve;
        }

        /// <summary>A colour over a particle's life that starts at full and fades out, tinting towards <paramref name="end"/>.</summary>
        internal static ParticleSystem.MinMaxGradient Fading(Color end, float startAlpha)
        {
            var gradient = new Gradient();
            gradient.SetKeys(
                new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(end, 1f) },
                new[] { new GradientAlphaKey(startAlpha, 0f), new GradientAlphaKey(startAlpha * 0.7f, 0.5f), new GradientAlphaKey(0f, 1f) });
            return new ParticleSystem.MinMaxGradient(gradient);
        }

        /// <summary>
        /// A particle system that rests at no emission (an animation gives it
        /// a rate), scales with its parents, casts no shadows, and draws
        /// with <paramref name="material"/>.
        /// </summary>
        internal static ParticleSystem Particles(GameObject holder, Material material, int maxParticles,
            Action<ParticleSystem.MainModule, ParticleSystem.ShapeModule> configure)
        {
            var particles = FeaturePrefab.Ensure<ParticleSystem>(holder);
            var main = particles.main;
            main.loop = true;
            main.playOnAwake = true;
            main.duration = 1f;
            main.maxParticles = maxParticles;
            main.scalingMode = ParticleSystemScalingMode.Hierarchy;
            var emission = particles.emission;
            emission.enabled = true;
            emission.rateOverTime = 0f;
            var shape = particles.shape;
            shape.enabled = true;
            configure(main, shape);

            var renderer = holder.GetComponent<ParticleSystemRenderer>();
            renderer.sharedMaterial = material;
            renderer.renderMode = ParticleSystemRenderMode.Billboard;
            renderer.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            return particles;
        }

        /// <summary>
        /// A material for particles in one of VRChat's own particle shaders,
        /// which every platform has. With no texture a particle is a plain
        /// square, which suits a robot drawn in pixels.
        /// </summary>
        internal static Material ParticleMaterial(string path, string shaderName, Texture texture)
        {
            var shader = Shader.Find(shaderName) ?? throw new InvalidOperationException("The shader \"" + shaderName + "\" is missing; is the VRChat SDK installed?");
            AssetFolders.Ensure(System.IO.Path.GetDirectoryName(path).Replace('\\', '/'));
            var material = AssetFolders.LoadOrCreate(path, () => new Material(shader));
            material.shader = shader;
            material.SetTexture("_MainTex", texture);
            EditorUtility.SetDirty(material);
            return material;
        }
    }
}
