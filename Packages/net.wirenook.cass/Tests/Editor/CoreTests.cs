using System.Collections.Generic;
using System.Linq;
using NUnit.Framework;
using Wirenook.Cass.Core;

namespace Wirenook.Cass.Tests
{
    public class UploadGuardTests
    {
        private static readonly string[] Tags = { "author_tag_ai", "author_tag_agplv3" };
        private const string Source = "github.com/CassidyPrather/cass-avatar";
        private const string Description = "AGPLv3. " + Source;
        private static readonly string[] ModelCredits = { "Body: SiroinoSotai by Siroino", "Face and hair: Akane by Akayama Minto" };

        [Test]
        public void AcceptsACompliantRecord()
        {
            var problems = UploadGuard.Check(new UploadPolicy(), "cass", Description, Tags, "public");
            Assert.AreEqual(0, problems.Count, string.Join(" ", problems));
        }

        [Test]
        public void ADescriptionIsTheLicenceTheSourceAndTheCredits()
        {
            Assert.AreEqual(Description, new UploadPolicy().Description());
            Assert.AreEqual(
                "AGPLv3. " + Source + " Body: SiroinoSotai by Siroino. Face and hair: Akane by Akayama Minto.",
                new UploadPolicy { Credits = ModelCredits }.Description());
        }

        [Test]
        public void ADescriptionOfAnAvatarCarryingSomeoneElsesAssetCreditsItAndDoesNotNameTheLicence()
        {
            var policy = UploadPolicy.Carrying(new[] { Credit });
            policy.Credits = ModelCredits;
            Assert.AreEqual(
                Source + " Body: SiroinoSotai by Siroino. Face and hair: Akane by Akayama Minto. " +
                "Carries, not from that source or under its licence: " + Credit + ".",
                policy.Description());
        }

        [Test]
        public void EveryDescriptionMadeHerePassesItsOwnPolicy()
        {
            var carrying = UploadPolicy.Carrying(new[] { Credit, "Romantic Oath by Zorra Arce (zorra.booth.pm/items/1)" });
            carrying.Credits = ModelCredits;
            foreach (var policy in new[] { new UploadPolicy(), new UploadPolicy { Credits = ModelCredits }, carrying, UploadPolicy.Carrying(new[] { Credit }) })
            {
                var problems = UploadGuard.Check(policy, "cass", policy.Description(), policy.RequiredTags, policy.ReleaseStatus);
                Assert.AreEqual(0, problems.Count, policy.Description() + ": " + string.Join(" ", problems));
                Assert.AreEqual("", UploadGuard.Besides(policy, policy.Description()));
            }
        }

        [Test]
        public void RejectsADescriptionWithoutTheSourceLink()
        {
            var problems = UploadGuard.Check(new UploadPolicy(), "cass", "AGPLv3.", Tags, "public");
            Assert.AreEqual(1, problems.Count);
            StringAssert.Contains(Source, problems[0]);
        }

        [Test]
        public void RejectsADescriptionWithoutTheLicence()
        {
            var problems = UploadGuard.Check(new UploadPolicy(), "cass", Source, Tags, "public");
            Assert.AreEqual(1, problems.Count);
            StringAssert.Contains("AGPLv3", problems[0]);
        }

        [Test]
        public void RejectsADescriptionThatSaysWhatTheAvatarIs()
        {
            // The descriptions the avatars went up with until 2026-12-11.
            var problems = UploadGuard.Check(new UploadPolicy(), "wirenook-bot",
                "A low-poly robot from wirenook.net, with a sprite face. AGPLv3. " + Source, Tags, "public");
            Assert.AreEqual(1, problems.Count, string.Join(" ", problems));
            StringAssert.Contains("A low-poly robot from wirenook.net, with a sprite face", problems[0]);

            problems = UploadGuard.Check(new UploadPolicy { Credits = ModelCredits }, "cass",
                "Cassidy's avatar. AGPLv3. " + Source + " Body: SiroinoSotai by Siroino. Face and hair: Akane by Akayama Minto.", Tags, "public");
            Assert.AreEqual(1, problems.Count, string.Join(" ", problems));
            StringAssert.Contains("\"Cassidy's avatar\"", problems[0]);
        }

        [Test]
        public void RejectsADescriptionThatSaysWhatTheAvatarIsAsVRChatStoresIt()
        {
            // As VRChat's avatar details show one: its own characters for the full stop, the comma and the colon.
            const string stored =
                "A low-poly robot from wirenook\u2024net\u201A carrying the contact toys\u02F8 it reacts to VRChat's standard contact tags\u2024 " +
                "AGPLv3\u2024 github\u2024com\u2044CassidyPrather\u2044cass-avatar";
            var problems = UploadGuard.Check(new UploadPolicy(), "wirenook-contacts", stored, Tags, "public");
            Assert.AreEqual(1, problems.Count, string.Join(" ", problems));
            StringAssert.Contains("carrying the contact toys", problems[0]);
        }

