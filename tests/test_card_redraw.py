"""A recap card that disagrees with the box score is drawn again from fresh data first, once; only a card still wrong after that is left off, and the
post watch says so (Eric, Dec 29 2026: nothing comes off the cards)."""
import datetime as dt, json, pathlib, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "social"), str(ROOT)]
import fact_lock, held, league_check, post, signoff, watch  # noqa: E402

UTC = dt.timezone.utc


@pytest.fixture
def box(tmp_path, monkeypatch):
    monkeypatch.setattr(held, "DIR", tmp_path / "held"); return tmp_path


def test_one_request_that_ends_when_the_recap_is_built_again(box):
    assert not held.redraw_pending("nba-1")
    assert held.ask_redraw("nba-1", ["1.png: 35 pts"]) and held.redraw_pending("nba-1", {"built_at": "2026-12-29T01:00:00+00:00"}) and held.redraw_pending("nba-1", {})
    assert not held.redraw_pending("nba-1", {"built_at": (dt.datetime.now(UTC) + dt.timedelta(minutes=1)).isoformat()})
    assert not held.ask_redraw("nba-1", ["again"])


def test_a_redraw_that_never_happens_does_not_keep_the_recap_back(box):
    held.ask_redraw("nba-1", ["x"]); f = held.path("redraw-nba-1"); r = json.loads(f.read_text())
    f.write_text(json.dumps({**r, "asked_at": (dt.datetime.now(UTC) - dt.timedelta(minutes=held.REDRAW_MIN + 1)).isoformat()}))
    assert not held.redraw_pending("nba-1", {})


def test_both_sports_build_it_again_and_skip_it_until_then(box, monkeypatch):
    import importlib.util
    for name, f, label, folder in (("nba_live", "nba/live.py", "nba-9", "2026-12-28"), ("nhl_live", "nhl/game/live.py", "nhl-game-9", "2026-12-28"),
                                   ("nfl_live", "nfl/live.py", "nfl-9", "2026-12-28")):
        spec = importlib.util.spec_from_file_location(name, ROOT / f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        monkeypatch.setattr(m, "GFX", box / name); d = box / name / folder; d.mkdir(parents=True)
        (d / "9.json").write_text(json.dumps({"status": "auto", "built_at": "2026-12-28T23:00:00+00:00"}))
        assert m.has_recap("9", folder)
        held.ask_redraw(label, ["x"]); assert not m.has_recap("9", folder)
        src = (ROOT / f).read_text(); assert src.index("held.redraw_pending(f\"", src.index("def next_post")) < src.index("held.blocked(", src.index("def next_post"))
        assert '"built_at"' in src or "built_at=" in src
        assert f"python social/held.py pending {label[:-1]}$" in (ROOT / f".github/workflows/{name[:3]}-live.yml").read_text()


def test_post_asks_first_and_then_leaves_the_card_off(box, monkeypatch):
    """First try: stops before the paid look. After the redraw the card is still wrong: the post goes out without it and says so."""
    a, b, page = (box / n for n in ("1.png", "2.png", "page.png")); [p.write_bytes(b"x") for p in (a, b, page)]
    cap = {"cards": [{"png": "1.png", "alt": "one"}, {"png": "2.png", "alt": "two"}]}; mark = box / "nba-9.json"; paid, sent = [], []
    monkeypatch.setattr(league_check, "gate", lambda *k: None); monkeypatch.setattr(post, "ROOT", box)
    monkeypatch.setattr(post, "copy_edit", lambda text, *k, **kw: paid.append(1) or (text, None, {"verdict": "PASS"})); monkeypatch.setattr(post, "reviewed", lambda *k: None)
    monkeypatch.setattr(signoff, "sign", lambda *k: {}); monkeypatch.setattr(fact_lock, "wrong_cards", lambda *k: ["1.png: 35 pts"])
    monkeypatch.setattr(fact_lock, "last_look", lambda kind, label, day, cap, texts, cards: (texts, cards[1:], {"cut": [], "cards left off": ["1.png"], "why": ["35 pts (33)"]}))
    for n in ("x_post", "bsky_post"): monkeypatch.setattr(post, n, lambda png, *k, **kw: sent.append(png.name) or "https://x")
    go = lambda: post.post_one(page, "Rockets 127, Clippers 113", "alt", mark, True, cap=cap, kind="nba-recap")
    with pytest.raises(SystemExit) as e: go()
    assert "drawn again" in str(e.value) and not paid and not sent and not mark.exists()
    assert go() == [] and sent == ["2.png", "2.png"] and json.loads(mark.read_text())["cards_left_off"] == ["1 of 2 cards", "35 pts (33)"]


def test_the_watch_reports_it_for_six_hours(tmp_path, monkeypatch):
    monkeypatch.setattr(watch, "ROOT", tmp_path); d = tmp_path / "graphics/posted"; d.mkdir(parents=True); now = dt.datetime(2026, 12, 30, 4, tzinfo=UTC)
    (d / "nba-9.json").write_text(json.dumps({"updated_at": (now - dt.timedelta(hours=1)).isoformat(), "cards_left_off": ["1 of 4 cards", "35 pts (33)"]}))
    assert watch.left_off(now) == ["LEFT OFF: nba-9 went out without 1 of 4 cards: 35 pts (33)"] and watch.left_off(now + dt.timedelta(hours=6)) == []
