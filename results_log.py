"""
results_log.py - diario dei risultati dei contenuti pubblicati.

Dopo la pubblicazione si inseriscono i numeri di ogni Reel/Story (dagli Insights di Instagram).
Il riepilogo dice quali skill, formati e giorni funzionano meglio e finisce nei prompt degli agenti.
File: <storage>/memory/risultati_contenuti.json
"""

import json
import threading
from datetime import date, datetime
from statistics import mean, median

from main import MEMORY_ROOT

RESULTS_FILE = MEMORY_ROOT / "risultati_contenuti.json"
METRICS = ("views", "reach", "likes", "comments", "saves", "sends", "dms", "store_visits", "sales_eur")
METRIC_LABELS = {
    "views": "visualizzazioni",
    "reach": "account raggiunti",
    "likes": "like",
    "comments": "commenti",
    "saves": "salvataggi",
    "sends": "invii",
    "dms": "DM ricevuti",
    "store_visits": "visite in negozio",
    "sales_eur": "vendite (EUR)",
}
WEEKDAYS = ["lunedi", "martedi", "mercoledi", "giovedi", "venerdi", "sabato", "domenica"]
MIN_SAMPLE = 2  # sotto questo numero di contenuti un gruppo non viene usato come "regola"

_lock = threading.Lock()


def _load() -> dict:
    try:
        data = json.loads(RESULTS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("items"), dict):
            return data
    except Exception:
        pass
    return {"items": {}}


def _save(data: dict) -> None:
    RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = RESULTS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(RESULTS_FILE)


