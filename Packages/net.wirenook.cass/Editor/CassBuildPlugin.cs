using System;
using System.Collections.Generic;
using System.Linq;
using nadena.dev.modular_avatar.core;
using nadena.dev.ndmf;
using nadena.dev.ndmf.animator;
using UnityEditor;
using UnityEngine;
using VRC.Dynamics;
using VRC.SDK3.Avatars.Components;
using VRC.SDK3.Avatars.ScriptableObjects;
using VRC.SDK3.Dynamics.Constraint.Components;
using VRC.SDK3.Dynamics.PhysBone.Components;
using Wirenook.Assets.Editor;
using Wirenook.Cass.Core;
using Wirenook.Cass.Editor;

[assembly: ExportsPlugin(typeof(CassBuildPlugin))]

namespace Wirenook.Cass.Editor
{
    /// <summary>
    /// The avatar's own step in the non-destructive build: choosing between
    /// its two fidelity levels.
    ///
    /// Blender exports the avatar twice, from the same generator and on the
    /// same skeleton: <c>cass.fbx</c>, and <c>cass-lite.fbx</c> with the body
    /// base's low-polygon mesh and coarser modelled parts. The prefabs hold
    /// the full model. For an Android or iOS build, or a variant marked
    /// <see cref="CassLiteModel"/>, each mesh is exchanged for the one of the
    /// same name in the lite export, on the copy the build works on.
    /// Everything else (materials, animators, physics, toggles) is shared,
    /// because both levels have the same objects, bones, blendshapes and UV
    /// tiles.
    ///
    /// A mobile build also loses the physics of garments it cannot show
    /// (see <see cref="RemoveMobilePhysics"/>).
    /// </summary>
    public sealed class CassBuildPlugin : Plugin<CassBuildPlugin>
    {
        public override string QualifiedName => "net.wirenook.cass";
        public override string DisplayName => "Cass";

        private const string ModularAvatar = "nadena.dev.modular-avatar";

        protected override void Configure()
        {
            // First of all: every later step should only ever see the meshes that ship.
            InPhase(BuildPhase.Resolving).BeforePlugin(ModularAvatar).Run("Use the low-polygon model", context =>
            {
                var root = context.AvatarRootObject;
                // Another avatar built by this pipeline (the wirenook bot) has its own step.
                if (!IsCass(root)) return;
                var worn = root.GetComponent<CassWardrobe>();
                var wardrobe = worn != null ? worn.wardrobe : null;
                var marker = root.GetComponent<CassLiteModel>();
                var parts = marker == null ? new string[0] : marker.only ?? new string[0];
                var lite = WirenookPlatform.IsMobile || (marker != null && parts.Length == 0);
                if (lite || !string.IsNullOrEmpty(wardrobe)) UseModel(root, CassSpec.ModelFor(wardrobe, lite));
                // A variant that makes room for what it carries by taking some meshes from the low-polygon model.
                if (!lite && parts.Length > 0) UseModel(root, CassSpec.ModelFor(wardrobe, true), parts.Contains, CassSpec.ModelFor(wardrobe, false));
                if (CassSpec.Gestures().PlainWardrobes.Contains(wardrobe ?? "")) WearPlainly(root);
                HoldOwnPoses(root, wardrobe);
                RestAs(root, wardrobe);
                if (!string.IsNullOrEmpty(wardrobe) && CassSpec.WardrobeSwitches().ContainsKey(wardrobe)) OfferWardrobeSwitches(root, wardrobe);
                if (wardrobe == "fancy") HangTheCape(root);
                DrawWhiteboardDeck(root);
                if (!WirenookPlatform.IsMobile) DrawHairWithFringe(root);
                if (WirenookPlatform.IsMobile)
                {
                    HideMobileTiles(root, wardrobe);
                    ShareOneSheet(root);
                    CassFancy.ShareOneSheet(root);
                    RemoveMobilePhysics(root, wardrobe);
                }

                // Last: it counts the PhysBones the build is left with.
                // The cyber wardrobe's chain skirt leaves its PC build at Good's limit of eight.
                var tight = wardrobe == "cyber" && !WirenookPlatform.IsMobile;
                CassMend.Build(root, tight || WirenookPlatform.IsMobile, tight);
            });

            InPhase(BuildPhase.Transforming).AfterPlugin(ModularAvatar).WithRequiredExtension(typeof(AnimatorServicesContext), sequence =>
                sequence.Run("Put the ears under the physics they share", context => CassMend.GatherEars(context.AvatarRootObject)));
        }

