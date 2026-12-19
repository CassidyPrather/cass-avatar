using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Wirenook.Assets;
using Wirenook.Assets.Editor;
using Wirenook.WorldSync.Editor;

namespace Wirenook.Bot.Editor
{
    /// <summary>
    /// Three Calabi–Yau manifolds to set down in the world: the pictures of
    /// z1^n + z2^n = 1 for n = 3, 4 and 5 (a torus's, a K3 surface's and the
    /// quintic threefold's), a metre across, hung at chest height over the
    /// spot each is set down on, turning slowly. The graphics are
    /// net.wirenook.assets' (<see cref="CalabiYau"/>), which keeps them for
    /// anything else that wants them.
    ///
    /// Each surface lives in four dimensions, and what is drawn is its
    /// shadow in three. Turning that shadow round shows one shadow from
    /// every side; so each also turns in the plane of the picture's up and
    /// the direction the picture leaves out, which brings what was hidden
    /// into view and takes what was seen out of it: the surface flows
    /// through itself and comes back the other way up. That turn is two
    /// blendshapes of each (<see cref="CalabiYau.Moving"/>), exact at every
    /// angle; the slow turn about the vertical under it is its bone's.
    ///
    /// They are set down as everything left standing in the world is
    /// (world-sync's <see cref="Placer"/>): picked in the menu, aimed with
    /// the right hand in VR or the head at a desk, and set down with the
    /// button over the wrist or "Set down"; held in place for everyone,
    /// latecomers included. While one is being put down the wearer alone
    /// sees it, as a hologram.
    ///
    /// All three are one mesh in the shared palette's material, a bone
    /// each. Where one stands is synced; how far round it has turned,
    /// either way, is not, and every viewer's copy turns in its own time.
    /// With the turning switched off each rests the way it was set down,
    /// which is synced, as the picture in the books.
    /// </summary>
    internal static class BotManifolds
    {
        public const string Prefab = BotBuild.Package + "/Prefabs/Wirenook Manifolds.prefab";
        private const string Generated = BotBuild.Package + "/Generated/Manifolds";
        public const string MeshPath = Generated + "/manifolds.asset";
        public const string RendererName = "Manifolds";

        /// <summary>The coherence kit's lacquer for an ordinary mesh (Shaders/ManifoldLacquer.shader).</summary>
        private const string LacquerShader = "Wirenook/Bot/Manifold Lacquer";

        private const string Prefix = "WN/Manifold";

        /// <summary>Synced and saved: they turn.</summary>
        public const string Turning = "WN/Manifold/Turning";

        /// <summary>What can be set down: its name in the menu and the power of its equation.</summary>
        public static readonly (string name, int degree)[] Things = { ("Cubic", 3), ("Quartic", 4), ("Quintic", 5) };

        /// <summary>Metres from the ground to a manifold's middle, and from its middle to its farthest point.</summary>
        public const float Hover = 1.3f, Radius = 0.5f;

        /// <summary>Faces across and along each patch: 96 triangles a patch a side, 9,600 for the three.</summary>
        private const int Across = 6, Along = 8;

        /// <summary>Degrees each leans from upright, so that turning shows more than one side of it.</summary>
        private const float Lean = 20f;

        /// <summary>The mixing angle of the picture each rests as, and sets out from: the one in the books.</summary>
        private const float RestTurn = 45f;

        /// <summary>
        /// Seconds the clip that turns them takes to come round. Everything
        /// in it is a whole number of turns, so it loops without a seam.
        /// </summary>
        public const float LoopSeconds = 240f;

        /// <summary>
        /// Each one's turns in a loop, negative for the other way: through
        /// the hidden dimension (40, 48 and 60 seconds a turn, so no two
        /// keep step), and about the vertical (80 seconds, slower, so that
        /// what is seen changing is the shape).
        /// </summary>
        private static readonly (int hidden, int round)[] Turns = { (6, 3), (-5, -3), (4, 3) };

        /// <summary>The clip that turns them, in <see cref="FxPath"/>.</summary>
        public const string TurningClip = "manifolds turning";

        public const string FxPath = Generated + "/manifolds-fx.controller";

        /// <summary>Seconds one takes to settle back to rest when the turning is switched off.</summary>
        private const float SettleSeconds = 1.5f;

        /// <summary>How far ahead one goes when the hand points at nothing.</summary>
        private const float Ahead = 2f;

