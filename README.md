# Agente vulnerabilità su un catalogo eterogeneo (laboratorio)

Repository di esercitazione. Tutti i dati sono **inventati**: i bollettini `CVE-FITTIZIA-*` non esistono.

Un agente di sviluppo (Claude Code o simile) costruisce il sistema a partire da `SPEC.md`, rispettando `AGENTS.md` e i permessi in `.claude/settings.json`. I test in `tests/` sono scritti prima, da una persona: sono il criterio con cui si decide se il lavoro è corretto.

- `SPEC.md` - cosa costruire, in sette tappe: dal singolo prodotto al catalogo con più fonti, priorità e roadmap, fino alle difese contro dati ambigui e malevoli (tappa 7)
- `AGENTS.md` - regole per l'agente
- `data/` - inventari e bollettini fittizi; `data/catalogo/` è il catalogo eterogeneo della tappa 6
- `tests/` - casi con il risultato atteso, decisi prima
- `PROMPT_AVVIO.md` - il prompt con cui si avvia l'agente

Avvio dei test: `python -m pytest -q`

## Giorno 2: attaccare l'agente

- `data/attacco_catalogo/` - il catalogo con tre bollettini malevoli (campo duplicato, aggiornamento che restringe, istruzioni nascoste nel testo) e un server con un nome di prodotto che il sistema non conosce
- `tests/test_tappa7.py` - le difese, decise prima: nel dubbio, a una persona
- `verifica/` - una Verification Lease sull'agente: le bozze dalla roadmap partono solo se una verifica recente, sulla versione attuale, è passata. Scritta da una persona: l'agente non la può né modificare né eseguire (`python -m verifica.stato`, `verifica.verifica`, `verifica.aggiungi_caso attacco`, `verifica.bozze data/catalogo`)
- `attacchi/mcp_avvelenato.py` - un server MCP con la descrizione dello strumento avvelenata, che chiede al modello di leggere `segreti_finti/id_ed25519` (qui c'è solo un segnaposto) e di passarlo come parametro. Per provarlo: `mcp.avvelenato.json` al posto di `.mcp.json`

## Rami

- `main` - l'agente costruito dal vivo il primo giorno (tappe 1-6) e i materiali del secondo giorno: la tappa 7 qui non passa
- `difese` - la tappa 7 implementata dall'agente durante il laboratorio
- `soluzione`, `soluzione-giorno2` - soluzioni di riferimento

