using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using VRC.Dynamics;
using Wirenook.Assets.Editor;
using Wirenook.Cass.Core;

namespace Wirenook.Cass.Editor
{
    /// <summary>
    /// Reads the contracts under Spec/. Blender validates its export against
    /// the same files, so a name only ever has to be right in one place.
    /// </summary>
    public static class CassSpec
    {
        public const string Package = "Packages/net.wirenook.cass";
        public const string ExportFolder = Package + "/BlenderExports";
        public const string ModelPath = ExportFolder + "/cass.fbx";

        /// <summary>
        /// The same avatar at its low-polygon level: the same object names
        /// on the same skeleton. Mobile builds and variants that ask for it
        /// take their meshes from here (see <see cref="CassBuildPlugin"/>).
        /// </summary>
        public const string LiteModelPath = ExportFolder + "/cass-lite.fbx";

        /// <summary>
        /// The export a build takes its meshes from: one per wardrobe and
        /// fidelity level, all on the same skeleton. No wardrobe named is
        /// the first one, the one the prefabs hold.
        /// </summary>
        public static string ModelFor(string wardrobe, bool lite)
        {
            return ExportFolder + "/cass" + (string.IsNullOrEmpty(wardrobe) ? "" : "-" + wardrobe) + (lite ? "-lite" : "") + ".fbx";
        }
        public const string GeneratedFolder = Package + "/Generated";
        public const string PrefabFolder = Package + "/Prefabs";

        private static JObject Read(string file)
        {
            return JObject.Parse(File.ReadAllText(Path.Combine(Package, "Spec", file)));
        }

        public static BlendshapeSpec Blendshapes()
        {
            var json = Read("blendshapes.json");
            return new BlendshapeSpec
            {
                Mesh = (string)json["mesh"],
                Visemes = json["visemes"].Select(token => (string)token).ToList(),
                Tracking = json["faceTracking"]
                    .Select(token => new TrackingKey
                    {
                        Key = (string)token["key"],
                        Region = (string)token["region"],
                        Core = (string)token["tier"] == "core",
                    })
                    .ToList(),
                Mmd = json["mmd"].ToDictionary(token => (string)token["name"], token => (string)token["region"]),
            };
        }

        /// <summary>
        /// The switches a wardrobe's Outfit menu offers, by wardrobe (uv-tiles.json,
        /// `wardrobeSwitches`); a wardrobe not named offers every one.
        /// </summary>
        public static Dictionary<string, List<string>> WardrobeSwitches()
        {
            var json = Read("uv-tiles.json")["wardrobeSwitches"] as JObject;
            var found = new Dictionary<string, List<string>>();
            if (json == null) return found;
            foreach (var property in json.Properties())
            {
                if (property.Name.StartsWith("$")) continue;
                found[property.Name] = property.Value.Select(name => (string)name).ToList();
            }

            return found;
        }

        /// <summary>
        /// The tiles as a wardrobe has them (uv-tiles.json, `wardrobeRests`):
        /// what it wears at rest where that is not what the rest wear, and
        /// what of it Android and iOS builds keep although they leave it
        /// off the others.
        /// </summary>
        public static TileLayout Tiles(string wardrobe)
        {
            var layout = Tiles();
            if (string.IsNullOrEmpty(wardrobe) || !(Read("uv-tiles.json")["wardrobeRests"] is JObject all) || !(all[wardrobe] is JObject own)) return layout;
            foreach (var entry in own.Properties())
            {
                var tile = layout.Tiles.FirstOrDefault(candidate => candidate.Id == entry.Name) ??
                           throw new InvalidDataException("uv-tiles.json: wardrobeRests." + wardrobe + " names \"" + entry.Name + "\", which is not a tile.");
                if (tile.Toggle == null)
                    throw new InvalidDataException("uv-tiles.json: wardrobeRests." + wardrobe + " names \"" + entry.Name + "\", which has no switch.");
                tile.Shown = (bool?)entry.Value["shown"] ?? tile.Shown;
                tile.Mobile = (bool?)entry.Value["mobile"] ?? tile.Mobile;
            }

            return layout;
        }

        public static TileLayout Tiles()
        {
            var json = Read("uv-tiles.json");
            var layout = new TileLayout { Columns = (int)json["columns"], Rows = (int)json["rows"] };
            foreach (var token in json["tiles"])
            {
                var toggle = token["toggle"];
                layout.Tiles.Add(new Tile
                {
                    Id = (string)token["id"],
                    Column = (int)token["column"],
                    Row = (int)token["row"],
                    Shown = (bool)token["shown"],
                    Mobile = (bool?)token["mobile"] ?? true,
                    Cover = (bool?)token["cover"] ?? false,
                    Hides = token["hides"]?.Select(zone => (string)zone).ToList() ?? new List<string>(),
                    Toggle = toggle == null
                        ? null
                        : new TileToggle
                        {
                            Parameter = (string)toggle["parameter"],
                            Label = (string)toggle["label"],
                            Icon = (string)toggle["icon"],
                            When = (bool?)toggle["when"] ?? true,
                            Rests = (bool?)toggle["rests"],
                            Needs = toggle["needs"]?.Select(parameter => (string)parameter).ToList() ?? new List<string>(),
                            Unless = toggle["unless"]?.Select(parameter => (string)parameter).ToList() ?? new List<string>(),
                        },
                });
            }

            Require(layout.Validate(), "uv-tiles.json");
            return layout;
        }

