"""Entry point for M6 Shopfloor Intervention Generator & Tracker."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from src.config import APP_TITLE
from src.ui.main_window import MainWindow
from src.ui.theme import DARK_STYLESHEET


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setStyleSheet(DARK_STYLESHEET)

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