def _number(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(str(value).replace(",", ".").replace(" ", ""))
    except ValueError:
        raise ValueError(f"Valore non numerico: {value}")
    if number < 0:
        raise ValueError("I numeri non possono essere negativi.")
    return number


def _parse_date(value: str) -> str:
    if not value:
        return ""
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:
        raise ValueError("Data non valida: usa il formato AAAA-MM-GG.")


def upsert(entry_id: str, payload: dict) -> dict:
    """Crea o aggiorna i numeri di un contenuto. entry_id = id del reel oppure 'manuale-...'."""
    entry_id = str(entry_id or "").strip()
    if not entry_id or len(entry_id) > 80:
        raise ValueError("Id contenuto non valido.")
    metrics = {}
    for key in METRICS:
        if key in (payload.get("metrics") or {}):
            metrics[key] = _number(payload["metrics"][key])
    hour = payload.get("hour")
    if hour not in (None, ""):
        try:
            hour = int(hour)
        except (TypeError, ValueError):
            raise ValueError("Ora non valida (0-23).")
        if not 0 <= hour <= 23:
            raise ValueError("Ora non valida (0-23).")
    else:
        hour = None
    with _lock:
        data = _load()
        current = data["items"].get(entry_id, {})
        entry = {
            **current,
            "id": entry_id,
            "title": str(payload.get("title", current.get("title", "")))[:120],
            "skill": str(payload.get("skill", current.get("skill", "")) or "")[:40],
            "format": fmt if (fmt := payload.get("format", current.get("format", "reel"))) in ("reel", "story", "post") else "reel",
            "published_on": _parse_date(payload.get("published_on", current.get("published_on", ""))),
            "hour": hour if "hour" in payload else current.get("hour"),
            "metrics": {**current.get("metrics", {}), **metrics},
            "notes": str(payload.get("notes", current.get("notes", "")))[:500],
            "cover": payload.get("cover", current.get("cover")),
            "updated_at": datetime.now().isoformat(),
        }
        data["items"][entry_id] = entry
        _save(data)
    return entry


def delete(entry_id: str) -> bool:
    with _lock:
        data = _load()
        removed = data["items"].pop(entry_id, None) is not None
        if removed:
            _save(data)
    return removed


def items() -> list[dict]:
    entries = list(_load()["items"].values())
    return sorted(entries, key=lambda e: (e.get("published_on") or "", e.get("updated_at") or ""), reverse=True)


def _value(entry: dict, key: str) -> float | None:
    value = (entry.get("metrics") or {}).get(key)
    return float(value) if isinstance(value, (int, float)) else None


def _send_rate(entry: dict) -> float | None:
    views, sends = _value(entry, "views"), _value(entry, "sends")
    if views and sends is not None:
        return sends / views
    return None


def _group(entries: list[dict], key_fn) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for entry in entries:
        key = key_fn(entry)
        if key:
            groups.setdefault(key, []).append(entry)
    rows = []
    for key, group in groups.items():
        views = [v for v in (_value(e, "views") for e in group) if v is not None]
        rates = [r for r in (_send_rate(e) for e in group) if r is not None]
        dms = [v for v in (_value(e, "dms") for e in group) if v is not None]
        rows.append(
            {
                "key": key,
                "count": len(group),
                "avg_views": round(mean(views)) if views else None,
                "send_rate": round(mean(rates) * 100, 2) if rates else None,
                "avg_dms": round(mean(dms), 1) if dms else None,
                "reliable": len(group) >= MIN_SAMPLE,
            }
        )
    return sorted(rows, key=lambda r: (r["avg_views"] or 0), reverse=True)


def _weekday(entry: dict) -> str:
    try:
        return WEEKDAYS[date.fromisoformat(entry["published_on"]).weekday()]
    except Exception:
        return ""


def _hour_band(entry: dict) -> str:
    hour = entry.get("hour")
    if hour is None:
        return ""
    start = (int(hour) // 3) * 3
    return f"{start:02d}-{start + 3:02d}"


def summary() -> dict:
    entries = [e for e in items() if _value(e, "views") is not None]
    totals = {key: sum(_value(e, key) or 0 for e in items()) for key in METRICS}
    return {
        "count": len(items()),
        "with_numbers": len(entries),
        "totals": {k: round(v, 2) for k, v in totals.items()},
        "by_skill": _group(entries, lambda e: e.get("skill") or "altro"),
        "by_format": _group(entries, lambda e: e.get("format")),
        "by_weekday": _group(entries, _weekday),
        "by_hour": _group(entries, _hour_band),
        "best": sorted(entries, key=lambda e: _value(e, "views") or 0, reverse=True)[:3],
        "min_sample": MIN_SAMPLE,
    }


def prompt_hints() -> str:
    """Righe brevi per i prompt: solo gruppi con abbastanza contenuti per essere affidabili."""
    data = summary()
    if data["with_numbers"] < MIN_SAMPLE:
        return ""
    lines = [f"Risultati reali di {data['with_numbers']} contenuti pubblicati:"]
    skills = [r for r in data["by_skill"] if r["reliable"] and r["avg_views"] is not None]
    if skills:
        best, worst = skills[0], skills[-1]
        lines.append(f"- Skill che rende di piu: /{best['key']} (media {best['avg_views']} visualizzazioni su {best['count']} contenuti)")
        if worst is not best:
            lines.append(f"- Skill che rende di meno: /{worst['key']} (media {worst['avg_views']})")
    by_send = sorted(
        [r for r in data["by_skill"] if r["reliable"] and r["send_rate"] is not None], key=lambda r: r["send_rate"], reverse=True
    )
    if by_send:
        lines.append(f"- Piu condivisa in DM: /{by_send[0]['key']} ({by_send[0]['send_rate']}% invii per visualizzazione)")
    days = [r for r in data["by_weekday"] if r["reliable"] and r["avg_views"] is not None]
    if days:
        lines.append(f"- Giorno migliore: {days[0]['key']} (media {days[0]['avg_views']})")
    hours = [r for r in data["by_hour"] if r["reliable"] and r["avg_views"] is not None]
    if hours:
        lines.append(f"- Fascia oraria migliore: {hours[0]['key']}")
    for entry in data["best"][:2]:
        lines.append(f"- Top: \"{entry.get('title') or entry['id']}\" ({int(_value(entry, 'views') or 0)} visualizzazioni)")
    return "\n".join(lines) if len(lines) > 1 else ""


# ── sincronizzazione con Instagram (tramite Zernio) e audit ─────────────────────────

SYNC_METRICS = {"views": "views", "reach": "reach", "likes": "likes", "comments": "comments", "saves": "saves", "sends": "shares"}
SKIP_BAD = 75.0     # % di chi se ne va nei primi secondi: oltre, il gancio non ferma lo sguardo
WATCH_BAD = 0.35    # quota del video che si guarda in media: sotto, il video non tiene


def _local(iso: str):
    """Data e ora italiane da un orario UTC di Zernio."""
    try:
        moment = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    try:
        from zoneinfo import ZoneInfo
        return moment.astimezone(ZoneInfo("Europe/Rome"))
    except Exception:
        from datetime import timedelta
        return moment + timedelta(hours=1)


def _kind(url: str) -> str:
    if "/stories/" in url:
        return "story"
    return "reel" if "/reel/" in url else "post"


def sync_from_zernio(posts: list[dict], reels: dict[str, dict]) -> dict:
    """Riempie i numeri dei contenuti dai dati di Instagram.

    reels: id Reel dello Studio -> {title, skill, cover, urls: [...], post_ids: [...]}, per riconoscere i video fatti qui.
    I numeri inseriti a mano non si perdono: per ogni metrica resta il valore piu alto."""
    by_ref: dict[str, str] = {}
    for reel_id, info in reels.items():
        for ref in [*info.get("urls", []), *info.get("post_ids", [])]:
            if ref:
                by_ref[ref] = reel_id
    updated = created = 0
    with _lock:
        data = _load()
        for post in posts:
            platform = (post.get("platforms") or [{}])[0]
            url = post.get("platformPostUrl") or platform.get("platformPostUrl") or ""
            entry_id = next((by_ref[r] for r in (url, post.get("latePostId"), post.get("_id")) if r in by_ref), "")
            studio = reels.get(entry_id, {})
            entry_id = entry_id or f"ig-{post.get('_id')}"
            kind = _kind(url)
            stats = post.get("analytics") or platform.get("analytics") or {}
            current = data["items"].get(entry_id)
            when = _local(post.get("publishedAt") or "")
            title = studio.get("title") or (post.get("content") or "").strip().split("\n")[0][:80] or ("Storia" if kind == "story" else "Contenuto Instagram")
            entry = {
                "id": entry_id,
                "title": (current or {}).get("title") or title,
                "skill": (current or {}).get("skill") or studio.get("skill", ""),
                "format": (current or {}).get("format") or kind,
                "published_on": (current or {}).get("published_on") or (when.date().isoformat() if when else ""),
                "hour": (current or {}).get("hour") if (current or {}).get("hour") is not None else (when.hour if when else None),
                "metrics": dict((current or {}).get("metrics") or {}),
                "notes": (current or {}).get("notes", ""),
                "cover": (current or {}).get("cover") or studio.get("cover"),
                "url": url,
                "synced_at": datetime.now().isoformat(timespec="seconds"),
                "updated_at": datetime.now().isoformat(),
            }
            for ours, theirs in SYNC_METRICS.items():
                value = stats.get(theirs)
                if isinstance(value, (int, float)) and value >= 0:
                    old = entry["metrics"].get(ours)
                    entry["metrics"][ours] = max(float(value), float(old)) if isinstance(old, (int, float)) else float(value)
            duration = stats.get("videoDurationSeconds")
            if kind == "reel" and isinstance(duration, (int, float)) and duration > 0:
                entry["watch"] = {
                    "duration_s": float(duration),
                    "avg_watch_s": round((stats.get("igReelsAvgWatchTime") or 0) / 1000, 1),
                    "skip_rate": float(stats.get("reelsSkipRate") or 0),
                    "profile_views": int(stats.get("profileViews") or 0),
                }
            created += current is None
            updated += current is not None
            data["items"][entry_id] = entry
        if posts:
            _save(data)
    return {"created": created, "updated": updated, "total": created + updated}


def _diagnose(entry: dict, mid: float) -> dict:
    views = _value(entry, "views") or 0
    watch = entry.get("watch") or {}
    notes: list[str] = []
    skip = watch.get("skip_rate")
    if watch.get("duration_s") and watch.get("avg_watch_s") is not None and watch["avg_watch_s"] > 0:
        share = watch["avg_watch_s"] / watch["duration_s"]
        if skip is not None and skip >= SKIP_BAD:
            notes.append(f"Circa il {skip:.0f}% degli spettatori se ne va nei primi secondi: l'apertura non ferma lo sguardo. Prova a partire dal pezzo indossato o dal dettaglio piu bello, senza introduzione.")
        if share < WATCH_BAD:
            notes.append(f"Si guarda in media {watch['avg_watch_s']:.1f} s su {watch['duration_s']:.0f}: il video e lungo per quello che mostra, accorcialo.")
        elif share >= 0.6 and not notes:
            notes.append(f"Tiene: in media se ne vedono {watch['avg_watch_s']:.1f} s su {watch['duration_s']:.0f}.")
    if views >= 500 and not (_value(entry, "saves") or 0) and not (_value(entry, "sends") or 0):
        notes.append("Nessuno lo salva o lo manda a un'amica: manca un motivo per conservarlo (un prezzo, un abbinamento, una cosa utile).")
    if mid and views >= 1.5 * mid:
        verdict = "funziona"
    elif mid and views < 0.5 * mid:
        verdict = "poca spinta"
    else:
        verdict = "nella media"
    return {
        "id": entry["id"], "title": entry.get("title"), "format": entry.get("format"), "published_on": entry.get("published_on"),
        "hour": entry.get("hour"), "url": entry.get("url", ""), "cover": entry.get("cover"), "views": int(views),
        "skip_rate": skip, "avg_watch_s": watch.get("avg_watch_s"), "duration_s": watch.get("duration_s"),
        "verdict": verdict, "notes": notes,
    }


def audit() -> dict:
    """Perche alcuni Reel vanno e altri no: confronto con la media dei Reel e cose da cambiare, in parole semplici."""
    reels = [e for e in items() if e.get("format") == "reel" and _value(e, "views") is not None]
    if len(reels) < 3:
        return {"reels": [], "overall": ["Servono almeno 3 Reel con i numeri: premi «Aggiorna da Instagram»."], "median_views": None}
    mid = median(_value(e, "views") or 0 for e in reels)
    rows = sorted((_diagnose(e, mid) for e in reels), key=lambda r: r["views"], reverse=True)
    overall: list[str] = []
    top, rest = rows[: max(1, len(rows) // 3)], rows[max(1, len(rows) // 3):]
    skips_top = [r["skip_rate"] for r in top if r["skip_rate"]]
    skips_rest = [r["skip_rate"] for r in rest if r["skip_rate"]]
    if skips_top and skips_rest:
        overall.append(
            f"I Reel che vanno meglio perdono il {mean(skips_top):.0f}% di spettatori nei primi secondi, gli altri il {mean(skips_rest):.0f}%: "
            + ("l'apertura fa la differenza." if mean(skips_rest) - mean(skips_top) >= 5 else "l'apertura non spiega da sola la differenza.")
        )
    saves = sum(_value(e, "saves") or 0 for e in reels)
    sends = sum(_value(e, "sends") or 0 for e in reels)
    if not saves and not sends:
        overall.append("Nessun Reel e stato salvato o mandato a qualcuno: la gente guarda e mette like, ma non porta il pezzo con se. Aggiungi sempre prezzo o riferimento e un invito concreto.")
    summary_data = summary()
    for label, key in (("Fascia oraria", "by_hour"), ("Giorno", "by_weekday")):
        groups = [g for g in summary_data[key] if g["reliable"] and g["avg_views"] is not None]
        if len(groups) >= 2:
            overall.append(f"{label} migliore: {groups[0]['key']} (media {groups[0]['avg_views']} visualizzazioni), peggiore: {groups[-1]['key']} ({groups[-1]['avg_views']}).")
    return {"reels": rows, "overall": overall, "median_views": int(mid)}
