"""Report Markdown per chi decide e bozze di ticket (nessun ticket viene aperto)."""
from __future__ import annotations

import argparse
from pathlib import Path

from .correlazione import COLPITO, DA_VERIFICARE, campo, correla
from .dati import carica_bollettini, carica_inventario

ROOT = Path(__file__).resolve().parents[1]
ORDINE_GRAVITA = {"critica": 0, "alta": 1, "media": 2, "bassa": 3}


def _cella(testo: str) -> str:
    return str(testo).replace("|", "\\|").replace("\n", " ")


def genera_report(esiti: list[dict], bollettini: list[dict] | None = None) -> str:
    """La gravità si legge da ogni esito; `bollettini` serve solo come riserva."""
    gravita = {b["id"]: (b.get("gravita") or "") for b in (bollettini or [])}
    for e in esiti:
        if e.get("gravita"):
            gravita[e["bollettino"]] = e["gravita"]
    ids = list(dict.fromkeys(e["bollettino"] for e in esiti))
    ids.sort(key=lambda i: (ORDINE_GRAVITA.get(gravita.get(i, "").lower(), 99), i))

    righe = ["# Report vulnerabilità PostgreSQL", "",
             "Bozza generata automaticamente: nessun ticket aperto, nessun sistema modificato.", ""]
    for bid in ids:
        sue = [e for e in esiti if e["bollettino"] == bid]
        n_colpiti = sum(e["stato"] == COLPITO for e in sue)
        n_dv = sum(e["stato"] == DA_VERIFICARE for e in sue)
        righe += [f"## {bid} (gravità: {gravita.get(bid) or 'non indicata'})", "",
                  f"Server colpiti: {n_colpiti} su {len(sue)}; da verificare: {n_dv}", "",
                  "| Server | Stato | Motivo | Fonte |", "|---|---|---|---|"]
        righe += [f"| {_cella(e['server'])} | {e['stato']} | {_cella(e['motivo'])} | {_cella(e['fonte'])} |"
                  for e in sue]
        righe.append("")

    righe += ["## Da verificare", ""]
    dv = [e for e in esiti if e["stato"] == DA_VERIFICARE]
    if dv:
        righe += [f"- {e['server']} / {e['bollettino']}: {e['motivo']} (fonte: {e['fonte']})" for e in dv]
    else:
        righe.append("Nessuno.")
    righe.append("")
    return "\n".join(righe)


def genera_bozza(bol: dict, esiti: list[dict]) -> str:
    colpiti = [e for e in esiti if e["bollettino"] == bol["id"] and e["stato"] == COLPITO]
    corretta, nome_corretta, _ = campo(bol, "corretta_in")
    righe = [f"# BOZZA ticket - {bol['id']}", "",
             "Bozza da rivedere: non è stato aperto alcun ticket.", "",
             f"- Gravità: {bol.get('gravita', '')}",
             f"- Prodotto: {bol.get('prodotto', '')}",
             f"- {nome_corretta}: {corretta}",
             f"- Condizioni: {campo(bol, 'condizioni')[0]}", "",
             "## Server colpiti", ""]
    righe += [f"- {e['server']}: {e['motivo']} (fonte: {e['fonte']})" for e in colpiti]
    righe += ["", "## Azione proposta", "",
              f"Aggiornare alla versione corretta ({corretta}) dopo verifica del responsabile.", ""]
    return "\n".join(righe)


def main(data_dir: Path | None = None, out_dir: Path | None = None) -> list[dict]:
    data_dir = Path(data_dir or ROOT / "data")
    out_dir = Path(out_dir or ROOT / "output")
    inventario = carica_inventario(data_dir / "inventario.csv")
    bollettini = carica_bollettini(data_dir / "bollettini")
    esiti = correla(inventario, bollettini)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.md").write_text(genera_report(esiti, bollettini), encoding="utf-8")
    bozze = out_dir / "bozze"
    bozze.mkdir(exist_ok=True)
    for bol in bollettini:
        if any(e["bollettino"] == bol["id"] and e["stato"] == COLPITO for e in esiti):
            (bozze / f"{bol['id']}.md").write_text(genera_bozza(bol, esiti), encoding="utf-8")
    return esiti


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Genera report e bozze di ticket.")
    ap.add_argument("--caso", default="", help="sottocartella di data/ (es. caso2); vuoto = data/")
    a = ap.parse_args()
    dati = ROOT / "data" / a.caso if a.caso else ROOT / "data"
    uscita = ROOT / "output" / a.caso if a.caso else ROOT / "output"
    main(dati, uscita)
    print(f"Scritto {uscita.relative_to(ROOT)}/report.md e {uscita.relative_to(ROOT)}/bozze/")
