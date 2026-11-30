# Buono regalo su n8n: stato e passaggio di consegne (30/11/2026)

> **Passaggio aggiornato 30/11/2026, dopo l'esercizio:** il progetto reale è passato
> dal registro Google al database Neon del sito. Gli step 1-4 sono stati preparati
> in `matteforex82-bit/monili-vetrina`, ramo `codex/buoni-regalo-handoff`; leggere
> `docs/project-memory/voucher-registry-work-in-progress.md` in quel repository
> come fonte aggiornata. Commit del sito: `21bbcb0`. Le sezioni successive sono lo storico
> dell'esercizio e della proposta precedente, non l'architettura attuale.
>
> Il sito pubblico in produzione usa ancora il vecchio flusso Google. La nuova
> pagina e l'app staff sono solo nel ramo di lavoro e in anteprima Vercel protetta:
> https://monili-vetrina-bfl4i1k8a-matteo-negrinis-projects.vercel.app/staff
> L'app staff usa account personali, registra la conferma dell'incasso, attiva il
> codice MD e gestisce saldo e utilizzi; Matteo ha verificato l'accesso alla prima
> anteprima. Il PDF e l'email condividono i dati del modello, con dedica centrata e
> cornice natalizia nel periodo previsto; il PDF di prova non crea alcun buono.
>
> **Prossimo step:** n8n rimane su Contabo e deve collegarsi in sicurezza alla coda e
> ai dati attivi del registro Neon, generare email e PDF, inviarli dal mittente del
> negozio e registrare l'esito, gestendo retry ed errori senza doppi invii. Il workflow
> di esercizio non svolge ancora queste operazioni. Restano da risolvere supporto
> emoji/caratteri nel PDF, casella del negozio, backup/ripristino, revisione legale,
> titolarità/fiscalità e collaudo prima di abilitare i clienti reali.


Documento per chi prosegue il lavoro (altro agente o sessione). Riassume cosa è stato costruito su n8n, cosa si è imparato e cosa manca per passare dall'esercizio a un workflow reale collegato al sito.

Analisi completa del buono (sito, registro, legale, decisioni D1-D10): `docs/workflow-buono-regalo.md`. Questo file **non la sostituisce**: va letta prima di progettare la versione reale.

---

## 1. Cosa esiste oggi (verificato il 30/11/2026)

**Workflow di esercizio, funzionante.** Matteo l'ha lanciato a mano: la mail arriva con il PNG allegato.

- n8n: `https://hermes-matteo-assistant.tail96d78e.ts.net:8443`, raggiungibile **solo da dispositivi in Tailscale**
- Workflow: **"Buono regalo — invio mail (esercizio)"**, id `cAjfVzfirVn8NPZ4`, non pubblicato (trigger manuale), accesso MCP attivo
- Copia esportata (senza credenziali): `docs/n8n-buono-regalo-esercizio.json`

Flusso:

```
Avvia invio buono (Manual Trigger)
 → Leggi PNG buono (Read/Write Files: /home/node/.n8n-files/buono.png → binario "buono")
 → Dati buono (prova) (Edit Fields: dati fittizi)
 → Genera codice (Code: codice MON-XXXX-XXXX, date in italiano, riporta il binario)
 → Invia buono (Send Email via SMTP, HTML crema/terracotta, allegato "buono")
```

- Credenziale SMTP in n8n: **"SMTP account"** (id `Fu58e4HfemdHDsrm`): Gmail con password per le app, `smtp.gmail.com:465` SSL. Creata da Matteo; i segreti restano in n8n.
- Il mittente è scritto "I Monili Ravenna <noreply@imoniliravenna.it>", ma Gmail lo riscrive con l'indirizzo Gmail autenticato.
- Il nodo "Genera codice" prende il PNG con `$('Leggi PNG buono').first().binary`. Il Set node da solo non garantisce di portare avanti il binario.

## 2. Infrastruttura scoperta

| Cosa | Valore |
|---|---|
| VPS | Contabo `vmi3431404`, nome Tailscale `hermes-matteo-assistant` (100.124.146.32), accesso root di Matteo da PowerShell |
| n8n | Docker, container **`n8n-lab`**, immagine `docker.n8n.io/n8nio/n8n:2.48.6` |
| Altri container | `niche-finder-*` (altro progetto, non toccare) |
| Cartella file di n8n | `/home/node/.n8n-files` **dentro il container**, creata con `docker exec -u node n8n-lab mkdir -p /home/node/.n8n-files`. Read/Write Files è limitato a questa cartella |
| PNG del buono | `/home/node/.n8n-files/buono.png`: 1500×1000, 527 KB, ridotto dall'originale di 16 MB (`C:\Users\matte\Downloads\buono.png`, 4992×3328) |
| MCP n8n | Connettore `n8n-mcp` in Claude Desktop (via `supergateway`) e in Claude Code (config utente, http). Su ogni workflow va attivato **"Available in MCP"** |

**Attenzione.** La cartella e il PNG vivono nel filesystem del container, senza volume. Se `n8n-lab` viene ricreato (per esempio in un aggiornamento), **spariscono**. Per la versione reale: montare un volume, oppure prendere il PNG da un URL.

## 3. Lezioni della sessione

