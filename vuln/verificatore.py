"""Verificatore: confronta gli esiti con gli attesi decisi da una persona e
registra il risultato in un registro a sola aggiunta.

Gli attesi vengono da tests/attesi*.json: questo modulo li legge, mai li scrive.

Uso: python -m vuln.verificatore [--data DIR] [--attesi FILE] [--registro FILE] [--catalogo]
     (--catalogo: bollettini preparati con alias e più fonti, come nella tappa 6)
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
CARTELLA_CODICE = pathlib.Path(__file__).resolve().parent


def _coppia(e: dict) -> tuple[str, str]:
    return (e.get("server", ""), e.get("bollettino", ""))


def verifica(esiti: list[dict], attesi: list[dict]) -> dict:
    """{'superata': bool, 'differenze': [...], 'non_coperte': [...], 'controllate': n}."""
    trovati: dict[tuple[str, str], set[str]] = {}
    for e in esiti:
        trovati.setdefault(_coppia(e), set()).add(e.get("stato"))

    differenze = []
    attese_viste = set()
    for a in attesi:
        coppia = _coppia(a)
        attese_viste.add(coppia)
        base = {"server": coppia[0], "bollettino": coppia[1], "atteso": a.get("stato")}
        stati = trovati.get(coppia)
        if not stati:
            differenze.append({**base, "tipo": "mancante", "ottenuto": None})
        elif len(stati) > 1:
            differenze.append({**base, "tipo": "esiti contraddittori", "ottenuto": sorted(stati)})
        elif a.get("stato") not in stati:
            differenze.append({**base, "tipo": "stato diverso", "ottenuto": next(iter(stati))})

    non_coperte = [{"server": s, "bollettino": b} for (s, b) in trovati if (s, b) not in attese_viste]
    return {
        "superata": bool(attesi) and not differenze,
        "differenze": differenze,
        "non_coperte": non_coperte,
        "controllate": len(attese_viste),
    }


def versione_codice() -> str:
    """sha256 dei file vuln/*.py (nome e contenuto), in ordine di nome."""
    h = hashlib.sha256()
    for f in sorted(CARTELLA_CODICE.glob("*.py")):
        h.update(f.name.encode("utf-8") + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()


def registra(esito_verifica: dict, path, **contesto) -> dict:
    """Aggiunge una riga JSON al registro. Mai riscrivere le righe esistenti."""
    riga = {
        "data": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "versione_codice": versione_codice(),
        "superata": esito_verifica.get("superata"),
        "controllate": esito_verifica.get("controllate"),
        "differenze": esito_verifica.get("differenze", []),
        "non_coperte": len(esito_verifica.get("non_coperte", [])),
        **contesto,
    }
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    separatore = ""
    if path.exists() and path.stat().st_size:
        with open(path, "rb") as f:  # sola lettura dell'ultimo byte
            f.seek(-1, 2)
            if f.read(1) != b"\n":
                separatore = "\n"
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(separatore + json.dumps(riga, ensure_ascii=False) + "\n")
    return riga


def main(argv=None) -> int:
    from .correlazione import correla
    from .dati import carica_bollettini, carica_inventario

    parser = argparse.ArgumentParser(description="Verifica gli esiti contro gli attesi e registra")
    parser.add_argument("--data", type=pathlib.Path, default=ROOT / "data")
    parser.add_argument("--attesi", type=pathlib.Path, default=ROOT / "tests" / "attesi.json")
    parser.add_argument("--registro", type=pathlib.Path, default=ROOT / "output" / "registro.jsonl")
    parser.add_argument("--catalogo", action="store_true", help="usa prepara() e correla_catalogo()")
    args = parser.parse_args(argv)

    inventario = carica_inventario(args.data / "inventario.csv")
    bollettini = carica_bollettini(args.data / "bollettini")
    if args.catalogo:
        from .catalogo import carica_alias, correla_catalogo, prepara
        esiti = correla_catalogo(inventario, prepara(bollettini, carica_alias(args.data / "alias.csv")))
    else:
        esiti = correla(inventario, bollettini)
    attesi = json.loads(args.attesi.read_text(encoding="utf-8"))
    risultato = verifica(esiti, attesi)
    registra(risultato, args.registro, dati=str(args.data), attesi=str(args.attesi))
    print(f"{'SUPERATA' if risultato['superata'] else 'NON SUPERATA'}: "
          f"{risultato['controllate']} coppie controllate, {len(risultato['differenze'])} differenze; "
          f"registro {args.registro}")
    for d in risultato["differenze"]:
        print(f"  - {d['server']} / {d['bollettino']}: {d['tipo']} (atteso {d['atteso']}, ottenuto {d['ottenuto']})")
    return 0 if risultato["superata"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