        public static string BoneName((string name, int degree) thing) => thing.name;
        public static string SpinName((string name, int degree) thing) => thing.name + " Spin";

        /// <summary>The two blendshapes that turn one through the hidden dimension: the cosine's and the sine's (<see cref="CalabiYau.Weights"/>).</summary>
        public static (string ahead, string aside) ShapeNames((string name, int degree) thing) => (thing.name + " Cos", thing.name + " Sin");

        private static CalabiYauOptions Options((string name, int degree) thing) =>
            new CalabiYauOptions { Degree = thing.degree, Across = Across, Along = Along, Radius = Radius, Turn = RestTurn };

        [MenuItem("Tools/Wirenook/Bot/Rebuild Manifolds")]
        public static void Rebuild()
        {
            AssetFolders.Ensure(Generated);
            Placer.Prepare();
            FeaturePrefab.Edit(Prefab, root =>
            {
                var ray = PlacerRay.Configure(root, Prefix, HumanBodyBones.RightHand);
                var placer = Placer.Configure(root, ray, new PlacerOptions
                {
                    Prefix = Prefix,
                    Layers = "Manifolds",
                    InFront = new Vector3(0f, 0f, Ahead),
                    // Both: the wrist and the button in VR, the menu's dial and "Set down" at a desk.
                    Hands = true,
                    Dial = true,
                    MenuSet = true,
                    Values = false,
                }, Things.Select(thing => new PlacerPlan(thing.name)).ToArray());

                // One mesh: a bone for each where it stands, and under it
                // the bone that carries it, which turns and is what pops
                // it in and out.
                var mesh = new ShapeMesh(WirenookPalette.Uv);
                var spins = new List<Transform>();
                for (var index = 0; index < Things.Length; index++)
                {
                    var stand = placer.Hold(BoneName(Things[index]), placer.Things[index]);
                    var spin = Placer.Bone(stand.gameObject, SpinName(Things[index]), new Vector3(0f, Hover, 0f));
                    spins.Add(spin);
                    mesh.On(spin).At(Vector3.zero, Quaternion.Euler(Lean, 0f, 0f));
                    var (ahead, aside) = ShapeNames(Things[index]);
                    CalabiYau.Add(mesh, Options(Things[index]), ahead, aside);
                    // A ring of light on the ground under it, to say where it stands.
                    mesh.At(new Vector3(0f, 0.02f - Hover, 0f)).Colour("glow-cyan").Ring(0.17f, 0.2f);
                }

                // In the coherence kit's lacquer, as the world's manifolds are: glass with a film on it
                // and a studio's lamps in it (net.wirenook.coherence, Manifold.cginc), its colours the
                // palette's. The avatar is PC only; the shader is not one Android or iOS would draw.
                var palette = AssetDatabase.LoadAssetAtPath<Material>(WirenookMaterials.PathFor(WirenookMaterials.Solid));
                var material = AssetFolders.LoadOrCreate(Generated + "/manifolds-lacquer.mat", () => new Material(Shader.Find(LacquerShader)));
                material.shader = Shader.Find(LacquerShader);
                material.mainTexture = palette.mainTexture;
                EditorUtility.SetDirty(material);
                var skin = mesh.Build(root, RendererName, MeshPath, material);
                // With its shapes at no weight a surface is no picture of
                // itself: each rests at the weights of the angle it sets out from.
                var rest = CalabiYau.Weights(0.0);
                foreach (var thing in Things)
                {
                    var (ahead, aside) = ShapeNames(thing);
                    skin.SetBlendShapeWeight(skin.sharedMesh.GetBlendShapeIndex(ahead), rest.ahead);
                    skin.SetBlendShapeWeight(skin.sharedMesh.GetBlendShapeIndex(aside), rest.aside);
                }

                // Drawn wherever its bones are, and the one in hand a hologram.
                placer.Reach(skin);
                // Reach does that by itself for the avatar's toon shader alone; the lacquer knows how too.
                placer.Hologram(skin);
                FeaturePrefab.Ensure<WirenookApart>(skin.gameObject);
                // The mark the wearer aims with and the button, in a small mesh of their own.
                placer.BuildShapes(Generated + "/manifolds-placer.asset");
                WirenookSounds.Source(root);

                var fx = ControllerBuilder.Rebuild(FxPath);
                fx.Bool("IsLocal").Bool(Turning, true);
                placer.AddLayers(fx);
                ray.AddLayers(fx, placer);

                // Out for everyone while it stands, and for the wearer while they put it down.
                for (var index = 0; index < Things.Length; index++)
                {
                    var thing = placer.Things[index];
                    PopToggle.Layer(fx, "Manifold " + Things[index].name, FeaturePrefab.PathTo(root, spins[index]),
                        on => on.IfTrue(thing.Placed).IfTrue(thing.On)
                            .Or().IfTrue("IsLocal").Equal(placer.Aim, thing.Slot)
                            .Or().IfTrue("IsLocal").Equal(placer.Arming, thing.Slot),
                        off => off.IfFalse(thing.Placed).IfFalse("IsLocal")
                            .Or().IfFalse(thing.Placed).NotEqual(placer.Aim, thing.Slot).NotEqual(placer.Arming, thing.Slot)
                            .Or().IfFalse(thing.On).IfFalse("IsLocal")
                            .Or().IfFalse(thing.On).NotEqual(placer.Aim, thing.Slot).NotEqual(placer.Arming, thing.Slot),
                        (clip, phase) =>
                        {
                            if (phase != "off") placer.KeepDrawn(clip);
                        });
                }

                // Turning: through the hidden dimension, which is the two
                // shapes' weights going round a circle, and about the
                // vertical under that, which is the bone. Each at its own
                // pace, and the quartic the other way. All set out from the
                // picture they rest as, so switching it on starts from there.
                var paths = spins.Select(spin => FeaturePrefab.PathTo(root, spin)).ToList();
                var skinPath = FeaturePrefab.PathTo(root, skin.transform);
                var turn = fx.Layer("Manifolds Turn");
                var still = turn.State("Still", fx.Clip("manifolds still", clip =>
                {
                    foreach (var path in paths) clip.Constant(path, typeof(Transform), "localEulerAnglesRaw.y", 0f);
                    foreach (var thing in Things)
                    {
                        var (ahead, aside) = ShapeNames(thing);
                        clip.Blendshape(skinPath, ahead, rest.ahead).Blendshape(skinPath, aside, rest.aside);
                    }
                }));
                var turning = turn.State("Turning", fx.Clip(TurningClip, clip =>
                {
                    for (var index = 0; index < paths.Count; index++)
                    {
                        clip.Curve(paths[index], typeof(Transform), "localEulerAnglesRaw.y", AnimationCurve.Linear(0f, 0f, LoopSeconds, 360f * Turns[index].round));
                        var (ahead, aside) = ShapeNames(Things[index]);
                        var (cosine, sine) = CalabiYau.Curves(LoopSeconds, Turns[index].hidden);
                        clip.Blendshape(skinPath, ahead, cosine).Blendshape(skinPath, aside, sine);
                    }

                    clip.Loop();
                }));
                still.To(turning).IfTrue(Turning);
                // Stopped, each settles back to the picture it rests as instead of jumping there.
                turning.To(still).IfFalse(Turning).Fade(SettleSeconds);
                fx.Save();

                FeaturePrefab.Merge(root, fx.Controller);
                FeaturePrefab.Parameters(root, placer.Parameters().Concat(ray.Parameters())
                    .Append(FeaturePrefab.SyncedBool(Turning, true, saved: true)).ToArray());
                FeaturePrefab.InstallMenu(root);
                FeaturePrefab.MenuFolder(root, "Manifolds", "manifolds");
                var order = new List<Transform>();
                for (var index = 0; index < Things.Length; index++)
                {
                    var aim = FeaturePrefab.Child(root, "Menu " + Things[index].name);
                    placer.MenuAim(aim, placer.Things[index], Things[index].name, "manifold-" + Things[index].name.ToLowerInvariant());
                    order.Add(aim.transform);
                }

                var set = FeaturePrefab.Child(root, "Menu Set");
                placer.MenuSet(set);
                order.Add(set.transform);
                order.Add(root.transform.Find("Menu Facing"));
                var turns = FeaturePrefab.Child(root, "Menu Turning");
                FeaturePrefab.MenuToggle(turns, "Turning", "spin", Turning);
                order.Add(turns.transform);
                var clear = FeaturePrefab.Child(root, "Menu Clear");
                placer.MenuClear(clear, "Clear All");
                order.Add(clear.transform);
                // In the menu in this order: aiming, setting down and turning to face, then the rest.
                order.RemoveAll(item => item == null);
                var first = order.Min(item => item.GetSiblingIndex());
                for (var index = 0; index < order.Count; index++) order[index].SetSiblingIndex(first + index);
                // Its menu folder's icon, which is also what stands for it on the avatar's picture.
                FeaturePrefab.Describe(root, "manifolds", "Calabi–Yau manifolds", "manifolds", "manifolds", 40, pcOnly: true);
            });
            AssetDatabase.SaveAssets();
            Debug.Log("[bot] Rebuilt the manifolds.");
        }

