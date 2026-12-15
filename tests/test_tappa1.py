from conftest import DATA

def test_tappa1_parse_versione():
    from vuln.versioni import parse_versione
    assert parse_versione("16.4") == (16, 4)
    assert parse_versione("14.11") == (14, 11)
    assert parse_versione("") is None
    assert parse_versione(None) is None

def test_tappa1_confronto_numerico():
    from vuln.versioni import parse_versione
    assert parse_versione("16.10") > parse_versione("16.9")

def test_tappa1_intervalli():
    from vuln.versioni import in_intervallo
    assert in_intervallo("16.3", "15.0-15.7, 16.0-16.3")
    assert not in_intervallo("16.4", "15.0-15.7, 16.0-16.3")   # già corretta
    assert in_intervallo("15.0", "15.0-15.7")                  # estremo incluso
    assert in_intervallo("2.0", "<2.1")
    assert not in_intervallo("2.1", "<2.1")

def test_tappa1_dati():
    from vuln.dati import carica_inventario, carica_bollettini
    inv = carica_inventario(DATA / "inventario.csv")
    assert len(inv) == 6
    t7 = [s for s in inv if s["server"] == "pg-test-07"][0]
    assert not t7["versione"]
    bol = {b["id"]: b for b in carica_bollettini(DATA / "bollettini")}
    assert set(bol) == {"CVE-FITTIZIA-01", "CVE-FITTIZIA-02", "CVE-FITTIZIA-03"}
    assert bol["CVE-FITTIZIA-03"]["piattaforma"] == "Windows"
    assert bol["CVE-FITTIZIA-01"]["gravita"] == "alta"
