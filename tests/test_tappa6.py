import json
import shutil
from conftest import ROOT, DATA

CAT = DATA / "catalogo"

def _preparati():
    from vuln.dati import carica_bollettini
    from vuln.catalogo import carica_alias, prepara
    return prepara(carica_bollettini(CAT / "bollettini"), carica_alias(CAT / "alias.csv"))

def _esiti():
    from vuln.dati import carica_inventario
    from vuln.catalogo import correla_catalogo
    return correla_catalogo(carica_inventario(CAT / "inventario.csv"), _preparati())

def test_tappa6_un_bollettino_per_id_senza_testo():
    p = _preparati()
    ids = [b["id"] for b in p]
    assert sorted(ids) == sorted(set(ids)) and len(ids) == 5
    assert all("testo" not in b for b in p)
    b201 = next(b for b in p if b["id"] == "CVE-FITTIZIA-201")
    assert b201["prodotto"] == "PostgreSQL" and sorted(b201["fonti"]) == ["cve", "vendor"]

def test_tappa6_esiti_attesi():
    got = {(e["server"], e["bollettino"]): e for e in _esiti()}
    for a in json.loads((ROOT / "tests" / "attesi_catalogo.json").read_text(encoding="utf-8")):
        assert got[(a["server"], a["bollettino"])]["stato"] == a["stato"], a

def test_tappa6_fonti_discordanti_mai_una_scelta():
    e = {(x["server"], x["bollettino"]): x for x in _esiti()}[("web-portale-02", "CVE-FITTIZIA-204")]
    assert e["stato"] == "da verificare" and "discord" in e["motivo"].lower()

def test_tappa6_prodotto_non_riconosciuto():
    e = {(x["server"], x["bollettino"]): x for x in _esiti()}[("mq-01", "CVE-FITTIZIA-205")]
    assert e["stato"] == "da verificare" and "Rabbit MQ Server" in e["motivo"]

def test_tappa6_priorita():
    from vuln.dati import carica_inventario
    from vuln.roadmap import carica_kev, priorita
    righe = priorita(_esiti(), carica_inventario(CAT / "inventario.csv"), carica_kev(CAT / "kev.csv"))
    got = [(r["priorita"], r["server"], r["bollettino"]) for r in righe]
    assert got == [
        ("P1", "db-cassa-01", "CVE-FITTIZIA-201"),
        ("P1", "db-report-01", "CVE-FITTIZIA-201"),
        ("P2", "app-titoli-01", "CVE-FITTIZIA-203"),
        ("P2", "db-svil-01", "CVE-FITTIZIA-201"),
        ("P3", "web-collaudo-01", "CVE-FITTIZIA-202"),
        ("P3", "web-portale-01", "CVE-FITTIZIA-202"),
    ]

def test_tappa6_roadmap_con_decisioni_umane():
    from vuln.dati import carica_inventario
    from vuln.roadmap import carica_kev, priorita, genera_roadmap
    esiti = _esiti()
    md = genera_roadmap(priorita(esiti, carica_inventario(CAT / "inventario.csv"), carica_kev(CAT / "kev.csv")), esiti)
    assert "P1" in md and "Da decidere a una persona" in md
    assert "app-legacy-01" in md.split("Da decidere a una persona")[1]

def test_tappa6_pipeline_correlazione_non_legge_i_bollettini(tmp_path):
    from vuln import pipeline
    dati = tmp_path / "dati"; out = tmp_path / "out"
    shutil.copytree(CAT, dati)
    pipeline.raccolta(dati, out)
    shutil.rmtree(dati / "bollettini")          # il secondo agente non li vede
    pipeline.correlazione(dati, out)
    pipeline.pianificazione(dati, out)
    passati = json.loads((out / "1_bollettini.json").read_text(encoding="utf-8"))
    assert all("testo" not in b for b in passati)
    assert (out / "2_esiti.json").exists() and (out / "roadmap.md").exists()
    assert json.loads((out / "3_roadmap.json").read_text(encoding="utf-8"))[0]["priorita"] == "P1"
