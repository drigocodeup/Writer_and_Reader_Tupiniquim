from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(slots=True)
class RFIDTag:
    index: int
    time: str
    epc: str
    pc: str
    antenna: str
    rssi: int | str
    count: int = 1

    def to_csv_row(self) -> dict[str, str | int]:
        return {
            "index": self.index,
            "time": self.time,
            "epc": self.epc,
            "pc": self.pc,
            "antenna": self.antenna,
            "rssi": self.rssi,
            "count": self.count,
        }

    def to_webhook_dict(self) -> dict[str, str | int]:
        data = asdict(self)
        data.pop("index", None)
        data["tag_id"] = self.epc
        data["etiqueta"] = self.epc
        data["epc_hex_app"] = self.epc
        data["data_hora"] = self.time
        return data

    def to_viaonda_item(self) -> dict[str, str | int]:
        return {
            "tag_id": self.epc,
            "epc": self.epc,
            "etiqueta": self.epc,
            "epc_hex_app": self.epc,
            "codigo_produto_app": "",
            "serie_produto_app": "",
            "tipo_epc_app": "",
            "descricao": "",
            "data_hora": self.time,
            "legenda": "CONFERIDO",
            "pc": self.pc,
            "antenna": self.antenna,
            "rssi": self.rssi,
            "count": self.count,
        }


@dataclass(slots=True)
class DeviceInfo:
    device_sn: str = ""
    firmware: str = ""
    hardware: str = ""