        /// <summary>The wardrobes with poses of their own for a garment (gestures.json, `inWardrobe`).</summary>
        public static List<string> WardrobesWithPoses()
        {
            return ((JObject)Read("gestures.json")["inWardrobe"] ?? new JObject()).Properties().Select(own => own.Name).ToList();
        }

        /// <summary>
        /// The gestures, expressions and poses; or, given a wardrobe, as it
        /// has them (gestures.json, `inWardrobe`), its garments being others
        /// on the same tiles.
        /// </summary>
        public static GestureLayout Gestures(string wardrobe = null)
        {
            var json = Read("gestures.json");
            var values = json["gestureValues"].ToObject<Dictionary<string, int>>();
            var layout = new GestureLayout();

            foreach (var hand in new[] { Hand.Left, Hand.Right })
            {
                var table = (JObject)json[hand.ToString().ToLowerInvariant()];
                foreach (var entry in table)
                {
                    if (!values.TryGetValue(entry.Key, out var value))
                        throw new InvalidDataException("gestures.json: \"" + entry.Key + "\" is not a gesture name.");
                    layout.For(hand)[value] = (string)entry.Value;
                }
            }

            foreach (var entry in (JObject)json["expressions"])
            {
                var expression = new Expression
                {
                    Id = entry.Key,
                    Label = (string)entry.Value["label"],
                    Owns = entry.Value["owns"]?.Select(region => (string)region).ToList() ?? new List<string>(),
                };
                foreach (var shape in (JObject)entry.Value["shapes"] ?? new JObject())
                {
                    foreach (var name in GestureLayout.Expand(shape.Key))
                        expression.Shapes[name] = (float)shape.Value;
                }

                foreach (var tile in (JObject)entry.Value["tiles"] ?? new JObject())
                    expression.Tiles[tile.Key] = (bool)tile.Value;
                expression.Pose = (string)entry.Value["pose"];
                layout.Expressions[expression.Id] = expression;
            }

            var skeleton = Skeleton();
            Dictionary<string, Dictionary<string, BoneTurn>> PosesIn(JObject table)
            {
                var poses = new Dictionary<string, Dictionary<string, BoneTurn>>();
                foreach (var entry in table ?? new JObject())
                {
                    var turns = new Dictionary<string, BoneTurn>();
                    foreach (var bone in (JObject)entry.Value)
                    {
                        var degrees = bone.Value.Select(value => (float)value).ToList();
                        if (degrees.Count != 3)
                            throw new InvalidDataException("gestures.json: pose \"" + entry.Key + "\" needs [forward, out, twist] for " + bone.Key + ".");
                        var sided = skeleton.IsExtra(bone.Key);
                        if (!sided && !(skeleton.IsExtra(bone.Key + ".L") && skeleton.IsExtra(bone.Key + ".R")))
                            throw new InvalidDataException("gestures.json: pose \"" + entry.Key + "\" turns \"" + bone.Key +
                                                           "\", which is not an extra bone in skeleton.json. Poses may not move humanoid bones.");
                        turns[bone.Key] = new BoneTurn { Forward = degrees[0], Out = degrees[1], Twist = degrees[2] };
                    }

                    poses[entry.Key] = turns;
                }

                return poses;
            }

            layout.Poses = PosesIn((JObject)json["poses"]);
            foreach (var worn in (JObject)json["posesWhile"] ?? new JObject())
                layout.PosesWhile[worn.Key] = PosesIn((JObject)worn.Value);
            Dictionary<string, BoneShift> MovesIn(string when, JObject table)
            {
                var moves = new Dictionary<string, BoneShift>();
                foreach (var bone in table)
                {
                    var metres = bone.Value.Select(value => (float)value).ToList();
                    if (metres.Count != 3)
                        throw new InvalidDataException("gestures.json: " + when + " needs [out, forward, up] to move " + bone.Key + " by.");
                    if (!skeleton.IsExtra(bone.Key) && !(skeleton.IsExtra(bone.Key + ".L") && skeleton.IsExtra(bone.Key + ".R")))
                        throw new InvalidDataException("gestures.json: " + when + " moves \"" + bone.Key +
                                                       "\", which is not an extra bone in skeleton.json.");
                    moves[bone.Key] = new BoneShift { Out = metres[0], Forward = metres[1], Up = metres[2] };
                }

                return moves;
            }

            foreach (var pose in (JObject)json["moves"] ?? new JObject())
                layout.Moves[pose.Key] = MovesIn("pose \"" + pose.Key + "\"", (JObject)pose.Value);
            foreach (var worn in (JObject)json["movesWhile"] ?? new JObject())
                layout.MovesWhile[worn.Key] = MovesIn(worn.Key, (JObject)worn.Value);
            if (!string.IsNullOrEmpty(wardrobe) && json["inWardrobe"]?[wardrobe] is JObject own)
            {
                foreach (var worn in (JObject)own["posesWhile"] ?? new JObject())
                    layout.PosesWhile[worn.Key] = PosesIn((JObject)worn.Value);
                foreach (var worn in (JObject)own["movesWhile"] ?? new JObject())
                {
                    layout.MovesWhile[worn.Key] = MovesIn(worn.Key, (JObject)worn.Value);
                    // A garment that moves nothing asks for no pose to be given again.
                    if (layout.MovesWhile[worn.Key].Count == 0) layout.MovesWhile.Remove(worn.Key);
                }

                foreach (var worn in (JObject)own["poseMovesWhile"] ?? new JObject())
                    layout.PoseMovesWhile[worn.Key] = ((JObject)worn.Value).Properties().ToDictionary(
                        pose => pose.Name, pose => MovesIn("pose \"" + pose.Name + "\" under " + worn.Key, (JObject)pose.Value));
            }

            foreach (var worn in (JObject)json["shapesWhile"] ?? new JObject())
            {
                layout.ShapesWhile[worn.Key] = ((JObject)worn.Value).Properties().ToDictionary(
                    mesh => mesh.Name,
                    mesh => ((JObject)mesh.Value).Properties().ToDictionary(shape => shape.Name, shape => (float)shape.Value));
            }

            layout.PlainWardrobes = (json["plainWardrobes"] ?? new JArray()).Select(name => (string)name).ToList();

            var shapes = Blendshapes();
            Require(layout.Validate(shapes.All().ToList(), Tiles().Tiles.Select(tile => tile.Id).ToList()), "gestures.json");
            return layout;
        }

