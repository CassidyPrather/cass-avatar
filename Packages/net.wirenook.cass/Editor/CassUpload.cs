using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading.Tasks;
using nadena.dev.ndmf;
using UnityEditor;
using UnityEngine;
using VRC.Core;
using VRC.SDK3A.Editor;
using VRC.SDKBase.Editor;
using VRC.SDKBase.Editor.Api;
using Wirenook.Assets.Editor;
using Wirenook.Cass.Core;

namespace Wirenook.Cass.Editor
{
    /// <summary>
    /// Uploads a variant with its name, description, tags, visibility and
    /// thumbnail filled in from the project instead of typed into the SDK
    /// panel, and refuses when the result would break the upload policy.
    ///
    /// VRChat still asks the person uploading to confirm they hold the rights
    /// to the content. That confirmation is theirs to give, so this drives the
    /// SDK's own upload path and leaves that dialog to them.
    /// </summary>
    public static class CassUpload
    {
        /// <summary>True while an upload started here is running, so the panel hook stands down.</summary>
        public static bool Running { get; private set; }

        [MenuItem("Tools/Wirenook/Cass/Upload cass")]
        private static void UploadDefaultMenu() => UploadFromMenu("cass");

        [MenuItem("Tools/Wirenook/Cass/Upload cass-adv")]
        private static void UploadAdventureMenu() => UploadFromMenu("cass-adv");

        private static async void UploadFromMenu(string slug)
        {
            try
            {
                var result = await Upload(slug);
                EditorUtility.DisplayDialog("Uploaded " + slug, result, "OK");
            }
            catch (Exception e)
            {
                Debug.LogException(e);
                EditorUtility.DisplayDialog("Upload of " + slug + " failed", e.Message, "OK");
            }
        }

        /// <summary>What an upload of a variant would send, without sending it.</summary>
        public static string Preview(string slug)
        {
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(CassBuild.LoadVariant(slug));
            try
            {
                var record = Compose(instance, default, out var dropped);
                var problems = Check(record, instance);
                return "name: " + record.Name + "\n" +
                       "description: " + record.Description + "\n" +
                       "tags: " + string.Join(", ", record.Tags) + "\n" +
                       (dropped.Count > 0 ? "dropped tags (over the limit): " + string.Join(", ", dropped) + "\n" : "") +
                       "release: " + record.ReleaseStatus + "\n" +
                       "blueprint: " + Blueprint(instance) + "\n" +
                       (problems.Count == 0 ? "policy: ok" : "policy: FAILS\n  " + string.Join("\n  ", problems));
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(instance);
            }
        }

        /// <summary>What VRChat currently holds for a variant that has been uploaded.</summary>
        public static async Task<string> Live(string slug)
        {
            var variant = CassBuild.LoadVariant(slug);
            var pipeline = variant.GetComponent<PipelineManager>();
            var blueprint = pipeline != null ? pipeline.blueprintId : "";
            if (string.IsNullOrEmpty(blueprint)) return slug + " has not been uploaded.";

            await SignedIn();
            var live = await VRCApi.GetAvatar(blueprint, true);
            var problems = Check(live, variant);
            return "id: " + live.ID + "\n" +
                   "name: " + live.Name + "\n" +
                   "description: " + live.Description + "\n" +
                   "tags: " + string.Join(", ", live.Tags ?? new List<string>()) + "\n" +
                   "release: " + live.ReleaseStatus + "\n" +
                   // Which build is up there: compare with the commits of the code it was built from.
                   "updated: " + live.UpdatedAt.ToLocalTime().ToString("yyyy-MM-dd HH:mm") + " (version " + live.Version + ")\n" +
                   "platforms: " + string.Join(", ", (live.UnityPackages ?? new List<VRCUnityPackage>())
                       .Select(package => package.Platform).Distinct().OrderBy(platform => platform)) + "\n" +
                   // A platform listed above may hold only an impostor or a build older than the PC one,
                   // which VRChat does not offer as that platform's avatar: the newest of each kind, per platform.
                   string.Concat((live.UnityPackages ?? new List<VRCUnityPackage>())
                       .GroupBy(package => package.Platform + " " + (string.IsNullOrEmpty(package.Variant) ? "standard" : package.Variant))
                       .OrderBy(group => group.Key)
                       .Select(group => group.OrderByDescending(package => package.CreatedAt).First())
                       .Select(package => "  " + package.Platform + " " + (string.IsNullOrEmpty(package.Variant) ? "standard" : package.Variant) +
                                          ": " + package.CreatedAt.ToLocalTime().ToString("yyyy-MM-dd HH:mm") + ", Unity " + package.UnityVersion +
                                          ", asset version " + package.AssetVersion + "\n")) +
                   (problems.Count == 0 ? "policy: ok" : "policy: FAILS\n  " + string.Join("\n  ", problems));
        }

