from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from app.styles import APP_STYLESHEET
from app.widgets.simple_reader_window import SimpleReaderWindow
from app.widgets.welcome_window import WelcomeWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("RFID Desk Reader Manager")
    app.setStyleSheet(APP_STYLESHEET)

    project_root = Path(__file__).resolve().parent
    welcome = WelcomeWindow(project_root)
    state: dict[str, SimpleReaderWindow | WelcomeWindow] = {"welcome": welcome}

    def open_main_window() -> None:
        window = SimpleReaderWindow()
        state["main"] = window
        welcome.close()
        window.show()

    welcome.enter_requested.connect(open_main_window)
    welcome.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
