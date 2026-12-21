using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Wirenook.Assets.Editor;

namespace Wirenook.Validation.Editor
{
    /// <summary>
    /// Draws a cube in the avatar's toon shader four times in the
    /// validation scene's light: as the light probes light it, and as the
    /// light dial of things set down lights it at three of its levels
    /// (_WirenookSetLight, world-sync's placer), each by a property block
    /// as an animation would set it. dist/validation/set-light.png.
    /// </summary>
    public static class SetLightProbe
    {
        public static string Render()
        {
            var scene = ValidationScene.Open(out var added);
            var holder = new GameObject("Set Light Probe");
            try
            {
                var material = new Material(Shader.Find(ToonMaterial.ShaderName));
                var levels = new[] { -1f, Wirenook.WorldSync.Editor.Placer.LightLevel(0), Wirenook.WorldSync.Editor.Placer.LightLevel(3), Wirenook.WorldSync.Editor.Placer.LightLevel(Wirenook.WorldSync.Editor.Placer.LightRests) };
                for (var i = 0; i < levels.Length; i++)
                {
                    var cube = GameObject.CreatePrimitive(PrimitiveType.Cube);
                    Object.DestroyImmediate(cube.GetComponent<Collider>());
                    cube.transform.SetParent(holder.transform, false);
                    cube.transform.localPosition = new Vector3(-1.5f + i, 0.6f, 0f);
                    cube.transform.localRotation = Quaternion.Euler(20f, 35f, 0f);
                    cube.transform.localScale = Vector3.one * 0.6f;
                    var renderer = cube.GetComponent<MeshRenderer>();
                    renderer.sharedMaterial = material;
                    var block = new MaterialPropertyBlock();
                    block.SetFloat("_WirenookSetLight", levels[i] < 0f ? 0f : 1f);
                    block.SetFloat("_WirenookSetLightLevel", Mathf.Max(levels[i], 0f));
                    renderer.SetPropertyBlock(block);
                }

                var camera = new GameObject("Shot").AddComponent<Camera>();
                camera.transform.SetParent(holder.transform, false);
                camera.transform.localPosition = new Vector3(0f, 0.9f, -4f);
                camera.transform.LookAt(new Vector3(0f, 0.6f, 0f));
                camera.clearFlags = CameraClearFlags.SolidColor;
                camera.backgroundColor = new Color(0.2f, 0.2f, 0.25f);
                var target = new RenderTexture(1000, 400, 24);
                camera.targetTexture = target;
                camera.aspect = 2.5f;
                camera.Render();
                RenderTexture.active = target;
                var picture = new Texture2D(1000, 400, TextureFormat.RGB24, false);
                picture.ReadPixels(new Rect(0, 0, 1000, 400), 0, 0);
                RenderTexture.active = null;
                Directory.CreateDirectory("dist/validation");
                File.WriteAllBytes("dist/validation/set-light.png", picture.EncodeToPNG());
                camera.targetTexture = null;
                Object.DestroyImmediate(target);
                return "dist/validation/set-light.png: probes, then the dial at its lowest level, its fourth and where it rests";
            }
            finally
            {
                Object.DestroyImmediate(holder);
                if (added) EditorSceneManager.CloseScene(scene, true);
            }
        }
    }
}
