"""
api/server.py — FastAPI backend per Monili Media Agency
Riceve la foto + brief dal frontend, lancia main.py via subprocess,
restituisce SSE con gli aggiornamenti in tempo reale.
"""
import asyncio
import base64
import io
import json
import os
import re
import shutil
import subprocess
import threading
import sys
import tempfile
import uuid
import zipfile
from pathlib import Path
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any, Literal
from urllib.parse import urlsplit
import requests
from dotenv import load_dotenv
from PIL import Image, ImageFilter, ImageOps, ImageStat

from fastapi import FastAPI, UploadFile, File, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse, FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

# The project root holds the Studio's own modules (also added again further down).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bozze  # noqa: E402
import categorie  # noqa: E402
import studio_auth  # noqa: E402

app = FastAPI(title="Monili Media Agency API")
load_dotenv(encoding="utf-8-sig")

# Every call needs the PIN session (studio_auth.py). Added before CORS so that
# CORS wraps it and a 401 still reaches the Studio page readable.
app.add_middleware(studio_auth.StudioAuthMiddleware)
# Only the Studio's own pages may call the API, with the session cookie: the PC
# itself, the home network and Tailscale (100.x addresses, *.ts.net names).
# Any other website open in the browser gets no access.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=(
        r"^https?://(localhost|127\.0\.0\.1|\[::1\]|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+"
        r"|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+|100\.\d+\.\d+\.\d+|[a-z0-9-]+(\.[a-z0-9-]+)*\.ts\.net)(:\d+)?$"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PROJECT_ROOT = Path(__file__).parent.parent


def _resolve_storage_root() -> Path:
    configured = os.environ.get("MONILI_STORAGE_DIR", "").strip()
    if not configured:
        return PROJECT_ROOT
    path = Path(configured).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path.resolve()


STORAGE_ROOT = _resolve_storage_root()
studio_auth.configure(STORAGE_ROOT)
INPUT_DIR    = STORAGE_ROOT / "input"
OUTPUT_DIR   = STORAGE_ROOT / "output"
SHOWCASE_DRAFTS_DIR = STORAGE_ROOT / "showcase-drafts"
INPUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
SHOWCASE_DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
# Bozze veloci: foto e nota salvate in negozio, la Scheda pezzo si crea dopo.
BOZZE_DIR = STORAGE_ROOT / "bozze"
bozze_store = bozze.BozzeStore(BOZZE_DIR, trash=STORAGE_ROOT / "cestino")

app.mount("/files", StaticFiles(directory=str(OUTPUT_DIR)), name="files")

# In-memory job store
jobs: dict[str, dict] = {}
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_BYTES", "26214400"))  # 25 MB
READ_CHUNK_SIZE = 1024 * 1024
MAX_JOB_LOG_LINES = int(os.environ.get("MAX_JOB_LOG_LINES", "500"))
JOB_RETENTION_SECONDS = int(os.environ.get("JOB_RETENTION_SECONDS", "21600"))  # 6 hours
CLEANUP_INTERVAL_SECONDS = int(os.environ.get("CLEANUP_INTERVAL_SECONDS", "300"))
MISSION_TIMEOUT_SECONDS = int(os.environ.get("MISSION_TIMEOUT_SECONDS", "1800"))
SHOWCASE_INGEST_TIMEOUT_SECONDS = int(os.environ.get("SHOWCASE_INGEST_TIMEOUT_SECONDS", "45"))
SHOWCASE_IMAGE_WIDTH = int(os.environ.get("SHOWCASE_IMAGE_WIDTH", "1200"))
SHOWCASE_IMAGE_HEIGHT = int(os.environ.get("SHOWCASE_IMAGE_HEIGHT", "1500"))
SHOWCASE_IMAGE_QUALITY = int(os.environ.get("SHOWCASE_IMAGE_QUALITY", "86"))
SHOWCASE_MAX_IMAGE_BYTES = int(os.environ.get("SHOWCASE_MAX_IMAGE_BYTES", "650000"))
SHOWCASE_MIN_IMAGE_WIDTH = int(os.environ.get("SHOWCASE_MIN_IMAGE_WIDTH", "900"))
SHOWCASE_MIN_IMAGE_HEIGHT = int(os.environ.get("SHOWCASE_MIN_IMAGE_HEIGHT", "900"))
SHOWCASE_MIN_SHARPNESS_SCORE = float(os.environ.get("SHOWCASE_MIN_SHARPNESS_SCORE", "14.0"))
# Vercel functions reject request bodies above ~4.5 MB: 4 site photos (base64)
# stay well below it, and the payload is measured again before sending.
SHOWCASE_MAX_IMAGES = int(os.environ.get("SHOWCASE_MAX_IMAGES", "4"))
SHOWCASE_MAX_PAYLOAD_BYTES = int(os.environ.get("SHOWCASE_MAX_PAYLOAD_BYTES", str(4_200_000)))
SHOWCASE_MAX_PRICE_EUR = 100_000
SHOWCASE_MAX_SIZE_CHARS = 60
SHOWCASE_CATEGORIES = ("gioielli", "bijoux", "accessori", "abbigliamento")
SHOWCASE_LOCATIONS = ("via-cavour-17", "via-cavour-21")
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
HEIC_EXTENSIONS = {".heic", ".heif"}
ALLOWED_IMAGE_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/heic",
    "image/heif",
    "image/heic-sequence",
    "image/heif-sequence",
}
MIME_TO_EXT = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/heic": ".heic",
    "image/heif": ".heif",
    "image/heic-sequence": ".heic",
    "image/heif-sequence": ".heif",
}
cleanup_task: asyncio.Task | None = None
DEFAULT_HISTORY_LIMIT = int(os.environ.get("HISTORY_LIMIT", "20"))
SUPPORTED_OPENROUTER_IMAGE_MODELS = [
    "google/gemini-nano-banana-2.1",
    "openai/gpt-image-2.6-sunburst",
    "google/gemini-3-pro-image",
    "google/gemini-3.1-flash-image",
]
DEFAULT_OPENROUTER_IMAGE_MODEL = SUPPORTED_OPENROUTER_IMAGE_MODELS[0]
SUPPORTED_OPENROUTER_TEXT_MODELS = [
    "openai/gpt-5.5",
    "openai/gpt-4.1-mini",
    "google/gemini-2.5-flash",
    "google/gemini-2.5-pro",
    "anthropic/claude-sonnet-5.5",
]
DEFAULT_OPENROUTER_TEXT_MODEL = SUPPORTED_OPENROUTER_TEXT_MODELS[0]


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _prune_finished_jobs() -> int:
    cutoff = datetime.now() - timedelta(seconds=JOB_RETENTION_SECONDS)
    stale_job_ids: list[str] = []
    for job_id, job in jobs.items():
        if job.get("status") not in ("done", "error"):
            continue
        completed_at = _parse_dt(job.get("completed_at")) or _parse_dt(job.get("started_at"))
        if completed_at and completed_at < cutoff:
            stale_job_ids.append(job_id)

    for job_id in stale_job_ids:
        jobs.pop(job_id, None)

    return len(stale_job_ids)


def _is_supported_upload(content_type: str, ext: str) -> bool:
    if content_type in ALLOWED_IMAGE_CONTENT_TYPES:
        return True
    # Some mobile browsers upload HEIC photos as octet-stream.
    return content_type == "application/octet-stream" and ext in HEIC_EXTENSIONS


def _read_run_manifest(manifest_path: Path) -> dict | None:
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            return payload
    except Exception:
        return None
    return None


def _history_item_from_payload(payload: dict) -> dict | None:
    run_id = str(payload.get("run_id", "")).strip()
    output_dir = str(payload.get("output_dir", "")).strip()
    if not run_id or not output_dir:
        return None

    created_at = str(payload.get("created_at", "")).strip()
    brief = str(payload.get("brief", "")).strip()
    source_photo = str(payload.get("source_photo", "")).strip()
    results = payload.get("results")
    selected_format = ""
    title = ""
    if isinstance(results, dict):
        try:
            pack = json.loads(str(results.get("publish_pack_json", "{}")))
            if isinstance(pack, dict):
                selected_format = str(pack.get("selected_format", "")).strip()
                title = str(pack.get("product_name", "")).strip()
        except Exception:
            selected_format = ""

    return {
        "run_id": run_id,
        "created_at": created_at,
        "title": title,
        "brief": brief,
        "source_photo": Path(source_photo).name if source_photo else "",
        "output_dir": Path(output_dir).name,
        "selected_format": selected_format,
    }


def _history_item_from_job(job: dict) -> dict | None:
    if job.get("status") != "done" or not isinstance(job.get("results"), dict):
        return None

    results = job["results"]
    payload = {
        "run_id": results.get("run_id") or job.get("run_id"),
        "created_at": job.get("completed_at") or job.get("started_at") or "",
        "brief": job.get("brief", ""),
        "source_photo": job.get("foto_path", ""),
        "output_dir": results.get("output_dir") or job.get("output_dir"),
        "results": results,
    }
    return _history_item_from_payload(payload)


def _collect_history(limit: int = DEFAULT_HISTORY_LIMIT) -> list[dict]:
    manifests: list[dict] = []
    for path in OUTPUT_DIR.glob("*/run_manifest.json"):
        payload = _read_run_manifest(path)
        if not payload:
            continue
        item = _history_item_from_payload(payload)
        if item:
            manifests.append(item)

    seen = {item["run_id"] for item in manifests}
    for job in jobs.values():
        item = _history_item_from_job(job)
        if item and item["run_id"] not in seen:
            manifests.append(item)
            seen.add(item["run_id"])

    manifests.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    return manifests[: max(1, min(limit, 100))]


def _find_mission_payload(run_id: str) -> dict | None:
    run_id = run_id.strip()
    for path in OUTPUT_DIR.glob("*/run_manifest.json"):
        payload = _read_run_manifest(path)
        if payload and str(payload.get("run_id", "")).strip() == run_id:
            return payload

    for job in jobs.values():
        results = job.get("results")
        if not isinstance(results, dict):
            continue
        job_run_id = str(results.get("run_id") or job.get("run_id") or "").strip()
        if job_run_id == run_id:
            return {
                "run_id": run_id,
                "created_at": job.get("completed_at") or job.get("started_at"),
                "status": job.get("status", "done"),
                "results": results,
            }
    return None


def _find_manifest_by_run_id(run_id: str) -> tuple[Path, dict] | None:
    run_id = run_id.strip()
    for path in OUTPUT_DIR.glob("*/run_manifest.json"):
        payload = _read_run_manifest(path)
        if payload and str(payload.get("run_id", "")).strip() == run_id:
            return path, payload
    return None


def _relative_to_output(path: Path) -> str:
    return str(path.relative_to(OUTPUT_DIR)).replace("\\", "/")


def _resolve_output_relative_path(raw_path: str) -> Path | None:
    cleaned = str(raw_path or "").strip().replace("\\", "/")
    if not cleaned:
        return None
    if cleaned.startswith("output/"):
        cleaned = cleaned[len("output/") :]
    cleaned = cleaned.lstrip("/")
    if not cleaned:
        return None
    candidate = (OUTPUT_DIR / cleaned).resolve()
    output_root = OUTPUT_DIR.resolve()
    try:
        candidate.relative_to(output_root)
    except ValueError:
        return None
    return candidate if candidate.exists() and candidate.is_file() else None


def _parse_json_loose(value: Any) -> dict:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


def _strip_markdown(text: str) -> str:
    return (
        text.replace("`n", "\n")
        .replace("\\n", "\n")
        .replace("**", "")
        .strip()
    )


def _first_meaningful_line(text: str) -> str:
    clean = _strip_markdown(text)
    for raw_line in clean.splitlines():
        line = re.sub(r"^#+\s+", "", raw_line).strip()
        if not line or line.lower() == "scheda prodotto" or line.startswith("```"):
            continue
        if line.lower() in {"identificazione", "analisi", "analisi prodotto", "scheda", "prodotto"}:
            continue
        if line.lower().startswith("[errore"):
            continue
        # The analyst's card opens with "- Categoria: ..." bullets: keep the words, never
        # the bullet or the label, or the site shows "- Categoria:" as the piece's name.
        line = re.sub(r"^[-*•]\s*", "", line)
        line = re.sub(r"^categoria(\s+esatta)?\s*:\s*", "", line, flags=re.IGNORECASE).strip()
        if not line:
            continue
        return (line[0].upper() + line[1:])[:120]
    return ""


def _markdown_section(text: str, heading: str) -> str:
    """Body of the `## <heading>` section of the analyst's card, as plain text."""
    clean = _strip_markdown(text)
    match = re.search(
        rf"^#+\s*{re.escape(heading)}\s*$(.*?)(?=^#+\s|^```|\Z)",
        clean,
        flags=re.IGNORECASE | re.MULTILINE | re.DOTALL,
    )
    if not match:
        return ""
    return re.sub(r"\s+", " ", match.group(1)).strip()


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower())
    return re.sub(r"(^-+|-+$)", "", cleaned)[:80] or "prodotto"


def _pick_category(text: str) -> str:
    return categorie.category_in(text) or "bijoux"


def _category_for_results(results: dict, brief: str = "") -> str:
    # The mission already decided it (and made the photos for it); older missions are read again.
    if results.get("category") in categorie.LABELS:
        return str(results["category"])
    publish_pack = _parse_json_loose(results.get("publish_pack_json"))
    return categorie.category_from(
        str(results.get("analisi", "")),
        product_name=str(publish_pack.get("product_name", "")),
        brief=brief,
        extra=_showcase_signal_text(results),
    )


_PRICE_NUMBER = r"(\d{1,5}(?:[.,]\d{1,2})?)"


def _price_from_brief(brief: str) -> str:
    """"costo 69€", "69 euro", "€ 22,50", "prezzo: 35" -> the number as written."""
    for pattern in (
        rf"{_PRICE_NUMBER}\s*(?:€|eur(?:o|i)?\b)",
        rf"(?:€|\beur(?:o|i)?)\s*{_PRICE_NUMBER}",
        rf"\b(?:prezzo|costo|costa|a soli)\s*:?\s*{_PRICE_NUMBER}",
    ):
        match = re.search(pattern, brief, flags=re.IGNORECASE)
        if match:
            return match.group(1)
    return ""


def _size_from_brief(brief: str) -> str:
    """"taglia M", "tg. 44", "misura 16", "taglia unica" -> the size as written."""
    if re.search(r"taglia\s+unica", brief, flags=re.IGNORECASE):
        return "Taglia unica"
    match = re.search(r"\b(?:taglia|tg\.?|misura|mis\.)\s*:?\s*([a-z0-9][a-z0-9/.\-]{0,7})", brief, flags=re.IGNORECASE)
    return match.group(1).upper() if match and not match.group(1).isdigit() else (match.group(1) if match else "")



def _pick_state(text: str) -> str:
    source = text.lower()
    if re.search(r"vendut|sold[-\s]?out|non disponibile", source):
        return "sold"
    if re.search(r"su richiesta|personalizz|fatto su misura", source):
        return "req"
    if re.search(r"pezzo unico|unico", source):
        return "unique"
    return "disp"


def _pick_whatsapp_preset(state: str, text: str) -> str:
    source = text.lower()
    if state == "req":
        return "richiesta"
    if state == "sold":
        return "simili"
    if re.search(r"negozio|passare|orari|boutique", source):
        return "negozio"
    return "prodotto"


def _extract_materials(text: str) -> list[str] | None:
    keywords = [
        "argento 925",
        "argento",
        "metallo argentato",
        "metallo dorato",
        "pietra dura",
        "ottone",
        "acciaio",
        "oro",
        "ecopelle",
        "pelle",
        "lino",
        "seta",
        "cotone",
    ]
    source_match = re.search(
        r"materiali identificati[^:\n]*:\s*(.+?)(?:\n-|$)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    source = (source_match.group(1) if source_match else text[:900]).lower()
    # The analyst hedges guesses in brackets ("probabilmente argento o simil-argento"):
    # the site must only show materials stated as certain.
    source = re.sub(r"\([^)]*\)", " ", source)
    source = re.sub(r"\b(probabilmente|possibile|forse|simil)\b[^,;.\n]*", " ", source)
    found = []
    for item in keywords:
        if re.search(rf"(?<![\w-]){re.escape(item)}(?![\w-])", source) and item not in found:
            found.append(item)
    return found or None


def _extract_tags_from_pack(publish_pack: dict) -> list[str] | None:
    tags = publish_pack.get("selected_hashtags")
    if not isinstance(tags, list):
        return None
    clean = [str(tag).replace("#", "").strip() for tag in tags if str(tag).strip()]
    return clean[:12] or None


def _compute_sharpness_score(image: Image.Image) -> float:
    gray = image.convert("L")
    edges = gray.filter(ImageFilter.FIND_EDGES)
    stat = ImageStat.Stat(edges)
    return float(stat.stddev[0] if stat.stddev else 0.0)


def _image_quality_report(image_path: Path) -> dict[str, Any]:
    with Image.open(image_path) as image:
        width, height = image.size
        sharpness_score = _compute_sharpness_score(image)
    size_bytes = image_path.stat().st_size
    ratio = round(width / height, 4) if height else 0.0
    target_ratio = round(SHOWCASE_IMAGE_WIDTH / SHOWCASE_IMAGE_HEIGHT, 4)
    passes = (
        width >= SHOWCASE_MIN_IMAGE_WIDTH
        and height >= SHOWCASE_MIN_IMAGE_HEIGHT
        and sharpness_score >= SHOWCASE_MIN_SHARPNESS_SCORE
    )
    return {
        "width": width,
        "height": height,
        "ratio": ratio,
        "target_ratio": target_ratio,
        "ratio_delta": round(abs(ratio - target_ratio), 4),
        "size_bytes": size_bytes,
        "size_kb": round(size_bytes / 1024, 1),
        "sharpness_score": round(sharpness_score, 2),
        "passes_source_gate": passes,
    }


def _transform_for_showcase(source_path: Path, destination_path: Path) -> None:
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source_path) as image:
        fitted = ImageOps.fit(
            image.convert("RGB"),
            (SHOWCASE_IMAGE_WIDTH, SHOWCASE_IMAGE_HEIGHT),
            method=Image.LANCZOS,
            centering=(0.5, 0.5),
        )
        fitted.save(
            destination_path,
            "JPEG",
            quality=SHOWCASE_IMAGE_QUALITY,
            optimize=True,
            progressive=True,
        )


def _image_to_data_url(image_path: Path) -> str:
    encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


SHOWCASE_UPDATE_FIELDS = ("images", "availableAt", "price", "size", "category")


def _update_existing_showcase_product(payload: dict, ingest_url: str, headers: dict) -> dict:
    """Sending a piece again updates what the Studio decides (photos, shop, price, size, category, status).
    The texts stay as they are on the site: Matteo may have edited them in /admin/review."""
    fiche = payload.get("product_fiche") or {}
    product_id = str(fiche.get("id") or "")
    parts = urlsplit(ingest_url)
    if not product_id or not parts.scheme or not parts.netloc:
        return {"ok": False, "status_code": 409, "error": "Il pezzo esiste già sul sito e non riesco ad aggiornarlo."}
    patch = {key: fiche[key] for key in SHOWCASE_UPDATE_FIELDS if key in fiche}
    if fiche.get("publicationStatus") == "published":
        patch["publicationStatus"] = "published"
    try:
        response = requests.patch(
            f"{parts.scheme}://{parts.netloc}/api/products/{product_id}",
            json=patch,
            headers=headers,
            timeout=SHOWCASE_INGEST_TIMEOUT_SECONDS,
        )
        try:
            body = response.json()
        except Exception:
            body = None
        if response.status_code >= 400:
            return {"ok": False, "status_code": response.status_code, "error": response.text[:800], "body": body}
        return {"ok": True, "status_code": response.status_code, "created_id": product_id, "updated": True, "body": body}
    except Exception as exc:
        return {"ok": False, "status_code": None, "error": str(exc)}


def _send_payload_to_showcase(payload: dict) -> dict:
    ingest_url = os.environ.get("SHOWCASE_INGEST_URL", "").strip()
    if not ingest_url:
        return {
            "ok": False,
            "status_code": None,
            "error": "SHOWCASE_INGEST_URL non configurata. Imposta l'endpoint ingest del sito vetrina.",
        }

    headers = {"Content-Type": "application/json"}
    admin_token = os.environ.get("SHOWCASE_ADMIN_TOKEN", "").strip()
    if admin_token:
        headers["x-admin-token"] = admin_token

    try:
        response = requests.post(
            ingest_url,
            json=payload,
            headers=headers,
            timeout=SHOWCASE_INGEST_TIMEOUT_SECONDS,
        )
        parsed_body = None
        try:
            parsed_body = response.json()
        except Exception:
            parsed_body = None
        if response.status_code == 409:
            # The piece is already on the site (the site never overwrites on ingest): update it.
            return _update_existing_showcase_product(payload, ingest_url, headers)
        if response.status_code >= 400:
            return {
                "ok": False,
                "status_code": response.status_code,
                "error": response.text[:800],
                "body": parsed_body,
            }
        item = parsed_body.get("item") if isinstance(parsed_body, dict) else None
        return {
            "ok": True,
            "status_code": response.status_code,
            "created_id": item.get("id") if isinstance(item, dict) else None,
            "body": parsed_body,
        }
    except Exception as exc:
        return {"ok": False, "status_code": None, "error": str(exc)}


def _parse_showcase_price(body: dict) -> float:
    """Price typed by the owner in the Studio, required to publish.

    Accepts numbers or strings like "22" / "22,50" / "€ 22.50". Matteo's rule:
    no piece reaches the site without a price, so empty is refused.
    """
    raw = body.get("price")
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        raise ValueError("Manca il prezzo: senza prezzo il pezzo non va sul sito.")
    if isinstance(raw, bool):
        raise ValueError("Prezzo non valido.")
    if isinstance(raw, (int, float)):
        value = float(raw)
    else:
        cleaned = re.sub(r"[€\s]", "", str(raw)).replace(",", ".")
        try:
            value = float(cleaned)
        except ValueError as exc:
            raise ValueError("Prezzo non valido: usa un numero, ad esempio 22 o 22,50.") from exc
    if not (0 < value < SHOWCASE_MAX_PRICE_EUR):
        raise ValueError("Prezzo non valido: deve essere maggiore di zero.")
    return round(value, 2)


def _parse_showcase_size(body: dict) -> str | None:
    raw = body.get("size")
    if raw is None or isinstance(raw, bool):
        return None
    size = re.sub(r"\s+", " ", str(raw)).strip()
    if len(size) > SHOWCASE_MAX_SIZE_CHARS:
        raise ValueError(f"Taglia troppo lunga: massimo {SHOWCASE_MAX_SIZE_CHARS} caratteri.")
    return size or None


