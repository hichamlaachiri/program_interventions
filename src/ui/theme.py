"""Modern dark-mode QSS stylesheet for the M6 Tracker desktop application."""

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0f172a;
    color: #e2e8f0;
    font-family: "Segoe UI", "Inter", "Arial", sans-serif;
    font-size: 13px;
}

QFrame#Card {
    background-color: #162033;
    border: 1px solid #263449;
    border-radius: 10px;
}

QLabel#AppTitle {
    font-size: 19px;
    font-weight: 700;
    color: #f8fafc;
}

QLabel#AppSubtitle {
    font-size: 12px;
    color: #94a3b8;
}

QLabel#SectionTitle {
    font-size: 13px;
    font-weight: 700;
    color: #93c5fd;
    letter-spacing: 0.3px;
}

QLabel#FieldLabel {
    font-size: 12px;
    font-weight: 600;
    color: #cbd5e1;
}

QLabel#StatusBadgeOk {
    background-color: #064e3b;
    color: #6ee7b7;
    border: 1px solid #059669;
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
}

QLabel#StatusBadgeWarn {
    background-color: #451a03;
    color: #fcd34d;
    border: 1px solid #d97706;
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 600;
}

QLineEdit, QComboBox, QSpinBox, QDateEdit {
    background-color: #0b1220;
    color: #f1f5f9;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 10px;
    min-height: 20px;
    selection-background-color: #2563eb;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus {
    border: 1px solid #60a5fa;
}

QComboBox::drop-down, QDateEdit::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 26px;
    border-left: 1px solid #334155;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
    background-color: #162033;
}

QComboBox::down-arrow, QDateEdit::down-arrow {
    width: 0px;
    height: 0px;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #93c5fd;
}

QPushButton#MultiSelectButton {
    background-color: #0b1220;
    color: #f1f5f9;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 10px;
    min-height: 20px;
    text-align: left;
    font-weight: 500;
}

QPushButton#MultiSelectButton:hover {
    border-color: #60a5fa;
    background-color: #0f172a;
}

QFrame#MultiSelectPopup {
    background-color: #162033;
    border: 1px solid #475569;
    border-radius: 8px;
}

QListWidget#MultiSelectList {
    background-color: #0b1220;
    color: #e2e8f0;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 4px;
    outline: 0;
}

QListWidget#MultiSelectList::item {
    padding: 5px 6px;
    border-radius: 4px;
}

QListWidget#MultiSelectList::item:hover {
    background-color: #1e293b;
}

QListWidget#MultiSelectList::indicator {
    width: 15px;
    height: 15px;
    border-radius: 3px;
    border: 1px solid #475569;
    background-color: #0b1220;
}

QListWidget#MultiSelectList::indicator:checked {
    background-color: #2563eb;
    border: 1px solid #60a5fa;
}

QComboBox QAbstractItemView {
    background-color: #1e293b;
    color: #f1f5f9;
    border: 1px solid #475569;
    selection-background-color: #2563eb;
    selection-color: #ffffff;
    outline: 0;
}

QCheckBox {
    color: #cbd5e1;
    spacing: 6px;
    font-size: 12px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #475569;
    background-color: #0b1220;
}

QCheckBox::indicator:checked {
    background-color: #2563eb;
    border: 1px solid #60a5fa;
}

QPushButton {
    background-color: #1e293b;
    color: #e2e8f0;
    border: 1px solid #334155;
    border-radius: 7px;
    padding: 7px 14px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #29384d;
    border-color: #475569;
}

QPushButton:pressed {
    background-color: #172133;
}

QPushButton#PrimaryButton {
    background-color: #2563eb;
    color: #ffffff;
    border: 1px solid #3b82f6;
    padding: 8px 18px;
    font-size: 13px;
}

QPushButton#PrimaryButton:hover {
    background-color: #1d4ed8;
}

QPushButton#SuccessButton {
    background-color: #059669;
    color: #ffffff;
    border: 1px solid #10b981;
    padding: 8px 18px;
    font-size: 13px;
}

QPushButton#SuccessButton:hover {
    background-color: #047857;
}

QPushButton#SharePointButton {
    background-color: #0f766e;
    color: #ffffff;
    border: 1px solid #14b8a6;
}

QPushButton#SharePointButton:hover {
    background-color: #115e59;
}

QPushButton#AiButton {
    background-color: #6d28d9;
    color: #ffffff;
    border: 1px solid #8b5cf6;
    padding: 7px 16px;
    font-size: 13px;
}

QPushButton#AiButton:hover {
    background-color: #5b21b6;
}

QPushButton#AiButton:disabled {
    background-color: #3b2a5a;
    color: #94a3b8;
    border-color: #4c3b6e;
}

QPushButton#RowActionButton {
    background-color: #1e293b;
    color: #cbd5e1;
    border: 1px solid #334155;
    border-radius: 5px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: 600;
}

QPushButton#RowActionButton:hover {
    background-color: #334155;
    color: #ffffff;
}

QPushButton#RowDeleteButton {
    background-color: #3f1d2b;
    color: #fda4af;
    border: 1px solid #881337;
    border-radius: 5px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: 600;
}

QPushButton#RowDeleteButton:hover {
    background-color: #881337;
    color: #ffffff;
}

QTableWidget {
    background-color: #0b1220;
    alternate-background-color: #111b2e;
    color: #e2e8f0;
    gridline-color: #1e293b;
    border: 1px solid #263449;
    border-radius: 8px;
    selection-background-color: #1d4ed8;
    selection-color: #ffffff;
}

QTableWidget::item {
    padding: 6px;
}

QHeaderView::section {
    background-color: #1e293b;
    color: #93c5fd;
    font-weight: 700;
    font-size: 12px;
    padding: 7px 6px;
    border: none;
    border-right: 1px solid #263449;
    border-bottom: 1px solid #334155;
}

QScrollBar:vertical, QScrollBar:horizontal {
    background: #0b1220;
    width: 10px;
    height: 10px;
    margin: 0px;
}

QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
    background: #334155;
    border-radius: 5px;
    min-height: 24px;
    min-width: 24px;
}

QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {
    background: #475569;
}

QScrollBar::add-line, QScrollBar::sub-line {
    width: 0px;
    height: 0px;
}

QStatusBar {
    background-color: #0b1220;
    color: #94a3b8;
    border-top: 1px solid #1e293b;
}
"""
