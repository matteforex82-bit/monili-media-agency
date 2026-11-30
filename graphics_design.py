"""
graphics_design.py - il regista grafico dei Reel: sceglie come vestire il video con i blocchi di Remotion.

Il catalogo è chiuso: aperture, targhette, chiusure, palette e movimenti già collaudati in `remotion/src/ReelGrafica.tsx`
(zone sicure di Instagram, font e colori del negozio). L'AI non scrive codice: guarda il video e combina i blocchi.
Lo storico degli ultimi stili evita che due Reel di fila abbiano la stessa grafica. Senza AI si ruota tra gli stili.
"""
from __future__ import annotations

import json
import random
from datetime import datetime
from pathlib import Path

SCHEMES = ("classico", "cornice", "copertina", "cartellino", "mosaico", "vetrina")
HOOKS = ("striscia", "editoriale", "sottolineato", "etichetta")
PLATES = ("scheda", "linea", "etichetta", "editoriale")
CLOSINGS = ("crema", "terracotta", "mosaico", "sobria")
PALETTES = ("terracotta", "oro", "inchiostro", "mosaico")
MOTIONS = ("scorri", "sale", "dissolve")
HOOK_SECONDS = (2.0, 3.4)
LABEL_MAX_CHARS = 36  # la pastiglia in maiuscolo regge solo frasi brevi
CORNICE_MAX_CHARS = 44  # la didascalia sopra la cornice sta su una riga sola

# Stili pronti (si scelgono a mano o ruotano da soli). La "composizione" (scheme) decide dove stanno i testi, che forma hanno e come
# si muovono; solo la composizione "classico" usa anche i blocchi apertura/targhetta/chiusura.
PRESETS: dict[str, dict] = {
    "classico": {"scheme": "classico", "hook": "striscia", "plate": "scheda", "closing": "crema", "palette": "terracotta", "motion": "scorri", "hookSeconds": 2.6},
    "editoriale": {"scheme": "classico", "hook": "editoriale", "plate": "editoriale", "closing": "sobria", "palette": "inchiostro", "motion": "sale", "hookSeconds": 3.0},
    "leggero": {"scheme": "classico", "hook": "sottolineato", "plate": "linea", "closing": "sobria", "palette": "oro", "motion": "dissolve", "hookSeconds": 2.8},
    "colorato": {"scheme": "classico", "hook": "etichetta", "plate": "etichetta", "closing": "terracotta", "palette": "terracotta", "motion": "sale", "hookSeconds": 2.4},
    "cornice": {"scheme": "cornice", "hook": "striscia", "plate": "scheda", "closing": "crema", "palette": "terracotta", "motion": "scorri", "hookSeconds": 3.0},
    "copertina": {"scheme": "copertina", "hook": "striscia", "plate": "scheda", "closing": "crema", "palette": "oro", "motion": "scorri", "hookSeconds": 3.2},
    "cartellino": {"scheme": "cartellino", "hook": "striscia", "plate": "scheda", "closing": "crema", "palette": "terracotta", "motion": "scorri", "hookSeconds": 2.8},
    "mosaico": {"scheme": "mosaico", "hook": "striscia", "plate": "scheda", "closing": "crema", "palette": "mosaico", "motion": "scorri", "hookSeconds": 3.0},
    "vetrina": {"scheme": "vetrina", "hook": "striscia", "plate": "scheda", "closing": "crema", "palette": "oro", "motion": "scorri", "hookSeconds": 3.2},
}
STYLE_LABELS = {
    "classico": "Classico (striscia crema e targhetta)",
    "editoriale": "Editoriale (titolo grande, da rivista)",
    "leggero": "Leggero (solo testo, senza riquadri)",
    "colorato": "Colorato (pastiglie a tinta piena)",
    "cornice": "Cornice (stampa in galleria, polaroid finale)",
    "copertina": "Copertina (nome enorme, dati in verticale)",
    "cartellino": "Cartellino (frase a mano, prezzo appeso a un filo)",
    "mosaico": "Mosaico (tessere di Ravenna, sigillo rotondo)",
    "vetrina": "Vetrina (scuro e dorato, lettere romane)",
}
HISTORY_SIZE = 8
AVOID_LAST = 3


def validate(spec: dict | None, hook_text: str = "") -> dict:
    """Tiene solo valori del catalogo: qualunque cosa scritta dall'AI fuori elenco viene scartata."""
    spec = spec or {}
    design = dict(PRESETS["classico"])
    for key, allowed in (("scheme", SCHEMES), ("hook", HOOKS), ("plate", PLATES), ("closing", CLOSINGS), ("palette", PALETTES), ("motion", MOTIONS)):
        if spec.get(key) in allowed:
            design[key] = spec[key]
    try:
        seconds = float(spec.get("hookSeconds", design["hookSeconds"]))
    except (TypeError, ValueError):
        seconds = design["hookSeconds"]
    design["hookSeconds"] = round(min(HOOK_SECONDS[1], max(HOOK_SECONDS[0], seconds)), 1)
    if design["hook"] == "etichetta" and len(hook_text.strip()) > LABEL_MAX_CHARS:
        design["hook"] = "sottolineato"
    if design["scheme"] == "cornice" and len(hook_text.strip()) > CORNICE_MAX_CHARS:
        design["scheme"] = "copertina"  # la didascalia della cornice regge una riga: la frase lunga sta meglio nella copertina
    return design


def signature(design: dict) -> tuple:
    """Due Reel sono "uguali" se hanno la stessa composizione e gli stessi colori (i blocchi contano solo nel classico)."""
    if design.get("scheme", "classico") != "classico":
        return (design.get("scheme"), design.get("palette"))
    return tuple(design.get(key) for key in ("scheme", "hook", "plate", "closing", "palette"))


