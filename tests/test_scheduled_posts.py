"""Timed one-off posts: never early, never twice, and the workflow clock reaches the right kind."""
import datetime as dt, json, pathlib, sys

import pytest, yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "social"))
import copycheck, post, watch   # noqa: E402

FILES = sorted((ROOT / "graphics/scheduled").glob("*.json"))
AT = lambda s: dt.datetime.fromisoformat(s)


@pytest.fixture
def one(tmp_path, monkeypatch):
    for m in (post, watch): monkeypatch.setattr(m, "ROOT", tmp_path)
    (tmp_path / "graphics/scheduled").mkdir(parents=True); (tmp_path / "graphics/posted").mkdir()
    (tmp_path / "graphics/scheduled/a.json").write_text(json.dumps({"at": "2026-12-25T09:00:00-05:00"}))
    return tmp_path


@pytest.mark.parametrize("now,want", [("2026-12-25T08:59:00-05:00", []), ("2026-12-25T09:03:00-05:00", ["a"]), ("2026-12-25T12:01:00-05:00", []), ("2027-12-25T09:03:00-05:00", [])])
def test_due_window(one, now, want): assert post.due(AT(now)) == want


def test_not_twice_but_finishes_the_other_platform(one):
    m = one / "graphics/posted/scheduled-a.json"; now = AT("2026-12-25T09:20:00-05:00")
    m.write_text('{"x": "u"}'); assert post.due(now) == ["a"]
    m.write_text('{"x": "u", "bluesky": "u"}'); assert post.due(now) == []


def test_watch_flags_a_miss(one):
    assert watch.scheduled(AT("2026-12-25T09:30:00-05:00")) == []
    assert "a" in watch.scheduled(AT("2026-12-25T09:45:00-05:00"))[0]
    (one / "graphics/posted/scheduled-a.json").write_text('{"x": "u", "bluesky": "u"}'); assert watch.scheduled(AT("2026-12-25T09:45:00-05:00")) == []


@pytest.mark.parametrize("f", FILES, ids=lambda f: f.stem)
def test_queued_posts_are_fit_to_post(f):
    c = json.loads(f.read_text()); full = post.with_link(c["text"], c["cta"]) if "cta" in c else c["text"]
    if "credit" in c: assert len(post.with_credit(c["text"], c["credit"]["x"], c.get("tag_approved"))) <= 280
    assert (post.words_only(c) or (f.parent / c["png"]).exists()) and not copycheck.problems(c["text"]) and len(full) <= 280 and "http" not in full and "@" not in full
    assert AT(c["at"]).utcoffset() is not None


def test_closing_line_always_fits():
    tags = "\n\n#GoBolts #NHL"; cta = "Read it on Substack. Link in bio."
    for n in (150, 230, 245, 252):
        out = post.with_cta("a" * n + "." + tags, cta); assert len(out) <= 280 and "Link in bio." in out and "#GoBolts" in out, n


def test_every_queued_post_has_a_run_within_15_minutes():
    crons = [c["cron"].split() for c in yaml.safe_load((ROOT / ".github/workflows/post.yml").read_text())[True]["schedule"]]
    for f in FILES:
        at = AT(json.loads(f.read_text())["at"]).astimezone(dt.timezone.utc)
        assert any(str(at.minute) in m.split(",") and str(at.hour) in h.split(",") and (d, mo) == (str(at.day), str(at.month)) for m, h, d, mo, _ in crons), f.stem


def test_a_tag_needs_erics_ok_on_that_post():
    text = "Hiller is out.\n\n#LeafsForever #NHL"; line = "Per Elliotte Friedman (@FriedgeHNIC)."
    assert post.with_credit(text, line, "Eric, Dec 27 2026: this post only") == f"Hiller is out.\n\n{line}\n\n#LeafsForever #NHL"
    assert "@" not in post.with_credit(text, line, None)
    assert "@" not in post.with_credit(text, line + " @another", "Eric, Dec 27 2026: this post only")
    assert "@" not in post.no_mentions(f"{text} {line}")


def test_post_now_only_by_hand_and_never_twice(one, monkeypatch):
    early, late = AT("2026-12-25T08:00:00-05:00"), AT("2026-12-25T12:01:00-05:00")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule"); assert not post.post_now("a", early)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch"); assert post.post_now("a", early)
    assert not post.post_now("a", late) and not post.post_now("missing", early)
    (one / "graphics/posted/scheduled-a.json").write_text('{"x": "u", "bluesky": "u"}'); assert not post.post_now("a", early)


