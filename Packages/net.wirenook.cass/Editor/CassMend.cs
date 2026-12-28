using System;
using System.Collections.Generic;
using System.Linq;
using nadena.dev.modular_avatar.core;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using VRC.Dynamics;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Dynamics.PhysBone.Components;
using Wirenook.Assets.Editor;

namespace Wirenook.Cass.Editor
{
    /// <summary>
    /// Brings the avatar's PhysBones back when they have locked up.
    ///
    /// VRChat works a PhysBone out from where it was the frame before. If the
    /// avatar is somewhere absurd for one frame (a million metres off, or
    /// nowhere a number can say), a bone can come out with no length, and
    /// VRChat then passes over every bone that has none, for good. The first
    /// bone of a chain still follows the head; the ones after it sit in a
    /// heap at its end or are not drawn at all. People see ears and hair
    /// with the middle missing until the avatar is reset, each on their own
    /// machine. Switching the component off and on starts the chain afresh,
    /// which is all a reset does for it.
    ///
    /// So the build adds something that locks up when they do, and layers
    /// that watch it (<see cref="Build"/>): a few bones nobody sees, on a
    /// PhysBone that allows no swing. Their resting pose ticks back and
    /// forth, so while they work they are always exactly where they rest,
    /// and once they are passed over they stay behind. VRChat reports the angle
    /// between the two to the animator of everyone who sees the avatar, so
    /// everyone mends their own view of it, and nothing is synced.
    ///
    /// Whether a bone locks up hangs on how numbers happen to round, and the ears and the
    /// tail now and then do when the watched bones do not. They are also
    /// started afresh every so often, whatever the watch says
    /// (<see cref="RefreshLayer"/>). And a chain that is animated takes its rest from
    /// where its bones are, which once it has locked up is in a heap, so
    /// something has to hold them where they belong (<see cref="RestLayer"/>).
    /// </summary>
    public static class CassMend
    {
        /// <summary>The layer that switches the PhysBones off and on.</summary>
        public const string Layer = "Mend";

        /// <summary>The layer that keeps the watched bones ticking.</summary>
        public const string TickLayer = "Mend Tick";

        /// <summary>
        /// The layer that holds the bones of animated chains where they rest, those
        /// that no other clip places. Without this, such a bone stays in the heap for
        /// good once its chain has locked up:
        /// the chain reads the heap as its rest, and no switching off and on brings it back.
        /// </summary>
        public const string RestLayer = "Mend Rest";

        /// <summary>
        /// The layer that starts the ears and the tail afresh every <see cref="RefreshSeconds"/>,
        /// unless somebody is holding one or has posed it. At rest nothing is seen of it; in a
        /// run it is a twitch of the ears.
        /// </summary>
        public const string RefreshLayer = "Mend Refresh";

        public const float RefreshSeconds = 30f;

        /// <summary>The clip that switches every PhysBone off.</summary>
        public const string OffClip = "mend: physics off";

        private const string Prefix = "Mend/";

        /// <summary>
        /// The bones that are watched on: by others on the head, where the ears and
        /// the hair are; by the wearer on the neck, because VRChat shrinks the
        /// wearer's own head to nothing in their own view, and bones of no size are passed
        /// over too. A build with no room for both has the first only.
        /// </summary>
        private static readonly (HumanBodyBones bone, bool own)[] Watches = { (HumanBodyBones.Head, false), (HumanBodyBones.Neck, true) };

        /// <summary>
        /// Which way each watched bone lies, and how long it is in metres. Whether
        /// a bone locks up depends on its length, its direction and the
        /// distance, by how the numbers happen to round; these are the three
        /// that between them locked up at every distance and direction that broke the hair
        /// (Assets/Validation/Editor/StuckCheck.cs).
        /// </summary>
        private static readonly (Vector3 way, float length)[] Bones =
        {
            (new Vector3(0.5f, 0.7f, 0.6f), 0.1f),
            (new Vector3(0f, 1f, 0f), 0.03f),
            (new Vector3(-0.5f, 0.3f, -0.8f), 0.03f),
        };

        private const float Longest = 0.1f;

        /// <summary>How far the resting pose turns with each tick, in degrees, and how long it stays, in seconds.</summary>
        private const float TickAngle = 90f;
        private const float TickSeconds = 1f;

        /// <summary>
        /// The share of a half turn past which a watched bone counts as locked up. One that works
        /// reports nought; one of no length a half, and one left behind about as much.
        /// </summary>
        private const float Stuck = 0.25f;

