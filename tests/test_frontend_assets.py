import unittest
from pathlib import Path

from scripts.check_frontend_assets import ROOT, resolve_reference, validate_script_order


class FrontendAssetCheckerTests(unittest.TestCase):
    def test_valid_relative_reference_stays_inside_asset_root(self):
        source = ROOT / "html" / "dashboard.html"
        target = resolve_reference(source, "../js/api.js")
        self.assertEqual(target, ROOT / "js" / "api.js")

    def test_path_escape_is_rejected(self):
        source = ROOT / "html" / "dashboard.html"
        with self.assertRaises(ValueError):
            resolve_reference(source, "../../outside.js")

    def test_authenticated_pages_require_canonical_script_order(self):
        source = ROOT / "html" / "synthetic.html"
        errors = []
        validate_script_order(
            source,
            '<script src="../js/script.js"></script>',
            errors,
        )
        self.assertTrue(errors)
        self.assertIn("missing api.js", errors[0])


if __name__ == "__main__":
    unittest.main()