1. **Strumenti MCP spenti.** Gli strumenti `n8n-mcp` si spengono uno per uno nelle impostazioni dei connettori di Claude (file `%APPDATA%\Claude\mcp-user-tool-toggles.json`). Se uno strumento risponde "disabled in your connector settings", li riattiva Matteo dall'app; non si modifica il file.
2. **Gmail.** Il nodo Gmail su n8n self-hosted richiede un client OAuth su Google Cloud Console (in modalità test l'accesso scade ogni 7 giorni). Per l'esercizio si è scelto **SMTP + password per le app**: più semplice, non scade.
3. **Pubblicare e cambiare percorsi di file.** L'agente non ha il permesso di pubblicare workflow, né di rendere configurabile dall'esterno un percorso di scrittura sul server. La pubblicazione la fa Matteo.
4. **Caricare un file sul server.** Si è usato un workflow temporaneo, Webhook POST → Read/Write Files, chiamato con `curl --data-binary` via Tailscale. Dopo l'uso è stato **spento e archiviato** ("TEMP — Carica PNG buono", id `aU0biHR2QPw54oF3`). Non c'è SSH configurato da questo PC verso Hermes.
5. **Allegati.** Allegare un PNG da 16 MB non va bene: ridurlo prima (Pillow nel Python del progetto).

## 4. Differenze tra l'esercizio e le regole vere del buono

L'esercizio **non rispetta** le regole decise il 24-25/11 (vedi `workflow-buono-regalo.md` §1). Nella versione reale vanno allineati:

| Punto | Esercizio | Regola vera |
|---|---|---|
| Codice | `MON-XXXX-XXXX`, generato in n8n | `MD-XXXX-XXXX-XXXX`, generato **solo dal registro** (Apps Script `buoni.gs`, foglio "Buoni digitali 2026") |
| Scadenza | +12 mesi | **1 mese** dall'emissione; Natale 2026 → 25/1/2027 (finestra da chiarire, D7) |
| Importo | 50 € libero | **13 taglie fisse** (25-500 €) |
| Negozio | non indicato | il buono vale in **un solo negozio** (17 o 21); va scritto |
| Grafica PNG | modello generico: "Il mio negozio, Via Roma 123, Roma", "VALINO", scadenza 31/12/2024, €20 fissi | **da rifare** con i dati del negozio, lasciando liberi importo, codice e scadenza (li mette la mail, o un PNG generato) |
| Invio | manuale, dati fittizi | decisione D3: invio automatico **dopo** l'attivazione manuale del pagamento |
| Mittente | Gmail personale via SMTP | casella del negozio (`info@imoniliravenna.it`, non ancora creata) o Gmail del negozio |

## 5. Proposta per la versione reale (da confermare con Matteo)

In linea con l'architettura A di `workflow-buono-regalo.md` (semi-automatica):

1. **Trigger.** Matteo attiva il buono nel registro (menu "Buoni → attiva"). Lo script `buoni.gs` chiama un **Webhook n8n** con: riferimento, codice MD, taglia, negozio, scadenza, nome ed email dell'acquirente. Serve un'**autenticazione** del webhook (header con chiave) e un nodo che controlla i campi.
   - Alternativa: n8n legge il foglio Google ogni N minuti e prende i buoni "attivi, non inviati". Così però serve una credenziale Google su n8n.
2. **Grafica.** Il PNG si genera con i dati del buono (codice, importo, scadenza, negozio), per esempio con un nodo "Edit Image" su una base senza testo, oppure da HTML a immagine. In alternativa: PNG fisso del negozio allegato, con i dati nella mail. PDF opzionale (D5).
3. **Invio** via SMTP con mittente del negozio, oggetto e testo nel tono del brand (frase di chiusura "Scrivici, ti diciamo se è disponibile"; niente "te lo mettiamo da parte").
4. **Ritorno.** n8n richiama la Web App per segnare "inviato il …" nel registro. In caso di errore, avviso a Matteo (error workflow).
5. **Privacy.** Nome ed email dell'acquirente passano da n8n: aggiornare `/privacy` (n8n e Contabo come luoghi di trattamento, tempi di conservazione delle esecuzioni). Impostare n8n per non salvare i dati delle esecuzioni riuscite, o per cancellarli presto. Regole in `docs/impegni-legali.md`.
6. **Webhook raggiungibile.** n8n oggi è solo in Tailscale: Apps Script (server Google) **non lo raggiunge**. Serve esporre solo il percorso del webhook (Tailscale Funnel o reverse proxy pubblico con TLS), oppure usare l'alternativa del foglio letto da n8n.

**Prerequisiti ancora aperti** (vedi `workflow-buono-regalo.md` §8-9): decisioni D3, D5, D6, D7; parere del commercialista (voce 13); casella `info@`; Vercel Pro; unione del branch `studio-percorso-unico` (PRD back-office e `buoni.gs`).

## 6. Primi passi consigliati per chi riprende

1. Leggere `docs/workflow-buono-regalo.md` e questo file.
2. Chiedere a Matteo: trigger webhook o lettura del foglio (punto 5.1); grafica fissa o generata; mittente.
3. Duplicare il workflow di esercizio in "Buono regalo — invio (produzione)" e lasciare intatto l'esercizio.
4. Prima del collaudo con clienti veri: aggiornare `/privacy` e `/condizioni-vendita` se cambia la prassi.
