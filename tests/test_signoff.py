"""Nothing is sent without the Editor in Chief's sign-off (Eric, Dec 28 2026). Plain code, no paid call, no network here."""
import json, pathlib, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "social")]
import held, league_check as L, post, signoff as S  # noqa: E402


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setattr(held, "DIR", tmp_path / "held"); monkeypatch.setattr(L, "words", lambda *a, **k: [])
    S.start("p"); return tmp_path


def passed(*who):
    for w in who: S.review("p", w, "pass")


def test_signed_only_when_every_reviewer_is_on_record(desk):
    passed("league check", "copy editor", "claim check")
    with pytest.raises(SystemExit) as e: S.sign("p", "tonight", "2026-12-29", desk / "a.png", {}, ["words"])
    assert "no copy check on record" in str(e.value)
    passed("copy check")
    s = S.sign("p", "tonight", "2026-12-29", desk / "a.png", {}, ["words"])
    assert s["editor_in_chief"] == "signed" and set(s["reviews"]) == {"league check", "copy editor", "copy check", "claim check"}


def test_final_words_are_read_again_after_the_copy_editor(desk, monkeypatch):
    passed(*S.MUST, "claim check"); png = desk / "a.png"; png.write_bytes(b"1")
    monkeypatch.setattr(L, "words", lambda kind, day, cap, texts: ["the words say Florida at Nashville; the league has NSH at FLA"])
    with pytest.raises(SystemExit) as e: S.sign("p", "tonight", "2026-12-29", png, {}, ["Florida at Nashville"])
    assert "final words disagree" in str(e.value) and held.blocked("p", png) and "p" not in S.SIGNED


def test_no_tags_and_reviews_do_not_carry_to_the_next_post(desk):
    passed(*S.MUST)
    with pytest.raises(SystemExit): S.sign("p", "promo", "2026-12-29", desk / "a.png", {}, ["Thanks @someone"])
    S.sign("p", "promo", "2026-12-29", desk / "a.png", {}, ["Mail us at desk@example.com #NHL"])
    S.start("q")
    with pytest.raises(SystemExit): S.sign("q", "promo", "2026-12-29", desk / "a.png", {}, ["x"])


def test_the_send_step_refuses_an_unsigned_post(desk, monkeypatch):
    monkeypatch.setattr(post, "x_token", lambda: pytest.fail("signed in for an unsigned post"))
    for send in (post.x_post, post.bsky_post):
        with pytest.raises(SystemExit) as e: send(desk / "a.png", "words", "alt", True)
        assert "without the Editor in Chief's sign-off" in str(e.value)
    src = (ROOT / "social/post.py").read_text()
    assert src.count("signoff.require(live)") == 2 and src.count("signoff.sign(") == 2   # both senders, both ways to post


def test_report_lists_unsigned_posts(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(S, "ROOT", tmp_path); P = tmp_path / "graphics/posted"; P.mkdir(parents=True)
    (P / "a.json").write_text(json.dumps({"x": "u", "updated_at": "2026-12-29T16:00:00+00:00", "signoff": {"editor_in_chief": "signed", "reviews": {"league check": {"verdict": "pass"}}}}))
    (P / "b.json").write_text(json.dumps({"bluesky": "u", "updated_at": "2026-12-29T17:00:00+00:00"}))
    assert [r[0] for r in S.report("2026-12-29")] == ["b"] and "UNSIGNED b" in capsys.readouterr().out
