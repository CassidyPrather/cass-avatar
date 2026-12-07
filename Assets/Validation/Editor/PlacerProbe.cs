using System.Collections.Generic;
using System.Linq;
using System.Text;
using UnityEditor;
using UnityEngine;
using VRC.SDK3.Dynamics.Constraint.Components;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Where a placer's things are drawn once their bones are where a
    /// parent constraint would put them. VRChat's constraints do not solve
    /// in the editor, so this stands in for them: every bone that carries a
    /// parent constraint is put at a spot, turned about the vertical, with
    /// the offsets its first source has, and the skin is baked and measured.
    /// A thing whose geometry is not about its bone shows up as a middle
    /// that is not over the spot, and one that should not turn as a middle
    /// that moves with the turn.
    /// </summary>
    public static class PlacerProbe
    {
        /// <summary>
        /// Pictures of a placer's things as they would stand: every bone
        /// that a parent constraint holds is put on a spot of its own, in a
        /// row a metre and a half apart, turned a little, with everything
        /// unfolded. A small white ball marks each spot, so a thing the
        /// shader has drawn away from its bone is seen at once.
        /// </summary>
        /// <returns>The folder the pictures were written to.</returns>
        public static string Render(string prefabPath)
        {
            var label = System.IO.Path.GetFileNameWithoutExtension(prefabPath);
            var folder = System.IO.Path.Combine(ContactSheets.OutputFolder, "placer", label);
            if (System.IO.Directory.Exists(folder)) System.IO.Directory.Delete(folder, true);

            var scene = ValidationScene.Open(out _);
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath), scene);
            var rig = new GameObject("Placer Probe Camera");
            var marks = new List<GameObject>();
            try
            {
                var skins = instance.GetComponentsInChildren<SkinnedMeshRenderer>(true);
                foreach (var skin in skins)
                {
                    skin.updateWhenOffscreen = true;
                    foreach (var bone in skin.bones)
                        if (bone != null) bone.localScale = Vector3.one;
                }

                var held = HeldBones(instance, skins);
                var bounds = new Bounds(new Vector3(0f, 1f, 0f), Vector3.zero);
                for (var index = 0; index < held.Count; index++)
                {
                    var spot = new Vector3(1.5f * (index - 0.5f * (held.Count - 1)), 0f, 0f);
                    var turn = Quaternion.Euler(0f, 25f * index, 0f);
                    Put(held[index], spot, turn);
                    var mark = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                    mark.name = "Placer Probe Mark";
                    mark.transform.position = spot;
                    mark.transform.localScale = Vector3.one * 0.08f;
                    marks.Add(mark);
                    bounds.Encapsulate(spot);
                    bounds.Encapsulate(spot + Vector3.up * 2.7f);
                }

                var camera = rig.AddComponent<Camera>();
                camera.CopyFrom(ValidationScene.Cameras(scene).First(candidate => candidate.name == "Front"));
                var reach = bounds.extents.magnitude / Mathf.Tan(0.5f * camera.fieldOfView * Mathf.Deg2Rad) * 1.1f;
                foreach (var (view, yaw, pitch) in new[] { ("front", 180f, 10f), ("three-quarter", 215f, 25f), ("top", 180f, 80f) })
                {
                    var rotation = Quaternion.Euler(pitch, yaw, 0f);
                    camera.transform.SetPositionAndRotation(bounds.center - rotation * Vector3.forward * reach, rotation);
                    camera.farClipPlane = reach * 4f;
                    ContactSheets.Capture(camera, System.IO.Path.Combine(folder, view + ".png"));
                }
            }
            finally
            {
                foreach (var mark in marks) Object.DestroyImmediate(mark);
                Object.DestroyImmediate(rig);
                Object.DestroyImmediate(instance);
            }

            return folder;
        }

        /// <summary>
        /// The bones a placer holds on a thing, turning with it (a parent
        /// constraint) or upright (a position constraint), that carry any
        /// of the prefab's skins: a skin's own bone, or the nearest one
        /// above it (a thing whose mesh is on a bone under the held one,
        /// so that it can turn or pop by itself).
        /// </summary>
        private static List<Transform> HeldBones(GameObject instance, SkinnedMeshRenderer[] skins)
        {
            bool Held(Transform bone) => bone.GetComponent<VRCParentConstraint>() != null || bone.GetComponent<VRCPositionConstraint>() != null;
            var held = new HashSet<Transform>();
            foreach (var carried in skins.SelectMany(skin => skin.bones).Where(bone => bone != null))
                for (var bone = carried; bone != null && bone != instance.transform; bone = bone.parent)
                {
                    if (!Held(bone)) continue;
                    held.Add(bone);
                    break;
                }

            return instance.GetComponentsInChildren<Transform>(true).Where(held.Contains).ToList();
        }

        /// <summary>Puts a held bone where its constraints would, were its thing at <paramref name="spot"/> and turned by <paramref name="turn"/>.</summary>
        private static void Put(Transform bone, Vector3 spot, Quaternion turn)
        {
            var whole = bone.GetComponent<VRCParentConstraint>();
            if (whole != null)
            {
                var source = whole.Sources[0];
                bone.SetPositionAndRotation(spot + turn * source.ParentPositionOffset, turn * Quaternion.Euler(source.ParentRotationOffset));
                return;
            }

            bone.SetPositionAndRotation(spot + bone.GetComponent<VRCPositionConstraint>().PositionOffset, Quaternion.identity);
        }

        /// <returns>For each held bone and each turn tried: where the middle of its foot print lands, against the spot.</returns>
        public static string Held(string prefabPath)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath);
            if (prefab == null) return "no prefab at " + prefabPath;
            var instance = Object.Instantiate(prefab);
            try
            {
                var text = new StringBuilder();
                var skins = instance.GetComponentsInChildren<SkinnedMeshRenderer>(true);
                var held = HeldBones(instance, skins);
                foreach (var bone in held)
                    text.AppendLine(bone.name + ": rests at " + bone.position.ToString("0.###") + " turned " +
                                    bone.rotation.eulerAngles.ToString("0.#") + " under " + bone.parent.name +
                                    (bone.GetComponent<VRCParentConstraint>() != null ? ", turns with its thing" : ", keeps the world's axes"));

                // Props rest folded away, at no size: unfold them all.
                foreach (var skin in skins)
                    foreach (var bone in skin.bones)
                        if (bone != null) bone.localScale = Vector3.one;

                var spot = new Vector3(3f, 0.5f, -2f);
                foreach (var yaw in new[] { 0f, 90f, 200f })
                {
                    var turn = Quaternion.Euler(0f, yaw, 0f);
                    foreach (var bone in held) Put(bone, spot, turn);

                    foreach (var skin in skins)
                    {
                        var mesh = skin.sharedMesh;
                        if (mesh == null) continue;
                        var baked = new Mesh();
                        skin.BakeMesh(baked, true);
                        var points = baked.vertices.Select(point => skin.transform.TransformPoint(point)).ToArray();
                        var weights = mesh.boneWeights;
                        foreach (var constraint in held)
                        {
                            var index = System.Array.IndexOf(skin.bones, constraint);
                            if (index < 0) continue;
                            // The bone itself, and whatever hangs under it and follows it rigidly.
                            var family = new HashSet<int>(Enumerable.Range(0, skin.bones.Length)
                                .Where(other => skin.bones[other] != null && skin.bones[other].IsChildOf(constraint)));
                            var own = Enumerable.Range(0, points.Length)
                                .Where(vertex => weights[vertex].weight0 > 0.99f && family.Contains(weights[vertex].boneIndex0)).ToList();
                            if (own.Count == 0) continue;
                            var low = own.Min(vertex => points[vertex].y);
                            var high = own.Max(vertex => points[vertex].y);
                            var middle = new Vector3(own.Average(vertex => points[vertex].x), 0f, own.Average(vertex => points[vertex].z));
                            var away = new Vector2(middle.x - spot.x, middle.z - spot.z).magnitude;
                            text.AppendLine("yaw " + yaw + " " + constraint.name + " (" + skin.name + ", " + own.Count + " vertices): middle " +
                                            away.ToString("0.###") + " m from the spot, from " + (low - spot.y).ToString("0.###") + " to " +
                                            (high - spot.y).ToString("0.###") + " m above it");
                        }

                        Object.DestroyImmediate(baked);
                    }
                }

                return text.ToString();
            }
            finally
            {
                Object.DestroyImmediate(instance);
            }
        }
    }
}
