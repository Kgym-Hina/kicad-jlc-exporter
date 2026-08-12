import os
import unittest
from unittest.mock import patch

from plugin.nextjlc_kicad.i18n import current_language, tr


class I18nTests(unittest.TestCase):
    def test_explicit_chinese(self):
        with patch.dict(os.environ, {"KICAD_JLC_LANGUAGE": "zh_CN"}):
            self.assertEqual(current_language(), "zh")
            self.assertIn("导出", tr("export_failed", error="x"))

    def test_explicit_english(self):
        with patch.dict(os.environ, {"KICAD_JLC_LANGUAGE": "en_US"}):
            self.assertEqual(current_language(), "en")
            self.assertEqual(tr("no_board"), "No board is currently open.")


if __name__ == "__main__":
    unittest.main()
