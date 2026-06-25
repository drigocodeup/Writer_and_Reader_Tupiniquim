from __future__ import annotations

import ctypes
import re
import time
from ctypes import wintypes


VID = "1a86"
PID = "e010"

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
FILE_ATTRIBUTE_NORMAL = 0x00000080
INVALID_HANDLE_VALUE = wintypes.HANDLE(-1).value

DIGCF_PRESENT = 0x00000002
DIGCF_DEVICEINTERFACE = 0x00000010


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", wintypes.DWORD),
        ("Reserved", ctypes.c_void_p),
    ]


class SP_DEVICE_INTERFACE_DETAIL_DATA_A(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("DevicePath", ctypes.c_char * 1024),
    ]


hid = ctypes.WinDLL("hid")
setupapi = ctypes.WinDLL("setupapi")
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
hid.HidD_SetOutputReport.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.ULONG]
hid.HidD_SetOutputReport.restype = wintypes.BOOL
setupapi.SetupDiGetClassDevsA.argtypes = [ctypes.POINTER(GUID), ctypes.c_char_p, wintypes.HWND, wintypes.DWORD]
setupapi.SetupDiGetClassDevsA.restype = ctypes.c_void_p
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.POINTER(GUID),
    wintypes.DWORD,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
]
setupapi.SetupDiEnumDeviceInterfaces.restype = wintypes.BOOL
setupapi.SetupDiGetDeviceInterfaceDetailA.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.c_void_p,
]
setupapi.SetupDiGetDeviceInterfaceDetailA.restype = wintypes.BOOL
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]

kernel32.CreateFileA.argtypes = [
    ctypes.c_char_p,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.HANDLE,
]
kernel32.CreateFileA.restype = wintypes.HANDLE
kernel32.ReadFile.argtypes = [
    wintypes.HANDLE,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.c_void_p,
]
kernel32.ReadFile.restype = wintypes.BOOL
kernel32.WriteFile.argtypes = [
    wintypes.HANDLE,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.c_void_p,
]
kernel32.WriteFile.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


def find_chafon_hid_paths() -> list[str]:
    guid = GUID()
    hid.HidD_GetHidGuid(ctypes.byref(guid))
    info_set = setupapi.SetupDiGetClassDevsA(ctypes.byref(guid), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE)
    if not info_set:
        return []

    paths: list[str] = []
    try:
        index = 0
        while True:
            interface_data = SP_DEVICE_INTERFACE_DATA()
            interface_data.cbSize = ctypes.sizeof(SP_DEVICE_INTERFACE_DATA)
            if not setupapi.SetupDiEnumDeviceInterfaces(info_set, None, ctypes.byref(guid), index, ctypes.byref(interface_data)):
                break

            required = wintypes.DWORD()
            setupapi.SetupDiGetDeviceInterfaceDetailA(
                info_set, ctypes.byref(interface_data), None, 0, ctypes.byref(required), None
            )
            detail = SP_DEVICE_INTERFACE_DETAIL_DATA_A()
            detail.cbSize = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 5
            if setupapi.SetupDiGetDeviceInterfaceDetailA(
                info_set,
                ctypes.byref(interface_data),
                ctypes.byref(detail),
                ctypes.sizeof(detail),
                ctypes.byref(required),
                None,
            ):
                path = detail.DevicePath.decode("ascii", errors="ignore")
                lower = path.lower()
                if f"vid_{VID}" in lower and f"pid_{PID}" in lower:
                    paths.append(path)
            index += 1
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(info_set)

    def path_priority(path: str) -> tuple[int, str]:
        lower = path.lower()
        if "mi_00" in lower and "\\kbd" not in lower:
            return (0, path)
        if "\\kbd" not in lower:
            return (1, path)
        return (2, path)

    return sorted(paths, key=path_priority)


def parse_epcs(report: bytes) -> list[str]:
    report_hex = report.hex()
    epcs: list[str] = []
    for match in re.finditer(r"0f0101([0-9a-f]{24})", report_hex):
        epc = match.group(1).upper()
        if epc not in epcs:
            epcs.append(epc)
    return epcs


def _checksum(command_without_size_and_checksum: bytes) -> int:
    return (-sum(command_without_size_and_checksum)) & 0xFF


def build_command(opcode: int, params: bytes) -> bytes:
    inner_len = 1 + 1 + len(params) + 1
    body = b"\x53\x57" + inner_len.to_bytes(2, "big") + b"\xFF" + bytes([opcode]) + params
    body += bytes([_checksum(body)])
    return bytes([len(body)]) + body