        [Test]
        public void RejectsADescriptionThatLeavesOutAModelCredit()
        {
            var policy = new UploadPolicy { Credits = ModelCredits };
            var problems = UploadGuard.Check(policy, "cass", Description + " Body: SiroinoSotai by Siroino.", Tags, "public");
            Assert.AreEqual(1, problems.Count, string.Join(" ", problems));
            StringAssert.Contains("Akane by Akayama Minto", problems[0]);
        }

        [Test]
        public void ACreditThePolicyDoesNotKnowIsSomethingElse()
        {
            var problems = UploadGuard.Check(new UploadPolicy(), "wirenook-bot", Description + " Body: SiroinoSotai by Siroino.", Tags, "public");
            Assert.AreEqual(1, problems.Count, string.Join(" ", problems));
            StringAssert.Contains("SiroinoSotai", problems[0]);
        }

        [Test]
        public void AcceptsAnAlternativeDistributionMarker()
        {
            var policy = new UploadPolicy { DistributionMarkers = new[] { Source, "wirenook.net/vrchat" } };
            var problems = UploadGuard.Check(policy, "cass", "AGPLv3. WIRENOOK.NET/vrchat", Tags, "public");
            Assert.AreEqual(0, problems.Count, string.Join(" ", problems));
        }

        [Test]
        public void AcceptsTheDescriptionAsVRChatStoresIt()
        {
            // VRChat swaps punctuation for lookalikes in stored descriptions.
            const string stored =
                "AGPLv3\u2024 github\u2024com\u2044CassidyPrather\u2044cass-avatar Body\u02F8 SiroinoSotai by Siroino\u2024 " +
                "Face and hair\u02F8 Akane by Akayama Minto\u2024";
            var problems = UploadGuard.Check(new UploadPolicy { Credits = ModelCredits }, "cass", stored, Tags, "public");
            Assert.AreEqual(0, problems.Count, string.Join(" ", problems));
        }

        [Test]
        public void RejectsMissingRequiredTags()
        {
            var problems = UploadGuard.Check(new UploadPolicy(), "cass", Description, new[] { "author_tag_ai" }, "public");
            Assert.AreEqual(1, problems.Count);
            StringAssert.Contains("author_tag_agplv3", problems[0]);
        }

        [Test]
        public void RejectsAPrivateUpload()
        {
            var problems = UploadGuard.Check(new UploadPolicy(), "cass", Description, Tags, "private");
            Assert.AreEqual(1, problems.Count);
            StringAssert.Contains("public", problems[0]);
        }

        [Test]
        public void ReportsEveryProblemAtOnce()
        {
            // No name, no source, no licence, two tags missing, not public.
            var problems = UploadGuard.Check(new UploadPolicy(), "", null, null, null);
            Assert.AreEqual(6, problems.Count);
        }

        private const string Credit = "Quick Hack by DiNe Shop (dineshop.booth.pm/items/9153292)";

        [Test]
        public void AnAvatarCarryingSomeoneElsesAssetGoesUpPrivateWithoutTheLicenceTag()
        {
            var policy = UploadPolicy.Carrying(new[] { Credit });
            var problems = UploadGuard.Check(policy, "cass-quickhack", policy.Description(), new[] { "author_tag_ai" }, "private");
            Assert.AreEqual(0, problems.Count, string.Join(" ", problems));
        }

        [Test]
        public void AnAvatarCarryingSomeoneElsesAssetMayNotGoUpPublic()
        {
            var policy = UploadPolicy.Carrying(new[] { Credit });
            var problems = UploadGuard.Check(policy, "cass-quickhack", policy.Description(), new[] { "author_tag_ai" }, "public");
            Assert.AreEqual(1, problems.Count);
            StringAssert.Contains("private", problems[0]);
        }

        [Test]
        public void AnAvatarCarryingSomeoneElsesAssetMayNotNameTheLicence()
        {
            var policy = UploadPolicy.Carrying(new[] { Credit });
            var problems = UploadGuard.Check(policy, "cass-quickhack", "AGPLv3. " + policy.Description(), new[] { "author_tag_ai" }, "private");
            Assert.AreEqual(1, problems.Count, string.Join(" ", problems));
            StringAssert.Contains("must not name AGPLv3", problems[0]);
        }

        [Test]
        public void WhatAnAvatarCarriesHasToBeCreditedAndTheSourceStillLinked()
        {
            var policy = UploadPolicy.Carrying(new[] { Credit });
            var problems = UploadGuard.Check(policy, "cass-quickhack", Source, new[] { "author_tag_ai" }, "private");
            Assert.AreEqual(1, problems.Count);
            StringAssert.Contains("Quick Hack", problems[0]);

            problems = UploadGuard.Check(policy, "cass-quickhack", UploadPolicy.CarriesLead + " " + Credit, new[] { "author_tag_ai" }, "private");
            Assert.AreEqual(1, problems.Count);
            StringAssert.Contains(Source, problems[0]);
        }

