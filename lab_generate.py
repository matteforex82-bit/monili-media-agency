"""
lab_generate.py - Fucina dei prompt: la foto si crea direttamente su Higgsfield con l'MCP e i crediti dell'abbonamento
di Matteo (mai l'API a pagamento). Lo fa Codex, il programma già installato sul PC, collegato al server MCP
`higgsfield` (codex mcp add higgsfield --url https://mcp.higgsfield.ai/mcp, poi login una tantum).

Codex carica le foto vere (e i ritratti di Aurora per le indossate) come riferimenti, stima il costo, genera una foto e
risponde con una riga JSON; lo Studio scarica il file e lo salva come risultato della prova.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path

import requests

import fucina_codex

MCP_NAME = "higgsfield"
MAX_SIDE = 2048
MAX_REFERENCES = 4  # la ricerca: da 2 a 4 riferimenti in tutto, compresi i ritratti
TIMEOUT_SECONDS = int(os.environ.get("LAB_GENERATE_TIMEOUT_SECONDS", "600"))
MAX_CREDITS = float(os.environ.get("LAB_GENERATE_MAX_CREDITS", "8"))  # sopra questa stima Codex si ferma
# il modello scelto nella Fucina -> l'id nel catalogo Higgsfield (Codex può correggerlo con models_explore)
MODEL_IDS = {"Seedream": "seedream_5_5", "Nano Banana": "nano_banana_pro", "GPT Image": "gpt_image_2_6"}
APPROVED_TOOLS = (
    "models_explore", "media_upload", "media_confirm", "estimate_image_cost", "generate_image", "jobs_wait",
    "show_characters", "elements_search",
)
AURORA_SOUL_ID = os.environ.get("AURORA_SOUL_ID", "62eaca16-7d47-4e8b-ab62-6195fa4a8abe")  # Soul ID «Monili-Aurora»
ELEMENT_MODELS = ("nano_banana_pro", "nano_banana_2", "gpt_image_2_6", "gpt_image_2_6_flare")  # accettano l'Element di Aurora
AURORA_ELEMENT_NAME = "Modella-Monili-Denti"
AURORA_ELEMENT_ID = os.environ.get("AURORA_ELEMENT_ID", "de984903-40c7-4873-b6af-24711d03c1a5")
ASPECT = os.environ.get("LAB_GENERATE_ASPECT", "3:4")

_running: set[str] = set()
_running_lock = threading.Lock()


class GenerateError(RuntimeError):
    """Un errore da mostrare a Matteo così com'è."""


def claim(key: str) -> bool:
    """Una sola generazione alla volta per la stessa foto: un doppio clic non deve costare due volte."""
    with _running_lock:
        if key in _running:
            return False
        _running.add(key)
        return True


def release(key: str) -> None:
    with _running_lock:
        _running.discard(key)


def model_id_for(lab_model: str) -> str:
    return MODEL_IDS.get((lab_model or "").strip(), "")


ALLOWED_IDS = {"seedream_5_5": "Seedream", "nano_banana_pro": "Nano Banana", "nano_banana_2": "Nano Banana", "gpt_image_2_6": "GPT Image", "soul_2": "Altro"}


def woman_mode(model_id: str) -> str:
    """How Aurora reaches the model: her Soul ID, her Element, or her portrait photos as references."""
    if model_id.startswith("soul"):
        return "soul"
    return "element" if model_id in ELEMENT_MODELS else "portraits"


def mcp_connected() -> bool:
    """Il server MCP di Higgsfield è registrato in Codex (il login vero lo verifica la generazione)."""
    try:
        text = (fucina_codex.CODEX_HOME / "config.toml").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return re.search(rf"^\[mcp_servers\.{MCP_NAME}\]", text, re.MULTILINE) is not None


def status() -> dict:
    return {"codex": bool(fucina_codex.executable()), "mcp": mcp_connected()}


def split_references(shot: str, text: str, woman_token: str, faces: list[Path], products: list[Path]) -> tuple[list[Path], list[Path]]:
    """Which references go to the model: Aurora's portraits only when the prompt asks for the woman slot."""
    use_faces = bool(woman_token) and shot.startswith("worn") and woman_token in text
    face_list = list(faces) if use_faces else []
    room = max(1, MAX_REFERENCES - len(face_list))
    return face_list, list(products)[:room]


def _prepare(path: Path, folder: Path, name: str) -> Path:
    """A JPEG of at most MAX_SIDE pixels (HEIC and huge files uploaded slowly for nothing)."""
    from PIL import Image, ImageOps

    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")
        image.thumbnail((MAX_SIDE, MAX_SIDE))
        target = folder / name
        image.save(target, "JPEG", quality=92)
    return target