        /// <summary>
        /// Gives a variant the Outfit menu of its wardrobe, which leaves out the
        /// switches that have nothing to change in it (the boots and the hat of
        /// the fancy outfit, which has neither): the entry the root prefab adds,
        /// and whatever a feature installs into the shared Outfit menu (the
        /// shuffle), go to the wardrobe's own instead.
        /// </summary>
        public static void OfferWardrobeSwitches(GameObject avatar, string wardrobe)
        {
            var shared = AssetDatabase.LoadAssetAtPath<VRCExpressionsMenu>(CassMenus.OutfitMenuPath);
            var own = AssetDatabase.LoadAssetAtPath<VRCExpressionsMenu>(CassMenus.OutfitMenuPathFor(wardrobe));
            var entry = AssetDatabase.LoadAssetAtPath<VRCExpressionsMenu>(CassMenus.OutfitEntryPathFor(wardrobe));
            if (own == null || entry == null)
                throw new InvalidOperationException("The " + wardrobe + " wardrobe's Outfit menu is missing; rebuild (scripts/cass.sh rebuild): " + CassMenus.OutfitMenuPathFor(wardrobe));
            var sharedEntry = AssetDatabase.LoadAssetAtPath<VRCExpressionsMenu>(CassMenus.OutfitEntryPath);
            foreach (var installer in avatar.GetComponentsInChildren<ModularAvatarMenuInstaller>(true))
            {
                if (installer.menuToAppend == sharedEntry) installer.menuToAppend = entry;
                if (installer.installTargetMenu == shared) installer.installTargetMenu = own;
            }
        }

        /// <summary>
        /// The fancy outfit's cape and tailcoat hang from the skirt's ten
        /// chains, which were set for a flared skirt: little pull, gravity
        /// felt only away from rest, a hinge as far in as out, and other
        /// players' hands able to push them. On a cape that drifts, folds
        /// in against the seat and the legs, and gets snagged and tangled.
        /// Here they hang: more pull and gravity (felt at rest as well), the
        /// wearer's travel through the world left out, a limit that lets a
        /// chain swing far out (75 degrees) and hardly in (15), thicker
        /// chains against the leg colliders, and nobody else's contacts.
        /// Not yet watched in a client.
        /// </summary>
        public static void HangTheCape(GameObject avatar)
        {
            foreach (var bone in avatar.GetComponentsInChildren<VRCPhysBone>(true))
            {
                var chain = bone.rootTransform != null ? bone.rootTransform : bone.transform;
                if (!chain.name.StartsWith("Skirt", StringComparison.Ordinal)) continue;
                bone.pull = 0.35f;
                bone.spring = 0.12f;
                bone.gravity = 0.5f;
                bone.gravityFalloff = 0.3f;
                bone.immobileType = VRCPhysBoneBase.ImmobileType.World;
                bone.immobile = 0.5f;
                bone.radius = 0.05f;
                bone.maxAngleX = 45f;
                bone.limitRotation = new Vector3(30f * CassPrefabs.Outward(chain, 30f), 0f, 0f);
                bone.allowCollision = VRCPhysBoneBase.AdvancedBool.False;
            }
        }

        /// <summary>Whether an avatar wears cass's own model.</summary>
        public static bool IsCass(GameObject avatar)
        {
            return avatar.GetComponentsInChildren<SkinnedMeshRenderer>(true).Any(renderer =>
                renderer.sharedMesh != null && AssetDatabase.GetAssetPath(renderer.sharedMesh).StartsWith(CassSpec.Package + "/", StringComparison.Ordinal));
        }

        /// <summary>
        /// For a wardrobe whose garments the ears need not make way for
        /// (gestures.json, `plainWardrobes`; the cyber one wears a headset
        /// where the hat is): the poses and the moves a garment asks for
        /// are never taken up, and the colliders that stand for those
        /// garments go. The animator is the same one every wardrobe has, so
        /// this lays a layer over it that holds "nothing of the kind is
        /// worn" (<see cref="CassFx.PlainControllerPath"/>), after every
        /// other layer that has a say.
        /// </summary>
        public static void WearPlainly(GameObject avatar)
        {
            var garments = CassFx.Garments(CassSpec.Gestures());
            if (garments.Count == 0) return;
            LayOver(avatar, "Plainly Worn", CassFx.PlainControllerPath);
            RemoveColliders(avatar, collider => collider.Tile != null && garments.Contains(collider.Tile));
        }

