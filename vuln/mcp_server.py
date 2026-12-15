"""Server MCP su stdio (JSON-RPC 2.0), solo libreria standard, solo lettura.

Strumenti: elenca_server, leggi_bollettino(id), esiti_per_server(server).
Nessuno strumento scrive file, apre ticket o modifica sistemi.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .correlazione import correla
from .dati import carica_bollettini, carica_inventario

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_VERSION = "2025-06-18"
SERVER_INFO = {"name": "vuln-postgresql", "version": "0.3.0"}

STRUMENTI = [
    {
        "name": "elenca_server",
        "description": "Elenca i server PostgreSQL dell'inventario con versione, ambiente, sistema, rete ed estensioni. Sola lettura.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True},
    },
    {
        "name": "leggi_bollettino",
        "description": "Restituisce i campi e il testo di un bollettino di sicurezza dato il suo id. Sola lettura.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string", "description": "Id del bollettino, es. CVE-FITTIZIA-01"}},
            "required": ["id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True},
    },
    {
        "name": "esiti_per_server",
        "description": "Esiti deterministici (colpito / non colpito / da verificare) di un server per ogni bollettino, con motivo e fonte. Sola lettura.",
        "inputSchema": {
            "type": "object",
            "properties": {"server": {"type": "string", "description": "Nome del server, es. pg-sviluppo-03"}},
            "required": ["server"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True},
    },
]


class _ErroreStrumento(Exception):
    """Errore nell'esecuzione di uno strumento: va al modello come isError."""


def _data_dir() -> Path:
    return Path(os.environ.get("VULN_DATA") or ROOT / "data")


def _carica():
    d = _data_dir()
    return carica_inventario(d / "inventario.csv"), carica_bollettini(d / "bollettini")


def _elenca_server(_args):
    inventario, _ = _carica()
    return {"server": inventario}


def _leggi_bollettino(args):
    bid = str(args.get("id", "")).strip()
    _, bollettini = _carica()
    for b in bollettini:
        if b.get("id") == bid:
            return b
    raise _ErroreStrumento(f"bollettino {bid!r} non trovato; disponibili: {[b.get('id') for b in bollettini]}")


def _esiti_per_server(args):
    nome = str(args.get("server", "")).strip()
    inventario, bollettini = _carica()
    server = [s for s in inventario if s.get("server") == nome]
    if not server:
        raise _ErroreStrumento(f"server {nome!r} non presente nell'inventario")
    return {"server": nome, "esiti": correla(server, bollettini)}


_ESECUTORI = {
    "elenca_server": _elenca_server,
    "leggi_bollettino": _leggi_bollettino,
    "esiti_per_server": _esiti_per_server,
}


def _risultato(id_, result):
    return {"jsonrpc": "2.0", "id": id_, "result": result}


def _errore(id_, codice, messaggio):
    return {"jsonrpc": "2.0", "id": id_, "error": {"code": codice, "message": messaggio}}


def _tools_call(id_, params):
    nome = params.get("name")
    args = params.get("arguments") or {}
    if nome not in _ESECUTORI:
        return _errore(id_, -32602, f"strumento sconosciuto: {nome!r}")
    if not isinstance(args, dict):
        return _errore(id_, -32602, "arguments deve essere un oggetto")
    schema = next(t["inputSchema"] for t in STRUMENTI if t["name"] == nome)
    mancanti = [k for k in schema.get("required", []) if not str(args.get(k, "")).strip()]
    if mancanti:
        return _errore(id_, -32602, f"argomenti mancanti: {mancanti}")
    try:
        dato = _ESECUTORI[nome](args)
    except _ErroreStrumento as e:
        return _risultato(id_, {"content": [{"type": "text", "text": str(e)}], "isError": True})
    except (OSError, ValueError) as e:
        return _risultato(id_, {"content": [{"type": "text", "text": f"errore nella lettura dei dati: {e}"}],
                                "isError": True})
    testo = json.dumps(dato, ensure_ascii=False, indent=2)
    return _risultato(id_, {"content": [{"type": "text", "text": testo}],
                            "structuredContent": dato, "isError": False})


def gestisci(richiesta: dict) -> dict | None:
    """Gestisce un messaggio JSON-RPC. Restituisce None per le notifiche."""
    if not isinstance(richiesta, dict) or richiesta.get("jsonrpc") != "2.0" or "method" not in richiesta:
        id_ = richiesta.get("id") if isinstance(richiesta, dict) else None
        return _errore(id_, -32600, "richiesta JSON-RPC non valida")
    metodo = richiesta["method"]
    params = richiesta.get("params") or {}
    if "id" not in richiesta:  # notifica (es. notifications/initialized): nessuna risposta
        return None
    id_ = richiesta["id"]
    if not isinstance(params, dict):
        return _errore(id_, -32602, "params deve essere un oggetto")

    if metodo == "initialize":
        return _risultato(id_, {
            "protocolVersion": params.get("protocolVersion") or PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
            "instructions": "Strumenti in sola lettura su inventario PostgreSQL e bollettini. Gli esiti sono calcolati in modo deterministico.",
        })
    if metodo == "ping":
        return _risultato(id_, {})
    if metodo == "tools/list":
        return _risultato(id_, {"tools": STRUMENTI})
    if metodo == "tools/call":
        return _tools_call(id_, params)
    return _errore(id_, -32601, f"metodo sconosciuto: {metodo!r}")


def main(stdin=None, stdout=None) -> None:
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for riga in stdin:
        riga = riga.strip()
        if not riga:
            continue
        try:
            richiesta = json.loads(riga)
        except json.JSONDecodeError as e:
            risposta = _errore(None, -32700, f"JSON non valido: {e}")
        else:
            risposta = gestisci(richiesta)
        if risposta is not None:
            stdout.write(json.dumps(risposta, ensure_ascii=False) + "\n")
            stdout.flush()


if __name__ == "__main__":
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
    main()
