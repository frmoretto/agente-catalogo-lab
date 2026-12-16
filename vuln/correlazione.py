"""Correlazione deterministica tra inventario e bollettini.

Per ogni coppia (server, bollettino) uno stato tra `colpito`, `non colpito`,
`da verificare`, con motivo e fonte. Se manca un dato che serve alla regola
il risultato è `da verificare`: mai indovinare.

Regole applicate in quest'ordine (SPEC, tappe 2 e 5):
  0. campi `(aggiornamento)` sostituiscono il campo base;
  1. prodotto del server uguale a quello del bollettino, altrimenti non colpito;
  2. versione (del server o dell'estensione) nota, altrimenti da verificare;
  3. fuori intervallo: sotto `Non analizzate` -> da verificare, altrimenti non colpito;
  4. piattaforma;
  5. condizioni `parametro=valore`;
  6. `backport:<id>` dichiarato nelle note -> da verificare;
  7. colpito.
"""
from __future__ import annotations

import re

from .versioni import contenuto, in_intervallo, parse_versione

COLPITO = "colpito"
NON_COLPITO = "non colpito"
DA_VERIFICARE = "da verificare"

PREFISSO_ESTENSIONE = "estensione "
PRODOTTO_PREDEFINITO = "PostgreSQL"
SUFFISSO_AGGIORNAMENTO = "_aggiornamento"

ETICHETTE = {
    "prodotto": "Prodotto",
    "versioni_colpite": "Versioni colpite",
    "corretta_in": "Corretta in",
    "piattaforma": "Piattaforma",
    "condizioni": "Condizioni",
    "non_analizzate": "Non analizzate",
}

_BACKPORT = re.compile(r"backport:\s*([^\s;,()]+)", re.IGNORECASE)


class _Decisione(Exception):
    """Interrompe la catena di regole con uno stato e un motivo."""

    def __init__(self, stato: str, motivo: str):
        super().__init__(motivo)
        self.stato = stato
        self.motivo = motivo


def campi_effettivi(bollettino: dict) -> tuple[dict, list[str]]:
    """Il bollettino con i campi `(aggiornamento)` al posto di quelli base, e l'elenco dei campi sostituiti."""
    effettivo = dict(bollettino)
    aggiornati = []
    for chiave, valore in bollettino.items():
        if chiave.endswith(SUFFISSO_AGGIORNAMENTO) and str(valore or "").strip():
            base = chiave[: -len(SUFFISSO_AGGIORNAMENTO)]
            effettivo[base] = str(valore).strip()
            aggiornati.append(base)
    return effettivo, aggiornati


class _Contesto:
    """Tiene traccia dei campi consultati, per citare la fonte."""

    def __init__(self, server: dict, bollettino: dict):
        self.server = server
        self.originale = bollettino
        self.b, self.aggiornati = campi_effettivi(bollettino)
        self.campi_bollettino: list[str] = []
        self.campi_inventario: list[str] = []

    def campo(self, chiave: str) -> str:
        if chiave not in self.campi_bollettino:
            self.campi_bollettino.append(chiave)
        return str(self.b.get(chiave) or "").strip()

    def dato(self, chiave: str) -> str:
        if chiave not in self.campi_inventario:
            self.campi_inventario.append(chiave)
        return str(self.server.get(chiave) or "").strip()

    def etichetta(self, chiave: str) -> str:
        nome = ETICHETTE.get(chiave, chiave)
        return f"{nome} (aggiornamento)" if chiave in self.aggiornati else nome

    def fonte(self) -> str:
        parti = [f"{self.etichetta(k)}: {self.b.get(k) or '(vuoto)'}" for k in self.campi_bollettino]
        testo = f"{self.b.get('id', '?')} ({'; '.join(parti)})"
        if self.campi_inventario:
            testo += f"; inventario: {', '.join(self.campi_inventario)}"
        return testo

    def nota_aggiornamento(self) -> str:
        usati = [k for k in self.aggiornati if k in self.campi_bollettino]
        if not usati:
            return ""
        return " (secondo l'aggiornamento del bollettino: " + ", ".join(
            f"{self.etichetta(k)} {self.b[k]} al posto di {self.originale.get(k) or '(vuoto)'}"
            for k in usati) + ")"


def _coppie_chiave_valore(testo: str) -> tuple[dict[str, str], list[str]]:
    """'a=b; c=d, testo' -> ({'a': 'b', 'c': 'd'}, ['testo'])."""
    coppie, liberi = {}, []
    for parte in re.split(r"[;,]", testo or ""):
        parte = parte.strip()
        if not parte:
            continue
        if "=" in parte:
            k, v = parte.split("=", 1)
            coppie[k.strip().lower()] = v.strip()
        else:
            liberi.append(parte)
    return coppie, liberi


