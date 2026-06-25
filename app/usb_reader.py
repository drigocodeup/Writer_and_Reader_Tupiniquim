from __future__ import annotations

import platform
from pathlib import Path


def list_usb_serial_devices() -> list[str]:
    """Return USB serial-like devices exposed by Windows as COM ports."""
    try:
        from serial.tools import list_ports
    except Exception:
        return ["Leitor USB HID/Keyboard"]

    devices: list[str] = []
    for port in list_ports.comports():
        text = f"{port.device} - {port.description}"
        haystack = f"{port.description} {port.hwid}".upper()
        if "USB" in haystack or "VID:" in haystack:
            devices.append(text)
    return devices or ["Leitor USB HID/Keyboard"]


def vendor_dll_status() -> str:
    dll_path = Path(r"d:\TCCPOS\Mestrado\Pesquisa\CFUHFReaderV3.2\CFUHFReaderV3.2\CFHidApi.dll")
    if not dll_path.exists():
        return "CFHidApi.dll nao encontrada. Usando captura USB HID/Keyboard."
    if platform.architecture()[0] != "32bit":
        return "CFHidApi.dll encontrada, mas e 32-bit. Python atual e 64-bit; usando captura USB HID/Keyboard."
    return "CFHidApi.dll encontrada para Python 32-bit. Integracao nativa pode ser ativada com assinaturas do SDK."
