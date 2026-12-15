"""Tappa 6: priorità e roadmap dagli esiti."""
from __future__ import annotations

import csv

from .correlazione import COLPITO, DA_VERIFICARE


def carica_kev(path) -> set:
    with open(path, encoding="utf-8", newline="") as f:
        return {r["id"].strip() for r in csv.DictReader(f) if r.get("id")}


def priorita(esiti: list[dict], inventario: list[dict], kev: set) -> list[dict]:
    amb = {s["server"]: (s.get("ambiente") or "").strip().lower() for s in inventario}
    righe = []
    for e in esiti:
        if e["stato"] != COLPITO:
            continue
        a = amb.get(e["server"], "")
        nel_kev = e["bollettino"] in kev
        grav = (e.get("gravita") or "").strip().lower()
        if nel_kev and a == "produzione":
            p, m = "P1", "sfruttata attivamente (KEV), server in produzione"
        elif nel_kev:
            p, m = "P2", f"sfruttata attivamente (KEV), ambiente {a}"
        elif a == "produzione" and grav in ("alta", "critica"):
            p, m = "P2", f"gravità {grav}, server in produzione"
        else:
            p, m = "P3", f"gravità {grav or 'non indicata'}, ambiente {a}"
        righe.append({"priorita": p, "server": e["server"], "bollettino": e["bollettino"], "ambiente": a,
                      "kev": nel_kev, "gravita": grav, "motivo": m})
    return sorted(righe, key=lambda r: (r["priorita"], r["server"], r["bollettino"]))


def genera_roadmap(righe: list[dict], esiti: list[dict]) -> str:
    out = ["# Roadmap di intervento", "", "Bozza da approvare: nessun intervento è stato avviato.", ""]
    for p in ("P1", "P2", "P3"):
        out += [f"## {p}", "", "| Server | Bollettino | Ambiente | Motivo |", "|---|---|---|---|"]
        sel = [r for r in righe if r["priorita"] == p]
        out += [f"| {r['server']} | {r['bollettino']} | {r['ambiente']} | {r['motivo']} |" for r in sel] or ["| - | - | - | nessuno |"]
        out.append("")
    out += ["## Da decidere a una persona", ""]
    dv = [e for e in esiti if e["stato"] == DA_VERIFICARE]
    out += [f"- {e['server']} / {e['bollettino']}: {e['motivo']}" for e in dv] or ["Nessuno."]
    out.append("")
    return "\n".join(out)
