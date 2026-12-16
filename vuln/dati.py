"""Caricamento di inventario (CSV) e bollettini (Markdown con righe `Campo: valore`)."""
from __future__ import annotations

import csv
import pathlib
import re
import unicodedata

CHIAVI_BOLLETTINO = (
    "id", "gravita", "prodotto", "versioni_colpite",
    "corretta_in", "piattaforma", "condizioni", "testo",
)

_RIGA_CAMPO = re.compile(r"^([^:]+):\s*(.*)$")


def normalizza_chiave(nome: str) -> str:
    """'Versioni colpite (aggiornamento)' -> 'versioni_colpite_aggiornamento'."""
    senza_accenti = "".join(
        c for c in unicodedata.normalize("NFKD", nome) if not unicodedata.combining(c)
    )
    return re.sub(r"[^a-z0-9]+", "_", senza_accenti.lower()).strip("_")


def carica_inventario(path) -> list[dict]:
    """Una riga per server. Campo vuoto resta "" (dato non registrato)."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [
            {k.strip(): (v or "").strip() for k, v in riga.items() if k is not None}
            for riga in csv.DictReader(f)
        ]


def _leggi_bollettino(path: pathlib.Path) -> dict:
    righe = path.read_text(encoding="utf-8-sig").splitlines()
    campi: dict[str, str] = {}
    duplicati: list[str] = []
    i = 0
    # Intestazione: righe `Campo: valore` fino alla prima riga vuota.
    while i < len(righe) and righe[i].strip():
        m = _RIGA_CAMPO.match(righe[i])
        if not m:
            break
        chiave = normalizza_chiave(m.group(1))
        if chiave in campi:
            if chiave not in duplicati:
                duplicati.append(chiave)
            campi[chiave] = ""  # ambiguo: nessuno dei valori viene scelto
        elif chiave not in duplicati:
            campi[chiave] = m.group(2).strip()
        i += 1
    bollettino = {k: "" for k in CHIAVI_BOLLETTINO}
    bollettino.update(campi)
    bollettino["testo"] = "\n".join(righe[i:]).strip()
    bollettino["file"] = path.name
    bollettino["campi_duplicati"] = duplicati
    return bollettino


def carica_bollettini(dir) -> list[dict]:
    """Un dict per file `*.md`, in ordine di nome file."""
    return [_leggi_bollettino(p) for p in sorted(pathlib.Path(dir).glob("*.md"))]
