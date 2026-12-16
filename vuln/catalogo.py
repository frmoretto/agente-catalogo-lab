"""Catalogo eterogeneo: alias dei prodotti, bollettini da più fonti, correlazione.

prepara() non sceglie mai una fonte: se le fonti non coincidono lo dichiara
in `fonti_discordanti` e lascia vuoti i campi in disaccordo.
Il risultato non contiene mai il testo libero dei bollettini.
"""
from __future__ import annotations

import csv
import re

from .correlazione import (DA_VERIFICARE, NON_COLPITO, PREFISSO_ESTENSIONE, PRODOTTO_PREDEFINITO,
                           SUFFISSO_AGGIORNAMENTO, bollettino_ambiguo, correla_coppia)

# Campi da confrontare tra fonti (SPEC) e, per prudenza, gli altri che entrano nelle regole.
CAMPI_CONFRONTO = ("prodotto", "versioni_colpite", "corretta_in", "piattaforma")
CAMPI_REGOLE = ("condizioni", "non_analizzate")
ORDINE_GRAVITA = {"critica": 0, "alta": 1, "media": 2, "bassa": 3}
FONTE_NON_INDICATA = "non indicata"


def _norm_nome(nome) -> str:
    return str(nome or "").strip().lower()


def carica_alias(path) -> dict:
    """{nome normalizzato: prodotto canonico}. Confronto senza maiuscole e spazi ai bordi."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {_norm_nome(r["nome"]): (r["prodotto"] or "").strip()
                for r in csv.DictReader(f) if _norm_nome(r.get("nome")) and (r.get("prodotto") or "").strip()}


def _norm_valore(campo: str, valore) -> str:
    testo = str(valore or "").strip()
    if campo == "prodotto":
        return testo.lower()
    return re.sub(r"\s+", "", testo).lower()


def _gravita_piu_alta(valori: list[str]) -> str:
    noti = [v for v in valori if v]
    if not noti:
        return ""
    return min(noti, key=lambda v: ORDINE_GRAVITA.get(v.strip().lower(), len(ORDINE_GRAVITA)))


def _prepara_gruppo(id_: str, fonti_bollettini: list[dict], alias: dict) -> dict:
    voci = []  # (fonte, bollettino con prodotto canonico)
    non_riconosciuti = []
    for b in fonti_bollettini:
        fonte = str(b.get("fonte") or "").strip() or FONTE_NON_INDICATA
        nome = str(b.get("prodotto") or "").strip()
        canonico = alias.get(_norm_nome(nome))
        if canonico is None:
            non_riconosciuti.append(nome or "(vuoto)")
        voci.append((fonte, {**b, "prodotto": canonico if canonico is not None else nome}))

    campi = list(CAMPI_CONFRONTO)
    for _, b in voci:
        for k in b:
            if (k in CAMPI_REGOLE or k.endswith(SUFFISSO_AGGIORNAMENTO)) and k not in campi:
                campi.append(k)

    preparato = {"id": id_}
    discordanti = []
    for campo in campi:
        valori = {}
        for fonte, b in voci:
            chiave_fonte = fonte if fonte not in valori else f"{fonte} ({b.get('file', '?')})"
            valori[chiave_fonte] = str(b.get(campo) or "").strip()
        if len({_norm_valore(campo, v) for v in valori.values()}) > 1:
            discordanti.append({"campo": campo, "valori": valori})
            preparato[campo] = None  # mai scegliere una fonte
        else:
            preparato[campo] = next(iter(valori.values()), "")

    gravita = [str(b.get("gravita") or "").strip() for _, b in voci]
    preparato["gravita"] = _gravita_piu_alta(gravita)
    if len({g.lower() for g in gravita}) > 1:
        preparato["gravita_per_fonte"] = {f: str(b.get("gravita") or "").strip() for f, b in voci}

    preparato["campi_duplicati"] = list(dict.fromkeys(
        k for _, b in voci for k in (b.get("campi_duplicati") or [])))
    preparato["fonti"] = list(dict.fromkeys(f for f, _ in voci))
    preparato["fonti_discordanti"] = discordanti
    preparato["prodotto_non_riconosciuto"] = bool(non_riconosciuti)
    if non_riconosciuti:
        preparato["prodotti_non_riconosciuti"] = list(dict.fromkeys(non_riconosciuti))
    preparato["file"] = [b.get("file", "") for _, b in voci]
    # Nomi con cui l'inventario può chiamare i prodotti del bollettino: il passo 2
    # non legge alias.csv, quindi gli alias viaggiano con il bollettino preparato.
    canonici = {_norm_nome(b.get("prodotto")) for _, b in voci if b.get("prodotto")}
    preparato["nomi_prodotto"] = sorted(canonici | {n for n, c in alias.items() if _norm_nome(c) in canonici})
    return preparato


def prepara(bollettini: list[dict], alias: dict) -> list[dict]:
    """Un bollettino per Id, prodotto canonico, fonti confrontate, senza testo libero."""
    gruppi: dict[str, list[dict]] = {}
    for b in bollettini:
        id_ = str(b.get("id") or "").strip()
        gruppi.setdefault(id_ or f"(senza id: {b.get('file', '?')})", []).append(b)
    preparati = [_prepara_gruppo(id_, gruppo, alias) for id_, gruppo in sorted(gruppi.items())]
    for p in preparati:
        p.pop("testo", None)
    return preparati


def _famiglia(prodotto: str) -> str:
    """Prodotto di server a cui si applica un bollettino: 'estensione X' -> PostgreSQL."""
    p = str(prodotto or "").strip()
    return PRODOTTO_PREDEFINITO.lower() if p.lower().startswith(PREFISSO_ESTENSIONE) else p.lower()


def _stesso_prodotto(prodotto_server: str, b: dict, prodotti: set[str]) -> bool:
    """Il prodotto del server è uno di quelli del bollettino, per nome canonico o alias."""
    nome = _norm_nome(prodotto_server)
    return nome in prodotti or nome in {_norm_nome(n) for n in b.get("nomi_prodotto") or []}


def _prodotto_server(server: dict) -> str:
    if "prodotto" not in server:
        return PRODOTTO_PREDEFINITO
    return str(server.get("prodotto") or "").strip()


def _id_con_fonti(b: dict) -> str:
    return f"{b['id']} [fonti: {', '.join(b.get('fonti') or [FONTE_NON_INDICATA])}]"


def _fonte(b: dict, dettaglio: str) -> str:
    return f"{_id_con_fonti(b)} ({dettaglio})"


def _esito(server: dict, b: dict, stato: str, motivo: str, fonte: str) -> dict:
    return {"server": server.get("server", ""), "bollettino": b["id"], "stato": stato,
            "motivo": motivo, "fonte": fonte, "gravita": b.get("gravita", "")}


def _descrivi_discordanze(discordanti: list[dict]) -> str:
    return "; ".join(
        f"{d['campo']} (" + ", ".join(f"{f}: {v or '(vuoto)'}" for f, v in d["valori"].items()) + ")"
        for d in discordanti)


def riconosci_prodotto_server(prodotto: str, alias: dict) -> str | None:
    """Nome canonico del prodotto dell'inventario, o None se non è né un alias né un canonico."""
    nome = _norm_nome(prodotto)
    if nome in alias:
        return alias[nome]
    return next((c for c in alias.values() if _norm_nome(c) == nome), None)


