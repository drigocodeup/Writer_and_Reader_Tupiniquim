from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


class ConfigTab(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        content = QWidget()
        scroll.setWidget(content)
        columns = QHBoxLayout(content)
        columns.setSpacing(12)

        left = QVBoxLayout()
        right = QVBoxLayout()
        columns.addLayout(left, 1)
        columns.addLayout(right, 1)

        left.addWidget(self._communication_group())
        left.addWidget(self._rfid_group())
        left.addStretch()
        right.addWidget(self._reading_group())
        right.addWidget(self._keyboard_group())
        right.addStretch()

        root.addWidget(scroll)

    def _communication_group(self) -> QGroupBox:
        group = QGroupBox("Comunicacao USB")
        form = QFormLayout(group)
        self.comm_type_edit = QLineEdit("USB")
        self.comm_type_edit.setReadOnly(True)
        self.usb_mode_combo = QComboBox()
        self.usb_mode_combo.addItems(["HID/Keyboard", "USB Serial"])
        self.usb_device_edit = QLineEdit("M-ID10S USB Reader")
        self.usb_device_edit.setReadOnly(True)
        form.addRow("Tipo de comunicacao", self.comm_type_edit)
        form.addRow("Modo USB", self.usb_mode_combo)
        form.addRow("Dispositivo", self.usb_device_edit)
        return group

    def _rfid_group(self) -> QGroupBox:
        group = QGroupBox("Parametros RFID")
        form = QFormLayout(group)
        self.power_spin = QSpinBox()
        self.power_spin.setRange(1, 17)
        self.power_spin.setValue(17)
        self.power_spin.setSuffix(" dBm")
        self.region_combo = QComboBox()
        self.region_combo.addItems(["Brazil", "FCC", "ETSI", "Custom"])
        self.start_freq = QDoubleSpinBox()
        self.start_freq.setRange(800.0, 1000.0)
        self.start_freq.setDecimals(2)
        self.start_freq.setSuffix(" MHz")
        self.start_freq.setValue(915.25)
        self.end_freq = QDoubleSpinBox()
        self.end_freq.setRange(800.0, 1000.0)
        self.end_freq.setDecimals(2)
        self.end_freq.setSuffix(" MHz")
        self.end_freq.setValue(927.25)
        self.single_freq_check = QCheckBox("SingleFreq")
        self.single_freq = QDoubleSpinBox()
        self.single_freq.setRange(800.0, 1000.0)
        self.single_freq.setDecimals(2)
        self.single_freq.setSuffix(" MHz")
        self.single_freq.setValue(915.25)
        form.addRow("RF Power", self.power_spin)
        form.addRow("Regiao", self.region_combo)
        form.addRow("Frequencia inicial", self.start_freq)
        form.addRow("Frequencia final", self.end_freq)
        form.addRow(self.single_freq_check)
        form.addRow("Frequencia unica", self.single_freq)
        return group

    def _reading_group(self) -> QGroupBox:
        group = QGroupBox("Reading Settings")
        form = QFormLayout(group)
        self.interface_combo = QComboBox()
        self.interface_combo.addItems(["USB"])
        self.work_mode_combo = QComboBox()
        self.work_mode_combo.addItems(["Answer", "Active", "Trigger"])
        self.inquiry_area_combo = QComboBox()
        self.inquiry_area_combo.addItems(["EPC", "TID", "User"])
        self.start_address_edit = QLineEdit("00")
        self.byte_length_edit = QLineEdit("0C")
        self.filter_time_spin = QSpinBox()
        self.filter_time_spin.setRange(0, 9999)
        self.scan_max_spin = QSpinBox()
        self.scan_max_spin.setRange(0, 9999)
        self.buzzer_check = QCheckBox("Buzzer")
        self.buzzer_check.setChecked(True)
        form.addRow("Interface", self.interface_combo)
        form.addRow("WorkMode", self.work_mode_combo)
        form.addRow("InquiryArea", self.inquiry_area_combo)
        form.addRow("StartAddress Hex", self.start_address_edit)
        form.addRow("ByteLength Hex", self.byte_length_edit)
        form.addRow("FilterTime", self.filter_time_spin)
        form.addRow("ScanMaxTime", self.scan_max_spin)
        form.addRow(self.buzzer_check)
        return group

    def _keyboard_group(self) -> QGroupBox:
        group = QGroupBox("Keyboard")
        form = QFormLayout(group)
        self.keyboard_check = QCheckBox("Keyboard")
        self.keyboard_check.setChecked(True)
        self.output_format_combo = QComboBox()
        self.output_format_combo.addItems(["All(Hex)", "EPC Only", "Decimal", "Wiegand26"])
        self.enter_key_check = QCheckBox("OutWithEnterKey")
        self.enter_key_check.setChecked(True)
        form.addRow(self.keyboard_check)
        form.addRow("OutputFormat", self.output_format_combo)
        form.addRow(self.enter_key_check)
        return group
