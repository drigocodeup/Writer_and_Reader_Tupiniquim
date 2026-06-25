from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget


class LogTab(QWidget):
    clear_requested = Signal()
    export_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        actions = QHBoxLayout()
        self.clear_button = QPushButton("Limpar Log")
        self.export_button = QPushButton("Exportar Log")
        actions.addWidget(self.clear_button)
        actions.addWidget(self.export_button)
        actions.addStretch()

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Time", "Result"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)

        root.addLayout(actions)
        root.addWidget(self.table)

        self.clear_button.clicked.connect(self.clear_requested.emit)
        self.export_button.clicked.connect(self.export_requested.emit)

    def add_row(self, timestamp: str, result: str) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(timestamp))
        self.table.setItem(row, 1, QTableWidgetItem(result))
        self.table.scrollToBottom()

    def clear(self) -> None:
        self.table.setRowCount(0)
