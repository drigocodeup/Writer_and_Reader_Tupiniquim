from __future__ import annotations

import random
from datetime import datetime

from app.models import DeviceInfo, RFIDTag


class RFIDSimulator:
    """Simulation boundary for future USB/Serial/TCP implementations."""

    def __init__(self) -> None:
        self.connected = False
        self.device_info = DeviceInfo()
        self._samples = [
            "300833B2DDD9014000000001",
            "300833B2DDD9014000000002",
            "E20034120123456789ABCDEF",
            "00112233445566778899AABB",
        ]

    def connect(self, mode: str) -> DeviceInfo:
        self.connected = True
        self.device_info = DeviceInfo(
            device_sn="D3042212226B29",
            firmware="5.7",
            hardware="1.1",
        )
        return self.device_info

    def disconnect(self) -> None:
        self.connected = False
        self.device_info = DeviceInfo()

    def read_tag(self, index: int) -> RFIDTag:
        if random.random() < 0.35:
            epc = random.choice(self._samples)
        else:
            epc = "".join(random.choices("0123456789ABCDEF", k=24))

        return RFIDTag(
            index=index,
            time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            epc=epc,
            pc="3000",
            antenna="1",
            rssi=random.randint(-80, -30),
            count=1,
        )
