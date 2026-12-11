using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Wirenook.Assets;

namespace Wirenook.Cass
{
    /// <summary>
    /// What an upload variant is called and how it describes itself on
    /// VRChat. It sits on the root of each variant prefab; the uploader reads
    /// it instead of anyone typing into the SDK panel, so a variant uploads
    /// the same way every time. Stripped from the upload itself.
    ///
    /// There is no description to type here. A description is the licence,
    /// where the source is and the credits, and is made of those
    /// (<see cref="Core.UploadPolicy.Description"/>); what the avatar is and
    /// does is said by its name, its tags and the icons on its picture.
    /// </summary>
    [DisallowMultipleComponent]
    [AddComponentMenu("Wirenook/Avatar Upload Profile")]
    public sealed class AvatarUploadProfile : MonoBehaviour, IWirenookEditorOnly
    {
        [Tooltip("The avatar's name on VRChat: \"cass\", or \"cass-\" plus a short variant slug.")]
        public string avatarName = "cass";

        [Tooltip("One line for each asset of the model that is someone else's work and part of the avatar's source: " +
                 "\"what: name by author\". The description credits them.")]
        public List<string> credits = new List<string>();

        [Tooltip("Tags beyond the required ones and those the variant's features contribute: what the avatar is, " +
                 "which no feature says. They are kept before any feature's tag when there are more than VRChat takes.")]
        public List<string> extraTags = new List<string>();

        [Tooltip("One line for each asset the variant carries that is not part of the avatar's source, such as a bought prop: " +
                 "\"name by author\". Any entry here makes the upload private and adds the credits to the description.")]
        public List<string> carries = new List<string>();

        [Tooltip("Uploads private although nothing it carries asks for that: an avatar its owner has not looked at yet. " +
                 "Clear it and publish to make the avatar public.")]
        public bool unreleased;

        /// <summary>The description as it is sent to VRChat: the licence, the source and the credits.</summary>
        public string ComposeDescription() => Policy().Description();

        /// <summary>What an upload of this variant has to satisfy.</summary>
        public Core.UploadPolicy Policy()
        {
            var policy = carries.Count > 0
                ? Core.UploadPolicy.Carrying(carries)
                : new Core.UploadPolicy { ReleaseStatus = unreleased ? "private" : "public" };
            policy.Credits = credits.ToList();
            return policy;
        }
    }
}