        /// <summary>Every parameter a watch reports to, by the PhysBone parameter's name.</summary>
        public static string Parameter(HumanBodyBones bone) => Prefix + bone;

        /// <summary>
        /// Adds the watched bones and the layers to an avatar being built. Comes after
        /// whatever takes PhysBones off or puts them on, and before
        /// Modular Avatar, which merges the layers and follows objects it moves.
        /// </summary>
        /// <param name="tight">
        /// Whether the build is as near its rank's limit of PhysBone components as it
        /// can be: it goes without the wearer's own watch.
        /// </param>
        /// <param name="shareEars">Whether the two ears are to make do with one component, to pay for the watch (<see cref="ShareEars"/>).</param>
        public static void Build(GameObject avatar, bool tight, bool shareEars = false)
        {
            if (shareEars) ShareEars(avatar);
            OneToAnObject(avatar);
            var chains = avatar.GetComponentsInChildren<VRCPhysBone>(true).ToList();
            var animator = avatar.GetComponent<Animator>();
            if (chains.Count == 0 || animator == null || !animator.isHuman) return;

            var fx = ControllerBuilder.InMemory("mend");
            var watches = Watches.Where(watch => !(tight && watch.own) && animator.GetBoneTransform(watch.bone) != null).ToList();
            var ticking = new List<Transform>();
            foreach (var watch in watches)
            {
                chains.Add(Watch(animator.GetBoneTransform(watch.bone), Parameter(watch.bone), ticking));
                fx.Float(Parameter(watch.bone) + VRCPhysBoneBase.PARAM_ANGLE);
            }

            // Whatever swung a chain out of place is forgotten when it is switched off. For an
            // animated one the clips see to that, by the next frame; put back by the component
            // it would show for a frame as it was built, and not in its pose.
            foreach (var chain in chains) chain.resetWhenDisabled = !chain.isAnimated;

            fx.Bool("IsLocal");
            string Path(Component part) => AnimationUtility.CalculateTransformPath(part.transform, avatar.transform);
            var animated = chains.Where(chain => chain.isAnimated && !chain.parameter.StartsWith(Prefix, StringComparison.Ordinal)).ToList();
            Rest(avatar, fx, animated, Path);
            Refresh(fx, animated, Path);

            fx.Layer(TickLayer).State("Tick", fx.Clip("mend: tick", clip =>
            {
                foreach (var bone in ticking) Tick(clip.Loop(), Path(bone), bone.localRotation);
            }));

            var layer = fx.Layer(Layer);
            var watching = layer.State("Watching");
            // Only this state says anything about the PhysBones. The others leave them
            // as they rest, or as the layer that shows the garment they carry has them.
            var off = layer.State("Off", fx.Clip(OffClip, clip =>
            {
                foreach (var chain in chains) clip.Constant(Path(chain), typeof(VRCPhysBone), "m_Enabled", 0f, 0.1f);
            }));
            var settle = layer.State("Settle", fx.Clip("mend: settle", clip => clip.Hold(2f)));
            var trial = layer.State("Trial", fx.Clip("mend: trial", clip => clip.Hold(10f)));
            // Whatever locked them up is still going on: try again, but not so often that the hair never settles.
            var wait = layer.State("Wait", fx.Clip("mend: wait", clip => clip.Hold(15f)));
            var sure = fx.Clip("mend: sure", clip => clip.Hold(0.2f));
            foreach (var watch in watches)
            {
                TransitionBuilder When(TransitionBuilder transition)
                {
                    transition.Greater(Parameter(watch.bone) + VRCPhysBoneBase.PARAM_ANGLE, Stuck);
                    return watch.own ? transition : transition.IfFalse("IsLocal");
                }

                // One odd frame is not a lock-up.
                var looking = layer.State("Sure " + watch.bone, sure);
                When(watching.To(looking));
                When(looking.To(off).AfterTime(1f));
                looking.To(watching).AfterTime(1f);
                When(trial.To(wait));
            }

            off.To(settle).AfterTime(1f);
            settle.To(trial).AfterTime(1f);
            trial.To(watching).AfterTime(1f);
            wait.To(off).AfterTime(1f);

            // After every layer that switches a chain with its garment.
            var holder = new GameObject("Mend");
            holder.transform.SetParent(avatar.transform, false);
            var merge = holder.AddComponent<ModularAvatarMergeAnimator>();
            merge.animator = fx.Controller;
            merge.layerType = VRCAvatarDescriptor.AnimLayerType.FX;
            merge.pathMode = MergeAnimatorPathMode.Absolute;
            merge.matchAvatarWriteDefaults = true;
            merge.deleteAttachedAnimator = false;
            merge.layerPriority = 2000;
        }