def build_instructions(prompt: str, model_id: str, woman_token: str, faces: list[str], products: list[str], mode: str = "portraits") -> str:
    """What Codex is asked to do: the steps of the Higgsfield MCP, in order, with the stop conditions."""
    lines = [
        f"You make ONE photo for a jewellery shop using the MCP server '{MCP_NAME}'. Follow these steps exactly.",
        f"1. models_explore (action get, model_id {model_id}) to read the exact reference role and parameters of the model; "
        f"if '{model_id}' does not exist in the catalog, pick the closest current version of the same model family and say so.",
        "2. Upload each local file below: media_upload (content_type image/jpeg), then PUT the file bytes to the returned upload_url "
        "(NOT with curl, it fails in this sandbox). Use python urllib: Request(url, data=bytes, method=\"PUT\", headers={\"Content-Type\":\"image/jpeg\", \"If-None-Match\":\"*\", \"User-Agent\":\"curl/8.5.0\"}) then urlopen: the signed URL requires content-type and if-none-match, and the host blocks the default Python User-Agent (error 1010). Expect HTTP 200. Then media_confirm (type image). Keep the media ids.",
    ]
    if faces:
        lines.append("   Portrait files of the shop's model (face and hair only): " + ", ".join(faces) + ".")
    lines.append("   Photos of the real piece (the source of truth): " + ", ".join(products) + ".")
    if mode == "soul" and woman_token:
        lines.append(
            f"3. The prompt names the woman as {woman_token}: she is the shop's model Aurora. Use her trained Soul ID: pass params.soul_id = "
            f"{AURORA_SOUL_ID} (name 'Monili-Aurora'). Soul takes ONE reference image: send only the first real-piece file as the reference, "
            f"and in the prompt replace {woman_token} with 'the woman' (her face comes from the Soul ID; never describe or invent another face)."
        )
    elif mode == "element" and woman_token:
        lines.append(
            f"3. The prompt names the woman as {woman_token}: she is the shop's model Aurora. Her saved Element is '{AURORA_ELEMENT_NAME}' "
            f"(id {AURORA_ELEMENT_ID}). Replace {woman_token} with <<<{AURORA_ELEMENT_ID}>>> in the prompt and send the real-piece files as the "
            f"only image references. Higgsfield documents that {model_id} accepts Elements: do not stop if models_explore does not repeat it, "
            "just call generate_image and report any error it returns."
        )
    elif faces:
        lines.append(
            f"3. The prompt names the woman as {woman_token}: she is the shop's model Aurora. This model does not take her Element: send the "
            f"portrait files first as references and replace {woman_token} with 'the woman in Image 1' (portraits = the first images, the real "
            "piece after them), keeping the face only from the portraits."
        )
    else:
        lines.append("3. Send the real-piece files as references, in the order given.")
    lines += [
        f"4. Prompt to send, verbatim except for the woman slot above and for naming references by their position "
        f"(Image 1, Image 2...): the prompt may say Image 1/2/3/4 for the real-piece photos, renumber them to the real positions of the files you send "
        f"and delete any sentence about a photo you do not send. aspect_ratio {ASPECT} (or the closest the model accepts), count 1:",
        "<<<PROMPT",
        prompt.strip(),
        "PROMPT>>>",
        f"5. estimate_image_cost with the same parameters. If cost.credits is above {MAX_CREDITS:g}, do NOT generate: answer with ok false.",
        "6. generate_image with the same parameters. Set use_unlim true only if models_explore shows this model is available as "
        "unlimited for the user's plan; otherwise use the plan's normal credits. Never use any paid API key.",
        "7. jobs_wait until the job is completed (wait up to about 5 minutes).",
        "8. Your FINAL message must be exactly one line of JSON and nothing else: "
        '{"ok":true,"url":"<https URL of the image result>","job_id":"...","credits":<number or null>,"model":"<model id used>"} '
        'or {"ok":false,"error":"<what went wrong, in Italian, one sentence>"}.',
        "Do not generate more than one image. Do not retry a generation that was accepted. Do not write anything except the files above.",
    ]
    return "\n".join(lines)


def parse_answer(text: str) -> dict:
    for line in reversed([item.strip() for item in text.strip().splitlines() if item.strip()]):
        candidate = line.strip("`")
        if candidate.startswith("{"):
            try:
                data = json.loads(candidate)
            except ValueError:
                continue
            if isinstance(data, dict) and "ok" in data:
                return data
    raise GenerateError("Codex non ha dato una risposta leggibile: la foto potrebbe essere stata creata su Higgsfield, controlla lì prima di riprovare.")


