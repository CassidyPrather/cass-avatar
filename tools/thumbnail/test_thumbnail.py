#!/usr/bin/env python3
"""Layout and input tests for the thumbnail generator.

    python tools/thumbnail/test_thumbnail.py

Everything renders into a temporary directory with generated icons and a
generated cut-out, so the tests need neither Unity nor the shared icon set.
"""

import contextlib
import io
import itertools
import json
import pathlib
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw

# The modules under test sit beside this file, not in a package; and nothing
# in the repository ignores __pycache__, so the run must not leave one behind.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.dont_write_bytecode = True

import make_thumbnail  # noqa: E402  (needs the path line above)
import manifest as manifest_module  # noqa: E402
from manifest import ManifestError  # noqa: E402

ICON_NAMES = ["flight", "carry", "catch-up", "megaphone", "flashlight", "hammer"]
# Stamps that others are drawn over on purpose.
BEHIND = {"cutout"}
# Layout is floating point: boxes that share an edge may differ in the last
# bit. A hundredth of a pixel is far below anything that could be seen.
SLACK = 0.01


class ThumbnailTest(unittest.TestCase):
    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.directory = pathlib.Path(self._directory.name)
        self.icons = self.directory / "icons"
        self.icons.mkdir()
        for name in ICON_NAMES:
            icon = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            ImageDraw.Draw(icon).ellipse([8, 8, 56, 56], fill=(255, 255, 255, 255))
            icon.save(self.icons / f"{name}.png")
        # A bust: wider than it is tall once trimmed, with a transparent margin.
        cutout = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
        ImageDraw.Draw(cutout).rectangle([60, 80, 340, 399], fill=(200, 160, 120, 255))
        self.cutout = self.directory / "cutout.png"
        cutout.save(self.cutout)

    def compose(self, icons=(), cutout=True):
        data = {"icons": list(icons), "cutout": str(self.cutout) if cutout else None}
        return make_thumbnail.compose(manifest_module.parse(data, self.directory), icons=self.icons)

    def assert_sound(self, result):
        self.assertEqual(result.image.size, make_thumbnail.CANVAS)
        frame = make_thumbnail.Box(-SLACK, -SLACK, make_thumbnail.CANVAS[0] + SLACK, make_thumbnail.CANVAS[1] + SLACK)
        for placement in result.placements:
            self.assertTrue(frame.contains(placement.box), f"{placement.stamp} leaves the canvas: {placement.box}")
        separate = [placement for placement in result.placements if placement.stamp not in BEHIND]
        for first, second in itertools.combinations(separate, 2):
            self.assertFalse(first.box.inset(SLACK).overlaps(second.box.inset(SLACK)),
                             f"{first.stamp} {first.box} overlaps {second.stamp} {second.box}")

    def tiles(self, result):
        return [placement.box for placement in result.placements if placement.stamp == "icon"]

    def test_every_icon_count_stays_on_the_canvas_without_overlap(self):
        for count in (0, 1, 2, 6, 12, 13, 30):
            with self.subTest(icons=count):
                names = [f"icon-{index}" for index in range(count)]
                result = self.compose(names)
                self.assert_sound(result)
                self.assertEqual(len(self.tiles(result)), count)

    def test_no_icon_reaches_the_middle_third_where_the_avatar_is(self):
        third = make_thumbnail.CANVAS[0] / 3
        middle = make_thumbnail.Box(third, 0, 2 * third, make_thumbnail.CANVAS[1])
        self.assertEqual(make_thumbnail.CLEAR, middle)
        for count in range(1, 41):
            for tile in make_thumbnail.icon_layout(count):
                self.assertFalse(tile.inset(SLACK).overlaps(middle), f"{count} icons: {tile} is in the middle third")

    def test_icons_stand_in_one_column_a_side_and_in_two_only_past_twelve(self):
        for count in range(1, 41):
            with self.subTest(icons=count):
                lefts = {round(tile.left, 3) for tile in make_thumbnail.icon_layout(count)}
                self.assertEqual(len(lefts), min(count, 2) if count <= 12 else 4)

    def test_the_two_sides_mirror_each_other(self):
        width = make_thumbnail.CANVAS[0]
        for count in range(1, 41):
            with self.subTest(icons=count):
                tiles = make_thumbnail.icon_layout(count)
                left = [tile for tile in tiles if tile.right < width / 2]
                right = [tile for tile in tiles if tile.left > width / 2]
                self.assertEqual(len(left) + len(right), count)
                # An odd one out goes on the left.
                self.assertIn(len(left) - len(right), (0, 1))
                places = {(round(tile.left, 3), round(tile.top, 3)) for tile in left}
                for tile in right:
                    self.assertIn((round(width - tile.right, 3), round(tile.top, 3)), places)

    def test_icons_fill_from_the_top_outer_columns_first(self):
        band, width = make_thumbnail.ICON_BAND, make_thumbnail.CANVAS[0]
        for count in (1, 2, 5, 12, 13, 14, 15, 30):
            with self.subTest(icons=count):
                tiles = make_thumbnail.icon_layout(count)
                self.assertAlmostEqual(tiles[0].left, band.left)
                self.assertAlmostEqual(tiles[0].top, band.top)
                if count > 1:
                    self.assertAlmostEqual(tiles[1].right, band.right)
                    self.assertAlmostEqual(tiles[1].top, band.top)
                # Never lower than the one before it, and no row is begun before the last is full.
                tops = [tile.top for tile in tiles]
                self.assertEqual(tops, sorted(tops))
                # In a row that four columns do not fill, the outer two are taken first.
                last = [tile for tile in tiles if tile.top == tops[-1]]
                if len(last) <= 2:
                    for tile in last:
                        self.assertLess(min(abs(tile.left - band.left), abs(tile.right - band.right)), SLACK)
                frame = make_thumbnail.Box(band.left - SLACK, band.top - SLACK, band.right + SLACK, band.bottom + SLACK)
                self.assertTrue(all(frame.contains(tile) for tile in tiles))
                self.assertLess(max(tile.right for tile in tiles if tile.right < width / 2), make_thumbnail.CLEAR.left)

    def test_more_icons_never_make_larger_tiles(self):
        sizes = [make_thumbnail.icon_layout(count)[0].width for count in range(1, 41)]
        self.assertEqual(sizes, sorted(sizes, reverse=True))
        # A second column a side comes in at the size of a full single one, and well short of the middle.
        self.assertAlmostEqual(sizes[12], sizes[11])
        width = make_thumbnail.CANVAS[0]
        for tile in make_thumbnail.icon_layout(13):
            self.assertFalse(width / 4 < (tile.left + tile.right) / 2 < width * 3 / 4, f"{tile} is in the middle half")

    def test_an_icon_keeps_its_place_whatever_else_the_avatar_has(self):
        # The first rows of a longer list are where a shorter list put them, tile for tile,
        # for as long as both stand in one column a side at full size.
        few, many = make_thumbnail.icon_layout(4), make_thumbnail.icon_layout(10)
        self.assertEqual(few, many[:4])
        self.assertEqual(few[0].width, make_thumbnail.ICON_MAX)

    def test_the_bust_is_kept_out_from_under_the_outer_columns(self):
        # Wider than it is tall: it would reach both edges of the picture.
        wide = Image.new("RGBA", (800, 300), (200, 160, 120, 255))
        wide.save(self.cutout)
        alone = next(placement.box for placement in self.compose().placements if placement.stamp == "cutout")
        result = self.compose(ICON_NAMES)
        bust = next(placement.box for placement in result.placements if placement.stamp == "cutout")
        for tile in self.tiles(result):
            self.assertFalse(tile.overlaps(bust), f"{tile} stands on the bust {bust}")
        self.assertLess(bust.width, alone.width)
        self.assertAlmostEqual(bust.bottom, make_thumbnail.CANVAS[1])
        self.assertAlmostEqual((bust.left + bust.right) / 2, make_thumbnail.CANVAS[0] / 2)

    def test_a_bust_of_the_usual_shape_is_the_same_size_with_icons_as_without(self):
        alone = next(placement.box for placement in self.compose().placements if placement.stamp == "cutout")
        beside = next(placement.box for placement in self.compose(ICON_NAMES).placements if placement.stamp == "cutout")
        self.assertEqual(alone, beside)

    def test_works_without_a_cutout(self):
        result = self.compose(ICON_NAMES, cutout=False)
        self.assert_sound(result)
        self.assertNotIn("cutout", {placement.stamp for placement in result.placements})

    def test_the_bust_stands_on_the_bottom_edge(self):
        box = next(placement.box for placement in self.compose().placements if placement.stamp == "cutout")
        self.assertAlmostEqual(box.bottom, make_thumbnail.CANVAS[1])

    def test_a_bust_cut_along_its_top_goes_up_to_the_canvas_edge(self):
        whole = next(placement.box for placement in self.compose().placements if placement.stamp == "cutout")
        self.assertGreater(whole.top, 0)
        # Framed closer than its ears are tall: they run off the top of the cut-out.
        cutout = Image.open(self.cutout)
        ImageDraw.Draw(cutout).rectangle([100, 0, 140, 90], fill=(200, 160, 120, 255))
        cutout.save(self.cutout)
        cut = next(placement.box for placement in self.compose().placements if placement.stamp == "cutout")
        self.assertAlmostEqual(cut.top, 0)
        self.assertAlmostEqual(cut.bottom, make_thumbnail.CANVAS[1])

    def test_icons_are_large_enough_to_read_small(self):
        # VRChat lists avatars at roughly a fifth of this size; a tile under a
        # tenth of the width would be two dozen pixels there. Four columns of
        # six hold that size; nothing built here has half as many icons.
        for count in range(1, 25):
            with self.subTest(icons=count):
                tiles = make_thumbnail.icon_layout(count)
                self.assertGreaterEqual(min(tile.width for tile in tiles), make_thumbnail.CANVAS[0] / 10)
                for tile in tiles:
                    self.assertAlmostEqual(tile.width, tile.height)
                    self.assertAlmostEqual(tile.width, tiles[0].width)

    def test_a_missing_icon_keeps_its_tile_and_warns(self):
        result = self.compose(["flight", "no-such-icon"])
        self.assertEqual(sum(placement.stamp == "icon" for placement in result.placements), 2)
        self.assertTrue(any("no-such-icon" in warning for warning in result.warnings))

    def test_a_repeated_icon_is_drawn_once(self):
        self.assertEqual(manifest_module.parse({"icons": ["flight", "flight", "carry"]}, self.directory).icons,
                         ("flight", "carry"))

    def test_everyday_icons_are_left_out_and_the_contact_toys_shown_as_one(self):
        icons = ["nap", "locomotion", "unseen", "tester", "away", "shield", "outfit", "signature", "target"]
        self.assertEqual(manifest_module.parse({"icons": icons}, self.directory).icons,
                         ("contact-kit", "target"))

    def test_icons_are_drawn_in_one_order_whatever_order_the_build_lists_them_in(self):
        # What the avatar is for, then what it takes out, then the everyday tricks; strangers last, as listed.
        icons = ["hammer", "new-thing", "megaphone", "flight", "presence", "other-thing", "game-master", "crypt"]
        self.assertEqual(manifest_module.parse({"icons": icons}, self.directory).icons,
                         ("crypt", "game-master", "presence", "flight", "megaphone", "hammer", "new-thing", "other-thing"))
        self.assertEqual(len(set(manifest_module.ORDER)), len(manifest_module.ORDER))
        self.assertFalse(set(manifest_module.ORDER) & manifest_module.RETIRED)
        self.assertFalse(set(manifest_module.ORDER) & set(manifest_module.FOLDED))

    def test_unknown_keys_are_ignored(self):
        parsed = manifest_module.parse({"icons": ["flight"], "triangles": 9000, "name": "cass"}, self.directory)
        self.assertEqual(parsed.icons, ("flight",))

    def test_bad_manifests_name_the_field(self):
        cases = {
            "icons": ({"icons": "flight"}, {"icons": ["Icons/flight.png"]}, {"icons": [3]}, {"Icons": ["flight"]}),
            "cutout": ({"cutout": 3}, {"Cutout": "x.png"}),
        }
        for field, manifests in cases.items():
            for data in manifests:
                with self.subTest(data=data):
                    with self.assertRaises(ManifestError) as raised:
                        manifest_module.parse(data, self.directory)
                    self.assertIn(field, str(raised.exception).lower())
        with self.assertRaises(ManifestError):
            manifest_module.parse([], self.directory)

    def test_a_missing_or_empty_cutout_is_an_error(self):
        with self.assertRaises(make_thumbnail.ThumbnailError):
            make_thumbnail.compose(manifest_module.parse({"cutout": "absent.png"}, self.directory), icons=self.icons)
        Image.new("RGBA", (32, 32), (0, 0, 0, 0)).save(self.directory / "empty.png")
        with self.assertRaises(make_thumbnail.ThumbnailError):
            make_thumbnail.compose(manifest_module.parse({"cutout": "empty.png"}, self.directory), icons=self.icons)

    def test_command_line_writes_the_picture(self):
        manifest = self.directory / "manifest.json"
        manifest.write_text(json.dumps({"icons": ICON_NAMES, "cutout": "cutout.png"}), encoding="utf-8")
        out = self.directory / "out" / "thumbnail.png"
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            status = make_thumbnail.main(["--manifest", str(manifest), "--out", str(out), "--icons", str(self.icons)])
        self.assertEqual(status, 0)
        with Image.open(out) as written:
            self.assertEqual(written.size, make_thumbnail.CANVAS)

    def test_command_line_reports_a_bad_manifest(self):
        manifest = self.directory / "manifest.json"
        manifest.write_text("{", encoding="utf-8")
        errors = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(errors):
            status = make_thumbnail.main(["--manifest", str(manifest), "--out", str(self.directory / "x.png")])
        self.assertEqual(status, 1)
        self.assertIn("not valid JSON", errors.getvalue())


if __name__ == "__main__":
    unittest.main()
