"""Game of the Night thread test (social/gotn_thread.py): which days thread, the approved question, and the recap replying under the
preview, with the recap never lost when the preview is missing."""
import datetime as dt, json, pathlib, sys
from zoneinfo import ZoneInfo

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "social")); sys.path.insert(0, str(ROOT))
import gotn_thread as G   # noqa: E402
import post as P   # noqa: E402

D = dt.date


def test_days_alternate_from_the_start_and_stop_at_the_end():
    assert [G.is_thread_day("nhl", D(2026, 12, d)) for d in (29, 30, 31)] == [False, True, False]
    assert G.is_thread_day("nhl", D(2027, 1, 1)) and not G.is_thread_day("nhl", D(2027, 1, 2))
    assert G.is_thread_day("nhl", D(2027, 1, 25)) and not G.is_thread_day("nhl", D(2027, 1, 27))
    assert not G.is_thread_day("nhl", D(2027, 1, 28))


def test_nba_joins_in_week_two_and_other_sports_never_thread():
    assert not G.is_thread_day("nba", D(2026, 12, 30)) and G.is_thread_day("nba", D(2027, 1, 6))
    assert not G.is_thread_day("nfl", D(2026, 12, 30))


def put(root, rel, obj):
    f = root / rel; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(obj))


def test_question_needs_eric_in_the_first_two_weeks(tmp_path):
    put(tmp_path, "graphics/gotn/2026-12-30.json", {"question": "Who wins in regulation?"})
    assert G.question("nhl", "2026-12-30", tmp_path) == ""
    put(tmp_path, "graphics/gotn/2026-12-30.json", {"question": "Who wins in regulation?", "approved": "Eric, 2026-12-29"})
    assert G.question("nhl", "2026-12-30", tmp_path) == "Who wins in regulation?"
    put(tmp_path, "graphics/gotn/2027-01-15.json", {"question": "Who scores first?"})   # after the approval weeks
    assert G.question("nhl", "2027-01-15", tmp_path) == "Who scores first?"
    put(tmp_path, "graphics/gotn/2026-12-31.json", {"question": "Old-way day?", "approved": "Eric"})
    assert G.question("nhl", "2026-12-31", tmp_path) == ""


def test_question_sits_above_the_hashtags():
    assert G.with_question("Blues at Lightning.\n#STLBlues #GoBolts", "Who wins?") == "Blues at Lightning.\nWho wins?\n#STLBlues #GoBolts"
    assert G.with_question("Blues at Lightning.", "") == "Blues at Lightning."


def test_parent_is_the_preview_per_platform(tmp_path):
    assert G.parent("nhl", 7, tmp_path) == {}
    put(tmp_path, "graphics/posted/nhl-preview-7.json", {"x": ["https://x.com/i/status/111"], "bsky_refs": [{"uri": "at://a", "cid": "c"}]})
    assert G.parent("nhl", 7, tmp_path) == {"x": "111", "bluesky": {"root": {"uri": "at://a", "cid": "c"}, "parent": {"uri": "at://a", "cid": "c"}}}
    put(tmp_path, "graphics/posted/nhl-preview-8.json", {"bsky_refs": [{"uri": "at://b", "cid": "d"}]})   # X preview never went out
    assert list(G.parent("nhl", 8, tmp_path)) == ["bluesky"]


@pytest.fixture
def sent(tmp_path, monkeypatch):
    out = []
    monkeypatch.setattr(P, "ROOT", tmp_path)
    monkeypatch.setattr(P, "copy_edit", lambda text, *a, **k: (text, None, {"verdict": "PASS"}))
    for name in ("x", "bluesky"):
        def send(png, text, alt, live, extra=None, reply_to=None, reply=None, name=name):
            out.append((name, reply_to, reply)); P.BSKY_LAST.update(uri="at://r", cid="r")
            return f"https://{name}/1"
        monkeypatch.setattr(P, "x_post" if name == "x" else "bsky_post", send)
    return out


