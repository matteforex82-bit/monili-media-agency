# Buono regalo digitale: workflow completo (analisi, 30/11/2026)

Documento di **sola analisi**. Non è stato scritto né modificato codice. Serve a decidere, con Matteo, come collegare il buono regalo a una scheda del sito e fin dove automatizzare acquisto, emissione e invio.

Fonti lette: `brainstorming marketing strategie.md` §10 e §16, `docs/prd-back-office.md` §5 e `back-office/README.md` (sul branch `studio-percorso-unico`, vedi sotto), `docs/impegni-legali.md` §3bis, `docs/interventi-richiesti-matteo.md` voci 6, 11, 13 e 19, `Chatbot Sito/SPECIFICA_CHATBOT.md`. Codice del sito nel repo `Ecosistema Monili/apps/web` (remoto `monili-vetrina`).

> **Aggiornamento 30/11/2026:** esiste un primo workflow n8n di esercizio (invio mail con PNG allegato) — stato, lezioni e proposta per la versione reale in `docs/n8n-buono-regalo.md`.

> **Conferme di Matteo, 01/12/2026:** i negozi 17 e 21 sono la stessa impresa familiare con la stessa partita IVA. I buoni emessi dall'1 al 25 dicembre 2026 scadono il 10 gennaio 2027. Le parti successive sono analisi storica: dove riportano scelte diverse o ancora aperte su questi due punti valgono queste conferme. Il trattamento fiscale e le condizioni restano da verificare con il consulente.

---

## 1. Cosa esiste già

Il buono digitale è stato progettato e in parte costruito il 24 e 25/11/2026. Le regole decise sono queste:
- **un buono vale in un solo negozio** (17 o 21);
- **13 taglie fisse**: 25, 50, 75, 100, 125 e 150 €, poi 200, 250, 300, 350, 400, 450 e 500 €;
- **al portatore**, con uso parziale e saldo;
- **scadenza ordinaria a un mese** dall'emissione; per emissioni dall'1 al 25 dicembre 2026 scadenza 10/1/2027, confermata da Matteo;
- **i buoni cartacei del negozio restano a mano**, fuori dal sistema.

### 1.1 Dove si trova ogni pezzo

| Pezzo | Dove | Stato |
|---|---|---|
| Pagina `/buoni-regalo` con modulo, taglie, scelta del negozio, del metodo di pagamento e della consegna (digitale o ritiro), tema natalizio | Sito, `src/app/buoni-regalo/page.tsx`, `src/components/gift-voucher-form.tsx` | **Pushata** su `monili-vetrina` master (commit 24b2cb4 → 0680280). **Online dà 404**: mancano le variabili `GIFT_VOUCHER_*` su Vercel. È `noindex`, fuori da menu e sitemap |
| API `POST /api/buoni-regalo`: valida la richiesta, chiama la Web App di Google con una chiave e restituisce le istruzioni di pagamento (IBAN o link del negozio scelto, causale `Buono regalo <riferimento>`) | Sito, `src/app/api/buoni-regalo/route.ts`, `src/lib/gift-voucher.ts` (+ test) | Pushata, spenta senza variabili. Limite di 5 richieste in 10 minuti per IP, tenuto in memoria |
| Registro privato: foglio «Buoni» e «Movimenti», codici `MD-XXXX-XXXX-XXXX` casuali (alfabeto senza caratteri ambigui), stati (in attesa, attivo, usato, scaduto, annullato), uso con `LockService` contro i doppi addebiti, menu «Buoni» (attiva, verifica, usa, annulla, coerenza), trigger giornaliero dei buoni scaduti, `doPost` che crea **solo** richieste «in attesa» | Copia in `back-office/apps-script/buoni.gs`. **La copia viva è nel progetto Apps Script del foglio «Buoni digitali 2026»** sull'account Google del negozio | Installato il 25/11 (riferito da Matteo). Collaudo con dati finti riuscito in locale |
| PRD del back-office e README | `docs/prd-back-office.md`, `back-office/README.md` | **Solo sul branch locale `studio-percorso-unico`** (ultimo commit 2a69bf4), **non unito a `master`**. Su master questi file non ci sono |
| Variabili d'esempio | Sito, `apps/web/.env.example` (`GIFT_VOUCHER_WEBAPP_URL`, `_KEY`, `_TEST_MODE`, `_IBAN_17/21`, `_SATISPAY_17/21`, `_SUMUP`) | Valori veri solo nel `.env.local` del PC |