        /// <summary>
        /// What VRChat still holds that nothing here makes any more: every
        /// variant Spec/variants.json lists under `deprecated`, with its
        /// avatar's name there and when it was last sent, or a note that
        /// it is gone. Reads only; <see cref="Retire"/> deletes.
        /// </summary>
        public static async Task<string> Obsolete()
        {
            var spec = CassSpec.Variants();
            if (spec.Deprecated.Count == 0) return "Spec/variants.json lists nothing as deprecated.";
            await SignedIn();
            var lines = new List<string>();
            foreach (var gone in spec.Deprecated)
            {
                var replaced = string.IsNullOrEmpty(gone.ReplacedBy) ? "" : "; replaced by " + gone.ReplacedBy;
                if (string.IsNullOrEmpty(gone.AvatarId))
                {
                    lines.Add(gone.Slug + ": never uploaded" + replaced);
                    continue;
                }

                try
                {
                    var live = await VRCApi.GetAvatar(gone.AvatarId, true);
                    lines.Add(gone.Slug + ": still on VRChat as \"" + live.Name + "\" (" + gone.AvatarId + ", " + live.ReleaseStatus + ", last sent " +
                              live.UpdatedAt.ToLocalTime().ToString("yyyy-MM-dd") + ")" + replaced);
                }
                catch (Exception error)
                {
                    lines.Add(gone.Slug + ": not on VRChat any more, or cannot be read (" + gone.AvatarId + "): " + error.Message.Split('\n')[0] + replaced);
                }
            }

            return string.Join("\n", lines);
        }

        /// <summary>
        /// Takes a deprecated variant's avatar down from VRChat. It is gone
        /// for good: the id cannot be had again, and anyone who had the
        /// avatar as a favourite or was wearing a clone's source loses it.
        /// Only a variant that Spec/variants.json lists under `deprecated`
        /// can be retired, so that what replaced it is written down first.
        /// </summary>
        public static async Task<string> Retire(string slug)
        {
            var spec = CassSpec.Variants();
            if (spec.Variants.Any(variant => variant.Slug == slug))
                throw new InvalidOperationException(slug + " is still a variant. Move it to `deprecated` in Spec/variants.json first.");
            var gone = spec.Deprecated.FirstOrDefault(variant => variant.Slug == slug)
                       ?? throw new InvalidOperationException("Spec/variants.json lists no deprecated variant named " + slug + ".");
            if (string.IsNullOrEmpty(gone.AvatarId)) return slug + " was never uploaded; there is nothing to take down.";
            if (spec.Variants.Any(variant => CassPrefabs.BlueprintOf(variant.Slug) == gone.AvatarId))
                throw new InvalidOperationException(slug + "'s avatar id is in use by a variant that is still made. Nothing was deleted.");

            await SignedIn();
            VRCAvatar live;
            try
            {
                live = await VRCApi.GetAvatar(gone.AvatarId, true);
            }
            catch (Exception error)
            {
                return slug + " (" + gone.AvatarId + ") is not on VRChat any more, or cannot be read: " + error.Message;
            }

            await VRCApi.DeleteAvatar(gone.AvatarId);
            return "Deleted " + slug + " (" + live.Name + ", " + gone.AvatarId + ") from VRChat." +
                   (string.IsNullOrEmpty(gone.ReplacedBy) ? "" : " What it carried is in " + gone.ReplacedBy + ".");
        }

