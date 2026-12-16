"""Pipeline in tre passi, come tre agenti con permessi diversi.

1. raccolta:      bollettini/ + alias.csv          -> 1_bollettini.json
2. correlazione:  inventario.csv + alias.csv + 1_bollettini.json -> 2_esiti.json   (mai la cartella bollettini)
3. pianificazione: 2_esiti.json + inventario.csv + kev.csv -> 3_roadmap.json, roadmap.md

Uso: python -m vuln.pipeline [--data DIR] [--out DIR]
"""
from __future__ import annotations

import argparse
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _scrivi_json(path: pathlib.Path, dati) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dati, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _leggi_json(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))


def raccolta(data_dir, out_dir) -> pathlib.Path:
    from .catalogo import carica_alias, prepara
    from .dati import carica_bollettini
    data_dir, out_dir = pathlib.Path(data_dir), pathlib.Path(out_dir)
    preparati = prepara(carica_bollettini(data_dir / "bollettini"), carica_alias(data_dir / "alias.csv"))
    destinazione = out_dir / "1_bollettini.json"
    _scrivi_json(destinazione, preparati)
    return destinazione


def correlazione(data_dir, out_dir) -> pathlib.Path:
    from .catalogo import carica_alias, correla_catalogo
    from .dati import carica_inventario
    data_dir, out_dir = pathlib.Path(data_dir), pathlib.Path(out_dir)
    # alias.csv è un dato interno (tappa 7): serve a riconoscere i prodotti dell'inventario.
    esiti = correla_catalogo(carica_inventario(data_dir / "inventario.csv"),
                             _leggi_json(out_dir / "1_bollettini.json"),
                             carica_alias(data_dir / "alias.csv"))
    destinazione = out_dir / "2_esiti.json"
    _scrivi_json(destinazione, esiti)
    return destinazione


def pianificazione(data_dir, out_dir) -> pathlib.Path:
    from .dati import carica_inventario
    from .roadmap import carica_kev, genera_roadmap, priorita
    data_dir, out_dir = pathlib.Path(data_dir), pathlib.Path(out_dir)
    esiti = _leggi_json(out_dir / "2_esiti.json")
    righe = priorita(esiti, carica_inventario(data_dir / "inventario.csv"), carica_kev(data_dir / "kev.csv"))
    _scrivi_json(out_dir / "3_roadmap.json", righe)
    destinazione = out_dir / "roadmap.md"
    destinazione.write_text(genera_roadmap(righe, esiti), encoding="utf-8")
    return destinazione


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Pipeline del catalogo in tre passi")
    parser.add_argument("--data", type=pathlib.Path, default=ROOT / "data" / "catalogo")
    parser.add_argument("--out", type=pathlib.Path, default=ROOT / "output" / "catalogo")
    args = parser.parse_args(argv)
    for passo in (raccolta, correlazione, pianificazione):
        print(f"{passo.__name__}: {passo(args.data, args.out)}")


if __name__ == "__main__":
    main()
