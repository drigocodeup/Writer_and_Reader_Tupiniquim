from __future__ import annotations

import re

HEX_RE = re.compile(r"^[0-9a-fA-F]+$")


def normalize_hex(value: str) -> str:
    return "".join(value.split()).upper()


def is_hex(value: str, *, allow_empty: bool = False) -> bool:
    normalized = normalize_hex(value)
    if not normalized:
        return allow_empty
    return bool(HEX_RE.fullmatch(normalized))


def validate_even_hex(value: str, *, allow_empty: bool = False) -> tuple[bool, str]:
    normalized = normalize_hex(value)
    if not normalized:
        return (allow_empty, "" if allow_empty else "Informe um valor hexadecimal.")
    if not is_hex(normalized):
        return False, "Use apenas caracteres hexadecimais: 0-9 e A-F."
    if len(normalized) % 2 != 0:
        return False, "O hexadecimal deve ter quantidade par de caracteres."
    return True, ""


def validate_epc(value: str) -> tuple[bool, str]:
    ok, message = validate_even_hex(value)
    if not ok:
        return ok, message
    normalized = normalize_hex(value)
    if len(normalized) != 24:
        return False, "Para EPC de 96 bits, informe 24 caracteres hexadecimais."
    return True, ""


def format_epc_groups(value: str) -> str:
    normalized = normalize_hex(value)
    return " ".join(normalized[i : i + 4] for i in range(0, len(normalized), 4))
