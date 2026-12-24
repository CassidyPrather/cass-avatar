#!/usr/bin/env bash
# The avatar's day-to-day commands, run against the open Unity editor.
#
#   scripts/cass.sh build             sources and modelled parts -> blender/cass.blend and cass-lite.blend, and each other wardrobe's
#   scripts/cass.sh export            Blender -> BlenderExports/cass.fbx and cass-lite.fbx, and each other wardrobe's (validated)
#   scripts/cass.sh rebuild           regenerate materials, animators, menus and prefabs
#   scripts/cass.sh gaits             bake the walk for the avatar's own skeleton (after its legs or feet change)
#   scripts/cass.sh gaits styles      bake every walk style into cass-gaits, the variant that switches between them
#   scripts/cass.sh gaits menu        lay out cass-gaits' menu again without baking (after a label or icon changes)
#   scripts/cass.sh gaits <style>     make one style the avatar's own and bake it (Weighty, Light, Sway, ...)
#   scripts/cass.sh verify [slug] [platform]   build a variant as an upload would and check it
#   scripts/cass.sh report [slug] [platform]   the same build, as JSON in dist/build-report/
#   scripts/cass.sh sheets [slug] [platform]   contact sheets in dist/validation/<slug>/
#   scripts/cass.sh preview [slug]    what an upload would send to VRChat
#   scripts/cass.sh platform [name]   show, or switch, the platform the editor builds for
#   scripts/cass.sh upload [slugs] [platforms]   build and upload (signed in through the SDK panel)
#   scripts/cass.sh live [slug]       what VRChat holds for an uploaded variant
#   scripts/cass.sh publish [slug]    send name, description, tags and visibility only
#   scripts/cass.sh picture [slugs]   send the thumbnail only, as Spec/thumbnails.json poses it (no build goes up)
#   scripts/cass.sh obsolete          the deprecated variants, and whether VRChat still holds each
#   scripts/cass.sh retire <slug>     delete a deprecated variant's avatar from VRChat, for good
#   scripts/cass.sh bundle            inspect the bundle the SDK built last (what VRChat got)
#   scripts/cass.sh all               export, rebuild, then verify every variant on every platform
#
# slug defaults to "cass"; variants are listed in Packages/net.wirenook.cass/Spec/variants.json.
# upload takes a regular expression that has to match a whole slug, so "cass" is one variant,
# "cass-(adv|lite)" two and ".*" all of them. Without platforms it uploads for the platform the
# editor is on; with a comma-separated list (pc,android,ios) or "all" it switches the editor to
# each in turn and back again afterwards.
# With CASS_UNATTENDED set, upload passes over a variant Unity would stop to ask about (the
# rights agreement, which it asks for in a window that blocks every other command).
# platform is pc, android or ios. Given to verify, report or sheets, the build
# is made as that platform's would be without switching the editor to it.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

unity() {
    python scripts/unity-bridge.py --quiet-logs "$@"
}

variants() {
    python -c 'import json; print(" ".join(v["slug"] for v in json.load(open("Packages/net.wirenook.cass/Spec/variants.json", encoding="utf-8"))["variants"]))'
}

# Runs one editor command with builds pretending to be for a platform.
as_platform() {
    local platform=$1
    shift
    if [ -z "$platform" ]; then
        "$@"
        return
    fi
    unity invoke Wirenook.Assets.Editor.WirenookPlatform.Pretend "$platform" > /dev/null
    local status=0
    "$@" || status=$?
    unity invoke Wirenook.Assets.Editor.WirenookPlatform.Pretend "" > /dev/null
    return $status
}

# The variants whose whole slug matches a regular expression, in the order the spec lists them,
# less the bases (built and checked, never uploaded). Given a platform as well, only those built for it.
matching() {
    python -c 'import json, re, sys; print(" ".join(v["slug"] for v in json.load(open("Packages/net.wirenook.cass/Spec/variants.json", encoding="utf-8"))["variants"] if not v.get("base") and re.fullmatch(sys.argv[1], v["slug"]) and (len(sys.argv) < 3 or sys.argv[2] in v.get("platforms", [sys.argv[2]]))))' "$@"
}

