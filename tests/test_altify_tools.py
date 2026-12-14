import unittest

from altify_tools import triangle_results, youtube_estimate


class AltifyToolsTests(unittest.TestCase):
    def test_triangle_results(self):
        result = triangle_results(3, 5, 4)
        self.assertAlmostEqual(result["sin"], 0.6)
        self.assertAlmostEqual(result["cos"], 0.8)
        self.assertAlmostEqual(result["tan"], 0.75)

    def test_triangle_rejects_invalid_geometry(self):
        with self.assertRaises(ValueError):
            triangle_results(3, 4, 4)

    def test_youtube_estimate(self):
        result = youtube_estimate(1000, 10, "tech")
        self.assertAlmostEqual(result["estimated_revenue"], 6.5)
        self.assertAlmostEqual(result["views_needed"], 10 / 0.0065)

    def test_youtube_rejects_unknown_category(self):
        with self.assertRaises(ValueError):
            youtube_estimate(1000, 10, "unknown")


if __name__ == "__main__":
    unittest.main()