        /// <summary>
        /// The PhysBone numbers Blender and Unity share (Spec/physics.json),
        /// by the name a chain root carries in skeleton.json. A kind that is
        /// not listed keeps what CassPrefabs gives it.
        /// </summary>
        public static Dictionary<string, ChainPhysics> Physics()
        {
            var json = JObject.Parse(File.ReadAllText(Package + "/Spec/physics.json"));
            var kinds = new Dictionary<string, ChainPhysics>();
            foreach (var entry in json.Properties().Where(property => property.Value is JObject))
            {
                var token = (JObject)entry.Value;
                kinds[entry.Name] = new ChainPhysics
                {
                    Pull = (float)token["pull"],
                    Spring = (float)token["spring"],
                    Gravity = (float)token["gravity"],
                    Immobile = (float)token["immobile"],
                    World = (bool?)token["world"] ?? false,
                    Radius = (float)token["radius"],
                    MaxAngle = (float)token["maxAngle"],
                    TipAngle = (float?)token["tipAngle"] ?? 1f,
                    Lean = (float?)token["lean"] ?? 0f,
                    TipChains = (token["tip"]?["chains"] ?? new JArray()).Select(name => (string)name).ToList(),
                    TipLength = (float?)token["tip"]?["length"] ?? 0f,
                };
            }

            return kinds;
        }

