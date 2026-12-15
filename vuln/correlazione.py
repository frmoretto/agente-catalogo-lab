"""Correlazione deterministica tra server dell'inventario e bollettini.

Ogni esito: server, bollettino, stato (colpito | non colpito | da verificare),
motivo, fonte (id del bollettino e campi usati), gravita.

Ordine delle regole (SPEC, tappe 2 e 5):
  1. prodotto del server == prodotto del bollettino, altrimenti non colpito
  2. i campi "(aggiornamento)" sostituiscono il campo base
  3. versione in "Non analizzate" -> da verificare (mai non colpito)
  -  versione negli intervalli colpiti, piattaforma
  4. condizioni parametro=valore
  5. backport dichiarato dal fornitore -> da verificare
Dato necessario mancante -> da verificare, mai indovinare.
"""
from __future__ import annotations

import re

from .versioni import in_intervallo, parse_versione

COLPITO = "colpito"
NON_COLPITO = "non colpito"
DA_VERIFICARE = "da verificare"

PRODOTTO_PREDEFINITO = "PostgreSQL"
SUFFISSO_AGGIORNAMENTO = "_(aggiornamento)"

# nome leggibile dei campi del bollettino, per la fonte
_NOMI_CAMPI = {
    "prodotto": "Prodotto",
    "versioni_colpite": "Versioni colpite",
    "corretta_in": "Corretta in",
    "piattaforma": "Piattaforma",
    "condizioni": "Condizioni",
    "non_analizzate": "Non analizzate",
}

_CONDIZIONE = re.compile(r"^\s*([A-Za-z_][\w.]*)\s*=\s*(\S+)\s*$")
_BACKPORT = re.compile(r"backport:\s*([^\s;,()]+)", re.IGNORECASE)


def campo(bol: dict, chiave: str) -> tuple[str, str, bool]:
    """Valore effettivo di un campo: (valore, nome del campo usato, da aggiornamento?)."""
    nome = _NOMI_CAMPI.get(chiave, chiave)
    agg = (bol.get(chiave + SUFFISSO_AGGIORNAMENTO) or "").strip()
    if agg:
        return agg, f"{nome} (aggiornamento)", True
    return (bol.get(chiave) or "").strip(), nome, False


def parse_estensioni(campo_inv: str) -> dict[str, str] | None:
    """'pg_a 2.0; pg_b' -> {'pg_a': '2.0', 'pg_b': ''}; 'nessuna' -> {}; vuoto -> None."""
    campo_inv = (campo_inv or "").strip()
    if not campo_inv:
        return None
    if campo_inv.lower() == "nessuna":
        return {}
    risultato = {}
    for voce in campo_inv.split(";"):
        parti = voce.strip().split(None, 1)
        if parti:
            risultato[parti[0]] = parti[1].strip() if len(parti) > 1 else ""
    return risultato


def parse_parametri(campo_inv: str) -> dict[str, str]:
    """'a=on;b=off' -> {'a': 'on', 'b': 'off'}; vuoto -> {} (nessun parametro registrato)."""
    risultato = {}
    for voce in re.split(r"[;,]", campo_inv or ""):
        if "=" in voce:
            k, v = voce.split("=", 1)
            if k.strip():
                risultato[k.strip()] = v.strip()
    return risultato


def parse_condizioni(testo: str) -> list[tuple[str, str]]:
    """Solo condizioni verificabili 'parametro=valore'. Testo libero o 'nessuna' -> []."""
    voci = [v for v in re.split(r"[;,]", testo or "") if v.strip()]
    coppie = [m for m in (_CONDIZIONE.match(v) for v in voci) if m is not None]
    if not voci or len(coppie) != len(voci):
        return []
    return [(m.group(1), m.group(2)) for m in coppie]


class _Valutazione:
    def __init__(self, server: dict, bol: dict):
        self.server = server
        self.bol = bol
        self.campi: list[str] = []

    def usa(self, *campi: str) -> None:
        for c in campi:
            if c not in self.campi:
                self.campi.append(c)

    def esito(self, stato: str, motivo: str) -> dict:
        return {
            "server": self.server["server"],
            "bollettino": self.bol["id"],
            "stato": stato,
            "motivo": motivo,
            "fonte": f"{self.bol['id']}: " + ", ".join(self.campi),
            "gravita": (self.bol.get("gravita") or "").strip(),
        }


def _piattaforma(server: dict, piatt: str):
    """True/False se determinabile, None se manca il sistema del server."""
    if piatt.lower() == "tutte":
        return True
    sistema = (server.get("sistema") or "").strip()
    if not sistema:
        return None
    return piatt.lower() in sistema.lower()