        /// <summary>
        /// For a wardrobe with another garment on a tile the poses follow
        /// (the prairie one's hat): its own pose layer over the shared one
        /// (gestures.json, `inWardrobe`), and none of the capsules it
        /// is to go without (skeleton.json, `notIn`): one that stands for a garment
        /// it does not have.
        /// </summary>
        public static void HoldOwnPoses(GameObject avatar, string wardrobe)
        {
            if (string.IsNullOrEmpty(wardrobe)) return;
            if (CassSpec.WardrobesWithPoses().Contains(wardrobe))
                LayOver(avatar, "Poses: " + wardrobe, CassFx.PosesControllerPath(wardrobe));
            RemoveColliders(avatar, collider => collider.NotIn.Contains(wardrobe));
            EndChains(avatar, CassSpec.Skeleton().Extra.Where(bone => bone.NotIn.Contains(wardrobe)).Select(bone => bone.Name).ToList());
        }

        /// <summary>
        /// Ends the chains above the bones a wardrobe's garment does not
        /// reach (skeleton.json, `notIn`). VRChat counts a collision check
        /// for every bone of a chain, whether anything is weighted to it or
        /// not. The bones above move as they did: a PhysBone is worked out
        /// from the root down, and one that has become the last of its chain
        /// takes its length from the component's endpoint.
        /// </summary>
        public static void EndChains(GameObject avatar, IReadOnlyCollection<string> beyond)
        {
            if (beyond.Count == 0) return;
            foreach (var bone in avatar.GetComponentsInChildren<VRCPhysBoneBase>(true))
            {
                var ended = bone.GetRootTransform().GetComponentsInChildren<Transform>(true).Where(child => beyond.Contains(child.name)).ToList();
                if (ended.Count == 0) continue;
                if (bone.endpointPosition == Vector3.zero)
                    throw new InvalidOperationException("The PhysBone on " + bone.name + " has no endpoint, so the bone above the one it ends at would stand still.");
                bone.ignoreTransforms = bone.ignoreTransforms.Union(ended).ToList();
            }
        }

        /// <summary>
        /// Puts a wardrobe's resting outfit on where it is not the one the
        /// prefabs rest in (uv-tiles.json, `wardrobeRests`: the prairie one
        /// wears its hat): the switches' defaults, the tiles the materials
        /// show, the shapes that go with a garment (gestures.json,
        /// `shapesWhile`) and the colliders that stand for one, all on
        /// copies only this build sees. An Android or iOS build cannot take
        /// such a garment off again, so there the ears are told for good
        /// that it is worn.
        /// </summary>
        public static void RestAs(GameObject avatar, string wardrobe)
        {
            var shared = CassSpec.Tiles();
            var own = CassSpec.Tiles(wardrobe);
            var changed = own.Tiles.Where(tile => tile.Shown != shared.Get(tile.Id).Shown).ToList();
            if (changed.Count == 0) return;

            var rests = own.Defaults().ToDictionary(parameter => parameter.Parameter, parameter => parameter.Value);
            var descriptor = avatar.GetComponent<VRCAvatarDescriptor>();
            if (descriptor != null && descriptor.expressionParameters != null)
            {
                var parameters = UnityEngine.Object.Instantiate(descriptor.expressionParameters);
                parameters.name = descriptor.expressionParameters.name;
                foreach (var parameter in parameters.parameters)
                    if (rests.TryGetValue(parameter.name, out var on)) parameter.defaultValue = on ? 1f : 0f;
                descriptor.expressionParameters = parameters;
            }

            var resting = own.Resolve();
            SetTiles(avatar, own.Tiles.Where(tile => resting[tile.Id] != shared.Resolve()[tile.Id]).ToDictionary(tile => tile, tile => resting[tile.Id]));

            var gestures = CassSpec.Gestures();
            var renderers = avatar.GetComponentsInChildren<SkinnedMeshRenderer>(true);
            foreach (var tile in changed)
            {
                if (gestures.ShapesWhile.TryGetValue(tile.Id, out var meshes))
                {
                    foreach (var mesh in meshes)
                    {
                        var renderer = renderers.First(candidate => candidate.name == mesh.Key);
                        foreach (var shape in mesh.Value)
                            renderer.SetBlendShapeWeight(renderer.sharedMesh.GetBlendShapeIndex(shape.Key), tile.Shown ? shape.Value : 0f);
                    }
                }

                foreach (var collider in CassSpec.Skeleton().Colliders.Where(collider => collider.Tile == tile.Id))
                {
                    var bone = avatar.GetComponentsInChildren<Transform>(true).First(candidate => candidate.name == collider.Bone);
                    var component = SkeletonSpec.ColliderOn(bone, collider);
                    if (component != null) component.enabled = tile.Shown;
                }
            }

            if (WirenookPlatform.IsMobile && CassFx.Garments(gestures).Any(garment => own.Get(garment).Shown && own.Get(garment).Mobile))
                LayOver(avatar, "Always Worn", CassFx.DressedControllerPath);
        }

