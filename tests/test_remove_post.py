"""Removing a post deletes it on both platforms and keeps the record, so nothing posts it again. No network."""
import json, pathlib, sys, types
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "social"))
import remove_post as R  # noqa: E402


def test_deletes_both_and_keeps_the_record(tmp_path, monkeypatch):
    m = tmp_path / "graphics/posted/2026-12-28-tonight.json"; m.parent.mkdir(parents=True)
    m.write_text(json.dumps(dict(x="https://x.com/i/status/21", bluesky="https://bsky.app/profile/a/post/3n")))
    calls = []
    ok = types.SimpleNamespace(ok=True, status_code=200, text="", raise_for_status=lambda: None, json=lambda: dict(accessJwt="j", did="did:x"))
    monkeypatch.setattr(R, "ROOT", tmp_path); monkeypatch.setattr(sys, "argv", ["x", "2026-12-28-tonight"])
    monkeypatch.setattr(R.requests, "post", lambda u, **k: calls.append((u, k["json"])) or ok)
    monkeypatch.setattr(R.requests, "delete", lambda u, **k: calls.append((u, None)) or ok)
    monkeypatch.setattr(R.post, "x_token", lambda: ("t", None))
    monkeypatch.setenv("BSKY_HANDLE", "h"); monkeypatch.setenv("BSKY_APP_PASSWORD", "p")
    R.main()
    d = json.loads(m.read_text())
    assert len(d["removed"]) == 2 and d["x"] and d["bluesky"]
    assert calls[1][1]["rkey"] == "3n" and calls[2][0].endswith("/tweets/21")
    calls.clear(); R.main(); assert calls == []   # a second run deletes nothing twice