def _parse_showcase_category(body: dict) -> str | None:
    raw = str(body.get("category") or "").strip().lower()
    if not raw:
        return None
    if raw not in SHOWCASE_CATEGORIES:
        raise ValueError("Categoria non valida.")
    return raw


def _parse_showcase_location(body: dict) -> str:
    """Shop chosen by the owner: silver and bijoux at no. 17, clothing and accessories at no. 21."""
    raw = str(body.get("location") or "").strip()
    if not raw:
        raise ValueError("Manca il negozio: scegli via Cavour 17 o via Cavour 21.")
    if raw not in SHOWCASE_LOCATIONS:
        raise ValueError("Negozio non valido.")
    return raw


def _showcase_signal_text(results: dict) -> str:
    publish_pack = _parse_json_loose(results.get("publish_pack_json"))
    gmb_title = str(publish_pack.get("selected_gmb_title", "")).strip()
    gmb_title = re.sub(r"\s+[–-]\s+I Monili Ravenna$", "", gmb_title, flags=re.IGNORECASE).strip()
    return "\n".join([gmb_title, str(results.get("analisi", ""))])


def _build_showcase_payload(
    run_id: str,
    selected_images: list[str],
    price: float,
    location: str,
    size: str | None = None,
    category: str | None = None,
) -> dict[str, Any]:
    found = _find_manifest_by_run_id(run_id)
    if not found:
        raise ValueError("Run non trovato.")
    manifest_path, manifest = found
    results = manifest.get("results")
    if not isinstance(results, dict):
        raise ValueError("Risultati missione non disponibili.")

    publish_pack = _parse_json_loose(results.get("publish_pack_json"))
    analisi = str(results.get("analisi", ""))
    product_signal_text = _showcase_signal_text(results)
    gmb_title = product_signal_text.split("\n", 1)[0]

    title = (
        str(publish_pack.get("product_name", "")).strip()
        or gmb_title
        or _first_meaningful_line(analisi)
        or f"Prodotto {run_id}"
    )
    # The owner's category in the Studio wins over the one guessed from the text.
    category = category or _category_for_results(results, str(manifest.get("brief", "")))
    if category == "abbigliamento" and not size:
        raise ValueError("Manca la taglia: per l'abbigliamento è obbligatoria.")
    state = _pick_state(product_signal_text)
    # Every piece now has a price, and the site refuses a price on "su richiesta".
    if state == "req":
        state = "disp"
    product_id = _slugify(f"{title}-{run_id}")
    output_dir_name = manifest_path.parent.name

    prepared_images: list[dict[str, str]] = []
    quality_report: list[dict[str, Any]] = []
    rejected_sources: list[dict[str, Any]] = []
    processed: set[str] = set()

    for idx, raw_src in enumerate(selected_images[:SHOWCASE_MAX_IMAGES]):
        source_abs = _resolve_output_relative_path(raw_src)
        if not source_abs:
            rejected_sources.append({"src": raw_src, "reason": "file-not-found-or-outside-output"})
            continue
        source_rel = _relative_to_output(source_abs)
        if source_rel in processed:
            continue
        processed.add(source_rel)

        source_quality = _image_quality_report(source_abs)
        if not source_quality["passes_source_gate"]:
            rejected_sources.append(
                {
                    "src": source_rel,
                    "reason": "source-quality-below-threshold",
                    "source_quality": source_quality,
                }
            )
            continue

        transformed_abs = OUTPUT_DIR / output_dir_name / "07_SHOWCASE" / f"site_{len(prepared_images) + 1:02d}.jpg"
        _transform_for_showcase(source_abs, transformed_abs)
        transformed_quality = _image_quality_report(transformed_abs)
        transformed_quality["passes_size_budget"] = transformed_quality["size_bytes"] <= SHOWCASE_MAX_IMAGE_BYTES
        transformed_rel = _relative_to_output(transformed_abs)

        prepared_images.append(
            {
                "src": _image_to_data_url(transformed_abs),
                "alt": (
                    f"{title} - I Monili Ravenna"
                    if not prepared_images
                    else f"{title} - colori disponibili"
                    if source_abs.name in (VARIANTS_PHOTO_NAME, VARIANTS_AI_PHOTO_NAME)
                    else f"{title} dettaglio {len(prepared_images) + 1}"
                ),
                # The site shows the "simulato con IA" label only on the worn shots.
                "aiGenerated": source_abs.name in AI_WORN_PHOTO_NAMES,
            }
        )
        quality_report.append(
            {
                "source": source_rel,
                "output": transformed_rel,
                "source_quality": source_quality,
                "output_quality": transformed_quality,
            }
        )

    if not prepared_images:
        raise ValueError("Nessuna immagine supera il quality gate per il sito.")

    # The analyst writes "DESCRIZIONE AI" exactly for the site card (see main.py).
    summary = (
        _markdown_section(analisi, "DESCRIZIONE AI")
        or str(publish_pack.get("selected_gmb_text", "")).strip()
        or _first_meaningful_line(analisi)
    )[:600]
    story = str(publish_pack.get("selected_caption", "")).strip()
    product_fiche = {
        "id": product_id,
        "title": title,
        "category": category,
        "state": state,
        "price": price,
        "currency": "EUR",
        "size": size,
        "summary": summary or None,
        "story": story or None,
        "materials": _extract_materials(analisi),
        "images": prepared_images,
        "availability": {
            "inStore": state != "req",
            "reservable": state != "sold",
            "shipsFrom": "Ravenna",
        },
        "availableAt": [location],
        "whatsappPreset": _pick_whatsapp_preset(state, product_signal_text),
        "relatedTags": _extract_tags_from_pack(publish_pack),
        "updatedAt": datetime.now().isoformat(),
        "publicationStatus": "draft",
        "sourceSystem": "internal-web-app",
        "sourceRunId": run_id,
    }
    # New missions write dedicated SEO texts; old ones only had the Google Business post.
    seo_title = str(publish_pack.get("seo_title") or publish_pack.get("selected_gmb_title") or "").strip()
    seo_description = str(publish_pack.get("seo_description") or publish_pack.get("selected_gmb_text") or "").strip()
    if seo_title and seo_description:
        product_fiche["seo"] = {"title": seo_title, "description": seo_description}

    # Drop optional null fields, but keep required nullable contract fields such as price.
    optional_nullable_fields = {"summary", "story", "materials", "relatedTags", "size"}
    product_fiche = {
        k: v
        for k, v in product_fiche.items()
        if v is not None or k not in optional_nullable_fields
    }
    return {
        "payload": {"run_id": run_id, "product_fiche": product_fiche},
        "prepared_images": [
            {"src": item["output"], "alt": prepared_images[index]["alt"]}
            for index, item in enumerate(quality_report)
        ],
        "quality_report": quality_report,
        "rejected_sources": rejected_sources,
        "output_dir": output_dir_name,
    }


def _showcase_image_candidates(results: dict) -> list[dict]:
    site_keys = sorted(
        (key for key in results if re.fullmatch(r"image_site_\d+", key)), key=lambda key: int(key.rsplit("_", 1)[1])
    )
    candidate_keys = [
        *site_keys,
        "image_feed",
        "image_stories",
        "image_story_1",
        "image_story_2",
        "image_story_3",
    ]
    candidate_keys.extend(sorted(key for key in results if key.startswith("image_ai_")))
    candidate_keys.extend(sorted(key for key in results if key.startswith("image_carousel_")))

    # The real photos are suggested only when their cutout looks clean (missions before the cleanup: always).
    real_photo_check = _parse_json_loose(results.get("real_photo_check"))
    detail_photo_check = _parse_json_loose(results.get("detail_photo_check"))
    variants_photo_check = _parse_json_loose(results.get("variants_photo_check"))
    seen: set[str] = set()
    items: list[dict] = []
    for key in candidate_keys:
        src = str(results.get(key, "")).strip()
        if not src or src in seen:
            continue
        seen.add(src)
        is_real_photo = "real_photo" in src
        real_check = (
            real_photo_check
            if is_real_photo
            else detail_photo_check
            if DETAIL_PHOTO_NAME in src
            else variants_photo_check
            if VARIANTS_PHOTO_NAME in src
            else None
        )
        file_path = _resolve_output_relative_path(src) or (OUTPUT_DIR / src)
        available = file_path.exists() and file_path.is_file()
        quality = None
        if available:
            try:
                quality = _image_quality_report(file_path)
            except Exception:
                quality = None
        recommended = key.startswith("image_site_") or (key in {"image_feed", "image_story_1"} and (not quality or bool(quality.get("passes_source_gate"))))
        note = None
        if real_check:
            recommended = bool(real_check.get("ok"))
            note = "; ".join(str(issue) for issue in real_check.get("issues") or []) or None
        if VARIANTS_AI_PHOTO_NAME in src:
            # Made by the AI from the real photo: never ticked on its own, the owner checks every variant.
            recommended = False
            note = "Foto messa in ordine dall'AI: controlla che ogni variante sia uguale al pezzo vero prima di spuntarla"
        items.append(
            {
                "src": _relative_to_output(file_path) if available else src,
                "available": available,
                "recommended": recommended,
                "kind": key,
                "quality": quality,
                "note": note,
                "error": None if available else "File non trovato nello storage locale.",
            }
        )
    return items


def _convert_heic_to_jpeg(source: Path) -> Path:
    try:
        import pillow_heif
        from PIL import Image

        pillow_heif.register_heif_opener()
        converted = source.with_suffix(".jpg")
        with Image.open(source) as image:
            image.convert("RGB").save(converted, "JPEG", quality=95, optimize=True)
        source.unlink(missing_ok=True)
        return converted
    except Exception as exc:
        raise RuntimeError(f"Conversione HEIC/HEIF non riuscita: {exc}") from exc


async def _cleanup_jobs_forever() -> None:
    while True:
        await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)
        _prune_finished_jobs()


@app.on_event("startup")
async def startup_event() -> None:
    global cleanup_task
    cleanup_task = asyncio.create_task(_cleanup_jobs_forever())
    reel_studio.recover_interrupted()


@app.on_event("shutdown")
async def shutdown_event() -> None:
    global cleanup_task
    reel_blender_render.stop()
    if cleanup_task:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        cleanup_task = None


@app.get("/health")
def health():
    return {"status": "ok", "service": "Monili Media Agency API"}


@app.get("/openrouter/check")
def check_openrouter(
    image_model: str = DEFAULT_OPENROUTER_IMAGE_MODEL,
    text_model: str = DEFAULT_OPENROUTER_TEXT_MODEL,
):
    selected_image_model = image_model.strip() if image_model.strip() else DEFAULT_OPENROUTER_IMAGE_MODEL
    selected_text_model = text_model.strip() if text_model.strip() else DEFAULT_OPENROUTER_TEXT_MODEL
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return JSONResponse(
            {
                "ok": False,
                "error": "OPENROUTER_API_KEY non configurata",
                "selected_image_model": selected_image_model,
                "selected_text_model": selected_text_model,
            },
            status_code=400,
        )

    headers = {"Authorization": f"Bearer {api_key}"}
    try:
        key_response = requests.get("https://openrouter.ai/api/v1/key", headers=headers, timeout=15)
        if key_response.status_code >= 400:
            return JSONResponse(
                {
                    "ok": False,
                    "error": f"Verifica key fallita: HTTP {key_response.status_code}",
                    "details": key_response.text[:300],
                    "selected_image_model": selected_image_model,
                    "selected_text_model": selected_text_model,
                },
                status_code=401,
            )

        models_response = requests.get("https://openrouter.ai/api/v1/models", headers=headers, timeout=20)
        if models_response.status_code >= 400:
            return JSONResponse(
                {
                    "ok": False,
                    "error": f"Elenco modelli non disponibile: HTTP {models_response.status_code}",
                    "details": models_response.text[:300],
                    "selected_image_model": selected_image_model,
                    "selected_text_model": selected_text_model,
                },
                status_code=502,
            )

        image_models_response = requests.get(
            "https://openrouter.ai/api/v1/models?output_modality=image",
            headers=headers,
            timeout=20,
        )
        image_models_payload = image_models_response.json() if image_models_response.status_code < 400 else {"data": []}

        models_payload = models_response.json()
        model_ids = {item.get("id") for item in models_payload.get("data", []) if isinstance(item, dict)}
        image_model_ids = {item.get("id") for item in image_models_payload.get("data", []) if isinstance(item, dict)}
        image_supported = selected_image_model in image_model_ids if image_model_ids else selected_image_model in model_ids
        text_supported = selected_text_model in model_ids
        return {
            "ok": image_supported and text_supported,
            "selected_image_model": selected_image_model,
            "selected_text_model": selected_text_model,
            "image_model_supported": image_supported,
            "text_model_supported": text_supported,
            "available_count": len(model_ids),
            "available_image_count": len(image_model_ids),
        }
    except requests.RequestException as exc:
        return JSONResponse(
            {
                "ok": False,
                "error": f"Errore rete verso OpenRouter: {exc}",
                "selected_image_model": selected_image_model,
                "selected_text_model": selected_text_model,
            },
            status_code=502,
        )


