#!/usr/bin/env python3
"""machines/measure.py on pictures made here: what their lines say, and that each line reads as scopes."""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import measure  # noqa: E402
import scopes  # noqa: E402

try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None


@unittest.skipIf(Image is None, "no Pillow here")
class Measure(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = pathlib.Path(self.t.name)
        Image.new("RGB", (640, 512), (220, 20, 20)).save(self.d / "01-1.png")
        Image.new("RGB", (640, 512), (128, 128, 128)).save(self.d / "02-2.png")
        im = Image.new("RGB", (640, 512), "white")
        ImageDraw.Draw(im).rectangle((0, 0, 319, 511), fill="black")
        im.save(self.d / "03-3.png")

    def tearDown(self):
        self.t.cleanup()

    def test_words(self):
        ls = measure.lines(measure.pictures_in(self.d))
        self.assertEqual(ls[0], "reader.measure.1")
        for want in ("shot.01-1.red.high", "shot.01-1.wide.640", "shot.02-2.red.low", "shot.02-2.contrast.low",
                     "shot.02-2.saturation.low", "shot.03-3.contrast.high", "shots.3"):
            self.assertIn(want, ls)
        self.assertTrue(any(x.startswith("shot.03-3.dhash.") for x in ls))
        self.assertTrue(all(scopes.parts(x)[0] in ("reader", "shot", "shots") for x in ls))

    def test_found_by_words(self):
        ls = measure.lines(measure.pictures_in(self.d))
        self.assertIsNotNone(scopes.find(["red high"], ls))
        self.assertIsNone(scopes.find(["purple"], ls))

    def test_the_same_picture_is_no_distance(self):
        a = measure.picture(self.d / "01-1.png")["dhash"]
        self.assertEqual(measure.apart(a, a), 0)


if __name__ == "__main__":
    unittest.main()