def run_codex(instructions: str, work: Path) -> str:
    exe = fucina_codex.executable()
    if not exe:
        raise GenerateError("Codex non è installato su questo PC.")
    answer = work / "risposta.txt"
    command = [
        exe, "exec", "--skip-git-repo-check", "-s", "workspace-write", "-C", str(work), "-o", str(answer),
        "-c", "sandbox_workspace_write.network_access=true",
    ]
    # Codex qui non può chiedere conferma: le sole chiamate MCP che servono vengono approvate per questa esecuzione
    # (la configurazione di Codex non cambia). Il tetto di costo e il clic di Matteo sono le protezioni.
    for tool in APPROVED_TOOLS:
        command += ["-c", f'mcp_servers.{MCP_NAME}.tools.{tool}.approval_mode="approve"']
    command += ["-m", fucina_codex.DEFAULT_MODEL, "-"]
    try:
        done = subprocess.run(
            command, input=instructions, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT_SECONDS
        )
    except subprocess.TimeoutExpired as error:
        raise GenerateError(
            f"Codex non ha finito entro {TIMEOUT_SECONDS // 60} minuti: la foto potrebbe essere in coda su Higgsfield, controlla lì prima di riprovare."
        ) from error
    text = answer.read_text(encoding="utf-8", errors="replace").strip() if answer.exists() else ""
    if not text:
        detail = (done.stderr or done.stdout or "").strip().splitlines()[-3:]
        raise GenerateError("Codex non ha risposto: " + (" ".join(detail) or f"codice {done.returncode}"))
    return text


def download(url: str, destination: Path) -> Path:
    if not url.startswith("https://"):
        raise GenerateError("L'indirizzo della foto non è sicuro: non la scarico.")
    with requests.get(url, stream=True, timeout=180) as response:
        if response.status_code >= 400:
            raise GenerateError(f"Non riesco a scaricare la foto (HTTP {response.status_code}).")
        with open(destination, "wb") as handle:
            for chunk in response.iter_content(chunk_size=1024 * 256):
                if chunk:
                    handle.write(chunk)
    return destination


def generate(
    prompt: str,
    shot: str,
    woman_token: str,
    lab_model: str,
    faces: list[Path],
    products: list[Path],
    out_dir: Path,
    stem: str,
    model_id: str = "",
) -> tuple[Path, dict]:
    """Creates one photo with the Higgsfield MCP (via Codex) and saves it in out_dir. Returns (file, info)."""
    model_id = model_id or model_id_for(lab_model)
    if not model_id:
        raise GenerateError("Con questo modello la foto non si può creare qui.")
    current = status()
    if not current["codex"]:
        raise GenerateError("Codex non è installato su questo PC.")
    if not current["mcp"]:
        raise GenerateError("Higgsfield non è collegato a Codex: esegui «codex mcp add higgsfield --url https://mcp.higgsfield.ai/mcp» e il login.")
    mode = woman_mode(model_id)
    face_list, product_list = split_references(shot, prompt, woman_token, faces if mode == "portraits" else [], products)
    if mode == "soul":
        product_list = product_list[:1]  # Soul prende una sola immagine di riferimento
    if not product_list:
        raise GenerateError("Non trovo la foto vera del pezzo da dare come riferimento.")
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="monili-lab-") as scratch:
        work = Path(scratch)
        face_names = [_prepare(path, work, f"ritratto-{index}.jpg").name for index, path in enumerate(face_list, start=1)]
        product_names = [_prepare(path, work, f"pezzo-{index}.jpg").name for index, path in enumerate(product_list, start=1)]
        text = run_codex(build_instructions(prompt, model_id, woman_token, face_names, product_names, mode), work)
        data = parse_answer(text)
        if not data.get("ok"):
            raise GenerateError(str(data.get("error") or "Higgsfield non ha creato la foto."))
        url = str(data.get("url") or "")
        if not url:
            raise GenerateError("Higgsfield ha finito ma non ha dato l'indirizzo della foto.")
        suffix = Path(url.split("?")[0]).suffix.lower()
        suffix = suffix if suffix in (".png", ".jpg", ".jpeg", ".webp") else ".png"
        saved = download(url, out_dir / f"{stem}{suffix}")
    info = {
        "model": str(data.get("model") or model_id),
        "job_id": str(data.get("job_id") or ""),
        "credits": data.get("credits") if isinstance(data.get("credits"), (int, float)) else None,
        "references": len(face_list) + len(product_list),
    }
    return saved, info
