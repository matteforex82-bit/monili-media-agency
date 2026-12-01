# Risposta automatica WhatsApp per i buoni — preparazione

## Obiettivo

Quando il cliente invia su WhatsApp il messaggio predisposto dal modulo del sito, il workflow n8n riconosce il riferimento, recupera i dati indispensabili dal registro e risponde con le opzioni e le istruzioni di pagamento appropriate per il negozio e l'importo. Il cliente conclude la vendita nella conversazione. Il pagamento non viene considerato ricevuto automaticamente: lo staff lo verifica e attiva il buono nel backend; solo dopo parte il workflow email già predisposto.

## Stato 1 dicembre 2026

- Il messaggio precompilato dal sito è stato provato da Matteo. L'apertura di WhatsApp non prova che il cliente abbia premuto invio: il trigger deve essere il messaggio effettivamente ricevuto, non la creazione della richiesta o il clic sul link.
- Nell'MCP di n8n non risultano credenziali di tipo WhatsApp né workflow chiamati WhatsApp. Il connettore Zernio disponibile espone account Instagram e Google Business, non WhatsApp. Non è stato quindi verificato un accesso programmabile al numero del negozio.
- In Vercel esistono variabili di produzione con i nomi `GIFT_VOUCHER_SATISPAY_17` e `GIFT_VOUCHER_SATISPAY_21`; i valori cifrati non sono stati verificati. Non risultano variabili IBAN o SumUp per i buoni nell'elenco di produzione. Non creare o inviare link di fantasia.
- Occorre sapere se il numero usa soltanto l'app WhatsApp Business o è già collegato a Meta WhatsApp Business Platform/Cloud API, e quali metodi di pagamento debbano comparire. La disponibilità e le modalità di coesistenza app/API vanno verificate per l'account e il numero effettivi.

## Disegno da completare

1. Collegare un canale ufficiale capace di ricevere messaggi e notificare n8n; verificare prima la configurazione esistente, la coesistenza con l'app del negozio, i costi e i permessi. Non spostare né scollegare il numero in autonomia.
2. Esporre a Meta solo il webhook necessario, con verifica richiesta dal provider e controllo dell'autenticità dei messaggi; non esporre l'interfaccia n8n. Verificare che l'eventuale configurazione webhook preesistente non venga sovrascritta.
3. Riconoscere il riferimento del buono, ricercare la richiesta in attesa in modo autenticato e associare il messaggio al numero dell'acquirente. In caso di riferimento mancante, numero diverso, dati non coerenti, richiesta già gestita o link non configurati, passare al personale senza inviare istruzioni potenzialmente sbagliate.
4. Generare la risposta dai dati verificati: importo, negozio, riferimento e soltanto i metodi effettivamente confermati per quel negozio. Evitare dati di destinatario e dedica nei log o nella risposta se non necessari. Non includere segreti nei repository.
5. Gestire la ripetizione del messaggio e degli eventi senza invii duplicati; distinguere accettazione del provider da consegna effettiva e prevedere intervento manuale su errore o esito incerto. Non modificare lo stato di pagamento e non attivare il buono in questa fase.
6. Collaudare con un'unica richiesta TEST e un numero esplicitamente autorizzato; verificare messaggio, link, importo e negozio, mancato invio in caso di anomalie, deduplicazione e assenza di attivazione. Pubblicazione dei workflow da parte di Matteo.

Il cambio di automazione e dei fornitori va riflesso nell'informativa e nelle procedure di vendita; la revisione delle condizioni e del trattamento fiscale dei buoni resta aperta.