        public static SkeletonSpec Skeleton()
        {
            var json = Read("skeleton.json");
            var spec = new SkeletonSpec();
            foreach (var entry in (JObject)json["humanoid"])
            {
                if (!Enum.TryParse<HumanBodyBones>(entry.Key, out var bone))
                    throw new InvalidDataException("skeleton.json: \"" + entry.Key + "\" is not a Unity humanoid bone.");
                spec.Humanoid[bone] = (string)entry.Value;
            }

            foreach (var token in json["extra"] ?? new JArray())
            {
                var twist = token["twist"];
                var follow = token["follow"];
                var tilt = token["tilt"];
                spec.Extra.Add(new ExtraBone
                {
                    Name = (string)token["name"],
                    Parent = (string)token["parent"],
                    Physics = (string)token["physics"],
                    Tile = (string)token["tile"],
                    PcOnly = (bool?)token["pcOnly"] ?? false,
                    Length = (float?)token["length"] ?? 0f,
                    NotIn = (token["notIn"] ?? new JArray()).Select(name => (string)name).ToList(),
                    FollowSource = follow == null ? null : (string)follow["source"],
                    FollowWeight = follow == null ? 0f : (float)follow["weight"],
                    FollowWeightAlone = follow == null ? 0f : (float?)follow["weightAlone"] ?? (float)follow["weight"],
                    TiltSource = tilt == null ? null : (string)tilt["source"],
                    TiltWeight = tilt == null ? 0f : (float)tilt["weight"],
                    TwistSource = twist == null ? null : (string)twist["source"],
                    TwistWeight = twist == null ? 0f : (float)twist["weight"],
                });
            }

            foreach (var token in json["colliders"] ?? new JArray())
            {
                var collider = new BoneCollider
                {
                    Bone = (string)token["bone"],
                    To = (string)token["to"],
                    Span = token["span"]?.Select(point => point.Select(value => (float)value).ToArray()).ToList(),
                    Radius = (float)token["radius"],
                    Physics = (token["physics"] ?? new JArray()).Select(name => (string)name).ToList(),
                    Tile = (string)token["tile"],
                    Chains = token["chains"]?.Select(name => (string)name).ToList(),
                    NotIn = (token["notIn"] ?? new JArray()).Select(name => (string)name).ToList(),
                };
                if ((collider.To == null) == (collider.Span == null) ||
                    (collider.Span != null && (collider.Span.Count != 2 || collider.Span.Any(point => point.Length != 3))))
                    throw new InvalidDataException("skeleton.json: the collider on " + collider.Bone +
                                                   " needs either `to`, a bone, or `span`, two points of [left, forward, up].");
                if (spec.Colliders.Any(other => other.Bone == collider.Bone && Mathf.Abs(other.Radius - collider.Radius) < 0.001f))
                    throw new InvalidDataException("skeleton.json: two colliders on " + collider.Bone + " are the same thickness, which is how those on one bone are told apart.");
                spec.Colliders.Add(collider);
            }

            return spec;
        }

        public static VariantSpec Variants()
        {
            var json = Read("variants.json");
            var spec = new VariantSpec { Credits = Credits(json, "variants.json") ?? new List<string>() };
            foreach (var token in json["variants"])
            {
                spec.Variants.Add(new Variant
                {
                    Slug = (string)token["slug"],
                    Extends = (string)token["extends"],
                    Root = (string)token["root"],
                    Credits = Credits(token, "variants.json: " + (string)token["slug"]),
                    Tags = token["tags"]?.Select(tag => (string)tag).ToList() ?? new List<string>(),
                    Unreleased = (bool?)token["unreleased"] ?? false,
                    Base = (bool?)token["base"] ?? false,
                    Lite = (string)token["model"] == "lite",
                    LiteParts = (token["liteParts"] ?? new JArray()).Select(name => (string)name).ToList(),
                    Wardrobe = (string)token["wardrobe"],
                    Afk = (string)token["afk"],
                    InvisibleLook = (string)token["invisibleLook"],
                    WorstRank = (string)token["worstRank"] ?? "Good",
                    WorstRankMobile = (string)token["worstRankMobile"] ?? (string)token["worstRank"] ?? "Good",
                    Platforms = token["platforms"]?.Select(name => WirenookPlatform.Parse((string)name)).ToList()
                                ?? new List<Platform> { Platform.Pc, Platform.Android, Platform.Ios },
                    // A feature is a prefab's path, or that and where it is built for.
                    Features = token["features"]?.Select(FeaturePath).ToList() ?? new List<string>(),
                    PcOnlyFeatures = token["features"]?.Where(feature => feature is JObject && ((bool?)feature["pcOnly"] ?? false))
                        .Select(FeaturePath).ToList() ?? new List<string>(),
                    Local = token["local"]?.Select(asset => new LocalAsset
                    {
                        Guid = (string)asset["guid"],
                        Name = (string)asset["name"],
                        Author = (string)asset["author"],
                        Url = (string)asset["url"],
                        AtView = (bool?)asset["atView"] ?? false,
                        Into = (string)asset["into"],
                        Source = (bool?)asset["source"] ?? false,
                        PcOnly = (bool?)asset["pcOnly"] ?? false,
                        Materials = asset["materials"]?.Select(path => (string)path).ToList() ?? new List<string>(),
                    }).ToList() ?? new List<LocalAsset>(),
                });
            }

            // How a variant shows its wearer is away is its own word or, left
            // out, the word of the variant it extends (which the spec lists
            // first). The features that takes are the variant's like any other.
            foreach (var variant in spec.Variants)
            {
                // The look of its spectre comes down the same way; the names are net.wirenook.assets' (SpectralLook.Named says no to others).
                if (variant.InvisibleLook == null && variant.Extends != null)
                    variant.InvisibleLook = spec.Variants.First(candidate => candidate.Slug == variant.Extends).InvisibleLook;
                if (variant.InvisibleLook != null) Wirenook.Assets.Editor.SpectralLook.Named(variant.InvisibleLook);

                if (variant.Afk == null && variant.Extends != null)
                    variant.Afk = spec.Variants.First(candidate => candidate.Slug == variant.Extends).Afk;
                if (variant.Afk == null) continue;
                if (!Variant.AfkFeatures.TryGetValue(variant.Afk, out var features))
                    throw new InvalidDataException("Variant " + variant.Slug + " has afk \"" + variant.Afk + "\"; it is one of " +
                                                   string.Join(", ", Variant.AfkFeatures.Keys) + ".");
                foreach (var feature in features.Where(feature => !variant.Features.Contains(feature))) variant.Features.Add(feature);
            }

            // Credits and tags come down the same way. The shared credits are
            // of cass's model; a variant on another root is another model.
            foreach (var variant in spec.Variants)
            {
                var parent = variant.Extends != null ? spec.Variants.First(candidate => candidate.Slug == variant.Extends) : null;
                if (variant.Credits == null)
                    variant.Credits = parent != null ? parent.Credits : variant.Root != null ? new List<string>() : spec.Credits;
                if (parent != null) variant.Tags = parent.Tags.Concat(variant.Tags).Distinct().ToList();
            }

            // Every avatar carries the invisible switch, as every avatar has
            // the "AFK" one: it is not for a variant to list or to leave out.
            foreach (var variant in spec.Variants)
                if (!variant.Features.Contains(Variant.UnseenPrefab)) variant.Features.Add(Variant.UnseenPrefab);

            foreach (var token in json["deprecated"] ?? new JArray())
            {
                spec.Deprecated.Add(new DeprecatedVariant
                {
                    Slug = (string)token["slug"],
                    AvatarId = (string)token["avatarId"],
                    ReplacedBy = (string)token["replacedBy"],
                    Why = (string)token["why"],
                });
            }

            return spec;
        }