def recap(tmp_path, under):
    day = dt.datetime.now(ZoneInfo("America/New_York")).date()   # today: post.py skips X for a recap from an earlier day once it is too old
    png = tmp_path / f"{day}/1.png"; png.parent.mkdir(parents=True); png.write_bytes(b"p")
    return P.post_one(png, "Final.", "alt", tmp_path / "posted/m.json", True, kind="nhl-recap", under=under)


def test_recap_replies_under_the_preview(tmp_path, sent):
    ref = {"uri": "at://a", "cid": "c"}
    assert recap(tmp_path, {"x": "111", "bluesky": {"root": ref, "parent": ref}}) == []
    assert sent == [("x", "111", None), ("bluesky", None, {"root": ref, "parent": ref})]
    assert json.load(open(tmp_path / "posted/m.json"))["x_thread"] is True


def test_recap_posts_alone_when_the_preview_is_missing(tmp_path, sent):
    assert recap(tmp_path, {}) == []
    assert sent == [("x", None, None), ("bluesky", None, None)]


def test_unusable_questions_fall_back_to_none(tmp_path):
    import re
    day = "2026-12-30"
    for body in ('{"question": "See https://x.co/a?", "approved": "Eric"}', '{"question": null, "approved": "Eric"}', "not json",
                 '{"question": "Who is the favorite?", "approved": "Eric"}', '{"question": "Who wins?", "approved": "Eric"}'):
        (tmp_path / "graphics/gotn").mkdir(parents=True, exist_ok=True); (tmp_path / f"graphics/gotn/{day}.json").write_text(body)
        assert G.question("nhl", day, tmp_path, bad=re.compile(r"favorite", re.I)) == ("Who wins?" if "Who wins" in body else ""), body


def test_failed_reply_falls_back_to_a_standalone_recap(tmp_path, monkeypatch):
    import requests
    calls = []
    monkeypatch.setattr(P, "ROOT", tmp_path)
    monkeypatch.setattr(P, "copy_edit", lambda text, *a, **k: (text, None, {"verdict": "PASS"}))
    def x(png, text, alt, live, extra=None, reply_to=None):
        calls.append(reply_to)
        if reply_to: raise requests.HTTPError("403")
        return "https://x/1"
    monkeypatch.setattr(P, "x_post", x); monkeypatch.setattr(P, "bsky_post", lambda *a, **k: "https://b/1")
    assert recap(tmp_path, {"x": "111"}) == [] and calls == ["111", None]


def test_question_only_goes_with_the_game_eric_approved_it_for(tmp_path):
    put(tmp_path, "graphics/gotn/2026-12-30.json", {"game": "EDM@BOS", "question": "Who wins?", "approved": "Eric, 2026-12-29"})
    assert G.question("nhl", "2026-12-30", tmp_path, game="EDM@BOS") == "Who wins?"
    assert G.question("nhl", "2026-12-30", tmp_path, game="BUF@FLA") == ""
    put(tmp_path, "graphics/gotn/2027-01-01.json", {"question": "Who wins?", "approved": "Eric"})   # no game named
    assert G.question("nhl", "2027-01-01", tmp_path, game="EDM@BOS") == ""


def test_room_counts_the_question_and_hashtags():
    assert G.room("x" * 200 + "\n#A #B #NHL", "q" * 60 + "?")
    assert not G.room("x" * 235 + "\n#LetsGoOilers #NHLBruins #NHL", "Who wins?" * 3)


def test_writer_leaves_room_only_when_a_question_waits(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "nhl" / "game"))
    import write_thread as W
    monkeypatch.setattr(W, "ROOT", tmp_path)
    monkeypatch.setattr(W, "tags", lambda F: "#LetsGoOilers #NHLBruins")
    F = {"date": "2026-12-30", "away": "EDM", "home": "BOS"}
    assert W.question_room(F) == []
    put(tmp_path, "graphics/gotn/2026-12-30.json", {"game": "EDM@BOS", "question": "q" * 44 + "?", "approved": "Eric"})
    limits = dict(W.question_room(F))
    assert limits == {"text": 204, "text_bsky": 224}
    assert W.room_problems({"post": {"text": "x" * 205, "text_bsky": "x" * 10}}, F) == ["post text is 205 characters; limit 204"]
