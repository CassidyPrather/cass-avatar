using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEditor.Animations;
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
    /// Does to a built variant, in play mode, what locks PhysBones up for
    /// good (puts it somewhere absurd for a frame), and says whether the
    /// avatar mends itself (CassMend) and how long that takes. It runs the
    /// SDK's own PhysBones and the avatar's own FX controller.
    ///
    ///     scripts/unity-bridge.py invoke Wirenook.Validation.Editor.StuckCheck.Start cass others
    ///     scripts/unity-bridge.py invoke Wirenook.Validation.Editor.StuckCheck.Report
    ///
    /// The second argument is whose view it is: "others", or "own", where the
    /// neck is watched and not the head. "off" takes the mending out, to see
    /// what would stay broken without it, with a picture of each in
    /// dist/validation/play/. The report ends in "ok" or in what failed. It takes a few minutes.
    /// </summary>
    public static class StuckCheck
    {
        private const string Key = "Wirenook.StuckCheck";
        private const string ScenePath = "Assets/Local/EarPlay.unity";
        private const string ReportPath = "dist/validation/stuck.txt";
        private const int Rate = 90;

        /// <summary>Frames to wait after a shock: the longest the mending takes to notice, act and let the hair settle.</summary>
        private const int Wait = 3 * Rate;

        /// <summary>How far a bone may be from where its chain rests it, in metres.</summary>
        private const float Close = 0.002f;

        public static string Start(string slug, string view)
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) return "The editor is already playing.";
            if (!File.Exists(ScenePath))
            {
                Directory.CreateDirectory(Path.GetDirectoryName(ScenePath));
                var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Additive);
                EditorSceneManager.SaveScene(scene, ScenePath);
                EditorSceneManager.CloseScene(scene, true);
            }

            if (File.Exists(ReportPath)) File.Delete(ReportPath);
            EditorSceneManager.playModeStartScene = AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath);
            SessionState.SetString(Key, slug + "|" + view);
            EditorApplication.EnterPlaymode();
            return "started";
        }

        public static string Report() => File.Exists(ReportPath) ? File.ReadAllText(ReportPath) : "no report yet";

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
            Time.timeScale = 1f;
            PlayerLoop.SetPlayerLoop(PlayerLoop.GetDefaultPlayerLoop());
            EditorApplication.ExitPlaymode();
        }

        private struct AfterPhysics
        {
        }

        private sealed class Session
        {
            private readonly GameObject _avatar;
            private readonly Transform _head;
            private readonly AnimatorControllerPlayable _fx;
            private readonly int _mend;
            private readonly bool _off;
            private readonly List<VRCPhysBoneBase> _watches = new List<VRCPhysBoneBase>();
            private readonly List<(VRCPhysBoneBase chain, List<Transform> bones, List<Vector3> rest)> _chains =
                new List<(VRCPhysBoneBase, List<Transform>, List<Vector3>)>();
            private readonly List<(string name, int frames, Action<int> act)> _shocks = new List<(string, int, Action<int>)>();
            private readonly StringBuilder _report = new StringBuilder();
            private int _shock, _frame = -Rate, _lastWrong, _failed, _broken;
            private float _calm;
            private bool _switched;
            private readonly List<VRCPhysBoneBase> _resting = new List<VRCPhysBoneBase>();

            /// <summary>The frame, counted back from the next shock, at which the chains switched off after the last come on again.</summary>
            private const int Woken = -Rate / 2 + 9;

            public Session(string slug, string view)
            {
                Application.runInBackground = true;
                Time.captureDeltaTime = 1f / Rate;
                _off = view == "off";
                CassBuild.Measure(slug, out _avatar);
                var animator = _avatar.GetComponent<Animator>();
                animator.runtimeAnimatorController = null;
                animator.cullingMode = AnimatorCullingMode.AlwaysAnimate;
                animator.applyRootMotion = false;
                _head = animator.GetBoneTransform(HumanBodyBones.Head);

                var controller = (AnimatorController)_avatar.GetComponent<VRCAvatarDescriptor>().baseAnimationLayers
                    .First(layer => layer.type == VRCAvatarDescriptor.AnimLayerType.FX).animatorController;
                foreach (var problem in CassMend.Problems(_avatar, controller)) Fail(problem);
                _mend = Array.FindIndex(controller.layers, layer => layer.name == CassMend.Layer);
                VRC_AvatarParameterDriver.OnApplySettings = (driver, state) => { };
                var graph = PlayableGraph.Create("Stuck Check");
                graph.SetTimeUpdateMode(DirectorUpdateMode.GameTime);
                _fx = AnimatorControllerPlayable.Create(graph, controller);
                AnimationPlayableOutput.Create(graph, "out", animator).SetSourcePlayable(_fx);
                graph.Play();
                if (view == "own" && controller.parameters.First(parameter => parameter.name == "IsLocal").type == AnimatorControllerParameterType.Bool) _fx.SetBool("IsLocal", true);
                else if (view == "own") _fx.SetFloat("IsLocal", 1f);

                foreach (var chain in _avatar.GetComponentsInChildren<VRCPhysBoneBase>(true))
                {
                    if (chain.parameter == CassMend.Parameter(HumanBodyBones.Head) || chain.parameter == CassMend.Parameter(HumanBodyBones.Neck))
                    {
                        _watches.Add(chain);
                        continue;
                    }

                    chain.InitTransforms();
                    var bones = chain.bones.Select(bone => bone.transform).ToList();
                    _chains.Add((chain, bones, bones.Select(bone => bone.localPosition).ToList()));
                }

                Shocks();
                var loop = PlayerLoop.GetCurrentPlayerLoop();
                loop.subSystemList = loop.subSystemList.Append(new PlayerLoopSystem { type = typeof(AfterPhysics), updateDelegate = Step }).ToArray();
                PlayerLoop.SetPlayerLoop(loop);
            }

            private void Shocks()
            {
                var home = _avatar.transform.position;
                var size = _avatar.transform.localScale;
                void Away(string name, Vector3 where) => _shocks.Add((name, 2, frame => _avatar.transform.position = frame == 0 ? where : home));
                void Size(string name, float times, int frames) => _shocks.Add((name, frames + 1, frame => _avatar.transform.localScale = frame < frames ? size * times : size));

                _shocks.Add(("nothing", 1, frame => { }));
                Away("1 km off", new Vector3(1e3f, 0f, 0f));
                Away("3,000 km up", new Vector3(0f, 3.16e6f, 0f));
                Away("1e7 m along x", new Vector3(1e7f, 0f, 0f));
                Away("1e8 m askew", new Vector3(0.31e8f, -0.05e8f, 0.95e8f));
                Away("1e10 m along z", new Vector3(0f, 0f, -1e10f));
                Away("1e12 m along x", new Vector3(1e12f, 0f, 0f));
                Away("1e20 m along x", new Vector3(1e20f, 0f, 0f));
                Away("1e30 m off", new Vector3(1e30f, 1e30f, 0f));
                Size("no size for a second", 0f, Rate);
                Size("a tenth of the size for a second", 0.1f, Rate);
                Size("five times the size for a second", 5f, Rate);
                Size("1e20 times the size", 1e20f, 1);
                _shocks.Add(("a second's hitch", 2, frame => Time.captureDeltaTime = frame == 0 ? 1f : 1f / Rate));
                _shocks.Add(("switched off and on", 7, frame => _avatar.SetActive(frame > 5)));
                _shocks.Add(("a head of no size", 6, frame => _head.localScale = frame < 5 ? Vector3.zero : Vector3.one));
            }

            private void Fail(string what)
            {
                _failed++;
                _report.AppendLine("FAILED " + what);
            }

            private static bool Lost(Vector3 at) => float.IsNaN(at.sqrMagnitude) || float.IsInfinity(at.x + at.y + at.z);

            /// <summary>Which chains are not in the lengths they rest in, and how many of their bones.</summary>
            private string Wrong()
            {
                return string.Join(", ", _chains.Where(entry => entry.chain.isActiveAndEnabled)
                    .Select(entry => (entry.bones[0].name, count: entry.bones.Where((bone, i) => Lost(bone.position) || Lost(bone.localPosition) || (bone.localPosition - entry.rest[i]).magnitude > Close).Count()))
                    .Where(entry => entry.count > 0).Select(entry => entry.name + " (" + entry.count + " bones)"));
            }

            /// <summary>Where the bones out of place are, for each chain that has any, and what the mending makes of it.</summary>
            private string Where()
            {
                var bones = _chains.Where(entry => entry.chain.isActiveAndEnabled).SelectMany(entry => entry.bones.Select((bone, i) => (bone, rest: entry.rest[i], entry.chain)))
                    .Where(entry => Lost(entry.bone.localPosition) || (entry.bone.localPosition - entry.rest).magnitude > Close)
                    .Select(entry => entry.bone.name + " at " + entry.bone.localPosition.ToString("0.0000") + ", rests at " + entry.rest.ToString("0.0000") + (entry.chain.isAnimated ? ", animated" : ""));
                return string.Join("; ", bones) + "; watched " + string.Join(", ", _watches.Select(watch => watch.param_AngleValue.ToString("0.000"))) + (_switched ? "; was switched off and on" : "; was never switched off");
            }

            private void Step()
            {
                try
                {
                    // In a client VRChat hands these to the animator.
                    foreach (var watch in _watches)
                    {
                        if (!_off) _fx.SetFloat(watch.parameter + VRCPhysBoneBase.PARAM_ANGLE, watch.param_AngleValue);
                        if (_frame < 0 || _shock == 0) _calm = Mathf.Max(_calm, watch.param_AngleValue);
                    }

                    if (_frame < 0)
                    {
                        if (_frame == Woken)
                        {
                            foreach (var chain in _resting) chain.enabled = true;
                            _resting.Clear();
                        }
                        else if (_frame == -1 && Wrong() != "")
                        {
                            Fail("switching them off and on did not put right: " + Where());
                            foreach (var entry in _chains)
                                for (var i = 0; i < entry.bones.Count; i++) entry.bones[i].localPosition = entry.rest[i];
                        }

                        _frame++;
                        return;
                    }

                    var (name, frames, act) = _shocks[_shock];
                    if (_frame < frames) act(_frame);
                    var wrong = Wrong();
                    if (_frame >= frames && wrong != "") _lastWrong = _frame;
                    if (_mend >= 0 && _fx.GetCurrentAnimatorStateInfo(_mend).IsName("Off")) _switched = true;
                    ++_frame;
                    // What the watch misses, the regular restart has to put right.
                    var least = frames + Wait;
                    var most = _off || wrong == "" ? least : frames + (int)((CassMend.RefreshSeconds + 2f) * Rate);
                    if (_frame < Mathf.Max(least, most)) return;

                    if (wrong == "") _report.AppendLine("mended " + name + (_lastWrong > 0 ? ", after " + ((_lastWrong - frames + 1f) / Rate).ToString("0.0") + " s" : ": nothing broke"));
                    else if (!_off) Fail(name + ": still broken: " + wrong + ": " + Where());
                    else
                    {
                        _broken++;
                        _report.AppendLine("broken " + name + ": " + wrong);
                        Shoot(name);
                    }

                    // Each starts from a figure in order, watched as if nothing had happened for a while.
                    // They are off for a few frames, as the layer has them: off and on within one
                    // frame, a chain may keep what it had.
                    foreach (var entry in _chains.Where(entry => entry.chain.isActiveAndEnabled).ToList())
                    {
                        entry.chain.enabled = false;
                        _resting.Add(entry.chain);
                    }

                    if (_mend >= 0) _fx.Play("Watching", _mend);
                    _lastWrong = 0;
                    _switched = false;
                    _frame = -Rate / 2;
                    if (++_shock < _shocks.Count) return;

                    if (_calm > 0.05f) Fail("the watched bones report " + _calm.ToString("0.00") + " with nothing wrong");
                    Finish(_report + "The watched bones report at most " + _calm.ToString("0.000") + " with nothing wrong.\n" +
                           (_off ? _broken + " would stay broken without the mending" : _failed == 0 ? "ok" : "FAILED: " + _failed));
                }
                catch (Exception e)
                {
                    Finish(_report + e.ToString());
                }
            }

            private void Shoot(string name)
            {
                var sun = new GameObject("Sun").AddComponent<Light>();
                sun.type = LightType.Directional;
                sun.transform.rotation = Quaternion.Euler(30f, 160f, 0f);
                var camera = new GameObject("Shot").AddComponent<Camera>();
                var away = _avatar.transform.TransformDirection(new Vector3(0.5f, 0.12f, 1f)).normalized;
                camera.clearFlags = CameraClearFlags.SolidColor;
                camera.backgroundColor = new Color(0.45f, 0.5f, 0.55f);
                camera.fieldOfView = 30f;
                camera.nearClipPlane = 0.05f;
                camera.transform.position = _head.position + Vector3.up * 0.12f + away * 1.7f;
                camera.transform.rotation = Quaternion.LookRotation(-away);
                var target = new RenderTexture(800, 800, 24);
                camera.targetTexture = target;
                camera.Render();
                RenderTexture.active = target;
                var picture = new Texture2D(800, 800, TextureFormat.RGB24, false);
                picture.ReadPixels(new Rect(0, 0, 800, 800), 0, 0);
                RenderTexture.active = null;
                Directory.CreateDirectory("dist/validation/play");
                File.WriteAllBytes("dist/validation/play/stuck-" + name.Replace(' ', '-') + ".png", picture.EncodeToPNG());
                UnityEngine.Object.Destroy(camera.gameObject);
                UnityEngine.Object.Destroy(sun.gameObject);
            }
        }
    }
}
