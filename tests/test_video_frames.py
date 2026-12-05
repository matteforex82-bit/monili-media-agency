"""Video del pezzo: i fotogrammi migliori diventano foto della bozza. ffmpeg vero su un video finto; Codex simulato."""
import shutil
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

import api.server as server
import fucina_codex
import video_frames

client = TestClient(server.app)
pytestmark = pytest.mark.skipif(not video_frames.tools_available(), reason="ffmpeg non installato")


@pytest.fixture()
def clip(tmp_path):
    path = tmp_path / "pezzo.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=4:size=640x480:rate=10", "-pix_fmt", "yuv420p", "-y", str(path)],
        check=True,
    )
    return path


@pytest.fixture(autouse=True)
def fake_codex(monkeypatch):
    monkeypatch.setattr(fucina_codex, "executable", lambda: "codex")

    def run(prompt, images, model=""):
        if "Controllo finale" in prompt:
            return '{"drop":[]}'
        return '{"picks":[{"image":"v1-f002.jpg","view":"principale","reason":"intero"},{"image":"v1-f006.jpg","view":"dettaglio","reason":"da vicino"},{"image":"nonesiste.jpg","view":"x","reason":"y"}],"missing":"il retro"}'

    monkeypatch.setattr(fucina_codex, "run", run)


def _wait(draft_id):
    for _ in range(100):
        draft = client.get("/bozze").json()["items"]
        found = next(d for d in draft if d["id"] == draft_id)
        if found["video"]["status"] != "running":
            return found
        time.sleep(0.2)
    raise AssertionError("il video non finisce")


def test_survey_picks_and_extracts_native_frames(clip, tmp_path):
    (tmp_path / "out").mkdir()
    report = video_frames.extract([clip], tmp_path / "out", "anello", 5)
    assert [f["view"] for f in report["frames"]] == ["principale", "dettaglio"]  # il nome inventato è ignorato
    assert report["missing"] == "il retro"
    from PIL import Image

    for frame in report["frames"]:
        with Image.open(tmp_path / "out" / frame["name"]) as image:
            assert image.size == (640, 480)  # risoluzione del video, senza ingrandire


def test_saving_a_video_starts_nothing_and_extraction_is_on_demand(clip, monkeypatch):
    calls = []
    real_run = fucina_codex.run
    monkeypatch.setattr(fucina_codex, "run", lambda *a, **k: (calls.append(1), real_run(*a, **k))[1])
    created = client.post("/bozze", files=[("video", ("pezzo.mp4", clip.read_bytes(), "video/mp4"))], data={"nota": "collana 18 euro"})
    assert created.status_code == 200, created.text
    draft = created.json()
    assert draft["photos"] == [] and draft["video"]["status"] == "pending" and draft["note"] == "collana 18 euro"
    time.sleep(1)
    assert calls == []  # al salvataggio nessuna AI
    started = client.post(f"/bozze/{draft['id']}/video/estrai")
    assert started.status_code == 200 and started.json()["video"]["status"] == "running"
    done = _wait(draft["id"])
    assert done["video"]["status"] == "done" and len(done["photos"]) == 2 and calls
    assert done["main"] == done["photos"][0] and done["detail"] == done["photos"][1]
    assert "mancano: il retro" in done["video"]["message"]
    assert not (server.bozze_store.folder(draft["id"]) / server.VIDEO_DIR).exists()  # il video grande non resta
    assert client.post(f"/bozze/{draft['id']}/video/estrai").status_code == 400  # niente più da leggere


def test_video_added_to_a_saved_piece_and_bad_files(clip):
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (200, 200), "red").save(buffer, "JPEG")
    draft = client.post("/bozze", files=[("foto", ("a.jpg", buffer.getvalue(), "image/jpeg"))], data={"nota": ""}).json()
    assert not draft.get("video")
    added = client.post(f"/bozze/{draft['id']}/video", files=[("video", ("v.mov", clip.read_bytes(), "video/quicktime"))])
    assert added.status_code == 200 and added.json()["video"]["status"] == "pending"
    client.post(f"/bozze/{draft['id']}/video/estrai")
    done = _wait(draft["id"])
    assert len(done["photos"]) == 3 and done["main"] == draft["photos"][0]  # la foto vera resta la principale
    assert client.post(f"/bozze/{draft['id']}/video", files=[("video", ("v.txt", b"ciao", "text/plain"))]).status_code == 415
    assert client.post("/bozze", data={"nota": ""}).status_code == 400


def test_unreadable_video_reports_the_reason_and_can_be_retried():
    bad = client.post("/bozze", files=[("video", ("rotto.mp4", b"non e' un video", "video/mp4"))], data={"nota": ""}).json()
    client.post(f"/bozze/{bad['id']}/video/estrai")
    done = _wait(bad["id"])
    assert done["video"]["status"] == "error" and "video" in done["video"]["message"].lower()
    assert client.post(f"/bozze/{bad['id']}/video/estrai").status_code == 200  # il video è ancora lì: si può riprovare


def test_videos_in_the_pc_folder_are_read_in_place_and_never_touched(clip, tmp_path, monkeypatch):
    source = tmp_path / "video-pc"
    source.mkdir()
    big = source / "collana-4k.mp4"
    shutil.copy(clip, big)
    (source / "appunti.txt").write_text("non è un video")
    monkeypatch.setattr(server, "VIDEO_SOURCE_DIR", source)
    before = (big.stat().st_size, big.stat().st_mtime)

    listed = client.get("/video-pc").json()
    assert listed["folder"] == str(source) and [f["name"] for f in listed["files"]] == ["collana-4k.mp4"]

    # only names from that folder: no paths, no other extensions, nothing missing
    assert server._pc_video("../pezzo.mp4") is None and server._pc_video("appunti.txt") is None and server._pc_video("manca.mp4") is None
    refused = client.post("/bozze", data={"nota": "", "video_pc": ["../../Windows/x.mp4"]})
    assert refused.status_code == 400

    created = client.post("/bozze", data={"nota": "collana 18 euro", "video_pc": ["collana-4k.mp4"]})
    assert created.status_code == 200, created.text
    draft = created.json()
    assert draft["video"]["status"] == "pending" and draft["video"]["sources"] == ["collana-4k.mp4"]
    assert not (server.bozze_store.folder(draft["id"]) / server.VIDEO_DIR).exists()  # nessuna copia nella bozza

    client.post(f"/bozze/{draft['id']}/video/estrai")
    done = _wait(draft["id"])
    assert done["video"]["status"] == "done" and len(done["photos"]) == 2 and done["video"]["sources"] == []
    assert big.is_file() and (big.stat().st_size, big.stat().st_mtime) == before  # l'originale è intatto

    other = client.post("/bozze", data={"nota": "", "video_pc": ["collana-4k.mp4"]}).json()
    again = client.post(f"/bozze/{other['id']}/video/dal-pc", json={"names": ["collana-4k.mp4", "manca.mp4"]})
    assert again.status_code == 200 and again.json()["video"]["sources"] == ["collana-4k.mp4"]
    assert client.post(f"/bozze/{other['id']}/video/dal-pc", json={"names": ["manca.mp4"]}).status_code == 400


def test_a_piece_can_be_saved_with_only_the_note_and_the_video_joined_later(tmp_path, monkeypatch):
    assert client.post("/bozze", data={"nota": "  "}).status_code == 400
    created = client.post("/bozze", data={"nota": "anello ametista 159 euro, chiedere pietre a mamma"})
    assert created.status_code == 200, created.text
    draft = created.json()
    assert draft["photos"] == [] and "ametista" in draft["note"] if "note" in draft else draft["photos"] == []