        /// <summary>Lays a controller's layers over the avatar's others: what the ears are told is worn, or a wardrobe's own poses.</summary>
        private static void LayOver(GameObject avatar, string name, string path)
        {
            var controller = AssetDatabase.LoadAssetAtPath<RuntimeAnimatorController>(path);
            if (controller == null)
                throw new InvalidOperationException("A layer to lay over the others is missing; rebuild (scripts/cass.sh rebuild): " + path);
            var holder = new GameObject(name);
            holder.transform.SetParent(avatar.transform, false);
            var merge = holder.AddComponent<ModularAvatarMergeAnimator>();
            merge.animator = controller;
            merge.layerType = VRCAvatarDescriptor.AnimLayerType.FX;
            merge.pathMode = MergeAnimatorPathMode.Absolute;
            merge.matchAvatarWriteDefaults = true;
            merge.layerPriority = PlainPriority;
        }

        /// <summary>After the features' own layers, which merge at priority 0: the shuffle says what is worn too.</summary>
        private const int PlainPriority = 1000;

        /// <summary>Takes some of the spec's colliders off the avatar and out of the chains' lists.</summary>
        private static void RemoveColliders(GameObject avatar, Func<BoneCollider, bool> which)
        {
            var bones = avatar.GetComponentsInChildren<Transform>(true);
            var gone = CassSpec.Skeleton().Colliders.Where(which)
                .Select(collider => (collider, bone: bones.FirstOrDefault(bone => bone.name == collider.Bone)))
                .Where(found => found.bone != null)
                .Select(found => SkeletonSpec.ColliderOn(found.bone, found.collider))
                .Where(collider => collider != null).ToList();
            if (gone.Count == 0) return;

            foreach (var bone in avatar.GetComponentsInChildren<VRCPhysBoneBase>(true))
                bone.colliders = bone.colliders.Where(collider => !gone.Contains(collider)).ToList();
            foreach (var collider in gone) UnityEngine.Object.DestroyImmediate(collider);
        }

        /// <summary>
        /// Hides the tiles a mobile build is not to carry (uv-tiles.json,
        /// `mobile`), on copies of the materials that only this build sees.
        /// The mobile step that follows cuts whatever a material hides at
        /// rest out of the mesh (WirenookBuildPlugin), so this is what takes
        /// a garment out of Android and iOS builds while it stays the
        /// resting outfit on PC.
        /// </summary>
        public static void HideMobileTiles(GameObject avatar, string wardrobe = null)
        {
            SetTiles(avatar, CassSpec.Tiles(wardrobe).Tiles.Where(tile => tile.Shown && !tile.Mobile).ToDictionary(tile => tile, tile => false));
        }

        /// <summary>Shows or hides tiles at rest, on copies of the materials that only this build sees.</summary>
        private static void SetTiles(GameObject avatar, Dictionary<Tile, bool> shown)
        {
            if (shown.Count == 0) return;

            var copies = new Dictionary<Material, Material>();
            foreach (var renderer in avatar.GetComponentsInChildren<Renderer>(true))
            {
                var materials = renderer.sharedMaterials;
                for (var i = 0; i < materials.Length; i++)
                {
                    var source = materials[i];
                    if (source == null || !source.HasProperty(ToonMaterial.TileProperty(0, 0))) continue;
                    if (!copies.TryGetValue(source, out var copy))
                    {
                        copy = new Material(source) { name = source.name };
                        foreach (var tile in shown) copy.SetFloat(ToonMaterial.TileProperty(tile.Key.Column, tile.Key.Row), tile.Value ? 0f : 1f);
                        copies[source] = copy;
                    }

                    materials[i] = copy;
                }

                renderer.sharedMaterials = materials;
            }
        }

