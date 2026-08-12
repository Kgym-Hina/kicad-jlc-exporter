"""Export the current KiCad board into temporary Gerber and drill files."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Sequence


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

    unique: list[Path] = []
    for path in candidates:
        if path not in unique:
            unique.append(path)
    return unique


def sys_platform_is_macos() -> bool:
    return sys.platform == "darwin"


def find_kicad_cli() -> Path:
    for path in _candidate_cli_paths():
        if path.is_file() and os.access(path, os.X_OK):
            return path
    raise ExportError(
        "未找到 KiCad 10 的 kicad-cli。请确认已安装 KiCad 10，"
        "或设置 KICAD_CLI 指向 kicad-cli。"
    )


def _save_board(board: object, destination: Path) -> None:
    try:
        import pcbnew
    except ImportError as error:  # pragma: no cover - only reachable outside KiCad
        raise ExportError("此操作必须在 KiCad PCB 编辑器中执行。") from error

    save_board = getattr(pcbnew, "SaveBoard", None)
    if callable(save_board):
        result = save_board(str(destination), board)
        if result is False:
            raise ExportError("无法保存当前电路板的临时副本。")
    else:
        save_method = getattr(board, "Save", None)
        if not callable(save_method) or save_method(str(destination)) is False:
            raise ExportError("当前 KiCad 版本不支持保存电路板临时副本。")

    if not destination.is_file():
        raise ExportError("KiCad 未能生成电路板临时副本。")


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
        raise ExportError(f"无法启动 KiCad {action_name}：{error}") from error
    except subprocess.TimeoutExpired as error:
        raise ExportError(f"KiCad {action_name} 超时，请检查电路板是否包含异常图形。") from error

    if completed.returncode == 0:
        return

    detail = (completed.stderr or completed.stdout).strip()
    if len(detail) > 1000:
        detail = detail[-1000:]
    suffix = f"\n\nKiCad 信息：\n{detail}" if detail else ""
    raise ExportError(f"KiCad {action_name} 失败。{suffix}")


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
        raise ExportError("请先保存电路板，再执行 NeXTJLC 导出。")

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
        "Gerber 导出",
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
        "钻孔导出",
    )
    return ExportResult(board_file, gerber_dir, drill_dir)
