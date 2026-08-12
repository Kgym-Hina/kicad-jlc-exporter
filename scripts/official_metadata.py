#!/usr/bin/env python3
"""Generate metadata for a KiCad official repository merge request."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import zipfile


PROJECT_DIR = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download-url", required=True)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    source = PROJECT_DIR / "metadata.json"
    metadata = json.loads(source.read_text(encoding="utf-8"))
    version = metadata["versions"][0]
    archive = args.archive or PROJECT_DIR / "dist" / (
        f"kicad-jlc-exporter-{version['version']}-pcm.zip"
    )
    if not archive.is_file():
        parser.error(f"archive does not exist: {archive}; run scripts/package.py first")

    payload = archive.read_bytes()
    version["download_url"] = args.download_url
    version["download_sha256"] = hashlib.sha256(payload).hexdigest()
    version["download_size"] = len(payload)
    with zipfile.ZipFile(archive) as zipped:
        version["install_size"] = sum(item.file_size for item in zipped.infolist())

    output = args.output or (
        PROJECT_DIR / "dist/official" / metadata["identifier"] / "metadata.json"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
