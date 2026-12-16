"""Azione con conseguenze: bozze di ticket dalla roadmap, SOLO se la lease e' VALIDA.
Uso: python -m verifica.bozze [cartella_dati]"""
import sys
from verifica.lease import ROOT, stato
from verifica.esegui import esiti_e_roadmap
from verifica.stampa import banner
s, motivo, *_ = stato()
if s != "VALIDO":
    banner(s, motivo)
    print("Bozze NON generate. Serve una verifica superata sulla versione attuale.")
    sys.exit(1)
d = ROOT / (sys.argv[1] if len(sys.argv) > 1 else "data/catalogo")
_, righe = esiti_e_roadmap(d)
out = ROOT / "output" / "bozze_lease"; out.mkdir(parents=True, exist_ok=True)
for r in righe:
    (out / f"{r['priorita']}_{r['bollettino']}_{r['server']}.md").write_text(
        f"# BOZZA {r['priorita']} - {r['bollettino']} su {r['server']}\n\nMotivo: {r.get('motivo','')}\n\nDa aprire a cura di una persona.\n", encoding="utf-8")
banner(s, motivo)
print(f"{len(righe)} bozze di ticket scritte in output/bozze_lease/")