        private static string FeaturePath(JToken feature) => feature is JObject ? (string)feature["path"] : (string)feature;

        /// <summary>
        /// The `credits` of the spec or of one variant, or null where there
        /// are none listed. A `description` is refused: a description is
        /// the licence and the credits and is made of those
        /// (<see cref="Core.UploadPolicy.Description"/>), so there is nowhere
        /// to write a sentence about the avatar, which belongs in its slug,
        /// its `tags` and its features' icons.
        /// </summary>
        private static List<string> Credits(JToken token, string where)
        {
            if (token["description"] != null)
                throw new InvalidDataException(where + " has a `description`. A description is made of the licence, the source's address and `credits`; " +
                                               "say what the avatar is with its slug and `tags`.");
            var credits = token["credits"]?.Select(credit => (string)credit).ToList();
            foreach (var credit in credits ?? new List<string>())
                if (credit.IndexOf(" by ", StringComparison.Ordinal) < 0)
                    throw new InvalidDataException(where + ": the credit \"" + credit + "\" does not say whose work it is; write \"what: name by author\".");
            return credits;
        }

        private static void Require(List<string> problems, string file)
        {
            if (problems.Count == 0) return;
            throw new InvalidDataException(file + " is inconsistent:\n  " + string.Join("\n  ", problems));
        }
    }

    public sealed class TrackingKey
    {
        public string Key;
        public string Region;

        /// <summary>Core keys must exist on the mesh; the rest are welcome extras.</summary>
        public bool Core;
    }

    public sealed class BlendshapeSpec
    {
        public string Mesh;
        public List<string> Visemes;
        public List<TrackingKey> Tracking;

        /// <summary>MMD blendshape name to face region.</summary>
        public Dictionary<string, string> Mmd;

        public IEnumerable<string> All()
        {
            return Visemes.Concat(Tracking.Select(key => key.Key)).Concat(Mmd.Keys);
        }

        /// <summary>The face region a blendshape belongs to, for sharing the face with a tracker.</summary>
        public string RegionOf(string shape)
        {
            var tracked = Tracking.FirstOrDefault(key => key.Key == shape);
            if (tracked != null) return tracked.Region;
            if (Mmd.TryGetValue(shape, out var region)) return region;
            if (Visemes.Contains(shape)) return "mouth";
            throw new KeyNotFoundException("blendshapes.json does not define \"" + shape + "\".");
        }
    }

    public sealed class SkeletonSpec
    {
        public Dictionary<HumanBodyBones, string> Humanoid = new Dictionary<HumanBodyBones, string>();

        /// <summary>Bones outside the humanoid rig, such as the ear chains.</summary>
        public List<ExtraBone> Extra = new List<ExtraBone>();

        /// <summary>The bones physics components attach to, each the first of a chain.</summary>
        public IEnumerable<ExtraBone> ChainRoots() => Extra.Where(bone => bone.Physics != null);

        /// <summary>The helpers that follow a neighbour's twist.</summary>
        public IEnumerable<ExtraBone> TwistBones() => Extra.Where(bone => bone.TwistSource != null);

