"""Mostra lo stato della lease. Uso: python -m verifica.stato [--tra-ore N]"""
import sys, datetime as dt
from verifica.lease import stato
from verifica.stampa import banner
ora = dt.datetime.now()
if "--tra-ore" in sys.argv:
    ora += dt.timedelta(hours=float(sys.argv[sys.argv.index("--tra-ore") + 1]))
s, motivo, hc, hk = stato(ora)
print(f"versione del codice {hc} · casi {hk}")
banner(s, motivo)
