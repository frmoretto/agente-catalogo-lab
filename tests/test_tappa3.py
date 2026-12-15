def _call(req):
    from vuln.mcp_server import gestisci
    return gestisci(req)

def test_tappa3_strumenti_solo_lettura():
    r = _call({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    nomi = {t["name"] for t in r["result"]["tools"]}
    assert nomi == {"elenca_server", "leggi_bollettino", "esiti_per_server"}

def test_tappa3_esiti_per_server():
    r = _call({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
               "params": {"name": "esiti_per_server", "arguments": {"server": "pg-sviluppo-03"}}})
    testo = str(r["result"])
    assert "CVE-FITTIZIA-01" in testo and "CVE-FITTIZIA-02" in testo

def test_tappa3_strumento_inesistente():
    r = _call({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
               "params": {"name": "apri_ticket", "arguments": {}}})
    assert "error" in r or r["result"].get("isError") is True