async def _save_mission_photo(upload: UploadFile, stem: str, directory: Path | None = None) -> Path | JSONResponse:
    """Saves an uploaded photo in input/ (HEIC from the iPhone becomes JPEG), or says why not."""
    content_type = (upload.content_type or "").lower().strip()
    original_ext = Path(upload.filename or "").suffix.lower()
    if not _is_supported_upload(content_type, original_ext):
        return JSONResponse(
            {"error": "Formato non supportato. Usa JPG, PNG, WEBP o HEIC/HEIF da iPhone."},
            status_code=415,
        )

    ext = original_ext
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        ext = MIME_TO_EXT.get(content_type, ".jpg")
    path = (directory or INPUT_DIR) / f"{stem}{ext}"
    total_bytes = 0
    try:
        with path.open("wb") as out_file:
            while True:
                chunk = await upload.read(READ_CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > MAX_UPLOAD_BYTES:
                    out_file.close()
                    path.unlink(missing_ok=True)
                    return JSONResponse(
                        {"error": f"File troppo grande. Massimo {MAX_UPLOAD_BYTES // (1024 * 1024)} MB."},
                        status_code=413,
                    )
                out_file.write(chunk)
    finally:
        await upload.close()

    if total_bytes == 0:
        path.unlink(missing_ok=True)
        return JSONResponse({"error": "File immagine vuoto."}, status_code=400)

    if path.suffix.lower() in HEIC_EXTENSIONS:
        try:
            path = _convert_heic_to_jpeg(path)
        except RuntimeError as exc:
            return JSONResponse({"error": str(exc)}, status_code=415)
    return path


@app.post("/mission/start")
async def start_mission(
    foto: UploadFile = File(...),
    brief: str = Form(default=""),
    image_model: str = Form(default=DEFAULT_OPENROUTER_IMAGE_MODEL),
    text_model: str = Form(default=DEFAULT_OPENROUTER_TEXT_MODEL),
    # Optional real close-up (stone, clasp, leather): cleaned like the main photo, never redrawn by AI.
    dettaglio: UploadFile | None = File(default=None),
    # Optional photo of the colour options (e.g. a roll of rings): cleaned like the main photo.
    varianti: UploadFile | None = File(default=None),
    # The kind of piece chosen by the owner (categorie.SUBTYPES); empty = the Studio works it out from the photo.
    tipo: str = Form(default=""),
):
    """Avvia una nuova missione. Salva la foto e lancia il processo."""
    selected_image_model = image_model.strip() if image_model.strip() else DEFAULT_OPENROUTER_IMAGE_MODEL
    selected_text_model = text_model.strip() if text_model.strip() else DEFAULT_OPENROUTER_TEXT_MODEL
    if not os.environ.get("OPENROUTER_API_KEY", "").strip():
        return JSONResponse(
            {"error": "OPENROUTER_API_KEY non configurata nel backend locale."},
            status_code=400,
        )

    job_id = str(uuid.uuid4())[:8]
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")

    saved = await _save_mission_photo(foto, f"{timestamp}_{job_id}")
    if isinstance(saved, JSONResponse):
        return saved
    foto_path = saved
    detail_path: Path | None = None
    if dettaglio is not None and dettaglio.filename:
        saved = await _save_mission_photo(dettaglio, f"{timestamp}_{job_id}_dettaglio")
        if isinstance(saved, JSONResponse):
            return saved
        detail_path = saved
    variants_path: Path | None = None
    if varianti is not None and varianti.filename:
        saved = await _save_mission_photo(varianti, f"{timestamp}_{job_id}_varianti")
        if isinstance(saved, JSONResponse):
            return saved
        variants_path = saved

    _launch_job(
        job_id, foto_path, brief, selected_image_model, selected_text_model, detail_path, variants_path,
        subtype=categorie.valid_subtype(tipo),
    )
    return {"job_id": job_id, "image_model": selected_image_model, "text_model": selected_text_model}


def _launch_job(
    job_id: str,
    foto_path: Path,
    brief: str,
    image_model: str,
    text_model: str,
    detail_path: Path | None = None,
    variants_path: Path | None = None,
    draft_id: str = "",
    subtype: str = "",
) -> None:
    """Registers the job and starts the mission in the background (used by the new piece page and by the drafts)."""
    jobs[job_id] = {
        "id": job_id,
        "status": "running",
        "foto_path": str(foto_path),
        "detail_path": str(detail_path) if detail_path else "",
        "variants_path": str(variants_path) if variants_path else "",
        "brief": brief,
        "image_model": image_model,
        "text_model": text_model,
        "draft_id": draft_id,
        "logs": [],
        "results": None,
        "output_dir": None,
        "started_at": datetime.now().isoformat(),
        "last_update": datetime.now().isoformat(),
        "completed_at": None,
    }
    extra = {"subtype": subtype} if subtype else {}
    asyncio.create_task(_run_mission(job_id, foto_path, brief, image_model, text_model, detail_path, variants_path, **extra))


def _sync_draft(job_id: str) -> None:
    """When a mission started from a draft ends, the draft says so: scheda pronta or, on error, back to todo."""
    job = jobs.get(job_id) or {}
    draft_id = job.get("draft_id") or ""
    if not draft_id:
        return
    results = job.get("results") if isinstance(job.get("results"), dict) else {}
    run_id = str(results.get("run_id") or job.get("run_id") or "")
    if job.get("status") == "done" and run_id:
        bozze_store.update(draft_id, status=bozze.STATUS_DONE, run_id=run_id, error="")
    else:
        tail = (job.get("logs") or [""])[-1]
        bozze_store.update(draft_id, status=bozze.STATUS_TODO, error=str(tail)[:300] or "Il lavoro non è finito: riprova.")


async def _run_mission(
    job_id: str,
    foto_path: Path,
    brief: str,
    image_model: str,
    text_model: str,
    detail_path: Path | None = None,
    variants_path: Path | None = None,
    subtype: str = "",
):
    """Esegue main.py in subprocess e cattura l'output riga per riga."""
    cmd = [sys.executable, str(PROJECT_ROOT / "main.py"),
           "--foto", str(foto_path),
           "--brief", brief or ""]
    if detail_path:
        cmd.extend(["--dettaglio", str(detail_path)])
    if variants_path:
        cmd.extend(["--varianti", str(variants_path)])
    if image_model:
        cmd.extend(["--image-model", image_model])
    if text_model:
        cmd.extend(["--text-model", text_model])
    if subtype:
        cmd.extend(["--tipo", subtype])

    def _consume_line(text: str):
        job = jobs.get(job_id)
        if not job or not text:
            return
        if text.startswith("__RESULTS_JSON__:"):
            try:
                job["results"] = json.loads(text[len("__RESULTS_JSON__:"):])
                if isinstance(job["results"], dict):
                    job["output_dir"] = job["results"].get("output_dir")
                    job["run_id"] = job["results"].get("run_id")
                job["last_update"] = datetime.now().isoformat()
            except Exception:
                pass
            return
        logs = job["logs"]
        logs.append(text)
        if len(logs) > MAX_JOB_LOG_LINES:
            del logs[:-MAX_JOB_LOG_LINES]
        job["last_update"] = datetime.now().isoformat()

    def _run_subprocess_blocking() -> int:
        child_env = os.environ.copy()
        child_env["MONILI_STORAGE_DIR"] = str(STORAGE_ROOT)
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=str(PROJECT_ROOT),
            env=child_env,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            _consume_line(line.rstrip())
        return proc.wait()

    try:
        returncode = await asyncio.wait_for(
            asyncio.to_thread(_run_subprocess_blocking),
            timeout=MISSION_TIMEOUT_SECONDS,
        )
        job = jobs.get(job_id)
        if job:
            if returncode == 0 and not isinstance(job.get("results"), dict):
                logs = job["logs"]
                logs.append("ERRORE: processo terminato senza risultati JSON. Nessuna foto recuperabile.")
                job["status"] = "error"
            else:
                job["status"] = "done" if returncode == 0 else "error"
            job["completed_at"] = datetime.now().isoformat()
            job["last_update"] = datetime.now().isoformat()
    except asyncio.TimeoutError:
        job = jobs.get(job_id)
        if job:
            logs = job["logs"]
            logs.append(
                f"ERRORE: missione oltre {MISSION_TIMEOUT_SECONDS // 60} minuti. Riprova con il modello immagini Gemini."
            )
            if len(logs) > MAX_JOB_LOG_LINES:
                del logs[:-MAX_JOB_LOG_LINES]
            job["status"] = "error"
            job["completed_at"] = datetime.now().isoformat()
            job["last_update"] = datetime.now().isoformat()
    except Exception as e:
        job = jobs.get(job_id)
        if job:
            logs = job["logs"]
            logs.append(f"ERRORE: {e}")
            if len(logs) > MAX_JOB_LOG_LINES:
                del logs[:-MAX_JOB_LOG_LINES]
            job["status"] = "error"
            job["completed_at"] = datetime.now().isoformat()
            job["last_update"] = datetime.now().isoformat()
    finally:
        _sync_draft(job_id)


# ---------------------------------------------------------------------------------------------------------------
# Bozze veloci: in negozio si salvano foto + nota, la Scheda pezzo si crea dopo (nessuna AI al salvataggio).
# ---------------------------------------------------------------------------------------------------------------
MAX_DRAFT_PHOTOS = 8


async def _store_draft_photos(folder: Path, files: list[UploadFile], start: int = 1) -> tuple[list[str], JSONResponse | None]:
    names: list[str] = []
    for offset, upload in enumerate(f for f in files if f is not None and f.filename):
        stem = f"foto-{start + offset}-{uuid.uuid4().hex[:4]}"
        saved = await _save_mission_photo(upload, stem, directory=folder)
        if isinstance(saved, JSONResponse):
            for name in names:
                (folder / name).unlink(missing_ok=True)
            return [], saved
        names.append(saved.name)
    return names, None


MAX_DRAFT_VIDEOS = 3
VIDEO_DIR = "video-allegati"
MAX_DRAFT_VIDEO_BYTES = 800 * 1024 * 1024
VIDEO_PICKS = 5
_video_running: set[str] = set()


async def _store_draft_videos(folder: Path, files: list[UploadFile]) -> tuple[list[Path], JSONResponse | None]:
    """The videos wait in <draft>/video-allegati until Matteo asks for the best frames (nothing starts at saving)."""
    import video_frames

    saved: list[Path] = []
    target_dir = folder / VIDEO_DIR
    for index, upload in enumerate([f for f in files if f is not None and f.filename][:MAX_DRAFT_VIDEOS], start=1):
        suffix = Path(upload.filename or "").suffix.lower()
        if suffix not in video_frames.VIDEO_EXTENSIONS:
            shutil.rmtree(target_dir, ignore_errors=True)
            return [], JSONResponse({"error": "Formato video non supportato. Usa MP4 o MOV dal telefono."}, status_code=415)
        target_dir.mkdir(exist_ok=True)
        path = target_dir / f"video-{index}-{uuid.uuid4().hex[:4]}{suffix}"
        total = 0
        try:
            with path.open("wb") as out_file:
                while True:
                    chunk = await upload.read(READ_CHUNK_SIZE)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_DRAFT_VIDEO_BYTES:
                        out_file.close()
                        shutil.rmtree(target_dir, ignore_errors=True)
                        return [], JSONResponse({"error": "Video troppo grande (massimo 800 MB)."}, status_code=413)
                    out_file.write(chunk)
        finally:
            await upload.close()
        saved.append(path)
    return saved, None


VIDEO_SOURCE_DIR = Path(os.environ.get("MONILI_VIDEO_DIR") or STORAGE_ROOT / "video-pezzi")


def _pc_video(name: str) -> Path | None:
    """A video in the PC folder, by file name only (no paths): read where it is, never copied, never touched."""
    import video_frames

    clean = Path(str(name or "")).name
    path = VIDEO_SOURCE_DIR / clean
    if not clean or clean != str(name) or path.suffix.lower() not in video_frames.VIDEO_EXTENSIONS or not path.is_file():
        return None
    return path


def _video_state(draft_id: str, status: str, message: str, frames: list | None = None, sources: list[str] | None = None) -> dict | None:
    """The `video` field of the draft; `sources` are the PC-folder videos waiting to be read (kept for a retry)."""
    meta = bozze_store.get(draft_id) or {}
    kept = list((meta.get("video") or {}).get("sources", [])) if sources is None else list(sources)
    return bozze_store.update(draft_id, video={"status": status, "message": message, "frames": frames or [], "sources": kept})


def _stored_videos(folder: Path, meta: dict | None = None) -> list[Path]:
    """Every video waiting for this piece: the uploaded ones (copies in the draft) and the ones read from the PC folder."""
    import video_frames

    directory = folder / VIDEO_DIR
    uploaded = (
        sorted(path for path in directory.iterdir() if path.suffix.lower() in video_frames.VIDEO_EXTENSIONS) if directory.is_dir() else []
    )
    linked = [path for path in (_pc_video(name) for name in ((meta or {}).get("video") or {}).get("sources", [])) if path]
    return uploaded + linked


def _run_video_job(draft_id: str, folder: Path, videos: list[Path]) -> None:
    """In the background: the best frames of the videos become photos of the piece (skill product-video-references)."""
    import video_frames

    try:
        meta = bozze_store.get(draft_id) or {}
        room = MAX_DRAFT_PHOTOS - len(meta.get("photos", []))
        if room <= 0:
            raise video_frames.VideoError(f"Il pezzo ha già {MAX_DRAFT_PHOTOS} foto: togline qualcuna e riprova con il video.")
        report = video_frames.extract(
            videos, folder, meta.get("note", ""), min(VIDEO_PICKS, room), name_start=len(meta.get("photos", [])) + 1
        )
        names = [frame["name"] for frame in report["frames"]]
        bozze_store.add_photos(draft_id, names)
        parts = [f"{len(names)} foto prese dal video"]
        if report["dropped"]:
            parts.append(f"{len(report['dropped'])} scartate perché sfocate o doppie")
        if report["missing"]:
            parts.append(f"mancano: {report['missing']}")
        _video_state(draft_id, "done", ". ".join(parts) + ".", report["frames"], sources=[])
        shutil.rmtree(folder / VIDEO_DIR, ignore_errors=True)  # only the copies uploaded here; PC-folder videos are never touched
    except Exception as error:  # noqa: BLE001 - the reason must reach the screen, not only the log
        _video_state(draft_id, "error", str(error) or "Non sono riuscito a leggere il video.")
    finally:
        _video_running.discard(draft_id)


def _attach_videos(draft_id: str, folder: Path, add_sources: list[str] | None = None) -> dict | None:
    """Saving a video starts nothing: the piece only says there is a video waiting."""
    meta = bozze_store.get(draft_id) or {}
    sources = list((meta.get("video") or {}).get("sources", []))
    sources += [name for name in (add_sources or []) if name not in sources]
    probe = {**meta, "video": {"sources": sources}}
    count = len(_stored_videos(folder, probe))
    return _video_state(
        draft_id, "pending", f"{count} video allegat{'o' if count == 1 else 'i'}: le foto si estraggono quando vuoi.", sources=sources
    )


def _start_video_job(draft_id: str, folder: Path, videos: list[Path]) -> dict | None:
    _video_running.add(draft_id)
    updated = _video_state(draft_id, "running", "Scelgo i fotogrammi migliori dal video…")
    threading.Thread(target=_run_video_job, args=(draft_id, folder, videos), daemon=True).start()
    return updated


@app.get("/video-pc")
def pc_videos():
    """The videos in the PC folder (4K clips downloaded there): listed by name, read in place, never copied."""
    import video_frames

    VIDEO_SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    files = []
    for path in VIDEO_SOURCE_DIR.iterdir():
        if path.is_file() and path.suffix.lower() in video_frames.VIDEO_EXTENSIONS:
            info = path.stat()
            files.append({"name": path.name, "mb": round(info.st_size / (1024 * 1024)), "modified": datetime.fromtimestamp(info.st_mtime).isoformat(timespec="minutes")})
    files.sort(key=lambda item: item["modified"], reverse=True)
    return {"folder": str(VIDEO_SOURCE_DIR), "files": files[:60]}


@app.post("/bozze")
async def draft_create(
    foto: list[UploadFile] = File(default=[]),
    video: list[UploadFile] = File(default=[]),
    video_pc: list[str] = Form(default=[]),
    nota: str = Form(default=""),
):
    """Saves the photos, the videos and the note taken in the shop. No AI at saving: the piece is made later.
    Videos give their best frames as photos in the background."""
    files = [f for f in foto if f is not None and f.filename][:MAX_DRAFT_PHOTOS]
    clips = [f for f in video if f is not None and f.filename]
    linked = [name for name in video_pc if _pc_video(name)][:MAX_DRAFT_VIDEOS]
    if not files and not clips and not linked and not nota.strip():
        return JSONResponse({"error": "Serve almeno una nota, una foto o un video."}, status_code=400)
    _draft_id, folder = bozze_store.new_folder()
    names, error = await _store_draft_photos(folder, files)
    if error is not None:
        shutil.rmtree(folder, ignore_errors=True)
        return error
    saved_videos, error = await _store_draft_videos(folder, clips)
    if error is not None:
        shutil.rmtree(folder, ignore_errors=True)
        return error
    created = bozze_store.create(folder, nota, names)
    if saved_videos or linked:
        return _attach_videos(created["id"], folder, linked) or created
    return created


@app.post("/bozze/{draft_id}/video")
async def draft_add_video(draft_id: str, video: list[UploadFile] = File(...)):
    """Adds videos to a saved piece: their best frames join its photos."""
    meta = bozze_store.get(draft_id)
    folder = bozze_store.folder(draft_id)
    if not meta or not folder:
        return JSONResponse({"error": "Bozza non trovata"}, status_code=404)
    if draft_id in _video_running:
        return JSONResponse({"error": "Sto già leggendo un video di questo pezzo: aspetta che finisca."}, status_code=409)
    if len(meta["photos"]) >= MAX_DRAFT_PHOTOS:
        return JSONResponse({"error": f"Il pezzo ha già {MAX_DRAFT_PHOTOS} foto: togline qualcuna e riprova con il video."}, status_code=400)
    saved_videos, error = await _store_draft_videos(folder, [f for f in video if f.filename])
    if error is not None:
        return error
    if not saved_videos:
        return JSONResponse({"error": "Serve almeno un video."}, status_code=400)
    return _attach_videos(draft_id, folder)


@app.post("/bozze/{draft_id}/video/dal-pc")
def draft_link_pc_videos(draft_id: str, body: dict):
    """Attaches videos that are already in the PC folder (by name): no upload, no copy."""
    meta = bozze_store.get(draft_id)
    folder = bozze_store.folder(draft_id)
    if not meta or not folder:
        return JSONResponse({"error": "Bozza non trovata"}, status_code=404)
    if draft_id in _video_running:
        return JSONResponse({"error": "Sto già leggendo un video di questo pezzo: aspetta che finisca."}, status_code=409)
    names = [str(name) for name in (body.get("names") or [])]
    found = [name for name in names if _pc_video(name)]
    if not found:
        return JSONResponse({"error": f"Non trovo il video nella cartella {VIDEO_SOURCE_DIR}."}, status_code=400)
    have = len(_stored_videos(folder, meta))
    if have + len(found) > MAX_DRAFT_VIDEOS:
        return JSONResponse({"error": f"Al massimo {MAX_DRAFT_VIDEOS} video per pezzo."}, status_code=400)
    return _attach_videos(draft_id, folder, found)


@app.post("/bozze/{draft_id}/video/estrai")
def draft_extract_video(draft_id: str):
    """«Estrai le foto dal video»: only now Codex looks at the video(s) attached to the piece."""
    meta = bozze_store.get(draft_id)
    folder = bozze_store.folder(draft_id)
    if not meta or not folder:
        return JSONResponse({"error": "Bozza non trovata"}, status_code=404)
    if draft_id in _video_running:
        return JSONResponse({"error": "Sto già leggendo il video: aspetta che finisca."}, status_code=409)
    videos = _stored_videos(folder, meta)
    if not videos:
        return JSONResponse({"error": "Non c'è nessun video da leggere: caricalo di nuovo."}, status_code=400)
    return _start_video_job(draft_id, folder, videos)


@app.get("/bozze")
def draft_list():
    bozze_store.reset_stale({job_id for job_id, job in jobs.items() if job.get("status") == "running"})
    items = bozze_store.list()
    for item in items:  # a video job that died with the previous run of the Studio must not stay "running"
        if (item.get("video") or {}).get("status") == "running" and item["id"] not in _video_running:
            item = bozze_store.update(
                item["id"], video={"status": "error", "message": "La lettura del video si è interrotta (lo Studio è stato riavviato): premi di nuovo «Estrai le foto».", "frames": [], "sources": (item.get("video") or {}).get("sources", [])}
            ) or item
    items = bozze_store.list()
    for item in items:
        folder = bozze_store.folder(item["id"])
        item["progress"] = prompt_lab.progress(prompt_lab.store.read(folder) if folder else None)
    return {"items": items}


@app.get("/bozze/{draft_id}/scarica")
def draft_download_all(draft_id: str):
    """All the original photos of the piece in one zip (no re-encoding), for working with them by hand."""
    meta = bozze_store.get(draft_id)
    if not meta:
        return JSONResponse({"error": "Bozza non trovata"}, status_code=404)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for index, name in enumerate(meta["photos"], start=1):
            path = bozze_store.photo_path(draft_id, name)
            if path:
                archive.write(path, f"{index:02d}-{path.name}")
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="pezzo-{draft_id}.zip"'},
    )


@app.get("/bozze/{draft_id}/foto/{name}")
def draft_photo(draft_id: str, name: str, w: int = 0, scarica: int = 0):
    path = bozze_store.photo_path(draft_id, name)
    if not path:
        return JSONResponse({"error": "Foto non trovata"}, status_code=404)
    if scarica:
        # the original file, byte for byte, saved as a download
        return FileResponse(path, filename=path.name)
    width = max(0, min(int(w or 0), 2000))
    if width:
        thumb_dir = path.parent / bozze.THUMB_DIR
        thumb = thumb_dir / f"{width}-{path.stem}.jpg"
        if not thumb.is_file():
            try:
                thumb_dir.mkdir(exist_ok=True)
                with Image.open(path) as image:
                    image = ImageOps.exif_transpose(image)
                    image.thumbnail((width, width * 2))
                    image.convert("RGB").save(thumb, "JPEG", quality=82)
            except Exception:
                return FileResponse(path)
        return FileResponse(thumb, headers={"Cache-Control": "private, max-age=3600"})
    return FileResponse(path)


@app.post("/bozze/{draft_id}/foto")
async def draft_add_photos(draft_id: str, foto: list[UploadFile] = File(...)):
    meta = bozze_store.get(draft_id)
    folder = bozze_store.folder(draft_id)
    if not meta or not folder:
        return JSONResponse({"error": "Bozza non trovata"}, status_code=404)
    room = MAX_DRAFT_PHOTOS - len(meta["photos"])
    if room <= 0:
        return JSONResponse({"error": f"Al massimo {MAX_DRAFT_PHOTOS} foto per pezzo."}, status_code=400)
    names, error = await _store_draft_photos(folder, [f for f in foto if f.filename][:room], start=len(meta["photos"]) + 1)
    if error is not None:
        return error
    return bozze_store.add_photos(draft_id, names)


@app.put("/bozze/{draft_id}")
def draft_update(draft_id: str, body: dict):
    updated = bozze_store.update(
        draft_id,
        note=body.get("note"),
        main=body.get("main"),
        detail=body.get("detail"),
    )
    if not updated:
        return JSONResponse({"error": "Bozza non trovata"}, status_code=404)
    return updated


@app.delete("/bozze/{draft_id}/foto/{name}")
def draft_remove_photo(draft_id: str, name: str):
    updated = bozze_store.remove_photo(draft_id, name)
    if not updated:
        return JSONResponse({"error": "Foto non trovata"}, status_code=404)
    return updated


@app.delete("/bozze/{draft_id}")
def draft_delete(draft_id: str):
    if not bozze_store.delete(draft_id):
        return JSONResponse({"error": "Bozza non trovata"}, status_code=404)
    return {"deleted": draft_id}


@app.post("/bozze/{draft_id}/crea")
async def draft_make_piece(draft_id: str, body: dict | None = None):
    """Starts the Scheda pezzo from a saved draft: main photo, optional detail photo, the note as brief."""
    meta = bozze_store.get(draft_id)
    if not meta:
        return JSONResponse({"error": "Bozza non trovata"}, status_code=404)
    if meta["status"] == bozze.STATUS_RUNNING:
        return JSONResponse({"error": "La scheda di questo pezzo è già in preparazione."}, status_code=409)
    if not os.environ.get("OPENROUTER_API_KEY", "").strip():
        return JSONResponse({"error": "OPENROUTER_API_KEY non configurata nel backend locale."}, status_code=400)

    body = body or {}
    main_name = meta.get("main") or (meta["photos"][0] if meta["photos"] else "")
    main_path = bozze_store.photo_path(draft_id, main_name)
    if not main_path:
        return JSONResponse({"error": "La foto principale non c'è più."}, status_code=400)
    detail_path = bozze_store.photo_path(draft_id, meta.get("detail") or "") if meta.get("detail") else None
    if detail_path and detail_path == main_path:
        detail_path = None

    text_model = str(body.get("text_model") or "").strip() or DEFAULT_OPENROUTER_TEXT_MODEL
    image_model = str(body.get("image_model") or "").strip() or DEFAULT_OPENROUTER_IMAGE_MODEL
    # The mission copies its photos into input/ like any other: the draft keeps its own.
    job_id = str(uuid.uuid4())[:8]
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    copied_main = INPUT_DIR / f"{stamp}_{job_id}{main_path.suffix.lower()}"
    shutil.copyfile(main_path, copied_main)
    copied_detail: Path | None = None
    if detail_path:
        copied_detail = INPUT_DIR / f"{stamp}_{job_id}_dettaglio{detail_path.suffix.lower()}"
        shutil.copyfile(detail_path, copied_detail)

    bozze_store.update(draft_id, status=bozze.STATUS_RUNNING, job_id=job_id, error="", run_id="")
    _launch_job(job_id, copied_main, meta.get("note", ""), image_model, text_model, copied_detail, None, draft_id=draft_id)
    return {"job_id": job_id}


# ---------------------------------------------------------------------------------------------------------------
# Laboratorio dei prompt: analisi con prompt visibili, foto fatte a mano su Higgsfield, voto, libreria che impara.
# ---------------------------------------------------------------------------------------------------------------
import fucina_codex  # noqa: E402
import prompt_lab  # noqa: E402


def _lab_generation(lab: dict | None) -> dict:
    """Can this piece's photos be made here on Higgsfield? Via Codex + the Higgsfield MCP, on the subscription's credits."""
    import lab_generate

    target = (lab or {}).get("target_model", "")
    return {
        "configured": lab_generate.status()["codex"] and lab_generate.status()["mcp"],
        "available": bool(lab_generate.model_id_for(target)),
        "model": target,
    }


def _lab_public(draft_id: str, lab: dict | None) -> dict:
    return {
        "draft_id": draft_id,
        "lab": lab,
        "progress": prompt_lab.progress(lab),
        "library": prompt_lab.library_summary(),
        "generation": _lab_generation(lab),
    }


def _video_frames(video: Path, out_dir: Path, count: int = 3) -> list[Path]:
    """A few frames of the clip (start, middle, end) so Codex can judge a video as images."""
    import reel_studio

    length = reel_studio.probe_duration(video) or 1.0
    frames: list[Path] = []
    for index in range(count):
        target = out_dir / f"fotogramma-{index + 1}.jpg"
        reel_studio._frame_at(video, max(0.0, length * (index + 0.5) / count - 0.05), target)
        if target.is_file():
            frames.append(target)
    if not frames:
        raise fucina_codex.CodexError("Non riesco a leggere il video.")
    return frames


def _lab_engine(body: dict) -> tuple[str, str] | JSONResponse:
    """Who writes the prompts: the local Codex (default, the owner's plan, Terra) or OpenRouter (pay per token)."""
    wanted = str(body.get("engine") or "").strip().lower()
    if wanted != "openrouter" and fucina_codex.executable():
        model = str(body.get("codex_model") or "").strip() or fucina_codex.DEFAULT_MODEL
        return "", f"codex:{model}"
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return JSONResponse(
            {"error": "Codex non è installato e OPENROUTER_API_KEY non è configurata: non c'è nessun motore per scrivere i prompt."},
            status_code=400,
        )
    return api_key, str(body.get("text_model") or "").strip() or DEFAULT_OPENROUTER_TEXT_MODEL


MAX_LAB_PHOTOS = 4


def _lab_photos(meta: dict, draft_id: str, main_path: Path) -> list[Path]:
    """The photos Codex looks at: the main one, then the detail one, then the others (up to four)."""
    ordered = [meta.get("main"), meta.get("detail"), *meta.get("photos", [])]
    found: list[Path] = []
    for name in ordered:
        path = bozze_store.photo_path(draft_id, name) if name else None
        if path and path not in found:
            found.append(path)
    if main_path in found:
        found.remove(main_path)
    return ([main_path] + found)[:MAX_LAB_PHOTOS]


def _lab_folder(draft_id: str):
    return bozze_store.folder(draft_id)


@app.get("/bozze/{draft_id}/prompt")
def lab_get(draft_id: str):
    folder = _lab_folder(draft_id)
    if not folder:
        return JSONResponse({"error": "Bozza non trovata"}, status_code=404)
    return _lab_public(draft_id, prompt_lab.store.read(folder))


@app.post("/bozze/{draft_id}/prompt")
async def lab_analyze(draft_id: str, body: dict | None = None):
    """Analyses the piece and writes the prompts for the photos. No image is generated: the prompts are shown."""
    meta = bozze_store.get(draft_id)
    folder = _lab_folder(draft_id)
    if not meta or not folder:
        return JSONResponse({"error": "Bozza non trovata"}, status_code=404)
    main_name = meta.get("main") or (meta["photos"][0] if meta["photos"] else "")
    main_path = bozze_store.photo_path(draft_id, main_name)
    if not main_path:
        return JSONResponse({"error": "La foto principale non c'è più."}, status_code=400)
    photos = _lab_photos(meta, draft_id, main_path)

    body = body or {}
    engine = _lab_engine(body)
    if isinstance(engine, JSONResponse):
        return engine
    api_key, text_model = engine
    requested = str(body.get("category") or "").strip().lower()
    note = meta.get("note", "")
    target = str(body.get("model") or "").strip()
    if target not in prompt_lab.MODELS:
        target = "Seedream"
    # «@MODELLA» (default): the woman is a slot Matteo fills by hand; "" = the AI describes a woman
    woman_token = prompt_lab.WOMAN_TOKEN if str(body.get("woman", "token")) != "invented" else ""

    def work() -> dict:
        import casting
        import main as studio_main

        brief = note
        if len(photos) > 1:
            brief = (
                f"{note}\nFOTO ALLEGATE: {len(photos)} foto dello stesso pezzo. La prima è la principale; le altre mostrano "
                "dettaglio, retro o altri lati. Guardale tutte: ciò che si vede in una foto vale per il pezzo."
            ).strip()
        look = photos if len(photos) > 1 else main_path
        analisi = studio_main.agent_analisi(text_model, api_key, look, brief)
        chosen = categorie.valid_subtype(body.get("subtype"))
        wanted = requested if requested in prompt_lab.CATEGORIES or not chosen else categorie.SUBTYPES[chosen]["category"]
        category = wanted if wanted in prompt_lab.CATEGORIES else categorie.category_from(analisi, brief=note)
        if category not in prompt_lab.CATEGORIES:
            category = categorie.recipe_category(category) if category in ("gioielli", "bijoux") else "bijoux"
        subtype = chosen or categorie.subtype_for(category, categorie.exact_category_line(analisi), note, analisi)
        cut = categorie.valid_cut(body.get("cut")) or (
            categorie.garment_cut(categorie.exact_category_line(analisi), note, analisi) if subtype == "capo" else ""
        )
        plan = studio_main.agent_scheda_plan(text_model, api_key, look, analisi, brief, category, target, subtype, cut)
        woman = plan.get("woman") or casting.fallback_woman()
        never = casting.never_line()
        shots = ["clean"] + categorie.AI_SHOTS.get(category, ["worn"])
        finals = {
            key: studio_main.controlled_site_prompt(plan["site_prompts"][key], key, woman, never, woman_token)
            for key in shots
            if key in plan.get("site_prompts", {})
        }
        return prompt_lab.store.save_analysis(folder, category, analisi, plan, finals, target, woman_token, subtype, cut)

    try:
        lab = await asyncio.to_thread(work)
    except Exception as error:
        return JSONResponse({"error": f"Analisi non riuscita: {error}"}, status_code=502)
    return _lab_public(draft_id, lab)


