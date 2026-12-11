using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using VRC.Dynamics;
using VRC.SDK3.Dynamics.Contact.Components;
using Wirenook.Assets;
using Wirenook.Assets.Editor;
using Wirenook.WorldSync.Editor;

namespace Wirenook.Bot.Editor
{
    /// <summary>
    /// A hot spring to set down in the world, set down as everything left
    /// standing in the world is (world-sync's <see cref="Placer"/>): picked
    /// in the menu, aimed with the right hand in VR or the head at a desk,
    /// turned with the wrist or the menu's dial, and set down with the
    /// button over the wrist or "Set down"; held in place for everyone,
    /// latecomers included. While it is being put down the wearer alone
    /// sees it, as a hologram. Its water gives off VRChat's standard "Water"
    /// contact tag once it stands, so anything that minds water (the robot,
    /// see <see cref="BotWater"/>) feels it.
    ///
    /// The prefab is everything but the model. Its model is a bought asset
    /// that this repository may not hold: the variant that carries the
    /// feature names it under `local` in Spec/variants.json, by GUID, with
    /// `into` naming the slot here (<see cref="Slot"/>) and `materials` the
    /// two drawn here in its place. Only the model's geometry is used: its
    /// author's prefab, animator, menu and materials are not.
    ///
    /// The sizes below are of that model, as it imports (Portable Onsen by
    /// Dinny's Emporium): an island about 6.6 m across, grass at the level of
    /// its origin, a round pool about 4 m across in the middle whose floor
    /// is 0.22 m up and its surface 0.87 m, a canopy and a rock base under
    /// the island that its two shape keys fold away.
    /// </summary>
    internal static class BotOnsen
    {
        public const string Prefab = BotBuild.Package + "/Prefabs/Wirenook Onsen.prefab";
        private const string Generated = BotBuild.Package + "/Generated/Onsen";

        /// <summary>The object the variant's local model is put under (`into`).</summary>
        public const string Slot = "Onsen Model";

        /// <summary>The model's own name, which it keeps in the slot: the shape keys' curves are bound to it.</summary>
        private const string ModelName = "Onsen";

        public const string GroundMaterial = Generated + "/onsen-ground.mat";
        public const string WaterMaterial = Generated + "/onsen-water.mat";

        /// <summary>The spring while it is being put down: the avatar's toon shader, drawn as a spectre.</summary>
        public const string HologramMaterial = Generated + "/onsen-hologram.mat";

        private const string Prefix = "WN/Onsen";
        private const string Canopy = "WN/Onsen/Canopy";
        private const string Rock = "WN/Onsen/Rock";

        /// <summary>How far ahead it goes when the hand points at nothing: clear of the wearer's feet.</summary>
        private const float Ahead = 4.5f;

        /// <summary>The pool: its middle, the height of its floor and of its surface, and its radius inside the stones.</summary>
        private static readonly Vector3 PoolCentre = new Vector3(0f, 0f, 0.07f);
        private const float PoolFloor = 0.22f, PoolSurface = 0.87f, PoolRadius = 2.0f;