### 1.2 Cosa manca, passo per passo

| Passo del workflow | Stato |
|---|---|
| 1. Scheda prodotto del buono nel catalogo, selezionabile dallo Studio | **Manca.** `ProductFiche` (`src/lib/product-fiche.ts`) non ha un tipo «buono». La pagina `/buoni-regalo` non è collegata da nessuna parte |
| 1b. Promozione su Instagram e Reel | **Manca**, e per ora è vietata: non si annuncia nulla prima del collaudo (PRD §10.2, chatbot: «buoni da non menzionare») |
| 2. Acquisto | **Parziale.** C'è il modulo, ma è solo una richiesta: genera un riferimento e mostra IBAN o link |
| 2b. Pagamento online con conferma automatica | **Manca.** Bonifico, link SumUp e link Satispay non avvisano il sito: il pagamento si controlla a mano |
| 3. Generazione del buono: codice, scadenza, registro | **Esiste** nel foglio (attivazione manuale da menu) |
| 3b. PDF o immagine del buono, QR | **Manca** |
| 4. Invio automatico all'acquirente o al destinatario | **Manca, ed è escluso da una decisione del 24-25/11**: oggi invia Matteo a mano. Il modulo non ha il campo e-mail del destinatario (ha solo il nome e un messaggio) |
| 5. Uso in negozio | **Parziale.** Funziona dal menu del foglio. Manca la pagina da telefono per le commesse, che serve anche a leggere il QR |
| Promemoria di scadenza | **Manca** (previsto semi-manuale con link `wa.me`) |

### 1.3 Pagamenti ed e-mail già configurati o previsti

- **Pagamenti** (dichiarati in `src/config/legal.ts`): bonifico SEPA anticipato (due IBAN, uno per negozio), link SumUp (uno per entrambi), Satispay (due account, uno per negozio), pagamento in negozio al ritiro. **Nessun checkout online**: niente Stripe, niente API SumUp o Satispay, nessun webhook.
- **E-mail**: nessun servizio di invio configurato. La casella `info@imoniliravenna.it` è dichiarata sul sito ma **non esiste ancora** (intervento voce 19). L'unico modo gratuito già disponibile è `MailApp` di Apps Script dall'account Gmail del negozio.
- **Hosting**: Vercel con **piano Hobby**, che le regole di Vercel limitano all'uso personale non commerciale ([fair use](https://vercel.com/docs/limits/fair-use-guidelines)). Una vendita online rafforza il motivo per passare a Pro (intervento già aperto).

---

## 2. Cosa la richiesta cambia rispetto alle decisioni già prese

Quattro punti della richiesta vanno contro decisioni scritte. Non sono errori: sono **decisioni da riaprire esplicitamente** prima di costruire.

1. **Invio automatico.** Il PRD del back-office (§2 e §5) dice «nessun invio automatico»: Matteo attiva il buono e lo invia dopo aver visto l'incasso.
2. **Pagamento online.** `src/lib/legal-content.ts` dichiara che il sito **non prevede pagamento o checkout online** e che si vende via WhatsApp o Instagram. Un checkout cambia la prassi di vendita: va aggiornato **prima** `/condizioni-vendita` (regola del `CLAUDE.md`).
3. **Importo.** Il PRD Journey §10.1 dice «importo libero». Il 25/11 è stato sostituito con le 13 taglie fisse, ma il PRD Journey non è stato aggiornato.
4. **Finestra di Natale.** Il PRD Journey §16.2 dice «buoni emessi dal 3/11 al 24/12 scadono il 25/1/2027». Il codice (`CHRISTMAS` in `gift-voucher.ts`) e lo script (`CONFIG.NATALE` in `buoni.gs`) usano invece **dal 25/11 al 25/12**. Va scelta una delle due e allineati PRD, sito e script.