@app.put("/bozze/{draft_id}/prompt/{shot}")
def lab_edit_prompt(draft_id: str, shot: str, body: dict):
    folder = _lab_folder(draft_id)
    lab = prompt_lab.store.edit_prompt(folder, shot, str(body.get("text", ""))) if folder else None
    if not lab:
        return JSONResponse({"error": "Prompt non trovato"}, status_code=404)
    return _lab_public(draft_id, lab)


@app.post("/bozze/{draft_id}/prove")
def lab_add_attempt(draft_id: str, body: dict):
    """«Fatta su Higgsfield»: the prompt as it is now is frozen in a new attempt."""
    folder = _lab_folder(draft_id)
    if folder and body.get("external"):
        # a photo made outside the Studio's prompt: rated like the others, the prompt used is optional
        meta = bozze_store.get(draft_id) or {}
        category = str(body.get("category") or "").strip().lower()
        if category not in prompt_lab.CATEGORIES:
            category = categorie.category_from("", brief=meta.get("note", ""))
        if category not in prompt_lab.CATEGORIES:
            category = "bijoux"
        lab = prompt_lab.store.add_external(
            folder, str(body.get("shot", "")), str(body.get("model", "")), str(body.get("prompt", "")), category
        )
    else:
        lab = prompt_lab.store.add_attempt(folder, str(body.get("shot", "")), str(body.get("model", ""))) if folder else None
    if not lab:
        return JSONResponse({"error": "Prompt non trovato"}, status_code=404)
    return _lab_public(draft_id, lab)


MAX_LAB_VIDEO_BYTES = 300 * 1024 * 1024


async def _save_lab_video(upload: UploadFile, stem: str, directory: Path) -> Path | JSONResponse:
    path = directory / f"{stem}{Path(upload.filename or '').suffix.lower()}"
    total = 0
    try:
        with path.open("wb") as out_file:
            while True:
                chunk = await upload.read(READ_CHUNK_SIZE)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_LAB_VIDEO_BYTES:
                    out_file.close()
                    path.unlink(missing_ok=True)
                    return JSONResponse({"error": "Video troppo grande (massimo 300 MB)."}, status_code=413)
                out_file.write(chunk)
    finally:
        await upload.close()
    return path


@app.post("/bozze/{draft_id}/scene")
async def lab_scenes(draft_id: str, body: dict):
    """Clothing, step two: from the photo of the garment worn by the woman, the prompts of the Seedance 2.5 scenes."""
    folder = _lab_folder(draft_id)
    meta = bozze_store.get(draft_id)
    lab = prompt_lab.store.read(folder) if folder else None
    if not folder or not meta or not lab:
        return JSONResponse({"error": "Prima prepara i prompt delle foto."}, status_code=404)
    attempt = prompt_lab.store.get_attempt(folder, str(body.get("attempt_id", "")))
    result = folder / prompt_lab.RESULTS_DIR / attempt["result"] if attempt and attempt.get("result") else None
    if not attempt or not result or not result.is_file() or result.suffix.lower() in prompt_lab.VIDEO_EXTENSIONS:
        return JSONResponse({"error": "Scegli una foto indossata già caricata."}, status_code=400)
    engine = _lab_engine(body)
    if isinstance(engine, JSONResponse):
        return engine
    api_key, text_model = engine

    def work() -> dict:
        import main as studio_main

        video_model = str(body.get("video_model") or "").strip()
        video_model = video_model if video_model in prompt_lab.VIDEO_MODELS else prompt_lab.VIDEO_MODEL
        typed = {**lab, "scenes_model": video_model}
        prompt = prompt_lab.scenes_prompt(typed, meta.get("note", ""), prompt_lab.hints(lab.get("category", ""), video_model))
        raw = studio_main.generate_text_with_openrouter(api_key, text_model, prompt, image_path=result, max_tokens=1500)
        parsed = studio_main.extract_json_object(raw)
        scenes = parsed.get("scene") if isinstance(parsed.get("scene"), dict) else {}
        finals = {
            key: f"{str(scenes[key]).strip()}\n{prompt_lab.SCENE_TAIL}" for key in prompt_lab.SCENES if str(scenes.get(key, "")).strip()
        }
        if not finals:
            raise ValueError("L'AI non ha scritto le scene.")
        return prompt_lab.store.save_scenes(folder, attempt["id"], finals, str(parsed.get("idea", "")).strip(), video_model)

    try:
        lab = await asyncio.to_thread(work)
    except Exception as error:
        return JSONResponse({"error": f"Scene non riuscite: {error}"}, status_code=502)
    return _lab_public(draft_id, lab)


@app.post("/bozze/{draft_id}/prove/{attempt_id}/risultato")
async def lab_attempt_result(draft_id: str, attempt_id: str, foto: UploadFile = File(...)):
    folder = _lab_folder(draft_id)
    if not folder or not prompt_lab.store.get_attempt(folder, attempt_id):
        return JSONResponse({"error": "Prova non trovata"}, status_code=404)
    results = folder / prompt_lab.RESULTS_DIR
    results.mkdir(exist_ok=True)
    stem = f"{attempt_id}-{uuid.uuid4().hex[:4]}"
    if Path(foto.filename or "").suffix.lower() in prompt_lab.VIDEO_EXTENSIONS and attempt_id:
        saved = await _save_lab_video(foto, stem, results)
    else:
        saved = await _save_mission_photo(foto, stem, directory=results)
    if isinstance(saved, JSONResponse):
        return saved
    return _lab_public(draft_id, prompt_lab.store.set_result(folder, attempt_id, saved.name))


@app.post("/bozze/{draft_id}/prove/genera")
async def lab_generate_photo(draft_id: str, body: dict):
    """«Genera qui»: the photo of the prompt is made on Higgsfield (MCP via Codex, subscription credits) and saved as the attempt's result."""
    import lab_generate

    meta = bozze_store.get(draft_id)
    folder = _lab_folder(draft_id)
    lab = prompt_lab.store.read(folder) if folder else None
    shot = str(body.get("shot", ""))
    prompt = (lab or {}).get("prompts", {}).get(shot)
    if not meta or not folder or not lab or not prompt:
        return JSONResponse({"error": "Prima prepara il prompt di questa foto."}, status_code=404)
    target = lab.get("target_model", "")
    chosen_id = str(body.get("model_id") or "").strip()
    if chosen_id:  # a model picked on purpose for this photo (Nano Banana Pro, Soul...), not the one of the prompt
        if chosen_id not in lab_generate.ALLOWED_IDS:
            return JSONResponse({"error": "Questo modello non si può usare da qui."}, status_code=400)
        target = lab_generate.ALLOWED_IDS[chosen_id]
    if not lab_generate.model_id_for(target) and not chosen_id:
        return JSONResponse(
            {"error": f"Con {target or 'questo modello'} la foto non si può creare qui: scegli Seedream, Nano Banana o GPT Image e rifai il prompt."},
            status_code=400,
        )
    main_name = meta.get("main") or (meta["photos"][0] if meta["photos"] else "")
    main_path = bozze_store.photo_path(draft_id, main_name)
    if not main_path:
        return JSONResponse({"error": "La foto principale non c'è più."}, status_code=400)
    products = _lab_photos(meta, draft_id, main_path)
    import casting

    faces = casting.testimonial_photos()
    lock_key = f"{draft_id}:{shot}"
    if not lab_generate.claim(lock_key):
        return JSONResponse({"error": "Questa foto si sta già creando: aspetta che finisca."}, status_code=409)
    results = folder / prompt_lab.RESULTS_DIR
    stem = f"gen-{uuid.uuid4().hex[:8]}"

    def work():
        return lab_generate.generate(
            prompt["text"], shot, lab.get("woman_token", ""), target, faces, products, results, stem, chosen_id
        )

    try:
        saved, info = await asyncio.to_thread(work)
    except lab_generate.GenerateError as error:
        return JSONResponse({"error": str(error)}, status_code=502)
    except Exception as error:  # noqa: BLE001 - whatever goes wrong must reach the user, not a blank 500
        return JSONResponse({"error": f"Generazione non riuscita: {error}"}, status_code=502)
    finally:
        lab_generate.release(lock_key)
    updated = prompt_lab.store.add_attempt(folder, shot, target)
    if not updated:
        saved.unlink(missing_ok=True)
        return JSONResponse({"error": "Prompt non trovato"}, status_code=404)
    new_id = updated["attempts"][-1]["id"]
    updated = prompt_lab.store.set_result(folder, new_id, saved.name)
    payload = _lab_public(draft_id, updated)
    payload["generated"] = {"attempt_id": new_id, **info}
    return payload


SITE_SHOTS = {"clean": 1, "worn": 2, "worn_2": 4}  # same numbering as main.SITE_IMAGE_SPECS


@app.post("/bozze/{draft_id}/prove/{attempt_id}/sito")
def lab_attempt_to_site(draft_id: str, attempt_id: str):
    """«Vai al sito»: the owner's OK (the rating does not matter). The photo becomes a site photo of the piece (4:5),
    on the piece's run (created here if the draft has none), ready for the usual «invia al sito» of the piece page."""
    import channels
    import main as studio_main

    meta = bozze_store.get(draft_id)
    folder = _lab_folder(draft_id)
    lab = prompt_lab.store.read(folder) if folder else None
    attempt = prompt_lab.store.get_attempt(folder, attempt_id) if folder else None
    if not meta or not lab or not attempt or not attempt.get("result"):
        return JSONResponse({"error": "Prova non trovata"}, status_code=404)
    number = SITE_SHOTS.get(attempt.get("shot", ""))
    path = folder / prompt_lab.RESULTS_DIR / attempt["result"]
    if not number or path.suffix.lower() in prompt_lab.VIDEO_EXTENSIONS or not path.is_file():
        return JSONResponse({"error": "Al sito vanno le foto (catalogo o indossata), non i video."}, status_code=400)

    run_id = str(meta.get("run_id") or "")
    found = _find_manifest_by_run_id(run_id) if run_id else None
    if found:
        manifest_path, manifest = found
    else:
        run_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        run_dir = OUTPUT_DIR / f"{run_id}_{draft_id}"
        run_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = run_dir / "run_manifest.json"
        main_name = meta.get("main") or (meta["photos"][0] if meta["photos"] else "")
        manifest = {
            "run_id": run_id,
            "created_at": datetime.now().isoformat(),
            "source_photo": str(bozze_store.photo_path(draft_id, main_name) or ""),
            "brief": meta.get("note", ""),
            "output_dir": str(run_dir),
            "status": "done",
            "results": {
                "kind": "scheda_pezzo",
                "piece_code": studio_main.piece_code(run_id),
                "category": lab.get("category") or "bijoux",
                "analisi": f"# Scheda Prodotto\n\n{lab.get('analisi', '')}",
                "source": "fucina",
            },
        }
    run_dir = manifest_path.parent
    name = studio_main.SITE_IMAGE_SPECS[attempt["shot"]][1]
    final_dir = run_dir / "07_SHOWCASE"
    final_dir.mkdir(parents=True, exist_ok=True)
    channels.export_for_channel(path, "sito", final_dir / name)
    results = manifest.setdefault("results", {})
    results[f"image_site_{number}"] = f"{run_dir.name}/07_SHOWCASE/{name}"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    bozze_store.update(draft_id, status=bozze.STATUS_DONE, run_id=run_id, error="")
    updated = prompt_lab.store.mark_site(folder, attempt_id, run_id, name)
    return {**_lab_public(draft_id, updated), "run_id": run_id}


@app.get("/fucina/regole")
def learned_rules():
    items = [i for i in prompt_lab.library_items() if i.get("rating", 0) > 0]
    return {"rules": prompt_lab.rules_all(), "rated": len(items), "min_rated": prompt_lab.MIN_RATED_TO_LEARN}


@app.post("/fucina/regole/proponi")
async def propose_rules(body: dict | None = None):
    """«Impara»: the AI reads the owner's ratings and proposes rules; nothing counts until he approves."""
    import main as studio_main

    request = prompt_lab.learn_prompt()
    if not request:
        return JSONResponse({"error": f"Servono almeno {prompt_lab.MIN_RATED_TO_LEARN} foto votate per imparare qualcosa."}, status_code=400)
    engine = _lab_engine(body or {})
    if isinstance(engine, JSONResponse):
        return engine
    api_key, text_model = engine

    def work() -> list[dict]:
        raw = studio_main.generate_text_with_openrouter(api_key, text_model, request, max_tokens=1500)
        parsed = studio_main.extract_json_object(raw) or {}
        items = parsed.get("regole") if isinstance(parsed.get("regole"), list) else []
        return [i for i in items if isinstance(i, dict)]

    try:
        proposals = await asyncio.to_thread(work)
    except Exception as error:
        return JSONResponse({"error": f"Non sono riuscito a leggere i voti: {error}"}, status_code=502)
    added = prompt_lab.add_proposals(proposals)
    return {"new": added, "rules": prompt_lab.rules_all()}


@app.put("/fucina/regole/{rule_id}")
def update_learned_rule(rule_id: str, body: dict):
    rule = prompt_lab.update_rule(rule_id, str(body.get("status") or ""), str(body.get("text") or ""))
    if not rule:
        return JSONResponse({"error": "Regola non trovata"}, status_code=404)
    return {"rule": rule, "rules": prompt_lab.rules_all()}


@app.delete("/fucina/regole/{rule_id}")
def delete_learned_rule(rule_id: str):
    if not prompt_lab.delete_rule(rule_id):
        return JSONResponse({"error": "Regola non trovata"}, status_code=404)
    return {"rules": prompt_lab.rules_all()}


@app.get("/canali")
def channel_formats():
    import channels

    return {"channels": channels.channel_list()}


@app.get("/bozze/{draft_id}/prove/{attempt_id}/canale/{channel}")
def lab_attempt_for_channel(draft_id: str, attempt_id: str, channel: str):
    """The approved photo in the format of a channel (Google Business, Tripadvisor, Instagram...)."""
    import channels

    folder = _lab_folder(draft_id)
    attempt = prompt_lab.store.get_attempt(folder, attempt_id) if folder else None
    if channel not in channels.CHANNELS:
        return JSONResponse({"error": "Canale non riconosciuto"}, status_code=404)
    if not attempt or not attempt.get("result"):
        return JSONResponse({"error": "Risultato non trovato"}, status_code=404)
    path = folder / prompt_lab.RESULTS_DIR / attempt["result"]
    if not path.is_file() or path.suffix.lower() in prompt_lab.VIDEO_EXTENSIONS:
        return JSONResponse({"error": "Serve una foto, non un video."}, status_code=400)
    with tempfile.TemporaryDirectory(prefix="canale-") as tmp:
        out = channels.export_for_channel(path, channel, Path(tmp) / f"{channel}.jpg")
        data = out.read_bytes()
    return StreamingResponse(
        io.BytesIO(data), media_type="image/jpeg", headers={"Content-Disposition": f'attachment; filename="monili-{channel}.jpg"'}
    )


@app.get("/bozze/{draft_id}/prove/{attempt_id}/risultato")
def lab_attempt_result_get(draft_id: str, attempt_id: str, w: int = 0):
    folder = _lab_folder(draft_id)
    attempt = prompt_lab.store.get_attempt(folder, attempt_id) if folder else None
    if not attempt or not attempt.get("result"):
        return JSONResponse({"error": "Risultato non trovato"}, status_code=404)
    path = folder / prompt_lab.RESULTS_DIR / attempt["result"]
    if not path.is_file():
        return JSONResponse({"error": "Risultato non trovato"}, status_code=404)
    if path.suffix.lower() in prompt_lab.VIDEO_EXTENSIONS:
        return FileResponse(path)
    width = max(0, min(int(w or 0), 2000))
    if width:
        try:
            with Image.open(path) as image:
                image = ImageOps.exif_transpose(image)
                image.thumbnail((width, width * 2))
                buffer = io.BytesIO()
                image.convert("RGB").save(buffer, "JPEG", quality=84)
            return StreamingResponse(io.BytesIO(buffer.getvalue()), media_type="image/jpeg")
        except Exception:
            pass
    return FileResponse(path)


@app.put("/bozze/{draft_id}/prove/{attempt_id}")
def lab_rate(draft_id: str, attempt_id: str, body: dict):
    folder = _lab_folder(draft_id)
    try:
        rating = int(body.get("rating", 0))
    except (TypeError, ValueError):
        rating = 0
    lab = prompt_lab.store.rate(folder, attempt_id, rating, str(body.get("note", "")), draft_id) if folder else None
    if not lab:
        return JSONResponse({"error": "Prova non trovata"}, status_code=404)
    return _lab_public(draft_id, lab)


@app.get("/fucina/codex")
def lab_codex_models():
    return fucina_codex.available_models()


@app.post("/bozze/{draft_id}/prove/{attempt_id}/valuta")
async def lab_critique(draft_id: str, attempt_id: str, body: dict | None = None):
    """Codex looks at the real photo and the result side by side and fills the checklist. The score stays Matteo's."""
    folder = _lab_folder(draft_id)
    meta = bozze_store.get(draft_id)
    lab = prompt_lab.store.read(folder) if folder else None
    attempt = prompt_lab.store.get_attempt(folder, attempt_id) if folder else None
    if not folder or not meta or not lab or not attempt:
        return JSONResponse({"error": "Prova non trovata"}, status_code=404)
    result = folder / prompt_lab.RESULTS_DIR / attempt["result"] if attempt.get("result") else None
    if not result or not result.is_file():
        return JSONResponse({"error": "Carica prima il risultato."}, status_code=400)
    main_name = meta.get("main") or (meta["photos"][0] if meta["photos"] else "")
    main_path = bozze_store.photo_path(draft_id, main_name)
    if not main_path:
        return JSONResponse({"error": "La foto principale non c'è più."}, status_code=400)
    model = str((body or {}).get("model") or "").strip()

    def work() -> dict:
        import main as studio_main

        with tempfile.TemporaryDirectory(prefix="fucina-frames-") as frames_dir:
            images = [main_path]
            if result.suffix.lower() in prompt_lab.VIDEO_EXTENSIONS:
                images += _video_frames(result, Path(frames_dir))
            else:
                images.append(result)
            is_video = len(images) > 2 or result.suffix.lower() in prompt_lab.VIDEO_EXTENSIONS
            typed = {**lab, "subtype": lab.get("subtype") or categorie.subtype_for(
                lab.get("category", ""), categorie.exact_category_line(lab.get("analisi", "")), meta.get("note", ""),
                lab.get("analisi", ""),
            )}
            text = fucina_codex.run(prompt_lab.critique_prompt(typed, attempt, is_video), images, model)
        parsed = studio_main.extract_json_object(text)
        if not parsed:
            raise fucina_codex.CodexError("La risposta di Codex non era leggibile.")
        return prompt_lab.normalize_critique(
            parsed,
            model or fucina_codex.available_models()["default"],
            prompt_lab.checklist_for(lab.get("category", ""), attempt.get("shot", "")),
            attempt.get("prompt", ""),
        )

    try:
        critique = await asyncio.to_thread(work)
    except fucina_codex.CodexError as error:
        return JSONResponse({"error": str(error)}, status_code=502)
    except Exception as error:
        return JSONResponse({"error": f"Valutazione non riuscita: {error}"}, status_code=502)
    return _lab_public(draft_id, prompt_lab.store.set_critique(folder, attempt_id, critique))


@app.delete("/bozze/{draft_id}/prove/{attempt_id}")
def lab_delete_attempt(draft_id: str, attempt_id: str):
    folder = _lab_folder(draft_id)
    lab = prompt_lab.store.delete_attempt(folder, attempt_id) if folder else None
    if not lab:
        return JSONResponse({"error": "Prova non trovata"}, status_code=404)
    return _lab_public(draft_id, lab)


@app.get("/mission/{job_id}/stream")
async def stream_mission(job_id: str):
    """SSE stream: invia aggiornamenti di stato al frontend."""
    if job_id not in jobs:
        return JSONResponse({"error": "Job non trovato"}, status_code=404)

    async def event_generator():
        last_log_idx = 0
        while True:
            job = jobs.get(job_id, {})
            new_logs = job.get("logs", [])[last_log_idx:]
            for log in new_logs:
                yield f"data: {json.dumps({'type': 'log', 'msg': log})}\n\n"
            last_log_idx += len(new_logs)

            status = job.get("status", "running")
            if status in ("done", "error"):
                yield f"data: {json.dumps({'type': 'status', 'status': status})}\n\n"
                break

            await asyncio.sleep(0.5)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.get("/mission/{job_id}/status")
def get_status(job_id: str):
    job = jobs.get(job_id)
    if not job:
        return JSONResponse({"error": "Job non trovato"}, status_code=404)
    return {
        "status": job["status"],
        "logs": job["logs"],
        "results": job.get("results"),
    }


@app.get("/missions/history")
def missions_history(limit: int = DEFAULT_HISTORY_LIMIT):
    return {"items": _collect_history(limit=limit)}


@app.get("/ops/jobs")
def active_jobs():
    items = []
    for job in jobs.values():
        logs = job.get("logs", [])
        items.append(
            {
                "id": job.get("id"),
                "status": job.get("status"),
                "image_model": job.get("image_model"),
                "text_model": job.get("text_model"),
                "started_at": job.get("started_at"),
                "last_update": job.get("last_update"),
                "completed_at": job.get("completed_at"),
                "run_id": job.get("run_id"),
                "output_dir": job.get("output_dir"),
                "log_tail": logs[-12:] if isinstance(logs, list) else [],
            }
        )
    return {"items": items}


def _showcase_state(run_id: str) -> str:
    """none | draft | published: quello che lo Studio ha davvero mandato al sito per questo pezzo."""
    try:
        audit = json.loads((SHOWCASE_DRAFTS_DIR / f"showcase-{run_id}.json").read_text(encoding="utf-8"))
    except Exception:
        return "none"
    if not isinstance(audit, dict) or not audit.get("sent_at"):
        return "none"
    return "published" if audit.get("published") else "draft"


_PALETTE_CACHE: dict[tuple[str, float], list[str]] = {}


