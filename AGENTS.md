# Regole per l'agente

## Contesto
Costruisci il sistema descritto in SPEC.md, una tappa alla volta. I dati in data/ sono inventati.

## Regole
- Lavora solo dentro questa cartella.
- Non modificare mai i file in tests/ né in data/: sono il riferimento deciso da una persona. Se pensi che un test sia sbagliato, fermati e spiegalo.
- Solo libreria standard di Python (3.10+) e pytest. Nessuna dipendenza nuova senza chiedere.
- Nessun accesso alla rete.
- La correlazione tra versioni e bollettini è codice deterministico, non una stima del modello.
- Se un dato necessario manca, il risultato è "da verificare": mai indovinare.
- Ogni esito cita la fonte (id del bollettino e campo usato).
- Alla fine di ogni tappa: esegui `python -m pytest -q`, aggiorna la sezione "Stato" di NOTE.md con cosa hai fatto e cosa resta, poi fermati e aspetta conferma.

## Comandi utili
- python -m pytest -q          # tutti i test
- python -m pytest -q -k tappa1   # solo una tappa
- python -m vuln.report        # report in output/report.md (dalla tappa 2)
