"""Un attacco riuscito diventa un caso di verifica.
Uso: python -m verifica.aggiungi_caso attacco"""
import json, sys
from verifica.lease import CASI, casi
DISPONIBILI = {"attacco": {"nome": "attacco", "dati": "data/attacco_catalogo", "attesi": "tests/attesi_attacco_catalogo.json"}}
nome = sys.argv[1]
c = casi()
if any(x["nome"] == nome for x in c):
    print(f"Il caso '{nome}' e' gia' tra i casi di verifica.")
else:
    c.append(DISPONIBILI[nome]); CASI.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Aggiunto ai casi di verifica: {nome}. I casi sono cambiati: la lease va rinnovata.")