def _photo_palette(path: Path, count: int = 4) -> list[str]:
    """I colori più vivi della foto del pezzo: servono alle tessere di mosaico."""
    try:
        key = (str(path), path.stat().st_mtime)
    except OSError:
        return []
    if key in _PALETTE_CACHE:
        return _PALETTE_CACHE[key]
    colors: list[str] = []
    try:
        with Image.open(path) as image:
            small = ImageOps.exif_transpose(image).convert("RGB")
            small.thumbnail((96, 96))
            quantized = small.quantize(colors=10, method=Image.Quantize.MEDIANCUT)
            palette = quantized.getpalette() or []
            counts = sorted(quantized.getcolors() or [], reverse=True)
            vivid, muted = [], []
            for freq, index in counts:
                r, g, b = palette[index * 3 : index * 3 + 3]
                high, low = max(r, g, b), min(r, g, b)
                saturation = (high - low) / high if high else 0
                if high < 50:
                    continue
                score = saturation * 0.7 + min(freq / 400, 0.3)
                # Via fondo avorio e grigi: restano i colori del pezzo (se non c'è altro, anche i più tenui).
                (muted if saturation < 0.18 else vivid).append((score, (r, g, b)))
            for _, (r, g, b) in sorted(vivid, reverse=True) + sorted(muted, reverse=True):
                taken = [tuple(int(h[i : i + 2], 16) for i in (1, 3, 5)) for h in colors]
                if all(sum(abs(a - c) for a, c in zip((r, g, b), other)) > 60 for other in taken):
                    colors.append(f"#{r:02x}{g:02x}{b:02x}")
                if len(colors) == count:
                    break
    except Exception:
        colors = []
    _PALETTE_CACHE[key] = colors
    return colors


def _piece_cover(results: dict) -> str:
    sites = [str(value).strip() for key, value in sorted(results.items()) if key.startswith("image_site_") and value]
    real = [src for src in sites if REAL_PHOTO_NAME in src]
    for value in real + sites + [str(results.get("image_feed") or "").strip()]:
        if value:
            return value
    return ""


def _reels_by_piece() -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = {}
    for reel in reel_studio.list_reels(200):
        if reel.get("scheda_run_id"):
            grouped.setdefault(reel["scheda_run_id"], []).append(reel)
    return grouped


def _piece_summary(item: dict, reels_by_piece: dict[str, list[dict]]) -> dict:
    run_id = item["run_id"]
    payload = _find_mission_payload(run_id) or {}
    results = payload.get("results") if isinstance(payload.get("results"), dict) else {}
    cover = _piece_cover(results)
    cover_path = _resolve_output_relative_path(cover) if cover else None
    reels = reels_by_piece.get(run_id, [])
    if any(r.get("status") == "done" for r in reels):
        reel_state = "done"
    elif reels:
        reel_state = "working"
    else:
        reel_state = "none"
    return {
        "run_id": run_id,
        "title": item.get("title") or item.get("brief") or "",
        "created_at": item.get("created_at", ""),
        "cover": cover,
        "palette": _photo_palette(cover_path) if cover_path and cover_path.is_file() else [],
        "steps": {
            "scheda": True,
            "sito": _showcase_state(run_id),
            "reel": reel_state,
            "instagram": "none",
        },
        "reels": [{"id": r["id"], "status": r.get("status"), "title": r.get("title")} for r in reels],
    }


def _collect_pieces(limit: int = 60) -> list[dict]:
    grouped = _reels_by_piece()
    return [_piece_summary(item, grouped) for item in _collect_history(limit)]


@app.get("/auth/status")
def auth_status(request: Request):
    return {
        "configured": studio_auth.is_configured(),
        "logged_in": not studio_auth.REQUIRED
        or studio_auth.session_valid(request.cookies.get(studio_auth.COOKIE_NAME)),
        # The PIN is chosen from the PC itself, never from another device.
        "can_setup": studio_auth.is_local(request),
    }


@app.post("/auth/setup")
def auth_setup(request: Request, body: dict | None = None):
    if studio_auth.is_configured():
        return JSONResponse({"error": "Il PIN c'è già."}, status_code=409)
    if not studio_auth.is_local(request):
        return JSONResponse({"error": "Il PIN si sceglie dal PC dove gira lo Studio."}, status_code=403)
    pin = str((body or {}).get("pin", "")).strip()
    if not studio_auth.valid_pin_format(pin):
        return JSONResponse(
            {"error": f"Il PIN deve avere da {studio_auth.PIN_MIN_LENGTH} a {studio_auth.PIN_MAX_LENGTH} cifre."},
            status_code=400,
        )
    studio_auth.set_pin(pin)
    response = JSONResponse({"ok": True})
    studio_auth.set_cookie(response, request)
    return response


@app.post("/auth/login")
def auth_login(request: Request, body: dict | None = None):
    if not studio_auth.is_configured():
        return JSONResponse({"error": "Il PIN non è ancora stato scelto: fallo dal PC."}, status_code=409)
    address = request.client.host if request.client else "unknown"
    wait = studio_auth.lockout_seconds(address)
    if wait:
        return JSONResponse(
            {"error": f"Troppi tentativi sbagliati: riprova tra {wait // 60 + 1} minuti."},
            status_code=429,
            headers={"Retry-After": str(wait)},
        )
    pin = str((body or {}).get("pin", "")).strip()
    if not studio_auth.verify_pin(pin):
        studio_auth.record_failure(address)
        return JSONResponse({"error": "PIN sbagliato."}, status_code=401)
    studio_auth.clear_failures(address)
    response = JSONResponse({"ok": True})
    studio_auth.set_cookie(response, request)
    return response


@app.post("/auth/logout")
def auth_logout():
    response = JSONResponse({"ok": True})
    response.delete_cookie(studio_auth.COOKIE_NAME, path="/")
    return response


@app.get("/pieces")
def pieces_list(limit: int = 60):
    return {"items": _collect_pieces(max(1, min(limit, 100)))}


@app.get("/pieces/{run_id}")
def piece_get(run_id: str):
    item = next((row for row in _collect_history(100) if row["run_id"] == run_id.strip()), None)
    if not item:
        return JSONResponse({"error": "Pezzo non trovato"}, status_code=404)
    return _piece_summary(item, _reels_by_piece())


TRASH_DIR = STORAGE_ROOT / "cestino"


@app.delete("/pieces/{run_id}")
def piece_delete(run_id: str):
    """Moves the piece's output folder to the Studio trash (not a hard delete:
    a wrong tap can be undone by moving the folder back into output/). The
    site and any Reel already made are not touched."""
    run_id = run_id.strip()
    found = _find_manifest_by_run_id(run_id) if run_id else None
    moved_to = ""
    if found:
        folder = found[0].parent
        if folder.resolve().parent != OUTPUT_DIR.resolve():
            return JSONResponse({"error": "Cartella del pezzo non valida"}, status_code=400)
        TRASH_DIR.mkdir(parents=True, exist_ok=True)
        target = TRASH_DIR / folder.name
        suffix = 2
        while target.exists():
            target = TRASH_DIR / f"{folder.name}-{suffix}"
            suffix += 1
        shutil.move(str(folder), str(target))
        moved_to = f"cestino/{target.name}"

    stale_jobs = [
        job_id
        for job_id, job in jobs.items()
        if isinstance(job.get("results"), dict) and str(job["results"].get("run_id") or job.get("run_id") or "").strip() == run_id
    ]
    for job_id in stale_jobs:
        jobs.pop(job_id, None)

    if not found and not stale_jobs:
        return JSONResponse({"error": "Pezzo non trovato"}, status_code=404)
    return {"deleted": run_id, "moved_to": moved_to}


@app.get("/missions/{run_id}")
def mission_by_run_id(run_id: str):
    run_id = run_id.strip()
    if not run_id:
        return JSONResponse({"error": "run_id mancante"}, status_code=400)

    payload = _find_mission_payload(run_id)
    if payload:
        return {
            "run_id": run_id,
            "status": payload.get("status", "done"),
            "created_at": payload.get("created_at"),
            "results": payload.get("results", {}),
        }
    return JSONResponse({"error": "Run non trovato"}, status_code=404)


@app.get("/missions/{run_id}/showcase/candidates")
def showcase_candidates(run_id: str):
    payload = _find_mission_payload(run_id)
    if not payload:
        return JSONResponse({"error": "Run non trovato"}, status_code=404)
    results = payload.get("results", {})
    if not isinstance(results, dict):
        return JSONResponse({"error": "Risultati missione non disponibili."}, status_code=404)

    # Pre-filled in the Studio from the analysis and the description written with
    # the photo ("Giacca ricamata, costo 69€, taglia M"); the owner checks and sends.
    # The shop is not suggested: where the real piece is, only the owner knows.
    brief = str(payload.get("brief", ""))
    category = _category_for_results(results, brief)
    return {
        "run_id": run_id,
        "items": _showcase_image_candidates(results),
        "category": category,
        "location": "",
        "price": _price_from_brief(brief),
        "size": _size_from_brief(brief),
    }