        /// <summary>
        /// Sends a variant's name, description, tags and visibility to
        /// VRChat without building or uploading the avatar again.
        /// </summary>
        /// <summary>Refuses a variant that is only a base for others: it has no avatar on VRChat to send anything to.</summary>
        private static void NotABase(string slug)
        {
            var variant = CassSpec.Variants().Variants.FirstOrDefault(candidate => candidate.Slug == slug);
            if (variant != null && variant.Base)
                throw new InvalidOperationException(slug + " is a base (Spec/variants.json): it is built and checked, and never uploaded.");
        }

        public static async Task<string> Publish(string slug)
        {
            NotABase(slug);
            await SignedIn();

            var instance = (GameObject)PrefabUtility.InstantiatePrefab(CassBuild.LoadVariant(slug));
            try
            {
                var blueprint = Blueprint(instance);
                if (string.IsNullOrEmpty(blueprint)) return slug + " has not been uploaded.";
                await SendRecord(instance, blueprint);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(instance);
            }

            return await Live(slug);
        }

        /// <summary>
        /// Waits for the SDK to be signed in. It signs itself in again after
        /// every script reload, but only once its control panel has been
        /// drawn, so a panel that is closed or hidden behind another tab
        /// leaves it signed out indefinitely.
        /// </summary>
        private static async Task<IVRCSdkAvatarBuilderApi> SignedIn()
        {
            IVRCSdkAvatarBuilderApi builder = null;
            bool Ready() => APIUser.IsLoggedIn && VRCSdkControlPanel.TryGetBuilder(out builder);

            if (Ready()) return builder;
            EditorApplication.ExecuteMenuItem("VRChat SDK/Show Control Panel");
            for (var waited = 0; waited < 40 && !Ready(); waited++) await Task.Delay(500);
            if (Ready()) return builder;

            throw new InvalidOperationException(APIUser.IsLoggedIn
                ? "The VRChat SDK control panel has not shown its Builder tab. Open it and run this again."
                : "Sign in to VRChat in the SDK control panel (it is open now), then run this again.");
        }

        /// <summary>Replaces the name, description, tags and visibility VRChat holds with the variant's.</summary>
        /// <returns>VRChat's record afterwards.</returns>
        private static async Task<VRCAvatar> SendRecord(GameObject instance, string blueprint)
        {
            var live = await VRCApi.GetAvatar(blueprint, true);
            var record = Compose(instance, live, out _);
            var problems = Check(record, instance);
            if (problems.Count > 0)
                throw new InvalidOperationException("Refused by the upload policy:\n  " + string.Join("\n  ", problems));

            await VRCApi.UpdateAvatarInfo(blueprint, record);
            return await VRCApi.GetAvatar(blueprint, true);
        }

        /// <summary>
        /// Whether the picture VRChat holds for an avatar is exactly the one
        /// an upload would send. The SDK crops a thumbnail before sending it
        /// and VRChat compares hashes of what arrives, so this crops the same
        /// way first. The SDK keeps its cropping to itself, hence the
        /// reflection; when anything here cannot be worked out the answer is
        /// no, and the upload sends the picture as it always did.
        /// </summary>
        private static async Task<bool> HoldsThumbnail(VRCAvatar existing, string thumbnail)
        {
            if (string.IsNullOrEmpty(existing.ID) || string.IsNullOrEmpty(existing.ImageUrl)) return false;

            var sent = Cropped(thumbnail);
            if (sent == null) return false;

            string hash;
            using (var md5 = System.Security.Cryptography.MD5.Create())
                hash = Convert.ToBase64String(md5.ComputeHash(File.ReadAllBytes(sent)));

            var file = await VRCApi.Get<VRCFile>("file/" + ApiFile.ParseFileIdFromFileAPIUrl(existing.ImageUrl), forceRefresh: true);
            var latest = file.GetLatestVersion();
            return latest >= 0 && file.Versions[latest]?.File?.MD5 == hash;
        }