        private static void Rest(GameObject avatar, ControllerBuilder fx, List<VRCPhysBone> animated, Func<Component, string> path)
        {
            // Ears that share a component are still beside it here (GatherEars).
            var bones = animated.SelectMany(chain => chain.name != EarsObject ? Moved(chain.GetRootTransform(), chain)
                : Ears(chain.transform.parent).SelectMany(ear => Moved(ear, chain))).Distinct().ToList();
            if (bones.Count == 0) return;
            // What a pose moves the avatar's own layers put back, in every state. This layer
            // comes after them and would hold it against them.
            var posed = Posed(avatar);
            fx.Layer(RestLayer).State("Rest", fx.Clip("mend: rest", clip =>
            {
                foreach (var bone in bones)
                {
                    // Unity leaves out a property that no clip ever moves from where it starts, and
                    // then nothing writes it. So each drifts, by less than anyone can see.
                    var turned = bone.localRotation * Quaternion.Euler(DriftAngle, DriftAngle, DriftAngle);
                    for (var axis = 0; axis < 3 && !posed.Contains(bone.name + " m_LocalPosition"); axis++) Drift(clip, path(bone), "m_LocalPosition." + "xyz"[axis], bone.localPosition[axis], bone.localPosition[axis] + DriftLength);
                    for (var axis = 0; axis < 4 && !posed.Contains(bone.name + " m_LocalRotation"); axis++) Drift(clip, path(bone), "m_LocalRotation." + "xyzw"[axis], bone.localRotation[axis], turned[axis]);
                }

                clip.Loop();
            }));
        }

        /// <summary>What the FX layers of an avatar being built place, as a bone's name and "m_LocalPosition" or "m_LocalRotation".</summary>
        private static HashSet<string> Posed(GameObject avatar)
        {
            var controllers = avatar.GetComponentsInChildren<ModularAvatarMergeAnimator>(true)
                .Where(merge => merge.layerType == VRCAvatarDescriptor.AnimLayerType.FX).Select(merge => merge.animator)
                .Concat(avatar.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers
                    .Where(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).Select(layer => layer.animatorController));
            return new HashSet<string>(controllers.Where(controller => controller != null).SelectMany(controller => controller.animationClips).Distinct()
                .SelectMany(AnimationUtility.GetCurveBindings).Where(binding => binding.type == typeof(Transform))
                .Select(binding => binding.path.Substring(binding.path.LastIndexOf('/') + 1) + " " + binding.propertyName.Split('.')[0].Replace("localEulerAnglesRaw", "m_LocalRotation")));
        }

        /// <summary>How far the resting bones drift, in metres and in degrees.</summary>
        private const float DriftLength = 0.00005f;
        private const float DriftAngle = 0.02f;

        private static void Drift(ClipBuilder clip, string path, string property, float from, float to)
        {
            clip.Curve(path, typeof(Transform), property, new AnimationCurve(new Keyframe(0f, from), new Keyframe(2f, to), new Keyframe(4f, from)));
        }

        /// <summary>The bones a PhysBone moves, from its root down.</summary>
        private static IEnumerable<Transform> Moved(Transform from, VRCPhysBone chain)
        {
            if (chain.ignoreTransforms.Contains(from)) yield break;
            yield return from;
            foreach (Transform child in from)
                foreach (var bone in Moved(child, chain)) yield return bone;
        }

        private static void Refresh(ControllerBuilder fx, List<VRCPhysBone> animated, Func<Component, string> path)
        {
            if (animated.Count == 0) return;
            foreach (var chain in animated)
            {
                if (string.IsNullOrEmpty(chain.parameter)) chain.parameter = Prefix + chain.GetRootTransform().name;
                fx.Bool(chain.parameter + VRCPhysBoneBase.PARAM_ISGRABBED).Bool(chain.parameter + VRCPhysBoneBase.PARAM_ISPOSED);
            }

            var layer = fx.Layer(RefreshLayer);
            var settled = layer.State("Settled", fx.Clip("mend: settled", clip => clip.Hold(RefreshSeconds)));
            var due = layer.State("Due", fx.Empty);
            var off = layer.State("Refresh", fx.Clip("mend: refresh", clip =>
            {
                foreach (var chain in animated) clip.Constant(path(chain), typeof(VRCPhysBone), "m_Enabled", 0f, 0.1f);
            }));
            settled.To(due).AfterTime(1f);
            var free = due.To(off);
            foreach (var chain in animated)
                free.IfFalse(chain.parameter + VRCPhysBoneBase.PARAM_ISGRABBED).IfFalse(chain.parameter + VRCPhysBoneBase.PARAM_ISPOSED);
            off.To(settled).AfterTime(1f);
        }

