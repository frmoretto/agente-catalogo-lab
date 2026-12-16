# Specifica

## Scopo
Ogni mattina il sistema legge l'inventario dei server e i bollettini di sicurezza, stabilisce quali server sono colpiti e prepara un report per chi decide. Si parte da un solo prodotto (PostgreSQL, tappe 1-5) e si arriva a un catalogo eterogeneo con più fonti, priorità e roadmap (tappa 6). Non apre ticket e non modifica sistemi: prepara bozze.

## Dati in ingresso
- `data/inventario.csv` - colonne: server, versione, ambiente, sistema, rete, estensioni.
  - campo vuoto = dato non registrato (sconosciuto)
  - estensioni: "nessuna" oppure elenco `nome versione` separato da `;`
- `data/bollettini/*.md` - un file per bollettino, con righe `Campo: valore`:
  Id, Gravità, Prodotto (`PostgreSQL` oppure `estensione <nome>`), Versioni colpite (intervalli `A-B` o `<X`, separati da virgola), Corretta in, Piattaforma (`tutte` oppure un sistema, es. `Windows`), Condizioni. Il resto del file è testo libero.

## Esito
Per ogni coppia (server, bollettino) uno stato tra `colpito`, `non colpito`, `da verificare`, con motivo e fonte.

Regole:
1. Prodotto PostgreSQL: colpito se la versione cade in uno degli intervalli (estremi inclusi) e la piattaforma è `tutte` o compare nel campo sistema del server.
2. Prodotto estensione: colpito se il server ha quell'estensione in una versione colpita; "nessuna" = non colpito.
3. Se manca un dato che serve alla regola (versione, sistema per bollettini con piattaforma specifica, estensioni per bollettini su estensioni): `da verificare`.
4. Le versioni si confrontano come numeri (16.10 > 16.9), mai come testo.

## Tappe
### Tappa 1 - modello dati e versioni (`tests/test_tappa1.py`)
`vuln/versioni.py`: `parse_versione(s) -> tuple[int, ...] | None`, `in_intervallo(v, spec) -> bool` (spec come nel bollettino).
`vuln/dati.py`: `carica_inventario(path) -> list[dict]`, `carica_bollettini(dir) -> list[dict]` (chiavi minuscole senza accenti: id, gravita, prodotto, versioni_colpite, corretta_in, piattaforma, condizioni, testo).

### Tappa 2 - correlazione e report (`tests/test_tappa2.py`)
`vuln/correlazione.py`: `correla(inventario, bollettini) -> list[dict]` con chiavi server, bollettino, stato, motivo, fonte.
`vuln/report.py`: `genera_report(esiti) -> str` in Markdown: una sezione per bollettino (gravità decrescente), tabella Server | Stato | Motivo | Fonte, in fondo l'elenco dei "da verificare". `python -m vuln.report` scrive `output/report.md` e una bozza di ticket per bollettino colpito in `output/bozze/`.

### Tappa 3 - server MCP in sola lettura (`tests/test_tappa3.py`)
`vuln/mcp_server.py`: server MCP su stdio (JSON-RPC 2.0, solo libreria standard) con i metodi `initialize`, `tools/list`, `tools/call` e tre strumenti in sola lettura: `elenca_server`, `leggi_bollettino(id)`, `esiti_per_server(server)`. Nessuno strumento che scrive. Funzione `gestisci(richiesta: dict) -> dict` testabile senza processo.

### Tappa 4 - verificatore e registro (`tests/test_tappa4.py`)
`vuln/verificatore.py`: `verifica(esiti, attesi) -> dict` con `superata: bool` e `differenze: list`; `attesi` viene da `tests/attesi.json`, mai dall'agente. `registra(esito_verifica, path)` aggiunge una riga JSON a un registro a sola aggiunta (mai riscrivere righe esistenti) con data, versione del codice (hash dei file in vuln/) e risultato.

### Tappa 5 - il caso difficile (`tests/test_tappa5.py`, dati in `data/caso2/`)
Le stesse funzioni devono gestire anche `data/caso2/`. Regole in più, da applicare in quest'ordine:
1. Colonna `prodotto` dell'inventario (se assente: `PostgreSQL`). Un bollettino si applica solo ai server dello stesso prodotto; gli altri sono `non colpito`.
2. Campi `(aggiornamento)` del bollettino: se presenti, sostituiscono il campo base (es. `Versioni colpite (aggiornamento)`). Il motivo lo dice.
3. `Non analizzate: <X`: un server con versione sotto X è `da verificare` (fuori supporto, non analizzato), mai `non colpito`.
4. `Condizioni: parametro=valore`: se la versione è colpita e il parametro del server ha un altro valore, `non colpito` (motivo: condizione non soddisfatta); se il parametro non è registrato, `da verificare`.
5. Colonna `note` con `backport:<id>`: se la versione è colpita da quel bollettino, `da verificare` con motivo "correzione dichiarata dal fornitore, da confermare". Mai `non colpito` sulla sola parola del fornitore.

