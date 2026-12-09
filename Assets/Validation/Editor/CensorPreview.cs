using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Renders the mosaic censor over the avatar, for each area, and with
    /// VRChat's mirror and camera flags set by hand to confirm each mode
    /// applies when it should and not otherwise. This checks the shader in
    /// the editor only; mirrors, cameras and a headset are the real test.
    ///
    /// The censor pixelates the avatar and nothing else, which the stage's
    /// plain grey could not show either way. A chequered board stands
    /// behind the avatar in every picture, and in the whole-body ones a
    /// plain ball hangs beside the knees, inside the volume: the board's
    /// squares and the ball should stay sharp right up to the avatar's
    /// outline. If they are pixelated too, the stencil is not doing its
    /// work; if nothing is, the avatar's material is not marking it
    /// (rebuild the materials).
    ///
    /// The last pictures of each avatar are taken from close by and from
    /// inside the volume, where the mosaic used to stop, and once more from
    /// inside as the wearer's own client draws it, where it should stop.
    /// The robot follows cass: its ears and tail are drawn in light by a
    /// second material, and have to be in blocks like the rest of it.
    /// </summary>
    public static class CensorPreview
    {
        private const string Prefab = "Packages/net.wirenook.party-tricks/Prefabs/Wirenook Censor.prefab";

        private static readonly (string name, string prefab)[] Avatars =
        {
            ("cass", "Packages/net.wirenook.cass/Prefabs/Variants/cass.prefab"),
            ("robot", "Packages/net.wirenook.cass/Prefabs/Variants/wirenook-bot.prefab"),
        };

        // What the animator gives the volume (PartyTricksBuild.CensorAreas), and where the constraint holds it.
        private static readonly Vector3 HeadOffset = new Vector3(0f, 0.3f, 0.02f);
        private static readonly Vector3 HeadSize = new Vector3(0.72f, 0.96f, 0.6f);
        private static readonly Vector3 BodyOffset = new Vector3(0f, 0.13f, 0f);
        private static readonly Vector3 BodySize = new Vector3(1.15f, 2.4f, 1.15f);

        /// <returns>The folder the pictures were written to.</returns>
        public static string Render()
        {
            var folder = Path.Combine(ContactSheets.OutputFolder, "censor");
            if (Directory.Exists(folder)) Directory.Delete(folder, true);

            var index = 0;
            foreach (var (name, prefab) in Avatars) index = Render(folder, name, prefab, index);
            ContactSheets.Compose(folder);
            return Path.GetFullPath(folder);
        }

        /// <summary>How far each avatar's figure reaches from its head bone, for sizing the head's volume: up, down to the chin's level is not known, and to the sides.</summary>
        public static string Measure()
        {
            var report = "";
            foreach (var (name, prefab) in Avatars)
            {
                var scene = ValidationScene.Open(out _);
                var avatar = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(prefab), scene);
                try
                {
                    var animator = avatar.GetComponent<Animator>();
                    var head = animator.GetBoneTransform(HumanBodyBones.Head).position;
                    var neck = animator.GetBoneTransform(HumanBodyBones.Neck);
                    var bounds = new Bounds(head, Vector3.zero);
                    foreach (var renderer in avatar.GetComponentsInChildren<Renderer>(true))
                    {
                        bounds.Encapsulate(renderer.bounds);
                        if (renderer is SkinnedMeshRenderer skin && skin.sharedMesh != null && skin.bones.Length > 0)
                        {
                            // How high the vertices bound to the head and below it reach.
                            var mesh = skin.sharedMesh;
                            var weights = mesh.boneWeights;
                            var vertices = mesh.vertices;
                            var headIndex = System.Array.IndexOf(skin.bones, animator.GetBoneTransform(HumanBodyBones.Head));
                            var low = float.MaxValue;
                            var high = float.MinValue;
                            for (var i = 0; i < vertices.Length; i++)
                            {
                                if (weights[i].boneIndex0 != headIndex && !skin.bones[weights[i].boneIndex0].IsChildOf(skin.bones[System.Math.Max(headIndex, 0)])) continue;
                                if (headIndex < 0) continue;
                                var world = skin.rootBone != null ? skin.transform.TransformPoint(vertices[i]) : skin.transform.TransformPoint(vertices[i]);
                                low = Mathf.Min(low, world.y);
                                high = Mathf.Max(high, world.y);
                            }

                            if (high > low) report += "  " + name + " " + renderer.name + ": head's vertices from " + low.ToString("0.00") + " to " + high.ToString("0.00") + "\n";
                        }
                    }
                    report += name + ": head bone at " + head.y.ToString("0.00") + ", neck at " + (neck != null ? neck.position.y.ToString("0.00") : "?") +
                              ", top of everything " + bounds.max.y.ToString("0.00") + ", widest " + bounds.size.x.ToString("0.00") + " by " + bounds.size.z.ToString("0.00") + "\n";
                }
                finally
                {
                    Object.DestroyImmediate(avatar);
                }
            }

            return report;
        }

        private static int Render(string folder, string who, string avatarPrefab, int index)
        {
            var scene = ValidationScene.Open(out _);
            var avatar = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(avatarPrefab), scene);
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(Prefab), scene);
            var props = new GameObject("Censor Preview Props");
            UnityEngine.SceneManagement.SceneManager.MoveGameObjectToScene(props, scene);
            Texture2D chequers = null;
            Material chequered = null;
            Material plain = null;
            try
            {
                var animator = avatar.GetComponent<Animator>();
                var volume = instance.GetComponentInChildren<MeshRenderer>(true);
                volume.gameObject.SetActive(true);
                var block = new MaterialPropertyBlock();
                var cameras = ValidationScene.Cameras(scene).ToDictionary(camera => camera.name);

                // Squares 12.5 cm across, a few of the censor's blocks each:
                // large enough to stay squares if they are pixelated, small
                // enough that it shows when they are.
                const int squares = 32;
                chequers = new Texture2D(squares, squares, TextureFormat.RGB24, false) { filterMode = FilterMode.Point };
                for (var y = 0; y < squares; y++)
                {
                    for (var x = 0; x < squares; x++)
                        chequers.SetPixel(x, y, (x + y) % 2 == 0 ? new Color(0.85f, 0.85f, 0.8f) : new Color(0.2f, 0.25f, 0.45f));
                }

                chequers.Apply();
                chequered = new Material(Shader.Find("Unlit/Texture")) { mainTexture = chequers };
                plain = new Material(Shader.Find("Unlit/Color")) { color = new Color(0.95f, 0.55f, 0.1f) };

                var board = GameObject.CreatePrimitive(PrimitiveType.Quad);
                Object.DestroyImmediate(board.GetComponent<Collider>());
                board.transform.SetParent(props.transform, false);
                board.transform.localScale = new Vector3(4f, 4f, 1f);
                board.GetComponent<Renderer>().sharedMaterial = chequered;

                var ball = GameObject.CreatePrimitive(PrimitiveType.Sphere);
                Object.DestroyImmediate(ball.GetComponent<Collider>());
                ball.transform.SetParent(props.transform, false);
                ball.transform.localScale = Vector3.one * 0.08f;
                ball.GetComponent<Renderer>().sharedMaterial = plain;

                // A camera of this preview's own, to stand wherever a viewer might.
                var close = new GameObject("Censor Preview Camera").AddComponent<Camera>();
                close.transform.SetParent(props.transform, false);
                close.CopyFrom(cameras["Front"]);
                close.fieldOfView = 60f;
                close.nearClipPlane = 0.02f;

                // The avatar faces -Z on this stage or +Z; the head's forward offset goes with it.
                var facing = avatar.transform.forward;
                var head = animator.GetBoneTransform(HumanBodyBones.Head).position + Vector3.up * HeadOffset.y + facing * HeadOffset.z;
                var hips = animator.GetBoneTransform(HumanBodyBones.Hips).position + BodyOffset;

                void Shoot(string label, Camera camera, bool body, int mode, float mirror, float photo, bool wearer = false)
                {
                    volume.transform.position = body ? hips : head;
                    volume.transform.localScale = body ? BodySize : HeadSize;

                    // The board faces this camera from 1.2 m behind the
                    // avatar. The ball is beside the knees as this camera
                    // sees them: inside the whole-body volume, clear of the
                    // body. The head's volume has no such room to spare.
                    var view = camera.transform;
                    board.transform.SetPositionAndRotation(hips + view.forward * 1.2f, view.rotation);
                    ball.SetActive(body);
                    ball.transform.position = hips + view.right * 0.38f - Vector3.up * 0.6f;

                    block.SetFloat("_Show", 1f);
                    block.SetFloat("_Mode", mode);
                    block.SetFloat("_Inside", wearer ? 0f : 1f);
                    volume.SetPropertyBlock(block);
                    Shader.SetGlobalFloat("_VRChatMirrorMode", mirror);
                    Shader.SetGlobalFloat("_VRChatCameraMode", photo);
                    ContactSheets.Capture(camera, Path.Combine(folder, "censor", index++.ToString("000") + " " + who + ", " + label + ".png"));
                }

                foreach (var (label, camera, body, mode, mirror, photo) in new[]
                         {
                             ("head, always", "Front", false, 0, 0f, 0f),
                             ("head, always", "Face Three-Quarter", false, 0, 0f, 0f),
                             ("head, always", "Left", false, 0, 0f, 0f),
                             ("body, always", "Front", true, 0, 0f, 0f),
                             ("body, always", "Three-Quarter", true, 0, 0f, 0f),
                             ("head, mirrors only, no mirror", "Upper Body", false, 1, 0f, 0f),
                             ("head, mirrors only, in a mirror", "Upper Body", false, 1, 1f, 0f),
                             ("head, photos only, in a mirror", "Upper Body", false, 2, 1f, 0f),
                             ("head, photos only, in a photo", "Upper Body", false, 2, 0f, 3f),
                             ("head, either, in a photo", "Upper Body", false, 3, 0f, 1f),
                             ("head, both, in a photo", "Upper Body", false, 4, 0f, 1f),
                             ("head, both, mirror in a photo", "Upper Body", false, 4, 2f, 1f),
                         })
                {
                    // The modes are the shader's and are the same for any avatar: once is enough.
                    if (who != Avatars[0].name && mode != 0) continue;
                    Shoot(label, cameras[camera], body, mode, mirror, photo);
                }

                // From in front of the face, walking in: outside the volume, at its skin, inside it.
                var front = cameras["Front"].transform.position - hips;
                front.y = 0f;
                front.Normalize();
                void Stand(Vector3 at, Vector3 lookAt)
                {
                    close.transform.position = at;
                    close.transform.rotation = Quaternion.LookRotation(lookAt - at, Vector3.up);
                }

                foreach (var metres in new[] { 0.6f, 0.36f, 0.24f })
                {
                    Stand(head + front * metres, head);
                    Shoot("head, from " + metres.ToString("0.00") + " m", close, false, 0, 0f, 0f);
                }

                foreach (var metres in new[] { 0.9f, 0.5f, 0.3f })
                {
                    Stand(hips + Vector3.up * 0.25f + front * metres, hips + Vector3.up * 0.1f);
                    Shoot("body, from " + metres.ToString("0.00") + " m", close, true, 0, 0f, 0f);
                }

                // A viewer with their head on one side, then nearly upside down: the blocks stay level with the
                // ground, as the avatar does, while the board (which turns with the camera) stays square to the picture.
                foreach (var roll in new[] { 30f, 160f })
                {
                    Stand(head + front * 0.9f, head);
                    close.transform.rotation *= Quaternion.Euler(0f, 0f, roll);
                    Shoot("head, from 0.90 m, the viewer's head tilted " + roll.ToString("0") + " degrees", close, false, 0, 0f, 0f);
                }

                // And from straight above, where the ground has no level to give and the blocks square up with the picture.
                close.transform.position = head + Vector3.up * 1.1f;
                close.transform.rotation = Quaternion.LookRotation(Vector3.down, front) * Quaternion.Euler(0f, 0f, 30f);
                Shoot("head, from straight above, the view turned 30 degrees", close, false, 0, 0f, 0f);

                // The last of those, as the wearer's own client draws it: they are always inside their own volume, and see nothing of it.
                Shoot("body, from 0.30 m, on the wearer's own client", close, true, 0, 0f, 0f, wearer: true);
            }
            finally
            {
                Shader.SetGlobalFloat("_VRChatMirrorMode", 0f);
                Shader.SetGlobalFloat("_VRChatCameraMode", 0f);
                Object.DestroyImmediate(props);
                Object.DestroyImmediate(chequered);
                Object.DestroyImmediate(plain);
                Object.DestroyImmediate(chequers);
                Object.DestroyImmediate(instance);
                Object.DestroyImmediate(avatar);
            }

            return index;
        }
    }
}