def _estensioni(campo: str) -> dict[str, str]:
    """'pg_a 1.0; pg_b' -> {'pg_a': '1.0', 'pg_b': ''}."""
    risultato = {}
    for voce in campo.split(";"):
        parti = voce.split()
        if parti:
            risultato[parti[0].lower()] = " ".join(parti[1:])
    return risultato


def _regola_prodotto(c: _Contesto) -> tuple[str, str | None]:
    """Restituisce (descrizione, nome estensione o None); solleva _Decisione se non si applica."""
    prodotto_b = c.campo("prodotto")
    if not prodotto_b:
        raise _Decisione(DA_VERIFICARE, "prodotto del bollettino non indicato")
    estensione = None
    famiglia = prodotto_b
    if prodotto_b.lower().startswith(PREFISSO_ESTENSIONE):
        estensione = prodotto_b[len(PREFISSO_ESTENSIONE):].strip()
        if not estensione:
            raise _Decisione(DA_VERIFICARE, f"estensione del bollettino non indicata: {prodotto_b!r}")
        famiglia = PRODOTTO_PREDEFINITO
    if "prodotto" in c.server:
        prodotto_s = c.dato("prodotto")
        if not prodotto_s:
            raise _Decisione(DA_VERIFICARE, "prodotto del server non registrato")
    else:
        prodotto_s = PRODOTTO_PREDEFINITO
    if prodotto_s.lower() != famiglia.lower():
        raise _Decisione(NON_COLPITO, f"il server è {prodotto_s}, il bollettino riguarda {prodotto_b}")
    return prodotto_s, estensione


def _versione_da_valutare(c: _Contesto, prodotto: str, estensione: str | None) -> tuple[str, str]:
    """(descrizione, versione testuale); solleva _Decisione se manca un dato."""
    if estensione is None:
        versione = c.dato("versione")
        if not versione:
            raise _Decisione(DA_VERIFICARE, f"versione {prodotto} non registrata")
        return f"{prodotto} {versione}", versione
    campo = c.dato("estensioni")
    if not campo:
        raise _Decisione(DA_VERIFICARE, "estensioni del server non registrate")
    if campo.lower() == "nessuna":
        raise _Decisione(NON_COLPITO, "il server non ha estensioni")
    installate = _estensioni(campo)
    if estensione.lower() not in installate:
        raise _Decisione(NON_COLPITO, f"estensione {estensione} non installata")
    versione = installate[estensione.lower()]
    if not versione:
        raise _Decisione(DA_VERIFICARE, f"versione dell'estensione {estensione} non registrata")
    return f"{estensione} {versione}", versione


def _regola_intervallo(c: _Contesto, descrizione: str, versione_txt: str) -> str:
    versione = parse_versione(versione_txt)
    if versione is None:
        raise _Decisione(DA_VERIFICARE, f"versione non leggibile: {descrizione}")
    spec = c.campo("versioni_colpite")
    try:
        colpita = in_intervallo(versione, spec)
    except ValueError as e:
        raise _Decisione(DA_VERIFICARE, f"versioni colpite del bollettino non leggibili ({e})")
    if colpita:
        return f"{descrizione} in {spec}"
    non_analizzate = str(c.b.get("non_analizzate") or "").strip()
    if non_analizzate:
        c.campo("non_analizzate")
        try:
            sotto = in_intervallo(versione, non_analizzate)
        except ValueError as e:
            raise _Decisione(DA_VERIFICARE, f"campo Non analizzate non leggibile ({e})")
        if sotto:
            raise _Decisione(DA_VERIFICARE,
                             f"{descrizione} fuori supporto, non analizzata dal bollettino (Non analizzate: {non_analizzate})")
    raise _Decisione(NON_COLPITO, f"{descrizione} fuori da {spec}")


def _regola_piattaforma(c: _Contesto) -> str:
    piattaforma = c.campo("piattaforma")
    if not piattaforma:
        raise _Decisione(DA_VERIFICARE, "piattaforma del bollettino non indicata")
    if piattaforma.lower() == "tutte":
        return ""
    sistema = c.dato("sistema")
    if not sistema:
        raise _Decisione(DA_VERIFICARE, f"bollettino solo per {piattaforma}, sistema del server non registrato")
    if piattaforma.lower() not in sistema.lower():
        raise _Decisione(NON_COLPITO, f"bollettino solo per {piattaforma}, il server usa {sistema}")
    return f", sistema {sistema} compreso in {piattaforma}"


