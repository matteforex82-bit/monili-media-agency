"""Fucina: «Genera qui con Higgsfield» (Codex + MCP). Codex simulato: nessuna rete, nessun credito speso."""
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import api.server as server
import casting
import fucina_codex
import lab_generate
import main as studio_main
import prompt_lab

client = TestClient(server.app)


def _jpeg(color=(200, 120, 60), size=(600, 800)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, "JPEG")
    return buffer.getvalue()


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(prompt_lab, "LIBRARY_FILE", tmp_path / "prompt_lab.json")
    monkeypatch.setattr(prompt_lab, "RULES_FILE", tmp_path / "regole_fucina.json")
    monkeypatch.setattr(casting, "TESTIMONIAL_PHOTOS_DIR", tmp_path / "aurora")


def _lab(monkeypatch, woman: str = "token") -> tuple[str, dict]:
    draft = client.post("/bozze", files=[("foto", ("a.jpg", _jpeg(), "image/jpeg"))], data={"nota": "anello argento 159 euro"}).json()
    monkeypatch.setattr(studio_main, "agent_analisi", lambda *a, **k: "## IDENTIFICAZIONE\n- Categoria: anello")
    monkeypatch.setattr(
        studio_main,
        "agent_scheda_plan",
        lambda *a, **k: {"styling": "x", "woman": "a woman in her forties", "site_prompts": {"clean": "clean ivory photo", "worn": "ring worn on a hand"}},
    )
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    lab = client.post(f"/bozze/{draft['id']}/prompt", json={"category": "bijoux", "model": "Seedream", "woman": woman, "engine": "openrouter"}).json()
    return draft["id"], lab


def _fake_codex(monkeypatch, answer: str | None = None, sent: list | None = None):
    monkeypatch.setattr(lab_generate, "mcp_connected", lambda: True)
    monkeypatch.setattr(fucina_codex, "executable", lambda: "codex")

    def run_codex(instructions, work):
        if sent is not None:
            sent.append((instructions, sorted(path.name for path in work.iterdir())))
        return answer if answer is not None else '{"ok":true,"url":"https://cdn.test/out.png","job_id":"j1","credits":2,"model":"seedream_5_5"}'

    monkeypatch.setattr(lab_generate, "run_codex", run_codex)

    def download(url, destination):
        destination.write_bytes(_jpeg())
        return destination

    monkeypatch.setattr(lab_generate, "download", download)


def test_model_mapping_and_answer_parsing():
    assert lab_generate.model_id_for("Seedream") == "seedream_5_5" and lab_generate.model_id_for("Altro") == ""
    ok = lab_generate.parse_answer('qualche nota\n{"ok":true,"url":"https://a/b.png"}')
    assert ok["ok"] and ok["url"] == "https://a/b.png"
    assert lab_generate.parse_answer('```\n{"ok":false,"error":"x"}\n```')["ok"] is False
    with pytest.raises(lab_generate.GenerateError):
        lab_generate.parse_answer("fatto!")


def test_woman_slot_uses_portraits_only_in_worn_shots(tmp_path):
    faces = [tmp_path / "a.jpg", tmp_path / "b.jpg"]
    text = "ring worn.\nThe woman is @MODELLA: use only her face and hair from that reference."
    face_list, products = lab_generate.split_references("worn", text, "@MODELLA", faces, [tmp_path / f"p{i}.jpg" for i in range(3)])
    assert len(face_list) == 2 and len(products) == 2  # in tutto al massimo 4 riferimenti
    assert lab_generate.split_references("clean", "clean photo", "@MODELLA", faces, [tmp_path / "p.jpg"])[0] == []
    steps = lab_generate.build_instructions(text, "nano_banana_pro", "@MODELLA", [], ["pezzo-1.jpg"], "element")
    assert "Modella-Monili-Denti" in steps and "<<<" in steps
    soul = lab_generate.build_instructions(text, "soul_2", "@MODELLA", [], ["pezzo-1.jpg"], "soul")
    assert "soul_id" in soul and lab_generate.woman_mode("soul_2") == "soul" and lab_generate.woman_mode("seedream_5_5") == "portraits"
    assert "estimate_image_cost" in steps and "estimate_image_cost" in steps and "Never use any paid API key" in steps


def test_generates_a_photo_and_saves_it_as_an_attempt(monkeypatch):
    draft_id, lab = _lab(monkeypatch)
    assert lab["generation"]["available"] is True and "usd" not in lab["generation"]
    sent: list = []
    _fake_codex(monkeypatch, sent=sent)
    response = client.post(f"/bozze/{draft_id}/prove/genera", json={"shot": "clean"})
    assert response.status_code == 200, response.text
    data = response.json()
    attempt = data["lab"]["attempts"][-1]
    assert attempt["model"] == "Seedream" and attempt["shot"] == "clean" and attempt["result"].startswith("gen-")
    assert data["generated"]["attempt_id"] == attempt["id"] and data["generated"]["credits"] == 2
    instructions, files = sent[0]
    assert "clean ivory photo" in instructions and files == ["pezzo-1.jpg"]
    assert (server._lab_folder(draft_id) / prompt_lab.RESULTS_DIR / attempt["result"]).is_file()


def test_worn_photo_sends_portraits_when_present(monkeypatch, tmp_path):
    (tmp_path / "aurora").mkdir()
    (tmp_path / "aurora" / "ritratto.jpg").write_bytes(_jpeg())
    draft_id, _ = _lab(monkeypatch)
    sent: list = []
    _fake_codex(monkeypatch, sent=sent)
    response = client.post(f"/bozze/{draft_id}/prove/genera", json={"shot": "worn"})
    assert response.status_code == 200, response.text
    assert sent[0][1] == ["pezzo-1.jpg", "ritratto-1.jpg"]


def test_failures_are_reported_and_leave_no_attempt(monkeypatch):
    draft_id, _ = _lab(monkeypatch)
    _fake_codex(monkeypatch, answer='{"ok":false,"error":"Costo troppo alto."}')
    response = client.post(f"/bozze/{draft_id}/prove/genera", json={"shot": "clean"})
    assert response.status_code == 502 and "Costo troppo alto" in response.json()["error"]
    assert client.get(f"/bozze/{draft_id}/prompt").json()["lab"]["attempts"] == []


def test_mcp_missing_and_unsupported_model(monkeypatch):
    draft_id, _ = _lab(monkeypatch)
    monkeypatch.setattr(lab_generate, "mcp_connected", lambda: False)
    monkeypatch.setattr(fucina_codex, "executable", lambda: "codex")
    response = client.post(f"/bozze/{draft_id}/prove/genera", json={"shot": "clean"})
    assert response.status_code == 502 and "codex mcp add higgsfield" in response.json()["error"]
    folder = server._lab_folder(draft_id)
    stored = prompt_lab.store.read(folder)
    stored["target_model"] = "Altro"
    prompt_lab.store._write(folder, stored)
    assert client.get(f"/bozze/{draft_id}/prompt").json()["generation"]["available"] is False
    assert client.post(f"/bozze/{draft_id}/prove/genera", json={"shot": "clean"}).status_code == 400


def test_double_click_does_not_run_twice(monkeypatch):
    draft_id, _ = _lab(monkeypatch)
    _fake_codex(monkeypatch)
    assert lab_generate.claim(f"{draft_id}:clean")
    try:
        assert client.post(f"/bozze/{draft_id}/prove/genera", json={"shot": "clean"}).status_code == 409
    finally:
        lab_generate.release(f"{draft_id}:clean")