# Uploads the variants matching a regular expression for the platform the
# editor is on. Named a platform, it passes over variants not built for it;
# without one, asking for such a variant is an error the editor reports.
upload_matching() {
    local found
    found=$(matching "$@")
    if [ -z "$found" ]; then
        if [ -n "$(matching "$1")" ]; then
            echo "cass.sh: nothing matching \"$1\" is built for $2"
            return 0
        fi
        echo "cass.sh: no variant matches \"$1\"; there are: $(variants)" >&2
        return 2
    fi
    local failed=0
    for variant in $found; do
        # The SDK asks for the rights agreement in a window that blocks the editor, and
        # everything after it waits behind that window. With nobody there to answer, pass
        # the variant over and say so.
        if [ -n "${CASS_UNATTENDED:-}" ]; then
            local asks
            asks=$(unity invoke Wirenook.Cass.Editor.CassUpload.Asks "$variant" | tail -1)
            if [ "$asks" != "no" ]; then
                echo "Not uploaded: $variant. Unity would stop to ask for the rights agreement (${asks#yes: })." >&2
                failed=1
                continue
            fi
        fi
        # Uploads take as long as the build plus the network; do not give up early.
        unity --timeout 3600 invoke Wirenook.Cass.Editor.CassUpload.Upload "$variant" || failed=1
    done
    return $failed
}

verify() {
    unity invoke Wirenook.Cass.Editor.CassChecks.Verify "$1" | tee /dev/stderr | grep -qx "ok"
}

# The wardrobes Blender builds (blender/scripts/cass_spec.py, WARDROBES). The first is the one the prefabs hold.
WARDROBES="western cyber casual prairie rodeo"

# The wardrobes made from a bought outfit (LOCAL_WARDROBES there), each with the GUID of the file
# it is made from (LOCAL_SOURCES): built only where the Unity project has that file, and what is
# built is ignored by git.
local_wardrobes() {
    if grep -rlsF --include="*.meta" "guid: 7b4da2c712c831b4c91a1cc08a909596" Assets | grep -q .; then echo fancy; fi
}

command=${1:-}
slug=${2:-cass}
platform=${3:-}

