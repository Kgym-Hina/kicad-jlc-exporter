"""KiCad PCB Editor Action Plugin entry point."""

from __future__ import annotations

from pathlib import Path
import os
import tempfile

try:
    import pcbnew
    import wx
except ImportError as error:  # pragma: no cover - loaded by KiCad only
    raise RuntimeError("NeXTJLC 插件必须由 KiCad PCB 编辑器加载。") from error

try:
    from .converter import ConversionError, convert_exported_files, make_output_name
    from .exporter import ExportError, export_board
except ImportError:  # pragma: no cover - supports KiCad's direct plugin loader
    from converter import ConversionError, convert_exported_files, make_output_name
    from exporter import ExportError, export_board


def _parent_window() -> wx.Window | None:
    for window in wx.GetTopLevelWindows():
        if window.IsShown():
            return window
    return None


class NextJlcAction(pcbnew.ActionPlugin):
    def defaults(self) -> None:
        self.name = "NeXTJLC：一键导出嘉立创文件"
        self.category = "制造输出"
        self.description = "使用当前电路板的 Gerber 设置，生成嘉立创 ZIP 文件"
        self.show_toolbar_button = False

    def Run(self) -> None:
        board = pcbnew.GetBoard()
        if board is None:
            wx.MessageBox("当前没有打开的电路板。", "NeXTJLC", wx.OK | wx.ICON_WARNING, _parent_window())
            return

        board_name = str(board.GetFileName())
        if not board_name or board_name == ".":
            wx.MessageBox(
                "请先保存电路板，再执行 NeXTJLC 导出。",
                "NeXTJLC",
                wx.OK | wx.ICON_WARNING,
                _parent_window(),
            )
            return

        parent = _parent_window()
        default_directory = str(Path(board_name).expanduser().parent)
        dialog = wx.DirDialog(
            parent,
            "选择嘉立创 ZIP 输出目录",
            defaultPath=default_directory,
            style=wx.DD_DEFAULT_STYLE | wx.DD_DIR_MUST_EXIST,
        )
        try:
            if dialog.ShowModal() != wx.ID_OK:
                return
            output_directory = Path(dialog.GetPath()).expanduser()
        finally:
            dialog.Destroy()

        busy_started = False
        try:
            wx.BeginBusyCursor()
            busy_started = True
            with tempfile.TemporaryDirectory(prefix="nextjlc-kicad-") as temporary_name:
                export = export_board(board, Path(temporary_name))
                temporary_zip = Path(temporary_name) / "converted.zip"
                conversion = convert_exported_files(
                    export.gerber_dir,
                    export.drill_dir,
                    temporary_zip,
                )
                final_zip = make_output_name(
                    export.board_file,
                    output_directory,
                    conversion.layer_count,
                )

                if final_zip.exists():
                    overwrite = wx.MessageBox(
                        f"文件已存在：\n{final_zip.name}\n\n是否覆盖？",
                        "NeXTJLC",
                        wx.YES_NO | wx.ICON_QUESTION,
                        parent,
                    )
                    if overwrite != wx.YES:
                        return
                os.replace(temporary_zip, final_zip)

            warning_text = ""
            if conversion.warnings:
                warning_text = "\n\n提示：\n" + "\n".join(conversion.warnings)
            wx.MessageBox(
                f"嘉立创文件已导出：\n{final_zip}{warning_text}",
                "NeXTJLC",
                wx.OK | wx.ICON_INFORMATION,
                parent,
            )
        except (ConversionError, ExportError, OSError) as error:
            wx.MessageBox(
                f"导出失败：\n{error}",
                "NeXTJLC",
                wx.OK | wx.ICON_ERROR,
                parent,
            )
        finally:
            if busy_started:
                wx.EndBusyCursor()
