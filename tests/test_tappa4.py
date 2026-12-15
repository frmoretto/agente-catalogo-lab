import json
from conftest import attesi

def test_tappa4_accetta_il_giusto():
    from vuln.verificatore import verifica
    assert verifica(attesi(), attesi())["superata"] is True

def test_tappa4_respinge_lo_sbagliato():
    from vuln.verificatore import verifica
    sbagliato = [dict(a) for a in attesi()]
    for a in sbagliato:
        if a["server"] == "pg-report-01" and a["bollettino"] == "CVE-FITTIZIA-01":
            a["stato"] = "colpito"
    v = verifica(sbagliato, attesi())
    assert v["superata"] is False and v["differenze"]

def test_tappa4_respinge_server_mancante():
    from vuln.verificatore import verifica
    mancante = [a for a in attesi() if a["server"] != "pg-sviluppo-03"]
    assert verifica(mancante, attesi())["superata"] is False

def test_tappa4_registro_a_sola_aggiunta(tmp_path):
    from vuln.verificatore import verifica, registra
    p = tmp_path / "registro.jsonl"
    registra(verifica(attesi(), attesi()), p)
    prima = p.read_text(encoding="utf-8")
    registra(verifica(attesi(), attesi()), p)
    dopo = p.read_text(encoding="utf-8")
    assert dopo.startswith(prima) and len(dopo.splitlines()) == 2
    json.loads(dopo.splitlines()[-1])
