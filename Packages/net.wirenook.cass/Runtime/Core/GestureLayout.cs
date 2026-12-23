using System;
using System.Collections.Generic;
using System.Linq;

namespace Wirenook.Cass.Core
{
    /// <summary>A facial expression a hand gesture selects.</summary>
    public sealed class Expression
    {
        public string Id;
        public string Label;

        /// <summary>Face regions this expression takes over from face tracking while held.</summary>
        public List<string> Owns = new List<string>();

        /// <summary>Blendshape weights, 0-100, already expanded to concrete names.</summary>
        public Dictionary<string, float> Shapes = new Dictionary<string, float>();

        /// <summary>Discard tiles the expression flips: true shows, false hides.</summary>
        public Dictionary<string, bool> Tiles = new Dictionary<string, bool>();

        /// <summary>Name of the bone pose (ears, tail) held with the expression; null leaves them at rest.</summary>
        public string Pose;
    }

    /// <summary>
    /// How far one bone turns in a pose, in degrees about the avatar's own
    /// axes rather than the bone's: <see cref="Forward"/> tips it towards
    /// the way the avatar faces, <see cref="Out"/> leans it away from the
    /// middle of the body, <see cref="Twist"/> turns it about the vertical.
    /// </summary>
    public struct BoneTurn
    {
        public float Forward;
        public float Out;
        public float Twist;
    }

    /// <summary>
    /// How far one bone's joint is moved, in metres along the avatar's own
    /// axes: <see cref="Out"/> away from the middle of the body,
    /// <see cref="Forward"/> the way the avatar faces, <see cref="Up"/>.
    /// </summary>
    public struct BoneShift
    {
        public float Out;
        public float Forward;
        public float Up;
    }

    public enum Hand
    {
        Left,
        Right,
    }

    /// <summary>
    /// The gesture-to-expression table from gestures.json and the rules for
    /// sharing the face with a tracker.
    /// </summary>
    public sealed class GestureLayout
    {
        /// <summary>Regions a tracker can drive, each backed by its own blendshape set.</summary>
        public static readonly string[] TrackedRegions = { "eyes", "brows", "mouth" };

        /// <summary>Region for shapes no tracker drives (blush, tears); always safe to animate.</summary>
        public const string FreeRegion = "other";

        public Dictionary<int, string> Left = new Dictionary<int, string>();
        public Dictionary<int, string> Right = new Dictionary<int, string>();
        public Dictionary<string, Expression> Expressions = new Dictionary<string, Expression>();

        /// <summary>
        /// Bone poses by name. Each maps a bone to its turn; a name without a
        /// side suffix (<c>Ear2</c>) stands for the <c>.L</c> and <c>.R</c>
        /// bones, mirrored.
        /// </summary>
        public Dictionary<string, Dictionary<string, BoneTurn>> Poses = new Dictionary<string, Dictionary<string, BoneTurn>>();

        /// <summary>
        /// How far joints are moved in some of the poses: by pose name, then
        /// by bone, named as in <see cref="Poses"/>. A pose given again for a
        /// garment (<see cref="PosesWhile"/>) has the garment's moves instead.
        /// </summary>
        public Dictionary<string, Dictionary<string, BoneShift>> Moves = new Dictionary<string, Dictionary<string, BoneShift>>();

        /// <summary>
        /// The name, under a garment in <see cref="PosesWhile"/>, of the turns
        /// held while no expression asks for a pose. Not a pose an expression
        /// can name: without the garment, rest is the model as it was made.
        /// </summary>
        public const string RestPose = "rest";

        /// <summary>
        /// Other turns for some of the poses, held instead while a garment is
        /// worn: by the id of the garment's tile, then by pose name. A pose
        /// that is not named here is held as it is in <see cref="Poses"/>.
        /// <see cref="RestPose"/> may be named here too.
        /// </summary>
        public Dictionary<string, Dictionary<string, Dictionary<string, BoneTurn>>> PosesWhile =
            new Dictionary<string, Dictionary<string, Dictionary<string, BoneTurn>>>();

        /// <summary>
        /// Where bones' joints are moved to while a garment is worn, whatever
        /// pose is held: by the id of the garment's tile, then by bone, named
        /// as in <see cref="Poses"/>. The hat moves the ears' roots out from
        /// under its crown.
        /// </summary>
        public Dictionary<string, Dictionary<string, BoneShift>> MovesWhile = new Dictionary<string, Dictionary<string, BoneShift>>();

        /// <summary>
        /// Other moves for some of the poses, made instead of those in
        /// <see cref="Moves"/> while a garment is worn that moves no bones
        /// itself: by the id of the garment's tile, then by pose name, then
        /// by bone.
        /// </summary>
        public Dictionary<string, Dictionary<string, Dictionary<string, BoneShift>>> PoseMovesWhile =
            new Dictionary<string, Dictionary<string, Dictionary<string, BoneShift>>>();