def build_fast_epc_command(epc_hex: str, password_hex: str = "00000000") -> bytes:
    epc = bytes.fromhex(epc_hex)
    password = bytes.fromhex(password_hex)
    if len(epc) != 12:
        raise ValueError("FastEPC exige EPC de 96 bits (12 bytes / 24 hex).")
    if len(password) != 4:
        raise ValueError("Access Password deve ter 4 bytes / 8 hex.")
    return build_command(0x04, bytes([len(epc) // 2]) + password + epc)


def build_write_memory_command(
    region: int,
    start_word: int,
    length_word: int,
    access_password_hex: str,
    data_hex: str,
) -> bytes:
    password = bytes.fromhex(access_password_hex)
    data = bytes.fromhex(data_hex)
    if len(password) != 4:
        raise ValueError("Access Password deve ter 4 bytes / 8 hex.")
    if len(data) != length_word * 2:
        raise ValueError("WriteData deve ter Length * 2 bytes.")
    params = bytes([region, start_word, length_word]) + password + data
    return build_command(0x03, params)


class ChafonHIDDevice:
    def __init__(self) -> None:
        self.handle: int | None = None

    def open(self) -> str:
        paths = find_chafon_hid_paths()
        if not paths:
            raise RuntimeError("Leitor HID VID_1A86 PID_E010 nao encontrado.")

        last_error = None
        for path in paths:
            handle = kernel32.CreateFileA(
                path.encode("ascii"),
                GENERIC_READ | GENERIC_WRITE,
                FILE_SHARE_READ | FILE_SHARE_WRITE,
                None,
                OPEN_EXISTING,
                FILE_ATTRIBUTE_NORMAL,
                None,
            )
            if handle and handle != INVALID_HANDLE_VALUE:
                self.handle = int(handle)
                return path
            last_error = ctypes.get_last_error()
        raise RuntimeError(f"Nao foi possivel abrir o leitor HID. Erro Windows: {last_error}")

    def close(self) -> None:
        if self.handle:
            kernel32.CloseHandle(self.handle)
            self.handle = None

    def write_report(self, payload: bytes) -> None:
        if not self.handle:
            raise RuntimeError("Leitor HID nao esta aberto.")

        # USBPcap captures the report payload as 64 bytes. Windows HID APIs expect
        # an extra report-id byte at the beginning; for this reader it is 0x00.
        data = b"\x00" + payload[:64].ljust(64, b"\x00")
        written = wintypes.DWORD()
        write_buffer = ctypes.create_string_buffer(data, len(data))
        if kernel32.WriteFile(self.handle, write_buffer, len(data), ctypes.byref(written), None):
            if written.value == len(data):
                return
            raise RuntimeError(f"Comando HID incompleto: {written.value}/{len(data)} bytes enviados.")

        write_error = ctypes.get_last_error()
        output_report = ctypes.create_string_buffer(data, len(data))
        if not hid.HidD_SetOutputReport(self.handle, output_report, len(data)):
            set_report_error = ctypes.get_last_error()
            raise RuntimeError(
                "Falha ao enviar comando HID. "
                f"WriteFile={write_error}; HidD_SetOutputReport={set_report_error}"
            )

    def read_report(self) -> bytes:
        if not self.handle:
            raise RuntimeError("Leitor HID nao esta aberto.")
        buffer = ctypes.create_string_buffer(65)
        read = wintypes.DWORD()
        ok = kernel32.ReadFile(self.handle, buffer, 65, ctypes.byref(read), None)
        if not ok:
            raise RuntimeError(f"Falha ao ler HID. Erro Windows: {ctypes.get_last_error()}")
        data = bytes(buffer.raw[: read.value])
        if len(data) == 65:
            return data[1:]
        return data

    def start_inventory(self) -> None:
        # Commands captured from Reader software 3.2 for VID_1A86/PID_E010.
        # UI log shows the command without the HID payload length:
        # Send: 53 57 00 03 FF 20 34
        # USBPcap shows the 64-byte HID report beginning with length 07:
        # 07 53 57 00 03 FF 20 34 ...
        self.write_report(bytes.fromhex("0753570003ff1044"))
        time.sleep(0.03)
        self.write_report(bytes.fromhex("0753570003ff2034"))

    def fast_write_epc(self, epc_hex: str, password_hex: str = "00000000") -> None:
        self.write_report(build_fast_epc_command(epc_hex, password_hex))

    def write_memory(
        self,
        region: int,
        start_word: int,
        length_word: int,
        access_password_hex: str,
        data_hex: str,
    ) -> None:
        self.write_report(build_write_memory_command(region, start_word, length_word, access_password_hex, data_hex))