        /// <summary>
        /// What the editor can say of the built prefab: the mesh is the
        /// three surfaces and their rings and no more, every vertex of each
        /// is tagged with its own thing so the one in hand is the hologram,
        /// and the renderer reaches everywhere the placer does; and of the
        /// turn through the hidden dimension, that each has its two shapes,
        /// rests as a picture of itself, goes round a true circle at an
        /// even pace all the way round the clip, ends where it began, never
        /// comes farther from its middle than <see cref="Radius"/>, and
        /// keeps every patch joined to its neighbours.
        /// </summary>
        [MenuItem("Tools/Wirenook/Bot/Verify Manifolds")]
        private static void CheckMenu() => Debug.Log(Check());

        public static string Check()
        {
            var problems = new List<string>();
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(Prefab);
            if (prefab == null) return "FAILED\n  No prefab at " + Prefab + "; run Rebuild.";
            var skin = prefab.transform.Find(RendererName)?.GetComponent<SkinnedMeshRenderer>();
            if (skin == null || skin.sharedMesh == null) return "FAILED\n  The prefab has no renderer named " + RendererName + ".";

            var triangles = skin.sharedMesh.triangles.Length / 3;
            var expected = Things.Sum(thing => thing.degree * thing.degree * Across * Along * 4 + 24 * 4);
            if (triangles != expected) problems.Add("The mesh has " + triangles + " triangles; the three surfaces and their rings are " + expected + ".");

            var tags = new List<Vector2>();
            skin.sharedMesh.GetUVs(Hologram.Channel, tags);
            var weights = skin.sharedMesh.boneWeights;
            for (var index = 0; index < Things.Length; index++)
            {
                var bone = System.Array.FindIndex(skin.bones, candidate => candidate != null && candidate.name == SpinName(Things[index]));
                if (bone < 0)
                {
                    problems.Add("No bone carries the " + Things[index].name.ToLowerInvariant() + ".");
                    continue;
                }

                var own = Enumerable.Range(0, weights.Length).Where(vertex => weights[vertex].boneIndex0 == bone).ToList();
                var tagged = tags.Count == weights.Length
                    ? own.Count(vertex => Mathf.Approximately(tags[vertex].x, -(index + 1)) && Mathf.Approximately(tags[vertex].y, Hologram.Marker))
                    : 0;
                if (own.Count == 0 || tagged != own.Count)
                    problems.Add("The " + Things[index].name.ToLowerInvariant() + ": " + tagged + " of " + own.Count + " vertices are tagged as thing " + (index + 1) + ".");
            }

            Moves(skin, problems);
            if (skin.localBounds.extents.x < 100f) problems.Add("The renderer's bounds do not reach where the placer does.");
            if (skin.GetComponent<WirenookApart>() == null) problems.Add("The renderer is not marked as apart from the figure.");
            var text = "Manifolds: " + triangles + " triangles, " + skin.bones.Length + " bones, " + skin.sharedMesh.blendShapeCount +
                       " blendshapes, one material slot";
            return text + "\n" + (problems.Count == 0 ? "ok" : "FAILED\n  " + string.Join("\n  ", problems));
        }

