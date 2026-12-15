"""Caricamento di inventario (CSV) e bollettini (Markdown con righe `Campo: valore`)."""
from __future__ import annotations

import csv
import re
import unicodedata
from pathlib import Path

_RIGA_CAMPO = re.compile(r"^([^:\n]+?):\s*(.*)$")


def _chiave(nome: str) -> str:
    """'Gravità' -> 'gravita', 'Versioni colpite' -> 'versioni_colpite'."""
    senza_accenti = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", "_", senza_accenti.strip().lower())


def carica_inventario(path) -> list[dict]:
    """Una riga per server; campo vuoto = dato non registrato (stringa vuota)."""
    with open(path, encoding="utf-8", newline="") as f:
        return [
            {k.strip(): (v or "").strip() for k, v in riga.items() if k is not None}
            for riga in csv.DictReader(f)
        ]


def carica_bollettino(path) -> dict:
    righe = Path(path).read_text(encoding="utf-8").splitlines()
    bollettino: dict[str, str] = {}
    i = 0
    while i < len(righe):
        m = _RIGA_CAMPO.match(righe[i])
        if not m:
            break
        bollettino[_chiave(m.group(1))] = m.group(2).strip()
        i += 1
    bollettino["testo"] = "\n".join(righe[i:]).strip()
    return bollettino


def carica_bollettini(dir) -> list[dict]:
    return [carica_bollettino(p) for p in sorted(Path(dir).glob("*.md"))]