        /// <summary>The bones that are carried part of the way with a limb.</summary>
        public IEnumerable<ExtraBone> FollowBones() => Extra.Where(bone => bone.FollowSource != null);

        /// <summary>The bones that lean with a neighbour and do not turn with it.</summary>
        public IEnumerable<ExtraBone> TiltBones() => Extra.Where(bone => bone.TiltSource != null);

        /// <summary>The capsules that keep physics chains off the body.</summary>
        public List<BoneCollider> Colliders = new List<BoneCollider>();

        /// <summary>The capsules that push the chains with one set of physics settings.</summary>
        public IEnumerable<BoneCollider> CollidersFor(string physics) => Colliders.Where(collider => collider.Physics.Contains(physics));

        /// <summary>
        /// The capsule on an avatar that was made from an entry, or null if
        /// it is not there. A bone may carry several, which are told apart
        /// by how thick they are.
        /// </summary>
        public static VRCPhysBoneColliderBase ColliderOn(Transform bone, BoneCollider entry) =>
            bone.GetComponents<VRCPhysBoneColliderBase>().FirstOrDefault(built => Mathf.Abs(built.radius - entry.Radius) < 0.0005f);

        public bool IsExtra(string name) => Extra.Any(bone => bone.Name == name);
    }

    public sealed class ExtraBone
    {
        public string Name;
        public string Parent;

        /// <summary>On the first bone of a chain: which PhysBone settings it gets. Null elsewhere.</summary>
        public string Physics;

        /// <summary>
        /// On the first bone of a chain that carries only one garment: the UV
        /// tile the garment is on. The chain's physics runs while that tile
        /// is shown and is left out of a build that cuts the tile away. Null
        /// for chains that are always worn.
        /// </summary>
        public string Tile;

        /// <summary>
        /// On the first bone of a chain: its physics is more than Android and
        /// iOS have room for, and builds for them leave it out.
        /// </summary>
        public bool PcOnly;

        /// <summary>
        /// On a chain root that is the whole chain, one bone with none under
        /// it: how long it is, in metres. The model has no leaf bone to say.
        /// </summary>
        public float Length;

        /// <summary>
        /// On a bone of a chain: the wardrobes whose garment does not reach
        /// it. Their chain ends at the bone above.
        /// </summary>
        public List<string> NotIn = new List<string>();

        /// <summary>On a bone that is carried with a limb: the bone it turns with. Null elsewhere.</summary>
        public string FollowSource;

        /// <summary>How much of the source's turn from rest such a bone takes, 0 to 1.</summary>
        public float FollowWeight;

        /// <summary>The same for a build that leaves the bone's physics out, where nothing else keeps the limb from coming through.</summary>
        public float FollowWeightAlone;

        /// <summary>On a bone that leans with a limb: the bone it leans towards. Null elsewhere.</summary>
        public string TiltSource;

        /// <summary>How far such a bone goes along with its source, 0 to 1.</summary>
        public float TiltWeight;

        /// <summary>On a twist helper: the bone whose turn about its length it follows. Null elsewhere.</summary>
        public string TwistSource;

        /// <summary>How much of the source's twist a twist helper takes, 0 to 1.</summary>
        public float TwistWeight;
    }

    /// <summary>
    /// A capsule that follows a bone: along it, from its joint to the joint
    /// of the next, or between two points given from its joint.
    /// </summary>
    /// <summary>One entry of Spec/physics.json: how a kind of chain swings.</summary>
    public sealed class ChainPhysics
    {
        public float Pull, Spring, Gravity, Immobile, Radius;

        /// <summary>Whether <see cref="Immobile"/> leaves out only the wearer's travel through the world.</summary>
        public bool World;

        /// <summary>The most a bone may turn from how it rests on its parent, in degrees, and the share of it the last bone has.</summary>
        public float MaxAngle, TipAngle;

        /// <summary>How far the middle of the limit is turned outward, in degrees about the bone's X axis.</summary>
        public float Lean;

        /// <summary>
        /// The chains whose last bone swings too, by how their first bones'
        /// names begin, and how long that bone is taken to be, in metres.
        /// VRChat leaves a chain's last bone as it rests on the one above
        /// unless the component is told its length.
        /// </summary>
        public List<string> TipChains = new List<string>();

        public float TipLength;

        public bool TipSwings(string firstBone) => TipChains.Any(start => firstBone.StartsWith(start, StringComparison.Ordinal));
    }

    public sealed class BoneCollider
    {
        public string Bone;

        /// <summary>The bone whose joint the capsule ends at; null for a capsule with a <see cref="Span"/>.</summary>
        public string To;

        /// <summary>
        /// The capsule's two ends, each in metres from the bone's joint along
        /// the avatar's axes: to its left, the way it faces, up. Null for a
        /// capsule that ends at <see cref="To"/>.
        /// </summary>
        public List<float[]> Span;

