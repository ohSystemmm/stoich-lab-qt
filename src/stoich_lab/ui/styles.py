from __future__ import annotations

from stoich_lab.ui.resources import get_asset_path


def build_app_stylesheet() -> str:
    up_arrow = get_asset_path("icons", "arrow-up.png").as_posix()
    down_arrow = get_asset_path("icons", "arrow-down.png").as_posix()

    return f"""
QMainWindow {{
    background-color: #F1F5F9;
}}
QGroupBox {{
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    margin-top: 10px;
    padding: 10px;
    font-weight: 600;
    color: #0F172A;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #1E293B;
}}
QFrame#cardFrame {{
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
}}
QFrame#totalsBar {{
    background-color: #F8FAFC;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
}}
QTableView {{
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    gridline-color: #E2E8F0;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    selection-background-color: #DBEAFE;
    selection-color: #0F172A;
}}
QHeaderView::section {{
    background-color: #F1F5F9;
    color: #1E293B;
    font-weight: 600;
    padding: 6px 8px;
    border: none;
    border-right: 1px solid #E2E8F0;
    border-bottom: 1px solid #CBD5E1;
}}
QPushButton {{
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 5px 12px;
    color: #0F172A;
    font-weight: 500;
}}
QPushButton:hover {{
    background-color: #F8FAFC;
    border-color: #94A3B8;
}}
QPushButton:pressed {{
    background-color: #E2E8F0;
}}
QPushButton#primaryButton {{
    background-color: #2563EB;
    color: #FFFFFF;
    border-color: #1D4ED8;
}}
QPushButton#primaryButton:hover {{
    background-color: #1D4ED8;
}}
QLineEdit, QComboBox {{
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    padding: 4px 8px;
    color: #0F172A;
}}
QLineEdit:focus, QComboBox:focus {{
    border-color: #2563EB;
}}
QSpinBox, QDoubleSpinBox {{
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    padding: 4px 24px 4px 8px;
    color: #0F172A;
    min-height: 20px;
}}
QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: #2563EB;
}}
QSpinBox::up-button, QDoubleSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 20px;
    border-left: 1px solid #CBD5E1;
    border-bottom: 1px solid #E2E8F0;
    border-top-right-radius: 5px;
    background-color: #F8FAFC;
}}
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 20px;
    border-left: 1px solid #CBD5E1;
    border-bottom-right-radius: 5px;
    background-color: #F8FAFC;
}}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
    background-color: #E2E8F0;
}}
QSpinBox::up-button:pressed, QDoubleSpinBox::up-button:pressed,
QSpinBox::down-button:pressed, QDoubleSpinBox::down-button:pressed {{
    background-color: #CBD5E1;
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
    image: url("{up_arrow}");
    width: 10px;
    height: 10px;
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
    image: url("{down_arrow}");
    width: 10px;
    height: 10px;
}}
"""