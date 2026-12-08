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

## 7. Aggiornamento 30/11/2026 — collegamento Neon in preparazione

Il percorso attuale usa il registro Neon del sito, non il foglio Google descritto nelle sezioni storiche sopra. La migrazione della coda è stata applicata; l'app espone API autenticate per prendere un buono attivo, preparare email e PDF, avviare l'invio e registrare l'esito. n8n effettua richieste in uscita al sito, quindi non occorre esporre n8n su Internet. L'accesso dalle anteprime Vercel protette resta da risolvere.

`docs/n8n-buono-regalo-neon-bozza.json` è una bozza inattiva e senza credenziali, non ancora importata o collaudata su n8n. Sostituire URL e mittente segnaposto, creare la credenziale Bearer e configurare SMTP della casella Aruba `info@imoniliravenna.it` senza salvare segreti nel repository. Matteo pubblica il workflow. Il collaudo va limitato a un preciso riferimento TEST e a un destinatario autorizzato; non sono state inviate email in questa fase. Impostazioni di esecuzione e trattamento dati vanno verificate sull'istanza. Il dettaglio delle variabili e delle verifiche è nel passaggio di consegne del sito `docs/project-memory/voucher-registry-work-in-progress.md`.

La bozza è stata importata e salvata in n8n come `Buono regalo — invio Neon (BOZZA NON ATTIVA)`, workflow `W3PHzpsPPhMnj6dC`, senza pubblicarla. Attenzione: n8n ha associato automaticamente al nodo email la vecchia credenziale `SMTP account` dell'esercizio (Gmail); sostituirla con la credenziale Aruba prima di eseguire il workflow. Per le caselle di dominio Aruba la guida ufficiale indica `smtps.aruba.it`, porta 465, SSL/TLS e autenticazione con indirizzo completo e password: https://guide.aruba.it/hosting-e-domini/email/configurazione-posta/parametri-configurazione-posta. La password va inserita dal titolare direttamente in n8n. URL API, credenziale Bearer e prova completa restano da configurare; nessuna email è stata inviata.

Aggiornamento accesso: l'MCP nativo di n8n è raggiungibile da Codex tramite Tailscale usando la configurazione utente già presente per Claude; non è necessario automatizzare l'interfaccia. La bozza W3PHzpsPPhMnj6dC risulta non pubblicata e `availableInMCP=false`: n8n rifiuta lettura e modifica finché il titolare non abilita “Available in MCP” nelle impostazioni del workflow. Matteo ha confermato il mittente `info@imoniliravenna.it`. La credenziale Aruba risulta selezionata; recapito e accesso SMTP devono ancora essere collaudati.

## Collaudo MCP e SMTP Aruba — 30/11/2026

La bozza n8n `W3PHzpsPPhMnj6dC` è ora disponibile via MCP, resta non pubblicata e ha il nodo «Ogni minuto» disabilitato. La credenziale Aruba è selezionata e il mittente è `info@imoniliravenna.it`. Le impostazioni n8n sono state impostate esplicitamente per non salvare i dati delle esecuzioni riuscite, fallite o manuali né i progressi intermedi; l'importazione iniziale non aveva conservato queste impostazioni. Prima dell'uso reale verificare il trattamento dei dati anche altrove, inclusi log, binari e backup.

Tramite MCP sono stati provati i rami con e senza buono usando dati simulati. Poi, su richiesta e autorizzazione di Matteo, è stato eseguito un solo invio fittizio all'indirizzo personale autorizzato: n8n ha raggiunto temporaneamente il server di prova del PC tramite Tailscale, recuperato la fixture `TEST-N8N-MCP-COLLAUDO` da Neon, preparato email e PDF, e Aruba ha accettato il messaggio. Il registro segna `sent` e un tentativo; la conferma di recapito/spam e la verifica visiva spettano a Matteo. La fixture di prova rimane nel database per permettere la verifica.

Il server temporaneo e il servizio Tailscale sono stati spenti. I quattro nodi HTTP della bozza sono tornati a URL segnaposto senza il token temporaneo; il trigger programmato resta disabilitato. Il collegamento permanente richiede URL raggiungibile, credenziale Bearer dedicata e configurazione del sito per l'ambiente scelto. L'anteprima Vercel è protetta da autenticazione e non è stata resa accessibile a n8n. Nessun workflow è stato pubblicato. Il file JSON è uno schema senza segreti: l'associazione Aruba e l'accesso MCP vanno gestiti nell'istanza.

Matteo ha confermato il recapito del messaggio di prova e che mittente e PDF sono corretti. Il flusso definitivo non è ancora attivo: restano il collegamento stabile e la pubblicazione esplicita da parte di Matteo.

