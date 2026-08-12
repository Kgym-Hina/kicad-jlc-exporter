"""KiCad Excellon parsing and JLC-compatible drill generation."""

from __future__ import annotations

from dataclasses import dataclass, field
import re

try:
    from .gerber import get_drill_header
    from .i18n import tr
except ImportError:  # pragma: no cover - supports KiCad's direct plugin loader
    from gerber import get_drill_header
    from i18n import tr


INCH_TO_MM = 25.4
_TOOL_RE = re.compile(r"^T(\d+)C([+-]?[\d.]+)", re.IGNORECASE)
_TOOL_SELECT_RE = re.compile(r"^T(\d+)$", re.IGNORECASE)
_POINT_RE = re.compile(r"X([+-]?[\d.]+)Y([+-]?[\d.]+)", re.IGNORECASE)
_G85_RE = re.compile(
    r"X([+-]?[\d.]+)Y([+-]?[\d.]+)G85X([+-]?[\d.]+)Y([+-]?[\d.]+)",
    re.IGNORECASE,
)


@dataclass
class DrillCommand:
    kind: str
    x: float
    y: float
    end_x: float | None = None
    end_y: float | None = None


@dataclass
class DrillOperation:
    diameter: float
    hole_type: str
    commands: list[DrillCommand] = field(default_factory=list)


@dataclass(frozen=True)
class DrillResult:
    pth_content: str | None
    npth_content: str | None
    warnings: tuple[str, ...]


def _parse_float(value: str, unit_scale: float) -> float:
    try:
        return float(value) * unit_scale
    except ValueError:
        return 0.0


def _hole_type(content: str, filename: str) -> str:
    probe = f"{filename}\n{content}".lower()
    if "nonplated" in probe or "non_plated" in probe or "npth" in probe:
        return "NON_PLATED"
    return "PLATED"


def parse_kicad_excellon(content: str, filename: str = "") -> list[DrillOperation]:
    """Parse KiCad's decimal Excellon output, including routed slots."""

    lines = [line.strip() for line in content.replace("\r\n", "\n").split("\n")]
    header = "\n".join(lines).split("%", 1)[0].upper()
    unit_scale = INCH_TO_MM if "INCH" in header else 1.0
    hole_type = _hole_type(content, filename)

    tools: dict[int, float] = {}
    in_header = True
    for line in lines:
        if line == "%":
            in_header = False
            continue
        if in_header:
            match = _TOOL_RE.match(line)
            if match:
                tools[int(match.group(1))] = _parse_float(match.group(2), unit_scale)

    operations = {
        number: DrillOperation(diameter=diameter, hole_type=hole_type)
        for number, diameter in tools.items()
    }

    current_tool: int | None = None
    in_route = False
    route_start: tuple[float, float] | None = None
    last_point = (0.0, 0.0)
    in_header = True

    for line in lines:
        if line == "%":
            in_header = False
            continue
        if in_header or not line or line.startswith(";"):
            continue

        tool_match = _TOOL_SELECT_RE.match(line)
        if tool_match:
            selected = int(tool_match.group(1))
            current_tool = selected if selected in operations else None
            continue

        g85_match = _G85_RE.search(line)
        if g85_match and current_tool in operations:
            start_x = _parse_float(g85_match.group(1), unit_scale)
            start_y = _parse_float(g85_match.group(2), unit_scale)
            end_x = _parse_float(g85_match.group(3), unit_scale)
            end_y = _parse_float(g85_match.group(4), unit_scale)
            operations[current_tool].commands.append(
                DrillCommand("slot", start_x, start_y, end_x, end_y)
            )
            last_point = (end_x, end_y)
            continue

        point_match = _POINT_RE.search(line)
        if line.upper().startswith("G00") and point_match:
            route_start = (
                _parse_float(point_match.group(1), unit_scale),
                _parse_float(point_match.group(2), unit_scale),
            )
            last_point = route_start
            continue

        if line.upper() == "M15":
            in_route = True
            if route_start is None:
                route_start = last_point
            continue

        if line.upper() == "M16":
            in_route = False
            route_start = None
            continue

        if line.upper().startswith("G01") and point_match and in_route:
            end_point = (
                _parse_float(point_match.group(1), unit_scale),
                _parse_float(point_match.group(2), unit_scale),
            )
            if current_tool in operations and route_start is not None:
                operations[current_tool].commands.append(
                    DrillCommand(
                        "slot",
                        route_start[0],
                        route_start[1],
                        end_point[0],
                        end_point[1],
                    )
                )
            route_start = end_point
            last_point = end_point
            continue

        if point_match and current_tool in operations:
            point = (
                _parse_float(point_match.group(1), unit_scale),
                _parse_float(point_match.group(2), unit_scale),
            )
            operations[current_tool].commands.append(DrillCommand("hole", point[0], point[1]))
            last_point = point

    return [operation for operation in operations.values() if operation.commands]


def _merge_operations(operations: list[DrillOperation]) -> list[DrillOperation]:
    merged: dict[int, DrillOperation] = {}
    for operation in operations:
        key = round(operation.diameter * 100000)
        if key not in merged:
            merged[key] = DrillOperation(operation.diameter, operation.hole_type)
        merged[key].commands.extend(operation.commands)
    return [merged[key] for key in sorted(merged)]


def generate_jlc_excellon(operations: list[DrillOperation], hole_type: str) -> str:
    layer_name = "PTH_Through" if hole_type == "PLATED" else "NPTH_Through"
    output = [
        get_drill_header(hole_type, layer_name),
        "M48\n",
        "METRIC,LZ,0000.00000\n",
    ]

    for index, operation in enumerate(operations, start=1):
        output.append(f";Hole size {index} = {operation.diameter:.5f} METRIC\n")
        output.append(f"T{index:02d}C{operation.diameter:.5f}\n")

    output.extend(("%\n", "G05\n", "G90\n"))
    for index, operation in enumerate(operations, start=1):
        output.append(f"T{index:02d}\n")
        for command in operation.commands:
            if command.kind == "slot":
                output.append(
                    f"X{command.x:.5f}Y{command.y:.5f}"
                    f"G85X{command.end_x:.5f}Y{command.end_y:.5f}\n"
                )
            else:
                output.append(f"X{command.x:.5f}Y{command.y:.5f}\n")
    output.append("M30\n")
    return "".join(output)


def process_drill_files(contents: list[str], filenames: list[str]) -> DrillResult:
    plated: list[DrillOperation] = []
    non_plated: list[DrillOperation] = []
    warnings: list[str] = []

    for content, filename in zip(contents, filenames):
        lower = filename.lower()
        if re.search(r"\.tx[1-6]$", lower):
            warnings.append(tr("skipped_buried", filename=filename))
            continue

        operations = parse_kicad_excellon(content, filename)
        for operation in operations:
            if operation.hole_type == "NON_PLATED":
                non_plated.append(operation)
            else:
                plated.append(operation)

    plated = _merge_operations(plated)
    non_plated = _merge_operations(non_plated)
    return DrillResult(
        pth_content=generate_jlc_excellon(plated, "PLATED") if plated else None,
        npth_content=generate_jlc_excellon(non_plated, "NON_PLATED") if non_plated else None,
        warnings=tuple(warnings),
    )
