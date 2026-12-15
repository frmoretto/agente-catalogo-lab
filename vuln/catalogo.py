"""Tappa 6: catalogo eterogeneo, bollettini da più fonti."""
from __future__ import annotations

import csv

from .correlazione import DA_VERIFICARE, NON_COLPITO, correla

_CONFRONTO = ["prodotto", "versioni_colpite", "corretta_in", "piattaforma"]


def _norm(s: str) -> str:
    return " ".join((s or "").split()).lower()


def carica_alias(path) -> dict:
    with open(path, encoding="utf-8", newline="") as f:
        return {_norm(r["nome"]): r["prodotto"].strip() for r in csv.DictReader(f)}


def prepara(bollettini: list[dict], alias: dict) -> list[dict]:
    gruppi: dict[str, list[dict]] = {}
    for b in bollettini:
        gruppi.setdefault(b.get("id", ""), []).append(b)
    risultato = []
    for bid, lista in gruppi.items():
        norm = []
        for b in lista:
            c = {k: v for k, v in b.items() if k != "testo"}
            nome = (c.get("prodotto") or "").strip()
            canonico = alias.get(_norm(nome))
            c["prodotto_originale"] = nome
            if canonico:
                c["prodotto"] = canonico
            else:
                c["prodotto_non_riconosciuto"] = True
            norm.append(c)
        base = dict(norm[0])
        base["fonti"] = [c.get("fonte", "") for c in norm]
        discordi = {}
        for campo in _CONFRONTO:
            valori = {c.get("fonte", "?"): (c.get(campo) or "").strip() for c in norm}
            if len(set(valori.values())) > 1:
                discordi[campo] = valori
        if discordi:
            base["fonti_discordanti"] = discordi
        if any(c.get("prodotto_non_riconosciuto") for c in norm):
            base["prodotto_non_riconosciuto"] = True
        base.pop("fonte", None)
        risultato.append(base)
    return risultato


def _esito(server, bol, stato, motivo):
    return {"server": server.get("server", ""), "bollettino": bol.get("id", ""), "stato": stato,
            "motivo": motivo, "fonte": f"{bol.get('id', '')}: fonti {', '.join(bol.get('fonti', []))}",
            "gravita": bol.get("gravita", "")}


def correla_catalogo(inventario: list[dict], preparati: list[dict]) -> list[dict]:
    esiti = []
    for bol in preparati:
        if bol.get("prodotto_non_riconosciuto"):
            for s in inventario:
                esiti.append(_esito(s, bol, DA_VERIFICARE,
                                    f"prodotto non riconosciuto: {bol.get('prodotto_originale', '')}"))
            continue
        if bol.get("fonti_discordanti"):
            dettaglio = "; ".join(f"{k}: " + ", ".join(f"{f}={v}" for f, v in vals.items())
                                  for k, vals in bol["fonti_discordanti"].items())
            for s in inventario:
                if (s.get("prodotto") or "").lower() == (bol.get("prodotto") or "").lower():
                    esiti.append(_esito(s, bol, DA_VERIFICARE, f"fonti discordanti ({dettaglio})"))
                else:
                    esiti.append(_esito(s, bol, NON_COLPITO,
                                        f"il bollettino riguarda {bol.get('prodotto')}, il server è {s.get('prodotto')}"))
            continue
        esiti.extend(correla(inventario, [bol]))
    return esiti
