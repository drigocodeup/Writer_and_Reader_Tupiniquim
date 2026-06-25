from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.validators import format_epc_groups


class KillConfirmDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Confirmar Kill Tag")
        root = QVBoxLayout(self)
        root.addWidget(QLabel("Esta operacao e irreversivel. Digite KILL para confirmar."))
        self.confirm_edit = QLineEdit()
        root.addWidget(self.confirm_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def confirmed(self) -> bool:
        return self.confirm_edit.text().strip() == "KILL"


class WriteTab(QWidget):
    fast_write_requested = Signal(str)
    use_last_requested = Signal()
    memory_write_requested = Signal(dict)
    memory_read_requested = Signal(dict)
    apply_lock_requested = Signal(dict)
    kill_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._formatting = False
        self._build_ui()
        self.set_write_enabled(False)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(10)

        epc_group = QGroupBox("EPC")
        epc_form = QFormLayout(epc_group)
        self.new_epc_edit = QLineEdit()
        self.new_epc_edit.setPlaceholderText("0011 2233 4455 6677 8899 AABB")
        self.fast_write_button = QPushButton("Fast Write EPC")
        self.increment_check = QCheckBox("Increment")
        self.auto_epc_check = QCheckBox("Auto")
        self.use_last_button = QPushButton("Usar Ultima Tag como Base")
        epc_actions = QHBoxLayout()
        epc_actions.addWidget(self.fast_write_button)
        epc_actions.addWidget(self.increment_check)
        epc_actions.addWidget(self.auto_epc_check)
        epc_actions.addWidget(self.use_last_button)
        epc_form.addRow("Novo EPC em hexadecimal", self.new_epc_edit)
        epc_form.addRow(epc_actions)
        root.addWidget(epc_group)

        ops_group = QGroupBox("Read and write operations")
        ops_form = QFormLayout(ops_group)
        self.memory_bank_combo = QComboBox()
        self.memory_bank_combo.addItems(["EPC", "TID", "User", "Reserved"])
        self.start_address_edit = QLineEdit("02")
        self.length_edit = QLineEdit("06")
        self.access_password_edit = QLineEdit("00000000")
        self.write_data_edit = QLineEdit()
        self.data_return_edit = QLineEdit()
        self.read_button = QPushButton("Read")
        self.write_button = QPushButton("Write")
        self.auto_ops_check = QCheckBox("Auto")
        op_actions = QHBoxLayout()
        op_actions.addWidget(self.write_button)
        op_actions.addWidget(self.read_button)
        op_actions.addWidget(self.auto_ops_check)
        ops_form.addRow("Banco de Memoria", self.memory_bank_combo)
        ops_form.addRow("Start Address Word/Hex", self.start_address_edit)
        ops_form.addRow("Length Word/Hex", self.length_edit)
        ops_form.addRow("Access Password Hex", self.access_password_edit)
        ops_form.addRow("Write Data Hex", self.write_data_edit)
        ops_form.addRow("Data Return", self.data_return_edit)
        ops_form.addRow(op_actions)
        root.addWidget(ops_group)

        protection_group = QGroupBox("Protecao")
        protection_form = QFormLayout(protection_group)
        self.protection_access_password = QLineEdit("00000000")
        self.kill_password = QLineEdit("00000000")
        self.lock_level_combo = QComboBox()
        self.lock_level_combo.addItems(["Sem bloqueio", "Somente leitura", "Escrita com senha", "Permanente"])
        self.apply_lock_button = QPushButton("Aplicar Bloqueio")
        self.kill_button = QPushButton("Kill Tag")
        protection_actions = QHBoxLayout()
        protection_actions.addWidget(self.apply_lock_button)
        protection_actions.addWidget(self.kill_button)
        protection_form.addRow("Access Password", self.protection_access_password)
        protection_form.addRow("Kill Password", self.kill_password)
        protection_form.addRow("Nivel de Bloqueio", self.lock_level_combo)
        protection_form.addRow(protection_actions)
        root.addWidget(protection_group)
        root.addStretch()

        self.new_epc_edit.textEdited.connect(self._format_epc)
        self.fast_write_button.clicked.connect(lambda: self.fast_write_requested.emit(self.new_epc_edit.text()))
        self.use_last_button.clicked.connect(self.use_last_requested.emit)
        self.write_button.clicked.connect(lambda: self.memory_write_requested.emit(self._operation_payload()))
        self.read_button.clicked.connect(lambda: self.memory_read_requested.emit(self._operation_payload()))
        self.apply_lock_button.clicked.connect(lambda: self.apply_lock_requested.emit(self._protection_payload()))
        self.kill_button.clicked.connect(self.kill_requested.emit)

    def _format_epc(self, value: str) -> None:
        if self._formatting:
            return
        self._formatting = True
        formatted = format_epc_groups(value)
        self.new_epc_edit.setText(formatted)
        self.new_epc_edit.setCursorPosition(len(formatted))
        self._formatting = False

    def _operation_payload(self) -> dict:
        return {
            "bank": self.memory_bank_combo.currentText(),
            "start_address": self.start_address_edit.text(),
            "length": self.length_edit.text(),
            "access_password": self.access_password_edit.text(),
            "write_data": self.write_data_edit.text(),
        }

    def _protection_payload(self) -> dict:
        return {
            "access_password": self.protection_access_password.text(),
            "kill_password": self.kill_password.text(),
            "lock_level": self.lock_level_combo.currentText(),
        }

    def set_write_enabled(self, enabled: bool) -> None:
        for button in (
            self.fast_write_button,
            self.use_last_button,
            self.write_button,
            self.read_button,
            self.apply_lock_button,
            self.kill_button,
        ):
            button.setEnabled(enabled)

    def set_epc(self, epc: str) -> None:
        self.new_epc_edit.setText(format_epc_groups(epc))

    def set_data_return(self, data: str) -> None:
        self.data_return_edit.setText(data)
