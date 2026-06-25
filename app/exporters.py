from __future__ import annotations

import csv
import json
import os
from pathlib import Path
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

from app.models import DeviceInfo, RFIDTag


CSV_FIELDS = ["index", "time", "epc", "pc", "antenna", "rssi", "count"]


def export_tags_csv(path: str, tags: Iterable[RFIDTag]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for tag in tags:
            writer.writerow(tag.to_csv_row())


def export_log_csv(path: str, rows: Iterable[tuple[str, str]]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(["time", "result"])
        writer.writerows(rows)


def build_webhook_payload(device_info: DeviceInfo, tags: Iterable[RFIDTag], url: str = "") -> dict:
    tag_list = list(tags)
    credentials = _extract_webhook_credentials(url)
    tag_data = [
        {
            "data_time": tag.time,
            "epc": tag.epc,
            "pc": tag.pc,
            "antenna": tag.antenna,
            "rssi": tag.rssi,
            "count": tag.count,
            "mac_leitor": device_info.device_sn,
            "observacoes": "CONFERIDO",
        }
        for tag in tag_list
    ]
    return {
        "Id": credentials["inspection_id"],
        "token": credentials["api_token"],
        "device_sn": device_info.device_sn,
        "firmware": device_info.firmware,
        "hardware": device_info.hardware,
        "reader_mac": device_info.device_sn,
        "tags": tag_data,
    }


def export_webhook_json(path: str | Path, payload: dict) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_path.with_suffix(output_path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as json_file:
        json.dump(payload, json_file, ensure_ascii=False, indent=2)
        json_file.write("\n")
    os.replace(tmp_path, output_path)


def post_webhook(url: str, device_info: DeviceInfo, tags: Iterable[RFIDTag]) -> dict:
    payload = build_webhook_payload(device_info, tags, url)
    try:
        import requests

        response = requests.post(url, json=payload, timeout=15)
        result = _decode_response_body(response.status_code, response.text)
        if response.status_code >= 400:
            result["_http_error"] = True
        return result
    except ModuleNotFoundError:
        return _post_webhook_urllib(url, payload)


def _post_webhook_urllib(url: str, payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    request = Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "RFID-Desk-Reader-Manager/1.0",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=15) as response:
            body = response.read().decode("utf-8", errors="replace")
            return _decode_response_body(response.status, body)
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        result = _decode_response_body(exc.code, body or exc.reason)
        result["_http_error"] = True
        return result
    except URLError as exc:
        raise RuntimeError(f"Falha de rede: {exc.reason}") from exc


def _decode_response_body(status_code: int, body: str) -> dict:
    if not body:
        return {"http_status": status_code}
    try:
        result = json.loads(body)
        if isinstance(result, dict):
            result.setdefault("http_status", status_code)
            return result
        return {"http_status": status_code, "response": result}
    except ValueError:
        return {"http_status": status_code, "text": body}


def _extract_webhook_credentials(url: str) -> dict[str, str]:
    query = parse_qs(urlparse(url).query)
    return {
        "api_token": _first_query_value(query, "token"),
        "inspection_id": _first_query_value(query, "Id") or _first_query_value(query, "id"),
    }


def _first_query_value(query: dict[str, list[str]], key: str) -> str:
    values = query.get(key, [])
    return values[0] if values else ""
