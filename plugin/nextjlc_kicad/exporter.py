"""Export the current KiCad board into temporary Gerber and drill files."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Sequence

try:
    from .i18n import tr
except ImportError:  # pragma: no cover
    from i18n import tr


class ExportError(RuntimeError):
    """A user-facing error raised while invoking KiCad's export CLI."""


@dataclass(frozen=True)
class ExportResult:
    board_file: Path
    gerber_dir: Path
    drill_dir: Path


def _candidate_cli_paths() -> list[Path]:
    candidates: list[Path] = []
    configured = os.environ.get("KICAD_CLI", "").strip()
    if configured:
        candidates.append(Path(configured).expanduser())

    found = shutil.which("kicad-cli")
    if found:
        candidates.append(Path(found))

    if sys_platform_is_macos():
        candidates.extend(
            (
                Path("/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"),
                Path("/Applications/KiCad.app/Contents/MacOS/kicad-cli"),
                Path.home() / "Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli",
            )
        )
    elif sys_platform_is_windows():
        for variable in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            root = os.environ.get(variable, "").strip()
            if not root:
                continue
            candidates.extend(
                (
                    Path(root) / "KiCad/10.0/bin/kicad-cli.exe",
                    Path(root) / "KiCad/10/bin/kicad-cli.exe",
                    Path(root) / "Programs/KiCad/10.0/bin/kicad-cli.exe",
                )
            )
    else:
        candidates.extend(
            (
                Path("/usr/bin/kicad-cli"),
                Path("/usr/local/bin/kicad-cli"),
                Path("/opt/kicad/bin/kicad-cli"),
                Path("/snap/bin/kicad-cli"),
            )
        )

    unique: list[Path] = []
    for path in candidates:
        if path not in unique:
            unique.append(path)
    return unique


def sys_platform_is_macos() -> bool:
    return sys.platform == "darwin"


def sys_platform_is_windows() -> bool:
    return sys.platform == "win32"


def find_kicad_cli() -> Path:
    for path in _candidate_cli_paths():
        if path.is_file() and (sys_platform_is_windows() or os.access(path, os.X_OK)):
            return path
    raise ExportError(tr("cli_not_found"))


def _save_board(board: object, destination: Path) -> None:
    try:
        import pcbnew
    except ImportError as error:  # pragma: no cover - only reachable outside KiCad
        raise ExportError("此操作必须在 KiCad PCB 编辑器中执行。") from error

    save_board = getattr(pcbnew, "SaveBoard", None)
    if callable(save_board):
        result = save_board(str(destination), board)
        if result is False:
            raise ExportError(tr("save_copy_failed"))
    else:
        save_method = getattr(board, "Save", None)
        if not callable(save_method) or save_method(str(destination)) is False:
            raise ExportError(tr("save_copy_unsupported"))

    if not destination.is_file():
        raise ExportError(tr("save_copy_missing"))


def _run_cli(cli: Path, arguments: Sequence[str], action_name: str) -> None:
    try:
        completed = subprocess.run(
            [str(cli), *arguments],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
        )
    except OSError as error:
        raise ExportError(tr("start_cli_failed", action=action_name, error=error)) from error
    except subprocess.TimeoutExpired as error:
        raise ExportError(tr("cli_timeout", action=action_name)) from error

    if completed.returncode == 0:
        return

    detail = (completed.stderr or completed.stdout).strip()
    if len(detail) > 1000:
        detail = detail[-1000:]
    suffix = tr("cli_details", detail=detail) if detail else ""
    raise ExportError(tr("cli_failed", action=action_name, details=suffix))


def _drill_origin(board: object) -> str:
    try:
        options = board.GetPlotOptions()
        use_aux_origin = options.GetUseAuxOrigin()
    except AttributeError:
        return "absolute"
    return "plot" if bool(use_aux_origin) else "absolute"


def export_board(board: object, workspace: Path) -> ExportResult:
    """Save the live board and export using KiCad 10's official CLI commands."""

    source_name = str(getattr(board, "GetFileName")())
    if not source_name or source_name == ".":
        raise ExportError(tr("save_board_first"))

    source = Path(source_name).expanduser()
    board_filename = source.name if source.suffix else "board.kicad_pcb"
    board_file = workspace / board_filename
    workspace.mkdir(parents=True, exist_ok=True)
    gerber_dir = workspace / "gerbers"
    drill_dir = workspace / "drills"
    gerber_dir.mkdir(parents=True, exist_ok=True)
    drill_dir.mkdir(parents=True, exist_ok=True)

    _save_board(board, board_file)

    project_file = source.with_suffix(".kicad_pro")
    if project_file.is_file():
        shutil.copy2(project_file, workspace / project_file.name)

    cli = find_kicad_cli()
    _run_cli(
        cli,
        (
            "pcb",
            "export",
            "gerbers",
            "--output",
            str(gerber_dir),
            "--board-plot-params",
            str(board_file),
        ),
        tr("gerber_export"),
    )
    _run_cli(
        cli,
        (
            "pcb",
            "export",
            "drill",
            "--output",
            str(drill_dir),
            "--format",
            "excellon",
            "--drill-origin",
            _drill_origin(board),
            "--excellon-zeros-format",
            "decimal",
            "--excellon-oval-format",
            "route",
            "--excellon-units",
            "mm",
            "--excellon-separate-th",
            str(board_file),
        ),
        tr("drill_export"),
    )
    return ExportResult(board_file, gerber_dir, drill_dir)