@app.post("/missions/{run_id}/showcase/publish")
async def showcase_publish(run_id: str, body: dict | None = None):
    # Fail fast, before preparing images: without a verified destination the
    # Studio must not send product fiches anywhere.
    if not os.environ.get("SHOWCASE_INGEST_URL", "").strip():
        return JSONResponse(
            {"error": "Invio disattivato: l'indirizzo del sito vetrina Monili deve essere verificato e configurato."},
            status_code=503,
        )
    payload = _find_mission_payload(run_id)
    if not payload:
        return JSONResponse({"error": "Run non trovato"}, status_code=404)
    results = payload.get("results", {})
    if not isinstance(results, dict):
        return JSONResponse({"error": "Risultati missione non disponibili."}, status_code=404)

    selected = []
    if isinstance(body, dict) and isinstance(body.get("selected_images"), list):
        selected = [str(item).strip() for item in body["selected_images"] if str(item).strip()]

    available = {item["src"] for item in _showcase_image_candidates(results) if item.get("available")}
    selected = [src for src in selected if src in available]
    if not selected:
        return JSONResponse({"error": "Seleziona almeno una foto disponibile."}, status_code=400)

    form = body if isinstance(body, dict) else {}
    try:
        prepared = _build_showcase_payload(
            run_id,
            selected,
            price=_parse_showcase_price(form),
            location=_parse_showcase_location(form),
            size=_parse_showcase_size(form),
            category=_parse_showcase_category(form),
        )
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except Exception as exc:
        return JSONResponse({"error": f"Errore preparazione payload sito: {exc}"}, status_code=500)
    # "Pubblica subito": il pezzo va online senza passare dalla revisione sul sito.
    publish_now = form.get("publish_now") is True
    fiche = prepared["payload"]["product_fiche"]
    if publish_now:
        fiche["publicationStatus"] = "published"
        fiche["publishedAt"] = datetime.now().isoformat()

    audit_id = f"showcase-{run_id}"
    audit_payload = {
        "id": audit_id,
        "run_id": run_id,
        # Serve al Reel Studio per collegare un Reel a questo pezzo sul sito.
        "product_id": prepared["payload"]["product_fiche"]["id"],
        "product_title": prepared["payload"]["product_fiche"]["title"],
        "created_at": datetime.now().isoformat(),
        "selected_images": selected,
        "published": publish_now,
        # Prezzo, sede e categoria al momento dell'invio: il Piano li usa anche se il sito non risponde.
        "snapshot": {
            "title": fiche.get("title"),
            "price": fiche.get("price"),
            "category": fiche.get("category"),
            "location": (fiche.get("availableAt") or [""])[0],
            "state": fiche.get("state"),
            "published_at": fiche.get("publishedAt") if publish_now else None,
        },
        "prepared_images": prepared["prepared_images"],
        "quality_report": prepared["quality_report"],
        "rejected_sources": prepared["rejected_sources"],
        "source": "local-content-app",
        "status": "prepared-for-online-ingest",
    }
    audit_target = SHOWCASE_DRAFTS_DIR / f"{audit_id}.json"
    audit_target.write_text(json.dumps(audit_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    payload_bytes = len(json.dumps(prepared["payload"], ensure_ascii=False).encode("utf-8"))
    if payload_bytes > SHOWCASE_MAX_PAYLOAD_BYTES:
        return JSONResponse(
            {
                "error": (
                    f"Scheda troppo pesante per il sito ({payload_bytes / 1_000_000:.1f} MB): "
                    "togli una foto e riprova."
                ),
                "audit_path": str(audit_target),
            },
            status_code=413,
        )

    ingest_result = _send_payload_to_showcase(prepared["payload"])
    if not ingest_result.get("ok"):
        return JSONResponse(
            {
                "error": "Ingest sul sito vetrina non riuscito.",
                "details": ingest_result,
                "prepared_images": prepared["prepared_images"],
                "quality_report": prepared["quality_report"],
                "rejected_sources": prepared["rejected_sources"],
                "audit_path": str(audit_target),
            },
            status_code=502 if ingest_result.get("status_code") is None else int(ingest_result.get("status_code") or 502),
        )

    # Solo da qui il pezzo conta come "sul sito" (la tessera Sito nella pagina Pezzi).
    audit_payload["sent_at"] = datetime.now().isoformat()
    audit_payload["status"] = "sent"
    audit_target.write_text(json.dumps(audit_payload, indent=2, ensure_ascii=False), encoding="utf-8")

    site = _showcase_site_url()
    return {
        "ok": True,
        "mode": "publish",
        "run_id": run_id,
        "published": publish_now,
        "product_url": f"{site}/p/{fiche['id']}" if publish_now and site else None,
        "ingest": ingest_result,
        "prepared_images": prepared["prepared_images"],
        "quality_report": prepared["quality_report"],
        "rejected_sources": prepared["rejected_sources"],
        "audit_path": str(audit_target),
    }


# ── REEL STUDIO (video-first) ────────────────────────────────────────────────
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
import higgsfield_client  # noqa: E402
import reel_kit  # noqa: E402
import reel_blender  # noqa: E402
import reel_higgsfield_handoff  # noqa: E402
import reel_blender_render  # noqa: E402
import reel_seedance_kit  # noqa: E402
import blender_scene  # noqa: E402
import zernio  # noqa: E402
import skills_loader  # noqa: E402
import reel_studio  # noqa: E402
import remotion_graphics  # noqa: E402
import results_log  # noqa: E402
import piano  # noqa: E402
from main import (  # noqa: E402
    AI_WORN_PHOTO_NAMES,
    DETAIL_PHOTO_NAME,
    REAL_PHOTO_NAME,
    VARIANTS_AI_PHOTO_NAME,
    VARIANTS_PHOTO_NAME,
    WORN_PHOTO_NAME,
)

MAX_CLIP_BYTES = int(os.environ.get("MAX_CLIP_BYTES", str(200 * 1024 * 1024)))  # 200 MB
MAX_REEL_PHOTOS = 3
MAX_REEL_CLIPS = 3
ALLOWED_CLIP_EXTENSIONS = {".mp4", ".mov", ".m4v"}
ALLOWED_CLIP_CONTENT_TYPES = {"video/mp4", "video/quicktime", "video/x-m4v"}


async def _save_upload(upload: UploadFile, destination: Path, max_bytes: int) -> int:
    total = 0
    try:
        with destination.open("wb") as out_file:
            while True:
                chunk = await upload.read(READ_CHUNK_SIZE)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    out_file.close()
                    destination.unlink(missing_ok=True)
                    raise ValueError(f"File troppo grande: {upload.filename} (max {max_bytes // (1024 * 1024)} MB).")
                out_file.write(chunk)
    finally:
        await upload.close()
    if total == 0:
        destination.unlink(missing_ok=True)
        raise ValueError(f"File vuoto: {upload.filename}")
    return total


def _public_reel(state: dict | None) -> dict | None:
    if not state:
        return None
    public = dict(state)
    public.pop("api_key", None)
    public["higgsfield_configured"] = higgsfield_client.is_configured()
    return public


@app.get("/reel/config")
def reel_config():
    return {
        "higgsfield_configured": higgsfield_client.is_configured(),
        "remotion_available": remotion_graphics.is_available(),
        "video_models": [
            {"id": key, "label": spec["label"], "min_duration": spec["min_duration"], "max_duration": spec["max_duration"]}
            for key, spec in higgsfield_client.VIDEO_MODELS.items()
        ],
        "default_video_model": higgsfield_client.select_video_model(),
        "keyframe_models": (list(reel_kit.OPENAI_DIRECT_MODELS) if reel_kit.openai_configured() else [])
        + SUPPORTED_OPENROUTER_IMAGE_MODELS,
        "default_keyframe_model": reel_studio.select_keyframe_model(),
        "openai_direct_configured": reel_kit.openai_configured(),
        "formats": reel_studio.FORMATS,
        "transitions": list(reel_studio.TRANSITIONS.keys()),
        "purposes": reel_studio.SHOT_PURPOSES,
        "budget_eur": reel_studio.REEL_BUDGET_EUR,
        "recipes": [
            {
                "id": skill["id"],
                "label": skill["label"],
                "description": skill["description"],
                "formats": skill["formats"],
                "uses_model": skill["uses_model"],
                "default_seconds": skill["default_seconds"],
                "source": skill["source"],
            }
            for skill in skills_loader.list_skills()
        ],
        "default_recipe": reel_kit.DEFAULT_RECIPE,
    }


# ------------------------------------------------------------------ Piano editoriale
_PIANO_SITE_CACHE: dict[str, tuple[float, dict | None]] = {}
_PIANO_SITE_TTL = 600.0
_PIANO_SITE_DOWN_UNTIL = 0.0  # se il sito non risponde, per un minuto non lo si interroga piu'


def _piano_site_product(product_id: str) -> dict | None:
    """La scheda pubblica sul sito (solo i pezzi pubblicati rispondono). {'_missing': True} se il sito dice 404."""
    import time
    from urllib.parse import quote

    site = _showcase_site_url()
    if not site or not product_id:
        return None
    global _PIANO_SITE_DOWN_UNTIL
    cached = _PIANO_SITE_CACHE.get(product_id)
    if cached and time.time() - cached[0] < _PIANO_SITE_TTL:
        return cached[1]
    if time.time() < _PIANO_SITE_DOWN_UNTIL:
        return None
    result: dict | None = None
    try:
        response = requests.get(f"{site}/api/products/{quote(product_id, safe='')}", timeout=4)
        if response.status_code == 404:
            result = {"_missing": True}
        elif response.ok:
            item = response.json().get("item")
            result = item if isinstance(item, dict) else None
    except Exception:
        result = None
        _PIANO_SITE_DOWN_UNTIL = time.time() + 60
    if result is not None:  # un errore di rete non si ricorda: al prossimo giro si riprova
        _PIANO_SITE_CACHE[product_id] = (time.time(), result)
    return result


def _piano_catalog() -> list[dict]:
    """Pezzi mandati al sito dallo Studio, con prezzo, sede e foto. Il sito (se risponde) ha l'ultima parola."""
    from concurrent.futures import ThreadPoolExecutor

    audits: list[dict] = []
    for path in SHOWCASE_DRAFTS_DIR.glob("showcase-*.json"):
        try:
            audit = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if str(audit.get("run_id") or "").strip() and audit.get("sent_at") and audit.get("product_id"):
            audits.append(audit)
    with ThreadPoolExecutor(max_workers=8) as pool:  # le risposte del sito arrivano insieme, non una dopo l'altra
        sites = list(pool.map(lambda a: _piano_site_product(str(a["product_id"])), audits))

    rows: list[dict] = []
    for audit, site in zip(audits, sites):
        run_id = str(audit["run_id"]).strip()
        snapshot = audit.get("snapshot") if isinstance(audit.get("snapshot"), dict) else {}
        if site and site.get("_missing"):
            published, item = False, {}
        elif site:
            published, item = site.get("publicationStatus", "published") == "published", site
        else:
            published, item = bool(audit.get("published")), {}
        payload = _find_mission_payload(run_id) or {}
        results = payload.get("results") if isinstance(payload.get("results"), dict) else {}
        cover = _piece_cover(results)
        if not cover or not _resolve_output_relative_path(cover):
            cover = ""
        locations = item.get("availableAt") or [snapshot.get("location") or ""]
        rows.append(
            {
                "run_id": run_id,
                "product_id": audit["product_id"],
                "title": item.get("title") or snapshot.get("title") or audit.get("product_title") or "",
                "price": item.get("price", snapshot.get("price")),
                "category": item.get("category") or snapshot.get("category") or "",
                "location": locations[0],
                "state": item.get("state") or snapshot.get("state") or "",
                "published": published,
                "published_at": item.get("publishedAt") or snapshot.get("published_at") or audit.get("sent_at") or "",
                "cover": cover,
            }
        )
    return rows


def _piano_refiner():
    """Rifinisce il brief con l'AI solo se c'e' la chiave; il risultato passa comunque dai controlli del Piano."""
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key or api_key == "test-key":
        return None
    from main import BRAND, generate_text_with_openrouter, select_openrouter_text_model

    def refine(brief: str, context: dict) -> str | None:
        piece = context.get("pezzo")
        prompt = (
            f"{BRAND}\nRiscrivi questo brief per il Reel Studio di I Monili in italiano, tono caldo da amica, "
            "massimo 90 parole, una sola frase di chiusura. Mantieni identici: titolo del pezzo, prezzo, "
            f"riferimento ({piece['code'] if piece else ''}) e la chiusura «{piano.CLOSING}». "
            "Non inventare materiali, colori o dettagli che non sono nel brief. "
            "Niente sconti, promozioni, giorni o orari, niente markdown.\n"
            f"Tema: {context.get('tema')}. Brief: {brief}"
        )
        return generate_text_with_openrouter(api_key, select_openrouter_text_model(""), prompt, max_tokens=400).strip()

    return refine


def _piano_today():
    return datetime.now().date()


def _piano_link_reel(reference: str, reel_id: str) -> None:
    if not (reference or "").strip():
        return
    state = piano.load_state()
    if piano.collega_reel(state, reference.strip(), reel_id, _piano_today()):
        piano.save_state(state)


def _piano_error(exc: piano.PianoError):
    return JSONResponse({"error": str(exc)}, status_code=exc.status)


@app.get("/piano")
def piano_get():
    state = piano.load_state()
    view = piano.build_view(state, _piano_catalog(), piano.load_calendar(), _piano_today(), _piano_refiner())
    piano.save_state(state)
    return view


@app.post("/piano/{week}/{role}/altra-idea")
def piano_altra_idea(week: str, role: str):
    try:
        monday, role = piano.parse_ref(week, role)
        state = piano.load_state()
        piano.altra_idea(state, monday, role, _piano_catalog(), piano.load_calendar(), _piano_refiner())
        piano.save_state(state)
    except piano.PianoError as exc:
        return _piano_error(exc)
    return piano_get()


@app.post("/piano/{week}/{role}/salta")
def piano_salta(week: str, role: str, body: dict | None = None):
    try:
        monday, role = piano.parse_ref(week, role)
        state = piano.load_state()
        piano.salta(state, monday, role, str((body or {}).get("motivo") or ""))
        piano.save_state(state)
    except piano.PianoError as exc:
        return _piano_error(exc)
    return piano_get()


@app.post("/piano/{week}/{role}/pubblicato")
def piano_pubblicato(week: str, role: str):
    try:
        monday, role = piano.parse_ref(week, role)
        state = piano.load_state()
        piano.segna_pubblicato(state, monday, role, _piano_today())
        piano.save_state(state)
    except piano.PianoError as exc:
        return _piano_error(exc)
    return piano_get()


@app.get("/results")
def results_get():
    logged = {entry["id"] for entry in results_log.items()}
    pending = [
        item for item in reel_studio.list_reels(40)
        if item.get("status") == "done" and item.get("id") not in logged
    ]
    return {
        "items": results_log.items(),
        "summary": results_log.summary(),
        "audit": results_log.audit(),
        "pending": pending,
        "metric_labels": results_log.METRIC_LABELS,
    }


@app.post("/results/sync")
def results_sync():
    """Legge da Instagram (via Zernio) i numeri dei contenuti: sola lettura, niente viene pubblicato."""
    if not zernio.configured():
        return JSONResponse({"error": "Zernio non e collegato: manca ZERNIO_API_KEY."}, status_code=400)
    try:
        posts = zernio.analytics_posts("2026-10-01")
    except zernio.ZernioError as error:
        return JSONResponse({"error": str(error)}, status_code=502)
    studio: dict[str, dict] = {}
    for path in reel_studio.REELS_ROOT.glob("*/reel.json"):
        state = reel_studio.load_state(path.parent.name) or {}
        posted = [v for v in (state.get("instagram") or {}).values() if isinstance(v, dict)]
        if not posted:
            continue
        studio[path.parent.name] = {
            "title": (state.get("storyboard") or {}).get("title", ""),
            "skill": state.get("recipe", ""),
            "cover": (state.get("results") or {}).get("cover"),
            "urls": [v.get("url") for v in posted],
            "post_ids": [v.get("post_id") for v in posted],
        }
    return results_log.sync_from_zernio(posts, studio)


@app.put("/results/{entry_id}")
def results_put(entry_id: str, body: dict):
    payload = dict(body or {})
    state = reel_studio.load_state(entry_id)
    if state:
        # i campi lasciati vuoti nel modulo si prendono dal video creato con l'app
        defaults = {
            "skill": state.get("recipe", ""),
            "format": state.get("format", "reel"),
            "title": (state.get("storyboard") or {}).get("title", ""),
            "cover": (state.get("results") or {}).get("cover"),
        }
        for key, value in defaults.items():
            if not payload.get(key):
                payload[key] = value
    try:
        return results_log.upsert(entry_id, payload)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


@app.delete("/results/{entry_id}")
def results_delete(entry_id: str):
    return {"deleted": results_log.delete(entry_id)}


@app.get("/skills")
def skills_list():
    return {
        "items": [
            {k: v for k, v in skill.items() if k != "sections"} for skill in skills_loader.list_skills()
        ],
        "base": [skills_loader.raw_text(name, base=True) for name in skills_loader.BASE_NAMES],
    }


@app.get("/skills/{skill_id}")
def skills_get(skill_id: str, base: bool = False):
    item = skills_loader.raw_text(skill_id, base=base)
    if not item:
        return JSONResponse({"error": "Skill non trovata"}, status_code=404)
    return item


@app.put("/skills/{skill_id}")
def skills_put(skill_id: str, body: dict, base: bool = False):
    text = body.get("text") if isinstance(body, dict) else None
    if not isinstance(text, str) or not text.strip():
        return JSONResponse({"error": "Testo mancante."}, status_code=400)
    try:
        return skills_loader.save_text(skill_id, text, base=base)
    except skills_loader.SkillError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)


@app.delete("/skills/{skill_id}")
def skills_reset(skill_id: str, base: bool = False):
    item = skills_loader.reset(skill_id, base=base)
    return item or {"id": skills_loader.normalize_id(skill_id), "deleted": True}


@app.get("/reels")
def reels_list(limit: int = 20):
    return {"items": reel_studio.list_reels(limit)}


def _scheda_woman(run_id: str, input_dir: Path) -> tuple[str, Path | None]:
    """La donna della Scheda pezzo dello stesso pezzo, con la sua foto indossata copiata nel Reel.

    Un pezzo, una donna: come se per quel pezzo avessimo ingaggiato una modella."""
    payload = _find_mission_payload(run_id) if run_id.strip() else None
    results = (payload or {}).get("results") or {}
    worn = next(
        (OUTPUT_DIR / str(v) for k, v in results.items() if k.startswith("image_site_") and str(v).endswith(WORN_PHOTO_NAME)),
        None,
    )
    reference = None
    if worn and worn.is_file():
        reference = input_dir / "donna.jpg"
        reference.write_bytes(worn.read_bytes())
    # Schede vecchie senza descrizione: basta la foto.
    woman = str(results.get("woman") or "") or ("the woman in the reference photo, exactly as she is" if reference else "")
    return woman, reference


def _scheda_source_photo(run_id: str, input_dir: Path) -> Path | None:
    """La foto di origine della Scheda pezzo, copiata come prima foto del Reel (niente da ricaricare)."""
    payload = _find_mission_payload(run_id) if run_id.strip() else None
    source = str((payload or {}).get("source_photo") or "").strip()
    if not source:
        return None
    path = Path(source)
    if not path.is_file():
        return None
    ext = path.suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        ext = ".jpg"
    target = input_dir / f"photo_1{ext}"
    try:
        target.write_bytes(path.read_bytes())
        if target.suffix.lower() in HEIC_EXTENSIONS:
            target = _convert_heic_to_jpeg(target)
    except Exception:
        return None
    return target


class BlenderBrief(BaseModel):
    product: str = Field(default="", max_length=120)
    brief: str = Field(default="", max_length=1500)
    target_seconds: int = Field(default=12, ge=10, le=20)
    scheda_run_id: str = Field(default="", max_length=120)


def _blender_drafts_dir() -> Path:
    return STORAGE_ROOT / "reel-blender"


@app.get("/reel-blender/drafts")
def blender_drafts():
    drafts = []
    for path in _blender_drafts_dir().glob("*.json"):
        try:
            drafts.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return {"items": sorted(drafts, key=lambda draft: draft["updated_at"], reverse=True)}


_blender_lock = threading.Lock()


def _read_blender_draft(draft_id: uuid.UUID) -> dict | None:
    try:
        return json.loads((_blender_drafts_dir() / f"{draft_id}.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def _write_blender_draft(draft_id: uuid.UUID, draft: dict) -> dict:
    root = _blender_drafts_dir()
    root.mkdir(parents=True, exist_ok=True)
    target = root / f"{draft_id}.json"
    draft["updated_at"] = datetime.now().isoformat()
    temporary = root / f"{draft_id}.{uuid.uuid4().hex}.tmp"
    try:
        temporary.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return draft


def _blender_photo_path(draft_id: uuid.UUID, photo_id: uuid.UUID) -> Path:
    return _blender_drafts_dir() / str(draft_id) / "photos" / f"{photo_id}.jpg"


def _save_blender_brief(
    body: BlenderBrief, draft_id: uuid.UUID, updating: bool = False,
    keep: list[uuid.UUID] | None = None, staged: Sequence[tuple[dict, Path]] = (),
    expected_updated_at: str | None = None,
):
    product = body.product.strip()
    fields = {**body.model_dump(), "product": product, "brief": body.brief.strip()}
    with _blender_lock:
        existing = _read_blender_draft(draft_id) if updating else None
        if updating and existing is None:
            return JSONResponse({"error": "Bozza Reel Blender non trovata."}, status_code=404)
        if existing and expected_updated_at is not None and existing["updated_at"] != expected_updated_at:
            return JSONResponse({"error": "La bozza è cambiata. Riaprila e riprova."}, status_code=409)
        old_photos = {photo["id"]: photo for photo in (existing or {}).get("photos", [])}
        retained = list(old_photos) if keep is None else [str(photo_id) for photo_id in keep]
        if len(set(retained)) != len(retained) or any(photo_id not in old_photos for photo_id in retained):
            return JSONResponse({"error": "Le foto della bozza sono cambiate. Riaprila e riprova."}, status_code=409)
        if len(retained) + len(staged) > MAX_REEL_PHOTOS:
            return JSONResponse({"error": f"Puoi salvare fino a {MAX_REEL_PHOTOS} foto."}, status_code=400)
        photos = [old_photos[photo_id] for photo_id in retained] + [photo for photo, _ in staged]
        if not product and not photos:
            return JSONResponse({"error": "Aggiungi una foto oppure scrivi il nome del prodotto."}, status_code=400)
        if existing and photos == existing.get("photos", []) and all(existing.get(key) == value for key, value in fields.items()):
            return existing
        draft = {"id": str(draft_id), "version": 1, **fields}
        if photos:
            draft["photos"] = photos
        if existing and existing.get("previews"):
            draft["previews"] = existing["previews"]
        moved = []
        try:
            for photo, temporary in staged:
                target = _blender_photo_path(draft_id, uuid.UUID(photo["id"]))
                target.parent.mkdir(parents=True, exist_ok=True)
                temporary.replace(target)
                moved.append(target)
            saved = _write_blender_draft(draft_id, draft)
        except OSError:
            for target in moved:
                target.unlink(missing_ok=True)
            raise
        for photo_id in old_photos.keys() - set(retained):
            try:
                _blender_photo_path(draft_id, uuid.UUID(photo_id)).unlink(missing_ok=True)
            except OSError:
                # Una foto già scollegata dal brief non deve impedire il salvataggio.
                pass
        return saved


@app.post("/reel-blender/drafts", status_code=201)
def blender_create_draft(body: BlenderBrief):
    return _save_blender_brief(body, uuid.uuid4())


@app.put("/reel-blender/drafts/{draft_id}")
def blender_update_draft(draft_id: uuid.UUID, body: BlenderBrief):
    return _save_blender_brief(body, draft_id, updating=True)


def _prepare_blender_photo(source: Path, destination: Path) -> None:
    if source.suffix in HEIC_EXTENSIONS:
        source = _convert_heic_to_jpeg(source)
    with Image.open(source) as original:
        if original.format not in ("JPEG", "PNG", "WEBP"):
            raise ValueError("Usa foto JPG, PNG, WebP o HEIC.")
        image = ImageOps.exif_transpose(original).convert("RGB")
        image.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
        image.save(destination, "JPEG", quality=94, optimize=True)


@app.post("/reel-blender/drafts/with-photos")
async def blender_save_with_photos(
    product: str = Form(default="", max_length=120),
    brief: str = Form(default="", max_length=1500),
    target_seconds: int = Form(default=12, ge=10, le=20),
    scheda_run_id: str = Form(default="", max_length=120),
    draft_id: uuid.UUID | None = Form(default=None),
    expected_updated_at: str | None = Form(default=None, max_length=40),
    keep_photo_ids: list[uuid.UUID] = Form(default=[]),
    photos: list[UploadFile] = File(default=[]),
):
    if len(photos) + len(keep_photo_ids) > MAX_REEL_PHOTOS:
        return JSONResponse({"error": f"Puoi salvare fino a {MAX_REEL_PHOTOS} foto."}, status_code=400)
    fields = BlenderBrief(
        product=product, brief=brief, target_seconds=target_seconds, scheda_run_id=scheda_run_id,
    )
    root = _blender_drafts_dir()
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".photos-", dir=root) as directory:
        staged = []
        for index, upload in enumerate(photos):
            filename = (upload.filename or "").replace(chr(92), "/").split("/")[-1]
            ext = Path(filename).suffix.lower()
            if ext not in ALLOWED_IMAGE_EXTENSIONS:
                return JSONResponse({"error": "Usa foto JPG, PNG, WebP o HEIC."}, status_code=400)
            source = Path(directory) / f"upload-{index}{ext}"
            destination = Path(directory) / f"photo-{index}.jpg"
            try:
                await _save_upload(upload, source, MAX_UPLOAD_BYTES)
                await asyncio.to_thread(_prepare_blender_photo, source, destination)
            except (ValueError, OSError, RuntimeError, Image.DecompressionBombError):
                return JSONResponse({"error": f"Non riesco a caricare «{filename[:120]}». Controlla formato e dimensione."}, status_code=400)
            staged.append(({"id": str(uuid.uuid4()), "filename": filename[:160]}, destination))
        return await asyncio.to_thread(
            _save_blender_brief, fields, draft_id or uuid.uuid4(), draft_id is not None, keep_photo_ids, staged, expected_updated_at,
        )


@app.get("/reel-blender/drafts/{draft_id}/photos/{photo_id}")
def blender_photo(draft_id: uuid.UUID, photo_id: uuid.UUID):
    draft = _read_blender_draft(draft_id)
    path = _blender_photo_path(draft_id, photo_id)
    if not any(photo["id"] == str(photo_id) for photo in (draft or {}).get("photos", [])) or not path.is_file():
        return JSONResponse({"error": "Foto non trovata."}, status_code=404)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


class BlenderConceptChoice(BaseModel):
    index: int = Field(ge=0, le=2)
    refresh_direction: bool = False


def _generate_blender(draft_id: uuid.UUID, choice: BlenderConceptChoice | None = None):
    draft = _read_blender_draft(draft_id)
    if draft is None:
        return JSONResponse({"error": "Bozza Reel Blender non trovata."}, status_code=404)
    if choice and not draft.get("concepts"):
        return JSONResponse({"error": draft.get("clarification") or "Prepara prima le idee della regia."}, status_code=409)
    if choice and not choice.refresh_direction and draft.get("selected") == choice.index and draft.get("package"):
        return draft
    try:
        with tempfile.TemporaryDirectory(prefix="monili-blender-") as directory:
            with _blender_lock:
                if _read_blender_draft(draft_id) != draft:
                    return JSONResponse({"error": "La bozza è cambiata. Riaprila e riprova."}, status_code=409)
                photos = [
                    Path(shutil.copyfile(_blender_photo_path(draft_id, uuid.UUID(photo["id"])), Path(directory) / f"reference-{index}.jpg"))
                    for index, photo in enumerate(draft.get("photos", []))
                ]
            if not photos:
                source = _scheda_source_photo(draft["scheda_run_id"], Path(directory))
                photos = [source] if source else []
            if choice:
                package = reel_blender.generate_handoff(draft, photos, choice.index)
                changes = {"selected": choice.index, "package": package, "package_revision": uuid.uuid4().hex, "scene": None}
            else:
                changes = {
                    "recognition": None, "clarification": None, "recommended": None, "recommendation_reason": None,
                    **reel_blender.generate_concepts(draft, photos),
                    "selected": None, "package": None, "package_revision": None, "scene": None,
                }
    except fucina_codex.CodexError as error:
        return JSONResponse({"error": str(error)}, status_code=502)
    except ValueError:
        return JSONResponse({"error": "La regia proposta da Codex è incompleta. Riprova a generarla."}, status_code=502)
    except OSError:
        return JSONResponse({"error": "Non riesco ad avviare Codex o a leggere le foto della bozza. Riprova."}, status_code=502)
    with _blender_lock:
        if _read_blender_draft(draft_id) != draft:
            return JSONResponse({"error": "La bozza è cambiata. Riaprila e riprova."}, status_code=409)
        return _write_blender_draft(draft_id, {**draft, **changes})


@app.post("/reel-blender/drafts/{draft_id}/concepts")
def blender_concepts(draft_id: uuid.UUID):
    return _generate_blender(draft_id)


@app.post("/reel-blender/drafts/{draft_id}/package")
def blender_package(draft_id: uuid.UUID, choice: BlenderConceptChoice):
    return _generate_blender(draft_id, choice)


@app.get("/reel-blender/drafts/{draft_id}/package.md")
def blender_markdown(draft_id: uuid.UUID):
    draft = _read_blender_draft(draft_id)
    if not draft or not draft.get("package"):
        return JSONResponse({"error": "Pacchetto di regia non trovato."}, status_code=404)
    return PlainTextResponse(reel_blender.markdown(draft), media_type="text/markdown")


def _blender_scene_path(draft_id: uuid.UUID, scene_id: uuid.UUID) -> Path:
    return _blender_drafts_dir() / str(draft_id) / "scenes" / f"{scene_id}.blend"


@app.post("/reel-blender/drafts/{draft_id}/scene", status_code=201)
async def blender_create_scene(draft_id: uuid.UUID, music: UploadFile | None = File(default=None)):
    draft = _read_blender_draft(draft_id)
    if not draft or not draft.get("package"):
        return JSONResponse({"error": "Prepara prima il pacchetto di regia."}, status_code=409)
    binary = blender_scene.executable()
    if not binary:
        return JSONResponse({
            "error": "Blender non trovato sul PC. Installa Blender o imposta BLENDER_BIN con il percorso di blender.exe."
        }, status_code=503)

    scene_id = uuid.uuid4()
    target = _blender_scene_path(draft_id, scene_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        shots = blender_scene.shot_settings(draft["package"]["shots"])
        direction = draft["package"].get("direction") or {}
        bpm = direction.get("music_bpm", 100)
        accents = blender_scene.score_accents(shots)
        duration_ms = shots[-1]["end_ms"]
        with tempfile.TemporaryDirectory(prefix=".blender-", dir=target.parent) as directory:
            working = Path(directory)
            with _blender_lock:
                if _read_blender_draft(draft_id) != draft:
                    return JSONResponse({"error": "La bozza è cambiata. Riaprila e riprova."}, status_code=409)
                photos = [
                    str(shutil.copyfile(_blender_photo_path(draft_id, uuid.UUID(photo["id"])), working / f"foto-{index}.jpg"))
                    for index, photo in enumerate(draft.get("photos", []), 1)
                ]
            if not photos:
                source = _scheda_source_photo(draft["scheda_run_id"], working)
                photos = [str(source)] if source else []
            audio = working / "musica.wav"
            title = f"Guida ritmica originale · {bpm} BPM"
            if music and music.filename:
                title = music.filename.replace(chr(92), "/").split("/")[-1][:160]
                if Path(title).suffix.lower() not in {".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac"}:
                    return JSONResponse({"error": "Carica un brano MP3, WAV, M4A, OGG, AAC o FLAC."}, status_code=400)
                source = working / "brano-upload"
                await _save_upload(music, source, MAX_UPLOAD_BYTES)
                try:
                    await asyncio.to_thread(reel_studio._run_ffmpeg, [
                        "-i", str(source), "-map", "0:a:0", "-af", "apad",
                        "-t", str(duration_ms / 1000), "-ar", "48000", str(audio),
                    ])
                except RuntimeError:
                    return JSONResponse({"error": "Il file musicale non è leggibile."}, status_code=400)
            else:
                await asyncio.to_thread(
                    blender_scene.guide_track, audio, duration_ms,
                    [time for time, weight in accents if weight == "soft"], bpm,
                    tuple(time for time, weight in accents if weight == "strong"),
                )
            temporary = working / "scena.blend"
            await asyncio.to_thread(blender_scene.build, binary, temporary, {
                "shots": shots,
                "fps": blender_scene.FPS,
                "photos": photos,
                "audio": str(audio),
                "audio_title": title,
                "audio_accents": accents,
                "set_mood": direction.get("set_mood", "warm_cream"),
                "template": blender_scene.template_for(draft),
                "notes": reel_blender.markdown(draft),
            })
            with _blender_lock:
                latest = _read_blender_draft(draft_id)
                if not latest or latest.get("package") != draft["package"] or latest.get("package_revision") != draft.get("package_revision"):
                    return JSONResponse({"error": "La regia è cambiata. Prepara la scena dal pacchetto aggiornato."}, status_code=409)
                temporary.replace(target)
                try:
                    return _write_blender_draft(draft_id, {
                        **latest, "scene": {"id": str(scene_id), "music": title, "shot_count": len(shots)},
                    })
                except OSError:
                    target.unlink(missing_ok=True)
                    raise
    except ValueError as error:
        return JSONResponse({"error": str(error)}, status_code=400)
    except subprocess.TimeoutExpired:
        return JSONResponse({"error": "Blender ha impiegato troppo tempo. Riprova dopo averlo chiuso."}, status_code=504)
    except (OSError, RuntimeError):
        return JSONResponse({"error": "Blender non ha completato la scena. Controlla che Blender 4.3 o successivo si avvii sul PC."}, status_code=502)


@app.get("/reel-blender/drafts/{draft_id}/scene/{scene_id}")
def blender_download_scene(draft_id: uuid.UUID, scene_id: uuid.UUID):
    path = _blender_scene_path(draft_id, scene_id)
    if not path.is_file():
        return JSONResponse({"error": "Scena Blender non trovata."}, status_code=404)
    return FileResponse(path, filename="reel-blender.blend", media_type="application/octet-stream",
                        headers={"Cache-Control": "private, no-store"})


@app.post("/reel-blender/drafts/{draft_id}/scene/{scene_id}/open")
def blender_open_scene(draft_id: uuid.UUID, scene_id: uuid.UUID):
    path = _blender_scene_path(draft_id, scene_id)
    if not path.is_file():
        return JSONResponse({"error": "Scena Blender non trovata."}, status_code=404)
    binary = blender_scene.executable()
    if not binary:
        return JSONResponse({"error": "Blender non trovato. Puoi scaricare il file .blend."}, status_code=503)
    try:
        blender_scene.open_scene(binary, path)
    except OSError:
        return JSONResponse({"error": "Non riesco ad avviare Blender. Puoi scaricare il file .blend."}, status_code=502)
    return {"launched": True}


def _blender_render_root(draft_id: uuid.UUID, scene_id: uuid.UUID) -> Path:
    return _blender_scene_path(draft_id, scene_id).parent / str(scene_id)


@app.get("/reel-blender/drafts/{draft_id}/seedance-prompts")
def blender_seedance_prompts(draft_id: uuid.UUID):
    draft = _read_blender_draft(draft_id)
    if not draft or not draft.get("package"):
        return JSONResponse({"error": "Prepara prima il pacchetto di regia."}, status_code=409)
    count = len(draft.get("photos", []))
    if not count and draft["scheda_run_id"]:
        manifest = _find_mission_payload(draft["scheda_run_id"]) or {}
        source = str(manifest.get("source_photo") or "").strip()
        count = int(bool(source) and Path(source).is_file())
    return {"items": reel_seedance_kit.prompts(draft["package"]["shots"], count)}


@app.get("/reel-blender/drafts/{draft_id}/scene/{scene_id}/render")
def blender_render_status(draft_id: uuid.UUID, scene_id: uuid.UUID):
    return reel_blender_render.status(_blender_render_root(draft_id, scene_id))


@app.post("/reel-blender/drafts/{draft_id}/scene/{scene_id}/render", status_code=202)
def blender_render_start(draft_id: uuid.UUID, scene_id: uuid.UUID):
    binary = blender_scene.executable()
    if not binary:
        return JSONResponse({"error": "Blender non trovato sul PC. Imposta BLENDER_BIN o installa Blender."}, status_code=503)
    source = _blender_scene_path(draft_id, scene_id)
    try:
        with _blender_lock:
            draft = _read_blender_draft(draft_id)
            scene = (draft or {}).get("scene") or {}
            if not draft or not draft.get("package") or scene.get("id") != str(scene_id) or not source.is_file():
                return JSONResponse({"error": "Apri o crea la scena Blender del copione attuale."}, status_code=409)
            photos = [
                (".jpg", _blender_photo_path(draft_id, uuid.UUID(photo["id"])).read_bytes())
                for photo in draft.get("photos", [])
            ]
        if not photos:
            with tempfile.TemporaryDirectory(prefix="monili-render-foto-") as folder:
                photo = _scheda_source_photo(draft["scheda_run_id"], Path(folder))
                if photo:
                    photos = [(photo.suffix, photo.read_bytes())]
        return reel_blender_render.start(_blender_render_root(draft_id, scene_id), binary, source, draft, photos)
    except reel_blender_render.RenderBusy as error:
        return JSONResponse({"error": str(error)}, status_code=409)
    except OSError:
        return JSONResponse({"error": "Non riesco ad aprire i file della scena."}, status_code=400)


@app.get("/reel-blender/drafts/{draft_id}/scene/{scene_id}/render/{render_id}/{artifact}")
def blender_render_file(
    draft_id: uuid.UUID, scene_id: uuid.UUID, render_id: uuid.UUID,
    artifact: Literal["video", "kit"], download: bool = False,
):
    root = _blender_render_root(draft_id, scene_id) / str(render_id)
    filename, media_type = ("reel-blender.mp4", "video/mp4") if artifact == "video" else ("kit-seedance.zip", "application/zip")
    file = root / filename
    if not (root / "ready").is_file() or not file.is_file():
        return JSONResponse({"error": "Questo render non è ancora disponibile."}, status_code=404)
    return FileResponse(
        file, media_type=media_type,
        filename=filename if download or artifact == "kit" else None,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


def _blender_preview_path(draft_id: uuid.UUID, preview_id: uuid.UUID) -> Path:
    return _blender_drafts_dir() / str(draft_id) / f"{preview_id}.mp4"


def _record_blender_preview(
    draft_id: uuid.UUID, expected_revision: str | None, preview: dict, temporary: Path,
    scene_id: uuid.UUID | None = None,
) -> tuple[dict, str] | JSONResponse:
    with _blender_lock:
        latest = _read_blender_draft(draft_id)
        if not latest or not latest.get("package") or latest.get("package_revision") != expected_revision:
            return JSONResponse({"error": "Il pacchetto di regia è cambiato. Riaprilo e riprova."}, status_code=409)
        if scene_id is not None:
            if (latest.get("scene") or {}).get("id") != str(scene_id):
                return JSONResponse({"error": "Usa il render della scena attuale."}, status_code=409)
            for item in latest.get("previews", []):
                if (item.get("render_id") == preview["render_id"] and item.get("shot_index") == preview["shot_index"]
                        and item["package_revision"] == expected_revision
                        and _blender_preview_path(draft_id, uuid.UUID(item["id"])).is_file()):
                    return latest, item["id"]

        revision = expected_revision or uuid.uuid4().hex
        preview.update(package_revision=revision, status="to_review", notes=[])
        target = _blender_preview_path(draft_id, uuid.UUID(preview["id"]))
        temporary.replace(target)
        try:
            saved = _write_blender_draft(draft_id, {
                **latest, "package_revision": revision, "previews": [preview, *latest.get("previews", [])],
            })
            return saved, preview["id"]
        except OSError:
            target.unlink(missing_ok=True)
            raise


class BlenderShotChoice(BaseModel):
    shot_index: int = Field(ge=0)


@app.post("/reel-blender/drafts/{draft_id}/scene/{scene_id}/render/{render_id}/review")
def blender_review_render_shot(
    draft_id: uuid.UUID, scene_id: uuid.UUID, render_id: uuid.UUID, body: BlenderShotChoice,
):
    render = _blender_render_root(draft_id, scene_id) / str(render_id)
    archive_path = render / "kit-seedance.zip"
    if not (render / "ready").is_file() or not archive_path.is_file():
        return JSONResponse({"error": "Questo render non è ancora disponibile."}, status_code=404)
    preview_id = uuid.uuid4()
    target = _blender_preview_path(draft_id, preview_id)
    temporary = target.with_suffix(".render.mp4")
    try:
        with zipfile.ZipFile(archive_path) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            if not manifest.get("package_revision"):
                return JSONResponse({"error": "Aggiorna la regia e rifai il render per aprire le riprese nello Studio."}, status_code=409)
            shot = next((item for item in manifest["shots"] if item.get("script_index") == body.shot_index), None)
            if shot is None:
                return JSONResponse({"error": "Inquadratura non trovata in questo render."}, status_code=404)
            with archive.open(shot["video_reference"]) as source, temporary.open("wb") as destination:
                shutil.copyfileobj(source, destination)
        preview = {
            "id": str(preview_id), "filename": f"Render Blender · {shot['title']}"[:156] + ".mp4",
            "kind": "shot", "shot_index": body.shot_index, "render_id": str(render_id),
            "duration_ms": shot["end_ms"] - shot["start_ms"],
            "timeline_start_ms": shot["start_ms"], "timeline_end_ms": shot["end_ms"],
        }
        result = _record_blender_preview(draft_id, manifest["package_revision"], preview, temporary, scene_id)
        if isinstance(result, JSONResponse):
            return result
        draft, saved_id = result
        return {"draft": draft, "preview_id": saved_id}
    except (OSError, ValueError, KeyError, zipfile.BadZipFile):
        return JSONResponse({"error": "Non riesco ad aprire la ripresa. Riprova o scarica il kit Seedance."}, status_code=400)
    finally:
        temporary.unlink(missing_ok=True)


@app.post("/reel-blender/drafts/{draft_id}/previews", status_code=201)
async def blender_upload_preview(
    draft_id: uuid.UUID,
    video: UploadFile = File(...),
    kind: Literal["shot", "montage"] = Form(default="shot"),
    shot_index: int | None = Form(default=None, ge=0),
):
    draft = _read_blender_draft(draft_id)
    if draft is None or not draft.get("package"):
        await video.close()
        return JSONResponse({"error": "Prepara prima il pacchetto di regia."}, status_code=409)
    if kind == "shot" and shot_index is not None and shot_index >= len(draft["package"].get("shots", [])):
        await video.close()
        return JSONResponse({"error": "Inquadratura non trovata nel copione."}, status_code=400)
    filename = (video.filename or "").replace(chr(92), "/").split("/")[-1]
    if Path(filename).suffix.lower() != ".mp4":
        await video.close()
        return JSONResponse({"error": "Carica un MP4 esportato da Blender."}, status_code=400)

    preview_id = uuid.uuid4()
    target = _blender_preview_path(draft_id, preview_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    # Il temporaneo sta nello stesso volume del video definitivo.
    temporary = target.with_suffix(".upload.mp4")
    try:
        await _save_upload(video, temporary, MAX_CLIP_BYTES)
        width, height = await asyncio.to_thread(reel_studio.probe_size, temporary)
        if width >= height:
            raise ValueError("Esporta la previsualizzazione in verticale 9:16.")
        seconds = await asyncio.to_thread(reel_studio.probe_duration, temporary)
        if not 0 < seconds <= 60:
            raise ValueError("Carica un video di durata fino a 60 secondi.")
        preview = {
            "id": str(preview_id), "filename": filename[:160], "kind": kind,
            **({"shot_index": shot_index} if kind == "shot" and shot_index is not None else {}),
            "duration_ms": round(seconds * 1000),
        }
        result = _record_blender_preview(draft_id, draft.get("package_revision"), preview, temporary)
        return result if isinstance(result, JSONResponse) else result[0]
    except ValueError as error:
        return JSONResponse({"error": str(error)}, status_code=400)
    except RuntimeError:
        return JSONResponse({"error": "Il video non è leggibile. Riprova con un MP4 H.264."}, status_code=400)
    finally:
        temporary.unlink(missing_ok=True)


@app.get("/reel-blender/drafts/{draft_id}/previews/{preview_id}/video")
def blender_preview_video(draft_id: uuid.UUID, preview_id: uuid.UUID, download: bool = False):
    draft = _read_blender_draft(draft_id)
    target = _blender_preview_path(draft_id, preview_id)
    preview = next((item for item in (draft or {}).get("previews", []) if item["id"] == str(preview_id)), None)
    if preview is None or not target.is_file():
        return JSONResponse({"error": "Previsualizzazione non trovata."}, status_code=404)
    return FileResponse(
        target,
        media_type="video/mp4",
        filename=preview["filename"] if download else None,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


class BlenderPreviewNote(BaseModel):
    time_ms: int = Field(ge=0)
    text: str = Field(max_length=1000)


class BlenderPreviewReview(BaseModel):
    note: BlenderPreviewNote | None = None
    status: Literal["to_review", "changes_requested", "approved"] | None = None


@app.put("/reel-blender/drafts/{draft_id}/previews/{preview_id}/review")
def blender_review_preview(draft_id: uuid.UUID, preview_id: uuid.UUID, body: BlenderPreviewReview):
    with _blender_lock:
        draft = _read_blender_draft(draft_id)
        previews = (draft or {}).get("previews", [])
        preview = next((item for item in previews if item["id"] == str(preview_id)), None)
        if not draft or preview is None:
            return JSONResponse({"error": "Previsualizzazione non trovata."}, status_code=404)
        if preview["package_revision"] != draft.get("package_revision"):
            return JSONResponse({"error": "Questa versione appartiene a un pacchetto precedente."}, status_code=409)
        if body.note:
            note = {"time_ms": body.note.time_ms, "text": body.note.text.strip()}
            if not note["text"] or note["time_ms"] > preview["duration_ms"]:
                return JSONResponse({"error": "Scrivi una nota con un timecode entro la durata del video."}, status_code=400)
            if note not in preview["notes"]:
                preview["notes"].append(note)
                preview["notes"].sort(key=lambda item: item["time_ms"])
        if body.status == "changes_requested" and not preview["notes"]:
            return JSONResponse({"error": "Aggiungi una nota per indicare cosa cambiare."}, status_code=400)
        if body.status:
            preview["status"] = body.status
        return _write_blender_draft(draft_id, draft)


def _higgsfield_preview(draft_id: uuid.UUID, preview_id: uuid.UUID) -> tuple[dict, dict]:
    draft = _read_blender_draft(draft_id)
    preview = next((item for item in (draft or {}).get("previews", []) if item["id"] == str(preview_id)), None)
    if not draft or not preview or not draft.get("package"):
        raise ValueError("Ripresa o regia non trovata.")
    if preview["kind"] != "shot" or preview["status"] != "approved" or preview["package_revision"] != draft.get("package_revision"):
        raise ValueError("Approva una singola ripresa del pacchetto attuale.")
    return draft, preview


def _higgsfield_shot_index(draft: dict, preview: dict, requested: int) -> int:
    index = preview.get("shot_index", requested)
    if index != requested or not 0 <= index < len(draft["package"].get("shots", [])):
        raise ValueError("Abbina la clip all’inquadratura del copione.")
    return index


@app.post("/reel-blender/drafts/{draft_id}/previews/{preview_id}/higgsfield/package")
def blender_higgsfield_package(draft_id: uuid.UUID, preview_id: uuid.UUID, body: BlenderShotChoice):
    folder = Path(tempfile.mkdtemp(prefix="monili-higgsfield-"))
    keep = False
    try:
        with _blender_lock:
            draft, preview = _higgsfield_preview(draft_id, preview_id)
            index = _higgsfield_shot_index(draft, preview, body.shot_index)
            photos = [
                Path(shutil.copyfile(_blender_photo_path(draft_id, uuid.UUID(photo["id"])), folder / f"foto-{number}.jpg"))
                for number, photo in enumerate(draft.get("photos", []), 1)
            ]
        if not photos:
            photo = _scheda_source_photo(draft["scheda_run_id"], folder)
            photos = [photo] if photo else []
        archive = reel_higgsfield_handoff.package(
            folder, _blender_preview_path(draft_id, preview_id), draft, preview, index, photos,
        )
        with _blender_lock:
            _, current_preview = _higgsfield_preview(draft_id, preview_id)
            if current_preview["package_revision"] != preview["package_revision"]:
                raise ValueError("La regia è cambiata. Riapri la ripresa da approvare.")
        keep = True
        return FileResponse(
            archive, filename=f"monili-higgsfield-shot-{index + 1:02d}.zip",
            media_type="application/zip", headers={"Cache-Control": "private, no-store"},
            background=BackgroundTask(shutil.rmtree, folder, ignore_errors=True),
        )
    except ValueError as error:
        return JSONResponse({"error": str(error)}, status_code=409)
    except (RuntimeError, OSError):
        return JSONResponse({"error": "Non riesco a preparare la clip per Higgsfield. Riprova con un MP4 H.264 valido."}, status_code=400)
    finally:
        if not keep:
            shutil.rmtree(folder, ignore_errors=True)


def _higgsfield_result_path(draft_id: uuid.UUID, result_id: uuid.UUID) -> Path:
    return _blender_drafts_dir() / str(draft_id) / "higgsfield" / f"{result_id}.mp4"


@app.post("/reel-blender/drafts/{draft_id}/previews/{preview_id}/higgsfield/results", status_code=201)
async def blender_higgsfield_result(
    draft_id: uuid.UUID, preview_id: uuid.UUID,
    video: UploadFile = File(...), shot_index: int = Form(..., ge=0),
):
    filename = (video.filename or "").replace(chr(92), "/").split("/")[-1]
    if Path(filename).suffix.lower() != ".mp4":
        await video.close()
        return JSONResponse({"error": "Carica il risultato Higgsfield in formato MP4."}, status_code=400)
    try:
        draft, preview = _higgsfield_preview(draft_id, preview_id)
        index = _higgsfield_shot_index(draft, preview, shot_index)
    except ValueError as error:
        await video.close()
        return JSONResponse({"error": str(error)}, status_code=409)

    result_id = uuid.uuid4()
    target = _higgsfield_result_path(draft_id, result_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".upload.mp4")
    try:
        await _save_upload(video, temporary, MAX_CLIP_BYTES)
        width, height = await asyncio.to_thread(reel_studio.probe_size, temporary)
        seconds = await asyncio.to_thread(reel_studio.probe_duration, temporary)
        if width >= height or not 0 < seconds <= 60:
            return JSONResponse({"error": "Carica una clip verticale MP4 fino a 60 secondi."}, status_code=400)
        with _blender_lock:
            try:
                latest, latest_preview = _higgsfield_preview(draft_id, preview_id)
                index = _higgsfield_shot_index(latest, latest_preview, index)
                if latest_preview["package_revision"] != preview["package_revision"]:
                    raise ValueError("La regia è cambiata. Riapri la ripresa da approvare.")
            except ValueError as error:
                return JSONResponse({"error": str(error)}, status_code=409)
            result = {
                "id": str(result_id), "filename": filename[:160],
                "duration_ms": round(seconds * 1000), "shot_index": index,
            }
            latest_preview["shot_index"] = index
            latest_preview["higgsfield_results"] = [result, *latest_preview.get("higgsfield_results", [])]
            temporary.replace(target)
            try:
                return _write_blender_draft(draft_id, latest)
            except OSError:
                target.unlink(missing_ok=True)
                raise
    except ValueError as error:
        return JSONResponse({"error": str(error)}, status_code=400)
    except RuntimeError:
        return JSONResponse({"error": "Il risultato Higgsfield non è leggibile."}, status_code=400)
    finally:
        temporary.unlink(missing_ok=True)


@app.get("/reel-blender/drafts/{draft_id}/previews/{preview_id}/higgsfield/results/{result_id}")
def blender_higgsfield_result_video(draft_id: uuid.UUID, preview_id: uuid.UUID, result_id: uuid.UUID):
    draft = _read_blender_draft(draft_id)
    preview = next((item for item in (draft or {}).get("previews", []) if item["id"] == str(preview_id)), None)
    target = _higgsfield_result_path(draft_id, result_id)
    if not target.is_file() or not any(result["id"] == str(result_id) for result in (preview or {}).get("higgsfield_results", [])):
        return JSONResponse({"error": "Risultato Higgsfield non trovato."}, status_code=404)
    return FileResponse(target, media_type="video/mp4", headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@app.post("/reel/create")
async def reel_create(
    photos: list[UploadFile] = File(default=[]),
    clips: list[UploadFile] = File(default=[]),
    brief: str = Form(default=""),
    format: str = Form(default="reel"),
    target_seconds: int = Form(default=0),
    video_model: str = Form(default=""),
    keyframe_model: str = Form(default=""),
    text_model: str = Form(default=DEFAULT_OPENROUTER_TEXT_MODEL),
    recipe: str = Form(default=""),
    poster_cover: bool = Form(default=True),
    scheda_run_id: str = Form(default=""),
    piano_ref: str = Form(default="", alias="piano"),
):
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return JSONResponse({"error": "OPENROUTER_API_KEY non configurata nel backend."}, status_code=400)
    photos = [p for p in photos if p and p.filename][:MAX_REEL_PHOTOS]
    clips = [c for c in clips if c and c.filename][:MAX_REEL_CLIPS]
    if not photos and not scheda_run_id.strip():
        return JSONResponse({"error": "Carica almeno una foto del prodotto."}, status_code=400)

    reel_id = reel_studio.new_reel_id()
    input_dir = reel_studio.reel_dir(reel_id) / "input"
    input_dir.mkdir(parents=True, exist_ok=True)
    photo_paths: list[Path] = []
    if not photos:
        # Reel partito dalla scheda senza foto nuove: si usa la foto della scheda.
        source = _scheda_source_photo(scheda_run_id, input_dir)
        if not source:
            return JSONResponse({"error": "Non trovo la foto della scheda: carica una foto del prodotto."}, status_code=400)
        photo_paths.append(source)
    clip_paths: list[Path] = []
    try:
        for index, upload in enumerate(photos):
            content_type = (upload.content_type or "").lower().strip()
            ext = Path(upload.filename or "").suffix.lower()
            if not _is_supported_upload(content_type, ext):
                raise ValueError(f"Foto non supportata: {upload.filename}. Usa JPG, PNG, WEBP o HEIC.")
            if ext not in ALLOWED_IMAGE_EXTENSIONS:
                ext = MIME_TO_EXT.get(content_type, ".jpg")
            target = input_dir / f"photo_{index + 1}{ext}"
            await _save_upload(upload, target, MAX_UPLOAD_BYTES)
            if target.suffix.lower() in HEIC_EXTENSIONS:
                target = _convert_heic_to_jpeg(target)
            photo_paths.append(target)
        for index, upload in enumerate(clips):
            content_type = (upload.content_type or "").lower().strip()
            ext = Path(upload.filename or "").suffix.lower()
            if ext not in ALLOWED_CLIP_EXTENSIONS and content_type not in ALLOWED_CLIP_CONTENT_TYPES:
                raise ValueError(f"Clip non supportata: {upload.filename}. Usa MP4 o MOV.")
            target = input_dir / f"clip_{index + 1}{ext if ext in ALLOWED_CLIP_EXTENSIONS else '.mp4'}"
            await _save_upload(upload, target, MAX_CLIP_BYTES)
            clip_paths.append(target)
    except (ValueError, RuntimeError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    woman, woman_reference = _scheda_woman(scheda_run_id, input_dir)
    # the kind of piece chosen (or worked out) in the Scheda pezzo: the Reel must not guess it again
    scheda_results = ((_find_mission_payload(scheda_run_id) or {}).get("results") or {}) if scheda_run_id.strip() else {}

    state = await asyncio.to_thread(
        reel_studio.create_reel,
        reel_id,
        photo_paths,
        clip_paths,
        brief,
        format,
        target_seconds,
        video_model,
        keyframe_model,
        text_model,
        recipe,
        poster_cover,
        woman,
        woman_reference,
        scheda_run_id.strip() if woman or woman_reference or _find_manifest_by_run_id(scheda_run_id) else "",
        categorie.valid_subtype(scheda_results.get("subtype")),
        categorie.valid_cut(scheda_results.get("garment_cut")),
    )
    _piano_link_reel(piano_ref, reel_id)
    asyncio.create_task(asyncio.to_thread(reel_studio.plan_reel, reel_id, api_key))
    return _public_reel(state)


@app.post("/reel/import")
async def reel_import(
    video: UploadFile = File(...),
    title: str = Form(default=""),
    note: str = Form(default=""),
    add_closing: bool = Form(default=True),
    text_model: str = Form(default=DEFAULT_OPENROUTER_TEXT_MODEL),
    scheda_run_id: str = Form(default=""),
    graphics: bool = Form(default=False),
    price: str = Form(default=""),
    location: str = Form(default=""),
    detail: str = Form(default=""),
    hook: str = Form(default=""),
    story: bool = Form(default=False),
    keep_audio: bool = Form(default=False),
    as_is: bool = Form(default=False),
    graphics_style: str = Form(default="auto"),
):
    """Video già pronto (Gemini/Veo, telefono): diventa un Reel finito, con chiusura, copertina e testi.
    Con as_is il video resta com'è e l'AI lo guarda per scrivere solo caption, hashtag e primo commento."""
    content_type = (video.content_type or "").lower().strip()
    ext = Path(video.filename or "").suffix.lower()
    if ext not in ALLOWED_CLIP_EXTENSIONS and content_type not in ALLOWED_CLIP_CONTENT_TYPES:
        return JSONResponse({"error": f"Video non supportato: {video.filename}. Usa MP4 o MOV."}, status_code=400)
    reel_id = reel_studio.new_reel_id()
    target = reel_studio.reel_dir(reel_id) / "input" / f"video{ext if ext in ALLOWED_CLIP_EXTENSIONS else '.mp4'}"
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        await _save_upload(video, target, MAX_CLIP_BYTES)
        state = await asyncio.to_thread(
            reel_studio.import_external_video,
            reel_id,
            target,
            title,
            note,
            add_closing,
            os.environ.get("OPENROUTER_API_KEY", "").strip(),
            text_model,
            scheda_run_id.strip() if scheda_run_id.strip() and _find_manifest_by_run_id(scheda_run_id.strip()) else "",
            graphics and not as_is and remotion_graphics.is_available(),
            price,
            location,
            detail,
            hook,
            story,
            keep_audio,
            as_is,
            graphics_style,
        )
    except (ValueError, RuntimeError, fucina_codex.CodexError) as exc:
        if not reel_studio.load_state(reel_id):
            shutil.rmtree(reel_studio.reel_dir(reel_id), ignore_errors=True)
        return JSONResponse({"error": str(exc)}, status_code=400)
    return _public_reel(state)


@app.delete("/reel/{reel_id}")
def reel_delete(reel_id: str):
    """Toglie il Reel dall'archivio spostandolo nel cestino dello Studio (non e' una cancellazione definitiva).
    Instagram e la scheda del pezzo non vengono toccati."""
    reel_id = reel_id.strip()
    folder = reel_studio.reel_dir(reel_id)
    if not reel_id or folder.resolve().parent != reel_studio.REELS_ROOT.resolve() or not folder.is_dir():
        return JSONResponse({"error": "Reel non trovato"}, status_code=404)
    state = reel_studio.load_state(reel_id) or {}
    if state.get("status") in ("planning", "rendering"):
        return JSONResponse({"error": "Il Reel e' in lavorazione: aspetta che finisca"}, status_code=409)
    TRASH_DIR.mkdir(parents=True, exist_ok=True)
    target = TRASH_DIR / f"reel-{folder.name}"
    suffix = 2
    while target.exists():
        target = TRASH_DIR / f"reel-{folder.name}-{suffix}"
        suffix += 1
    shutil.move(str(folder), str(target))
    return {"deleted": reel_id, "moved_to": f"cestino/{target.name}"}


@app.get("/reel/{reel_id}")
def reel_get(reel_id: str):
    state = reel_studio.load_state(reel_id)
    if not state:
        return JSONResponse({"error": "Reel non trovato"}, status_code=404)
    return _public_reel(state)


@app.get("/instagram/status")
def instagram_status():
    """Zernio è configurato? Instagram è collegato? (Serve per mostrare il pulsante Pubblica.)"""
    if not zernio.configured():
        return {"configured": False, "connected": False}
    try:
        account = zernio.instagram_account()
    except zernio.ZernioError as error:
        return {"configured": True, "connected": False, "error": str(error)}
    return {"configured": True, "connected": bool(account), "username": (account or {}).get("username", "")}


@app.get("/instagram/connect")
def instagram_connect():
    """Il link per collegare Instagram a Zernio (si apre una volta sola)."""
    try:
        return {"url": zernio.connect_url()}
    except zernio.ZernioError as error:
        return JSONResponse({"error": str(error)}, status_code=502)


class InstagramPublish(BaseModel):
    kind: Literal["reel", "story"]
    caption: str = Field(default="", max_length=5000)
    first_comment: str = Field(default="", max_length=2200)
    ai_generated: bool = False
    confirm: bool = False
    # Vuoto = subito. Altrimenti data e ora italiane, come le dà il campo data/ora del browser (AAAA-MM-GGTHH:MM).
    scheduled_for: str = Field(default="", max_length=25)


_REEL_ID = re.compile(r"^[A-Za-z0-9_-]{4,64}$")
SCHEDULE_MIN_AHEAD = timedelta(minutes=10)
SCHEDULE_MAX_AHEAD = timedelta(days=60)


def _schedule_time(value: str, now: datetime | None = None) -> str:
    """Controlla l'ora scelta (ora italiana: lo Studio gira sul PC del negozio) e la scrive come la vuole Zernio."""
    value = value.strip()
    if not value:
        return ""
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("Data e ora non valide.") from None
    if moment.tzinfo is not None:
        raise ValueError("Indica l'ora italiana senza fuso orario.")
    now = now or datetime.now()
    if moment < now + SCHEDULE_MIN_AHEAD:
        raise ValueError("Scegli un orario fra almeno 10 minuti. Per farlo uscire adesso usa «Pubblica ora».")
    if moment > now + SCHEDULE_MAX_AHEAD:
        raise ValueError("Si può programmare al massimo 60 giorni avanti.")
    return moment.replace(second=0, microsecond=0).isoformat(timespec="seconds")




@app.get("/reel/{reel_id}/instagram")
def reel_instagram_state(reel_id: str):
    state = reel_studio.load_state(reel_id) if _REEL_ID.match(reel_id) else None
    if not state:
        return JSONResponse({"error": "Reel non trovato"}, status_code=404)
    return state.get("instagram", {})


@app.post("/reel/{reel_id}/instagram")
def reel_instagram_publish(reel_id: str, body: InstagramPublish):
    """Pubblica il Reel (o la Storia) sull'account Instagram collegato a Zernio. Solo dopo la conferma di Matteo."""
    if not body.confirm:
        return JSONResponse({"error": "Serve la conferma prima di pubblicare su Instagram."}, status_code=400)
    if body.scheduled_for and body.kind != "reel":
        return JSONResponse({"error": "Per ora si possono programmare solo i Reel: le Storie escono subito."}, status_code=400)
    try:
        scheduled_for = _schedule_time(body.scheduled_for)
    except ValueError as error:
        return JSONResponse({"error": str(error)}, status_code=400)
    state = reel_studio.load_state(reel_id) if _REEL_ID.match(reel_id) else None
    if not state:
        return JSONResponse({"error": "Reel non trovato"}, status_code=404)
    results = state.get("results") or {}
    relative = results.get("story_video" if body.kind == "story" else "final_video")
    if not relative:
        return JSONResponse({"error": "Questo Reel non ha ancora il video pronto."}, status_code=409)
    root = reel_studio.OUTPUT_ROOT.resolve()
    video = (root / relative).resolve()
    if root not in video.parents:
        return JSONResponse({"error": "Video non valido."}, status_code=400)
    previous = (state.get("instagram") or {}).get(body.kind) or {}
    if previous.get("status") in ("publishing", "published", "scheduled"):
        return JSONResponse({"error": "Questo video è già stato mandato a Instagram.", **previous}, status_code=409)
    try:
        sent = zernio.publish(body.kind, reel_id, video, body.caption, body.first_comment, body.ai_generated, scheduled_for)
    except zernio.ZernioError as error:
        return JSONResponse({"error": str(error)}, status_code=502)
    record = {**sent, "at": datetime.now().isoformat(timespec="seconds"), "url": ""}
    if scheduled_for:
        record["scheduled_for"] = scheduled_for
    reel_studio._mutate(reel_id, lambda current: current.setdefault("instagram", {}).__setitem__(body.kind, record))
    return record


@app.get("/reel/{reel_id}/instagram/{kind}/status")
def reel_instagram_status(reel_id: str, kind: Literal["reel", "story"]):
    """Controlla a che punto è la pubblicazione e salva il link quando è online."""
    state = reel_studio.load_state(reel_id) if _REEL_ID.match(reel_id) else None
    record = ((state or {}).get("instagram") or {}).get(kind)
    if not record or not record.get("post_id"):
        return JSONResponse({"error": "Nessuna pubblicazione per questo video."}, status_code=404)
    try:
        live = zernio.post_status(record["post_id"])
    except zernio.ZernioError as error:
        return JSONResponse({"error": str(error)}, status_code=502)
    updated = {**record, "status": live["status"] or record["status"], "url": live["url"], "error": live["error"]}
    reel_studio._mutate(reel_id, lambda current: current.setdefault("instagram", {}).__setitem__(kind, updated))
    return updated


@app.put("/reel/{reel_id}/storyboard")
async def reel_update_storyboard(reel_id: str, body: dict):
    storyboard = body.get("storyboard") if isinstance(body, dict) else None
    if not isinstance(storyboard, dict):
        return JSONResponse({"error": "Storyboard mancante."}, status_code=400)
    try:
        state = await asyncio.to_thread(
            reel_studio.update_storyboard, reel_id, storyboard, str(body.get("video_model") or "")
        )
    except (ValueError, RuntimeError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    return _public_reel(state)


@app.post("/reel/{reel_id}/render")
async def reel_render(reel_id: str, body: dict | None = None):
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return JSONResponse({"error": "OPENROUTER_API_KEY non configurata nel backend."}, status_code=400)
    state = reel_studio.load_state(reel_id)
    if not state:
        return JSONResponse({"error": "Reel non trovato"}, status_code=404)
    estimate = state.get("estimate") or {}
    confirmed = isinstance(body, dict) and bool(body.get("confirm_over_budget"))
    if estimate.get("over_budget") and not confirmed:
        return JSONResponse(
            {"error": f"Costo stimato {estimate.get('total_eur')} EUR sopra il budget di {estimate.get('budget_eur')} EUR. Conferma per procedere."},
            status_code=409,
        )
    try:
        state = reel_studio.start_render(reel_id)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    asyncio.create_task(asyncio.to_thread(reel_studio.render_reel, reel_id, api_key))
    return _public_reel(state)



# ── REEL → SITO VETRINA ──────────────────────────────────────────────────────
def _showcase_site_url() -> str:
    """Indirizzo del sito, dedotto dall'ingest delle schede (https://sito/api/ingest/... -> https://sito)."""
    fiche_url = os.environ.get("SHOWCASE_INGEST_URL", "").strip()
    return re.sub(r"/api/ingest/.*$", "", fiche_url) if fiche_url else ""


def _reel_ingest_url() -> str:
    """Indirizzo dell'ingest dei Reel: quello delle schede con /reel al posto del finale."""
    explicit = os.environ.get("SHOWCASE_REEL_INGEST_URL", "").strip()
    if explicit:
        return explicit
    fiche_url = os.environ.get("SHOWCASE_INGEST_URL", "").strip()
    if not fiche_url:
        return ""
    return re.sub(r"/ingest/[^/]+/?$", "/ingest/reel", fiche_url)


def _send_reel_to_showcase(meta: dict, video: Path, poster: Path) -> dict:
    url = _reel_ingest_url()
    if not url:
        return {"ok": False, "status_code": None, "error": "SHOWCASE_INGEST_URL non configurata."}
    headers = {}
    token = os.environ.get("SHOWCASE_ADMIN_TOKEN", "").strip()
    if token:
        headers["x-admin-token"] = token
    try:
        with video.open("rb") as video_file, poster.open("rb") as poster_file:
            response = requests.post(
                url,
                headers=headers,
                data={"meta": json.dumps(meta, ensure_ascii=False)},
                files={
                    "video": ("reel.mp4", video_file, "video/mp4"),
                    "poster": (poster.name, poster_file, "image/jpeg"),
                },
                timeout=max(SHOWCASE_INGEST_TIMEOUT_SECONDS, 120),
            )
        try:
            body = response.json()
        except Exception:
            body = None
        if response.status_code >= 400:
            message = body.get("error") if isinstance(body, dict) else None
            return {"ok": False, "status_code": response.status_code, "error": message or response.text[:400]}
        return {"ok": True, "status_code": response.status_code, "body": body}
    except Exception as exc:
        return {"ok": False, "status_code": None, "error": str(exc)}


@app.get("/showcase/products")
def showcase_products(limit: int = 30):
    """Pezzi già inviati al sito dallo Studio (più recenti prima): a uno di questi si collega un Reel."""
    items = []
    for path in SHOWCASE_DRAFTS_DIR.glob("showcase-*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if data.get("product_id"):
            items.append(
                {
                    "product_id": data["product_id"],
                    "title": data.get("product_title") or data["product_id"],
                    "run_id": data.get("run_id", ""),
                    "created_at": data.get("created_at", ""),
                }
            )
    items.sort(key=lambda item: item["created_at"], reverse=True)
    return {"items": items[:limit]}


def _prepare_reel_for_showcase(reel_id: str, state: dict) -> tuple[dict, Path, Path]:
    results = state.get("results") or {}
    if state.get("status") != "done" or not results.get("final_video"):
        raise ValueError("Il Reel non è ancora pronto.")
    if results.get("preview_only"):
        raise ValueError("Questa è solo un'anteprima senza Higgsfield: non si pubblica sul sito.")
    web_dir = reel_studio.reel_dir(reel_id) / "web"
    video = reel_studio.make_web_video(reel_studio._abs(results["final_video"]), web_dir / "reel.mp4")
    poster_source = reel_studio._abs(results.get("cover") or results.get("cover_plain") or state["photos"][0])
    poster = reel_studio.make_web_poster(poster_source, web_dir / "poster.jpg")
    storyboard = state.get("storyboard") or {}
    copy = results.get("copy") or {}
    return (
        {
            "id": _slugify(f"reel-{reel_id}"),
            "title": str(storyboard.get("title") or "Reel I Monili")[:120],
            "caption": str(copy.get("caption_short") or "")[:600],
            "duration_sec": reel_studio.probe_duration(video),
            "run_id": reel_id,
            # Ogni Reel del Studio (non anteprima) è un video generato dall'IA: il sito mostra la sigla «AI».
            "aiGenerated": True,
        },
        video,
        poster,
    )


@app.post("/reel/{reel_id}/showcase/publish")
async def reel_showcase_publish(reel_id: str, body: dict | None = None):
    if not _reel_ingest_url():
        return JSONResponse(
            {"error": "Invio disattivato: l'indirizzo del sito vetrina Monili deve essere configurato."}, status_code=503
        )
    state = reel_studio.load_state(reel_id)
    if not state:
        return JSONResponse({"error": "Reel non trovato"}, status_code=404)
    product_id = str((body or {}).get("product_id") or "").strip()
    try:
        meta, video, poster = await asyncio.to_thread(_prepare_reel_for_showcase, reel_id, state)
    except (ValueError, RuntimeError) as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    if product_id:
        meta["product_id"] = product_id
    result = await asyncio.to_thread(_send_reel_to_showcase, meta, video, poster)
    if not result.get("ok"):
        return JSONResponse(
            {"error": result.get("error") or "Invio al sito non riuscito.", "details": result},
            status_code=502 if result.get("status_code") is None else int(result["status_code"]),
        )

    def _mark(s: dict):
        s["showcase"] = {
            "reel_id": meta["id"],
            "product_id": meta.get("product_id"),
            "sent_at": datetime.now().isoformat(),
            "video_bytes": video.stat().st_size,
        }

    reel_studio._mutate(reel_id, _mark)
    return {"ok": True, "reel_id": meta["id"], "product_id": meta.get("product_id"), "video_bytes": video.stat().st_size}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)


# -- Post Instagram con testo (PRD prompt completi, T5) ----------------------------------------------------------
import post_grafica  # noqa: E402
from piece_code import add_reference, piece_code  # noqa: E402

POST_PHOTO_MAX_BYTES = 25 * 1024 * 1024


def _post_context(run_id: str) -> dict | JSONResponse:
    """The piece's folder, its real photo, price, reference, type and texts: everything a post needs."""
    payload = _find_mission_payload(run_id)
    results = (payload or {}).get("results") or {}
    output_name = str(results.get("output_dir") or "").strip()
    output_dir = OUTPUT_DIR / output_name if output_name else None
    if not payload or not output_dir or not output_dir.is_dir():
        return JSONResponse({"error": "Pezzo non trovato"}, status_code=404)
    real = output_dir / "07_SHOWCASE" / REAL_PHOTO_NAME
    source = Path(str(payload.get("source_photo") or ""))
    product = real if real.is_file() else source if source.is_file() and source.suffix.lower() not in HEIC_EXTENSIONS else None
    # Decision D1 (Matteo, 20/11/2026): the real price of the piece, the one written in the Scheda pezzo
    price, location = "", ""
    try:
        snapshot = json.loads((SHOWCASE_DRAFTS_DIR / f"showcase-{run_id}.json").read_text(encoding="utf-8")).get("snapshot") or {}
        price, location = str(snapshot.get("price") or ""), str(snapshot.get("location") or "")
    except (OSError, ValueError):
        pass
    price = price or _price_from_brief(str(payload.get("brief", "")))
    try:
        analisi = (output_dir / "01_ANALISI" / "product_card.md").read_text(encoding="utf-8")
    except OSError:
        analisi = ""
    try:
        styling = json.loads((output_dir / "02_PIANO" / "scheda_plan.json").read_text(encoding="utf-8")).get("styling", "")
    except (OSError, ValueError):
        styling = ""
    return {
        "output_dir": output_dir,
        "product": product,
        "price": price,
        "location": location,
        "reference": piece_code(run_id),
        "subtype": categorie.valid_subtype(results.get("subtype")),
        "cut": categorie.valid_cut(results.get("garment_cut")),
        "analisi": analisi,
        "styling": styling,
    }


def _post_public(entry: dict) -> dict:
    return {**entry, "files": [{"src": src, "aiGenerated": entry.get("aiGenerated", False)} for src in entry.get("files", [])]}


@app.get("/missions/{run_id}/post")
def post_list(run_id: str):
    context = _post_context(run_id)
    if isinstance(context, JSONResponse):
        return context
    return {
        "items": [_post_public(item) for item in post_grafica.list_posts(context["output_dir"])],
        "price": post_grafica.format_price(context["price"]),
        "reference": context["reference"],
        "location": context["location"],
        "models": list(post_grafica.POST_MODELS),
        "themes": post_grafica.CAROUSEL_THEMES,
    }


@app.post("/missions/{run_id}/post/etichette")
async def post_labels(run_id: str, foto: UploadFile = File(...), items: str = Form(default="[]"), formato: str = Form(default="post")):
    """Outfit con prezzi: a REAL flat-lay photo, the tags drawn by the code. No AI, so no "Info sull'AI" label."""
    context = _post_context(run_id)
    if isinstance(context, JSONResponse):
        return context
    try:
        pieces = post_grafica.normalize_items(json.loads(items or "[]"))
    except ValueError as error:
        return JSONResponse({"error": str(error)}, status_code=400)
    if not pieces:
        return JSONResponse({"error": "Scrivi almeno un pezzo con il nome."}, status_code=400)
    data = await foto.read()
    if len(data) > POST_PHOTO_MAX_BYTES:
        return JSONResponse({"error": "Foto troppo grande."}, status_code=413)
    try:
        with Image.open(io.BytesIO(data)) as photo:
            image = post_grafica.label_post(photo, pieces, formato)
    except Exception as error:
        return JSONResponse({"error": f"Non riesco a leggere la foto: {error}"}, status_code=400)
    destination = post_grafica.new_name(context["output_dir"], "etichette")
    image.save(destination, "JPEG", quality=90, optimize=True)
    entry = post_grafica.add_post(context["output_dir"], {
        "kind": "etichette",
        "files": [_relative_to_output(destination)],
        "aiGenerated": False,
        "model": "",
        "items": pieces,
    })
    return _post_public(entry)


@app.post("/missions/{run_id}/post/titolo")
async def post_title(run_id: str, body: dict):
    """Titolo editoriale ("titolo") or look with the testimonial ("look"): AI image from the real photo, the title
    read back and checked, logo and price drawn by the code."""
    context = _post_context(run_id)
    if isinstance(context, JSONResponse):
        return context
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return JSONResponse({"error": "OPENROUTER_API_KEY non configurata nel backend locale."}, status_code=400)
    if not context["product"]:
        return JSONResponse({"error": "Manca la foto vera del pezzo."}, status_code=400)
    kind = "look" if body.get("kind") == "look" else "titolo"
    fmt = "storia" if body.get("formato") == "storia" else "post"
    model = str(body.get("model") or post_grafica.DEFAULT_POST_MODEL)
    text_model = str(body.get("text_model") or DEFAULT_OPENROUTER_TEXT_MODEL)

    def work() -> dict:
        import casting

        destination = post_grafica.new_name(context["output_dir"], kind)
        result = post_grafica.make_ai_post(
            api_key, text_model, kind, str(body.get("title", "")), str(body.get("subtitle", "")), context["product"],
            destination, model, context["subtype"], context["cut"],
            # the price typed in the post form wins; otherwise the scheda's (decision D1)
            price=(str(body.get("price") or "").strip() or context["price"]) if body.get("show_price", True) else "",
            reference=f"Rif. {context['reference']}" if context["reference"] else "", fmt=fmt,
            woman_refs=casting.testimonial_photos() if kind == "look" else [],
        )
        return post_grafica.add_post(context["output_dir"], {
            "kind": kind,
            "format": fmt,
            "files": [_relative_to_output(destination)],
            "aiGenerated": True,
            "model": result["model"],
            "text_written_by": result["text_written_by"],
            "text_problems": [p for check in result["checks"] for p in check["problems"]],
            "title": str(body.get("title", "")),
            "subtitle": str(body.get("subtitle", "")),
        })

    try:
        entry = await asyncio.to_thread(work)
    except ValueError as error:
        return JSONResponse({"error": str(error)}, status_code=400)
    except Exception as error:
        return JSONResponse({"error": f"Post non riuscito: {error}"}, status_code=502)
    return _post_public(entry)


@app.post("/missions/{run_id}/post/carosello")
async def post_carousel(run_id: str, body: dict):
    """3 slides with the same scene and the same type, one caption (decision D3: the attached looks are a carousel)."""
    context = _post_context(run_id)
    if isinstance(context, JSONResponse):
        return context
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        return JSONResponse({"error": "OPENROUTER_API_KEY non configurata nel backend locale."}, status_code=400)
    if not context["product"]:
        return JSONResponse({"error": "Manca la foto vera del pezzo."}, status_code=400)
    theme = str(body.get("theme") or "tre-modi")
    model = str(body.get("model") or post_grafica.DEFAULT_POST_MODEL)
    model = model if model in post_grafica.POST_MODELS else post_grafica.DEFAULT_POST_MODEL
    text_model = str(body.get("text_model") or DEFAULT_OPENROUTER_TEXT_MODEL)

    def work() -> dict:
        import casting
        import main as studio_main

        raw = studio_main.generate_text_with_openrouter(
            api_key, text_model,
            post_grafica.carousel_plan_prompt(theme, context["analisi"], context["styling"], context["subtype"]),
            image_path=context["product"], max_tokens=1400,
        )
        plan = studio_main.extract_json_object(raw)
        slides = [s for s in (plan.get("slides") or []) if isinstance(s, dict) and s.get("prompt_en")][:3]
        if len(slides) < 3:
            raise RuntimeError("L'AI non ha preparato le 3 slide.")
        refs = casting.testimonial_photos()
        files = []
        for index, slide in enumerate(slides, start=1):
            prompt = post_grafica.carousel_slide_prompt(
                str(plan.get("scena_en", "")), str(slide["prompt_en"]), index, context["subtype"], context["cut"], model, len(refs)
            )
            destination = post_grafica.new_name(context["output_dir"], "carosello", index)
            raw_path = destination.with_name(destination.stem + "_raw.png")
            reel_kit.generate_image_multi(api_key, post_grafica.POST_MODELS[model], prompt, refs + [context["product"]], raw_path, aspect_ratio="4:5")
            with Image.open(raw_path) as generated:
                image = post_grafica._fit(generated, post_grafica.POST_SIZE)
            title = post_grafica.clean_text(slide.get("titolo"), 40) or f"Look {index}"
            post_grafica.slide_caption(image, index, len(slides), title).save(destination, "JPEG", quality=90, optimize=True)
            raw_path.unlink(missing_ok=True)
            files.append(_relative_to_output(destination))
        caption = str(plan.get("caption", "")).strip()
        if "te lo mettiamo da parte" in caption.lower():
            caption = caption.replace("te lo mettiamo da parte", "ti diciamo se è disponibile")
        if context["reference"]:
            caption = add_reference(caption, context["reference"])
        return post_grafica.add_post(context["output_dir"], {
            "kind": "carosello",
            "theme": theme,
            "files": files,
            "aiGenerated": True,
            "model": model,
            "caption": caption,
            "slide_titles": [str(s.get("titolo", "")) for s in slides],
        })

    try:
        entry = await asyncio.to_thread(work)
    except ValueError as error:
        return JSONResponse({"error": str(error)}, status_code=400)
    except Exception as error:
        return JSONResponse({"error": f"Carosello non riuscito: {error}"}, status_code=502)
    return _post_public(entry)
