from __future__ import annotations

from pathlib import Path
import sys

from PySide6.QtGui import QIcon


def get_assets_dir() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate = Path(meipass) / "assets"
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parents[3] / "assets"


def get_asset_path(*parts: str) -> Path:
    return get_assets_dir().joinpath(*parts)


def load_app_icon() -> QIcon:
    ico_path = get_asset_path("app-icon.ico")
    if ico_path.exists():
        icon = QIcon(str(ico_path))
        if not icon.isNull():
            return icon
    png_path = get_asset_path("app-icon.png")
    if png_path.exists():
        return QIcon(str(png_path))
    return QIcon()