def test_every_image_a_queued_post_names_is_there():
    for f in FILES:
        cap = json.loads(f.read_text()); more = cap.get("more", [])
        assert len(more) <= 3 and all(alt.strip() for _, alt in more), f.name   # X and Bluesky take four images
        assert all((f.parent / p).exists() for p in ([] if post.words_only(cap) else [cap["png"]]) + [m for m, _ in more]), f.name


def test_a_queued_post_sends_all_its_images(one, monkeypatch):
    (one / "graphics/scheduled/a.json").write_text(json.dumps({"at": "2026-12-25T09:00:00-05:00", "png": "a.png", "more": [["b.png", "second"]], "text": "t", "alt": "first"}))
    for n in "ab": (one / f"graphics/scheduled/{n}.png").write_bytes(b"x")
    sent = {}; monkeypatch.setattr(post, "due", lambda *a: ["a"]); monkeypatch.setattr(post, "post_one", lambda png, *a, **k: sent.update(png=png, **k) or [])
    post.post_scheduled(type("A", (), {"game": None, "mode": "dry"})(), False)
    assert sent["png"].name == "a.png" and [(p.name, al) for p, al in sent["extra"]] == [("b.png", "second")]


def test_a_words_only_post_goes_out_with_no_image_and_every_check(one, monkeypatch):
    """Eric, Dec 31 2026 (Panarin): through the real path, with only the network and the league's feed replaced."""
    import held, league_check, signoff
    monkeypatch.setattr(held, "DIR", one / "held"); monkeypatch.setattr(league_check, "problems", lambda *a: []); monkeypatch.setattr(league_check, "streak_words", lambda *a: [])
    monkeypatch.setattr(league_check, "words", lambda *a: [])
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch"); monkeypatch.setenv("BSKY_HANDLE", "h"); monkeypatch.setenv("BSKY_APP_PASSWORD", "p")
    monkeypatch.setattr(post, "x_token", lambda: ("t", None)); sent = []

    class R:
        ok = True; status_code = 200; text = ""
        def raise_for_status(self): pass
        def json(self): return {"data": {"id": "1"}, "uri": "at://d/app.bsky.feed.post/2", "cid": "c", "handle": "h", "did": "d", "accessJwt": "j"}
    monkeypatch.setattr(post.requests, "post", lambda url, **k: sent.append((url, k.get("json"))) or R())
    cap = {"at": "2099-12-25T09:00:00-05:00", "words_only": "Eric, Dec 31 2026", "copy_approved": "Eric, Dec 31 2026", "text": "A player reached 1,000 points on Dec. 30.\n\n#NHL"}
    (one / "graphics/scheduled/a.json").write_text(json.dumps(cap))
    post.post_scheduled(type("A", (), {"game": "a", "mode": "live"})(), True)
    x = [j for u, j in sent if u.endswith("/tweets")]; b = [j for u, j in sent if u.endswith("createRecord")]
    assert x == [{"text": cap["text"]}] and len(b) == 1 and "embed" not in b[0]["record"] and b[0]["record"]["text"] == cap["text"]
    m = json.loads((one / "graphics/posted/scheduled-a.json").read_text())
    assert m["x"] and m["bluesky"] and m["signoff"]["editor_in_chief"] == "signed" and "league check" in m["signoff"]["reviews"]


@pytest.mark.parametrize("cap", [{"png": "gone.png"}, {"png": "gone.png", "words_only": "Eric, Dec 31 2026"}, {"png": "gone.png", "words_only": True}])
def test_a_missing_image_never_becomes_a_words_only_post(one, monkeypatch, cap):
    (one / "graphics/scheduled/a.json").write_text(json.dumps({"at": "2026-12-25T09:00:00-05:00", "text": "t", "alt": "a", **cap}))
    monkeypatch.setattr(post, "due", lambda *a: ["a"]); monkeypatch.setattr(post, "post_one", lambda *a, **k: pytest.fail("posted"))
    with pytest.raises(SystemExit): post.post_scheduled(type("A", (), {"game": None, "mode": "dry"})(), False)