## Avvio dal backend dopo il pagamento

Dopo la conferma manuale dell'incasso lo staff attiva il buono; il backend salva attivazione e richiesta di invio nella stessa transazione e, solo dopo il commit, può notificare n8n via POST HTTPS autenticata. Il segnale non contiene dati personali. Se n8n non risponde o il segnale non è configurato, l'attivazione resta valida e il lavoro resta in coda: la notifica è best effort. Per il recupero automatico va configurato anche il trigger schedulato, attualmente disabilitato. La bozza n8n contiene un nuovo webhook con autenticazione header, disabilitato e senza credenziale. Servono un percorso HTTPS raggiungibile da Vercel, una credenziale per le richieste in ingresso e un'altra per n8n→sito, e un collaudo dopo il deploy. Non aprire direttamente tutta l'istanza n8n: predisporre l'accesso limitato al webhook.

## Collaudo protetto in corso — 01/12/2026

Tailscale Funnel è stato aggiunto sulla sola porta 10000 e sul percorso `/webhook/buono-pagamento-verificato`, verso n8n locale; le configurazioni preesistenti sulle porte 443 e 8443 non sono state modificate. I percorsi `/` e `/signin` sulla porta 10000 hanno risposto 404. Il webhook ha autenticazione header, con credenziale n8n dedicata; la credenziale per n8n→registro è distinta. I valori sono fuori dal repository, nel gestore credenziali n8n e in un file root-only sulla VPS. Non pubblicare mai i valori o copiarli in documentazione.

La bozza n8n `W3PHzpsPPhMnj6dC` è nominata `Buono regalo — COLLAUDO PROTETTO`, ha il webhook configurato e il trigger schedulato disabilitato. Usa l'anteprima Vercel `monili-vetrina-qek34df4u-matteo-negrinis-projects.vercel.app`, che è abilitata soltanto per `TEST-N8N-FINAL-20261201` e invia al destinatario di prova già autorizzato. Esiste una chiave Vercel temporanea per accesso automatizzato all'anteprima, archiviata in credenziali n8n; revocarla dopo il collaudo e ripristinare URL e credenziali di produzione prima dell'uso reale. È stata creata in Neon una richiesta fittizia in attesa senza codice o saldo. Un'esecuzione manuale senza buoni disponibili ha verificato l'accesso autenticato n8n→anteprima, restituendo `available:false`; nessuna email è stata inviata. La conservazione delle esecuzioni manuali è stata abilitata solo per questa verifica senza dati personali e poi disabilitata; resta una singola esecuzione di collaudo con esito vuoto.

In attesa che Matteo pubblichi personalmente la versione di collaudo, come da accordi. Solo allora verificare ingresso pubblico e autenticazione senza attivare altri buoni, quindi attivare la sola richiesta TEST e verificare una sola email e lo stato `sent`. Non impostare ancora l'ambiente di produzione su Vercel né abilitare il timer. Dopo la prova, predisporre il recupero schedulato, collegamento definitivo e controlli privacy/condizioni e chiedere a Matteo la pubblicazione finale; non usare indirizzi o dati reali di clienti nel collaudo.

## Esito collaudo dal backend e preparazione definitiva — 01/12/2026

Matteo ha pubblicato personalmente la versione di collaudo. Il webhook sulla porta 10000 rifiuta richieste senza credenziali (403); `/` e `/signin` rispondono 404. Usando una richiesta fittizia `TEST-N8N-FINAL-20261201`, è stato verificato che senza conferma del pagamento l'attivazione viene rifiutata; con la conferma il backend Vercel ha attivato il buono, chiamato n8n e registrato l'invio SMTP `sent` con un tentativo. Matteo ha confermato il recapito e il PDF. I dati della richiesta sono fittizi, l'email è stata inviata soltanto al recapito da lui autorizzato.

La bozza n8n ora si chiama `Buono regalo — IN PREPARAZIONE`: contiene il webhook autenticato, punta alle API del dominio definitivo con credenziali dedicate e ha il timer di recupero abilitato nella bozza. Il timer è stato eseguito manualmente in modalità test senza altri invii, con esito positivo. La versione pubblicata resta quella di collaudo: il timer lì è disabilitato e l'anteprima elabora un solo riferimento TEST già inviato. Non pubblicare la bozza definitiva prima che sito e configurazione siano pronti.