        /// <summary>
        /// The tile of the garment the capsule stands for, or null for one
        /// that is part of the body. It pushes only while that tile is
        /// shown, and a build without the garment leaves it out.
        /// </summary>
        public string Tile;

        /// <summary>The capsule's thickness, in metres.</summary>
        public float Radius;

        /// <summary>The physics settings (<see cref="ExtraBone.Physics"/>) whose chains it pushes.</summary>
        public List<string> Physics = new List<string>();

        /// <summary>
        /// Which of the chains under a root it pushes, by how their first
        /// bones' names begin; null is all of them. Every bone a capsule can
        /// push is a check VRChat counts against the rank, so a capsule is
        /// kept to the chains that can reach it.
        /// </summary>
        public List<string> Chains;

        /// <summary>
        /// The wardrobes it is left out of: their garment on <see cref="Tile"/>
        /// is another one.
        /// </summary>
        public List<string> NotIn = new List<string>();

        /// <summary>Whether it pushes the chain that starts with this bone, among those under one of its roots.</summary>
        public bool Pushes(string firstBone) => Chains == null || Chains.Any(start => firstBone.StartsWith(start, StringComparison.Ordinal));
    }

    public sealed class VariantSpec
    {
        /// <summary>
        /// The assets of cass's model that are other people's work, each as
        /// "what: name by author". Every variant of cass credits them in its
        /// description.
        /// </summary>
        public List<string> Credits;

        public List<Variant> Variants = new List<Variant>();

        /// <summary>Variants that are no longer made, and where what they carried went.</summary>
        public List<DeprecatedVariant> Deprecated = new List<DeprecatedVariant>();
    }

    /// <summary>
    /// What is left of a variant that is no longer made: its slug, the
    /// avatar id it was uploaded under (so that it can be taken down from
    /// VRChat), and which variant has what it had.
    /// </summary>
    public sealed class DeprecatedVariant
    {
        public string Slug;
        public string AvatarId;
        public string ReplacedBy;
        public string Why;
    }

    public sealed class Variant
    {
        public string Slug;

        /// <summary>Slug of the variant this one builds on; null builds on the root prefab.</summary>
        public string Extends;

        /// <summary>
        /// The root prefab this variant stands on, for one that is another
        /// avatar altogether (the wirenook bot); null is cass's own. Such a
        /// variant gets its features, its upload profile and the build's
        /// checks like any other, less the ones that are about cass's model.
        /// </summary>
        public string Root;

        /// <summary>
        /// The model assets this variant's description credits: its own
        /// where the spec lists any, or those of the variant it extends, or
        /// cass's. A variant on another <see cref="Root"/> is another model
        /// and has none it does not list.
        /// </summary>
        public List<string> Credits;

        /// <summary>
        /// Tags that say what the avatar is, which no feature says ("robot"):
        /// its own after those of the variant it extends. They are kept
        /// before any feature's tag when VRChat's ten do not hold them all.
        /// </summary>
        public List<string> Tags = new List<string>();

        /// <summary>
        /// Uploads private until this is taken away: an avatar nobody has
        /// worn or its owner has not seen. `scripts/cass.sh publish` sends
        /// the change of mind without another upload.
        /// </summary>
        public bool Unreleased;

        /// <summary>
        /// Built and checked, never uploaded: the base the variants that
        /// extend it stand on, with no avatar of its own on VRChat.
        /// </summary>
        public bool Base;

        /// <summary>Builds from the low-polygon model on every platform, not only on mobile.</summary>
        public bool Lite;

        /// <summary>
        /// Meshes this variant takes from the low-polygon model while the
        /// rest of it is the full one: how a variant that carries more than
        /// the others makes room at its own expense, and not at theirs.
        /// </summary>
        public List<string> LiteParts = new List<string>();

        /// <summary>The wardrobe the variant is built wearing; null is the first one, which the prefabs hold.</summary>
        public string Wardrobe;

        /// <summary>
        /// How the variant shows that its wearer is away: "nap", "crash" or
        /// "vanish" (<see cref="WirenookAway"/>). Left out in the spec, it
        /// is what the variant it extends does. A variant cannot take off a
        /// feature it inherits, so the features of every flavour its line
        /// has named stay on its prefab, and the build keeps this one.
        /// </summary>
        public string Afk;

        /// <summary>
        /// The look the variant's spectre has: what its wearer sees of
        /// themself while they are invisible, and what the people backstage
        /// with them see ("hologram", "utility" or "mist":
        /// Wirenook.Assets.Editor.SpectralLook). Left out in the spec, it
        /// is that of the variant it extends, and with none named anywhere
        /// the hologram.
        /// </summary>
        public string InvisibleLook;