def correla_catalogo(inventario: list[dict], preparati: list[dict], alias: dict | None = None) -> list[dict]:
    """Stesse chiavi di correla(). Usa solo inventario, bollettini preparati e (se dato) la tabella alias.

    Ordine dei controlli per ogni coppia:
      1. bollettino ambiguo (campo duplicato, aggiornamento che restringe): tutti da verificare;
      2. prodotto del server non riconosciuto (solo con `alias`): da verificare;
      3. prodotto del bollettino non riconosciuto: tutti da verificare;
      4. fonti discordanti: da verificare i server di quel prodotto, gli altri non colpito;
      5. regole delle tappe 2 e 5.
    """
    esiti = []
    for b in preparati:
        ambiguo = bollettino_ambiguo(b)
        discordanti = b.get("fonti_discordanti") or []
        for s in inventario:
            prodotto_s = _prodotto_server(s)
            canonico = prodotto_s
            if alias is not None and prodotto_s:
                canonico = riconosci_prodotto_server(prodotto_s, alias)
            if ambiguo:
                esiti.append(_esito(s, b, DA_VERIFICARE, ambiguo[0],
                                    ambiguo[1].replace(b["id"], _id_con_fonti(b), 1)))
            elif canonico is None:
                esiti.append(_esito(s, b, DA_VERIFICARE, f"prodotto del server non riconosciuto: {prodotto_s}",
                                    _fonte(b, f"inventario: prodotto «{prodotto_s}», non presente in alias.csv")))
            elif b.get("prodotto_non_riconosciuto"):
                nomi = ", ".join(b.get("prodotti_non_riconosciuti") or [str(b.get("prodotto") or "(vuoto)")])
                esiti.append(_esito(s, b, DA_VERIFICARE, f"prodotto non riconosciuto: {nomi}",
                                    _fonte(b, f"Prodotto: {nomi}; non presente in alias.csv")))
            elif discordanti:
                esiti.append(_esito_discordante(s, b, canonico, discordanti))
            else:
                esiti.append(_esito_regole(s, b, prodotto_s, canonico))
    return esiti