        public static void Rebuild()
        {
            Materials();
            var steamMaterial = BotWater.ParticleMaterial(Generated + "/onsen-steam.mat", "VRChat/Mobile/Particles/Alpha Blended",
                AssetDatabase.GetBuiltinExtraResource<Texture2D>("Default-Particle.psd"));

            Placer.Prepare();
            FeaturePrefab.Edit(Prefab, root =>
            {
                // The rig of a build that aimed with a fist and held the spring with a synced anchor of its own.
                foreach (var stale in new[] { "Carry", "Place", "Sync" })
                {
                    var old = root.transform.Find(stale);
                    if (old != null) Object.DestroyImmediate(old.gameObject);
                }

                var oldAim = root.transform.Find("Aim");
                if (oldAim != null && oldAim.Find("Mount") != null) Object.DestroyImmediate(oldAim.gameObject);

                var ray = PlacerRay.Configure(root, Prefix, HumanBodyBones.RightHand);
                var placer = Placer.Configure(root, ray, new PlacerOptions
                {
                    Prefix = Prefix,
                    Layers = "Onsen",
                    InFront = new Vector3(0f, 0f, Ahead),
                    // Both: the wrist and the button in VR, the menu's dial and "Set down" at a desk.
                    Hands = true,
                    Dial = true,
                    MenuSet = true,
                    Values = false,
                }, new PlacerPlan("Spring"));
                var spring = placer.Things[0];
                var onsen = placer.Hold("Onsen", spring).gameObject;
                FeaturePrefab.Child(onsen, Slot);
                var marks = placer.BuildShapes(Generated + "/onsen-placer.asset");
                WirenookSounds.Source(root);

                // The water, as capsules laid across the pool side by side,
                // each as long as the pool is wide where it lies. Its top is
                // a little above the surface; its bottom is under the floor,
                // where nobody is.
                var water = FeaturePrefab.Child(onsen, "Water");
                water.transform.localPosition = PoolCentre;
                const float radius = 0.5f;
                var rows = new[] { -1.5f, -0.5f, 0.5f, 1.5f };
                for (var i = 0; i < rows.Length; i++)
                {
                    var row = FeaturePrefab.Child(water, "Water " + (i + 1));
                    row.transform.localPosition = new Vector3(0f, PoolSurface + 0.05f - radius, rows[i]);
                    var sender = FeaturePrefab.Ensure<VRCContactSender>(row);
                    sender.shapeType = ContactBase.ShapeType.Capsule;
                    sender.radius = radius;
                    // A capsule's height counts its round ends.
                    sender.height = 2f * Mathf.Sqrt(PoolRadius * PoolRadius - rows[i] * rows[i]);
                    sender.position = Vector3.zero;
                    // Lying along the pool's width rather than standing.
                    sender.rotation = Quaternion.Euler(0f, 0f, 90f);
                    sender.collisionTags = new List<string> { "Water" };
                    // Everyone's avatar is to feel it, not the wearer's alone.
                    sender.localOnly = false;
                    sender.enabled = false;
                }

                // Steam off the water, faint and slow.
                var steamHolder = FeaturePrefab.Child(onsen, "Steam");
                steamHolder.transform.localPosition = PoolCentre + Vector3.up * PoolSurface;
                steamHolder.transform.localRotation = Quaternion.Euler(-90f, 0f, 0f);
                var steam = BotWater.Particles(steamHolder, steamMaterial, 24, (main, shape) =>
                {
                    main.startLifetime = new ParticleSystem.MinMaxCurve(3f, 4.5f);
                    main.startSpeed = new ParticleSystem.MinMaxCurve(0.1f, 0.25f);
                    main.startSize = new ParticleSystem.MinMaxCurve(0.5f, 0.9f);
                    main.startColor = new ParticleSystem.MinMaxGradient(new Color(1f, 1f, 1f, 0.16f), new Color(0.92f, 0.96f, 1f, 0.1f));
                    main.simulationSpace = ParticleSystemSimulationSpace.Local;
                    shape.shapeType = ParticleSystemShapeType.Circle;
                    shape.radius = PoolRadius * 0.85f;
                    shape.arc = 360f;
                });
                var emission = steam.emission;
                emission.rateOverTime = 4f;
                var swell = steam.sizeOverLifetime;
                swell.enabled = true;
                swell.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0f, 0.7f, 1f, 1.6f));
                var fade = steam.colorOverLifetime;
                fade.enabled = true;
                var gradient = new Gradient();
                gradient.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                    new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, 0.25f), new GradientAlphaKey(0f, 1f) });
                fade.color = new ParticleSystem.MinMaxGradient(gradient);
                // A slot of its own: PC only, where the variant is.
                FeaturePrefab.Ensure<WirenookPcOnly>(steamHolder);

                var fx = ControllerBuilder.Rebuild(Generated + "/onsen-fx.controller");
                fx.Bool(Canopy, true).Bool(Rock, true).Bool("IsLocal");
                placer.AddLayers(fx);
                ray.AddLayers(fx, placer);

                // Out for everyone while it stands, and for the wearer while they put it down.
                PopToggle.Layer(fx, "Onsen Shown", FeaturePrefab.PathTo(root, onsen.transform),
                    on => on.IfTrue(spring.Placed).IfTrue(spring.On)
                        .Or().IfTrue("IsLocal").Equal(placer.Aim, spring.Slot)
                        .Or().IfTrue("IsLocal").Equal(placer.Arming, spring.Slot),
                    off => off.IfFalse(spring.Placed).IfFalse("IsLocal")
                        .Or().IfFalse(spring.Placed).NotEqual(placer.Aim, spring.Slot).NotEqual(placer.Arming, spring.Slot)
                        .Or().IfFalse(spring.On).IfFalse("IsLocal")
                        .Or().IfFalse(spring.On).NotEqual(placer.Aim, spring.Slot).NotEqual(placer.Arming, spring.Slot));

                // A hologram while it is the wearer's alone: the model's own
                // materials are not the avatar's toon shader, so both are
                // swapped for one that is, drawn as a spectre.
                var model = FeaturePrefab.PathTo(root, onsen.transform) + "/" + Slot + "/" + ModelName;
                var solid = new[] { AssetDatabase.LoadAssetAtPath<Material>(GroundMaterial), AssetDatabase.LoadAssetAtPath<Material>(WaterMaterial) };
                var hologram = AssetDatabase.LoadAssetAtPath<Material>(HologramMaterial);
                AnimationClip Drawn(bool spectral) => fx.Clip(spectral ? "onsen hologram" : "onsen solid", clip =>
                {
                    for (var slot = 0; slot < solid.Length; slot++) clip.Swap<SkinnedMeshRenderer>(model, slot, spectral ? hologram : solid[slot]);
                });
                var drawn = fx.Layer("Onsen Spectre");
                var real = drawn.State("Solid", Drawn(false));
                var ghost = drawn.State("Hologram", Drawn(true));
                real.To(ghost).IfTrue("IsLocal").Equal(placer.Aim, spring.Slot)
                    .Or().IfTrue("IsLocal").Equal(placer.Arming, spring.Slot);
                ghost.To(real).IfFalse("IsLocal")
                    .Or().NotEqual(placer.Aim, spring.Slot).NotEqual(placer.Arming, spring.Slot);

                // The water is felt once it stands, not while it is carried
                // about on the end of the wearer's ray (and so over their own head).
                var waterPaths = water.transform.Cast<Transform>().Select(row => FeaturePrefab.PathTo(root, row)).ToList();
                AnimationClip Senders(bool on) => fx.Clip(on ? "onsen water on" : "onsen water off", clip =>
                {
                    foreach (var path in waterPaths) clip.Constant(path, typeof(VRCContactSender), "m_Enabled", on ? 1f : 0f);
                });
                var felt = fx.Layer("Onsen Water");
                var dry = felt.State("Off", Senders(false));
                var wet = felt.State("On", Senders(true));
                dry.To(wet).IfTrue(spring.On).IfTrue(spring.Placed).NotEqual(placer.Aim, spring.Slot);
                wet.To(dry).IfFalse(spring.On).Or().IfFalse(spring.Placed).Or().Equal(placer.Aim, spring.Slot);

                // The model's two shape keys: the canopy and the rock under the island.
                ShapeLayer(fx, "Onsen Canopy", Canopy, model, "HideCanopy");
                ShapeLayer(fx, "Onsen Rock", Rock, model, "HideRock");
                fx.Save();

                FeaturePrefab.Merge(root, fx.Controller);
                FeaturePrefab.Parameters(root, placer.Parameters().Concat(ray.Parameters())
                    .Prepend(FeaturePrefab.SyncedBool(Rock, true, saved: true))
                    .Prepend(FeaturePrefab.SyncedBool(Canopy, true, saved: true)).ToArray());
                FeaturePrefab.InstallMenu(root);
                FeaturePrefab.MenuFolder(root, "Hot Spring", "hot-spring");
                var aim = FeaturePrefab.Child(root, "Menu Set Down");
                placer.MenuAim(aim, spring, "Aim");
                var set = FeaturePrefab.Child(root, "Menu Set");
                placer.MenuSet(set);
                var shown = FeaturePrefab.Child(root, "Menu Shown");
                placer.MenuShown(shown, spring, "Shown");
                var canopy = FeaturePrefab.Child(root, "Menu Canopy");
                FeaturePrefab.MenuToggle(canopy, "Canopy", "canopy", Canopy);
                var rock = FeaturePrefab.Child(root, "Menu Rock");
                FeaturePrefab.MenuToggle(rock, "Rock Base", "rock-base", Rock);
                // In the menu in this order: aiming, setting down and turning, then the rest.
                var order = new[] { aim.transform, set.transform, root.transform.Find("Menu Facing"), shown.transform, canopy.transform, rock.transform };
                var first = order.Min(item => item.GetSiblingIndex());
                for (var i = 0; i < order.Length; i++) order[i].SetSiblingIndex(first + i);
                // Its menu folder's icon, which is also what stands for it on the avatar's picture.
                FeaturePrefab.Describe(root, "onsen", "Hot spring", "hot-spring", "hot_spring", 40);
            });
        }

        /// <summary>A layer that folds a shape key of the model away while a switch is off.</summary>
        private static void ShapeLayer(ControllerBuilder fx, string layerName, string parameter, string path, string shape)
        {
            var layer = fx.Layer(layerName);
            var shown = layer.State("Shown", fx.Clip(layerName.ToLowerInvariant() + " shown", clip => clip.Blendshape(path, shape, 0f)));
            var hidden = layer.State("Hidden", fx.Clip(layerName.ToLowerInvariant() + " hidden", clip => clip.Blendshape(path, shape, 100f)));
            shown.To(hidden).IfFalse(parameter);
            hidden.To(shown).IfTrue(parameter);
        }

        /// <summary>
        /// Two materials for the model in Unity's own lit particle shader,
        /// which takes its colour from the mesh's vertex colours, as the
        /// model is painted: the ground, rock, wood and stone, and the water,
        /// see-through and glossy. And a third for while the wearer puts
        /// it down: the avatar's toon material, drawn as a spectre.
        /// </summary>
        private static void Materials()
        {
            var shader = Shader.Find("Particles/Standard Surface") ?? throw new System.InvalidOperationException("Unity's shader \"Particles/Standard Surface\" is missing.");
            AssetFolders.Ensure(Generated);

            var ground = AssetFolders.LoadOrCreate(GroundMaterial, () => new Material(shader));
            ground.shader = shader;
            ground.SetColor("_Color", Color.white);
            ground.SetFloat("_Mode", 0f);
            ground.SetFloat("_Glossiness", 0.15f);
            ground.SetFloat("_Metallic", 0f);
            ground.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.One);
            ground.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.Zero);
            ground.SetFloat("_ZWrite", 1f);
            ground.DisableKeyword("_ALPHABLEND_ON");
            ground.renderQueue = -1;
            EditorUtility.SetDirty(ground);

            var water = AssetFolders.LoadOrCreate(WaterMaterial, () => new Material(shader));
            water.shader = shader;
            water.SetColor("_Color", new Color(0.45f, 0.72f, 0.85f, 0.75f));
            water.SetFloat("_Mode", 2f);
            water.SetFloat("_Glossiness", 0.93f);
            water.SetFloat("_Metallic", 0f);
            water.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
            water.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            water.SetFloat("_ZWrite", 0f);
            water.EnableKeyword("_ALPHABLEND_ON");
            water.renderQueue = (int)UnityEngine.Rendering.RenderQueue.Transparent;
            EditorUtility.SetDirty(water);

            // The avatar's own toon material, drawn as a spectre throughout.
            var toon = AssetDatabase.LoadAssetAtPath<Material>(WirenookMaterials.PathFor(WirenookMaterials.Solid));
            var hologram = AssetFolders.LoadOrCreate(HologramMaterial, () => new Material(toon));
            hologram.shader = toon.shader;
            hologram.CopyPropertiesFromMaterial(toon);
            hologram.SetFloat(Hologram.Spectral, 1f);
            // Written whether or not the material copied from has it saved, which goes by
            // when its shader was last imported: without this the file gained and lost a line from build to build.
            hologram.SetFloat(Hologram.Property, 0f);
            EditorUtility.SetDirty(hologram);
            AssetDatabase.SaveAssets();
        }
    }
}
