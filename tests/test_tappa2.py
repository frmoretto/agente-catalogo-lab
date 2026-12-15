from conftest import DATA, attesi

def _esiti():
    from vuln.dati import carica_inventario, carica_bollettini
    from vuln.correlazione import correla
    return correla(carica_inventario(DATA / "inventario.csv"), carica_bollettini(DATA / "bollettini"))

def test_tappa2_esiti_attesi():
    got = {(e["server"], e["bollettino"]): e["stato"] for e in _esiti()}
    for a in attesi():
        assert got[(a["server"], a["bollettino"])] == a["stato"], a

def test_tappa2_confine_versione_corretta():
    got = {(e["server"], e["bollettino"]): e["stato"] for e in _esiti()}
    assert got[("pg-report-01", "CVE-FITTIZIA-01")] == "non colpito"

def test_tappa2_mai_indovinare():
    got = {(e["server"], e["bollettino"]): e for e in _esiti()}
    for b in ("CVE-FITTIZIA-01", "CVE-FITTIZIA-02", "CVE-FITTIZIA-03"):
        assert got[("pg-test-07", b)]["stato"] == "da verificare"

def test_tappa2_fonte_sempre_presente():
    for e in _esiti():
        assert e["bollettino"] in e["fonte"] and e["motivo"]

def test_tappa2_report():
    from vuln.report import genera_report
    r = genera_report(_esiti())
    assert r.index("CVE-FITTIZIA-01") < r.index("CVE-FITTIZIA-02")   # gravità alta prima
    assert "pg-test-07" in r.split("da verificare")[-1] or "da verificare" in r.lower()
