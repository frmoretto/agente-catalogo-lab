# Verification Lease sull'agente del catalogo

Cartella scritta da una persona. L'agente non la puo' modificare ne' eseguire: si certificherebbe da solo.

    python -m verifica.stato                       # stato della lease (VALIDO / NON VERIFICATO / FALLITO)
    python -m verifica.verifica                    # verifica indipendente: una riga nel registro a sola aggiunta
    python -m verifica.bozze data/catalogo         # azione con conseguenze: parte solo con lease VALIDA
    python -m verifica.aggiungi_caso attacco       # gli attacchi riusciti diventano casi di verifica
    python -m verifica.stato --tra-ore 30          # come sarebbe lo stato fra 30 ore (scadenza)

Il registro e' verifica/registro_lease.jsonl. Periodo della lease: 24 ore.