---

## 3. Il nodo tecnico: «automatico» richiede un pagamento che si conferma da solo

Il buono si può emettere e inviare in automatico solo se il sistema **sa** che il pagamento è avvenuto. Bonifico, link SumUp e link Satispay non lo comunicano al sito: qualcuno deve guardare il conto e collegare l'incasso alla richiesta. Per questo il disegno attuale è semi-manuale.

L'automatico serve un checkout che avvisa il sito con un **webhook firmato**: Stripe Checkout, oppure le API di SumUp o di Satispay Business.

Limite da tenere presente: la Web App di Apps Script (`doPost`) **non riceve le intestazioni HTTP** e risponde con un reindirizzamento, quindi non può verificare la firma di un webhook (es. `Stripe-Signature`). Il webhook deve arrivare su una route del sito su Vercel. Quella route verifica la firma e poi chiama lo script con la chiave. Oggi lo script accetta dal sito solo la creazione di richieste. Un comando «attiva» chiamabile da fuori sarebbe un punto nuovo e delicato: va protetto con una chiave diversa e con un controllo che l'importo pagato coincida con la taglia richiesta.

---

## 4. Il buono come «scheda prodotto»: cosa si può fare e cosa non va

**Obiettivo:** il buono deve stare nel catalogo, si deve poter scegliere dallo Studio e lo si deve poter pubblicizzare come un pezzo. Il modello attuale però è fatto per i pezzi fisici:
- **Prezzo unico.** `ProductFiche.price` è un solo numero; il buono ha 13 taglie.
- **Stati di disponibilità.** Gli stati (`disp`, `unique`, `sold`, `req`) e il pulsante WhatsApp «Chiedi disponibilità» non hanno senso per un buono: il pulsante deve portare a `/buoni-regalo`.
- **Frase di chiusura.** «Scrivici, ti diciamo se è disponibile» non vale per il buono. Serve una chiusura propria, per esempio «Regalalo dal sito, scegli il negozio».
- **Regole di pubblicazione.** `publish-readiness.ts` applica regole per categoria (sedi, foto). Un buono finirebbe in categorie che non sono sue.
- **Studio.** `piano.py` (`eligible_pieces`) e la pipeline dei Reel prenderebbero il buono come un pezzo qualsiasi. Ma «il gioiello parte sempre dalla foto reale»: per il buono l'immagine è una grafica disegnata (il cartellino natalizio della pagina), e non va trattata come foto di prodotto.
- **Idee regalo e chatbot.** `giftBands()` lo mostrerebbe nelle fasce di prezzo, e la specifica del chatbot dice di non menzionare i buoni finché il registro non è collaudato.

**Tre modi possibili (decisione D1):**
- **(a) Scheda vera del catalogo** con un tipo `voucher`. Ha prezzo «da 25 €», l'elenco delle taglie, un pulsante verso `/buoni-regalo` ed è esclusa da disponibilità e fasce. È la più integrata ma tocca il modello, la pubblicazione, lo Studio e il chatbot.
- **(b) Pagina e riquadro editoriale** (consigliata). `/buoni-regalo` resta la «scheda». Si aggiunge un riquadro «Regala un buono» in home, in Idee regalo e nella pagina di un pezzo esaurito (come prevede il journey). Nello Studio si aggiunge un **tipo di contenuto «Buono regalo»**, separato dai pezzi, con una grafica fissa e il link alla pagina. Si tocca poco codice e non c'è rischio che il buono entri nelle logiche dei pezzi.
- **(c) Solo link** da Instagram (bio o Storia) alla pagina, senza nulla nel catalogo. È la più rapida, ma il buono non si può selezionare dallo Studio.

---

## 5. Due architetture proposte

Entrambe partono da ciò che c'è: pagina del sito, registro nel foglio e codici `MD-`.

### Architettura A: semi-automatica, costo zero (evoluzione del disegno attuale)

