"""Report Markdown per chi decide e bozze di ticket (mai aperti automaticamente).

Uso: python -m vuln.report [--data DIR] [--out DIR]
"""
from __future__ import annotations

import argparse
import pathlib

from .correlazione import COLPITO, DA_VERIFICARE, campi_effettivi, correla
from .dati import carica_bollettini, carica_inventario

ROOT = pathlib.Path(__file__).resolve().parents[1]
ORDINE_GRAVITA = {"critica": 0, "alta": 1, "media": 2, "bassa": 3}


def _chiave_gravita(gravita: str) -> int:
    return ORDINE_GRAVITA.get((gravita or "").strip().lower(), len(ORDINE_GRAVITA))


def _cella(testo) -> str:
    return str(testo or "").replace("|", "\\|").replace("\n", " ")


def _per_bollettino(esiti: list[dict]) -> dict[str, list[dict]]:
    gruppi: dict[str, list[dict]] = {}
    for e in esiti:
        gruppi.setdefault(e["bollettino"], []).append(e)
    return dict(sorted(gruppi.items(),
                       key=lambda kv: (_chiave_gravita(kv[1][0].get("gravita", "")), kv[0])))


def genera_report(esiti: list[dict]) -> str:
    righe = ["# Report vulnerabilità", "",
             "Bozza generata automaticamente: nessun ticket aperto, nessun sistema modificato.", ""]
    for id_, gruppo in _per_bollettino(esiti).items():
        gravita = gruppo[0].get("gravita") or "non indicata"
        conteggio = {s: sum(e["stato"] == s for e in gruppo) for s in (COLPITO, "non colpito", DA_VERIFICARE)}
        righe += [f"## {id_} (gravità: {gravita})", "",
                  ", ".join(f"{s}: {n}" for s, n in conteggio.items()), "",
                  "| Server | Stato | Motivo | Fonte |", "|---|---|---|---|"]
        righe += [f"| {_cella(e['server'])} | {_cella(e['stato'])} | {_cella(e['motivo'])} | {_cella(e['fonte'])} |"
                  for e in gruppo]
        righe.append("")
    da_verificare = [e for e in esiti if e["stato"] == DA_VERIFICARE]
    righe += ["## Da verificare", ""]
    if da_verificare:
        righe += [f"- {e['server']} / {e['bollettino']}: {e['motivo']} (fonte: {e['fonte']})"
                  for e in da_verificare]
    else:
        righe.append("Nessuno.")
    return "\n".join(righe) + "\n"


def genera_bozza(bollettino: dict, esiti: list[dict], inventario: list[dict]) -> str:
    bollettino, aggiornati = campi_effettivi(bollettino)
    nota_agg = (f"- Nota: campi aggiornati dal bollettino stesso: {', '.join(aggiornati)}"
                if aggiornati else "")
    ambienti = {s.get("server"): s.get("ambiente") or "non registrato" for s in inventario}
    colpiti = [e for e in esiti if e["bollettino"] == bollettino["id"] and e["stato"] == COLPITO]
    righe = [f"# BOZZA ticket - {bollettino['id']}", "",
             "Bozza da rivedere: non è stata aperta né inviata.", "",
             f"- Gravità: {bollettino.get('gravita') or 'non indicata'}",
             f"- Prodotto: {bollettino.get('prodotto') or 'non indicato'}",
             f"- Versioni colpite: {bollettino.get('versioni_colpite') or 'non indicate'}",
             f"- Corretta in: {bollettino.get('corretta_in') or 'non indicata'}",
             f"- Piattaforma: {bollettino.get('piattaforma') or 'non indicata'}",
             f"- Condizioni: {bollettino.get('condizioni') or 'non indicate'}",
             f"- Fonte: bollettino {bollettino['id']} (file {bollettino.get('file', '?')})",
             *([nota_agg] if nota_agg else []), "",
             "## Server colpiti", "", "| Server | Ambiente | Motivo |", "|---|---|---|"]
    righe += [f"| {_cella(e['server'])} | {_cella(ambienti.get(e['server']))} | {_cella(e['motivo'])} |"
              for e in colpiti]
    return "\n".join(righe) + "\n"


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Report vulnerabilità e bozze di ticket")
    parser.add_argument("--data", type=pathlib.Path, default=ROOT / "data")
    parser.add_argument("--out", type=pathlib.Path, default=ROOT / "output")
    args = parser.parse_args(argv)

    inventario = carica_inventario(args.data / "inventario.csv")
    bollettini = carica_bollettini(args.data / "bollettini")
    esiti = correla(inventario, bollettini)

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "report.md").write_text(genera_report(esiti), encoding="utf-8")
    bozze = args.out / "bozze"
    bozze.mkdir(exist_ok=True)
    scritte = []
    for b in bollettini:
        if any(e["bollettino"] == b["id"] and e["stato"] == COLPITO for e in esiti):
            percorso = bozze / f"{b['id']}.md"
            percorso.write_text(genera_bozza(b, esiti, inventario), encoding="utf-8")
            scritte.append(percorso.name)
    print(f"Scritto {args.out / 'report.md'}; bozze: {', '.join(scritte) or 'nessuna'}")


if __name__ == "__main__":
    main()
