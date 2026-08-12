import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


PROJECT_DIR = Path(__file__).resolve().parent.parent


class PackageTests(unittest.TestCase):
    def test_pcm_layout_and_official_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            dist = Path(directory)
            subprocess.run(
                [sys.executable, str(PROJECT_DIR / "scripts/package.py"), "--dist", str(dist)],
                check=True,
            )
            archive = dist / "kicad-jlc-exporter-0.2.0-pcm.zip"
            with zipfile.ZipFile(archive) as zipped:
                names = set(zipped.namelist())
                packaged_metadata = json.loads(zipped.read("metadata.json"))
            self.assertIn("plugins/i18n.py", names)
            self.assertFalse(any(name.startswith("plugins/nextjlc_kicad/") for name in names))
            self.assertNotIn("download_url", packaged_metadata["versions"][0])

            output = dist / "official/metadata.json"
            url = "https://example.invalid/plugin.zip"
            subprocess.run(
                [
                    sys.executable,
                    str(PROJECT_DIR / "scripts/official_metadata.py"),
                    "--download-url",
                    url,
                    "--archive",
                    str(archive),
                    "--output",
                    str(output),
                ],
                check=True,
            )
            official = json.loads(output.read_text(encoding="utf-8"))
            version = official["versions"][0]
            self.assertEqual(version["download_url"], url)
            self.assertEqual(version["download_sha256"], hashlib.sha256(archive.read_bytes()).hexdigest())
            self.assertGreater(version["install_size"], 0)


if __name__ == "__main__":
    unittest.main()