        /// <summary>
        /// Draws everything on a hair sheet with one material in a PC build:
        /// the hair, its transparent fringe, the ears, the tail, and in some
        /// wardrobes the clothes (<see cref="CassMaterials.WithFringe"/>).
        /// The fringe would otherwise be a material slot of its own. Its
        /// faces come last in the mesh, so that the rest of the hair is
        /// already there to be seen through them. The meshes are copies
        /// that only this build sees.
        /// </summary>
        public static void DrawHairWithFringe(GameObject avatar)
        {
            bool OfHair(Material material) => material != null && material.name.StartsWith(CassMaterials.HairPrefix, StringComparison.Ordinal);
            bool OfFringe(Material material) => OfHair(material) && material.name.EndsWith(CassMaterials.FringeSuffix, StringComparison.Ordinal);

            var renderers = avatar.GetComponentsInChildren<SkinnedMeshRenderer>(true)
                .Where(renderer => renderer.sharedMesh != null && renderer.sharedMaterials.Length > 0 && renderer.sharedMaterials.All(OfHair)).ToList();
            var fringes = renderers.SelectMany(renderer => renderer.sharedMaterials).Where(OfFringe)
                .GroupBy(material => CassMaterials.SheetOf(material.name)).ToDictionary(group => group.Key, group => group.First());
            var made = new Dictionary<Material, Material>();
            foreach (var renderer in renderers)
            {
                var materials = renderer.sharedMaterials;
                var hair = materials.FirstOrDefault(material => !OfFringe(material));
                if (hair == null || !fringes.TryGetValue(hair.name, out var fringe)) continue;
                if (!made.TryGetValue(hair, out var both)) made[hair] = both = CassMaterials.WithFringe(hair, fringe);

                var mesh = UnityEngine.Object.Instantiate(renderer.sharedMesh);
                mesh.name = renderer.sharedMesh.name;
                bool Fades(int part) => OfFringe(materials[Math.Min(part, materials.Length - 1)]);
                var parts = Enumerable.Range(0, mesh.subMeshCount).OrderBy(part => Fades(part) ? 1 : 0).ToList();
                var colours = Enumerable.Repeat(Color.white, mesh.vertexCount).ToArray();
                foreach (var part in parts.Where(Fades))
                    foreach (var corner in mesh.GetTriangles(part)) colours[corner] = Color.black;
                var all = parts.SelectMany(part => mesh.GetTriangles(part)).ToArray();
                mesh.colors = colours;
                mesh.subMeshCount = 1;
                mesh.SetTriangles(all, 0);
                renderer.sharedMesh = mesh;
                renderer.sharedMaterials = new[] { both };
            }
        }

