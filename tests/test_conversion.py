import os
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from plugin.nextjlc_kicad.converter import convert_exported_files


GERBER = "%FSLAX46Y46*%\n%MOMM*%\n%ADD10C,0.100*%\nD10*\nM02*\n"
DRILL = "M48\nMETRIC\nT1C0.800\n%\nT1\nX1.000Y2.000\nM30\n"


class ConversionTests(unittest.TestCase):
    def test_creates_clean_archive(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, {"KICAD_JLC_LANGUAGE": "en"}
        ):
            root = Path(directory)
            gerbers = root / "gerbers"
            drills = root / "drills"
            gerbers.mkdir()
            drills.mkdir()
            for name in ("board-Edge_Cuts.gbr", "board-F_Cu.gbr", "board-F_Mask.gbr"):
                (gerbers / name).write_text(GERBER, encoding="utf-8")
            (drills / "board-PTH.drl").write_text(DRILL, encoding="utf-8")
            output = root / "result.zip"

            report = convert_exported_files(gerbers, drills, output)

            self.assertEqual(report.layer_count, 1)
            with zipfile.ZipFile(output) as archive:
                names = set(archive.namelist())
            self.assertIn("Gerber_BoardOutlineLayer.GKO", names)
            self.assertIn("Drill_PTH_Through.DRL", names)
            self.assertFalse(any(name.endswith(".kicad_pcb") for name in names))

    def test_recognizes_protel_bottom_copper_extension(self):
        from plugin.nextjlc_kicad.gerber import is_gerber_file, map_kicad_filename

        self.assertTrue(is_gerber_file("board-B_Cu.gbl"))
        self.assertEqual(map_kicad_filename("board-B_Cu.gbl"), "Gerber_BottomLayer.GBL")


if __name__ == "__main__":
    unittest.main()