        /// <summary>The picture as the SDK would send it, cropped its way; null when its cropping cannot be reached.</summary>
        private static string Cropped(string thumbnail)
        {
            var crop = typeof(VRC.SDKBase.VRC_EditorTools).GetMethod("CropImage", BindingFlags.Static | BindingFlags.NonPublic);
            if (crop == null || crop.GetParameters().Length != 6) return null;
            var sent = crop.Invoke(null, new object[] { thumbnail, 800f, 600f, true, false, false }) as string;
            return string.IsNullOrEmpty(sent) || !File.Exists(sent) ? null : sent;
        }

        /// <summary>
        /// The picture is of the PC build wherever a variant has one: an
        /// upload for Android or iOS would otherwise replace it with a
        /// picture of the low-polygon model, and the platform uploaded last
        /// would decide what everyone sees.
        /// </summary>
        private static bool PictureIsAnothers(Variant spec, Platform platform)
        {
            return platform != Platform.Pc && spec.Platforms.Contains(Platform.Pc);
        }

        /// <summary>
        /// Sends a variant's picture and nothing else: no build goes up and
        /// no platform's avatar changes. For a new look in
        /// Spec/thumbnails.json, or a picture an upload left stale.
        /// </summary>
        public static async Task<string> Picture(string slug)
        {
            using (new ConsoleKeptShut()) return await PictureBehindThePanel(slug);
        }

        private static async Task<string> PictureBehindThePanel(string slug)
        {
            NotABase(slug);
            WirenookPlatform.Pretend("");
            var platform = WirenookPlatform.Active;
            var spec = CassSpec.Variants().Variants.First(candidate => candidate.Slug == slug);
            if (PictureIsAnothers(spec, platform) || !spec.Platforms.Contains(platform))
                throw new InvalidOperationException(slug + "'s picture is taken of its " + WirenookPlatform.Name(spec.Platforms.Contains(Platform.Pc) ? Platform.Pc : spec.Platforms[0]) +
                                                    " build. Switch with scripts/cass.sh platform.");

            var blueprint = Blueprint(CassBuild.LoadVariant(slug));
            if (string.IsNullOrEmpty(blueprint)) return slug + " has not been uploaded; its first upload sends its picture.";

            await SignedIn();
            var existing = await VRCApi.GetAvatar(blueprint, true);
            var thumbnail = Thumbnail(slug, out _);
            if (await HoldsThumbnail(existing, thumbnail)) return slug + ": VRChat already holds this picture.";
            var sent = Cropped(thumbnail);
            if (sent == null) throw new InvalidOperationException("The SDK's own cropping of a thumbnail could not be reached; send the picture with an upload.");
            var updated = await VRCApi.UpdateAvatarImage(blueprint, existing, sent);
            return updated.ImageUrl != existing.ImageUrl
                ? "Sent " + slug + "'s picture (" + blueprint + ")."
                : slug + ": VRChat kept the picture it had.";
        }

        /// <summary>
        /// Whether the SDK would stop an upload of this variant to ask for
        /// the rights agreement: "no", or "yes" and why. It asks in a window
        /// that blocks the whole editor, and every command after it waits
        /// without a word, so a run nobody is watching asks this first
        /// (`CASS_UNATTENDED` in scripts/cass.sh) and passes the variant over.
        /// The SDK keeps an agreement per avatar id for the editor's session.
        /// </summary>
        public static async Task<string> Asks(string slug)
        {
            await SignedIn();
            var prefab = CassBuild.LoadVariant(slug);
            var blueprint = prefab.GetComponent<PipelineManager>()?.blueprintId;
            if (string.IsNullOrEmpty(blueprint)) return "yes: " + slug + " has no avatar id yet, and the SDK asks for every new one";

            // Internal to the SDK. One that has renamed it is taken to ask.
            var has = typeof(VRC.SDKBase.VRCCopyrightAgreement).GetMethod("HasAgreement", BindingFlags.Static | BindingFlags.NonPublic);
            if (has == null) return "yes: this SDK does not say whether an agreement is recorded";
            var agreed = await (Task<bool>)has.Invoke(null, new object[] { blueprint });
            return agreed ? "no" : "yes: no rights agreement is recorded for " + blueprint + " in this session of the editor";
        }