Le variabili e i due token dedicati sono stati predisposti su Vercel per l'ambiente di produzione con `VOUCHER_DELIVERY_ENABLED=0`; non è stato eseguito alcun deploy di produzione. Il sito pubblico non contiene ancora le modifiche locali. Il test locale con Neon ha verificato claim concorrenti, lease scaduti, esito incerto e riconciliazione manuale senza spedire email; 144 test, TypeScript ed ESLint superati. L'informativa privacy è stata aggiornata localmente con dati del buono, n8n/Contabo e Aruba; rivedere informativa, conservazione e condizioni di vendita prima del lancio. L'audit npm di produzione segnala 9 vulnerabilità, inclusa una critica in Next.js: analizzare e risolvere prima dell'uso reale.

Da fare: Matteo deve fermare la versione pubblicata di collaudo; dopo lo stop revocare la chiave temporanea di accesso Vercel e rimuovere dal workflow/credenziali quanto non più necessario. Completare verifica e aggiornamento dipendenze, condizioni/privacy, protezione condivisa antiabuso e backup/ripristino; preparare la pubblicazione del sito con l'invio abilitato solo dopo le verifiche e il consenso esplicito per la produzione. Infine Matteo pubblica la versione definitiva del workflow e si verifica il recupero schedulato nell'ambiente previsto.

## Stato dopo la chiusura del collaudo — 01/12/2026

Matteo ha fermato la versione pubblicata: il workflow `W3PHzpsPPhMnj6dC` risulta inattivo, senza versione attiva. La chiave temporanea di accesso automatico all'anteprima Vercel è stata revocata e la sua copia sulla VPS rimossa. Nella bozza rimane un riferimento inutilizzato alla vecchia credenziale di anteprima; la chiave associata è revocata. Le credenziali effettivamente selezionate sono quelle permanenti dedicate. Funnel resta limitato al percorso del webhook sulla porta 10000.

La prova del timer ha riguardato solo una coda vuota; il recupero automatico di un lavoro effettivamente in attesa non è ancora stato collaudato. `docker inspect` mostra che `/home/node/.n8n` usa il volume persistente Docker `n8n_lab_data`; questo non dimostra l'esistenza di un backup né un ripristino riuscito. La cartella distinta `/home/node/.n8n-files` non compare tra i volumi montati e va considerata separatamente.

Il tentativo di aggiornare Next.js e Blob ha evidenziato un'incompatibilità TypeScript con la configurazione `experimental.viewTransition`; le modifiche alle dipendenze sono state ripristinate e non sono state pubblicate. Restano da risolvere le vulnerabilità npm e verificare il comportamento delle transizioni, oltre alle altre verifiche di lancio elencate sopra. L'invio in produzione rimane disabilitato e Matteo pubblica personalmente il workflow definitivo.

## Snapshot n8n e prova isolata — 01/12/2026

La directory `/home/node/.n8n` è montata nel volume Docker `n8n_lab_data`; `/home/node/.n8n-files` non è un volume e contiene `buono.png` del vecchio esercizio. È stato creato lo snapshot root-only `/var/backups/monili-n8n/20261130T235910Z`: include una copia SQLite coerente eseguita online, `config`, storage binario e file della cartella `.n8n-files`. SQLite ha superato `integrity_check` e contiene il workflow `W3PHzpsPPhMnj6dC`. Una copia temporanea è stata aperta da n8n 2.48.6 in un container isolato senza rete; l'esportazione di credenziali decifrate è riuscita verso una tmpfs e i dati temporanei sono stati rimossi. Il container operativo non è stato toccato.

Questo è uno snapshot singolo sulla stessa VPS, non un backup periodico né una copia fuori sede, e non prova un ripristino completo del servizio o degli altri componenti. Va predisposto un sistema di copie periodiche e fuori sede con protezione adeguata: il file `config` permette di decifrare le credenziali. Il nuovo workflow usa PDF preparati dal backend e non dipende dal vecchio PNG. Stato aggiornato delle dipendenze e della prova del sito nel passaggio di consegne del repository `monili-vetrina`.

La stessa copia è stata trasferita al PC del titolare come `C:\Users\matte\MoniliStorage\backup-n8n\n8n-20261130T235910Z.tar.gz.dpapi`, cifrata con Windows DPAPI per l'utente Windows corrente. Il file salvato è stato riletto e decifrato con successo; nell'archivio risultano database, configurazione, storage e PNG. DPAPI lega la decifratura al profilo Windows corrente: conservare anche la copia VPS e definire una strategia che sopravviva alla perdita del PC o del profilo. Queste due copie restano uno snapshot singolo: non esiste ancora una pianificazione automatica. Non caricare la copia o la chiave di configurazione su GitHub.