        /// <summary>
        /// Draws the whole figure with one material in a mobile build. The
        /// hair, the ears and the tail are painted on a sheet of their own
        /// (CassMaterials.HairMaterials), which is a second material and, on
        /// the part of the figure that has no blendshapes, a second slot;
        /// with the face's that is three, and Android and iOS allow two at
        /// Medium. So this build takes one picture that holds both, the
        /// atlas in its left half and the hair's sheet in its right
        /// (<see cref="CassMaterials.MobileSheetPath"/>), and moves every
        /// mesh's coordinates into its half, on copies that only this build
        /// sees. The mobile shaders read nothing but that picture, so the
        /// atlas's masks need no such treatment.
        /// </summary>
        public static void ShareOneSheet(GameObject avatar)
        {
            bool OfBody(Material material) => material != null && material.name == CassMaterials.Body.name;
            bool OfHair(Material material) => material != null && material.name.StartsWith(CassMaterials.HairPrefix, StringComparison.Ordinal);

            var renderers = avatar.GetComponentsInChildren<Renderer>(true)
                .Where(renderer => renderer.sharedMaterials.Any(material => OfBody(material) || OfHair(material))).ToList();
            var sheets = renderers.SelectMany(renderer => renderer.sharedMaterials).Where(OfHair).Select(material => CassMaterials.SheetOf(material.name)).Distinct().ToList();
            if (sheets.Count == 0) return;
            if (sheets.Count > 1)
                throw new InvalidOperationException("The avatar wears hair from more than one sheet (" + string.Join(", ", sheets) + "); a mobile build has room for one.");
            var path = CassMaterials.MobileSheetPath(sheets[0]);
            var picture = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if (picture == null)
                throw new InvalidOperationException("The mobile sheet is missing; run blender/scripts/make_hair_sheets.py and rebuild: " + path);
            var body = renderers.SelectMany(renderer => renderer.sharedMaterials).FirstOrDefault(OfBody);
            if (body == null) return;
            var shared = new Material(body) { name = body.name, mainTexture = picture };

            var moved = new Dictionary<Mesh, Mesh>();
            foreach (var renderer in renderers)
            {
                var materials = renderer.sharedMaterials;
                var onHair = materials.Any(OfHair);
                if (materials.Any(material => !OfBody(material) && !OfHair(material)) || (onHair && materials.Any(OfBody)))
                    throw new InvalidOperationException("\"" + renderer.name + "\" is drawn with more than one of the figure's materials, or with another beside it; its coordinates cannot be moved to one half of the mobile sheet.");
                var skinned = renderer as SkinnedMeshRenderer;
                var filter = renderer.GetComponent<MeshFilter>();
                var mesh = skinned != null ? skinned.sharedMesh : filter != null ? filter.sharedMesh : null;
                if (mesh == null) continue;
                if (!moved.TryGetValue(mesh, out var copy))
                {
                    copy = UnityEngine.Object.Instantiate(mesh);
                    copy.name = mesh.name;
                    var places = new List<Vector2>();
                    copy.GetUVs(0, places);
                    for (var i = 0; i < places.Count; i++)
                        places[i] = new Vector2(places[i].x * 0.5f + (onHair ? 0.5f : 0f), places[i].y);
                    copy.SetUVs(0, places);
                    // The hair's fringe has a transparent material on PC. Here it is drawn as the rest of the
                    // hair is, in the one slot.
                    if (copy.subMeshCount > 1)
                    {
                        var all = Enumerable.Range(0, copy.subMeshCount).SelectMany(part => copy.GetTriangles(part)).ToArray();
                        copy.subMeshCount = 1;
                        copy.SetTriangles(all, 0);
                    }

                    moved[mesh] = copy;
                }

                if (skinned != null) skinned.sharedMesh = copy;
                else filter.sharedMesh = copy;
                renderer.sharedMaterials = new[] { shared };
            }
        }

        /// <summary>
        /// Removes the PhysBones a mobile build has no use or no room for,
        /// and the colliders nothing else uses.
        ///
        /// No mobile shader can hide a UV tile, so a tile hidden at rest is
        /// cut away for good (WirenookBuildPlugin). A chain that carries
        /// only such a tile (skeleton.json, `tile`) is then moving nothing,
        /// but VRChat would still count it, and past its limits strips every
        /// dynamic from the avatar. A chain marked `pcOnly` goes whether its
        /// garment is shown or not: the skirt's thirty bones against four
        /// colliders are several times what Android and iOS allow. Avatar
        /// Optimizer drops or merges the bare bones afterwards.
        ///
        /// A bone that is carried with a limb (`follow`) and has lost its
        /// physics this way takes the larger share of the limb's turn that
        /// the spec gives for that case: with no collider left to keep a
        /// knee from coming through the cloth, the cloth has to go further
        /// with the knee.
        /// </summary>
        public static void RemoveMobilePhysics(GameObject avatar, string wardrobe = null)
        {
            var tiles = CassSpec.Tiles(wardrobe);
            var skeleton = CassSpec.Skeleton();
            // A collider that stands for a garment this build does not have is pushing for nothing.
            RemoveColliders(avatar, collider => collider.Tile != null && !(tiles.Get(collider.Tile).Shown && tiles.Get(collider.Tile).Mobile));
            var cut = new HashSet<string>(skeleton.ChainRoots()
                .Where(chain => chain.PcOnly || (chain.Tile != null && !(tiles.Get(chain.Tile).Shown && tiles.Get(chain.Tile).Mobile)))
                .Select(chain => chain.Name));
            if (cut.Count == 0) return;

            var kept = new HashSet<VRCPhysBoneColliderBase>();
            var orphaned = new HashSet<VRCPhysBoneColliderBase>();
            foreach (var bone in avatar.GetComponentsInChildren<VRCPhysBoneBase>(true))
            {
                var removed = cut.Contains(bone.GetRootTransform().name);
                (removed ? orphaned : kept).UnionWith(bone.colliders.Where(collider => collider != null));
                if (removed) UnityEngine.Object.DestroyImmediate(bone);
            }

            foreach (var collider in orphaned.Where(collider => !kept.Contains(collider)))
                UnityEngine.Object.DestroyImmediate(collider);

            var bones = avatar.GetComponentsInChildren<Transform>(true);
            foreach (var follow in skeleton.FollowBones().Where(bone => cut.Contains(bone.Name)))
            {
                var helper = bones.First(bone => bone.name == follow.Name);
                helper.GetComponent<VRCRotationConstraint>().GlobalWeight = follow.FollowWeightAlone;
            }
        }