        [Test]
        public void TheCreditIsFoundAsVRChatStoresIt()
        {
            // VRChat swaps punctuation for lookalikes in stored descriptions.
            var policy = UploadPolicy.Carrying(new[] { Credit });
            var stored = policy.Description().Replace('.', '\u2024').Replace('/', '\u2044').Replace(':', '\u02F8').Replace(',', '\u201A')
                .Replace('(', '\uFF08').Replace(')', '\uFF09');
            var problems = UploadGuard.Check(policy, "cass-quickhack", stored, new[] { "author_tag_ai" }, "private");
            Assert.AreEqual(0, problems.Count, string.Join(" ", problems));
        }
    }

    public class TileLayoutTests
    {
        private static TileLayout Layout()
        {
            return new TileLayout
            {
                Tiles = new List<Tile>
                {
                    new Tile { Id = "always", Column = 0, Row = 0 },
                    new Tile { Id = "body.torso", Column = 1, Row = 0 },
                    new Tile { Id = "body.arms", Column = 2, Row = 0 },
                    new Tile { Id = "sweater", Column = 0, Row = 1, Hides = new List<string> { "body.torso", "body.arms" } },
                    new Tile { Id = "vest", Column = 1, Row = 1, Shown = false, Hides = new List<string> { "body.torso" } },
                },
            };
        }

        [Test]
        public void AShownGarmentHidesTheSkinItCovers()
        {
            var shown = Layout().Resolve();
            Assert.IsTrue(shown["sweater"]);
            Assert.IsFalse(shown["body.torso"]);
            Assert.IsFalse(shown["body.arms"]);
            Assert.IsTrue(shown["always"]);
        }

        [Test]
        public void TakingTheGarmentOffShowsTheSkinAgain()
        {
            var shown = Layout().Resolve(new Dictionary<string, bool> { { "sweater", false } });
            Assert.IsTrue(shown["body.torso"]);
            Assert.IsTrue(shown["body.arms"]);
        }

        /// <summary>Shorts that give way to a skirt, a vest that needs its sweater, and hair that is short or long.</summary>
        private static TileLayout Wardrobe()
        {
            return new TileLayout
            {
                Tiles = new List<Tile>
                {
                    new Tile { Id = "always", Column = 0, Row = 0 },
                    new Tile { Id = "body.torso", Column = 1, Row = 0 },
                    new Tile { Id = "body.hips", Column = 2, Row = 0 },
                    new Tile
                    {
                        Id = "sweater", Column = 0, Row = 1, Hides = new List<string> { "body.torso" },
                        Toggle = new TileToggle { Parameter = "Top", Label = "Sweater" },
                    },
                    new Tile
                    {
                        Id = "shorts", Column = 1, Row = 1, Hides = new List<string> { "body.hips" },
                        Toggle = new TileToggle { Parameter = "Bottom", Label = "Shorts", Unless = new List<string> { "Skirt" } },
                    },
                    new Tile
                    {
                        Id = "skirt", Column = 2, Row = 1, Shown = false, Hides = new List<string> { "body.hips" },
                        Toggle = new TileToggle { Parameter = "Skirt", Label = "Skirt" },
                    },
                    new Tile
                    {
                        Id = "vest", Column = 3, Row = 1, Shown = false,
                        Toggle = new TileToggle { Parameter = "Vest", Label = "Vest", Needs = new List<string> { "Top" } },
                    },
                    new Tile { Id = "hair.short", Column = 0, Row = 2, Toggle = new TileToggle { Parameter = "Long", When = false } },
                    new Tile { Id = "hair.long", Column = 1, Row = 2, Shown = false, Toggle = new TileToggle { Parameter = "Long", Label = "Long Hair" } },
                },
            };
        }

        private static Dictionary<string, bool> Wearing(params (string parameter, bool value)[] parameters)
        {
            return Wardrobe().ResolveFor(parameters.ToDictionary(entry => entry.parameter, entry => entry.value));
        }

        [Test]
        public void SwitchParametersRestSoThatEveryTileRestsAsMarked()
        {
            var layout = Wardrobe();
            CollectionAssert.IsEmpty(layout.Validate());
            CollectionAssert.AreEqual(new[] { "Top", "Bottom", "Skirt", "Vest", "Long" }, layout.Defaults().Select(known => known.Parameter).ToList());
            CollectionAssert.AreEqual(new[] { true, true, false, false, false }, layout.Defaults().Select(known => known.Value).ToList());

            var resting = layout.ResolveFor();
            foreach (var tile in layout.Tiles.Where(tile => tile.Toggle != null))
                Assert.AreEqual(tile.Shown, resting[tile.Id], tile.Id);
        }