def _esito_discordante(s: dict, b: dict, prodotto_s: str, discordanti: list[dict]) -> dict:
    campo_prodotto = next((d for d in discordanti if d["campo"] == "prodotto"), None)
    prodotti = ({_famiglia(v) for v in campo_prodotto["valori"].values()} if campo_prodotto
                else {_famiglia(b.get("prodotto"))})
    descrizione = _descrivi_discordanze(discordanti)
    if not prodotto_s:
        return _esito(s, b, DA_VERIFICARE, "prodotto del server non registrato",
                      _fonte(b, f"fonti discordanti: {descrizione}; inventario: prodotto"))
    if _stesso_prodotto(prodotto_s, b, prodotti):
        return _esito(s, b, DA_VERIFICARE, f"fonti discordanti, nessuna fonte scelta: {descrizione}",
                      _fonte(b, f"fonti discordanti: {descrizione}; inventario: prodotto"))
    return _esito(s, b, NON_COLPITO,
                  f"il server è {prodotto_s}, il bollettino riguarda {' / '.join(sorted(prodotti))}",
                  _fonte(b, "Prodotto; inventario: prodotto"))


def _esito_regole(s: dict, b: dict, prodotto_s: str, canonico: str) -> dict:
    """Regole delle tappe 2 e 5, con il prodotto dell'inventario portato al nome canonico."""
    if not canonico:
        da_usare = None  # prodotto vuoto: ci pensa correla_coppia (da verificare)
    elif _norm_nome(canonico) != _norm_nome(prodotto_s):
        da_usare = canonico  # alias riconosciuto con alias.csv
    elif _norm_nome(prodotto_s) != _famiglia(b.get("prodotto")) and _stesso_prodotto(prodotto_s, b, set()):
        da_usare = b["prodotto"]  # senza alias.csv: alias trasportato da prepara (nomi_prodotto)
    else:
        da_usare = None
    e = correla_coppia({**s, "prodotto": da_usare} if da_usare else s, b)
    e["fonte"] = e["fonte"].replace(b["id"], _id_con_fonti(b), 1)
    if da_usare:
        e["motivo"] += f" (prodotto dell'inventario «{prodotto_s}» riconosciuto come alias di {da_usare})"
    return e
