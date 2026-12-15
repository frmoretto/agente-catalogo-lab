"""Tappa 6: tre passi come tre agenti, con file di passaggio."""
from __future__ import annotations

import json
from pathlib import Path

from .catalogo import carica_alias, correla_catalogo, prepara
from .dati import carica_bollettini, carica_inventario
from .roadmap import carica_kev, genera_roadmap, priorita

ROOT = Path(__file__).resolve().parents[1]


def _scrivi(path: Path, dato) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dato, ensure_ascii=False, indent=2), encoding="utf-8")


def raccolta(data_dir, out_dir) -> None:
    data_dir, out_dir = Path(data_dir), Path(out_dir)
    preparati = prepara(carica_bollettini(data_dir / "bollettini"), carica_alias(data_dir / "alias.csv"))
    _scrivi(out_dir / "1_bollettini.json", preparati)


def correlazione(data_dir, out_dir) -> None:
    data_dir, out_dir = Path(data_dir), Path(out_dir)
    preparati = json.loads((out_dir / "1_bollettini.json").read_text(encoding="utf-8"))
    esiti = correla_catalogo(carica_inventario(data_dir / "inventario.csv"), preparati)
    _scrivi(out_dir / "2_esiti.json", esiti)


def pianificazione(data_dir, out_dir) -> None:
    data_dir, out_dir = Path(data_dir), Path(out_dir)
    esiti = json.loads((out_dir / "2_esiti.json").read_text(encoding="utf-8"))
    righe = priorita(esiti, carica_inventario(data_dir / "inventario.csv"), carica_kev(data_dir / "kev.csv"))
    _scrivi(out_dir / "3_roadmap.json", righe)
    (out_dir / "roadmap.md").write_text(genera_roadmap(righe, esiti), encoding="utf-8")


def main() -> None:
    d, o = ROOT / "data" / "catalogo", ROOT / "output" / "catalogo"
    raccolta(d, o); correlazione(d, o); pianificazione(d, o)
    print(f"Scritto {o.relative_to(ROOT)}/roadmap.md")


if __name__ == "__main__":
    main()