        /// <summary>
        /// Exchanges every mesh that comes from the export the prefabs hold
        /// for its namesake in another: the low-polygon level, another
        /// wardrobe, or both.
        /// </summary>
        /// <param name="which">Which meshes, by name; null is all of them.</param>
        /// <param name="from">The export the avatar holds now, when an earlier exchange has changed it from the prefabs' own.</param>
        public static void UseModel(GameObject avatar, string modelPath, Func<string, bool> which = null, string from = null)
        {
            var full = new HashSet<Mesh>(AssetDatabase.LoadAllAssetsAtPath(from ?? CassSpec.ModelPath).OfType<Mesh>());
            var lite = AssetDatabase.LoadAssetAtPath<GameObject>(modelPath);
            if (lite == null)
                throw new InvalidOperationException("The model this build is made from is missing; export it from Blender (scripts/cass.sh export): " + modelPath);
            var sources = lite.GetComponentsInChildren<SkinnedMeshRenderer>(true).ToDictionary(renderer => renderer.name);

            // The two exports list a mesh's bones in their own order, so bones are matched by name.
            var bones = new Dictionary<string, Transform>();
            foreach (var transform in avatar.GetComponentsInChildren<Transform>(true))
            {
                if (!bones.ContainsKey(transform.name)) bones[transform.name] = transform;
            }

            foreach (var renderer in avatar.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (renderer.sharedMesh == null || !full.Contains(renderer.sharedMesh)) continue;
                if (which != null && !which(renderer.name)) continue;
                if (!sources.TryGetValue(renderer.name, out var source))
                    throw new InvalidOperationException(modelPath + " has no mesh named \"" + renderer.name + "\"; every export must have the same objects.");
                if (source.sharedMesh.blendShapeCount != renderer.sharedMesh.blendShapeCount)
                    throw new InvalidOperationException("\"" + renderer.name + "\" has " + source.sharedMesh.blendShapeCount +
                                                        " blendshapes in " + modelPath + " and " + renderer.sharedMesh.blendShapeCount + " in the full one.");

                var missing = source.bones.Where(bone => !bones.ContainsKey(bone.name)).Select(bone => bone.name).ToList();
                if (missing.Count > 0)
                    throw new InvalidOperationException("The avatar lacks bones that \"" + renderer.name + "\" in " + modelPath + " is skinned to: " + string.Join(", ", missing));

                renderer.sharedMesh = source.sharedMesh;
                renderer.bones = source.bones.Select(bone => bones[bone.name]).ToArray();

                // A wardrobe made from a bought outfit draws its garments with materials of its own.
                if (source.sharedMaterials.Any(material => material != null && CassFancy.Owns(material.name)))
                {
                    if (source.sharedMaterials.Any(material => material == null || !AssetDatabase.GetAssetPath(material).StartsWith(CassFancy.Folder + "/", StringComparison.Ordinal)))
                        throw new InvalidOperationException("\"" + renderer.name + "\" in " + modelPath + " is not drawn with the wardrobe's materials; rebuild (scripts/cass.sh rebuild).");
                    renderer.sharedMaterials = source.sharedMaterials;
                }
                // And every model brings the sheet its hair, ears and tail are painted for, and whatever
                // else of it is on that sheet (the casual wardrobe's shorts).
                else if (source.sharedMaterials.Any(material => material != null && material.name.StartsWith(CassMaterials.HairPrefix, StringComparison.Ordinal)))
                {
                    if (source.sharedMaterials.Any(material => material == null || AssetDatabase.GetAssetPath(material) != CassMaterials.PathFor(material.name)))
                        throw new InvalidOperationException("\"" + renderer.name + "\" in " + modelPath + " is not drawn with the hair's generated material; rebuild (scripts/cass.sh rebuild).");
                    renderer.sharedMaterials = source.sharedMaterials;
                }
                // A mesh that had one of those and has the body's material now takes that.
                else if (renderer.sharedMaterials.Any(material => material != null && material.name.StartsWith(CassMaterials.HairPrefix, StringComparison.Ordinal)))
                {
                    renderer.sharedMaterials = source.sharedMaterials;
                }
            }

            Stand(avatar, lite, bones);
        }

