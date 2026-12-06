from fastapi.testclient import TestClient

import reel_studio
from api import server


def test_reel_goes_to_trash_and_leaves_the_archive(tmp_path, monkeypatch):
    root = tmp_path / "reels"
    (root / "r1").mkdir(parents=True)
    (root / "r1" / "reel.json").write_text('{"id": "r1", "status": "done"}', encoding="utf-8")
    monkeypatch.setattr(reel_studio, "REELS_ROOT", root)
    monkeypatch.setattr(server, "TRASH_DIR", tmp_path / "cestino")
    client = TestClient(server.app)
    reply = client.delete("/reel/r1")
    assert reply.status_code == 200
    assert not (root / "r1").exists()
    assert (tmp_path / "cestino" / "reel-r1" / "reel.json").exists()
    assert client.delete("/reel/r1").status_code == 404


def test_reel_in_progress_is_not_deleted(tmp_path, monkeypatch):
    root = tmp_path / "reels"
    (root / "r2").mkdir(parents=True)
    (root / "r2" / "reel.json").write_text('{"id": "r2", "status": "rendering"}', encoding="utf-8")
    monkeypatch.setattr(reel_studio, "REELS_ROOT", root)
    monkeypatch.setattr(server, "TRASH_DIR", tmp_path / "cestino")
    assert TestClient(server.app).delete("/reel/r2").status_code == 409
    assert (root / "r2").exists()