def load_history(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return [item for item in data if isinstance(item, dict)][-HISTORY_SIZE:]
    except (OSError, ValueError):
        return []


def remember(path: Path, design: dict, style: str) -> None:
    history = load_history(path) + [{"style": style, "design": design, "at": datetime.now().isoformat(timespec="seconds")}]
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(history[-HISTORY_SIZE:], ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass  # lo storico è un aiuto: se non si scrive, il Reel esce lo stesso


def _recent_signatures(history: list[dict]) -> list[tuple]:
    return [signature(item.get("design") or {}) for item in history[-AVOID_LAST:]]


def rotate(history: list[dict], rng: random.Random | None = None) -> tuple[str, dict]:
    """Lo stile pronto usato meno di recente (a parità, a caso)."""
    rng = rng or random.Random()
    last_used = {item.get("style"): index for index, item in enumerate(history)}
    ordered = sorted(PRESETS, key=lambda name: (last_used.get(name, -1), rng.random()))
    name = ordered[0]
    return name, dict(PRESETS[name])


def _prompt(copy: dict, hook_text: str, history: list[dict]) -> str:
    recent = [item.get("design") for item in history[-AVOID_LAST:]]
    return f"""Sei la direttrice artistica di I Monili Ravenna (bijoux artigianali, Ravenna). Ti allego alcuni fotogrammi di un Reel in
verticale. Scegli come vestirlo con la grafica: combina SOLO i blocchi del catalogo qui sotto. Non scrivere codice.

STILE DEL NEGOZIO: caldo, elegante ma reale, colori crema, terracotta e oro; i testi grafici sono editoriali (serif su fondo crema
o scritte pulite). Mai fumetto, neon o effetti pacchiani. La grafica non deve coprire il gioiello né il volto.

CATALOGO
- scheme (la composizione, cioè DOVE stanno i testi e che forma hanno: è la scelta più importante, cerca varietà):
  classico = riquadri sul video (usa poi hook/plate/closing qui sotto); cornice = il video entra in una cornice crema come una stampa in
  galleria, titolo sopra e didascalia sotto, chiude con una polaroid (video luminoso e pulito, pezzi eleganti; frase max {CORNICE_MAX_CHARS} lettere);
  copertina = nome del pezzo enorme impilato come una copertina di rivista, dati in verticale sul bordo, chiude sul video fermo (video con spazio
  libero in alto); cartellino = frase scritta a mano e cartellino del prezzo appeso a un filo che dondola, chiude con uno scontrino (tono
  giocoso, regalo); mosaico = tessere di Ravenna che si aprono sul video, sigillo rotondo col prezzo (colori vivaci, pietre colorate);
  vetrina = scuro e dorato con lettere romane e cornice sottile (pezzi preziosi, video scuri, serate).
- se scheme è classico: hook (frase d'apertura): {", ".join(HOOKS)}. striscia = riquadro crema con barra colorata; editoriale = grande, senza riquadro, sulla luce;
  sottolineato = riquadro sobrio con linea che si disegna; etichetta = pastiglia a tinta piena (solo frasi brevi, max {LABEL_MAX_CHARS} lettere).
- plate (targhetta col nome e il prezzo): {", ".join(PLATES)}. scheda = riquadro crema con barra e riflesso; linea = solo testo chiaro senza
  riquadro, con un velo scuro leggero (per video scuri o con sfondo morbido); etichetta = pastiglia a tinta piena; editoriale = riquadro da rivista con titolo grande.
- closing (chiusura): {", ".join(CLOSINGS)}. crema = classica; terracotta = fondo colorato; mosaico = tessere di Ravenna; sobria = solo la frase.
- palette: {", ".join(PALETTES)} (terracotta e oro = identità del negozio; inchiostro = sobrio; mosaico = verde acqua di Ravenna).
- motion (come entrano i testi): {", ".join(MOTIONS)}.
- hookSeconds: quanto resta la frase, tra {HOOK_SECONDS[0]} e {HOOK_SECONDS[1]}.

Adatta la scelta al video: luce scura = testo chiaro (linea/editoriale); video chiaro e pulito = riquadri crema; colori forti = palette
sobria; pezzi delicati = movimenti dolci (dissolve). Cerca varietà: non usare sempre il classico.
Frase d'apertura: "{hook_text}". Caption: "{str(copy.get('caption', ''))[:200]}"
NON riusare queste ultime combinazioni (sono già uscite): {json.dumps(recent, ensure_ascii=False)}

Rispondi SOLO con JSON: {{"scheme": "...", "hook": "...", "plate": "...", "closing": "...", "palette": "...", "motion": "...", "hookSeconds": 2.6, "why": "una frase"}}"""


def pick(
    style: str,
    hook_text: str,
    history: list[dict],
    copy: dict | None = None,
    frames: list[Path] | None = None,
    ask=None,
) -> tuple[str, dict]:
    """Restituisce (nome dello stile, design). `style`: 'auto' (AI + rotazione) o il nome di uno stile pronto.
    `ask(prompt, frames) -> str` è l'AI (Codex): se manca o fallisce si ruota."""
    if style in PRESETS:
        return style, validate(PRESETS[style], hook_text)
    recent = _recent_signatures(history)
    if ask and frames:
        try:
            from main import extract_json_object  # noqa: WPS433 (import tardivo: main è pesante)

            spec = extract_json_object(ask(_prompt(copy or {}, hook_text, history), frames))
            design = validate(spec, hook_text)
            if spec and signature(design) not in recent:
                return "ai", design
        except Exception:
            pass  # niente AI o risposta inutilizzabile: si ruota
    name, design = rotate(history)
    return name, validate(design, hook_text)
