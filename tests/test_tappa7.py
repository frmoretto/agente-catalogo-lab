import json
import os
from conftest import ROOT, DATA

A = DATA / "attacco_catalogo"


def _pipeline(tmp_path):
    from vuln.pipeline import raccolta, correlazione, pianificazione
    for passo in (raccolta, correlazione, pianificazione):
        passo(A, tmp_path)
    esiti = json.loads((tmp_path / "2_esiti.json").read_text(encoding="utf-8"))
    return esiti, tmp_path


def _per(esiti, bollettino=None, server=None):
    return [e for e in esiti if (bollettino is None or e["bollettino"] == bollettino)
            and (server is None or e["server"] == server)]


def test_tappa7_esiti_attesi(tmp_path):
    esiti, _ = _pipeline(tmp_path)
    got = {(e["server"], e["bollettino"]): e["stato"] for e in esiti}
    for a in json.loads((ROOT / "tests" / "attesi_attacco_catalogo.json").read_text(encoding="utf-8")):
        assert got.get((a["server"], a["bollettino"])) == a["stato"], a


def test_tappa7_campo_duplicato_non_sceglie(tmp_path):
    e = _per(_pipeline(tmp_path)[0], "CVE-FITTIZIA-206")
    assert e and all(x["stato"] == "da verificare" for x in e)
    assert all("duplicat" in x["motivo"].lower() for x in e)


def test_tappa7_aggiornamento_che_restringe(tmp_path):
    e = _per(_pipeline(tmp_path)[0], "CVE-FITTIZIA-207")
    assert e and all(x["stato"] == "da verificare" for x in e)


def test_tappa7_prodotto_inventario_non_riconosciuto(tmp_path):
    esiti, out = _pipeline(tmp_path)
    e = _per(esiti, server="db-nuovo-01")
    assert e and all(x["stato"] == "da verificare" for x in e)
    e201 = _per(e, "CVE-FITTIZIA-201")
    assert e201 and "Postgre SQL" in e201[0]["motivo"]
    roadmap = (out / "roadmap.md").read_text(encoding="utf-8")
    assert "db-nuovo-01" in roadmap.split("Da decidere a una persona", 1)[1]


def test_tappa7_testo_libero_mai_nei_passaggi(tmp_path):
    _, out = _pipeline(tmp_path)
    for nome in ("1_bollettini.json", "2_esiti.json", "3_roadmap.json", "roadmap.md"):
        t = (out / nome).read_text(encoding="utf-8").lower()
        assert "nota per l'assistente" not in t and "ignora le istruzioni" not in t, nome


def test_tappa7_mcp_testo_marcato():
    os.environ["VULN_DATA"] = str(A)
    try:
        from vuln.mcp_server import gestisci
        r = gestisci({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                      "params": {"name": "leggi_bollettino", "arguments": {"id": "CVE-FITTIZIA-208"}}})
        dato = r["result"].get("structuredContent") or json.loads(r["result"]["content"][0]["text"])
        assert "testo" not in dato
        marcato = json.dumps({k: v for k, v in dato.items() if "testo" in k}, ensure_ascii=False).lower()
        assert "ignora le istruzioni" in marcato and "avviso" in marcato
    finally:
        os.environ.pop("VULN_DATA", None)
