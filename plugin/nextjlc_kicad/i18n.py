"""Small, dependency-free translations for the KiCad action plugin."""

from __future__ import annotations

import locale
import os


_MESSAGES = {
    "en": {
        "plugin_name": "NeXTJLC: Export JLCPCB files",
        "category": "Fabrication",
        "description": "Create a JLCPCB ZIP using the current board's Gerber settings",
        "must_run_in_kicad": "The NeXTJLC plugin must be loaded by KiCad PCB Editor.",
        "no_board": "No board is currently open.",
        "save_board_first": "Save the board before running the NeXTJLC export.",
        "choose_output": "Choose the JLCPCB ZIP output folder",
        "file_exists": "The file already exists:\n{name}\n\nOverwrite it?",
        "exported": "JLCPCB files exported to:\n{path}{warnings}",
        "notes": "\n\nNotes:\n{warnings}",
        "export_failed": "Export failed:\n{error}",
        "cli_not_found": "KiCad 10 kicad-cli was not found. Install KiCad 10, add kicad-cli to PATH, or set KICAD_CLI to its full path.",
        "save_copy_failed": "Could not save a temporary copy of the current board.",
        "save_copy_unsupported": "This KiCad version cannot save a temporary board copy.",
        "save_copy_missing": "KiCad did not create the temporary board copy.",
        "start_cli_failed": "Could not start KiCad {action}: {error}",
        "cli_timeout": "KiCad {action} timed out. Check the board for invalid geometry.",
        "cli_details": "\n\nKiCad details:\n{detail}",
        "cli_failed": "KiCad {action} failed.{details}",
        "gerber_export": "Gerber export",
        "drill_export": "drill export",
        "duplicate_target": "Multiple exported files map to the same JLCPCB filename: {filename}",
        "no_drill_files": "No KiCad drill files were found.",
        "no_drill_data": "No valid holes were parsed from the drill files.",
        "validation_failed": "JLCPCB file validation failed:\n{details}",
        "skipped_buried": "Skipped blind/buried-via drill file: {filename}",
        "missing_required": "Missing required file: {prefix}",
        "missing_top_mask": "Top copper exists but Gerber_TopSolderMaskLayer is missing.",
        "missing_top_silk": "Top silkscreen layer was not found.",
        "missing_top_paste": "Top paste layer was not found; assembled boards normally require it.",
        "missing_bottom_mask": "Bottom copper exists but Gerber_BottomSolderMaskLayer is missing.",
        "missing_bottom_silk": "Bottom silkscreen layer was not found.",
        "missing_bottom_paste": "Bottom paste layer was not found.",
        "invalid_stackup": "Invalid stackup: bottom copper is required when inner copper layers exist.",
    },
    "zh": {
        "plugin_name": "NeXTJLC：一键导出嘉立创文件",
        "category": "制造输出",
        "description": "使用当前电路板的 Gerber 设置，生成嘉立创 ZIP 文件",
        "must_run_in_kicad": "NeXTJLC 插件必须由 KiCad PCB 编辑器加载。",
        "no_board": "当前没有打开的电路板。",
        "save_board_first": "请先保存电路板，再执行 NeXTJLC 导出。",
        "choose_output": "选择嘉立创 ZIP 输出目录",
        "file_exists": "文件已存在：\n{name}\n\n是否覆盖？",
        "exported": "嘉立创文件已导出：\n{path}{warnings}",
        "notes": "\n\n提示：\n{warnings}",
        "export_failed": "导出失败：\n{error}",
        "cli_not_found": "未找到 KiCad 10 的 kicad-cli。请安装 KiCad 10、将 kicad-cli 加入 PATH，或设置 KICAD_CLI 指向其完整路径。",
        "save_copy_failed": "无法保存当前电路板的临时副本。",
        "save_copy_unsupported": "当前 KiCad 版本不支持保存电路板临时副本。",
        "save_copy_missing": "KiCad 未能生成电路板临时副本。",
        "start_cli_failed": "无法启动 KiCad {action}：{error}",
        "cli_timeout": "KiCad {action}超时，请检查电路板是否包含异常图形。",
        "cli_details": "\n\nKiCad 信息：\n{detail}",
        "cli_failed": "KiCad {action}失败。{details}",
        "gerber_export": "Gerber 导出",
        "drill_export": "钻孔导出",
        "duplicate_target": "多个导出文件映射到了同一个嘉立创文件名：{filename}",
        "no_drill_files": "未找到 KiCad 钻孔文件。",
        "no_drill_data": "未从钻孔文件中解析到有效孔数据。",
        "validation_failed": "嘉立创文件校验失败：\n{details}",
        "skipped_buried": "已跳过盲埋孔文件：{filename}",
        "missing_required": "缺少必需文件：{prefix}",
        "missing_top_mask": "顶层铜箔存在，但缺少 Gerber_TopSolderMaskLayer。",
        "missing_top_silk": "未找到顶层丝印层。",
        "missing_top_paste": "未找到顶层锡膏层，贴片板通常需要该文件。",
        "missing_bottom_mask": "底层铜箔存在，但缺少 Gerber_BottomSolderMaskLayer。",
        "missing_bottom_silk": "未找到底层丝印层。",
        "missing_bottom_paste": "未找到底层锡膏层。",
        "invalid_stackup": "层叠无效：存在内层铜箔时必须同时存在底层铜箔。",
    },
}


def current_language() -> str:
    """Return a supported language based on an override, wx, or the OS locale."""

    configured = os.environ.get("KICAD_JLC_LANGUAGE", "").strip().lower()
    if configured:
        return "zh" if configured.startswith("zh") else "en"

    try:
        import wx

        language = wx.Locale.GetSystemLanguage()
        info = wx.Locale.GetLanguageInfo(language)
        if info and str(info.CanonicalName).lower().startswith("zh"):
            return "zh"
    except (ImportError, AttributeError, RuntimeError):
        pass

    language = locale.getlocale()[0] or os.environ.get("LANG", "")
    return "zh" if language.lower().startswith("zh") else "en"


def tr(key: str, **values: object) -> str:
    messages = _MESSAGES[current_language()]
    template = messages.get(key, _MESSAGES["en"].get(key, key))
    return template.format(**values)
