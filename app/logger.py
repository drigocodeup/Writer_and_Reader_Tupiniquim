from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QObject, Signal


class AppLogger(QObject):
    logged = Signal(str, str)

    def __init__(self) -> None:
        super().__init__()
        self._rows: list[tuple[str, str]] = []

    def log(self, result: str) -> None:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._rows.append((timestamp, result))
        self.logged.emit(timestamp, result)

    def clear(self) -> None:
        self._rows.clear()

    @property
    def rows(self) -> list[tuple[str, str]]:
        return list(self._rows)
