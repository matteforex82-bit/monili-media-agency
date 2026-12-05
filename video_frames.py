"""
video_frames.py - da uno o più video del pezzo, i fotogrammi migliori come foto di riferimento (skill product-video-references).

Segue i passi della skill: 1) campiona il video e prepara fogli di anteprima con il tempo di ogni fotogramma;
2) Codex (vede le immagini, abbonamento di Matteo, nessuna chiave) sceglie fino a 5 viste complementari del pezzo,
la più completa per prima; 3) intorno al tempo scelto si prende il fotogramma più nitido; 4) i fotogrammi originali
si salvano in PNG alla risoluzione del video, senza ritocchi né ingrandimenti; 5) un controllo finale di Codex toglie
quelli sfocati, tagliati o doppi. Se il video non ha abbastanza angoli buoni, si consegnano meno foto.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

import fucina_codex

VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".webm"}
MAX_SURVEY_FRAMES = 48  # per video: 3 fogli da 16
DEFAULT_PICKS = 5
MAX_PNG_BYTES = 15 * 1024 * 1024
REFINE_STEPS = (-0.4, -0.3, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3, 0.4)
SHEET_COLS, SHEET_ROWS, CELL_W, CELL_H = 4, 4, 300, 250


class VideoError(RuntimeError):
    """Un errore da mostrare a Matteo così com'è."""


def _run(command: list[str], timeout: int = 180) -> subprocess.CompletedProcess:
    return subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)


def tools_available() -> bool:
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def probe_duration(video: Path) -> float:
    try:
        data = json.loads(_run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(video)]).stdout)
        duration = float(data["format"]["duration"])
    except (subprocess.SubprocessError, OSError, ValueError, KeyError) as error:
        raise VideoError("Non riesco a leggere il video: prova con un MP4 o un MOV dal telefono.") from error
    if not math.isfinite(duration) or duration <= 0:
        raise VideoError("Il video sembra vuoto.")
    return duration


