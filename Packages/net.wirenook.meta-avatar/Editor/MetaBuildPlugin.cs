using nadena.dev.ndmf;
using Wirenook.Cass;
using Wirenook.Meta.Editor;

[assembly: ExportsPlugin(typeof(MetaBuildPlugin))]

namespace Wirenook.Meta.Editor
{
    /// <summary>
    /// The meta figure's own step in the non-destructive build.
    ///
    /// A variant that names a wardrobe in Spec/variants.json is built
    /// wearing that look: the figure with a theatre mask in its hood
    /// (blender/meta/, <c>meta_spec.LOOKS</c>). Each look is a model of its
    /// own on the same skeleton, with the same one mesh and the same atlas,
    /// and the build exchanges the mesh by name, as cass's does for its
    /// wardrobes (<see cref="CassWardrobe"/> is the mark both read). The
    /// prefabs always hold the plain figure, whose hood is empty.
    ///
    /// A look carries every mask, and the build gives it the look's FX
    /// controller, which swaps them as the hands' gestures say, and a
    /// "Mask" switch in the Presence folder to put them away (<see cref="MetaBuild.WearMasks"/>).
    /// </summary>
    public sealed class MetaBuildPlugin : Plugin<MetaBuildPlugin>
    {
        public override string QualifiedName => "net.wirenook.meta-avatar";
        public override string DisplayName => "Wirenook Meta";

        protected override void Configure()
        {
            // First of all: every later step should only ever see the mesh that ships.
            InPhase(BuildPhase.Resolving).BeforePlugin("nadena.dev.modular-avatar").Run("Wear the look the variant names", context =>
            {
                var root = context.AvatarRootObject;
                if (!MetaBuild.IsMeta(root)) return;
                var worn = root.GetComponent<CassWardrobe>();
                if (worn == null || string.IsNullOrEmpty(worn.wardrobe)) return;
                MetaBuild.UseLook(root, worn.wardrobe);
                // The masks in the hood, swapped by the hands, and the switch that puts them away.
                MetaBuild.WearMasks(root, worn.wardrobe);
            });
        }
    }
}
