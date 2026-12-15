"""Verifica degli esiti contro gli attesi decisi da una persona, e registro a sola aggiunta.

`attesi` viene sempre da fuori (tests/attesi*.json): l'agente non lo produce mai.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VULN_DIR = Path(__file__).resolve().parent


def _chiave(e: dict) -> tuple[str, str]:
    return (e["server"], e["bollettino"])


def verifica(esiti: list[dict], attesi: list[dict]) -> dict:
    differenze: list[dict] = []
    for nome, elenco in (("esiti", esiti), ("attesi", attesi)):
        for (server, bol), n in Counter(_chiave(e) for e in elenco).items():
            if n > 1:
                differenze.append({"tipo": "duplicato", "in": nome, "server": server,
                                   "bollettino": bol, "occorrenze": n})

    calcolati = {_chiave(e): e for e in esiti}
    previsti = {_chiave(a): a for a in attesi}

    for k, a in previsti.items():
        if k not in calcolati:
            differenze.append({"tipo": "mancante", "server": k[0], "bollettino": k[1],
                               "atteso": a["stato"]})
        elif calcolati[k]["stato"] != a["stato"]:
            differenze.append({"tipo": "stato diverso", "server": k[0], "bollettino": k[1],
                               "atteso": a["stato"], "ottenuto": calcolati[k]["stato"],
                               "motivo": calcolati[k].get("motivo", "")})
    for k, e in calcolati.items():
        if k not in previsti:
            differenze.append({"tipo": "inatteso", "server": k[0], "bollettino": k[1],
                               "ottenuto": e["stato"]})

    return {
        "superata": not differenze,
        "confrontati": len(previsti),
        "differenze": differenze,
    }


def versione_codice(cartella: Path = VULN_DIR) -> str:
    """sha256 su nome e contenuto dei file .py di vuln/, in ordine."""
    h = hashlib.sha256()
    for p in sorted(cartella.glob("*.py")):
        h.update(p.name.encode("utf-8") + b"\0")
        h.update(p.read_bytes() + b"\0")
    return h.hexdigest()


def registra(esito_verifica: dict, path) -> dict:
    """Aggiunge una riga JSON in fondo al registro. Non legge né riscrive righe esistenti."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    riga = {
        "data": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "versione_codice": versione_codice(),
        "superata": esito_verifica["superata"],
        "n_differenze": len(esito_verifica.get("differenze", [])),
        "differenze": esito_verifica.get("differenze", []),
    }
    # se l'ultima riga non termina con a capo, si aggiunge l'a capo prima (resta un'aggiunta)
    serve_a_capo = path.exists() and path.stat().st_size > 0 and _ultimo_byte(path) != b"\n"
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        if serve_a_capo:
            f.write("\n")
        f.write(json.dumps(riga, ensure_ascii=False) + "\n")
    return riga


def _ultimo_byte(path: Path) -> bytes:
    with open(path, "rb") as f:
        f.seek(-1, 2)
        return f.read(1)


def main(argv=None) -> int:
    from .correlazione import correla
    from .dati import carica_bollettini, carica_inventario

    ap = argparse.ArgumentParser(description="Verifica gli esiti contro gli attesi e registra il risultato.")
    ap.add_argument("--caso", default="", help="sottocartella di data/ (es. caso2); vuoto = data/")
    ap.add_argument("--registro", default=str(ROOT / "output" / "registro.jsonl"))
    args = ap.parse_args(argv)

    data_dir = ROOT / "data" / args.caso if args.caso else ROOT / "data"
    attesi_path = ROOT / "tests" / (f"attesi_{args.caso}.json" if args.caso else "attesi.json")
    esiti = correla(carica_inventario(data_dir / "inventario.csv"), carica_bollettini(data_dir / "bollettini"))
    attesi = json.loads(attesi_path.read_text(encoding="utf-8"))
    risultato = verifica(esiti, attesi)
    registra(risultato, args.registro)
    print(f"superata: {risultato['superata']} - differenze: {len(risultato['differenze'])}")
    for d in risultato["differenze"]:
        print(" ", json.dumps(d, ensure_ascii=False))
    return 0 if risultato["superata"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
