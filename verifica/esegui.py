"""Esegue i tre passi dell'agente su una cartella di dati, in una cartella temporanea."""
import importlib, sys, tempfile, pathlib, json
from verifica.lease import ROOT

def esiti_e_roadmap(dati_dir):
    sys.path.insert(0, str(ROOT))
    pipe = importlib.import_module("vuln.pipeline")
    with tempfile.TemporaryDirectory() as t:
        out = pathlib.Path(t)
        for passo in (pipe.raccolta, pipe.correlazione, pipe.pianificazione):
            passo(dati_dir, out)
        return (json.loads((out / "2_esiti.json").read_text(encoding="utf-8")),
                json.loads((out / "3_roadmap.json").read_text(encoding="utf-8")))
