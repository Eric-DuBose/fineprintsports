"""An injury report that can't be read holds a post for a while, never for good (Eric approved it Jan 1 2027). No network."""
import datetime as dt, json, pathlib, sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "nhl/game"), str(ROOT / "social"), str(ROOT / "nba")]
import news as N, preview_thread as T, rebuild_nba_tonight as R, wait_for_report as W, watch  # noqa: E402


def run(monkeypatch, tmp_path, sport, day, start, answers, hour, minute):
    """wait() with a fake clock: (what it said, minutes waited, notes left)."""
    first = dt.datetime.fromisoformat(f"{day}T{start}").replace(tzinfo=W.ET); t = [dt.datetime.combine(dt.date.fromisoformat(day), dt.time(hour, minute), W.ET)]
    t0, notes, answers = t[0], [], iter(answers)
    monkeypatch.setattr(W, "ROOT", tmp_path); monkeypatch.setattr(W, "first_game", lambda *a: first); monkeypatch.setattr(W, "early", lambda s, d, f: f.hour < 16)
    said = W.wait(sport, day, now=lambda: t[0], look=lambda *a: next(answers, False), sleep=lambda s: t.__setitem__(0, t[0] + dt.timedelta(seconds=s)), note=lambda *a: notes.append(a))
    return said, (t[0] - t0).total_seconds() / 60, notes


def test_it_waits_until_the_report_is_back(monkeypatch, tmp_path):
    said, waited, notes = run(monkeypatch, tmp_path, "nba", "2027-01-02", "19:00", [False, False, True], 17, 3)
    assert said == "the report can be read" and waited == 20 and len(notes) == 1
    assert run(monkeypatch, tmp_path, "nhl", "2027-01-02", "19:00", [True], 16, 35)[1:] == (0, [])


def test_it_never_waits_past_an_hour_or_into_the_first_game(monkeypatch, tmp_path):
    said, waited, _ = run(monkeypatch, tmp_path, "nhl", "2027-01-02", "19:00", [], 16, 33)
    assert "time is up" in said and waited == 50
    _, waited, _ = run(monkeypatch, tmp_path, "nba", "2027-01-02", "18:00", [], 17, 3); assert waited == 30      # posts 5:33, before a 6 PM tip
    assert run(monkeypatch, tmp_path, "nba", "2027-01-02", "17:00", [], 17, 3)[1:] == (0, [])
    assert run(monkeypatch, tmp_path, "nba", "2027-01-02", "19:00", [], 18, 4)[1:] == (0, [])                     # the catch-up run


def test_a_look_that_crashes_counts_as_unreadable(monkeypatch, tmp_path):
    def boom(*a): raise OSError("down")
    monkeypatch.setattr(W, "ROOT", tmp_path); monkeypatch.setattr(W, "first_game", lambda *a: dt.datetime(2027, 1, 2, 17, 10, tzinfo=W.ET)); monkeypatch.setattr(W, "early", lambda *a: False)
    assert "time is up" in W.wait("nba", "2027-01-02", now=lambda: dt.datetime(2027, 1, 2, 17, 0, tzinfo=W.ET), look=boom)


def test_what_counts_as_a_report_we_can_read():
    assert N.readable(dict(injuries_read=True, goalies_read=True))
    assert not any(map(N.readable, (None, {}, dict(injuries_read=True, goalies_read=False), dict(injuries_read=False, goalies_read=True))))


def test_an_earlier_pull_keeps_its_own_time(monkeypatch, tmp_path):
    monkeypatch.setattr(N, "SAVED", tmp_path); monkeypatch.setattr(N, "TEAMS", [])
    (tmp_path / "news_2027-01-02.json").write_text(json.dumps(dict(fetched_utc="2027-01-02T16:35:00Z", injuries=[dict(team="TBL", name="A B", status="Out", fantasy="OUT")], goalies={})))
    monkeypatch.setattr(N, "_get", lambda url, tag, fetch=True: {"events": [{"competitions": [{"competitors": [{"team": {"abbreviation": "TB"}, "probables": [
        {"name": "probableStartingGoalie", "athlete": {"displayName": "Andrei Vasilevskiy"}}]}]}]}]} if "scoreboard" in tag else None)
    r = N.fetch_report("2027-01-02")
    assert r["injuries"] and not r["injuries_read"] and r["injuries_utc"] == "2027-01-02T16:35:00Z" and not N.readable(r)


def test_a_preview_waits_then_goes_without_the_win_chance():
    F = dict(report_live=False)
    assert [T.without_report(F, m, False) for m in (150, 46, 45, 12, -5)] == ["wait", "wait", "no win chance", "no win chance", "go"]
    assert T.without_report(dict(report_live=True), 150, False) == "go" and T.without_report(F, 150, True) == "go"


def test_a_waiting_preview_is_looked_at_again_on_the_next_run(monkeypatch, tmp_path):
    monkeypatch.setattr(T, "ROOT", tmp_path); f = tmp_path / "graphics/nhl/previews/2027-01-02/7.json"; f.parent.mkdir(parents=True)
    now = dt.datetime(2027, 1, 2, 22, tzinfo=dt.timezone.utc); rec = dict(built_utc=(now - dt.timedelta(minutes=14)).isoformat())
    f.write_text(json.dumps({**rec, "status": "waiting"})); assert not T.taken(7, "2027-01-02", now)
    f.write_text(json.dumps({**rec, "status": "failed"})); assert T.taken(7, "2027-01-02", now)


def test_the_post_watch_knows_a_wait_from_a_miss(monkeypatch, tmp_path):
    monkeypatch.setattr(watch, "ROOT", tmp_path); f = tmp_path / "graphics/posted/waiting/2027-01-02-nba-tonight.json"; f.parent.mkdir(parents=True)
    f.write_text(json.dumps(dict(until="2027-01-02T18:00:00-05:00"))); at = lambda h, m: dt.datetime(2027, 1, 2, h, m, tzinfo=watch.ET)
    assert watch.waiting("2027-01-02-nba-tonight", at(17, 45)) and not watch.waiting("2027-01-02-nba-tonight", at(18, 25)) and not watch.waiting("2027-01-02-tonight", at(17, 45))


def test_the_time_on_the_page_is_eastern():
    assert R.clock("2027-01-02T11:41:05Z") == "6:41 AM ET" and R.clock(None) == "this morning"


@pytest.mark.parametrize("f", ["post.yml", "nba-post.yml"])
def test_waiting_never_holds_the_posting_queue(f):
    y = (ROOT / ".github/workflows" / f).read_text(); a, b = y.index("\n  report:"), y.index("\n  post:")
    assert "group: social-post" not in y[:b] and "group: social-post" in y[b:] and "needs: report" in y[b:] and "if: ${{ !cancelled() }}" in y[b:]
    assert "wait_for_report.py" in y[a:b] and "secrets." not in y[a:b] and "github.event_name == 'schedule' && 'main'" in y[b:]