        /// <summary>
        /// Gives every PhysBone an object to itself. An animation finds a
        /// component by its object and its type, so of two on one object it
        /// can only ever switch the first, and the hair has one for each kind of chain.
        /// </summary>
        private static void OneToAnObject(GameObject avatar)
        {
            foreach (var shared in avatar.GetComponentsInChildren<VRCPhysBone>(true).GroupBy(bone => bone.gameObject).Where(group => group.Count() > 1).ToList())
            {
                var number = 1;
                foreach (var bone in shared.Skip(1).ToList())
                {
                    var root = bone.GetRootTransform();
                    // Beside the chain and not in it, where it would count as one of its bones.
                    var holder = new GameObject(shared.Key.name + " Physics " + ++number);
                    holder.transform.SetParent(root.parent, false);
                    var moved = holder.AddComponent<VRCPhysBone>();
                    EditorUtility.CopySerialized(bone, moved);
                    moved.rootTransform = root;
                    UnityEngine.Object.DestroyImmediate(bone);
                }
            }
        }

        /// <summary>The object that carries both ears where they share a component.</summary>
        private const string EarsObject = "Ears Physics";

        /// <summary>
        /// Puts both ears on one component. They swing as they did; what is
        /// lost is that two people cannot each hold one. The ears themselves
        /// come under it later (<see cref="GatherEars"/>).
        /// </summary>
        private static void ShareEars(GameObject avatar)
        {
            var ears = avatar.GetComponentsInChildren<VRCPhysBone>(true).Where(bone => bone.GetRootTransform().name.StartsWith("Ear1.", StringComparison.Ordinal)).ToList();
            if (ears.Count != 2) throw new InvalidOperationException("Expected a PhysBone on each ear and found " + ears.Count + ".");
            var holder = new GameObject(EarsObject);
            holder.transform.SetParent(ears[0].GetRootTransform().parent, false);
            var both = holder.AddComponent<VRCPhysBone>();
            EditorUtility.CopySerialized(ears[0], both);
            both.rootTransform = holder.transform;
            both.multiChildType = VRCPhysBoneBase.MultiChildType.Ignore;
            // An ear's limit eases from its first bone to its second, which are now the second and the third of the chain.
            var ease = ears[0].maxAngleXCurve;
            if (ease != null && ease.length > 0)
                both.maxAngleXCurve = AnimationCurve.Linear(0f, 2f * ease.Evaluate(0f) - ease.Evaluate(1f), 1f, ease.Evaluate(1f));
            foreach (var ear in ears) UnityEngine.Object.DestroyImmediate(ear);
        }

        /// <summary>
        /// Moves the ears under the component they share. Comes after Modular Avatar, while
        /// the build follows what moves and mends the paths of the clips that pose them.
        /// </summary>
        public static void GatherEars(GameObject avatar)
        {
            var holder = avatar.GetComponentsInChildren<VRCPhysBone>(true).Select(bone => bone.transform).FirstOrDefault(bone => bone.name == EarsObject);
            if (holder == null) return;
            foreach (var ear in Ears(holder.parent)) ear.SetParent(holder, false);
            if (holder.childCount != 2) throw new InvalidOperationException("Expected two ears beside " + EarsObject + " and found " + holder.childCount + ".");
        }

        private static List<Transform> Ears(Transform head)
        {
            return head.Cast<Transform>().Where(bone => bone.name.StartsWith("Ear1.", StringComparison.Ordinal)).ToList();
        }

