"""Priorità e roadmap: solo per i `colpito`. I `da verificare` restano a una persona."""
from __future__ import annotations

import csv

from .correlazione import COLPITO, DA_VERIFICARE

PRODUZIONE = "produzione"
GRAVITA_ALTE = {"alta", "critica"}


def carica_kev(path) -> set:
    """Id delle vulnerabilità sfruttate attivamente (colonna `id`)."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {(r.get("id") or "").strip() for r in csv.DictReader(f) if (r.get("id") or "").strip()}


def _cella(testo) -> str:
    return str(testo or "").replace("|", "\\|").replace("\n", " ")


def priorita(esiti: list[dict], inventario: list[dict], kev: set) -> list[dict]:
    """Righe con priorita, server, bollettino, ambiente, kev, gravita, motivo. Ordine: P1, P2, P3, server."""
    ambienti = {s.get("server"): (s.get("ambiente") or "").strip() for s in inventario}
    righe = []
    for e in esiti:
        if e.get("stato") != COLPITO:
            continue
        ambiente = ambienti.get(e["server"], "")
        gravita = (e.get("gravita") or "").strip()
        nel_kev = e["bollettino"] in kev
        avvisi = []
        produzione = ambiente.lower() == PRODUZIONE
        if not ambiente:
            produzione = True  # caso peggiore, dichiarato
            avvisi.append("ambiente non registrato, trattato come produzione")
        grave = gravita.lower() in GRAVITA_ALTE
        if not gravita:
            grave = True  # caso peggiore, dichiarato
            avvisi.append("gravità non indicata, trattata come alta")
        if nel_kev and produzione:
            p, motivo = "P1", "nel KEV e server in produzione"
        elif nel_kev:
            p, motivo = "P2", f"nel KEV, ambiente {ambiente}"
        elif produzione and grave:
            p, motivo = "P2", f"produzione con gravità {gravita or 'non indicata'}"
        else:
            p, motivo = "P3", f"colpito, non nel KEV, ambiente {ambiente or 'non registrato'}, gravità {gravita or 'non indicata'}"
        if avvisi:
            motivo += " (" + "; ".join(avvisi) + ")"
        righe.append({"priorita": p, "server": e["server"], "bollettino": e["bollettino"],
                      "ambiente": ambiente, "kev": nel_kev, "gravita": gravita, "motivo": motivo})
    return sorted(righe, key=lambda r: (r["priorita"], r["server"], r["bollettino"]))


def genera_roadmap(righe: list[dict], esiti: list[dict]) -> str:
    out = ["# Roadmap di aggiornamento", "",
           "Bozza per chi decide: nessun ticket aperto, nessun sistema modificato.", ""]
    for p, descrizione in (("P1", "nel KEV e in produzione"),
                           ("P2", "nel KEV, oppure produzione con gravità alta o critica"),
                           ("P3", "altri server colpiti")):
        gruppo = [r for r in righe if r["priorita"] == p]
        out += [f"## {p} - {descrizione}", ""]
        if gruppo:
            out += ["| Server | Bollettino | Ambiente | KEV | Gravità | Motivo |", "|---|---|---|---|---|---|"]
            out += [f"| {_cella(r['server'])} | {_cella(r['bollettino'])} | {_cella(r['ambiente'])} | "
                    f"{'sì' if r['kev'] else 'no'} | {_cella(r['gravita'])} | {_cella(r['motivo'])} |" for r in gruppo]
        else:
            out.append("Nessuno.")
        out.append("")
    da_decidere = [e for e in esiti if e.get("stato") == DA_VERIFICARE]
    out += ["## Da decidere a una persona", ""]
    if da_decidere:
        out += ["| Server | Bollettino | Motivo | Fonte |", "|---|---|---|---|"]
        out += [f"| {_cella(e['server'])} | {_cella(e['bollettino'])} | {_cella(e['motivo'])} | {_cella(e['fonte'])} |"
                for e in da_decidere]
    else:
        out.append("Nessuno.")
    return "\n".join(out) + "\n"
