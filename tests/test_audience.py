"""The audience scoreboard never passes Eric's $5 a month for X reads, and never touches X from a test or at a posting hour."""
import csv, datetime as dt, pathlib, sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "social"))
import audience as A

TUE = dt.datetime(2026, 12, 29, 11, 40, tzinfo=dt.timezone.utc)   # 6:40 AM ET


def test_every_record_has_a_type():
    assert not [f.stem for f in (ROOT / "graphics/posted").glob("*.json") if A.kind(f.stem) == "Other"]
    want = {"2026-12-22-standings": "NHL standings", "2026-12-22-nba-standings": "NBA standings", "nfl-2026_15_scorecard": "NFL Scorecard",
            "nfl-2026_15_CHI_BUF_preview": "NFL single-game preview", "nfl-2026_15_CHI_BUF": "NFL recap", "nba-401909088": "NBA recap"}
    assert {k: A.kind(k) for k in want} == want


def test_five_weekly_reads_stay_under_the_cap():
    rows, t, posts = [], dt.datetime(2027, 6, 1, 11, 0, tzinfo=dt.timezone.utc), 0   # June 2027 has five Tuesdays
    while t.month == 6:
        n, why = A.x_budget(t, rows)
        rows.append(dict(date=str(t.date()), counted_usd=str(n * A.POST_READ + (A.USER_READ if n else 0)))); posts += n
        t += dt.timedelta(days=7)
    assert len(rows) == 5 and sum(float(r["counted_usd"]) for r in rows) <= A.CAP == 5
    assert A.x_budget(t, rows)[0] == A.MAX_POSTS   # a new month starts over


@pytest.mark.parametrize("hour", [15, 21, 0, 4])
def test_x_is_left_alone_at_posting_hours(hour):
    assert A.x_budget(TUE.replace(hour=hour), [])[0] == 0


def test_x_is_read_once_a_week():
    assert A.x_budget(TUE, []) == (A.MAX_POSTS, "")
    assert A.x_budget(TUE, [dict(date="2026-12-29", counted_usd="0")])[0] == 0


def test_window_is_seven_settled_days():
    s, e = A.window(TUE)
    assert (str(s.date()), str(e.date())) == ("2026-12-21", "2026-12-28") and TUE - e > dt.timedelta(days=1)


def fake_x(monkeypatch, per_page):
    seen = []
    def get(url, headers=None, **q):
        seen.append((url, q))
        if url.endswith("/users/me"): return {"data": {"id": "7", "public_metrics": {"followers_count": 100}}}
        m = dict(impression_count=50, like_count=2, reply_count=1, retweet_count=0, quote_count=0)
        return {"data": [{"id": f"{len(seen)}{i}", "public_metrics": m} for i in range(min(per_page, q["max_results"]))], "meta": {"next_token": "t"}}
    monkeypatch.setattr(A, "get", get); return seen


def test_x_read_stops_at_the_number_it_was_given(monkeypatch):
    seen = fake_x(monkeypatch, 100); billed = []
    rows, fol, more = A.x_read(*A.window(TUE), {}, 130, {}, lambda p, u: billed.append((p, u)))
    assert len(rows) == 130 and more and fol == 100 and billed == [(0, 1), (100, 0), (30, 0)]


