from __future__ import annotations

import re
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QRunnable, QThread, QThreadPool, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.exporters import build_webhook_payload, export_tags_csv, export_webhook_json, post_webhook
from app.chafon_hid import ChafonHIDDevice, find_chafon_hid_paths
from app.models import DeviceInfo, RFIDTag
from app.usb_reader import list_usb_serial_devices, vendor_dll_status
from app.validators import normalize_hex, validate_even_hex


class WorkerSignals(QObject):
    finished = Signal(object)
    error = Signal(str)


class WebhookWorker(QRunnable):
    def __init__(self, url: str, device_info: DeviceInfo, tags: list[RFIDTag]) -> None:
        super().__init__()
        self.url = url
        self.device_info = device_info
        self.tags = tags
        self.signals = WorkerSignals()

    @Slot()
    def run(self) -> None:
        try:
            self.signals.finished.emit(post_webhook(self.url, self.device_info, self.tags))
        except Exception as exc:
            self.signals.error.emit(str(exc))


class SerialReader(QThread):
    tag_received = Signal(str)
    status = Signal(str)

    def __init__(self, port_name: str, baudrate: int = 115200) -> None:
        super().__init__()
        self.port_name = port_name
        self.baudrate = baudrate
        self._running = True

    def stop(self) -> None:
        self._running = False

    def run(self) -> None:
        try:
            import serial
        except Exception as exc:
            self.status.emit(f"PySerial indisponivel: {exc}")
            return

        try:
            with serial.Serial(self.port_name, self.baudrate, timeout=0.2) as ser:
                self.status.emit(f"Lendo USB serial em {self.port_name}")
                buffer = ""
                while self._running:
                    data = ser.read(128)
                    if not data:
                        continue
                    for byte in data:
                        char = chr(byte)
                        if char == "\x02":
                            buffer = ""
                        elif char in ("\x03", "\r", "\n"):
                            if buffer:
                                self.tag_received.emit(buffer)
                                buffer = ""
                        elif char.upper() in "0123456789ABCDEF":
                            buffer += char.upper()
        except Exception as exc:
            self.status.emit(f"Nao foi possivel ler USB serial: {exc}")


class ChafonHIDReader(QThread):
    tag_received = Signal(str)
    status = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._running = True
        self.device = ChafonHIDDevice()

    def stop(self) -> None:
        self._running = False
        self.device.close()

    def run(self) -> None:
        try:
            path = self.device.open()
            self.status.emit(f"Leitor HID aberto: {path}")
            self.device.start_inventory()
            self.status.emit("Comando de inventario enviado.")
            while self._running:
                report = self.device.read_report()
                for epc in parse_epcs_from_report(report):
                    self.tag_received.emit(epc)
        except Exception as exc:
            self.status.emit(f"HID nativo indisponivel: {exc}")
        finally:
            self.device.close()


def parse_epcs_from_report(report: bytes) -> list[str]:
    from app.chafon_hid import parse_epcs

    return parse_epcs(report)


class SimpleReaderWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Gerenciador RFID de Leitor USB")
        self.resize(980, 660)
        self.project_root = Path(__file__).resolve().parents[2]
        self.device_info = DeviceInfo("D3042212226B29", "5.7", "1.1")
        self.tags_by_epc: dict[str, RFIDTag] = {}
        self.row_by_epc: dict[str, int] = {}
        self.last_read_time_by_epc: dict[str, float] = {}
        self.last_tag: RFIDTag | None = None
        self.keyboard_buffer = ""
        self._formatting_epc = False
        self.connected = False
        self.serial_reader: SerialReader | None = None
        self.hid_reader: ChafonHIDReader | None = None
        self.webhook_workers: list[WebhookWorker] = []
        self.thread_pool = QThreadPool.globalInstance()
        self.original_log_path = Path(r"d:\TCCPOS\Mestrado\Pesquisa\CFUHFReaderV3.2\CFUHFReaderV3.2\SystemLog.txt")
        self.original_log_pos = 0
        self.original_log_timer = QTimer(self)
        self.original_log_timer.timeout.connect(self.poll_original_log)

        self._build_ui()
        self._load_icon()
        QApplication.instance().installEventFilter(self)
        self.scan_usb()
        self.log(vendor_dll_status())

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        title = QLabel("Gerenciador RFID de Leitor USB")
        title.setStyleSheet("font-size: 20pt; font-weight: 800; color: #064d7a;")
        root.addWidget(title)

        tabs = QTabWidget()
        read_page = QWidget()
        read_layout = QVBoxLayout(read_page)
        read_layout.setContentsMargins(6, 6, 6, 6)
        read_layout.setSpacing(10)

        controls = QGroupBox("Leitura USB")
        grid = QGridLayout(controls)
        self.device_combo = QComboBox()
        self.scan_button = QPushButton("Procurar USB")
        self.connect_button = QPushButton("Conectar")
        self.start_button = QPushButton("Iniciar leitura")
        self.stop_button = QPushButton("Parar")
        self.clear_button = QPushButton("Limpar")
        self.monitor_original_button = QPushButton("Monitorar software original")
        self.monitor_original_button.setVisible(False)
        self.read_interval_spin = QSpinBox()
        self.read_interval_spin.setRange(0, 5000)
        self.read_interval_spin.setValue(10)
        self.read_interval_spin.setSuffix(" ms")
        self.manual_epc = QLineEdit()
        self.manual_epc.setPlaceholderText("Campo de leitura: clique aqui e aproxime a tag")
        self.status_label = QLabel("Desconectado")
        self.status_label.setStyleSheet("font-weight: 700; color: #8a3b00;")

        grid.addWidget(QLabel("Dispositivo"), 0, 0)
        grid.addWidget(self.device_combo, 0, 1, 1, 3)
        grid.addWidget(self.scan_button, 0, 4)
        grid.addWidget(self.connect_button, 0, 5)
        grid.addWidget(self.start_button, 1, 0)
        grid.addWidget(self.stop_button, 1, 1)
        grid.addWidget(self.clear_button, 1, 2)
        grid.addWidget(self.monitor_original_button, 1, 3)
        grid.addWidget(self.status_label, 1, 4, 1, 2)
        grid.addWidget(QLabel("Intervalo repetida"), 2, 0)
        grid.addWidget(self.read_interval_spin, 2, 1)
        grid.addWidget(QLabel("Entrada da tag"), 3, 0)
        grid.addWidget(self.manual_epc, 3, 1, 1, 5)
        read_layout.addWidget(controls)

        exports = QGroupBox("Exportacao")
        export_layout = QHBoxLayout(exports)
        self.webhook_url = QLineEdit(
            "https://sgimp-uff-production.up.railway.app/api/RFID/webhook/PFN1ADKW01C?Id=3&token=PFN1ADKW01C"
        )
        self.csv_button = QPushButton("Exportar CSV")
        self.webhook_button = QPushButton("Enviar Webhook")
        export_layout.addWidget(QLabel("Link"))
        export_layout.addWidget(self.webhook_url, 1)
        export_layout.addWidget(self.csv_button)
        export_layout.addWidget(self.webhook_button)
        read_layout.addWidget(exports)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Index", "Hora", "EPC", "PC", "Ant.", "RSSI", "Count"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        read_layout.addWidget(self.table, 1)

        tabs.addTab(read_page, "Leitura")
        tabs.addTab(self._build_write_tab(), "Gravacao")
        root.addWidget(tabs, 1)

        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setFixedHeight(110)
        root.addWidget(self.log_box)

        self.scan_button.clicked.connect(self.scan_usb)
        self.connect_button.clicked.connect(self.connect_usb)
        self.start_button.clicked.connect(self.start_reading)
        self.stop_button.clicked.connect(self.stop_reading)
        self.clear_button.clicked.connect(self.clear_tags)
        self.monitor_original_button.clicked.connect(self.toggle_original_monitor)
        self.csv_button.clicked.connect(self.export_csv)
        self.webhook_button.clicked.connect(self.export_webhook)
        self.manual_epc.returnPressed.connect(lambda: self.register_tag(self.manual_epc.text()))

    def _build_write_tab(self) -> QWidget:
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(10)

        epc_group = QGroupBox("EPC")
        epc_grid = QGridLayout(epc_group)
        self.fast_epc_edit = QLineEdit("0011 2233 4455 6677 8899 AABB")
        self.fast_epc_edit.setPlaceholderText("0011 2233 4455 6677 8899 AABB")
        self.fast_write_button = QPushButton("FastEPC")
        self.use_last_button = QPushButton("Usar ultima tag")
        self.increment_check = QCheckBox("Increment")
        self.auto_epc_check = QCheckBox("Auto")

        epc_grid.addWidget(QLabel("FastWriteEPC(Hex)"), 0, 0)
        epc_grid.addWidget(self.fast_epc_edit, 0, 1, 1, 3)
        epc_grid.addWidget(self.fast_write_button, 0, 4)
        epc_grid.addWidget(self.use_last_button, 0, 5)
        epc_grid.addWidget(self.increment_check, 1, 1)
        epc_grid.addWidget(self.auto_epc_check, 1, 2)
        root.addWidget(epc_group)

        ops_group = QGroupBox("Read and write operations")
        form = QFormLayout(ops_group)
        self.memory_region_combo = QComboBox()
        self.memory_region_combo.addItems(["EPC", "TID", "User", "Reserved"])
        self.start_addr_edit = QLineEdit("02")
        self.length_edit = QLineEdit("06")
        self.access_password_edit = QLineEdit("00000000")
        self.write_data_edit = QLineEdit("AABB00112233445566778899")
        self.data_return_edit = QLineEdit()
        self.data_return_edit.setReadOnly(True)
        self.write_button = QPushButton("Write")
        self.read_button = QPushButton("Read")
        self.auto_write_check = QCheckBox("Auto")
        self.auto_lock_pass_check = QCheckBox("AutoLockPass")

        address_row = QHBoxLayout()
        address_row.addWidget(QLabel("StartAdd.(Word/Hex)"))
        address_row.addWidget(self.start_addr_edit)
        address_row.addWidget(QLabel("Length(Word/Hex)"))
        address_row.addWidget(self.length_edit)

        data_row = QHBoxLayout()
        data_row.addWidget(self.write_data_edit, 1)
        data_row.addWidget(self.write_button)
        data_row.addWidget(self.auto_write_check)

        return_row = QHBoxLayout()
        return_row.addWidget(self.data_return_edit, 1)
        return_row.addWidget(self.read_button)

        form.addRow("Region", self.memory_region_combo)
        form.addRow(address_row)
        form.addRow("AccessPassword(Hex)", self.access_password_edit)
        form.addRow("WriteData(Hex)", data_row)
        form.addRow(self.auto_lock_pass_check)
        form.addRow("DataReturn", return_row)
        root.addWidget(ops_group)

        note = QLabel("Gravacao real via USB HID. Mantenha apenas uma tag proxima ao leitor.")
        note.setStyleSheet("color: #315c76;")
        root.addWidget(note)
        root.addStretch()

        self.fast_epc_edit.textEdited.connect(self._format_fast_epc)
        self.fast_write_button.clicked.connect(self.prepare_fast_epc_write)
        self.use_last_button.clicked.connect(self.use_last_tag_for_write)
        self.write_button.clicked.connect(self.prepare_memory_write)
        self.read_button.clicked.connect(self.read_memory_preview)
        return page

    def _format_fast_epc(self, value: str) -> None:
        if self._formatting_epc:
            return
        self._formatting_epc = True
        epc = normalize_hex(value)
        formatted = " ".join(epc[i : i + 4] for i in range(0, len(epc), 4))
        self.fast_epc_edit.setText(formatted)
        self.fast_epc_edit.setCursorPosition(len(formatted))
        self._formatting_epc = False

    def use_last_tag_for_write(self) -> None:
        if not self.last_tag:
            self.warn("Nenhuma tag lida para usar como base.")
            return
        formatted = " ".join(self.last_tag.epc[i : i + 4] for i in range(0, len(self.last_tag.epc), 4))
        self.fast_epc_edit.setText(formatted)
        self.write_data_edit.setText("AABB" + self.last_tag.epc)
        self.log(f"Ultima tag aplicada na gravacao: {self.last_tag.epc}")

    def prepare_fast_epc_write(self) -> None:
        epc = normalize_hex(self.fast_epc_edit.text())
        ok, message = validate_even_hex(epc)
        if not ok:
            self.warn(f"EPC invalido: {message}")
            return
        if len(epc) != 24:
            self.warn("Para FastEPC use EPC de 96 bits com 24 caracteres hexadecimais.")
            return
        password = normalize_hex(self.access_password_edit.text())
        ok, message = validate_even_hex(password)
        if not ok or len(password) != 8:
            self.warn("AccessPassword deve conter 8 caracteres hexadecimais.")
            return

        if not self.confirm_write(f"Gravar EPC {epc} via FastEPC?"):
            return

        device = ChafonHIDDevice()
        try:
            self.stop_reading()
            path = device.open()
            device.start_inventory()
            time.sleep(0.35)
            device.fast_write_epc(epc, password)
            time.sleep(1.0)
            self.log(f"FastEPC enviado para {path}: {epc}")
            self.status_label.setText(f"FastEPC enviado: {epc}")
        except Exception as exc:
            self.warn(f"Falha ao enviar FastEPC: {exc}")
        finally:
            device.close()

    def prepare_memory_write(self) -> None:
        fields = {
            "StartAdd": self.start_addr_edit.text(),
            "Length": self.length_edit.text(),
            "AccessPassword": self.access_password_edit.text(),
            "WriteData": self.write_data_edit.text(),
        }
        for label, value in fields.items():
            ok, message = validate_even_hex(value)
            if not ok:
                self.warn(f"{label} invalido: {message}")
                return

        payload = {
            "region": self.memory_region_combo.currentText(),
            "start": normalize_hex(self.start_addr_edit.text()),
            "length": normalize_hex(self.length_edit.text()),
            "password": normalize_hex(self.access_password_edit.text()),
            "data": normalize_hex(self.write_data_edit.text()),
        }
        if len(payload["password"]) != 8:
            self.warn("AccessPassword deve conter 8 caracteres hexadecimais.")
            return

        region_map = {"Reserved": 0, "EPC": 1, "TID": 2, "User": 3}
        region = region_map[payload["region"]]
        start_word = int(payload["start"], 16)
        length_word = int(payload["length"], 16)
        if len(payload["data"]) != length_word * 4:
            self.warn("WriteData deve ter Length * 4 caracteres hexadecimais.")
            return

        if not self.confirm_write(
            f"Gravar {payload['data']} em {payload['region']} Start={payload['start']} Length={payload['length']}?"
        ):
            return

        device = ChafonHIDDevice()
        try:
            self.stop_reading()
            path = device.open()
            device.start_inventory()
            time.sleep(0.35)
            device.write_memory(region, start_word, length_word, payload["password"], payload["data"])
            time.sleep(1.0)
            self.log(
                "Write enviado para "
                f"{path}: Region={payload['region']} Start={payload['start']} Length={payload['length']} Data={payload['data']}"
            )
            self.status_label.setText("Write enviado")
        except Exception as exc:
            self.warn(f"Falha ao enviar Write: {exc}")
        finally:
            device.close()

    def read_memory_preview(self) -> None:
        data = ""
        if self.last_tag and self.memory_region_combo.currentText() == "EPC":
            data = self.last_tag.epc
        elif self.write_data_edit.text().strip():
            data = normalize_hex(self.write_data_edit.text())
        self.data_return_edit.setText(data)
        self.log(f"Read preview preenchido: {data or 'sem dados'}")

    def confirm_write(self, message: str) -> bool:
        answer = QMessageBox.question(
            self,
            "Confirmar gravacao RFID",
            message + "\n\nA gravacao altera a tag real. Deseja continuar?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        return answer == QMessageBox.Yes

    def _load_icon(self) -> None:
        icon_path = self.project_root / "icons" / "tupiniquimlabel.png"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

    def scan_usb(self) -> None:
        devices = list_usb_serial_devices()
        hid_paths = find_chafon_hid_paths()
        if hid_paths:
            devices.insert(0, "Chafon USB HID VID_1A86 PID_E010")
        self.device_combo.clear()
        self.device_combo.addItems(devices)
        self.log(f"USB encontrado: {', '.join(devices)}")

    def connect_usb(self) -> None:
        self.connected = True
        self.status_label.setText("Conectado - aguardando tag")
        self.status_label.setStyleSheet("font-weight: 700; color: #006b37;")
        self.manual_epc.setFocus()
        if self.device_combo.currentText().startswith("Chafon USB HID"):
            self.start_hid_reader()
        self.log("Conectado. Se o leitor for HID/teclado, a tag sera capturada ao ler.")
        self.start_reading()

    def start_reading(self) -> None:
        if not self.connected:
            self.connect_usb()
            return
        self.manual_epc.setFocus()
        if self.device_combo.currentText().startswith("Chafon USB HID"):
            self.start_hid_reader()
            return

        port = self._selected_com_port()
        if port and self.serial_reader is None:
            self.serial_reader = SerialReader(port)
            self.serial_reader.tag_received.connect(self.register_tag)
            self.serial_reader.status.connect(self.log)
            self.serial_reader.start()
        self.log("Leitura ativa. Leia a tag agora.")

    def start_hid_reader(self) -> None:
        if self.hid_reader is not None:
            return
        self.hid_reader = ChafonHIDReader()
        self.hid_reader.tag_received.connect(self.register_tag)
        self.hid_reader.status.connect(self.log)
        self.hid_reader.finished.connect(lambda: setattr(self, "hid_reader", None))
        self.hid_reader.start()
        self.log("Tentando leitura HID nativa...")

    def stop_reading(self) -> None:
        if self.hid_reader:
            self.hid_reader.stop()
            self.hid_reader.wait(1000)
            self.hid_reader = None
        if self.serial_reader:
            self.serial_reader.stop()
            self.serial_reader.wait(1000)
            self.serial_reader = None
        self.keyboard_buffer = ""
        self.log("Leitura parada.")

    def toggle_original_monitor(self) -> None:
        if self.original_log_timer.isActive():
            self.original_log_timer.stop()
            self.monitor_original_button.setText("Monitorar software original")
            self.log("Monitoramento do software original parado.")
            return

        if not self.original_log_path.exists():
            self.warn(f"SystemLog.txt nao encontrado: {self.original_log_path}")
            return

        self.original_log_pos = self.original_log_path.stat().st_size
        self.original_log_timer.start(800)
        self.monitor_original_button.setText("Parar monitor original")
        self.log("Monitorando SystemLog.txt. Agora faca a leitura no software original.")

    def poll_original_log(self) -> None:
        try:
            size = self.original_log_path.stat().st_size
            if size < self.original_log_pos:
                self.original_log_pos = 0
            if size == self.original_log_pos:
                return

            with self.original_log_path.open("r", encoding="utf-8", errors="ignore") as log_file:
                log_file.seek(self.original_log_pos)
                chunk = log_file.read()
                self.original_log_pos = log_file.tell()

            for epc in re.findall(r"\b[0-9A-Fa-f]{8,64}\b", chunk):
                self.register_tag(epc)
        except Exception as exc:
            self.log(f"Erro ao monitorar SystemLog.txt: {exc}")

    def _selected_com_port(self) -> str | None:
        text = self.device_combo.currentText()
        match = re.match(r"^(COM\d+)\b", text, re.IGNORECASE)
        return match.group(1) if match else None

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.KeyPress and self.connected:
            if QApplication.focusWidget() is self.manual_epc:
                return super().eventFilter(watched, event)
            text = event.text()
            key = event.key()
            if text == "\x02":
                self.keyboard_buffer = ""
            elif text == "\x03" or key in (Qt.Key_Return, Qt.Key_Enter):
                if self.keyboard_buffer:
                    self.register_tag(self.keyboard_buffer)
                    self.keyboard_buffer = ""
            elif text and text.upper() in "0123456789ABCDEF":
                self.keyboard_buffer += text.upper()
        return super().eventFilter(watched, event)

    def register_tag(self, value: str) -> None:
        epc = normalize_hex(value)
        self.manual_epc.clear()
        ok, message = validate_even_hex(epc)
        if not ok or len(epc) < 8:
            self.log(f"Entrada ignorada: {message or 'EPC muito curto'}")
            self.manual_epc.setFocus()
            return
        now_monotonic = time.monotonic()
        interval_seconds = self.read_interval_spin.value() / 1000
        last_read_time = self.last_read_time_by_epc.get(epc)
        if last_read_time is not None and now_monotonic - last_read_time < interval_seconds:
            self.manual_epc.setFocus()
            return
        self.last_read_time_by_epc[epc] = now_monotonic

        tag = RFIDTag(
            index=len(self.tags_by_epc) + 1,
            time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            epc=epc,
            pc="3000",
            antenna="USB",
            rssi="N/A",
            count=1,
        )
        existing = self.tags_by_epc.get(epc)
        if existing:
            existing.count += 1
            existing.time = tag.time
            tag = existing
        else:
            self.tags_by_epc[epc] = tag
            self.row_by_epc[epc] = len(self.row_by_epc)

        self.last_tag = tag
        self._upsert_row(self.row_by_epc[epc], tag)
        self.status_label.setText(f"Ultima tag: {epc}")
        self.log(f"Tag lida: {epc}")
        self.manual_epc.setFocus()

    def _upsert_row(self, row: int, tag: RFIDTag) -> None:
        if row >= self.table.rowCount():
            self.table.insertRow(row)
        values = [tag.index, tag.time, tag.epc, tag.pc, tag.antenna, tag.rssi, tag.count]
        for column, value in enumerate(values):
            self.table.setItem(row, column, QTableWidgetItem(str(value)))
        self.table.scrollToBottom()

    def clear_tags(self) -> None:
        self.tags_by_epc.clear()
        self.row_by_epc.clear()
        self.last_read_time_by_epc.clear()
        self.last_tag = None
        self.table.setRowCount(0)
        self.log("Tabela limpa.")

    def export_csv(self) -> None:
        if not self.tags_by_epc:
            self.warn("Nao ha tags para exportar.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Exportar CSV", "tags_rfid.csv", "CSV (*.csv)")
        if path:
            export_tags_csv(path, self.tags_by_epc.values())
            self.log(f"CSV exportado: {path}")

    def export_webhook(self) -> None:
        if not self.tags_by_epc:
            self.warn("Nao ha tags para enviar.")
            return
        tags = list(self.tags_by_epc.values())
        url = self.webhook_url.text().strip()
        payload = build_webhook_payload(self.device_info, tags, url)
        json_path = self.project_root / "exports" / "ultimo_webhook.json"
        try:
            export_webhook_json(json_path, payload)
            self.log(f"JSON do webhook salvo: {json_path}")
        except Exception as exc:
            self.warn(f"Nao foi possivel salvar o JSON do webhook: {exc}")
            return

        worker = WebhookWorker(url, self.device_info, tags)
        self.webhook_workers.append(worker)
        worker.signals.finished.connect(lambda _result, item=worker: self._forget_webhook_worker(item))
        worker.signals.error.connect(lambda _error, item=worker: self._forget_webhook_worker(item))
        worker.signals.finished.connect(self.handle_webhook_success)
        worker.signals.error.connect(lambda error: self.warn(f"Erro no webhook: {error}"))
        self.thread_pool.start(worker)
        self.log("Enviando webhook...")

    def _forget_webhook_worker(self, worker: WebhookWorker) -> None:
        if worker in self.webhook_workers:
            self.webhook_workers.remove(worker)

    def handle_webhook_success(self, result: object) -> None:
        if self._is_error_webhook_result(result):
            self.warn(f"Erro no webhook: {self._webhook_error_message(result)}")
            return

        self.log(f"Webhook enviado: {result}")
        if not self._is_success_webhook_result(result):
            return

        answer = QMessageBox.question(
            self,
            "Webhook enviado",
            "Dados enviados com sucesso. Deseja limpar a lista de dados?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if answer == QMessageBox.Yes:
            self.clear_tags()

    def _is_success_webhook_result(self, result: object) -> bool:
        if not isinstance(result, dict):
            return False
        if self._is_error_webhook_result(result):
            return False
        status = str(result.get("status", "")).strip().lower()
        retorno = str(result.get("RETORNO", result.get("retorno", ""))).strip().lower()
        return status == "sucesso" or retorno == "sucesso"

    def _is_error_webhook_result(self, result: object) -> bool:
        if not isinstance(result, dict):
            return False
        for item in result.get("resultados", []) or []:
            if isinstance(item, dict) and str(item.get("status", "")).strip().lower() == "erro":
                return True
            nested = item.get("resultado") if isinstance(item, dict) else None
            if isinstance(nested, dict) and nested.get("sucesso") is False:
                return True
        status = str(result.get("status", "")).strip().lower()
        retorno = str(result.get("RETORNO", result.get("retorno", ""))).strip().lower()
        if status == "sucesso" or retorno == "sucesso":
            return False
        if result.get("_http_error"):
            return True
        return False

    def _webhook_error_message(self, result: object) -> str:
        if not isinstance(result, dict):
            return str(result)
        messages: list[str] = []
        for item in result.get("resultados", []) or []:
            if not isinstance(item, dict):
                continue
            if item.get("mensagem"):
                messages.append(str(item["mensagem"]))
            nested = item.get("resultado")
            if isinstance(nested, dict) and nested.get("mensagem"):
                messages.append(str(nested["mensagem"]))
        if messages:
            return " | ".join(messages)
        return str(result)

    def log(self, message: str) -> None:
        self.log_box.append(f"{datetime.now().strftime('%H:%M:%S')} - {message}")

    def warn(self, message: str) -> None:
        self.log(message)
        QMessageBox.warning(self, "Gerenciador RFID", message)

    def closeEvent(self, event) -> None:
        self.stop_reading()
        super().closeEvent(event)