def _valuta(server: dict, bol: dict) -> dict:
    v = _Valutazione(server, bol)
    prodotto_bol, nome_prodotto, _ = campo(bol, "prodotto")
    estensione = prodotto_bol.lower().startswith("estensione")
    nome_est = prodotto_bol.split(None, 1)[1].strip() if estensione and " " in prodotto_bol else ""

    # 1. prodotto
    v.usa(nome_prodotto)
    if "prodotto" in server:
        v.usa("inventario.prodotto")
        prodotto_srv = (server.get("prodotto") or "").strip()
        if not prodotto_srv:
            return v.esito(DA_VERIFICARE, "prodotto del server non registrato")
    else:
        prodotto_srv = PRODOTTO_PREDEFINITO
    prodotto_atteso = PRODOTTO_PREDEFINITO if estensione else prodotto_bol
    if prodotto_srv.lower() != prodotto_atteso.lower():
        return v.esito(NON_COLPITO,
                       f"il bollettino riguarda {prodotto_bol}, il server è {prodotto_srv}")

    # 2. campi (aggiornamento)
    spec, nome_spec, agg = campo(bol, "versioni_colpite")
    piatt, nome_piatt, agg_piatt = campo(bol, "piattaforma")
    piatt = piatt or "tutte"
    nota_agg = " [da aggiornamento del bollettino]" if agg else ""
    sul_piatt = _piattaforma(server, piatt)

    # versione rilevante: del server o dell'estensione
    if estensione:
        v.usa("inventario.estensioni")
        estensioni = parse_estensioni(server.get("estensioni", ""))
        if estensioni is None:
            return v.esito(DA_VERIFICARE,
                           f"estensioni non registrate: impossibile sapere se {nome_est} è installata")
        if nome_est not in estensioni:
            return v.esito(NON_COLPITO, f"estensione {nome_est} non installata")
        ver = estensioni[nome_est]
        oggetto = f"{nome_est} {ver}"
        if parse_versione(ver) is None:
            return v.esito(DA_VERIFICARE, f"{nome_est} installata ma versione non registrata")
    else:
        v.usa("inventario.versione")
        ver = server.get("versione", "")
        oggetto = f"versione {ver}"
        if parse_versione(ver) is None:
            if sul_piatt is False:
                v.usa(nome_piatt, "inventario.sistema")
                return v.esito(NON_COLPITO,
                               f"piattaforma {piatt} non corrisponde a {server.get('sistema')}")
            return v.esito(DA_VERIFICARE, "versione non registrata")

    # 3. non analizzate
    non_analizzate, nome_na, _ = campo(bol, "non_analizzate")
    if non_analizzate and in_intervallo(ver, non_analizzate):
        v.usa(nome_na)
        return v.esito(DA_VERIFICARE,
                       f"{oggetto} fuori supporto, non analizzata dal bollettino "
                       f"(non analizzate: {non_analizzate})")

    # intervalli colpiti
    v.usa(nome_spec)
    if not in_intervallo(ver, spec):
        return v.esito(NON_COLPITO, f"{oggetto} fuori da versioni colpite ({spec}){nota_agg}")
    etichetta = f"{oggetto} in versioni colpite ({spec}){nota_agg}"

    # piattaforma
    v.usa(nome_piatt)
    if piatt.lower() != "tutte":
        v.usa("inventario.sistema")
    if sul_piatt is None:
        return v.esito(DA_VERIFICARE, f"{etichetta}, ma sistema non registrato (piattaforma {piatt})")
    if sul_piatt is False:
        return v.esito(NON_COLPITO,
                       f"{etichetta}, ma piattaforma {piatt} non corrisponde a {server.get('sistema')}")
    etichetta += f", piattaforma {piatt}" + (" [da aggiornamento]" if agg_piatt else "")

    # 4. condizioni parametro=valore
    testo_cond, nome_cond, _ = campo(bol, "condizioni")
    condizioni = parse_condizioni(testo_cond)
    if condizioni:
        v.usa(nome_cond, "inventario.parametri")
        parametri = parse_parametri(server.get("parametri", ""))
        for param, valore in condizioni:
            if param not in parametri:
                return v.esito(DA_VERIFICARE,
                               f"{etichetta}; condizione {param}={valore}: parametro non registrato")
            if parametri[param].lower() != valore.lower():
                return v.esito(NON_COLPITO,
                               f"{etichetta}; condizione non soddisfatta: "
                               f"{param}={parametri[param]} (richiesto {valore})")
        etichetta += "; condizione soddisfatta: " + ", ".join(f"{p}={x}" for p, x in condizioni)

    # 5. backport dichiarato dal fornitore
    dichiarati = {m.group(1).upper() for m in _BACKPORT.finditer(server.get("note", "") or "")}
    if bol["id"].upper() in dichiarati:
        v.usa("inventario.note")
        return v.esito(DA_VERIFICARE,
                       f"{etichetta}; correzione dichiarata dal fornitore, da confermare "
                       f"(note: {server.get('note')})")

    return v.esito(COLPITO, etichetta)


def correla(inventario: list[dict], bollettini: list[dict]) -> list[dict]:
    return [_valuta(s, b) for b in bollettini for s in inventario]
