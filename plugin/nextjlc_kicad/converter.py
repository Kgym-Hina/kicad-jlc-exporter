"""Convert KiCad CLI output into the NeXTJLC/JLCPCB archive format."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re

try:
    from .archive import write_zip
    from .drill import process_drill_files
    from .i18n import tr
    from .gerber import (
        add_fingerprint,
        get_gerber_header,
        get_order_guide_text,
        is_drill_file,
        is_gerber_file,
        map_kicad_filename,
        process_d_codes,
        validate_gerber_files,
    )
except ImportError:  # pragma: no cover - supports KiCad's direct plugin loader
    from archive import write_zip
    from drill import process_drill_files
    from i18n import tr
    from gerber import (
        add_fingerprint,
        get_gerber_header,
        get_order_guide_text,
        is_drill_file,
        is_gerber_file,
        map_kicad_filename,
        process_d_codes,
        validate_gerber_files,
    )


class ConversionError(RuntimeError):
    """A user-facing error raised while converting KiCad files."""


@dataclass(frozen=True)
class ConversionReport:
    output_zip: Path
    layer_count: int
    files: tuple[str, ...]
    warnings: tuple[str, ...]


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")


def _files_in(directory: Path, predicate: object) -> list[Path]:
    if not directory.is_dir():
        return []
    return sorted(
        (path for path in directory.rglob("*") if path.is_file() and predicate(path.name)),
        key=lambda path: path.name.lower(),
    )


def _put_file(files: dict[str, str], filename: str, content: str) -> None:
    previous = files.get(filename)
    if previous is not None and previous != content:
        raise ConversionError(tr("duplicate_target", filename=filename))
    files[filename] = content


def _convert_gerbers(gerber_dir: Path, files: dict[str, str]) -> None:
    header = get_gerber_header()
    for source in _files_in(gerber_dir, is_gerber_file):
        target = map_kicad_filename(source.name)
        content = _read_text(source)
        if source.suffix.lower() == ".gbrjob":
            converted = content
        else:
            converted = add_fingerprint(process_d_codes(content))
            converted = header + converted
        _put_file(files, target, converted)


def _convert_drills(drill_dir: Path, files: dict[str, str]) -> tuple[str, ...]:
    sources = _files_in(drill_dir, is_drill_file)
    if not sources:
        return (tr("no_drill_files"),)

    result = process_drill_files(
        [_read_text(source) for source in sources],
        [source.name for source in sources],
    )
    if result.pth_content:
        _put_file(files, "Drill_PTH_Through.DRL", result.pth_content)
    if result.npth_content:
        _put_file(files, "Drill_NPTH_Through.DRL", result.npth_content)
    warnings = list(result.warnings)
    if not result.pth_content and not result.npth_content:
        warnings.append(tr("no_drill_data"))
    return tuple(warnings)


def convert_exported_files(
    gerber_dir: Path,
    drill_dir: Path,
    output_zip: Path,
) -> ConversionReport:
    files: dict[str, str] = {}
    _convert_gerbers(gerber_dir, files)
    warnings = list(_convert_drills(drill_dir, files))

    validation = validate_gerber_files(list(files))
    if validation.errors:
        details = "\n".join(f"- {error}" for error in validation.errors)
        raise ConversionError(tr("validation_failed", details=details))

    warnings.extend(validation.warnings)
    _put_file(files, "如何进行PCB下单.txt", get_order_guide_text())
    write_zip(output_zip, files)
    return ConversionReport(
        output_zip=output_zip,
        layer_count=validation.layer_count,
        files=tuple(sorted(files)),
        warnings=tuple(warnings),
    )


def make_output_name(board_file: Path, output_dir: Path, layer_count: int) -> Path:
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", board_file.stem).strip("._") or "board"
    return output_dir / f"{stem}-Ki-L{layer_count}.zip"