        /// <summary>
        /// Blendshapes held while a garment is worn, whatever pose is held:
        /// by the id of the garment's tile, then by mesh, then by shape, as
        /// weights from 0 to 100. Without the garment they rest at 0. Under
        /// the hat the hair is pressed down and the ears are pinched where
        /// they come through.
        /// </summary>
        public Dictionary<string, Dictionary<string, Dictionary<string, float>>> ShapesWhile =
            new Dictionary<string, Dictionary<string, Dictionary<string, float>>>();

        /// <summary>
        /// Wardrobes in which <see cref="PosesWhile"/>,
        /// <see cref="MovesWhile"/> and <see cref="ShapesWhile"/> are not
        /// used, because what they wear on those tiles is nothing the bones
        /// have to make way for.
        /// </summary>
        public List<string> PlainWardrobes = new List<string>();

        public Dictionary<int, string> For(Hand hand) => hand == Hand.Left ? Left : Right;

        /// <summary>Expands the <c>Name*</c> shorthand to its Left and Right blendshapes.</summary>
        public static IEnumerable<string> Expand(string shape)
        {
            if (!shape.EndsWith("*", StringComparison.Ordinal)) return new[] { shape };
            var stem = shape.Substring(0, shape.Length - 1);
            return new[] { stem + "Left", stem + "Right" };
        }

        /// <summary>
        /// The blendshapes an expression animates. With a tracker live it keeps
        /// only the regions it owns, so the tracker goes on driving the rest of
        /// the face: closed gesture eyes over a mouth that is still talking.
        /// </summary>
        /// <param name="regionOf">Maps a blendshape name to its face region.</param>
        public static Dictionary<string, float> ShapesFor(Expression expression, bool tracked, Func<string, string> regionOf)
        {
            if (!tracked) return new Dictionary<string, float>(expression.Shapes);
            return expression.Shapes
                .Where(pair =>
                {
                    var region = regionOf(pair.Key);
                    return region == FreeRegion || expression.Owns.Contains(region);
                })
                .ToDictionary(pair => pair.Key, pair => pair.Value);
        }

        /// <summary>Gesture values on one hand whose expression owns <paramref name="region"/>.</summary>
        public List<int> OwningGestures(Hand hand, string region)
        {
            return For(hand)
                .Where(pair => Expressions[pair.Value].Owns.Contains(region))
                .Select(pair => pair.Key)
                .OrderBy(value => value)
                .ToList();
        }

        /// <summary>
        /// The pose held for a pair of gesture values. As with the face, the
        /// right hand wins: its expression's pose if it has one, otherwise
        /// the left hand's. Null means rest.
        /// </summary>
        public string PoseFor(int left, int right)
        {
            foreach (var (hand, value) in new[] { (Hand.Right, right), (Hand.Left, left) })
            {
                if (For(hand).TryGetValue(value, out var id) && Expressions.TryGetValue(id, out var expression) &&
                    expression.Pose != null)
                    return expression.Pose;
            }

            return null;
        }

        /// <summary>
        /// A pose's turns with the unsided names expanded to both sides. Both
        /// sides get the same turn; "away from the middle" is the opposite
        /// rotation on each side, which is for whoever applies it to work out
        /// from where the bone is. A sided entry overrides an unsided one.
        /// </summary>
        /// <param name="isBone">Whether a name is a bone of the skeleton as it stands.</param>
        /// <param name="wearing">The tile of a garment being worn, to get the pose as it is held under it.</param>
        public Dictionary<string, BoneTurn> ExpandPose(string pose, Func<string, bool> isBone, string wearing = null)
        {
            // At rest nothing is turned, unless a garment says how it is worn then.
            var turns = pose == RestPose ? new Dictionary<string, BoneTurn>() : Poses[pose];
            if (wearing != null && PosesWhile.TryGetValue(wearing, out var worn) && worn.TryGetValue(pose, out var under))
                turns = under;
            return BothSides(turns, isBone);
        }

        /// <summary>The moves a garment makes (<see cref="MovesWhile"/>), with the unsided names expanded to both sides.</summary>
        public Dictionary<string, BoneShift> ExpandMoves(string wearing, Func<string, bool> isBone)
        {
            return BothSides(MovesWhile.TryGetValue(wearing, out var moves) ? moves : new Dictionary<string, BoneShift>(), isBone);
        }

        /// <summary>A pose's own moves (<see cref="Moves"/>), with the unsided names expanded to both sides.</summary>
        /// <param name="wearing">The tile of a garment being worn, to get them as they are made under it (<see cref="PoseMovesWhile"/>).</param>
        public Dictionary<string, BoneShift> ExpandPoseMoves(string pose, Func<string, bool> isBone, string wearing = null)
        {
            if (wearing != null && PoseMovesWhile.TryGetValue(wearing, out var worn) && worn.TryGetValue(pose, out var under))
                return BothSides(under, isBone);
            return BothSides(Moves.TryGetValue(pose, out var moves) ? moves : new Dictionary<string, BoneShift>(), isBone);
        }