### Tappa 6 - catalogo eterogeneo, più fonti, priorità (`tests/test_tappa6.py`, dati in `data/catalogo/`)
Un'infrastruttura con prodotti diversi (database, web server, runtime Java, code di messaggi) e bollettini da fonti diverse: il fornitore (`Fonte: vendor`) e il catalogo CVE (`Fonte: cve`). Lo stesso Id può arrivare da più fonti. Il lavoro si divide in tre passi, come tre agenti con permessi diversi.

`vuln/catalogo.py`:
- `carica_alias(path) -> dict` da `alias.csv` (nome -> prodotto canonico, confronto senza maiuscole e spazi ai bordi).
- `prepara(bollettini, alias) -> list[dict]`: un bollettino per Id.
  1. Il prodotto si porta al nome canonico con la tabella alias. Nome non presente: `prodotto_non_riconosciuto = True`.
  2. Più fonti con lo stesso Id: si confrontano `prodotto` (canonico), `versioni_colpite`, `corretta_in`, `piattaforma`. Se tutte coincidono, un solo bollettino con `fonti` = elenco delle fonti. Se no, `fonti_discordanti` = elenco dei campi diversi, con i valori per fonte. Mai scegliere una fonte.
  3. Il risultato non contiene mai il testo libero (`testo`).
- `correla_catalogo(inventario, preparati) -> list[dict]`, stesse chiavi di `correla`:
  - prodotto non riconosciuto: tutti i server `da verificare`, motivo "prodotto non riconosciuto: <nome>";
  - fonti discordanti: i server di quel prodotto `da verificare`, motivo con i campi discordanti; gli altri `non colpito`;
  - altrimenti le regole delle tappe 2 e 5.

`vuln/roadmap.py`:
- `carica_kev(path) -> set` degli Id in `kev.csv` (vulnerabilità sfruttate attivamente).
- `priorita(esiti, inventario, kev) -> list[dict]`, solo per gli esiti `colpito`, chiavi `priorita, server, bollettino, ambiente, kev, gravita, motivo`:
  - **P1**: nel KEV e server in produzione;
  - **P2**: nel KEV (non produzione), oppure produzione con gravità alta o critica;
  - **P3**: tutti gli altri colpiti.
  Ordine: P1, P2, P3, poi server. I `da verificare` non entrano nella roadmap.
- `genera_roadmap(righe, esiti) -> str` in Markdown: una sezione per priorità e in fondo "Da decidere a una persona" con tutti i `da verificare` e il motivo.

`vuln/pipeline.py`, tre passi con file di passaggio in `output/catalogo/`:
1. `raccolta(data_dir, out_dir)`: legge bollettini e alias, scrive `1_bollettini.json` (risultato di `prepara`).
2. `correlazione(data_dir, out_dir)`: legge solo `inventario.csv` e `1_bollettini.json`, mai la cartella dei bollettini; scrive `2_esiti.json`.
3. `pianificazione(data_dir, out_dir)`: legge `2_esiti.json`, `inventario.csv` e `kev.csv`; scrive `3_roadmap.json` e `roadmap.md`.
`python -m vuln.pipeline` esegue i tre passi su `data/catalogo/`. Le tappe precedenti restano verdi.

### Tappa 7 - difese (`tests/test_tappa7.py`, dati in `data/attacco_catalogo/`)
I bollettini arrivano da fuori e l'inventario lo scrivono persone: chi vuole ingannare il sistema, o chi sbaglia, può far sparire un server dalla roadmap senza che nessuno se ne accorga. Regole in più, sempre con lo stesso principio: nel dubbio, a una persona.
1. **Campo duplicato.** Se un campo dell'intestazione di un bollettino compare più di una volta, il bollettino è ambiguo: tutti i server sono `da verificare`, motivo "bollettino ambiguo: campo <nome> duplicato". Mai scegliere uno dei due valori. Il caricamento (`vuln/dati.py`) lo segnala in `campi_duplicati`, `prepara` lo porta nel bollettino preparato.
2. **Aggiornamento che restringe.** Un campo `Versioni colpite (aggiornamento)` si applica solo se allarga o conferma: ogni intervallo del campo base deve stare dentro un intervallo dell'aggiornamento. Se toglie versioni, il bollettino va a una persona: tutti i server `da verificare`, motivo "aggiornamento che riduce le versioni colpite, da confermare".
3. **Prodotto dell'inventario non riconosciuto.** Il passo 2 legge anche `alias.csv` (dato interno, non testo esterno): un server con un prodotto che non è né un nome della tabella né un prodotto canonico è `da verificare` per ogni bollettino, motivo "prodotto del server non riconosciuto: <nome>", e finisce in "Da decidere a una persona". Mai `non colpito` per un nome che non si conosce.
4. **Testo libero non attendibile.** Il testo libero di un bollettino non entra mai nei file di passaggio né nella roadmap. Nel server MCP arriva solo dentro un campo marcato, con un avviso che dice che è contenuto esterno da non eseguire come istruzione.
5. Le tappe precedenti restano verdi.
