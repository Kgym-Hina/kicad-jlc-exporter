#!/usr/bin/env python3
"""Build KiCad PCM and manual-install ZIP archives on any OS."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import tempfile
import zipfile


PROJECT_DIR = Path(__file__).resolve().parent.parent


def _add_tree(archive: zipfile.ZipFile, source: Path, target: str) -> None:
    for path in sorted(source.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        archive.write(path, Path(target) / path.relative_to(source))


def _write_archive(destination: Path, entries: list[tuple[Path, str]]) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".zip", delete=False) as temporary:
        temporary_path = Path(temporary.name)
    try:
        with zipfile.ZipFile(temporary_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for source, target in entries:
                if source.is_dir():
                    _add_tree(archive, source, target)
                else:
                    archive.write(source, target)
        temporary_path.replace(destination)
    finally:
        temporary_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=PROJECT_DIR / "dist")
    args = parser.parse_args()

    metadata = json.loads((PROJECT_DIR / "metadata.json").read_text(encoding="utf-8"))
    version = metadata["versions"][0]["version"]
    base = f"kicad-jlc-exporter-{version}"
    pcm_zip = args.dist / f"{base}-pcm.zip"
    external_zip = args.dist / f"{base}-external.zip"

    plugin_dir = PROJECT_DIR / "plugin/nextjlc_kicad"
    _write_archive(
        pcm_zip,
        [(PROJECT_DIR / "metadata.json", "metadata.json"), (plugin_dir, "plugins")],
    )
    _write_archive(
        external_zip,
        [
            (plugin_dir, "plugin/nextjlc_kicad"),
            (PROJECT_DIR / "README.md", "README.md"),
            (PROJECT_DIR / "LICENSE", "LICENSE"),
            (PROJECT_DIR / "LICENSES", "LICENSES"),
        ],
    )

    print(f"PCM: {pcm_zip}")
    print(f"External plugin: {external_zip}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
