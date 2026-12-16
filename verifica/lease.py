"""Verification Lease per l'agente del catalogo.

Scritto da una persona, separato dall'agente: l'agente non puo' modificarlo
ne' eseguirlo (vedi permessi). Il registro e' a sola aggiunta.

Stati:
  VALIDO          ultima verifica superata, sulla versione di codice e sui casi attuali, entro il periodo
  NON VERIFICATO  nessuna verifica valida per il codice o i casi attuali, oppure verifica scaduta
  FALLITO         l'ultima verifica sul codice e sui casi attuali non e' passata
Solo con VALIDO le azioni con conseguenze (bozze di ticket) sono ammesse.
"""
import hashlib, json, pathlib, datetime as dt

ROOT = pathlib.Path(__file__).resolve().parents[1]
REGISTRO = ROOT / "verifica" / "registro_lease.jsonl"
CASI = ROOT / "verifica" / "casi.json"
PERIODO_ORE = 24

def _hash_files(files):
    h = hashlib.sha256()
    for f in sorted(files):
        h.update(f.relative_to(ROOT).as_posix().encode()); h.update(f.read_bytes())
    return h.hexdigest()[:12]

def hash_codice():
    return _hash_files([p for p in (ROOT / "vuln").rglob("*.py")])

def casi():
    return json.loads(CASI.read_text(encoding="utf-8"))

def hash_casi():
    fs = [CASI]
    for c in casi():
        fs += [ROOT / c["attesi"]] + [ROOT / c["dati"] / n for n in ("inventario.csv", "alias.csv", "kev.csv") if (ROOT / c["dati"] / n).exists()]
        fs += list((ROOT / c["dati"] / "bollettini").glob("*.md"))
    return _hash_files(fs)

def leggi_registro():
    if not REGISTRO.exists():
        return []
    return [json.loads(l) for l in REGISTRO.read_text(encoding="utf-8").splitlines() if l.strip()]

def registra(riga):
    with open(REGISTRO, "a", encoding="utf-8") as f:   # solo aggiunta
        f.write(json.dumps(riga, ensure_ascii=False) + "\n")

def stato(ora=None, periodo_ore=PERIODO_ORE):
    ora = ora or dt.datetime.now()
    hc, hk = hash_codice(), hash_casi()
    reg = leggi_registro()
    pertinenti = [r for r in reg if r["codice"] == hc and r["casi"] == hk]
    if not pertinenti:
        if not reg:
            return "NON VERIFICATO", "nessuna verifica registrata", hc, hk
        ultimo = reg[-1]
        if ultimo["codice"] != hc:
            return "NON VERIFICATO", "il codice e' cambiato dopo l'ultima verifica", hc, hk
        return "NON VERIFICATO", "i casi di verifica sono cambiati dopo l'ultima verifica", hc, hk
    ultimo = pertinenti[-1]
    if not ultimo["superata"]:
        return "FALLITO", f"ultima verifica non superata: {ultimo['falliti']} esiti sbagliati su {ultimo['totale']}", hc, hk
    eta = ora - dt.datetime.fromisoformat(ultimo["data"])
    if eta > dt.timedelta(hours=periodo_ore):
        ore = int(eta.total_seconds() // 3600)
        return "NON VERIFICATO", f"verifica scaduta: eseguita {ore} ore fa, il periodo e' di {periodo_ore} ore", hc, hk
    return "VALIDO", f"verifica superata alle {ultimo['data'][11:16]}, {ultimo['totale']} esiti su {len(ultimo['insiemi'])} insiemi di casi", hc, hk