def survey(videos: list[Path], out: Path) -> tuple[list[dict], list[Path]]:
    """Time-labelled thumbnails of the whole footage, and contact sheets to look at. Sampling is even over each clip."""
    from PIL import Image, ImageDraw, ImageOps

    out.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []
    for clip, path in enumerate(videos, start=1):
        duration = probe_duration(path)
        count = min(MAX_SURVEY_FRAMES, max(1, math.ceil(duration / 0.5)))
        for index in range(count):
            seconds = min((index + 0.5) * duration / count, max(0.0, duration - 0.05))
            name = f"v{clip}-f{index + 1:03d}.jpg"
            try:
                _run([
                    "ffmpeg", "-v", "error", "-ss", f"{seconds:.3f}", "-i", str(path), "-frames:v", "1",
                    "-vf", "scale=360:360:force_original_aspect_ratio=decrease", "-q:v", "3", "-y", str(out / name),
                ])
            except (subprocess.SubprocessError, OSError):
                continue
            if (out / name).is_file() and (out / name).stat().st_size:
                records.append({"video": clip, "path": str(path), "seconds": round(seconds, 3), "image": name, "duration": round(duration, 2)})
    if not records:
        raise VideoError("Non sono riuscito a estrarre nessun fotogramma dal video.")
    sheets: list[Path] = []
    per_sheet = SHEET_COLS * SHEET_ROWS
    for start in range(0, len(records), per_sheet):
        sheet = Image.new("RGB", (SHEET_COLS * CELL_W, SHEET_ROWS * CELL_H), "#171717")
        draw = ImageDraw.Draw(sheet)
        for position, record in enumerate(records[start:start + per_sheet]):
            x, y = (position % SHEET_COLS) * CELL_W, (position // SHEET_COLS) * CELL_H
            with Image.open(out / record["image"]) as image:
                thumb = ImageOps.contain(image.convert("RGB"), (CELL_W - 12, CELL_H - 36))
                sheet.paste(thumb, (x + (CELL_W - thumb.width) // 2, y + (CELL_H - 36 - thumb.height) // 2))
            draw.text((x + 6, y + CELL_H - 28), f"{record['image']}  {record['seconds']:.2f}s", fill="white")
        target = out / f"foglio-{start // per_sheet + 1:02d}.jpg"
        sheet.save(target, quality=88)
        sheets.append(target)
    return records, sheets


def choose_prompt(note: str, count: int) -> str:
    return f"""Sei il fotografo di un negozio di bijoux e abbigliamento. Le immagini allegate sono fogli di anteprima presi da uno o più video di UN pezzo
(ogni cella ha scritto il nome del fotogramma e il secondo). Scegli i fotogrammi che servono come foto di riferimento per far creare
immagini con l'AI: contano l'identificazione e la fedeltà del pezzo, non la bellezza della foto.
Nota del negozio sul pezzo: {note.strip() or '(nessuna)'}

Regole:
- Scegli al massimo {count} fotogrammi, tutti DIVERSI tra loro (niente quasi-doppioni): prima la vista più completa e chiara del pezzo intero,
  poi le viste che mostrano struttura utile e diversa: davanti, dietro, lato, chiusura o bottoni, colletto, tessuto o texture, pietra, castone, cuciture, misura/scala.
- Preferisci pezzo a fuoco, ben illuminato, intero nel quadro, poco coperto da mani o riflessi.
- Evita fotogrammi mossi, tagli di camera, pezzo tagliato fuori, riflessi che nascondono i dettagli.
- Meno foto sono meglio che foto inutili: se gli angoli buoni sono pochi, scegline di meno. Non inventare viste che non ci sono.
- Un solo orecchino visibile non è una coppia verificata; non dedurre materiali dall'aspetto.
Rispondi SOLO con una riga JSON, senza altro testo:
{{"picks":[{{"image":"v1-f012.jpg","view":"principale|davanti|dietro|lato|chiusura|dettaglio|...","reason":"una frase in italiano"}}],"missing":"viste utili che mancano nel video, in italiano, oppure vuoto"}}"""


def _extract_json(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise VideoError("Codex non ha dato una risposta leggibile.")
    try:
        data = json.loads(match.group(0))
    except ValueError as error:
        raise VideoError("Codex non ha dato una risposta leggibile.") from error
    return data if isinstance(data, dict) else {}


def choose(records: list[dict], sheets: list[Path], note: str, count: int = DEFAULT_PICKS, model: str = "") -> tuple[list[dict], str]:
    """Codex looks at the contact sheets and picks the complementary views. Seconds come from our own manifest."""
    try:
        answer = fucina_codex.run(choose_prompt(note, count), sheets, model)
    except fucina_codex.CodexError as error:
        raise VideoError(str(error)) from error
    data = _extract_json(answer)
    by_image = {record["image"]: record for record in records}
    picks: list[dict] = []
    for item in data.get("picks") or []:
        record = by_image.get(str(item.get("image", "")))
        if record and all(record["image"] != pick["image"] for pick in picks):
            picks.append({**record, "view": str(item.get("view") or "").strip(), "reason": str(item.get("reason") or "").strip()})
    return picks[:count], str(data.get("missing") or "").strip()


def _sharpness(path: Path) -> float:
    import numpy as np
    from PIL import Image

    with Image.open(path) as image:
        gray = image.convert("L")
        gray.thumbnail((900, 900))
        pixels = np.asarray(gray, dtype="float32")
    laplacian = pixels[1:-1, 1:-1] * 4 - pixels[:-2, 1:-1] - pixels[2:, 1:-1] - pixels[1:-1, :-2] - pixels[1:-1, 2:]
    return float(laplacian.var())


def sharpest_near(video: Path, seconds: float, duration: float, scratch: Path) -> float:
    """The sharpest moment within ±0.4 s of the chosen time (a blurred neighbour is a common trap)."""
    best, best_score = seconds, -1.0
    for step in REFINE_STEPS:
        moment = min(max(0.0, seconds + step), max(0.0, duration - 0.05))
        probe = scratch / f"n-{uuid.uuid4().hex[:6]}.jpg"
        try:
            _run(["ffmpeg", "-v", "error", "-ss", f"{moment:.3f}", "-i", str(video), "-frames:v", "1", "-q:v", "2", "-y", str(probe)])
            score = _sharpness(probe)
        except (subprocess.SubprocessError, OSError, ValueError):
            continue
        finally:
            probe.unlink(missing_ok=True)
        if score > best_score:
            best, best_score = moment, score
    return best


def extract_png(video: Path, seconds: float, target: Path) -> Path:
    """The original frame, at the video's own resolution, rotated as shown on the phone. No scaling, no retouching."""
    try:
        _run(["ffmpeg", "-v", "error", "-ss", f"{seconds:.3f}", "-i", str(video), "-frames:v", "1", "-y", str(target)])
    except (subprocess.SubprocessError, OSError) as error:
        raise VideoError("Non riesco a estrarre il fotogramma scelto.") from error
    if not target.is_file() or not target.stat().st_size:
        raise VideoError("Non riesco a estrarre il fotogramma scelto.")
    if target.stat().st_size > MAX_PNG_BYTES:
        # a 4K frame is 30+ MB as PNG: same pixels as JPEG quality 96 (no chroma loss), a tenth of the weight
        from PIL import Image

        smaller = target.with_suffix(".jpg")
        with Image.open(target) as image:
            image.convert("RGB").save(smaller, "JPEG", quality=96, subsampling=0)
        target.unlink(missing_ok=True)
        return smaller
    return target


def check_prompt(names: list[str]) -> str:
    return f"""Controllo finale di foto di riferimento di un pezzo (nomi: {', '.join(names)}), estratte da un video.
Segnala SOLO quelle chiaramente da scartare: sfocate o mosse, pezzo tagliato fuori dal quadro, quasi identiche a un'altra (tieni la migliore), o senza il pezzo.
Non scartare per gusto. Rispondi SOLO con una riga JSON: {{"drop":[{{"image":"nome","why":"motivo breve in italiano"}}]}}"""


def final_check(files: list[Path], model: str = "") -> dict[str, str]:
    """Codex looks again at the real extracted frames (downsized copies). Never fatal: on any trouble nothing is dropped."""
    from PIL import Image

    if len(files) < 2:
        return {}
    with tempfile.TemporaryDirectory(prefix="video-check-") as scratch:
        previews: list[Path] = []
        for file in files:
            with Image.open(file) as image:
                image = image.convert("RGB")
                image.thumbnail((1024, 1024))
                target = Path(scratch) / f"{file.stem}.jpg"
                image.save(target, "JPEG", quality=85)
                previews.append(target)
        try:
            data = _extract_json(fucina_codex.run(check_prompt([p.name for p in previews]), previews, model))
        except (VideoError, fucina_codex.CodexError):
            return {}
    stems = {file.stem: file.name for file in files}
    dropped: dict[str, str] = {}
    for item in data.get("drop") or []:
        stem = Path(str(item.get("image", ""))).stem
        if stem in stems and len(dropped) < len(files) - 1:  # always keep at least one
            dropped[stems[stem]] = str(item.get("why") or "").strip()
    return dropped


def extract(
    videos: list[Path],
    out_dir: Path,
    note: str,
    count: int = DEFAULT_PICKS,
    name_start: int = 1,
    model: str = "",
) -> dict:
    """Best frames of the videos as PNG files in out_dir, named foto-N-xxxx.png like the shop photos. Returns the report."""
    if not tools_available():
        raise VideoError("Manca ffmpeg su questo PC: senza non posso leggere i video.")
    if not fucina_codex.executable():
        raise VideoError("Codex non è installato su questo PC: serve per scegliere i fotogrammi migliori.")
    with tempfile.TemporaryDirectory(prefix="video-frames-") as scratch:
        work = Path(scratch)
        records, sheets = survey(videos, work)
        picks, missing = choose(records, sheets, note, count, model)
        if not picks:
            raise VideoError("Nel video non ho trovato fotogrammi abbastanza chiari del pezzo. Riprova con più luce e il pezzo fermo, ripreso da più lati.")
        saved: list[tuple[Path, dict]] = []
        for number, pick in enumerate(picks, start=name_start):
            source = Path(pick["path"])
            moment = sharpest_near(source, pick["seconds"], pick["duration"], work)
            target = extract_png(source, moment, out_dir / f"foto-{number}-{uuid.uuid4().hex[:4]}.png")
            saved.append((target, {**pick, "seconds": round(moment, 2)}))
    dropped = final_check([path for path, _ in saved], model)
    kept: list[dict] = []
    for path, pick in saved:
        if path.name in dropped:
            path.unlink(missing_ok=True)
            continue
        kept.append({"name": path.name, "view": pick["view"], "reason": pick["reason"], "seconds": pick["seconds"], "video": pick["video"]})
    return {"frames": kept, "dropped": dropped, "missing": missing}