        [Test]
        public void AlternativesShareOneSwitch()
        {
            var shown = Wearing(("Long", true));
            Assert.IsTrue(shown["hair.long"]);
            Assert.IsFalse(shown["hair.short"]);
        }

        [Test]
        public void AGarmentGivesWayToTheOneNamedInUnless()
        {
            var shown = Wearing(("Skirt", true));
            Assert.IsTrue(shown["skirt"]);
            Assert.IsFalse(shown["shorts"], "the shorts are still switched on, and hidden");
            Assert.IsFalse(shown["body.hips"]);

            shown = Wearing(("Skirt", true), ("Bottom", false));
            Assert.IsFalse(shown["body.hips"], "the skirt alone still covers the hips");

            shown = Wearing(("Bottom", false));
            Assert.IsTrue(shown["body.hips"], "with neither, the hips show");
        }

        /// <summary>The wardrobe with the skirt worn at rest, over shorts whose switch stays on.</summary>
        private static TileLayout SkirtAtRest()
        {
            var layout = Wardrobe();
            layout.Get("skirt").Shown = true;
            layout.Get("shorts").Shown = false;
            layout.Get("shorts").Toggle.Rests = true;
            return layout;
        }

        [Test]
        public void ASwitchCanRestOnUnderAGarmentThatHidesItsTile()
        {
            var layout = SkirtAtRest();
            Assert.AreEqual(0, layout.Validate().Count, string.Join(" ", layout.Validate()));
            Assert.IsTrue(layout.Defaults().Contains(new Condition("Bottom", true)));
            Assert.IsTrue(layout.Defaults().Contains(new Condition("Skirt", true)));

            var resting = layout.ResolveFor();
            Assert.IsTrue(resting["skirt"]);
            Assert.IsFalse(resting["shorts"]);

            // Taking the skirt off shows the shorts, without touching their switch.
            var without = layout.ResolveFor(new Dictionary<string, bool> { { "Skirt", false } });
            Assert.IsTrue(without["shorts"]);
            Assert.IsFalse(without["body.hips"]);
        }

        [Test]
        public void ASwitchThatRestsAgainstItsTilesMarkIsStillAProblem()
        {
            // Resting on with nothing over them, the shorts would show; marked hidden, that is a contradiction.
            var layout = Wardrobe();
            layout.Get("shorts").Shown = false;
            layout.Get("shorts").Toggle.Rests = true;
            Assert.IsTrue(layout.Validate().Any(problem => problem.Contains("shorts")));
        }

        [Test]
        public void ALayerIsOnlyShownOverWhatItNeeds()
        {
            Assert.IsTrue(Wearing(("Vest", true))["vest"]);
            Assert.IsFalse(Wearing(("Vest", true), ("Top", false))["vest"]);
        }

        [Test]
        public void EverySwitchIsOfferedWhileNoZoneNeedsCover()
        {
            CollectionAssert.AreEqual(new[] { "Sweater", "Shorts", "Skirt", "Vest", "Long Hair" },
                Wardrobe().Offered().Select(tile => tile.Toggle.Label).ToList());
        }

        [Test]
        public void AGarmentWithNothingUnderItHasNoSwitch()
        {
            var layout = Wardrobe();
            layout.Get("body.torso").Cover = true;
            layout.Get("body.hips").Cover = true;
            Assert.AreEqual(0, layout.Validate().Count, string.Join(" ", layout.Validate()));

            // The sweater is all there is over the torso. Of the two garments over the hips the
            // shorts give way to the skirt, so they are the layer that stays and the skirt is the switch.
            CollectionAssert.AreEqual(new[] { "Skirt", "Vest", "Long Hair" },
                layout.Offered().Select(tile => tile.Toggle.Label).ToList());

            // The same with the skirt worn at rest.
            layout = SkirtAtRest();
            layout.Get("body.torso").Cover = true;
            layout.Get("body.hips").Cover = true;
            CollectionAssert.AreEqual(new[] { "Skirt", "Vest", "Long Hair" },
                layout.Offered().Select(tile => tile.Toggle.Label).ToList());
        }

        [Test]
        public void SomethingToWearUnderneathBringsTheSwitchBack()
        {
            var layout = Wardrobe();
            layout.Get("body.torso").Cover = true;
            layout.Get("body.hips").Cover = true;
            layout.Tiles.Add(new Tile { Id = "swimsuit", Column = 2, Row = 2, Hides = new List<string> { "body.torso", "body.hips" } });
            CollectionAssert.AreEqual(new[] { "Sweater", "Shorts", "Skirt", "Vest", "Long Hair" },
                layout.Offered().Select(tile => tile.Toggle.Label).ToList());
        }

