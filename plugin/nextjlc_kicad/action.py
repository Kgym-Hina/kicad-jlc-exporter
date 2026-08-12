"""KiCad PCB Editor Action Plugin entry point."""

from __future__ import annotations

from pathlib import Path
import os
import tempfile

try:
    import pcbnew
    import wx
except ImportError as error:  # pragma: no cover - loaded by KiCad only
    try:
        from .i18n import tr
    except ImportError:
        from i18n import tr
    raise RuntimeError(tr("must_run_in_kicad")) from error

try:
    from .converter import ConversionError, convert_exported_files, make_output_name
    from .exporter import ExportError, export_board
    from .i18n import tr
except ImportError:  # pragma: no cover - supports KiCad's direct plugin loader
    from converter import ConversionError, convert_exported_files, make_output_name
    from exporter import ExportError, export_board
    from i18n import tr


def _parent_window() -> wx.Window | None:
    for window in wx.GetTopLevelWindows():
        if window.IsShown():
            return window
    return None


class NextJlcAction(pcbnew.ActionPlugin):
    def defaults(self) -> None:
        self.name = tr("plugin_name")
        self.category = tr("category")
        self.description = tr("description")
        self.show_toolbar_button = False

    def Run(self) -> None:
        board = pcbnew.GetBoard()
        if board is None:
            wx.MessageBox(tr("no_board"), "NeXTJLC", wx.OK | wx.ICON_WARNING, _parent_window())
            return

        board_name = str(board.GetFileName())
        if not board_name or board_name == ".":
            wx.MessageBox(
                tr("save_board_first"),
                "NeXTJLC",
                wx.OK | wx.ICON_WARNING,
                _parent_window(),
            )
            return

        parent = _parent_window()
        default_directory = str(Path(board_name).expanduser().parent)
        dialog = wx.DirDialog(
            parent,
            tr("choose_output"),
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
                        tr("file_exists", name=final_zip.name),
                        "NeXTJLC",
                        wx.YES_NO | wx.ICON_QUESTION,
                        parent,
                    )
                    if overwrite != wx.YES:
                        return
                os.replace(temporary_zip, final_zip)

            warning_text = ""
            if conversion.warnings:
                warning_text = tr("notes", warnings="\n".join(conversion.warnings))
            wx.MessageBox(
                tr("exported", path=final_zip, warnings=warning_text),
                "NeXTJLC",
                wx.OK | wx.ICON_INFORMATION,
                parent,
            )
        except (ConversionError, ExportError, OSError) as error:
            wx.MessageBox(
                tr("export_failed", error=error),
                "NeXTJLC",
                wx.OK | wx.ICON_ERROR,
                parent,
            )
        finally:
            if busy_started:
                wx.EndBusyCursor()
