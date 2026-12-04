from __future__ import annotations

import ctypes
import sys

from PySide6.QtWidgets import QApplication

from stoich_lab.ui.main_window import StoichMainWindow
from stoich_lab.ui.resources import load_app_icon


def _configure_windows_taskbar_id() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("StoichLab.StoichLabQt.App.2")
        except Exception:
            pass


def main() -> int:
    _configure_windows_taskbar_id()
    app = QApplication(sys.argv)
    app.setApplicationName("StoichLab Qt")
    app.setOrganizationName("StoichLab")
    app.setStyle("Fusion")

    icon = load_app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    window = StoichMainWindow()
    window.show()
    return app.exec()