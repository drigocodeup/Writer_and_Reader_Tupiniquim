from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.models import DeviceInfo


class ConnectionPanel(QWidget):
    connect_requested = Signal(str)
    disconnect_requested = Signal()
    scan_usb_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setFixedWidth(230)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(8)

        connection_group = QGroupBox("Conexao USB")
        form = QFormLayout(connection_group)
        form.setHorizontalSpacing(8)
        form.setVerticalSpacing(8)

        self.usb_combo = QComboBox()
        self.usb_combo.addItems(["Leitor USB HID/Keyboard", "M-ID10S USB Reader"])
        self.connect_button = QPushButton("Conectar USB")
        self.disconnect_button = QPushButton("Desconectar")
        self.scan_usb_button = QPushButton("Scan USB")
        self.disconnect_button.setEnabled(False)

        buttons = QHBoxLayout()
        buttons.addWidget(self.connect_button)
        buttons.addWidget(self.disconnect_button)

        form.addRow("Dispositivo", self.usb_combo)
        form.addRow(buttons)
        form.addRow(self.scan_usb_button)
        root.addWidget(connection_group)

        info_group = QGroupBox("Dispositivo")
        info_form = QFormLayout(info_group)
        self.device_sn_edit = QLineEdit()
        self.firmware_edit = QLineEdit()
        self.hardware_edit = QLineEdit()
        for edit in (self.device_sn_edit, self.firmware_edit, self.hardware_edit):
            edit.setReadOnly(True)
        info_form.addRow("DeviceSN", self.device_sn_edit)
        info_form.addRow("Firmware", self.firmware_edit)
        info_form.addRow("Hardware", self.hardware_edit)
        root.addWidget(info_group)

        self.skin_check = QCheckBox("Skin")
        self.skin_check.setChecked(True)
        self.language_combo = QComboBox()
        self.language_combo.addItems(["Portugues", "English", "Espanol"])
        root.addWidget(self.skin_check)
        root.addWidget(QLabel("Language"))
        root.addWidget(self.language_combo)
        root.addStretch()

        self.connect_button.clicked.connect(lambda: self.connect_requested.emit(self.selected_usb_device()))
        self.disconnect_button.clicked.connect(self.disconnect_requested.emit)
        self.scan_usb_button.clicked.connect(self.scan_usb_requested.emit)

    def selected_usb_device(self) -> str:
        return self.usb_combo.currentText()

    def set_usb_devices(self, devices: list[str]) -> None:
        current = self.usb_combo.currentText()
        self.usb_combo.clear()
        self.usb_combo.addItems(devices)
        if current in devices:
            self.usb_combo.setCurrentText(current)

    def set_connected(self, connected: bool, info: DeviceInfo | None = None) -> None:
        self.connect_button.setEnabled(not connected)
        self.disconnect_button.setEnabled(connected)
        if info is None:
            info = DeviceInfo()
        self.device_sn_edit.setText(info.device_sn)
        self.firmware_edit.setText(info.firmware)
        self.hardware_edit.setText(info.hardware)