        [Test]
        public void AZoneThatNeedsCoverAndRestsBareIsAProblem()
        {
            var layout = Wardrobe();
            layout.Get("body.hips").Cover = true;
            layout.Get("shorts").Shown = false;
            layout.Get("shorts").Toggle.Rests = false;
            Assert.IsTrue(layout.Validate().Any(problem => problem.Contains("body.hips")));
        }

        [Test]
        public void ATileWhoseParametersRestAgainstItsMarkIsAProblem()
        {
            // Short and long hair share a switch, so they cannot both rest shown.
            var layout = Wardrobe();
            layout.Get("hair.long").Shown = true;
            Assert.IsTrue(layout.Validate().Any(problem => problem.Contains("hair.long")));

            // The shorts rest shown, which a skirt that also rests shown would not allow.
            layout = Wardrobe();
            layout.Get("skirt").Shown = true;
            Assert.IsTrue(layout.Validate().Any(problem => problem.Contains("shorts")));

            layout = Wardrobe();
            layout.Get("shorts").Toggle.Unless.Add("Cape");
            Assert.IsTrue(layout.Validate().Any(problem => problem.Contains("Cape")));
        }

        [Test]
        public void NoneOfIsTheExactOppositeOfAnyOf()
        {
            var layout = Wardrobe();
            var covers = layout.Covering("body.hips").Select(TileLayout.ShownWhen).ToList();
            var uncovered = TileLayout.NoneOf(covers);
            Assert.IsNotEmpty(uncovered);

            // Every combination of the two parameters involved, both ways round.
            foreach (var bottom in new[] { false, true })
            {
                foreach (var skirt in new[] { false, true })
                {
                    var values = new Dictionary<string, bool> { { "Bottom", bottom }, { "Skirt", skirt } };
                    bool Holds(List<Condition> all) => all.All(condition => values[condition.Parameter] == condition.Value);
                    Assert.AreEqual(!covers.Any(Holds), uncovered.Any(Holds), "Bottom " + bottom + ", Skirt " + skirt);
                    Assert.AreEqual(!covers.Any(Holds), layout.ResolveFor(values)["body.hips"], "resolved the same way");
                }
            }

            // Something and its opposite can never both fail to hold.
            var always = new List<List<Condition>>
            {
                new List<Condition> { new Condition("A", true) }, new List<Condition> { new Condition("A", false) },
            };
            CollectionAssert.IsEmpty(TileLayout.NoneOf(always));
        }

        [Test]
        public void AZoneStaysHiddenWhileAnyGarmentCoversIt()
        {
            var shown = Layout().Resolve(new Dictionary<string, bool> { { "sweater", false }, { "vest", true } });
            Assert.IsFalse(shown["body.torso"]);
            Assert.IsTrue(shown["body.arms"]);
        }

        [Test]
        public void ZonesAreTheTilesSomethingCanHide()
        {
            var zones = Layout().Zones().Select(tile => tile.Id).ToList();
            CollectionAssert.AreEquivalent(new[] { "body.torso", "body.arms" }, zones);
        }

        [Test]
        public void ValidLayoutHasNoProblems()
        {
            Assert.AreEqual(0, Layout().Validate().Count);
        }

        [Test]
        public void DetectsSharedCellsAndUnknownZones()
        {
            var layout = Layout();
            layout.Tiles.Add(new Tile { Id = "clash", Column = 1, Row = 0, Hides = new List<string> { "body.tail" } });
            var problems = layout.Validate();
            Assert.AreEqual(2, problems.Count, string.Join(" ", problems));
        }

        [Test]
        public void RequiresTheAlwaysTileAtTheOrigin()
        {
            var layout = Layout();
            layout.Tiles[0].Id = "something-else";
            Assert.AreEqual(1, layout.Validate().Count);
        }
    }

    public class GestureLayoutTests
    {
        private static string RegionOf(string shape)
        {
            if (shape.StartsWith("Eye")) return "eyes";
            if (shape.StartsWith("Brow")) return "brows";
            if (shape == "Blush") return GestureLayout.FreeRegion;
            return "mouth";
        }

        private static GestureLayout Layout()
        {
            var layout = new GestureLayout();
            layout.Expressions["sleepy"] = new Expression
            {
                Id = "sleepy",
                Owns = new List<string> { "eyes" },
                Shapes = new Dictionary<string, float> { { "EyeClosedLeft", 100 }, { "EyeClosedRight", 100 }, { "MouthSmile", 40 }, { "Blush", 50 } },
            };
            layout.Expressions["angry"] = new Expression
            {
                Id = "angry",
                Owns = new List<string> { "brows" },
                Shapes = new Dictionary<string, float> { { "BrowDown", 100 }, { "MouthFrown", 60 } },
            };
            layout.Left[1] = "sleepy";
            layout.Left[3] = "angry";
            layout.Right[2] = "sleepy";
            return layout;
        }