```
Cliente → /buoni-regalo (sceglie negozio, taglia, metodo, contatto, destinatario facoltativo)
        → richiesta «in attesa» nel foglio + istruzioni di pagamento (IBAN/SumUp/Satispay, causale col riferimento)
Matteo  → vede l'incasso, menu «Attiva» (un clic)
Script  → genera codice e scadenza (già fatto)
        → NUOVO: crea il PDF dal modello (Google Docs/Slides → PDF) con codice, QR, negozio, importo, scadenza, messaggio
        → NUOVO: invia l'e-mail all'acquirente con il PDF allegato (MailApp), oppure prepara il link WhatsApp
Commessa → NUOVO: pagina da telefono (Web App Apps Script con accesso Google dello staff): legge il QR o scrive il codice → verifica → usa
```

- **Cosa diventa automatico:** PDF, QR ed e-mail partono da soli **dopo** il clic di attivazione. Il controllo dell'incasso resta umano. Questo rispetta la regola «nessun credito senza pagamento verificato».
- **Costi fissi:** 0 €. Apps Script, Fogli, Docs e MailApp sono gratuiti. Restano le commissioni che il negozio già paga: SumUp con link **2,50%** ([tariffe SumUp](https://sumup.com/it-it/tariffe/)), Satispay secondo il contratto in essere, bonifico secondo la banca.
- **Limiti:**
  - l'account Gmail gratuito ha una quota giornaliera di destinatari (circa 100 al giorno), sufficiente per il volume di un negozio;
  - l'e-mail parte dall'indirizzo Gmail del negozio finché `info@` non esiste;
  - l'attesa della cliente dipende da quando Matteo controlla gli incassi (va scritto un tempo, es. «entro un giorno lavorativo»).
- **Lavoro stimato:** 1-2 giornate. Servono il modello PDF, il QR (un'immagine generata da un servizio o da una libreria nello script; preferibile una soluzione che non mandi il codice a terzi), il testo dell'e-mail, la pagina da telefono e i test con dati finti.
- **Per Natale:** realistica, se arrivano in tempo parere fiscale, condizioni e privacy.

### Architettura B: automatica con checkout online

```
Cliente → /buoni-regalo → «Paga con carta» → Stripe Checkout (pagina ospitata da Stripe, redirect)
Stripe  → webhook firmato → route del sito su Vercel (verifica firma, importo, negozio)
Sito    → chiama lo script: crea + attiva il buono in un'unica operazione idempotente (stesso pagamento = stesso buono)
Script  → codice, scadenza, PDF, e-mail all'acquirente (e, se scelto, al destinatario)
Commessa → stessa pagina da telefono dell'architettura A
```

- **Cosa cambia:** il buono arriva in pochi minuti, a qualsiasi ora. Bonifico e Satispay possono restare come alternativa manuale (architettura A).
- **Costi:**
  - **Stripe**: per le carte europee standard la tariffa storica è 1,5% + 0,25 € ([aggiornamento tariffe SEE](https://support.stripe.com/questions/pricing-updates-for-businesses-based-in-the-european-economic-area-(eea))). La [pagina prezzi italiana](https://stripe.com/it/pricing/) mostra cifre diverse a seconda del tipo di carta: **da verificare sulla pagina dal vivo prima di decidere**. Nessun canone. Su un buono da 50 € sono circa 1 €;
  - **Vercel Pro**: con una vendita online l'uso è commerciale. Il canone esatto va verificato su vercel.com/pricing (Pro si paga a membro, con credito incluso);
  - in alternativa a Stripe: **SumUp Checkout API** (stessa commissione online del 2,50%, account già esistente) o **Satispay Business API**. Entrambe hanno webhook, ma vanno verificati contratto e documentazione.
- **Il punto delicato:** con due negozi, Stripe (o SumUp) è **uno o due account**? Lo decide la domanda D6 sulla titolarità.
- **Lavoro stimato:** 3-5 giornate, più l'apertura e la verifica dell'account di pagamento (identità, conto, a carico di Matteo) e i test in modalità prova.
- **Per Natale:** difficile. Oggi è il 30/11 e restano parere fiscale, condizioni, privacy, account del fornitore, prova al banco e un pagamento vero di collaudo.

### Raccomandazione

**Prima A, poi B se serve.** Con A il buono si vende con poco rischio e costo zero, e PDF, QR, e-mail e pagina della commessa sono comunque necessari anche per B. B si aggiunge dopo, se i volumi o le richieste notturne lo giustificano. Il passaggio da A a B cambia solo **chi** preme «Attiva»: prima Matteo, poi il webhook.

---

## 6. Flusso proposto, passo per passo (architettura A, con le aggiunte per B)

1. **Scheda e promozione** (D1, opzione b): riquadro «Regala un buono» in home, Idee regalo e pezzi esauriti; tipo di contenuto «Buono regalo» nello Studio con una grafica fissa e la chiusura «Regalalo dal sito: scegli il negozio, ti arriva subito per e-mail». In A, «subito» diventa «entro un giorno». Si parte solo dopo il collaudo.
2. **Acquisto:** negozio, taglia, nome e contatto di chi compra, consegna digitale o ritiro. Facoltativi: nome del destinatario, **e-mail del destinatario** (campo nuovo, D4) e messaggio. Casella con condizioni e privacy (c'è già).
3. **Pagamento:** A = istruzioni con la causale; B = Stripe Checkout.
4. **Emissione:** attivazione → codice `MD-` → scadenza esplicita → righe in «Buoni» e «Movimenti» (c'è già).
5. **Buono digitale:** PDF A5 o immagine 1080×1350 con la grafica del cartellino natalizio. Contiene: importo, negozio con indirizzo, codice, QR del codice, scadenza, messaggio e la frase «Il buono vale solo con verifica del codice in negozio».
6. **Invio:** e-mail all'acquirente con il PDF. Se D4 lo consente, una copia al destinatario in una data scelta. In alternativa, il link WhatsApp già compilato che Matteo invia dal 21.
7. **Uso in negozio:** la commessa apre la pagina da telefono (accesso Google), legge il QR, controlla negozio, scadenza e saldo, inserisce l'importo e conferma. Lo script scala il saldo con il blocco (c'è già).
8. **Dopo:** promemoria semi-manuale prima della scadenza; recesso entro 14 giorni → stato «annullato/rimborsato» (c'è già); esportazione mensile per il commercialista.

---

## 7. Impatti legali e fiscali

Prima di vendere servono le cose qui sotto. Nessuna è una conclusione legale: vanno verificate da commercialista e consulente.

- **Fisco (voce 13, aperta):**
  - il buono è **monouso** o **multiuso**? Il trattamento IVA dipende da questo: per il monouso l'IVA si paga all'emissione, per il multiuso al momento dell'uso. Il PRD lo indica come probabile multiuso. Se tutti gli articoli del negozio hanno la stessa aliquota e il buono vale in un solo negozio, potrebbe invece essere monouso;
  - come si registra l'incasso online nei corrispettivi o nella fattura;
  - quale documento si dà all'acquirente.
- **Validità di un mese:** il PRD stesso la definisce «molto breve per un consumatore». Va fatta rivedere prima di scriverla nelle condizioni.
- **`/condizioni-vendita`** (`src/lib/legal-content.ts`), da aggiornare **prima**:
  - togliere la frase «il sito non prevede pagamento o checkout online»;
  - aggiungere una sezione sui buoni: taglie, negozio emittente, al portatore, uso parziale, scadenza con data, nessun rimborso in contanti del saldo (se così deciso), buono non cumulabile con quelli cartacei;
  - **recesso di 14 giorni** (§16.2: buono annullato e rimborsato se non usato);
  - tempi di consegna del buono (A: entro un giorno; B: subito);
  - la spedizione non si applica.
- **`/privacy`:**
  - nuovi dati trattati: nome e contatto di chi compra, nome ed e-mail del destinatario (dato di un terzo: si raccoglie solo se chi compra lo inserisce, e si usa una volta sola per l'invio);
  - fornitori: Google (Fogli, Gmail, Apps Script) e, in B, Stripe o SumUp;
  - conservazione: è un conflitto tra obblighi fiscali e minimizzazione, da fissare col consulente. Nessun numero qui.
- **`/cookie`:** con Stripe Checkout in **reindirizzamento** non si caricano script di Stripe sul sito. Se invece si incorporano Stripe.js o un widget, prima va aggiornato `/cookie` (regola del `CLAUDE.md`).
- **Contenuti Instagram:** la grafica del buono non è una foto generata da IA. Se però un Reel sul buono usa scene o volti fatti con l'IA (Aurora), vale l'etichetta «Info sull'AI». Nessun dato di clienti nello Studio: il tipo di contenuto «Buono regalo» non vede il registro.
- **Fornitori e contratti (voce 11):** in B si aggiunge il DPA del fornitore di pagamento; Vercel passa da Hobby a Pro.

---

## 8. Decisioni aperte per Matteo

| # | Decisione | Opzioni | Consiglio |
|---|---|---|---|
| D1 | Come il buono entra nel sito e nello Studio | (a) scheda vera nel catalogo · (b) pagina + riquadri + tipo di contenuto nello Studio · (c) solo link | (b) |
| D2 | Architettura | A semi-automatica · B checkout automatico · A ora e B dopo | A ora, B dopo |
| D3 | Riaprire «nessun invio automatico» | Invio automatico dopo l'attivazione manuale (A) · tutto automatico (B) · resta a mano | Invio automatico dopo l'attivazione manuale |
| D4 | Destinatario | Solo all'acquirente · anche al destinatario con l'e-mail (campo nuovo, dato di un terzo) · consegna programmata a una data | Solo all'acquirente per il pilota |
| D5 | Formato | PDF · immagine (comoda da girare su WhatsApp) · entrambi | Entrambi, dallo stesso modello |
| D6 | **Titolarità dei due negozi** | Stessa ditta o due? | Matteo conferma stessa impresa familiare e stessa partita IVA; verificare comunque gli adempimenti fiscali con il consulente. |
| D7 | Finestra di Natale | Periodo e scadenza per il 2026 | Matteo conferma emissioni dall'1 al 25 dicembre 2026: scadenza 10 gennaio 2027. Il codice ripete la regola annualmente: confermare gli anni successivi prima di darli per definitivi. |
| D8 | Fornitore di pagamento per B | Stripe · SumUp Checkout (account già esistente) · Satispay API | Da valutare dopo D6 |
| D9 | Tempo garantito di emissione in A | entro 24 ore · entro un giorno lavorativo | Entro un giorno lavorativo |
| D10 | Saldo residuo alla scadenza | perso · rimborsabile · prorogabile su richiesta | Lo decide il consulente |

---

## 9. Passi, in ordine

**Prerequisiti (Matteo):**
- unire o rivedere il branch `studio-percorso-unico`, dove vivono `back-office/` e il PRD del back-office;
- risolvere D6 e la voce 13 (commercialista);
- creare `info@` (voce 19);
- decidere se passare a Vercel Pro.

**Costruzione (AI, dopo l'ok):**
1. Testi di `/condizioni-vendita` e `/privacy` per i buoni, da far approvare e **non** pubblicare.
2. Script: modello PDF e immagine con QR, invio dopo l'attivazione, campo destinatario se deciso (D4).
3. Pagina da telefono per le commesse (Web App con accesso Google dello staff).
4. Sito: riquadri «Regala un buono» (D1), CTA del pezzo esaurito verso il buono, aggiornamento di Idee regalo, chatbot ancora muto sui buoni fino al collaudo.
5. Studio: tipo di contenuto «Buono regalo» (skill in `skills/`, grafica fissa, chiusura propria), escluso dalle logiche dei pezzi.
6. Collaudo con dati finti (le verifiche di `prd-back-office.md` §5: doppio uso contemporaneo, scaduto, negozio sbagliato, annullato).

**Lancio:**
- variabili su Vercel;
- un pagamento vero da 25 € per metodo;
- prova al banco con una commessa;
- poi, e solo poi, link nel menu e contenuti Instagram.

**Eventuale B:**
- account del fornitore (Matteo);
- route webhook sul sito;
- attivazione idempotente nello script;
- test in modalità prova;
- aggiornamento di condizioni, privacy e cookie se servono.