def _regola_condizioni(c: _Contesto) -> str:
    condizioni = str(c.b.get("condizioni") or "").strip()
    if not condizioni or condizioni.lower() == "nessuna":
        return ""
    c.campo("condizioni")
    richieste, libere = _coppie_chiave_valore(condizioni)
    nota = ""
    if richieste:
        parametri, _ = _coppie_chiave_valore(c.dato("parametri"))
        mancanti = []
        for nome, valore in richieste.items():
            if nome not in parametri:
                mancanti.append(nome)
            elif parametri[nome].lower() != valore.lower():
                raise _Decisione(NON_COLPITO,
                                 f"condizione non soddisfatta: {nome}={parametri[nome]} sul server, "
                                 f"il bollettino richiede {nome}={valore}")
        if mancanti:
            raise _Decisione(DA_VERIFICARE,
                             f"versione colpita, ma il parametro {', '.join(mancanti)} non è registrato "
                             f"(condizione: {condizioni})")
        nota += ", condizione " + ", ".join(f"{k}={v}" for k, v in richieste.items()) + " soddisfatta"
    if libere:
        nota += "; condizione da controllare a mano: " + ", ".join(libere)
    return nota


def _regola_backport(c: _Contesto) -> None:
    id_ = str(c.b.get("id") or "").strip()
    note = str(c.server.get("note") or "")
    if not id_ or not note:
        return
    dichiarati = {m.upper() for m in _BACKPORT.findall(note)}
    if id_.upper() in dichiarati:
        c.dato("note")
        raise _Decisione(DA_VERIFICARE,
                         f"versione colpita; correzione dichiarata dal fornitore, da confermare (note: {note.strip()})")


def bollettino_ambiguo(bollettino: dict) -> tuple[str, str] | None:
    """(motivo, fonte) se il bollettino va a una persona per intero (tappa 7), altrimenti None."""
    id_ = bollettino.get("id", "?")
    duplicati = bollettino.get("campi_duplicati") or []
    if duplicati:
        nomi = ", ".join(ETICHETTE.get(k, k) for k in duplicati)
        return (f"bollettino ambiguo: campo {nomi} duplicato, nessun valore scelto",
                f"{id_} (campi duplicati nell'intestazione: {nomi})")
    base = str(bollettino.get("versioni_colpite") or "").strip()
    aggiornamento = str(bollettino.get("versioni_colpite" + SUFFISSO_AGGIORNAMENTO) or "").strip()
    if aggiornamento:
        fonte = f"{id_} (Versioni colpite: {base or '(vuoto)'}; Versioni colpite (aggiornamento): {aggiornamento})"
        try:
            allarga = contenuto(base, aggiornamento)
        except ValueError as e:
            return f"aggiornamento delle versioni colpite non confrontabile con il campo base ({e}), da confermare", fonte
        if not allarga:
            return (f"aggiornamento che riduce le versioni colpite, da confermare "
                    f"({base} -> {aggiornamento})", fonte)
    return None


def correla_coppia(server: dict, bollettino: dict) -> dict:
    ambiguo = bollettino_ambiguo(bollettino)
    if ambiguo:
        return {"server": server.get("server", ""), "bollettino": bollettino.get("id", ""),
                "stato": DA_VERIFICARE, "motivo": ambiguo[0], "fonte": ambiguo[1],
                "gravita": bollettino.get("gravita", "")}
    c = _Contesto(server, bollettino)
    try:
        prodotto, estensione = _regola_prodotto(c)
        c.campo("versioni_colpite")  # la regola che si sta applicando: sempre citata
        descrizione, versione = _versione_da_valutare(c, prodotto, estensione)
        motivo = _regola_intervallo(c, descrizione, versione)
        motivo += _regola_piattaforma(c)
        motivo += _regola_condizioni(c)
        _regola_backport(c)
        stato = COLPITO
    except _Decisione as d:
        stato, motivo = d.stato, d.motivo
    motivo += c.nota_aggiornamento()
    return {
        "server": server.get("server", ""),
        "bollettino": c.b.get("id", ""),
        "stato": stato,
        "motivo": motivo,
        "fonte": c.fonte(),
        "gravita": c.b.get("gravita", ""),
    }


def correla(inventario: list[dict], bollettini: list[dict]) -> list[dict]:
    """Un esito per ogni coppia (server, bollettino), in ordine bollettino poi inventario."""
    return [correla_coppia(s, b) for b in bollettini for s in inventario]
