"""Gerber conversion helpers adapted from the NeXTJLC Rust core."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import hashlib
import random
import re
from pathlib import Path

try:
    from .i18n import tr
except ImportError:  # pragma: no cover
    from i18n import tr


@dataclass(frozen=True)
class ValidationReport:
    layer_count: int
    warnings: tuple[str, ...]
    errors: tuple[str, ...]

    @property
    def is_valid(self) -> bool:
        return not self.errors


GERBER_EXTENSIONS = {
    ".gbr",
    ".gba",
    ".gbb",
    ".gbc",
    ".gbd",
    ".gbl",
    ".gbo",
    ".gbp",
    ".gbs",
    ".gbx",
    ".gko",
    ".gml",
    ".gm1",
    ".gm13",
    ".gtl",
    ".gto",
    ".gtp",
    ".gts",
}

_GERBER_DCODE_RE = re.compile(r"^D\d{2,4}\*")
_GERBER_APERTURE_RE = re.compile(r"^%ADD(\d{2,4})\D.*")
_GERBER_RENUMBER_RE = re.compile(r"(?m)^(%ADD|G54D)(\d{2,4})")


def is_gerber_file(filename: str) -> bool:
    """Return whether a KiCad export is a Gerber or Gerber job file."""

    lower = filename.lower()
    if lower.endswith(".gbrjob"):
        return True

    suffix = Path(lower).suffix
    if suffix in GERBER_EXTENSIONS:
        return True

    return bool(re.search(r"\.g\d{1,2}$", lower))


def is_drill_file(filename: str) -> bool:
    lower = filename.lower()
    return (
        lower.endswith(".drl")
        or (lower.endswith(".txt") and ("hole" in lower or "drill" in lower))
        or bool(re.search(r"\.tx[1-6]$", lower))
    )


def get_gerber_header() -> str:
    software_name = random.choice(("EasyEDA Pro", "EasyEDA"))
    version = "v{}.{}.{}.{}".format(
        random.randint(2, 3),
        random.randint(1, 5),
        random.randint(1, 42),
        random.randint(0, 2),
    )
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return (
        f"G04 {software_name} {version}, {timestamp}*\n"
        "G04 Gerber Generator version 0.3*\n"
    )


def get_drill_header(hole_type: str, layer_name: str) -> str:
    software_name = random.choice(("EasyEDA Pro", "EasyEDA"))
    version = "v{}.{}.{}.{}".format(
        random.randint(2, 3),
        random.randint(1, 5),
        random.randint(1, 42),
        random.randint(0, 2),
    )
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return (
        f";TYPE={hole_type}\n"
        f";Layer: {layer_name}\n"
        f";{software_name} {version}, {timestamp}\n"
        ";Gerber Generator version 0.3\n"
    )


def get_order_guide_text() -> str:
    return (
        "如何进行PCB下单\n\n"
        "请查看：\n"
        "https://prodocs.lceda.cn/cn/pcb/order-order-pcb/index.html\n"
    )


def process_d_codes(gerber_data: str) -> str:
    """Apply the KiCad D-code compatibility adjustment used by NeXTJLC."""

    lines: list[str] = []
    for line in gerber_data.split("\n"):
        skip = "%ADD" in line or "G54D" in line
        if not skip:
            line = _GERBER_DCODE_RE.sub(lambda match: "G54" + match.group(0), line)
        lines.append(line)
    return "\n".join(lines)


def add_fingerprint(gerber_content: str) -> str:
    """Inject the same small deterministic fingerprint aperture as the Rust core."""

    normalized = gerber_content.replace("\r\n", "\n").lstrip("\ufeff")
    if len(normalized) > 30_000_000:
        return normalized

    definitions: list[str] = []
    numbers: list[int] = []
    for line in normalized.splitlines()[:200]:
        trimmed = line.strip()
        match = _GERBER_APERTURE_RE.match(trimmed)
        if match:
            definitions.append(trimmed)
            numbers.append(int(match.group(1)))

    if len(definitions) < 5:
        return normalized

    grouped: dict[int, list[str]] = {}
    for number, definition in zip(numbers, definitions):
        grouped.setdefault(number, []).append(definition)

    ordered_numbers = sorted(grouped)
    original_number = ordered_numbers[5] if len(ordered_numbers) > 5 else ordered_numbers[-1]
    template = min(grouped[original_number])

    def renumber(match: re.Match[str]) -> str:
        prefix = match.group(1)
        number = int(match.group(2))
        if number >= original_number:
            return f"{prefix}{number + 1}"
        return match.group(0)

    shifted = _GERBER_RENUMBER_RE.sub(renumber, normalized)

    digest = hashlib.md5(shifted.encode("utf-8")).hexdigest()
    hash_number = int(digest[-2:], 16) % 100
    final_size = f"0.42{hash_number:02d}"

    size_match = re.search(r",([\d.]+)", template)
    if size_match:
        fingerprint_line = template.replace(
            size_match.group(0), f",{final_size}", 1
        )
    else:
        fingerprint_line = f"%ADD{original_number}C,{final_size}*%"

    fingerprint_line = re.sub(
        rf"ADD{original_number}", f"ADD{original_number}", fingerprint_line, count=1
    )

    anchor = f"%ADD{original_number - 1}"
    result: list[str] = []
    inserted = False
    for line in shifted.split("\n"):
        result.append(line)
        if line.startswith(anchor):
            result.append(fingerprint_line)
            inserted = True

    if inserted:
        return "\n".join(result)

    result = []
    mo_found = False
    for line in shifted.split("\n"):
        if not mo_found and line.startswith("%MO"):
            mo_found = True
        elif mo_found and not inserted and (line.startswith("%LP") or line.startswith("G")):
            result.append(fingerprint_line)
            inserted = True
        result.append(line)

    if not inserted:
        result.append(fingerprint_line)
    return "\n".join(result)


def map_kicad_filename(filename: str) -> str:
    """Map KiCad's layer names to the standard NeXTJLC/JLCPCB names."""

    rules: tuple[tuple[str, str], ...] = (
        (r"edge_cuts", "Gerber_BoardOutlineLayer.GKO"),
        (r"f_cu", "Gerber_TopLayer.GTL"),
        (r"f_(?:silkscreen|silks|silk_s)", "Gerber_TopSilkscreenLayer.GTO"),
        (r"f_mask", "Gerber_TopSolderMaskLayer.GTS"),
        (r"f_paste", "Gerber_TopPasteMaskLayer.GTP"),
        (r"b_cu", "Gerber_BottomLayer.GBL"),
        (r"b_(?:silkscreen|silks|silk_s)", "Gerber_BottomSilkscreenLayer.GBO"),
        (r"b_mask", "Gerber_BottomSolderMaskLayer.GBS"),
        (r"b_paste", "Gerber_BottomPasteMaskLayer.GBP"),
        (r"in1_cu", "Gerber_InnerLayer1.G1"),
        (r"in2_cu", "Gerber_InnerLayer2.G2"),
        (r"in3_cu", "Gerber_InnerLayer3.G3"),
        (r"in4_cu", "Gerber_InnerLayer4.G4"),
        (r"in5_cu", "Gerber_InnerLayer5.G5"),
        (r"in6_cu", "Gerber_InnerLayer6.G6"),
    )

    lower = filename.lower()
    for pattern, target in rules:
        if re.search(pattern, lower):
            return target

    if lower.endswith(".gbrjob"):
        return "Gerber_GBR_JOB.GBRJOB"
    return Path(filename).name


