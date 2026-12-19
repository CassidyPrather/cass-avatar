using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.LowLevel;
using UnityEngine.Playables;
using VRC.Dynamics;
using VRC.SDK3.Avatars.Components;
using VRC.SDKBase;
using Wirenook.Cass.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Holds every pair of hand gestures in turn on a built variant, in play
    /// mode, and measures how far each ear goes on moving after it should
    /// have come to rest. Unlike FeaturePlay this runs the PhysBones and the
    /// parameter drivers, over the avatar's Base, Additive, Gesture and FX
    /// controllers together, since an ear's motion is the sum of them.
    ///
    ///     scripts/unity-bridge.py invoke Wirenook.Validation.Editor.EarPlay.Start cass-casual held
    ///     scripts/unity-bridge.py invoke Wirenook.Validation.Editor.EarPlay.Report
    ///
    /// The second argument says what the hands do: "held" (perfectly
    /// steady), or "flicker 0.4", where one hand at a time is read as no
    /// gesture for that many seconds in every two such spells, as a tracked
    /// hand at the edge of a gesture is.
    ///
    /// It also plays a script, for whatever needs VRChat's constraints:
    ///
    ///     ... EarPlay.Start cass "script IsLocal=0; wait 1; WN/Unseen=1; wait 0.5; read Head; shot gone>Hips:3"
    ///
    /// Name=1 sets an animator parameter, "wait 1.5" lets time pass, "read
    /// X" reports where the object X is (in the world, and under its
    /// parent), and "shot name>X:3" takes a picture of X from 3 m in front
    /// of it into dist/validation/play/. Contacts between avatars, and the
    /// reading of synced anchors, are still VRChat's alone.
    ///
    /// The editor enters play mode on a scene of its own and leaves it when
    /// done; the open scenes are put back by Unity as they were.
    /// </summary>
    public static class EarPlay
    {
        private const string Key = "Wirenook.EarPlay";
        private const string ScenePath = "Assets/Local/EarPlay.unity";
        private const string ReportPath = "dist/validation/ears.txt";
        private const int Rate = 90;
        private const float Settle = 1.5f, Watch = 3f;

        public static string Start(string slug, string mode)
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) return "The editor is already playing.";
            if (!File.Exists(ScenePath))
            {
                var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
                EditorSceneManager.SaveScene(scene, ScenePath);
                EditorSceneManager.CloseScene(scene, true);
            }

            if (File.Exists(ReportPath)) File.Delete(ReportPath);
            EditorSceneManager.playModeStartScene = AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath);
            SessionState.SetString(Key, slug + "|" + mode);
            EditorApplication.EnterPlaymode();
            return "started";
        }

        public static string Report()
        {
            return File.Exists(ReportPath) ? File.ReadAllText(ReportPath) : "no report yet";
        }

        [InitializeOnLoadMethod]
        private static void Watching()
        {
            EditorApplication.playModeStateChanged += change =>
            {
                var asked = SessionState.GetString(Key, "");
                if (asked == "") return;
                if (change == PlayModeStateChange.EnteredPlayMode)
                {
                    try
                    {
                        new Session(asked.Split('|')[0], asked.Split('|')[1]);
                    }
                    catch (Exception e)
                    {
                        Finish(e.ToString());
                    }
                }
                else if (change == PlayModeStateChange.EnteredEditMode)
                {
                    SessionState.EraseString(Key);
                    EditorSceneManager.playModeStartScene = null;
                }
            };
        }

        private static void Finish(string report)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(ReportPath));
            File.WriteAllText(ReportPath, report);
            Time.captureDeltaTime = 0f;
            PlayerLoop.SetPlayerLoop(PlayerLoop.GetDefaultPlayerLoop());
            EditorApplication.ExitPlaymode();
        }

        private struct AfterPhysics
        {
        }

        private sealed class Session
        {
            private readonly List<AnimatorControllerPlayable> _playables = new List<AnimatorControllerPlayable>();
            private readonly Transform _head;
            private readonly List<(string name, List<Transform> bones)> _ears = new List<(string, List<Transform>)>();
            private readonly StringBuilder _report = new StringBuilder();
            private readonly float _spell;
            private int _left, _right, _frame;
            private readonly List<Vector3>[] _tracks;
            private readonly GameObject _built;
            private readonly Queue<string> _script;
            private float _wait;

            public Session(string slug, string mode)
            {
                Application.runInBackground = true;
                Time.captureDeltaTime = 1f / Rate;
                _spell = mode.StartsWith("flicker") ? float.Parse(mode.Split(' ')[1], CultureInfo.InvariantCulture) : 0f;
                if (mode.StartsWith("script ")) _script = new Queue<string>(mode.Substring(7).Split(';').Select(step => step.Trim()).Where(step => step != ""));
                CassBuild.Measure(slug, out var built);
                _built = built;
                var descriptor = built.GetComponent<VRCAvatarDescriptor>();
                var animator = built.GetComponent<Animator>();
                animator.runtimeAnimatorController = null;
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                animator.applyRootMotion = false;
                _head = animator.GetBoneTransform(HumanBodyBones.Head);

                var graph = PlayableGraph.Create("Ear Play");
                graph.SetTimeUpdateMode(DirectorUpdateMode.GameTime);
                var order = new[] { VRCAvatarDescriptor.AnimLayerType.Base, VRCAvatarDescriptor.AnimLayerType.Additive, VRCAvatarDescriptor.AnimLayerType.Gesture, VRCAvatarDescriptor.AnimLayerType.FX };
                var used = order.Select(type => descriptor.baseAnimationLayers.First(layer => layer.type == type))
                    .Where(layer => !layer.isDefault && layer.animatorController != null).ToList();
                var mixer = AnimationLayerMixerPlayable.Create(graph, used.Count);
                for (var i = 0; i < used.Count; i++)
                {
                    var playable = AnimatorControllerPlayable.Create(graph, used[i].animatorController);
                    graph.Connect(playable, 0, mixer, i);
                    mixer.SetInputWeight(i, 1f);
                    if (used[i].type == VRCAvatarDescriptor.AnimLayerType.Additive) mixer.SetLayerAdditive((uint)i, true);
                    if (used[i].type == VRCAvatarDescriptor.AnimLayerType.FX || used[i].type == VRCAvatarDescriptor.AnimLayerType.Gesture)
                    {
                        var mask = new AvatarMask();
                        for (var part = AvatarMaskBodyPart.Root; part < AvatarMaskBodyPart.LastBodyPart; part++) mask.SetHumanoidBodyPartActive(part, false);
                        mixer.SetLayerMaskFromAvatarMask((uint)i, mask);
                    }

                    _playables.Add(playable);
                }

                AnimationPlayableOutput.Create(graph, "out", animator).SetSourcePlayable(mixer);
                VRC_AvatarParameterDriver.OnApplySettings = (driver, _) =>
                {
                    foreach (var parameter in driver.parameters)
                        if (parameter.type == VRC_AvatarParameterDriver.ChangeType.Set) Set(parameter.name, parameter.value);
                };
                Set("Grounded", 1f);
                Set("Upright", 1f);
                Set("TrackingType", 3f);
                Set("VRMode", 1f);
                Set("IsLocal", 1f);
                graph.Play();

                foreach (var bone in built.GetComponentsInChildren<VRCPhysBoneBase>(true))
                {
                    var root = bone.rootTransform != null ? bone.rootTransform : bone.transform;
                    if (!root.name.StartsWith("Ear1")) continue;
                    var chain = new List<Transform> { root };
                    while (chain.Last().childCount > 0) chain.Add(chain.Last().GetChild(0));
                    _ears.Add((root.name.Substring(root.name.Length - 1), chain));
                    _report.AppendLine(root.name + ": pull " + bone.pull + ", spring " + bone.spring + ", immobile " + bone.immobile + " " + bone.immobileType +
                                       ", animated " + bone.isAnimated + ", colliders " + bone.colliders.Count + ", chain " + string.Join(">", chain.Select(t => t.name)));
                }

                _report.AppendLine("layers: " + string.Join(", ", used.Select(layer => layer.type)) + "; physics running: " + (PhysBoneManager.Inst != null));
                _tracks = _ears.Select(_ => new List<Vector3>()).ToArray();

                var loop = PlayerLoop.GetCurrentPlayerLoop();
                loop.subSystemList = loop.subSystemList.Append(new PlayerLoopSystem { type = typeof(AfterPhysics), updateDelegate = Step }).ToArray();
                PlayerLoop.SetPlayerLoop(loop);
                Hands(0f);
            }

            private void Set(string name, float value)
            {
                foreach (var playable in _playables)
                {
                    for (var i = 0; i < playable.GetParameterCount(); i++)
                    {
                        var parameter = playable.GetParameter(i);
                        if (parameter.name != name || playable.IsParameterControlledByCurve(name)) continue;
                        switch (parameter.type)
                        {
                            case AnimatorControllerParameterType.Bool: playable.SetBool(name, value != 0f); break;
                            case AnimatorControllerParameterType.Int: playable.SetInteger(name, Mathf.RoundToInt(value)); break;
                            case AnimatorControllerParameterType.Float: playable.SetFloat(name, value); break;
                        }
                    }
                }
            }

            private void Hands(float time)
            {
                var gap = _spell > 0f && (int)(time / _spell) % 2 == 1;
                // Only the hand that has a gesture flickers; with two, the right.
                var right = gap && _right != 0 ? 0 : _right;
                var left = gap && _right == 0 ? 0 : _left;
                Set("GestureLeft", left);
                Set("GestureRight", right);
                Set("GestureLeftWeight", left == 0 ? 0f : 1f);
                Set("GestureRightWeight", right == 0 ? 0f : 1f);
            }

            private void Play()
            {
                _wait -= 1f / Rate;
                while (_wait <= 0f)
                {
                    if (_script.Count == 0)
                    {
                        Finish(_report.ToString());
                        return;
                    }

                    var step = _script.Dequeue();
                    if (step.StartsWith("wait ")) _wait = float.Parse(step.Substring(5), CultureInfo.InvariantCulture);
                    else if (step.StartsWith("read "))
                    {
                        var at = Named(step.Substring(5));
                        _report.AppendLine(at.name + " at " + at.position.ToString("0.000") + ", local " + at.localPosition.ToString("0.0000") + ", turned " + at.eulerAngles.ToString("0"));
                    }
                    else if (step.StartsWith("shot "))
                    {
                        var parts = step.Substring(5).Split('>', ':');
                        Shoot(parts[0], Named(parts[1]).position, float.Parse(parts[2], CultureInfo.InvariantCulture));
                    }
                    else Set(step.Split('=')[0].Trim(), float.Parse(step.Split('=')[1], CultureInfo.InvariantCulture));
                }
            }

            private Transform Named(string name)
            {
                return name == "Head" ? _head : _built.GetComponentsInChildren<Transform>(true).First(candidate => candidate.name.Contains(name));
            }

            private void Shoot(string name, Vector3 at, float distance)
            {
                if (UnityEngine.Object.FindObjectsOfType<Light>().Length == 0)
                    new GameObject("Sun").AddComponent<Light>().type = LightType.Directional;
                var camera = new GameObject("Shot").AddComponent<Camera>();
                camera.clearFlags = CameraClearFlags.SolidColor;
                camera.backgroundColor = new Color(0.35f, 0.4f, 0.45f);
                camera.fieldOfView = 40f;
                camera.nearClipPlane = 0.05f;
                var away = _built.transform.TransformDirection(new Vector3(0.35f, 0.15f, 1f)).normalized;
                camera.transform.position = at + away * distance;
                camera.transform.rotation = Quaternion.LookRotation(-away);
                Directory.CreateDirectory("dist/validation/play");
                var target = new RenderTexture(900, 900, 24);
                camera.targetTexture = target;
                camera.Render();
                RenderTexture.active = target;
                var picture = new Texture2D(900, 900, TextureFormat.RGB24, false);
                picture.ReadPixels(new Rect(0, 0, 900, 900), 0, 0);
                RenderTexture.active = null;
                File.WriteAllBytes("dist/validation/play/" + name + ".png", picture.EncodeToPNG());
                UnityEngine.Object.Destroy(camera.gameObject);
            }

            private void Step()
            {
                try
                {
                    if (_script != null)
                    {
                        Play();
                        return;
                    }

                    var time = _frame++ / (float)Rate;
                    if (time >= Settle)
                    {
                        for (var i = 0; i < _ears.Count; i++)
                        {
                            var bones = _ears[i].bones;
                            _tracks[i].Add(_head.InverseTransformDirection(bones.Last().position - bones[0].position).normalized);
                        }
                    }

                    if (time >= Settle + Watch)
                    {
                        Conclude();
                        _frame = 0;
                        foreach (var track in _tracks) track.Clear();
                        if (++_left == 8)
                        {
                            _left = 0;
                            if (++_right == 8)
                            {
                                Finish(_report.ToString());
                                return;
                            }
                        }
                    }

                    Hands(_frame / (float)Rate);
                }
                catch (Exception e)
                {
                    Finish(_report + e.ToString());
                }
            }

            private void Conclude()
            {
                _report.Append("left " + _left + " right " + _right + ":");
                for (var i = 0; i < _ears.Count; i++)
                {
                    var track = _tracks[i];
                    var swing = 0f;
                    foreach (var a in track) swing = Mathf.Max(swing, Vector3.Angle(track[0], a));
                    var fastest = 0f;
                    for (var j = 1; j < track.Count; j++) fastest = Mathf.Max(fastest, Vector3.Angle(track[j - 1], track[j]) * Rate);
                    _report.Append("  ear " + _ears[i].name + " swings " + swing.ToString("0.0") + " deg, up to " + fastest.ToString("0") + " deg/s");
                }

                _report.AppendLine();
            }
        }
    }
}
