"""Rinomina i pezzi del sito con titolo "- Categoria: ..." (titoli approvati da Matteo il 01/12/2026).

Uso (prova, non scrive nulla):
    python scripts/pulisci_titoli_sito.py
Per scrivere davvero sul sito online:
    python scripts/pulisci_titoli_sito.py --applica

Ogni pezzo e' riconosciuto da un pezzo univoco del titolo attuale. Si cambia solo il titolo
(e la categoria "gioielli" -> "bijoux" dove indicato), con PATCH /api/products/<id> e il token
SHOWCASE_ADMIN_TOKEN del .env dello Studio (mai stampato).
"""
import argparse
import sys

sys.path.insert(0, __import__("os").path.dirname(__file__))
from marca_immagini_ia import http, load_env  # noqa: E402

BASE = "https://imoniliravenna.it"

# pezzo univoco del titolo attuale (minuscolo) -> titolo nuovo
TITOLI = {
    "alamari e tasche applicate": "Giacca corta con alamari e tasche applicate",
    "foderata, con collo ampio": "Giacca foderata con collo ampio",
    "figura femminile e cane": "Spilla con signora e cane al guinzaglio",
    "lente d": "Lente d'ingrandimento decorativa",
    "lobo con pietra centrale ovale e contorno": "Orecchini a lobo con pietra ovale e contorno",
    "quattro petali": "Orecchini pendenti a fiore traforato",
    "monachella a gancio": "Orecchini pendenti a monachella",
    "pietra centrale ovale e fascia decorata": "Anello con pietra ovale e fascia lavorata",
    "statement con pietra centrale sfaccettata.": "Anello importante con pietra sfaccettata",
    "rettangolare sfaccettata e pietre decorative laterali": "Anello con pietra rettangolare e pietre laterali",
    "multifila": "Anello a fascia larga con composizione di pietre",
    "doppia corona": "Anello a fiore con doppia corona",
    "effetto pelliccia": "Giacca a quadri con collo effetto pelliccia",
    "tipo bomber": "Bomber con zip e collo alto",
    "giacca corta imbottita": "Giacca imbottita con collo alto",
    "stile militare": "Pantaloni a gamba ampia con dettaglio militare",
    "marcassiti": "Anello con cabochon ovale e marcassiti",
    "dettaglio drappeggiato": "Pantaloni ampi con drappeggio sul davanti",
    "tre grandi bottoni": "Cardigan lungo con scollo a V e tre grandi bottoni",
    "collo a scialle e chiusura frontale a gancio": "Cardigan lungo con collo a scialle",
    "orecchini a farfalla": "Orecchini a farfalla con pietre sfaccettate",
    "indossabile come gilet": "Gilet lungo in maglia, da portare aperto",
    "chiusura a leva": "Orecchini a lobo con chiusura a leva",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--applica", action="store_true")
    ap.add_argument("--alt", action="store_true")
    args = ap.parse_args()
    token = load_env().get("SHOWCASE_ADMIN_TOKEN", "") if args.applica else ""
    if args.applica and not token:
        sys.exit("SHOWCASE_ADMIN_TOKEN non trovato nel .env dello Studio.")

    items = http("GET", f"{BASE}/api/products")["items"]
    usati, cambi = set(), []
    for item in items:
        old = item.get("title", "")
        patch = {}
        if "categoria:" in old.lower():
            hits = [k for k in TITOLI if k in old.lower()]
            if len(hits) != 1:
                print(f"!! {item['id']}: {len(hits)} corrispondenze per «{old}» - saltato")
                continue
            usati.add(hits[0])
            patch["title"] = TITOLI[hits[0]]
        if item.get("category") == "gioielli":
            patch["category"] = "bijoux"
        if patch:
            cambi.append((item["id"], old, patch))

    for pid, old, patch in cambi:
        print(f"{pid}: «{old[:70]}» -> {patch}")
    mancanti = set(TITOLI) - usati
    print(f"\n{len(cambi)} pezzi da cambiare; chiavi non usate: {sorted(mancanti) or 'nessuna'}")
    if not args.applica:
        print("(prova: nessuna scrittura; aggiungi --applica)")
        return
    for pid, _, patch in cambi:
        out = http("PATCH", f"{BASE}/api/products/{pid}", token=token, body=patch)["item"]
        print(f"   scritto {pid}: {out['title']} [{out['category']}]")


if __name__ == "__main__" and "--alt" not in sys.argv:
    main()


# Seconda passata (01/12/2026): il testo alternativo delle foto conteneva ancora il vecchio titolo.
# Si sostituisce con il titolo nuovo, tenendo il suffisso ("dettaglio 2", "- I Monili Ravenna"...).
import re  # noqa: E402

SUFFISSO = re.compile(r"(\s+-\s+I Monili Ravenna|\s+dettaglio \d+|\s+-\s+colori disponibili|\s+indossat[oa])$", re.I)


def pulisci_alt(applica: bool):
    token = load_env().get("SHOWCASE_ADMIN_TOKEN", "") if applica else ""
    for item in http("GET", f"{BASE}/api/products")["items"]:
        images = item["images"]
        if not any("categoria:" in (im.get("alt") or "").lower() for im in images):
            continue
        nuove = []
        for im in images:
            alt = im.get("alt") or ""
            if "categoria:" in alt.lower():
                m = SUFFISSO.search(alt)
                alt = item["title"] + (m.group(1) if m else "")
            nuove.append({**im, "alt": alt})
        print(f"{item['id'][:60]}: {[n['alt'] for n in nuove]}")
        if applica:
            out = http("PATCH", f"{BASE}/api/products/{item['id']}", token=token, body={"images": nuove})["item"]
            assert [i["aiGenerated"] for i in out["images"]] == [i.get("aiGenerated") for i in images]
            print("   scritto")


if __name__ == "__main__" and "--alt" in sys.argv:
    pulisci_alt("--applica" in sys.argv)