case "$command" in
    build)
        # Every wardrobe at both fidelity levels: the same body and skeleton, different clothes.
        for wardrobe in $WARDROBES; do
            scripts/blender-build.sh --wardrobe "$wardrobe" --level full
            scripts/blender-build.sh --wardrobe "$wardrobe" --level lite
        done
        for wardrobe in $(local_wardrobes); do
            scripts/blender-build.sh --wardrobe "$wardrobe" --level full
            scripts/blender-build.sh --wardrobe "$wardrobe" --level lite
        done
        # The mobile sheets are the atlas the builds have just painted beside the hair's own.
        python blender/scripts/make_hair_sheets.py
        ;;
    export)
        for wardrobe in $WARDROBES; do
            scripts/blender-export.sh --wardrobe "$wardrobe" --level full
            scripts/blender-export.sh --wardrobe "$wardrobe" --level lite
        done
        for wardrobe in $(local_wardrobes); do
            scripts/blender-export.sh --wardrobe "$wardrobe" --level full
            scripts/blender-export.sh --wardrobe "$wardrobe" --level lite
        done
        scripts/unity-refresh.sh
        ;;
    rebuild)
        scripts/unity-refresh.sh
        unity invoke Wirenook.Cass.Editor.CassBuild.Rebuild
        ;;
    sway)
        # Every PhysBone chain held at its limit, blown each way a run can blow it, in pictures and
        # counted (blender/scripts/sway.py), and every ear pose bare-headed and under the hat
        # (gesture_poses.py). For whenever Spec/physics.json, the poses in Spec/gestures.json, a
        # chain's bones or a collider change: before the change is tried in game.
        out=${2:-dist/validation/sway}
        blender=${BLENDER:-blender}
        "$blender" -b --factory-startup blender/cass.blend --python blender/scripts/sway.py -- --out "$out" | grep "^sway:"
        "$blender" -b --factory-startup blender/cass.blend --python blender/scripts/gesture_poses.py -- --out "$out" > /dev/null
        "$blender" -b --factory-startup blender/cass.blend --python blender/scripts/gesture_poses.py -- --out "$out" --worn outfit.default.hat > /dev/null
        "$blender" -b --factory-startup blender/cass-prairie.blend --python blender/scripts/gesture_poses.py -- --out "$out/prairie" --worn outfit.default.hat --wardrobe prairie > /dev/null
        "$blender" -b --factory-startup blender/cass-rodeo.blend --python blender/scripts/gesture_poses.py -- --out "$out/rodeo" --worn outfit.default.hat --wardrobe rodeo > /dev/null
        echo "pictures in $out"
        ;;
    gaits)
        # The gaits are baked on the model's own skeleton, so stride, hip
        # width and foot length are the avatar's. One style is committed, in
        # Generated/Locomotion; every style at once is the sampler's, in
        # Generated/Gaits, which is too large to commit and is written here.
        model=Packages/net.wirenook.cass/BlenderExports/cass.fbx
        fitted=Packages/net.wirenook.cass/Generated/Locomotion
        bake=Wirenook.Locomotion.Editor.LocomotionBuild
        case "${2:-}" in
            "")
                unity --timeout 1800 invoke $bake.BakeFor "$model" "$fitted"
                ;;
            menu)
                # Only the styles' menu, on what is already baked: for a changed label or icon.
                unity invoke $bake.StylesMenu Packages/net.wirenook.cass/Generated/Gaits
                ;;
            styles)
                unity --timeout 3400 invoke $bake.BakeStyles "$model" Packages/net.wirenook.cass/Generated/Gaits
                # The sampler's prefab may be new: the variant takes it up on a rebuild.
                unity invoke Wirenook.Cass.Editor.CassBuild.Rebuild
                ;;
            *)
                unity --timeout 1800 invoke $bake.BakeForInStyle "$model" "$fitted" "$2"
                ;;
        esac
        ;;
    verify)
        as_platform "$platform" verify "$slug"
        ;;
    report)
        as_platform "$platform" unity invoke Wirenook.Cass.Editor.CassBuild.TestBuild "$slug"
        ;;
    sheets)
        as_platform "$platform" unity --timeout 1800 invoke Wirenook.Validation.Editor.ContactSheets.Render "$slug"
        ;;
    platform)
        if [ -z "${2:-}" ]; then
            unity invoke Wirenook.Assets.Editor.WirenookPlatform.Show
        else
            # Unity reimports every asset for the new target and reloads
            # scripts; the first switch to a target takes minutes.
            unity --timeout 3600 invoke Wirenook.Assets.Editor.WirenookPlatform.Switch "$2"
            scripts/unity-refresh.sh
            unity invoke Wirenook.Assets.Editor.WirenookPlatform.Show
        fi
        ;;
    preview)
        unity invoke Wirenook.Cass.Editor.CassUpload.Preview "$slug"
        ;;
    upload)
        if [ -z "$platform" ]; then
            upload_matching "$slug"
        else
            [ "$platform" = "all" ] && platform="pc,android,ios"
            before=$(unity invoke Wirenook.Assets.Editor.WirenookPlatform.Show | tail -1)
            status=0
            for target in ${platform//,/ }; do
                "$0" platform "$target" > /dev/null
                echo "== $target =="
                upload_matching "$slug" "$target" || status=$?
            done
            "$0" platform "$before" > /dev/null
            exit $status
        fi
        ;;
    live)
        unity invoke Wirenook.Cass.Editor.CassUpload.Live "$slug"
        ;;
    publish)
        unity invoke Wirenook.Cass.Editor.CassUpload.Publish "$slug"
        ;;
    picture)
        # A regular expression over slugs, as upload takes. The picture is of the PC build.
        found=$(matching "$slug")
        [ -n "$found" ] || { echo "cass.sh: no variant matches \"$slug\"; there are: $(variants)" >&2; exit 2; }
        status=0
        for variant in $found; do
            unity --timeout 1800 invoke Wirenook.Cass.Editor.CassUpload.Picture "$variant" || status=1
        done
        exit $status
        ;;
    obsolete)
        unity invoke Wirenook.Cass.Editor.CassUpload.Obsolete
        ;;
    retire)
        # Only what Spec/variants.json lists under `deprecated`; the editor refuses anything else.
        [ -n "${2:-}" ] || { echo "cass.sh: retire needs the slug of a deprecated variant" >&2; exit 2; }
        unity invoke Wirenook.Cass.Editor.CassUpload.Retire "$2"
        ;;
    bundle)
        unity invoke Wirenook.Validation.Editor.BundleProbe.InspectLatest
        ;;
    all)
        "$0" export
        "$0" rebuild
        for variant in $(variants); do
            for target in pc android ios; do
                "$0" verify "$variant" "$target"
            done
        done
        ;;
    *)
        sed -n '2,30p' "$0" | sed 's/^# \{0,1\}//'
        exit 2
        ;;
esac