def validate_gerber_files(filenames: list[str]) -> ValidationReport:
    required = (
        "Gerber_BoardOutlineLayer",
        "Gerber_TopLayer",
        "Gerber_TopSolderMaskLayer",
    )
    errors = [
        tr("missing_required", prefix=prefix)
        for prefix in required
        if not any(name.startswith(prefix) for name in filenames)
    ]
    warnings: list[str] = []

    has_top = any(name.startswith("Gerber_TopLayer") for name in filenames)
    has_bottom = any(name.startswith("Gerber_BottomLayer") for name in filenames)
    inner_count = sum(name.startswith("Gerber_InnerLayer") for name in filenames)

    if has_top:
        if not any(name.startswith("Gerber_TopSolderMaskLayer") for name in filenames):
            if not any("Gerber_TopSolderMaskLayer" in error for error in errors):
                errors.append(tr("missing_top_mask"))
        if not any(name.startswith("Gerber_TopSilkscreenLayer") for name in filenames):
            warnings.append(tr("missing_top_silk"))
        if not any(name.startswith("Gerber_TopPasteMaskLayer") for name in filenames):
            warnings.append(tr("missing_top_paste"))

    if has_bottom:
        if not any(name.startswith("Gerber_BottomSolderMaskLayer") for name in filenames):
            errors.append(tr("missing_bottom_mask"))
        if not any(name.startswith("Gerber_BottomSilkscreenLayer") for name in filenames):
            warnings.append(tr("missing_bottom_silk"))
        if not any(name.startswith("Gerber_BottomPasteMaskLayer") for name in filenames):
            warnings.append(tr("missing_bottom_paste"))

    if has_top and inner_count > 0 and not has_bottom:
        errors.append(tr("invalid_stackup"))

    return ValidationReport(
        layer_count=int(has_top) + int(has_bottom) + inner_count,
        warnings=tuple(warnings),
        errors=tuple(errors),
    )