        /// <summary>Whether wearing a garment changes how the bones rest, so that rest is a pose of its own under it.</summary>
        public bool RestsAnotherWay(string wearing)
        {
            return (MovesWhile.TryGetValue(wearing, out var moves) && moves.Count > 0) ||
                   (ShapesWhile.TryGetValue(wearing, out var shapes) && shapes.Count > 0) ||
                   (PosesWhile.TryGetValue(wearing, out var poses) && poses.ContainsKey(RestPose));
        }

        private static Dictionary<string, T> BothSides<T>(Dictionary<string, T> byName, Func<string, bool> isBone)
        {
            var expanded = new Dictionary<string, T>();
            foreach (var pair in byName.Where(pair => !isBone(pair.Key)))
            {
                expanded[pair.Key + ".L"] = pair.Value;
                expanded[pair.Key + ".R"] = pair.Value;
            }

            foreach (var pair in byName.Where(pair => isBone(pair.Key))) expanded[pair.Key] = pair.Value;
            return expanded;
        }

        /// <returns>One sentence per problem; empty when the table is usable.</returns>
        public List<string> Validate(ICollection<string> knownShapes, ICollection<string> knownTiles)
        {
            var problems = new List<string>();
            foreach (var hand in new[] { Hand.Left, Hand.Right })
            {
                foreach (var pair in For(hand))
                {
                    if (pair.Key < 1 || pair.Key > 7)
                        problems.Add(hand + " hand maps gesture value " + pair.Key + ", but VRChat reports 1 to 7.");
                    if (!Expressions.ContainsKey(pair.Value))
                        problems.Add(hand + " hand gesture " + pair.Key + " selects the unknown expression \"" + pair.Value + "\".");
                }
            }

            foreach (var expression in Expressions.Values)
            {
                foreach (var region in expression.Owns)
                {
                    if (!TrackedRegions.Contains(region))
                        problems.Add("Expression " + expression.Id + " owns \"" + region + "\", which is not a tracked region.");
                }

                foreach (var shape in expression.Shapes.Keys)
                {
                    if (!knownShapes.Contains(shape))
                        problems.Add("Expression " + expression.Id + " uses the blendshape \"" + shape + "\", which blendshapes.json does not define.");
                }

                foreach (var tile in expression.Tiles.Keys)
                {
                    if (!knownTiles.Contains(tile))
                        problems.Add("Expression " + expression.Id + " flips the tile \"" + tile + "\", which uv-tiles.json does not define.");
                }

                if (expression.Pose != null && !Poses.ContainsKey(expression.Pose))
                    problems.Add("Expression " + expression.Id + " holds the pose \"" + expression.Pose + "\", which gestures.json does not define.");
            }

            if (Poses.ContainsKey(RestPose))
                problems.Add("\"" + RestPose + "\" is what the bones do with no pose; a pose cannot have that name.");

            foreach (var pose in Moves.Keys.Where(pose => !Poses.ContainsKey(pose)))
                problems.Add("Bones are moved in the pose \"" + pose + "\", which gestures.json does not define.");

            foreach (var worn in PosesWhile)
            {
                if (!knownTiles.Contains(worn.Key))
                    problems.Add("Poses are given for while the tile \"" + worn.Key + "\" is worn, which uv-tiles.json does not define.");
                foreach (var pose in worn.Value.Keys.Where(pose => pose != RestPose && !Poses.ContainsKey(pose)))
                    problems.Add("The pose \"" + pose + "\" is given for while " + worn.Key + " is worn, but not on its own.");
            }

            foreach (var worn in PoseMovesWhile)
            {
                if (!knownTiles.Contains(worn.Key))
                    problems.Add("Poses are moved while the tile \"" + worn.Key + "\" is worn, which uv-tiles.json does not define.");
                if (MovesWhile.TryGetValue(worn.Key, out var garment) && garment.Count > 0)
                    problems.Add(worn.Key + " moves bones itself, so the moves given for single poses under it would not be used.");
                foreach (var pose in worn.Value.Keys.Where(pose => !Poses.ContainsKey(pose)))
                    problems.Add("Bones are moved in the pose \"" + pose + "\" while " + worn.Key + " is worn, which gestures.json does not define.");
            }

            foreach (var worn in ShapesWhile.Keys.Where(tile => !knownTiles.Contains(tile)))
                problems.Add("Shapes are held while the tile \"" + worn + "\" is worn, which uv-tiles.json does not define.");

            foreach (var worn in MovesWhile)
            {
                if (!knownTiles.Contains(worn.Key))
                {
                    problems.Add("Bones are moved while the tile \"" + worn.Key + "\" is worn, which uv-tiles.json does not define.");
                    continue;
                }

                // A pose made for bones where they grow would be held by bones that are somewhere else.
                PosesWhile.TryGetValue(worn.Key, out var given);
                foreach (var pose in Poses.Keys.Where(pose => given == null || !given.ContainsKey(pose)))
                    problems.Add(worn.Key + " moves bones while it is worn, so the pose \"" + pose + "\" has to be given for it as well.");
            }

            return problems;
        }
    }
}
