"""The morning roster check: what counts as an error, what is only late news, and what it admits it could not see."""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]
import roster_check as C  # noqa: E402
DAY = "2026-12-31"
POST = ("2026-12-31-tonight", "nhl", {"NYR@DAL"}, "2026-12-31T15:40:00+00:00")


def watch(tmp_path, at, **kw):
    f = tmp_path / f"social/news_watch/{DAY}-nhl.jsonl"; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(dict(at=at, game="NYR@DAL", changed=[], starters=[], **{}) | kw) + "\n")


def test_a_change_seen_right_after_the_post_counts_and_a_later_one_does_not(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "ROOT", tmp_path); ch = [["DAL", "Some One", "available", "out"]]
    assert C.stale([POST], DAY)[1]                                                       # no record: said, not passed over
    watch(tmp_path, "2026-12-31T10:46-05:00", changed=ch); bad, gaps = C.stale([POST], DAY)
    assert len(bad) == 1 and "6 minutes after" in bad[0]["what"] and not gaps
    watch(tmp_path, "2026-12-31T13:00-05:00", changed=ch); assert C.stale([POST], DAY) == ([], [])


def test_only_a_goalie_printed_as_confirmed_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "ROOT", tmp_path); f = tmp_path / f"data/tonight/nhl_{DAY}.json"; f.parent.mkdir(parents=True)
    page = lambda title: f.write_text(json.dumps(dict(games=[dict(away=dict(abbr="NYR"), home=dict(abbr="DAL"), box=dict(title=title, rows=[["Igor Shesterkin", "", ""], ["Jake Oettinger", "", ""]]))])))
    st = dict(NYR="I. Shesterkin", DAL="C. DeSmith")
    page("EXPECTED GOALIES"); bad, after = C.goalies(DAY, [POST], st); assert not bad and "C. DeSmith started" in after[0]["what"]
    page("STARTING GOALIES"); bad, after = C.goalies(DAY, [POST], st); assert len(bad) == 1 and not after


def test_an_nba_night_is_an_eastern_night():
    # found Jan 1 2027: games.csv is in UTC, so matching on its date compared each list with the night before
    out, gaps = C.nba_lists("2026-12-30"); said = " ".join(x["what"] for x in out)
    assert not gaps and "Kevin Durant" not in said


def test_a_past_day_runs_end_to_end():
    r = C.check(DAY); assert r["posts_checked"] == 10 and any("DeSmith started" in x["what"] for x in r["changed_after"])
