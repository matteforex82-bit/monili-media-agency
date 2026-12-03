# Handoff

> Generato: 2026-12-03 · Progetto: I Monili Ravenna (`monili-deploy-temp`)
> Sessione: Reel bracciale con Remotion, audit Instagram dal browser, bio nuova, Storie "Dove siamo" con foto vere, orari di Natale sul sito.
> Handoff precedente (Reel Blender, 28/11): `docs/handoff/HANDOFF-2026-11-28.md`.

## Obiettivo
Contenuti Instagram eleganti per il negozio: Reel di prodotto, profilo che converte, storie in evidenza ordinate, orari giusti ovunque (sito, Storie, Google).

## Stato
**Fatto e verificato**
- **Reel bracciale** (argento 925, pietra di luna, cristallo di rocca, perle): `remotion/src/BraccialeLuna.tsx` → `remotion/out/bracciale-luna-reel.mp4` (23,5 s). Chiusura con "Per Natale · Mandalo a chi deve farti il regalo". **Non ancora pubblicato** su Instagram (Matteo): mancano prezzo e sede nella didascalia (bozza in `docs/instagram-profilo-dic-2026.md`).
- **Audit Instagram** (02/12, letto dal browser integrato con login di Matteo): dati in `memory/performance_log.json` (`reel_audit`, `orari_performance`). Esiti: primi piani di gioielli su fondo scuro arrivano al 90-96% di non follower; 0 condivisioni e 0 salvataggi su 20 Reel; picco follower alle 18 ora italiana (il grafico Instagram è in ora del Pacifico: +9 ore). Pubblicare 17:00-18:00 o 11:30-12:30.
- **Bio Instagram nuova** pubblicata il 03/12 (copia della vecchia in `docs/instagram-profilo-dic-2026.md`).
- **Copertine evidenza** (Argento, Natale, Dove siamo, Novità): `remotion/src/CopertinaEvidenza.tsx` → `remotion/out/evidenza/`.
- **Storie "Dove siamo"** con foto vere, 6 s: `remotion/src/StorieFoto.tsx` → `remotion/out/storie/storia-dove-siamo-{facciata,orari,scrivici}.mp4`. Matteo ha pubblicato facciata e orari in evidenza; "scrivici" (negozio 17, rifatta a tutto schermo) da pubblicare con sticker Link `wa.me/393757713966`.
- **Orari di Natale sul sito** (repo `monili-vetrina`, `apps/web/src/lib/shop-hours.ts`): 3-24/12 tutti i giorni 9:30-19:30, chiusi 25 e 26, dal 27 orario di dicembre. Commit `6381dfa` su `master`, **online** e verificato su imoniliravenna.it/negozi. 134 test verdi, tsc pulito.

**Superato / non usato**
- `remotion/src/StorieDoveSiamo.tsx`: prima versione grafica senza foto, sostituita da `StorieFoto.tsx`.

## Da fare
1. **Matteo:** pubblicare il Reel bracciale (17-18, "Info sull'AI", luogo Ravenna, 5 hashtag: `#imoniliravenna #ravenna #romagnastyle #pietradiluna #braccialeargento`).
2. **Matteo:** pubblicare la Storia "scrivici" e metterla in evidenza in "Dove siamo"; creare le evidenze Argento, Natale e Novità; archiviare Saldi Estate, Live!!!, Sfilala AI 22, New opening.
3. **Matteo, su Google:** orari speciali 1-24/12 e chiusure 25-26/12, a mano.
4. **Dopo il 24/12:** togliere la Storia orari di Natale dall'evidenza; prepararne una con gli orari normali (`StorieFoto`, storia `orari`).
5. **Da confermare:** orari dopo il 27/12 (oggi: lun-sab 9:30-19:30, domenica 10-13 e 15-19, ipotesi nel codice del sito).
6. **Facoltativo:** foto verticale nitida della facciata del 17 e della vetrinetta argento (quella attuale è 1200×900, morbida a tutto schermo); "chiusi 25 e 26" nella Storia orari.

## File in gioco
| File | Perché |
|---|---|
| `remotion/src/BraccialeLuna.tsx` | Reel bracciale (video in `public/bracciale-*.mp4`) |
| `remotion/src/StorieFoto.tsx` | 3 Storie "Dove siamo"; orari di Natale con neve dorata |
| `remotion/src/CopertinaEvidenza.tsx` | copertine evidenza, prop `icona` |
| `remotion/src/Root.tsx` | composizioni (c'è anche `AnelloZaffiro` di Matteo) |
| `docs/instagram-profilo-dic-2026.md` | bio, evidenze, didascalia e commento fissato |
| `memory/performance_log.json` | audit Reel e orari follower |
| `monili-vetrina` → `apps/web/src/lib/shop-hours.ts` | orari del sito (`PERIODS`, `holiday`, `CLOSED_DAYS`) |

**Attenzione:** `remotion/public/` e `remotion/out/` sono in `.gitignore`: foto, video sorgente e video finiti esistono solo su questo PC.

## Cose provate e scartate
- **Higgsfield per le Storie:** permesso `canvas_add` negato dal classificatore; poi Matteo ha scelto le foto vere (meglio per "Dove siamo": niente vetrine inventate dall'AI).
- **Pubblicare Storie/evidenze da Claude:** Instagram web non permette Storie né evidenze; Meta Business Suite non mette sticker Link/Posizione. Le fa Matteo dall'app.
- **Insights dal web:** funzionano (`/accounts/insights/?timeframe=30`, `/insights/media/<id>/`); tempo di visione e tenuta a 3 s non ci sono, solo nell'app.
- **Prima versione Storia 17 ad arco:** non piaciuta, rifatta a tutto schermo con scheda in alto.

## Note operative
- Render: `cd remotion && npx remotion render src/index.ts <Composizione> out/... --props='{...}'`.
- Cartella di lavoro del sito usata per l'hotfix: `PROGETTI AI/monili-orari-natale` (worktree di `monili-fase1`, ramo `fix/orari-natale`, `node_modules` è un collegamento a `monili-fase1`). Si può rimuovere con `git worktree remove` dopo aver tolto il collegamento.
- File non toccati da questa sessione e non committati: `docs/n8n-*.md`, `Pratiche Negozio/`, `prd per GDPR e AI act.md`, `prototipi/zona/`, `scripts/whatsapp_preview_proxy.py`.