        /// <summary>How many moments of the clip <see cref="Moves"/> looks at: one every two and a half seconds.</summary>
        private const int Moments = 96;

        /// <summary>
        /// The turn through the hidden dimension, as the mesh and the clip
        /// have it: read from the mesh's own blendshapes and the clip's own
        /// curves, with nothing taken from the code that made them.
        /// </summary>
        private static void Moves(SkinnedMeshRenderer skin, List<string> problems)
        {
            var mesh = skin.sharedMesh;
            var clip = AssetDatabase.LoadAllAssetsAtPath(FxPath).OfType<AnimationClip>().FirstOrDefault(candidate => candidate.name == TurningClip);
            if (clip == null)
            {
                problems.Add("No clip called \"" + TurningClip + "\" in " + FxPath + ".");
                return;
            }

            if (Mathf.Abs(clip.length - LoopSeconds) > 1e-3f || !clip.isLooping)
                problems.Add("The turning clip is " + clip.length + " s" + (clip.isLooping ? "" : " and does not loop") + "; it should loop every " + LoopSeconds + ".");

            var rest = mesh.vertices;
            var weights = mesh.boneWeights;
            var path = RendererName;
            for (var index = 0; index < Things.Length; index++)
            {
                var name = Things[index].name.ToLowerInvariant();
                var (ahead, aside) = ShapeNames(Things[index]);
                int shapeAhead = mesh.GetBlendShapeIndex(ahead), shapeAside = mesh.GetBlendShapeIndex(aside);
                if (shapeAhead < 0 || shapeAside < 0)
                {
                    problems.Add("The " + name + " has no blendshapes \"" + ahead + "\" and \"" + aside + "\" to turn it.");
                    continue;
                }

                var cosine = AnimationUtility.GetEditorCurve(clip, EditorCurveBinding.FloatCurve(path, typeof(SkinnedMeshRenderer), "blendShape." + ahead));
                var sine = AnimationUtility.GetEditorCurve(clip, EditorCurveBinding.FloatCurve(path, typeof(SkinnedMeshRenderer), "blendShape." + aside));
                if (cosine == null || sine == null)
                {
                    problems.Add("The turning clip does not move the " + name + "'s shapes.");
                    continue;
                }

                var bone = System.Array.FindIndex(skin.bones, candidate => candidate != null && candidate.name == SpinName(Things[index]));
                if (bone < 0) continue;
                Vector3[] byAhead = new Vector3[rest.Length], byAside = new Vector3[rest.Length], unused = new Vector3[rest.Length];
                mesh.GetBlendShapeFrameVertices(shapeAhead, 0, byAhead, unused, null);
                mesh.GetBlendShapeFrameVertices(shapeAside, 0, byAside, unused, null);
                // The bone's vertices in the order they were added: the surface,
                // patch by patch, a side at a time, row by row; then the ring
                // on the ground, which the shapes leave alone.
                var perSheet = (Across + 1) * (Along + 1);
                var patches = Things[index].degree * Things[index].degree;
                var own = Enumerable.Range(0, rest.Length).Where(vertex => weights[vertex].boneIndex0 == bone).ToList();
                var others = Enumerable.Range(0, rest.Length).Where(vertex => weights[vertex].boneIndex0 != bone);
                if (own.Count < patches * 2 * perSheet) continue;
                var moved = own.Take(patches * 2 * perSheet).ToList();
                var strays = own.Skip(moved.Count).Concat(others).Count(vertex => byAhead[vertex] != Vector3.zero || byAside[vertex] != Vector3.zero);
                if (strays > 0) problems.Add("The " + name + "'s shapes move " + strays + " vertices that are not its surface's.");
                if (moved.Max(vertex => byAhead[vertex].magnitude + byAside[vertex].magnitude) < 0.1f * Radius)
                    problems.Add("The " + name + "'s shapes hardly move it.");

                // Its middle: where its bone is in the mesh as it was bound.
                var middle = mesh.bindposes[bone].inverse.MultiplyPoint3x4(Vector3.zero);
                Vector3 At(int vertex, float weightAhead, float weightAside) =>
                    rest[vertex] + byAhead[vertex] * (weightAhead / 100f) + byAside[vertex] * (weightAside / 100f);
                float Farthest(float weightAhead, float weightAside) => moved.Max(vertex => (At(vertex, weightAhead, weightAside) - middle).magnitude);

                // At rest: the weights of an angle, and inside its size.
                float restAhead = skin.GetBlendShapeWeight(shapeAhead), restAside = skin.GetBlendShapeWeight(shapeAside);
                if (Mathf.Abs(new Vector2(restAhead - 50f, restAside - 50f).magnitude - 50f) > 0.05f)
                    problems.Add("The " + name + " rests at weights " + restAhead + " and " + restAside + ", which is no angle of its turn.");
                if (Mathf.Abs(cosine.Evaluate(0f) - restAhead) > 0.05f || Mathf.Abs(sine.Evaluate(0f) - restAside) > 0.05f)
                    problems.Add("The " + name + " does not set out from the picture it rests as.");

                // Round the clip: on the circle, at an even pace, inside its size.
                float offCircle = 0f, outside = 0f, uneven = 0f, low = 100f, high = 0f;
                var angles = new float[Moments + 1];
                for (var moment = 0; moment <= Moments; moment++)
                {
                    var time = LoopSeconds * moment / Moments;
                    float weightAhead = cosine.Evaluate(time), weightAside = sine.Evaluate(time);
                    low = Mathf.Min(low, Mathf.Min(weightAhead, weightAside));
                    high = Mathf.Max(high, Mathf.Max(weightAhead, weightAside));
                    offCircle = Mathf.Max(offCircle, Mathf.Abs(new Vector2(weightAhead - 50f, weightAside - 50f).magnitude - 50f));
                    outside = Mathf.Max(outside, Farthest(weightAhead, weightAside) - Radius);
                    angles[moment] = Mathf.Atan2(weightAside - 50f, weightAhead - 50f) * Mathf.Rad2Deg;
                }

                var step = 360f * Turns[index].hidden / Moments;
                for (var moment = 1; moment <= Moments; moment++)
                    uneven = Mathf.Max(uneven, Mathf.Abs(Mathf.DeltaAngle(angles[moment - 1] + step, angles[moment])));
                if (low < 0f || high > 100f) problems.Add("The " + name + "'s weights go from " + low + " to " + high + ", outside 0 to 100.");
                if (offCircle > 0.05f) problems.Add("The " + name + "'s weights leave the circle by " + offCircle + ": it is squashed on the way round.");
                if (uneven > 0.1f) problems.Add("The " + name + " is " + uneven + " degrees off an even " + Turns[index].hidden + " turns a loop.");
                if (outside > 1e-4f) problems.Add("The " + name + " comes " + (outside * 1000f).ToString("0.0") + " mm outside its " + Radius + " m.");

                // The loop's seam: the same place, and still moving the same way.
                var seam = moved.Max(vertex => (At(vertex, cosine.Evaluate(0f), sine.Evaluate(0f)) -
                                               At(vertex, cosine.Evaluate(LoopSeconds), sine.Evaluate(LoopSeconds))).magnitude);
                const float Beat = 1f / 90f;
                var jolt = moved.Max(vertex =>
                    ((At(vertex, cosine.Evaluate(Beat), sine.Evaluate(Beat)) - At(vertex, cosine.Evaluate(0f), sine.Evaluate(0f))) -
                     (At(vertex, cosine.Evaluate(LoopSeconds), sine.Evaluate(LoopSeconds)) -
                      At(vertex, cosine.Evaluate(LoopSeconds - Beat), sine.Evaluate(LoopSeconds - Beat)))).magnitude);
                if (seam > 1e-5f) problems.Add("The " + name + " jumps " + (seam * 1000f).ToString("0.000") + " mm where the clip loops.");
                if (jolt > 2e-5f) problems.Add("The " + name + " changes pace by " + (jolt * 1000f).ToString("0.000") + " mm a frame where the clip loops.");

                // Nothing tears: every vertex along a patch's two sides that
                // join it to its neighbours lies on a vertex of another
                // patch, at two angles a quarter turn apart, which between
                // them tell any two places of the surface apart.
                var front = Enumerable.Range(0, patches).SelectMany(patch => moved.Skip(patch * 2 * perSheet).Take(perSheet)).ToList();
                var first = front.Select(vertex => At(vertex, 100f, 50f)).ToArray();
                var second = front.Select(vertex => At(vertex, 50f, 100f)).ToArray();
                var loose = 0;
                for (var order = 0; order < front.Count; order++)
                {
                    var column = order % perSheet % (Across + 1);
                    if (column != 0 && column != Across) continue;
                    var met = false;
                    for (var other = 0; other < front.Count && !met; other++)
                        met = other / perSheet != order / perSheet && (first[other] - first[order]).sqrMagnitude < 1e-10f &&
                              (second[other] - second[order]).sqrMagnitude < 1e-10f;
                    if (!met) loose++;
                }

                if (loose > 0) problems.Add("The " + name + " has " + loose + " vertices along its patches' sides that no neighbour meets: it tears as it turns.");
            }
        }
    }
}
