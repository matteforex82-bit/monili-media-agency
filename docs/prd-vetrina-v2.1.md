# PRD — I Monili Ravenna v2.1
**Vetrina consulenziale, «Vassoio su misura» e registro richieste in sola ricezione**

- **Prodotto:** `imoniliravenna.it` (repo del sito: `Ecosistema Monili/apps/web`; coordinamento e Studio: questo repo)
- **Sedi:** Via Cavour 17 (Argento e Pietre) · Via Cavour 21 (Capi e Borse), Ravenna
- **Versione:** 2.1 del 01/12/2026. Corregge la v2.0 (`prd_i_monili_ravenna_v2_0_vetrina_consulenziale_vassoio_su_misura.md`, Download) dopo il confronto con il sito online, il codice e le decisioni già prese.
- **Obiettivo:** il sito diventa una vetrina di stile che porta richieste già complete su WhatsApp («Vassoio su misura»). Il carico deve restare entro **6 ore a settimana** (2 ore × 3 giorni) per il sito, senza magazzino sincronizzato.
- **Stato:** proposta. Nessuna parte è ancora realizzata. Le decisioni aperte sono in §0.2.

---

## 0. Cosa cambia rispetto alla v2.0 e perché

### 0.1 Correzioni

| # | Nella v2.0 | Problema trovato | Nella v2.1 | Fonte |
|---|---|---|---|---|
| 1 | WhatsApp su due numeri: gioielli e pietre al 17, il resto al 21 | Contraddice la decisione del 03/11: tutti i link WhatsApp del sito vanno al numero centrale del 21 | Numero centrale del 21 come base. Nel messaggio compare la sede di riferimento. I due numeri sono la **decisione aperta D1** | `CLAUDE.md` (WhatsApp); `apps/web/src/lib/site-config.ts` righe 17-24; Journey J04 |
| 2 | Il registro salva le richieste con un campo note libero di 300 caratteri | Le note conterranno dati personali (taglie, occasioni, nomi). La regola del 03/11 dice che il registro privato non sta nel database pubblico del sito | Il registro salva **solo scelte a elenco e un codice**, mai testo libero né numero di telefono. Il testo libero va solo nel messaggio WhatsApp. Conservazione 30 giorni, `/privacy` aggiornata prima | `brainstorming marketing strategie.md` §16.3; decisione del 5/11 (un mese); `docs/impegni-legali.md` |
| 3 | Il registro abbina la riga alla chat e la segna «Risposto su WA» | Il registro non ha un identificativo, quindi una riga non si collega a una chat. Inoltre parte al clic e non all'invio: conta le intenzioni, non i messaggi | **Codice richiesta** breve (`V-XXXXX`) generato nel browser, scritto sia nel messaggio WhatsApp sia nel registro. In negozio si cerca la riga per codice | Analisi del flusso della v2.0 |
| 4 | Badge AI «discreto» con spiegazione nel tooltip, nota completa solo sopra la griglia | Sul telefono il tooltip non si vede. La nota non segue la foto condivisa né la scheda del pezzo. Molte foto sono di catalogo AI, non «indosso» | Etichetta **«AI» leggibile su ogni immagine AI**, senza testo solo al passaggio del mouse. Frase completa una volta sopra la griglia e nella scheda del pezzo | Decisione del 5/11 («etichetta AI leggibile»); `docs/impegni-legali.md`; AI Act art. 50 (da far verificare al consulente) |
| 5 | «Ritiro **o blocco** in Via Cavour» | «Blocco» suona come una riserva. La regola: «Mai "te lo mettiamo da parte"». La riserva nasce solo dopo la verifica | «Ritiro in Via Cavour 17 e 21» | `CLAUDE.md` (frase di chiusura) |
| 6 | «Ti mandiamo **3** foto reali» | Promessa fissa: non sempre ci sono 3 pezzi adatti. Rispondere non rientra nelle 6 h di Matteo: tocca alle commesse | «**Fino a 3** foto reali, in orario di negozio». Tempi e responsabilità di risposta scritti in §6 | Vincolo 6 h/settimana |
| 7 | Titoli `- Categoria:` attribuiti al CMS | Non è il CMS. Su 27 pezzi online (26 disponibili e 1 venduto), 23 hanno il titolo `- Categoria: …`. Causa probabile: i pezzi inviati dal Prompt Lab con «Vai al sito» arrivano senza testi (Fase 2 dello Studio) e prendono come nome la prima riga dell'analisi (`## IDENTIFICAZIONE - Categoria esatta`) | Correzione in tre punti: Studio (fonte), pulizia una tantum dei pezzi online, controllo nel sito che rifiuta i titoli con quel prefisso | Sito online 01/12; `main.py` riga 453; `api/server.py` (route foto al sito); `docs/STATO_PROGETTO.md` (Vai al sito del 19/11) |
| 8 | Notifiche: «riusare quelle già usate per Calendly» | Nel sito non esiste un servizio di notifica per Calendly. L'unico è `voucher-notify` (webhook n8n), ancora in prova | Al lancio **nessuna notifica**. In seguito, se serve, un riepilogo giornaliero via n8n con lo stesso schema di `voucher-notify` | `apps/web/src/lib/voucher-notify.ts`; `docs/n8n-buono-regalo.md` |
| 9 | Fascia pietre «elenco testuale» resa cliccabile | La fascia di oggi è uno scorrimento decorativo di 40 materiali, nascosto ai lettori di schermo. Filtrare per pietra richiede il campo `stoneTags` (J15), non ancora costruito | Nuova riga di 6-8 pillole, separata dallo scorrimento. Filtro per pietra solo dopo `stoneTags`; prima ogni pillola apre la scheda `/pietre/<slug>` o WhatsApp | `apps/web/src/app/page.tsx`; `PLAN_VETRINA.md` §2.1; `docs/STATO_PROGETTO.md` (J15) |
| 10 | Filtri «Argento e Pietre (n. 17)» e «Capi e Borse (n. 21)» decisi dalla categoria | La sede la sceglie chi pubblica, pezzo per pezzo (online c'è un anello in acciaio al 21 e una lente al 17). «(n. 17)» si legge come un contatore | Filtri sul **campo sede** del pezzo, etichetta «Argento e Pietre · Via Cavour 17». Le fasce di prezzo di oggi restano come seconda riga | `CLAUDE.md` (Sede del pezzo); `site-config.ts` righe 3-4 |
| 11 | Menu senza Idee regalo, Chi siamo, Buoni | Dicembre: Idee regalo serve. Le pagine hanno valore SEO | Menu a 5 voci con Idee regalo. Chi siamo, Pietre e Buoni restano raggiungibili da footer e link interni. Nessuna URL eliminata | `apps/web/src/app/` (pagine esistenti) |
| 12 | Nessun riferimento al chatbot | Il sito ha già un chatbot con il percorso «Cerco un regalo» → categoria → WhatsApp. Due «consulenti» affiancati confondono | Il chatbot non fa più la selezione: «Cerco un regalo» apre il Vassoio. Le FAQ del chatbot restano. **Decisione aperta D2** | `apps/web/src/lib/chatbot-engine.ts` righe 210-215 |
| 13 | Sezione «Dal bancone (Reel)» mantenuta | Oggi sotto «Dal bancone» ci sono video AI con etichetta. Accanto alla promessa «foto reali dal bancone» è una contraddizione | Titolo «I nostri Reel» finché sono video AI. «Dal bancone» solo per video veri girati in negozio | Sito online 01/12 |
| 14 | Headline «**Pezzi unici** in argento…» | Non tutti i pezzi sono unici (il filtro «Pezzi unici» ne conta 1) | «Argento, pietre e capi ricamati che non trovi altrove» (coerente con l'H1 di oggi) | Sito online 01/12 |
| 15 | Hero unica | Il carosello a più proposte era una scelta del 3/11 (J02) | La v2.1 conferma la hero unica: **sostituisce consapevolmente J02**. Va annotato nel Journey | Journey J02 |
| 16 | Due fasce di prezzo diverse non dichiarate | Griglia: fino a 30 / 30-50 / 50-80 / oltre 80 €. Vassoio: sotto 50 / 50-100 / 100-200 / oltre 200 € | Le due scale restano diverse di proposito: piccola spesa nella griglia, budget di richiesta nel Vassoio. Ognuna è definita in un solo punto del codice | Sito online 01/12 (prezzi da 14 a 280 €) |

### 0.2 Decisioni aperte (servono a Matteo prima della Fase 2)

- **D1 — DECISA il 01/12/2026 da Matteo: solo il numero centrale del 21.** Il 17 riceve le richieste di gioielli tramite il gruppo interno (§6). I due numeri si rivalutano in Fase 3 con i dati. Analisi che ha portato alla scelta:
  - *Centrale 21 (decisione in vigore):* un solo telefono da controllare e nessun messaggio perso. Ma le foto dei gioielli vanno chieste al 17 tramite il gruppo interno: un passaggio in più a ogni richiesta.
  - *Due numeri:* la richiesta arriva direttamente al banco che fotografa. Però servono due telefoni con WhatsApp Business verificati (J05 è ancora da provare per il 21) e si annulla la decisione del 03/11 per questo flusso.
  - *Raccomandazione:* partire col centrale 21. Valutare i due numeri dopo 30 giorni, guardando quante richieste riguardano il 17.
- **D2 — DECISA il 01/12/2026:** nel chatbot «Cerco un regalo» apre il Vassoio sulla scelta «Un regalo». Il resto del chatbot (FAQ, orari, persona) resta com'è.
- **D3 — DECISA il 01/12/2026:** il registro sta nel database Neon del sito, in uno schema separato `vassoio`, distinto da `buoni_regalo`. Matteo accetta esplicitamente questa eccezione alla regola §16.3: è ammessa perché il registro non contiene dati personali (solo scelte a elenco e codice, 30 giorni).
- **D4 — Orientamento del 01/12/2026 (finestre da confermare):** finché non ci sono ordini ogni giorno, risponde e fotografa **solo Matteo**, nelle sue presenze in negozio. Il tempo di risposta è dichiarato in modo onesto: «entro il giorno di apertura successivo». È lo stesso principio delle disponibilità limitate di Calendly. Con questo impegno, il Vassoio può partire prima di Natale senza pesare sulle commesse. Dettagli in §6 punto 4. Analisi precedente: La Fase 1 si fa subito. Per la Fase 2 il consiglio è il Vassoio senza registro entro il 12/12, e registro e dashboard dopo l'Epifania. Alternativa: tutta la Fase 2 dopo il 7/1.
  - Il Vassoio a dicembre mette foto e risposte sulle commesse nel momento di massimo lavoro al banco. Per questo la Fase 2a parte solo se la routine §6 è **concordata prima con titolare e commesse** (prerequisito, §7). Se non lo è, meglio dopo il 7/1.

---

## 1. Contesto, visione e vincoli

### Il problema
Due negozi pieni di pezzi unici o in poche unità, venduti al banco senza gestionale né lettori di codici. Sincronizzare l'inventario online non è sostenibile. Quando una cliente scrive su WhatsApp, la consulenza uno a uno converte bene.

### La visione
Il sito smette di comportarsi da catalogo completo e diventa una vetrina di stile che fa partire la conversazione:
- **Online c'è un assaggio:** in home la selezione ruota da sola. I pezzi escono da «Appena arrivati» dopo 8 settimane (restano però pubblicati nelle altre pagine del catalogo): a 2-3 novità a settimana, in home restano 16-24 pezzi, coerente con la regola dei 15-20. Oggi i pezzi online sono 27, tutti pubblicati dal 30/10: la rotazione non è ancora partita e la regola va controllata quando parte. Da decidere a parte se i pezzi vecchi debbano uscire anche dal catalogo.
- **La scelta vera avviene al banco:** in 3 tocchi la cliente dice cosa cerca e riceve su WhatsApp fino a 3 foto o video **reali** di pezzi presenti in negozio quel giorno. Sul sito le immagini possono essere AI; su WhatsApp sono sempre vere. Questa differenza va detta, perché è un punto di forza.

### Vincoli non negoziabili
- **Sostenibilità:** massimo 6 h/settimana per il sito. Le risposte alle richieste sono lavoro del banco, in orario di negozio (§6).
- **Niente carrello né checkout:** nessuna registrazione e nessuna disponibilità garantita. Frase di riferimento: «Scrivici, ti diciamo se è disponibile». La riserva nasce solo dopo la verifica in negozio.
- **Preservare l'esistente:** brand, SEO locale, privacy e cookie, Calendly (videochiamata 15 min, già online), pagine Pietre, Idee regalo, Buoni, Chi siamo, il back-office delle consulenze (Google Calendario e Fogli) e il flusso buoni in corso. Nessuna URL eliminata.
- **Registro in sola ricezione:** nessuna API Meta/WhatsApp Business. Si risponde a mano dall'app WhatsApp.
- **Niente strumenti di terzi sul sito** senza aggiornare prima `/cookie` e `/privacy` (regola di `CLAUDE.md`). Il Vassoio non carica script esterni e non usa cookie.

---

## 2. Analisi differenziale (sito del 01/12/2026)

| Elemento attuale | Diagnosi | Azione v2.1 |
|---|---|---|
| **Hero a carosello** (argento, regalo, consulenza, negozi) | Disperde l'attenzione. La videochiamata in cima è un passo troppo impegnativo per chi non conosce il negozio | Una hero sola, CTA primaria «Chiedi le proposte dal bancone» (da Fase 2a), secondaria «Guarda la vetrina» |
| **Titoli `- Categoria: …`** su 23 pezzi, alcuni troncati | Rompono la percezione artigianale | Titoli evocativi di massimo 2 righe; correzione alla fonte nello Studio (§4, Modulo B) |
| **Frase AI ripetuta su ogni card** («Indosso e abbinamenti simulati…») | Rumore visivo | Etichetta «AI» breve e leggibile sulla card; frase completa una volta sopra la griglia e nella scheda |
| **«Sfoglia per tipo» con contatori** («1 pezzo online») | Fa sembrare i negozi vuoti | Togliere i contatori; togliere la sezione se i filtri della griglia la rendono doppia |
| **Scorrimento di 40 pietre** (decorativo) | Passivo | Resta come decorazione. Sotto, una riga di pillole cliccabili (§4, Modulo C) |
| **Categorie miste** «Bijoux» e «Gioielli» | Due nomi per la stessa cosa | Uniformare a «Bijoux» nei pezzi online |
| **Venduto: «Guarda i simili»** | Non apre una conversazione | «Chiedi un pezzo simile» su WhatsApp, citando il pezzo venduto |
| **«Dal bancone» sopra video AI** | Contraddice «foto reali» | Rinominare finché i video sono AI |
| **Chatbot con percorso regalo** | Si sovrappone al Vassoio | «Cerco un regalo» apre il Vassoio (D2) |
| **Pietra della settimana, Reel, Recensioni Google, Vieni a trovarci, Consulenza** | Punti di forza | Restano; si aggiungono inviti discreti al Vassoio |

---

## 3. Architettura della home (dall'alto)

1. **Header (sticky, minimale)**
   - Logo «I Monili Ravenna» (`Via Cavour 17 · 21`)
   - Menu: `Vassoio su misura` · `La vetrina` · `Idee regalo` · `Consulenza` · `Negozi`
   - Pulsante `WhatsApp` (numero centrale). In Fase 3, eventualmente, `Sul bancone`.
2. **Hero**
   - **Titolo:** «Argento, pietre e capi ricamati che non trovi altrove. Scelti con te, come al bancone.»
   - **Sottotitolo:** «Online vedi solo un assaggio dei nostri due negozi di Ravenna. Dicci cosa cerchi: ti mandiamo fino a 3 foto vere dal bancone, senza impegno.»
   - **CTA primaria:** `Chiedi le proposte dal bancone` → `#vassoio-su-misura`
   - Titolo, sottotitolo e CTA vanno online **con il Vassoio (Fase 2a)**, non prima: non si annuncia un servizio che non è ancora attivo. In Fase 1 la hero resta neutra (§7).
   - **CTA secondaria:** `Guarda la vetrina` → griglia
   - **Barra di fiducia:** `Spediamo in tutta Italia` · `Ritiro in Via Cavour 17 e 21` · `Ti rispondiamo noi, dal negozio`
   - Video di sfondo: se è AI, con etichetta «AI» come oggi.
3. **Vassoio su misura** (`#vassoio-su-misura`): §4, Modulo A.
4. **Pietre:** scorrimento decorativo + riga di pillole cliccabili (§4, Modulo C).
5. **La vetrina** («Un assaggio dai nostri negozi»)
   - Nota unica sopra la griglia: «Qui vedi una piccola parte dei nostri pezzi. Alcune foto sono create con l'intelligenza artificiale per mostrarli indossati: le riconosci dall'etichetta AI. Su WhatsApp ti mandiamo solo foto vere.»
   - Filtri riga 1: `Tutto` · `Argento e Pietre · Via Cavour 17` · `Capi e Borse · Via Cavour 21` (sul campo sede). Riga 2: le fasce di prezzo di oggi. `Idee regalo` è un link alla pagina, non un filtro.
   - Card ripulite. I pezzi venduti mostrano «Ha già trovato casa» → `Chiedi un pezzo simile`.
6. **Sezioni editoriali e di fiducia:** La pietra della settimana · I nostri Reel (vedi §0.1 n. 13) · Recensioni Google · Vieni a trovarci (con invito alla videochiamata di 15 min).
7. **Footer:** come oggi (dati legali, P. IVA, privacy, cookie, condizioni di vendita), con in più i link a Chi siamo, Pietre e Buoni regalo.

---

## 4. Specifiche funzionali

### Modulo A — «Vassoio su misura» (3 tocchi)
**Obiettivo:** togliere l'imbarazzo della chat vuota e far arrivare su WhatsApp richieste già complete di categoria, stile e budget.

- **Passo 1 — Cosa cerchi?** (una scelta). La sede di riferimento serve solo come indicazione nel messaggio e nel registro.
  - `Un gioiello (argento e pietre)` → sede: 17
  - `Un capo, una borsa o un accessorio` → sede: 21
  - `Un regalo (e vorrei un consiglio)` → sede: entrambe
  - `Qualcosa da abbinare a un capo che ho già` → sede: entrambe. Il messaggio aggiunge: «Ti mando qui sotto la foto del capo a cui vorrei abbinarlo.»
- **Passo 2 — Che atmosfera o colore ti attira?** (al massimo 2)
  - `Elegante e luminoso` · `Boho, ricami e colore` · `Particolare, pezzo unico` · `Toni caldi (ambra, terra)` · `Toni freddi (blu, verde, argento)` · `Lascio fare a voi`
  - `Lascio fare a voi` esclude le altre scelte.
- **Passo 3 — Quanto vorresti spendere, più o meno?** (una scelta)
  - `Sotto i 50 €` · `50-100 €` · `100-200 €` · `Oltre 200 €` · `Non ho un limite, basta che mi colpisca`
- **Campo facoltativo (1 riga, massimo 300 caratteri):** «Vuoi aggiungere un dettaglio? (es. taglia, pietra preferita, occasione)». Va **solo nel messaggio WhatsApp**, mai nel registro.
- **Anteprima dal vivo** del messaggio in italiano naturale, per esempio:
  > Ciao! Ti scrivo dal Vassoio su misura sul sito (rif. V-7K3QF).
  > Cerco: un gioiello in argento e pietre, per il negozio Argento e Pietre di Via Cavour 17.
  > Mi piace: toni freddi (blu, verde, argento).
  > Budget: 50-100 €.
  > Dettaglio: misura 16, per un compleanno.
  - Il prefisso fisso «Ti scrivo dal Vassoio su misura sul sito» permette di mettere l'etichetta `Dal sito` in WhatsApp Business.
- **Codice richiesta:** `V-` + 5 caratteri senza simboli ambigui (niente 0/O, 1/I), generato nel browser all'apertura del Vassoio. Stesso stile del codice pezzo `M-XXXXX`.
- **Riga sotto il pulsante:**
  - Fase 2a (nessun dato salvato): «Si apre WhatsApp con il messaggio pronto. Il sito non salva nulla.»
  - Dalla Fase 2b (registro attivo): «Si apre WhatsApp con il messaggio pronto. Sul sito teniamo solo le tue scelte e il codice per 30 giorni. Privacy.»
- **CTA primaria:** `Apri WhatsApp e ricevi le foto dal bancone`. È un vero link `<a href="https://wa.me/…">`, così funziona anche senza JavaScript. Il registro parte nel clic, senza bloccare l'apertura.
- **CTA secondaria (secondo gradino):** «Ci conosci già o preferisci vedere i pezzi dal vivo? Prenota 15 minuti in videochiamata» → link Calendly esistente (`NEXT_PUBLIC_CONSULTATION_BOOKING_URL`). Compare solo se il link è attivo, come oggi.
- **Accessibilità:** scelte come pulsanti veri (`aria-pressed`), usabili da tastiera, tocco minimo 44 px, nessuna animazione con «riduci movimento».

**Instradamento WhatsApp (D1, deciso)**
- Sempre `https://wa.me/393757713966?text=…` (centrale 21, funzione `whatsappNumber()` di `site-config.ts`). La sede di riferimento compare solo nel testo del messaggio.

### Modulo B — Pulizia schede e pezzi venduti
- **Titoli, alla fonte (Studio, questo repo):** un pezzo inviato con «Vai al sito» senza testi non deve prendere come nome la prima riga dell'analisi. Prima di correggere va verificata la funzione che oggi ricava il nome. Il nome viene dalla sezione «DESCRIZIONE AI» o resta vuoto e si chiede.
- **Titoli, nel sito:** `product-fiche-validation` rifiuta i titoli che iniziano con `- ` o contengono `Categoria:`. Massimo 2 righe nella card.
- **Pulizia una tantum:** nuovo titolo per i 23 pezzi online, proposto dall'AI e approvato da Matteo in `/admin/review`. Si unificano anche «Gioielli» e «Bijoux».
- **Trasparenza AI:** sulla card, etichetta «AI» leggibile con testo breve (`Foto AI` per il catalogo, `Indossato AI` per la foto indossata), sempre visibile e non solo al passaggio. Nella scheda del pezzo, la frase completa sotto la galleria. Le foto vere non hanno etichetta.
- **Venduto:** resta «Ha già trovato casa». CTA `Chiedi un pezzo simile` → WhatsApp con messaggio «Ciao! Ho visto sul sito [titolo] (rif. M-XXXXX), che ha già trovato casa. Avete qualcosa di simile? (rif. V-XXXXX)». Nel registro: sorgente `venduto_simile`, riferimento il codice del pezzo.

### Modulo C — Pietre cliccabili
- Una riga di 6-8 pillole con un pallino di colore (es. Ametista, Zaffiro, Turchese, Labradorite, Quarzo rosa, Opale), **separata** dallo scorrimento decorativo.
- **Prima di `stoneTags` (J15):**
  - se esiste la pagina `/pietre/<slug>` → la apre;
  - altrimenti si apre in pagina una card compatta: «Non abbiamo fotografato tutti i nostri pezzi con [pietra], ma in Via Cavour 17 ne abbiamo quasi sempre. Vuoi vedere cosa c'è oggi?» + pulsante WhatsApp (sorgente `pietra`).
- **Dopo `stoneTags`:** se ci sono pezzi online con quella pietra, filtra la griglia e ci scorre (con `Mostra tutto`); se non ce ne sono, card come sopra.
- Valgono le regole di `pietre.ts`: nessuna promessa di salute o fortuna.

---

## 5. Registro richieste («Radar») in sola ricezione

**A cosa serve davvero.** Con il numero centrale (D1) i messaggi arrivano già su un solo telefono, quindi il rischio di perderli tra due telefoni sparisce. Il registro serve soprattutto a **misurare**: quante richieste, da dove, per quale sede, con quale budget. Serve anche, una volta a settimana, a controllare i codici rimasti senza risposta. Con D1 = due numeri torna utile anche per il controllo quotidiano.

### Flusso (non blocca mai)
1. Al clic sul pulsante WhatsApp (Vassoio, pietra, venduto) parte `navigator.sendBeacon` (o `fetch` con `keepalive: true`) verso `POST /api/vassoio-requests`.
2. Il link `wa.me` si apre comunque, anche se il server non risponde o restituisce un errore.
3. Il registro conta i **clic**, non i messaggi inviati. La conferma che il messaggio è arrivato è il codice letto in WhatsApp.

### Dati salvati
```json
{
  "code": "V-7K3QF",
  "source": "vassoio | pietra | venduto_simile",
  "shop_hint": "via-cavour-17 | via-cavour-21 | entrambe",
  "category": "gioiello | capo_borsa_accessorio | regalo | abbinamento | null",
  "styles": ["elegante | boho | particolare | caldi | freddi | lascio_fare"],
  "budget": "sotto_50 | 50_100 | 100_200 | oltre_200 | nessun_limite | null",
  "has_details": true,
  "reference": "slug pietra o codice pezzo M-XXXXX (facoltativo)"
}
```
- **Solo valori a elenco, validati sul server.** Qualsiasi altro valore viene rifiutato (400). Niente testo libero, nome o telefono. Nessun IP conservato oltre la finestra del limite anti-spam.
- In più il server aggiunge: `id`, `created_at`, `status` (`nuova` | `risposta`), `answered_at`.
- **Conservazione:** righe cancellate dopo 30 giorni (decisione del 5/11). La cancellazione avviene a ogni inserimento o con un'attività pianificata.

### Regole
- **Solo ricezione:** nessuna API Meta e nessun invio dal pannello.
- **Isolamento:** endpoint e tabelle nuovi (schema `vassoio`, D3). Non si toccano webhook, back-office consulenze, Calendly, buoni, ingest dallo Studio.
- **Anti-spam:** limite leggero su Postgres, con lo stesso schema già usato per i buoni (`voucher-rate-limit`). Un limite solo in memoria non funziona su Vercel. Si accettano solo richieste dalla stessa origine.
- **Vista admin:** pagina «Richieste dal sito» in `/admin`, già protetta.
  - Righe ordinate per data decrescente, con ricerca per codice e filtro per sede.
  - Un solo cambio di stato: `Nuova` → `Risposta`.
  - In cima, i totali degli ultimi 7 e 30 giorni per sorgente e per sede.
- **Notifiche:** nessuna al lancio. Eventuale riepilogo giornaliero via n8n (schema `voucher-notify`, webhook con token), solo dopo che il flusso buoni è in produzione.
- **Prima di attivare il registro:** aggiornare `/privacy` (finalità: rispondere e misurare l'interesse; base proposta: interesse legittimo, da far verificare al consulente; 30 giorni; nessun dato di contatto) e il test `legal-compliance`. Nessun cookie, quindi `/cookie` non cambia.

---

## 6. Processo operativo (bollini, 6 h/settimana)

1. **Regola dei 15-20 pezzi:** la rotazione automatica a 8 settimane, con 2-3 novità a settimana, la mantiene senza lavoro in più.
2. **Bollini sui cartellini:** solo i pezzi fotografati e online hanno un bollino adesivo colorato in negozio.
3. **Venduto:** quando si vende un pezzo col bollino, la commessa fotografa il cartellino e lo manda nel gruppo WhatsApp interno. Fino al passaggio del Giorno 3 il pezzo può risultare ancora disponibile online. È accettabile, perché ogni CTA dice «ti diciamo se è disponibile».
4. **Risposte alle richieste — regola attuale (01/12/2026): risponde solo Matteo.**
   - **Promessa dichiarata** vicino al pulsante del Vassoio: «Ti rispondiamo noi dal negozio, con foto vere, entro il giorno di apertura successivo.»
   - **Risposta automatica** di WhatsApp Business sul 21, sempre attiva: «Ciao! Abbiamo ricevuto la tua richiesta. Scegliamo i pezzi al bancone e ti mandiamo le foto entro il giorno di apertura successivo.»
   - **Finestre fisse:** per foto e risposte Matteo usa le stesse fasce di disponibilità impostate su Calendly per le videochiamate da 15 minuti (deciso il 01/12/2026). Le fasce sono configurate nell'account Calendly, non in questo repo: se cambiano lì, cambiano anche qui. Nella stessa fascia, prima le videochiamate prenotate, poi le richieste del Vassoio. Fuori dalle fasce si risponde solo se c'è tempo.
   - **Controllo:** se tra due fasce passano più di due giorni di apertura, la promessa diventa «entro due giorni di apertura».
   - **Conteggio del tempo:** queste ore si aggiungono alle 6 h della routine. Si segnano per 30 giorni.
   - **Quando si cambia:** con ordini ogni giorno, la risposta passa a una persona dedicata secondo lo schema qui sotto.
   - Schema per quando ci sarà una persona dedicata (lavoro del banco):
   - Chi tiene il telefono del 21 risponde in orario di negozio, entro la giornata.
   - Se la richiesta riguarda il 17, la inoltra al gruppo interno; il 17 scatta le foto e le rimanda.
   - Prima risposta subito, anche senza foto: «Ciao! Ricevuto (V-XXXXX), passo al bancone e ti mando le foto entro oggi.»
   - Le foto vanno sempre su fondo neutro, con il prezzo.
   - Il testo pronto va aggiunto a `docs/messaggi-ordine-pronti.md`.
5. **Routine settimanale di Matteo (2 h × 3 giorni):**
   - **Giorno 1:** 2-3 novità forti (o un abbinamento tra i due negozi) con la Scheda pezzo dello Studio, caricamento e bollini.
   - **Giorno 2:** Instagram e Profilo Google con l'invito al Vassoio («Scrivici budget e colore, ti mandiamo fino a 3 foto dal bancone, senza impegno»).
   - **Giorno 3:** «Ha già trovato casa» per i pezzi venduti; nel registro, i codici della settimana ancora `Nuova` confrontati con la chat; due righe di numeri nel registro risultati (J14).

---

## 7. Prerequisiti e roadmap

### Prerequisiti
- **J05:** WhatsApp Business del 21 verificato su telefono e PC, con l'etichetta `Dal sito` creata. Senza questo non si lancia il Vassoio.
- **Routine di risposta (§6 punto 4):** fasce Calendly controllate (al massimo due giorni di apertura tra una e l'altra) e risposta automatica di WhatsApp Business attiva sul 21. Senza questo non si lancia il Vassoio.
- **Vercel Pro** prima di raccogliere richieste in modo stabile (decisione del 5/11: Hobby non ammette l'uso commerciale).
- **D2-D4** decise (D1 decisa il 01/12).

### Fase 1 — Pulizia (subito, prima del picco di Natale)
- Correzione della fonte dei titoli nello Studio, controllo nel sito, pulizia dei 23 titoli, uniformare Bijoux/Gioielli.
- Etichetta «AI» breve su card + frase unica sopra la griglia e nella scheda.
- Togliere i contatori («Sfoglia per tipo»).
- Hero unica ma **neutra**, senza la promessa delle foto dal bancone: per esempio «Argento, pietre e capi ricamati che non trovi altrove.» con CTA `Scrivici cosa cerchi` (WhatsApp, messaggio generico) e `Guarda la vetrina`.
- Rinominare «Dal bancone» se i video restano AI.

### Fase 2a — Vassoio senza registro (consigliato entro il 12/12, D4)
- Componente `#vassoio-su-misura` con codice V-, anteprima, instradamento e link Calendly.
- Testi definitivi della hero (§3 punto 2) e invito al Vassoio nelle sezioni editoriali, insieme al componente.
- CTA `Chiedi un pezzo simile` sui venduti; pillole pietre (versione senza `stoneTags`).
- Chatbot: «Cerco un regalo» apre il Vassoio (D2).
- È solo frontend: niente dati salvati e nessuna modifica alla privacy necessaria.

### Fase 2b — Registro (dopo Vercel Pro e privacy; consigliato dopo il 7/1)
- `/api/vassoio-requests`, schema `vassoio`, limite anti-spam, cancellazione a 30 giorni, pagina admin.

### Fase 2c — Pietre filtrabili
- Campo `stoneTags` nello Studio e nel sito (J15), poi filtro della griglia dalle pillole.

### Fase 3 — Dopo 30 giorni di dati
- Lettura del registro: clic per sorgente, quota 17/21, budget più scelti, codici arrivati in chat rispetto ai clic.
- Si decide se passare a due numeri (D1) e se serve il raccoglitore `Sul bancone` (2-4 pezzi salvati nel browser per una richiesta unica).

---

## 8. Come si verifica

- **Test del sito** (`vitest`):
  - costruzione del messaggio WhatsApp per ogni combinazione dei 3 passi;
  - massimo 2 stili e «lascio fare» esclusivo;
  - codice V- senza caratteri ambigui;
  - validazione del payload (valori fuori elenco → 400; testo libero rifiutato);
  - titoli con `Categoria:` rifiutati;
  - `legal-compliance` aggiornato.
- **Test dello Studio** (`python -m pytest tests`): un pezzo inviato con «Vai al sito» senza testi non ha come nome la riga dell'analisi.
- **Prove a mano su telefono:**
  - Vassoio completo fino a WhatsApp aperto con testo e codice corretti;
  - con JavaScript spento il link si apre lo stesso;
  - con endpoint spento WhatsApp si apre comunque;
  - etichetta AI leggibile senza hover;
  - con «riduci movimento» nessuna animazione.
- **Prima di ogni pubblicazione:** typecheck, lint e build del sito puliti; nessuna nuova richiesta verso domini di terzi (controllo nella scheda Rete del browser).

---

## 9. Fuori scope
- Carrello, checkout, account cliente, disponibilità in tempo reale.
- Risposte dal pannello o API WhatsApp Business.
- Registro ordini/riserve (resta J08, separato) e buoni (flusso n8n in corso).
- Gestionale di magazzino (progetto separato).