        /// <summary>
        /// Gives a variant that has never been uploaded its avatar id, and
        /// returns it: the record the SDK would make at the start of a first
        /// upload, made now. The SDK asks for the rights agreement per id,
        /// so a first upload nobody is watching needs the id beforehand.
        /// A variant that has an id keeps it.
        /// </summary>
        public static async Task<string> Reserve(string slug)
        {
            NotABase(slug);
            await SignedIn();
            CassPrefabs.SeparateBlueprints();
            var prefab = CassBuild.LoadVariant(slug);
            var held = prefab.GetComponent<PipelineManager>()?.blueprintId;
            if (!string.IsNullOrEmpty(held)) return held;

            var instance = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            try
            {
                var record = Compose(instance, default, out _);
                var made = await VRCApi.CreateAvatarRecord(record, (status, amount) => { }, default);
                if (string.IsNullOrEmpty(made.ID)) throw new InvalidOperationException("VRChat made no record for " + slug);
                SaveBlueprint(slug, made.ID);
                CassPrefabs.SeparateBlueprints();
                return made.ID;
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(instance);
                Tidy(slug);
            }
        }

        /// <summary>Builds and uploads a variant. Needs an account signed in through the SDK control panel.</summary>
        public static async Task<string> Upload(string slug)
        {
            using (new ConsoleKeptShut()) return await UploadBehindThePanel(slug);
        }

        /// <summary>
        /// Keeps the build framework's console (NDMF Console) from opening
        /// for as long as it lives. Every build ends by showing that window
        /// if anything at all was reported, and Avatar Optimizer reports its
        /// results and any newer release of itself on every build. Docked
        /// beside the VRChat SDK's control panel, as it is by default, the
        /// console takes the panel's tab. The SDK asks for the rights
        /// agreement inside that panel: hidden, the question is put where
        /// nobody sees it and the upload waits for good, and the panel's own
        /// leaving can throw (VRCSdkControlPanelBuilder, on detaching),
        /// which ends the build that caused it. What a build reports is
        /// still in the editor's log and in what the build returns.
        /// </summary>
        private sealed class ConsoleKeptShut : IDisposable
        {
            private readonly bool _was = nadena.dev.ndmf.ui.ErrorReportWindow.DISABLE_WINDOW;

            public ConsoleKeptShut()
            {
                nadena.dev.ndmf.ui.ErrorReportWindow.DISABLE_WINDOW = true;
            }

            public void Dispose()
            {
                nadena.dev.ndmf.ui.ErrorReportWindow.DISABLE_WINDOW = _was;
            }
        }

