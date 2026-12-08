import results_log as rl


def _post(pid, url, views, skip=0, watch=0, dur=None, content="x"):
    return {"_id": pid, "latePostId": "L" + pid, "content": content, "publishedAt": "2026-12-05T10:00:00Z",
            "platformPostUrl": url, "platforms": [{}],
            "analytics": {"views": views, "reach": views, "likes": 5, "comments": 0, "saves": 0, "shares": 0,
                          "videoDurationSeconds": dur, "reelsSkipRate": skip, "igReelsAvgWatchTime": watch}}


def test_sync_matches_studio_reel_keeps_manual_numbers_and_audits(tmp_path, monkeypatch):
    monkeypatch.setattr(rl, "RESULTS_FILE", tmp_path / "r.json")
    rl.upsert("reel1", {"title": "A", "metrics": {"dms": 3, "sends": 9}})
    reels = {"reel1": {"title": "A", "skill": "x", "urls": ["https://i/reel/AA/"], "post_ids": []}}
    posts = [
        _post("1", "https://i/reel/AA/", 2000, skip=50, watch=8000, dur=10),
        _post("2", "https://i/reel/BB/", 400, skip=85, watch=1500, dur=12),
        _post("3", "https://i/reel/CC/", 300, skip=80, watch=1000, dur=10),
        _post("4", "https://i/stories/x/1", 90),
    ]
    out = rl.sync_from_zernio(posts, reels)
    assert out["total"] == 4
    a = next(e for e in rl.items() if e["id"] == "reel1")
    assert a["metrics"]["views"] == 2000 and a["metrics"]["dms"] == 3 and a["metrics"]["sends"] == 9
    assert any(e["format"] == "story" for e in rl.items())
    report = rl.audit()
    assert report["reels"][0]["id"] == "reel1" and report["reels"][0]["verdict"] == "funziona"
    weak = next(r for r in report["reels"] if r["views"] == 300)
    assert any("primi secondi" in n for n in weak["notes"])
    rl.sync_from_zernio(posts, reels)  # idempotente
    assert len(rl.items()) == 4
