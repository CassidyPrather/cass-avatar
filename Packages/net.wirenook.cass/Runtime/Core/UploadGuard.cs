using System;
using System.Collections.Generic;
using System.Linq;

namespace Wirenook.Cass.Core
{
    /// <summary>
    /// What every upload of this avatar has to satisfy, and with that all
    /// its description says: the description is for the licence and the
    /// credits, and is made of this policy and nothing else
    /// (<see cref="Description"/>). What an avatar is and does is said by
    /// its name, its tags and the icons on its picture.
    /// </summary>
    public sealed class UploadPolicy
    {
        /// <summary>Where the avatar's source is.</summary>
        public const string Source = "github.com/CassidyPrather/cass-avatar";

        /// <summary>The licence that source is under, as a description names it.</summary>
        public const string SourceLicence = "AGPLv3";

        /// <summary>How a description goes on to what the avatar carries from elsewhere.</summary>
        public const string CarriesLead = "Carries, not from that source or under its licence:";

        /// <summary>
        /// The description must mention at least one of these: where a player
        /// who likes the avatar can get its source, as the AGPL expects. A
        /// description made here gives the first.
        /// </summary>
        public IReadOnlyList<string> DistributionMarkers = new[] { Source };

        /// <summary>Tags every upload carries, as VRChat stores them.</summary>
        public IReadOnlyList<string> RequiredTags = new[] { "author_tag_ai", "author_tag_agplv3" };

        public string ReleaseStatus = "public";

        /// <summary>
        /// The licence the avatar as a whole is under, as its description
        /// names it. Null for one that is not all under it, whose
        /// description may not claim it.
        /// </summary>
        public string Licence = SourceLicence;

        /// <summary>
        /// The model's assets that are other people's work and part of the
        /// avatar's source, each as "what: name by author".
        /// </summary>
        public IReadOnlyList<string> Credits = new string[0];

        /// <summary>
        /// One credit for each asset the avatar carries that is not part of
        /// its source: "name by author (address)".
        /// </summary>
        public IReadOnlyList<string> Carries = new string[0];

        /// <summary>
        /// The policy for an avatar that carries assets under someone
        /// else's terms (a bought prop, kept out of the repository). Such
        /// terms as a rule forbid a public, cloneable upload, and the avatar
        /// as a whole is then not AGPL, so it goes up private, without the
        /// licence tag or the licence's name, and its description credits
        /// each such asset. It still says where the rest of it comes from.
        /// </summary>
        public static UploadPolicy Carrying(IEnumerable<string> carries)
        {
            return new UploadPolicy
            {
                RequiredTags = new[] { "author_tag_ai" },
                ReleaseStatus = "private",
                Licence = null,
                Carries = carries.ToList(),
            };
        }

        /// <summary>
        /// The description an upload under this policy is sent with: the
        /// licence, where the source is, and the credits. There is nowhere
        /// in it for a sentence about the avatar.
        /// </summary>
        public string Description()
        {
            var parts = new List<string>();
            if (!string.IsNullOrEmpty(Licence)) parts.Add(Licence + ".");
            // No full stop after the address: it would be taken for part of it.
            parts.Add(DistributionMarkers[0]);
            parts.AddRange(Credits.Select(credit => credit + "."));
            if (Carries.Count > 0) parts.Add(CarriesLead + " " + string.Join("; ", Carries) + ".");
            return string.Join(" ", parts);
        }
    }