        private static async Task<string> UploadBehindThePanel(string slug)
        {
            NotABase(slug);
            // The SDK builds for the editor's active target, whatever a build
            // has been told to pretend.
            WirenookPlatform.Pretend("");
            var platform = WirenookPlatform.Active;
            var spec = CassSpec.Variants().Variants.First(candidate => candidate.Slug == slug);
            if (!spec.Platforms.Contains(platform))
                throw new InvalidOperationException(slug + " is not built for " + WirenookPlatform.Name(platform) +
                                                    " (Spec/variants.json lists its platforms). Switch with scripts/cass.sh platform.");

            var builder = await SignedIn();

            // Uploading to an id replaces whatever avatar holds it.
            CassPrefabs.SeparateBlueprints();
            var sharing = CassPrefabs.SharesBlueprintWith(slug);
            if (sharing != null)
                throw new InvalidOperationException(
                    slug + " and " + sharing + " hold the same avatar id, so uploading one would replace the other. " +
                    "Clear the blueprint id on whichever variant prefab has not been uploaded.");

            var thumbnail = Thumbnail(slug, out var report);

            var prefab = CassBuild.LoadVariant(slug);
            var instance = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
            Running = true;
            try
            {
                var blueprint = Blueprint(instance);
                var existing = string.IsNullOrEmpty(blueprint) ? default : await VRCApi.GetAvatar(blueprint, true);
                var record = Compose(instance, existing, out var dropped);
                foreach (var tag in dropped)
                    Debug.LogWarning("[cass] Tag " + tag + " was dropped: VRChat accepts " + Wirenook.Assets.Core.FeatureTags.Limit + " tags per avatar.");

                var problems = Check(record, instance);
                if (problems.Count > 0)
                    throw new InvalidOperationException("Upload refused by the upload policy:\n  " + string.Join("\n  ", problems));

                // VRChat refuses a file identical to the one it holds, and the
                // SDK sends the picture before the bundle, so an unchanged
                // picture would stop the upload before the avatar itself
                // went out. Left out, VRChat keeps the picture it has.
                if (await HoldsThumbnail(existing, thumbnail)) thumbnail = null;
                if (PictureIsAnothers(spec, platform) && !string.IsNullOrEmpty(existing.ImageUrl)) thumbnail = null;

                await builder.BuildAndUpload(instance, record, thumbnail);

                // The SDK writes a newly reserved id onto the scene copy only;
                // keep it with the variant so the next upload updates the same avatar.
                var assigned = Blueprint(instance);
                if (assigned != blueprint) SaveBlueprint(slug, assigned);

                // A first upload goes out with the record VRChat handed back
                // when the SDK reserved the id, not the one composed here,
                // and that one is private. Send ours once the avatar exists.
                var live = await VRCApi.GetAvatar(assigned, true);
                if (Check(live, instance).Count > 0) live = await SendRecord(instance, assigned);
                var drift = Check(live, instance);
                return "Uploaded " + slug + " for " + WirenookPlatform.Name(platform) + " as " + assigned + " (" + report.performanceRank + ")." +
                       (drift.Count == 0
                           ? " VRChat's record matches the upload policy."
                           : " But VRChat's record does not match the upload policy:\n  " + string.Join("\n  ", drift));
            }
            finally
            {
                Running = false;
                UnityEngine.Object.DestroyImmediate(instance);
                Tidy(slug);
            }
        }

        /// <summary>
        /// Puts the open scene back the way it was before an upload. The SDK
        /// saves the scene while the copy it builds from is in it, so the
        /// file on disk keeps that copy even though it is destroyed here, and
        /// the next time the scene loads the copy stands in every picture
        /// taken there. This removes any copy still in the scene and saves
        /// the scene without it.
        /// </summary>
        /// <returns>How many copies were still in the scene.</returns>
        public static int Tidy(string slug)
        {
            var prefab = CassBuild.LoadVariant(slug);
            var scene = UnityEngine.SceneManagement.SceneManager.GetActiveScene();
            var leftovers = scene.GetRootGameObjects()
                .Where(root => PrefabUtility.GetCorrespondingObjectFromSource(root) == prefab)
                .ToList();
            foreach (var leftover in leftovers) UnityEngine.Object.DestroyImmediate(leftover);
            if (!string.IsNullOrEmpty(scene.path))
            {
                // The build framework's hidden object stays out of the file (SceneSaveTidy).
                // Unity skips saving a scene it believes unchanged.
                UnityEditor.SceneManagement.EditorSceneManager.MarkSceneDirty(scene);
                UnityEditor.SceneManagement.EditorSceneManager.SaveScene(scene);
            }

            return leftovers.Count;
        }

        /// <summary>
        /// Builds a variant and composes its thumbnail from the result,
        /// without uploading anything.
        /// </summary>
        /// <returns>Path of the thumbnail PNG.</returns>
        public static string Thumbnail(string slug)
        {
            return Thumbnail(slug, out _);
        }

        private static string Thumbnail(string slug, out BuildReport report)
        {
            report = CassBuild.Measure(slug, out var built);
            try
            {
                report.cutout = Path.GetFullPath(CassThumbnail.RenderCutout(built, Path.Combine(CassThumbnail.Folder, slug + "-cutout.png"), CassLook.For(slug)));
                return CassThumbnail.Compose(report);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(built);
                AvatarProcessor.CleanTemporaryAssets();
            }
        }