        [Test]
        public void ExpandsThePairShorthand()
        {
            CollectionAssert.AreEqual(new[] { "EyeClosedLeft", "EyeClosedRight" }, GestureLayout.Expand("EyeClosed*").ToList());
            CollectionAssert.AreEqual(new[] { "JawOpen" }, GestureLayout.Expand("JawOpen").ToList());
        }

        [Test]
        public void UntrackedExpressionsAnimateEverything()
        {
            var shapes = GestureLayout.ShapesFor(Layout().Expressions["sleepy"], false, RegionOf);
            Assert.AreEqual(4, shapes.Count);
        }

        [Test]
        public void TrackedExpressionsKeepOnlyOwnedRegionsAndFreeShapes()
        {
            var shapes = GestureLayout.ShapesFor(Layout().Expressions["sleepy"], true, RegionOf);
            CollectionAssert.AreEquivalent(new[] { "EyeClosedLeft", "EyeClosedRight", "Blush" }, shapes.Keys.ToList());
        }

        [Test]
        public void FindsTheGesturesThatOwnARegion()
        {
            var layout = Layout();
            CollectionAssert.AreEqual(new[] { 1 }, layout.OwningGestures(Hand.Left, "eyes"));
            CollectionAssert.AreEqual(new[] { 3 }, layout.OwningGestures(Hand.Left, "brows"));
            CollectionAssert.AreEqual(new[] { 2 }, layout.OwningGestures(Hand.Right, "eyes"));
            Assert.AreEqual(0, layout.OwningGestures(Hand.Right, "mouth").Count);
        }

        [Test]
        public void ValidatesShapesTilesRegionsAndGestureValues()
        {
            var layout = Layout();
            var known = new[] { "EyeClosedLeft", "EyeClosedRight", "MouthSmile", "Blush", "BrowDown", "MouthFrown" };
            Assert.AreEqual(0, layout.Validate(known, new string[0]).Count);

            layout.Expressions["angry"].Shapes["Nope"] = 1;
            layout.Expressions["angry"].Tiles["face.missing"] = true;
            layout.Expressions["angry"].Owns.Add("ears");
            layout.Left[9] = "ghost";
            var problems = layout.Validate(known, new string[0]);
            Assert.AreEqual(5, problems.Count, string.Join(" ", problems));
        }

        private static GestureLayout Posed()
        {
            var layout = Layout();
            layout.Poses["droop"] = new Dictionary<string, BoneTurn>
            {
                { "Ear2", new BoneTurn { Forward = -10, Out = 50 } },
                { "Ear2.R", new BoneTurn { Forward = 60 } },
                { "Tail1", new BoneTurn { Forward = -15 } },
            };
            layout.Poses["back"] = new Dictionary<string, BoneTurn> { { "Ear1", new BoneTurn { Forward = -40 } } };
            layout.Expressions["sleepy"].Pose = "droop";
            return layout;
        }

        [Test]
        public void TheRightHandsPoseWinsOnlyWhenItHasOne()
        {
            var layout = Posed();
            Assert.IsNull(layout.PoseFor(0, 0));
            Assert.AreEqual("droop", layout.PoseFor(1, 0));
            // Left 3 is "angry", which has no pose; right 2 is "sleepy".
            Assert.AreEqual("droop", layout.PoseFor(3, 2));
            Assert.IsNull(layout.PoseFor(3, 0));

            layout.Expressions["angry"].Pose = "back";
            Assert.AreEqual("back", layout.PoseFor(3, 0));
            Assert.AreEqual("droop", layout.PoseFor(3, 2));
            // A right-hand gesture with no expression leaves the left hand's pose alone.
            Assert.AreEqual("back", layout.PoseFor(3, 5));
        }

        [Test]
        public void PosesExpandToBothSidesAndSidedEntriesOverride()
        {
            var bones = new[] { "Ear2.L", "Ear2.R", "Tail1" };
            var pose = Posed().ExpandPose("droop", name => bones.Contains(name));

            CollectionAssert.AreEquivalent(bones, pose.Keys.ToList());
            Assert.AreEqual(50f, pose["Ear2.L"].Out);
            Assert.AreEqual(-10f, pose["Ear2.L"].Forward);
            Assert.AreEqual(60f, pose["Ear2.R"].Forward);
            Assert.AreEqual(0f, pose["Ear2.R"].Out);
            Assert.AreEqual(-15f, pose["Tail1"].Forward);
        }