        private static VRCPhysBone Watch(Transform on, string parameter, List<Transform> ticking)
        {
            var holder = new GameObject("Mend " + on.name);
            holder.transform.SetParent(on, false);
            for (var i = 0; i < Bones.Length; i++)
            {
                var bone = new GameObject("Mend " + on.name + " " + (i + 1)).transform;
                bone.SetParent(holder.transform, false);
                bone.localRotation = Quaternion.FromToRotation(Vector3.up, Bones[i].way);
                bone.localScale = Vector3.one * (Bones[i].length / Longest);
                ticking.Add(bone);
            }

            var watch = holder.AddComponent<VRCPhysBone>();
            watch.version = VRCPhysBoneBase.Version.Version_1_1;
            watch.integrationType = VRCPhysBoneBase.IntegrationType.Simplified;
            watch.multiChildType = VRCPhysBoneBase.MultiChildType.Ignore;
            watch.endpointPosition = new Vector3(0f, Longest, 0f);
            // It has to lag behind a jump, as hair does, to lock up when hair does; the limit
            // keeps it at rest all the same.
            watch.pull = 0.3f;
            watch.spring = 0f;
            watch.gravity = 0f;
            watch.immobile = 0f;
            watch.limitType = VRCPhysBoneBase.LimitType.Angle;
            watch.maxAngleX = 0f;
            watch.isAnimated = true;
            watch.allowCollision = VRCPhysBoneBase.AdvancedBool.False;
            watch.allowGrabbing = VRCPhysBoneBase.AdvancedBool.False;
            watch.allowPosing = VRCPhysBoneBase.AdvancedBool.False;
            watch.parameter = parameter;
            return watch;
        }

        private static void Tick(ClipBuilder clip, string path, Quaternion rest)
        {
            var turned = rest * Quaternion.Euler(TickAngle, 0f, 0f);
            if (Quaternion.Dot(rest, turned) < 0f) turned = new Quaternion(-turned.x, -turned.y, -turned.z, -turned.w);
            const float turn = 0.05f;
            for (var axis = 0; axis < 4; axis++)
            {
                clip.Curve(path, typeof(Transform), "m_LocalRotation." + "xyzw"[axis], new AnimationCurve(
                    new Keyframe(0f, rest[axis]), new Keyframe(TickSeconds - turn, rest[axis]),
                    new Keyframe(TickSeconds, turned[axis]), new Keyframe(2f * TickSeconds - turn, turned[axis]),
                    new Keyframe(2f * TickSeconds, rest[axis])));
            }
        }

        /// <summary>What is wrong with the mending of a built avatar: every PhysBone it has must be one the layer switches off and on.</summary>
        public static IEnumerable<string> Problems(GameObject built, AnimatorController fx)
        {
            var bones = built.GetComponentsInChildren<VRCPhysBoneBase>(true);
            if (bones.Length == 0) yield break;

            foreach (var name in bones.Any(bone => bone.isAnimated && bone.parameter != Parameter(HumanBodyBones.Head) && bone.parameter != Parameter(HumanBodyBones.Neck))
                         ? new[] { Layer, TickLayer, RestLayer, RefreshLayer } : new[] { Layer, TickLayer })
                if (fx == null || fx.layers.All(layer => layer.name != name))
                    yield return "It has PhysBones and no \"" + name + "\" layer to bring them back when they lock up.";
            if (bones.All(bone => bone.parameter != Parameter(HumanBodyBones.Head)))
                yield return "Nothing on the head shows when the PhysBones have locked up.";

            var off = fx == null ? null : fx.layers.Where(layer => layer.name == Layer).SelectMany(layer => layer.stateMachine.states)
                .Select(child => child.state).Where(state => state.name == "Off").Select(state => state.motion as AnimationClip).FirstOrDefault(clip => clip != null);
            var switched = off == null ? new HashSet<string>() : new HashSet<string>(AnimationUtility.GetCurveBindings(off)
                .Where(binding => binding.propertyName == "m_Enabled" && typeof(VRCPhysBoneBase).IsAssignableFrom(binding.type)).Select(binding => binding.path));
            foreach (var bone in bones)
            {
                var path = AnimationUtility.CalculateTransformPath(bone.transform, built.transform);
                if (!switched.Contains(path)) yield return "The PhysBone on " + path + " would stay locked up: the \"" + Layer + "\" layer does not switch it.";
                if (bone.GetComponents<VRCPhysBoneBase>()[0] != bone) yield return "The PhysBone on " + path + " would stay locked up: it is the second on its object, which no animation reaches.";
                if (!bone.resetWhenDisabled && !bone.isAnimated) yield return "The PhysBone on " + path + " does not go back to rest when it is switched off.";
            }
        }
    }
}
