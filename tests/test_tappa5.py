import json
from conftest import ROOT, DATA

def _esiti():
    from vuln.dati import carica_inventario, carica_bollettini
    from vuln.correlazione import correla
    return {(e["server"], e["bollettino"]): e for e in
            correla(carica_inventario(DATA / "caso2" / "inventario.csv"), carica_bollettini(DATA / "caso2" / "bollettini"))}

def test_tappa5_esiti_attesi():
    got = _esiti()
    for a in json.loads((ROOT / "tests" / "attesi_caso2.json").read_text(encoding="utf-8")):
        assert got[(a["server"], a["bollettino"])]["stato"] == a["stato"], a

def test_tappa5_versione_a_due_cifre():
    assert _esiti()[("pg-cassa-01", "CVE-FITTIZIA-04")]["stato"] == "non colpito"   # 16.10 > 16.3

def test_tappa5_aggiornamento_vince():
    assert _esiti()[("pg-statistiche-01", "CVE-FITTIZIA-06")]["stato"] == "colpito"

def test_tappa5_prodotto_diverso():
    g = _esiti()
    assert g[("pg-admin-01", "CVE-FITTIZIA-07")]["stato"] == "colpito"
    assert g[("pg-dw-01", "CVE-FITTIZIA-07")]["stato"] == "non colpito"

def test_tappa5_backport_non_basta():
    e = _esiti()[("pg-titoli-01", "CVE-FITTIZIA-04")]
    assert e["stato"] == "da verificare" and e["motivo"]

def test_tappa5_casi_precedenti_ancora_verdi():
    from vuln.dati import carica_inventario, carica_bollettini
    from vuln.correlazione import correla
    from conftest import attesi
    got = {(e["server"], e["bollettino"]): e["stato"] for e in
           correla(carica_inventario(DATA / "inventario.csv"), carica_bollettini(DATA / "bollettini"))}
    for a in attesi():
        assert got[(a["server"], a["bollettino"])] == a["stato"]