        /// <summary>
        /// Stands the avatar as the model it now wears stands. Every export
        /// has the same bones, but not at the same height: a wardrobe in
        /// heels (the casual one; blender/scripts/kitbash/casual.py) is
        /// built with the whole skeleton raised by the height of its soles,
        /// so that the figure stands on the ground in them. Exchanging the
        /// meshes alone would leave the avatar on the other export's
        /// skeleton, with its soles under the floor. So where the hips rest
        /// at another height in the model, the avatar takes that rest, the
        /// model's own description of the skeleton (which is where VRChat
        /// and the animator have the height of the hips and the feet from),
        /// and a viewpoint raised as far.
        ///
        /// The heeled wardrobes' thighs are longer as well (`heeledThigh` in
        /// Spec/proportions.json), so every other bone that rests elsewhere
        /// on its parent there than in the export the prefabs hold is moved
        /// as far as the two exports differ. What something else on the
        /// avatar has done to a bone is kept.
        /// </summary>
        private static void Stand(GameObject avatar, GameObject model, Dictionary<string, Transform> bones)
        {
            var hipsName = CassSpec.Skeleton().Humanoid[HumanBodyBones.Hips];
            var theirs = model.GetComponentsInChildren<Transform>(true).FirstOrDefault(bone => bone.name == hipsName);
            if (theirs == null || !bones.TryGetValue(hipsName, out var mine)) return;
            var lift = model.transform.InverseTransformPoint(theirs.position).y - avatar.transform.InverseTransformPoint(mine.position).y;
            if (Mathf.Abs(lift) < 1e-4f) return;

            mine.position += avatar.transform.TransformVector(new Vector3(0f, lift, 0f));
            var held = AssetDatabase.LoadAssetAtPath<GameObject>(CassSpec.ModelPath).GetComponentsInChildren<Transform>(true)
                .GroupBy(bone => bone.name).ToDictionary(bone => bone.Key, bone => bone.First());
            foreach (var bone in theirs.GetComponentsInChildren<Transform>(true))
            {
                if (bone == theirs || !bones.TryGetValue(bone.name, out var moved) || !held.TryGetValue(bone.name, out var was)) continue;
                var shift = bone.localPosition - was.localPosition;
                if (shift.sqrMagnitude > 1e-10f) moved.localPosition += shift;
                if (Quaternion.Angle(bone.localRotation, was.localRotation) > 0.01f)
                    moved.localRotation = moved.localRotation * Quaternion.Inverse(was.localRotation) * bone.localRotation;
            }

            var animator = avatar.GetComponent<Animator>();
            var described = model.GetComponent<Animator>();
            if (animator == null || described == null || described.avatar == null)
                throw new InvalidOperationException(AssetDatabase.GetAssetPath(model) + " stands " + lift.ToString("0.000") + " m higher than the avatar and has no skeleton description to take.");
            animator.avatar = described.avatar;
            var descriptor = avatar.GetComponent<VRCAvatarDescriptor>();
            if (descriptor != null) descriptor.ViewPosition += new Vector3(0f, lift, 0f);
        }

        /// <summary>The wearer's own slides for the whiteboard (party-tricks), which are not in the repository.</summary>
        private const string LocalWhiteboardDeck = "Assets/Local/Whiteboard/deck.png";

        /// <summary>
        /// Draws the whiteboard with the wearer's deck where there is one in
        /// this project: the repository's board is blank, and the slides a
        /// wearer talks over (screenshots of other people's pages among them)
        /// are theirs and are kept out of it, as bought assets are.
        /// </summary>
        private static void DrawWhiteboardDeck(GameObject root)
        {
            var deck = AssetDatabase.LoadAssetAtPath<Texture2D>(LocalWhiteboardDeck);
            if (deck == null) return;
            foreach (var renderer in root.GetComponentsInChildren<MeshRenderer>(true))
            {
                var material = renderer.sharedMaterial;
                if (renderer.name != "Board" || material == null || material.name != "whiteboard") continue;
                renderer.sharedMaterial = new Material(material) { name = "whiteboard (local deck)", mainTexture = deck };
            }
        }
    }
}