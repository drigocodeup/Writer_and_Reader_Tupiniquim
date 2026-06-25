from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.models import RFIDTag


class ReadTab(QWidget):
    single_read_requested = Signal()
    continuous_read_requested = Signal(int)
    stop_requested = Signal()
    clear_requested = Signal()
    export_csv_requested = Signal()
    webhook_requested = Signal(str)
    usb_epc_received = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._build_ui()
        self.set_read_enabled(False)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(10)

        controls = QGroupBox("Leitura")
        grid = QGridLayout(controls)
        self.tag_count_edit = QLineEdit("0")
        self.tag_count_edit.setReadOnly(True)
        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(100, 60000)
        self.interval_spin.setValue(1000)
        self.interval_spin.setSuffix(" ms")
        self.filter_check = QCheckBox("Filtro")
        self.dec_wg26_check = QCheckBox("DecForWG26")
        self.single_button = QPushButton("Leitura Unica")
        self.continuous_button = QPushButton("Leitura Continua")
        self.stop_button = QPushButton("Stop")
        self.clear_button = QPushButton("Clear")
        self.export_csv_button = QPushButton("Export CSV")
        self.usb_epc_edit = QLineEdit()
        self.usb_epc_edit.setPlaceholderText("Clique aqui e leia a tag no leitor USB")
        self.register_usb_button = QPushButton("Registrar Tag USB")
        self.webhook_url_edit = QLineEdit()
        self.webhook_url_edit.setPlaceholderText(
            "https://sgimp-uff-production.up.railway.app/api/RFID/webhook/PFN1ADKW01C?Id=3&token=PFN1ADKW01C"
        )
        self.webhook_url_edit.setText(
            "https://sgimp-uff-production.up.railway.app/api/RFID/webhook/PFN1ADKW01C?Id=3&token=PFN1ADKW01C"
        )
        self.webhook_button = QPushButton("Enviar Link/Webhook")

        grid.addWidget(QLabel("TagCnt"), 0, 0)
        grid.addWidget(self.tag_count_edit, 0, 1)
        grid.addWidget(QLabel("Intervalo"), 0, 2)
        grid.addWidget(self.interval_spin, 0, 3)
        grid.addWidget(self.filter_check, 1, 0)
        grid.addWidget(self.dec_wg26_check, 1, 1)
        grid.addWidget(self.single_button, 2, 0)
        grid.addWidget(self.continuous_button, 2, 1)
        grid.addWidget(self.stop_button, 2, 2)
        grid.addWidget(self.clear_button, 2, 3)
        grid.addWidget(QLabel("Entrada USB"), 3, 0)
        grid.addWidget(self.usb_epc_edit, 3, 1, 1, 2)
        grid.addWidget(self.register_usb_button, 3, 3)
        root.addWidget(controls)

        webhook_group = QGroupBox("Exportar via Link/Webhook")
        webhook_layout = QGridLayout(webhook_group)
        webhook_layout.addWidget(QLabel("URL"), 0, 0)
        webhook_layout.addWidget(self.webhook_url_edit, 0, 1)
        webhook_layout.addWidget(self.webhook_button, 0, 2)
        webhook_layout.addWidget(self.export_csv_button, 0, 3)
        root.addWidget(webhook_group)

        last_group = QGroupBox("Ultima Tag Lida")
        form = QFormLayout(last_group)
        self.last_epc = QLineEdit()
        self.last_rssi = QLineEdit()
        self.last_pc = QLineEdit()
        self.last_antenna = QLineEdit()
        self.last_time = QLineEdit()
        for edit in (self.last_epc, self.last_rssi, self.last_pc, self.last_antenna, self.last_time):
            edit.setReadOnly(True)
        form.addRow("EPC", self.last_epc)
        form.addRow("RSSI", self.last_rssi)
        form.addRow("PC", self.last_pc)
        form.addRow("Antena", self.last_antenna)
        form.addRow("Hora da leitura", self.last_time)
        root.addWidget(last_group)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Index", "Time", "EPC", "PC", "Ant.", "RSSI", "Count"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.table, 1)

        self.single_button.clicked.connect(self.single_read_requested.emit)
        self.continuous_button.clicked.connect(lambda: self.continuous_read_requested.emit(self.interval_spin.value()))
        self.stop_button.clicked.connect(self.stop_requested.emit)
        self.clear_button.clicked.connect(self.clear_requested.emit)
        self.export_csv_button.clicked.connect(self.export_csv_requested.emit)
        self.webhook_button.clicked.connect(lambda: self.webhook_requested.emit(self.webhook_url_edit.text().strip()))
        self.register_usb_button.clicked.connect(self._emit_usb_epc)
        self.usb_epc_edit.returnPressed.connect(self._emit_usb_epc)

    def set_read_enabled(self, enabled: bool) -> None:
        for button in (
            self.single_button,
            self.continuous_button,
            self.stop_button,
            self.export_csv_button,
            self.webhook_button,
            self.register_usb_button,
        ):
            button.setEnabled(enabled)

    def set_busy_exporting(self, busy: bool) -> None:
        self.webhook_button.setEnabled(not busy)
        self.webhook_button.setText("Enviando..." if busy else "Enviar Link/Webhook")

    def focus_usb_input(self) -> None:
        self.usb_epc_edit.setFocus()
        self.usb_epc_edit.selectAll()

    def _emit_usb_epc(self) -> None:
        epc = self.usb_epc_edit.text().strip()
        if epc:
            self.usb_epc_received.emit(epc)
            self.usb_epc_edit.clear()

    def update_last_tag(self, tag: RFIDTag) -> None:
        self.last_epc.setText(tag.epc)
        self.last_rssi.setText(str(tag.rssi))
        self.last_pc.setText(tag.pc)
        self.last_antenna.setText(tag.antenna)
        self.last_time.setText(tag.time)

    def upsert_tag_row(self, row: int, tag: RFIDTag) -> None:
        if row >= self.table.rowCount():
            self.table.insertRow(row)
        values = [tag.index, tag.time, tag.epc, tag.pc, tag.antenna, tag.rssi, tag.count]
        for column, value in enumerate(values):
            self.table.setItem(row, column, QTableWidgetItem(str(value)))
        self.table.scrollToBottom()

    def set_tag_count(self, count: int) -> None:
        self.tag_count_edit.setText(str(count))

    def clear(self) -> None:
        self.table.setRowCount(0)
        self.set_tag_count(0)
        for edit in (self.last_epc, self.last_rssi, self.last_pc, self.last_antenna, self.last_time):
            edit.clear()


class BrandHeader(QWidget):
    def __init__(self, logo_path: str) -> None:
        super().__init__()
        root = QHBoxLayout(self)
        root.setContentsMargins(4, 0, 4, 6)
        self.logo = QLabel()
        self.logo.setFixedHeight(58)
        self.logo.setScaledContents(True)
        self.title = QLabel("RFID Desk Reader Manager")
        self.title.setStyleSheet("font-size: 18pt; font-weight: 700; color: #064d7a;")
        root.addWidget(self.logo)
        root.addWidget(self.title)
        root.addStretch()

        from PySide6.QtGui import QPixmap

        pixmap = QPixmap(logo_path)
        if not pixmap.isNull():
            self.logo.setPixmap(pixmap)
            self.logo.setFixedWidth(160)