        [Test]
        public void APoseCanBeHeldAnotherWayUnderAGarment()
        {
            var layout = Posed();
            layout.PosesWhile["hat"] = new Dictionary<string, Dictionary<string, BoneTurn>>
            {
                { "back", new Dictionary<string, BoneTurn> { { "Ear2", new BoneTurn { Forward = -50 } } } },
            };
            var bones = new[] { "Ear1.L", "Ear1.R", "Ear2.L", "Ear2.R", "Tail1" };

            var free = layout.ExpandPose("back", name => bones.Contains(name));
            CollectionAssert.AreEquivalent(new[] { "Ear1.L", "Ear1.R" }, free.Keys.ToList());

            var under = layout.ExpandPose("back", name => bones.Contains(name), "hat");
            CollectionAssert.AreEquivalent(new[] { "Ear2.L", "Ear2.R" }, under.Keys.ToList());
            Assert.AreEqual(-50f, under["Ear2.L"].Forward);

            // A pose the garment says nothing about is held as it always is.
            var droop = layout.ExpandPose("droop", name => bones.Contains(name), "hat");
            Assert.AreEqual(60f, droop["Ear2.R"].Forward);
        }

        [Test]
        public void APoseMayMoveItsBonesAsWellAsTurnThem()
        {
            var layout = Posed();
            var bones = new[] { "Ear1.L", "Ear1.R", "Ear2.L", "Ear2.R", "Tail1" };
            var known = new[] { "EyeClosedLeft", "EyeClosedRight", "MouthSmile", "Blush", "BrowDown", "MouthFrown" };
            layout.Moves["droop"] = new Dictionary<string, BoneShift>
            {
                { "Ear1", new BoneShift { Out = 0.04f, Up = -0.02f } },
                { "Ear1.R", new BoneShift { Forward = 0.01f } },
            };

            var moves = layout.ExpandPoseMoves("droop", name => bones.Contains(name));
            CollectionAssert.AreEquivalent(new[] { "Ear1.L", "Ear1.R" }, moves.Keys.ToList());
            Assert.AreEqual(0.04f, moves["Ear1.L"].Out);
            Assert.AreEqual(0f, moves["Ear1.R"].Out);
            Assert.AreEqual(0.01f, moves["Ear1.R"].Forward);
            Assert.AreEqual(0, layout.ExpandPoseMoves("back", name => bones.Contains(name)).Count);

            Assert.AreEqual(0, layout.Validate(known, new string[0]).Count);
            layout.Moves["sideways"] = new Dictionary<string, BoneShift>();
            Assert.AreEqual(1, layout.Validate(known, new string[0]).Count, "no pose of that name to move");
        }

        [Test]
        public void PosesUnderAGarmentNeedAKnownTileAndAPoseOfTheSameName()
        {
            var layout = Posed();
            var known = new[] { "EyeClosedLeft", "EyeClosedRight", "MouthSmile", "Blush", "BrowDown", "MouthFrown" };
            layout.PosesWhile["hat"] = new Dictionary<string, Dictionary<string, BoneTurn>>
            {
                { "back", new Dictionary<string, BoneTurn>() },
            };
            Assert.AreEqual(0, layout.Validate(known, new[] { "hat" }).Count);
            Assert.AreEqual(1, layout.Validate(known, new string[0]).Count, "the tile is not in the layout");

            layout.PosesWhile["hat"]["sideways"] = new Dictionary<string, BoneTurn>();
            Assert.AreEqual(1, layout.Validate(known, new[] { "hat" }).Count, "no pose of that name to stand in for");
        }

        [Test]
        public void RestIsAPoseOfItsOwnUnderAGarmentThatSaysSo()
        {
            var layout = Posed();
            var bones = new[] { "Ear1.L", "Ear1.R", "Ear2.L", "Ear2.R", "Tail1" };
            layout.PosesWhile["hat"] = new Dictionary<string, Dictionary<string, BoneTurn>>
            {
                { "back", new Dictionary<string, BoneTurn>() },
            };
            Assert.IsFalse(layout.RestsAnotherWay("hat"));
            Assert.IsFalse(layout.RestsAnotherWay("scarf"), "a garment the layout says nothing about");

            layout.PosesWhile["hat"][GestureLayout.RestPose] = new Dictionary<string, BoneTurn> { { "Ear1", new BoneTurn { Out = 16 } } };
            Assert.IsTrue(layout.RestsAnotherWay("hat"));
            Assert.AreEqual(0, layout.ExpandPose(GestureLayout.RestPose, name => bones.Contains(name)).Count, "nothing is turned at rest without it");
            var under = layout.ExpandPose(GestureLayout.RestPose, name => bones.Contains(name), "hat");
            CollectionAssert.AreEquivalent(new[] { "Ear1.L", "Ear1.R" }, under.Keys.ToList());
            Assert.AreEqual(16f, under["Ear1.R"].Out);

            // Rest under a garment is not a pose that has to exist on its own; a pose may not take its name.
            var known = new[] { "EyeClosedLeft", "EyeClosedRight", "MouthSmile", "Blush", "BrowDown", "MouthFrown" };
            Assert.AreEqual(0, layout.Validate(known, new[] { "hat" }).Count);
            layout.Poses[GestureLayout.RestPose] = new Dictionary<string, BoneTurn>();
            Assert.AreEqual(1, layout.Validate(known, new[] { "hat" }).Count);
        }

