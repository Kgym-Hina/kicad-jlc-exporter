import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from plugin.nextjlc_kicad import exporter


class CliDiscoveryTests(unittest.TestCase):
    def test_configured_cli_has_priority(self):
        with tempfile.TemporaryDirectory() as directory:
            cli = Path(directory) / ("kicad-cli.exe" if os.name == "nt" else "kicad-cli")
            cli.touch()
            cli.chmod(0o755)
            with patch.dict(os.environ, {"KICAD_CLI": str(cli)}), patch(
                "plugin.nextjlc_kicad.exporter.shutil.which", return_value=None
            ):
                self.assertEqual(exporter.find_kicad_cli(), cli)

    def test_windows_standard_locations(self):
        with patch.object(exporter.sys, "platform", "win32"), patch.dict(
            os.environ, {"ProgramFiles": r"C:\Program Files"}, clear=True
        ), patch("plugin.nextjlc_kicad.exporter.shutil.which", return_value=None):
            self.assertIn(
                Path(r"C:\Program Files") / "KiCad/10.0/bin/kicad-cli.exe",
                exporter._candidate_cli_paths(),
            )

    def test_linux_standard_locations(self):
        with patch.object(exporter.sys, "platform", "linux"), patch.dict(
            os.environ, {}, clear=True
        ), patch("plugin.nextjlc_kicad.exporter.shutil.which", return_value=None):
            self.assertIn(Path("/usr/bin/kicad-cli"), exporter._candidate_cli_paths())


if __name__ == "__main__":
    unittest.main()