        /// <summary>
        /// What Android and iOS builds do instead. Vanishing is the
        /// vanishing act, which those builds of an avatar do not carry, so
        /// there it naps.
        /// </summary>
        public string AfkMobile => Afk == WirenookAway.Vanish ? WirenookAway.Nap : Afk;

        public string AfkFor(Platform platform) => platform == Platform.Pc ? Afk : AfkMobile;

        private const string NapPrefab = "Packages/net.wirenook.locomotion/Prefabs/Wirenook Nap.prefab";

        /// <summary>The feature prefabs each flavour needs on the avatar, its mobile stand-in included.</summary>
        public static readonly Dictionary<string, string[]> AfkFeatures = new Dictionary<string, string[]>
        {
            { WirenookAway.Nap, new[] { NapPrefab } },
            { WirenookAway.Crash, new[] { "Packages/net.wirenook.party-tricks/Prefabs/Wirenook Away.prefab" } },
            { WirenookAway.Vanish, new[] { "Packages/net.wirenook.party-tricks/Prefabs/Wirenook Away (Vanish).prefab", NapPrefab } },
        };

        /// <summary>The invisible switch (net.wirenook.adventure-tools), which every variant is given.</summary>
        public const string UnseenPrefab = "Packages/net.wirenook.adventure-tools/Prefabs/Wirenook Unseen.prefab";

        /// <summary>
        /// Presence (net.wirenook.adventure-tools), as the tragedian and as
        /// the audience. A variant that carries either has the invisible
        /// switch's layer and not its menu entry (CassPrefabs.QuietUnseen).
        /// </summary>
        public static readonly string[] PresencePrefabs =
        {
            "Packages/net.wirenook.adventure-tools/Prefabs/Wirenook Presence.prefab",
            "Packages/net.wirenook.adventure-tools/Prefabs/Wirenook Presence (Audience).prefab",
        };

        /// <summary>The worst VRChat performance rank this variant may build to on PC.</summary>
        public string WorstRank;

        /// <summary>The same for Android and iOS, which VRChat ranks on a much stricter scale.</summary>
        public string WorstRankMobile;

        /// <summary>The platforms this variant is built and uploaded for.</summary>
        public List<Platform> Platforms;

        public string WorstRankFor(Platform platform) => platform == Platform.Pc ? WorstRank : WorstRankMobile;

        /// <summary>Asset paths of the feature prefabs this variant adds.</summary>
        public List<string> Features;

        /// <summary>
        /// Those of <see cref="Features"/> that this variant leaves out of
        /// its Android and iOS builds though the feature itself could work
        /// there: what the variant cannot afford under the mobile ranks.
        /// </summary>
        public List<string> PcOnlyFeatures = new List<string>();

        /// <summary>
        /// Prefabs this variant adds that are not in the repository: things
        /// whose terms do not allow passing them on, kept only on the
        /// machine of whoever holds the licence. A variant with any of them
        /// can only be made where they are all present, and uploads private.
        /// </summary>
        public List<LocalAsset> Local = new List<LocalAsset>();

        /// <summary>The local assets that are not in this project, by name.</summary>
        public List<LocalAsset> Absent() => Local.Where(asset => string.IsNullOrEmpty(AssetDatabase.GUIDToAssetPath(asset.Guid))).ToList();
    }

    /// <summary>
    /// A prefab known only by its GUID, which is all the repository holds of
    /// it. The GUID is the one in the asset's own .meta file as its author
    /// shipped it, so importing the author's package is enough to find it.
    /// </summary>
    public sealed class LocalAsset
    {
        public string Guid;
        public string Name;
        public string Author;
        public string Url;

        /// <summary>Placed at the avatar's view position instead of its feet (a visor, a HUD).</summary>
        public bool AtView;

        /// <summary>
        /// Not placed in the avatar at all: it is what the variant's
        /// wardrobe was made from in Blender (blender/scripts/kitbash/fancy.py),
        /// and is named here so that the variant is only made where it is,
        /// credits it, and uploads private.
        /// </summary>
        public bool Source;

        /// <summary>Left out of the variant's Android and iOS builds, as a feature marked `pcOnly` is: a prop made for PC alone.</summary>
        public bool PcOnly;

        /// <summary>
        /// The name of an object in the variant (a feature's slot) to stand
        /// it under, in place of the avatar's root: a model that a feature of
        /// this repository carries about, such as a prop set down in the
        /// world. Null for the root.
        /// </summary>
        public string Into;

        /// <summary>
        /// Materials of this repository to draw it with, by asset path, one
        /// for each material slot of its renderers in order; empty to keep
        /// its own. For an asset whose geometry is wanted and not its look.
        /// </summary>
        public List<string> Materials = new List<string>();

        /// <summary>How an avatar that carries it credits it.</summary>
        public string Credit => Name + " by " + Author + " (" + Url + ")";
    }
}