def test_a_failed_read_is_still_counted(monkeypatch, tmp_path):
    monkeypatch.setattr(A, "DATA", tmp_path / "d"); monkeypatch.setattr(A, "LOGS", tmp_path / "l")
    import post
    monkeypatch.setattr(post, "x_token", lambda: ("acc", None))
    monkeypatch.setattr(A, "get", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
    assert A.main(["--now", TUE.isoformat()]) == 1
    row = list(csv.DictReader((tmp_path / "d/x_spend.csv").open()))[0]
    assert float(row["counted_usd"]) == A.USER_READ
    assert "Not read: RuntimeError: down" in (tmp_path / "l/2026-12-29.md").read_text()


def test_the_report_names_best_and_weakest_types_only_with_enough_posts():
    row = lambda k, v: dict(id="1", kind=k, views=v, likes=1, replies=0, reposts=0)
    text = "\n".join(A.section("X", [row("NHL recap", 100)] * 5 + [row("NBA recap", 40)] * 6 + [row("NFL Scorecard", 9000)], 120, ("2026-12-22", 100)))
    assert "Followers: 120 (+20 since 2026-12-22)" in text
    assert "Best: NHL recap (100" in text and "Weakest: NBA recap (40)" in text


def test_our_own_thread_replies_are_not_counted_as_the_audience(monkeypatch, tmp_path):
    (tmp_path / "graphics/posted").mkdir(parents=True); monkeypatch.setattr(A, "ROOT", tmp_path)
    (tmp_path / "graphics/posted/nhl-preview-1.json").write_text('{"x": ["https://x.com/i/status/1", "https://x.com/i/status/2"], "bluesky": "https://b/post/z"}')
    T = A.records()
    assert T == {"1": ("NHL preview", 1), "2": ("NHL preview", 0), "z": ("NHL preview", 0)}
    assert A.row("1", T, 10, 0, 1, 0)["replies"] == 0 and A.row("2", T, 10, 0, 1, 0)["replies"] == 1 and A.row("9", T, 1, 0, 2, 0)["kind"] == A.OWN


def test_videos_show_the_newest_reading_and_a_blank_is_not_a_zero(tmp_path):
    f = tmp_path / "videos.csv"
    f.write_text("read_at,platform,video,posted,views,likes,comments,saves,source\n"
                 "2026-12-28T09:00-05:00,TikTok,One,2026-12-26,200,8,1,0,x\n2026-12-27T11:51-05:00,TikTok,One,2026-12-26,180,7,0,0,x\n"
                 "2026-12-27T08:45-05:00,Instagram,One,2026-12-26,,4,0,,x\n2026-12-01T08:45-05:00,TikTok,Old,2026-11-30,5,1,0,0,x\n")
    text = "\n".join(A.videos(TUE, f))
    assert "| 200 | 8 | 1 | 0 |" in text and "180" not in text and "Old" not in text
    assert "| not read | 4 | 0 | not read |" in text
    assert A.videos(TUE, tmp_path / "none.csv") == []


def test_every_post_is_saved_on_its_own_line(monkeypatch, tmp_path):
    import json
    (tmp_path / "graphics/posted").mkdir(parents=True)
    (tmp_path / "graphics/posted/nhl-preview-2026020616.json").write_text(json.dumps(dict(bluesky=["https://bsky.app/profile/x/post/abc"])))
    monkeypatch.setattr(A, "ROOT", tmp_path); monkeypatch.setattr(A, "DATA", tmp_path / "data"); monkeypatch.setattr(A, "LOGS", tmp_path / "logs")
    monkeypatch.setattr(A, "bluesky", lambda s, e, t: ([A.row("abc", t, None, 3, 1, 2), A.row("own", t, None, 5, 0, 0)], 330))
    assert A.main(["--no-x", "--now", "2026-12-29T11:40:00+00:00"]) == 0
    lines = (tmp_path / "data/posts.csv").read_text().splitlines()
    assert lines[0].startswith("week_ending,platform,id,record,kind") and len(lines) == 3
    assert "abc,nhl-preview-2026020616,NHL preview,,3,1,2" in lines[1] and "own,,Written by Eric" in lines[2]


def thread_day(tmp_path, monkeypatch):
    """A Game of the Night thread day (ids are real: Dec 30 2026, 10:34 PM ET) and a recap posted the old way."""
    (tmp_path / "graphics/posted").mkdir(parents=True); monkeypatch.setattr(A, "ROOT", tmp_path)
    for name, text in {"nhl-preview-1": '{"x": ["https://x.com/i/status/5", "https://x.com/i/status/6"], "bluesky": "https://b/post/p"}',
                       "nhl-game-1": '{"x": "https://x.com/i/status/2138478789021532400", "x_thread": true, "bluesky": "https://b/post/r", "bluesky_thread": true}',
                       "nhl-game-2": '{"x": "https://x.com/i/status/2138472542755279083", "bluesky": "https://b/post/q"}'}.items():
        (tmp_path / f"graphics/posted/{name}.json").write_text(text)


def test_a_recap_under_its_preview_has_its_own_type_and_is_not_an_audience_reply(monkeypatch, tmp_path):
    thread_day(tmp_path, monkeypatch); T = A.records()
    assert T["2138478789021532400"] == T["r"] == ("NHL recap in a thread", 0)
    assert T["2138472542755279083"] == ("NHL recap", 0) and T["5"] == ("NHL preview", 2) and T["6"] == ("NHL preview", 0) and T["p"] == ("NHL preview", 1)
    s, e = A.window(dt.datetime(2027, 1, 5, 11, 40, tzinfo=dt.timezone.utc))
    assert A.x_threads(s, e) == ["2138478789021532400"] and A.x_threads(*A.window(TUE)) == []
    assert str(A.x_time("2138478789021532400").astimezone(A.ET))[:16] == "2026-12-30 22:34"


@pytest.mark.parametrize("down", [False, True])
def test_thread_recaps_are_read_by_id_inside_the_cap(monkeypatch, tmp_path, down):
    thread_day(tmp_path, monkeypatch)
    monkeypatch.setattr(A, "DATA", tmp_path / "d"); monkeypatch.setattr(A, "LOGS", tmp_path / "l")
    monkeypatch.setattr(A, "bluesky", lambda s, e, t: ([], 1))
    import post
    monkeypatch.setattr(post, "x_token", lambda: ("acc", None))
    m = dict(impression_count=50, like_count=2, reply_count=0, retweet_count=0, quote_count=0); asked = []
    def get(url, headers=None, **q):
        if url.endswith("/users/me"): return {"data": {"id": "7", "public_metrics": {"followers_count": 100}}}
        if "ids" in q:
            if down: raise RuntimeError("down")
            return {"data": [{"id": i, "public_metrics": m} for i in q["ids"].split(",")]}
        asked.append(q["max_results"])
        return {"data": [{"id": f"9{len(asked)}{i}", "public_metrics": m} for i in range(q["max_results"])], "meta": {"next_token": "t"}}
    monkeypatch.setattr(A, "get", get)
    assert A.main(["--now", "2027-01-05T11:40:00+00:00"]) == 0
    text = (tmp_path / "l/2027-01-05.md").read_text()
    assert ("| NHL recap in a thread | 1 | 50 |" in text) != down and ("could not be read: 1 of 1" in text) == down
    assert sum(asked) == A.MAX_POSTS - 1
    row = list(csv.DictReader((tmp_path / "d/x_spend.csv").open()))[0]
    assert int(row["posts"]) == A.MAX_POSTS and "Written by Eric" in text   # the one held back is counted even when its read fails


def test_bluesky_thread_recaps_are_read_by_id(monkeypatch, tmp_path):
    thread_day(tmp_path, monkeypatch)
    def get(url, headers=None, **q):
        if url.endswith("getAuthorFeed"): return {"feed": []}
        if url.endswith("getProfile"): return {"did": "did:plc:x", "followersCount": 9}
        assert q["uris"] == ["at://did:plc:x/app.bsky.feed.post/r"]
        return {"posts": [{"uri": q["uris"][0], "record": {"createdAt": "2026-12-31T03:34:00Z"}, "likeCount": 4}]}
    monkeypatch.setattr(A, "get", get)
    rows, fol = A.bluesky(*A.window(dt.datetime(2027, 1, 5, 11, 40, tzinfo=dt.timezone.utc)), A.records())
    assert fol == 9 and [(r["kind"], r["likes"]) for r in rows] == [("NHL recap in a thread", 4)]
