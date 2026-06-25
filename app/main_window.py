from __future__ import annotations

from pathlib import Path
from datetime import datetime

from PySide6.QtCore import QObject, QEvent, QRunnable, QThreadPool, QTimer, Qt, Signal, Slot
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QFileDialog, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QTabWidget, QVBoxLayout, QWidget

from app.exporters import export_log_csv, export_tags_csv, post_webhook
from app.logger import AppLogger
from app.models import DeviceInfo, RFIDTag
from app.simulator import RFIDSimulator
from app.usb_reader import list_usb_serial_devices, vendor_dll_status
from app.validators import normalize_hex, validate_epc, validate_even_hex
from app.widgets.config_tab import ConfigTab
from app.widgets.connection_panel import ConnectionPanel
from app.widgets.log_tab import LogTab
from app.widgets.read_tab import BrandHeader, ReadTab
from app.widgets.write_tab import KillConfirmDialog, WriteTab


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
            result = post_webhook(self.url, self.device_info, self.tags)
            self.signals.finished.emit(result)
        except Exception as exc:  # Network errors must reach UI/log without freezing the app.
            self.signals.error.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("RFID Desk Reader Manager")
        self.resize(1180, 760)

        self.project_root = Path(__file__).resolve().parents[1]
        self.simulator = RFIDSimulator()
        self.logger = AppLogger()
        self.thread_pool = QThreadPool.globalInstance()
        self.read_timer = QTimer(self)
        self.tags_by_epc: dict[str, RFIDTag] = {}
        self.row_by_epc: dict[str, int] = {}
        self.last_tag: RFIDTag | None = None
        self.device_info = DeviceInfo()
        self.keyboard_buffer = ""

        self._build_ui()
        self.read_timer.timeout.connect(self.read_tab_focus_usb_input)
        self._wire_signals()
        self._load_window_icon()
        QApplication.instance().installEventFilter(self)
        self.logger.log("RFID Desk Reader Manager iniciado")
        self.logger.log(vendor_dll_status())

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(8)

        self.connection_panel = ConnectionPanel()
        root.addWidget(self.connection_panel)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        logo_path = str(self.project_root / "icons" / "tupiniquimlabel.png")
        content_layout.addWidget(BrandHeader(logo_path))

        self.tabs = QTabWidget()
        self.read_tab = ReadTab()
        self.write_tab = WriteTab()
        self.config_tab = ConfigTab()
        self.log_tab = LogTab()
        self.tabs.addTab(self.read_tab, "Leitura")
        self.tabs.addTab(self.write_tab, "Gravacao")
        self.tabs.addTab(self.config_tab, "Configuracoes")
        self.tabs.addTab(self.log_tab, "Log")
        content_layout.addWidget(self.tabs, 1)

        footer = QLabel("M-ID10S desktop RFID reader | Conexao USB HID/Keyboard ou USB serial")
        footer.setStyleSheet("color: #315c76; padding: 2px 4px;")
        content_layout.addWidget(footer)
        root.addWidget(content, 1)

    def _wire_signals(self) -> None:
        self.logger.logged.connect(self.log_tab.add_row)
        self.connection_panel.connect_requested.connect(self._connect_device)
        self.connection_panel.disconnect_requested.connect(self._disconnect_device)
        self.connection_panel.scan_usb_requested.connect(self._scan_usb_devices)

        self.read_tab.single_read_requested.connect(self._wait_for_usb_tag)
        self.read_tab.continuous_read_requested.connect(self._start_continuous_read)
        self.read_tab.stop_requested.connect(self._stop_continuous_read)
        self.read_tab.clear_requested.connect(self._clear_tags)
        self.read_tab.export_csv_requested.connect(self._export_tags_csv)
        self.read_tab.webhook_requested.connect(self._export_webhook)
        self.read_tab.usb_epc_received.connect(self._register_usb_epc)

        self.write_tab.fast_write_requested.connect(self._fast_write_epc)
        self.write_tab.use_last_requested.connect(self._use_last_tag)
        self.write_tab.memory_write_requested.connect(self._memory_write)
        self.write_tab.memory_read_requested.connect(self._memory_read)
        self.write_tab.apply_lock_requested.connect(self._apply_lock)
        self.write_tab.kill_requested.connect(self._kill_tag)

        self.log_tab.clear_requested.connect(self._clear_log)
        self.log_tab.export_requested.connect(self._export_log)

    def _load_window_icon(self) -> None:
        icon_path = self.project_root / "icons" / "tupiniquimlabel.png"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

    def _connect_device(self, device_name: str) -> None:
        self.device_info = self.simulator.connect("USB")
        self.connection_panel.set_connected(True, self.device_info)
        self.read_tab.set_read_enabled(True)
        self.write_tab.set_write_enabled(True)
        self.logger.log(f"Open USB successfully: {device_name}")
        self.logger.log("Captura USB HID ativa: leia a tag com a janela aberta.")
        self.read_tab.focus_usb_input()

    def _disconnect_device(self) -> None:
        self._stop_continuous_read()
        self.simulator.disconnect()
        self.device_info = DeviceInfo()
        self.connection_panel.set_connected(False, self.device_info)
        self.read_tab.set_read_enabled(False)
        self.write_tab.set_write_enabled(False)
        self.keyboard_buffer = ""
        self.logger.log("Dispositivo desconectado")

    def _scan_usb_devices(self) -> None:
        devices = list_usb_serial_devices()
        self.connection_panel.set_usb_devices(devices)
        self.logger.log(f"Scan USB executado: {', '.join(devices)}")

    def _start_continuous_read(self, interval_ms: int) -> None:
        if not self.simulator.connected:
            self._warn("Conecte o leitor antes de iniciar a leitura.")
            return
        self.read_timer.start(interval_ms)
        self.read_tab.focus_usb_input()
        self.logger.log("Leitura continua USB iniciada. Aguarde o leitor enviar o EPC.")

    def _stop_continuous_read(self) -> None:
        if self.read_timer.isActive():
            self.read_timer.stop()
            self.logger.log("Leitura continua parada")

    def read_tab_focus_usb_input(self) -> None:
        self.read_tab.focus_usb_input()

    def _wait_for_usb_tag(self) -> None:
        if not self.simulator.connected:
            self._warn("Conecte o leitor antes de ler tags.")
            return
        self.keyboard_buffer = ""
        self.read_tab.focus_usb_input()
        self.logger.log("Aguardando tag real do leitor USB. A captura aceita STX/ETX/Enter.")

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.KeyPress and self.simulator.connected:
            if QApplication.focusWidget() is self.read_tab.usb_epc_edit:
                return super().eventFilter(watched, event)
            text = event.text()
            key = event.key()

            if text == "\x02":
                self.keyboard_buffer = ""
                return False
            if text == "\x03" or key in (Qt.Key_Return, Qt.Key_Enter):
                self._flush_keyboard_buffer()
                return False
            if text and text.upper() in "0123456789ABCDEF":
                self.keyboard_buffer += text.upper()
                if len(self.keyboard_buffer) > 128:
                    self.keyboard_buffer = self.keyboard_buffer[-128:]
        return super().eventFilter(watched, event)

    def _flush_keyboard_buffer(self) -> None:
        epc = self.keyboard_buffer.strip()
        self.keyboard_buffer = ""
        if len(epc) >= 8:
            self._register_usb_epc(epc)

    def _register_usb_epc(self, epc_text: str) -> None:
        if not self.simulator.connected:
            self._warn("Conecte o leitor USB antes de registrar tags.")
            return
        ok, message = validate_even_hex(epc_text)
        if not ok:
            self._warn(f"EPC USB invalido: {message}")
            return

        tag = RFIDTag(
            index=len(self.tags_by_epc) + 1,
            time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            epc=normalize_hex(epc_text),
            pc="3000",
            antenna="USB",
            rssi="N/A",
            count=1,
        )
        existing = self.tags_by_epc.get(tag.epc)
        if existing:
            existing.count += 1
            existing.time = tag.time
            existing.rssi = tag.rssi
            tag = existing
        else:
            tag.index = len(self.tags_by_epc) + 1
            self.tags_by_epc[tag.epc] = tag
            self.row_by_epc[tag.epc] = len(self.row_by_epc)

        self.last_tag = tag
        self.read_tab.update_last_tag(tag)
        self.read_tab.upsert_tag_row(self.row_by_epc[tag.epc], tag)
        self.read_tab.set_tag_count(len(self.tags_by_epc))
        self.logger.log(f"Tag USB lida: EPC={tag.epc}")
        self.read_tab.focus_usb_input()

    def _clear_tags(self) -> None:
        self.tags_by_epc.clear()
        self.row_by_epc.clear()
        self.last_tag = None
        self.read_tab.clear()
        self.logger.log("Tabela de tags limpa")

    def _export_tags_csv(self) -> None:
        if not self.tags_by_epc:
            self._warn("Nao ha tags para exportar.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Exportar tags CSV", "tags_rfid.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            export_tags_csv(path, self.tags_by_epc.values())
            self.logger.log(f"CSV exportado: {path}")
        except Exception as exc:
            self._error(f"Erro ao exportar CSV: {exc}")

    def _export_webhook(self, url: str) -> None:
        if not url:
            self._warn("Informe a URL do webhook.")
            return
        if not self.tags_by_epc:
            self._warn("Nao ha tags para enviar ao webhook.")
            return
        worker = WebhookWorker(url, self.device_info, list(self.tags_by_epc.values()))
        worker.signals.finished.connect(self._webhook_success)
        worker.signals.error.connect(self._webhook_error)
        self.read_tab.set_busy_exporting(True)
        self.logger.log(f"Enviando webhook: {url}")
        self.thread_pool.start(worker)

    def _webhook_success(self, result: object) -> None:
        self.read_tab.set_busy_exporting(False)
        self.logger.log(f"Webhook enviado com sucesso: {result}")

    def _webhook_error(self, error: str) -> None:
        self.read_tab.set_busy_exporting(False)
        self._error(f"Erro ao enviar webhook: {error}")

    def _fast_write_epc(self, epc_text: str) -> None:
        ok, message = validate_epc(epc_text)
        if not ok:
            self._warn(message)
            return
        epc = normalize_hex(epc_text)
        self.write_tab.set_epc(epc)
        self.logger.log("Write EPC successfully")

    def _use_last_tag(self) -> None:
        if not self.last_tag:
            self._warn("Nenhuma tag lida para usar como base.")
            return
        self.write_tab.set_epc(self.last_tag.epc)
        self.logger.log("Ultima tag aplicada como base de EPC")

    def _memory_write(self, payload: dict) -> None:
        for label, key in (
            ("Start Address", "start_address"),
            ("Length", "length"),
            ("Access Password", "access_password"),
            ("Write Data", "write_data"),
        ):
            ok, message = validate_even_hex(payload[key], allow_empty=(key == "write_data"))
            if not ok:
                self._warn(f"{label}: {message}")
                return
        self.logger.log("Write EPC successfully")

    def _memory_read(self, payload: dict) -> None:
        epc = self.last_tag.epc if self.last_tag else normalize_hex(self.write_tab.new_epc_edit.text())
        if not epc:
            self._warn("Nenhuma tag ou EPC digitado para leitura simulada.")
            return
        self.write_tab.set_data_return(epc)
        self.logger.log(f"Read {payload['bank']} successfully")

    def _apply_lock(self, payload: dict) -> None:
        for label, key in (("Access Password", "access_password"), ("Kill Password", "kill_password")):
            ok, message = validate_even_hex(payload[key])
            if not ok:
                self._warn(f"{label}: {message}")
                return
        self.logger.log(f"Bloqueio aplicado: {payload['lock_level']}")

    def _kill_tag(self) -> None:
        dialog = KillConfirmDialog(self)
        if dialog.exec() != KillConfirmDialog.Accepted:
            self.logger.log("Kill Tag cancelado")
            return
        if not dialog.confirmed():
            self._warn("Confirmacao invalida. Digite KILL para confirmar.")
            self.logger.log("Kill Tag recusado por confirmacao invalida")
            return
        self.logger.log("Kill Tag executado em simulacao")

    def _clear_log(self) -> None:
        self.logger.clear()
        self.log_tab.clear()
        self.logger.log("Log limpo")

    def _export_log(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Exportar log", "log_rfid.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            export_log_csv(path, self.logger.rows)
            self.logger.log(f"Log exportado: {path}")
        except Exception as exc:
            self._error(f"Erro ao exportar log: {exc}")

    def _warn(self, message: str) -> None:
        self.logger.log(message)
        QMessageBox.warning(self, "RFID Desk Reader Manager", message)

    def _error(self, message: str) -> None:
        self.logger.log(message)
        QMessageBox.critical(self, "RFID Desk Reader Manager", message)