        private static VRCAvatar Compose(GameObject avatar, VRCAvatar existing, out List<string> dropped)
        {
            var profile = avatar.GetComponent<AvatarUploadProfile>();
            if (profile == null)
                throw new InvalidOperationException(avatar.name + " has no Avatar Upload Profile; only variant prefabs can be uploaded.");

            var record = existing;
            record.Name = profile.avatarName;
            record.Description = profile.ComposeDescription();
            // Tags VRChat itself attached (system_, admin_) are not ours to drop.
            var kept = (existing.Tags ?? new List<string>())
                .Where(tag => !tag.StartsWith(Wirenook.Assets.Core.FeatureTags.Prefix, StringComparison.Ordinal));
            record.Tags = CassBuild.ComposeTags(avatar, out dropped).Concat(kept).Distinct().ToList();
            record.ReleaseStatus = profile.Policy().ReleaseStatus;
            return record;
        }

        /// <param name="avatar">The variant the record is for; its profile says which policy applies.</param>
        public static List<string> Check(VRCAvatar record, GameObject avatar)
        {
            var profile = avatar != null ? avatar.GetComponent<AvatarUploadProfile>() : null;
            var policy = profile != null ? profile.Policy() : new UploadPolicy();
            return UploadGuard.Check(policy, record.Name, record.Description, record.Tags, record.ReleaseStatus);
        }

        private static string Blueprint(GameObject avatar)
        {
            var pipeline = avatar.GetComponent<PipelineManager>();
            return pipeline != null ? pipeline.blueprintId : "";
        }

        private static void SaveBlueprint(string slug, string blueprint)
        {
            var path = CassPrefabs.VariantPath(slug);
            var root = PrefabUtility.LoadPrefabContents(path);
            try
            {
                root.GetComponent<PipelineManager>().blueprintId = blueprint;
                PrefabUtility.SaveAsPrefabAsset(root, path);
            }
            finally
            {
                PrefabUtility.UnloadPrefabContents(root);
            }

            // Variants that extend this one have just inherited the new id.
            CassPrefabs.SeparateBlueprints();
        }
    }

    /// <summary>
    /// The same policy for uploads made by hand from the SDK panel. It reads
    /// what the panel is about to send and cancels the upload if a variant of
    /// this avatar would go out without its source link, required tags or
    /// public visibility. Deliberately easy to get around: delete the upload
    /// profile from the avatar, or change the policy.
    /// </summary>
    [InitializeOnLoad]
    public static class CassUploadPanelHook
    {
        static CassUploadPanelHook()
        {
            VRCSdkControlPanel.OnSdkPanelEnable += (sender, arguments) => Attach();
            Attach();
        }

        private static void Attach()
        {
            if (!VRCSdkControlPanel.TryGetBuilder<IVRCSdkAvatarBuilderApi>(out var builder)) return;
            builder.OnSdkUploadStart -= OnUploadStart;
            builder.OnSdkUploadStart += OnUploadStart;
        }

        private static void OnUploadStart(object sender, EventArgs arguments)
        {
            if (CassUpload.Running) return;
            if (!(sender is IVRCSdkAvatarBuilderApi builder)) return;
            var avatar = builder.SelectedAvatar;
            if (avatar == null || avatar.GetComponent<AvatarUploadProfile>() == null) return;

            // The panel keeps the pending record private; if a future SDK
            // renames it, say so and step aside rather than block uploads.
            var field = sender.GetType().GetField("_avatarData", BindingFlags.Instance | BindingFlags.NonPublic);
            if (field == null || !(field.GetValue(sender) is VRCAvatar pending))
            {
                Debug.LogWarning("[cass] Could not read the SDK panel's pending upload; the upload policy was not checked.");
                return;
            }

            var problems = CassUpload.Check(pending, avatar.gameObject);
            if (problems.Count == 0) return;

            builder.CancelUpload();
            var message = "This upload was cancelled because it breaks the avatar's upload policy:\n\n  " +
                          string.Join("\n  ", problems) +
                          "\n\nUse Tools > Wirenook > Cass > Upload to fill these in automatically.";
            Debug.LogError("[cass] " + message);
            EditorApplication.delayCall += () => EditorUtility.DisplayDialog("Upload cancelled", message, "OK");
        }
    }
}