        [Test]
        public void ShapesHeldUnderAGarmentMakeRestAPoseOfItsOwn()
        {
            var layout = Posed();
            var known = new[] { "EyeClosedLeft", "EyeClosedRight", "MouthSmile", "Blush", "BrowDown", "MouthFrown" };
            layout.ShapesWhile["hat"] = new Dictionary<string, Dictionary<string, float>>
            {
                { "Hair", new Dictionary<string, float> { { "HairUnderHat", 100f } } },
            };
            Assert.IsTrue(layout.RestsAnotherWay("hat"));
            // Shapes do not move bones: the poses can stay as they are.
            Assert.AreEqual(0, layout.Validate(known, new[] { "hat" }).Count);
            Assert.AreEqual(1, layout.Validate(known, new string[0]).Count, "the tile is not in the layout");
        }

        [Test]
        public void AGarmentThatMovesBonesGivesEveryPoseAgain()
        {
            var layout = Posed();
            var bones = new[] { "Ear1.L", "Ear1.R", "Tail1" };
            var known = new[] { "EyeClosedLeft", "EyeClosedRight", "MouthSmile", "Blush", "BrowDown", "MouthFrown" };
            layout.MovesWhile["hat"] = new Dictionary<string, BoneShift> { { "Ear1", new BoneShift { Out = 0.06f, Up = -0.04f } } };
            Assert.IsTrue(layout.RestsAnotherWay("hat"));

            var moves = layout.ExpandMoves("hat", name => bones.Contains(name));
            CollectionAssert.AreEquivalent(new[] { "Ear1.L", "Ear1.R" }, moves.Keys.ToList());
            Assert.AreEqual(0.06f, moves["Ear1.L"].Out);
            Assert.AreEqual(0, layout.ExpandMoves("scarf", name => bones.Contains(name)).Count);

            // "droop" and "back" were made for ears where they grow.
            Assert.AreEqual(2, layout.Validate(known, new[] { "hat" }).Count);
            layout.PosesWhile["hat"] = new Dictionary<string, Dictionary<string, BoneTurn>>
            {
                { "droop", new Dictionary<string, BoneTurn>() },
                { "back", new Dictionary<string, BoneTurn>() },
            };
            Assert.AreEqual(0, layout.Validate(known, new[] { "hat" }).Count);
            Assert.AreEqual(1, layout.Validate(known, new string[0]).Count(problem => problem.Contains("moved")), "the tile is not in the layout");
        }

        [Test]
        public void APoseCanHaveOtherMovesUnderAGarment()
        {
            var layout = Posed();
            var bones = new[] { "Ear1.L", "Ear1.R", "Tail1" };
            var known = new[] { "EyeClosedLeft", "EyeClosedRight", "MouthSmile", "Blush", "BrowDown", "MouthFrown" };
            layout.Moves["droop"] = new Dictionary<string, BoneShift> { { "Ear1", new BoneShift { Out = 0.04f, Up = -0.03f } } };
            layout.Moves["back"] = new Dictionary<string, BoneShift> { { "Ear1", new BoneShift { Forward = -0.02f } } };
            layout.PoseMovesWhile["hat"] = new Dictionary<string, Dictionary<string, BoneShift>>
            {
                { "droop", new Dictionary<string, BoneShift> { { "Ear1", new BoneShift { Out = 0.04f } } } },
            };
            Assert.AreEqual(-0.03f, layout.ExpandPoseMoves("droop", name => bones.Contains(name))["Ear1.L"].Up);
            Assert.AreEqual(0f, layout.ExpandPoseMoves("droop", name => bones.Contains(name), "hat")["Ear1.L"].Up);
            // One that is not given for the garment is moved as it is without it.
            Assert.AreEqual(-0.02f, layout.ExpandPoseMoves("back", name => bones.Contains(name), "hat")["Ear1.R"].Forward);

            Assert.AreEqual(0, layout.Validate(known, new[] { "hat" }).Count);
            Assert.AreEqual(1, layout.Validate(known, new string[0]).Count, "the tile is not in the layout");
        }

        [Test]
        public void ValidatesThatAnExpressionsPoseExists()
        {
            var layout = Posed();
            var known = new[] { "EyeClosedLeft", "EyeClosedRight", "MouthSmile", "Blush", "BrowDown", "MouthFrown" };
            Assert.AreEqual(0, layout.Validate(known, new string[0]).Count);

            layout.Expressions["angry"].Pose = "missing";
            Assert.AreEqual(1, layout.Validate(known, new string[0]).Count);
        }
    }
}