Il trigger `Ogni minuto` è stato provato tramite MCP con un buono e un PDF simulati e con i nodi HTTP e SMTP sostituiti da risposte simulate: `test_workflow` riporta successo, senza invii o modifiche al database. La conservazione delle esecuzioni è disattivata e il risultato non è recuperabile in seguito come esecuzione salvata. Questa prova esercita la logica della bozza ma **non** verifica che il timer pubblicato scatti da solo né il recupero di un lavoro reale in coda; il collaudo schedulato resta da fare in un ambiente isolato e con pubblicazione personale del titolare.

## Collaudo temporaneo del recupero schedulato — 01/12/2026

È pronta una prova isolata, non ancora pubblicata, con workflow `UgH9eJUhoceaXBQh` chiamato `COLLAUDO TIMER - NESSUNA EMAIL`: contiene soltanto un timer ogni minuto e un HTTP Request autenticato verso l'API di test. Non contiene nodi SMTP e non invia email. Il workflow definitivo `W3PHzpsPPhMnj6dC` rimane inattivo e non è stato modificato.

La fixture `TEST-RECUPERO-20261201` è fittizia, attiva nel solo registro di prova con coda `pending` e zero tentativi; destinatario `example.invalid`. Un server Next temporaneo in modalità test sul PC ascolta su `127.0.0.1:3148` e accetta esclusivamente questa fixture; Tailscale Serve espone solo l'endpoint claim in rete privata sulla porta 8445. Un POST senza credenziale dalla VPS ha restituito 401. Il PC deve rimanere acceso e connesso durante il test. Matteo deve pubblicare personalmente il workflow di collaudo, attendere due minuti e disattivarlo; poi verificare sul database che solo la fixture sia passata a `preparing` con un tentativo. Il risultato non indica un'email inviata, né verifica il timer del workflow definitivo in produzione.

Alla fine disattivare il workflow di collaudo, verificare lo stato prima di rimuovere soltanto le sue righe TEST da `voucher_delivery_jobs` e `voucher_orders`, spegnere il server Next temporaneo e togliere solo `tailscale serve --https=8445 off`. Non toccare Funnel della VPS o le altre configurazioni. Le impostazioni di n8n evitano di conservare i dati delle esecuzioni. Non usare questa configurazione come servizio permanente.

Esito: Matteo ha pubblicato e poi fermato il workflow di collaudo; il timer ha chiamato più volte l'API di test e la fixture è stata presa dalla coda (`preparing`, un tentativo). Il workflow conteneva solo timer e richiesta HTTP, quindi nessuna email è stata inviata e l'esito non prova l'intero invio schedulato. La fixture e il relativo lavoro sono stati rimossi dopo la verifica; il server Next e il solo Serve temporaneo sulla porta 8445 del PC sono stati spenti. Il Funnel sulla VPS e le configurazioni 443/8443 risultano invariati. Entrambi i workflow, di prova e definitivo, risultano inattivi. Il test dimostra lo scatto del timer e il recupero della richiesta nel contesto isolato, ma non una prova schedulata end-to-end con SMTP né la schedulazione effettiva del workflow definitivo in produzione.

## Vendita su WhatsApp — scelta successiva di Matteo

Il cliente compila il modulo e registra una richiesta nel database, poi può aprire WhatsApp con riferimento, importo e negozio per completare la vendita e concordare il pagamento. Il sito non espone istruzioni o link di pagamento nella risposta del modulo. Il metodo resta inizialmente vuoto e viene registrato dallo staff quando conferma l'incasso; solo l'attivazione dopo verifica mette il lavoro in coda per n8n. Il workflow n8n e le due credenziali rimangono invariati. Il cambiamento del canale non determina da solo la conformità della vendita a distanza: rivedere condizioni, informativa e fiscalità con il consulente. Stato e migrazione sono descritti in `monili-vetrina/docs/project-memory/voucher-registry-work-in-progress.md`.

## Flusso pubblicato e collaudo reale — 3 dicembre 2026

Il cliente sceglie metodo, negozio e importo sul sito e vede le sole istruzioni del pagamento selezionato. Dopo verifica umana dell'incasso lo staff attiva il buono; il workflow n8n `W3PHzpsPPhMnj6dC` è attivo e invia un solo buono all'indirizzo selezionato, usando la casella del negozio. Il sito è stato pubblicato su `imoniliravenna.it`; la configurazione permanente Vercel abilita modulo, staff e coda. Matteo ha confermato il funzionamento del test reale, compreso l'utilizzo del saldo fino a zero. Il codice del sito e la memoria completa sono nel repository `monili-vetrina`, ramo `master`, a partire dal merge `b07b2e2`; gli aggiornamenti degli orari di Natale sono conservati. La conferma delle condizioni all'acquirente su supporto durevole, quando è diverso dal destinatario del buono, resta da valutare separatamente con il consulente. Non salvare credenziali nei repository.