    /// <summary>
    /// Checks an avatar record against the <see cref="UploadPolicy"/> before it
    /// is sent. These are guardrails against forgetting, not a lock: anyone
    /// who wants to upload differently can edit the policy or skip the check.
    /// </summary>
    public static class UploadGuard
    {
        /// <returns>One sentence per violation; empty when the record may be uploaded.</returns>
        public static List<string> Check(
            UploadPolicy policy,
            string name,
            string description,
            IEnumerable<string> tags,
            string releaseStatus)
        {
            var problems = new List<string>();

            if (string.IsNullOrWhiteSpace(name)) problems.Add("The avatar has no name.");

            var text = Plain(description);
            if (!policy.DistributionMarkers.Any(marker => Holds(text, marker)))
            {
                problems.Add(
                    "The description must say where to get the avatar: include " +
                    string.Join(" or ", policy.DistributionMarkers) + ".");
            }

            if (!string.IsNullOrEmpty(policy.Licence))
            {
                if (!Holds(text, policy.Licence))
                    problems.Add("The description must name the licence: include " + policy.Licence + ".");
            }
            else if (Holds(text, UploadPolicy.SourceLicence))
            {
                problems.Add("The description must not name " + UploadPolicy.SourceLicence + ": the avatar carries what is not under it.");
            }

            foreach (var credit in policy.Credits)
            {
                if (!Holds(text, credit))
                    problems.Add("The description must credit what the model is made from: include \"" + credit + "\".");
            }

            foreach (var credit in policy.Carries)
            {
                if (!Holds(text, credit))
                    problems.Add("The description must credit what the avatar carries from elsewhere: include \"" + credit + "\".");
            }

            var besides = Besides(policy, text);
            if (besides.Length > 0)
            {
                problems.Add(
                    "The description is for the licence and the credits alone; what the avatar is and does goes in its name, " +
                    "its tags and its picture. Take out: \"" + besides + "\".");
            }

            var present = new HashSet<string>(tags ?? Enumerable.Empty<string>(), StringComparer.OrdinalIgnoreCase);
            foreach (var tag in policy.RequiredTags)
            {
                if (!present.Contains(tag)) problems.Add("The required tag " + tag + " is missing.");
            }

            if (!string.Equals(releaseStatus, policy.ReleaseStatus, StringComparison.OrdinalIgnoreCase))
            {
                problems.Add(
                    "The avatar must be " + policy.ReleaseStatus + ", but it is set to " +
                    (string.IsNullOrEmpty(releaseStatus) ? "nothing" : releaseStatus) + ".");
            }

            return problems;
        }

        private static bool Holds(string text, string part)
        {
            return text.IndexOf(Plain(part), StringComparison.OrdinalIgnoreCase) >= 0;
        }

        /// <summary>
        /// What a description says besides what the policy gives it to say:
        /// the words left once the licence, the addresses, the credits and
        /// the phrase that leads to the carried ones are taken out, or
        /// nothing. Punctuation left over is not counted, since VRChat
        /// changes it.
        /// </summary>
        public static string Besides(UploadPolicy policy, string description)
        {
            var rest = Plain(description);
            // The licence's name where it may not be is a problem of its own (Check), and is not said twice.
            // The longest part is taken out first, in case one is found inside another.
            var parts = policy.DistributionMarkers
                .Concat(policy.Credits)
                .Concat(policy.Carries)
                .Concat(new[] { policy.Licence, UploadPolicy.SourceLicence, UploadPolicy.CarriesLead })
                .Where(part => !string.IsNullOrEmpty(part))
                .Select(Plain)
                .OrderByDescending(part => part.Length);
            foreach (var part in parts)
            {
                var at = rest.IndexOf(part, StringComparison.OrdinalIgnoreCase);
                while (at >= 0)
                {
                    rest = rest.Substring(0, at) + " " + rest.Substring(at + part.Length);
                    at = rest.IndexOf(part, StringComparison.OrdinalIgnoreCase);
                }
            }

            var words = string.Join(" ", rest.Split((char[])null, StringSplitOptions.RemoveEmptyEntries)
                .Where(word => word.Any(char.IsLetterOrDigit)));
            var first = 0;
            var last = words.Length;
            while (first < last && !char.IsLetterOrDigit(words[first])) first++;
            while (last > first && !char.IsLetterOrDigit(words[last - 1])) last--;
            return words.Substring(first, last - first);
        }

        /// <summary>
        /// Text as it was typed. VRChat stores descriptions with punctuation
        /// swapped for lookalike characters ("github․com⁄…"), so a record
        /// read back from it never contains the link literally. Four of the
        /// substitutes are replaced by name; the full-width ones (brackets,
        /// the at sign) fold back to ASCII under compatibility normalisation.
        /// </summary>
        public static string Plain(string text)
        {
            if (string.IsNullOrEmpty(text)) return "";
            return text
                .Replace('․', '.') // one dot leader
                .Replace('⁄', '/') // fraction slash
                .Replace('˸', ':') // modifier letter raised colon
                .Replace('‚', ',') // single low-9 quotation mark
                .Normalize(System.Text.NormalizationForm.FormKC);
        }
    }
}
