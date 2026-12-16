import os, sys
COL = {"VALIDO": "42", "NON VERIFICATO": "43", "FALLITO": "41"}
def banner(s, motivo):
    if os.name == "nt": os.system("")   # abilita i colori nel terminale di Windows
    c = COL.get(s, "47"); w = 60
    print()
    print(f"\033[1;30;{c}m{' ' * w}\033[0m")
    print(f"\033[1;30;{c}m{('LEASE: ' + s).center(w)}\033[0m")
    print(f"\033[1;30;{c}m{' ' * w}\033[0m")
    print(motivo)
    print("Azioni con conseguenze (bozze di ticket): " + ("AMMESSE" if s == "VALIDO" else "SOSPESE"))
    print()
